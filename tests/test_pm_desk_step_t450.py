"""tests/test_pm_desk_step_t450.py — the PM desk's slot in account 1's run (T-450).

What these lock:
  switch      shipped off; off means no file loaded, no price fetch, no model call, no alarm
  files       the desk's own files load completely and fit together, or nothing is done
  limits      the scorecard's own stop rules, judged from the record's rows; once reached,
              always reached; the shipped numbers are the ones the scorecard states
  time        the call cannot outlive the job it runs in
  money       the most a call can cost is on the books, and saved, before it is made
  step        one complete panel; the day is valued and judged BEFORE a call; the control
              starts with the desk; one row a session, gaps filled; a book that cannot be
              valued writes NO row; a stop is final only when a second day confirms it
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
from paper_trader.cloud_state import DURABLE_DIRS, DURABLE_PATHS, PM_DESK_STATE

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_pm_desk as d                                      # noqa: E402

REPO = Path(__file__).resolve().parents[1]
RULES = {"trail_points_month_end": 15, "trail_after_months": 3, "peak_drawdown": 0.25,
         "drawdown_reviews": []}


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
    rows = _rows(("2027-01-04", 1.0, 1.0), ("2027-04-29", 0.84, 1.0))        # written 04-30
    assert fl.judge(rows, RULES, today="2027-04-30").state == fl.RUNNING     # April not over yet
    rows[1].update(as_of="2027-04-30", date="2027-05-03")                    # now it is
    assert fl.judge(rows, RULES, today="2027-05-03").since == "2027-04-30"
    rows += _rows(("2027-05-03", 0.99, 1.0))                                 # it recovers, too late
    v = fl.judge(rows, RULES, today="2027-05-04")
    assert (v.state, v.since, v.may_spend) == (fl.STOPPED, "2027-04-30", False)


def test_after_month_three_means_three_calendar_months():
    """Started 01-30: month 3 is over on 04-30, 90 days later. Started 11-30: on 02-28."""
    for start, end, nxt in (("2027-01-29", "2027-04-30", "2027-05-03"),
                            ("2026-11-30", "2027-02-28", "2027-03-01")):
        rows = _rows((start, 1.0, 1.0), (end, 0.84, 1.0), (nxt, 0.9, 1.0))
        assert fl.judge(rows, RULES, today="2027-05-10").since == end
    # from 07-31, three months are over on 10-31; October's last session was the 30th
    rows = _rows(("2026-07-31", 1.0, 1.0), ("2026-10-30", 0.80, 1.0), ("2026-11-02", 0.9, 1.0))
    assert fl.judge(rows, RULES, today="2026-11-03").state == fl.RUNNING
    rows = _rows(("2027-02-01", 1.0, 1.0), ("2027-04-30", 0.80, 1.0), ("2027-05-03", 0.9, 1.0))
    assert fl.judge(rows, RULES, today="2027-05-10").state == fl.RUNNING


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
    seen = {**RULES, "drawdown_reviews": ["2027-01-13"]}
    assert fl.judge(rows, seen, today="2027-01-13").state == fl.PAUSED      # reviewed that day
    assert fl.judge(rows, seen, today="2027-01-14").may_spend
    assert fl.pauses(rows, RULES) == [("2027-01-12", None)]
    assert fl.pauses(rows, seen) == [("2027-01-12", "2027-01-13")]


def test_a_review_starts_the_peak_again_and_a_second_fall_pauses_again():
    rows = _rows(("2027-01-04", 2.0, 1.0), ("2027-01-05", 1.4, 1.0), ("2027-01-06", 1.3, 1.0),
                 ("2027-01-07", 1.04, 1.0), ("2027-01-08", 0.97, 1.0))
    rules = {**RULES, "drawdown_reviews": ["2027-01-06"]}
    assert fl.pauses(rows[:4], rules) == [("2027-01-05", "2027-01-06")]     # 1.04 of 1.30
    assert fl.pauses(rows, rules) == [("2027-01-05", "2027-01-06"), ("2027-01-08", None)]
    # a review written before the fall lifts nothing
    assert fl.pauses(rows, {**RULES, "drawdown_reviews": ["2027-01-04"]}) == [("2027-01-05", None)]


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
    tried = ("invalid:not_json", "error:KeyError", "skipped:model_call_error:PMCallError",
             "skipped:refusal", "skipped:loop_exhausted", "skipped:attempts_exhausted(2)",
             "invalid:x")
    for r, call in zip(rows, tried):
        r["call"] = call
    for r, call in zip(rows[7:], ("skipped:late", "skipped:budget", "none:no_run")):
        r["call"] = call                                     # not asked is not voided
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
    assert run["stops"]["trail_points_month_end"] == 15 and run["stops"]["trail_after_months"] == 3
    assert run["settled"] == {} and run["stops"]["drawdown_reviews"] == []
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
    prompt = json.loads((REPO / "config/pm_desk.json").read_text())["prompt_path"]
    for rel in ("config/pm_desk.json", "config/rule_book.json", "config/llm_settings.json",
                prompt):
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


class _Cloud:
    """Stands in for CloudState: what it was asked, and what was on disk when it saved."""

    def __init__(self, root, lost=(), not_saved=()):
        self.root, self.lost, self.not_saved, self.saves = root, list(lost), list(not_saved), []

    def pull_set(self, rels):
        self.pulled = list(rels)
        return self.lost

    def push_set(self, rels):
        raw = sorted((self.root / "data/intel/pm_desk/raw").glob("*.json"))
        self.saves.append([json.loads(p.read_text())["stopped"] for p in raw])
        return self.not_saved


def _day(root, now=MON, replies=None, closes=None, **kw):
    """One day. ``replies`` default: the model answers at once, and once more when it is sent
    back for names it has not read up on."""
    sess = replies if hasattr(replies, "post") else d.FakeSession(
        [_book("S39", "S38"), _book("S39", "S38")] if replies is None else replies)
    cloud = kw.pop("cloud", None) or _Cloud(root)
    got = step.run_step(root, now=now, closes=_upto(closes or _prices(), now),
                        universe=kw.pop("universe", NAMES + ["SPY"]), session=sess,
                        out=lambda *_: None, cloud=cloud, **kw)
    return got, sess, cloud


def _record(root):
    return json.loads((root / step.RECORD_REL).read_text())


def _rec(root):
    return _record(root)["days"]


def _edit(root, change):
    rec = _record(root)
    change(rec)
    (root / step.RECORD_REL).write_text(json.dumps(rec))


def _edit_calls(root, book, sold):
    """A later call of ``book`` that no longer holds ``sold``."""
    calls = root / f"data/intel/{book}/calls"
    last = json.loads(max(calls.glob("*.json")).read_text())
    last["as_of"] = "2026-11-30"
    last["positions"] = [p for p in last["positions"] if p["symbol"] not in sold]
    (calls / "call_2026-11-30.json").write_text(json.dumps(last))


def _later(n):
    return MON + dt.timedelta(days=n)


def test_off_means_nothing_is_fetched_called_or_written(root):
    _config(root, enabled=False)

    class Boom:
        def __getattr__(self, name):
            raise AssertionError(f"the step touched the broker: {name}")
    assert step.run_step(root, now=MON, client=Boom(), cloud=Boom()) == {"status": "off", "problems": []}
    assert not (root / "data").exists()
    assert _pm_desk_rolled(root, "2026-11-30").status == NOT_DUE


def test_the_first_day_files_both_books_for_the_same_session_and_writes_one_row(root):
    got, sess, cloud = _day(root)
    assert got["status"] == fl.RUNNING and got["call"] == "ok" and got["cost_usd"] > 0
    desk, bad = pm_service.load_calls(str(root / "data/intel/pm_desk/calls"))
    rule, bad2 = pm_service.load_calls(str(root / "data/intel/rule_book/calls"))
    assert [c["as_of"] for c in desk] == [c["as_of"] for c in rule] == ["2026-11-27"]
    assert bad == bad2 == []
    assert "SPY" not in {p["symbol"] for p in rule[0]["positions"]}
    row, = _rec(root)
    assert (row["date"], row["as_of"], row["book"], row["bench"]) == ("2026-11-30", "2026-11-27", 1, 1)
    assert got["problems"] == ["desk tools with no data: ['filings', 'fundamentals', "
                               "'insider_trades', 'news', 'short_interest']"]
    assert (row["n_calls"], row["n_rule_calls"], row["spent"]) == (1, 1, got["cost_usd"])
    # saved with the attempt on the books BEFORE the model was asked, after it, and at the end
    assert cloud.saves == [["started"], ["end_turn"], ["end_turn"]]
    assert _pm_desk_rolled(root, "2026-11-30").status == ADVANCED
    assert _pm_desk_rolled(root, "2026-12-01").status == MISS


def test_the_next_days_add_one_row_each_and_match_a_replay_by_hand(root):
    closes = _prices()
    _day(root)
    for n, now in enumerate((_later(1), _later(2)), 2):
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
    got, _, _ = _day(root, now=_later(1), replies=[d._final("hm"), d._final("hm")])
    assert got["call"].startswith("invalid") and got["n_days"] == 2


# ── the desk's own files ───────────────────────────────────────────────────────
def test_files_that_could_not_be_loaded_stop_everything(root):
    """A partial copy reads as "never happened": a record started over, a call paid twice."""
    got, sess, cloud = _day(root, replies=[], cloud=_Cloud(root, lost=["data/intel/pm_desk/calls/"]))
    assert got["status"] == "error:state_not_loaded" and "no call made" in got["problems"][0]
    assert cloud.pulled == PM_DESK_STATE and cloud.saves == [] and sess.bodies == []
    assert not (root / step.RECORD_REL).exists()


def _lose(root, what):
    if what == "a desk call":
        (root / "data/intel/pm_desk/calls/call_2026-11-30.json").rename(root / "gone.json")
    elif what == "the control's call":
        (root / "data/intel/rule_book/calls/call_2026-11-27.json").rename(root / "gone.json")
    elif what == "the ledger":
        (root / "data/intel/pm_desk/spend.jsonl").rename(root / "gone.jsonl")
    elif what == "the record":
        (root / step.RECORD_REL).rename(root / "gone.json")
    else:
        (root / "data/intel/pm_desk/calls/call_2026-11-30.json").write_text('{"cut sh')


@pytest.mark.parametrize("what, said", [
    ("a desk call", "desk calls: 1 found, 2"), ("the control's call", "rule book calls: 0 found, 1"),
    ("the ledger", "dollars on the spend ledger: 0 found"), ("the record", "the record is gone"),
    ("half a file", "unreadable call file")])
def test_files_that_do_not_fit_together_stop_everything(root, what, said):
    _day(root)
    _day(root, now=_later(1))
    _lose(root, what)
    got, sess, cloud = _day(root, now=_later(2), replies=[])
    assert got["status"] == "error:state_incomplete" and said in got["problems"][0]
    assert sess.bodies == [] and cloud.saves == []
    assert _pm_desk_rolled(root, "2026-12-02").status == MISS


def test_a_damaged_record_is_never_started_over(root):
    (root / step.RECORD_REL).parent.mkdir(parents=True)
    (root / step.RECORD_REL).write_text('{"days": "gone"}')
    with pytest.raises(ValueError, match="pm_desk_record"):
        _day(root, replies=[])
    assert (root / step.RECORD_REL).read_text() == '{"days": "gone"}'
    assert _pm_desk_rolled(root, "2026-11-30").status == MISS


def test_a_run_killed_after_its_first_call_goes_on_from_that_call(root):
    _day(root)
    (root / step.RECORD_REL).rename(root / "gone.json")      # one call, no row yet: no loss
    got, _, _ = _day(root, now=_later(1))
    assert got["n_days"] == 2 and [r["as_of"] for r in _rec(root)] == ["2026-11-27", "2026-11-30"]


def test_the_desks_files_are_its_own_and_are_all_there():
    """Not in the lists every account syncs: a failure here must not fail another account."""
    desk, rule = (json.loads((REPO / f"config/{n}.json").read_text()) for n in ("pm_desk", "rule_book"))
    assert set(PM_DESK_STATE) == {
        desk["paths"]["calls_dir"] + "/", desk["paths"]["raw_dir"] + "/",
        rule["paths"]["calls_dir"] + "/", desk["budget"]["ledger_rel"], step.CLOSES_REL,
        step.RECORD_REL}
    assert PM_DESK_STATE[-1] == step.RECORD_REL              # never claims an unsaved call
    assert not [x for x in DURABLE_PATHS + DURABLE_DIRS if "pm_desk" in x or "rule_book" in x]


def test_the_set_is_saved_in_order_up_to_a_failure_and_loaded_whole(tmp_path):
    import subprocess

    import test_t412_review_locks_2026_11_24 as r
    a, b = tmp_path / "a", tmp_path / "b"
    for rel in ("raw/x.json", "spend.jsonl", "rec.json"):
        (a / rel).parent.mkdir(parents=True, exist_ok=True)
        (a / rel).write_text(rel)
    rels = ["raw/", "calls/", "spend.jsonl", "rec.json"]
    up = r.SimCloud(tmp_path / "s3", a)
    assert up.push_set(rels) == []                           # calls/ does not exist here: fine
    down = r.SimCloud(tmp_path / "s3", b)
    assert down.pull_set(rels) == []
    assert [(b / x).read_text() for x in ("raw/x.json", "spend.jsonl", "rec.json")] == [
        "raw/x.json", "spend.jsonl", "rec.json"]
    assert r.SimCloud(tmp_path / "empty", tmp_path / "c").pull_set(rels) == []      # a first run

    def refuse(word, err):
        def aws(self, *args, timeout_s=None):
            assert 0 < timeout_s <= 120                      # a hung copy must not eat the job
            bad = any(word in str(x) for x in args)
            self.ops.append(args[2])
            return subprocess.CompletedProcess(args, 1 if bad else 0, "", err if bad else "")
        return type("Refusing", (r.SimCloud,), {"_aws": aws})
    c = refuse("spend", "An error occurred (AccessDenied)")(tmp_path / "s3", a)
    assert c.push_set(rels) == ["spend.jsonl", "rec.json"]   # the record was not sent ahead
    assert len(c.ops) == 2
    c = refuse("spend", "Could not connect to the endpoint URL")(tmp_path / "s3", b)
    assert c.pull_set(rels) == ["spend.jsonl"]
    c = refuse("raw", "An error occurred (404) when calling HeadObject: Not Found")(tmp_path / "s3", b)
    assert c.pull_set(rels) == ["raw/"]                      # a directory is never "not found"
    c = refuse("spend", "An error occurred (404) when calling HeadObject: Not Found")(tmp_path / "s3", b)
    assert c.pull_set(rels) == []


# ── one complete panel ─────────────────────────────────────────────────────────
def _shift(closes, names, days=1):
    return {k: (v.iloc[:-days] if k in names else v) for k, v in closes.items()}


def test_a_panel_that_is_not_complete_through_the_last_session_spends_nothing(root):
    _day(root)
    now = _later(1)
    full = _upto(_prices(), now)
    for closes, said in (
            ({k: v for k, v in full.items() if k != "SPY"}, "SPY close is missing"),
            (_shift(full, list(full)), "SPY close is 2026-11-27, not 2026-11-30"),
            (_shift(full, NAMES[:3]), "only 38 of 41 names")):
        got, sess, _ = _day(root, now=now, closes=closes, replies=[])
        assert got["status"] == "error:prices" and said in got["problems"][0] and sess.bodies == []
    assert len(_rec(root)) == 1 and _pm_desk_rolled(root, "2026-12-01").status == MISS
    got, _, _ = _day(root, now=now, closes=_shift(full, NAMES[:2]))          # 39 of 41
    assert got["call"] == "ok"


def test_a_holiday_is_not_a_missing_session():
    assert step.session_before("2026-11-27") == "2026-11-25"                 # Thanksgiving
    assert step.session_before("2026-11-30") == "2026-11-27"


@pytest.mark.parametrize("gone", ["every price", "the last price"])
def test_a_held_name_without_a_price_waits_for_a_person_and_can_be_settled(root, gone):
    _day(root)
    now, full = _later(2), _prices()
    _day(root, now=_later(1))
    closes = _upto(full, now)
    if gone == "every price":
        closes.pop("S39")
    else:
        closes = _shift(closes, ["S39"])
    got, sess, _ = _day(root, now=now, closes=closes, replies=[])
    assert got["status"].startswith("error:") and "S39" in got["problems"][0] and sess.bodies == []
    assert len(_rec(root)) == 2 and _pm_desk_rolled(root, "2026-12-02").status == MISS
    _settle(root, "S39", "2026-12-01", 2 * float(full["S39"]["2026-11-30"]))
    got, _, _ = _day(root, now=now, closes=closes, replies=[_book("S38"), _book("S38")])
    assert got["status"] == fl.RUNNING and got["book"] == pytest.approx(1.2, abs=0.01)
    later = {k: v for k, v in _upto(full, _later(3)).items() if k != "S39"}
    got, _, _ = _day(root, now=_later(3), closes=later)
    call = json.loads((root / "data/intel/pm_desk/calls/call_2026-12-02.json").read_text())
    assert {p["symbol"] for p in call["positions"]} == {"S38"}               # cannot be bought
    got, _, _ = _day(root, now=_later(4), closes=_upto(full, _later(4)) | {"S39": later["S38"][:0]},
                     replies=[_book("S38")])
    assert got["book"] == pytest.approx(1.2, abs=0.01) and got["status"] == fl.RUNNING


def test_a_sold_name_whose_ticker_is_dropped_keeps_its_result(root):
    """Alpaca answers for the symbols of today: after a change of ticker the old one is empty,
    is another company's, or is cut short. The desk keeps the closes it saw of every name it
    called."""
    closes = _prices()
    closes["S39"] = closes["S39"].copy()
    closes["S39"]["2026-12-01":] *= 1.1
    _day(root, closes=closes)
    _day(root, now=_later(1), closes=closes, replies=[_book("S38"), _book("S38")])
    got, _, _ = _day(root, now=_later(2), closes=closes, replies=[_book("S38"), _book("S38")])
    assert got["book"] == pytest.approx(1.02, abs=0.002)
    for n, now in ((3, {}), (4, {"S39": d._series(900.0, 0.0, DAYS)["2026-12-02":]}),
                   (7, {"S39": closes["S39"][:"2026-11-27"]})):
        left = {k: v for k, v in closes.items() if k != "S39"} | now
        got, _, _ = _day(root, now=_later(n), closes=left, replies=[_book("S38"), _book("S38")])
        assert got["status"] == fl.RUNNING and got["book"] == pytest.approx(1.02, abs=0.004)
        assert not any("past value" in p for p in got["problems"])


def test_a_dropped_ticker_costs_neither_the_control_nor_a_reader_its_value(root):
    from scripts import run_pm_desk as desk
    _day(root)
    _day(root, now=_later(1), replies=[_book("S38"), _book("S38")])
    _day(root, now=_later(2), replies=[_book("S38"), _book("S38")])
    rule, _ = pm_service.load_calls(str(root / "data/intel/rule_book/calls"))
    other = next(p["symbol"] for p in rule[0]["positions"] if p["symbol"] not in ("S39", "S38"))
    _edit_calls(root, "rule_book", ("S39", other))                     # the control sold it since
    left = {k: v for k, v in _prices().items() if k not in ("S39", other)}
    got, _, _ = _day(root, now=_later(3), closes=left, replies=[_book("S38"), _book("S38")])
    assert got["status"] == fl.RUNNING and got["rule_book"] is not None
    told = desk.report(root, closes=_upto(left, _later(3)), out=lambda *_: None)
    assert told["book_return"] == pytest.approx(got["book"] - 1, abs=1e-4)


def test_the_prices_kept_do_not_go_stale_as_the_window_moves_on(root):
    """Each day's prices start a day later than the last day's: that is not a dropped ticker."""
    for n in (0, 1, 2):
        got, _, _ = _day(root, now=_later(n), closes={k: v.iloc[n:] for k, v in _prices().items()})
        assert got["status"] == fl.RUNNING and got["n_days"] == n + 1


def test_a_settlement_that_is_corrected_leaves_nothing_behind(root):
    ended = {**_prices(), "S39": _prices()["S39"][:"2026-11-30"]}
    worth = 2 * float(ended["S39"].iloc[-1])
    _day(root)
    _day(root, now=_later(1))
    _settle(root, "S39", "2026-12-01", worth)
    got, _, _ = _day(root, now=_later(2), closes=ended, replies=[_book("S38"), _book("S38")])
    assert got["book"] == pytest.approx(1.2, abs=0.01)
    _settle(root, "S39", "2026-12-02", worth)                 # it was a day later
    _day(root, now=_later(3), closes=ended, replies=[_book("S38"), _book("S38")])
    assert _rec(root)[2]["book"] == pytest.approx(1, abs=0.01)


def test_a_second_run_whose_source_lost_the_days_price_keeps_what_the_first_saw(root):
    closes = _crash("2026-12-01", 1.1)
    _day(root, closes=closes)
    _day(root, now=_later(1), closes=closes)
    first, _, _ = _day(root, now=_later(2), closes=closes)
    got, _, _ = _day(root, now=_later(2), closes=_shift(_upto(closes, _later(2)), ["S39"]))
    assert got["status"] == fl.RUNNING and got["book"] == first["book"] > 1.03
    assert not any("past value" in p for p in got["problems"])


def test_a_call_is_judged_by_the_stock_list_it_was_filed_under(root):
    """A name in it is settled, or leaves the index, and the day is run again."""
    _day(root)
    _settle(root, "S39", "2026-11-27", 89.0)
    got, _, _ = _day(root, replies=[])
    assert got["status"] == fl.RUNNING and "closed" not in _record(root)
    got, _, _ = _day(root, universe=[s for s in NAMES if s != "S38"] + ["SPY"], replies=[])
    assert got["status"] == fl.RUNNING and "closed" not in _record(root)


def test_a_name_sold_that_day_needs_a_believable_price_too(root):
    _day(root)
    _day(root, now=_later(1), replies=[_book("S38"), _book("S38")])          # S39 is sold on 12-01
    split = _prices()
    split["S39"] = split["S39"].copy()
    split["S39"]["2026-12-01":] *= 0.5
    got, sess, _ = _day(root, now=_later(2), closes=split, replies=[])
    assert got["status"] == "error:split_suspected" and sess.bodies == []
    for n in (2, 3):                                         # ended the day before: waits for good
        got, sess, _ = _day(root, now=_later(n), replies=[],
                            closes={**_prices(), "S39": _prices()["S39"][:"2026-11-30"]})
        assert got["status"] == "error:held_name_unpriced" and "S39" in got["problems"][0]
    held = {**_prices(), "S39": _prices()["S39"].drop(pd.Timestamp("2026-12-01"))}
    got, _, _ = _day(root, now=_later(3), closes=held)        # it only missed the day
    assert got["status"] == fl.RUNNING and got["n_days"] == 4


def _settle(root, sym, date, price):
    cfg = json.loads((root / "config/pm_desk.json").read_text())
    cfg["forward_run"]["settled"] = {sym: {"date": date, "price": price}}
    _config(root, **cfg)


def test_an_unadjusted_split_waits_one_day_and_a_real_move_does_not(root):
    _day(root)
    _day(root, now=_later(1))
    for factor, status in ((0.5, "error:split_suspected"), (10.0, "error:split_suspected"),
                           (0.6, fl.RUNNING)):
        closes = _prices()
        closes["S38"] = closes["S38"].copy()
        closes["S38"]["2026-12-01":] *= factor
        got, sess, _ = _day(root, now=_later(2), closes=closes,
                            replies=None if status == fl.RUNNING else [])
        assert got["status"] == status, got["problems"]


def test_the_real_fetch_asks_for_every_name_the_record_needs(root, monkeypatch):
    """No panel handed in, as in the daily run: the universe, every called name of both books
    and SPY, closes before today only, back past the first call."""
    from scripts import run_pm_desk as desk
    _day(root)
    asked = {}

    def fetch(client, symbols, *, before, lookback_days):
        asked.update(client=client, symbols=symbols, before=before, days=lookback_days)
        return {k: v for k, v in _upto(_prices(), _later(400)).items()
                if v.index[-1] < pd.Timestamp(before) or True}
    monkeypatch.setattr(desk, "fetch_panel", lambda *a, **k: _upto(fetch(*a, **k), _later(1)))
    monkeypatch.setattr(desk, "resolve_universe", lambda cfg, r, day: NAMES[:30] + ["SPY"])
    monkeypatch.setattr("scripts.run_rule_book.PANEL_DAYS", 10)
    got = step.run_step(root, now=_later(1), client="the broker", session=d.FakeSession([]),
                        elapsed=lambda: 9999, out=lambda *_: None)
    assert got["n_days"] == 2 and asked["client"] == "the broker" and asked["before"] == "2026-12-01"
    assert {"S39", "S38", "SPY"} <= set(asked["symbols"]) and len(asked["symbols"]) > 31
    assert asked["days"] >= 400
    monkeypatch.setattr("scripts.run_rule_book.PANEL_DAYS", 999)
    step.run_step(root, now=_later(1), session=d.FakeSession([]), elapsed=lambda: 9999,
                  out=lambda *_: None)
    assert asked["days"] == 999


# ── money ──────────────────────────────────────────────────────────────────────
def _ledger(root):
    p = root / "data/intel/pm_desk/spend.jsonl"
    return [json.loads(x)["cost_usd"] for x in p.read_text().splitlines()] if p.exists() else []


def test_a_call_that_cannot_be_saved_first_is_not_made(root):
    got, sess, _ = _day(root, replies=[], cloud=_Cloud(root, not_saved=["x"]))
    assert sess.bodies == [] and got["call"] == "skipped:cannot_save_before_paying"
    assert _ledger(root) == [9.0, -9.0] and "NOT saved" in got["problems"][-1]
    _day(root, replies=[], cloud=_Cloud(root, not_saved=["x"]))
    got, sess, _ = _day(root)                                # nothing was paid: it may try again
    assert got["call"] == "ok"
    raw = [json.loads(p.read_text()) for p in sorted((root / "data/intel/pm_desk/raw").glob("*"))]
    assert sorted((r["attempt"], r["stopped"]) for r in raw) == [
        (1, "not_saved"), (2, "not_saved"), (3, "end_turn")]


def test_a_run_killed_during_the_call_leaves_the_attempt_and_its_ceiling_on_the_books(root):
    class Kill(BaseException):
        pass

    class Dies:
        def post(self, *a, **k):
            raise Kill
    for n in (1, 2):
        with pytest.raises(Kill):
            _day(root, replies=Dies())
        assert _ledger(root) == [9.0] * n
    got, sess, _ = _day(root, replies=[])                    # two attempts that may have been paid
    assert sess.bodies == [] and got["call"] == "skipped:attempts_exhausted(2)"


def test_a_request_that_was_sent_and_never_answered_is_booked(root):
    import requests

    class NoAnswer:
        def post(self, *a, **k):
            raise requests.exceptions.ReadTimeout()

    class NoLine:
        def post(self, *a, **k):
            raise requests.exceptions.ConnectionError()
    got, _, _ = _day(root, replies=NoAnswer())
    assert got["call"] == "skipped:model_call_error:PMCallError" and got["cost_usd"] == 2.5
    assert sum(_ledger(root)) == pytest.approx(2.5)
    assert pm_service.paid_attempts(str(root / "data/intel/pm_desk/raw"), "2026-11-27") == 1


def test_an_answer_sent_back_and_never_answered_again_is_booked_too(root):
    """The first answer stands; the request that timed out may have been billed."""
    import requests
    first = d.FakeSession([_book("S39", "S38")])

    class Once:
        def post(self, *a, **k):
            if first.bodies:
                raise requests.exceptions.ReadTimeout()
            return first.post(*a, **k)
    got, _, _ = _day(root, replies=Once())
    raw = json.loads((root / "data/intel/pm_desk/raw/pm_raw_2026-11-27.json").read_text())
    assert got["call"] == "ok" and raw["assumed_usd"] == 2.5
    assert got["cost_usd"] == pytest.approx(raw["usage"]["cost_usd"] + 2.5)
    assert sum(_ledger(root)) == pytest.approx(got["cost_usd"])


def test_a_run_killed_during_a_later_call_leaves_a_row_that_says_so(root):
    """Without it three dead runs in a row read as three days on which nobody asked."""
    class Dies:
        def post(self, *a, **k):
            raise KeyboardInterrupt
    paid = _day(root)[0]["cost_usd"]
    with pytest.raises(KeyboardInterrupt):
        _day(root, now=_later(1), replies=Dies())
    row = _rec(root)[-1]
    assert (row["as_of"], row["call"]) == ("2026-11-30", step.RUN_DIED) and fl.voided(row["call"])
    assert row["spent"] == pytest.approx(paid)                # only what can never be given back
    keep = root.with_name("keep")
    shutil.copytree(root, keep)
    got, _, _ = _day(root, now=_later(1))                     # the same day again: it may retry
    row = _rec(root)[-1]
    assert got["call"] == row["call"] == "ok"
    assert row["cost_usd"] == pytest.approx(3.0 + got["cost_usd"])
    _day(keep, now=_later(2))                                 # or the next day: it is on the books
    died = _rec(keep)[1]
    assert (died["call"], died["cost_usd"]) == (step.RUN_DIED, 3.0)
    assert died["spent"] == pytest.approx(paid + 3.0)
    # an attempt that could not be saved first leaves the row as it was
    _day(root, now=_later(2), replies=[], cloud=_Cloud(root, not_saved=["x"]))
    row = _rec(root)[-1]
    assert (row["call"], row["cost_usd"]) == ("skipped:cannot_save_before_paying", 0.0)


def test_a_run_that_dies_between_its_last_saves_does_not_lock_the_desk(root):
    """The call and the ledger were saved outside, the record was not: its copy there still has
    the row from before the answer."""
    _day(root)
    cloud = _Cloud(root)
    kept = {}

    def push(rels):
        kept.setdefault("record", (root / step.RECORD_REL).read_text())      # the save before paying
        return []
    cloud.push_set = push
    got, _, _ = _day(root, now=_later(1), cloud=cloud)
    assert got["call"] == "ok" and step.RUN_DIED in kept["record"]
    (root / step.RECORD_REL).write_text(kept["record"])
    after, _, _ = _day(root, now=_later(2))
    row = _rec(root)[1]
    assert after["status"] == fl.RUNNING
    assert row["call"] == "ok" and row["cost_usd"] == pytest.approx(got["cost_usd"])


def test_the_months_budget_is_checked_against_the_most_a_call_can_cost(root):
    p = root / "data/intel/pm_desk/spend.jsonl"
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps({"ts": "2026-11-05T14:00:00+00:00", "month": "2026-11",
                             "cost_usd": 21.5}) + "\n")
    got, sess, _ = _day(root, replies=[])                    # 21.5 + 9 is over 30; + 2.5 is not
    assert sess.bodies == [] and got["call"].startswith("skipped:") and "budget" in got["call"]


def test_no_call_is_made_once_it_could_know_what_the_book_will_pay(root):
    """The book buys at today's close. After 12:30 in New York a call may have seen it."""
    _day(root)
    late = _later(1).replace(hour=17, minute=30)             # 12:30 EST
    got, sess, _ = _day(root, now=late, replies=[])
    assert sess.bodies == [] and got["call"] == "skipped:too_late_for_todays_close"
    assert got["n_days"] == 2
    got, _, _ = _day(root, now=late - dt.timedelta(minutes=1))
    assert got["call"] == "ok" and _rec(root)[-1]["call"] == "ok"


