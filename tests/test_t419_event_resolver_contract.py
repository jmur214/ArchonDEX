"""T-419 round 2 — event_call/v2: THE RESOLVER IS THE CLAIM.

A prediction is scored by its resolver and by nothing else. Under event_call/v1 the first
109 live replies held 134 predictions the schema would have accepted, among them 33 that
state a two-sided band ("within ±3 %") on a one-sided resolver (a stock that fell 20 %
would have scored that claim TRUE), 9 "underperforms by more than X" claims with the
margin's sign reversed, negations scored as their opposite, and 8 already expired when
made. None of them may be accepted any more.

What is locked here (the harness side — the four new ops resolved by hand, gt / lt
unchanged, the analysts' gate unmoved, the rendered claim — is in test_t419_resolver_ops.py):
  * a band claim goes from the model's reply to a FALSE score for a stock that fell 20 %;
  * each resolver has one sentence; that sentence is accepted and the v2 prompt prints it;
  * every refusal code, on a minimal example, through the real service;
  * the ledger record carries `claim`, rendered from the resolver, which the model cannot
    supply.

No model is called. The band fixture is a REAL reply (tests/fixtures/t419/).
"""
from __future__ import annotations

import itertools
import json
import pathlib

import pandas as pd
import pytest

from intelligence.analyst import eval_harness as eh
from intelligence.analyst.cost_governor import CostGovernor, GovernorConfig
from intelligence.event_call.eightk_feed import EventDocument
from intelligence.event_call.event_schema import (EVENT_RESOLVER_FIELDS, SCHEMA_VERSION,
                                                  canonical_statement, prediction_problem,
                                                  rejection_code, validate_event_call)
from intelligence.event_call.event_service import _parse_reply, run_event_call

CHECKOUT = pathlib.Path(__file__).resolve().parents[1]
PROMPT_V2 = CHECKOUT / "config" / "prompts" / "event_interpreter" / "v2.txt"
FIXTURE = CHECKOUT / "tests" / "fixtures" / "t419" / "event_replies_2026_11.json"
REAL = {r["case"]: r for r in json.loads(FIXTURE.read_text())["replies"]}
AS_OF, FILED = "2026-11-24", "2026-11-20"
BODY = ("Synthetic paraphrase for a contract test: the board approved a tender offer at "
        "$35.00 per share. No real filing text is stored here.")


# ── helpers ────────────────────────────────────────────────────────────────────────────
def _rr(op: str, margin: float, **over) -> dict:
    return {"type": "relative_return", "symbol_a": "ZZZZ", "symbol_b": "SPY",
            "start_date": "2026-11-24", "end_date": "2026-12-01", "op": op,
            "margin_bps": margin, **over}


def _px(direction: str = "above", mode: str = "terminal", level: float = 35, **over) -> dict:
    return {"type": "price_above", "symbol": "ZZZZ", "level": level, "direction": direction,
            "by_date": "2026-12-31", "mode": mode, **over}


DD = {"type": "dd_exceeds", "symbol": "ZZZZ", "threshold_pct": 5, "start_date": "2026-11-24",
      "end_date": "2026-12-24"}


def _payload(statement: str, resolver: dict) -> dict:
    return {"event_type": "earnings_result", "materiality": 0.6, "direction": "bearish",
            "rationale": "Synthetic.",
            "predictions": [{"statement": statement, "probability": 0.4,
                             "horizon": "5 trading days", "resolver": resolver}]}


def _serve(tmp_path: pathlib.Path, statement: str, resolver: dict, *, body: str = BODY):
    """One reply through the real service (stubbed model, temp ledger)."""
    doc = EventDocument(document_ref="0000000000-26-000001#2.02", source="8k", symbol="ZZZZ",
                        file_date=FILED, item_code="2.02", text=body)
    return run_event_call(
        doc, as_of=AS_OF, prompt_path=str(PROMPT_V2),
        model_call=lambda p, b, m: {"text": json.dumps(_payload(statement, resolver)),
                                    "model_id_served": "claude-haiku-4-5-20251001",
                                    "usage": {"cost_usd": 0.001}},
        governor=CostGovernor(GovernorConfig(), str(tmp_path / "spend.jsonl")),
        model_id_requested="claude-haiku-4-5-20251001", prompt_version="event_interpreter/v2",
        projected_cost_usd=0.01, raw_dir=str(tmp_path / "raw"),
        ledger_path=tmp_path / "event_calls.jsonl", now_iso=f"{AS_OF}T21:00:00")


