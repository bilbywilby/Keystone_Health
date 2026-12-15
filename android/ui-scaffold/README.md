# Android UI scaffold (Compose M3) — NOT wired to build

These files were scaffolded as design/reference for a future Compose Material 3
UI. They are intentionally placed **outside** `android/app/src/main/` because:

- the current app is Views/XML (no Compose dependencies in Gradle)
- source root is `kotlin/`, not `java/`
- these are TODO-wired skeletons, not production UI

Before moving any file into the build:
1. Add Compose/M3 dependencies and enable `buildFeatures { compose = true }`.
2. Move to `android/app/src/main/kotlin/com/keystone/health/ui/`.
3. Fix TODOs, imports (`kotlinx.coroutines.launch`), and API drift.
4. Keep zero-permission / SAF / PII-scrub rules.
