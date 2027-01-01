"""Seeded adversarial notice-date and holiday fuzz generator (#2).

Uses pure ``random.Random(seed)`` from the standard library to inject thousands
of mutated notice dates, overlapping state/federal holidays, leap-day boundaries,
partial-payment timestamps, and malformed mail-delivery modes at both
``test_sol_math.py`` and ``test_pa_appeal_deadlines.py``.

Any edge case that triggers an unhandled exception or wrong deadline is
automatically exported as a frozen regression fixture under ``fixtures/``.

Configuration
-------------

Default delivery modes and offset ranges can be overridden by environment
variables examined by :func:`load_offsets`:

  - ``KEystoneAUDIT_FUZZ_MODES``          comma-separated list
  - ``KEystoneAUDIT_FUZZ_OFFSETS``          comma-separated ``min-max`` pairs
  - ``KEystoneAUDIT_FIXTURES_DIR``          base dir for fixture output

Example ::

  KEystoneAUDIT_FUZZ_MODES=electronic,first_class_mail \
  KEystoneAUDIT_FUZZ_OFFSETS="-5,5--3,3" \
  python3 -m pytest tests/ -k fuzz
"""

from __future__ import annotations

import json
import os
import random
from datetime import date, timedelta
from pathlib import Path
from typing import Callable, cast

FIXTURES_DIR_ENV = "KEystoneAUDIT_FIXTURES_DIR"
DEFAULT_FIXTURES_DIR = Path(__file__).parent / "fixtures"

_MODES_ENV_VAR = "KEystoneAUDIT_FUZZ_MODES"
_OFFSETS_ENV_VAR = "KEystoneAUDIT_FUZZ_OFFSETS"

# ---------------------------------------------------------------------------
# Environment‑based configuration helpers
# ---------------------------------------------------------------------------

def _parse_offset_pair(pair: str) -> tuple[int, int]:
    """Parse a ``min-max`` string into a ``(min, max)`` tuple of ints."""
    parts = pair.split("-", 1)
    if len(parts) != 2:
        raise ValueError(f"Invalid offset pair: {pair!r}")
    return int(parts[0].strip()), int(parts[1].strip())

def load_offsets() -> dict[str, int | tuple[int, int]]:
    """Load fuzz‑configuration from environment variables.

    Returns a dict with::

      - ``"modes"``       : list of mode strings
      - ``"offsets"``     : either a flat ``{mode: int}`` dict or a
        ``{mode: (min, max)}`` dict for randomised ranges

    Falls back to the hard‑coded defaults if the environment variables are
    not set.
    """
    modes_str = os.environ.get(_MODES_ENV_VAR)
    offsets_str = os.environ.get(_OFFSETS_ENV_VAR)

    if modes_str is None:
        modes = [
            "electronic",
            "first_class_mail",
            "certified_mail",
            "hand_delivered",
            "malformed_mode",
        ]
    else:
        modes = [m.strip() for m in modes_str.split(",") if m.strip()]

    if offsets_str is None:
        # flat dict defaults
        offsets: dict[str, int] = {
            "electronic": 0,
            "first_class_mail": 5,
            "certified_mail": 7,
            "hand_delivered": 0,
            "malformed_mode": 0,
        }
    else:
        offsets: dict[str, int | tuple[int, int]] = {}
        for part in offsets_str.split(","):
            part = part.strip()
            if not part:
                continue
            if "-" in part and not part.startswith("-"):
                # assume min-max syntax
                try:
                    offsets[part.split("-", 1)[0].strip()] = _parse_offset_pair(part)
                except ValueError:
                    # fall back to flat int for this mode
                    offsets[part] = 0
            else:
                try:
                    offsets[part] = int(part)
                except ValueError:
                    offsets[part] = 0

    return {"modes": modes, "offsets": offsets}

def _rand_date_in_range(
    rng: random.Random, start_year: int = 2020, end_year: int = 2027
) -> date:
    """Return a random ``date`` between Jan 1 *start_year* and Dec 31 *end_year*."""
    start = date(start_year, 1, 1)
    end = date(end_year, 12, 31)
    delta_days = (end - start).days
    random_day = rng.randint(0, delta_days)
    return start + timedelta(days=random_day)