def test_the_clock_is_read_again_after_the_prices_are_in(root, monkeypatch):
    from scripts import run_pm_desk as desk
    _day(root)
    age = {"s": 650.0}

    def slow(*a, **k):
        age["s"] += 51
        return _upto(_prices(), _later(1))
    monkeypatch.setattr(desk, "fetch_panel", slow)
    sess = d.FakeSession([])
    got = step.run_step(root, now=_later(1), universe=NAMES + ["SPY"], session=sess,
                        elapsed=lambda: age["s"], out=lambda *_: None)
    assert sess.bodies == [] and got["call"] == "skipped:late" and got["n_days"] == 2
    assert any("701s old" in p for p in got["problems"])


# ── the limits, on the day and after ───────────────────────────────────────────
def _rules(root, **stops):
    cfg = json.loads((root / "config/pm_desk.json").read_text())
    cfg["forward_run"]["stops"] = stops
    _config(root, **cfg)


def _crash(day="2026-12-01", factor=0.4):
    closes = _prices()
    for s in ("S39", "S38"):
        closes[s] = closes[s].copy()
        closes[s][day:] *= factor
    return closes


def test_a_limit_is_judged_with_today_in_it_before_any_money_is_spent(root):
    _rules(root, trail_points=10)
    _day(root)
    _day(root, now=_later(1))
    got, sess, _ = _day(root, now=_later(2), closes=_crash(), replies=[])
    assert got["status"] == fl.STOPPED and sess.bodies == [] and got["call"] == "skipped:stopped"
    assert any("to be confirmed" in p for p in got["problems"]) and "closed" not in _record(root)
    # the next day's prices agree: now it is final, and nothing is fetched or paid again
    got, sess, _ = _day(root, now=_later(3), closes=_crash(), replies=[])
    assert got["status"] == fl.STOPPED and _record(root)["closed"]["since"] == "2026-12-01"
    assert sess.bodies == [] and got["n_days"] == 4
    got = step.run_step(root, now=_later(4), client=None, out=lambda *_: None)
    assert got["status"] == fl.STOPPED and "write it up" in got["problems"][0]
    assert len(_rec(root)) == 4 and _pm_desk_rolled(root, "2026-12-04").status == NOT_DUE


