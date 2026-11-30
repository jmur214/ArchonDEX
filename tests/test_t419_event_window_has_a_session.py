"""T-419 round 3 (N-1) — an event prediction's window must hold a trading session.

A window with no session in it is decided by closes that already exist when the call is
made. The reviewer's case: a relative return from Friday to Saturday with `gte 0` — both
"closes" are Friday's, the difference is 0 for certain, and the harness scores TRUE.

The rule: at least one NYSE session strictly inside (start, end] for a relative return or a
drawdown, and inside (as_of, by_date] for a price level. Sessions come from
`core.nyse_calendar` — weekdays less the scheduled holidays, computed from the date, so the
rule works in the lean image (no PyYAML) and past 2026. An unscheduled closure is the one
thing it cannot know.
"""
from __future__ import annotations

import json
import pathlib

import pandas as pd
import pytest

from intelligence.analyst import eval_harness as eh
from intelligence.analyst.cost_governor import CostGovernor, GovernorConfig
from intelligence.event_call.eightk_feed import EventDocument
from intelligence.event_call.event_schema import (canonical_statement, prediction_problem,
                                                  rejection_code)
from intelligence.event_call.event_service import run_event_call

CHECKOUT = pathlib.Path(__file__).resolve().parents[1]
PROMPT_V2 = CHECKOUT / "config" / "prompts" / "event_interpreter" / "v2.txt"
BODY = "Synthetic paraphrase: the board approved a tender offer at $35.00 per share."


def _rr(op: str, margin: float, start: str, end: str) -> dict:
    return {"type": "relative_return", "symbol_a": "ZZZZ", "symbol_b": "SPY",
            "start_date": start, "end_date": end, "op": op, "margin_bps": margin}


def _dd(start: str, end: str) -> dict:
    return {"type": "dd_exceeds", "symbol": "ZZZZ", "threshold_pct": 5, "start_date": start,
            "end_date": end}


def _px(by: str, mode: str = "terminal") -> dict:
    return {"type": "price_above", "symbol": "ZZZZ", "level": 35, "direction": "above",
            "by_date": by, "mode": mode}


def _why(resolver: dict, as_of: str, filed: str) -> str | None:
    return prediction_problem(canonical_statement(resolver), resolver, as_of=as_of,
                              file_date=filed, document_text=BODY, symbol="ZZZZ")


# ── why: the outcome of such a window is known before the call ─────────────────────────
def test_a_friday_to_saturday_return_is_zero_for_certain():
    """Hand-worked. Friday 2026-12-04 closes: ZZZZ 100, SPY 400. There is no Saturday bar,
    so "the close on or before 2026-12-05" is Friday's again: both returns are 0, d = 0.
    `gte 0` is TRUE and `gt 0` is FALSE whatever happens next — the Monday closes below
    (ZZZZ -30 %) change nothing."""
    idx = pd.to_datetime(["2026-12-04", "2026-12-07"])
    prices = {"ZZZZ": pd.Series([100.0, 70.0], index=idx),
              "SPY": pd.Series([400.0, 404.0], index=idx)}
    for op, outcome in (("gte", 1), ("gt", 0), ("lte", 1), ("lt", 0), ("within", 1), ("outside", 0)):
        r = _rr(op, 1 if op in ("within", "outside") else 0, "2026-12-04", "2026-12-05")
        res = eh.resolve(r, "2026-12-04", "2026-12-08", prices.get, lambda s, e: None,
                         extended=True)
        assert res.resolvable and res.outcome == outcome, op
        assert (_why(r, "2026-12-04", "2026-12-03") or "").startswith("window_has_no_session")


# ── refused ────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("resolver,as_of,filed,what", [
    (_rr("gte", 0, "2026-11-27", "2026-11-28"), "2026-11-27", "2026-11-27", "Friday -> Saturday"),
    (_rr("within", 1, "2026-11-28", "2026-11-29"), "2026-11-27", "2026-11-27", "Saturday -> Sunday"),
    (_rr("lte", 0, "2026-11-27", "2026-11-29"), "2026-11-27", "2026-11-27", "Friday -> Sunday"),
    (_rr("lte", 0, "2026-11-25", "2026-11-26"), "2026-11-25", "2026-11-24", "Wednesday -> Thanksgiving"),
    (_rr("gt", 0, "2026-12-31", "2027-01-03"), "2026-12-31", "2026-12-30", "into New Year's Day 2027"),
    (_rr("gt", 0, "2027-03-25", "2027-03-28"), "2027-03-25", "2027-03-25", "into Good Friday 2027"),
    (_dd("2026-11-27", "2026-11-29"), "2026-11-27", "2026-11-27", "a drawdown over a weekend"),
    (_dd("2026-11-25", "2026-11-26"), "2026-11-25", "2026-11-24", "a drawdown into a holiday"),
    # the window is (start, end], not (call, end]: called Wednesday, the window itself
    # runs Friday -> Saturday. Friday is after the call and is NOT inside the window.
    (_dd("2026-11-27", "2026-11-28"), "2026-11-25", "2026-11-24", "a drawdown opening after the call"),
    (_rr("gte", 0, "2026-11-27", "2026-11-28"), "2026-11-25", "2026-11-24", "a return opening after the call"),
    (_px("2026-11-26"), "2026-11-25", "2026-11-24", "a level by Thanksgiving, called Wednesday"),
    (_px("2026-11-26", "touch"), "2026-11-25", "2026-11-24", "a touch by Thanksgiving"),
    (_px("2026-11-29"), "2026-11-27", "2026-11-27", "a level by Sunday, called Friday"),
    (_px("2026-11-28", "touch"), "2026-11-27", "2026-11-25", "a touch by Saturday, called Friday"),
])
def test_a_window_with_no_session_is_refused(resolver, as_of, filed, what):
    why = _why(resolver, as_of, filed)
    assert why and why.startswith("window_has_no_session"), (what, why)


