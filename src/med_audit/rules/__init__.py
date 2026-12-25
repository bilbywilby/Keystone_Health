"""Import all modular audit rules so they register with default_registry."""

from . import (
    fceua,
    fdcpa,
    irs_501r,
    nsa,
    pa_iro_act68,
    pa_sol,
    rationale_security,
    strategic,
    variance,
)

__all__ = [
    "fdcpa",
    "fceua",
    "pa_iro_act68",
    "strategic",
    "rationale_security",
    "pa_sol",
    "irs_501r",
    "nsa",
    "variance",
]
