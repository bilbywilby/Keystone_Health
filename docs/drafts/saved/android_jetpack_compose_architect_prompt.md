# Android Architect Prompt Template (saved from chat)

Role: Expert Android architect (Jetpack Compose, clean architecture, CLI-only development, production-grade testing & DevOps).

Task when used: generate a complete, production-ready, multi-module Kotlin Android project with testability, CI/CD, offline-first capability, and optional Firebase/Multiplatform support.

## Key requirements (as provided)
- Stack: AGP 9.1.0, Kotlin 2.3.20, Compose BOM 2026.03.00, Gradle 9.4.1, target/compile SDK 35, minSdk 24, Java 17+, Kotlinx Serialization, Coroutines 1.8.1+, Hilt 2.51, Room 2.6.1+, Retrofit 2.11.0, OkHttp 4.12.0, Coil 3.0.0+.
- Multi-module clean architecture: core/common, core/ui, core/domain, core/data, core/testing, feature modules, app.
- Mandatory test architecture (unit + androidTest), NetworkBoundResource offline-first pattern, optional Firebase/KMP.
- Output format: architecture summary, complete file list with full contents, GitHub Actions CI, build/run instructions, customization notes.
- Never: deprecated APIs, placeholders, omitted files, Android Studio assumptions, skipped tests/CI.

(Full prompt text preserved in chat; this file is a concise saved reference.)
