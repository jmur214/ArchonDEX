"""T-436 — a forecast on shares that no longer trade is closed once, and no more are made.

On 2026-12-02 Bio-Techne (TECH) and AES each filed an 8-K reporting their takeover complete
(2.01, 5.01) and their shares delisted (3.01). On 2026-12-03 the event desk asked the model for
price forecasts on both. None can ever settle; the scorer retried each on every run, and five
such "chronic" ones put a standing line in the daily register that would hide a real failure.

The rows in ``fixtures/t436`` are the cloud's own (see its ``_doc``); every PRICE here is made up.

What is locked: the evidence rule (and that 3.01 alone is not evidence), the scorer's one closing
row and everything that counts it, every case that must still be RETRIED, the non-ticker
("NVIDIA"), the desk's skip and what the register says of it, and that no settled number moves.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import pytest

from intelligence.analyst import eval_harness as eh
from intelligence.analyst.cost_governor import CostGovernor, GovernorConfig
from intelligence.event_call import eightk_feed as feed
from intelligence.event_call.run_forward import pulse_step
from paper_trader import source_register as sr

CHECKOUT = Path(__file__).resolve().parents[1]
FIX: Dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures/t436/cloud_rows_2026_12_15.json").read_text())
NEXT_RUN = "2026-12-16"                      # the first run after the fixture's last one
TECH_8K = "TECH: 8-K 0001140361-26-046493 filed 2026-12-02 (items 2.01, 3.01, 5.01)"
AES_8K = "AES: 8-K 0001140361-26-046489 filed 2026-12-02 (items 2.01, 3.01, 5.01)"
DUE = {"TECH": 7, "AES": 10}                 # forecasts past their date on 2026-12-15


# ── helpers ────────────────────────────────────────────────────────────────────────────────
def _filing(ticker: str, items: str, filed: str = "2026-12-02", cik: int = 1,
            acc: str = "0000000001-26-000001") -> Dict[str, Any]:
    return {"ticker": ticker, "cik": cik, "accession": acc, "filing_date": filed,
            "acceptance_dt": f"{filed}T16:00:00.000Z", "items": items,
            "primary_document": "d.htm"}


def _write_panel(root: Path, rows: List[Dict[str, Any]]) -> Path:
    p = root / feed.FORWARD_PANEL_REL
    p.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_parquet(p, index=False)
    return p


def _jsonl(p: Path, rows: List[Dict[str, Any]]) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(json.dumps(r) + "\n" for r in rows))


def _closes(last: str, first: str = "2026-11-02") -> pd.Series:
    """A made-up flat series whose newest bar is ``last``."""
    days = pd.bdate_range(first, last)
    return pd.Series([100.0] * len(days), index=days)


def _prices(**last: str):
    book = {s: _closes(d) for s, d in last.items()}
    return lambda sym: book.get(sym)


CLOUD_PRICES = _prices(SPY="2026-12-15", BRO="2026-12-15", TECH="2026-12-01", AES="2026-12-01")


@pytest.fixture()
def cloud(tmp_path) -> Path:
    """A run's root holding the cloud's rows as they stood after the 2026-12-15 run."""
    _write_panel(tmp_path, FIX["panel"])
    _jsonl(tmp_path / eh.EVENT_LEDGER_REL, FIX["event_ledger"])
    _jsonl(tmp_path / eh.PRED_LOG_REL, FIX["pred_log"])
    return tmp_path


def _log(root: Path) -> List[Dict[str, Any]]:
    return eh._load_log(root / eh.PRED_LOG_REL)


def _note(symbol: str, expiry: str, **kw: Any) -> Dict[str, Any]:
    """One prediction on ``symbol``; a relative return against SPY unless ``kw`` says else."""
    spec = {"type": "relative_return", "symbol_a": symbol, "symbol_b": "SPY",
            "start_date": "2026-11-30", "end_date": expiry, "op": "gt", "margin_bps": 0, **kw}
    return {"note_id": f"analyst_constrained:{symbol}", "note_date": "2026-11-30",
            "predictions": [{"probability": 0.6, "resolver": spec}]}


def _score_one(root: Path, note: Dict[str, Any], as_of: str, price_fn) -> List[Dict[str, Any]]:
    """Run the harness on one note and return what it appended."""
    before = len(_log(root))
    eh.run(as_of, [note], root=root, price_fn=price_fn)
    return _log(root)[before:]


# ── the evidence rule ──────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("items, evidence", [
    ("2.01,3.01,3.03,5.01,5.02,9.01", True), ("3.01,5.01", True), ("2.01, 3.01", True),
    ("3.01,9.01", False),                    # a late report, or a move to another exchange
    ("3.01,3.03,5.02,5.03,7.01,8.01", False),
    ("2.01,9.01", False), ("5.01", False), ("2.01,5.01,9.01", False),
    ("", False), ("13.01,2.01", False),
])
def test_the_evidence_is_301_together_with_201_or_501_in_one_filing(tmp_path, items, evidence):
    held = feed.load_delistings(_write_panel(tmp_path, [_filing("ACME", items)]))
    assert bool(feed.delisted_by(held, "ACME", "2026-12-31")) is evidence


def test_two_filings_do_not_add_up_to_one(tmp_path):
    held = feed.load_delistings(_write_panel(tmp_path, [
        _filing("ACME", "2.01,9.01"), _filing("ACME", "3.01", acc="0000000001-26-000002")]))
    assert held == {}


def test_the_real_panel_names_exactly_tech_and_aes(cloud):
    """International Paper's 2026-12-11 filing (2.01, no 3.01) is not evidence."""
    held = feed.load_delistings(cloud / feed.FORWARD_PANEL_REL)
    assert {k: [str(d) for d in v] for k, v in held.items()} == {"TECH": [TECH_8K],
                                                                 "AES": [AES_8K]}
    assert feed.delisted_by(held, "tech", "2026-12-02") is not None      # filed ON the day
    assert feed.delisted_by(held, "TECH", "2026-12-01") is None          # not filed yet