def _code(res) -> str:
    return rejection_code(res.status.split("invalid:", 1)[1])


# ── a band claim, from the model's reply to its score ─────────────────────────────────
def test_the_eval_run_scores_a_band_claim_from_the_event_ledger(tmp_path):
    """End to end: a reply with a `within` resolver is accepted by the service, written to
    the ledger, and resolved by `eval_harness.run` — FALSE for the stock that fell 20 %
    (ZZZZ 100 -> 80 while SPY is flat), where v1's `lt, +300` would have scored it TRUE."""
    res = _serve(tmp_path, canonical_statement(_rr("within", 300)), _rr("within", 300))
    assert res.status == "ok", res.status
    idx = pd.to_datetime(["2026-11-24", "2026-12-01"])
    prices = {"ZZZZ": pd.Series([100.0, 80.0], index=idx),
              "SPY": pd.Series([100.0, 100.0], index=idx)}
    summ = eh.run("2026-12-02", price_fn=prices.get,
                  event_fn=lambda source, event_id: None, root=tmp_path,
                  event_ledger=tmp_path / "event_calls.jsonl")
    rows = eh._load_log(tmp_path / eh.PRED_LOG_REL)
    assert len(rows) == 1 and rows[0]["resolvable"] and rows[0]["outcome"] == 0
    assert rows[0]["resolver"]["op"] == "within" and summ["n_resolvable"] == 1


# ── one sentence per resolver: accepted, and printed in the prompt ─────────────────────
GRID = ([_rr(op, m if op in ("gt", "gte", "within", "outside") else -m)
         for op, m in itertools.product(eh.RELATIVE_RETURN_OPS, (50, 150, 1500, 12.5))]
        + [_rr("gt", 0), _rr("gte", 0), _rr("lt", 0), _rr("lte", 0)]
        + [_px(d, md, lv) for d, md, lv in itertools.product(
            ("above", "below"), ("terminal", "touch"), (35, 20.5, 1250))]
        + [DD, {**DD, "threshold_pct": 7.5}])


@pytest.mark.parametrize("resolver", GRID, ids=lambda r: f"{r['type']}:{r.get('op') or r.get('mode') or 'dd'}:{r.get('margin_bps', r.get('level', r.get('threshold_pct')))}:{r.get('direction', '')}")
def test_the_canonical_sentence_of_every_resolver_is_accepted(resolver):
    statement = canonical_statement(resolver)
    body = BODY + " 20.50 and 1,250.00 are also stated."
    assert prediction_problem(statement, resolver, as_of=AS_OF, file_date=FILED,
                              document_text=body) is None, statement
    call, why = validate_event_call({
        **_payload(statement, resolver), "as_of": AS_OF, "source": "8k",
        "document_ref": "x#2.02", "symbol": "ZZZZ", "file_date": FILED,
        "input_document_sha256": "a" * 64,
        "provenance": {"model_id_requested": "m", "model_id_served": "m",
                       "prompt_version": "event_interpreter/v2", "prompt_sha256": "b" * 64,
                       "input_bundle_sha256": "c" * 64},
        "usage": {"input_tokens": 1, "output_tokens": 1, "cost_usd": 0.0}}, document_text=body)
    assert call is not None, why
    assert call.schema_version == SCHEMA_VERSION == "event_call/v2"


