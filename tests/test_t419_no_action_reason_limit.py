"""T-419 fault 3 — a note was rejected whole because its one-line explanation ran long.

`AnalystNote.no_action_reason` was capped at 300 characters. No prompt states a limit (they
ask for "one line"), and a breach voided the entire note: its predictions, its place in the
shadow book and — for the constrained arm — the input account 3 trades on. Replaying every
archived reply through the real services, 9 notes were lost to it: 8 agentic (2026-09-21 ..
11-30, 309-461 characters) and the constrained note of 2026-11-10 (333).

The cap is now `NO_ACTION_REASON_MAX_CHARS`, a bound on a pathological reply. Nothing is
trimmed: a reason is stored exactly as the model wrote it, or the note is refused.

These tests drive `run_agentic_note` and `run_daily_note` with the model stubbed, using two
REAL archived replies (tests/fixtures/t419/analyst_replies_long_reason.json), then read the
notes back through the two readers that re-validate them.
"""
from __future__ import annotations

import json
import pathlib

import pandas as pd
import pytest

from intelligence.analyst.agentic_tools import AgenticTools
from intelligence.analyst.analyst_agentic import run_agentic_note
from intelligence.analyst.analyst_service import _loads_lenient, run_daily_note
from intelligence.analyst.cost_governor import CostGovernor, GovernorConfig
from intelligence.analyst.note_schema import NO_ACTION_REASON_MAX_CHARS, validate_note

CHECKOUT = pathlib.Path(__file__).resolve().parents[1]
FIXTURE = CHECKOUT / "tests" / "fixtures" / "t419" / "analyst_replies_long_reason.json"
REAL = {r["arm"]: r for r in json.loads(FIXTURE.read_text())["replies"]}
AGENTIC_PROMPT = str(CHECKOUT / "config/prompts/analyst/daily_agentic_v2.md")
DAILY_PROMPT = str(CHECKOUT / "config/prompts/analyst/daily_v4.md")
ALLOW = ("SPY", "AGG", "GLD")


def _empty_panel(*a, **k) -> pd.DataFrame:
    return pd.DataFrame(columns=["created_at", "symbols", "headline", "content"])


def _gov(tmp_path: pathlib.Path) -> CostGovernor:
    return CostGovernor(GovernorConfig(), str(tmp_path / "spend.jsonl"))


def _agentic(tmp_path: pathlib.Path, text: str, as_of: str, **extra):
    def call(prompt, bundle_json, max_out, specs, execute, max_calls) -> dict:
        return {"text": text, "model_id_served": "claude-haiku-4-5-20251001",
                "usage": {"input_tokens": 900, "output_tokens": 600, "cost_usd": 0.004},
                "n_tool_calls": extra.get("n_tool_calls", 0),
                "stopped": extra.get("stopped", "end_turn"),
                "stop_reason": extra.get("stop_reason", "end_turn")}
    return run_agentic_note(
        as_of, portfolios={"sleeve": {"AGG": 0.0223}}, allowlist=ALLOW,
        prompt_path=AGENTIC_PROMPT, agentic_call=call, tools=AgenticTools(readers={}),
        governor=_gov(tmp_path), model_id_requested="claude-haiku-4-5-20251001",
        prompt_version="daily_agentic/v2", projected_cost_usd=0.05,
        raw_dir=str(tmp_path / "raw"), load_panel=_empty_panel, now_iso=f"{as_of}T14:45:00")


def _constrained(tmp_path: pathlib.Path, text: str, as_of: str):
    return run_daily_note(
        as_of, portfolios={"sleeve": {"AGG": 0.03}}, allowlist=ALLOW,
        prompt_path=DAILY_PROMPT,
        model_call=lambda prompt, bundle_json, max_out: {
            "text": text, "model_id_served": "claude-haiku-4-5-20251001",
            "usage": {"input_tokens": 900, "output_tokens": 600, "cost_usd": 0.004}},
        governor=_gov(tmp_path), model_id_requested="claude-haiku-4-5-20251001",
        prompt_version="daily/v4", projected_cost_usd=0.05,
        raw_dir=str(tmp_path / "raw"), load_panel=_empty_panel, now_iso=f"{as_of}T14:45:00")


def _synthetic_note(reason: str) -> str:
    return json.dumps({
        "schema_version": "analyst_note/v1", "as_of": "2026-11-27",
        "market_assessment": "synthetic", "risk_flags": [], "position_notes": [],
        "special_situation_scores": [],
        "predictions": [{"statement": "SPY above 600 by 2026-12-11", "probability": 0.6,
                         "horizon": "2w",
                         "resolver": {"type": "price_above", "symbol": "SPY", "level": 600.0,
                                      "direction": "above", "by_date": "2026-12-11",
                                      "mode": "terminal"}}],
        "hypothetical_actions": [], "no_action_reason": reason,
        "suspected_prompt_injection": False})


# ── the real replies, through the real services ────────────────────────────────────────
def test_the_fixture_replies_really_carry_a_reason_over_300_characters():
    for arm, n in (("agentic", 461), ("constrained", 333)):
        note = _loads_lenient(REAL[arm]["response"])
        assert len(note["no_action_reason"]) == n == REAL[arm]["reason_chars"]
        assert note["hypothetical_actions"] == [] and len(note["predictions"]) == 3


