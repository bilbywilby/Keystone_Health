"""Tests for the independent CMS MPFS golden calculator."""

import importlib.util
import json
import stat
import subprocess
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "scripts" / "cms_golden_calc.py"


def _load_module():
    assert SCRIPT_PATH.is_file(), f"Missing script: {SCRIPT_PATH}"
    spec = importlib.util.spec_from_file_location("cms_golden_calc", str(SCRIPT_PATH))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write_csvs(tmp_path: Path) -> tuple[Path, Path]:
    pprrvu = tmp_path / "PPRRVU.csv"
    pprrvu.write_text(
        "HCPCS,MOD,WORKRVU,NONFACPE RVU,FACILITYPE RVU,MPRVU,CONVFACTOR\n"
        "99213,,1.30,0.80,0.50,0.10,32.3465\n",
        encoding="utf-8",
    )
    gpci = tmp_path / "GPCI.csv"
    gpci.write_text(
        "State,Locality Number,PW GPCI (with 1.0 floor),"
        "PW GPCI (without 1.0 floor),PE GPCI,MP GPCI\n"
        "PA,01,1.000,0.960,0.980,0.750\n",
        encoding="utf-8",
    )
    return pprrvu, gpci


def _run_csv_cli(
    pprrvu: Path, gpci: Path, out: Path, *extra: str
) -> subprocess.CompletedProcess:
    return subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            str(pprrvu),
            str(gpci),
            "--state",
            "PA",
            "--loc",
            "01",
            "--codes",
            "99213",
            "--out",
            str(out),
            *extra,
        ],
        capture_output=True,
        text=True,
    )


def test_atomic_write_json_mode_0600_and_content(tmp_path):
    mod = _load_module()
    assert hasattr(mod, "atomic_write_json")

    out_dir = tmp_path / "out_dir"
    out_dir.mkdir(mode=0o700)
    out_file = out_dir / "summary.json"

    payload = {"rows": [{"code": "99213", "amount": "123.46"}]}
    returned = mod.atomic_write_json(str(out_file), payload)
    target = Path(returned) if returned else out_file

    assert target.is_file()
    assert stat.S_IMODE(target.stat().st_mode) == 0o600
    assert json.loads(target.read_text(encoding="utf-8")) == payload


def test_decimal_round_half_up_exact_values():
    q = Decimal("0.01")
    assert Decimal("1.005").quantize(q, rounding=ROUND_HALF_UP) == Decimal("1.01")
    assert Decimal("1.004").quantize(q, rounding=ROUND_HALF_UP) == Decimal("1.00")
    assert Decimal("2.345").quantize(q, rounding=ROUND_HALF_UP) == Decimal("2.35")


def test_cli_csv_summary_schema_and_0600_output(tmp_path):
    pprrvu, gpci = _write_csvs(tmp_path)
    out_file = tmp_path / "out.json"

    proc = _run_csv_cli(pprrvu, gpci, out_file, "--pw", "nofloor")
    assert proc.returncode == 0, f"stderr={proc.stderr!r} stdout={proc.stdout!r}"
    assert out_file.is_file()
    assert stat.S_IMODE(out_file.stat().st_mode) == 0o600

    summary = json.loads(out_file.read_text(encoding="utf-8"))
    assert summary["state"] == "PA"
    assert summary["loc"] == "01"
    assert summary["pw_mode"] == "nofloor"
    assert summary["gpci"] == {"pw": "0.960", "pe": "0.980", "mp": "0.750"}
    assert len(summary["pprrvu_sha256"]) == 64
    assert len(summary["gpci_sha256"]) == 64
    rows = summary["rows"]
    assert len(rows) == 2
    by_setting = {row["setting"]: row for row in rows}
    assert by_setting["nonfac"]["paid"] == "68.15"
    assert by_setting["fac"]["paid"] == "58.64"


def test_cli_requires_pw_when_multiple_pw_columns(tmp_path):
    pprrvu, gpci = _write_csvs(tmp_path)
    proc = _run_csv_cli(pprrvu, gpci, tmp_path / "out.json")
    assert proc.returncode != 0
    assert "multiple PW GPCI columns" in proc.stderr


def test_cli_missing_input_file_exits_nonzero(tmp_path):
    _, gpci = _write_csvs(tmp_path)
    proc = _run_csv_cli(tmp_path / "missing.csv", gpci, tmp_path / "out.json")
    assert proc.returncode != 0


def test_cli_malformed_csv_exits_nonzero(tmp_path):
    pprrvu, gpci = _write_csvs(tmp_path)
    bad = tmp_path / "bad.csv"
    bad.write_text("this,is,not,a,valid,header\n1,2,3,4,5,6\n", encoding="utf-8")
    proc = _run_csv_cli(bad, gpci, tmp_path / "out.json", "--pw", "nofloor")
    assert proc.returncode != 0
    assert "header row not found" in proc.stderr


def test_cli_non_numeric_rvu_exits_nonzero(tmp_path):
    pprrvu, gpci = _write_csvs(tmp_path)
    text = pprrvu.read_text(encoding="utf-8").replace("1.30", "not-a-number", 1)
    pprrvu.write_text(text, encoding="utf-8")
    proc = _run_csv_cli(pprrvu, gpci, tmp_path / "out.json", "--pw", "nofloor")
    assert proc.returncode != 0
    assert "non-numeric" in proc.stderr


def test_cli_missing_required_args_exits_nonzero():
    proc = subprocess.run(
        [sys.executable, str(SCRIPT_PATH)], capture_output=True, text=True
    )
    assert proc.returncode != 0
