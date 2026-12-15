"""T-419 round 4 (N-1) — a move that lands exactly on its threshold scores as the sentence
says, on the event desk's record.

In floats, 102.0 / 100.0 - 1 is 0.020000000000000018. A stock that went 100.00 -> 102.00
against a flat benchmark moved exactly 200 bps, and "within 200 bps" is TRUE; the float
comparison scored it FALSE (and `gt 200` TRUE). A fall from 100 to 90 read
9.999999999999998 % and missed "falls 10% or more".

`resolve(..., extended=True)` — the path of a record read from the event ledger — now does
this arithmetic exactly: each close and each threshold is the decimal it is quoted as
(`Fraction(str(x))`). The analysts' path (`extended=False`) is the float expression it
always was; changing it would re-score a record that already exists, and
`test_the_analysts_path_is_the_float_expression_it_always_was` holds it there.

Every expected outcome below is worked by hand from the closes.
"""
from __future__ import annotations

import json
from fractions import Fraction

import pandas as pd
import pytest

from intelligence.analyst import eval_harness as eh

START, END = "2026-11-24", "2026-12-01"


def _rr(op: str, margin: float) -> dict:
    return {"type": "relative_return", "symbol_a": "ZZZZ", "symbol_b": "SPY",
            "start_date": START, "end_date": END, "op": op, "margin_bps": margin}


def _prices(a0: float, a1: float, b0: float = 100.0, b1: float = 100.0) -> dict:
    idx = pd.to_datetime([START, END])
    return {"ZZZZ": pd.Series([a0, a1], index=idx), "SPY": pd.Series([b0, b1], index=idx)}


def _outcome(resolver: dict, prices: dict, *, extended: bool = True) -> int:
    res = eh.resolve(resolver, START, "2026-12-02", prices.get, lambda s, e: None,
                     extended=extended)
    assert res is not None and res.resolvable, res
    return res.outcome


# d = return(ZZZZ) - return(SPY), EXACTLY +200 bps on each of these paths:
UP_200 = {
    "100 -> 102, benchmark flat": (100.0, 102.0, 100.0, 100.0),            # 2 % - 0
    "50 -> 51.5, benchmark +1 %": (50.0, 51.5, 400.0, 404.0),              # 3 % - 1 %
    "187.23 -> 190.9746, flat": (187.23, 190.9746, 100.0, 100.0),          # x 1.02 exactly
    "3 -> 3.07, benchmark 3 -> 3.01": (3.0, 3.07, 3.0, 3.01),              # 7/300 - 1/300
    "0.5 -> 0.51, flat": (0.5, 0.51, 250.0, 250.0),                        # a penny stock
}
# ... and EXACTLY -200 bps on these:
DOWN_200 = {
    "100 -> 98, benchmark flat": (100.0, 98.0, 100.0, 100.0),
    "50 -> 49.5, benchmark +1 %": (50.0, 49.5, 400.0, 404.0),              # -1 % - 1 %
    "flat, benchmark 100 -> 102": (71.3, 71.3, 100.0, 102.0),              # 0 - 2 %
}
# What each op's sentence says when d is exactly +200 bps / exactly -200 bps:
AT_PLUS = {("gt", 200): 0, ("gte", 200): 1, ("within", 200): 1, ("outside", 200): 0,
           ("lt", -200): 0, ("lte", -200): 0}
AT_MINUS = {("lt", -200): 0, ("lte", -200): 1, ("within", 200): 1, ("outside", 200): 0,
            ("gt", 200): 0, ("gte", 200): 0}


def test_the_reviewers_case_within_200_on_a_move_of_exactly_200():
    """100.00 -> 102.00 against a flat benchmark: TRUE. The float expression disagrees, and
    this is why: the quotient is not 0.02."""
    assert 102.0 / 100.0 - 1 > 200 / 1e4                       # the float fact
    assert Fraction("102.0") / Fraction("100.0") - 1 == Fraction(200, 10000)
    assert _outcome(_rr("within", 200), _prices(100.0, 102.0)) == 1
    assert _outcome(_rr("outside", 200), _prices(100.0, 102.0)) == 0
    assert _outcome(_rr("gt", 200), _prices(100.0, 102.0)) == 0   # "by MORE than 200": no
    assert _outcome(_rr("gte", 200), _prices(100.0, 102.0)) == 1  # "by at least 200": yes