def test_a_stop_that_the_next_days_prices_do_not_confirm_is_not_a_stop(root):
    _rules(root, trail_points=10)
    _day(root)
    _day(root, now=_later(1))
    got, _, _ = _day(root, now=_later(2), closes=_crash(), replies=[])
    assert got["status"] == fl.STOPPED
    got, _, _ = _day(root, now=_later(3))                    # the source corrected itself
    assert got["status"] == fl.RUNNING and got["call"] == "ok" and "closed" not in _record(root)
    assert any("a past value changed: book on 2026-12-01" in p for p in got["problems"])
    row = _rec(root)[2]
    assert row["book_first"] < 0.8 and row["book"] == pytest.approx(1, abs=0.02)


def test_one_morning_of_wrong_prices_cannot_close_the_desk(root):
    """The breach belongs to a month end that is long past, so the day its row was written says
    nothing. What confirms it is a second morning."""
    _rules(root, trail_points_month_end=15, trail_after_months=0)
    good, bad = _crash("2026-10-28", 0.8), _crash("2026-10-28", 0.8)
    for s in ("S39", "S38"):
        bad[s]["2026-10-29":] *= 0.7
    start = dt.datetime(2026, 10, 26, 14, 0, tzinfo=dt.timezone.utc)

    def run(n, closes, **kw):
        return _day(root, now=start + dt.timedelta(days=n), closes=closes, **kw)[0]
    for n in (0, 1, 2, 3, 4, 7, 8):
        assert run(n, good)["status"] == fl.RUNNING
    got = run(9, bad, replies=[])
    assert got["status"] == fl.STOPPED and any("to be confirmed" in p for p in got["problems"])
    assert "closed" not in _record(root)
    run(9, bad, replies=[])                                   # the same morning is not a second one
    assert "closed" not in _record(root)
    got = run(10, good, replies=[_book("S01"), _book("S01")])
    assert got["status"] == fl.RUNNING and got["call"] == "ok" and "breach" not in _record(root)
    run(11, bad, replies=[])
    assert "closed" not in _record(root)                      # it starts counting again
    got = run(14, bad, replies=[])
    assert _record(root)["closed"]["since"] == "2026-10-30" and got["status"] == fl.STOPPED


