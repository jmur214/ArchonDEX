"""tests/test_pm_desk_step_t450.py — the PM desk's slot in account 1's run (T-450).

What these lock:
  switch      shipped off; off means no price fetch, no model call, no file, no alarm
  limits      the scorecard's own stop rules, judged from the record's rows; once reached,
              always reached; the shipped numbers are the ones the scorecard states
  time        the call cannot outlive the job it runs in
  step        one priced panel, one paid call, the control starts with the desk, one row a
              day; a book that cannot be built writes NO row; a stopped desk spends nothing
  main()      the real daily run, off and on: the trading verdict does not move either way
"""
import datetime as dt
import json
import re
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from intelligence.pm_desk import pm_service
from intelligence.pm_desk.pm_adapter import CAP_MESSAGE, TIME_GRACE_S, PMCallError
from intelligence.rule_book import rule_book as rb
from paper_trader import forward_limits as fl
from paper_trader import pm_desk_step as step
from paper_trader.clock_census import ADVANCED, MISS, NOT_DUE, _pm_desk_rolled

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_pm_desk as d                                      # noqa: E402

REPO = Path(__file__).resolve().parents[1]
RULES = {"trail_points_month_end": 15, "trail_after_days": 91, "peak_drawdown": 0.25,
         "drawdown_reviewed": None}


# ── the stop rules ─────────────────────────────────────────────────────────────
def _rows(*points):
    """(as_of, book, bench) triples → record rows dated the day after."""
    return [{"date": str(dt.date.fromisoformat(a) + dt.timedelta(days=1)), "as_of": a,
             "book": b, "bench": m, "call": "ok"} for a, b, m in points]


def test_a_test_with_no_rows_has_not_started_and_may_spend():
    v = fl.judge([], RULES, today="2027-01-04")
    assert v.state == fl.NOT_STARTED and v.may_spend


def test_the_month_end_limit_waits_for_the_third_month_and_for_the_month_to_end():
    early = _rows(("2027-01-04", 1.0, 1.0), ("2027-01-29", 0.80, 1.0), ("2027-02-01", 0.99, 1.0))
    assert fl.judge(early, RULES, today="2027-02-02").state == fl.RUNNING
    rows = _rows(("2027-01-04", 1.0, 1.0), ("2027-04-30", 0.84, 1.0))
    assert fl.judge(rows, RULES, today="2027-05-03").state == fl.RUNNING     # April not over yet
    rows += _rows(("2027-05-03", 0.99, 1.0))                                 # it recovers, too late
    v = fl.judge(rows, RULES, today="2027-05-04")
    assert (v.state, v.since, v.may_spend) == (fl.STOPPED, "2027-04-30", False)


def test_a_bad_day_inside_a_month_is_not_a_month_end():
    rows = _rows(("2027-01-04", 1.0, 1.0), ("2027-04-14", 0.8, 1.0), ("2027-04-30", 0.99, 1.0),
                 ("2027-05-03", 0.99, 1.0))
    assert fl.judge(rows, RULES, today="2027-05-04").state == fl.RUNNING


def test_the_month_end_limit_is_more_than_not_equal_to():
    rows = _rows(("2027-01-04", 1.0, 1.0), ("2027-04-30", 0.85, 1.0), ("2027-05-03", 0.85, 1.0))
    assert fl.judge(rows, RULES, today="2027-05-04").state == fl.RUNNING


def test_a_bets_limit_stops_the_first_day_it_is_reached_and_stays_stopped():
    """[NN-BET-TRACK] (3): 10 points behind since the start, on any day, reached once."""
    rows = _rows(("2027-01-04", 1.0, 1.0), ("2027-01-12", 1.02, 1.12), ("2027-01-13", 1.3, 1.1))
    v = fl.judge(rows, {"trail_points": 10}, today="2027-01-14")
    assert (v.state, v.since) == (fl.STOPPED, "2027-01-12")
    rows[1]["book"] = 1.0201
    assert fl.judge(rows, {"trail_points": 10}, today="2027-01-14").state == fl.RUNNING


