"""T-430 — both daily analyst arms send a 4,000-token output cap, MATCHED; the watchdog and the
8-K event interpreter keep the shared 1,500 governor cap; each analyst raw reply records the cap
it was sent with.

Why (docs/State/TASK_LEDGER.md, T-430; the user's word 2026-12-03): over 78 cloud days the
constrained arm's reply was cut off at its 1,500 cap on 5 days (each note voided), and the
agentic arm's longest reply (~2,200 tokens) was ~75 % of its 3,000 cap. The model does not see
the cap, so raising it only stops voiding long replies. Equal caps keep output budget out of
the constrained-vs-agentic A/B.

Before T-430 the constrained arm, the watchdog and the event interpreter all sent the shared
governor's cap (`llm.max_output_tokens`), so raising that key would have raised all three. The
constrained arm now reads its own key (`tiers.daily_constrained`), as the agentic arm has since
T-360 (`tiers.daily_agentic`).

Locks (each proven by reversion when it was written; the reversions are named per test):
  a. the shipped config: constrained cap == agentic cap == 4000; `llm.max_output_tokens` == 1500;
  b. the REAL pulse entry point (`run_intel_pulse`) hands each caller its cap — constrained
     4000, agentic 4000, watchdog 1500, event interpreter 1500;
  c. both raw reply files record the cap that was sent (`max_output_tokens`).

Zero network, zero real key: every provider and every SEC fetch is a fake; every write lands in
tmp_path (the run's root is a tmp dir holding a copy of the shipped settings file).
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import pytest

from intelligence.analyst.analyst_service import _arm_output_cap, run_daily_note
from intelligence.analyst.cost_governor import CostGovernor, GovernorConfig

CHECKOUT = Path(__file__).resolve().parents[1]
SHIPPED_SETTINGS = CHECKOUT / "config" / "llm_settings.json"
DAY = "2026-12-04"                      # a Friday: a real session day
PORT = {"sleeve": {"SPY": 0.30, "AGG": 0.10, "GLD": 0.05}}
ALLOW = ("SPY", "AGG", "GLD")
CONSTRAINED_PROMPT = "config/prompts/analyst/daily_v4.md"
AGENTIC_PROMPT = "config/prompts/analyst/daily_agentic_v2.md"

ANALYST_CAP = 4000
SHARED_CAP = 1500


def _empty_panel(*a, **k):
    return pd.DataFrame(columns=["created_at", "symbols", "headline", "content"])


# ══ a. the shipped config ══════════════════════════════════════════════════════════════════
def test_a_the_shipped_config_matches_the_arms_at_4000_and_keeps_the_shared_cap_at_1500():
    """Reversions caught: `tiers.daily_constrained` back to 1500; `tiers.daily_agentic` back to
    3000; `llm.max_output_tokens` raised to 4000 (the tempting one-key fix that would also raise
    the watchdog and the event interpreter)."""
    s = json.loads(SHIPPED_SETTINGS.read_text())
    constrained = s["tiers"]["daily_constrained"]["max_output_tokens"]
    agentic = s["tiers"]["daily_agentic"]["max_output_tokens"]
    assert constrained == agentic == ANALYST_CAP, (constrained, agentic)
    assert s["llm"]["max_output_tokens"] == SHARED_CAP
    # each arm's key carries its reason, like every other block in the file
    assert "T-430" in s["tiers"]["daily_constrained"]["_doc"]
    assert "T-430" in s["tiers"]["daily_agentic"]["_doc"]


def test_a_the_pulse_reads_each_arm_from_its_own_key():
    """The keys the pulse reads are the keys the config carries — a renamed key would leave
    an arm on the shared 1500 cap with nothing failing but this."""
    import paper_trader.intel_pulse as ip
    s = json.loads(SHIPPED_SETTINGS.read_text())
    assert ip.CONSTRAINED_CAP_TIER != ip.AGENTIC_CAP_TIER
    assert ip._arm_cap(s, ip.CONSTRAINED_CAP_TIER) == ANALYST_CAP
    assert ip._arm_cap(s, ip.AGENTIC_CAP_TIER) == ANALYST_CAP
    assert ip.DAILY_MAX_OUTPUT_TOKENS == SHARED_CAP     # the governor's no-settings fallback


# ══ b. the REAL pulse hands each caller its cap ════════════════════════════════════════════
# one allowlisted 8-K filed on DAY, so the event interpreter really calls its model
CIK, ACC, MAIN = 1234, "0000001234-26-000777", "acme-20261204.htm"
IDX = f"{ACC}-index-headers.html"


def _index_block(doc_type: str, seq: int, name: str) -> str:
    """One document of a filing's index-headers page (the escaped SGML EDGAR serves)."""
    return (f"&lt;DOCUMENT&gt;\n&lt;TYPE&gt;{doc_type}\n&lt;SEQUENCE&gt;{seq}\n"
            f"&lt;FILENAME&gt;{name}\n&lt;DESCRIPTION&gt;{doc_type}\n&lt;TEXT&gt;\n"
            f'<a href="{name}">Document - file: {name}</a><br>\n&lt;/DOCUMENT&gt;\n')


