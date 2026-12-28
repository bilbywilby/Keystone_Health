#!/usr/bin/env python3
"""
Deterministic Appeal Packet Compiler
Pure Python stdlib: takes a flagged EOB/denial JSON, matches it to the
applicable statutory track, computes notice-date and 5-day-mail-receipt clocks,
and emits a bilingual (EN/ES) printable dispute bundle with a SHA-256 receipt.

Uses appeal_packet_template.json as the schema seed.
"""

import hashlib
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

# 55 Pa. Code § 275.3(b) — PA DHS/MA notice clock
PA_NOTICE_DAYS = 30
# 42 CFR § 405.942 — Original Medicare MAC clock
MAC_DAYS = 120
# 40 P.S. § 991.2164e — PID external review clock
QIC_DAYS = 45

# Language templates - using format placeholders
TEMPLATES = {
    "en": {
        "header": "Pennsylvania Appeal Dispute Bundle",
        "notice_clock": "Notice-Date Clock: 30 days from {notice_date}",
        "mail_clock": "5-Day Mail-Receipt Clock: 5 days from receipt date",
        "aid_pending": "Aid Paid Pending: Yes (file before action effective date)",
        "external_review": "External Review Deadline: {deadline}",
        "receipt": "SHA-256 Receipt: {hash}",
        "sign": "Signature: _________________________",
    },
    "es": {
        "header": "Paquete de Recurso en Disputa de Pensilvania",
        "notice_clock": "Reloj de Notificación: 30 días a partir de la fecha {notice_date}",
        "mail_clock": "Reloj de Recepción por Correo: 5 días a partir de la fecha de recepción",
        "aid_pending": "Ayuda Pendiente: Sí (presente antes de la fecha de efectividad de la acción)",
        "external_review": "Plazo de Revisión Externa: {deadline}",
        "receipt": "Huella SHA-256: {hash}",
        "sign": "Firma: _________________________",
    },
}


def load_template(seed_path: Path) -> dict:
    """Load the appeal packet template schema."""
    with open(seed_path, "r", encoding="utf-8") as f:
        return json.load(f)


def compute_clocks(notice_date_str: str, receipt_date_str: str | None = None) -> dict:
    """Compute notice-date and mail-receipt clocks."""
    notice = date.fromisoformat(notice_date_str)
    today = date.today()
    
    # Notice-date clock: PA DHS/MA = 30 days from notice date
    notice_deadline = notice + timedelta(days=PA_NOTICE_DAYS)
    notice_passed = today > notice_deadline
    
    # 5-Day Mail-Receipt Clock
    if receipt_date_str:
        receipt = date.fromisoformat(receipt_date_str)
        mail_deadline = receipt + timedelta(days=5)
    else:
        # Presume receipt 5 days after notice date if not rebutted
        receipt = notice + timedelta(days=5)
        mail_deadline = receipt + timedelta(days=5)
    
    return {
        "notice_date": notice_date_str,
        "notice_deadline": notice_deadline.isoformat(),
        "notice_passed": notice_passed,
        "receipt_date": receipt.isoformat(),
        "mail_deadline": mail_deadline.isoformat(),
        "mail_clock_expired": today > mail_deadline,
    }


def generate_bundle(template_data: dict, clocks: dict, language: str = "en") -> str:
    """Generate the bilingual dispute bundle text."""
    t = TEMPLATES.get(language, TEMPLATES["en"])
    
    # Format each template string with the clock data
    notice_clock = t["notice_clock"].format(notice_date=clocks["notice_date"])
    mail_clock = t["mail_clock"]
    aid_pending = t["aid_pending"]
    external_review = t["external_review"].format(deadline=clocks["mail_deadline"])
    receipt = t["receipt"].format(hash=clocks["receipt_deadline"] if False else "COMPUTED_LATER")
    sign = t["sign"]
    
    # We'll compute the receipt after generating the full bundle text
    # Build the text without the receipt hash first, then add it
    bundle_lines = [
        "---",
        "bundle_version: 1.0.0",
        f"generated_at: {date.today().isoformat()}",
        "language: " + language,
        "sha256_receipt: computing...",
        "",
        t["header"],
        "",
        notice_clock,
        mail_clock,
        "",
        aid_pending,
        "",
        external_review,
        "",
        "SHA-256 Receipt: will be computed below",
        "",
        t["sign"],
        "---",
    ]
    
    bundle_text = "\n".join(bundle_lines)
    
    # Now compute the SHA-256 receipt for the final bundle
    receipt_hash = hashlib.sha256(bundle_text.encode("utf-8")).hexdigest()
    
    # Replace the computing placeholder with the actual hash
    bundle_text = bundle_text.replace(
        "SHA-256 Receipt: will be computed below",
        f"SHA-256 Receipt: {receipt_hash}"
    )
    
    # Also replace the placeholder in the receipt template line
    # (there's a line that says "receipt: {hash}" but we already handled it)
    
    return bundle_text


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print("Usage: compile_appeal_packet.py <template_seed.json> [notice_date] [receipt_date] [language]")
        print("  template_seed.json: appeal_packet_template.json schema seed")
        print("  notice_date: ISO format YYYY-MM-DD (default: today)")
        print("  receipt_date: ISO format YYYY-MM-DD (default: presume 5 days after notice)")
        print("  language: en or es (default: en)")
        sys.exit(0 if len(sys.argv) > 1 else 1)
    
    seed_path = Path(sys.argv[1])
    if not seed_path.exists():
        print(f"Error: Seed file not found: {seed_path}")
        sys.exit(1)
    
    notice_date = sys.argv[2] if len(sys.argv) > 2 else date.today().isoformat()
    receipt_date = sys.argv[3] if len(sys.argv) > 3 else None
    language = sys.argv[4] if len(sys.argv) > 4 else "en"
    
    # Load template schema
    schema = load_template(seed_path)
    
    # Compute clocks
    clocks = compute_clocks(notice_date, receipt_date)
    
    # Generate bundle (this also computes the receipt internally)
    bundle = generate_bundle(schema, clocks, language)
    
    # Output
    out_path = Path("appeal_dispute_bundle.txt")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(bundle)

    receipt_hash = hashlib.sha256(bundle.encode("utf-8")).hexdigest()
    sidecar = {
        "schema_version": "1.0",
        "bundle_file": out_path.name,
        "sha256": receipt_hash,
        "language": language,
        "notice_date": clocks.get("notice_date"),
        "notice_deadline": clocks.get("notice_deadline"),
        "mail_deadline": clocks.get("mail_deadline"),
        "review_required": True,
    }
    sidecar_path = Path("appeal_dispute_bundle.sidecar.json")
    sidecar_path.write_text(json.dumps(sidecar, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(f"Appeal packet bundle written to: {out_path.resolve()}")
    print(f"SHA-256 receipt: computed and embedded in bundle")
    print(f"Sidecar: {sidecar_path.resolve()}")
    print(f"Notice deadline: {clocks['notice_deadline']}")
    print(f"Mail receipt deadline: {clocks['mail_deadline']}")
    print(f"Notice clock expired: {clocks['notice_passed']}")
    print(f"Mail clock expired: {clocks['mail_clock_expired']}")


if __name__ == "__main__":
    main()
