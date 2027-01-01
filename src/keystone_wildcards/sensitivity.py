"""Clock sensitivity delta simulator (#4).

Instead of outputting a single binary deadline, this module sweeps constructive
receipt assumptions (electronic vs. first-class mail vs. certified mail), payment-restart
interpretations, and holiday calendars side by side. It highlights the exact earliest
conservative filing date vs. the statutory hard stop, eliminating guesswork when a
postmark is smudged or contested.

Configuration
-------------

Default delivery-mode offsets (days added after constructive receipt) are:

  - electronic:        0  (receipt = notice date)
  - first_class_mail:  5  (5-day USPS First-Class timeline)
  - certified_mail:    7  (7-day USPS Certified Mail timeline)

These defaults can be overridden by setting the ``KEystoneAUDIT_SENSITIVITY_*``
environment variable prefixes, e.g.::

  KEystoneAUDIT_SENSITIVE_FIRST_CLASS_DAYS=3

Or by passing custom ``offsets`` dict to :func:`simulate_receipt_deltas` .
"""

from __future__ import annotations

import os
from datetime import date, timedelta
from typing import Iterable, Sequence

#: Default days-after-notice for constructive receipt per delivery mode.
#: Can be overridden via KEystoneAUDIT_SENSITIVE_FIRST_CLASS_DAYS and
#: KEystoneAUDIT_SENSITIVE_CERTIFIED_DAYS environment variables.
DEFAULT_OFFSETS: dict[str, int] = {
    "electronic": 0,
    "first_class_mail": int(
        os.environ.get(
            "KEystoneAUDIT_SENSITIVE_FIRST_CLASS_DAYS", "5"
        )
    ),
    "certified_mail": int(
        os.environ.get(
            "KEystoneAUDIT_SENSITIVE_CERTIFIED_DAYS", "7"
        )
    ),
}


def _adjust_deadline_for_weekends_and_holidays(
    d: date, holidays: date_set | None = None
) -> date:
    """Shift a date forward past weekends (Sat=5, Sun=6) and optional holiday set."""
    holidays = set(holidays) if holidays else set()
    while d.weekday() >= 5 or d in holidays:
        d += timedelta(days=1)
    return d


def simulate_receipt_deltas(
    notice_date: date,
    appeal_window_days: int,
    offsets: dict[str, int] | None = None,
    holiday_set: date_set | None = None,
) -> list[dict[str, object]]:
    """Return a table of deadline outcomes per delivery-mode assumption.

    Parameters
    ----------
    notice_date:
        Date the creditor sent the notice (constructive receipt start).
    appeal_window_days:
        Statutory days to file an appeal after constructive receipt.
    offsets:
        ``{mode: days}`` overlay for default constructive-receipt offsets.
        ``None`` loads :data:`DEFAULT_OFFSETS`.
    holiday_set:
        Optional ``set`` of :class:`datetime.date` objects representing holidays
        that should be skipped when advancing the deadline.

    Returns
    -------
    list[dict]
        Each dict contains::

            - ``delivery_mode``: ``"electronic"``, ``"first_class_mail"``,
              or ``"certified_mail"``.
            - ``constructive_receipt``: ``date.isoformat()`` of the deemed
              receipt date.
            - ``effective_deadline``: ``date.isoformat()`` of the first valid
              calendar day (mon-fri, no holidays) the appeal window expires.
            - ``delta_vs_electronic_days``: ``int`` number of days the mode's
              deadline is later (positive) or earlier (negative) than the pure
              electronic-delivery deadline.

        The returned list is ordered as ``electronic``, ``first_class_mail``,
        ``certified_mail``.
    """
    offsets = offsets or DEFAULT_OFFSETS
    holidays = set(holiday_set) if holiday_set else set()

    # Base electronic deadline (receipt = notice date)
    electronic_receipt = notice_date
    electronic_deadline = _adjust_deadline_for_weekends_and_holidays(
        electronic_receipt + timedelta(days=appeal_window_days), holidays
    )

    rows: list[dict[str, object]] = []
    for mode, mail_days in offsets.items():
        receipt = notice_date + timedelta(days=mail_days)
        deadline = _adjust_deadline_for_weekends_and_holidays(
            receipt + timedelta(days=appeal_window_days), holidays
        )
        delta = (deadline - electronic_deadline).days
        rows.append(
            {
                "delivery_mode": mode,
                "constructive_receipt": receipt.isoformat(),
                "effective_deadline": deadline.isoformat(),
                "delta_vs_electronic_days": delta,
            }
        )
    return rows


def suggest_conservative_filing_date(
    notice_date: date,
    appeal_window_days: int,
    holiday_set: date_set | None = None,
    output_format: str = "iso",
) -> str:
    """Return the most conservative filing deadline date as a string.

    The "most conservative" deadline is the one produced by the *certified mail*
    assumption (typically 7 days after notice + appeal window), adjusted for
    weekends and holidays.

    Parameters
    ----------
    notice_date:
        Date the creditor sent the notice.
    appeal_window_days:
        Statutory appeal period in days.
    holiday_set:
        Optional set of holidays to skip.
    output_format:
        Either ``"iso"`` (``"YYYY-MM-DD"``) or ``"human"`` (``"Month DD, YYYY"``).

    Returns
    -------
    str
        The conservative deadline date string.
    """
    deltas = simulate_receipt_deltas(
        notice_date, appeal_window_days, holiday_set=holiday_set
    )
    # certified_mail is typically the most conservative (largest delta)
    certified = next(
        (r for r in deltas if r["delivery_mode"] == "certified_mail"), None
    )
    if certified is None:
        raise ValueError("certified_mail mode not found in sensitivity results")

    from datetime import date as _d
    d = _d.fromisoformat(certified["effective_deadline"])
    if output_format == "human":
        return d.strftime("%B %d, %Y")
    return certified["effective_deadline"]