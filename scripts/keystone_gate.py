#!/usr/bin/env python3
"""keystone_gate.py - ingestion gate, quarantine, retention sweep and hardened storage
layered on keystone_db.py (stdlib only).

Rules:
  * bad payloads never become evidence_record rows; they go to `quarantine`
  * clients may set only ALLOWED_FIELDS; zone/disposition/retain_until are server-owned
  * audit_log gets digests + capped reason strings, never payload bodies
  * expiry flags rows 'expired' (never deletes, never touches legal holds)
  * secure_connect/snapshot are for DEDICATED directories (they chmod them to 0700)
"""
import argparse
import hashlib
import json
import os
import sqlite3
import stat
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import keystone_db as kdb  # noqa: E402

MAX_PAYLOAD_BYTES = 1048576
MAX_REASON_CHARS = 200
# rejected payloads may contain PHI: bodies are NOT stored unless explicitly enabled
KEEP_BODIES = os.environ.get("KEYSTONE_KEEP_QUARANTINE_BODY") == "1"
ALLOWED_FIELDS = ("evidence_uid", "retention_class", "source_path", "sha256",
                  "size_bytes", "collected_at", "deadline", "notes")

GATE_DDL = """
BEGIN;
CREATE TABLE IF NOT EXISTS quarantine (
    id             INTEGER PRIMARY KEY,
    received_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    payload_sha256 TEXT NOT NULL CHECK (length(payload_sha256) = 64),
    payload_bytes  INTEGER NOT NULL CHECK (payload_bytes >= 0),
    payload        BLOB,
    reasons        TEXT NOT NULL,
    status         TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'resolved', 'discarded'))
);
CREATE INDEX IF NOT EXISTS idx_quarantine_sha ON quarantine(payload_sha256);
COMMIT;
"""


@dataclass(frozen=True)
class Outcome:
    accepted: bool
    evidence_id: object = None
    quarantine_id: object = None
    reasons: tuple = ()


def init_gate(conn):
    kdb.init_db(conn)
    try:
        conn.executescript(GATE_DDL)
    except sqlite3.Error:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


def _reason(exc):
    if isinstance(exc, kdb.ValidationError):
        kind = "validation"
    elif isinstance(exc, kdb.NotFoundError):
        kind = "not_found"
    else:
        kind = "constraint"
    return (kind + ": " + str(exc))[:MAX_REASON_CHARS]


def _quarantine(conn, raw_b, digest, reasons, source, max_bytes):
    keep = raw_b if (KEEP_BODIES and len(raw_b) <= max_bytes) else None
    detail = json.dumps({"sha256": digest, "bytes": len(raw_b), "reasons": reasons}, sort_keys=True)
    with kdb.tx(conn):
        cur = conn.execute(
            "INSERT INTO quarantine (payload_sha256, payload_bytes, payload, reasons) "
            "VALUES (?, ?, ?, ?)",
            (digest, len(raw_b), keep, json.dumps(reasons)),
        )
        kdb._log(conn, "quarantine", "quarantine", cur.lastrowid, "rejected", detail, source)
        return cur.lastrowid


def ingest(conn, raw, source="gate", max_bytes=MAX_PAYLOAD_BYTES):
    raw_b = raw.encode("utf-8") if isinstance(raw, str) else bytes(raw)
    digest = hashlib.sha256(raw_b).hexdigest()
    reasons = []
    payload = None
    if len(raw_b) > max_bytes:
        reasons.append("payload_too_large")
    else:
        try:
            decoded = json.loads(raw_b.decode("utf-8"))
        except (ValueError, RecursionError):
            reasons.append("json_decode_error")
        else:
            if isinstance(decoded, dict):
                payload = {k: decoded[k] for k in ALLOWED_FIELDS if k in decoded}
            else:
                reasons.append("not_json_object")
    if payload is not None:
        try:
            eid = kdb.add_evidence(conn, payload, actor=source)
            return Outcome(True, evidence_id=eid)
        except (kdb.KeystoneError, sqlite3.IntegrityError) as exc:
            reasons.append(_reason(exc))
    qid = _quarantine(conn, raw_b, digest, reasons, source, max_bytes)
    return Outcome(False, quarantine_id=qid, reasons=tuple(reasons))


def sweep_expired(conn, as_of=None, actor="sweep"):
    when = kdb.parse_ts(as_of, "as_of") if as_of else datetime.now(timezone.utc)
    cutoff = kdb.fmt(when)

    def fn(c):
        rows = c.execute(
            "SELECT e.id, e.evidence_uid, e.retain_until FROM evidence_record e "
            "JOIN retention_class k ON k.id = e.retention_class_id "
            "WHERE e.disposition = 'active' AND e.retain_until IS NOT NULL "
            "AND e.retain_until <= ? AND k.legal_hold = 0 ORDER BY e.id",
            (cutoff,),
        ).fetchall()
        done = []
        for r in rows:
            c.execute(
                "UPDATE evidence_record SET disposition = 'expired' "
                "WHERE id = ? AND disposition = 'active'",
                (r["id"],),
            )
            kdb._log(c, "expire", "evidence_record", r["id"], "ok",
                     "retain_until=" + r["retain_until"] + " as_of=" + cutoff, actor)
            done.append(r["evidence_uid"])
        return done

    return kdb._run(conn, "expire", "evidence_record", actor, fn)