def test_a_share_class_is_found_in_either_spelling(tmp_path):
    held = feed.load_delistings(_write_panel(tmp_path, [_filing("BRK-B", "2.01,3.01")]))
    assert feed.delisted_by(held, "BRK.B", "2026-12-31") is not None


def test_the_harness_reads_the_panel_the_desk_reads():
    rel = {s.id: s for s in sr.SOURCES}["edgar_8k_items"]
    assert feed.FORWARD_PANEL_REL == str(eh.ALT_REL / eh.EIGHTK_PANEL_NAME) == rel.rel
    assert sr.EVAL_HARNESS in rel.readers                     # and the register says it reads it


# ── the scorer, on the cloud's own rows ────────────────────────────────────────────────────
def test_each_forecast_on_gone_shares_is_closed_once_and_never_tried_again(cloud):
    assert {"TECH", "AES"} <= set(eh.pending_price_symbols(NEXT_RUN, root=cloud))
    old = _log(cloud)
    summ = eh.run(NEXT_RUN, root=cloud, price_fn=CLOUD_PRICES)
    log = _log(cloud)
    assert log[:len(old)] == old                              # append-only: no row rewritten
    new = log[len(old):]
    voids = [r for r in new if eh.is_void(r)]
    assert len(voids) == sum(DUE.values()) and len({r["prediction_id"] for r in voids}) == 17
    for r in voids:
        assert (r["resolvable"], r["outcome"]) == (False, None)
        assert (r["resolve_detail"], r["resolve_source"]) == ("void:delisted", "edgar_8k")
        assert r["void_evidence"] in (TECH_8K, AES_8K) and r["retry_of_unresolvable"] is True
    assert [r["resolver"]["symbol_a"] for r in new if not eh.is_void(r)] == ["BRO"]   # settled
    assert (summ["n_void"], summ["void_reasons"]) == (17, {"void:delisted": 17})
    assert summ["delisting_evidence"] == {"edgar_8k_panel": "ok", "symbols": ["AES", "TECH"]}
    # the next day: not asked for, not retried, not appended
    assert eh.pending_price_symbols("2026-12-17", root=cloud) == ["AES", "SPY", "TECH"]
    n = len(log)
    eh.run("2026-12-17", root=cloud, price_fn=CLOUD_PRICES)
    again = _log(cloud)[n:]
    assert {r["prediction_id"] for r in again}.isdisjoint({r["prediction_id"] for r in voids})
    # the two due on the 17th itself wait for their own bar like any other, then close
    assert [r["resolve_detail"] for r in again] == ["source_absent_or_stale"] * 2
    eh.run("2026-12-18", root=cloud, price_fn=_prices(SPY="2026-12-17", AES="2026-12-01"))
    assert [r["resolve_detail"] for r in _log(cloud)[n + 2:]] == ["void:delisted"] * 2
    assert eh.pending_price_symbols("2026-12-18", root=cloud) == []