def test_a_fall_from_the_peak_pauses_until_a_person_reviews_it():
    rows = _rows(("2027-01-04", 1.0, 1.0), ("2027-01-11", 1.4, 1.3), ("2027-01-12", 1.04, 1.1),
                 ("2027-01-13", 1.39, 1.3))
    v = fl.judge(rows, RULES, today="2027-01-14")
    assert (v.state, v.since, v.may_spend) == (fl.PAUSED, "2027-01-12", False)
    seen = {**RULES, "drawdown_reviewed": "2027-01-13"}
    assert fl.judge(rows, seen, today="2027-01-14").may_spend


def test_the_window_ends_and_a_stop_outranks_the_end():
    rows = _rows(("2027-01-04", 1.0, 1.0), ("2027-01-05", 1.0, 1.0))
    assert fl.judge(rows, RULES, today="2028-01-03", max_days=365).state == fl.RUNNING
    v = fl.judge(rows, RULES, today="2028-01-04", max_days=365)
    assert v.state == fl.ENDED and not v.may_spend
    rows[1]["book"] = 0.5
    assert fl.judge(rows, {"trail_points": 10}, today="2028-01-04", max_days=365).state == fl.STOPPED


def test_a_read_is_reported_from_its_day_until_it_is_written_up():
    rows, reads = _rows(("2027-01-04", 1.0, 1.0)), [{"id": "4-week", "after_days": 28, "done": None}]
    assert fl.reads_due(rows, reads, today="2027-01-31") == []
    assert "4-week read is due" in fl.reads_due(rows, reads, today="2027-02-01")[0]
    assert fl.reads_due(rows, [{**reads[0], "done": "docs/x.md"}], today="2027-03-01") == []
    assert fl.reads_due([], reads, today="2027-03-01") == []


def test_the_voided_share_needs_a_full_window():
    rows = _rows(*[(str(x.date()), 1.0, 1.0) for x in pd.bdate_range("2027-01-04", periods=30)])
    for r in rows[:7]:
        r["call"] = "invalid:not_json"
    assert fl.voided_share(rows[:29], 30) is None
    assert fl.voided_share(rows, 30) == pytest.approx(7 / 30)


def test_the_shipped_switch_is_off_and_its_numbers_are_the_scorecards():
    cfg = json.loads((REPO / "config/pm_desk.json").read_text())
    run, card = cfg["forward_run"], (REPO / "docs/Sources/prereg_pm_desk_scorecard_2026-12-07.md"
                                     ).read_text()
    assert cfg["enabled"] is False
    assert "falls more than 25 % from its own peak" in card and run["stops"]["peak_drawdown"] == 0.25
    assert ("After month 3, the book trails SPY by more than 15 points since its start at any "
            "month-end: stop." in card)
    assert run["stops"]["trail_points_month_end"] == 15 and run["stops"]["trail_after_days"] == 91
    assert "More than 20 % of calls voided over any 30 sessions" in card
    assert (run["voided_share"], run["voided_window"]) == (0.2, 30)
    assert [r["after_days"] for r in run["reads"]] == [28, 91, 182, 365]
    for r in run["reads"]:
        assert r["done"] is None or (REPO / r["done"]).exists()


# ── time ───────────────────────────────────────────────────────────────────────
def test_the_longest_call_fits_inside_the_job():
    cfg = json.loads((REPO / "config/pm_desk.json").read_text())
    longest = max(cfg["limits"]["max_seconds"].values()) + TIME_GRACE_S
    assert cfg["forward_run"]["latest_start_s"] + longest <= 1800 - 180      # the tail steps too


class _Clock:
    def __init__(self, *times):
        self.t = list(times)

    def __call__(self):
        return self.t.pop(0) if len(self.t) > 1 else self.t[0]


def test_past_the_time_limit_the_model_is_told_to_answer(monkeypatch):
    out, sess, ran = d._call_adapter([d._tool_turn("news"), d._tool_turn("news"), d._final("{}")],
                                     monkeypatch=monkeypatch, max_seconds=100,
                                     clock=_Clock(0, 0, 10, 10, 150))
    assert out["stopped"] == "time_cap" and out["text"] == "{}" and ran == ["news"]
    assert sess.bodies[2]["messages"][4]["content"][0]["content"] == CAP_MESSAGE
    assert sess.timeouts[0] == 100 + TIME_GRACE_S and sess.timeouts[-1] == 130   # what is left


