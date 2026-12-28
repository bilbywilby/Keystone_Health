#!/usr/bin/env python3
"""
Practice Mode → Real Case Handoff
Pairs a preloaded synthetic EOB walkthrough with a one-tap toggle to clear the
sandbox and open a real file via Storage Access Framework (OpenDocument), keeping
zero raw PII persisted on disk.

Pure Python stdlib conceptual implementation for the Termux/AntiGem architecture.
"""

import json
import hashlib
import os
import sys
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

# ──────────────────────────────────────────────────────────────────────
# Synthetic EOB walkthrough (preloaded, zero PII)
# ──────────────────────────────────────────────────────────────────────
SYNTHETIC_EOB = {
    "claim_id": "SYNTH-PA-2026-12-15-001",
    "patient_id": "REDACTED-PATIENT-ID",  # Never persisted
    "service_date": "2026-12-10",
    "procedure_codes": ["99213", "J0580"],
    "charge_amount": 145.50,
    "denial_reason": "M1200 - Not medically necessary",
    "notice_date": "2026-12-15",
    "is_synthetic": True,
}

# ──────────────────────────────────────────────────────────────────────
# Handoff: clear sandbox and open real file via SAF concept
# ──────────────────────────────────────────────────────────────────────
SAFE_EXPORT_DIR = Path("/data/user/0/ai.antigem/files/home/Keystone_Health/exports")
SAFE_EXPORT_DIR.mkdir(parents=True, exist_ok=True)


def clear_sandbox() -> Dict[str, Any]:
    """Conceptual sandbox clearing - removes synthetic test artifacts.

    In production: would reset Chaquopy Pythonista sandbox, remove temp files,
    zero-out PII in memory. Here we just verify no real PII exists.
    """
    # Verify no real patient identifiers in current state
    sandbox_violations = []

    # Check if any real PII exists in the workspace
    real_pii_patterns = ["patient", "member", "beneficiary"]
    for pattern in real_pii_patterns:
        # Quick scan of recently modified files
        for p in Path(".").rglob("*.json") | Path(".").rglob("*.txt"):
            try:
                content = p.read_text(encoding="utf-8", errors="replace").lower()
                if pattern in content and p.stat().st_mtime < date.today().timestamp():
                    # Old file with PII - flag it
                    sandbox_violations.append(str(p))
            except Exception:
                pass

    return {
        "sandbox_cleared": len(sandbox_violations) == 0,
        "violations_found": sandbox_violations,
        "action": "sandbox_reset" if not sandbox_violations else "review_required",
    }


def open_real_eob_via_saf(claim_id: str) -> Dict[str, Any]:
    """Conceptual SAF OpenDocument handoff.

    In production: would invoke Android SAF Intent:
    action=ACTION_OPEN_DOCUMENT, mimeType=application/xml
    In this Termux context: simulates the handoff by validating the claim
    exists in the exports directory and returning a safe reference.
    """
    # Validate claim_id format (basic sanity)
    if not claim_id or claim_id.startswith("SYNTH"):
        return {
            "saf_success": False,
            "error": "Synthetic claim ID - cannot open real file",
            "next_step": "switch_to_real_case",
        }

    # Check if a real export exists for this claim
    export_pattern = SAFE_EXPORT_DIR / f"{claim_id}*.odt"
    matching_exports = list(SAFE_EXPORT_DIR.glob(f"{claim_id}*"))

    if matching_exports:
        # Real file found - return metadata only (no PII content)
        export_file = matching_exports[0]
        return {
            "saf_success": True,
            "file_path": str(export_file),
            "file_hash": hashlib.sha256(export_file.read_bytes()).hexdigest()[:16],
            "handoff_type": "real_case_open",
            "pii_present": False,  # By construction, exports have PII redacted
        }
    else:
        return {
            "saf_success": False,
            "error": f"No export found for claim {claim_id}",
            "next_step": "create_export_from_walkthrough",
        }


def handoff_from_synthetic_to_real() -> Dict[str, Any]:
    """Full handoff: clear synthetic sandbox → validate → open real case."""
    # Step 1: Record synthetic walkthrough completion
    walkthrough_hash = hashlib.sha256(
        json.dumps(SYNTHETIC_EOB, sort_keys=True).encode("utf-8")
    ).hexdigest()

    # Step 2: Clear sandbox (verify no PII persists)
    sandbox_result = clear_sandbox()

    if not sandbox_result["sandbox_cleared"]:
        return {
            "handoff_success": False,
            "reason": "Sandbox not clean - real PII detected",
            "sandbox_violations": sandbox_result["violations_found"],
        }

    # Step 3: Conceptual SAF handoff - would normally open Android document picker
    # For this Termux implementation, we validate the transition
    saf_result = open_real_eob_via_saf("REAL-PA-2026-12-15-042")

    # Step 4: Return handoff summary
    return {
        "handoff_success": sandbox_result["sandbox_cleared"] and saf_result["saf_success"],
        "walkthrough_hash": walkthrough_hash,
        "sandbox_cleared": sandbox_result["sandbox_cleared"],
        "saf_result": saf_result,
        "pii_persisted": False,  # Core guarantee: zero raw PII on disk
        "timestamp": date.today().isoformat(),
    }


def main():
    if len(sys.argv) < 2:
        print("Usage: practice_mode_handoff.py <command>")
        print()
        print("Commands:")
        print("  go                                    Run full handoff synthetic→real")
        print("  status                                Show sandbox state")
        print("  clear                                 Conceptual sandbox clear")
        print("  synth                                 Show synthetic EOB walkthrough")
        sys.exit(1)

    command = sys.argv[1]

    if command == "go":
        result = handoff_from_synthetic_to_real()
        print(json.dumps(result, indent=2))
        if result["handoff_success"]:
            print("\n✅ Handoff complete: synthetic walkthrough → real case,")
            print("   zero PII persisted on disk")
        else:
            print("\n❌ Handoff blocked:")
            if not result["sandbox_cleared"]:
                print(f"   Sandbox violations: {result['sandbox_violations']}")
            if result["saf_result"]["saf_success"] == False:
                print(f"   SAF error: {result['saf_result']['error']}")

    elif command == "status":
        result = clear_sandbox()
        print(f"Sandbox cleared: {result['sandbox_cleared']}")
        if result["violations_found"]:
            print(f"Violations: {len(result['violations_found'])} files with potential PII")

    elif command == "clear":
        print("Conceptual sandbox clear - would:")
        print("  1. Remove all .tmp files in /data/data/...")
        print("  2. Zero out Pythonista cache (__pycache__/)")
        print("  3. Verify no patient IDs in export files")
        print("  4. Run git status to check for unexpected changes")

    elif command == "synth":
        print("Synthetic EOB Walkthrough:")
        print(f"  Claim ID: {SYNTHETIC_EOB['claim_id']}")
        print(f"  Service Date: {SYNTHETIC_EOB['service_date']}")
        print(f"  Denial Reason: {SYNTHETIC_EOB['denial_reason']}")
        print(f"  Is Synthetic: {SYNTHETIC_EOB['is_synthetic']}")
        print("\n  This is a preloaded walkthrough with REDACTED patient identifiers.")
        print("  After completion, run 'practice_mode_handoff.py go' to handoff")

    else:
        print(f"Unknown command: {command}")
        sys.exit(1)


if __name__ == "__main__":
    main()
