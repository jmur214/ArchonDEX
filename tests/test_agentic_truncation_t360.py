# tests/test_agentic_truncation_t360.py
"""T-360 — the agentic coverage collapse: the note was TRUNCATED, not malformed.

Measured from the live raw archives (`data/intel/llm_raw/agentic_raw_*.json`)
before anything was changed:

    date      preamble   json part   braces balanced   note written
    09-15        880       3524           yes              YES
    09-16       2869       2177            no              no
    09-17       2587       2460            no              no
    09-18       2664       2251            no              no

The tool loop COMPLETED every time (5-7 calls). What changed is that the arm's
prose preamble before the JSON roughly TRIPLED, and the 1500-token output cap
then cut the note mid-value — `…"probability":` and nothing after. Coverage went
84.4% → 33.3% while the constrained arm, which emits the note and nothing else,
stayed at 100%.

So this is not the fail-loud principle misfiring and not a tool-contract fault:
fail-loud did exactly its job, on a note that really was unusable. The defect is
the OUTPUT BUDGET, plus a diagnostic channel that hid it — the API's real
`stop_reason` was never recorded, so a max_tokens truncation was filed as
`end_turn` and reported as `invalid:not_json` for four sessions.
"""
from __future__ import annotations

import json

import pytest

from intelligence.analyst.analyst_service import _loads_lenient

# The measured shapes. Prose preamble, then the note — complete vs cut.
_GOOD = ('Good context from Sep 15-17. The tape shows several things.\n\n'
         '```json\n{"schema_version": "daily_agentic/v2", "as_of": "2026-09-15",'
         ' "hypothetical_actions": [{"account": "shadow", "symbol": "SPY",'
         ' "set_weight": 0.025}]}\n```')
_TRUNCATED = ('Good context from Sep 15-17. The tape shows several things.\n\n'
              '{"schema_version": "daily_agentic/v2", "as_of": "2026-09-18",'
              ' "predictions": [{"statement": "SPY outperforms AGG.",'
              ' "probability":')


def test_the_parser_handles_a_prose_preamble_which_is_NOT_the_defect():
    """09-15 succeeded WITH a preamble, so the preamble alone never broke it —
    ruling that out is what pointed at the budget."""
    obj = _loads_lenient(_GOOD)
    assert obj["as_of"] == "2026-09-15"


def test_a_truncated_note_cannot_be_parsed_which_is_the_defect():
    with pytest.raises(Exception):
        _loads_lenient(_TRUNCATED)


def test_truncation_is_DETECTABLE_by_unbalanced_braces():
    """The signal the fix keys on — no guessing required."""
    assert _TRUNCATED.count("{") > _TRUNCATED.count("}")
    assert _GOOD.count("{") == _GOOD.count("}")


def test_the_agentic_cap_is_SEPARATE_from_the_control_arms():
    """T-360: the agentic cap lives in its OWN key so that fix could not touch the
    CONTROL arm mid-experiment (raising the shared cap would have changed both).

    UPDATED ON PURPOSE by T-430 (the user's word, 2026-12-03): the control arm now
    has its own key too (`tiers.daily_constrained`), and the two are set EQUAL
    (4000), so output budget is not a difference between the arms. The keys stay
    separate — each arm's cap is still its own — and the SHARED caps the watchdog
    and the event interpreter send (`llm.max_output_tokens`, and the adapter's
    `tiers.daily` fallback) stay at 1500. This lock used to read "the control
    arm's output budget must not move" against `tiers.daily`, a key the control
    arm never sent (it sent the governor's `llm.max_output_tokens`); it now pins
    the keys each caller actually reads. tests/test_t430_analyst_output_cap.py
    drives the real pulse to prove which cap each caller is handed."""
    s = json.load(open("config/llm_settings.json"))
    assert "daily_agentic" in s["tiers"] and "daily_constrained" in s["tiers"]
    assert (s["tiers"]["daily_agentic"]["max_output_tokens"]
            == s["tiers"]["daily_constrained"]["max_output_tokens"] == 4000), (
        "T-430: the two arms' caps are matched")
    assert s["llm"]["max_output_tokens"] == 1500, (
        "the watchdog and the event interpreter keep the shared cap")
    assert s["tiers"]["daily"]["max_output_tokens"] == 1500
    assert s["tiers"]["daily_agentic"]["model_id"] == s["tiers"]["daily"]["model_id"] \
        if "model_id" in s["tiers"]["daily_agentic"] else True


@pytest.mark.parametrize("arm_cap,expected", [(3000, 3000), (1000, 1500), (None, 1500)],
                         ids=["raise", "never_lower", "none"])
