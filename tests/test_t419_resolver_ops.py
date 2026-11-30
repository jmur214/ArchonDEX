"""T-419 round 2 — the eval harness resolves four more relative_return comparisons, and
renders in words what any resolver scores.

With d = return(symbol_a) − return(symbol_b) and m = margin_bps / 10,000:

    gt  d > m      gte  d >= m      lt  d < m      lte  d <= m
    within  |d| <= m      outside  |d| > m

gt and lt are resolver/v1 and must be exactly what they were (the analyst record is scored
with them). The other four are new (resolver/v2): the event interpreter kept asking for
them and, where it could not, wrote a band ("within ±3 %") onto a one-sided resolver, so a
stock that fell 20 % would have scored that claim TRUE. Hand-worked here, that case first.

The analysts' gate does not move: `is_resolvable_spec` without `extended=True` — what
`note_schema` and the thesis desk call — refuses the new ops exactly as before.
"""
from __future__ import annotations

import pandas as pd
import pytest

from intelligence.analyst import eval_harness as eh
from intelligence.analyst.note_schema import validate_note

AS_OF = "2026-11-25"


def _rr(op: str, margin: object, **over) -> dict:
    return {"type": "relative_return", "symbol_a": "ZZZZ", "symbol_b": "SPY",
            "start_date": "2026-11-24", "end_date": "2026-12-01", "op": op,
            "margin_bps": margin, **over}


def _px(direction: str = "above", mode: str = "terminal", level: object = 35) -> dict:
    return {"type": "price_above", "symbol": "ZZZZ", "level": level, "direction": direction,
            "by_date": "2026-12-31", "mode": mode}


DD = {"type": "dd_exceeds", "symbol": "ZZZZ", "threshold_pct": 5, "start_date": "2026-11-24",
      "end_date": "2026-12-24"}


def _prices(a_end: float, b_end: float = 100.0) -> dict:
    """ZZZZ and SPY both close at 100 on the start date; their end closes are given."""
    idx = pd.to_datetime(["2026-11-24", "2026-12-01"])
    return {"ZZZZ": pd.Series([100.0, a_end], index=idx),
            "SPY": pd.Series([100.0, b_end], index=idx)}


def _outcome(resolver: dict, a_end: float, b_end: float = 100.0) -> int:
    """Resolved with the event desk's vocabulary (``extended=True``); the default — the
    analysts' — is locked in test_t419_v2_ops_event_ledger_only.py."""
    res = eh.resolve(resolver, AS_OF, "2026-12-02", _prices(a_end, b_end).get,
                     lambda source, event_id: None, extended=True)
    assert res is not None and res.resolvable, res
    return res.outcome


# ── resolution, hand-worked ────────────────────────────────────────────────────────────
def test_a_stock_that_falls_20_percent_is_not_within_3_percent():
    """THE DEFECT. ZZZZ 100 -> 80 (-20 %), SPY flat: d = -2000 bps.
    v1 took "within ±3 %" as `lt, +300` — d < +300 bps — which this stock satisfies."""
    assert _outcome(_rr("lt", 300), a_end=80.0) == 1            # how v1 would have scored it
    assert _outcome(_rr("within", 300), a_end=80.0) == 0        # what the claim says: FALSE
    assert _outcome(_rr("outside", 300), a_end=80.0) == 1
    assert _outcome(_rr("within", 300), a_end=102.0) == 1       # +200 bps: inside the band
    assert _outcome(_rr("within", 300), a_end=96.0) == 0        # -400 bps: outside, below
    assert _outcome(_rr("within", 300), a_end=104.0) == 0       # +400 bps: outside, above


@pytest.mark.parametrize("op,expected", [
    # d is EXACTLY +2500 bps (125/100 - 100/100; 0.25 is exact in binary), margin 2500
    ("gt", 0), ("gte", 1), ("lt", 0), ("lte", 1), ("within", 1), ("outside", 0),
])
def test_the_six_ops_at_the_boundary(op, expected):
    assert _outcome(_rr(op, 2500), a_end=125.0) == expected


