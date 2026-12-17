"""T-448 — the live run's own blind spots.

1. The agentic analyst's price tool answered from files that ended 2026-05-22: 90 of 94
   questions empty over 45 runs. It now answers from the closes the run trades on.
2. A tool that should always have an answer and gave none is reported.
3. Files built into the image have an age limit, at build time and on every run.
4. The calendar knew one month, so the no-trades alarm could not count past it.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

from core.nyse_calendar import is_session
from intelligence.analyst.agentic_readers import MAX_ROWS, build_coverage, build_readers
from intelligence.analyst.agentic_tools import AgenticTools
from paper_trader import baked_data as bd
from paper_trader import source_register as sr
from paper_trader.econ_health import evaluate_econ_health
from paper_trader.intel_pulse import tool_answer_problems, tool_answers
from paper_trader.market_calendar import MarketCalendar

REPO = Path(__file__).resolve().parents[1]
AS_OF = "2026-12-16"


def _sessions(first: dt.date, last: dt.date) -> "list[dt.date]":
    return [d for d in (first + dt.timedelta(n) for n in range((last - first).days + 1))
            if is_session(d)]


def _file_store(root: Path, ticker: str = "SPY", last: str = "2026-05-22") -> None:
    d = root / "data/processed/tr_reconciled"
    d.mkdir(parents=True, exist_ok=True)
    days = _sessions(dt.date(2024, 1, 2), dt.date.fromisoformat(last))
    pd.DataFrame({"Date": [str(x) for x in days],
                  "Close": [100.0 + i for i in range(len(days))]}).to_csv(
        d / f"{ticker}_1d.csv", index=False)


def _live(first: str = "2025-01-02", last: str = "2026-12-16") -> dict:
    days = _sessions(dt.date.fromisoformat(first), dt.date.fromisoformat(last))
    return {"SPY": pd.Series([700.0 + i / 100 for i in range(len(days))],
                             index=pd.DatetimeIndex(days))}


def _ask(root: Path, live: "dict | None", **inp) -> "tuple[list, dict]":
    """What the model receives, through the real dispatcher: the rows and the statement."""
    tools = AgenticTools(readers=build_readers(root, AS_OF, live),
                         coverage=build_coverage(root, AS_OF, live))
    text, err = tools.execute("query_prices", {"ticker": "SPY", **inp})
    assert err is False
    rows, _, cov = text.partition("\n[coverage] ")
    return json.loads(rows), json.loads(cov)


# ── 1. the price tool ──────────────────────────────────────────────────────────────────
def test_the_question_it_asks_every_day_is_answered(tmp_path):
    """The exact call of the 2026-12-16 note, which came back empty."""
    _file_store(tmp_path)
    ask = {"date_from": "2026-12-01", "date_to": "2026-12-16"}
    before, _ = _ask(tmp_path, None, **ask)
    rows, cov = _ask(tmp_path, _live(), **ask)
    assert before == []
    assert [r["date"] for r in rows] == [str(d) for d in _sessions(dt.date(2026, 12, 1),
                                                                  dt.date(2026, 12, 15))]
    assert cov["source"] == "live" and cov["staleness_days"] == 1


def test_todays_partial_bar_never_reaches_the_model(tmp_path):
    live = _live(last="2026-12-16")
    assert str(live["SPY"].index[-1].date()) == AS_OF
    rows, cov = _ask(tmp_path, live)
    assert rows[-1]["date"] == "2026-12-15" == cov["last_available"]


def test_one_answer_is_never_stitched_from_two_sources(tmp_path):
    """The two series are adjusted as of different days: joined, they would show a price jump
    that never happened. File closes here are in the hundreds below 700; live are 700+."""
    _file_store(tmp_path)
    live = _live(first="2026-12-01")
    rows, cov = _ask(tmp_path, live, date_from="2026-04-01", date_to="2026-12-16")
    assert cov["source"] == "live" and all(r["close"] >= 700 for r in rows)
    assert rows[0]["date"] == "2026-12-01" and "starts 2026-12-01" in cov["note"]


def test_older_history_still_comes_from_the_files_and_says_so(tmp_path):
    _file_store(tmp_path)
    rows, cov = _ask(tmp_path, _live(first="2026-06-01"), date_from="2025-03-03",
                     date_to="2025-03-31")
    assert cov["source"] == "research_file" and all(r["close"] < 700 for r in rows)
    assert rows[-1]["date"] == "2025-03-31" and "do NOT treat it as the current" in cov["note"]


def test_a_ticker_the_run_did_not_fetch_uses_the_files(tmp_path):
    _file_store(tmp_path, "QQQ")
    tools = AgenticTools(readers=build_readers(tmp_path, AS_OF, _live()),
                         coverage=build_coverage(tmp_path, AS_OF, _live()))
    text, _ = tools.execute("query_prices", {"ticker": "QQQ"})
    assert '"source": "research_file"' in text and "2026-05-22" in text


def test_a_long_window_says_how_much_was_left_out(tmp_path):
    rows, cov = _ask(tmp_path, _live(), date_from="2026-01-01")
    assert len(rows) == MAX_ROWS == cov["sessions_shown"] < cov["sessions_in_window"]
    assert rows[-1]["date"] == "2026-12-15"


def test_a_live_window_with_no_session_explains_itself(tmp_path):
    rows, cov = _ask(tmp_path, _live(), date_from="2026-12-12", date_to="2026-12-13")
    assert rows == [] and cov["result"] == "empty" and cov["source"] == "live"
    assert "last COMPLETED session" in cov["note"]


@pytest.mark.parametrize("bad", [float("nan"), 0.0, -3.0, float("inf")])
def test_an_impossible_close_is_not_served(tmp_path, bad):
    live = _live()
    live["SPY"].iloc[-2] = bad                                  # 2026-12-15
    rows, _ = _ask(tmp_path, live)
    assert rows[-1]["date"] == "2026-12-14" and all(r["close"] > 0 for r in rows)


def test_without_live_prices_nothing_changed(tmp_path):
    _file_store(tmp_path)
    a = build_readers(tmp_path, AS_OF)["query_prices"]({"ticker": "SPY"})
    assert len(a) == MAX_ROWS and a[-1]["date"] == "2026-05-22" and set(a[0]) == {"date", "close"}


def test_the_daily_run_hands_its_closes_to_the_pulse():
    src = (REPO / "scripts/run_paper_cloud_day.py").read_text()
    call = src[src.index("_ip = run_intel_pulse("):]
    assert "live_closes=eval_price_series" in call[:1200]


# ── 2. what the tools answered ─────────────────────────────────────────────────────────
def test_a_price_tool_that_answered_nothing_is_reported():
    """The trace of the 2026-12-16 note."""
    trace = [{"tool": "query_own_notes", "is_error": False, "n_results": 5},
             {"tool": "query_prices", "is_error": False, "n_results": 0},
             {"tool": "query_prices", "is_error": False, "n_results": 0},
             {"tool": "query_rate_path", "is_error": False, "n_results": 15}]
    got = tool_answers(trace)
    assert got["query_prices"] == {"asked": 2, "empty": 2}
    assert tool_answer_problems(got) == [
        "agentic analyst: query_prices answered none of its 2 question(s)"]


def test_one_bad_question_or_a_quiet_news_day_is_not_a_fault():
    trace = [{"tool": "query_prices", "is_error": False, "n_results": 0},
             {"tool": "query_prices", "is_error": False, "n_results": 11},
             {"tool": "query_news", "is_error": False, "n_results": 0},
             {"tool": "query_events", "is_error": False, "n_results": 0}]
    assert tool_answer_problems(tool_answers(trace)) == []
    assert tool_answer_problems(tool_answers(None)) == []


def test_an_error_counts_as_no_answer():
    trace = [{"tool": "query_rate_path", "is_error": True, "n_results": None}]
    assert len(tool_answer_problems(tool_answers(trace))) == 1


# ── 3. the files built into the image ──────────────────────────────────────────────────
def _stage(root: Path, *, members_to: str = "2026-06-02", prices_to: str = "2026-05-22") -> Path:
    (root / "data/universe").mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"ticker": ["A", "B"],
                  "start": pd.to_datetime(["1996-01-02", members_to]),
                  "end": pd.to_datetime([None, None])}).to_parquet(
        root / "data/universe/sp500_membership_pit.parquet")
    _file_store(root, "SPY", prices_to)
    return root


def _states(root: Path, as_of: str) -> dict:
    return {s["rel"].split("/")[1]: s for s in bd.check(root, dt.date.fromisoformat(as_of))[0]}


def test_the_held_stock_list_is_named_but_waived_only_until_its_date(tmp_path):
    _stage(tmp_path)
    s = _states(tmp_path, AS_OF)["universe"]
    assert s["state"] == bd.WAIVED and s["age_days"] == 197
    assert bd.check(tmp_path, dt.date(2026, 12, 16))[1] == []
    _, problems = bd.check(tmp_path, dt.date(2027, 2, 1))        # the day after the waiver
    assert len(problems) == 1 and "sp500_membership_pit" in problems[0]


def test_a_fresh_list_needs_no_waiver(tmp_path):
    _stage(tmp_path, members_to="2026-11-20")
    assert _states(tmp_path, AS_OF)["universe"]["state"] == bd.OK


def test_one_refreshed_price_file_does_not_hide_an_old_one(tmp_path):
    _stage(tmp_path, prices_to="2025-06-30")
    _file_store(tmp_path, "AGG", "2026-12-15")
    states, problems = bd.check(tmp_path, dt.date.fromisoformat(AS_OF))
    assert states[1]["newest"] == "2025-06-30" and states[1]["state"] == bd.TOO_OLD
    assert len(problems) == 1


def test_an_unreadable_file_is_a_problem(tmp_path):
    _stage(tmp_path)
    (tmp_path / "data/universe/sp500_membership_pit.parquet").write_bytes(b"not a parquet")
    assert _states(tmp_path, AS_OF)["universe"]["state"] == bd.UNDATED
    assert len(bd.check(tmp_path, dt.date.fromisoformat(AS_OF))[1]) == 1


def _run_check(root: Path, as_of: str) -> "subprocess.CompletedProcess[str]":
    return subprocess.run([sys.executable, str(REPO / "paper_trader/baked_data.py"), "--root",
                           str(root), "--as-of", as_of], capture_output=True, text=True, cwd="/")


def test_the_build_step_refuses_old_or_missing_data(tmp_path):
    """Run as the build script runs it: a stand-alone file, from another folder."""
    _stage(tmp_path)
    ok = _run_check(tmp_path, AS_OF)
    assert ok.returncode == 0, ok.stderr
    assert "waived until 2027-01-31" in ok.stdout and "newest 2026-05-22" in ok.stdout
    late = _run_check(tmp_path, "2027-02-01")
    assert late.returncode == 1 and "sp500_membership_pit" in late.stderr
    empty = _run_check(tmp_path / "nothing", AS_OF)
    assert empty.returncode == 1 and "is missing" in empty.stderr


def test_every_data_file_the_build_stages_has_an_age_rule():
    """A third file added to the image without a rule here would age in silence again."""
    src = (REPO / "scripts/build_paper_image.sh").read_text()
    staged = set(re.findall(r'^[A-Z_]+_REL="([^"]+)"', src, flags=re.M))
    assert staged == {b.rel for b in bd.BAKED} and len(staged) == 2
    n_copies = len(re.findall(r'^cp .*"\$STAGE/', src, flags=re.M))
    assert n_copies == len(staged)
    check, build = src.index("paper_trader/baked_data.py\" --root"), src.index("docker build -f")
    assert check < build and "exit 68" in src[check:build]


def test_the_daily_register_carries_the_ages(tmp_path):
    _stage(tmp_path)
    late = sr.SourceRegister(tmp_path, sr.ACCOUNT_1, "2027-02-01").block()
    assert any("built-in data data/universe" in p for p in late["problems"])
    now = sr.SourceRegister(tmp_path, sr.ACCOUNT_1, AS_OF).block()
    assert not any("built-in data" in p for p in now["problems"])
    assert {s["state"] for s in now["built_in_data"]} == {bd.WAIVED, bd.OK}
    other = sr.SourceRegister(tmp_path, sr.ACCOUNT_3, "2027-02-01").block()
    assert other["built_in_data"] == []                         # read on account 1 only


# ── 4. the calendar ────────────────────────────────────────────────────────────────────
class _Broker:
    def __init__(self) -> None:
        self.asked: list = []

    def trading_days(self, start: str, end: str) -> set:
        self.asked.append((start, end))
        return set(_sessions(dt.date.fromisoformat(start), dt.date.fromisoformat(end)))


def test_the_no_trades_alarm_counts_past_the_first_of_the_month():
    """Account 2 on 2026-12-15: last order 2026-11-13, 21 sessions before. It read 11."""
    cal, today, last = MarketCalendar(client=_Broker()), dt.date(2026, 12, 15), dt.date(2026, 11, 13)
    assert cal.is_trading_day(today)                             # the run asks this first

    def count(a: dt.date, b: dt.date) -> int:
        return sum(cal.is_trading_day(a + dt.timedelta(n)) for n in range(1, (b - a).days + 1))
    assert count(last, today) == 21
    rep = evaluate_econ_health(today=today, last_trade_date=last, trading_day_counter=count)
    assert rep.degraded and rep.findings[0].status == "tripped"


def test_the_broker_is_asked_once_per_month():
    b = _Broker()
    cal = MarketCalendar(client=b)
    for n in range(45):
        cal.is_trading_day(dt.date(2026, 12, 16) - dt.timedelta(n))
    assert [a for a, _ in b.asked] == ["2026-12-01", "2026-11-01"]
    cal.is_trading_day(dt.date(2027, 1, 1))
    assert b.asked[-1] == ("2027-01-01", "2027-02-01")


def test_new_years_day_2027_is_closed_when_the_broker_cannot_be_reached():
    class Down:
        def trading_days(self, *_):
            raise ConnectionError
    assert MarketCalendar(client=Down()).is_trading_day(dt.date(2027, 1, 1)) is False
    assert MarketCalendar(client=Down()).is_trading_day(dt.date(2027, 1, 4)) is True


# ── 5. the ops watchdog's bundle ───────────────────────────────────────────────────────
def test_the_watchdog_is_not_sent_sections_nobody_supplied():
    from intelligence.watchdog import build_watchdog_bundle
    b = build_watchdog_bundle(AS_OF, heartbeats={"last_run": {"fills": 37}})
    assert set(b) == {"as_of", "notes", "heartbeats"}
    full = build_watchdog_bundle(AS_OF, pulse_today={"a": 1}, pulse_yesterday={"a": 2},
                                 heartbeats={"x": 1}, heartbeats_previous={"x": 2},
                                 census={"c": 1}, exec_gate_samples=[{"s": 1}],
                                 tracker_headlines={"t": 1})
    assert set(full) == {"as_of", "notes", "pulse", "heartbeats", "heartbeats_previous_run",
                         "census", "exec_gate_samples", "tracker_headlines"}


def _bundle(tmp_path: Path, today: dict, prev: "dict | None") -> dict:
    from paper_trader.intel_pulse import _watchdog_bundle
    p = tmp_path / "data/state/paper_heartbeat.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(today))
    return _watchdog_bundle(tmp_path, AS_OF, prev)


def test_yesterday_is_paired_on_the_blocks_today_already_has(tmp_path):
    prev = {"last_run": {"run_date": "2026-12-15", "fills": 37}, "econ_health": {"degraded": False}}
    b = _bundle(tmp_path, {"last_run": {"run_date": AS_OF, "fills": 37}}, prev)
    assert b["heartbeats_previous_run"] == {"last_run": prev["last_run"]}


@pytest.mark.parametrize("prev", [None, {}, {"last_run": {}}, {"last_run": {"run_date": AS_OF}}])
def test_no_comparison_is_invented(tmp_path, prev):
    """No earlier file, an undated one, or a second run of the same day."""
    b = _bundle(tmp_path, {"last_run": {"run_date": AS_OF}}, prev)
    assert "heartbeats_previous_run" not in b


# ── 6. the real entry point, two days on one root ──────────────────────────────────────
@pytest.fixture(scope="module")
def two_days(tmp_path_factory):
    """``main()`` itself, twice. The model is scripted: it asks the question the live arm asks
    every day, through the tools the run built; the watchdog's bundle is recorded."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import test_information_reaches_desks_t412 as h
    import test_t412_review_locks_2026_11_24 as r

    asked, bundles = [], []

    def patch(mp):
        import intelligence.analyst.analyst_agentic as ag
        import intelligence.watchdog as wd

        def note(as_of, *, tools, **_):
            text, _err = tools.execute("query_prices", {
                "ticker": "SPY", "date_from": "2026-09-01", "date_to": str(as_of)[:10]})
            asked.append((str(as_of)[:10], text))
            return ag.AgenticResult(None, "ok", tool_trace=tools.trace_dicts(), n_tool_calls=1)
        mp.setattr(ag, "run_agentic_note", note)
        real = wd.run_watchdog
        mp.setattr(wd, "run_watchdog", lambda b, **k: (bundles.append(b), real(b, **k))[1])

    base = tmp_path_factory.mktemp("t448")
    one = r._main(base, patch=patch, day=h.DAY1)
    two = r._main(base, patch=patch, day=h.DAY2, cloud=one["cloud"])
    return {"asked": asked, "bundles": bundles, "one": one, "two": two, "days": (h.DAY1, h.DAY2)}