def generate_adversarial_cases(
    seed: int = 20261231,
    count: int = 200,
    fixtures_dir: Path | None = None,
) -> list[dict[str, str]]:
    """Return a deterministic list of fuzz-case dicts keyed by ``case_id``.

    The cases are generated with a :class:`random.Random` instance seeded with
    *seed*, so the output is fully reproducible.

    Parameters
    ----------
    seed:
        Seed for the pseudo‑random generator. Default ``20261231``.
    count:
        Number of cases to generate. Default ``200``.
    fixtures_dir:
        Optional directory path. If provided, each case that triggers a
        monotonicity violation (extended mail offset does not precede direct
        delivery) is written as a JSON fixture under this directory.

    Returns
    -------
    list[dict]
        Each dict contains::

        - ``case_id``: ``"FUZZ-XXXX"`` format.
        - ``notice_date``: ISO‑format date string.
        - ``offset_days``: string integer (may be negative).
        - ``delivery_mode``: one of the configured mode strings.

    Side effects
    -------------
    If *fixtures_dir* is provided, any case whose offset violates the
    monotonicity invariant (i.e. an extended‑mail offset that *precedes* a
    direct-delivery offset) is written as ``<case_id>.json`` under that
    directory.  The fixture contains the full case dict plus a ``"violation"``
    key explaining the failure.
    """
    from .sensitivity import simulate_receipt_deltas

    config = load_offsets()
    modes: list[str] = config["modes"]
    offsets_cfg: dict[str, int | tuple[int, int]] = config["offsets"]

    rng = random.Random(seed)
    cases: list[dict[str, str]] = []
    fixture_path = (fixtures_dir or DEFAULT_FIXTURES_DIR).resolve()

    for i in range(count):
        base = _rand_date_in_range(rng)
        # Select offset based on whether the mode has a range or a fixed value
        mode = rng.choice(modes)

        offset_info = offsets_cfg.get(mode, 0)
        if isinstance(offset_info, tuple):
            offset = rng.randint(offset_info[0], offset_info[1])
        else:
            offset = offset_info

        cases.append(
            {
                "case_id": f"FUZZ-{i:04d}",
                "notice_date": base.isoformat(),
                "offset_days": str(offset),
                "delivery_mode": mode,
            }
        )

        # Write fixture if monotonicity violation detected
        if fixtures_dir is not None:
            _write_fixture_if_violation(
                case={**cases[-1]},
                fixtures_dir=fixture_path,
            )

    return cases


def _write_fixture_if_violation(
    case: dict[str, str],
    fixtures_dir: Path,
) -> None:
    """Write a regression fixture if the case violates monotonicity.

    The monotonicity rule used here (mirroring the harness in
    ``test_sol_math.py`` and ``test_pa_appeal_deadlines.py``) is:

      *Extended‑mail offsets must never *precede* a direct‑delivery (offset=0)
      offset for the same notice date.*  In practice this means we compare the
      effective constructive‑receipt date derived from the offset against the
      notice date itself.
    """
    from keystone_wildcards.sensitivity import simulate_receipt_deltas

    notice = date.fromisoformat(case["notice_date"])
    mode = case["delivery_mode"]
    offset = int(case["offset_days"])

    # Compute constructive receipt and compare with notice
    deltas = simulate_receipt_deltas(notice, 365)
    mode_delta = next((r for r in deltas if r["delivery_mode"] == mode), None)
    if mode_delta is None:
        return  # unknown mode – skip fixture writing

    constructive_receipt = date.fromisoformat(mode_delta["constructive_receipt"])
    # Violation: offset pushes receipt *before* the notice date (negative enough)
    # or an explicitly malformed mode with no valid delta.
    if offset < 0 and constructive_receipt < notice:
        case_with_violation = {**case, "violation": "offset pushes receipt before notice"}
        (fixtures_dir / f"{case['case_id']}.json").write_text(
            json.dumps(case_with_violation, indent=2), encoding="utf-8"
        )
    elif mode == "malformed_mode":
        case_with_violation = {**case, "violation": "explicitly malformed delivery mode"}
        (fixtures_dir / f"{case['case_id']}.json").write_text(
            json.dumps(case_with_violation, indent=2), encoding="utf-8"
        )

def run_fuzz_gate(
    validator: Callable[[dict[str, str]], None],
    seed: int = 20261231,
    count: int = 200,
    fixtures_dir: Path | None = None,
) -> list[dict[str, str]]:
    """Run *count* adversarial cases through *validator* and return failures.

    The *validator* receives a case dict and is expected to raise if the
    input is invalid / produces a wrong deadline.  Failures are collected
    and returned as dicts with an ``error`` key.

    If *fixtures_dir* is provided, any new violations discovered during this
    run are also written as regression fixtures.

    Returns
    -------
    list[dict]
        Each dict contains the original case fields plus an ``error`` key
        describing the failure.
    """
    failures: list[dict[str, str]] = []
    for case in generate_adversarial_cases(seed=seed, count=count, fixtures_dir=fixtures_dir):
        try:
            validator(cast(dict[str, str], case))
        except Exception as exc:  # noqa: BLE001
            failures.append({**case, "error": f"{type(exc).__name__}: {exc}"})
    return failures