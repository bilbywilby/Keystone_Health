#!/usr/bin/env python3
"""Draft research engine for ai-deep-research-agent (stdlib-only, POSIX-hardened).

DRAFT: not validated against AntiGem mini-app/plugin SDK. No network calls.
"""
from __future__ import annotations

import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "ez_mini_app.research.v1"
APP_ID = "ai-deep-research-agent"
MAX_PAYLOAD_BYTES = 65536
MAX_QUESTIONS = 12
MAX_SOURCES = 50
MAX_NOTES = 100
STEP_ID_RE = re.compile(r"^Q[1-9][0-9]*$")
SOURCE_ID_RE = re.compile(r"^S[1-9][0-9]*$")
SLUG_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")


class ValidationError(ValueError):
    pass


def _ensure_dir(path: Path) -> None:
    if path.is_symlink():
        raise RuntimeError(f"symlink refused: {path}")
    path.mkdir(parents=True, exist_ok=True)
    os.chmod(path, 0o700)


def _atomic_write(path: Path, text: str, mode: int = 0o600) -> None:
    if path.is_symlink():
        raise RuntimeError(f"symlink refused: {path}")
    _ensure_dir(path.parent)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp_")
    tmp_path = Path(tmp)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp_path, mode)
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink()
        raise


def _check_text(name: str, value: Any, *, max_len: int = 5000) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"{name} must be string")
    if CONTROL_RE.search(value):
        raise ValidationError(f"{name} contains control characters")
    s = value.strip()
    if not s:
        raise ValidationError(f"{name} is required")
    if len(s.encode("utf-8")) > max_len:
        raise ValidationError(f"{name} too large")
    return s


def validate_envelope(env: Any) -> dict[str, Any]:
    if not isinstance(env, dict):
        raise ValidationError("envelope must be object")
    raw = json.dumps(env, ensure_ascii=False).encode("utf-8")
    if len(raw) > MAX_PAYLOAD_BYTES:
        raise ValidationError("payload exceeds limit")
    if env.get("schema_version") != SCHEMA_VERSION:
        raise ValidationError("invalid schema_version")
    if env.get("app_id") != APP_ID:
        raise ValidationError("invalid app_id")
    action = _check_text("action", env.get("action"), max_len=64)
    payload = env.get("payload") or {}
    if not isinstance(payload, dict):
        raise ValidationError("payload must be object")
    return {"action": action, "payload": payload}


