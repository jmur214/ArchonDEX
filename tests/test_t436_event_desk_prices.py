"""T-436 — the event desk never opens a position on a price from before the day.

On 2026-12-04 the desk opened seven positions in Bio-Techne (TECH) and AES at their last
prices, two days after both were delisted: the price lookup asks for 47 days and the desk took
the newest one however old. They closed at the same price and were seven of its first eight
closed positions. ``fixtures/t436/event_shadow_book_2026_12_15.json`` is the cloud's own book
(its last two ``days`` only); the 8-K rows are the cloud's too.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Dict

import pandas as pd
import pytest

from intelligence.event_call.eightk_feed import Delisting
from paper_trader.event_shadow_book import EventShadowBook
from paper_trader.report_prices import ClosesResult, fresh_prices, last_bars, last_prices

BOOK: Dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures/t436/event_shadow_book_2026_12_15.json").read_text())
DAY = "2026-12-16"


def _gone(sym: str, filed: str = "2026-12-02") -> Dict[str, Any]:
    return {sym: [Delisting(sym, "1", "0000000001-26-000001", filed, "2.01, 3.01, 5.01")]}


GONE = {**_gone("TECH"), **_gone("AES")}


@pytest.fixture
def book(tmp_path) -> EventShadowBook:
    b = EventShadowBook(root=str(tmp_path))
    b._write(copy.deepcopy(BOOK))
    return b


def _call(sym: str = "ACME", horizon: str = "2 days", as_of: str = "2026-12-15") -> Dict[str, Any]:
    return {"as_of": as_of, "symbol": sym, "event_type": "other", "materiality": 0.9,
            "direction": "bullish", "predictions": [{"horizon": horizon}]}


def _result(**last: str) -> ClosesResult:
    return ClosesResult(closes={s: pd.Series([9.0, 10.0], index=pd.to_datetime(["2026-11-03", d]))
                                for s, d in last.items()})


# ── the price must stand for today ─────────────────────────────────────────────────────
def test_an_old_price_is_a_missing_price_with_its_date():
    r = _result(SPY=DAY, HALTED="2026-12-15", TECH="2026-12-02")
    assert fresh_prices(r, since="2026-12-15") == {"SPY": 10.0, "HALTED": 10.0}
    assert r.dropped == {"TECH": "last price is from 2026-12-02"}
    assert last_prices(r)["TECH"] == 10.0 and last_bars(r)["TECH"] == "2026-12-02"


def test_a_call_with_no_price_today_parks(tmp_path):
    b = EventShadowBook(root=str(tmp_path))
    r = _result(SPY=DAY, TECH="2026-12-02")
    s = b.record(DAY, closes=fresh_prices(r, since="2026-12-15"), calls=[_call("TECH")],
                 bars=last_bars(r), final=last_prices(r))
    assert s["n_open"] == 0
    assert any("TECH: no close → parked" in x for x in b._state()["days"][-1]["reasons"])


# ── the seven rows already in the book ─────────────────────────────────────────────────
def test_the_real_book_sets_its_seven_dead_positions_aside(book):
    s = book.record(DAY, closes={"SPY": 690.0}, calls=[], delistings=GONE)
    st = book._state()
    assert [r["symbol"] for r in st["closed"]] == ["DUK"] and s["n_closed"] == 1
    assert s["n_void"] == 7 and s["mean_excess_vs_twin"] == pytest.approx(-0.00691, abs=1e-5)
    assert [r["symbol"] for r in st["open"]] == ["FSLR", "AWK", "F", "JNJ"]
    # kept whole, with the proof
    old = [r for r in BOOK["closed"] if r["symbol"] in ("TECH", "AES")]
    assert [{k: v for k, v in r.items() if k not in ("void", "void_evidence", "was")}
            for r in st["void"]] == old
    assert all(r["void"] == "delisted" and "8-K" in r["void_evidence"] and r["was"] == "closed"
               for r in st["void"])
    assert "7 position(s) set aside" in st["days"][-1]["reasons"][0]
    assert book.promotion_gates()["n_closed_scored"] == 1


def test_it_happens_once(book):
    book.record(DAY, closes={"SPY": 690.0}, calls=[], delistings=GONE)
    s = book.record("2026-12-17", closes={"SPY": 690.0}, calls=[], delistings=GONE)
    assert s["n_void"] == 7 and not any("set aside" in r for r in book._state()["days"][-1]["reasons"])


def test_without_evidence_nothing_moves(book):
    s = book.record(DAY, closes={"SPY": 690.0}, calls=[])
    assert s["n_closed"] == 8 and "void" not in book._state() and "n_void" not in s


def test_a_row_opened_by_the_filing_day_stays(book):
    s = book.record(DAY, closes={"SPY": 690.0}, calls=[],
                    delistings={**_gone("TECH", "2026-12-04"), **_gone("AES", "2026-12-09")})
    assert s["n_closed"] == 8


def test_a_row_priced_on_its_own_day_is_never_set_aside(tmp_path):
    """A holding-company reorganisation files the same items and its ticker trades on."""
    b = EventShadowBook(root=str(tmp_path))
    b.record(DAY, closes={"ACME": 10.0, "SPY": 690.0}, bars={"ACME": DAY}, calls=[_call()],
             delistings=_gone("ACME"))
    assert b._state()["open"][0]["entry_bar"] == DAY
    b.record("2026-12-17", closes={"ACME": 10.0, "SPY": 690.0}, calls=[], delistings=_gone("ACME"))
    assert len(b._state()["open"]) == 1 and "void" not in b._state()


# ── a takeover while the position is open ──────────────────────────────────────────────
def _held(b: EventShadowBook) -> None:
    b.record(DAY, closes={"ACME": 10.0, "SPY": 100.0}, bars={"ACME": DAY}, calls=[_call()])
    b.record("2026-12-17", closes={"SPY": 100.0}, calls=[])


def test_it_closes_at_the_last_real_trade(tmp_path):
    b = EventShadowBook(root=str(tmp_path))
    _held(b)
    b.record("2026-12-18", closes={"SPY": 101.0}, calls=[], final={"ACME": 12.0, "SPY": 101.0},
             bars={"ACME": "2026-12-16", "SPY": "2026-12-18"}, delistings=_gone("ACME", "2026-12-17"))
    (row,) = b._state()["closed"]
    assert (row["exit_px"], row["exit_bar"], row["entry_bar"]) == (12.0, "2026-12-16", DAY)
    assert row["gross_ret"] == pytest.approx(0.2) and row["twin_ret"] == pytest.approx(0.01)


@pytest.mark.parametrize("gone", [{}, _gone("OTHER"), _gone("ACME", "2026-12-19"),
                                  _gone("ACME", "2026-12-15")],
                         ids=["no-filing", "another-company", "filed-later", "filed-before-entry"])
def test_a_missing_price_no_filing_explains_is_held(tmp_path, gone):
    b = EventShadowBook(root=str(tmp_path))
    _held(b)
    s = b.record("2026-12-18", closes={"SPY": 101.0}, calls=[], final={"ACME": 12.0},
                 delistings=gone)
    assert s["n_open"] == 1 and s["n_closed"] == 0
    assert any("held (degraded)" in r for r in b._state()["days"][-1]["reasons"])


# ── through the daily driver ───────────────────────────────────────────────────────────
def test_the_daily_run_uses_fresh_prices_and_the_filings(tmp_path):
    """``run_paper_cloud_day.main`` end to end (the T-412 review harness) over the cloud's own
    book, with the two filings in the run's 8-K panel."""
    import test_information_reaches_desks_t412 as h
    import test_t412_review_locks_2026_11_24 as locks
    root, s3 = tmp_path / "root", tmp_path / "s3"
    root.mkdir()
    h._seed_root(root)
    locks._seed_marks(root, locks.DAY)
    h._seed_s3_altdata(s3)
    # the harness's day is 2026-09-16: the same rows, shifted 91 days back
    text = json.dumps(BOOK)
    for d in {x for r in (*BOOK["open"], *BOOK["closed"], *BOOK["days"])
              for x in (r.get("as_of"), r.get("entry_date"), r.get("exit_date"), r.get("date")) if x}:
        text = text.replace(d, str((pd.Timestamp(d) - pd.Timedelta(days=91)).date()))
    state = s3 / "paper_state/data/state/event_shadow_book.json"
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(text)
    (root / "data/state").mkdir(parents=True, exist_ok=True)
    (root / "data/state/event_shadow_book.json").write_text(text)
    import paper_trader.event_shadow_book as esb
    seen: Dict[str, Any] = {}
    real = esb.EventShadowBook.record

    def spy(self, trade_date, **kw):
        seen.update(kw)
        return real(self, trade_date, **kw)
    import paper_trader.report_prices as rp
    fetch = rp.fetch_closes

    def one_stale(client, symbols, **kw):          # FSLR is open in the book; its last bar is old
        r = fetch(client, symbols, **kw)
        if "FSLR" in set(symbols):
            r.closes["FSLR"] = pd.Series([200.0], index=pd.to_datetime(["2026-08-20"]))
            r.dropped["TECH"] = "no price returned"        # its own filing explains that
        return r

    def patch(mp: pytest.MonkeyPatch) -> None:
        mp.setattr(esb.EventShadowBook, "record", spy)
        mp.setattr(rp, "fetch_closes", one_stale)
        import intelligence.event_call.eightk_feed as feed
        mp.setattr(feed, "load_delistings", lambda p: seen.update(panel=p) or
                   {**_gone("TECH", "2026-09-02"), **_gone("AES", "2026-09-02")})
    got = locks._main(tmp_path, patch=patch, armed=False, cloud=locks.SimCloud(s3, root))
    assert got["raised"] is None, got["err"][-1500:]
    assert seen["panel"] == root / "data/macro_data/alt/edgar_8k_items.parquet"
    assert "SPY" in seen["closes"] and "FSLR" not in seen["closes"]
    assert seen["final"]["FSLR"] == 200.0 and seen["bars"]["FSLR"] == "2026-08-20"
    (told,) = [x for x in got["hb"]["source_register"]["problems"] if x.startswith("event_desk")]
    assert "'FSLR': 'last price is from 2026-08-20'" in told and "TECH" not in told, told
    line = next(ln for ln in got["out"].splitlines() if "EVENT-DESK[event_desk]" in ln)
    assert "closed=1 void=7" in line, line