def test_two_mornings_that_show_different_stops_confirm_neither(root):
    _rules(root, trail_points=10)
    _day(root)
    _day(root, now=_later(1))
    _day(root, now=_later(2), closes=_crash("2026-12-01"), replies=[])
    _day(root, now=_later(3), closes=_crash("2026-12-02"), replies=[])
    assert "closed" not in _record(root)
    assert _record(root)["breach"] == {"since": "2026-12-02", "seen": "2026-12-03"}
    _day(root, now=_later(4), closes=_crash("2026-12-02"), replies=[])
    assert _record(root)["closed"]["since"] == "2026-12-02"


def test_a_fall_of_exactly_the_limit_is_not_more_than_it():
    rows = _rows(("2027-01-04", 1.0, 1.0), ("2027-01-05", 0.75, 1.0))
    assert fl.pauses(rows, RULES) == []


def test_a_correction_keeps_the_first_value_of_all():
    rows = [{"as_of": "2027-01-05", "book": 1.0}]
    for v in (0.9, 0.8):
        assert "past value" in step.correct(rows, {"book": {"2027-01-05": v}})
    assert rows == [{"as_of": "2027-01-05", "book": 0.8, "book_first": 1.0}]


def test_on_a_halted_session_nothing_trades_but_stops():
    """Halted after the first date, up to and including the second."""
    from intelligence.pm_desk import pm_book
    closes = {"SPY": d._series(400.0, 0.0, DAYS), "A": d._series(50.0, 0.0, DAYS),
              "B": d._series(50.0, 0.0, DAYS), "C": d._series(50.0, 0.0, DAYS)}
    closes["C"] = closes["C"].copy()
    closes["C"]["2026-12-02":] *= 0.5                         # through its stop

    def call(day, *syms):
        return {"as_of": day, "positions": [{**d._pos(s, 0.2), "entry_ref_date": day} for s in syms]}
    calls = [call("2026-11-30", "A", "C"), call("2026-12-01", "B", "C")]      # swap A for B on 12-02

    def held(upto, halted):
        return {p["symbol"] for p in pm_book.replay(calls, closes, upto=upto, halted=halted).positions}
    assert held("2026-12-02", [("2026-12-01", None)]) == {"A", "C"}           # the swap waits
    assert held("2026-12-03", [("2026-12-01", None)]) == {"A"}                # the stop does not
    assert held("2026-12-02", [("2026-12-02", None)]) == {"B", "C"}           # that day had traded
    assert held("2026-12-03", [("2026-12-01", "2026-12-03")]) == {"A"}        # the review's own day
    assert held("2026-12-04", [("2026-12-01", "2026-12-03")]) == {"B"}