@pytest.mark.parametrize("path", list(UP_200))
@pytest.mark.parametrize("op,margin", list(AT_PLUS))
def test_every_op_when_the_move_is_exactly_plus_200_bps(path, op, margin):
    a0, a1, b0, b1 = UP_200[path]
    exact = (Fraction(str(a1)) / Fraction(str(a0)) - 1) - (Fraction(str(b1)) / Fraction(str(b0)) - 1)
    assert exact == Fraction(200, 10000)                      # the path is what it claims
    assert _outcome(_rr(op, margin), _prices(a0, a1, b0, b1)) == AT_PLUS[(op, margin)]


@pytest.mark.parametrize("path", list(DOWN_200))
@pytest.mark.parametrize("op,margin", list(AT_MINUS))
def test_every_op_when_the_move_is_exactly_minus_200_bps(path, op, margin):
    a0, a1, b0, b1 = DOWN_200[path]
    exact = (Fraction(str(a1)) / Fraction(str(a0)) - 1) - (Fraction(str(b1)) / Fraction(str(b0)) - 1)
    assert exact == Fraction(-200, 10000)
    assert _outcome(_rr(op, margin), _prices(a0, a1, b0, b1)) == AT_MINUS[(op, margin)]


@pytest.mark.parametrize("a1,expected", [
    # one cent either side of the threshold (100 -> 102.01 is +201 bps; 101.99 is +199)
    (102.01, {"gt": 1, "gte": 1, "within": 0, "outside": 1}),
    (101.99, {"gt": 0, "gte": 0, "within": 1, "outside": 0}),
])
def test_one_cent_either_side_of_the_threshold(a1, expected):
    for op, want in expected.items():
        assert _outcome(_rr(op, 200), _prices(100.0, a1)) == want, (op, a1)


def test_a_margin_of_zero_and_a_fractional_margin_are_exact_too():
    flat = _prices(100.0, 100.0)                               # d = 0 exactly
    assert [_outcome(_rr(op, 0), flat) for op in ("gt", "gte", "lt", "lte")] == [0, 1, 0, 1]
    half = _prices(100.0, 100.125)                             # d = +12.5 bps exactly
    assert _outcome(_rr("gte", 12.5), half) == 1 and _outcome(_rr("gt", 12.5), half) == 0
    assert _outcome(_rr("within", 12.5), half) == 1


# ── drawdowns ──────────────────────────────────────────────────────────────────────────
def _dd(threshold: float) -> dict:
    return {"type": "dd_exceeds", "symbol": "ZZZZ", "threshold_pct": threshold,
            "start_date": START, "end_date": END}


def _path(*closes: float) -> dict:
    """Closes from START on consecutive weekdays, the last of them on END."""
    idx = list(pd.bdate_range(START, periods=len(closes) - 1)) + [pd.Timestamp(END)]
    return {"ZZZZ": pd.Series(list(closes), index=pd.DatetimeIndex(idx))}


@pytest.mark.parametrize("closes,threshold,expected,why", [
    ((100.0, 90.0), 10, 1, "100 -> 90 is a fall of exactly 10 %"),
    ((100.0, 90.01), 10, 0, "one cent short of it"),
    ((100.0, 89.99), 10, 1, "one cent past it"),
    ((80.0, 100.0, 93.0, 97.0), 7, 1, "from the highest close 100, not from the first"),
    ((80.0, 100.0, 93.01, 97.0), 7, 0, "one cent short, from the highest close"),
    ((3.0, 2.7), 10, 1, "3 -> 2.7 is exactly 10 %"),
    ((187.23, 177.8685), 5, 1, "x 0.95 exactly"),
    ((100.0, 101.0, 102.0), 1, 0, "it never falls"),
    ((100.0, 97.5), 2.5, 1, "a fractional threshold, met exactly"),
])
def test_a_drawdown_that_lands_exactly_on_its_threshold(closes, threshold, expected, why):
    assert _outcome(_dd(threshold), _path(*closes)) == expected, why


def test_the_float_expression_missed_a_ten_percent_fall():
    """What the float path still computes for the same closes (and what the event desk's
    path no longer does)."""
    win = pd.Series([100.0, 90.0])
    assert float((win / win.cummax() - 1).min()) * -100.0 < 10        # 9.999999999999998
    assert _outcome(_dd(10), _path(100.0, 90.0), extended=False) == 0  # the analysts' path
    assert _outcome(_dd(10), _path(100.0, 90.0), extended=True) == 1   # the event desk's


