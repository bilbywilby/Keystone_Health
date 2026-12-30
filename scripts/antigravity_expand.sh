#!/bin/sh
# Purpose: Omnipotent expansion driver for the Keystone Health Forensic Audit Engine.
# Use case: One-stop verification, human-usable capability map, flagship demos, and web app launcher.
# Example: sh scripts/antigravity_expand.sh [--no-tests] [--no-manifest] [--full-suite] [--domain KEYWORD] [--serve]
set -eu
umask 077

usage() {
  cat << 'EOF'
Usage: sh scripts/antigravity_expand.sh [REPO_ROOT] [OPTIONS]

Options:
  --no-tests       Skip Python unittest verification
  --no-manifest    Skip MANIFEST.sha256 verification
  --full-suite     Run the entire 300+ repository unittest suite instead of targeted med_audit tests
  --domain KW      Filter capability map by keyword (repeatable, e.g. --domain PA --domain NSA)
  --serve          Start the interactive Husky Web App (python3 run_app.py --port 8765) after checks
  -h, --help       Show this help message
EOF
}

REPO_ROOT=""
SKIP_TESTS=0
SKIP_MANIFEST=0
FULL_SUITE=0
START_WEB=0
DOMAIN_FILTERS=""

while [ $# -gt 0 ]; do
  case "$1" in
    -h|--help)
      usage
      exit 0
      ;;
    --no-tests)
      SKIP_TESTS=1
      shift
      ;;
    --no-manifest)
      SKIP_MANIFEST=1
      shift
      ;;
    --full-suite)
      FULL_SUITE=1
      shift
      ;;
    --serve)
      START_WEB=1
      shift
      ;;
    --domain)
      shift
      if [ $# -eq 0 ]; then
        echo "error: --domain requires a keyword" >&2
        exit 2
      fi
      DOMAIN_FILTERS="$DOMAIN_FILTERS $1"
      shift
      ;;
    --*)
      echo "unknown option: $1" >&2
      exit 2
      ;;
    *)
      if [ -z "$REPO_ROOT" ]; then
        REPO_ROOT="$1"
      else
        echo "unexpected argument: $1" >&2
        exit 2
      fi
      shift
      ;;
  esac
done

: "${REPO_ROOT:=$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
cd "$REPO_ROOT"

command -v python3 >/dev/null 2>&1 || { echo "error: python3 is required" >&2; exit 2; }

echo "=== Keystone Health Omnipotent Driver ==="
echo "Repo root: $REPO_ROOT"

if [ "$SKIP_MANIFEST" -eq 0 ] && [ -f "scripts/verify_manifest.py" ]; then
  echo
  echo "== Manifest Verification =="
  python3 scripts/verify_manifest.py .
fi

if [ "$SKIP_TESTS" -eq 0 ]; then
  echo
  echo "== Python Audit & Security Tests =="
  if [ "$FULL_SUITE" -eq 1 ]; then
    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests -v
  else
    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest \
      tests/test_config_and_intake.py \
      tests/test_sanitizer.py \
      tests/test_rules.py \
      tests/test_engine_and_templates.py \
      tests/test_text_security.py \
      tests/test_strategic_and_telemetry.py \
      tests/test_blackbox_and_reference.py \
      tests/test_web_api.py -v
  fi
fi

# Pass domain filters positionally to Python
# shellcheck disable=SC2086
set -- $DOMAIN_FILTERS
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 - "$@" << 'PY'
import json
import sys
from pathlib import Path

from med_audit.blackbox import parse_forensic_documents, reconstruct_timeline
from med_audit.engine import ForensicAuditEngine, format_report_markdown
from med_audit.intake import parse_json_claims
from med_audit.reference_data import load_all_reference_data, rating_area_for_county
from med_audit.registry import default_registry
from med_audit.templates import TEMPLATE_CATALOG

filters = [arg.lower() for arg in sys.argv[1:]]

print()
print("== Capability Map (9 Registered Rule Handlers) ==" if not filters else f"== Capability Map (Filtered: {', '.join(filters)}) ==")
for rule in default_registry.list_rules():
    hay = f"{rule.rule_id} {rule.category} {rule.description}".lower()
    if filters and not any(f in hay for f in filters):
        continue
    print(f"  - [{rule.order:02d}] {rule.rule_id} ({rule.category})")
    print(f"        {rule.description}")

print()
print("== Dispute Notice Templates (A-1 .. E) ==")
for tid, meta in TEMPLATE_CATALOG.items():
    print(f"  - {tid}: {meta.title}")
    print(f"        Statutes: {meta.statutes} | Recipient: {meta.target_recipient}")

ref = load_all_reference_data()
areas = ref.get("pa_rating_areas", {}).get("rating_areas", {})
county_count = sum(len(v.get("counties", [])) for v in areas.values())
cpt_count = len(ref.get("mpfs_benchmarks", {}).get("codes", {}))
carc_count = len(ref.get("carc_rarc", {}).get("carc_codes", {}))
res_obj = ref.get("regulatory_resources", {})
portal_count = len(res_obj.get("pennsylvania_resources", [])) + len(res_obj.get("federal_resources", []))

print()
print("== Bundled Real-World Reference Data ==")
print(f"  - PA ACA Rating Areas: {len(areas)} areas covering {county_count} PA counties")
print(f"  - MPFS CPT Benchmarks: {cpt_count} common codes")
print(f"  - X12 835 CARC Reference Entries: {carc_count}")
print(f"  - PA & Federal Oversight Portals: {portal_count}")

print()
print("== Flagship Demo 1: County FIPS & Fallback Lookup ==")
print("  - FIPS 42071 ->", json.dumps(rating_area_for_county("42071")))
print("  - UnknownCounty ->", json.dumps(rating_area_for_county("UnknownCounty")))

print()
print("== Flagship Demo 2: Sample Forensic Audit (Markdown) ==")
sample_path = Path("data/sample_cases.json")
if sample_path.is_file():
    claims = parse_json_claims(sample_path.read_text(encoding="utf-8"))
    engine = ForensicAuditEngine()
    report, _ = engine.audit(claims[0])
    print(format_report_markdown(report))

print("== Flagship Demo 3: Project BLACKBOX Reconstruction ==")
bb_docs = parse_forensic_documents([
    {"doc_id": "D1", "doc_type": "bill", "event_date": "2026-10-01", "stated_balance": "1000.00", "qpa_disclosed": False},
    {"doc_id": "D2", "doc_type": "payment_record", "event_date": "2026-10-10", "payment_amount": "200.00"},
    {"doc_id": "D3", "doc_type": "collection_notice", "event_date": "2026-10-25", "stated_balance": "1000.00", "carc_code": "PR-204"},
])
bb_report = reconstruct_timeline("DEMO-BB-01", bb_docs)
print(json.dumps(bb_report.to_dict(), indent=2))
PY

echo
echo "== Quick-Start Commands =="
echo "  Web App : python3 run_app.py --port 8765"
echo "  CLI Audit: python3 run_app.py --cli data/sample_cases.json --format markdown"
echo "  BLACKBOX : python3 run_app.py --blackbox <timeline.json>"

if [ "$START_WEB" -eq 1 ]; then
  echo
  echo "Starting Keystone Health Web App on http://127.0.0.1:8765 ..."
  exec python3 run_app.py --port 8765
fi