@pytest.mark.parametrize("a_end,b_end,d_bps", [(103.0, 100.0, 300), (100.0, 102.0, -200),
                                               (110.0, 104.0, 600), (95.0, 100.0, -500)])
def test_the_six_ops_away_from_the_boundary(a_end, b_end, d_bps):
    m = 400
    got = {op: _outcome(_rr(op, m if op in ("gt", "gte", "within", "outside") else -m),
                        a_end, b_end)
           for op in eh.RELATIVE_RETURN_OPS}
    assert got == {"gt": int(d_bps > m), "gte": int(d_bps >= m), "lt": int(d_bps < -m),
                   "lte": int(d_bps <= -m), "within": int(abs(d_bps) <= m),
                   "outside": int(abs(d_bps) > m)}
    assert got["within"] + got["outside"] == 1                  # complements, always


def test_gt_and_lt_resolve_exactly_as_before_including_a_signed_margin():
    """resolver/v1, unchanged: gt is d > m and lt is d < m, m signed, 0 when absent."""
    plain = {k: v for k, v in _rr("gt", 0).items() if k != "margin_bps"}
    assert _outcome(plain, a_end=101.0) == 1 and _outcome(plain, a_end=99.0) == 0
    assert _outcome({**plain, "op": "lt"}, a_end=99.0) == 1
    assert _outcome({**plain, "op": "lt"}, a_end=101.0) == 0
    assert _outcome(_rr("lt", 100), a_end=100.5) == 1           # d = +50 < +100
    assert _outcome(_rr("lt", -100), a_end=99.5) == 0           # d = -50, not < -100
    assert _outcome(_rr("gt", -100), a_end=99.5) == 1           # d = -50 > -100
    assert _outcome(_rr("gt", 100), a_end=100.5) == 0           # d = +50, not > +100


@pytest.mark.parametrize("bad", [
    _rr("within", 0), _rr("outside", -200), _rr("within", None), _rr("gte", "100"),
    {k: v for k, v in _rr("within", 300).items() if k != "margin_bps"}, _rr("between", 100),
    _rr("ne", 100), _rr("gte", True), _rr("lte", float("nan")),
])
def test_a_malformed_new_op_is_never_scored(bad):
    """Fail closed: no positive band half-width, a margin that is not a number, an op the
    harness does not have — unresolvable, with no outcome."""
    assert eh.is_resolvable_spec(bad, extended=True)[0] is False
    for extended in (True, False):
        res = eh.resolve(bad, AS_OF, "2026-12-02", _prices(101.0).get, lambda s, e: None,
                         extended=extended)
        assert res is not None and not res.resolvable and res.outcome is None
        assert res.detail.startswith("invalid_resolver:")


# ── the analysts' gate did not move ────────────────────────────────────────────────────
@pytest.mark.parametrize("op", ["gte", "lte", "within", "outside"])
def test_resolver_v1_still_refuses_the_new_ops(op):
    spec = _rr(op, 300 if op in ("gte", "within", "outside") else -300)
    assert eh.is_resolvable_spec(spec) == (False, "relative_return fields")   # the default
    assert eh.is_resolvable_spec(spec, extended=True) == (True, "")
    note = {"schema_version": "analyst_note/v1", "as_of": AS_OF, "market_assessment": "x",
            "predictions": [{"statement": "s", "probability": 0.5, "horizon": "1w",
                             "resolver": spec}],
            "provenance": {"model_id_requested": "m", "model_id_served": "m",
                           "prompt_version": "daily/v4", "prompt_sha256": "a" * 64,
                           "input_bundle_sha256": "b" * 64},
            "usage": {"input_tokens": 1, "output_tokens": 1, "cost_usd": 0.0}}
    assert validate_note(note)[0] is None                      # an analyst note: refused
    note["predictions"][0]["resolver"] = _rr("gt", 0)
    assert validate_note(note)[0] is not None