def test_no_request_is_sent_after_the_hard_end_and_the_paid_hops_are_kept(monkeypatch):
    with pytest.raises(PMCallError, match="out of time") as e:
        d._call_adapter([d._tool_turn("news"), d._final("{}")], monkeypatch=monkeypatch,
                        max_seconds=100, clock=_Clock(0, 0, 0, 100 + TIME_GRACE_S))
    assert e.value.usage["cost_usd"] > 0


def test_a_late_first_answer_is_not_sent_back(monkeypatch):
    out, sess, _ = d._call_adapter([d._final('{"a":1}')], monkeypatch=monkeypatch, max_seconds=100,
                                   clock=_Clock(0, 0, 150), review=lambda text: "read more")
    assert out["text"] == '{"a":1}' and len(sess.bodies) == 1


# ── the step ───────────────────────────────────────────────────────────────────
DAYS = pd.bdate_range("2025-06-02", "2026-12-18")
NAMES = [f"S{i:02d}" for i in range(40)]
MON = dt.datetime(2026, 11, 30, 14, 0, tzinfo=dt.timezone.utc)


def _prices():
    out = {"SPY": d._series(400.0, 0.0004, DAYS)}
    for i, s in enumerate(NAMES):
        out[s] = d._series(50.0 + i, 0.0001 * (i - 10), DAYS)
    return out


def _upto(closes, now):
    return {k: v[v.index < pd.Timestamp(now.date())] for k, v in closes.items()}


@pytest.fixture
def root(tmp_path, monkeypatch):
    """The real config, switched on, with the model and its key scripted."""
    for rel in ("config/pm_desk.json", "config/rule_book.json", "config/llm_settings.json",
                "config/prompts/pm/pm_v1.md"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, tmp_path / rel)
    _config(tmp_path, enabled=True)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(rb, "MIN_ELIGIBLE", 30)
    return tmp_path


def _config(root, **kw):
    p = root / "config/pm_desk.json"
    cfg = json.loads(p.read_text())
    cfg.update(kw)
    p.write_text(json.dumps(cfg))


def _book(*syms, w=0.2):
    return d._final(d._reply([d._pos(s, w) for s in syms]))


def _day(root, now=MON, replies=None, closes=None, **kw):
    """One day. ``replies`` default: the model answers at once, and once more when it is sent
    back for names it has not read up on."""
    sess = d.FakeSession([_book("S39", "S38"), _book("S39", "S38")] if replies is None else replies)
    pushes = []
    got = step.run_step(root, now=now, closes=_upto(closes or _prices(), now),
                        universe=NAMES + ["SPY"], session=sess, out=lambda *_: None,
                        push=kw.pop("push", lambda: pushes.append(1) or True), **kw)
    return got, sess, pushes


def _rec(root):
    return json.loads((root / step.RECORD_REL).read_text())["days"]


def test_off_means_nothing_is_fetched_called_or_written(root):
    _config(root, enabled=False)

    class Boom:
        def __getattr__(self, name):
            raise AssertionError(f"the step touched the broker: {name}")
    assert step.run_step(root, now=MON, client=Boom()) == {"status": "off", "problems": []}
    assert not (root / "data").exists()
    assert _pm_desk_rolled(root, "2026-11-30").status == NOT_DUE


def test_the_first_day_files_both_books_for_the_same_session_and_writes_one_row(root):
    got, sess, pushes = _day(root)
    assert got["status"] == fl.RUNNING and got["call"] == "ok" and got["cost_usd"] > 0
    desk, bad = pm_service.load_calls(str(root / "data/intel/pm_desk/calls"))
    rule, bad2 = pm_service.load_calls(str(root / "data/intel/rule_book/calls"))
    assert [c["as_of"] for c in desk] == [c["as_of"] for c in rule] == ["2026-11-27"]
    assert bad == bad2 == []
    assert "SPY" not in {p["symbol"] for p in rule[0]["positions"]}
    row, = _rec(root)
    assert (row["date"], row["as_of"], row["book"], row["bench"]) == ("2026-11-30", "2026-11-27", 1, 1)
    assert len(pushes) == 2                                  # the paid call, then the row
    assert _pm_desk_rolled(root, "2026-11-30").status == ADVANCED
    assert _pm_desk_rolled(root, "2026-12-01").status == MISS


