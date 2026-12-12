"""Build validation, read-only snapshots, and safeguarded Sweet Escape publication."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import ftplib
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import ssl
import sys
import tarfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
import uuid

ORIGIN = "https://sweetescapeproperty.com"
ROOT = "/"
INDEX = PurePosixPath("index.html")
KEEP = re.compile(r"^(?:assets/index-[\w-]+\.(?:js|css)|images/.+\.(?:avif|gif|jpe?g|png|svg|webp))$", re.I)
LIST_LINE = re.compile(r"^([d-])[rwxStTs-]{9}\+?\s+\d+\s+\S+\s+\S+\s+(\d+)\s+"
                       r"(\w+\s+\d+\s+[\d:]+)\s+(.+)$")
SLUG = re.compile(r"\bslug: '([a-z0-9-]+)'")
INDEX_ASSET = re.compile(r'(?:src|href)="(/assets/[^"]+)"')
IMAGE = re.compile(r"""['"](/images/[^'"]+)['"]""")
MAX_UPLOAD = 40_000_000


def relative(value):
    path = PurePosixPath(value)
    if (not path.parts or path.is_absolute() or ".." in path.parts or
            any(ord(char) < 32 or ord(char) == 127 for char in value) or
            "\\" in value or path.as_posix() != value):
        raise ValueError("Invalid relative deployment path")
    return path


@contextmanager
def connect():
    host, username, password = (os.environ.get(key) for key in (
        "PORKBUN_FTP_SERVER", "PORKBUN_FTP_USERNAME", "PORKBUN_FTP_PASSWORD"))
    if host != "pixie-ss1-ftp.porkbun.com" or not username or not password:
        raise ValueError("Required Sweet Escape Actions secrets are missing or misconfigured")
    ftp = ftplib.FTP_TLS(context=ssl.create_default_context(), timeout=45)
    try:
        ftp.connect(host, 21)
        ftp.auth()
        ftp.login(username, password)
        ftp.prot_p()
        ftp.cwd(ROOT)
        if ftp.pwd() != ROOT:
            raise ValueError("Unexpected FTPS working directory")
        yield ftp
    finally:
        ftp.close()


def public(path):
    target = ORIGIN + path
    request = Request(f"{target}?release_check={uuid.uuid4().hex}",
                      headers={"Cache-Control": "no-cache"})
    with urlopen(request, timeout=30) as response:
        if response.geturl().split("?")[0] != target:
            raise ValueError("Unexpected production redirect")
        return response.read()


def pull(ftp, path):
    data = io.BytesIO()
    ftp.retrbinary(f"RETR {path.as_posix()}", data.write)
    return data.getvalue()


def verify_root(ftp):
    index = pull(ftp, INDEX)
    if index != public("/index.html") or b"Sweet Escape Property Management" not in index:
        raise ValueError("FTPS index and public Sweet Escape index do not match")
    assets = INDEX_ASSET.findall(index.decode())
    if not assets or pull(ftp, relative(assets[0][1:])) != public(assets[0]):
        raise ValueError("FTPS and HTTPS production assets do not match")
    return index


def inventory(ftp, directory=PurePosixPath(".")):
    ftp.cwd(ROOT)
    if directory.parts:
        ftp.cwd(directory.as_posix())
    lines = []
    ftp.retrlines("LIST -a", lines.append)
    entries = {}
    for line in lines:
        if not line.strip() or re.fullmatch(r"total\s+[0-9]+", line.strip()):
            continue
        entry = LIST_LINE.fullmatch(line)
        if not entry:
            raise ValueError("Unsupported entry in Porkbun LIST -a; snapshot cannot be complete")
        kind, size, stamp, name = entry.groups()
        if name in {".", ".."}:
            continue
        if len(relative(name).parts) != 1:
            raise ValueError("Unexpected path in Porkbun directory listing")
        path = directory / name
        if path in entries:
            raise ValueError("Duplicate entry in Porkbun directory listing")
        entries[path] = (kind, int(size), stamp)
    for path, (kind, _, _) in list(entries.items()):
        if kind == "d":
            entries.update(inventory(ftp, path))
    ftp.cwd(ROOT)
    return entries


def snapshot(ftp, directory):
    index = verify_root(ftp)
    before = inventory(ftp)
    if INDEX not in before:
        raise ValueError("LIST -a omitted the production index")
    directory.mkdir(mode=0o700)
    manifest = {}
    for path, (kind, size, _) in sorted(before.items()):
        target = directory / path
        if kind == "d":
            target.mkdir()
        else:
            data = pull(ftp, path)
            if len(data) != size:
                raise ValueError("Production file size changed while taking snapshot")
            target.write_bytes(data)
            manifest[path.as_posix()] = hashlib.sha256(data).hexdigest()
    if (directory / INDEX).read_bytes() != index or inventory(ftp) != before:
        raise ValueError("Production changed while taking snapshot")
    print(f"Snapshot verified against FTPS inventory: {len(manifest)} files, "
          f"{len(before) - len(manifest)} directories.", flush=True)
    return manifest


def archive_snapshot(work):
    directory = work / "website"
    with connect() as ftp:
        manifest = snapshot(ftp, directory)
    (work / "sha256.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    with tarfile.open(work / "website-backup.tar.gz", "w:gz") as bundle:
        bundle.add(directory, arcname="website")
        bundle.add(work / "sha256.json", arcname="sha256.json")


def verify_archive(archive, work):
    with tarfile.open(archive, "r:gz") as bundle:
        members = bundle.getmembers()
        names = set()
        for member in members:
            name = relative(member.name)
            if name in names or (name != PurePosixPath("sha256.json") and name.parts[0] != "website"):
                raise ValueError("Unexpected member in the Sweet Escape backup archive")
            if not (member.isdir() or member.isfile()):
                raise ValueError("The Sweet Escape backup must contain only files and directories")
            names.add(name)
        bundle.extractall(work, filter="data")
    site = work / "website"
    manifest = json.loads((work / "sha256.json").read_bytes())
    files = {path.relative_to(site).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
             for path in site.rglob("*") if path.is_file()}
    if manifest != files or INDEX.as_posix() not in files:
        raise ValueError("The backup archive and its manifest do not match")
    if b"Sweet Escape Property Management" not in (site / INDEX).read_bytes():
        raise ValueError("The snapshot has no recognizable Sweet Escape homepage")
    return site, files


def restore(archive, work):
    site, files = verify_archive(archive, work)
    with connect() as ftp:
        verify_root(ftp)
        for directory in sorted(path for path in site.rglob("*") if path.is_dir()):
            mkdirs(ftp, PurePosixPath(directory.relative_to(site).as_posix()))
        for name in sorted(files, key=lambda name: (name == INDEX.as_posix(), name)):
            put(ftp, relative(name), (site / name).read_bytes())
        verify_root(ftp)
    print(f"Restored and verified Sweet Escape backup containing {len(files)} files.")


def validate(dist):
    index = (dist / INDEX).read_bytes()
    if b'<div id="root"></div>' not in index or b"Sweet Escape Property Management" not in index:
        raise ValueError("Incomplete Sweet Escape HTML entry point")
    assets = [relative(path[1:]) for path in INDEX_ASSET.findall(index.decode())]
    if sorted(path.suffix for path in assets) != [".css", ".js"]:
        raise ValueError("Expected exactly one Vite JavaScript and one CSS entry point")
    files = {}
    for path in dist.rglob("*"):
        if path.is_symlink():
            raise ValueError("Symlinks are forbidden in the production build")
        if path.is_dir():
            continue
        name = relative(path.relative_to(dist).as_posix())
        if name.name == ".gitkeep" or name.as_posix() == (
            "images/properties/edith-rv/drive-download-20260709T122849Z-2-001.zip"
        ):
            continue
        if name != INDEX and not KEEP.fullmatch(name.as_posix()):
            raise ValueError(f"Unexpected production build file: {name}")
        if not 0 < path.stat().st_size <= MAX_UPLOAD:
            raise ValueError(f"Invalid production file size: {name}")
        files[name] = path
    for required in assets:
        if required not in files:
            raise ValueError(f"Missing compiled asset: {required}")
    sources = Path("src/data/properties.ts").read_text()
    slugs = SLUG.findall(sources)
    if not slugs or len(slugs) != len(set(slugs)):
        raise ValueError("Missing or duplicate property slugs")
    bundle = files[next(path for path in assets if path.suffix == ".js")].read_text()
    images = {relative(path[1:]) for path in IMAGE.findall(sources + "\n" + bundle)}
    if not images or images - files.keys():
        raise ValueError("Compiled site refers to missing property photographs")
    print(f"Verified dist: {len(files)} publishable files and {len(slugs)} properties.", flush=True)
    return files, slugs, assets, images


def mkdirs(ftp, directory):
    ftp.cwd(ROOT)
    for part in directory.parts:
        try:
            ftp.cwd(part)
        except ftplib.error_perm as error:
            if not str(error).startswith("550"):
                raise
            ftp.mkd(part)
            ftp.cwd(part)


def put(ftp, path, data):
    mkdirs(ftp, path.parent)
    temporary = ".sweet-escape-upload-" + uuid.uuid4().hex
    try:
        ftp.storbinary(f"STOR {temporary}", io.BytesIO(data))
        if pull(ftp, PurePosixPath(temporary)) != data:
            raise ValueError("FTPS upload readback mismatch")
        ftp.rename(temporary, path.name)
    except Exception:
        try:
            ftp.delete(temporary)
        except ftplib.all_errors:
            pass
        raise
    finally:
        ftp.cwd(ROOT)


def verify_reviewed_backup():
    proof = json.loads(Path("deployment/backup-verified.json").read_bytes())
    if proof.get("origin") != ORIGIN or proof.get("root") != ROOT:
        raise ValueError("Missing verified backup for this production website")
    for key in ("archive_sha256", "homepage_sha256"):
        if not re.fullmatch(r"[0-9a-f]{64}", proof.get(key, "")):
            raise ValueError("Missing verified backup checksum")
    if proof.get("files", 0) < 1:
        raise ValueError("Missing verified production file count")


def await_public(expected, timeout=180):
    deadline = time.monotonic() + timeout
    pending = dict(expected)

    def check(item):
        path, data = item
        try:
            return None if public(path) == data else (path, "content mismatch")
        except HTTPError as error:
            return path, f"HTTP {error.code}"
        except (URLError, OSError):
            return path, "connection unavailable"

    with ThreadPoolExecutor(max_workers=8) as checks:
        while pending:
            failures = dict(result for result in checks.map(check, pending.items()) if result)
            if not failures:
                return
            if time.monotonic() >= deadline:
                path = next(iter(failures))
                raise ValueError(f"HTTPS verification failed for {path}: {failures[path]}")
            if len(failures) == len(expected):
                print(f"Waiting for Porkbun HTTPS publication: {next(iter(failures))}.", flush=True)
            pending = {path: pending[path] for path in failures}
            time.sleep(5)


def versioned(path, data):
    digest = hashlib.sha256(data).hexdigest()[:24]
    return path.with_name(f"{path.stem}-{digest}{path.suffix}")


def stage_publication(files, assets, images, previous, staged):
    staged.mkdir(mode=0o700)
    index = files[INDEX].read_text()
    replacements = {}

    # Leave the old bytes available to the active homepage and any cached clients.
    for image in sorted(images):
        old = previous / image
        data = files[image].read_bytes()
        if old.is_file() and old.read_bytes() != data:
            immutable = versioned(image, data)
            replacements["/" + image.as_posix()] = "/" + immutable.as_posix()
            files[immutable] = files.pop(image)

    def replace_image(match):
        old = match.group(1)
        new = replacements.get(old, old)
        return match.group(0).replace(old, new, 1)

    for asset in assets:
        original = files.pop(asset)
        data = IMAGE.sub(replace_image, original.read_text()).encode()
        immutable = versioned(asset, data)
        target = staged / immutable.name
        target.write_bytes(data)
        files[immutable] = target
        index = index.replace("/" + asset.as_posix(), "/" + immutable.as_posix())
    (staged / INDEX).write_text(index)
    files[INDEX] = staged / INDEX

    if replacements:
        print(f"Staged {len(replacements)} changed photograph(s) under immutable URLs.", flush=True)
    public_assets = [relative(path[1:]) for path in INDEX_ASSET.findall(index)]
    public_images = {relative(replacements.get("/" + image.as_posix(), "/" + image.as_posix())[1:])
                     for image in images}
    return set(public_assets) | public_images


def verify_public_routes(index, slugs, count):
    routes = ["/", "/index.html", "/rentals", "/book-now", "/services", "/about", "/contact"]
    routes.extend(f"/rentals/{slug}" for slug in slugs)
    await_public({"/": index, "/index.html": index})
    await_public({route: index for route in routes if route not in {"/", "/index.html"}})
    print(f"Live HTTPS verified: {len(routes)} routes and {count} assets.", flush=True)


def publish(dist, work):
    verify_reviewed_backup()
    files, slugs, assets, images = validate(dist)
    with connect() as ftp:
        snapshot(ftp, work / "before")
    previous = work / "before"
    published_paths = stage_publication(files, assets, images, previous, work / "release")
    index = files[INDEX].read_bytes()
    changed = []
    try:
        with connect() as ftp:
            if verify_root(ftp) != (previous / INDEX).read_bytes():
                raise ValueError("Production changed between snapshot and upload")
            for name in sorted(files.keys() - {INDEX}):
                data = files[name].read_bytes()
                old = previous / name
                if old.is_file() and old.read_bytes() == data:
                    continue
                if old.is_file():
                    raise ValueError(f"Existing production file needs an immutable URL: {name}")
                put(ftp, name, data)
        await_public({"/" + quote(path.as_posix()): files[path].read_bytes()
                      for path in sorted(published_paths)})
        print(f"Verified {len(published_paths)} staged assets over HTTPS before switching the homepage.",
              flush=True)
        with connect() as ftp:
            prior_index = (previous / INDEX).read_bytes()
            if verify_root(ftp) != prior_index:
                raise ValueError("Production changed while verifying staged assets")
            if prior_index != index:
                changed.append(INDEX)
                put(ftp, INDEX, index)
        verify_public_routes(index, slugs, len(published_paths))
    except Exception:
        if changed:
            print("Release failed. Restoring previously served files.", flush=True)
            try:
                with connect() as ftp:
                    for name in sorted(changed, key=lambda path: (path == INDEX, path)):
                        old = previous / name
                        if old.is_file():
                            put(ftp, name, old.read_bytes())
                    if pull(ftp, INDEX) != (previous / INDEX).read_bytes():
                        raise ValueError("FTPS differs from the saved index after rollback")
                index = (previous / INDEX).read_bytes()
                await_public({"/": index, "/index.html": index})
                print("Previous homepage restored. New unreferenced files were retained.", flush=True)
            except Exception:
                raise ValueError("Automatic rollback could not be verified. Restore the saved backup.") from None
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("validate", "backup", "verify-backup", "publish", "restore"))
    parser.add_argument("--dist", type=Path, default=Path("dist"))
    parser.add_argument("--work", type=Path)
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    try:
        if args.mode == "validate":
            validate(args.dist)
        else:
            if args.work is None:
                parser.error("--work is required for FTPS operations")
            args.work.mkdir(mode=0o700, parents=True, exist_ok=True)
            if args.mode == "backup":
                archive_snapshot(args.work)
            elif args.mode == "publish":
                publish(args.dist, args.work)
            else:
                if args.archive is None:
                    parser.error("--archive is required to verify or restore a backup")
                if any(args.work.iterdir()):
                    raise ValueError("Backup verification or restoration requires an empty work directory")
                if args.mode == "restore":
                    restore(args.archive, args.work)
                else:
                    _, files = verify_archive(args.archive, args.work)
                    print(f"Verified backup manifest against {len(files)} extracted files.")
    except ValueError as error:
        print(f"{args.mode} stopped: {error}", file=sys.stderr)
        return 1
    except Exception as error:
        reply = re.match(r"^[1-5][0-9]{2}(?=[ -]|$)", str(error)) if isinstance(error, ftplib.Error) else None
        code = f" FTP {reply[0]}" if reply else ""
        print(f"{args.mode} stopped: {type(error).__name__}{code}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
