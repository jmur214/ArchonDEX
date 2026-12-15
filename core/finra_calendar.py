# core/finra_calendar.py
"""FINRA's short-interest settlement dates, and when each file can be expected. Pure rules.

WHY (T-432). The short-interest file carries its settlement date in its NAME, so a puller
that guesses the date wrong never learns that a file existed. The archive missed
2026-08-14 and 2026-11-13 — the 15th of both months fell on a weekend — and nothing said so.

THE RULES, for a month:
  mid-month   the 15th, or the last business day before it when the 15th is not one;
  month-end   the last business day.
A business day is an NYSE session (core/nyse_calendar.py): Good Friday, Juneteenth and the
rest are not business days; Columbus Day and Veterans Day are.

WHAT WAS CHECKED (2026-12-15; the evidence is locked in tests/fixtures/t432_finra/):
  - every calendar day from 2020-12-01 to 2026-12-15 was asked for on FINRA's file host. It
    holds 144 files, and these rules name exactly those 144 dates: no date missing, none
    extra. Holiday cases inside that span: Good Friday on the 15th (2022-04-14) and at month
    end (2024-03-28), MLK Day (2021-01-15 is a session; 2024-01-12), Presidents Day
    (2021-02-12), Memorial Day (2021-05-28).
  - FINRA's own reporting schedule (2026-11-13 to 2027-12-31, 28 settlement dates) gives the
    same settlement dates, and a PUBLICATION date that is the 7th business day after
    settlement, in 28 of 28.

WHEN THE FILE APPEARS is not the publication date. The file host gets it later: on the first
MONDAY after the publication date, about 10:00–11:00 UTC. Evidence: (a) the laptop's daily
pull logs (2026-07 to 2026-11) show when eight files first landed: seven on that Monday, one
on the Tuesday (the laptop has no run on the Monday); (b) of the 81 files whose Last-Modified
is an individual upload (since 2023-07-31) 74 carry exactly that Monday, three are earlier
by three to five days, and four are later. What could NOT be checked: Last-Modified is the LAST
upload, so a later one may be a correction of a file that was on time (2026-10-30 is: it landed on
its Monday and was re-uploaded eight days later), and nobody recorded the first appearance of
the rest. FINRA states no promise about the file host. ``file_due`` is therefore an observed
rule, and ``OVERDUE_SESSIONS`` gives it slack before an absence is called a fault.
"""
from __future__ import annotations

from datetime import date, timedelta

from core.nyse_calendar import is_session

PUBLICATION_SESSIONS = 7     # FINRA's schedule: published the 7th business day after settlement
OVERDUE_SESSIONS = 2         # sessions after the due Monday before an absence is a fault


def _on_or_before(d: date) -> date:
    while not is_session(d):
        d -= timedelta(days=1)
    return d


def add_sessions(d: date, n: int) -> date:
    """The ``n``-th business day strictly after ``d`` (``n`` >= 1)."""
    if n < 1:
        raise ValueError(f"finra_calendar: n must be at least 1, got {n}")
    while n:
        d += timedelta(days=1)
        n -= is_session(d)
    return d


def month_settlements(year: int, month: int) -> tuple[date, date]:
    """(mid-month, month-end) settlement dates of one month."""
    first_of_next = date(year + (month == 12), month % 12 + 1, 1)
    return (_on_or_before(date(year, month, 15)),
            _on_or_before(first_of_next - timedelta(days=1)))


def settlement_dates(start: date, end: date) -> list[date]:
    """Every settlement date from ``start`` to ``end``, both included, oldest first."""
    out: list[date] = []
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        out += [d for d in month_settlements(year, month) if start <= d <= end]
        year, month = year + (month == 12), month % 12 + 1
    return out


def publication_date(settlement: date) -> date:
    """The day FINRA's schedule gives for publishing this settlement date's data."""
    return add_sessions(settlement, PUBLICATION_SESSIONS)


def file_due(settlement: date) -> date:
    """The first Monday strictly after the publication date: when the file has appeared on
    FINRA's file host (see the module docstring for what that rests on)."""
    published = publication_date(settlement)
    return published + timedelta(days=7 - published.weekday())


def file_overdue_after(settlement: date) -> date:
    """The last day on which the file's absence is still ordinary."""
    return add_sessions(file_due(settlement), OVERDUE_SESSIONS)
