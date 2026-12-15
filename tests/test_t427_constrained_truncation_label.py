"""T-427 — the constrained analyst names a reply CUT OFF at its output cap.

Measured before the fix (docs/State/health_check.md, 2026-12-02): on 3 of 44 days
since 2026-10-14 (10-15 at 4,841 chars, 11-03 at 4,728, 12-02 at 4,882) the
constrained analyst's reply was valid JSON cut off mid-object at the 1,500-token cap
— on 12-02 inside `hypothetical_actions` — and the pulse logged
`analyst=invalid:not_json`. The adapter dropped the API's `stop_reason` and the raw
archive kept only `response`, `model_id_served` and `input_bundle_sha256`, so the
label hid the cause. The agentic arm fixed the same blindness at T-360.

The fix is diagnostic only: the note is still voided either way, the cap, prompt and
validation are unchanged. These locks hold:
  * the adapter returns the API's own `stop_reason`;
  * the raw file records it;
  * a cut-off reply reads `invalid:truncated` (stop_reason "max_tokens" OR more `{`
    than `}` — the agentic arm's rule, and both arms agree on the same inputs);
  * a complete-but-malformed reply still reads `invalid:not_json`;
  * a valid reply is unchanged — including one that ended exactly at max_tokens;
  * the rule counts braces (not brackets), takes only the exact "max_tokens", and a
    None text is a voided note, never an exception;
  * the known mislabels (named beside the rule) are shared by both arms;
  * downstream, `invalid:truncated` is a voided note exactly as `invalid:not_json` was:
    no note file, the stage-2 day is not clean, the note clock misses.
Zero network, zero real key: every provider response is a fake.
"""
from __future__ import annotations

import datetime as dt
import glob
import json
from pathlib import Path

import pandas as pd
import pytest

from intelligence.analyst.analyst_service import _loads_lenient, run_daily_note
from intelligence.analyst.anthropic_adapter import make_model_call
from intelligence.analyst.cost_governor import CostGovernor, GovernorConfig

AS_OF = dt.date(2026, 12, 2)
PORT = {"sleeve": {"SPY": 0.30, "AGG": 0.10, "GLD": 0.05}}
PROMPT = "config/prompts/analyst/daily_v4.md"
MODEL = "claude-haiku-4-5-20251001"
SETTINGS = {
    "api": {"base_url": "https://api.anthropic.com", "messages_path": "/v1/messages",
            "anthropic_version": "2023-06-01", "timeout_seconds": 60},
    "tiers": {"daily": {"model_id": MODEL, "max_output_tokens": 1500,
                        "price_per_mtok_input_usd": 1.0, "price_per_mtok_output_usd": 5.0,
                        "price_per_mtok_cache_write_usd": 1.25,
                        "price_per_mtok_cache_read_usd": 0.1}},
}

# ── fixtures: the measured shape of the 2026-12-02 reply ────────────────────── #
_CUT_AT = 4882          # the archived 12-02 reply's length when the cap cut it
_SENTENCE = ("Breadth narrowed into month-end while rates held their range; the tape "
             "reads as consolidation rather than distribution. ")


def _predictions() -> list[dict]:
    out = []
    for i, (sym, lvl) in enumerate((("SPY", 690.0), ("AGG", 99.5), ("GLD", 380.0),
                                    ("SPY", 700.0), ("GLD", 395.0))):
        out.append({
            "statement": f"{sym} above {lvl} by 2026-12-31 (anchor question {i + 1})",
            "probability": 0.45, "horizon": "4w",
            "resolver": {"type": "price_above", "symbol": sym, "level": lvl,
                         "direction": "above", "by_date": "2026-12-31",
                         "mode": "terminal"}})
    return out


