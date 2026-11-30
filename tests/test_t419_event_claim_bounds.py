"""T-419 round 4 — what an event resolver may NAME and how large its numbers may be.

Each rule here refuses a claim that the statement-equals-sentence rule cannot: the sentence
is exactly what the resolver says, and what the resolver says is malformed, certain by
construction, or can never be resolved.

  N-5  a ticker is a ticker — no trailing '.' or '-', one class suffix at most.
  N-3  a relative return is measured against a declared benchmark (which is also what
       refuses two share classes of one issuer); a price level is positive; a drawdown
       threshold is in [1, 100); a margin is at most 10,000 bps, a band at least 1 bp.

  N-4  a claim ends within 365 days of the call.
  N-6  the window of a return or a drawdown opens at the call or after it, never at the
       filing date before it: a move already made when the call is made is not a forecast.

The v2 prompt states each of these; `test_the_prompt_states_every_bound` holds the two
together.
"""
from __future__ import annotations

import re

import pytest

from intelligence.event_call import event_schema as es
from intelligence.event_call.event_schema import canonical_statement, prediction_problem

AS_OF, FILED = "2026-11-24", "2026-11-20"
BODY = "Synthetic paraphrase: the board approved a tender offer at $35.00 per share."


def _rr(op: str = "gt", margin: float = 100, a: str = "ZZZZ", b: str = "SPY",
        start: str = "2026-11-24", end: str = "2026-12-01") -> dict:
    return {"type": "relative_return", "symbol_a": a, "symbol_b": b, "start_date": start,
            "end_date": end, "op": op, "margin_bps": margin}


def _px(level: float = 35, by: str = "2026-12-31", symbol: str = "ZZZZ",
        direction: str = "above", mode: str = "terminal") -> dict:
    return {"type": "price_above", "symbol": symbol, "level": level, "direction": direction,
            "by_date": by, "mode": mode}


def _dd(threshold: float = 5, symbol: str = "ZZZZ", start: str = "2026-11-24",
        end: str = "2026-12-24") -> dict:
    return {"type": "dd_exceeds", "symbol": symbol, "threshold_pct": threshold,
            "start_date": start, "end_date": end}


def _why(resolver: dict, *, symbol: str | None = "ZZZZ", as_of: str | None = AS_OF,
         filed: str | None = FILED) -> str | None:
    """Why the resolver, with its own canonical sentence, is refused — or None."""
    return prediction_problem(canonical_statement(resolver), resolver, as_of=as_of,
                              file_date=filed, document_text=BODY, symbol=symbol)


def _code(why: str | None) -> str | None:
    return why.split(":", 1)[0] if why else None


# ── N-5: a ticker is a ticker ──────────────────────────────────────────────────────────
@pytest.mark.parametrize("symbol", [
    "A", "ZZZZ", "GOOGL", "AAMRQ", "BRK-B", "BF.B", "BRK.A", "RDS-A", "X1", "ABCDEF", "AB.CD",
])
def test_a_ticker_is_accepted(symbol):
    assert re.fullmatch(es._SYM, symbol)
    assert _why(_px(symbol=symbol), symbol=symbol) is None
    assert _why(_dd(symbol=symbol), symbol=symbol) is None
    assert _why(_rr(a=symbol), symbol=symbol) is None


@pytest.mark.parametrize("symbol", [
    "ZZZZ.", "ZZZZ-", "A.", "A-", ".A", "-A", "A..B", "A.-B", "A-B-C", "A.B.C", "BRK.ABC",
    "ABCDEFG", "1ABC", "zzzz", "Zzzz", "ZZ ZZ", "ZZZZ ", " ZZZZ", "ZZ_ZZ", "ZZ/ZZ", "ZZZZ\n",
    "", "DS Smith", "$ZZZZ", "ZZZZ.B.",
])
def test_a_string_that_is_not_a_ticker_is_refused(symbol):
    assert not re.fullmatch(es._SYM, symbol)
    for resolver in (_px(symbol=symbol), _dd(symbol=symbol), _rr(a=symbol)):
        assert _code(_why(resolver, symbol=None)) == "symbol_not_a_ticker", symbol