def test_the_v2_prompt_prints_the_sentences_the_validator_accepts():
    """The prompt and the validator are two artifacts that must say the same thing: each
    sentence shape in the prompt is `canonical_statement` with the values taken out, and
    the prompt's worked example is accepted as written."""
    prompt = PROMPT_V2.read_text()
    assert prompt.splitlines()[0] == "event_interpreter/v2"
    for op in eh.RELATIVE_RETURN_OPS:
        shape = (canonical_statement(_rr(op, 150 if op not in ("lt", "lte") else -150))
                 .replace("ZZZZ", "A").replace("SPY", "B").replace("150", "M")
                 .replace("2026-11-24", "START").replace("2026-12-01", "END"))
        assert shape in prompt, shape
        assert f'"{op}"' in prompt
    for direction, mode in itertools.product(("above", "below"), ("terminal", "touch")):
        shape = (canonical_statement(_px(direction, mode)).replace("ZZZZ", "S")
                 .replace("35", "LEVEL").replace("2026-12-31", "BY_DATE"))
        assert shape in prompt, shape
    shape = (canonical_statement(DD).replace("ZZZZ", "S").replace("5%", "T%")
             .replace("2026-11-24", "START").replace("2026-12-24", "END"))
    assert shape in prompt, shape
    example = {"type": "relative_return", "symbol_a": "ADI", "symbol_b": "SPY",
               "start_date": "2026-11-24", "end_date": "2026-12-01", "op": "lt",
               "margin_bps": -100}
    assert json.dumps(example, separators=(",", ":")) in prompt.replace("\n", "").replace(" ", "")
    assert canonical_statement(example) in prompt
    assert prediction_problem(canonical_statement(example), example, as_of=AS_OF,
                              file_date=FILED) is None
    for field_set in EVENT_RESOLVER_FIELDS.values():           # every field is named
        for field in field_set:
            assert f'"{field}"' in prompt, field


def test_the_pulse_hands_the_event_step_the_current_prompt(tmp_path, monkeypatch):
    """Through the real pulse entry point: the event interpreter is called with the current
    prompt — v2 from T-419, v3 from T-422 (same contract; the filing's EX-99 exhibits are read
    with the main document). The v2 text stays pinned below as the revert target."""
    import intelligence.event_call.run_forward as rf
    import paper_trader.intel_pulse as ip
    seen: dict = {}

    def fake_step(as_of, **kw):
        seen.update(prompt_path=kw["prompt_path"], prompt_version=kw["prompt_version"])
        return {"status": "ok", "n_ok": 0}
    monkeypatch.setattr(ip, "_model_call_or_none",
                        lambda tier, settings: (lambda *a, **k: {"text": "not json"}))
    monkeypatch.setattr(rf, "pulse_step", fake_step)
    ip.run_intel_pulse("2026-11-25", portfolios={"sleeve": {}}, allowlist=["SPY"],
                       root=str(tmp_path), now_iso="2026-11-25T13:00:00",
                       load_panel=lambda *a, **k: pd.DataFrame(
                           columns=["created_at", "symbols", "headline", "content"]))
    assert seen["prompt_version"] == "event_interpreter/v3"
    assert (CHECKOUT / seen["prompt_path"]).read_text().splitlines()[0] == seen["prompt_version"]