def _fall_then_drift():
    """Two names halve and worse on 12-01; the third runs up on 12-02 and gives most of it
    back on 12-03. A desk that is not paused trims the third at the top."""
    closes = _crash()
    closes["S37"] = closes["S37"].copy()
    closes["S37"]["2026-12-02":] *= 1.6
    closes["S37"]["2026-12-03":] *= 0.7
    return closes


def _nav(root, closes, upto, halted):
    from intelligence.pm_desk import pm_book
    calls, _ = pm_service.load_calls(str(root / "data/intel/pm_desk/calls"))
    return float(pm_book.replay(calls, closes, upto=upto, halted=halted).nav.iloc[-1])


def test_every_reader_of_the_record_applies_its_pauses(root):
    from scripts import run_pm_desk as desk
    from scripts import run_rule_book as rule
    _rules(root, peak_drawdown=0.2)
    closes, three = _fall_then_drift(), [_book("S39", "S38", "S37")] * 2
    _day(root, closes=closes, replies=list(three))
    _day(root, now=_later(1), closes=closes, replies=list(three))
    for n in (2, 3, 4):
        got, _, _ = _day(root, now=_later(n), closes=closes, replies=[])
        assert got["status"] == fl.PAUSED
    halted = [("2026-12-01", None)]
    paused, traded = (_nav(root, closes, "2026-12-03", h) for h in (halted, ()))
    assert abs(paused - traded) > 0.01                        # the pause matters here
    assert _rec(root)[-1]["book"] == pytest.approx(paused, abs=1e-6)
    seen = _upto(closes, _later(4))
    assert desk.report(root, closes=seen, out=lambda *_: None)["book_return"] == pytest.approx(
        paused - 1, abs=1e-4)
    assert rule.compare(root, closes=seen, out=lambda *_: None)["desk"] == pytest.approx(
        paused - 1, abs=1e-4)
    # and so does the model, shown its own record in the first call after the review
    _rules(root, peak_drawdown=0.2, drawdown_reviews=["2026-12-03"])
    got, sess, _ = _day(root, now=_later(4), closes=closes, replies=[_book("S01"), _book("S01")])
    shown = json.loads(sess.bodies[0]["messages"][0]["content"])["book"]["summary"]
    assert got["status"] == fl.RUNNING and shown["book_return"] == pytest.approx(paused - 1, abs=1e-4)


