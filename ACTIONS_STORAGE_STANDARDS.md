# Collimet Actions storage and build availability standards

This permanent owner policy applies to all Collimet repositories and workflows.

| Artifact category | Retention |
| --- | --- |
| Routine automated development builds | 1 day |
| Automated test reports | 1 day |
| Temporary debugging artifacts | 1 day |
| Owner-testing packages | 3 days |
| Production release candidates | 14 days |
| Packages awaiting owner download | Until download is confirmed or a persistent backup is verified |
| Approved production releases | Independent persistent storage |

Set the repository default to seven days wherever supported. GitHub may apply this setting to check records, workflow runs, and commit statuses as well as logs and artifacts. Set `retention-days` explicitly on every Actions artifact upload. If the repository cap is below 14 days, use the supported retention for the Actions artifact and verify a persistent copy before it expires. Protect existing deliverables separately because repository retention changes apply only to new data.

## Build and delivery

- Build only the platform the owner requested. Use Windows for routine Godot owner testing and build Android APKs for mobile testing or on explicit request. Generate production AABs only with explicit authorization.
- Avoid rebuilding the same revision for the same purpose. Cancel superseded development work only when no deployment, signing, owner delivery, or other run depends on it. Leave release workflows and in-use builds alone during maintenance.
- Run the minimum checks needed for stability and preserve required validation. Upload a downloadable package or diagnostic only when needed. Upload specific files and omit dependencies, engine caches, and intermediates.
- Publish protected packages to approved persistent storage, such as a private GitHub Release asset, and verify the expected filename and source revision. When a workflow already publishes a persistent package, publish it before any temporary backup. If Actions is the initial transport, download the package and verify a copy in approved persistent storage before the temporary download expires. Assign that step as part of the delivery. Carry forward the latest successful owner test for each active project and platform, the latest known-good owner-confirmed build if different, and packages awaiting signing, store submission, or download. Keep prior known-good packages until replacement acceptance.
- Give the owner the filename, source commit, and download link. State the exact local expiry for temporary downloads and identify verified persistent downloads. Keep approved production packages in persistent storage independently of Actions artifacts.

## Cleanup and caching

- Before deleting an artifact, verify its purpose, run status, and recoverability. Keep production and pending store packages, latest owner tests, undownloaded handoffs, active deployment inputs, and any ambiguous or unique files. Preserve source history, branches, tags, Releases, credentials, and backups.
- Prefer native expiration. Delete obsolete artifacts individually and retain their workflow records and logs. Record repository, artifact ID, name, size, creation date, and reason for each cleanup. Keep active and queued work clear of maintenance.
- Keep useful dependency caches with OS, toolchain, and lockfile-based keys. Avoid run-specific duplicate caches and generated packages in caches. Remove caches only after verifying their branch, last use, and regeneration cost.
- Preserve signing caches. In particular, `springboard-owner-test-signing-v1` supplies the Godot feasibility test keystore. Verify a protected backup before any signer migration or rotation.
- Leave budgets, payments, plans, and spending protections as configured. Report reclaimed bytes separately from projected billing effects. Accrued usage may remain after deletion.