# ── every refusal, on a minimal example, through the real service ──────────────────────
OK_LT = "ZZZZ underperforms SPY by more than 100 bps from 2026-11-24 to 2026-12-01."
REFUSALS = [
    # (code, statement, resolver)
    ("resolver_type_not_allowed", "The deal closes.", {"type": "event_occurrence",
                                                       "event": "deal closes"}),
    ("resolver_type_not_allowed", "x", {"type": "event_occurs", "source": "fomc_calendar",
                                        "event_id": "2026-12-16", "predicate": {"action": "cut"},
                                        "by_date": "2026-12-20"}),
    ("resolver_unknown_field", OK_LT, _rr("lt", -100, level_high=3)),
    ("resolver_fields", "ZZZZ closes at or above 35 on 2026-12-31.", _px(level=None)),
    ("resolver_fields", OK_LT, _rr("lte_or_so", -100)),
    ("resolver_fields", OK_LT, {k: v for k, v in _rr("lt", -100).items()
                                if k != "margin_bps"}),
    ("resolver_fields", OK_LT, {k: v for k, v in _rr("lt", -100).items()
                                if k != "start_date"}),
    ("resolver_fields", OK_LT, _rr("lt", "-100")),
    ("resolver_fields", "ZZZZ's return is within 0 bps of SPY's from 2026-11-24 to 2026-12-01.",
     _rr("within", 0)),
    ("resolver_date_not_iso", OK_LT, _rr("lt", -100, end_date="Dec 1, 2026")),
    ("symbol_not_a_ticker", OK_LT, _rr("lt", -100, symbol_a="DS Smith")),
    ("window_start_not_before_end", OK_LT, _rr("lt", -100, start_date="2026-12-01")),
    ("window_starts_before_file_date", OK_LT.replace("2026-11-24", "2026-11-19"),
     _rr("lt", -100, start_date="2026-11-19")),                 # filed 2026-11-20
    ("expiry_not_after_as_of",
     "ZZZZ underperforms SPY by more than 100 bps from 2026-11-20 to 2026-11-24.",
     _rr("lt", -100, start_date="2026-11-20", end_date=AS_OF)),  # expires ON the call date
    ("expiry_not_after_as_of", "ZZZZ closes at or above 35 on 2026-11-23.",
     _px(by_date="2026-11-23")),                                # ... and before it
    # round 4: the window opens at the call or after it, never between filing and call
    ("window_starts_before_as_of", OK_LT.replace("2026-11-24", "2026-11-23"),
     _rr("lt", -100, start_date="2026-11-23")),                 # filed 11-20, called 11-24
    ("window_starts_before_as_of",
     "ZZZZ falls 5% or more below its highest close from 2026-11-20 to 2026-12-24.",
     {**DD, "start_date": "2026-11-20"}),                       # opens ON the filing date
    ("expiry_too_far", OK_LT.replace("2026-12-01", "2027-11-25"),
     _rr("lt", -100, end_date="2027-11-25")),                   # 366 days after the call
    ("resolver_benchmark_not_allowed", OK_LT.replace("SPY", "QQQ"),
     _rr("lt", -100, symbol_b="QQQ")),
    ("resolver_value_out_of_bounds",
     "ZZZZ falls 0.5% or more below its highest close from 2026-11-24 to 2026-12-24.",
     {**DD, "threshold_pct": 0.5}),
    ("resolver_value_out_of_bounds", "ZZZZ closes at or above 0 on 2026-12-31.", _px(level=0)),
    ("resolver_same_symbol_both_sides", OK_LT.replace("SPY", "ZZZZ"),
     _rr("lt", -100, symbol_b="ZZZZ")),
    ("resolver_symbol_not_the_issuer", OK_LT.replace("ZZZZ", "TSLA"),
     _rr("lt", -100, symbol_a="TSLA")),
    ("window_has_no_session", OK_LT.replace("2026-11-24", "2026-11-27").replace(
        "2026-12-01", "2026-11-29"), _rr("lt", -100, start_date="2026-11-27",
                                         end_date="2026-11-29")),   # Friday -> Sunday
    ("price_level_not_in_document", "ZZZZ closes at or above 180 on 2026-12-31.",
     _px(level=180)),
    ("negated_statement",
     "ZZZZ will not outperform SPY by more than 100 bps from 2026-11-24 to 2026-12-01.",
     _rr("gt", 100)),
    ("negated_statement", "ZZZZ shows no abnormal return versus SPY from 2026-11-24 to "
                          "2026-12-01.", _rr("gt", 50)),
    ("band_statement_one_sided_resolver",
     "ZZZZ stock will close within ±3% of its November 24 close by 2026-12-01.",
     _rr("lt", 300)),
    ("band_statement_one_sided_resolver",
     "ZZZZ stays within 3% of SPY from 2026-11-24 to 2026-12-01.", _rr("gt", -300)),
    ("band_statement_one_sided_resolver",
     "ZZZZ trades within +/- 2% of SPY from 2026-11-24 to 2026-12-01.", _rr("lt", -200)),
    ("band_statement_one_sided_resolver",
     "ZZZZ outperforms SPY by 50–150 bps from 2026-11-24 to 2026-12-01.", _rr("gt", 100)),
    ("band_statement_one_sided_resolver",
     "ZZZZ closes between $30 and $40 on 2026-12-31.", _px()),
    ("band_statement_one_sided_resolver",
     "ZZZZ moves more than 200 bps against SPY in either direction from 2026-11-24 to "
     "2026-12-01.", _rr("gt", 200)),
    ("margin_sign_not_allowed", OK_LT, _rr("lt", 100)),         # the sign reversed
    ("margin_sign_not_allowed",
     "ZZZZ outperforms SPY by more than 100 bps from 2026-11-24 to 2026-12-01.",
     _rr("gt", -100)),
    ("statement_missing_symbol",
     "ZZZZ underperforms the S&P 500 by more than 100 bps from 2026-11-24 to 2026-12-01.",
     _rr("lt", -100)),
    ("statement_missing_symbol",
     "The stock underperforms SPY by more than 100 bps from 2026-11-24 to 2026-12-01.",
     _rr("lt", -100)),
    ("statement_missing_date", "ZZZZ underperforms SPY by more than 100 bps over the next "
                               "5 trading days.", _rr("lt", -100)),
    ("statement_not_canonical",
     "ZZZZ underperforms SPY by more than 150 bps from 2026-11-24 to 2026-12-01.",
     _rr("lt", -100)),
    ("statement_not_canonical", "ZZZZ underperforms SPY from 2026-11-24 to 2026-12-01.",
     _rr("lt", -100)),
    ("statement_not_canonical",
     "ZZZZ underperforms SPY by at least 100 bps from 2026-11-24 to 2026-12-01.",
     _rr("lt", -100)),                                          # "at least" is lte
    ("statement_not_canonical",
     "ZZZZ outperforms SPY by more than 100 bps from 2026-11-24 to 2026-12-01.",
     _rr("lt", -100)),                                          # the opposite direction
    ("statement_not_canonical",
     "ZZZZ's return is within 200 bps of SPY's from 2026-11-24 to 2026-12-01.",
     _rr("outside", 200)),
    ("statement_not_canonical", "ZZZZ closes above 35 on 2026-12-31.", _px()),
    ("statement_not_canonical", "ZZZZ closes at or above 35 on at least one day through "
                                   "2026-12-31.", _px(mode="terminal")),
    ("statement_not_canonical", "ZZZZ closes at or above 35 on 2026-12-31.",
     _px(mode="touch")),
    # a real v1 statement shape: "by <date>" reads as terminal or as touch
    ("statement_not_canonical", "ZZZZ will close at or above $35 within 15 trading days "
                                   "(by 2026-12-31)", _px()),
]