INDEX_PAGE = ("<HTML><HEAD><!--\n<SEC-HEADER>x.hdr.sgml\n<TYPE>8-K\n<ITEMS>2.02\n"
              "</SEC-HEADER>\n--></HEAD><BODY><PRE>&lt;SEC-DOCUMENT&gt;x\n"
              + _index_block("8-K", 1, MAIN) + _index_block("EX-99.1", 2, "ex991.htm")
              + "</PRE></BODY></HTML>")


def _html(text: str) -> str:
    return f"<html><body><p>{text}</p></body></html>"


class _FakeSec:
    """``eightk_body._get`` faked by URL suffix — the body and the exhibit fetch never leave
    the process."""

    PAGES = {MAIN: _html("ACME 8-K cover: the release is furnished herewith as Exhibit 99.1."),
             IDX: INDEX_PAGE, "ex991.htm": _html("Revenue rose 18% on the quarter.")}

    def __call__(self, url: str, *, json_: bool = False, session: Any = None):
        assert url.startswith("https://www.sec.gov/Archives/edgar/data/"), url
        for suffix, body in self.PAGES.items():
            if url.endswith("/" + suffix):
                return body
        return None


def _caller(prompt: str) -> str:
    """Which step handed this prompt to the shared single-call model."""
    head = (prompt or "").splitlines()[0] if prompt else ""
    if "version: daily/v" in head:
        return "constrained"
    if head.startswith("event_interpreter/"):
        return "event"
    if "OPS WATCHDOG" in (prompt or "")[:200]:
        return "watchdog"
    return f"unknown:{head[:60]}"


def _drive_pulse(tmp_path: Path, monkeypatch, *, settings_file: Optional[str] = "shipped"
                 ) -> Tuple[Any, List[Tuple[str, int]], Path]:
    """`run_intel_pulse` as the daily run calls it, its root a tmp dir. ``settings_file``:
    "shipped" copies the shipped config into the root (the production layout — the container
    runs with root == the checkout); None leaves the root without one (the governor falls back
    to DAILY_MAX_OUTPUT_TOKENS). Returns (result, [(caller, cap handed)], root)."""
    import intelligence.analyst.anthropic_adapter as aa
    import intelligence.event_call.eightk_body as eb
    import paper_trader.intel_pulse as ip

    monkeypatch.chdir(CHECKOUT)            # prompts and load_settings() resolve here, read-only
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-FAKE")
    root = tmp_path / "root"
    root.mkdir()
    if settings_file == "shipped":
        (root / "config").mkdir()
        shutil.copy(SHIPPED_SETTINGS, root / "config" / "llm_settings.json")
    alt = root / "data" / "macro_data" / "alt"
    alt.mkdir(parents=True)
    pd.DataFrame([{"ticker": "ACME", "cik": CIK, "accession": ACC, "filing_date": DAY,
                   "acceptance_dt": f"{DAY}T12:00:00.000Z", "items": "2.02,9.01",
                   "primary_document": MAIN}]).to_parquet(alt / "edgar_8k_items.parquet")
    monkeypatch.setattr(eb, "_get", _FakeSec())

    seen: List[Tuple[str, int]] = []

    def model_call(prompt: str, bundle_json: str, max_output_tokens: int) -> Dict[str, Any]:
        seen.append((_caller(prompt), max_output_tokens))
        return {"text": "not json", "model_id_served": "fake-model", "stop_reason": "end_turn",
                "usage": {"input_tokens": 1, "output_tokens": 1, "cost_usd": 0.0}}

    def agentic_call(prompt, bundle_json, max_output_tokens, tools, execute, max_calls):
        seen.append(("agentic", max_output_tokens))
        return {"text": "not json", "model_id_served": "fake-model", "stop_reason": "end_turn",
                "n_tool_calls": 0, "stopped": "end_turn",
                "usage": {"input_tokens": 1, "output_tokens": 1, "cost_usd": 0.0}}

    monkeypatch.setattr(ip, "_model_call_or_none", lambda tier, settings: model_call)
    monkeypatch.setattr(ip, "_scan_model_call_or_none", lambda settings: None)
    monkeypatch.setattr(aa, "make_agentic_call", lambda *a, **k: agentic_call)
    res = ip.run_intel_pulse(DAY, portfolios=PORT, allowlist=list(ALLOW), root=str(root),
                             now_iso=f"{DAY}T09:45:00", load_panel=_empty_panel)
    return res, seen, root


