# Collimet Actions storage and build availability standards

Permanent owner policy, adopted December 5, 2026. Applies to all workflows and future repositories.

| Artifact category | retention-days |
| --- | --- |
| Owner-testing APKs, Windows/iOS/web tests, reports, diagnostics, feasibility experiments | 3 |
| Production APKs/AABs and iOS packages | 14 |
| GitHub Release assets | Separately managed; no automatic expiry |

Every upload-artifact step must explicitly set retention-days. New repositories and workflows must adopt these rules from inception. Review upload-artifact variants and reusable workflows as well as direct uploads.

## Preservation takes precedence

Never shorten the only copy of a protected build to routine expiration. Preserve the latest successful owner-test for each active project/platform, any different latest owner-confirmed known-good build, production awaiting download/signing/submission, pending store packages, explicit persistent downloads, and inputs to active/pending runs. Unknown purpose means preserve and flag for owner review.

Before applying short retention to deliverables, publish and verify an approved persistent copy (normally a private repository prerelease asset or owner-approved persistent file). Publish the persistent copy before uploading the temporary backup. Do not delete Release assets automatically, including owner-testing prereleases. Preserve source/history, branches/tags, secrets, certificates, keystores, provisioning profiles and production deployment inputs. Keep prior known-good downloads until the owner confirms replacement acceptance.

Deliveries must state filename, source commit, download link and exact expiry date/time with timezone, or explicitly identify a verified persistent download. Honor extended/persistent availability requests; a longer temporary retention is not permanent storage. Existing artifacts keep their existing expiry; workflow edits do not retroactively extend them. Do not claim existing pending packages are protected indefinitely without verifying a persistent copy.

## Cleanup and caching

Prefer native artifact expiration. Do not add scheduled cleanup when native expiration plus persistent releases is sufficient. Superseded temporary outputs must not accumulate. Manual cleanup must verify artifact identity, run status, replacement/backup accessibility and preservation exceptions; record repository, artifact ID/name, size, date and reason. Delete artifacts, never entire workflow run histories, to reclaim temporary storage.

Keep useful dependency/compilation caches. Key by OS/toolchain/lockfile rather than run ID, timestamp or arbitrary build number. Avoid generated deliverables in caches. Delete stale caches only after checking branch/environment purpose and regeneration cost. NEVER delete signing-key caches: godot-feasibility uses springboard-owner-test-signing-v1 as a persistent test-keystore source. Do not rotate its signer or migrate it without a verified protected backup.

## Repository settings and billing

Use a repository default of 3 days only where production overrides of at least 14 days are permitted and protected downloads are already backed up. Where the setting also limits overrides or removes workflow history, retain a compatible setting and enforce 3/14 in explicit upload steps instead. Never apply a blanket 3-day setting that endangers production packages.

Do not increase budgets, change payments, disable spending protection, upgrade plans or buy storage. Distinguish current stored bytes from accrued monthly billable storage; deletion reduces future accumulation but does not reverse accrued usage.

## Adoption exceptions requiring preservation work

- LexVortex PR owner-test APKs currently have 7-day retention and no verified persistent release copy. Keep that exception until a trusted publication path is established; do not grant untrusted PR code a write token to achieve it.
- Godot native Windows/AAB and iOS reference exports currently have 14-day retention without persistent release publication. Keep this temporary exception until a persistent copy is established. The AAB-containing bundle remains 14 days as a production-package precaution.
- Production awaiting owner action must receive persistent preservation before its 14-day deadline.
- Repository-level defaults and billing settings require separate settings access; documentation alone does not change them.

These exceptions protect existing availability; they are not permission to omit retention on new workflows. Storage savings must never compromise reliability, owner testing or production deployment.
