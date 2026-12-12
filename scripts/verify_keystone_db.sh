#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/.."
F=scripts/keystone_db.py
fail() { echo "error: $1" >&2; exit 1; }
[ -f "$F" ] || fail "missing $F"
n=$(wc -l < "$F")
[ "$n" -ge 150 ] || fail "$F looks truncated ($n lines)"
tail -n 1 "$F" | grep -qxF '# END keystone_db.py' || fail "$F missing end sentinel"
for s in 'PRAGMA foreign_keys = ON' 'BEGIN IMMEDIATE' \
         'CREATE TABLE IF NOT EXISTS retention_class' \
         'CREATE TABLE IF NOT EXISTS evidence_record' \
         'CREATE TABLE IF NOT EXISTS audit_log' \
         'audit_log_no_update' 'audit_log_no_delete' 'def selftest'; do
  grep -qF -- "$s" "$F" || fail "missing expected string: $s"
done
if grep -nE "execute(script)?\(f[\"']" "$F"; then fail "string-built SQL found"; fi
python3 -c 'import ast,sys; ast.parse(open(sys.argv[1]).read())' "$F" || fail "syntax error"
out=$(python3 "$F" selftest 2>&1)
[ "$(printf '%s\n' "$out" | tail -n 1)" = "ok" ] || { echo "$out" >&2; fail "selftest"; }
echo ok
