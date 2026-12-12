#!/usr/bin/env python3
"""keystone_db.py - SQLite decision-scaffold core for Keystone_Health (stdlib only).

Tables: retention_class, evidence_record, audit_log (append-only).
Every write runs BEGIN IMMEDIATE ... COMMIT/ROLLBACK with parameterized SQL.
Rejected writes are logged in a separate transaction after the rollback.
"""
import argparse
import json
import re
import sqlite3
import sys
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

SCHEMA_VERSION = "1"
DEFAULT_DB = "data/keystone.db"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
EVIDENCE_REQUIRED = ("evidence_uid", "retention_class", "source_path", "sha256", "collected_at")
MAX_RETENTION_DAYS = 36500

DDL = """
BEGIN;
CREATE TABLE IF NOT EXISTS schema_meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS retention_class (
    id             INTEGER PRIMARY KEY,
    code           TEXT NOT NULL UNIQUE CHECK (length(trim(code)) > 0),
    description    TEXT NOT NULL DEFAULT '',
    retention_days INTEGER CHECK (retention_days IS NULL OR retention_days > 0),
    legal_hold     INTEGER NOT NULL DEFAULT 0 CHECK (legal_hold IN (0, 1)),
    authority_ref  TEXT,
    created_at     TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
CREATE TABLE IF NOT EXISTS evidence_record (
    id                 INTEGER PRIMARY KEY,
    evidence_uid       TEXT NOT NULL UNIQUE CHECK (length(trim(evidence_uid)) > 0),
    retention_class_id INTEGER NOT NULL REFERENCES retention_class(id) ON DELETE RESTRICT,
    source_path        TEXT NOT NULL,
    sha256             TEXT NOT NULL CHECK (length(sha256) = 64 AND sha256 NOT GLOB '*[^0-9a-f]*'),
    size_bytes         INTEGER CHECK (size_bytes IS NULL OR size_bytes >= 0),
    collected_at       TEXT NOT NULL,
    deadline           TEXT,
    retain_until       TEXT,
    disposition        TEXT NOT NULL DEFAULT 'active'
                       CHECK (disposition IN ('active', 'held', 'expired', 'destroyed')),
    notes              TEXT NOT NULL DEFAULT '',
    created_at         TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
CREATE INDEX IF NOT EXISTS idx_evidence_retain_until ON evidence_record(retain_until);
CREATE INDEX IF NOT EXISTS idx_evidence_class ON evidence_record(retention_class_id);
CREATE TABLE IF NOT EXISTS audit_log (
    id        INTEGER PRIMARY KEY,
    ts        TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    actor     TEXT NOT NULL DEFAULT 'system',
    action    TEXT NOT NULL CHECK (length(action) > 0),
    entity    TEXT NOT NULL,
    entity_id TEXT,
    outcome   TEXT NOT NULL CHECK (outcome IN ('ok', 'rejected', 'error')),
    detail    TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_audit_entity ON audit_log(entity, entity_id);
CREATE TRIGGER IF NOT EXISTS audit_log_no_update BEFORE UPDATE ON audit_log
BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;
CREATE TRIGGER IF NOT EXISTS audit_log_no_delete BEFORE DELETE ON audit_log
BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;
INSERT OR IGNORE INTO schema_meta (key, value) VALUES ('schema_version', '1');
COMMIT;
"""


class KeystoneError(Exception):
    pass


class ValidationError(KeystoneError):
    pass


class NotFoundError(KeystoneError):
    pass


def connect(path):
    if str(path) != ":memory:":
        from pathlib import Path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def tx(conn):
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")


def init_db(conn):
    try:
        conn.executescript(DDL)
    except sqlite3.Error:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