def _private_dir(path):
    p = Path(path).expanduser()
    if p.is_symlink():
        raise kdb.KeystoneError("refusing symlinked directory: " + str(p))
    p.mkdir(mode=0o700, parents=True, exist_ok=True)
    if p.is_symlink() or not p.is_dir():
        raise kdb.KeystoneError("not a plain directory: " + str(p))
    if p.stat().st_uid != os.getuid():
        raise kdb.KeystoneError("directory not owned by current user: " + str(p))
    try:
        os.chmod(p, 0o700)
    except OSError as exc:
        raise kdb.KeystoneError("cannot set 0700 on " + str(p) + ": " + str(exc)) from None
    return p


def _fsync_dir(p):
    try:  # best effort: some filesystems reject directory fsync
        fd = os.open(str(p), os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError:
        pass


def secure_connect(db_path):
    p = Path(db_path).expanduser()
    if p.is_symlink():
        raise kdb.KeystoneError("refusing symlinked database file: " + str(p))
    _private_dir(p.parent)
    old = os.umask(0o077)
    try:
        conn = kdb.connect(p)
        init_gate(conn)
    finally:
        os.umask(old)
    os.chmod(p, 0o600)
    return conn


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _atomic_text(dest, text):
    d = dest.parent
    fd, name = tempfile.mkstemp(prefix=".side_", suffix=".tmp", dir=str(d))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(name, 0o600)
        os.replace(name, dest)
        _fsync_dir(d)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


def snapshot(conn, dest):
    dest = Path(dest).expanduser()
    if dest.is_symlink():
        raise kdb.KeystoneError("refusing symlinked destination: " + str(dest))
    ddir = _private_dir(dest.parent)
    fd, tmp_name = tempfile.mkstemp(prefix=".snap_", suffix=".tmp", dir=str(ddir))
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        os.chmod(tmp, 0o600)
        dst = sqlite3.connect(str(tmp))
        try:
            conn.backup(dst)
            verdict = dst.execute("PRAGMA integrity_check").fetchone()[0]
        finally:
            dst.close()
        if verdict != "ok":
            raise kdb.KeystoneError("snapshot failed integrity_check: " + str(verdict))
        with open(tmp, "r+b") as fh:
            os.fsync(fh.fileno())
        digest = _sha256_file(tmp)
        os.replace(tmp, dest)
        _fsync_dir(ddir)
        _atomic_text(Path(str(dest) + ".sha256"), digest + "  " + dest.name + "\n")
        return {"snapshot": str(dest), "sha256": digest}
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def selftest():
    problems = []

    def check(cond, msg):
        if not cond:
            problems.append(msg)

    try:
        conn = kdb.connect(":memory:")
        init_gate(conn)
        init_gate(conn)  # idempotent

        def count(sql, *args):
            return conn.execute(sql, args).fetchone()[0]

        kdb.add_class(conn, {"code": "SHORT", "retention_days": 10})
        kdb.add_class(conn, {"code": "HOLD", "legal_hold": True})
        good = {"evidence_uid": "E-1", "retention_class": "SHORT", "source_path": "scans/a.pdf",
                "sha256": "b" * 64, "collected_at": "2000-01-01T00:00:00Z"}

        # client-supplied server-owned fields must be ignored
        evil = dict(good, disposition="destroyed", retain_until="1999-01-01T00:00:00Z",
                    zone="public_pond")
        r = ingest(conn, json.dumps(evil))
        check(r.accepted, "valid payload rejected")
        row = conn.execute(
            "SELECT disposition, retain_until FROM evidence_record WHERE evidence_uid = 'E-1'"
        ).fetchone()
        check(row is not None and row["disposition"] == "active"
              and row["retain_until"] == "2000-01-11T00:00:00Z",
              "server-owned fields were client-controlled")

        r = ingest(conn, b"\xff\xfe not json")
        check((not r.accepted) and "json_decode_error" in r.reasons, "bad bytes not quarantined")
        r = ingest(conn, "[1, 2]")
        check("not_json_object" in r.reasons, "json array accepted")

        bad = {k: v for k, v in good.items() if k != "sha256"}
        bad.update(evidence_uid="E-2", patient="SECRET-MRN-12345")
        r = ingest(conn, json.dumps(bad))
        check((not r.accepted) and r.quarantine_id is not None, "missing sha256 accepted")
        check(count("SELECT count(*) FROM audit_log WHERE detail LIKE '%SECRET-MRN-12345%'") == 0,
              "payload body leaked into audit_log")
        check(count("SELECT count(*) FROM evidence_record WHERE evidence_uid = 'E-2'") == 0,
              "bad payload became evidence")

        r = ingest(conn, json.dumps(dict(good, evidence_uid="E-2")))
        check(r.accepted, "quarantined uid blocked a later valid ingest")

        r = ingest(conn, json.dumps(good))
        check((not r.accepted) and any(x.startswith("constraint") for x in r.reasons),
              "duplicate uid not quarantined")

        r = ingest(conn, json.dumps(good), max_bytes=10)
        check("payload_too_large" in r.reasons, "oversize payload accepted")
        check(count("SELECT count(*) FROM quarantine WHERE payload IS NOT NULL") == 0,
              "quarantine stored a payload body by default")

        # retention sweep
        kdb.add_evidence(conn, dict(good, evidence_uid="E-H", retention_class="HOLD"))
        kdb.add_evidence(conn, dict(good, evidence_uid="E-F", collected_at="2999-01-01T00:00:00Z"))
        done = sweep_expired(conn, "2026-12-12T00:00:00Z")
        check(sorted(done) == ["E-1", "E-2"], "sweep selected wrong rows: " + repr(done))
        check(sweep_expired(conn, "2026-12-12T00:00:00Z") == [], "sweep not idempotent")
        check(count("SELECT count(*) FROM audit_log WHERE action = 'expire'") == 2,
              "expiry not audited")
        check(count("SELECT count(*) FROM evidence_record WHERE disposition = 'held'") == 1,
              "legal-hold row touched")

        # hardened storage + snapshot
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            sconn = secure_connect(base / "priv" / "k.db")
            kdb.add_class(sconn, {"code": "X", "retention_days": 5})
            check(stat.S_IMODE((base / "priv").stat().st_mode) == 0o700, "dir not 0700")
            check(stat.S_IMODE((base / "priv" / "k.db").stat().st_mode) == 0o600, "db not 0600")
            res = snapshot(sconn, base / "snaps" / "k.snap")
            check(stat.S_IMODE(Path(res["snapshot"]).stat().st_mode) == 0o600,
                  "snapshot not 0600")
            side = Path(res["snapshot"] + ".sha256").read_text().split()[0]
            check(side == _sha256_file(Path(res["snapshot"])) == res["sha256"],
                  "sha256 sidecar mismatch")
            sc = sqlite3.connect(res["snapshot"])
            n = sc.execute("SELECT count(*) FROM retention_class").fetchone()[0]
            sc.close()
            check(n == 1, "snapshot content wrong")
            real = base / "real"
            real.mkdir()
            (base / "link").symlink_to(real)
            raised = False
            try:
                secure_connect(base / "link" / "k.db")
            except kdb.KeystoneError:
                raised = True
            check(raised, "symlinked directory accepted")
            sconn.close()
    except Exception as exc:  # noqa: BLE001
        print("error: unexpected " + repr(exc))
        return 1
    if problems:
        print("error: " + "; ".join(problems))
        return 1
    print("ok")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="keystone_gate")
    ap.add_argument("--db", default=kdb.DEFAULT_DB)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("selftest")
    sub.add_parser("ingest").add_argument("file", help="JSON file, or - for stdin")
    sub.add_parser("sweep").add_argument("--as-of", default=None)
    sub.add_parser("snapshot").add_argument("dest")
    args = ap.parse_args(argv)
    if args.cmd == "selftest":
        return selftest()
    try:
        conn = secure_connect(args.db)
    except (kdb.KeystoneError, OSError, sqlite3.Error) as exc:
        print("error: " + str(exc), file=sys.stderr)
        return 1
    try:
        if args.cmd == "ingest":
            if args.file == "-":
                raw = sys.stdin.buffer.read(MAX_PAYLOAD_BYTES + 1)
            else:
                with open(args.file, "rb") as fh:
                    raw = fh.read(MAX_PAYLOAD_BYTES + 1)
            r = ingest(conn, raw)
            print(json.dumps({"accepted": r.accepted, "evidence_id": r.evidence_id,
                              "quarantine_id": r.quarantine_id, "reasons": list(r.reasons)}))
            return 0 if r.accepted else 3
        if args.cmd == "sweep":
            done = sweep_expired(conn, args.as_of)
            print("expired: " + str(len(done)))
            for uid in done:
                print(uid)
            return 0
        print(json.dumps(snapshot(conn, args.dest)))
        return 0
    except kdb.KeystoneError as exc:
        print("error: " + str(exc), file=sys.stderr)
        return 2
    except (OSError, sqlite3.Error) as exc:
        print("error: " + str(exc), file=sys.stderr)
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
# END keystone_gate.py
