# ADR-0006: Compose adoption strategy (PROPOSED)

**Status:** Proposed — decision open (blocks full Compose M3 add-on rollout)

## Context
The Android app is currently Views/XML (`android/app/src/main/kotlin/`, no Compose deps). A Compose M3 add-on scaffold was drafted but is parked as reference only (`android/ui-scaffold/`, `scripts/reference/scaffold_m3_addons_reference.sh`) to avoid breaking the build.

## Options
A. New `:addons` Gradle module (Compose-only), reachable from existing MainActivity. Pros: isolation, incremental migration. Cons: module/build overhead.
B. Stay XML-first; implement selected add-ons with Material Components XML. Pros: zero toolchain change. Cons: lower fidelity for some add-ons.
C. Full Compose migration. Pros: one UI idiom. Cons: too large for beta.

## Recommendation
Option A if Compose is adopted; otherwise B for beta slices. Avoid mixed per-Activity Compose/XML creep without an explicit boundary.

## Consequences
When decided, either promote the scaffold into a real module (A) or retire it (B/C) in the same change that closes this ADR.