# ── a price level: one close against one number, exact on either path ──────────────────
@pytest.mark.parametrize("direction,mode,close,expected", [
    ("above", "terminal", 35.0, 1), ("below", "terminal", 35.0, 1),
    ("above", "terminal", 34.99, 0), ("below", "terminal", 35.01, 0),
    ("above", "touch", 35.0, 1), ("below", "touch", 35.0, 1),
    ("above", "touch", 34.99, 0), ("below", "touch", 35.01, 0),
])
@pytest.mark.parametrize("extended", [True, False])
def test_a_close_exactly_at_the_level(direction, mode, close, expected, extended):
    resolver = {"type": "price_above", "symbol": "ZZZZ", "level": 35, "direction": direction,
                "by_date": END, "mode": mode}
    idx = pd.to_datetime([START, END])
    prices = {"ZZZZ": pd.Series([close, close], index=idx)}
    res = eh.resolve(resolver, "2026-11-23", "2026-12-02", prices.get, lambda s, e: None,
                     extended=extended)
    assert res.resolvable and res.outcome == expected


# ── bad closes do not become an outcome ────────────────────────────────────────────────
@pytest.mark.parametrize("bad", [float("nan"), float("inf"), 0.0, -5.0])
def test_a_close_that_is_not_a_positive_number_is_unresolvable(bad):
    rr = eh.resolve(_rr("within", 200), START, "2026-12-02", _prices(100.0, bad).get,
                    lambda s, e: None, extended=True)
    assert not rr.resolvable and rr.outcome is None and rr.detail == "insufficient_window_data"
    dd = eh.resolve(_dd(10), START, "2026-12-02", _path(100.0, bad, 95.0).get,
                    lambda s, e: None, extended=True)
    assert not dd.resolvable and dd.outcome is None and dd.detail == "insufficient_window_data"


# ── the analysts' path does not move ───────────────────────────────────────────────────
def test_the_analysts_path_is_the_float_expression_it_always_was():
    """resolver/v1, `extended=False`: `gt` is `(ra - rb) > m` in floats and `lt` its mirror,
    with the detail string unchanged — including on the exact-threshold path, where the
    float answer differs from the exact one. Re-scoring the analysts' existing record is
    not this change's to make."""
    up, down = _prices(100.0, 102.0), _prices(100.0, 98.0)
    for prices, op, margin in ((up, "gt", 200), (down, "lt", -200), (up, "gt", 0),
                               (down, "lt", 0), (up, "lt", 300), (down, "gt", -300)):
        res = eh.resolve(_rr(op, margin), START, "2026-12-02", prices.get, lambda s, e: None)
        sa, sb = prices["ZZZZ"], prices["SPY"]
        ra, rb = sa.iloc[-1] / sa.iloc[0] - 1, sb.iloc[-1] / sb.iloc[0] - 1
        want = int((ra - rb) > margin / 1e4) if op == "gt" else int((ra - rb) < margin / 1e4)
        assert (res.resolvable, res.outcome, res.source, res.detail) == (
            True, want, "price", f"ra-rb={ra - rb:.4f}")
    # the float answers at the exact threshold, as they have always been
    assert _outcome(_rr("gt", 200), up, extended=False) == 1
    assert _outcome(_rr("lt", -200), down, extended=False) == 1


# ── end to end: the event ledger's record is the one scored exactly ────────────────────
def test_the_eval_run_scores_the_event_ledgers_exact_threshold_claims(tmp_path):
    preds = [{"statement": f"s{i}", "probability": 0.5, "horizon": "1w", "resolver": r}
             for i, r in enumerate((_rr("within", 200), _rr("gt", 200), _rr("gte", 200),
                                    _rr("outside", 200)))]
    ledger = tmp_path / eh.EVENT_LEDGER_REL
    ledger.parent.mkdir(parents=True)
    ledger.write_text(json.dumps({
        "note_id": "eventcall:0000000000-26-000001#2.02", "note_date": START, "model_id": "m",
        "prompt_version": "event_interpreter/v2", "predictions": preds,
        "event_call": {"schema_version": "event_call/v2", "event_type": "earnings_result",
                       "document_ref": "0000000000-26-000001#2.02", "symbol": "ZZZZ"}}) + "\n")
    eh.run("2026-12-02", price_fn=_prices(100.0, 102.0).get, event_fn=lambda s, e: None,
           root=tmp_path)
    got = {r["resolver"]["op"]: r["outcome"] for r in eh._load_log(tmp_path / eh.PRED_LOG_REL)}
    assert got == {"within": 1, "gt": 0, "gte": 1, "outside": 0}