def test_the_next_days_add_one_row_each_and_match_a_replay_by_hand(root):
    closes = _prices()
    _day(root)
    for n, now in enumerate((MON + dt.timedelta(days=1), MON + dt.timedelta(days=2)), 2):
        got, sess, _ = _day(root, now=now)
        assert got["n_days"] == n and got["call"] == "ok" and got["mode"] == "daily_check"
        assert max(sess.timeouts) <= 300 + TIME_GRACE_S      # the daily limit reached the call
    rows = _rec(root)
    assert [r["as_of"] for r in rows] == ["2026-11-27", "2026-11-30", "2026-12-01"]
    # bought at the 11-30 close at 20% each, less 5 bps on the 40% traded; earns on 12-01
    def r(s):
        return closes[s]["2026-12-01"] / closes[s]["2026-11-30"] - 1
    cost = 1 - 0.4 * 5 / 1e4
    assert rows[1]["book"] == pytest.approx(cost, abs=1e-6)
    assert rows[2]["book"] == pytest.approx(cost * (1 + 0.2 * r("S39") + 0.2 * r("S38")), abs=1e-6)
    assert rows[2]["bench"] == pytest.approx(closes["SPY"]["2026-12-01"] / closes["SPY"]["2026-11-27"],
                                             abs=1e-6)
    assert rows[2]["rule_book"] > 0 and rows[2]["rule_book_bench"] == rows[2]["bench"]


def test_a_second_run_the_same_day_pays_nothing_and_keeps_what_the_first_paid(root):
    first, _, _ = _day(root)
    again, sess, _ = _day(root, replies=[])
    assert sess.bodies == [] and again["call"] == "skipped:already_filed"
    assert not any("desk: " in p for p in again["problems"])
    row, = _rec(root)
    assert row["call"] == "ok" and row["cost_usd"] == pytest.approx(first["cost_usd"])


def test_a_voided_first_call_writes_no_row_and_no_control(root):
    got, _, _ = _day(root, replies=[d._final("I would rather not."), d._final("No.")])
    assert got["cost_usd"] > 0 and any(p.startswith("desk: ") for p in got["problems"])
    assert not (root / step.RECORD_REL).exists()
    assert not (root / "data/intel/rule_book/calls").exists()
    assert _pm_desk_rolled(root, "2026-11-30").status == MISS


def test_a_voided_later_call_still_writes_the_days_row(root):
    _day(root)
    got, _, _ = _day(root, now=MON + dt.timedelta(days=1), replies=[d._final("hm"), d._final("hm")])
    assert got["call"].startswith("invalid") and got["n_days"] == 2


def test_a_held_name_with_no_prices_writes_no_row(root):
    _day(root)
    closes = {k: v for k, v in _prices().items() if k != "S39"}
    with pytest.raises(ValueError, match="S39"):
        _day(root, now=MON + dt.timedelta(days=1), closes=closes, replies=[])
    assert len(_rec(root)) == 1 and _pm_desk_rolled(root, "2026-12-01").status == MISS


def test_a_broken_price_fetch_spends_nothing(root):
    closes = {k: v for k, v in _prices().items() if k not in NAMES[:5]}
    got, sess, _ = _day(root, closes=closes, replies=[])
    assert got["status"] == "error:prices" and sess.bodies == [] and got["problems"]


def test_a_late_run_makes_no_call_and_still_keeps_the_record(root):
    _day(root)
    got, sess, _ = _day(root, now=MON + dt.timedelta(days=1), replies=[], elapsed_s=781)
    assert sess.bodies == [] and got["call"] == "skipped:late" and got["n_days"] == 2
    assert any("781s old" in p for p in got["problems"])


def _plant(root, *points):
    (root / step.RECORD_REL).parent.mkdir(parents=True, exist_ok=True)
    (root / step.RECORD_REL).write_text(json.dumps({"_schema": step.SCHEMA, "days": _rows(*points)}))


