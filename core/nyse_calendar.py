"""NYSE full-day closures BY RULE, and "is this date a session" — standard library only.

Why this module exists (T-419). The eval harness took its holiday list from
`core.feature_foundry.features.calendar`, whose package needs PyYAML to import. The lean
paper image installs pandas, alpaca-py, pytz, scipy and pyarrow — no PyYAML — and the
import sat inside a broad `except` that returned an EMPTY list. In the cloud every holiday
was therefore a trading day, silently: Thanksgiving counted as a missed analyst note, and
"the last completed session" could be a day the market was shut. That list also ends in
2026, so a window reaching into 2027 would have been judged on weekdays alone.

A rule cannot go missing and does not run out: nothing is imported, nothing is read. The
cost is the one thing a rule cannot know — an UNSCHEDULED closure (a day of national
mourning, a storm). Such a day is a session here. Callers that need the broker's word use
the broker calendar (`paper_trader/market_calendar.py`).

VALID FROM 1998 (`FIRST_YEAR`); an earlier year is REFUSED (ValueError), not answered. The
list below is the one the NYSE has kept since 1998, the first year it closed for Martin
Luther King Jr. Day (plus Juneteenth from 2022). Earlier years had other lists: no King
holiday through 1997; Election Day closures until 1980; fixed-date holidays before 1971.
The first cut of this module applied today's list to any year, so it called the third
Monday of January a closure in 1990–1997 when the exchange was open. Nothing here asks
about those years — every caller passes dates of the forward record — and a rule that
returns a plausible, wrong list for a year nobody checked is the defect this module was
written to remove. So the range is stated and enforced rather than extended backwards.

The same rules are in `scripts/archive_options_snapshots.py` (a standalone script that
imports nothing from this repo, and has no such floor: its copy still lists a King holiday
before 1998, for years it never asks about). `tests/test_t419_nyse_calendar.py` holds the
two to the same dates from 1998 on, and both to the feature foundry's list for 2018–2026.
"""
from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache

FIRST_YEAR = 1998       # the first year the present list of closures was in force


def _easter(year: int) -> date:
    """Gregorian Easter Sunday (anonymous / Meeus-Jones-Butcher algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    ll = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * ll) // 451
    month = (h + ll - 7 * m + 114) // 31
    day = (h + ll - 7 * m + 114) % 31 + 1
    return date(year, month, day)


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def _last_weekday(year: int, month: int, weekday: int) -> date:
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    last = nxt - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def _observed(d: date) -> date:
    """NYSE observance: a Saturday holiday closes Friday, a Sunday holiday closes Monday."""
    if d.weekday() == 5:
        return d - timedelta(days=1)
    if d.weekday() == 6:
        return d + timedelta(days=1)
    return d


@lru_cache(maxsize=None)
def nyse_holidays(year: int) -> frozenset[date]:
    """The scheduled full-day NYSE closures of one year (nine before 2022, ten since).
    Raises ValueError for a year before ``FIRST_YEAR``: the rules here are not that year's."""
    if year < FIRST_YEAR:
        raise ValueError(f"nyse_calendar: no rules for {year} — the list of closures here "
                         f"holds from {FIRST_YEAR}")
    hol: set[date] = set()
    ny = date(year, 1, 1)
    if ny.weekday() == 6:
        hol.add(ny + timedelta(days=1))
    elif ny.weekday() < 5:
        hol.add(ny)          # a Saturday New Year's Day is not observed on Friday Dec 31
    hol.add(_nth_weekday(year, 1, 0, 3))            # Martin Luther King Jr. Day
    hol.add(_nth_weekday(year, 2, 0, 3))            # Washington's Birthday
    hol.add(_easter(year) - timedelta(days=2))      # Good Friday
    hol.add(_last_weekday(year, 5, 0))              # Memorial Day
    if year >= 2022:
        hol.add(_observed(date(year, 6, 19)))       # Juneteenth
    hol.add(_observed(date(year, 7, 4)))            # Independence Day
    hol.add(_nth_weekday(year, 9, 0, 1))            # Labor Day
    hol.add(_nth_weekday(year, 11, 3, 4))           # Thanksgiving
    hol.add(_observed(date(year, 12, 25)))          # Christmas
    return frozenset(hol)


def is_session(d: date) -> bool:
    """A weekday that is not a scheduled NYSE holiday. Raises ValueError for a date before
    ``FIRST_YEAR`` — weekends included: the answer for such a date is not known here."""
    return d not in nyse_holidays(d.year) and d.weekday() < 5


def has_session(after: date, through: date) -> bool:
    """Is there at least one session strictly after ``after`` and on or before ``through``?
    Stops at the first one, so a window of decades costs a few steps. Raises ValueError if
    it has to judge a date before ``FIRST_YEAR``."""
    d = after + timedelta(days=1)
    while d <= through:
        if is_session(d):
            return True
        d += timedelta(days=1)
    return False
