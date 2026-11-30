"""T-419 round 4 — what an event resolver may NAME and how large its numbers may be.

Each rule here refuses a claim that the statement-equals-sentence rule cannot: the sentence
is exactly what the resolver says, and what the resolver says is malformed, certain by
construction, or can never be resolved.

  N-5  a ticker is a ticker — no trailing '.' or '-', one class suffix at most.

(The benchmark list, the number bounds, the horizon cap and the window's opening date are
added to this file by the commits that introduce them.)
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
