"""Contract tests for `src/plugin_loader.py` when `PyYAML` is absent.

Adapted to the real loader in this project (`YAMLPluginLoader`, `ConfigValidationError`):

1. Valid JSON payloads still parse cleanly with the `yaml` import blocked.
2. Non-JSON YAML payloads fail explicitly with the fixture path and the
   "PyYAML unavailable" contract instead of silently returning empty rules.
3. Malformed JSON payloads fail explicitly for the same reason.

The CLI layer (`src/cli.py`) prefixes these errors with "CONFIG ERROR:".
"""

from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path
from typing import Any

import pytest

from src.plugin_loader import ConfigValidationError, ExtendedSolRule, YAMLPluginLoader


def _load_plugin_loader_without_yaml(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Make `import yaml` fail.

    The loader imports yaml lazily inside its parser, so blocking the module
    in sys.modules is enough - no module reload (and no class identity churn).
    """
    monkeypatch.setitem(sys.modules, "yaml", None)
    return importlib.import_module("src.plugin_loader")


def _valid_payload() -> dict[str, Any]:
    return {
        "version": "1.0",
        "rules": {
            "pa_sol_check": {
                "enabled": False,
                "sol_years": 4,
                "moratorium_days": 120,
                "pass_band_max": 15.0,
                "audit_band_max": 40.0,
            }
        },
    }


def test_plugin_loader_json_fallback_succeeds_without_pyyaml(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    loader_mod = _load_plugin_loader_without_yaml(monkeypatch)
    cfg_path = tmp_path / "rules_config.json"
    cfg_path.write_text(json.dumps(_valid_payload(), indent=2) + "\n", encoding="utf-8")

    registry = loader_mod.YAMLPluginLoader.load_from_file(cfg_path)

    rule = registry.get("PA_SOL_CHECK")
    assert isinstance(rule, ExtendedSolRule)
    # Full field parity: partial deserialization must not mask schema drift.
    assert rule.rule_id == "PA_SOL_CHECK"
    assert rule.statute_citation == "42 Pa.C.S. § 5525(a)"
    assert rule.enabled is False
    assert rule.sol_years == 4
    assert rule.moratorium_days == 120
    assert rule.pass_band_max == 15.0
    assert rule.audit_band_max == 40.0


def test_plugin_loader_rejects_yaml_explicitly_without_pyyaml(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    loader_mod = _load_plugin_loader_without_yaml(monkeypatch)
    cfg_path = tmp_path / "rules_config.yaml"
    cfg_path.write_text(
        "version: '1.0'\nrules:\n  pa_sol_check:\n    enabled: true\n",
        encoding="utf-8",
    )

    with pytest.raises(ConfigValidationError) as exc_info:
        loader_mod.YAMLPluginLoader.load_from_file(cfg_path)

    message = str(exc_info.value)
    assert str(cfg_path) in message
    assert "PyYAML unavailable" in message
    assert "not valid JSON" in message


def test_plugin_loader_rejects_malformed_json_without_pyyaml(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    loader_mod = _load_plugin_loader_without_yaml(monkeypatch)
    cfg_path = tmp_path / "broken_config.json"
    cfg_path.write_text("{not valid json", encoding="utf-8")

    with pytest.raises(ConfigValidationError) as exc_info:
        loader_mod.YAMLPluginLoader.load_from_file(cfg_path)

    message = str(exc_info.value)
    assert str(cfg_path) in message
    assert "PyYAML unavailable" in message


def test_plugin_loader_with_yaml_present_accepts_yaml(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    yaml = pytest.importorskip("yaml")
    monkeypatch.delitem(sys.modules, "yaml", raising=False)
    loader_mod = importlib.import_module("src.plugin_loader")

    cfg_path = tmp_path / "rules_config.yaml"
    cfg_path.write_text(yaml.safe_dump(_valid_payload()), encoding="utf-8")

    registry = loader_mod.YAMLPluginLoader.load_from_file(cfg_path)
    assert isinstance(registry.get("PA_SOL_CHECK"), ExtendedSolRule)
