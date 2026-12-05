# Development instructions

## Permanent Collimet Actions retention standards

Read and follow [ACTIONS_STORAGE_STANDARDS.md](ACTIONS_STORAGE_STANDARDS.md) for every workflow/build delivery and cleanup. Explicit artifact retention is mandatory: routine tests/reports 3 days; production packages 14 days; Release assets separately managed. Preserve protected builds in verified persistent storage before shortening their only copy. Persistent owner requests override expiration. Preserve useful caches and all signing-key caches. Apply these rules to new workflows and repositories. Never sacrifice build reliability, owner testing or deployment for storage savings.