def test_the_override_can_RAISE_the_cap_but_never_LOWER_the_governors(
        tmp_path, arm_cap, expected):
    """The governor's cap is a COST control; this is a truncation fix. It may
    only raise the ceiling, or a config typo becomes a budget bypass.

    UPDATED ON PURPOSE by T-430: this was a text match on run_agentic_note's
    source (`max(int(decision.max_output_tokens)`); T-430 moved the rule into
    ONE shared function (`analyst_service._arm_output_cap`) that both arms call,
    so the lock is now behavioural — the REAL agentic arm, a governor cap of 1500,
    and the cap the fake model is actually handed."""
    import datetime as dt

    import pandas as pd

    from intelligence.analyst.agentic_tools import AgenticTools
    from intelligence.analyst.analyst_agentic import run_agentic_note
    from intelligence.analyst.cost_governor import CostGovernor, GovernorConfig

    handed = []

    def agentic_call(prompt, bundle_json, max_tokens, tools, execute, max_calls):
        handed.append(max_tokens)
        return {"text": _GOOD, "model_id_served": "fake-model", "stop_reason": "end_turn",
                "n_tool_calls": 0, "stopped": "end_turn",
                "usage": {"input_tokens": 1, "output_tokens": 1, "cost_usd": 0.0}}

    run_agentic_note(
        dt.date(2026, 9, 18), portfolios={"sleeve": {"SPY": 0.30}}, allowlist=("SPY",),
        prompt_path="config/prompts/analyst/daily_agentic_v2.md",
        agentic_call=agentic_call, tools=AgenticTools(readers={}),
        governor=CostGovernor(GovernorConfig(max_output_tokens=1500),
                              str(tmp_path / "spend.jsonl")),
        model_id_requested="fake-model", prompt_version="daily_agentic/v2",
        projected_cost_usd=0.02, raw_dir=str(tmp_path / "raw"),
        load_panel=lambda *a, **k: pd.DataFrame(
            columns=["created_at", "symbols", "headline", "content"]),
        now_iso="2026-09-18T16:30:00", max_output_tokens=arm_cap)
    assert handed == [expected]


def _run_agentic(tmp_path, text, stop_reason):
    """The REAL agentic entrypoint with a fake tool-loop reply (no network, no key)."""
    import datetime as dt

    import pandas as pd

    from intelligence.analyst.agentic_tools import AgenticTools
    from intelligence.analyst.analyst_agentic import run_agentic_note
    from intelligence.analyst.cost_governor import CostGovernor, GovernorConfig

    def agentic_call(prompt, bundle_json, max_tokens, tools, execute, max_calls):
        return {"text": text, "model_id_served": "fake-model", "stop_reason": stop_reason,
                "n_tool_calls": 5, "stopped": "end_turn",
                "usage": {"input_tokens": 1, "output_tokens": 1, "cost_usd": 0.0}}

    return run_agentic_note(
        dt.date(2026, 9, 18), portfolios={"sleeve": {"SPY": 0.30, "AGG": 0.10}},
        allowlist=("SPY", "AGG"), prompt_path="config/prompts/analyst/daily_agentic_v2.md",
        agentic_call=agentic_call, tools=AgenticTools(readers={}),
        governor=CostGovernor(GovernorConfig(), str(tmp_path / "spend.jsonl")),
        model_id_requested="fake-model", prompt_version="daily_agentic/v2",
        projected_cost_usd=0.02, raw_dir=str(tmp_path / "raw"),
        load_panel=lambda *a, **k: pd.DataFrame(
            columns=["created_at", "symbols", "headline", "content"]),
        now_iso="2026-09-18T16:30:00")


def test_truncation_reports_itself_as_TRUNCATED_not_as_not_json(tmp_path):
    """A truncated note and a malformed one need opposite fixes. Filing both as
    `not_json` is what sent four sessions of diagnosis nowhere.

    T-429: a BEHAVIOURAL lock (it was a text match on the source, which a comment
    satisfied while the label itself read not_json). The real arm is driven with the
    measured 09-18 cut and with a cap-cut preamble, and its raw file must carry the
    API's stop_reason. The rule's full table across every caller is locked in
    tests/test_t429_truncation_label_all_callers.py."""
    import json
    from pathlib import Path

    # the brace half: the measured 09-18 cut, whatever the API said
    r = _run_agentic(tmp_path / "a", _TRUNCATED, None)
    assert r.note is None and r.status == "invalid:truncated"
    # the stop_reason half: balanced (no JSON yet) but the API says it hit the cap
    r = _run_agentic(tmp_path / "b", "Good context from Sep 15-17. The tape", "max_tokens")
    assert r.note is None and r.status == "invalid:truncated"
    assert json.loads(Path(r.raw_path).read_text())["stop_reason"] == "max_tokens"
    # a complete but malformed reply is still not_json
    r = _run_agentic(tmp_path / "c", "{'single': 'quoted'}", "end_turn")
    assert r.note is None and r.status == "invalid:not_json"


def test_the_adapter_records_the_APIs_OWN_stop_reason():
    """`stopped` is our loop's verdict and only ever says 'max_calls'. Without
    the API's stop_reason a max_tokens cut files itself as a normal end_turn —
    the record claiming the call finished when it had been severed mid-JSON."""
    import inspect

    import intelligence.analyst.anthropic_adapter as ad
    src = inspect.getsource(ad)
    assert src.count('"stop_reason": d') + src.count('"stop_reason": data') >= 2