def test_b_the_real_pulse_hands_each_caller_its_cap(tmp_path, monkeypatch):
    """Constrained 4000, agentic 4000, watchdog 1500, event interpreter 1500 — read from the
    shipped config through the real entry point. Reversions caught: the pulse not passing the
    constrained arm's cap (constrained 1500); `llm.max_output_tokens` raised to 4000 in the
    shipped config (watchdog and event 4000); the agentic arm reading the constrained key while
    the constrained key reads 1500, i.e. any de-matching."""
    res, seen, _ = _drive_pulse(tmp_path, monkeypatch)
    by_caller: Dict[str, List[int]] = {}
    for caller, cap in seen:
        by_caller.setdefault(caller, []).append(cap)
    assert set(by_caller) == {"constrained", "agentic", "watchdog", "event"}, (seen, res)
    assert by_caller["constrained"] == [ANALYST_CAP]
    assert by_caller["agentic"] == [ANALYST_CAP]
    assert by_caller["watchdog"] == [SHARED_CAP]
    assert by_caller["event"] and set(by_caller["event"]) == {SHARED_CAP}, by_caller["event"]
    assert res.event.get("n_called", 0) >= 1, res.event


def test_b_without_a_settings_file_at_the_root_the_arms_still_send_their_own_caps(
        tmp_path, monkeypatch):
    """The governor falls back to DAILY_MAX_OUTPUT_TOKENS (1500) when the root holds no
    settings file; the arms' caps come from the settings the pulse loads, so they still send
    4000 and the shared callers still send 1500."""
    _, seen, _ = _drive_pulse(tmp_path, monkeypatch, settings_file=None)
    caps = dict((c, cap) for c, cap in seen)
    assert caps["constrained"] == caps["agentic"] == ANALYST_CAP
    assert caps["watchdog"] == caps["event"] == SHARED_CAP


# ══ c. both raw files record the cap that was sent ═════════════════════════════════════════
def test_c_through_the_pulse_each_raw_file_records_the_cap_its_call_was_sent(tmp_path, monkeypatch):
    """The first cloud artifact that proves the change: `raw_<date>.json` and
    `agentic_raw_<date>.json` carry `max_output_tokens` equal to what the model was handed.
    Reversions caught: the field dropped from either writer; the field written from the
    governor's cap instead of the cap sent (reads 1500)."""
    _, seen, root = _drive_pulse(tmp_path, monkeypatch)
    raw_dir = root / "data" / "intel" / "llm_raw"
    constrained = json.loads((raw_dir / f"raw_{DAY}.json").read_text())
    agentic = json.loads((raw_dir / f"agentic_raw_{DAY}.json").read_text())
    sent = dict((c, cap) for c, cap in seen)
    assert constrained["max_output_tokens"] == sent["constrained"] == ANALYST_CAP
    assert agentic["max_output_tokens"] == sent["agentic"] == ANALYST_CAP
    # additive: the fields readers already use are still there
    for raw in (constrained, agentic):
        assert {"as_of", "response", "model_id_served", "stop_reason",
                "input_bundle_sha256"} <= set(raw)