def test_every_reader_of_the_record_carries_a_settled_holding_at_its_worth(root):
    from scripts import run_pm_desk as desk
    _day(root)
    _day(root, now=_later(1))
    cfg = json.loads((root / "config/pm_desk.json").read_text())
    cfg["forward_run"]["settled"] = {"s39": {"date": "2026-12-01", "price": 2 * float(_prices()["S39"]["2026-11-30"])}}
    _config(root, **cfg)
    closes = _shift(_upto(_prices(), _later(2)), ["S39"])
    assert desk.report(root, closes=closes, out=lambda *_: None)["book_return"] == pytest.approx(0.2, abs=0.01)


def test_a_paused_desk_buys_nothing_until_the_session_after_the_review(root):
    _rules(root, peak_drawdown=0.2)
    _day(root, replies=[_book("S39", "S38", "S37"), _book("S39", "S38", "S37")])
    _day(root, now=_later(1), replies=[_book("S39", "S38", "S01"), _book("S39", "S38", "S01")])
    _day(root, now=_later(2), closes=_crash("2026-12-02"))    # files a call on 12-01's close
    for n in (3, 4):
        got, sess, _ = _day(root, now=_later(n), closes=_crash("2026-12-02"), replies=[])
        assert got["status"] == fl.PAUSED and got["call"] == "skipped:paused" and sess.bodies == []
    held = _rec(root)[-1]["n_open"]
    _rules(root, peak_drawdown=0.2, drawdown_reviews=["2026-12-04"])
    got, sess, _ = _day(root, now=_later(4), closes=_crash("2026-12-02"), replies=[])
    assert got["status"] == fl.PAUSED and _rec(root)[-1]["n_open"] == held     # the review's day
    got, sess, _ = _day(root, now=_later(7), closes=_crash("2026-12-02"),
                        replies=[_book("S01"), _book("S01")])
    assert got["status"] == fl.RUNNING and got["call"] == "ok" and got["n_days"] == 6