@pytest.mark.parametrize("code,statement,resolver", REFUSALS,
                         ids=[f"{i:02d}_{c}" for i, (c, _, _) in enumerate(REFUSALS)])
def test_each_refusal_through_the_service(tmp_path, code, statement, resolver):
    res = _serve(tmp_path, statement, resolver)
    assert res.call is None and res.status.startswith("invalid:"), res.status
    assert _code(res) == code, res.status
    assert not (tmp_path / "event_calls.jsonl").exists()        # nothing reaches the ledger
    assert pathlib.Path(res.raw_path).exists()                  # the reply is archived


def test_a_stated_price_level_is_accepted_and_an_unstated_one_is_a_guess(tmp_path):
    """The model is shown no prices. A level the document states (the tender price) is a
    claim about the document; any other number is a level from memory."""
    ok = _serve(tmp_path / "a", "ZZZZ closes at or above 35 on 2026-12-31.", _px(level=35))
    assert ok.status == "ok", ok.status
    guess = _serve(tmp_path / "b", "ZZZZ closes at or above 36 on 2026-12-31.", _px(level=36))
    assert _code(guess) == "price_level_not_in_document"


# ── the director's two sets, on REAL statements ────────────────────────────────────────
def test_the_real_band_statement_is_refused_under_every_one_sided_encoding():
    """A real statement from the archive ("ADI stock will close within ±3% of its November
    24 close …"), which the model encoded as `lt, +300`. No one-sided resolver may carry it."""
    r = REAL["band_on_one_sided_resolver"]
    pred = _parse_reply(r["response"])["predictions"][0]
    assert "within ±3%" in pred["statement"]
    assert (pred["resolver"]["op"], pred["resolver"]["margin_bps"]) == ("lt", 300)
    # The statement against the resolver, without the call's dates: since round 4 this real
    # prediction is ALSO refused for when its window opens (the filing date, a day before
    # the call), and that rule speaks first when the call date is known.
    why = prediction_problem(pred["statement"], pred["resolver"], file_date=r["file_date"])
    assert why and why.startswith("band_statement_one_sided_resolver"), why
    for op, m in (("gt", 300), ("gte", 0), ("lt", -300), ("lte", -300), ("lt", 300)):
        alt = {**pred["resolver"], "op": op, "margin_bps": m}
        got = prediction_problem(pred["statement"], alt, file_date=r["file_date"])
        assert got and got.startswith("band_statement_one_sided_resolver"), (op, m, got)
    assert pred["resolver"]["start_date"] < r["as_of"]
    dated = prediction_problem(pred["statement"], pred["resolver"], as_of=r["as_of"],
                               file_date=r["file_date"])
    assert dated and dated.startswith("window_starts_before_as_of"), dated