@pytest.mark.parametrize("spec", [
    _rr("gt", 0), _rr("lt", 150), _px(), DD,
    {"type": "relative_return", "symbol_a": "SPY", "symbol_b": "AGG", "op": "gt",
     "end_date": "2026-12-31"},
    {"type": "relative_return", "symbol_a": "SPY", "symbol_b": "AGG", "op": "lt",
     "end_date": "2026-12-31", "margin_bps": "not a number"},     # v1 never checked this
    {"type": "nonsense"}, {"type": "price_above", "symbol": "SPY"}, {},
])
def test_the_two_vocabularies_agree_on_everything_resolver_v1_can_say(spec):
    assert eh.is_resolvable_spec(spec) == eh.is_resolvable_spec(spec, extended=True)


# ── the claim, in words ────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("resolver,claim", [
    (_rr("gt", 150), "ZZZZ return minus SPY return, from the close on or before 2026-11-24 "
                     "to the close on or before 2026-12-01, is greater than +150 bps"),
    (_rr("gte", 0), "ZZZZ return minus SPY return, from the close on or before 2026-11-24 "
                    "to the close on or before 2026-12-01, is at least 0 bps"),
    (_rr("lt", 300), "ZZZZ return minus SPY return, from the close on or before 2026-11-24 "
                     "to the close on or before 2026-12-01, is less than +300 bps"),
    (_rr("lte", -150), "ZZZZ return minus SPY return, from the close on or before 2026-11-24 "
                       "to the close on or before 2026-12-01, is at most -150 bps"),
    (_rr("within", 300), "ZZZZ return minus SPY return, from the close on or before "
                         "2026-11-24 to the close on or before 2026-12-01, is within "
                         "±300 bps (inclusive)"),
    (_rr("outside", 200), "ZZZZ return minus SPY return, from the close on or before "
                          "2026-11-24 to the close on or before 2026-12-01, is outside ±200 bps"),
    (_px("below", "terminal", 20.5), "ZZZZ closes at or below 20.5 on 2026-12-31 (the last "
                                     "close on or before that date)"),
    (_px("above", "touch"), "ZZZZ closes at or above 35 on at least one session after "
                            "2026-11-25 and on or before 2026-12-31"),
    (DD, "ZZZZ closes 5% or more below its highest close since 2026-11-24, on at least one "
         "session on or before 2026-12-24"),
    ({"type": "event_occurs", "source": "fomc_calendar", "event_id": "2026-12-16",
      "predicate": {"action": "cut"}, "by_date": "2026-12-20"},
     "fomc_calendar event 2026-12-16 settles as 'cut' (judged by 2026-12-20)"),
])
def test_the_claim_is_rendered_from_the_resolver_alone(resolver, claim):
    assert eh.render_claim(resolver, AS_OF) == claim


def test_the_rendered_claim_of_the_v1_encoding_shows_what_was_really_scored():
    """ "within ±3 %" encoded as `lt, +300` renders as a one-sided claim — the mismatch a
    reader could not see while only the model's sentence was stored."""
    assert eh.render_claim(_rr("lt", 300), AS_OF).endswith("is less than +300 bps")


def test_a_relative_return_with_no_start_date_names_the_call_date_it_falls_back_to():
    spec = {"type": "relative_return", "symbol_a": "SPY", "symbol_b": "AGG", "op": "gt",
            "end_date": "2026-12-31"}                           # an analyst's shape
    assert "from the close on or before 2026-11-25 to" in eh.render_claim(spec, AS_OF)
    assert eh.render_claim(spec, AS_OF).endswith("is greater than 0 bps")
    assert "the call date" in eh.render_claim(spec)


@pytest.mark.parametrize("bad", [{"type": "price_range"}, {}, _px(level=None),
                                 _rr("between", 1), _rr("within", 0)])
def test_there_is_no_claim_to_render_for_a_resolver_that_cannot_be_scored(bad):
    with pytest.raises(ValueError):
        eh.render_claim(bad, AS_OF)
