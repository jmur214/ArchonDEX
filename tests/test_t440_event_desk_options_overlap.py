"""T-440: the count uses only what the options market knew BEFORE the filing, and its power
arithmetic agrees with a simulation."""
from __future__ import annotations

import json
import math

import numpy as np
import pandas as pd
import pytest
from scipy.stats import rankdata

from scripts import event_desk_options_overlap_t440 as t440


def ny(text: str) -> pd.Timestamp:
    return pd.Timestamp(text, tz="America/New_York")


SESSIONS = ["2026-12-03", "2026-12-04", "2026-12-07"]


@pytest.mark.parametrize("accepted, capture", [
    (ny("2026-12-04 16:05"), "2026-12-04"),      # after the close: that day's close came first
    (ny("2026-12-04 15:59"), "2026-12-03"),      # before it: that day's close already knows
    (ny("2026-12-07 07:00"), "2026-12-04"),      # Monday before the open: Friday's close
    (ny("2026-12-03 09:00"), None),              # nothing was captured before it
    (ny("2026-12-30 09:00"), None),              # the newest capture is three weeks old
    (pd.NaT, None), (None, None)])
def test_only_a_capture_from_before_the_filing_counts(accepted, capture):
    assert t440.last_session_before(accepted, SESSIONS) == capture


def chain(rows, close=100.0, session="2026-12-04"):
    return pd.DataFrame([{"snap_date": session, "slot": "eod", "underlying": "AAA",
                          "expiry": pd.Timestamp(e).date(), "strike": k, "option_type": o,
                          "real_quote": real, "underlying_day_close": close}
                         for e, k, o, real in rows])


@pytest.mark.parametrize("rows, usable", [
    ([("2026-12-11", 100, "C", True), ("2026-12-11", 100, "P", True)], True),
    ([("2026-12-11", 100, "C", True), ("2026-12-11", 100, "P", False)], False),   # a dead put quote
    ([("2026-12-11", 100, "C", True), ("2026-12-18", 100, "P", True)], False),    # two expiries
    ([("2026-12-11", 100, "C", True), ("2026-12-11", 110, "P", True)], False),    # two strikes
    ([("2026-12-04", 100, "C", True), ("2026-12-04", 100, "P", True)], False)])   # expires that day
def test_a_straddle_is_a_real_call_and_put_at_one_strike_and_expiry(tmp_path, rows, usable):
    chain(rows).to_parquet(tmp_path / "options_snapshot_2026-12-04.parquet")
    got = t440.option_captures(tmp_path, {"AAA"})
    assert got["straddle"].tolist() == [usable]


def call(symbol, accession, item="7.01", day="2026-12-04", kind="earnings_result", materiality=0.5):
    return {"note_date": "2026-12-07", "event_call": {
        "symbol": symbol, "file_date": day, "document_ref": f"{accession}#{item}",
        "event_type": kind, "materiality": materiality}}