def test_the_agentic_note_of_2026_11_27_is_kept_with_its_reason_intact(tmp_path):
    """Recorded live as `agentic=invalid:1 validation error for AnalystNote [no_action_reason:
    String should have at most 300 characters]` — no note that day, nor on 11-30."""
    r = REAL["agentic"]
    res = _agentic(tmp_path, r["response"], r["as_of"], n_tool_calls=r["n_tool_calls"],
                   stopped=r["stopped"], stop_reason=r["stop_reason"])
    assert res.status == "ok", res.status
    said = _loads_lenient(r["response"])
    assert res.note["no_action_reason"] == said["no_action_reason"]      # verbatim, untrimmed
    assert len(res.note["no_action_reason"]) == 461
    assert [p["statement"] for p in res.note["predictions"]] == [
        p["statement"] for p in said["predictions"]]                     # the predictions survive
    assert res.note["provenance"]["prompt_version"] == "daily_agentic/v2"
    assert res.note["hypothetical_actions"] == []


def test_the_constrained_note_of_2026_11_10_is_kept_with_its_reason_intact(tmp_path):
    """The same cap voided the CONSTRAINED note that day — the one account 3 trades on."""
    r = REAL["constrained"]
    res = _constrained(tmp_path, r["response"], r["as_of"])
    assert res.status == "ok", res.status
    said = _loads_lenient(r["response"])
    assert res.note["no_action_reason"] == said["no_action_reason"]
    assert len(res.note["no_action_reason"]) == 333 and len(res.note["predictions"]) == 3


# ── the readers that re-validate a note accept what the writer now writes ──────────────
def test_the_agentic_shadow_book_reads_the_note_back(tmp_path):
    from paper_trader.llm_shadow_book import LlmShadowBook
    r = REAL["agentic"]
    note = _agentic(tmp_path, r["response"], r["as_of"]).note
    d = tmp_path / "data/intel/analyst_notes_agentic"
    d.mkdir(parents=True)
    (d / f"note_{r['as_of']}.json").write_text(json.dumps(note))
    book = LlmShadowBook(root=str(tmp_path), path="data/state/llm_shadow_book_agentic.json",
                         notes_dir="data/intel/analyst_notes_agentic")
    got, why = book._load_yesterday_note("2026-11-30")
    assert why is None and got is not None, why           # not "note failed re-validation"
    assert got["no_action_reason"] == note["no_action_reason"]


def test_account_3s_constructor_reads_the_reason_as_a_stated_no_view_day(tmp_path):
    from paper_trader.llm_analyst_constructor import LLMAnalystConstructor
    r = REAL["constrained"]
    note = _constrained(tmp_path, r["response"], r["as_of"]).note
    d = tmp_path / "data/intel/analyst_notes"
    d.mkdir(parents=True)
    (d / f"note_{r['as_of']}.json").write_text(json.dumps(note))
    idx = pd.to_datetime(["2026-11-06", "2026-11-09", "2026-11-10"])
    closes = {s: pd.Series([100.0, 100.0, 100.0], index=idx) for s in ALLOW}
    plan = LLMAnalystConstructor(trade_date="2026-11-11", root=str(tmp_path),
                                 allowlist=ALLOW).construct(10_000.0, {}, closes)
    assert plan.reject_reason is None and plan.degraded is False, plan.reject_reason
    assert plan.note_as_of == "2026-11-10" and plan.orders == []
    assert plan.no_view is True and plan.no_view_reason == note["no_action_reason"]


# ── the bound still binds, and nothing is trimmed to fit ───────────────────────────────
def test_a_reason_at_the_bound_is_kept_whole(tmp_path):
    reason = "y" * NO_ACTION_REASON_MAX_CHARS
    res = _agentic(tmp_path, _synthetic_note(reason), "2026-11-27")
    assert res.status == "ok" and res.note["no_action_reason"] == reason


def test_a_reason_past_the_bound_is_refused_whole_and_names_the_field(tmp_path):
    reason = "y" * (NO_ACTION_REASON_MAX_CHARS + 1)
    for res in (_agentic(tmp_path / "a", _synthetic_note(reason), "2026-11-27"),
                _constrained(tmp_path / "c", _synthetic_note(reason), "2026-11-27")):
        assert res.note is None                           # never a trimmed note
        assert res.status.startswith("invalid:") and "no_action_reason" in res.status
        assert str(NO_ACTION_REASON_MAX_CHARS) in res.status
        assert pathlib.Path(res.raw_path).exists()        # the reply is archived either way


def test_the_bound_is_two_thousand_characters_as_a_number(tmp_path):
    """T-419 round 3: every other test here is written relative to the constant, so the
    constant raised to 20,000 passed them all (the review's mutant M43). The bound is a
    number that was chosen — 2000 — and it is pinned as one, at the constant and through
    both analyst services."""
    assert NO_ACTION_REASON_MAX_CHARS == 2000
    kept = _agentic(tmp_path / "k", _synthetic_note("y" * 2000), "2026-11-27")
    assert kept.status == "ok" and len(kept.note["no_action_reason"]) == 2000
    for res in (_agentic(tmp_path / "a", _synthetic_note("y" * 2001), "2026-11-27"),
                _constrained(tmp_path / "c", _synthetic_note("y" * 2001), "2026-11-27"),
                _agentic(tmp_path / "b", _synthetic_note("y" * 20000), "2026-11-27")):
        assert res.note is None and "no_action_reason" in res.status


@pytest.mark.parametrize("n,ok", [(300, True), (301, True), (461, True),
                                  (NO_ACTION_REASON_MAX_CHARS, True),
                                  (NO_ACTION_REASON_MAX_CHARS + 1, False)])
def test_the_schema_bound(n, ok):
    payload = json.loads(_synthetic_note("z" * n))
    payload["provenance"] = {"model_id_requested": "m", "model_id_served": "m",
                             "prompt_version": "daily/v4", "prompt_sha256": "a" * 64,
                             "input_bundle_sha256": "b" * 64}
    payload["usage"] = {"input_tokens": 1, "output_tokens": 1, "cost_usd": 0.0}
    note, why = validate_note(payload)
    assert (note is not None) is ok, why
    if ok:
        assert note.no_action_reason == "z" * n