@pytest.mark.parametrize("case,index,code", [
    ("invented_resolver_type", 1, "resolver_type_not_allowed"),
    ("price_level_null", 1, "resolver_fields"),
])
def test_the_real_unresolvable_predictions_stay_refused(case, index, code):
    r = REAL[case]
    pred = _parse_reply(r["response"])["predictions"][index]
    why = prediction_problem(pred["statement"], pred["resolver"], as_of=r["as_of"],
                             file_date=r["file_date"])
    assert why and why.split(":", 1)[0] == code, why


# ── REAL replies written under the FIRST text of the v2 prompt (the smoke of round 2) ──
# That text said "start_date is file_date or later". 18 of its 19 windows opened at the
# filing date, up to three days before the call. The text was revised before any forward
# record existed (round 4); these two replies stay as what the first text produced.
V2_FIXTURE = CHECKOUT / "tests" / "fixtures" / "t419" / "event_replies_v2_2026_11_30.json"
REAL_V2 = {r["case"]: r for r in json.loads(V2_FIXTURE.read_text())["replies"]}
FIRST_V2_TEXT_SHA = "a01ae6c2e3f93c4877a7104eed4382fcc2bc348291bfb7ca82ac4ef45e371f09"
V2_TEXT_SHA = "b6be18892cb4bd631f1c88c3f37e04cc21b97062e1f6cdb31e7eda965fd3ec2a"   # the revision


def _serve_real(tmp_path: pathlib.Path, r: dict):
    """A vendored reply, byte for byte (fence included), through the real service."""
    assert r["response"].startswith("```json\n{")              # v2 asks for no fence, too
    doc = EventDocument(document_ref=r["document_ref"], source="8k", symbol=r["symbol"],
                        file_date=r["file_date"], item_code=r["item_code"], text=BODY)
    return run_event_call(
        doc, as_of=r["as_of"], prompt_path=str(PROMPT_V2),
        model_call=lambda p, b, m: {"text": r["response"],
                                    "model_id_served": r["model_id_served"], "usage": {}},
        governor=CostGovernor(GovernorConfig(), str(tmp_path / "spend.jsonl")),
        model_id_requested="claude-haiku-4-5-20251001", prompt_version="event_interpreter/v2",
        projected_cost_usd=0.01, raw_dir=str(tmp_path / "raw"),
        ledger_path=tmp_path / "event_calls.jsonl", now_iso=f"{r['as_of']}T15:00:00")


def test_a_first_text_reply_whose_window_opens_at_the_call_is_a_call(tmp_path):
    """The one window of the nineteen that opened on the call date (2026-11-30)."""
    r = REAL_V2["one_band_prediction"]
    res = _serve_real(tmp_path, r)
    assert res.status == "ok", res.status
    rec = json.loads((tmp_path / "event_calls.jsonl").read_text().splitlines()[0])
    (p,) = rec["predictions"]
    assert p["resolver"]["start_date"] == r["as_of"]
    assert p["statement"] == canonical_statement(p["resolver"])
    assert p["claim"] == eh.render_claim(p["resolver"], r["as_of"])