# ── N-3: the benchmark list ────────────────────────────────────────────────────────────
def test_the_benchmarks_are_the_sp500_and_the_eleven_sector_funds():
    assert es.EVENT_BENCHMARKS == ("SPY", "XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP",
                                   "XLRE", "XLU", "XLV", "XLY")
    assert len(set(es.EVENT_BENCHMARKS)) == 12
    assert all(re.fullmatch(es._SYM, b) for b in es.EVENT_BENCHMARKS)


@pytest.mark.parametrize("benchmark", es.EVENT_BENCHMARKS)
def test_a_declared_benchmark_is_accepted(benchmark):
    assert _why(_rr(b=benchmark)) is None
    assert _why(_rr("within", 200, b=benchmark)) is None


@pytest.mark.parametrize("benchmark", ["QQQQQ", "QQQ", "IWM", "DIA", "VOO", "SPX", "AAPL",
                                       "TSLA", "XLZ", "SPYG", "BRK-B", "AGG", "GLD"])
def test_any_other_symbol_is_not_a_benchmark(benchmark):
    for op, margin in (("gt", 100), ("within", 200), ("lte", -50)):
        why = _why(_rr(op, margin, b=benchmark))
        assert _code(why) == "resolver_benchmark_not_allowed", why
        assert _code(_why(_rr(op, margin, b=benchmark), symbol=None, as_of=None,
                          filed=None)) == "resolver_benchmark_not_allowed"   # needs no call


@pytest.mark.parametrize("issuer,other_class", [("GOOG", "GOOGL"), ("GOOGL", "GOOG"),
                                                ("BRK-A", "BRK-B"), ("BF-A", "BF-B"),
                                                ("FOX", "FOXA"), ("NWS", "NWSA")])
def test_two_share_classes_of_one_issuer_are_not_a_claim(issuer, other_class):
    """`within 200 bps` between two classes of the same shares is as good as certain. In the
    issuer's own filing the pair is refused: the other class is not a benchmark."""
    for op, margin in (("within", 200), ("outside", 200), ("gte", 0)):
        why = _why(_rr(op, margin, a=issuer, b=other_class), symbol=issuer)
        assert _code(why) == "resolver_benchmark_not_allowed", why


# ── N-3: the numbers ───────────────────────────────────────────────────────────────────
def test_the_bounds_are_these():
    assert (es.MAX_MARGIN_BPS, es.MIN_BAND_MARGIN_BPS) == (10_000, 1)
    assert (es.MIN_DD_THRESHOLD_PCT, es.MAX_DD_THRESHOLD_PCT_EXCLUSIVE) == (1, 100)


@pytest.mark.parametrize("level", [0, 0.0, -0.0, -35, -0.01])
@pytest.mark.parametrize("direction,mode", [("above", "terminal"), ("below", "terminal"),
                                            ("above", "touch"), ("below", "touch")])
def test_a_price_level_that_is_not_positive_is_refused(level, direction, mode):
    """Every close is at or above 0, and none is at or below it."""
    body = BODY + " 0, 0.0, -35 and -0.01 are also printed."
    resolver = _px(level=level, direction=direction, mode=mode)
    why = prediction_problem(canonical_statement(resolver), resolver, as_of=AS_OF,
                             file_date=FILED, document_text=body, symbol="ZZZZ")
    assert _code(why) == "resolver_value_out_of_bounds", why


@pytest.mark.parametrize("threshold,ok", [
    (0.0001, False), (0.5, False), (0.99, False), (0.999999, False),
    (1, True), (1.0, True), (5, True), (7.5, True), (50, True), (99, True), (99.99, True),
    (100, False), (100.0, False), (150, False), (1e9, False),
])
def test_a_drawdown_threshold_is_at_least_1_and_under_100(threshold, ok):
    why = _why(_dd(threshold))
    assert (why is None) is ok, why
    if not ok:
        assert _code(why) == "resolver_value_out_of_bounds", why


@pytest.mark.parametrize("op,margin,ok", [
    ("gt", 10_000, True), ("gt", 10_000.01, False), ("gt", 1e9, False), ("gte", 10_001, False),
    ("lt", -10_000, True), ("lt", -10_001, False), ("lte", -1e9, False),
    ("within", 10_000, True), ("within", 10_001, False), ("within", 1e9, False),
    ("outside", 10_000, True), ("outside", 1e9, False),
    ("within", 1, True), ("within", 0.99, False), ("within", 1e-9, False),
    ("outside", 1, True), ("outside", 0.5, False),
    ("gt", 0, True), ("gt", 0.5, True), ("lte", -1e-9, True),       # one-sided: no floor
])
def test_a_margin_is_at_most_10000_bps_and_a_band_at_least_1(op, margin, ok):
    why = _why(_rr(op, margin))
    assert (why is None) is ok, why
    if not ok:
        assert _code(why) == "resolver_value_out_of_bounds", why


