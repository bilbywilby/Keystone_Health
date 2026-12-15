#!/usr/bin/env bash
set -euo pipefail
umask 077

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

echo "== py_compile =="
python3 -m py_compile research_engine.py tests/test_adversarial_research.py

echo "== ast stdlib purity =="
python3 - <<'PY'
import ast, sys
from pathlib import Path
allowed = set(sys.stdlib_module_names) | {"research_engine"}
for p in [Path('research_engine.py'), Path('tests/test_adversarial_research.py')]:
    tree = ast.parse(p.read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                assert a.name.split('.')[0] in allowed, a.name
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            assert node.module.split('.')[0] in allowed, node.module
print('ok')
PY

echo "== tests =="
python3 -m unittest -v tests.test_adversarial_research

echo "== smoke =="
python3 - <<'PY'
import tempfile, os
from pathlib import Path
from research_engine import ResearchEngine, ValidationError
with tempfile.TemporaryDirectory() as td:
    e = ResearchEngine(Path(td)/'out')
    e.plan_research({'topic':'Smoke','questions':['Q1']})
    s = e.log_source({'url':'https://example.com','title':'Ex','tier':'primary'})
    e.save_note({'step_id':'Q1','finding':'ok','source_ids':[s['source_id']]})
    r = e.compile_report({'executive_summary':'ok','filename_slug':'smoke'})
    assert Path(r['report_path']).exists()
    try:
        e.compile_report({'filename_slug':'../bad'})
        raise SystemExit('expected validation failure')
    except ValidationError:
        pass
print('smoke ok')
PY