def test_a_first_text_reply_whose_windows_open_at_the_filing_date_is_refused(tmp_path):
    """Filed 2026-11-27, called 2026-11-30: all three windows open on 11-27, so each counts
    the close of 11-27 -> the call. Refused whole — statements, numbers and benchmark are
    all in order; only the opening date is not."""
    r = REAL_V2["three_predictions"]
    preds = _parse_reply(r["response"])["predictions"]
    assert [p["resolver"]["start_date"] for p in preds] == ["2026-11-27"] * 3
    assert all(p["statement"] == canonical_statement(p["resolver"]) for p in preds)
    res = _serve_real(tmp_path, r)
    assert res.call is None and _code(res) == "window_starts_before_as_of", res.status
    assert not (tmp_path / "event_calls.jsonl").exists()
    for p in preds:                                            # and each one on its own
        why = prediction_problem(p["statement"], p["resolver"], as_of=r["as_of"],
                                 file_date=r["file_date"], symbol=r["symbol"])
        assert why and why.startswith("window_starts_before_as_of"), why
        moved = {**p["resolver"], "start_date": r["as_of"]}
        assert prediction_problem(canonical_statement(moved), moved, as_of=r["as_of"],
                                  file_date=r["file_date"], symbol=r["symbol"]) is None


# ── REAL replies written under the REVISED text (the smoke of round 4) ─────────────────
REVISED_FIXTURE = (CHECKOUT / "tests" / "fixtures" / "t419"
                   / "event_replies_v2_revised_2026_11_30.json")
REAL_REVISED = {r["case"]: r for r in json.loads(REVISED_FIXTURE.read_text())["replies"]}


@pytest.mark.parametrize("case,shapes", [
    ("two_predictions_against_spy", [("lt", "SPY", -200), ("within", "SPY", 500)]),
    ("one_against_a_sector_fund", [("within", "SPY", 300), ("gte", "XLU", 50)]),
])
def test_a_real_reply_under_the_revised_text_is_a_call(tmp_path, case, shapes):
    """What the model wrote when given the revised prompt, byte for byte, through the real
    service: every statement its resolver's own sentence, every window opening on the call
    date (the documents were filed three and five days earlier), a declared benchmark."""
    r = REAL_REVISED[case]
    assert r["prompt_sha256"] == V2_TEXT_SHA and r["file_date"] < r["as_of"]
    res = _serve_real(tmp_path, r)
    assert res.status == "ok", res.status
    rec = json.loads((tmp_path / "event_calls.jsonl").read_text().splitlines()[0])
    assert [(p["resolver"]["op"], p["resolver"]["symbol_b"], p["resolver"]["margin_bps"])
            for p in rec["predictions"]] == shapes
    for p in rec["predictions"]:
        assert p["statement"] == canonical_statement(p["resolver"])
        assert p["resolver"]["start_date"] == r["as_of"]          # not the filing date
        assert p["resolver"]["symbol_a"] == r["symbol"]
        assert p["claim"] == eh.render_claim(p["resolver"], r["as_of"])
    assert rec["note_date"] == r["as_of"] and rec["event_call"]["file_date"] == r["file_date"]


def test_the_prompt_files_are_the_ones_the_evidence_was_gathered_on():
    """A prompt is the instrument: an edit is a VERSION BUMP (copy to v3.txt and move the
    caller), never an edit in place. v2 is pinned to the text its live smoke ran on and that
    every v2 record's provenance will carry; v1 stays on disk, unmodified, as the revert
    target.

    v2 WAS REVISED ONCE, BEFORE ITS FIRST USE (T-419 round 4, 2026-11-30): the event ledger
    was still empty, so no record carries the first text's hash. The first text
    (`FIRST_V2_TEXT_SHA`) let a window open at the filing date; the revision requires the
    call date, names the benchmark list and states the bounds. From the first forward
    record on, the rule above holds without exception: a change is v3."""
    import hashlib
    sha = lambda name: hashlib.sha256(  # noqa: E731
        (CHECKOUT / "config/prompts/event_interpreter" / name).read_bytes()).hexdigest()
    assert sha("v2.txt") == V2_TEXT_SHA
    assert V2_TEXT_SHA == "b6be18892cb4bd631f1c88c3f37e04cc21b97062e1f6cdb31e7eda965fd3ec2a"
    assert V2_TEXT_SHA != FIRST_V2_TEXT_SHA
    assert sha("v1.txt") == "ecd3cbdae3b5a3cdfa1fa5b35c1a78d719b3e93446c96e353c16312ee5569b1b"
    assert all(r["prompt_sha256"] == FIRST_V2_TEXT_SHA for r in REAL_V2.values())
    assert all(r["prompt_sha256"] == sha("v2.txt") for r in REAL_REVISED.values())