def test_the_daily_run_answers_the_price_question_from_its_own_closes(two_days):
    assert [d for d, _ in two_days["asked"]] == [str(d) for d in two_days["days"]]
    for day, text in two_days["asked"]:
        rows, _, cov = text.partition("\n[coverage] ")
        rows, cov = json.loads(rows), json.loads(cov)
        assert rows and cov["source"] == "live"
        assert max(r["date"] for r in rows) < day               # completed sessions only
    for d in (two_days["one"], two_days["two"]):
        got = d["hb"]["source_register"]["readers"]["intel_pulse"]["outcome"]["agentic_tools"]
        assert got == {"query_prices": {"asked": 1, "empty": 0}}
        assert "AGENT-TOOLS {'query_prices'" in d["out"]
        assert not any("query_prices" in p for p in d["hb"]["source_register"]["problems"])


def test_the_daily_run_gives_the_watchdog_yesterday_on_the_second_day_only(two_days):
    first, second = two_days["bundles"]
    assert "heartbeats_previous_run" not in first and "census" not in first
    prev = second["heartbeats_previous_run"]
    assert prev["last_run"]["run_date"] == str(two_days["days"][0])
    assert second["heartbeats"]["last_run"]["run_date"] == str(two_days["days"][1])
    assert set(prev) <= set(second["heartbeats"])