# ── N-4: a claim ends within a year of the call ────────────────────────────────────────
def test_the_horizon_cap_is_365_days():
    assert es.MAX_HORIZON_DAYS == 365


@pytest.mark.parametrize("end,ok", [
    ("2026-12-01", True), ("2027-06-30", True),
    ("2027-11-24", True),                    # exactly 365 days after the call (2026-11-24)
    ("2027-11-25", False),                   # 366
    ("2028-01-03", False), ("2099-12-31", False), ("2262-04-11", False), ("2262-04-12", False),
    ("9999-12-31", False),
])
def test_an_end_date_more_than_365_days_after_the_call_is_refused(end, ok):
    for resolver in (_rr(end=end), _rr("within", 200, end=end), _dd(end=end), _px(by=end),
                     _px(by=end, mode="touch")):
        why = _why(resolver)
        assert (why is None) is ok, (end, why)
        if not ok:
            assert _code(why) == "expiry_too_far", why


def test_the_cap_is_counted_from_the_call_and_needs_one():
    """Called 2026-11-24, a claim to 2027-11-25 is 366 days out; called a day later it is
    365. Without a call date there is nothing to count from: the whole call's validation
    (which always has one) is where a far-future date is refused."""
    resolver = _rr(end="2027-11-25")
    assert _code(_why(resolver, as_of="2026-11-24")) == "expiry_too_far"
    assert _why({**resolver, "start_date": "2026-11-25"}, as_of="2026-11-25", filed="2026-11-20") is None
    assert _why(_rr(end="2099-12-31"), as_of=None) is None


# ── N-6: the window opens at the call or after it — never at the filing date before it ──
def test_a_drawdown_that_has_already_happened_is_not_a_forecast():
    """Hand-worked. Filed Friday 2026-11-20, called Tuesday 2026-11-24. The stock closed 100
    on Friday and 88 on Monday: a 12 % fall, before the call. A drawdown window that opens
    on the filing date has ALREADY met "falls 10% or more" when the model is asked — the
    harness can say so from Monday's close alone."""
    import pandas as pd

    from intelligence.analyst import eval_harness as eh
    known_at_the_call = {"ZZZZ": pd.Series([100.0, 88.0],
                                           index=pd.to_datetime(["2026-11-20", "2026-11-23"]))}
    opens_at_filing = _dd(10, start="2026-11-20")
    decided = eh._determined_early(opens_at_filing, "2026-11-20", "2026-11-23",
                                   known_at_the_call.get)
    assert decided is not None and decided.outcome == 1            # true before it is made
    assert _code(_why(opens_at_filing)) == "window_starts_before_as_of"
    opens_at_call = _dd(10, start=AS_OF)
    assert _why(opens_at_call) is None
    assert eh._determined_early(opens_at_call, AS_OF, "2026-11-23",
                                known_at_the_call.get) is None      # nothing known yet


@pytest.mark.parametrize("start,ok", [
    ("2026-11-20", False),       # the filing date
    ("2026-11-21", False), ("2026-11-23", False),      # between filing and call
    ("2026-11-24", True),        # the call date
    ("2026-11-25", True), ("2026-11-30", True),        # after it
])
def test_a_return_or_drawdown_window_opens_at_the_call_or_later(start, ok):
    for resolver in (_rr(start=start), _rr("within", 200, start=start), _dd(start=start)):
        why = _why(resolver)
        assert (why is None) is ok, (start, why)
        if not ok:
            assert _code(why) == "window_starts_before_as_of", why


def test_the_rule_needs_the_call_date_and_is_not_the_file_date_rule():
    """Opening on the filing date satisfies the file-date rule and breaks this one."""
    resolver = _rr(start=FILED)
    assert _why(resolver, as_of=None) is None                      # no call date: not judged
    assert _code(_why(resolver)) == "window_starts_before_as_of"
    assert _code(_why(_rr(start="2026-11-19"))) == "window_starts_before_file_date"


