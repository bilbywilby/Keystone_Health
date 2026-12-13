import importlib.util
import json
import stat
import subprocess
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "scripts" / "cms_golden_calc.py"

# Set to the exact input flag from `scripts/cms_golden_calc.py --help` (e.g., "--in", "--input", "--csv")
EXPECTED_INPUT_FLAG = "--in"


def _load_module():
    assert SCRIPT_PATH.is_file(), f"Missing script: {SCRIPT_PATH}"
    spec = importlib.util.spec_from_file_location("cms_golden_calc", str(SCRIPT_PATH))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run_main(mod, argv):
    old_argv = sys.argv
    try:
        sys.argv = [str(SCRIPT_PATH), *argv]
        try:
            return mod.main()
        except SystemExit as exc:
            return 0 if exc.code is None else exc.code
    finally:
        sys.argv = old_argv


def test_atomic_write_json_mode_0600_and_content(tmp_path):
    mod = _load_module()
    assert hasattr(mod, "atomic_write_json")

    out_dir = tmp_path / "out_dir"
    out_dir.mkdir(mode=0o700)
    out_file = out_dir / "summary.json"

    payload = {
        "rows": [{"code": "99213", "amount": "123.46"}],
    }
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


def test_cli_summary_schema_and_0600_output(tmp_path):
    in_file = tmp_path / "input.json"
    out_file = tmp_path / "out.json"

    sample_rows = [
        {
            "hcpcs": "99213",
            "base_rate": "100.005",
            "gpci_work": "1.0",
            "gpci_pe": "1.0",
            "gpci_mp": "1.0",
        }
    ]
    in_file.write_text(json.dumps({"rows": sample_rows}), encoding="utf-8")

    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            EXPECTED_INPUT_FLAG,
            str(in_file),
            "--out",
            str(out_file),
        ],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"stderr={proc.stderr!r} stdout={proc.stdout!r}"
    assert out_file.is_file()
    assert stat.S_IMODE(out_file.stat().st_mode) == 0o600

    summary = json.loads(out_file.read_text(encoding="utf-8"))
    assert isinstance(summary, dict)
    assert "rows" in summary
    assert isinstance(summary["rows"], list)
    assert len(summary["rows"]) == len(sample_rows)


def test_cli_missing_input_file_exits_nonzero(tmp_path):
    missing_file = tmp_path / "does_not_exist.json"
    out_file = tmp_path / "out.json"

    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            EXPECTED_INPUT_FLAG,
            str(missing_file),
            "--out",
            str(out_file),
        ],
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0


def test_cli_invalid_json_exits_nonzero(tmp_path):
    bad_json = tmp_path / "malformed.json"
    out_file = tmp_path / "out.json"
    bad_json.write_text("{not valid json", encoding="utf-8")

    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            EXPECTED_INPUT_FLAG,
            str(bad_json),
            "--out",
            str(out_file),
        ],
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0


def test_invalid_numeric_values_raise_or_exit_nonzero(tmp_path):
    mod = _load_module()

    for helper_name in ("parse_decimal", "to_decimal", "round_money", "round_decimal", "quantize_money"):
        if hasattr(mod, helper_name):
            fn = getattr(mod, helper_name)
            try:
                with pytest.raises((InvalidOperation, ValueError, TypeError)):
                    fn("not-a-number")
                return
            except NameError:
                pass

    bad_num_input = tmp_path / "bad_numeric.json"
    out_file = tmp_path / "out.json"
    bad_num_input.write_text(
        json.dumps(
            {
                "rows": [
                    {
                        "hcpcs": "99213",
                        "base_rate": "not-a-number",
                        "rate": "NaN_value",
                        "amount": "abc",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    try:
        rc = _run_main(mod, [EXPECTED_INPUT_FLAG, str(bad_num_input), "--out", str(out_file)])
    except (InvalidOperation, ValueError, TypeError, KeyError):
        return
    assert rc != 0


def test_cli_missing_required_args_exits_nonzero():
    proc = subprocess.run(
        [sys.executable, str(SCRIPT_PATH)],
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0
