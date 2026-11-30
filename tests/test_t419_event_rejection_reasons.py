"""T-419 round 2, item D — the daily line and the register say WHY replies were refused.

For a week the run recorded "invalid 55 of 55" and nothing else; the cause (every reply was
fenced) was only found by fetching the raw archive and replaying it. The cause of each
refusal was computed per document all along and dropped before the daily line.

`run_forward` now counts invalid and refused calls by cause (the top five, the rest under
"(other)"); `pulse_step` returns the counts; the run log's EVENT-FEED line prints them and
the source register's outcome carries them — in its detail and in the problem text.

Driven through `run_forward` / `pulse_step` with a stubbed model, and through the daily
driver (`run_paper_cloud_day.main`, the T-412 review harness).
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys

import pandas as pd
import pytest

from intelligence.analyst.cost_governor import CostGovernor, GovernorConfig
from intelligence.event_call.run_forward import (REASONS_SHOWN, pulse_step, reason_counts,
                                                 run_forward)
from paper_trader.source_register import (EVENT_OUTCOME_KEYS, event_feed_line,
                                          event_interpreter_problems)

CHECKOUT = pathlib.Path(__file__).resolve().parents[1]
PROMPT = str(CHECKOUT / "config" / "prompts" / "event_interpreter" / "v2.txt")
AS_OF = "2026-11-25"
BODY = "Synthetic paraphrase: the company furnished a press release with quarterly results."


def _reply(statement: str, resolver: dict) -> str:
    return json.dumps({"event_type": "earnings_result", "materiality": 0.6,
                       "direction": "bearish", "rationale": "Synthetic.",
                       "predictions": [{"statement": statement, "probability": 0.4,
                                        "horizon": "5 trading days", "resolver": resolver}]})


def _rr(sym: str, op: str, margin: float, end: str = "2026-12-01",
        start: str = AS_OF) -> dict:
    """A window that opens on the call date (the filing is the day before)."""
    return {"type": "relative_return", "symbol_a": sym, "symbol_b": "SPY",
            "start_date": start, "end_date": end, "op": op, "margin_bps": margin}


def _good(sym: str) -> str:
    return _reply(f"{sym} underperforms SPY by more than 100 bps from 2026-11-25 to "
                  f"2026-12-01.", _rr(sym, "lt", -100))


# What each ticker's document gets back from the "model".
REPLIES = {
    "AAA": lambda s: _good(s),
    "BBB": lambda s: _reply(f"{s} stock will close within ±3% of its November 24 close.",
                            _rr(s, "lt", 300)),                       # the band defect
    "CCC": lambda s: _reply(f"{s} stock will close within ±2% of SPY by 2026-12-01.",
                            _rr(s, "gt", -200)),                      # the band defect, again
    "DDD": lambda s: _reply(f"{s} will not outperform SPY by more than 100 bps from "
                            f"2026-11-25 to 2026-12-01.", _rr(s, "gt", 100)),   # a negation
    "EEE": lambda s: "Here is my analysis of the filing, in prose.",  # not JSON at all
    "FFF": lambda s: _reply("The merger closes by year end.",
                            {"type": "event_occurrence", "event": "deal closes"}),
    "GGG": lambda s: _reply(f"{s} underperforms SPY by more than 100 bps from 2026-11-24 "
                            f"to 2026-11-25.", _rr(s, "lt", -100, end=AS_OF,
                                                   start="2026-11-24")),         # expired
}


def _panel(tmp_path: pathlib.Path, tickers: list[str]) -> pathlib.Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    p = tmp_path / "panel.parquet"
    pd.DataFrame({"ticker": tickers, "cik": list(range(1, len(tickers) + 1)),
                  "accession": [f"0000000000-26-{i:06d}" for i in range(len(tickers))],
                  "filing_date": ["2026-11-24"] * len(tickers),
                  "acceptance_dt": [""] * len(tickers), "items": ["2.02"] * len(tickers),
                  "primary_document": ["d.htm"] * len(tickers)}).to_parquet(p, index=False)
    return p


def _model(prompt_text: str, bundle_json: str, max_out: int) -> dict:
    sym = json.loads(bundle_json)["symbol"]
    return {"text": REPLIES[sym](sym), "model_id_served": "claude-haiku-4-5-20251001",
            "usage": {"input_tokens": 10, "output_tokens": 10, "cost_usd": 0.001}}


def _kw(tmp_path: pathlib.Path, tickers: list[str], **over) -> dict:
    return {"model_call": _model,
            "governor": CostGovernor(GovernorConfig(), str(tmp_path / "spend.jsonl")),
            "prompt_path": PROMPT, "model_id_requested": "claude-haiku-4-5-20251001",
            "prompt_version": "event_interpreter/v2", "projected_cost_usd": 0.01,
            "raw_dir": str(tmp_path / "raw"), "ledger_path": tmp_path / "event_calls.jsonl",
            "today": dt.date.fromisoformat(AS_OF), "panel_path": _panel(tmp_path, tickers),
            "body_fetch": lambda *a, **k: BODY, **over}


ALL = sorted(REPLIES)
WANT = {"band_statement_one_sided_resolver": 2, "expiry_not_after_as_of": 1,
        "negated_statement": 1, "not_json": 1, "resolver_type_not_allowed": 1}


# ── the counts ─────────────────────────────────────────────────────────────────────────
def test_the_forward_run_counts_its_invalid_replies_by_cause(tmp_path):
    res = run_forward(AS_OF, **_kw(tmp_path, ALL))
    assert (res.n_documents, res.n_ok, res.n_invalid) == (7, 1, 6)
    assert res.invalid_reasons == WANT
    assert list(res.invalid_reasons)[0] == "band_statement_one_sided_resolver"   # largest first
    assert res.skipped_reasons == {}


def test_the_pulse_step_returns_the_causes(tmp_path):
    """The daily entry point. It used to return `n_invalid` and nothing about why."""
    out = pulse_step(AS_OF, **_kw(tmp_path, ALL))
    assert out["status"] == "ok" and out["n_invalid"] == 6
    assert out["invalid_reasons"] == WANT and out["skipped_reasons"] == {}


def test_a_refused_call_is_counted_by_its_cause_too(tmp_path):
    """The governor's kill switch: every call refused before it reaches the model."""
    gov = CostGovernor(GovernorConfig(kill_switch=True), str(tmp_path / "spend.jsonl"))
    out = pulse_step(AS_OF, **_kw(tmp_path, ["AAA", "BBB"], governor=gov))
    assert out["n_skipped"] == 2 and out["skipped_reasons"] == {"kill_switch": 2}
    assert out["invalid_reasons"] == {}