# ── the ledger carries what is scored ──────────────────────────────────────────────────
def test_the_ledger_record_carries_the_rendered_claim_beside_the_statement(tmp_path):
    resolver = _rr("within", 300)
    res = _serve(tmp_path, canonical_statement(resolver), resolver)
    assert res.status == "ok", res.status
    rec = json.loads((tmp_path / "event_calls.jsonl").read_text().splitlines()[0])
    pred = rec["predictions"][0]
    assert pred["statement"] == "ZZZZ's return is within 300 bps of SPY's from 2026-11-24 to 2026-12-01."
    assert pred["claim"] == ("ZZZZ return minus SPY return, from the close on or before "
                             "2026-11-24 to the close on or before 2026-12-01, is within "
                             "±300 bps (inclusive)")
    assert pred["claim"] == eh.render_claim(resolver, AS_OF) == res.ledger_record[
        "predictions"][0]["claim"]
    assert rec["event_call"]["schema_version"] == "event_call/v2"
    assert rec["prompt_version"] == "event_interpreter/v2"


def test_the_model_cannot_supply_the_claim(tmp_path):
    payload = _payload(OK_LT, _rr("lt", -100))
    payload["predictions"][0]["claim"] = "ZZZZ goes up"
    doc = EventDocument(document_ref="d#2.02", source="8k", symbol="ZZZZ", file_date=FILED,
                        item_code="2.02", text=BODY)
    res = run_event_call(
        doc, as_of=AS_OF, prompt_path=str(PROMPT_V2),
        model_call=lambda p, b, m: {"text": json.dumps(payload), "model_id_served": "m",
                                    "usage": {}},
        governor=CostGovernor(GovernorConfig(), str(tmp_path / "s.jsonl")),
        model_id_requested="m", prompt_version="event_interpreter/v2",
        projected_cost_usd=0.01, raw_dir=str(tmp_path / "raw"),
        ledger_path=tmp_path / "l.jsonl", now_iso=f"{AS_OF}T21:00:00")
    assert res.call is None and "claim" in res.status and "Extra inputs" in res.status


# ── a countable label for a refusal ────────────────────────────────────────────────────
@pytest.mark.parametrize("reason,code", [
    ("not_json", "not_json"),
    ("not_an_object", "not_an_object"),
    ("1 validation error for EventCall [predictions.1: Value error, "
     "band_statement_one_sided_resolver: the statement says '±' but relative_return lt "
     "scores one side only]", "band_statement_one_sided_resolver"),
    ("2 validation errors for EventCall [predictions.0: Value error, "
     "statement_missing_date: 2026-11-23, 2026-12-02] (+1 more)", "statement_missing_date"),
    ("1 validation error for EventCall [<root>: Value error, predictions.0: "
     "expiry_not_after_as_of: 2026-11-24 <= 2026-11-25]", "expiry_not_after_as_of"),
    ("1 validation error for EventCall [materiality: Input should be less than or equal to 1]",
     "materiality: Input should be less than or equal to 1"),
    ("1 validation error for EventCall [predictions.3.probability: Input should be less "
     "than 1]", "predictions.probability: Input should be less than 1"),
    ("1 validation error for EventCall [predictions.0: Value error, "
     "margin_sign_not_allowed: lt with margin_bps +100 — gt/gte take a margin", "margin_sign_not_allowed"),
    ("", "unknown"),
])
def test_a_refusal_reason_reduces_to_a_countable_code(reason, code):
    assert rejection_code(reason) == code