def test_a_stopped_desk_fetches_nothing_spends_nothing_and_says_so(root):
    _plant(root, ("2026-06-01", 1.0, 1.0), ("2026-10-30", 0.8, 1.0), ("2026-11-27", 0.99, 1.0))
    got, sess, _ = _day(root, replies=[])
    assert got["status"] == fl.STOPPED and sess.bodies == [] and "write it up" in got["problems"][0]
    assert len(_rec(root)) == 3 and _pm_desk_rolled(root, "2026-11-30").status == NOT_DUE


def test_a_paused_desk_makes_no_call_but_its_record_goes_on(root):
    _day(root)
    rec = json.loads((root / step.RECORD_REL).read_text())
    rec["days"] = _rows(("2026-11-25", 1.5, 1.0), ("2026-11-26", 1.0, 1.0)) + rec["days"]
    (root / step.RECORD_REL).write_text(json.dumps(rec))
    got, sess, _ = _day(root, now=MON + dt.timedelta(days=1), replies=[])
    assert sess.bodies == [] and got["call"] == "skipped:paused" and got["n_days"] == 4


def test_the_day_a_limit_is_reached_is_said_the_same_day(root):
    _plant(root, ("2026-06-01", 1.0, 1.0), ("2026-10-30", 0.8, 1.0))     # October not over yet
    got, _, _ = _day(root)
    assert got["call"] == "ok" and got["status"] == fl.STOPPED
    assert any("now stopped: 20.0 points behind" in p for p in got["problems"])


def test_a_read_that_is_due_and_too_many_voided_calls_are_reported(root):
    days = [(str(x.date()), 1.0, 1.0) for x in pd.bdate_range("2026-10-01", "2026-11-25")]
    _plant(root, *days)
    rec = json.loads((root / step.RECORD_REL).read_text())
    for r in rec["days"][-10:]:
        r["call"] = "invalid:not_json"
    (root / step.RECORD_REL).write_text(json.dumps(rec))
    got, _, _ = _day(root)
    assert any("4-week read is due" in p for p in got["problems"])
    assert any("33% of the last 30 calls were voided" in p for p in got["problems"])


def test_the_control_holds_stocks_only_and_never_resizes_between_its_calls(root):
    """Its own two settings (rule_book.BAND, MAX_CALL_AGE_DAYS) reach the replay: a name that
    triples is left alone, where the desk's settings would trim it the next day."""
    closes = _prices()
    closes["GLD"] = d._series(100.0, 0.004, DAYS)             # the best score by far, and a fund
    closes["S39"] = closes["S39"].copy()
    closes["S39"]["2026-12-03":] *= 3
    closes["S39"]["2026-12-08":] *= 1.5
    sess = d.FakeSession([_book("S01"), _book("S01")])
    kw = dict(universe=NAMES + ["SPY", "GLD"], out=lambda *_: None)
    step.run_step(root, now=MON, closes=_upto(closes, MON), session=sess, **kw)
    rule, _ = pm_service.load_calls(str(root / "data/intel/rule_book/calls"))
    held = [p["symbol"] for p in rule[0]["positions"]]
    assert "S39" in held and "GLD" not in held and "SPY" not in held
    now = MON + dt.timedelta(days=9)                          # 12-09, before December's own call counts
    step.run_step(root, now=now, closes=_upto(closes, now), session=d.FakeSession([]),
                  elapsed_s=9999, **kw)
    w = rule[0]["positions"][0]["target_weight"]
    buy, end = "2026-11-30", "2026-12-08"
    grown = sum(w * closes[s][end] / closes[s][buy] for s in held) + 1 - w * len(held)
    assert _rec(root)[-1]["rule_book"] == pytest.approx(grown * (1 - w * len(held) * 5 / 1e4), abs=2e-4)


def test_everything_the_step_writes_outlives_the_container():
    from paper_trader.cloud_state import DURABLE_DIRS, DURABLE_PATHS
    desk, rule = (json.loads((REPO / f"config/{n}.json").read_text()) for n in ("pm_desk", "rule_book"))
    assert {desk["paths"]["calls_dir"], desk["paths"]["raw_dir"],
            rule["paths"]["calls_dir"]} <= set(DURABLE_DIRS)
    assert {desk["budget"]["ledger_rel"], step.RECORD_REL} <= set(DURABLE_PATHS)