def _constrained(tmp_path: Path, *, governor_cap: int, arm_cap: Optional[int]):
    sent: List[int] = []

    def model_call(prompt, bundle_json, max_output_tokens):
        sent.append(max_output_tokens)
        return {"text": "not json", "model_id_served": "fake-model", "stop_reason": "end_turn",
                "usage": {"input_tokens": 1, "output_tokens": 1, "cost_usd": 0.0}}

    r = run_daily_note(
        DAY, portfolios=PORT, allowlist=ALLOW, prompt_path=CONSTRAINED_PROMPT,
        model_call=model_call,
        governor=CostGovernor(GovernorConfig(max_output_tokens=governor_cap),
                              str(tmp_path / "spend.jsonl")),
        model_id_requested="fake-model", prompt_version="daily/v4", projected_cost_usd=0.02,
        raw_dir=str(tmp_path / "raw"), load_panel=_empty_panel, now_iso=f"{DAY}T09:45:00",
        max_output_tokens=arm_cap)
    return sent, json.loads(Path(r.raw_path).read_text())


def _agentic(tmp_path: Path, *, governor_cap: int, arm_cap: Optional[int]):
    from intelligence.analyst.agentic_tools import AgenticTools
    from intelligence.analyst.analyst_agentic import run_agentic_note
    sent: List[int] = []

    def agentic_call(prompt, bundle_json, max_output_tokens, tools, execute, max_calls):
        sent.append(max_output_tokens)
        return {"text": "not json", "model_id_served": "fake-model", "stop_reason": "end_turn",
                "n_tool_calls": 0, "stopped": "end_turn",
                "usage": {"input_tokens": 1, "output_tokens": 1, "cost_usd": 0.0}}

    r = run_agentic_note(
        DAY, portfolios=PORT, allowlist=ALLOW, prompt_path=AGENTIC_PROMPT,
        agentic_call=agentic_call, tools=AgenticTools(readers={}),
        governor=CostGovernor(GovernorConfig(max_output_tokens=governor_cap),
                              str(tmp_path / "spend_ag.jsonl")),
        model_id_requested="fake-model", prompt_version="daily_agentic/v2",
        projected_cost_usd=0.02, raw_dir=str(tmp_path / "raw_ag"), load_panel=_empty_panel,
        now_iso=f"{DAY}T09:45:00", max_output_tokens=arm_cap)
    return sent, json.loads(Path(r.raw_path).read_text())


@pytest.mark.parametrize("governor_cap,arm_cap,expected", [
    (1500, 4000, 4000),     # the arm's cap raises the governor's (T-430's shipped case)
    (1500, None, 1500),     # no cap of its own: the governor's, and the file says so
    (1500, 1000, 1500),     # never LOWER the governor's cost cap
    (1500, 0, 1500),
], ids=["raise", "none", "never_lower", "zero"])
def test_c_each_arm_sends_the_one_rule_and_records_what_it_sent(
        tmp_path, governor_cap, arm_cap, expected):
    """Both arms apply ONE rule (`_arm_output_cap`) and record its result. Reversions caught:
    the constrained arm sending the governor's cap regardless (raise → 1500); either arm taking
    the arm's cap unconditionally (never_lower → 1000, zero → 0)."""
    assert _arm_output_cap(governor_cap, arm_cap) == expected
    c_sent, c_raw = _constrained(tmp_path, governor_cap=governor_cap, arm_cap=arm_cap)
    a_sent, a_raw = _agentic(tmp_path, governor_cap=governor_cap, arm_cap=arm_cap)
    assert c_sent == [expected] and c_raw["max_output_tokens"] == expected
    assert a_sent == [expected] and a_raw["max_output_tokens"] == expected


def test_c_a_refused_call_writes_no_raw_file_and_hands_no_cap(tmp_path):
    """The kill switch / budget gate runs BEFORE the cap is chosen: a refused call is never
    made, whatever the arm's own cap says."""
    sent: List[int] = []

    def model_call(prompt, bundle_json, max_output_tokens):
        sent.append(max_output_tokens)
        return {"text": "{}", "usage": {}}

    r = run_daily_note(
        DAY, portfolios=PORT, allowlist=ALLOW, prompt_path=CONSTRAINED_PROMPT,
        model_call=model_call,
        governor=CostGovernor(GovernorConfig(kill_switch=True), str(tmp_path / "spend.jsonl")),
        model_id_requested="fake-model", prompt_version="daily/v4", projected_cost_usd=0.02,
        raw_dir=str(tmp_path / "raw"), load_panel=_empty_panel, now_iso=f"{DAY}T09:45:00",
        max_output_tokens=ANALYST_CAP)
    assert r.status == "skipped:kill_switch" and r.raw_path is None and sent == []
    assert not (tmp_path / "raw").exists()
