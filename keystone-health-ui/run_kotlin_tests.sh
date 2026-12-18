# Reproducible Kotlin test run for the dispute/export and audit-core modules.
# Usage: bash run_kotlin_tests.sh
# Compiles every module into build/ (gitignored) and runs each test suite main.
set -euo pipefail
umask 077

ROOT="$(cd "$(dirname "$0")" && pwd)"
BUILD="$ROOT/build"
DISPUTES="$ROOT/src/main/kotlin/com/antigem/disputes"
AUDITCORE="$ROOT/src/main/kotlin/com/antigem/auditcore"

command -v kotlinc >/dev/null 2>&1 || { echo "kotlinc is required" >&2; exit 1; }
command -v java >/dev/null 2>&1 || { echo "java is required" >&2; exit 1; }

mkdir -p "$BUILD"
chmod 0700 "$BUILD"

compile() {
    local dir="$1" jar="$2"
    ( cd "$dir" && kotlinc ./*.kt -include-runtime -d "$jar" )
}

echo "== compiling disputes -> build/disputes-tests.jar"
compile "$DISPUTES" "$BUILD/disputes-tests.jar"
echo "== compiling auditcore -> build/auditcore-tests.jar"
compile "$AUDITCORE" "$BUILD/auditcore-tests.jar"

for main in DisputeTemplatesTestSuiteKt ExportReadinessTestSuiteKt ExportFormatsTestSuiteKt PdfExportAuditTestSuiteKt CsvJsonExportTestSuiteKt ExportManifestTestSuiteKt; do
    echo "== running com.antigem.disputes.$main"
    java -cp "$BUILD/disputes-tests.jar" "com.antigem.disputes.$main"
done

echo "== running com.antigem.auditcore.AuditCoreMathTestSuiteKt"
java -cp "$BUILD/auditcore-tests.jar" com.antigem.auditcore.AuditCoreMathTestSuiteKt

echo "All Kotlin suites passed."
