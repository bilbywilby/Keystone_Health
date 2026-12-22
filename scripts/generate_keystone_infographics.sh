#!/data/data/com.termux/files/usr/bin/sh
set -euo pipefail
umask 077

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd -P)"
OUT_DIR="${REPO_ROOT}/docs/infographics"
TMP_BASE="${TMPDIR:-${PREFIX:-/data/data/com.termux/files/usr}/tmp}"

mkdir -p -m 0700 "${TMP_BASE}" "${OUT_DIR}"
STAGE_DIR="$(mktemp -d "${TMP_BASE}/keystone_svg_stage.XXXXXX")"
chmod 0700 "${STAGE_DIR}"

cleanup() {
    rm -rf -- "${STAGE_DIR}"
}
trap cleanup EXIT INT TERM

if [ -L "${OUT_DIR}" ]; then
    echo "Refusing symlink output directory: ${OUT_DIR}" >&2
    exit 1
fi
chmod 0700 "${OUT_DIR}"

python3 - "${STAGE_DIR}" "${OUT_DIR}" << 'PYEOF'
import os
import pathlib
import sys
import tempfile
from typing import Sequence
from xml.sax.saxutils import escape

WIDTH = 1920
HEIGHT = 1080


def esc(value: str) -> str:
    return escape(value, {"'": "&apos;", '"': "&quot;"})


def frame_open(title: str, subtitle: str, badge: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}" role="img" aria-labelledby="doc-title doc-desc">
  <title id="doc-title">{esc(title)}</title>
  <desc id="doc-desc">{esc(subtitle)}</desc>
  <defs>
    <linearGradient id="canvas-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#090d16" />
      <stop offset="60%" stop-color="#0f172a" />
      <stop offset="100%" stop-color="#111827" />
    </linearGradient>
    <linearGradient id="top-band" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#1d4ed8" stop-opacity="0.38" />
      <stop offset="50%" stop-color="#0d9488" stop-opacity="0.26" />
      <stop offset="100%" stop-color="#b45309" stop-opacity="0.28" />
    </linearGradient>
    <pattern id="grid-40" width="40" height="40" patternUnits="userSpaceOnUse">
      <path d="M 40 0 L 0 0 0 40" fill="none" stroke="#1e293b" stroke-width="1" stroke-opacity="0.45" />
    </pattern>
    <pattern id="grid-200" width="200" height="200" patternUnits="userSpaceOnUse">
      <rect width="200" height="200" fill="url(#grid-40)" />
      <path d="M 200 0 L 0 0 0 200" fill="none" stroke="#334155" stroke-width="1.2" stroke-opacity="0.5" />
    </pattern>
    <filter id="box-shadow" x="-6%" y="-6%" width="114%" height="118%">
      <feDropShadow dx="0" dy="6" stdDeviation="8" flood-color="#020617" flood-opacity="0.5" />
    </filter>
    <marker id="arrow" viewBox="0 0 12 12" refX="10" refY="6" markerWidth="9" markerHeight="9" orient="auto-start-reverse">
      <path d="M 1 2 L 10 6 L 1 10 z" fill="#94a3b8" />
    </marker>
  </defs>

  <rect width="{WIDTH}" height="{HEIGHT}" fill="url(#canvas-bg)" />
  <rect x="0" y="112" width="{WIDTH}" height="912" fill="url(#grid-200)" />

  <rect x="0" y="0" width="{WIDTH}" height="112" fill="#0b1120" />
  <rect x="0" y="0" width="{WIDTH}" height="112" fill="url(#top-band)" />
  <line x1="0" y1="112" x2="{WIDTH}" y2="112" stroke="#334155" stroke-width="2" />

  <text x="56" y="50" fill="#f8fafc" font-family="DejaVu Sans, Arial, sans-serif" font-size="30" font-weight="700">{esc(title)}</text>
  <text x="56" y="84" fill="#94a3b8" font-family="DejaVu Sans, Arial, sans-serif" font-size="17">{esc(subtitle)}</text>

  <rect x="1516" y="33" width="348" height="44" rx="22" fill="#1e293b" stroke="#38bdf8" stroke-width="1.5" />
  <text x="1690" y="61" text-anchor="middle" fill="#e0f2fe" font-family="DejaVu Sans, Arial, sans-serif" font-size="15" font-weight="700">{esc(badge)}</text>