class ResearchEngine:
    def __init__(self, output_dir: Path):
        self.output_dir = output_dir.resolve()
        _ensure_dir(self.output_dir)
        self.state_file = self.output_dir / "session_state.json"
        self.lock_file = self.output_dir / ".state.lock"
        self.manifest_file = self.output_dir / "MANIFEST.sha256"

    def _default_state(self) -> dict[str, Any]:
        return {"topic": "", "created_at": dt.datetime.now(dt.timezone.utc).isoformat(), "steps": [], "sources": [], "notes": []}

    def _mutate(self, fn):
        _ensure_dir(self.output_dir)
        with open(self.lock_file, "w", encoding="utf-8") as lock:
            os.chmod(self.lock_file, 0o600)
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
            try:
                state = json.loads(self.state_file.read_text("utf-8")) if self.state_file.exists() else self._default_state()
                result = fn(state)
                _atomic_write(self.state_file, json.dumps(state, indent=2, sort_keys=True) + "\n")
                self._update_manifest()
                return result
            finally:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)

    def _update_manifest(self) -> None:
        entries = []
        for p in sorted(self.output_dir.iterdir(), key=lambda x: x.name):
            if p.name in {self.manifest_file.name, self.lock_file.name} or p.name.startswith(".tmp_"):
                continue
            if p.is_file() and not p.is_symlink():
                entries.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}")
        _atomic_write(self.manifest_file, "\n".join(entries) + ("\n" if entries else ""))

    def plan_research(self, payload: dict[str, Any]) -> dict[str, Any]:
        topic = _check_text("topic", payload.get("topic"), max_len=500)
        questions = payload.get("questions")
        if not isinstance(questions, list) or not questions:
            raise ValidationError("questions must be non-empty list")
        if len(questions) > MAX_QUESTIONS:
            raise ValidationError("too many questions")
        clean = [_check_text("question", q, max_len=500) for q in questions]
        reset = bool(payload.get("reset", True))

        def m(state: dict[str, Any]):
            if reset:
                state["sources"], state["notes"] = [], []
            state["topic"] = topic
            state["updated_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
            state["steps"] = [{"id": f"Q{i}", "question": q, "status": "pending"} for i, q in enumerate(clean, 1)]
            return {"topic": topic, "step_count": len(state["steps"]), "steps": state["steps"]}

        return self._mutate(m)

    def log_source(self, payload: dict[str, Any]) -> dict[str, Any]:
        url = _check_text("url", payload.get("url"), max_len=2000)
        title = _check_text("title", payload.get("title"), max_len=500)
        tier = str(payload.get("tier", "secondary")).strip().lower()
        if tier not in {"primary", "secondary", "tertiary"}:
            tier = "secondary"
        excerpt = str(payload.get("excerpt", "") or "")
        if CONTROL_RE.search(excerpt) or len(excerpt.encode("utf-8")) > 4000:
            raise ValidationError("invalid excerpt")

        def m(state: dict[str, Any]):
            for s in state["sources"]:
                if s["url"] == url:
                    s.update({"title": title, "tier": tier})
                    if excerpt:
                        s["excerpt"] = excerpt
                    s["updated_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
                    return {"source_id": s["id"], "deduplicated": True}
            if len(state["sources"]) >= MAX_SOURCES:
                raise ValidationError("max sources reached")
            sid = f"S{len(state['sources']) + 1}"
            state["sources"].append({"id": sid, "url": url, "title": title, "tier": tier, "excerpt": excerpt,
                                     "logged_at": dt.datetime.now(dt.timezone.utc).isoformat()})
            return {"source_id": sid, "deduplicated": False}

        return self._mutate(m)

    def save_note(self, payload: dict[str, Any]) -> dict[str, Any]:
        step_id = _check_text("step_id", payload.get("step_id"), max_len=16)
        if not STEP_ID_RE.match(step_id):
            raise ValidationError("invalid step_id")
        finding = _check_text("finding", payload.get("finding"), max_len=4000)
        source_ids = payload.get("source_ids") or []
        if not isinstance(source_ids, list) or any(not isinstance(s, str) or not SOURCE_ID_RE.match(s) for s in source_ids):
            raise ValidationError("invalid source_ids")
        mark_complete = bool(payload.get("mark_complete", True))

        def m(state: dict[str, Any]):
            valid = {s["id"] for s in state["sources"]}
            missing = [s for s in source_ids if s not in valid]
            if missing:
                raise ValidationError(f"unlogged source_ids: {missing}")
            if not any(s["id"] == step_id for s in state["steps"]):
                raise ValidationError("unknown step_id")
            if len(state["notes"]) >= MAX_NOTES:
                raise ValidationError("max notes reached")
            nid = f"N{len(state['notes']) + 1}"
            state["notes"].append({"id": nid, "step_id": step_id, "finding": finding, "source_ids": source_ids,
                                   "created_at": dt.datetime.now(dt.timezone.utc).isoformat()})
            for step in state["steps"]:
                if step["id"] == step_id and mark_complete:
                    step["status"] = "completed"
            return {"note_id": nid, "step_id": step_id, "completed": mark_complete}

        return self._mutate(m)

    def compile_report(self, payload: dict[str, Any]) -> dict[str, Any]:
        summary = str(payload.get("executive_summary", "") or "")
        if CONTROL_RE.search(summary) or len(summary.encode("utf-8")) > 8000:
            raise ValidationError("invalid executive_summary")
        slug = str(payload.get("filename_slug", "deep_research_report") or "")
        if not SLUG_RE.match(slug) or ".." in slug or "/" in slug or "\\" in slug:
            raise ValidationError("invalid filename_slug")

        def m(state: dict[str, Any]):
            topic = state.get("topic") or "Untitled Research Report"
            now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            lines = [f"# {topic}", "", f"*Generated: {now}*", "", "## Executive Summary", "", summary.strip() or "Synthesis of verified findings.", "", "## Findings by Research Question", ""]
            by_step: dict[str, list[dict[str, Any]]] = {}
            for n in state.get("notes", []):
                by_step.setdefault(n["step_id"], []).append(n)
            for step in state.get("steps", []):
                lines.append(f"### {step['id']}: {step['question']} ({step['status']})")
                lines.append("")
                items = by_step.get(step["id"], [])
                if not items:
                    lines.append("- *No findings logged for this sub-question.*")
                for n in items:
                    cites = f" [{', '.join(n['source_ids'])}]" if n.get("source_ids") else ""
                    lines.append(f"- {n['finding']}{cites}")
                lines.append("")
            lines.extend(["## Verified Sources", ""])
            if not state.get("sources"):
                lines.append("- *No external sources logged.*")
            for src in state.get("sources", []):
                lines.append(f"- **[{src['id']}]** ({src['tier']}) [{src['title']}]({src['url']})")
                if src.get("excerpt"):
                    lines.append(f"  > {src['excerpt']}")
            lines.append("")
            report = "\n".join(lines)
            out = self.output_dir / f"{slug}.md"
            _atomic_write(out, report)
            return {"report_path": str(out), "sha256": hashlib.sha256(report.encode("utf-8")).hexdigest(), "markdown": report}

        return self._mutate(m)

    def get_status(self) -> dict[str, Any]:
        def m(state: dict[str, Any]):
            steps = state.get("steps", [])
            done = sum(1 for s in steps if s.get("status") == "completed")
            return {"topic": state.get("topic", ""), "completed_steps": done, "total_steps": len(steps),
                    "source_count": len(state.get("sources", [])), "note_count": len(state.get("notes", [])), "state": state}
        return self._mutate(m)

    def handle(self, envelope: dict[str, Any]) -> dict[str, Any]:
        req = validate_envelope(envelope)
        action = req["action"]
        payload = req["payload"]
        actions = {
            "plan_research": self.plan_research,
            "log_source": self.log_source,
            "save_note": self.save_note,
            "compile_report": self.compile_report,
            "get_research_status": lambda _: self.get_status(),
        }
        if action not in actions:
            raise ValidationError(f"unknown action: {action}")
        return actions[action](payload)
