"""T-419 round 3 (N-1) — the session calendar the eval harness and the event desk read.

The harness took its holidays from the feature foundry's list behind a broad `except`. That
import needs PyYAML; the lean paper image (pandas, alpaca-py, pytz, scipy, pyarrow) has
none, so in the cloud the list was EMPTY and every holiday was a trading day — silently.
The list also ends in 2026.

Locked here:
  * `core.nyse_calendar` is rules over the date, standard library only — it cannot be
    missing and does not run out;
  * it gives the same dates as the three other holiday sources in the repo;
  * the harness still knows a holiday when PyYAML cannot be imported (the cloud's state).
"""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys
from datetime import date, timedelta

import pytest

from core.nyse_calendar import FIRST_YEAR, has_session, is_session, nyse_holidays

CHECKOUT = pathlib.Path(__file__).resolve().parents[1]


def _python(code: str) -> subprocess.CompletedProcess:
    """Run ``code`` in a fresh interpreter rooted at this checkout."""
    return subprocess.run([sys.executable, "-c", code], cwd=CHECKOUT, capture_output=True,
                          text=True, env={**os.environ, "PYTHONPATH": str(CHECKOUT)})


# ── the rules, on dates anyone can check ───────────────────────────────────────────────
@pytest.mark.parametrize("day,why", [
    (date(2026, 11, 26), "Thanksgiving"),
    (date(2026, 12, 25), "Christmas"),
    (date(2026, 7, 3), "Independence Day falls on a Saturday: closed the Friday"),
    (date(2027, 1, 1), "New Year's Day"),
    (date(2027, 3, 26), "Good Friday"),
    (date(2027, 6, 18), "Juneteenth falls on a Saturday: closed the Friday"),
    (date(2027, 12, 24), "Christmas falls on a Saturday: closed the Friday"),
    (date(2023, 1, 2), "New Year's Day falls on a Sunday: closed the Monday"),
])
def test_a_scheduled_closure_is_not_a_session(day, why):
    assert day in nyse_holidays(day.year) and not is_session(day), why


@pytest.mark.parametrize("day,why", [
    (date(2026, 11, 25), "the Wednesday before Thanksgiving"),
    (date(2026, 11, 27), "the Friday after Thanksgiving (a half day is a session)"),
    (date(2021, 12, 31), "a Saturday New Year's Day is not observed on the Friday"),
    (date(2021, 6, 18), "no Juneteenth closure before 2022"),
])
def test_a_trading_day_is_a_session(day, why):
    assert is_session(day), why


@pytest.mark.parametrize("day", [date(2026, 11, 28), date(2026, 11, 29)])
def test_a_weekend_day_is_not_a_session(day):
    assert not is_session(day)


@pytest.mark.parametrize("year,n", [(2021, 9), (2022, 9), (2026, 10), (2027, 10), (2040, 10)])
def test_every_year_has_its_closures(year, n):
    """Nine or ten a year — 2022 has nine because its New Year's Day fell on a Saturday."""
    got = nyse_holidays(year)
    assert len(got) == n and all(d.year == year and d.weekday() < 5 for d in got)


# ── a window that holds a session, and one that does not ───────────────────────────────
@pytest.mark.parametrize("after,through,expected", [
    (date(2026, 11, 27), date(2026, 11, 28), False),    # Friday -> Saturday
    (date(2026, 11, 28), date(2026, 11, 29), False),    # Saturday -> Sunday
    (date(2026, 11, 27), date(2026, 11, 29), False),    # Friday -> Sunday
    (date(2026, 11, 25), date(2026, 11, 26), False),    # Wednesday -> Thanksgiving
    (date(2026, 12, 31), date(2027, 1, 3), False),      # into New Year's Day and a weekend
    (date(2026, 11, 27), date(2026, 11, 30), True),     # Friday -> Monday
    (date(2026, 11, 24), date(2026, 11, 26), True),     # holds the Wednesday
    (date(2026, 11, 25), date(2026, 11, 27), True),     # holds the Friday after
    (date(2026, 11, 24), date(2026, 11, 24), False),    # an empty window
    (date(2026, 12, 1), date(2026, 11, 24), False),     # a reversed one
    (date(2026, 11, 24), date(2099, 12, 31), True),     # decades: stops at the first session
])
def test_has_session_is_strictly_after_and_through(after, through, expected):
    assert has_session(after, through) is expected


# ── one calendar: the other sources in the repo give the same dates ────────────────────
def test_the_rules_give_the_feature_foundrys_published_list():
    foundry = pytest.importorskip("core.feature_foundry.features.calendar")
    rule = frozenset().union(*(nyse_holidays(y) for y in range(2018, 2027)))
    assert rule == foundry.US_MARKET_HOLIDAYS and len(rule) == 85


