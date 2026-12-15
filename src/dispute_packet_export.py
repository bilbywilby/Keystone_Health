#!/usr/bin/env python3
"""Auto-export a per-claim dispute packet from audit JSON.

Takes structured audit output (as produced by ``audit_report_cli --format json``)
and writes a deterministic, PII-free packet directory per claim:

    <out>/<claim_id>/
      manifest.json      - packet manifest (files + sha256 + metadata)
      summary.json       - machine-readable claim summary/findings
      report.md          - human-readable claim report
      checklist.md       - dispute-document checklist

Atomic writes (tempfile + fsync + os.replace), 0700 dirs / 0600 files.
No raw PII is emitted; inputs are expected to already be tokenized/redacted.

Technical tooling, not legal advice.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import tempfile
from datetime import date
from pathlib import Path
from typing import Any, Sequence

__all__ = [
    "PacketExportError",
    "assemble_evidence_packet",
    "audit_finding_to_packet_dict",
    "build_claim_packet",
    "recompute_evidence_packet_digest",
    "render_claim_markdown",
    "verify_evidence_packet",
    "write_dispute_packet",
    "main",
]


class PacketExportError(ValueError):
    """Raised when packet input/export is invalid."""


def _enforce_dir_mode_0700(path: Path) -> None:
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if os.name == "posix":
        os.chmod(path, stat.S_IRWXU)


def _enforce_file_mode_0600(path: Path, fd: int | None = None) -> None:
    mode = stat.S_IRUSR | stat.S_IWUSR
    if os.name == "posix":
        if fd is not None:
            os.fchmod(fd, mode)
        os.chmod(path, mode)


def _fsync_parent_directory(directory: Path) -> None:
    if os.name != "posix":
        return
    try:
        dir_fd = os.open(str(directory), os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(dir_fd)
    except OSError:
        pass
    finally:
        try:
            os.close(dir_fd)
        except OSError:
            pass


def _atomic_write_bytes(target: Path, data: bytes, *, force: bool = False) -> None:
    parent = target.parent
    _enforce_dir_mode_0700(parent)
    if target.exists() and not force:
        raise PacketExportError(f"Refusing to overwrite existing file: {target}")
    fd, tmp_name = tempfile.mkstemp(dir=str(parent), prefix=".tmp_")
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        _enforce_file_mode_0600(tmp, fd=None)
        os.replace(str(tmp), str(target))
        _enforce_file_mode_0600(target)
        _fsync_parent_directory(parent)
    except Exception:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass
        raise


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _json_bytes(obj: Any) -> bytes:
    return (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def _safe_claim_id(claim: dict[str, Any]) -> str:
    raw = str(claim.get("claim_id") or claim.get("id") or "claim").strip()
    safe = "".join(ch if (ch.isalnum() or ch in "-_.") else "_" for ch in raw).strip("_")
    return safe or "claim"


def _findings(claim: dict[str, Any]) -> list[dict[str, Any]]:
    findings = claim.get("findings") or claim.get("violations") or []
    return [f for f in findings if isinstance(f, dict)]


def _severity_rank(sev: str) -> int:
    return {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "INFO": 4}.get(str(sev).upper(), 9)


def audit_finding_to_packet_dict(finding: Any) -> dict[str, Any]:
    """Map an AuditFinding (or dict-like finding) to the packet finding shape.

    Relocated from audit_report_cli (second-caller/absorption trigger). Handles
    real AuditFinding attributes (summary/statute/template_code) and dict inputs.
    """
    if isinstance(finding, dict):
        rule_id = finding.get("rule_id") or finding.get("code") or "UNKNOWN_RULE"
        severity = finding.get("severity")
        severity = severity.value if hasattr(severity, "value") else str(severity or "INFO")
        message = finding.get("summary") or finding.get("message") or finding.get("description") or ""
        citation = finding.get("statute") or finding.get("citation") or ""
        template = finding.get("template_code")
        template = template.value if hasattr(template, "value") else template
        return {
            "rule_id": str(rule_id),
            "severity": severity,
            "message": str(message),
            "citation": str(citation),
            "template_code": template,
        }

    severity = getattr(finding, "severity", "INFO")
    severity = severity.value if hasattr(severity, "value") else str(severity)
    template = getattr(finding, "template_code", None)
    template = template.value if hasattr(template, "value") else template
    return {
        "rule_id": str(getattr(finding, "rule_id", "UNKNOWN_RULE")),
        "severity": severity,
        "message": str(getattr(finding, "summary", getattr(finding, "message", ""))),
        "citation": str(getattr(finding, "statute", getattr(finding, "citation", ""))),
        "template_code": template,
    }


def render_claim_markdown(claim: dict[str, Any], *, as_of: str) -> str:
    claim_id = _safe_claim_id(claim)
    findings = sorted(_findings(claim), key=lambda f: (_severity_rank(str(f.get("severity", ""))), str(f.get("rule_id", ""))))
    lines: list[str] = []
    lines.append(f"# Dispute Packet — Claim {claim_id}")
    lines.append("")
    lines.append(f"- As-of date: `{as_of}`")
    lines.append(f"- Claim ID: `{claim_id}`")
    status = claim.get("status") or claim.get("overall_status") or "UNKNOWN"
    lines.append(f"- Status: `{status}`")
    if claim.get("collector_track"):
        lines.append(f"- Collector track: `{claim.get('collector_track')}`")
    if claim.get("facility_npi"):
        lines.append(f"- Facility NPI (tokenized/source field): `{claim.get('facility_npi')}`")
    lines.append("")
    lines.append("## Findings")
    lines.append("")
    if not findings:
        lines.append("No findings were present in the provided audit output.")
    else:
        for f in findings:
            rule = f.get("rule_id") or f.get("code") or "UNKNOWN_RULE"
            sev = f.get("severity", "INFO")
            msg = f.get("message") or f.get("description") or ""
            cite = f.get("citation") or ""
            lines.append(f"- **[{sev}] {rule}** — {msg}")
            if cite:
                lines.append(f"  - Citation: {cite}")
            guidance = f.get("guidance")
            if guidance:
                lines.append(f"  - Guidance: {guidance}")
    lines.append("")
    lines.append("## Notes")
    lines.append("")
    lines.append("- This packet is generated from audit output and is technical tooling, not legal advice.")
    lines.append("- Verify dates, amounts, notice receipt, and eligibility before sending any dispute.")
    lines.append("- Do not include raw PII in exported packets; use tokenized/redacted records only.")
    lines.append("")
    return "\n".join(lines)


def render_checklist(claim: dict[str, Any]) -> str:
    findings = _findings(claim)
    rule_ids = {str(f.get("rule_id") or f.get("code") or "").upper() for f in findings}
    lines = ["# Dispute Packet Checklist", "", "## Core documents", ""]
    core = [
        ("Audit summary/report (this packet)", True),
        ("Itemized bill / EOB / denial letter copy", False),
        ("Good Faith Estimate (if applicable)", "GFE" in " ".join(rule_ids) or "MPFS_FMV_VARIANCE" in rule_ids),
        ("Proof of mailing / submission receipt", False),
    ]
    for label, include in core:
        mark = "x" if include is True else " "
        note = " (recommended by findings)" if include not in (True, False) and include else ""
        lines.append(f"- [{mark}] {label}{note}")
    lines.append("")
    lines.append("## Rule-specific attachments")
    lines.append("")
    rule_hints = [
        ("PA-SOL-5525", "Timeline showing service/charge dates and last activity (PA 4-year SOL)."),
        ("FDCPA-1692G-B", "Validation notice, envelope/receipt date, and written dispute draft."),
        ("FCEUA-COLLECTOR-TRACK-B", "Collector identity/licensing notes and PA FCEUA track evidence."),
        ("NSA-45CFR149.410", "EOB showing cost-sharing, network status, and emergency/ancillary context."),
        ("IRC-501R-ECA", "FAP application/status and ECA timeline for 501(r) facility."),
        ("MPFS_FMV_VARIANCE", "GFE/final bill comparison and FMV calculation support."),
    ]
    seen_any = False
    for rid, hint in rule_hints:
        if rid in rule_ids:
            lines.append(f"- [ ] {rid}: {hint}")
            seen_any = True
    if not seen_any:
        lines.append("- [ ] Attach documents supporting the specific dispute basis.")
    lines.append("")
    lines.append("## Before sending")
    lines.append("")
    lines.append("- [ ] Confirm names/addresses/dates on the letter to be sent (not stored in this packet).")
    lines.append("- [ ] Confirm the correct recipient and mailing/submission method.")
    lines.append("- [ ] Keep copies of everything sent.")
    lines.append("")
    return "\n".join(lines)


def build_claim_packet(claim: dict[str, Any], *, as_of: str) -> dict[str, Any]:
    if not isinstance(claim, dict):
        raise PacketExportError("claim must be an object")
    claim_id = _safe_claim_id(claim)
    findings = _findings(claim)
    return {
        "packet_type": "keystone_dispute_packet",
        "schema_version": "1.0",
        "as_of": as_of,
        "claim_id": claim_id,
        "status": claim.get("status") or claim.get("overall_status") or "UNKNOWN",
        "finding_count": len(findings),
        "findings": findings,
        "source_claim": claim,
    }


def write_dispute_packet(
    packet: dict[str, Any],
    out_root: str | Path,
    *,
    force: bool = False,
) -> Path:
    out_root = Path(out_root)
    _enforce_dir_mode_0700(out_root)
    claim = packet.get("source_claim") if isinstance(packet.get("source_claim"), dict) else {}
    claim_id = _safe_claim_id(claim or packet)
    packet_dir = out_root / claim_id
    _enforce_dir_mode_0700(packet_dir)

    as_of = str(packet.get("as_of") or date.today().isoformat())
    summary = {
        "packet_type": packet.get("packet_type"),
        "packet_kind": "full_audit_packet",
        "schema_version": packet.get("schema_version"),
        "packet_spec_version": "1",
        "engine": "python-full",
        "as_of": as_of,
        "claim_id": claim_id,
        "status": packet.get("status"),
        "finding_count": packet.get("finding_count"),
        "findings": packet.get("findings", []),
    }
    report_md = render_claim_markdown(claim or packet, as_of=as_of)
    checklist_md = render_checklist(claim or packet)

    files: dict[str, bytes] = {
        "summary.json": _json_bytes(summary),
        "report.md": (report_md + ("" if report_md.endswith("\n") else "\n")).encode("utf-8"),
        "checklist.md": (checklist_md + ("" if checklist_md.endswith("\n") else "\n")).encode("utf-8"),
    }
    manifest = {
        "packet_type": "keystone_dispute_packet_manifest",
        "schema_version": "1.0",
        "as_of": as_of,
        "claim_id": claim_id,
        "files": [
            {"name": name, "sha256": _sha256_bytes(data), "bytes": len(data)}
            for name, data in sorted(files.items())
        ],
    }
    files["manifest.json"] = _json_bytes(manifest)

    for name, data in files.items():
        _atomic_write_bytes(packet_dir / name, data, force=force)
    return packet_dir


# --- Evidence-bundle composition (absorbed from pa_addons.dispute_packet, single pipeline) ---

EVIDENCE_DOCUMENT_ROLES = {"bill", "eob", "denial_letter", "correspondence", "other"}


def _canonical_bytes(payload: object) -> bytes:
    return json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False).encode("utf-8")


def file_sha256(path: str | Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def assemble_evidence_packet(documents: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Assemble a deterministic evidence packet manifest from document records.

    Each document must provide: role, file, sha256. Optional: intake_utc.
    No I/O beyond caller-provided values; callers may compute sha256 via file_sha256().
    """
    normalized: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for doc in documents:
        if not isinstance(doc, dict):
            raise PacketExportError("document must be an object")
        role = str(doc.get("role") or "").strip()
        name = str(doc.get("file") or "").strip()
        sha = str(doc.get("sha256") or "").strip()
        if role not in EVIDENCE_DOCUMENT_ROLES:
            raise PacketExportError(f"unknown role: {role!r}")
        if not name or not sha:
            raise PacketExportError("document requires file and sha256")
        key = (role, name)
        if key in seen:
            raise PacketExportError(f"duplicate document entry: {role}:{name}")
        seen.add(key)
        entry = {"role": role, "file": name, "sha256": sha}
        if doc.get("intake_utc"):
            entry["intake_utc"] = str(doc["intake_utc"])
        normalized.append(entry)
    normalized.sort(key=lambda d: (d["role"], d["file"]))
    packet: dict[str, Any] = {
        "packet_type": "keystone_evidence_packet",
        "schema_version": "1.0",
        "packet_spec_version": "1",
        "documents": normalized,
    }
    packet["packet_sha256"] = _sha256_bytes(_canonical_bytes({"documents": normalized}))
    return packet