# ── accepted: one session is enough ────────────────────────────────────────────────────
@pytest.mark.parametrize("resolver,as_of,filed,what", [
    (_rr("gte", 0, "2026-11-27", "2026-11-30"), "2026-11-27", "2026-11-27", "Friday -> Monday"),
    (_rr("gte", 0, "2026-11-24", "2026-11-26"), "2026-11-24", "2026-11-24", "holds the Wednesday"),
    (_rr("gte", 0, "2026-11-25", "2026-11-27"), "2026-11-25", "2026-11-25", "holds the Friday after"),
    (_rr("gt", 0, "2026-12-31", "2027-01-04"), "2026-12-31", "2026-12-30", "to the first session of 2027"),
    (_dd("2026-11-27", "2026-11-30"), "2026-11-27", "2026-11-27", "a drawdown to Monday"),
    (_px("2026-11-27"), "2026-11-25", "2026-11-24", "a level by the Friday after"),
    (_px("2026-11-30", "touch"), "2026-11-27", "2026-11-27", "a touch by Monday"),
])
def test_a_window_with_a_session_is_accepted(resolver, as_of, filed, what):
    assert _why(resolver, as_of, filed) is None, what


def test_a_price_window_opens_at_the_call_not_at_the_filing():
    """Filed Tuesday, called Wednesday before Thanksgiving, level "by" Thursday: there IS a
    session after the filing (Wednesday) but none after the call. Refused — and without a
    call date the rule cannot be applied to a price level at all."""
    resolver = _px("2026-11-26")
    assert (_why(resolver, "2026-11-25", "2026-11-24") or "").startswith("window_has_no_session")
    assert _why(resolver, "2026-11-24", "2026-11-24") is None        # called Tuesday: fine
    assert prediction_problem(canonical_statement(resolver), resolver) is None


@pytest.mark.parametrize("resolver", [
    _rr("gte", 0, "1997-01-17", "1997-01-20"),      # into the third Monday of January 1997
    _dd("1990-06-01", "1990-06-15"),
])
def test_a_window_in_a_year_the_calendar_has_no_rules_for_is_refused(resolver):
    """The calendar holds from 1998. A resolver dated before that is not judged on a list
    that was never that year's — it is refused under its own code, call date or none."""
    why = prediction_problem(canonical_statement(resolver), resolver)
    assert why and why.startswith("window_outside_calendar"), why


def test_the_rule_through_the_real_service(tmp_path):
    """The reviewer's case end to end: called Friday, Friday -> Saturday, `gte 0`."""
    resolver = _rr("gte", 0, "2026-12-04", "2026-12-05")
    payload = {"event_type": "earnings_result", "materiality": 0.6, "direction": "bullish",
               "rationale": "Synthetic.",
               "predictions": [{"statement": canonical_statement(resolver), "probability": 0.9,
                                "horizon": "1 day", "resolver": resolver}]}
    doc = EventDocument(document_ref="0000000000-26-000001#2.02", source="8k", symbol="ZZZZ",
                        file_date="2026-12-03", item_code="2.02", text=BODY)
    res = run_event_call(
        doc, as_of="2026-12-04", prompt_path=str(PROMPT_V2),
        model_call=lambda p, b, m: {"text": json.dumps(payload), "model_id_served": "m",
                                    "usage": {}},
        governor=CostGovernor(GovernorConfig(), str(tmp_path / "spend.jsonl")),
        model_id_requested="m", prompt_version="event_interpreter/v2",
        projected_cost_usd=0.01, raw_dir=str(tmp_path / "raw"),
        ledger_path=tmp_path / "event_calls.jsonl", now_iso="2026-12-04T21:00:00")
    assert res.call is None and res.status.startswith("invalid:")
    assert rejection_code(res.status.split("invalid:", 1)[1]) == "window_has_no_session"
    assert not (tmp_path / "event_calls.jsonl").exists()