def test_a_review_that_arrives_late_does_not_trade_the_past(root):
    """Dated 12-01, in the image on 12-07: nobody could have traded on 12-02 to 12-04, and the
    record must not say the desk did."""
    from scripts import run_pm_desk as desk
    _rules(root, peak_drawdown=0.2)
    closes, three = _fall_then_drift(), [_book("S39", "S38", "S37")] * 2
    for n in (0, 1):
        _day(root, now=_later(n), closes=closes, replies=list(three))
    for n in (2, 3, 4):
        assert _day(root, now=_later(n), closes=closes, replies=[])[0]["status"] == fl.PAUSED
    before = _rec(root)
    _rules(root, peak_drawdown=0.2, drawdown_reviews=["2026-12-01", "2026-11-30"])
    got, _, _ = _day(root, now=_later(7), closes=closes, replies=[_book("S01")] * 2)
    assert got["status"] == fl.RUNNING and got["call"] == "ok"
    assert any("2026-12-01 reached the desk only now" in p for p in got["problems"])
    rows = _rec(root)
    assert rows[:len(before)] == before                       # nothing in the past moved
    assert rows[-1]["book"] == pytest.approx(
        _nav(root, closes, "2026-12-04", [("2026-12-01", None)]), abs=1e-6)
    got, _, _ = _day(root, now=_later(8), closes=closes, replies=[_book("S01")] * 2)
    assert got["book"] == pytest.approx(
        _nav(root, closes, "2026-12-07", [("2026-12-01", "2026-12-04")]), abs=1e-6)
    assert not any("only now" in p for p in got["problems"])
    told = desk.report(root, closes=_upto(closes, _later(8)), out=lambda *_: None)
    assert told["book_return"] == pytest.approx(got["book"] - 1, abs=1e-4)
    # what counts is what the record has seen: a date taken out of the config, or one not yet
    # read by the desk, changes nothing
    for dates in ([], ["2026-12-01", "2026-12-03"]):
        _rules(root, peak_drawdown=0.2, drawdown_reviews=dates)
        told = desk.report(root, closes=_upto(closes, _later(8)), out=lambda *_: None)
        assert told["book_return"] == pytest.approx(got["book"] - 1, abs=1e-4)


def test_a_review_from_before_the_fall_does_not_lift_it_however_late_it_is_read():
    rows = _rows(("2027-01-04", 1.0, 1.0), ("2027-01-05", 0.7, 1.0), ("2027-01-06", 0.7, 1.0))
    late = {**RULES, "drawdown_reviews": ["2027-01-04"], "reviews_seen": {"2027-01-04": "2027-01-06"}}
    assert fl.pauses(rows, late) == [("2027-01-05", None)]


def test_a_pause_that_only_wrong_prices_made_is_taken_back(root):
    """Found on a bad morning, undone the next: the sessions after it trade as if it had never
    been, in the same run that corrects the price."""
    _rules(root, peak_drawdown=0.2)
    good, bad = _prices(), _crash()
    for s in ("S37", "S36"):                                  # and prices that make trading matter
        for c in (good, bad):
            c[s] = c[s].copy()
            c[s]["2026-12-02":] *= 1.6 if s == "S37" else 0.7
            c[s]["2026-12-03":] *= 0.7 if s == "S37" else 1.3
    _day(root, closes=good, replies=[_book("S39", "S38", "S37")] * 2)
    _day(root, now=_later(1), closes=good, replies=[_book("S39", "S37", "S36")] * 2)
    assert _day(root, now=_later(2), closes=bad, replies=[])[0]["status"] == fl.PAUSED
    got, _, _ = _day(root, now=_later(4), closes=good, replies=[_book("S39")] * 2)
    assert got["status"] == fl.RUNNING
    assert got["book"] == pytest.approx(_nav(root, good, "2026-12-03", ()), abs=1e-6)


def test_the_control_files_its_month_while_the_desk_is_paused(root):
    _rules(root, peak_drawdown=0.2)
    _day(root, replies=[_book("S39", "S38", "S37")] * 2)
    _day(root, now=_later(1), replies=[_book("S39", "S38", "S37")] * 2)
    got, _, _ = _day(root, now=_later(2), closes=_crash(), replies=[])
    assert got["status"] == fl.PAUSED
    rule, _ = pm_service.load_calls(str(root / "data/intel/rule_book/calls"))
    assert [c["as_of"] for c in rule] == ["2026-11-27", "2026-12-01"]


def test_a_day_the_control_could_not_be_valued_is_filled_in_later(root):
    _day(root)
    _day(root, now=_later(1))
    rule, _ = pm_service.load_calls(str(root / "data/intel/rule_book/calls"))
    other = next(p["symbol"] for p in rule[0]["positions"] if p["symbol"] not in ("S39", "S38"))
    got, _, _ = _day(root, now=_later(2), closes=_shift(_upto(_prices(), _later(2)), [other]))
    assert "rule_book" not in _rec(root)[-1]
    assert any(p.startswith("rule book: no close up to 2026-12-01") for p in got["problems"])
    _day(root, now=_later(3))
    rows = _rec(root)
    assert rows[2]["rule_book"] > 0 and rows[2]["rule_book_filled"] is True
    assert rows[2]["rule_book_bench"] == rows[2]["bench"] and "rule_book_filled" not in rows[3]


def test_a_pause_that_begins_in_a_session_without_a_run_stops_what_came_after_it(root):
    """12-01 crashes while the machine is down. The filled-in rows hold the pause, so the
    call in force may not trade on 12-02 or 12-03."""
    _rules(root, peak_drawdown=0.2)
    closes = _fall_then_drift()
    for n in (0, 1):
        _day(root, now=_later(n), closes=closes, replies=[_book("S39", "S38", "S37")] * 2)
    got, sess, _ = _day(root, now=_later(4), closes=closes, replies=[])
    rows = _rec(root)
    assert [r["call"] for r in rows[2:]] == [step.NO_RUN, step.NO_RUN, "skipped:paused"]
    assert [r.get("filled") for r in rows[2:]] == [True, True, None]
    assert any("2 session(s) without a run" in p for p in got["problems"])
    assert fl.pauses(rows, {"peak_drawdown": 0.2}) == [("2026-12-01", None)]
    assert rows[-1]["book"] == pytest.approx(
        _nav(root, closes, "2026-12-03", [("2026-12-01", None)]), abs=1e-6)


def test_the_window_ends_the_desk(root):
    cfg = json.loads((root / "config/pm_desk.json").read_text())
    cfg["forward_run"].update(max_days=5, reads=[{"id": "last", "after_days": 5, "done": None}])
    _config(root, **cfg)
    _day(root)
    got, sess, _ = _day(root, now=_later(2), replies=[])     # day 5 since 11-27
    assert got["status"] == fl.ENDED and sess.bodies == [] and got["n_days"] == 3
    assert _record(root)["closed"]["state"] == fl.ENDED
    got, _, _ = _day(root, now=_later(3), replies=[])
    assert got["status"] == fl.ENDED and any("the last read is due" in p for p in got["problems"])
    assert _pm_desk_rolled(root, "2026-12-03").status == NOT_DUE


@pytest.mark.parametrize("sym, w", [("ZZZ", 0.1), ("S01", 0.21)])
def test_a_filed_call_that_breaks_the_mandate_stops_the_desk(root, monkeypatch, sym, w):
    from scripts import run_pm_desk as desk
    _day(root)

    def bad(r, **kw):
        old = json.loads((root / "data/intel/pm_desk/calls/call_2026-11-27.json").read_text())
        old.update(as_of="2026-11-30")
        old["positions"][0].update(symbol=sym, target_weight=w)
        (root / "data/intel/pm_desk/calls/call_2026-11-30.json").write_text(json.dumps(old))
        return {"status": "ok", "cost_usd": 0.1, "mode": "daily_check"}
    monkeypatch.setattr(desk, "run", bad)
    got, _, _ = _day(root, now=_later(1))
    assert got["status"] == fl.STOPPED and any("breaks the mandate" in p for p in got["problems"])
    assert _record(root)["closed"]["since"] == "2026-11-30"


def test_a_read_that_is_due_and_too_many_voided_calls_are_reported(root):
    cfg = json.loads((root / "config/pm_desk.json").read_text())
    cfg["forward_run"].update(voided_window=3, reads=[{"id": "4-week", "after_days": 4, "done": None}])
    _config(root, **cfg)
    _day(root)
    for n in (1, 2):
        got, _, _ = _day(root, now=_later(n), replies=[d._final("hm"), d._final("hm")])
    assert any("67% of the last 3 sessions' calls were voided" in p for p in got["problems"])
    assert any("4-week read is due" in p for p in got["problems"])