def parse_ts(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(field + ": expected ISO 8601 string")
    s = value.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        raise ValidationError(field + ": not ISO 8601: " + repr(value)) from None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def fmt(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _req_str(data, key):
    val = data.get(key)
    if not isinstance(val, str) or not val.strip():
        raise ValidationError(key + ": required non-empty string")
    return val.strip()


def _log(conn, action, entity, entity_id, outcome, detail="", actor="system"):
    conn.execute(
        "INSERT INTO audit_log (actor, action, entity, entity_id, outcome, detail) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (actor, action, entity, None if entity_id is None else str(entity_id), outcome, detail),
    )


def _log_outside(conn, action, entity, outcome, detail, actor):
    try:
        with tx(conn):
            _log(conn, action, entity, None, outcome, detail, actor)
    except sqlite3.Error:
        pass


def _run(conn, action, entity, actor, fn):
    try:
        with tx(conn):
            return fn(conn)
    except (KeystoneError, sqlite3.IntegrityError) as exc:
        _log_outside(conn, action, entity, "rejected", str(exc), actor)
        raise
    except sqlite3.Error as exc:
        _log_outside(conn, action, entity, "error", str(exc), actor)
        raise


def add_class(conn, data, actor="system"):
    def fn(c):
        if not isinstance(data, dict):
            raise ValidationError("payload must be a JSON object")
        code = _req_str(data, "code")
        days = data.get("retention_days")
        if days is not None and (
            isinstance(days, bool) or not isinstance(days, int) or not 0 < days <= MAX_RETENTION_DAYS
        ):
            raise ValidationError("retention_days: integer 1-%d or null" % MAX_RETENTION_DAYS)
        ref = data.get("authority_ref")
        cur = c.execute(
            "INSERT INTO retention_class (code, description, retention_days, legal_hold, authority_ref) "
            "VALUES (?, ?, ?, ?, ?)",
            (code, str(data.get("description", "")), days,
             1 if data.get("legal_hold") else 0, None if ref is None else str(ref)),
        )
        _log(c, "add_class", "retention_class", cur.lastrowid, "ok", code, actor)
        return cur.lastrowid

    return _run(conn, "add_class", "retention_class", actor, fn)


def add_evidence(conn, data, actor="system"):
    def fn(c):
        if not isinstance(data, dict):
            raise ValidationError("payload must be a JSON object")
        missing = [k for k in EVIDENCE_REQUIRED if data.get(k) in (None, "")]
        if missing:
            raise ValidationError("missing required field(s): " + ", ".join(missing))
        uid = _req_str(data, "evidence_uid")
        code = _req_str(data, "retention_class")
        path = _req_str(data, "source_path")
        sha = str(data["sha256"]).strip().lower()
        if not SHA256_RE.match(sha):
            raise ValidationError("sha256: expected 64 hex characters")
        collected = parse_ts(data["collected_at"], "collected_at")
        raw_deadline = data.get("deadline")  # optional by design: never a KeyError
        deadline = None if raw_deadline in (None, "") else fmt(parse_ts(raw_deadline, "deadline"))
        size = data.get("size_bytes")
        if size is not None and (isinstance(size, bool) or not isinstance(size, int) or size < 0):
            raise ValidationError("size_bytes: non-negative integer or null")
        cls = c.execute(
            "SELECT id, retention_days, legal_hold FROM retention_class WHERE code = ?", (code,)
        ).fetchone()
        if cls is None:
            raise NotFoundError("retention_class: unknown code " + repr(code))
        if cls["legal_hold"]:
            disposition, retain_until = "held", None
        elif cls["retention_days"] is None:
            disposition, retain_until = "active", None
        else:
            disposition = "active"
            retain_until = fmt(collected + timedelta(days=cls["retention_days"]))
        cur = c.execute(
            "INSERT INTO evidence_record (evidence_uid, retention_class_id, source_path, sha256, "
            "size_bytes, collected_at, deadline, retain_until, disposition, notes) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (uid, cls["id"], path, sha, size, fmt(collected), deadline, retain_until,
             disposition, str(data.get("notes", ""))),
        )
        _log(c, "add_evidence", "evidence_record", cur.lastrowid, "ok", uid, actor)
        return cur.lastrowid

    return _run(conn, "add_evidence", "evidence_record", actor, fn)


def list_evidence(conn):
    return conn.execute(
        "SELECT e.evidence_uid, c.code AS retention_class, e.disposition, e.collected_at, "
        "e.deadline, e.retain_until FROM evidence_record e "
        "JOIN retention_class c ON c.id = e.retention_class_id ORDER BY e.id"
    ).fetchall()


def selftest():
    problems = []

    def check(cond, msg):
        if not cond:
            problems.append(msg)

    def raises(exc, fn):
        try:
            fn()
        except exc:
            return True
        return False

    try:
        conn = connect(":memory:")
        init_db(conn)
        init_db(conn)  # idempotent
        add_class(conn, {"code": "BILLING-7Y", "retention_days": 2555, "authority_ref": "REF-011"})
        add_class(conn, {"code": "HOLD", "legal_hold": True})
        check(raises(sqlite3.IntegrityError, lambda: add_class(conn, {"code": "BILLING-7Y"})),
              "duplicate class accepted")
        check(raises(ValidationError, lambda: add_class(conn, {"retention_days": 5})),
              "missing class code accepted")

        base = {"evidence_uid": "E-1", "retention_class": "BILLING-7Y",
                "source_path": "scans/a.pdf", "sha256": "a" * 64,
                "collected_at": "2026-01-01T00:00:00Z"}
        eid = add_evidence(conn, base)  # no deadline: must not raise
        row = conn.execute(
            "SELECT deadline, retain_until, disposition FROM evidence_record WHERE id = ?", (eid,)
        ).fetchone()
        want = fmt(datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(days=2555))
        check(row["deadline"] is None, "deadline should be NULL when omitted")
        check(row["retain_until"] == want, "retain_until miscomputed")

        add_evidence(conn, dict(base, evidence_uid="E-2", retention_class="HOLD"))
        held = conn.execute(
            "SELECT disposition, retain_until FROM evidence_record WHERE evidence_uid = 'E-2'"
        ).fetchone()
        check(held["disposition"] == "held" and held["retain_until"] is None, "legal hold not applied")

        no_sha = {k: v for k, v in base.items() if k != "sha256"}
        check(raises(ValidationError, lambda: add_evidence(conn, dict(no_sha, evidence_uid="E-3"))),
              "missing sha256 accepted")
        check(raises(ValidationError, lambda: add_evidence(conn, dict(base, evidence_uid="E-4", sha256="xyz"))),
              "bad sha256 accepted")
        check(raises(NotFoundError, lambda: add_evidence(conn, dict(base, evidence_uid="E-5", retention_class="NOPE"))),
              "unknown class accepted")
        check(raises(sqlite3.IntegrityError, lambda: add_evidence(conn, base)),
              "duplicate evidence_uid accepted")

        n = conn.execute("SELECT count(*) FROM evidence_record").fetchone()[0]
        check(n == 2, "failed writes leaked rows (" + str(n) + ")")
        check(raises(sqlite3.IntegrityError,
                     lambda: conn.execute("DELETE FROM retention_class WHERE code = 'BILLING-7Y'")),
              "FK RESTRICT not enforced")
        check(raises(sqlite3.DatabaseError, lambda: conn.execute("UPDATE audit_log SET detail = 'x'")),
              "audit_log update allowed")
        check(raises(sqlite3.DatabaseError, lambda: conn.execute("DELETE FROM audit_log")),
              "audit_log delete allowed")
        rej = conn.execute("SELECT count(*) FROM audit_log WHERE outcome = 'rejected'").fetchone()[0]
        check(rej == 6, "expected 6 rejected audit rows, got " + str(rej))

        evil = "x'); DROP TABLE evidence_record;--"
        add_class(conn, {"code": evil})
        stored = conn.execute("SELECT count(*) FROM retention_class WHERE code = ?", (evil,)).fetchone()[0]
        alive = conn.execute("SELECT count(*) FROM evidence_record").fetchone()[0]
        check(stored == 1 and alive == 2, "injection test failed")
    except Exception as exc:  # noqa: BLE001
        print("error: unexpected " + repr(exc))
        return 1
    if problems:
        print("error: " + "; ".join(problems))
        return 1
    print("ok")
    return 0


def _load_json(src):
    try:
        if src == "-":
            return json.load(sys.stdin)
        with open(src, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        raise ValidationError("cannot read JSON from " + src + ": " + str(exc)) from None


def main(argv=None):
    ap = argparse.ArgumentParser(prog="keystone_db")
    ap.add_argument("--db", default=DEFAULT_DB)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    sub.add_parser("list")
    sub.add_parser("selftest")
    for name in ("add-class", "add-evidence"):
        sub.add_parser(name).add_argument("json_file", help="path to JSON, or - for stdin")
    args = ap.parse_args(argv)
    if args.cmd == "selftest":
        return selftest()
    conn = connect(args.db)
    try:
        init_db(conn)
        if args.cmd == "init":
            print("ok: schema v" + SCHEMA_VERSION + " at " + args.db)
        elif args.cmd == "add-class":
            print(add_class(conn, _load_json(args.json_file)))
        elif args.cmd == "add-evidence":
            print(add_evidence(conn, _load_json(args.json_file)))
        elif args.cmd == "list":
            for r in list_evidence(conn):
                print("\t".join("" if v is None else str(v) for v in tuple(r)))
        return 0
    except KeystoneError as exc:
        print("error: " + str(exc), file=sys.stderr)
        return 2
    except sqlite3.Error as exc:
        print("error: " + str(exc), file=sys.stderr)
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
# END keystone_db.py