def write_calls(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return path


def test_the_overlap_counts_calls_filings_and_moves_apart(tmp_path):
    calls = t440.load_calls(write_calls(tmp_path / "c.jsonl", [
        call("AAA", "1"), call("AAA", "1", item="8.01"),             # one filing, two items
        call("AAA", "2"),                                            # a second filing, the same day
        call("BBB", "3"), call("ZZZ", "4"),                          # no straddle; not archived
        call("AAA", "5", day="2026-11-20")]))                        # before the archive began
    captures = pd.DataFrame({"session": ["2026-12-03", "2026-12-03", "2026-12-04"],
                             "symbol": ["AAA", "BBB", "AAA"], "straddle": [True, False, True]})
    accepted = pd.Series([ny("2026-12-04 08:00"), ny("2026-12-04 17:00"), ny("2026-12-04 08:00")],
                         index=["1", "2", "3"])
    got = t440.overlap(calls, captures, accepted, {"AAA", "BBB"})
    assert (got["calls"], got["calls_on_archived_names"], got["filings_on_archived_names"]) == (5, 4, 3)
    assert (got["calls_with_a_capture_before_the_filing"], got["usable_filings"],
            got["usable_moves"]) == (3, 2, 1)
    assert got["calls_with_a_same_day_capture"] == 3 and got["filings_without_an_acceptance_time"] == 0


def test_the_yearly_rate_counts_the_items_the_desk_reads(tmp_path):
    f = tmp_path / "h.parquet"
    pd.DataFrame({"ticker": ["AAA", "AAA", "AAA", "BBB", "AAA"], "accession": list("12345"),
                  "filing_date": ["2023-05-01", "2024-05-01", "2024-05-01", "2024-06-01", "2019-01-01"],
                  "items": ["2.02,9.01", "8.01,7.01", "5.02", "8.01", "8.01"]}).to_parquet(f)
    got = t440.yearly_rate(f, {"AAA"})
    assert got["calls_a_year"] == round(4 / 3, 1) and got["filings_a_year"] == 1.0
    assert got["moves_a_year"] == round(2 / 3, 1) and got["earnings_moves_a_year"] == round(1 / 3, 1)


def _spearman(a, b):
    a, b = rankdata(a, axis=1), rankdata(b, axis=1)
    a, b = a - a.mean(1, keepdims=True), b - b.mean(1, keepdims=True)
    return (a * b).sum(1) / np.sqrt((a * a).sum(1) * (b * b).sum(1))


def _draw(corr, n, runs, seed):
    return np.random.default_rng(seed).multivariate_normal([0, 0, 0], corr, size=(runs, n))


def test_the_sample_to_add_something_has_the_power_it_claims():
    # a score with partial correlation 0.20 to the move, given the implied move
    partial, implied, between = 0.20, 0.35, 0.30
    r = partial * math.sqrt((1 - implied ** 2) * (1 - between ** 2)) + implied * between
    n = t440.moves_needed_to_add(partial, 2.96, controls=1)
    x = _draw([[1, between, r], [between, 1, implied], [r, implied, 1]], n, 1500, 1)
    ab, ay, by = (_spearman(x[..., i], x[..., j]) for i, j in ((0, 1), (0, 2), (1, 2)))
    got = (ay - by * ab) / np.sqrt((1 - by ** 2) * (1 - ab ** 2))
    z = np.arctanh(got) * np.sqrt((n - 4) / t440.RANK_VARIANCE)
    assert 0.70 < (z > 2.96).mean() < 0.87


def test_the_sample_to_beat_the_market_has_the_power_it_claims():
    desk, implied, between = 0.50, 0.35, 0.30
    n = t440.moves_needed_to_beat(desk, implied, between, 2.96)
    x = _draw([[1, between, desk], [between, 1, implied], [desk, implied, 1]], n, 1500, 2)
    gap = np.arctanh(_spearman(x[..., 0], x[..., 2])) - np.arctanh(_spearman(x[..., 1], x[..., 2]))
    assert 0.70 < (gap / gap.std() > 2.96).mean() < 0.90


def test_the_size_lean_sees_a_planted_lean_and_not_an_absent_one(tmp_path):
    names = [f"N{i}" for i in range(60)]
    caps = tmp_path / "caps.json"
    caps.write_text(json.dumps({n: {"marketCap": 1e9 * (i + 1)} for i, n in enumerate(names)}))
    rng = np.random.default_rng(3)
    base = pd.DataFrame({"symbol": names, "event_type": ["a", "b"] * 30})
    lean = base.assign(materiality=np.linspace(0, 1, 60))
    none = base.assign(materiality=rng.permutation(np.linspace(0, 1, 60)))
    assert t440.size_lean(lean, caps, set(), draws=500)["correlation"] > 0.99
    assert t440.size_lean(lean, caps, set(), draws=500)["p_two_sided"] < 0.01
    assert t440.size_lean(none, caps, set(), draws=500)["p_two_sided"] > 0.05
    # every type scored the same throughout: a constant has no lean, not a division by dust
    flat = base.assign(materiality=0.5)
    assert t440.size_lean(flat, caps, set(), draws=10)["correlation"] is None


def test_it_halts_on_a_missing_or_empty_input(tmp_path, capsys):
    (tmp_path / "config").mkdir()
    (tmp_path / t440.UNIVERSE_REL).write_text(json.dumps({"underlyings": [{"symbol": "AAA", "kind": "stock"}]}))
    empty = tmp_path / "empty.jsonl"
    empty.write_text("")
    twice = write_calls(tmp_path / "twice.jsonl", [call("AAA", "1"), call("AAA", "1")])
    for calls, says in ((tmp_path / "none.jsonl", "missing input"), (empty, "no calls"),
                        (twice, "called twice")):
        assert t440.main(["--calls", str(calls), "--filings", "x", "--root", str(tmp_path)]) == 2
        got = capsys.readouterr()
        assert got.out == "" and says in got.err