def test_the_days_count_reports_a_void_on_its_own_line(cloud):
    """Before: 14 of these were chronic and the register said so every day."""
    before = eh.resolved_today("2026-12-15", root=cloud)
    assert before["n_chronic"] == 15 and "15 prediction(s) unresolvable" in (
        eh.resolution_problem(before) or "")
    eh.run(NEXT_RUN, root=cloud, price_fn=CLOUD_PRICES)
    rt = eh.resolved_today(NEXT_RUN, root=cloud)
    assert rt["n_void"] == 17 and rt["void_evidence"] == {TECH_8K: 7, AES_8K: 10}
    assert (rt["n_chronic"], rt["n_failed"], rt["n_awaiting"]) == (0, 0, 0)
    assert (rt["n_judged"], rt["n_resolved"], rt["resolved_share"]) == (1, 1, 1.0)
    assert rt["n_due"] == 18 and eh.resolution_problem(rt) is None
    assert rt["unresolvable_price_symbols"] == {}
    assert rt["unresolvable_reasons"] == {"void:delisted": 17}    # the run log accounts for all


def test_no_settled_number_moves(cloud):
    """The version rule: nothing scored changes, so EVAL_METHOD_VERSION stands."""
    unscored = {"n_records", "n_unresolvable", "unresolvable_reasons", "n_void", "void_reasons"}
    settled = [r for r in _log(cloud) if r["resolvable"]]
    before = eh.summarize(_log(cloud))
    quiet = [r for r in FIX["event_ledger"] if r["event_call"]["symbol"] != "BRO"]
    _jsonl(cloud / eh.EVENT_LEDGER_REL, quiet)                # nothing new settles this time
    eh.run(NEXT_RUN, root=cloud, price_fn=CLOUD_PRICES)
    after = eh.summarize(_log(cloud))
    assert after["n_void"] == 17 and before["n_void"] == 0
    assert [r for r in _log(cloud) if r["resolvable"]] == settled
    assert {k: v for k, v in after.items() if k not in unscored} == \
        {k: v for k, v in before.items() if k not in unscored}
    assert before["n_resolvable"] == len(settled) >= 12


# ── what must still be retried ─────────────────────────────────────────────────────────────
GONE = "2.01,3.01,5.01"
PLAIN = _prices(SPY="2026-12-15", ACME="2026-12-01")


@pytest.mark.parametrize("why, rows, expiry, as_of, price_fn", [
    ("3.01 alone", [_filing("ACME", "3.01,9.01")], "2026-12-10", NEXT_RUN, PLAIN),
    ("no filing at all", [_filing("OTHR", GONE)], "2026-12-10", NEXT_RUN, PLAIN),
    ("filed after the resolve date", [_filing("ACME", GONE, "2026-12-11")], "2026-12-10",
     NEXT_RUN, PLAIN),
    ("its own last bar does not exist yet", [_filing("ACME", GONE)], NEXT_RUN, NEXT_RUN, PLAIN),
    ("the benchmark has no price either: the source is down", [_filing("ACME", GONE)],
     "2026-12-10", NEXT_RUN, lambda sym: None),
    ("the shares still trade, one bar is late", [_filing("ACME", GONE)], "2026-12-15",
     NEXT_RUN, _prices(SPY="2026-12-15", ACME="2026-12-14")),
])
def test_without_the_evidence_a_missing_price_is_retried(tmp_path, why, rows, expiry, as_of,
                                                         price_fn):
    _write_panel(tmp_path, rows)
    for _ in range(2):                                        # tried, and tried again
        [rec] = _score_one(tmp_path, _note("ACME", expiry), as_of, price_fn)
        assert rec["resolve_detail"] == "source_absent_or_stale", why
        assert "void_evidence" not in rec and not eh.is_closed(rec)


