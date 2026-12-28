"""Bilingual EN/ES dispute letter compiler with UNVERIFIED placeholders (stdlib‑only)."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any, Dict, List


PLACEHOLDER = "__UNVERIFIED__"


def compile_dispute_letter(
    patient_name: str,
    dob: date,
    service_dates: list[tuple[str, str]],
    charges: list[float],
    provider: str,
    language: str = "en",
) -> Dict[str, Any]:
    """Return a dict ready to be rendered into a PDF/HTML dispute letter."""
    if language not in ("en", "es"):
        language = "en"

    # Bilingual placeholders
    if language == "es":
        intro = f"Estimado/a {patient_name}, le presentamos la disputa de los siguientes cargos:"
        closing = "Atentamente,"
    else:
        intro = f"Dear {patient_name}, please find below the dispute of the following charges:"
        closing = "Sincerely,"

    body_lines: List[str] = []
    for idx, (svc, dt) in enumerate(service_dates, start=1):
        body_lines.append(
            f"{idx}. {svc} on {dt}: ${charges[idx-1]:.2f} ({{PLACEHOLDER}})"
        )

    return {
        "patient_name": patient_name,
        "dob": dob.isoformat(),
        "provider": provider,
        "language": language,
        "intro": intro,
        "body": body_lines,
        "closing": closing,
        "generated_at": date.today().isoformat(),
    }


def load_template(path: str) -> str:
    """Load a plain‑text template; UNVERIFIED placeholders remain as‑is."""
    return Path(path).read_text(encoding="utf-8")