def test_a_model_error_and_a_budget_refusal_are_separate_causes(tmp_path):
    def flaky(prompt_text: str, bundle_json: str, max_out: int) -> dict:
        raise TimeoutError("read timed out")
    out = pulse_step(AS_OF, **_kw(tmp_path, ["AAA", "BBB"], model_call=flaky))
    assert out["skipped_reasons"] == {"model_call_error:TimeoutError": 2}
    assert reason_counts(["skipped:budget_breach(spent=20.00+proj=0.10>20.00)",
                          "skipped:model_call_error:TimeoutError", "ok"], "skipped") == {
        "budget_breach": 1, "model_call_error:TimeoutError": 1}


def test_a_document_that_raises_is_counted_without_its_document_name():
    statuses = ["invalid:error:ValueError:0001-26-000001#2.02",
                "invalid:error:ValueError:0001-26-000002#2.02", "invalid:not_json", "ok",
                "no_body:0001-26-000003#2.02"]
    assert reason_counts(statuses, "invalid") == {"error:ValueError": 2, "not_json": 1}


def test_only_the_top_causes_are_named_and_the_rest_are_summed():
    statuses = ([f"invalid:code_{i}" for i in range(REASONS_SHOWN + 3)]
                + ["invalid:code_0", "invalid:code_0", "invalid:code_1"])
    got = reason_counts(statuses, "invalid")
    assert list(got)[:2] == ["code_0", "code_1"] and got["code_0"] == 3 and got["code_1"] == 2
    assert len(got) == REASONS_SHOWN + 1 and got["(other)"] == 3
    assert sum(got.values()) == len(statuses)                  # nothing is lost in the sum