def test_a_claim_is_not_judged_before_its_own_last_bar_exists(tmp_path):
    """Due today, filed yesterday, priced through yesterday: a reorganised company whose
    ticker trades on looks exactly like a dead one until today's bar is in. It waits a run."""
    _write_panel(tmp_path, [_filing("ACME", GONE, "2026-12-15")])
    note = {"note_id": "n", "note_date": "2026-12-03", "predictions": [{
        "probability": 0.6, "resolver": {"type": "dd_exceeds", "symbol": "ACME",
                                         "threshold_pct": 5, "start_date": "2026-12-03",
                                         "end_date": NEXT_RUN}}]}
    [rec] = _score_one(tmp_path, note, NEXT_RUN, _prices(ACME="2026-12-15"))
    assert rec["resolve_detail"] == "source_absent_or_stale"
    [rec] = _score_one(tmp_path, note, "2026-12-17", _prices(ACME="2026-12-16"))
    assert (rec["resolvable"], rec["outcome"]) == (True, 0)


def test_many_failures_are_not_evidence(tmp_path):
    """Twelve days without a price (the FRED outage, 2026-11) close nothing."""
    _write_panel(tmp_path, [_filing("OTHR", GONE)])
    note = _note("LATE", "2026-11-27", start_date="2026-11-20")
    for day in pd.bdate_range("2026-11-30", periods=12):
        eh.run(day.date().isoformat(), [note], root=tmp_path, price_fn=PLAIN)
    assert [r["resolve_detail"] for r in _log(tmp_path)] == ["source_absent_or_stale"] * 12
    [rec] = _score_one(tmp_path, note, NEXT_RUN, _prices(SPY="2026-12-15", LATE="2026-12-15"))
    assert rec["resolvable"] is True                          # the source came back: it settles


def test_a_ticker_that_trades_on_is_scored_not_voided(tmp_path):
    """A holding-company reorganisation files the same items and keeps its ticker."""
    _write_panel(tmp_path, [_filing("ACME", GONE)])
    [rec] = _score_one(tmp_path, _note("ACME", "2026-12-10"), NEXT_RUN,
                       _prices(SPY="2026-12-15", ACME="2026-12-15"))
    assert rec["resolvable"] is True and rec["outcome"] == 0


@pytest.mark.parametrize("spec", [
    {"type": "dd_exceeds", "symbol": "ACME", "threshold_pct": 5, "start_date": "2026-12-03",
     "end_date": "2026-12-10"},
    {"type": "price_above", "symbol": "ACME", "level": 50, "direction": "above",
     "by_date": "2026-12-10"},
    {"type": "relative_return", "symbol_a": "SPY", "symbol_b": "ACME", "op": "gt",
     "start_date": "2026-12-03", "end_date": "2026-12-10"},
])
@pytest.mark.parametrize("held", [None, "2026-12-01", "2026-12-03"])
def test_every_price_claim_shape_closes(tmp_path, spec, held):
    """Whatever the price source still holds of the dead symbol: nothing, its last bars, or a
    stray print a day after the filing."""
    _write_panel(tmp_path, [_filing("ACME", GONE)])
    note = {"note_id": "n", "note_date": "2026-12-03",
            "predictions": [{"probability": 0.6, "resolver": spec}]}
    prices = _prices(SPY="2026-12-15", **({"ACME": held} if held else {}))
    [rec] = _score_one(tmp_path, note, NEXT_RUN, prices)
    assert rec["resolve_detail"] == "void:delisted" and rec["resolvable"] is False
    assert _score_one(tmp_path, note, "2026-12-17", prices) == []


@pytest.mark.parametrize("panel, state", [
    (None, "absent"), (b"not parquet", "unreadable"), ("columns", "unreadable (KeyError)")])
def test_without_a_readable_panel_nothing_is_closed_and_the_summary_says_so(tmp_path, panel,
                                                                           state):
    p = tmp_path / feed.FORWARD_PANEL_REL
    p.parent.mkdir(parents=True)
    if isinstance(panel, bytes):
        p.write_bytes(panel)
    elif panel:
        pd.DataFrame({"ticker": ["ACME"]}).to_parquet(p)
    summ = eh.run(NEXT_RUN, [_note("ACME", "2026-12-10")], root=tmp_path, price_fn=PLAIN)
    assert summ["status"] == "ok" and summ["n_void"] == 0
    assert summ["delisting_evidence"]["edgar_8k_panel"].startswith(state)
    assert _log(tmp_path)[0]["resolve_detail"] == "source_absent_or_stale"