def test_a_price_level_has_no_window_to_open():
    """`price_above` is judged on closes after the call by its own definition."""
    assert _why(_px()) is None and _why(_px(mode="touch")) is None


# ── the prompt and the constants say the same thing ────────────────────────────────────
def test_the_prompt_states_every_bound():
    """The model can only meet a rule it is told. Each bound enforced above is in the v2
    prompt, with the number the schema holds."""
    import pathlib
    prompt = (pathlib.Path(__file__).resolve().parents[1] / "config" / "prompts"
              / "event_interpreter" / "v2.txt").read_text()
    flat = " ".join(prompt.split())
    assert f"symbol_b is EXACTLY ONE OF: {', '.join(es.EVENT_BENCHMARKS)} " in flat
    listed = re.search(r"EXACTLY ONE OF: ([A-Z, ]+?) —", flat).group(1).split(", ")
    assert tuple(listed) == es.EVENT_BENCHMARKS                 # no more, no fewer
    assert f"margin_bps is at most {es.MAX_MARGIN_BPS} in size" in flat
    assert f'for "within" and "outside" it is at least {es.MIN_BAND_MARGIN_BPS}.' in flat
    assert (f"threshold_pct is at least {es.MIN_DD_THRESHOLD_PCT} and under "
            f"{es.MAX_DD_THRESHOLD_PCT_EXCLUSIVE}") in flat
    assert "level is greater than 0." in flat
    assert f"no more than {es.MAX_HORIZON_DAYS} days after it" in flat
    assert "start_date is as_of (the bundle's date) or later — NEVER earlier" in flat
    assert "start_date is as_of or later (never earlier)" in flat          # the drawdown too
    assert "every start_date must be as_of or later" in flat
    assert "at least one trading day must fall after start_date" in flat
    assert "symbol / symbol_a is the bundle's own symbol" in flat
    assert "file_date or later" not in flat                     # the first text's rule is gone
    assert "each must be exactly the bundle's value" in flat    # the service's five fields


def test_the_prompts_own_example_meets_every_rule():
    """The example is "for a bundle whose symbol is ADI and whose as_of is 2026-11-24"."""
    example = {"type": "relative_return", "symbol_a": "ADI", "symbol_b": "SPY",
               "start_date": "2026-11-24", "end_date": "2026-12-01", "op": "lt",
               "margin_bps": -100}
    statement = "ADI underperforms SPY by more than 100 bps from 2026-11-24 to 2026-12-01."
    assert prediction_problem(statement, example, as_of="2026-11-24", file_date="2026-11-20",
                              symbol="ADI") is None
    assert _code(prediction_problem(statement, example, as_of="2026-11-25",
                                    file_date="2026-11-20", symbol="ADI")
                 ) == "window_starts_before_as_of"


def test_the_calls_own_symbol_is_held_to_the_same_rule():
    """`EventCall.symbol` (the document's issuer, from the feed) uses the same pattern."""
    payload = {"event_type": "earnings_result", "materiality": 0.6, "direction": "bearish",
               "rationale": "Synthetic.",
               "predictions": [{"statement": canonical_statement(_dd()), "probability": 0.4,
                                "horizon": "1 month", "resolver": _dd()}],
               "as_of": AS_OF, "source": "8k", "document_ref": "x#2.02", "file_date": FILED,
               "input_document_sha256": "a" * 64,
               "provenance": {"model_id_requested": "m", "model_id_served": "m",
                              "prompt_version": "event_interpreter/v2",
                              "prompt_sha256": "b" * 64, "input_bundle_sha256": "c" * 64},
               "usage": {"input_tokens": 1, "output_tokens": 1, "cost_usd": 0.0}}
    call, why = es.validate_event_call({**payload, "symbol": "ZZZZ"}, document_text=BODY)
    assert call is not None, why
    for bad in ("ZZZZ.", "ZZZZ-", "A..B"):
        resolver = _dd(symbol=bad)
        bad_payload = {**payload, "symbol": bad, "predictions": [
            {**payload["predictions"][0], "resolver": resolver,
             "statement": canonical_statement(resolver)}]}
        call, why = es.validate_event_call(bad_payload, document_text=BODY)
        assert call is None and "symbol" in why, (bad, why)
