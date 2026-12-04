"""T-429 — every model caller names a reply CUT OFF at its token cap `truncated`.

T-427 gave the constrained analyst the agentic arm's T-360 rule and left four call sites
with the old behaviour (every parse failure `not_json`, no stop_reason recorded):
the watchdog, the event interpreter (event_interpreter/v3, deployed 2026-12-03), the
blind thesis scan and the seed thesis. Since T-429 all six callers name a parse failure
with ONE shared rule, ``analyst_service._unparseable_reason``:

    truncated  — the provider's stop_reason is exactly "max_tokens", OR the text opens
                 more `{` than it closes;
    not_json   — otherwise.

Each of the four sites also records the provider's stop_reason beside its raw reply.

The fix is diagnostic only: every reply that fails to parse is voided exactly as before,
and a reply that PARSES is never voided by the label — a complete reply can end exactly at
max_tokens and be whole. Token caps, prompts, validation and budgets are unchanged. The
event ledger (event_calls.jsonl) is unchanged: stop_reason is on the RAW row only.

These locks drive each site's REAL entrypoint with a fake provider reply:
  * a cut-off JSON at max_tokens → truncated, stop_reason recorded, voided;
  * a malformed non-JSON at end_turn → not_json, stop_reason recorded, voided;
  * a complete JSON at max_tokens → kept, stop_reason recorded;
  * the REAL adapter (fake transport) feeding each site, so a key-name mismatch between
    the adapter and a reader cannot hide behind two separate fakes;
  * all six callers agree on one table of replies, the rule's known mislabels included;
  * every caller routes through the ONE rule (a sentinel patched into it reaches all six);
  * the event ledger's consumers read the rows the new code writes.
Zero network, zero real key, nothing written under data/: every reply is a fake and every
path is under tmp_path.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple

import pandas as pd
import pytest

from intelligence.analyst import analyst_service
from intelligence.analyst.anthropic_adapter import make_model_call
from intelligence.analyst.cost_governor import CostGovernor, GovernorConfig
from intelligence.event_call import eightk_body as eb
from intelligence.event_call import event_service as es
from intelligence.event_call.eightk_feed import EventDocument
from intelligence.thesis_desk import thesis_scan_runner as R
from intelligence.thesis_desk.thesis_desk import SeedThesis
from intelligence import watchdog as wd

CHECKOUT = Path(__file__).resolve().parents[1]
ABSENT = ...            # a reply dict WITHOUT the stop_reason key at all


def _gov(tmp_path: Path) -> CostGovernor:
    return CostGovernor(GovernorConfig(), str(tmp_path / "spend.jsonl"))


def _reply(text: Any, stop_reason: Any = ABSENT, served: str = "fake-model") -> Callable:
    """A fake provider reply in the ModelCall shape (the adapter's keys)."""
    def call(prompt: str, bundle_json: str, max_tokens: int) -> Dict[str, Any]:
        out = {"text": text, "model_id_served": served,
               "usage": {"input_tokens": 900, "output_tokens": 400, "cost_usd": 0.002}}
        if stop_reason is not ABSENT:
            out["stop_reason"] = stop_reason
        return out
    return call


def _cut_inside(valid: str, anchor: str, extra: int) -> str:
    """``valid`` cut ``extra`` characters past ``anchor`` — mid-object, as a cap cuts."""
    cut = valid[:valid.index(anchor) + extra]
    assert cut.count("{") > cut.count("}"), "the fixture must be cut inside an object"
    with pytest.raises(Exception):
        json.loads(cut)
    return cut


# ── site 1: the watchdog (intelligence/watchdog.py) ─────────────────────────────────────
WD_AS_OF = "2026-12-03"
WD_PROMPT = str(CHECKOUT / "config" / "prompts" / "watchdog" / "watchdog_v1.md")
WD_VALID = json.dumps({"schema_version": "watchdog_report/v1", "as_of": WD_AS_OF,
                       "anomalies": [{"severity": "high",
                                      "what": "the pulse said ok while the row count froze",
                                      "evidence": "altdata.rows_today=61000 status=ok",
                                      "sibling_comparison": "yesterday rows=61000"}],
                       "all_clear": False}, indent=2)
WD_CUT = _cut_inside(WD_VALID, '"evidence"', 14)


def _run_watchdog(tmp_path: Path, model_call: Callable) -> wd.WatchdogResult:
    bundle = wd.build_watchdog_bundle(WD_AS_OF, heartbeats={"altdata": {"status": "ok"}})
    return wd.run_watchdog(
        bundle, model_call=model_call, governor=_gov(tmp_path), prompt_path=WD_PROMPT,
        model_id_requested="fake-model", prompt_version="watchdog/v1",
        projected_cost_usd=0.001, raw_dir=str(tmp_path / "raw"),
        out_dir=str(tmp_path / "out"), log_path=str(tmp_path / "log" / "watchdog.jsonl"),
        now_iso=f"{WD_AS_OF}T18:30:00")


def _wd_raw(r: wd.WatchdogResult) -> dict:
    return json.loads(Path(r.raw_path).read_text())


def _wd_voided(r: wd.WatchdogResult, tmp_path: Path) -> bool:
    return (r.report is None and r.out_path is None
            and not list((tmp_path / "out").glob("watchdog_*.json"))
            and not (tmp_path / "log" / "watchdog.jsonl").exists())


def test_watchdog_a_cut_off_report_at_max_tokens_reads_truncated_and_is_voided(tmp_path):
    r = _run_watchdog(tmp_path, _reply(WD_CUT, "max_tokens"))
    assert r.status == "invalid:truncated"
    assert _wd_voided(r, tmp_path)
    raw = _wd_raw(r)
    assert raw["stop_reason"] == "max_tokens" and raw["response"] == WD_CUT


def test_watchdog_a_malformed_reply_at_end_turn_reads_not_json_and_is_voided(tmp_path):
    r = _run_watchdog(tmp_path, _reply("All looks fine today, nothing to report.", "end_turn"))
    assert r.status == "invalid:not_json"
    assert _wd_voided(r, tmp_path)
    assert _wd_raw(r)["stop_reason"] == "end_turn"


def test_watchdog_a_complete_report_at_max_tokens_is_KEPT(tmp_path):
    r = _run_watchdog(tmp_path, _reply(WD_VALID, "max_tokens"))
    assert r.status == "ok" and r.report is not None
    assert r.report["anomalies"][0]["severity"] == "high"
    assert Path(r.out_path).is_file()
    assert _wd_raw(r)["stop_reason"] == "max_tokens"


def test_watchdog_raw_records_None_when_the_reply_carries_no_stop_reason(tmp_path):
    r = _run_watchdog(tmp_path, _reply(WD_CUT))                  # key absent entirely
    assert r.status == "invalid:truncated"                       # the brace half alone
    assert "stop_reason" in _wd_raw(r) and _wd_raw(r)["stop_reason"] is None


# ── site 2: the event interpreter (intelligence/event_call/event_service.py) ───────────
EV_AS_OF = "2026-11-24"
EV_PROMPT_V3 = str(CHECKOUT / "config" / "prompts" / "event_interpreter" / "v3.txt")
EV_REF = "0000001234-26-000777#2.02"
EV_REPLY = {"event_type": "earnings_result", "materiality": 0.7, "direction": "bullish",
            "rationale": "Results above the prior range.",
            "predictions": [{"statement": "ACME outperforms SPY by more than 0 bps from "
                                          "2026-11-24 to 2026-12-01.", "probability": 0.55,
                             "horizon": "5 trading days",
                             "resolver": {"type": "relative_return", "symbol_a": "ACME",
                                          "symbol_b": "SPY", "start_date": "2026-11-24",
                                          "end_date": "2026-12-01", "op": "gt",
                                          "margin_bps": 0}}]}
EV_VALID = json.dumps(EV_REPLY)
EV_CUT = _cut_inside(EV_VALID, '"resolver"', 22)


def _ev_doc() -> EventDocument:
    """The deployed v3 input: an 8-K main document with its EX-99 exhibit attached."""
    ex = eb.ExhibitRead(eb.EX_READ, "", [eb.ExhibitDoc("e1.htm", "EX-99.1", 2, "PR",
                                                       eb.DOC_READ, 17, 17, False,
                                                       "Revenue rose 18%.")])
    return EventDocument(document_ref=EV_REF, source="8k", symbol="ACME", file_date=EV_AS_OF,
                         item_code="2.02", event_class_hint="results_of_operations",
                         text="ACME 8-K cover: the release is furnished herewith as "
                              "Exhibit 99.1.",
                         meta={"cik": 1234, "accession": "0000001234-26-000777",
                               "primary_document": "acme-20261124.htm"},
                         exhibits=ex)


def _ev_ledger(root: Path) -> Path:
    return root / "data" / "intel" / "event_calls.jsonl"


def _run_event(root: Path, model_call: Callable) -> es.EventCallResult:
    return es.run_event_call(
        _ev_doc(), as_of=EV_AS_OF, prompt_path=EV_PROMPT_V3, model_call=model_call,
        governor=_gov(root), model_id_requested="fake-model",
        prompt_version="event_interpreter/v3", projected_cost_usd=0.01,
        raw_dir=str(root / "data" / "intel" / "llm_raw"), ledger_path=_ev_ledger(root),
        now_iso=f"{EV_AS_OF}T21:00:00")


def _ev_raw(r: es.EventCallResult) -> dict:
    return json.loads(Path(r.raw_path).read_text().splitlines()[-1])


def test_event_a_cut_off_call_at_max_tokens_reads_truncated_and_is_voided(tmp_path):
    r = _run_event(tmp_path, _reply(EV_CUT, "max_tokens"))
    assert r.status == "invalid:truncated"
    assert r.call is None and r.ledger_record is None
    assert not _ev_ledger(tmp_path).exists()                     # nothing reaches the ledger
    raw = _ev_raw(r)
    assert raw["stop_reason"] == "max_tokens" and raw["response"] == EV_CUT
    assert raw["document_ref"] == EV_REF


def test_event_a_malformed_reply_at_end_turn_reads_not_json_and_is_voided(tmp_path):
    r = _run_event(tmp_path, _reply("The filing reports quarterly results.", "end_turn"))
    assert r.status == "invalid:not_json"
    assert r.call is None and not _ev_ledger(tmp_path).exists()
    assert _ev_raw(r)["stop_reason"] == "end_turn"


def test_event_a_complete_call_at_max_tokens_is_KEPT_and_its_ledger_row_is_unchanged(tmp_path):
    """The label never voids a reply that parsed and validated; and stop_reason does not
    enter the scored ledger — the row at max_tokens equals the row at end_turn."""
    r = _run_event(tmp_path / "a", _reply(EV_VALID, "max_tokens"))
    assert r.status == "ok" and r.call is not None
    assert _ev_raw(r)["stop_reason"] == "max_tokens"
    r2 = _run_event(tmp_path / "b", _reply(EV_VALID, "end_turn"))
    assert r2.status == "ok"
    row_a = _ev_ledger(tmp_path / "a").read_text()
    row_b = _ev_ledger(tmp_path / "b").read_text()
    assert row_a == row_b and "stop_reason" not in json.loads(row_a)
    assert "stop_reason" not in json.loads(row_a)["event_call"]


def test_event_raw_records_None_when_the_reply_carries_no_stop_reason(tmp_path):
    r = _run_event(tmp_path, _reply(EV_CUT))
    assert r.status == "invalid:truncated"
    assert "stop_reason" in _ev_raw(r) and _ev_raw(r)["stop_reason"] is None


def test_event_the_daily_line_counts_truncated_as_its_own_cause():
    """run_forward's per-cause count (the EVENT-FEED line) names the new label."""
    from intelligence.event_call.run_forward import reason_counts
    assert reason_counts(["invalid:truncated", "invalid:truncated", "invalid:not_json", "ok"],
                         "invalid") == {"truncated": 2, "not_json": 1}


# ── the event ledger's consumers read the rows the new code writes ──────────────────────
def _consume_event_ledger(root: Path) -> Dict[str, Any]:
    """Every in-repo reader of event_calls.jsonl, driven on the ledger under ``root``."""
    from intelligence.analyst import eval_harness as eh
    from intelligence.analyst.agentic_readers import build_readers
    from paper_trader.clock_census import _scan_jsonl_field
    from paper_trader.event_shadow_book import EventShadowBook

    ledger = _ev_ledger(root)
    events = build_readers(root, "2026-12-02")["query_events"]({"symbol": "ACME"})
    calls, why = EventShadowBook(root=str(root))._load_calls(EV_AS_OF)
    idx = pd.to_datetime(["2026-11-24", "2026-12-01"])
    prices = {"ACME": pd.Series([100.0, 110.0], index=idx),
              "SPY": pd.Series([100.0, 100.0], index=idx)}
    summ = eh.run("2026-12-02", price_fn=prices.get, event_fn=lambda source, event_id: None,
                  root=root, event_ledger=ledger)
    scored = [(p["prediction_id"], p["resolvable"], p["outcome"], p.get("category"))
              for p in eh._load_log(root / eh.PRED_LOG_REL)]
    return {
        "seen": es.load_seen(ledger),
        "query_events": events,
        "shadow_book": ([{k: c.get(k) for k in ("symbol", "direction", "materiality",
                                                 "event_type", "as_of", "note_id")}
                         for c in calls], why),
        "eval_loader": [(r["note_id"], r["note_date"], len(r["predictions"]))
                        for r in eh._load_event_ledger(ledger)],
        "eval_scored": scored,
        "eval_n_resolvable": summ["n_resolvable"],
        "census": _scan_jsonl_field("data/intel/event_calls.jsonl", "event_call")(root),
    }


def test_the_event_ledger_consumers_read_a_row_written_by_the_new_code(tmp_path):
    """query_events (the agentic analyst's reader), load_seen (idempotency), the event
    shadow book's loader, the eval harness (loader + resolver + summary) and the clock
    census read a row written at max_tokens by the new code exactly as they read the row
    written at end_turn — and correctly."""
    _run_event(tmp_path / "max", _reply(EV_VALID, "max_tokens"))
    _run_event(tmp_path / "end", _reply(EV_VALID, "end_turn"))
    got = _consume_event_ledger(tmp_path / "max")
    assert got == _consume_event_ledger(tmp_path / "end")
    assert got["seen"] == {EV_REF}
    assert [(e["symbol"], e["event_type"], e["direction"]) for e in got["query_events"]] == [
        ("ACME", "earnings_result", "bullish")]
    assert got["shadow_book"][1] == "ok" and got["shadow_book"][0][0]["symbol"] == "ACME"
    assert got["eval_loader"] == [(f"eventcall:{EV_REF}", EV_AS_OF, 1)]
    assert [(s[1], s[2], s[3]) for s in got["eval_scored"]] == [
        (True, 1, "event:earnings_result")]
    assert got["eval_n_resolvable"] == 1
    assert got["census"][0] == "LIVE"


def test_the_event_ledger_consumers_would_read_a_row_with_a_stop_reason_key_the_same(tmp_path):
    """The field is NOT added to the ledger. Should a stop_reason key ever ride on a ledger
    row, every consumer reads known keys with .get and gives the same answer."""
    _run_event(tmp_path / "without", _reply(EV_VALID, "end_turn"))
    row = json.loads(_ev_ledger(tmp_path / "without").read_text())
    with_root = tmp_path / "with"
    _ev_ledger(with_root).parent.mkdir(parents=True)
    _ev_ledger(with_root).write_text(json.dumps({**row, "stop_reason": "max_tokens",
                                                 "event_call": {**row["event_call"],
                                                                "stop_reason": "max_tokens"}})
                                     + "\n")
    assert _consume_event_ledger(with_root) == _consume_event_ledger(tmp_path / "without")


# ── sites 3 and 4: the blind scan and the seed thesis (thesis_scan_runner.py) ─────────────
TH_AS_OF = "2026-07-28"
TH_TODAY = dt.date(2026, 7, 28)
SCAN_PROMPT = str(CHECKOUT / "config" / "prompts" / "thesis" / "scan_v1.md")
SEED_PROMPT = str(CHECKOUT / "config" / "prompts" / "thesis" / "seed_v1.md")
NEWS = [{"headline": "Grid interconnect queues lengthen as datacenter power demand climbs"}]
THESIS = {
    "narrative": ("Datacenter compute is a power-and-heat problem; the binding constraint has "
                  "migrated from the chip to the grid and the building, so electrical and thermal "
                  "suppliers see demand regardless of which model or cloud wins."),
    "theme_class": "picks_and_shovels",
    "instruments": [
        {"symbol": "VRT", "role": "second_order",
         "mapping_reason": "thermal and power delivery for AI datacenters is demanded "
                           "regardless of which model wins", "weight_hint": 0.4},
        {"symbol": "XLU", "role": "sector_etf", "mapping_reason": "broad grid-power demand exposure",
         "weight_hint": 0.2}],
    "conviction": 0.6, "horizon_days": 365,
    "entry_basis": "hyperscaler capex guidance stepped up this quarter and interconnect queues "
                   "are lengthening now",
    "falsifiers": [{"kind": "resolver",
                    "statement": "the second-order basket trails SPY over the year",
                    "check_by": "2027-07-28",
                    "resolver": {"type": "relative_return", "symbol_a": "VRT", "symbol_b": "SPY",
                                 "op": "lt", "start_date": "2026-07-28",
                                 "end_date": "2027-07-28"}}]}
SCAN_VALID = json.dumps({"theses": [THESIS]}, indent=2)
SCAN_CUT = _cut_inside(SCAN_VALID, '"instruments"', 40)
SEED_VALID = json.dumps(THESIS, indent=2)
SEED_CUT = _cut_inside(SEED_VALID, '"falsifiers"', 30)
SEED = SeedThesis(raw="AI shovels", narrative="AI picks and shovels — the physical supply chain",
                  tickers=["VRT"], seed_id="ai_picks_and_shovels")


def _run_scan(tmp_path: Path, model_call: Callable) -> R.BlindScanResult:
    return R.run_blind_scan(
        TH_AS_OF, model_call=model_call, governor=_gov(tmp_path),
        model_id_requested="fake-model", prompt_version="scan/v1", projected_cost_usd=0.10,
        raw_dir=str(tmp_path / "raw"), prompt_path=SCAN_PROMPT, news=NEWS,
        ledger=tmp_path / "thesis_calls.jsonl", scan_state=tmp_path / "scan_state.json",
        prov_log=tmp_path / "scan_prov.jsonl", inbox=tmp_path / "empty_inbox.md",
        now_iso=f"{TH_AS_OF}T13:00:00", today=TH_TODAY)


def _run_seed(tmp_path: Path, model_call: Callable) -> R.SeedThesisResult:
    return R.run_seed_thesis(
        SEED, TH_AS_OF, model_call=model_call, governor=_gov(tmp_path),
        model_id_requested="fake-model", prompt_version="seed/v1", projected_cost_usd=0.10,
        raw_dir=str(tmp_path / "raw"), prompt_path=SEED_PROMPT,
        ledger=tmp_path / "thesis_calls.jsonl", now_iso=f"{TH_AS_OF}T13:00:00",
        today=TH_TODAY)


def _file_raw(raw_path: Optional[str]) -> dict:
    return json.loads(Path(raw_path).read_text())


def _scan_voided(r: R.BlindScanResult, tmp_path: Path) -> bool:
    """The scan's outcome on a parse failure, unchanged by T-429: nothing filed, the scan
    still recorded (the cadence advances), the outcome `unparseable_response`."""
    prov = [json.loads(ln) for ln in (tmp_path / "scan_prov.jsonl").read_text().splitlines()]
    return (r.filed == [] and r.scanned and r.reason == "unparseable_response"
            and len(r.rejected) == 1 and r.rejected[0]["index"] == -1
            and not (tmp_path / "thesis_calls.jsonl").exists()
            and prov[-1]["reason"] == "unparseable_response" and prov[-1]["n_filed"] == 0)


def test_scan_a_cut_off_reply_at_max_tokens_reads_truncated_and_files_nothing(tmp_path):
    r = _run_scan(tmp_path, _reply(SCAN_CUT, "max_tokens"))
    assert r.rejected[0]["reason"] == "truncated"
    assert r.rejected[0]["stop_reason"] == "max_tokens"
    assert r.rejected[0]["resp_len"] == len(SCAN_CUT)            # the snippet is kept as before
    assert _scan_voided(r, tmp_path)
    assert _file_raw(r.raw_path)["stop_reason"] == "max_tokens"


def test_scan_a_malformed_reply_at_end_turn_reads_not_json_and_files_nothing(tmp_path):
    r = _run_scan(tmp_path, _reply("the model narrated instead of returning json", "end_turn"))
    assert r.rejected[0]["reason"] == "not_json"
    assert r.rejected[0]["stop_reason"] == "end_turn"
    assert _scan_voided(r, tmp_path)
    assert _file_raw(r.raw_path)["stop_reason"] == "end_turn"


def test_scan_a_complete_reply_at_max_tokens_FILES_its_thesis(tmp_path):
    r = _run_scan(tmp_path, _reply(SCAN_VALID, "max_tokens"))
    assert r.reason == "filed" and len(r.filed) == 1 and r.rejected == []
    assert _file_raw(r.raw_path)["stop_reason"] == "max_tokens"


def test_scan_KNOWN_MISLABEL_a_complete_object_then_a_cut_reads_model_declined(tmp_path):
    """The lenient parser takes the FIRST complete object: `{}` then a cut scan parses to
    an object with no theses, so the scan reads `model_declined` and never reaches the
    rule. Nothing is filed either way; only the outcome's name is imprecise."""
    r = _run_scan(tmp_path, _reply("Scratch: {}\n" + SCAN_CUT, "max_tokens"))
    assert r.filed == [] and r.rejected == [] and r.reason == "model_declined"


def test_seed_a_cut_off_reply_at_max_tokens_reads_truncated_and_files_nothing(tmp_path):
    r = _run_seed(tmp_path, _reply(SEED_CUT, "max_tokens"))
    assert r.skip_reason == "invalid:truncated" and r.filed is None
    assert not (tmp_path / "thesis_calls.jsonl").exists()
    assert _file_raw(r.raw_path)["stop_reason"] == "max_tokens"


def test_seed_a_malformed_reply_at_end_turn_reads_not_json_and_files_nothing(tmp_path):
    r = _run_seed(tmp_path, _reply("I could not find enough on this seed.", "end_turn"))
    assert r.skip_reason == "invalid:not_json" and r.filed is None
    assert not (tmp_path / "thesis_calls.jsonl").exists()
    assert _file_raw(r.raw_path)["stop_reason"] == "end_turn"


def test_seed_a_complete_reply_at_max_tokens_FILES_the_seed(tmp_path):
    r = _run_seed(tmp_path, _reply(SEED_VALID, "max_tokens"))
    assert r.skip_reason is None and r.filed is not None
    assert r.filed["thesis_id"] == "seed-ai_picks_and_shovels"
    assert _file_raw(r.raw_path)["stop_reason"] == "max_tokens"


def test_thesis_raw_records_None_when_the_reply_carries_no_stop_reason(tmp_path):
    r = _run_scan(tmp_path / "scan", _reply(SCAN_CUT))
    assert r.rejected[0]["reason"] == "truncated" and r.rejected[0]["stop_reason"] is None
    assert "stop_reason" in _file_raw(r.raw_path) and _file_raw(r.raw_path)["stop_reason"] is None
    s = _run_seed(tmp_path / "seed", _reply(SEED_CUT))
    assert s.skip_reason == "invalid:truncated" and _file_raw(s.raw_path)["stop_reason"] is None


# ── the REAL adapter (fake transport) feeding each site ─────────────────────────────────
ADAPTER_SETTINGS = {
    "api": {"base_url": "https://api.anthropic.com", "messages_path": "/v1/messages",
            "anthropic_version": "2023-06-01", "timeout_seconds": 60},
    "tiers": {"daily": {"model_id": "fake-model", "max_output_tokens": 1500,
                        "price_per_mtok_input_usd": 1.0, "price_per_mtok_output_usd": 5.0,
                        "price_per_mtok_cache_write_usd": 1.25,
                        "price_per_mtok_cache_read_usd": 0.1}},
}
PREAMBLE = "Looking at the filing first, the breadth of the"     # balanced: no braces at all


class _FakeResp:
    status_code = 200

    def __init__(self, payload: dict) -> None:
        self._payload, self.text = payload, json.dumps(payload)

    def json(self) -> dict:
        return self._payload


class _FakeSession:
    """The adapter's transport, faked: no request ever leaves the process."""

    def __init__(self, payload: dict) -> None:
        self._payload, self.posts = payload, 0

    def post(self, url, headers=None, json=None, timeout=None):  # noqa: A002
        self.posts += 1
        return _FakeResp(self._payload)


def _adapter(monkeypatch, text: str, stop_reason: str) -> Callable:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-DUMMY")
    return make_model_call("daily", settings=ADAPTER_SETTINGS, session=_FakeSession(
        {"model": "fake-model", "content": [{"type": "text", "text": text}],
         "usage": {"input_tokens": 900, "output_tokens": 1500}, "stop_reason": stop_reason}))


def test_the_real_adapter_feeding_each_site_names_a_cap_cut_preamble_truncated(
        tmp_path, monkeypatch):
    """The reply has balanced braces (a prose preamble the cap cut), so ONLY the stop_reason
    the adapter carries can name it — through each site's own reader of that key."""
    call = _adapter(monkeypatch, PREAMBLE, "max_tokens")
    w = _run_watchdog(tmp_path / "wd", call)
    e = _run_event(tmp_path / "ev", call)
    s = _run_scan(tmp_path / "scan", call)
    d = _run_seed(tmp_path / "seed", call)
    assert (w.status, e.status, s.rejected[0]["reason"], d.skip_reason) == (
        "invalid:truncated", "invalid:truncated", "truncated", "invalid:truncated")
    assert [_wd_raw(w)["stop_reason"], _ev_raw(e)["stop_reason"],
            _file_raw(s.raw_path)["stop_reason"], _file_raw(d.raw_path)["stop_reason"],
            s.rejected[0]["stop_reason"]] == ["max_tokens"] * 5


# ── all six callers, one rule ────────────────────────────────────────────────────────────
AN_AS_OF = dt.date(2026, 12, 2)
PORT = {"sleeve": {"SPY": 0.30, "AGG": 0.10, "GLD": 0.05}}


def _empty_panel(*a, **k) -> pd.DataFrame:
    return pd.DataFrame(columns=["created_at", "symbols", "headline", "content"])


def _label(status: Optional[str]) -> str:
    return (status or "").split("invalid:", 1)[-1]


def _caller_constrained(tmp_path: Path, text: Any, stop_reason: Any) -> Tuple[str, bool, Any]:
    r = analyst_service.run_daily_note(
        AN_AS_OF, portfolios=PORT, allowlist=("SPY", "AGG", "GLD"),
        prompt_path="config/prompts/analyst/daily_v4.md", model_call=_reply(text, stop_reason),
        governor=_gov(tmp_path), model_id_requested="fake-model", prompt_version="daily/v4",
        projected_cost_usd=0.02, raw_dir=str(tmp_path / "raw"), load_panel=_empty_panel,
        now_iso="2026-12-02T16:30:00")
    return _label(r.status), r.note is None, _file_raw(r.raw_path).get("stop_reason")


def _caller_agentic(tmp_path: Path, text: Any, stop_reason: Any) -> Tuple[str, bool, Any]:
    from intelligence.analyst.agentic_tools import AgenticTools
    from intelligence.analyst.analyst_agentic import run_agentic_note

    def agentic_call(prompt, bundle_json, max_tokens, tools, execute, max_calls):
        out = {"text": text, "model_id_served": "fake-model", "n_tool_calls": 0,
               "stopped": "end_turn",
               "usage": {"input_tokens": 1, "output_tokens": 1, "cost_usd": 0.0}}
        if stop_reason is not ABSENT:
            out["stop_reason"] = stop_reason
        return out

    r = run_agentic_note(
        AN_AS_OF, portfolios=PORT, allowlist=("SPY", "AGG", "GLD"),
        prompt_path="config/prompts/analyst/daily_agentic_v2.md", agentic_call=agentic_call,
        tools=AgenticTools(readers={}), governor=_gov(tmp_path), model_id_requested="fake-model",
        prompt_version="daily_agentic/v2", projected_cost_usd=0.02,
        raw_dir=str(tmp_path / "raw_ag"), load_panel=_empty_panel, now_iso="2026-12-02T16:30:00")
    return _label(r.status), r.note is None, _file_raw(r.raw_path).get("stop_reason")


def _caller_watchdog(tmp_path: Path, text: Any, stop_reason: Any) -> Tuple[str, bool, Any]:
    r = _run_watchdog(tmp_path, _reply(text, stop_reason))
    return _label(r.status), _wd_voided(r, tmp_path), _wd_raw(r)["stop_reason"]


def _caller_event(tmp_path: Path, text: Any, stop_reason: Any) -> Tuple[str, bool, Any]:
    r = _run_event(tmp_path, _reply(text, stop_reason))
    return (_label(r.status), r.call is None and not _ev_ledger(tmp_path).exists(),
            _ev_raw(r)["stop_reason"])


def _caller_scan(tmp_path: Path, text: Any, stop_reason: Any) -> Tuple[str, bool, Any]:
    r = _run_scan(tmp_path, _reply(text, stop_reason))
    return r.rejected[0]["reason"], _scan_voided(r, tmp_path), _file_raw(r.raw_path)["stop_reason"]


def _caller_seed(tmp_path: Path, text: Any, stop_reason: Any) -> Tuple[str, bool, Any]:
    r = _run_seed(tmp_path, _reply(text, stop_reason))
    return (_label(r.skip_reason), r.filed is None and not (tmp_path / "thesis_calls.jsonl").exists(),
            _file_raw(r.raw_path)["stop_reason"])


CALLERS = {"constrained": _caller_constrained, "agentic": _caller_agentic,
           "watchdog": _caller_watchdog, "event": _caller_event,
           "scan": _caller_scan, "seed": _caller_seed}

GENERIC_CUT = '{"a": {"b": [1, 2], "c": "the cap cut this mid-sent'
MALFORMED = "{'single': 'quoted keys are not JSON'}"
BRACE_IN_STRING = "{'a set { opens here and the reply ends'}"
CUT_AFTER_A_CLOSING_BRACE_IN_A_STRING = '{"r": "a } closes inside this string, then the cap cut'

RULE_TABLE = [
    # (text, stop_reason, label)
    (GENERIC_CUT, "max_tokens", "truncated"),
    (GENERIC_CUT, None, "truncated"),                        # the brace half alone
    (GENERIC_CUT, ABSENT, "truncated"),                      # key absent entirely
    (PREAMBLE, "max_tokens", "truncated"),                   # the stop_reason half alone
    (MALFORMED, "end_turn", "not_json"),
    (MALFORMED, "max_tokens_exceeded", "not_json"),          # only the exact value counts
    (MALFORMED, "MAX_TOKENS", "not_json"),
    ("the model narrated instead of returning json", "end_turn", "not_json"),
    (None, "end_turn", "not_json"),                          # never raises
    (None, "max_tokens", "truncated"),
    # the KNOWN mislabels named beside the rule — shared by every caller; voided either way
    (BRACE_IN_STRING, "end_turn", "truncated"),
    (CUT_AFTER_A_CLOSING_BRACE_IN_A_STRING, None, "not_json"),
    (CUT_AFTER_A_CLOSING_BRACE_IN_A_STRING, "max_tokens", "truncated"),
]
RULE_IDS = ["cut+max_tokens", "cut+None", "cut+absent", "preamble+max_tokens",
            "malformed+end_turn", "malformed+max_tokens_exceeded", "malformed+MAX_TOKENS",
            "prose+end_turn", "None+end_turn", "None+max_tokens",
            "KNOWN_MISLABEL_brace_in_string", "KNOWN_MISLABEL_closing_brace_in_string+None",
            "closing_brace_in_string+max_tokens"]


@pytest.mark.parametrize("text,stop_reason,label", RULE_TABLE, ids=RULE_IDS)
def test_all_six_callers_label_the_same_reply_the_same_and_void_it(
        tmp_path, text, stop_reason, label):
    """The parity lock: constrained, agentic, watchdog, event, scan and seed agree on the
    label, void the reply, and the four T-429 sites record the stop_reason they were given."""
    assert analyst_service._unparseable_reason(
        text, None if stop_reason is ABSENT else stop_reason) == label
    for name, run in CALLERS.items():
        got, voided, raw_stop = run(tmp_path / name, text, stop_reason)
        assert got == label, f"{name}: {got!r} != {label!r}"
        assert voided, f"{name}: a reply that did not parse was not voided"
        assert raw_stop == (None if stop_reason is ABSENT else stop_reason), name


def test_every_caller_routes_through_the_ONE_rule(tmp_path, monkeypatch):
    """A sentinel patched into analyst_service._unparseable_reason reaches all six callers'
    labels: no caller keeps a private copy of the rule (a copy would drift)."""
    monkeypatch.setattr(analyst_service, "_unparseable_reason",
                        lambda text, stop_reason: "sentinel_from_the_one_rule")
    for name, run in CALLERS.items():
        got, voided, _ = run(tmp_path / name, GENERIC_CUT, "max_tokens")
        assert got == "sentinel_from_the_one_rule", f"{name} does not call the shared rule"
        assert voided, name


def test_the_status_form_is_the_reason_form_prefixed():
    for text, stop_reason, label in RULE_TABLE:
        sr = None if stop_reason is ABSENT else stop_reason
        assert analyst_service._unparseable_status(text, sr) == f"invalid:{label}"
    assert analyst_service._unparseable_reason({"a": 1}, None) == "not_json"   # non-str: no raise


# ── downstream: the pulse reads the watchdog's new label as a voided report ──────────────
def test_the_pulse_reports_watchdog_truncated_and_writes_no_report(tmp_path, monkeypatch):
    import intelligence.event_call.run_forward as rf
    import paper_trader.intel_pulse as ip

    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-FAKE")
    monkeypatch.setattr(ip, "_model_call_or_none",
                        lambda tier, settings: _reply(WD_CUT, "max_tokens"))
    monkeypatch.setattr(rf, "pulse_step",
                        lambda *a, **k: {"status": "ok", "reason": "no_new_docs", "n_ok": 0})
    res = ip.run_intel_pulse("2026-12-03", portfolios={"sleeve": {"SPY": 0.66}},
                             allowlist=["SPY", "AGG", "GLD"], root=str(tmp_path),
                             now_iso="2026-12-03T16:30:00", load_panel=_empty_panel)
    assert res.watchdog["status"] == "invalid:truncated"
    assert "watchdog=invalid:truncated" in res.summary_line()
    assert not list(tmp_path.rglob("watchdog_2026-12-03.json"))
    raws = list(tmp_path.rglob("watchdog_raw_2026-12-03.json"))
    assert len(raws) == 1 and json.loads(raws[0].read_text())["stop_reason"] == "max_tokens"


# ── review round 2: a label that raises can never skip the write after the spend ─────────
def _raise(*a, **k):
    raise RuntimeError("the label rule raised")


def _spend_rows(root: Path) -> int:
    p = root / "spend.jsonl"
    return sum(1 for ln in p.read_text().splitlines() if ln.strip()) if p.exists() else 0


def test_the_fallback_label_is_one_value():
    assert R._LABEL_ERROR == analyst_service.UNPARSEABLE_LABEL_ERROR == "label_error"


def test_a_raising_rule_cannot_stop_the_scan_cadence(tmp_path, monkeypatch):
    """Before the guard: spend recorded, record_scan never reached, scan_state ABSENT,
    still due — the WEEKLY strong-tier call would repeat on every daily pulse. Now the
    scan ends exactly as any unparseable reply does, labelled `label_error`."""
    from intelligence.thesis_desk import thesis_scan

    monkeypatch.setattr(analyst_service, "_unparseable_reason", _raise)
    r = _run_scan(tmp_path, _reply(SCAN_CUT, "max_tokens"))
    assert _spend_rows(tmp_path) == 1
    assert (tmp_path / "scan_state.json").exists()
    assert thesis_scan.due(TH_AS_OF, path=tmp_path / "scan_state.json") is False
    assert r.reason == "unparseable_response" and r.rejected[0]["reason"] == "label_error"
    assert _scan_voided(r, tmp_path)
    assert _file_raw(r.raw_path)["stop_reason"] == "max_tokens"


def test_a_raising_rule_cannot_break_the_weekly_thesis_pulse(tmp_path, monkeypatch):
    """The scan, then the seed, through run_thesis_pulse: both replies are cut, the rule
    raises on each, and the pulse still returns, records both spends, advances the
    cadence and reports both as not filed."""
    from intelligence.thesis_desk import thesis_scan

    monkeypatch.setattr(analyst_service, "_unparseable_reason", _raise)
    inbox = tmp_path / "thesis_inbox.md"
    inbox.write_text("## AI picks and shovels\nThe physical supply chain behind every buildout.\n")
    out = R.run_thesis_pulse(
        TH_AS_OF, scan_model_call=_reply(SCAN_CUT, "max_tokens"),
        seed_model_call=_reply(SEED_CUT, "max_tokens"), governor=_gov(tmp_path),
        model_id_requested="fake-model", scan_prompt_path=SCAN_PROMPT,
        seed_prompt_path=SEED_PROMPT, raw_dir=str(tmp_path / "raw"),
        scan_projected_cost_usd=0.1, seed_projected_cost_usd=0.1, news=NEWS,
        ledger=tmp_path / "thesis_calls.jsonl", scan_state=tmp_path / "scan_state.json",
        prov_log=tmp_path / "scan_prov.jsonl", inbox=inbox,
        now_iso=f"{TH_AS_OF}T13:00:00", today=TH_TODAY, force=True)
    assert out["scan"]["reason"] == "unparseable_response" and out["scan"]["n_filed"] == 0
    assert out["seeds"] == [{"seed_id": "ai_picks_and_shovels", "filed": False,
                             "skip_reason": "invalid:label_error", "reason": None}]
    assert _spend_rows(tmp_path) == 2
    assert thesis_scan.due(TH_AS_OF, path=tmp_path / "scan_state.json") is False
    assert not (tmp_path / "thesis_calls.jsonl").exists()


def test_a_raising_rule_reads_label_error_at_every_caller_and_still_voids(tmp_path, monkeypatch):
    """The other four callers take the guarded status form: the watchdog and the two
    analysts would otherwise raise into the pulse (status error:<class>), and the event
    service into run_forward's per-document catch (status invalid:error:<class>, the paid
    call not counted in n_called). Each now reads label_error, voids, and has recorded
    its raw reply with the stop_reason."""
    monkeypatch.setattr(analyst_service, "_unparseable_reason", _raise)
    for name, run in CALLERS.items():
        got, voided, raw_stop = run(tmp_path / name, GENERIC_CUT, "max_tokens")
        assert got == "label_error", f"{name}: {got!r}"
        assert voided and raw_stop == "max_tokens", name
        assert _spend_rows(tmp_path / name) == 1, name