# ── a name that is not a ticker ────────────────────────────────────────────────────────────
NVIDIA = {"type": "price_above", "symbol": "NVIDIA", "level": 345.0, "direction": "above",
          "by_date": "2026-09-30", "mode": "terminal"}


def test_a_forecast_on_a_non_ticker_is_refused_when_it_is_logged(tmp_path):
    """No panel, no wait, no second try: it can never be priced."""
    note = {"note_id": "analyst_constrained:2026-08-28", "note_date": "2026-08-28",
            "predictions": [{"probability": 0.45, "resolver": NVIDIA}]}
    [rec] = _score_one(tmp_path, note, "2026-09-30", lambda sym: None)
    assert (rec["resolve_detail"], rec["resolvable"]) == ("void:not_a_symbol", False)
    assert rec["void_evidence"] == "NVIDIA: not a US equity symbol"
    assert _score_one(tmp_path, note, "2026-10-01", lambda sym: None) == []
    rt = eh.resolved_today("2026-09-30", root=tmp_path)
    assert (rt["n_void"], rt["n_failed"], rt["n_chronic"], rt["n_awaiting"]) == (1, 0, 0, 0)
    assert rt["unresolvable_price_symbols"] == {}             # nothing left to go and fetch


def test_the_one_already_in_the_log_is_closed_on_the_next_run(cloud):
    tries = [r for r in _log(cloud) if r["resolver"].get("symbol") == "NVIDIA"]
    assert len(tries) == 14
    note = {"note_id": "analyst_constrained:2026-08-28", "note_date": "2026-08-28",
            "predictions": [{"prediction_id": tries[0]["prediction_id"], "probability": 0.45,
                             "resolver": tries[0]["resolver"]}]}
    [rec] = _score_one(cloud, note, NEXT_RUN, lambda sym: None)
    assert rec["prediction_id"] == "analyst_constrained:2026-08-28#3" and eh.is_void(rec)


@pytest.mark.parametrize("symbol, price_fn, detail", [
    ("NVDA", lambda s: None, "source_absent_or_stale"),       # a real ticker, no price today
    ("BRK-B", lambda s: None, "source_absent_or_stale"),      # the broker spells it BRK.B
    ("NVIDIA", lambda s: _closes("2026-12-15"), "close_asof=100.0"),   # a source that has it
    ("NVIDIA", lambda s: _closes("2026-12-01"), "source_absent_or_stale"),   # … but is late
])
def test_only_a_name_the_price_source_can_never_be_asked_for(tmp_path, symbol, price_fn, detail):
    note = {"note_id": "n", "note_date": "2026-11-30", "predictions": [
        {"probability": 0.5, "resolver": {**NVIDIA, "symbol": symbol, "by_date": "2026-12-10"}}]}
    [rec] = _score_one(tmp_path, note, NEXT_RUN, price_fn)
    assert rec["resolve_detail"] == detail


# ── the event desk ─────────────────────────────────────────────────────────────────────────
class _Model:
    """Answers with one valid relative-return forecast on whatever symbol it was handed."""

    def __init__(self) -> None:
        self.refs: List[str] = []

    def __call__(self, prompt: str, bundle_json: str, max_out: int) -> Dict[str, Any]:
        b = json.loads(bundle_json)
        self.refs.append(b["document_ref"])
        start, sym = b["as_of"], b["symbol"]
        end = (dt.date.fromisoformat(start) + dt.timedelta(days=14)).isoformat()
        return {"text": json.dumps({
            "event_type": "other_material", "materiality": 0.5, "direction": "neutral",
            "rationale": "synthetic", "predictions": [{
                "statement": f"{sym} outperforms SPY by more than 0 bps from {start} to {end}.",
                "probability": 0.5, "horizon": "10 trading days", "resolver": {
                    "type": "relative_return", "symbol_a": sym, "symbol_b": "SPY", "op": "gt",
                    "margin_bps": 0, "start_date": start, "end_date": end}}]}),
            "model_id_served": "fake", "usage": {}}


