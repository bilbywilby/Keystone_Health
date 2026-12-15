#!/usr/bin/env bash
# REFERENCE ONLY — DO NOT RUN AS-IS.
# Issues to fix before use:
# - Target path must be android/app/src/main/kotlin/... (not java/...)
# - Project is currently Views/XML with no Compose deps; adding these files to
#   the Gradle source set will break the build until Compose is enabled.
# - Contains known bugs noted by the author (RatingAreaExplorerScreen duplicate
#   text param, FlowRowCompat signature, missing kotlinx.coroutines.launch import).
# - Do not auto-checkout/commit without reviewing MANIFEST/HANDOVER gates.
# Original scaffold provided in chat; adapt deliberately.
echo "Reference only. Read header before use." >&2
exit 1