"""


def frame_close(footer_text: str) -> str:
    return f"""  <line x1="0" y1="1024" x2="{WIDTH}" y2="1024" stroke="#334155" stroke-width="2" />
  <rect x="0" y="1025" width="{WIDTH}" height="55" fill="#090d16" />
  <text x="56" y="1058" fill="#94a3b8" font-family="DejaVu Sans, Arial, sans-serif" font-size="15">{esc(footer_text)}</text>
  <text x="1864" y="1058" text-anchor="end" fill="#64748b" font-family="DejaVu Sans, Arial, sans-serif" font-size="15" font-weight="700">1920x1080 SVG</text>
</svg>
"""


def card(x: int, y: int, w: int, h: int, title: str, bullets: Sequence[str], accent: str) -> str:
    out = [
        '  <g filter="url(#box-shadow)">',
        f'    <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#111827" stroke="#334155" stroke-width="1.5" />',
        f'    <rect x="{x}" y="{y}" width="8" height="{h}" rx="4" fill="{accent}" />',
        f'    <text x="{x + 24}" y="{y + 36}" fill="#f8fafc" font-family="DejaVu Sans, Arial, sans-serif" font-size="20" font-weight="700">{esc(title)}</text>',
    ]
    cy = y + 68
    for item in bullets:
        if cy + 16 > y + h - 8:
            break
        out.append(
            f'    <text x="{x + 24}" y="{cy}" fill="#cbd5e1" font-family="DejaVu Sans, Arial, sans-serif" font-size="15">{esc(item)}</text>'
        )
        cy += 24
    out.append("  </g>")
    return "\n".join(out)


def render_mind_map() -> str:
    cx, cy = 960, 568
    cards = [
        card(56, 152, 560, 210, "Statutory & Regulatory Rules", [
            "• No Surprises Act (45 CFR 149) & Good Faith Estimates",
            "• PA SB 1071 outpatient caps & Act 252-2023 rules",
            "• PA SOL 42 Pa.C.S. 5525(a), FDCPA Reg F, FCEUA",
        ], "#38bdf8"),
        card(56, 776, 560, 214, "Fee Schedules & Valuation", [
            "• Medicare Physician Fee Schedule (MPFS) FMV baseline",
            "• PA PY2027 rating areas (RA1-RA9) GPCI multipliers",
            "• NCCI PTP edits, CARC codes & overturn analytics",
            "• IRC 501(r) billing & financial assistance checks",
        ], "#2dd4bf"),
        card(1304, 152, 560, 210, "Patient & Dispute Workflows", [
            "• EOB, itemized bill & EOC/SBC coverage comparison",
            "• Verification of Benefits (VoB) & benefit bunching",
            "• Appeal packets, PPDR ($400 threshold) & IDR prep",
        ], "#fbbf24"),
        card(1304, 776, 560, 214, "Runtime & Integrity Controls", [
            "• Pure Python stdlib engine & exact Decimal math",
            "• HMAC-SHA256 PII scrubbing & hash-chain ledgers",
            "• Zero-permission Android app & SHA-256 manifests",
            "• Reproducible offline outputs & audit verification",
        ], "#a78bfa"),
    ]
    connectors = [
        '<path d="M 842 505 C 720 420, 660 290, 616 257" fill="none" stroke="#38bdf8" stroke-width="3" marker-end="url(#arrow)" />',
        '<path d="M 842 630 C 720 715, 660 845, 616 883" fill="none" stroke="#2dd4bf" stroke-width="3" marker-end="url(#arrow)" />',
        '<path d="M 1078 505 C 1200 420, 1260 290, 1304 257" fill="none" stroke="#fbbf24" stroke-width="3" marker-end="url(#arrow)" />',
        '<path d="M 1078 630 C 1200 715, 1260 845, 1304 883" fill="none" stroke="#a78bfa" stroke-width="3" marker-end="url(#arrow)" />',
    ]
    hub = f"""  <g filter="url(#box-shadow)">
    <circle cx="{cx}" cy="{cy}" r="146" fill="#0b1120" stroke="#38bdf8" stroke-width="6" />
    <text x="{cx}" y="{cy - 18}" text-anchor="middle" fill="#f8fafc" font-family="DejaVu Sans, Arial, sans-serif" font-size="24" font-weight="700">KEYSTONE HEALTH</text>
    <text x="{cx}" y="{cy + 16}" text-anchor="middle" fill="#2dd4bf" font-family="DejaVu Sans, Arial, sans-serif" font-size="18" font-weight="700">DOMAIN MIND MAP</text>
    <text x="{cx}" y="{cy + 48}" text-anchor="middle" fill="#94a3b8" font-family="DejaVu Sans, Arial, sans-serif" font-size="14">PA Claims &amp; Rate Audit</text>
  </g>
