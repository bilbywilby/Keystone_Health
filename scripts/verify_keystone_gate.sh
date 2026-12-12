#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/.."
F=scripts/keystone_gate.py
fail() { echo "error: $1" >&2; exit 1; }
./scripts/verify_keystone_db.sh >/dev/null 2>&1 || fail "keystone_db.py failed its own verify"
[ -f "$F" ] || fail "missing $F"
n=$(wc -l < "$F")
[ "$n" -ge 200 ] || fail "$F looks truncated ($n lines)"
tail -n 1 "$F" | grep -qxF '# END keystone_gate.py' || fail "$F missing end sentinel"
for s in 'def ingest' 'def sweep_expired' 'def secure_connect' 'def snapshot' \
         'os.umask(0o077)' 'ALLOWED_FIELDS' 'PRAGMA integrity_check' 'os.replace' \
         'CREATE TABLE IF NOT EXISTS quarantine' 'k.legal_hold = 0' 'KEEP_BODIES'; do
  grep -qF -- "$s" "$F" || fail "missing expected string: $s"
done
if grep -nE "execute(script)?\(f[\"']" "$F"; then fail "string-built SQL found"; fi
python3 -c 'import ast,sys; ast.parse(open(sys.argv[1]).read())' "$F" || fail "syntax error"
out=$(python3 "$F" selftest 2>&1)
[ "$(printf '%s\n' "$out" | tail -n 1)" = "ok" ] || { echo "$out" >&2; fail "selftest"; }
echo ok
