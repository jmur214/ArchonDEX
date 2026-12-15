"""T-430 — both daily analyst arms hand their model calls a 4,000-token output cap, MATCHED;
the watchdog and the 8-K event interpreter keep the shared 1,500 governor cap; each analyst raw
reply records the cap handed to its model call.

Why (docs/State/TASK_LEDGER.md, T-430; the user's word 2026-12-03): over 78 cloud days the
constrained arm's reply was cut off at its 1,500 cap on 5 days (each note voided), and the
agentic arm's longest reply (~2,200 tokens) was ~75 % of its 3,000 cap. The model does not see
the cap, so raising it only stops voiding long replies. Equal caps keep output budget out of
the constrained-vs-agentic A/B.

Before T-430 the constrained arm, the watchdog and the event interpreter all handed over the
shared governor's cap (`llm.max_output_tokens`), so raising that key would have raised all
three. The constrained arm now reads its own key (`tiers.daily_constrained`), as the agentic arm
has since T-360 (`tiers.daily_agentic`).

"Handed to the model call" is exact: the live adapter puts that value on the wire as
`max_tokens` unless it is 0 (it then substitutes `tiers.<tier>.max_output_tokens`), and an arm's
own cap is always a positive int.

Locks (each proven by reversion when it was written; the reversions are named per test):
  a. the shipped config: constrained cap == agentic cap == 4000; `llm.max_output_tokens` == 1500;
     `_arm_cap`: absent -> None, a PRESENT value must be a positive int (T-430 review);
  b. the REAL pulse entry point (`run_intel_pulse`) hands each caller its cap — constrained
     4000, agentic 4000, watchdog 1500, event interpreter 1500 — each arm from its OWN key, and
     an absent arm key falls back to the governor's 1500, visibly;
  c. both raw reply files record the cap handed to the model call, as an int; a call the
     governor refuses (kill switch, budget) is never made, in either arm, whatever its own cap;
  d. a malformed PRESENT arm cap is `error:ValueError` for that arm only — no call from it, the
     other arm and the rest of the pulse run;
  e. `llm.kill_switch: true` in shipped-shaped settings stops all four callers.

Zero network, zero real key: every provider and every SEC fetch is a fake; every write lands in
tmp_path. The pulse runs in the production layout: the working directory IS the run's root
(as in the container), whose config/ holds the settings under test beside links to the
checkout's other config entries (prompts etc., read-only).
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import pytest

from intelligence.analyst.analyst_service import _arm_output_cap, run_daily_note
from intelligence.analyst.cost_governor import CostGovernor, GovernorConfig

CHECKOUT = Path(__file__).resolve().parents[1]
SHIPPED_SETTINGS = CHECKOUT / "config" / "llm_settings.json"
SHIPPED = json.loads(SHIPPED_SETTINGS.read_text())
DAY = "2026-12-04"                      # a Friday: a real session day
PORT = {"sleeve": {"SPY": 0.30, "AGG": 0.10, "GLD": 0.05}}
ALLOW = ("SPY", "AGG", "GLD")
CONSTRAINED_PROMPT = "config/prompts/analyst/daily_v4.md"
AGENTIC_PROMPT = "config/prompts/analyst/daily_agentic_v2.md"

ANALYST_CAP = 4000
SHARED_CAP = 1500
# arm -> (its settings key, its status field on IntelPulseResult, its raw file prefix)
ARMS = {"constrained": ("daily_constrained", "analyst", "raw_"),
        "agentic": ("daily_agentic", "agentic", "agentic_raw_")}


def _other(arm: str) -> str:
    return "agentic" if arm == "constrained" else "constrained"


def _empty_panel(*a, **k):
    return pd.DataFrame(columns=["created_at", "symbols", "headline", "content"])


# ══ a. the shipped config, and how an arm's key is read ════════════════════════════════════
def test_a_the_shipped_config_matches_the_arms_at_4000_and_keeps_the_shared_cap_at_1500():
    """Reversions caught: `tiers.daily_constrained` back to 1500; `tiers.daily_agentic` back to
    3000; `llm.max_output_tokens` raised to 4000 (the tempting one-key fix that would also raise
    the watchdog and the event interpreter)."""
    s = json.loads(SHIPPED_SETTINGS.read_text())
    constrained = s["tiers"]["daily_constrained"]["max_output_tokens"]
    agentic = s["tiers"]["daily_agentic"]["max_output_tokens"]
    assert constrained == agentic == ANALYST_CAP, (constrained, agentic)
    assert type(constrained) is int and type(agentic) is int
    assert s["llm"]["max_output_tokens"] == SHARED_CAP
    # each arm's key carries its reason, like every other block in the file
    assert "T-430" in s["tiers"]["daily_constrained"]["_doc"]
    assert "T-430" in s["tiers"]["daily_agentic"]["_doc"]


def test_a_the_pulse_reads_each_arm_from_its_own_key():
    """The keys the pulse reads are the keys the config carries — a renamed key would leave
    an arm on the shared 1500 cap with nothing failing but this."""
    import paper_trader.intel_pulse as ip
    assert ip.CONSTRAINED_CAP_TIER == ARMS["constrained"][0]
    assert ip.AGENTIC_CAP_TIER == ARMS["agentic"][0]
    assert ip._arm_cap(SHIPPED, ip.CONSTRAINED_CAP_TIER) == ANALYST_CAP
    assert ip._arm_cap(SHIPPED, ip.AGENTIC_CAP_TIER) == ANALYST_CAP
    assert ip.DAILY_MAX_OUTPUT_TOKENS == SHARED_CAP     # the governor's no-settings fallback


# the present-but-malformed values the T-430 review drove through the real pulse
BAD_VALUES = [-1, 0, True, "4000", 4000.9, None, "abc"]
BAD_IDS = ["minus_one", "zero", "true", "str_4000", "float_4000_9", "null", "abc"]


def test_a_arm_cap_ABSENT_is_None():
    """No settings, no `tiers`, no block, no key: None — the arm then hands over the governor's
    cap. Reversions caught: `_arm_cap(None, ...)` raising (the parent's `settings.get`, the
    review's R7); an absent key raising KeyError (R6)."""
    from paper_trader.intel_pulse import _arm_cap
    key = "daily_constrained"
    assert _arm_cap(None, key) is None
    assert _arm_cap({}, key) is None
    assert _arm_cap({"tiers": {}}, key) is None
    assert _arm_cap({"tiers": {key: {}}}, key) is None
    assert _arm_cap({"tiers": {key: {"_doc": "no cap here"}}}, key) is None
    assert _arm_cap({"tiers": {key: {"max_output_tokens": 2500}}}, key) == 2500


@pytest.mark.parametrize("value", BAD_VALUES, ids=BAD_IDS)
def test_a_arm_cap_PRESENT_must_be_a_positive_int_or_it_raises_naming_the_key(value):
    """Reversions caught: `int(...) or None` (-1 / true / "4000" / 4000.9 silently accepted or
    turned into a 1500 fallback — the review's finding); a swallowed error (R12)."""
    from paper_trader.intel_pulse import _arm_cap
    for key in ("daily_constrained", "daily_agentic"):
        with pytest.raises(ValueError, match=f"tiers\\.{key}\\.max_output_tokens"):
            _arm_cap({"tiers": {key: {"max_output_tokens": value}}}, key)


@pytest.mark.parametrize("settings", [
    {"tiers": {"daily_agentic": None}}, {"tiers": {"daily_agentic": [4000]}},
    {"tiers": None}, {"tiers": [1]}, [1, 2]], ids=["block_null", "block_list", "tiers_null",
                                                   "tiers_list", "settings_list"])
def test_a_a_present_tiers_or_block_that_is_not_an_object_raises(settings):
    from paper_trader.intel_pulse import _arm_cap
    with pytest.raises(ValueError, match="tiers\\.daily_agentic\\.max_output_tokens"):
        _arm_cap(settings, "daily_agentic")


# ══ the REAL pulse, driven with fake model callables ═══════════════════════════════════════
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


def _drive_pulse(tmp_path: Path, monkeypatch, settings: Optional[Any] = SHIPPED
                 ) -> Tuple[Any, List[Tuple[str, int]], Path]:
    """`run_intel_pulse` as the daily run calls it, in the production layout: the working
    directory IS the run's root, so `load_settings()` (the arms' caps) and the governor
    (`llm` block) read the SAME settings file. ``settings`` is written there as JSON; None
    leaves no settings file at all. Returns (result, [(caller, cap handed)], root)."""
    import intelligence.analyst.anthropic_adapter as aa
    import intelligence.event_call.eightk_body as eb
    import paper_trader.intel_pulse as ip

    root = tmp_path / "root"
    (root / "config").mkdir(parents=True)
    for entry in (CHECKOUT / "config").iterdir():          # prompts etc., read-only links
        if entry.name != "llm_settings.json":
            os.symlink(entry, root / "config" / entry.name)
    if settings is not None:
        (root / "config" / "llm_settings.json").write_text(json.dumps(settings))
    alt = root / "data" / "macro_data" / "alt"
    alt.mkdir(parents=True)
    pd.DataFrame([{"ticker": "ACME", "cik": CIK, "accession": ACC, "filing_date": DAY,
                   "acceptance_dt": f"{DAY}T12:00:00.000Z", "items": "2.02,9.01",
                   "primary_document": MAIN}]).to_parquet(alt / "edgar_8k_items.parquet")
    monkeypatch.chdir(root)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-FAKE")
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


def _by_caller(seen: List[Tuple[str, int]]) -> Dict[str, List[int]]:
    out: Dict[str, List[int]] = {}
    for caller, cap in seen:
        out.setdefault(caller, []).append(cap)
    return out


def _raw(root: Path, arm: str) -> Optional[dict]:
    p = root / "data" / "intel" / "llm_raw" / f"{ARMS[arm][2]}{DAY}.json"
    return json.loads(p.read_text()) if p.exists() else None


def _with_cap(**caps: Any) -> dict:
    """Shipped-shaped settings with the given arm caps (``constrained=``/``agentic=``)."""
    s = copy.deepcopy(SHIPPED)
    for arm, value in caps.items():
        s["tiers"][ARMS[arm][0]]["max_output_tokens"] = value
    return s


# ══ b. the REAL pulse hands each caller its cap ════════════════════════════════════════════
def test_b_the_real_pulse_hands_each_caller_its_cap(tmp_path, monkeypatch):
    """Constrained 4000, agentic 4000, watchdog 1500, event interpreter 1500 — read from the
    shipped config through the real entry point. Reversions caught: the pulse not passing the
    constrained arm's cap (constrained 1500); `llm.max_output_tokens` raised to 4000 in the
    shipped config (watchdog and event 4000); the agentic arm reading the constrained key while
    the constrained key reads 1500, i.e. any de-matching."""
    res, seen, _ = _drive_pulse(tmp_path, monkeypatch)
    by_caller = _by_caller(seen)
    assert set(by_caller) == {"constrained", "agentic", "watchdog", "event"}, (seen, res)
    assert by_caller["constrained"] == [ANALYST_CAP]
    assert by_caller["agentic"] == [ANALYST_CAP]
    assert by_caller["watchdog"] == [SHARED_CAP]
    assert by_caller["event"] and set(by_caller["event"]) == {SHARED_CAP}, by_caller["event"]
    assert res.event.get("n_called", 0) >= 1, res.event


def test_b_each_arm_hands_over_its_OWN_key_when_the_values_differ(tmp_path, monkeypatch):
    """With the two keys at DIFFERENT values each arm must hand over its own — equal shipped
    values cannot tell a swap apart. Reversions caught: the constrained arm reading the agentic
    key (the review's R1); the two keys swapped at the call sites (R2)."""
    res, seen, root = _drive_pulse(tmp_path, monkeypatch, _with_cap(constrained=2500,
                                                                     agentic=3500))
    by_caller = _by_caller(seen)
    assert by_caller["constrained"] == [2500] and by_caller["agentic"] == [3500], by_caller
    assert by_caller["watchdog"] == [SHARED_CAP] and set(by_caller["event"]) == {SHARED_CAP}
    assert _raw(root, "constrained")["max_output_tokens"] == 2500
    assert _raw(root, "agentic")["max_output_tokens"] == 3500


@pytest.mark.parametrize("arm", ["constrained", "agentic"])
@pytest.mark.parametrize("absent", ["block", "key"])
def test_b_an_absent_arm_key_falls_back_to_the_governors_cap_VISIBLY(
        tmp_path, monkeypatch, arm, absent):
    """An arm with no cap of its own (its block or its key absent) hands over the governor's
    1500, runs normally, and its raw file records 1500 — the fallback is on the record. The
    other arm keeps 4000. Reversions caught: an absent key raising instead (the review's R6);
    the raw field written from the arm's setting rather than the cap handed over."""
    s = copy.deepcopy(SHIPPED)
    if absent == "block":
        s["tiers"].pop(ARMS[arm][0])
    else:
        s["tiers"][ARMS[arm][0]].pop("max_output_tokens")
    res, seen, root = _drive_pulse(tmp_path, monkeypatch, s)
    by_caller = _by_caller(seen)
    assert by_caller[arm] == [SHARED_CAP] and by_caller[_other(arm)] == [ANALYST_CAP], by_caller
    assert not getattr(res, ARMS[arm][1])["status"].startswith("error"), res
    raw = _raw(root, arm)
    assert raw["max_output_tokens"] == SHARED_CAP and type(raw["max_output_tokens"]) is int


def test_b_with_no_settings_file_every_caller_hands_over_the_governors_fallback(
        tmp_path, monkeypatch):
    """No settings file at all (the production layout: the working directory is the root):
    `load_settings()` fails, `_arm_cap(None, ...)` is None, and every caller hands over the
    governor's no-settings fallback, DAILY_MAX_OUTPUT_TOKENS (1500); the arms' raw files say so.
    (With a real key the adapter would then raise before any step — see run_intel_pulse's
    docstring; the fake adapters here let the steps run.) Reversion caught: `_arm_cap(None,
    ...)` raising (R7): both arms would read error:AttributeError."""
    res, seen, root = _drive_pulse(tmp_path, monkeypatch, settings=None)
    by_caller = _by_caller(seen)
    assert set(by_caller) == {"constrained", "agentic", "watchdog", "event"}, (seen, res)
    assert all(set(caps) == {SHARED_CAP} for caps in by_caller.values()), by_caller
    assert _raw(root, "constrained")["max_output_tokens"] == SHARED_CAP
    assert _raw(root, "agentic")["max_output_tokens"] == SHARED_CAP


# ══ c. both raw files record the cap handed to the model call ══════════════════════════════
def test_c_through_the_pulse_each_raw_file_records_the_cap_handed_to_its_call(
        tmp_path, monkeypatch):
    """The first cloud artifact that proves the change: `raw_<date>.json` and
    `agentic_raw_<date>.json` carry `max_output_tokens` equal to what the model call was handed,
    as an int. Reversions caught: the field dropped from either writer; the field written from
    the governor's cap instead of the cap handed over (reads 1500); a float 4000.0 (passes
    `==`, the review's R9)."""
    _, seen, root = _drive_pulse(tmp_path, monkeypatch)
    constrained, agentic = _raw(root, "constrained"), _raw(root, "agentic")
    handed = dict(seen)
    assert constrained["max_output_tokens"] == handed["constrained"] == ANALYST_CAP
    assert agentic["max_output_tokens"] == handed["agentic"] == ANALYST_CAP
    assert type(constrained["max_output_tokens"]) is int
    assert type(agentic["max_output_tokens"]) is int
    # additive: the fields readers already use are still there
    for raw in (constrained, agentic):
        assert {"as_of", "response", "model_id_served", "stop_reason",
                "input_bundle_sha256"} <= set(raw)


def _constrained(tmp_path: Path, *, gov: GovernorConfig, arm_cap: Optional[int]):
    handed: List[int] = []

    def model_call(prompt, bundle_json, max_output_tokens):
        handed.append(max_output_tokens)
        return {"text": "not json", "model_id_served": "fake-model", "stop_reason": "end_turn",
                "usage": {"input_tokens": 1, "output_tokens": 1, "cost_usd": 0.0}}

    r = run_daily_note(
        DAY, portfolios=PORT, allowlist=ALLOW, prompt_path=CONSTRAINED_PROMPT,
        model_call=model_call, governor=CostGovernor(gov, str(tmp_path / "spend.jsonl")),
        model_id_requested="fake-model", prompt_version="daily/v4", projected_cost_usd=0.05,
        raw_dir=str(tmp_path / "raw"), load_panel=_empty_panel, now_iso=f"{DAY}T09:45:00",
        max_output_tokens=arm_cap)
    return r, handed, (json.loads(Path(r.raw_path).read_text()) if r.raw_path else None)


def _agentic(tmp_path: Path, *, gov: GovernorConfig, arm_cap: Optional[int]):
    from intelligence.analyst.agentic_tools import AgenticTools
    from intelligence.analyst.analyst_agentic import run_agentic_note
    handed: List[int] = []

    def agentic_call(prompt, bundle_json, max_output_tokens, tools, execute, max_calls):
        handed.append(max_output_tokens)
        return {"text": "not json", "model_id_served": "fake-model", "stop_reason": "end_turn",
                "n_tool_calls": 0, "stopped": "end_turn",
                "usage": {"input_tokens": 1, "output_tokens": 1, "cost_usd": 0.0}}

    r = run_agentic_note(
        DAY, portfolios=PORT, allowlist=ALLOW, prompt_path=AGENTIC_PROMPT,
        agentic_call=agentic_call, tools=AgenticTools(readers={}),
        governor=CostGovernor(gov, str(tmp_path / "spend_ag.jsonl")),
        model_id_requested="fake-model", prompt_version="daily_agentic/v2",
        projected_cost_usd=0.20, raw_dir=str(tmp_path / "raw_ag"), load_panel=_empty_panel,
        now_iso=f"{DAY}T09:45:00", max_output_tokens=arm_cap)
    return r, handed, (json.loads(Path(r.raw_path).read_text()) if r.raw_path else None)


RUN_ARM = {"constrained": _constrained, "agentic": _agentic}


@pytest.mark.parametrize("governor_cap,arm_cap,expected", [
    (1500, 4000, 4000),     # the arm's cap raises the governor's (T-430's shipped case)
    (1500, None, 1500),     # no cap of its own: the governor's, and the file says so
    (1500, 1000, 1500),     # never LOWER the governor's cost cap
    (1500, 0, 1500),
], ids=["raise", "none", "never_lower", "zero"])
def test_c_each_arm_hands_over_the_one_rule_and_records_what_it_handed(
        tmp_path, governor_cap, arm_cap, expected):
    """Both arms apply ONE rule (`_arm_output_cap`) and record its result, as an int.
    Reversions caught: the constrained arm handing over the governor's cap regardless (raise →
    1500); either arm taking the arm's cap unconditionally (never_lower → 1000, zero → 0)."""
    assert _arm_output_cap(governor_cap, arm_cap) == expected
    for arm, run in RUN_ARM.items():
        r, handed, raw = run(tmp_path / arm, gov=GovernorConfig(max_output_tokens=governor_cap),
                             arm_cap=arm_cap)
        assert handed == [expected], (arm, handed)
        assert raw["max_output_tokens"] == expected and type(raw["max_output_tokens"]) is int


@pytest.mark.parametrize("arm", ["constrained", "agentic"])
@pytest.mark.parametrize("refusal,gov", [
    ("skipped:kill_switch", GovernorConfig(kill_switch=True)),
    ("skipped:budget_breach", GovernorConfig(monthly_budget_usd=0.01)),
], ids=["kill_switch", "budget_breach"])
def test_c_a_refused_call_writes_no_raw_file_and_hands_no_cap(tmp_path, arm, refusal, gov):
    """BOTH arms, each carrying its own 4000 cap (the production configuration): the kill
    switch and a budget breach refuse the call BEFORE any cap is chosen — no model call, no raw
    file, the refusal status. Reversions caught: the agentic arm (or the constrained arm)
    skipping the governor whenever it carries its own cap (the review's R10 / R11)."""
    r, handed, raw = RUN_ARM[arm](tmp_path, gov=gov, arm_cap=ANALYST_CAP)
    assert r.status.startswith(refusal), (arm, r.status)
    assert r.note is None and r.raw_path is None and raw is None and handed == []
    assert not (tmp_path / "raw").exists() and not (tmp_path / "raw_ag").exists()


# ══ d. a malformed PRESENT arm cap is an error for that arm only ═══════════════════════════
@pytest.mark.parametrize("arm", ["constrained", "agentic"])
@pytest.mark.parametrize("value", BAD_VALUES + ["__BLOCK_NULL__"], ids=BAD_IDS + ["block_null"])
def test_d_a_malformed_arm_cap_is_that_arms_error_and_the_pulse_runs_on(
        tmp_path, monkeypatch, arm, value):
    """Driven through the real pulse, each bad value in each arm's key: that arm reads
    `error:ValueError`, makes no model call and writes no raw file; the OTHER arm still hands
    over 4000; the watchdog and the event interpreter still run at 1500 (the pulse completes).
    Reversions caught: the pre-review `int(...) or None` (-1 / true / 0 / null silently fall
    back to 1500 — the arms de-match under a normal status; "4000" / 4000.9 accepted); a
    swallowed error (R12)."""
    s = copy.deepcopy(SHIPPED)
    if value == "__BLOCK_NULL__":
        s["tiers"][ARMS[arm][0]] = None
    else:
        s["tiers"][ARMS[arm][0]]["max_output_tokens"] = value
    res, seen, root = _drive_pulse(tmp_path, monkeypatch, s)
    by_caller = _by_caller(seen)
    assert getattr(res, ARMS[arm][1])["status"] == "error:ValueError", res
    assert arm not in by_caller and _raw(root, arm) is None, by_caller
    other = _other(arm)
    assert by_caller.get(other) == [ANALYST_CAP], by_caller
    assert not getattr(res, ARMS[other][1])["status"].startswith("error"), res
    assert by_caller.get("watchdog") == [SHARED_CAP], by_caller
    assert set(by_caller.get("event", [])) == {SHARED_CAP}, by_caller


# ══ e. the kill switch stops all four callers ══════════════════════════════════════════════
def test_e_the_kill_switch_in_shipped_shaped_settings_stops_all_four_callers(
        tmp_path, monkeypatch):
    """`llm.kill_switch: true` with both arms' own caps present: zero model calls from the
    constrained arm, the agentic arm, the watchdog and the event interpreter. Reversion caught:
    the agentic arm skipping the governor whenever it carries its own cap (the review's R10)."""
    s = copy.deepcopy(SHIPPED)
    s["llm"]["kill_switch"] = True
    res, seen, root = _drive_pulse(tmp_path, monkeypatch, s)
    assert seen == [], seen
    assert res.analyst["status"] == res.agentic["status"] == res.watchdog["status"] \
        == "skipped:kill_switch", res
    assert res.event.get("n_called", 0) == 0, res.event
    assert _raw(root, "constrained") is None and _raw(root, "agentic") is None