def recompute_evidence_packet_digest(packet: dict[str, Any]) -> str:
    docs = packet.get("documents")
    if not isinstance(docs, list):
        raise PacketExportError("packet.documents must be a list")
    return _sha256_bytes(_canonical_bytes({"documents": docs}))


def verify_evidence_packet(packet: dict[str, Any]) -> bool:
    expected = packet.get("packet_sha256")
    if not isinstance(expected, str) or not expected:
        return False
    return recompute_evidence_packet_digest(packet) == expected


def _load_claims_from_json(path: Path) -> list[dict[str, Any]]:
    obj = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(obj, dict):
        # audit_report_cli --format json envelope
        if isinstance(obj.get("claims"), list):
            return [c for c in obj["claims"] if isinstance(c, dict)]
        # single claim-like object
        if "claim_id" in obj or "findings" in obj or "violations" in obj:
            return [obj]
        raise PacketExportError(f"Unsupported JSON structure in {path.name}")
    if isinstance(obj, list):
        return [c for c in obj if isinstance(c, dict)]
    raise PacketExportError(f"Unsupported JSON structure in {path.name}")


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Export per-claim dispute packet directories from audit JSON.")
    p.add_argument("--input", "-i", required=True, help="Path to audit JSON (audit_report_cli --format json output) or claim JSON.")
    p.add_argument("--out-dir", "-o", required=True, help="Output directory (created with mode 0700).")
    p.add_argument("--as-of", default=date.today().isoformat(), help="As-of date (YYYY-MM-DD).")
    p.add_argument("--force", action="store_true", help="Overwrite existing packet files.")
    args = p.parse_args(argv)

    in_path = Path(args.input)
    if not in_path.exists():
        print(f"error: input not found: {in_path}", file=os.sys.stderr)
        return 2
    try:
        claims = _load_claims_from_json(in_path)
        if not claims:
            print("error: no claims found in input", file=os.sys.stderr)
            return 2
        out_root = Path(args.out_dir)
        written: list[str] = []
        for claim in claims:
            packet = build_claim_packet(claim, as_of=args.as_of)
            packet_dir = write_dispute_packet(packet, out_root, force=args.force)
            written.append(str(packet_dir))
        print(json.dumps({"ok": True, "packets_written": len(written), "out_dir": str(out_root), "paths": written}, indent=2))
        return 0
    except PacketExportError as e:
        print(f"error: {e}", file=os.sys.stderr)
        return 2
    except Exception as e:
        print(f"error: {e}", file=os.sys.stderr)
        return 2