def _desk(tmp_path: Path, rows: List[Dict[str, Any]], as_of: str = "2026-12-03",
          fetched: Optional[List[str]] = None):
    model = _Model()

    def body(cik, acc, **kw):
        if fetched is not None:
            fetched.append(acc)
        return "The registrant reports the event described in this current report. " * 2
    out = pulse_step(
        as_of, model_call=model, projected_cost_usd=0.01, model_id_requested="m",
        governor=CostGovernor(GovernorConfig(), str(tmp_path / "spend.jsonl")),
        prompt_path=str(CHECKOUT / "config/prompts/event_interpreter/v2.txt"),
        prompt_version="event_interpreter/v2", raw_dir=str(tmp_path / "raw"),
        ledger_path=tmp_path / "ledger.jsonl", panel_path=_write_panel(tmp_path, rows),
        today=dt.date.fromisoformat(as_of), body_fetch=body)
    return out, model


def test_the_desk_asks_for_no_forecast_on_gone_shares_and_says_why(tmp_path):
    """2026-12-03 again, when the live desk made 13 calls on TECH and AES: none is made now,
    the one on AES's OTHER filing (046491, item 7.01 only) included; the rest of the day is."""
    fetched: List[str] = []
    out, model = _desk(tmp_path, FIX["panel"], fetched=fetched)
    called = [r for r in FIX["event_ledger"] if r["note_date"] == "2026-12-03"]
    assert len(called) == 13 and {r["event_call"]["symbol"] for r in called} == {"TECH", "AES"}
    assert {r.split("#")[0] for r in model.refs}.isdisjoint(
        {"0001140361-26-046493", "0001140361-26-046489", "0001140361-26-046491"})
    assert "0001193125-26-487151#5.02" in model.refs          # Brown & Brown, filed that day
    assert not [a for a in fetched if a.startswith("0001140361")]        # no SEC fetch either
    assert out["n_issuer_delisted"] == 14
    assert out["issuer_delisted"] == {TECH_8K: 7, AES_8K: 7}
    assert out["n_called"] == out["n_ok"] == out["n_documents"] - 14 == len(model.refs)
    assert (out["n_skipped"], out["n_invalid"], out["n_deferred"]) == (0, 0, 0)
    line = sr.event_feed_line(out)
    assert "issuer_delisted=14 not called" in line and TECH_8K in line and AES_8K in line
    assert {"n_issuer_delisted", "issuer_delisted"} <= set(sr.EVENT_OUTCOME_KEYS)   # → heartbeat
    assert sr.event_interpreter_problems(out) == []           # nothing refused, nothing failed


def test_a_day_of_nothing_but_gone_shares_is_not_a_dead_interpreter(tmp_path):
    out, model = _desk(tmp_path, [r for r in FIX["panel"] if r["ticker"] in ("TECH", "AES")])
    assert model.refs == [] and (out["n_documents"], out["n_issuer_delisted"]) == (14, 14)
    assert sr.event_interpreter_problems(out) == []
    # … while documents that WERE to be called and all failed still are
    assert sr.event_interpreter_problems({**out, "n_documents": 15, "n_no_body": 1})


def test_301_alone_is_still_interpreted(tmp_path):
    """A listing-deficiency notice is news about shares that trade."""
    out, model = _desk(tmp_path, [_filing("ACME", "3.01,9.01")])
    assert model.refs == ["0000000001-26-000001#3.01"] and out["n_ok"] == 1
    assert out["n_issuer_delisted"] == 0 and "issuer_delisted" not in sr.event_feed_line(out)


def test_a_successor_company_under_the_same_ticker_is_still_interpreted(tmp_path):
    """After a holding-company reorganisation the OLD registrant files the delisting and the
    new one, under its own CIK, keeps the ticker."""
    out, model = _desk(tmp_path, [
        _filing("ACME", GONE, cik=100, acc="0000000100-26-000001"),
        _filing("ACME", "8.01", "2026-12-03", cik=200, acc="0000000200-26-000001")])
    assert model.refs == ["0000000200-26-000001#8.01"] and out["n_ok"] == 1
    assert out["n_issuer_delisted"] == 3                      # 2.01, 3.01, 5.01 of the old one