"""
    return (
        frame_open(
            "Keystone Health — System Mind Map",
            "Core statutory rules, fee schedules, patient dispute kits, and zero-permission integrity controls",
            "MIND MAP • 0600 VECTOR",
        )
        + "\n  ".join(connectors)
        + "\n"
        + "\n".join(cards)
        + "\n"
        + hub
        + frame_close("docs/infographics/keystone-mind-map.svg")
    )


def render_components() -> str:
    tiers = [
        (150, "#38bdf8", [
            ("Source Parsers", ["• Bills, EOBs, CARC & remarks", "• PY2027 PA filings & SBC terms"]),
            ("PII Scrubber", ["• HMAC-SHA256 pseudonymization", "• Redacts identifiers pre-export"]),
            ("Canonical Model", ["• Typed lines & Decimal amounts", "• RA1-RA9 & NCCI PTP bindings"]),
        ]),
        (430, "#2dd4bf", [
            ("Statutory Engine", ["• NSA/GFE, PA SB 1071 & 501(r)", "• SOL & FDCPA rule evaluation"]),
            ("FMV & Variance", ["• MPFS fair-market comparison", "• Cost-share & edit discrepancies"]),
            ("Hash-Chain Ledger", ["• Append-only JSONL audit log", "• Chained entry integrity proofs"]),
        ]),
        (710, "#a78bfa", [
            ("Reports & Kits", ["• HTML reports, appeals & IDR", "• VoB & KH patient form sets"]),
            ("Client Interfaces", ["• Zero-permission Android UI", "• Deterministic CLI workflows"]),
            ("Manifest Gate", ["• SHA-256 checksums & checks", "• Reproducible artifact release"]),
        ]),
    ]
    xs = [56, 668, 1280]
    w, h = 584, 185
    parts = [
        frame_open(
            "Keystone Health — Component Architecture",
            "Data ingestion, privacy scrubbing, rule evaluation, hash-chained ledgers, and verifiable outputs",
            "COMPONENTS • 0600 VECTOR",
        )
    ]
    for y, accent, items in tiers:
        for idx, (ctitle, cbullets) in enumerate(items):
            parts.append(card(xs[idx], y, w, h, ctitle, cbullets, accent))
            if idx < len(items) - 1:
                parts.append(
                    f'  <line x1="{xs[idx] + w}" y1="{y + h / 2}" x2="{xs[idx + 1]}" y2="{y + h / 2}" stroke="#94a3b8" stroke-width="2.5" marker-end="url(#arrow)" />'
                )
        if y < 710:
            for x_pos in xs:
                parts.append(
                    f'  <line x1="{x_pos + w / 2}" y1="{y + h}" x2="{x_pos + w / 2}" y2="{y + 280}" stroke="#64748b" stroke-width="2.5" marker-end="url(#arrow)" />'
                )
    parts.append(frame_close("docs/infographics/keystone-components.svg"))
    return "\n".join(parts)


def render_audit_flow() -> str:
    steps = [
        (56, 165, "01 • Ingest Inputs", ["• Load EOB, bill & plan data", "• Attach PA rates & NCCI edits"], "#38bdf8"),
        (686, 165, "02 • Scrub & Normalize", ["• HMAC-SHA256 PII scrubbing", "• Decimal line normalization"], "#2dd4bf"),
        (1316, 165, "03 • Apply Rules", ["• Check NSA, SB 1071 & 501(r)", "• Flag edits & cost-share gaps"], "#fbbf24"),
        (1316, 645, "04 • Score Variance", ["• Compare vs. MPFS FMV", "• Quantify dispute amounts"], "#f97316"),
        (686, 645, "05 • Chain Ledger", ["• Append JSONL audit record", "• Link prior hash digest"], "#a78bfa"),
        (56, 645, "06 • Export & Verify", ["• Generate appeal/IDR/report", "• Validate SHA-256 manifest"], "#34d399"),
    ]
    w, h = 548, 240
    parts = [
        frame_open(
            "Keystone Health — Six-Stage Audit Flow",
            "Sequential workflow from raw intake and scrubbing through variance scoring, ledger chaining, and export",
            "AUDIT FLOW • 0600 VECTOR",
        )
    ]
    for x, y, title, bullets, accent in steps:
        parts.append(card(x, y, w, h, title, bullets, accent))
    parts.extend([
        '  <line x1="604" y1="285" x2="686" y2="285" stroke="#94a3b8" stroke-width="3" marker-end="url(#arrow)" />',
        '  <line x1="1234" y1="285" x2="1316" y2="285" stroke="#94a3b8" stroke-width="3" marker-end="url(#arrow)" />',
        '  <line x1="1590" y1="405" x2="1590" y2="645" stroke="#94a3b8" stroke-width="3" marker-end="url(#arrow)" />',
        '  <line x1="1316" y1="765" x2="1234" y2="765" stroke="#94a3b8" stroke-width="3" marker-end="url(#arrow)" />',
        '  <line x1="686" y1="765" x2="604" y2="765" stroke="#94a3b8" stroke-width="3" marker-end="url(#arrow)" />',
    ])
    parts.append(frame_close("docs/infographics/keystone-audit-flow.svg"))
    return "\n".join(parts)


def write_idempotent_0600(target: pathlib.Path, content: str, stage_dir: pathlib.Path) -> str:
    if target.is_symlink():
        raise RuntimeError(f"Refusing symlink target: {target}")

    payload = content.encode("utf-8")
    if target.is_file():
        existing = target.read_bytes()
        if existing == payload:
            os.chmod(target, 0o600)
            return "unchanged"

    fd, tmp_path = tempfile.mkstemp(prefix=".tmp_", suffix=".svg", dir=str(stage_dir))
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_path, 0o600)
        os.replace(tmp_path, target)
        os.chmod(target, 0o600)
    except Exception:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise

    return "updated" if target.exists() else "created"


def main(argv: Sequence[str]) -> int:
    stage_dir = pathlib.Path(argv[1]).resolve()
    out_dir = pathlib.Path(argv[2]).resolve()

    targets = (
        ("keystone-mind-map.svg", render_mind_map()),
        ("keystone-components.svg", render_components()),
        ("keystone-audit-flow.svg", render_audit_flow()),
    )

    for filename, svg_markup in targets:
        dest = out_dir / filename
        status = write_idempotent_0600(dest, svg_markup, stage_dir)
        print(f"{status}: {dest}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
PYEOF

chmod 0600 \
  "${SCRIPT_DIR}/generate_keystone_infographics.sh" \
  "${OUT_DIR}/keystone-mind-map.svg" \
  "${OUT_DIR}/keystone-components.svg" \
  "${OUT_DIR}/keystone-audit-flow.svg"