def _actions() -> list[dict]:
    return [
        {"account": "shadow", "symbol": "SPY", "set_weight": 0.05, "target_weight": 0.05,
         "rationale": "hold the core trend exposure"},
        {"account": "shadow", "symbol": "GLD", "set_weight": 0.07, "target_weight": 0.07,
         "rationale": "add to the hedge on real-rate softness"},
    ]


def _note_text(pad: int) -> str:
    assessment = (_SENTENCE * (pad // len(_SENTENCE) + 2))[:pad] if pad else "x"
    return json.dumps({"market_assessment": assessment, "predictions": _predictions(),
                       "hypothetical_actions": _actions()}, indent=2)


def cut_off_reply(n_chars: int = _CUT_AT) -> str:
    """A synthetic reply of the archived 12-02 shape: valid JSON, cut off after
    exactly ``n_chars`` characters, mid-object inside ``hypothetical_actions``
    (inside the second action, just after ``"symbol": "``)."""
    base = _note_text(1)
    cut_in_base = base.index('"symbol": "GLD"', base.index('"hypothetical_actions"')) + 11
    pad = 1 + (n_chars - cut_in_base)
    assert pad > 0, "the fixture's note is too long for the cut point"
    return _note_text(pad)[:n_chars]


CUT_OFF = cut_off_reply()
MALFORMED_COMPLETE = "{'market_assessment': 'single-quoted keys', 'predictions': []}"
VALID = _note_text(200)
# cut inside the TOP-LEVEL object right after the complete predictions list: the
# brackets balance, the braces do not — only a BRACE count sees the cut
BRACKETS_BALANCED = VALID[:VALID.index('"hypothetical_actions"')]
# the known mislabels the rule's comment names (the note is voided either way)
MALFORMED_BRACE_IN_STRING = "{'market_assessment': 'a set { opens here'}"
FENCED_STOPPED_SHORT = '```json\n{"market_assessment": "the model stopped here"'


def test_the_fixture_has_the_measured_shape():
    """4,882 characters, cut off inside an action object inside hypothetical_actions,
    unparseable — and the rule's two signals each see it."""
    assert len(CUT_OFF) == _CUT_AT
    i_actions = CUT_OFF.index('"hypothetical_actions"')
    assert CUT_OFF.rfind("{") > i_actions                  # inside an action object
    assert CUT_OFF.endswith('"symbol": "')
    assert CUT_OFF.count("{") > CUT_OFF.count("}")
    with pytest.raises(Exception):
        _loads_lenient(CUT_OFF)
    assert MALFORMED_COMPLETE.count("{") == MALFORMED_COMPLETE.count("}")
    with pytest.raises(Exception):
        _loads_lenient(MALFORMED_COMPLETE)
    assert json.loads(VALID)["hypothetical_actions"][1]["symbol"] == "GLD"
    assert BRACKETS_BALANCED.count("[") == BRACKETS_BALANCED.count("]")
    assert BRACKETS_BALANCED.count("{") > BRACKETS_BALANCED.count("}")
    with pytest.raises(Exception):
        _loads_lenient(BRACKETS_BALANCED)


# ── the constrained service, with an injected fake model_call ──────────────── #
def _gov(tmp_path) -> CostGovernor:
    return CostGovernor(GovernorConfig(), str(tmp_path / "spend.jsonl"))


def _empty_panel(*a, **k):
    return pd.DataFrame(columns=["created_at", "symbols", "headline", "content"])


def _fake_call(text: str, stop_reason):
    def call(prompt, bundle_json, max_tokens):
        out = {"text": text, "model_id_served": MODEL,
               "usage": {"input_tokens": 9000, "output_tokens": 1500, "cost_usd": 0.0165}}
        if stop_reason is not ...:
            out["stop_reason"] = stop_reason
        return out
    return call


def _run(tmp_path, model_call):
    return run_daily_note(
        AS_OF, portfolios=PORT, allowlist=("SPY", "AGG", "GLD"), prompt_path=PROMPT,
        model_call=model_call, governor=_gov(tmp_path), model_id_requested=MODEL,
        prompt_version="daily/v4", projected_cost_usd=0.02,
        raw_dir=str(tmp_path / "raw"), load_panel=_empty_panel,
        now_iso="2026-12-02T16:30:00")


def _raw(r) -> dict:
    return json.loads(Path(r.raw_path).read_text())


def test_a_cut_off_reply_with_stop_reason_max_tokens_reads_TRUNCATED(tmp_path):
    r = _run(tmp_path, _fake_call(CUT_OFF, "max_tokens"))
    assert r.note is None
    assert r.status == "invalid:truncated"
    raw = _raw(r)
    assert raw["stop_reason"] == "max_tokens"
    assert raw["response"] == CUT_OFF                       # the reply is still archived


def test_a_cut_off_reply_with_NO_stop_reason_still_reads_truncated_by_the_brace_rule(tmp_path):
    """A caller that never carries stop_reason (or an API that omits it): the
    unbalanced braces alone name the truncation."""
    r = _run(tmp_path, _fake_call(CUT_OFF, None))
    assert r.note is None and r.status == "invalid:truncated"
    assert _raw(r)["stop_reason"] is None
    r2 = _run(tmp_path, _fake_call(CUT_OFF, ...))           # key absent entirely
    assert r2.note is None and r2.status == "invalid:truncated"


def test_stop_reason_max_tokens_alone_reads_truncated_even_before_any_brace(tmp_path):
    """The cap can fall before the JSON starts (a prose preamble): balanced braces,
    but the provider says it was cut. The OR's other half."""
    r = _run(tmp_path, _fake_call("Looking at the tape first, the breadth", "max_tokens"))
    assert r.note is None and r.status == "invalid:truncated"


def test_a_complete_but_malformed_reply_still_reads_NOT_JSON(tmp_path):
    r = _run(tmp_path, _fake_call(MALFORMED_COMPLETE, "end_turn"))
    assert r.note is None and r.status == "invalid:not_json"
    assert _raw(r)["stop_reason"] == "end_turn"


def test_a_valid_reply_is_unchanged(tmp_path):
    r = _run(tmp_path, _fake_call(VALID, "end_turn"))
    assert r.status == "ok" and r.note is not None
    assert [a["symbol"] for a in r.note["hypothetical_actions"]] == ["SPY", "GLD"]
    assert _raw(r)["stop_reason"] == "end_turn"


def test_a_complete_valid_reply_that_stopped_at_max_tokens_STAYS_a_valid_note(tmp_path):
    """The label is a diagnosis of a PARSE failure, never a reason to void a note
    that parsed and validated. A reply can end exactly at the cap and be whole."""
    r = _run(tmp_path, _fake_call(VALID, "max_tokens"))
    assert r.status == "ok" and r.note is not None
    assert [a["symbol"] for a in r.note["hypothetical_actions"]] == ["SPY", "GLD"]
    assert _raw(r)["stop_reason"] == "max_tokens"


def test_the_rule_counts_BRACES_not_brackets(tmp_path):
    """Cut inside the top-level object after a complete list: the brackets balance
    and only the brace count names the truncation."""
    r = _run(tmp_path, _fake_call(BRACKETS_BALANCED, None))
    assert r.note is None and r.status == "invalid:truncated"


def test_a_None_text_is_a_voided_note_and_never_raises_out_of_the_service(tmp_path):
    r = _run(tmp_path, _fake_call(None, "end_turn"))
    assert r.note is None and r.status == "invalid:not_json"
    assert _raw(r)["response"] is None and _raw(r)["stop_reason"] == "end_turn"
    r2 = _run(tmp_path, _fake_call(None, "max_tokens"))
    assert r2.note is None and r2.status == "invalid:truncated"


@pytest.mark.parametrize("stop_reason", ["max_tokens_exceeded", "pause_turn", "MAX_TOKENS"])
def test_only_the_exact_stop_reason_max_tokens_counts(tmp_path, stop_reason):
    r = _run(tmp_path, _fake_call(MALFORMED_COMPLETE, stop_reason))
    assert r.note is None and r.status == "invalid:not_json"


# ── the adapter: the API's own stop_reason comes back ─────────────────────── #
class _FakeResp:
    def __init__(self, payload):
        self.status_code = 200
        self._payload = payload
        self.text = json.dumps(payload)

    def json(self):
        return self._payload


class _FakeSession:
    def __init__(self, payload):
        self._payload = payload

    def post(self, url, headers=None, json=None, timeout=None):
        return _FakeResp(self._payload)


def _api_payload(text: str, stop_reason=...):
    p = {"model": MODEL, "content": [{"type": "text", "text": text}],
         "usage": {"input_tokens": 9000, "output_tokens": 1500}}
    if stop_reason is not ...:
        p["stop_reason"] = stop_reason
    return p


def test_the_adapter_returns_the_APIs_stop_reason(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-DUMMY")
    call = make_model_call("daily", settings=SETTINGS,
                           session=_FakeSession(_api_payload(CUT_OFF, "max_tokens")))
    r = call("PROMPT", "{}", 1500)
    assert r["stop_reason"] == "max_tokens"
    assert r["text"] == CUT_OFF
    # an API body without the field reads None, never a guessed value
    call2 = make_model_call("daily", settings=SETTINGS,
                            session=_FakeSession(_api_payload(VALID)))
    assert call2("PROMPT", "{}", 1500)["stop_reason"] is None


def test_end_to_end_adapter_into_service_names_the_truncation(tmp_path, monkeypatch):
    """The production pairing — the REAL adapter (fake transport) feeding the REAL
    service — so a key-name mismatch between writer and reader cannot hide behind
    two separate fakes. The fake reply is balanced (a prose preamble the cap cut),
    so only the carried stop_reason can name it."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-DUMMY")
    call = make_model_call("daily", settings=SETTINGS, session=_FakeSession(
        _api_payload("Looking at the tape first, the breadth", "max_tokens")))
    r = _run(tmp_path, call)
    assert r.note is None and r.status == "invalid:truncated"
    assert _raw(r)["stop_reason"] == "max_tokens"


# ── both arms apply ONE rule ───────────────────────────────────────────────── #
@pytest.mark.parametrize("text,stop_reason,expected", [
    (CUT_OFF, "max_tokens", "invalid:truncated"),
    (CUT_OFF, None, "invalid:truncated"),
    ("Looking at the tape first, the breadth", "max_tokens", "invalid:truncated"),
    (MALFORMED_COMPLETE, "end_turn", "invalid:not_json"),
    (BRACKETS_BALANCED, None, "invalid:truncated"),
    (MALFORMED_COMPLETE, "max_tokens_exceeded", "invalid:not_json"),
    (None, "end_turn", "invalid:not_json"),
    # the KNOWN mislabels named beside the rule — shared, so documented here as
    # behaviour both arms must keep in step (the note is voided either way)
    (MALFORMED_BRACE_IN_STRING, "end_turn", "invalid:truncated"),
    (FENCED_STOPPED_SHORT, "end_turn", "invalid:truncated"),
], ids=["cut_off+max_tokens", "cut_off+no_stop_reason", "preamble+max_tokens",
        "malformed+end_turn", "brackets_balanced+no_stop_reason",
        "malformed+max_tokens_exceeded", "none_text+end_turn",
        "KNOWN_MISLABEL_brace_in_string", "KNOWN_MISLABEL_fenced_stopped_short"])
def test_the_constrained_and_agentic_arms_label_the_same_reply_the_same(
        tmp_path, text, stop_reason, expected):
    """Since T-429 both arms call the ONE shared rule (analyst_service._unparseable_reason);
    this binds the two arms by behaviour so the rule cannot drift between control and
    treatment even if one arm stops calling it. tests/test_t429_truncation_label_all_callers.py
    extends the same binding to every model caller."""
    ag = _run_agentic(tmp_path, text, stop_reason)
    co = _run(tmp_path, _fake_call(text, stop_reason))
    assert co.status == ag.status == expected


def _run_agentic(tmp_path, text, stop_reason):
    from intelligence.analyst.agentic_tools import AgenticTools
    from intelligence.analyst.analyst_agentic import run_agentic_note

    def agentic_call(prompt, bundle_json, max_tokens, tools, execute, max_calls):
        return {"text": text, "model_id_served": MODEL, "stop_reason": stop_reason,
                "usage": {"input_tokens": 1, "output_tokens": 1, "cost_usd": 0.0},
                "n_tool_calls": 0, "stopped": "end_turn"}

    return run_agentic_note(
        AS_OF, portfolios=PORT, allowlist=("SPY", "AGG", "GLD"),
        prompt_path="config/prompts/analyst/daily_agentic_v2.md",
        agentic_call=agentic_call, tools=AgenticTools(readers={}),
        governor=_gov(tmp_path), model_id_requested=MODEL,
        prompt_version="daily_agentic/v2", projected_cost_usd=0.02,
        raw_dir=str(tmp_path / "raw_ag"), load_panel=_empty_panel,
        now_iso="2026-12-02T16:30:00")


def test_KNOWN_MISLABEL_a_complete_object_then_a_cut_fails_at_validation_not_parse(tmp_path):
    """The lenient parser takes the FIRST complete object, so `{}` followed by a cut
    note parses and is refused by the schema — never reaching the truncation rule.
    Voided in both arms; only the label is imprecise."""
    text = "Scratch: {}\n" + CUT_OFF
    co = _run(tmp_path, _fake_call(text, "max_tokens"))
    ag = _run_agentic(tmp_path, text, "max_tokens")
    for r in (co, ag):
        assert r.note is None and r.status.startswith("invalid:")
        assert r.status not in ("invalid:truncated", "invalid:not_json")


# ── downstream: `invalid:truncated` is a VOIDED note, nothing reads it as success ── #
def test_the_pulse_treats_truncated_exactly_as_a_voided_note(tmp_path, monkeypatch):
    """The INTEL line names the cause; no note file is written; the stage-2 day is
    not clean; the analyst note clock MISSES. The same outcome `invalid:not_json`
    always had."""
    import intelligence.event_call.run_forward as rf
    import paper_trader.intel_pulse as ip
    from paper_trader.clock_census import MISS, _analyst_note

    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-FAKE")
    monkeypatch.setattr(ip, "_model_call_or_none",
                        lambda tier, settings: _fake_call(CUT_OFF, "max_tokens"))
    monkeypatch.setattr(rf, "pulse_step",
                        lambda *a, **k: {"status": "ok", "reason": "no_new_docs", "n_ok": 0})
    res = ip.run_intel_pulse("2026-12-02", portfolios={"sleeve": {"SPY": 0.66}},
                             allowlist=["SPY", "AGG", "GLD"], root=str(tmp_path),
                             now_iso="2026-12-02T16:30:00", load_panel=_empty_panel)
    assert res.analyst["status"] == "invalid:truncated"
    assert "analyst=invalid:truncated" in res.summary_line()
    assert res.note_written is None
    assert not glob.glob(str(tmp_path / "data/intel/analyst_notes/*.json"))

    rows = [json.loads(ln) for ln in
            (tmp_path / ip.STAGE2_LEDGER).read_text().splitlines() if ln.strip()]
    day = [r for r in rows if r["as_of"] == "2026-12-02"][-1]
    assert day["analyst_ok"] is False and day["clean"] is False

    clock = _analyst_note(tmp_path, "2026-12-02")
    assert clock.status == MISS and "constrained" in clock.detail