def test_both_days_trade_as_before(two_days):
    for d in (two_days["one"], two_days["two"]):
        assert d["raised"] is None and d["rc"] == 0, d["err"][-1500:]


def test_a_damaged_status_file_does_not_stop_the_run(tmp_path):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import test_information_reaches_desks_t412 as h
    import test_t412_review_locks_2026_11_24 as r
    root = tmp_path / "root"
    root.mkdir()
    h._seed_root(root)
    r._seed_marks(root, h.DAY1)
    (root / "data/state/paper_heartbeat.json").write_text("{not json")
    got = r._main(tmp_path, day=h.DAY1)
    assert got["raised"] is None and got["rc"] == 0, got["err"][-1500:]


def test_the_daily_run_reports_a_price_tool_that_answered_nothing(tmp_path):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import test_information_reaches_desks_t412 as h
    import test_t412_review_locks_2026_11_24 as r

    def patch(mp):
        import intelligence.analyst.analyst_agentic as ag

        def note(as_of, *, tools, **_):
            tools.execute("query_prices", {"ticker": "ZZZZ"})
            return ag.AgenticResult(None, "ok", tool_trace=tools.trace_dicts(), n_tool_calls=1)
        mp.setattr(ag, "run_agentic_note", note)
    got = r._main(tmp_path, patch=patch, day=h.DAY1)
    want = "intel_pulse: agentic analyst: query_prices answered none of its 1 question(s)"
    assert got["rc"] == 0 and want in got["hb"]["source_register"]["problems"]