# ── the line and the register ──────────────────────────────────────────────────────────
def test_the_event_feed_line_prints_the_causes(tmp_path):
    out = pulse_step(AS_OF, **_kw(tmp_path, ALL))
    line = event_feed_line(out)
    assert line.startswith("   EVENT-FEED status=ok reason=None panel_ok=True "
                           "newest=2026-11-24 docs=7 called=7 ok=1 no_body=0 deferred=0 "
                           "invalid=6 skipped=0")
    assert f"invalid_reasons={WANT}" in line and "skipped_reasons" not in line
    assert "band_statement_one_sided_resolver" in line


def test_a_clean_day_prints_no_reasons():
    line = event_feed_line({"status": "ok", "n_documents": 3, "n_called": 3, "n_ok": 3,
                            "n_no_body": 0, "n_invalid": 0, "n_skipped": 0, "n_deferred": 0,
                            "invalid_reasons": {}, "skipped_reasons": {},
                            "feed": {"ok": True, "newest_filing_date": "2026-11-24"}})
    assert line.endswith("invalid=0 skipped=0") and "reasons" not in line
    assert event_feed_line(None).startswith("   EVENT-FEED status=None")   # never raises


def test_the_register_problem_names_the_causes(tmp_path):
    out = pulse_step(AS_OF, **_kw(tmp_path, ALL))
    problems = " | ".join(event_interpreter_problems(out))
    assert "6 of 7 replies invalid (threshold 50%)" in problems
    assert "reasons: band_statement_one_sided_resolver ×2" in problems
    assert "not_json ×1" in problems
    none_ok = pulse_step(AS_OF, **_kw(tmp_path / "b", ["BBB", "EEE"]))
    said = " | ".join(event_interpreter_problems(none_ok))
    assert "interpreted none" in said and "reasons: " in said and "not_json ×1" in said
    refused = {"status": "ok", "n_documents": 2, "n_ok": 0, "n_skipped": 2,
               "skipped_reasons": {"kill_switch": 2}}
    assert "reasons: kill_switch ×2" in " | ".join(event_interpreter_problems(refused))


def test_the_register_outcome_keys_include_the_causes():
    assert {"invalid_reasons", "skipped_reasons", "n_invalid", "n_skipped"} <= set(
        EVENT_OUTCOME_KEYS)


# ── through the daily driver ───────────────────────────────────────────────────────────
def test_the_daily_run_logs_and_records_why_the_reply_was_refused(tmp_path):
    """`run_paper_cloud_day.main`: the interpreter's one reply of the day is a band
    statement on a one-sided resolver. The run log's EVENT-FEED line and the heartbeat's
    register both name that cause."""
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import test_information_reaches_desks_t412 as h
    import test_t412_review_locks_2026_11_24 as locks

    band = json.dumps({
        "event_type": "earnings_result", "materiality": 0.8, "direction": "bullish",
        "rationale": "Synthetic.",
        "predictions": [{"statement": "ACME stock will close within ±3% of its September "
                                      "16 close within 5 trading days.", "probability": 0.5,
                         "horizon": "5 trading days",
                         "resolver": {"type": "relative_return", "symbol_a": "ACME",
                                      "symbol_b": "SPY", "start_date": "2026-09-17",
                                      "end_date": "2026-09-30", "op": "lt",
                                      "margin_bps": 300}}]})

    def patch(mp: pytest.MonkeyPatch) -> None:
        mp.setattr(h, "_EVENT_JSON", band)                     # what the fake model returns
    got = locks._main(tmp_path, patch=patch, armed=False)
    assert got["raised"] is None
    line = next(l for l in got["out"].splitlines() if "EVENT-FEED" in l)
    assert "invalid_reasons={'band_statement_one_sided_resolver': " in line, line
    event = got["hb"]["source_register"]["readers"]["intel_pulse"]["outcome"]["event"]
    assert event["n_ok"] == 0 and event["n_invalid"] >= 1
    assert set(event["invalid_reasons"]) == {"band_statement_one_sided_resolver"}
    assert "reasons: band_statement_one_sided_resolver" in " ".join(
        got["hb"]["source_register"]["problems"])