def test_the_paper_loops_offline_calendar_is_these_rules():
    """T-448: it held its own typed list for 2026 only; a list runs out, a rule does not."""
    from paper_trader.market_calendar import MarketCalendar
    cal = MarketCalendar()
    d = date(2026, 1, 1)
    while d < date(2029, 1, 1):
        assert cal.is_trading_day(d) == (d.weekday() < 5 and d not in nyse_holidays(d.year)), d
        d += timedelta(days=1)


def test_the_rules_are_the_options_archivers_rules():
    """`scripts/archive_options_snapshots.py` is a standalone script with its own copy of the
    rules. The two must not drift."""
    opt = pytest.importorskip("scripts.archive_options_snapshots")
    for year in range(FIRST_YEAR, 2061):
        assert nyse_holidays(year) == opt.nyse_holidays(year), year


# ── valid from 1998: an earlier year is refused, not answered (round 4, N-2) ───────────
def test_the_first_year_is_1998_the_first_king_holiday():
    """The NYSE first closed for Martin Luther King Jr. Day on 1998-01-19. That year is the
    first whose list is the one these rules compute."""
    assert FIRST_YEAR == 1998
    assert date(1998, 1, 19) in nyse_holidays(1998) and not is_session(date(1998, 1, 19))
    assert len(nyse_holidays(1998)) == 9
    assert is_session(date(1998, 1, 20))


@pytest.mark.parametrize("year", [1997, 1990, 1980, 1968, 1900, 0, -5])
def test_a_year_before_1998_has_no_rules_here(year):
    """1997-01-20 was the third Monday of January and the exchange was OPEN. Today's list
    applied to that year called it a closure. The module refuses the year instead."""
    with pytest.raises(ValueError, match="holds from 1998"):
        nyse_holidays(year)


@pytest.mark.parametrize("day", [date(1997, 1, 20), date(1997, 12, 31), date(1997, 12, 27),
                                 date(1990, 6, 15)])
def test_a_date_before_1998_is_not_judged(day):
    """Weekdays and weekends alike: no answer is better than one nobody checked."""
    with pytest.raises(ValueError):
        is_session(day)


def test_a_window_is_refused_only_for_the_dates_it_must_judge():
    with pytest.raises(ValueError):
        has_session(date(1997, 12, 26), date(1998, 1, 5))        # its first date is in 1997
    assert has_session(date(1997, 12, 31), date(1998, 1, 2)) is True   # (1997-12-31, ...]: 1998 only
    assert has_session(date(1997, 12, 31), date(1998, 1, 1)) is False  # New Year's Day 1998


# ── it cannot go missing ───────────────────────────────────────────────────────────────
def test_the_calendar_needs_nothing_but_the_standard_library():
    r = _python(
        "import sys\n"
        "for name in ('yaml', 'pandas', 'numpy', 'pyarrow', 'scipy'):\n"
        "    sys.modules[name] = None\n"
        "from datetime import date\n"
        "from core.nyse_calendar import is_session, nyse_holidays\n"
        "print(len(nyse_holidays(2026)), is_session(date(2026, 11, 26)), "
        "is_session(date(2026, 11, 25)))\n")
    assert r.returncode == 0, r.stderr
    assert r.stdout.split() == ["10", "False", "True"]


def test_the_harness_knows_a_holiday_when_pyyaml_cannot_be_imported():
    """The lean image's state. With PyYAML unimportable the foundry's list cannot be
    imported, and the harness used to fall back to NO holidays: the last completed session
    before Friday 2026-11-27 came out as Thanksgiving, and Thanksgiving counted as a day an
    analyst note was owed."""
    r = _python(
        "import sys\n"
        "sys.modules['yaml'] = None\n"
        "try:\n"
        "    import core.feature_foundry.features.calendar\n"
        "    print('foundry importable')\n"
        "except ImportError:\n"
        "    print('foundry unimportable')\n"
        "from intelligence.analyst import eval_harness as eh\n"
        "print(eh.last_completed_session('2026-11-27').date().isoformat())\n"
        "cov = eh.note_coverage([{'note_date': d, 'source': 'analyst_constrained'}\n"
        "                        for d in ('2026-11-25', '2026-11-27')], '2026-11-27')\n"
        "print(cov['analyst_constrained']['business_days_expected'],\n"
        "      cov['analyst_constrained']['n_missing'])\n")
    assert r.returncode == 0, r.stderr
    lines = r.stdout.splitlines()
    assert lines[0] == "foundry unimportable"        # the condition is really manufactured
    assert lines[1] == "2026-11-25"                  # not 2026-11-26, Thanksgiving
    assert lines[2].split() == ["2", "0"]            # two note days owed, none missing