# ── the record ─────────────────────────────────────────────────────────────────
def test_the_control_holds_stocks_only_and_never_resizes_between_its_calls(root):
    """Its own two settings (rule_book.BAND, MAX_CALL_AGE_DAYS) reach the replay: a name that
    triples is left alone, where the desk's settings would trim it the next day."""
    closes = _prices()
    closes["GLD"] = d._series(100.0, 0.004, DAYS)             # the best score by far, and a fund
    closes["S39"] = closes["S39"].copy()
    closes["S39"]["2026-12-03":] *= 3
    closes["S39"]["2026-12-08":] *= 1.3
    uni = NAMES + ["SPY", "GLD"]
    _day(root, closes=closes, universe=uni, replies=[_book("S01"), _book("S01")])
    rule, _ = pm_service.load_calls(str(root / "data/intel/rule_book/calls"))
    held = [p["symbol"] for p in rule[0]["positions"]]
    assert "S39" in held and "GLD" not in held and "SPY" not in held
    _day(root, now=_later(9), closes=closes, universe=uni, replies=[],       # 12-09, before
         elapsed=lambda: 9999)                                               # December's own call
    w = rule[0]["positions"][0]["target_weight"]
    buy, end = "2026-11-30", "2026-12-08"
    grown = sum(w * closes[s][end] / closes[s][buy] for s in held) + 1 - w * len(held)
    rows = _rec(root)
    assert rows[-1]["rule_book"] == pytest.approx(grown * (1 - w * len(held) * 5 / 1e4), abs=2e-4)
    assert all("rule_book" in r for r in rows) and len(rows) == 8            # the gap is filled


def test_a_failed_save_is_reported(root):
    _day(root)
    got, _, _ = _day(root, now=_later(1), elapsed=lambda: 9999, replies=[],
                     cloud=_Cloud(root, not_saved=["x"]))
    assert got["n_days"] == 2 and "NOT saved" in got["problems"][-1]


def test_a_control_that_breaks_does_not_cost_the_desk_its_row(root, monkeypatch):
    from scripts import run_rule_book as rule

    def boom(*a, **k):
        raise RuntimeError("no membership")
    monkeypatch.setattr(rule, "run", boom)
    got, _, _ = _day(root)
    assert got["n_days"] == 1 and any("rule book: raised RuntimeError" in p for p in got["problems"])
    assert any("cannot be compared" in p for p in got["problems"])


def test_a_desk_call_that_raises_still_leaves_the_days_row_saved(root, monkeypatch):
    from scripts import run_pm_desk as desk
    _day(root)

    def boom(*a, **k):
        raise RuntimeError("no settings")
    monkeypatch.setattr(desk, "run", boom)
    got, _, cloud = _day(root, now=_later(1))
    assert got["call"] == "error:RuntimeError" and got["n_days"] == 2 and len(cloud.saves) == 1
    assert fl.voided(_rec(root)[-1]["call"])


def test_the_record_only_moves_forward():
    rows = [{"date": "2027-01-06", "as_of": "2027-01-05"}]
    with pytest.raises(ValueError, match="older"):
        step.add_rows(rows, {"book": {}}, {"date": "2027-01-05", "as_of": "2027-01-04", "n_calls": 1,
                                           "n_rule_calls": 1, "spent": 0.0})


@pytest.mark.parametrize("which", [".json.tmp", ".json"])
def test_a_record_is_never_left_half_written(root, monkeypatch, which):
    _day(root)
    before = (root / step.RECORD_REL).read_text()
    real = Path.write_text

    def cut(self, text, *a, **k):
        if self.name == "pm_desk_record" + which:
            real(self, text[:40])
            raise OSError("disk full")
        return real(self, text, *a, **k)
    monkeypatch.setattr(Path, "write_text", cut)
    if which == ".json":                                      # it is only ever moved into place
        assert _day(root, now=_later(1))[0]["n_days"] == 2
        return
    with pytest.raises(OSError):
        _day(root, now=_later(1), replies=[])
    assert (root / step.RECORD_REL).read_text() == before


# ── the real daily run ─────────────────────────────────────────────────────────
def _daily_run(tmp_path, patch=None, **kw):
    import test_information_reaches_desks_t412 as h
    import test_t412_review_locks_2026_11_24 as r
    return r._main(tmp_path, patch=patch, day=h.DAY1, **kw)


def test_the_daily_run_is_unchanged_while_the_desk_is_off(tmp_path):
    got = _daily_run(tmp_path)
    assert got["raised"] is None and got["rc"] == 0, got["err"][-1500:]
    assert "13. PM-DESK  off" in got["out"]
    assert "pm_desk" not in (got["hb"].get("streams") or {})
    assert not any("pm_desk" in p for p in got["hb"]["source_register"]["problems"])
    assert not [o for o in got["cloud"].ops if "pm_desk" in o or "rule_book" in o]


def test_the_daily_run_hands_the_desk_its_clock_and_its_store_and_records_the_answer(tmp_path):
    seen = {}

    def patch(mp):
        def fake(root, **kw):
            seen.update(kw, root=root)
            return {"status": "running", "call": "ok", "cost_usd": 0.5, "problems": ["look here"]}
        mp.setattr(step, "run_step", fake)
    got = _daily_run(tmp_path, patch)
    assert got["rc"] == 0, got["err"][-1500:]
    t = seen["elapsed"]()
    assert 0 <= t < 600 and seen["elapsed"]() > t and seen["client"] is not None
    assert seen["cloud"] is got["cloud"] and callable(seen["cloud"].pull_set)
    assert got["hb"]["streams"]["pm_desk"]["cost_usd"] == 0.5
    assert "pm_desk: look here" in got["hb"]["source_register"]["problems"]
    # after the verdict is sealed and the news is in, before the census reads the record
    order = [got["out"].index(s) for s in ("5. STATE", "8. NEWS", "13. PM-DESK", "9. CENSUS")]
    assert order == sorted(order)


def test_a_dry_run_never_reaches_the_desk(tmp_path):
    """The call is real money; a rehearsal of the trading day must not make it."""
    def patch(mp):
        mp.setattr(step, "run_step", lambda *a, **k: pytest.fail("a dry run called the desk"))
    got = _daily_run(tmp_path, patch, armed=False)
    assert got["raised"] is None and "PM-DESK" not in got["out"] + got["err"]


def test_only_account_1_has_a_desk():
    """The other accounts run the same file with another --strategy."""
    src = (REPO / "scripts/run_paper_cloud_day.py").read_text()
    at = src.index("from paper_trader.pm_desk_step import run_step")
    gate = src[:at].rstrip().splitlines()[-2:]
    assert gate[0].strip() == 'if args.strategy == "trend_sleeve" and not args.dry_run:'
    assert gate[1].strip() == "try:" and src.count("pm_desk_step") == 1


def test_a_desk_that_raises_does_not_touch_the_trading_verdict(tmp_path):
    def patch(mp):
        def boom(*a, **k):
            raise RuntimeError("the desk broke")
        mp.setattr(step, "run_step", boom)
    got = _daily_run(tmp_path, patch)
    assert got["rc"] == 0 and "the desk broke" in got["err"]
    assert any("pm_desk: raised RuntimeError" in p for p in got["hb"]["source_register"]["problems"])