def test_a_past_value_that_changes_is_reported(root):
    _day(root)
    _day(root, now=MON + dt.timedelta(days=1))
    closes = _prices()
    closes["S39"] = closes["S39"].copy()
    closes["S39"]["2026-12-01":] *= 2                       # 2 for 1, never adjusted back
    got, _, _ = _day(root, now=MON + dt.timedelta(days=2))
    assert not any("past price changed" in p for p in got["problems"])
    rec = json.loads((root / step.RECORD_REL).read_text())
    rec["days"][1]["book"] += 0.01
    (root / step.RECORD_REL).write_text(json.dumps(rec))
    got, _, _ = _day(root, now=MON + dt.timedelta(days=3))
    assert any("2026-11-30" in p and "past price changed" in p for p in got["problems"])


def test_a_failed_save_is_reported_for_the_call_and_for_the_row(root):
    got, _, _ = _day(root, push=lambda: False)
    assert sum("NOT saved" in p for p in got["problems"]) == 2


def test_a_control_that_breaks_does_not_cost_the_desk_its_row(root, monkeypatch):
    from scripts import run_rule_book as rule

    def boom(*a, **k):
        raise RuntimeError("no membership")
    monkeypatch.setattr(rule, "run", boom)
    got, _, _ = _day(root)
    assert got["n_days"] == 1 and any("rule book: raised RuntimeError" in p for p in got["problems"])
    assert any("cannot be compared" in p for p in got["problems"])


def test_a_damaged_record_is_never_started_over(root):
    (root / step.RECORD_REL).parent.mkdir(parents=True)
    (root / step.RECORD_REL).write_text('{"days": "gone"}')
    with pytest.raises(ValueError, match="pm_desk_record"):
        _day(root, replies=[])
    assert (root / step.RECORD_REL).read_text() == '{"days": "gone"}'
    assert _pm_desk_rolled(root, "2026-11-30").status == MISS


def test_the_record_only_moves_forward():
    rec = {"days": [{"date": "2027-01-05"}]}
    with pytest.raises(ValueError, match="older"):
        step.append_row(rec, {"date": "2027-01-04"})


# ── the real daily run ─────────────────────────────────────────────────────────
def _daily_run(tmp_path, patch=None):
    import test_information_reaches_desks_t412 as h
    import test_t412_review_locks_2026_11_24 as r
    return r._main(tmp_path, patch=patch, day=h.DAY1)


def test_the_daily_run_is_unchanged_while_the_desk_is_off(tmp_path):
    got = _daily_run(tmp_path)
    assert got["raised"] is None and got["rc"] == 0, got["err"][-1500:]
    assert "13. PM-DESK  off" in got["out"]
    assert "pm_desk" not in (got["hb"].get("streams") or {})
    assert not any("pm_desk" in p for p in got["hb"]["source_register"]["problems"])


def test_the_daily_run_hands_the_desk_its_clock_and_its_push_and_records_the_answer(tmp_path):
    seen = {}

    def patch(mp):
        def fake(root, **kw):
            seen.update(kw, root=root)
            return {"status": "running", "call": "ok", "cost_usd": 0.5, "problems": ["look here"]}
        mp.setattr(step, "run_step", fake)
    got = _daily_run(tmp_path, patch)
    assert got["rc"] == 0, got["err"][-1500:]
    assert 0 <= seen["elapsed_s"] < 600 and callable(seen["push"]) and seen["client"] is not None
    assert got["hb"]["streams"]["pm_desk"]["cost_usd"] == 0.5
    assert "pm_desk: look here" in got["hb"]["source_register"]["problems"]
    # after the verdict is sealed and the news is in, before the census reads the record
    order = [got["out"].index(s) for s in ("5. STATE", "8. NEWS", "13. PM-DESK", "9. CENSUS")]
    assert order == sorted(order)


def test_a_desk_that_raises_does_not_touch_the_trading_verdict(tmp_path):
    def patch(mp):
        def boom(*a, **k):
            raise RuntimeError("the desk broke")
        mp.setattr(step, "run_step", boom)
    got = _daily_run(tmp_path, patch)
    assert got["rc"] == 0 and "the desk broke" in got["err"]
    assert any("pm_desk: raised RuntimeError" in p for p in got["hb"]["source_register"]["problems"])
