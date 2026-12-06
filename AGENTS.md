# Development instructions

## Permanent Collimet Actions retention standards

Read and follow [ACTIONS_STORAGE_STANDARDS.md](ACTIONS_STORAGE_STANDARDS.md) for workflows, package delivery, and cleanup. Explicit artifact retention is required. Use one day for routine development output, test reports and diagnostics, three days for owner tests, and 14 days for production candidates when supported. Keep owner downloads and protected production packages in verified persistent storage as needed. Build only the requested platform, use Windows by default for Godot owner tests, and require explicit authorization for production AABs. Preserve useful caches and all signing-key caches.
