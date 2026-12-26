"""tests/test_pm_desk.py — the PM desk (intelligence/pm_desk, paper_trader/pm_constructor,
scripts/run_pm_desk). Everything runs offline: prices are synthetic, the model is a fake
session, the SEC reader is a dict.

What these lock, in the order the desk works:
  schema      a call with no exit, too much weight or an unexplained empty book files nothing
  book        stops fire by rule and exit the next session; a stale call trades stops only;
              the replayed NAV is measured against SPY
  tools       statistics are right, fundamentals respect the filing date, a tool with no
              reader is not offered
  adapter     the request carries effort and nothing the model rejects; thinking blocks go
              back unchanged; the call cap keeps the conversation well-formed
  service     governor first; drops are recorded; a majority drop or a daily over-turn voids
  constructor look-ahead impossible; fail-closed; never a blind order
  runner      the default is a dry run that spends nothing
"""
import datetime as dt
import json

import numpy as np
import pandas as pd
import pytest
import requests

from intelligence.analyst.cost_governor import CostGovernor, GovernorConfig
from intelligence.pm_desk import pm_book, pm_service
from intelligence.pm_desk.pm_adapter import CAP_MESSAGE, PMCallError, make_pm_call
from intelligence.pm_desk.pm_schema import validate_portfolio_call
from intelligence.pm_desk.pm_tools import (
    PMData, build_pm_tools, filings_from_submissions, fundamentals_from_facts,
    make_cik_of, make_news_fn, stats_table, unavailable_tools)
from paper_trader.pm_constructor import PMConstructor

DAYS = pd.bdate_range("2025-06-02", "2026-12-04")          # ~395 sessions
AS_OF = "2026-11-27"                                        # a Friday
SHA = "a" * 64


def _series(start, drift, days=DAYS):
    return pd.Series(start * np.cumprod(np.full(len(days), 1.0 + drift)), index=days)


@pytest.fixture
def closes():
    c = {"SPY": _series(400.0, 0.0004), "AAA": _series(50.0, 0.0015),
         "BBB": _series(80.0, -0.0005), "CCC": _series(20.0, 0.0008),
         "DDD": _series(120.0, 0.0002)}
    return c


def _pos(sym, w, stop=0.15, review="2027-01-29", **kw):
    return {"symbol": sym, "target_weight": w,
            "thesis": f"{sym} compounds faster than the index on rising margins",
            "entry_basis": "breakout on results",
            "exit": {"stop_loss_pct": stop, "review_by": review,
                     "invalidation": "two quarters of falling revenue"},
            "horizon_days": 180, "conviction": 0.6, **kw}


def _call(as_of, positions, mode="weekly_review", **kw):
    d = {"as_of": as_of, "mode": mode,
         "market_view": "A steady uptrend with narrow leadership.",
         "positions": positions, "changes": "",
         "provenance": {"model_id_requested": "m", "model_id_served": "m",
                        "prompt_version": "pm/v1", "prompt_sha256": SHA,
                        "input_bundle_sha256": SHA},
         "usage": {"input_tokens": 1, "output_tokens": 1, "cost_usd": 0.0}, **kw}
    call, err = validate_portfolio_call(d)
    assert call is not None, err
    return call.model_dump()


def _stamped(as_of, positions, closes, **kw):
    kept, rej = pm_book.stamp_entries(positions, prev_call=None, closes=closes, as_of=as_of)
    assert not rej
    return _call(as_of, kept, **kw)


# ── schema ─────────────────────────────────────────────────────────────────────
def _raw(positions, **kw):
    return {**_call(AS_OF, [_pos("AAA", 0.1)]), "positions": positions, **kw}


def test_schema_accepts_a_whole_book_and_derives_cash():
    call, err = validate_portfolio_call(_raw([_pos("AAA", 0.2), _pos("BBB", 0.15)]))
    assert err is None and call.cash_weight == pytest.approx(0.65)


@pytest.mark.parametrize("positions,needle", [
    ([_pos("AAA", 0.25)], "target_weight"),                        # > 20% a name
    ([_pos("AAA", 0.1), _pos("AAA", 0.1)], "twice"),               # duplicate
    ([_pos(s, 0.2) for s in "ABCDEF"], "sum"),                     # 120% gross
    ([_pos("AAA", 0.1, review="2026-11-27")], "review_by"),        # not after as_of
    ([_pos("AAA", 0.1, review="2028-06-01")], "horizon"),          # beyond horizon+30d
    ([_pos("AAA", 0.1, stop=0.01)], "stop_loss_pct"),              # a stop that is noise
    ([], "no_position_reason"),                                    # empty, unexplained
])
def test_schema_voids_a_bad_book(positions, needle):
    call, err = validate_portfolio_call(_raw(positions))
    assert call is None and needle in err


def test_schema_position_without_an_exit_is_void():
    p = _pos("AAA", 0.1)
    p.pop("exit")
    assert validate_portfolio_call(_raw([p]))[0] is None


def test_schema_allows_an_explained_empty_book():
    call, _ = validate_portfolio_call(_raw([], no_position_reason="nothing clears the bar"))
    assert call is not None and call.cash_weight == 1.0


# ── book ───────────────────────────────────────────────────────────────────────
def test_banded_weights_trades_opens_closes_and_only_large_drifts():
    out = pm_book.banded_weights({"A": 0.10, "B": 0.10, "C": 0.10},
                                 {"A": 0.11, "B": 0.14, "D": 0.05}, band=0.02)
    assert out == {"A": 0.11, "B": 0.10, "C": 0.10}       # A inside band; B re-sized; D sold


def test_banded_weights_never_ask_for_more_than_the_book_holds():
    """Five names at 20%; one falls 30%. Leaving the four winners alone (21.3% each, inside
    the band) AND topping the loser up to 20% would be 105% of the book. The targets fit,
    so the book is traded to them."""
    targets = {s: 0.2 for s in "ABCDE"}
    drifted = {**{s: 0.2 / 0.94 for s in "ABCD"}, "E": 0.14 / 0.94}
    out = pm_book.banded_weights(targets, drifted, band=0.02)
    assert out == targets and sum(out.values()) <= 1.0 + 1e-12
    # with room to spare the band still applies
    roomy = pm_book.banded_weights({s: 0.15 for s in "ABCDE"},
                                   {**{s: 0.16 for s in "ABCD"}, "E": 0.10}, band=0.02)
    assert roomy["A"] == 0.16 and roomy["E"] == 0.15
    # a full book filled a hair above the price it was sized at, with nothing to buy, is
    # left alone — not re-traded in every name the next day
    full = {s: 0.2 for s in "ABCDE"}
    over = {s: 0.201 for s in "ABCDE"}
    assert pm_book.banded_weights(full, over, band=0.02) == over


def test_replay_cash_never_goes_negative_when_a_holding_falls(closes):
    d0, fall = DAYS[-8], DAYS[-4]
    for i, sym in enumerate("VWXYZ"):
        closes[sym] = _series(30.0 + i, 0.0)
    closes["Z"][closes["Z"].index >= fall] *= 0.70          # −30%, inside its 50% stop
    call = _stamped(str(d0.date()), [_pos(s, 0.2, stop=0.5) for s in "VWXYZ"], closes)
    book = pm_book.replay([call], closes, upto=DAYS[-1])
    assert book.cash_weight >= -1e-9
    assert sum(p["weight"] for p in book.positions) <= 1.0 + 1e-6


def test_stop_fires_on_the_first_close_at_or_below_the_level(closes):
    s = closes["AAA"].copy()
    ref_day, hit_day = DAYS[-30], DAYS[-20]
    s[s.index >= hit_day] = float(s[ref_day]) * 0.84      # −16% from the reference
    p = _pos("AAA", 0.1, stop=0.15, entry_ref_date=str(ref_day.date()),
             entry_ref_price=float(s[ref_day]))
    assert pm_book.stop_date(p, s, DAYS[-21]) is None
    assert pm_book.stop_date(p, s, DAYS[-1]) == str(hit_day.date())


def test_stop_reference_follows_the_panel_basis_after_a_split(closes):
    """A stamped pre-split price must not fire a stop: the reference is re-read from the
    (re-adjusted) panel at the entry date."""
    s = closes["AAA"] / 4.0                                # the panel after a 4:1 split
    ref_day = DAYS[-30]
    p = _pos("AAA", 0.1, entry_ref_date=str(ref_day.date()),
             entry_ref_price=float(closes["AAA"][ref_day]))   # stamped on the OLD basis
    assert pm_book.stop_date(p, s, DAYS[-1]) is None


def test_replay_measures_the_book_against_spy(closes):
    d0 = str(DAYS[-40].date())
    call = _stamped(d0, [_pos("AAA", 0.2), _pos("CCC", 0.2)], closes)
    book = pm_book.replay([call], closes, upto=DAYS[-1])
    s = book.summary()
    assert s["n_open"] == 2 and s["since"] == d0
    # entered at the close of the session after as_of, so 38 sessions are earned
    n = 38
    exp = 1 + 0.2 * (1.0015 ** n - 1) + 0.2 * (1.0008 ** n - 1)
    # the turnover cost is charged once, at entry, and nothing is re-sized afterwards —
    # tight enough that half the cost, or none, would fail
    assert book.nav.iloc[-1] == pytest.approx(exp * (1 - 0.4 * 5e-4), rel=1e-9)
    free = pm_book.replay([call], closes, upto=DAYS[-1], cost_bps=0.0)
    assert free.nav.iloc[-1] == pytest.approx(exp, rel=1e-9)
    assert s["spy_return"] == pytest.approx(1.0004 ** 39 - 1, abs=1e-4)
    assert s["excess_return"] == pytest.approx(s["book_return"] - s["spy_return"], abs=1e-4)
    assert book.cash_weight == pytest.approx(0.6, abs=0.02)


def test_replay_stop_exits_next_session_and_is_recorded_as_a_stop(closes):
    d0 = DAYS[-40]
    hit = DAYS[-20]
    closes["AAA"][closes["AAA"].index >= hit] = float(closes["AAA"][d0]) * 0.80
    call = _stamped(str(d0.date()), [_pos("AAA", 0.2, stop=0.15), _pos("CCC", 0.2)], closes)
    book = pm_book.replay([call], closes, upto=DAYS[-1])
    assert [p["symbol"] for p in book.positions] == ["CCC"]
    (trip,) = book.closed
    assert trip["symbol"] == "AAA" and trip["reason"] == "stop"
    assert trip["exit_date"] == str(DAYS[-19].date())       # the session AFTER the hit
    assert trip["return"] < -0.15 and trip["excess_return"] < 0
    # ...and the stop is inside the cool-off for the next few sessions only
    sess = list(closes["SPY"].index)
    early = pm_book.replay([call], closes, upto=DAYS[-18])
    assert "AAA" in early.recently_stopped(sess)
    assert "AAA" not in book.recently_stopped(sess)


def test_replay_a_stale_call_trades_stops_only(closes):
    """Sixty sessions after the only call: nothing is re-sized or liquidated (a halt never
    sells), but a stop that is hit still exits."""
    d0, hit = DAYS[-60], DAYS[-15]
    closes["CCC"][closes["CCC"].index >= hit] = float(closes["CCC"][d0]) * 0.8
    closes["AAA"] = closes["AAA"] * np.where(closes["AAA"].index >= DAYS[-30], 1.3, 1.0)
    call = _stamped(str(d0.date()), [_pos("AAA", 0.2), _pos("CCC", 0.2, stop=0.15)], closes)
    book = pm_book.replay([call], closes, upto=DAYS[-1])
    assert book.stale_call is True
    (aaa,) = book.positions
    assert aaa["symbol"] == "AAA" and aaa["weight"] > 0.25    # drifted up, NOT re-sized
    assert [(c["symbol"], c["reason"]) for c in book.closed] == [("CCC", "stop")]
    # the same book while the call was fresh WOULD have been re-sized to its 20% target
    fresh = pm_book.replay([call], closes, upto=DAYS[-1], max_age_days=10_000)
    assert fresh.positions[0]["weight"] < 0.22


def test_replay_refuses_a_record_with_no_spy(closes):
    closes.pop("SPY")
    with pytest.raises(ValueError):
        pm_book.replay([], closes, upto=DAYS[-1])


def test_replay_refuses_a_panel_that_cannot_carry_the_record(closes):
    """A called name with no prices must not be replayed around (the book would simply not
    hold it and the return would be a different number), and a panel that starts after the
    first call must not read as an empty book."""
    call = _stamped(str(DAYS[-40].date()), [_pos("AAA", 0.2), _pos("CCC", 0.2)], closes)
    whole = pm_book.replay([call], closes, upto=DAYS[-1]).summary()
    assert whole["n_open"] == 2
    with pytest.raises(ValueError, match=r"no closes for called names \['AAA'\]"):
        pm_book.replay([call], {k: v for k, v in closes.items() if k != "AAA"},
                       upto=DAYS[-1])
    late = {k: v[v.index > DAYS[-30]] for k, v in closes.items()}
    with pytest.raises(ValueError, match="starts after the first call"):
        pm_book.replay([call], late, upto=DAYS[-1])


def test_stamp_entries_carries_fresh_stamps_blocks_and_refuses_the_unpriceable(closes):
    prev = _stamped(str(DAYS[-10].date()), [_pos("AAA", 0.1)], closes)
    kept, rej = pm_book.stamp_entries(
        [_pos("AAA", 0.1), _pos("BBB", 0.1), _pos("CCC", 0.1), _pos("ZZZ", 0.1)],
        prev_call=prev, closes=closes, as_of=AS_OF, blocked={"CCC": "2026-11-25"})
    by = {p["symbol"]: p for p in kept}
    assert by["AAA"]["entry_ref_date"] == str(DAYS[-10].date())          # carried
    assert by["BBB"]["entry_ref_date"] == AS_OF                          # fresh
    assert by["BBB"]["entry_ref_price"] == pytest.approx(
        float(closes["BBB"][pd.Timestamp(AS_OF)]), abs=1e-3)
    assert {r["symbol"]: r["reason"].split(":")[0] for r in rej} == {
        "CCC": "stopped_cooloff", "ZZZ": "no_price_at_as_of"}


# ── tools ──────────────────────────────────────────────────────────────────────
def test_stats_table_numbers(closes):
    st = stats_table(closes, AS_OF)
    assert st.loc["AAA", "ret_1m"] == pytest.approx(1.0015 ** 21 - 1, rel=1e-6)
    assert st.loc["AAA", "rel_6m"] == pytest.approx(
        (1.0015 ** 126 - 1) - (1.0004 ** 126 - 1), rel=1e-6)
    assert st.loc["BBB", "vs_200d"] < 0 < st.loc["AAA", "vs_200d"]
    assert st.loc["AAA", "from_52w_high"] == pytest.approx(0.0, abs=1e-12)
    # [NN-FP-GUARDS]: a constant-growth series has ~zero vol — reported as missing, not 0
    assert np.isnan(st.loc["AAA", "vol_3m"])
    assert str(st.loc["AAA", "last_date"].date()) == AS_OF     # nothing after as_of leaks


def test_stats_short_history_is_missing_not_zero(closes):
    closes["NEW"] = _series(10.0, 0.001, DAYS[-30:])
    st = stats_table(closes, DAYS[-1])
    assert np.isnan(st.loc["NEW", "ret_12m"]) and np.isfinite(st.loc["NEW", "ret_1m"])
    # 30 bars are not a 50- or 200-day average
    assert np.isnan(st.loc["NEW", "vs_200d"]) and np.isnan(st.loc["NEW", "vs_50d"])
    assert np.isfinite(st.loc["AAA", "vs_200d"])


def test_stats_of_a_symbol_that_stopped_trading_are_missing_not_a_flat_zero(closes):
    closes["HALT"] = _series(10.0, 0.001, DAYS[:-60])        # last bar 60 sessions ago
    st = stats_table(closes, DAYS[-1])
    assert str(st.loc["HALT", "last_date"].date()) == str(DAYS[-61].date())
    assert np.isfinite(st.loc["HALT", "last"])
    for k in ("ret_1w", "ret_1m", "ret_12m", "rel_6m", "vs_50d", "from_52w_high", "max_dd_12m"):
        assert np.isnan(st.loc["HALT", k]), k
    assert np.isfinite(st.loc["AAA", "ret_1m"])


def test_weekly_history_is_dated_by_the_session_it_closed_on(closes):
    wed = "2026-12-02"
    data = PMData(as_of=wed, closes=pm_service.closes_upto(closes, wed),
                  universe=["AAA"])
    out, err = build_pm_tools(data).execute("price_history", {"ticker": "AAA", "n": 3})
    assert not err
    dates = [d for d, _ in json.loads(out)["closes"]]
    assert dates == ["2026-11-20", "2026-11-27", wed]        # never a Friday still to come


def _data(closes, **kw):
    return PMData(as_of=AS_OF, closes=pm_service.closes_upto(closes, AS_OF),
                  universe=["AAA", "BBB", "CCC", "DDD"], **kw)


def test_screen_ranks_filters_and_stays_inside_the_universe(closes):
    closes["OUT"] = _series(10.0, 0.003)                    # priced but not in the universe
    tools = build_pm_tools(_data(closes))
    text, err = tools.execute("screen_universe", {"sort_by": "ret_6m", "limit": 2})
    rows = json.loads(text)["rows"]
    assert not err and [r["symbol"] for r in rows] == ["AAA", "CCC"]
    text, _ = tools.execute("screen_universe", {"sort_by": "ret_6m", "trend": "below_200d"})
    assert [r["symbol"] for r in json.loads(text)["rows"]] == ["BBB"]
    text, _ = tools.execute("screen_universe", {"sort_by": "nonsense"})
    assert "error" in json.loads(text)


def test_price_tools_name_what_they_cannot_price(closes):
    tools = build_pm_tools(_data(closes))
    out = json.loads(tools.execute("price_stats", {"tickers": ["aaa", "NOPE"]})[0])
    assert out[0]["symbol"] == "AAA" and out[0]["ret_3m"] > 0 and "error" in out[1]
    hist = json.loads(tools.execute("price_history", {"ticker": "AAA", "bars": "daily",
                                                      "n": 5})[0])
    assert len(hist["closes"]) == 5 and hist["closes"][-1][0] == AS_OF


def test_a_tool_with_no_reader_is_not_offered(closes):
    tools = build_pm_tools(_data(closes))
    names = {t["name"] for t in tools.specs()}
    assert names == {"screen_universe", "price_stats", "price_history", "track_record"}
    assert unavailable_tools(tools) == ["event_calls", "filings", "fundamentals", "news",
                                        "rates"]
    text, err = tools.execute("fundamentals", {"ticker": "AAA"})
    assert err and "unknown tool" in text


def _fact(start, end, val, filed):
    return {"start": start, "end": end, "val": val, "filed": filed, "form": "10-K"}


FACTS = {"entityName": "Acme Corp", "facts": {
    "us-gaap": {
        "Revenues": {"units": {"USD": [
            _fact("2023-01-01", "2023-12-31", 1000, "2024-02-10"),
            _fact("2024-01-01", "2024-12-31", 1200, "2025-02-10"),
            _fact("2025-01-01", "2025-12-31", 1500, "2026-02-10"),
            _fact("2025-07-01", "2025-09-30", 380, "2025-11-01"),
            _fact("2026-07-01", "2026-09-30", 475, "2026-11-01"),
            _fact("2026-10-01", "2026-12-31", 999, "2027-02-10"),      # the future
        ]}},
        "NetIncomeLoss": {"units": {"USD": [
            _fact("2025-01-01", "2025-12-31", 300, "2026-02-10")]}},
        "StockholdersEquity": {"units": {"USD": [
            {"end": "2026-09-30", "val": 900, "filed": "2026-11-01"}]}}},
    "dei": {"EntityCommonStockSharesOutstanding": {"units": {"shares": [
        {"end": "2026-10-25", "val": 100, "filed": "2026-11-01"}]}}}}}


def test_fundamentals_respect_the_filing_date_and_derive_growth_and_valuation():
    f = fundamentals_from_facts(FACTS, AS_OF, last_px=60.0)
    rev = f["annual"]["revenue"]
    assert [r["value"] for r in rev] == [1000, 1200, 1500]
    assert all(r["value"] != 999 for r in f["quarterly"]["revenue"])     # filed after as_of
    d = f["derived"]
    assert d["revenue_yoy_annual"] == pytest.approx(0.25)
    assert d["revenue_yoy_latest_quarter"] == pytest.approx(0.25)
    assert d["net_margin_fy"] == pytest.approx(0.2)
    assert d["market_cap"] == 6000 and d["price_to_earnings_fy"] == 20.0
    assert d["price_to_sales_fy"] == 4.0
    # before the 2025 annual report was filed, 2025 is not visible
    early = fundamentals_from_facts(FACTS, "2026-01-15", last_px=60.0)
    assert [r["value"] for r in early["annual"]["revenue"]] == [1000, 1200]


def test_fundamentals_say_so_when_there_are_none():
    assert "error" in fundamentals_from_facts({"facts": {}}, AS_OF, 10.0)


def test_filings_list_and_the_next_earnings_estimate_is_labelled_an_estimate():
    doc = {"name": "Acme", "filings": {"recent": {
        "form": ["8-K", "4", "10-Q", "8-K", "8-K"],
        "filingDate": ["2026-12-01", "2026-11-20", "2026-11-01", "2026-10-28", "2026-07-29"],
        "reportDate": ["", "", "2026-09-30", "", ""],
        "items": ["7.01", "", "", "2.02,9.01", "2.02"]}}}
    out = filings_from_submissions(doc, AS_OF, 10)
    assert [f["filed"] for f in out["filings"]] == ["2026-11-01", "2026-10-28", "2026-07-29"]
    assert out["last_earnings_release"] == "2026-10-28"
    assert out["next_earnings_ESTIMATE"] == "2027-01-27"
    assert out["insider_form4_count_90d"] == 1


def test_sec_tools_resolve_the_ticker_and_fail_closed_on_an_unknown_one(closes):
    seen = []

    def get(url):
        seen.append(url)
        return FACTS

    cik_of = make_cik_of({"data": {"0": {"cik_str": 1234, "ticker": "AAA"},
                                   "1": {"cik_str": 77, "ticker": "BRK-B"}}})
    assert cik_of("BRK.B") == 77 and cik_of("NOPE") is None
    tools = build_pm_tools(_data(closes, sec_get_json=get, cik_of=cik_of))
    out = json.loads(tools.execute("fundamentals", {"ticker": "aaa"})[0])
    assert out["symbol"] == "AAA" and out["entity"] == "Acme Corp"
    assert seen == ["https://data.sec.gov/api/xbrl/companyfacts/CIK0000001234.json"]
    assert "error" in json.loads(tools.execute("fundamentals", {"ticker": "BBB"})[0])

    def boom(url):
        raise RuntimeError("sec down")
    tools = build_pm_tools(_data(closes, sec_get_json=boom, cik_of=cik_of))
    text, err = tools.execute("filings", {"ticker": "AAA"})
    assert err and text == "error: RuntimeError"            # an error result, not a value


def test_news_is_newest_first_and_cut_at_the_cutoff():
    panel = pd.DataFrame({
        "created_at": pd.to_datetime(["2026-11-25 09:00", "2026-11-26 09:00",
                                      "2026-11-27 15:00", "2026-11-28 09:00"], utc=True),
        "symbols": [["AAA"], ["BBB"], ["AAA", "CCC"], ["AAA"]],
        "headline": ["old", "other", "new", "future"], "content": ["", "", "", ""]})
    fn = make_news_fn(panel, "2026-11-28")
    assert [r["headline"] for r in fn("AAA", 5)] == ["new", "old"]
    assert [r["headline"] for r in fn(None, 2)] == ["new", "other"]


# ── adapter ────────────────────────────────────────────────────────────────────
SETTINGS = {"api": {"base_url": "https://api.anthropic.com", "messages_path": "/v1/messages",
                    "anthropic_version": "2023-06-01", "timeout_seconds": 60},
            "tiers": {"pm": {"model_id": "claude-opus-5-5", "effort": "high",
                             "max_output_tokens": 16000, "timeout_seconds": 600,
                             "price_per_mtok_input_usd": 4.0,
                             "price_per_mtok_output_usd": 20.0,
                             "price_per_mtok_cache_write_usd": 5.0,
                             "price_per_mtok_cache_read_usd": 0.2}}}


class _Resp:
    def __init__(self, body, status=200):
        self._b, self.status_code, self.text = body, status, json.dumps(body)

    def json(self):
        return self._b


class FakeSession:
    def __init__(self, replies):
        self.replies, self.bodies, self.timeouts = list(replies), [], []

    def post(self, url, headers=None, json=None, timeout=None):
        import copy
        self.bodies.append(copy.deepcopy(json))
        self.timeouts.append(timeout)
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r if isinstance(r, _Resp) else _Resp(r)


def _tool_turn(*names, usage=None):
    content = [{"type": "thinking", "thinking": "", "signature": "sig-1"}]
    content += [{"type": "tool_use", "id": f"tu_{i}_{n}", "name": n, "input": {"limit": 1}}
                for i, n in enumerate(names)]
    return {"model": "claude-opus-5-5", "stop_reason": "tool_use", "content": content,
            "usage": usage or {"input_tokens": 100, "output_tokens": 50}}


def _final(text, stop="end_turn"):
    return {"model": "claude-opus-5-5", "stop_reason": stop,
            "content": [{"type": "text", "text": text}],
            "usage": {"input_tokens": 10, "output_tokens": 500,
                      "cache_creation_input_tokens": 1_000_000,
                      "cache_read_input_tokens": 1_000_000}}


def _call_adapter(replies, max_calls=5, monkeypatch=None, waits=None, **kw):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    sess = FakeSession(replies)
    ran = []

    def execute(name, inp):
        ran.append(name)
        return f"result of {name}", False

    call = make_pm_call("pm", settings=SETTINGS, session=sess,
                        sleep=(waits if waits is not None else []).append, **kw)
    out = call("PROMPT", "{}", 16000, [{"name": "news"}], execute, max_calls)
    return out, sess, ran


def test_adapter_sends_what_the_model_accepts_and_nothing_it_rejects(monkeypatch):
    out, sess, ran = _call_adapter([_tool_turn("news"), _final('{"ok":1}')],
                                   monkeypatch=monkeypatch)
    b0, b1 = sess.bodies
    assert b0["model"] == "claude-opus-5-5" and b0["output_config"] == {"effort": "high"}
    assert b0["cache_control"] == {"type": "ephemeral"} and b0["max_tokens"] == 16000
    for banned in ("temperature", "top_p", "top_k", "tool_choice", "thinking"):
        assert banned not in b0
    assert sess.timeouts == [600, 600]
    # the assistant turn went back UNCHANGED — the thinking block and its signature too
    assert b1["messages"][1] == {"role": "assistant", "content": _tool_turn("news")["content"]}
    assert b1["messages"][2]["content"][0] == {
        "type": "tool_result", "tool_use_id": "tu_0_news", "content": "result of news",
        "is_error": False}
    assert out["text"] == '{"ok":1}' and out["n_tool_calls"] == 1 and ran == ["news"]
    assert out["stopped"] == "end_turn" and out["stop_reason"] == "end_turn"
    # cost: hop 1 100 in + 50 out; hop 2 10 in + 500 out + 1M cache write + 1M cache read
    assert out["usage"]["cost_usd"] == pytest.approx(
        (110 * 4 + 550 * 20) / 1e6 + 5.0 + 0.2, abs=1e-6)
    assert out["usage"]["input_tokens"] == 110 + 2_000_000


def test_adapter_at_the_cap_answers_every_tool_use_and_keeps_the_tools(monkeypatch):
    out, sess, ran = _call_adapter(
        [_tool_turn("news", "news"), _tool_turn("news"), _final("{}")],
        max_calls=1, monkeypatch=monkeypatch)
    assert ran == ["news"] and out["n_tool_calls"] == 1 and out["stopped"] == "max_calls"
    first_results = sess.bodies[1]["messages"][2]["content"]
    assert [r["is_error"] for r in first_results] == [False, True]
    assert first_results[1]["content"] == CAP_MESSAGE
    capped = sess.bodies[2]["messages"][4]["content"]
    assert len(capped) == 1 and capped[0]["is_error"] and capped[0]["tool_use_id"] == "tu_0_news"
    assert all("tools" in b for b in sess.bodies)            # never dropped mid-conversation


def test_adapter_refusal_and_runaway_loops_return_no_text(monkeypatch):
    refusal = {"model": "m", "stop_reason": "refusal", "content": [], "usage": {}}
    out, _, _ = _call_adapter([refusal], monkeypatch=monkeypatch)
    assert out["text"] == "" and out["stopped"] == "refusal"
    out, sess, _ = _call_adapter([_tool_turn("news")] * 20, max_calls=2,
                                 monkeypatch=monkeypatch)
    assert out["stopped"] == "loop_exhausted" and out["text"] == ""
    assert len(sess.bodies) == 2 + 3 + 1                     # bounded


def test_adapter_resumes_a_paused_turn_and_never_sends_an_empty_one(monkeypatch):
    paused = {"model": "m", "stop_reason": "pause_turn",
              "content": [{"type": "text", "text": "working"}], "usage": {}}
    out, sess, _ = _call_adapter([paused, _final("{}")], monkeypatch=monkeypatch)
    assert out["text"] == "{}" and sess.bodies[1]["messages"][1]["role"] == "assistant"
    empty = {**paused, "content": []}
    out, sess, _ = _call_adapter([empty, _final("{}")], monkeypatch=monkeypatch)
    assert out["text"] == "{}" and len(sess.bodies[1]["messages"]) == 1


def test_adapter_retries_a_transient_failure_and_keeps_the_paid_hops(monkeypatch):
    """One overloaded response must not throw away the hops already paid for."""
    busy = _Resp({"error": "overloaded"}, 529)
    waits = []
    out, sess, ran = _call_adapter([_tool_turn("news"), busy, busy, _final("{}")],
                                   monkeypatch=monkeypatch, waits=waits)
    assert out["text"] == "{}" and ran == ["news"] and len(sess.bodies) == 4
    assert waits == [5.0, 20.0]
    # the same request is re-sent, not a new conversation
    assert sess.bodies[1]["messages"] == sess.bodies[2]["messages"] == sess.bodies[3]["messages"]


def test_adapter_failure_carries_what_the_earlier_hops_cost(monkeypatch):
    busy = _Resp({"error": "overloaded"}, 529)
    with pytest.raises(PMCallError, match="anthropic 529") as e:
        _call_adapter([_tool_turn("news"), busy, busy, busy], monkeypatch=monkeypatch)
    assert e.value.usage["cost_usd"] == pytest.approx((100 * 4 + 50 * 20) / 1e6)
    assert e.value.n_tool_calls == 1 and e.value.n_hops == 2
    # a request the API rejects outright is not retried
    waits = []
    with pytest.raises(PMCallError, match="anthropic 400"):
        _call_adapter([_Resp({"error": "bad"}, 400), _final("{}")], monkeypatch=monkeypatch,
                      waits=waits)
    assert waits == []
    # a 200 that cannot be read still reports what the hops before it cost
    class _Garbled(_Resp):
        def json(self):
            raise ValueError("not json")
    with pytest.raises(PMCallError, match="unreadable body") as e:
        _call_adapter([_tool_turn("news"), _Garbled({})], monkeypatch=monkeypatch)
    assert e.value.usage["cost_usd"] > 0
    # a connection that never opened is retried; a read timeout (possibly billed) is not
    out, sess, _ = _call_adapter([requests.exceptions.ConnectionError("reset"), _final("{}")],
                                 monkeypatch=monkeypatch)
    assert out["text"] == "{}" and len(sess.bodies) == 2
    with pytest.raises(PMCallError, match="ReadTimeout"):
        _call_adapter([requests.exceptions.ReadTimeout("slow"), _final("{}")],
                      monkeypatch=monkeypatch)


def test_adapter_past_its_cost_ceiling_runs_no_more_tools(monkeypatch):
    """The governor checks a projection before the call; this bounds the call itself."""
    dear = _tool_turn("news", usage={"input_tokens": 0, "output_tokens": 100_000})   # $2.00
    out, sess, ran = _call_adapter([dear, _final("{}")], monkeypatch=monkeypatch,
                                   max_cost_usd=1.9)
    assert ran == [] and out["n_tool_calls"] == 0 and out["stopped"] == "cost_cap"
    told = sess.bodies[1]["messages"][2]["content"][0]
    assert told["is_error"] and told["content"] == CAP_MESSAGE and out["text"] == "{}"
    # ...and a model that keeps asking anyway is cut off after three more turns
    cheap = _tool_turn("news", usage={"input_tokens": 0, "output_tokens": 1_000})    # $0.02
    out, sess, ran = _call_adapter([dear] + [cheap] * 20, max_calls=50, monkeypatch=monkeypatch,
                                   max_cost_usd=1.9)
    assert out["stopped"] == "loop_exhausted" and ran == [] and len(sess.bodies) == 4
    # past one and a half times the ceiling nothing more is sent at all: what is booked
    # before the call (HARD_COST x the ceiling) can be passed by one turn and no more
    out, sess, ran = _call_adapter([dear] * 20, max_calls=50, monkeypatch=monkeypatch,
                                   max_cost_usd=2.0)
    assert out["stopped"] == "loop_exhausted" and len(sess.bodies) == 2      # $2, then $4 > $3
    # under the ceiling nothing changes
    out, _, ran = _call_adapter([dear, _final("{}")], monkeypatch=monkeypatch, max_cost_usd=5.0)
    assert ran == ["news"] and out["stopped"] == "end_turn"


def test_adapter_needs_a_key_and_refuses_a_live_call_under_pytest(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="not set"):
        make_pm_call("pm", settings=SETTINGS, session=FakeSession([]))("p", "{}", 1, [],
                                                                      None, 1)
    with pytest.raises(RuntimeError, match="refused under pytest"):
        make_pm_call("pm", settings=SETTINGS)("p", "{}", 1, [], None, 1)


# ── service ────────────────────────────────────────────────────────────────────
def _governor(tmp_path, budget=30.0, kill=False):
    return CostGovernor(GovernorConfig(monthly_budget_usd=budget, max_output_tokens=16000,
                                       kill_switch=kill), str(tmp_path / "spend.jsonl"))


def _reply(positions, **kw):
    return json.dumps({"market_view": "Leadership is narrow but the trend is intact.",
                       "positions": positions, "changes": "", **kw})


def _service(tmp_path, closes, text, *, mode="weekly_review", prev_call=None, book=None,
             governor=None, stop_reason="end_turn", stopped="end_turn", cost=1.25):
    data = _data(closes, book=book)
    tools = build_pm_tools(data)
    seen = {}

    def pm_call(prompt, bundle_json, cap, specs, execute, max_calls):
        seen.update(bundle=json.loads(bundle_json), cap=cap, max_calls=max_calls,
                    tools=[s["name"] for s in specs])
        execute("screen_universe", {"sort_by": "ret_6m", "limit": 3})
        return {"text": text, "model_id_served": "claude-opus-5-5", "n_tool_calls": 1,
                "stopped": stopped, "stop_reason": stop_reason, "n_hops": 2,
                "usage": {"input_tokens": 9000, "output_tokens": 2000, "cost_usd": cost}}

    prompt = tmp_path / "pm.md"
    prompt.write_text("PROMPT")
    gov = governor or _governor(tmp_path)
    res = pm_service.run_portfolio_call(
        AS_OF, mode=mode, data=data, tools=tools, prev_call=prev_call,
        prompt_path=str(prompt), pm_call=pm_call, governor=gov,
        model_id_requested="claude-opus-5-5", prompt_version="pm/v1",
        projected_cost_usd=2.5, raw_dir=str(tmp_path / "raw"), max_tool_calls=36,
        max_output_tokens=16000, now_iso="2026-11-28T14:00:00+00:00")
    return res, seen, gov


def test_service_files_a_stamped_validated_call_and_records_the_spend(tmp_path, closes):
    text = "I looked at the screen.\n" + _reply(
        [_pos("AAA", 0.2, entry_ref_price=1.0, entry_ref_date="2020-01-01"),
         _pos("ccc", 0.15)])
    res, seen, gov = _service(tmp_path, closes, text)
    assert res.status == "ok" and res.rejections is None and res.cost_usd == 1.25
    c = res.call
    assert c["as_of"] == AS_OF and c["mode"] == "weekly_review"
    by = {p["symbol"]: p for p in c["positions"]}
    assert set(by) == {"AAA", "CCC"}                        # symbol upper-cased
    # the model's own entry_ref was discarded; the desk stamped the as_of close
    assert by["AAA"]["entry_ref_date"] == AS_OF
    assert by["AAA"]["entry_ref_price"] == pytest.approx(
        float(closes["AAA"][pd.Timestamp(AS_OF)]), abs=1e-3)
    assert c["provenance"]["tool_trace"][0]["tool"] == "screen_universe"
    assert c["provenance"]["model_id_served"] == "claude-opus-5-5"
    assert gov.month_to_date_usd("2026-11") == pytest.approx(1.25)
    raw = json.loads(open(res.raw_path).read())
    assert raw["stop_reason"] == "end_turn" and raw["max_output_tokens"] == 16000
    # the bundle told the model the truth about its world
    b = seen["bundle"]
    assert b["universe"] == ["AAA", "BBB", "CCC", "DDD"] and b["mode"] == "weekly_review"
    assert b["benchmark"]["symbol"] == "SPY" and b["book"]["positions"] == []
    assert "fundamentals" in b["tools_unavailable"] and seen["max_calls"] == 36


@pytest.mark.parametrize("kw,needle", [
    ({"kill": True}, "skipped:kill_switch"), ({"budget": 2.0}, "skipped:budget_breach")])
def test_service_asks_the_governor_first_and_makes_no_call_on_a_refusal(tmp_path, closes,
                                                                         kw, needle):
    res, seen, gov = _service(tmp_path, closes, _reply([_pos("AAA", 0.1)]),
                              governor=_governor(tmp_path, **kw))
    assert res.status.startswith(needle) and res.call is None and seen == {}
    assert gov.month_to_date_usd("2026-11") == 0.0


def test_service_drops_an_outside_name_with_a_reason_and_keeps_the_rest(tmp_path, closes):
    res, _, _ = _service(tmp_path, closes, _reply([_pos("AAA", 0.2), _pos("TSLA", 0.1)]))
    assert res.status == "ok" and [p["symbol"] for p in res.call["positions"]] == ["AAA"]
    assert res.rejections == [{"symbol": "TSLA", "reason": "not_in_universe",
                               "target_weight": 0.1}]


def test_service_voids_a_call_when_most_of_it_is_rejected(tmp_path, closes):
    """A broken universe file must not turn a full book into an all-cash call."""
    res, _, gov = _service(tmp_path, closes, _reply([_pos("AAA", 0.1), _pos("TSLA", 0.2),
                                                    _pos("NVDA", 0.2)]))
    assert res.status == "invalid:firewall_rejected_majority" and res.call is None
    assert len(res.rejections) == 2 and gov.month_to_date_usd("2026-11") == 1.25


def test_service_blocks_a_buy_back_inside_the_stop_cooloff(tmp_path, closes):
    d0, hit = DAYS[-40], pd.Timestamp("2026-11-24")
    closes["BBB"][closes["BBB"].index >= hit] = float(closes["BBB"][d0]) * 0.7
    prev = _stamped(str(d0.date()), [_pos("AAA", 0.2), _pos("BBB", 0.1)], closes)
    book = pm_book.replay([prev], pm_service.closes_upto(closes, AS_OF), upto=AS_OF)
    assert [c["reason"] for c in book.closed] == ["stop"]
    res, seen, _ = _service(tmp_path, closes, _reply([_pos("AAA", 0.2), _pos("BBB", 0.1)]),
                            mode="daily_check", prev_call=prev, book=book)
    assert res.status == "ok" and [p["symbol"] for p in res.call["positions"]] == ["AAA"]
    assert res.rejections[0]["reason"].startswith("stopped_cooloff")
    assert "BBB" in seen["bundle"]["book"]["recently_stopped"]
    # AAA was carried, so it keeps its original entry reference
    assert res.call["positions"][0]["entry_ref_date"] == str(d0.date())


def test_service_voids_a_daily_check_that_re_picks_the_book(tmp_path, closes):
    prev = _stamped(str(DAYS[-10].date()), [_pos("AAA", 0.2), _pos("BBB", 0.2)], closes)
    res, _, _ = _service(tmp_path, closes, _reply([_pos("CCC", 0.2), _pos("DDD", 0.2)]),
                         mode="daily_check", prev_call=prev)
    assert res.status == "invalid:daily_turnover(0.80>0.30)" and res.call is None
    ok, _, _ = _service(tmp_path, closes, _reply([_pos("AAA", 0.2), _pos("BBB", 0.1)]),
                        mode="daily_check", prev_call=prev)
    assert ok.status == "ok"


@pytest.mark.parametrize("text,stop_reason,stopped,status", [
    ('{"market_view": "cut off mid', "max_tokens", "end_turn", "invalid:truncated"),
    ("no json here", "end_turn", "end_turn", "invalid:not_json"),
    ("", "refusal", "refusal", "skipped:refusal"),
    (json.dumps({"market_view": "x" * 30, "positions": "AAA"}), "end_turn", "end_turn",
     "invalid:positions_not_a_list"),
])
def test_service_names_why_a_reply_filed_nothing(tmp_path, closes, text, stop_reason,
                                                 stopped, status):
    res, _, gov = _service(tmp_path, closes, text, stop_reason=stop_reason, stopped=stopped)
    assert res.status == status and res.call is None and res.raw_path
    assert gov.month_to_date_usd("2026-11") == 1.25         # paid for, so recorded


def test_service_never_raises_into_the_caller(tmp_path, closes):
    def boom(*a, **k):
        raise TimeoutError("slow")
    data = _data(closes)
    (tmp_path / "p.md").write_text("P")
    res = pm_service.run_portfolio_call(
        AS_OF, mode="weekly_review", data=data, tools=build_pm_tools(data), prev_call=None,
        prompt_path=str(tmp_path / "p.md"), pm_call=boom, governor=_governor(tmp_path),
        model_id_requested="m", prompt_version="pm/v1", projected_cost_usd=1.0,
        raw_dir=str(tmp_path / "raw"), max_tool_calls=3)
    assert res.status == "skipped:model_call_error:TimeoutError" and res.call is None


def test_service_records_the_spend_of_a_loop_that_failed_part_way(tmp_path, closes):
    """Five paid hops and then an overloaded response: nothing is filed, but the money was
    spent, so it is on the ledger and the attempt has a raw archive."""
    def failed(*a, **k):
        raise PMCallError("anthropic 529: overloaded", n_tool_calls=5, n_hops=6,
                          model_id_served="claude-opus-5-5",
                          usage={"input_tokens": 50_000, "output_tokens": 4_000,
                                 "cost_usd": 0.9})
    data = _data(closes)
    (tmp_path / "p.md").write_text("P")
    gov = _governor(tmp_path)
    res = pm_service.run_portfolio_call(
        AS_OF, mode="weekly_review", data=data, tools=build_pm_tools(data), prev_call=None,
        prompt_path=str(tmp_path / "p.md"), pm_call=failed, governor=gov,
        model_id_requested="m", prompt_version="pm/v1", projected_cost_usd=1.0,
        raw_dir=str(tmp_path / "raw"), max_tool_calls=3,
        now_iso="2026-11-28T14:00:00+00:00")
    assert res.status == "skipped:model_call_error:PMCallError" and res.call is None
    assert res.cost_usd == 0.9 and gov.month_to_date_usd("2026-11") == 0.9
    raw = json.loads(Path(res.raw_path).read_text())
    assert raw["stopped"] == "model_call_error" and raw["usage"]["cost_usd"] == 0.9


def test_every_paid_attempt_keeps_its_own_raw_archive(tmp_path, closes):
    a, _, gov = _service(tmp_path, closes, "first reply, not json")
    b, _, _ = _service(tmp_path, closes, "second reply, not json", governor=gov)
    assert a.raw_path != b.raw_path
    assert json.loads(Path(a.raw_path).read_text())["response"] == "first reply, not json"
    assert json.loads(Path(b.raw_path).read_text())["attempt"] == 2
    assert len(pm_service.attempts(str(tmp_path / "raw"), AS_OF)) == 2
    assert gov.month_to_date_usd("2026-11") == 2.5


def test_the_ledger_is_append_only_and_names_a_file_that_does_not_validate(tmp_path, closes):
    call = _stamped(AS_OF, [_pos("AAA", 0.2)], closes)
    d = str(tmp_path / "calls")
    pm_service.persist_call(call, d)
    with pytest.raises(FileExistsError):
        pm_service.persist_call(call, d)
    (tmp_path / "calls" / "call_2026-11-30.json").write_text('{"as_of": "2026-11-30"}')
    calls, bad = pm_service.load_calls(d)
    assert [c["as_of"] for c in calls] == [AS_OF]
    assert len(bad) == 1 and bad[0].startswith("call_2026-11-30.json:")


# ── constructor ────────────────────────────────────────────────────────────────
TRADE = "2026-11-30"                                         # the Monday after AS_OF


def _px(closes, sym, day=AS_OF):
    return float(closes[sym][pd.Timestamp(day)])


def test_constructor_holds_with_a_reason_when_there_is_no_call(closes):
    plan = PMConstructor(trade_date=TRADE, calls=[]).construct(100_000, {"SPY": 10}, closes)
    assert plan.orders == [] and plan.degraded and plan.reject_reason.startswith("no_call")


def test_constructor_never_uses_a_call_from_the_trade_date_itself(closes):
    call = _stamped(TRADE, [_pos("AAA", 0.2, review="2027-01-29")], closes)
    plan = PMConstructor(trade_date=TRADE, calls=[call]).construct(100_000, {}, closes)
    assert plan.orders == [] and plan.reject_reason.startswith("no_call")


def test_constructor_builds_the_book_and_sells_what_the_call_does_not_list(closes):
    call = _stamped(AS_OF, [_pos("AAA", 0.2), _pos("CCC", 0.1)], closes)
    con = PMConstructor(trade_date=TRADE, calls=[call])
    assert con.fetch_universe({"SPY": 25}) == ("AAA", "CCC", "SPY")
    plan = con.construct(100_000, {"SPY": 25}, closes)
    orders = {o.ticker: (o.side, o.qty) for o in plan.orders}
    assert orders["SPY"] == ("sell", 25)                     # the account's old holding
    assert orders["AAA"] == ("buy", int(20_000 / _px(closes, "AAA")))
    assert orders["CCC"] == ("buy", int(10_000 / _px(closes, "CCC")))
    assert plan.reject_reason is None and not plan.degraded
    assert plan.call_as_of == AS_OF and plan.call_prompt_version == "pm/v1"
    # whole shares truncate toward zero: the realized weight never exceeds the request
    for t, w in (("AAA", 0.2), ("CCC", 0.1)):
        assert plan.target_qty[t] * _px(closes, t) <= w * 100_000
    assert 0 <= plan.unfilled_weight < 0.002


def test_constructor_leaves_a_name_inside_the_band_alone(closes):
    call = _stamped(AS_OF, [_pos("AAA", 0.2)], closes)
    near = int(21_000 / _px(closes, "AAA"))                  # 21% held vs 20% target
    plan = PMConstructor(trade_date=TRADE, calls=[call]).construct(
        100_000, {"AAA": near}, closes)
    assert plan.orders == [] and plan.target_qty["AAA"] == near
    far = int(26_000 / _px(closes, "AAA"))                   # 26% held → re-sized
    plan = PMConstructor(trade_date=TRADE, calls=[call]).construct(
        100_000, {"AAA": far}, closes)
    assert [(o.ticker, o.side) for o in plan.orders] == [("AAA", "sell")]


def test_constructor_sells_a_stopped_name_by_rule(closes):
    d0, hit = DAYS[-40], pd.Timestamp("2026-11-25")
    closes["AAA"][closes["AAA"].index >= hit] = float(closes["AAA"][d0]) * 0.8
    call = _stamped(str(d0.date()), [_pos("AAA", 0.2, stop=0.15), _pos("CCC", 0.1)], closes)
    later = {**call, "as_of": AS_OF}                         # the same book, re-filed fresh
    held = {"AAA": 100, "CCC": int(10_000 / _px(closes, "CCC"))}
    plan = PMConstructor(trade_date=TRADE, calls=[later]).construct(100_000, held, closes)
    assert plan.stopped == {"AAA": "2026-11-25"}
    assert [(o.ticker, o.side, o.qty) for o in plan.orders] == [("AAA", "sell", 100)]


def test_constructor_on_a_stale_call_trades_stops_only(closes):
    old = str(DAYS[-40].date())
    call = _stamped(old, [_pos("AAA", 0.2), _pos("CCC", 0.1, stop=0.15)], closes)
    plan = PMConstructor(trade_date=TRADE, calls=[call]).construct(
        100_000, {"AAA": 10, "DDD": 5}, closes)
    assert plan.reject_reason.startswith("stale_call") and plan.stops_only
    assert plan.orders == []                                 # no buys, no sells, no re-size
    # ...and when a listed name falls through its stop, that — and only that — is sold
    closes["CCC"][closes["CCC"].index >= pd.Timestamp("2026-11-25")] = \
        float(closes["CCC"][DAYS[-40]]) * 0.8
    plan = PMConstructor(trade_date=TRADE, calls=[call]).construct(
        100_000, {"AAA": 10, "CCC": 50, "DDD": 5}, closes)
    assert plan.stops_only and plan.stopped == {"CCC": "2026-11-25"}
    assert [(o.ticker, o.side, o.qty) for o in plan.orders] == [("CCC", "sell", 50)]


@pytest.mark.parametrize("equity", [0.0, -5.0, float("nan"), float("inf"), None])
def test_constructor_holds_on_an_account_value_it_cannot_size(closes, equity):
    """Zero equity used to make every target quantity 0 and sell the whole account — on a
    stale call too. A broken account value is a HOLD, never a liquidation."""
    held = {"AAA": 400, "CCC": 1000}
    fresh = _stamped(AS_OF, [_pos("AAA", 0.2), _pos("CCC", 0.1)], closes)
    stale = _stamped(str(DAYS[-60].date()), [_pos("AAA", 0.2), _pos("CCC", 0.1)], closes)
    for call in (fresh, stale):
        plan = PMConstructor(trade_date=TRADE, calls=[call]).construct(equity, held, closes)
        assert plan.orders == [] and plan.degraded
        assert plan.reject_reason.startswith("bad_equity")


def test_constructor_never_buys_more_than_the_account_holds(closes):
    """Five names at 20%, no cash, one down 30%: the top-up is paid for by trimming the
    other four, not by spending money the account does not have."""
    for i, sym in enumerate("VWXYZ"):
        closes[sym] = _series(30.0 + i, 0.0)
    call = _stamped(AS_OF, [_pos(s, 0.2, stop=0.5) for s in "VWXYZ"], closes)
    held = {s: int(20_000 / _px(closes, s)) for s in "VWXYZ"}
    closes["Z"][closes["Z"].index >= pd.Timestamp(AS_OF)] *= 0.70
    px = {s: _px(closes, s) for s in "VWXYZ"}
    equity = sum(held[s] * px[s] for s in held)              # fully invested
    plan = PMConstructor(trade_date=TRADE, calls=[call]).construct(equity, held, closes)
    assert sum(plan.target_qty[s] * px[s] for s in "VWXYZ") <= equity
    sides = {o.ticker: o.side for o in plan.orders}
    assert sides["Z"] == "buy" and all(sides[s] == "sell" for s in "VWXY")


def test_constructor_on_a_stale_call_still_stops_a_name_the_call_no_longer_lists(closes):
    """The held name was dropped by the latest call but never sold (say the account was
    halted that day). Weeks later the call is stale and the name falls through the stop it
    was last filed with: it is sold, and nothing else moves."""
    d0, d1 = DAYS[-40], DAYS[-39]
    closes["CCC"][closes["CCC"].index >= pd.Timestamp("2026-11-25")] = \
        float(closes["CCC"][d0]) * 0.8
    first = _stamped(str(d0.date()), [_pos("AAA", 0.2), _pos("CCC", 0.1, stop=0.15)], closes)
    second = _stamped(str(d1.date()), [_pos("AAA", 0.2)], closes)
    plan = PMConstructor(trade_date=TRADE, calls=[first, second]).construct(
        100_000, {"AAA": 10, "CCC": 50}, closes)
    assert plan.stops_only and plan.stopped == {"CCC": "2026-11-25"}
    assert [(o.ticker, o.side, o.qty) for o in plan.orders] == [("CCC", "sell", 50)]


def test_constructor_holds_when_a_name_cannot_be_priced(closes):
    call = _stamped(AS_OF, [_pos("AAA", 0.2)], closes)
    closes.pop("AAA")
    plan = PMConstructor(trade_date=TRADE, calls=[call]).construct(100_000, {}, closes)
    assert plan.orders == [] and plan.degraded
    assert plan.reject_reason == "missing_price:['AAA']"


def test_constructor_refuses_a_call_that_breaks_the_caps(closes):
    call = _stamped(AS_OF, [_pos("AAA", 0.2), _pos("CCC", 0.1)], closes)
    call["positions"][0]["target_weight"] = 0.6              # tampered after filing
    plan = PMConstructor(trade_date=TRADE, calls=[call]).construct(
        100_000, {"CCC": 3}, closes)
    assert plan.reject_reason.startswith("REJECTED:name AAA") and plan.orders == []
    plan = PMConstructor(trade_date=TRADE, calls=[_stamped(AS_OF, [_pos("AAA", 0.2)], closes)],
                         universe=("CCC",)).construct(100_000, {}, closes)
    assert "not in the universe" in plan.reject_reason and plan.orders == []


def test_constructor_reads_the_filed_ledger_and_reports_an_empty_book(tmp_path, closes):
    d = tmp_path / "data" / "intel" / "pm_desk" / "calls"
    pm_service.persist_call(_call(AS_OF, [], no_position_reason="nothing clears the bar"),
                            str(d))
    plan = PMConstructor(trade_date=TRADE, root=str(tmp_path)).construct(
        100_000, {"SPY": 4}, closes)
    assert plan.no_view and plan.no_view_reason == "nothing clears the bar"
    assert [(o.ticker, o.side, o.qty) for o in plan.orders] == [("SPY", "sell", 4)]


# ── runner (scripts/run_pm_desk.py) ────────────────────────────────────────────
import shutil                                                # noqa: E402
from pathlib import Path                                     # noqa: E402

from scripts import run_pm_desk as runner                    # noqa: E402

REPO = Path(__file__).resolve().parents[1]
NOW = dt.datetime(2026, 11, 30, 14, 0, tzinfo=dt.timezone.utc)   # Monday morning
UNIVERSE = ["AAA", "BBB", "CCC", "DDD", "SPY"]


@pytest.fixture
def root(tmp_path):
    """A bare app root carrying the REAL config, model settings and prompt."""
    prompt = json.loads((REPO / "config/pm_desk.json").read_text())["prompt_path"]
    for rel in ("config/pm_desk.json", "config/llm_settings.json", prompt):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, tmp_path / rel)
    return tmp_path


def _panel(closes):
    cut = pd.Timestamp(NOW.date())
    return {k: v[v.index < cut] for k, v in closes.items()}


def _short_file(root, *rows):
    """A short-interest archive in the shape the daily run keeps. A row is a dict of what
    matters to a test; the rest is an ordinary NYSE stock that arrived on time."""
    df = pd.DataFrame([{
        "accountingYearMonthNumber": 20261113, "symbolCode": "AAA", "issueName": "AAA Inc.",
        "issuerServicesGroupExchangeCode": "A", "marketClassCode": "NYSE",
        "currentShortPositionQuantity": 1_100_000, "previousShortPositionQuantity": 1_000_000,
        "stockSplitFlag": None, "averageDailyVolumeQuantity": 500_000,
        "daysToCoverQuantity": 2.2, "revisionFlag": None, "changePercent": 10.0,
        "changePreviousNumber": 100_000, "settlementDate": "2026-11-13",
        "archive_vintage": "2026-11-23", "recovered": False, **r} for r in rows])
    p = root / "data/positioning/finra_short_interest.parquet"
    p.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(p, index=False)
    return p


def _run(root, closes, replies=None, **kw):
    sess = FakeSession(replies or [])
    lines = []
    st = runner.run(root, closes=_panel(closes), universe=UNIVERSE, session=sess, now=NOW,
                    out=lines.append, **kw)
    return st, sess, lines


def test_runner_default_is_a_dry_run_that_spends_and_files_nothing(root, closes):
    st, sess, lines = _run(root, closes)
    assert st["status"] == "dry_run" and st["as_of"] == AS_OF and st["mode"] == "weekly_review"
    assert sess.bodies == [] and st["month_to_date_usd"] == 0.0
    assert not (root / "data" / "intel" / "pm_desk").exists()
    assert st["projected_cost_usd"] == 2.5 and st["bundle_chars"] > 500
    assert "screen_universe" in st["tools"] and "fundamentals" in st["tools_unavailable"]
    assert any("DRY RUN" in ln for ln in lines)


def test_runner_call_files_one_call_then_refuses_to_pay_for_the_date_twice(root, closes,
                                                                            monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    replies = [_tool_turn("screen_universe", "price_stats"),
               _final(_reply([_pos("AAA", 0.2), _pos("CCC", 0.15)]))]
    replies[0]["content"][1]["input"] = {"sort_by": "ret_6m", "limit": 3}
    replies[0]["content"][2]["input"] = {"tickers": ["AAA", "CCC"]}
    st, sess, _ = _run(root, closes, replies, make_call=True)
    assert st["status"] == "ok" and st["n_tool_calls"] == 2 and len(sess.bodies) == 2
    body = sess.bodies[0]
    assert body["model"] == "claude-opus-5-5" and body["output_config"] == {"effort": "high"}
    assert body["system"].startswith("You manage a concentrated, long-only US stock portfolio")
    assert {t["name"] for t in body["tools"]} >= {"screen_universe", "price_stats"}
    # the tool really ran against the panel
    result = json.loads(sess.bodies[1]["messages"][2]["content"][0]["content"])
    assert [r["symbol"] for r in result["rows"]] == ["AAA", "CCC", "SPY"]
    call = json.loads(Path(st["call_path"]).read_text())
    assert call["as_of"] == AS_OF and len(call["positions"]) == 2
    assert call["provenance"]["prompt_version"] == "pm/v2"
    assert call["provenance"]["sources_on"] == ["insider_trades", "short_interest"]
    spend = [json.loads(x)["cost_usd"] for x in (
        root / "data" / "intel" / "pm_desk" / "spend.jsonl").read_text().splitlines()]
    assert spend[0] == 9.0 and len(spend) == 2          # the most it could cost, booked first
    assert sum(spend) == pytest.approx(st["cost_usd"])  # and what it did cost, after
    # the same date again: no model call, no second charge
    st2, sess2, _ = _run(root, closes, [], make_call=True)
    assert st2["status"] == "skipped:already_filed" and sess2.bodies == []

    # the record and the plan read the filed call back
    out = []
    rec = runner.report(root, closes=closes, out=out.append)
    assert rec["n_calls"] == 1 and rec["n_open"] == 2 and "excess_return" in rec
    p = runner.plan(root, equity=100_000, closes=closes, positions={},
                    trade_date="2026-11-30", out=out.append)
    assert {o.ticker for o in p.orders} == {"AAA", "CCC"} and all(o.side == "buy"
                                                                  for o in p.orders)
    assert any("NOT SENT" in ln for ln in out)


def test_runner_honours_the_shared_kill_switch(root, closes, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    s = json.loads((root / "config/llm_settings.json").read_text())
    s["llm"]["kill_switch"] = True
    (root / "config/llm_settings.json").write_text(json.dumps(s))
    st, sess, _ = _run(root, closes, [], make_call=True)
    assert st["status"] == "skipped:kill_switch" and sess.bodies == []


def test_runner_makes_no_call_on_stale_prices(root, closes):
    old = {k: v[v.index <= pd.Timestamp("2026-11-13")] for k, v in closes.items()}
    sess = FakeSession([])
    st = runner.run(root, closes=old, universe=UNIVERSE, session=sess, now=NOW,
                    make_call=True, out=lambda *_: None)
    assert st["status"].startswith("skipped:stale_prices") and sess.bodies == []


@pytest.mark.parametrize("as_of", ["2026-12-31", "2026-11-29"])      # the future; a Sunday
def test_runner_refuses_a_call_date_that_is_not_a_completed_session(root, closes,
                                                                    monkeypatch, as_of):
    """A call filed for a date that has not happened would outrank every real call filed
    after it, and the real run for that date would then be skipped as already filed."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    st, sess, _ = _run(root, closes, [_final(_reply([_pos("AAA", 0.2)]))], make_call=True,
                       as_of=as_of)
    assert st["status"] == "error:as_of_not_a_session" and sess.bodies == []
    assert not (root / "data" / "intel" / "pm_desk").exists()


def test_runner_pays_only_for_the_last_completed_session(root, closes, monkeypatch):
    """Forward-only. An earlier date can be looked at (a dry run, with the news cut at that
    date), but never bought into the record after the fact."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    early = "2026-11-25"
    st, sess, _ = _run(root, closes, [_final(_reply([_pos("AAA", 0.2)]))], make_call=True,
                       as_of=early)
    assert st["status"] == "error:backdated_call" and sess.bodies == []
    assert not (root / "data" / "intel" / "pm_desk").exists()
    st, _, _ = _run(root, closes, as_of=early)
    assert st["status"] == "dry_run" and st["as_of"] == early
    assert runner.news_cutoff(early, AS_OF, NOW) == pd.Timestamp("2026-11-26")
    assert runner.news_cutoff(AS_OF, AS_OF, NOW) is NOW


def test_runner_stops_paying_for_a_date_whose_replies_file_nothing(root, closes, monkeypatch):
    """A voided reply was still paid for. Two attempts, then the date is left alone — a job
    that keeps re-running must not keep paying — and each attempt's reply is kept."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    costs = []
    for text in ("no json here", "still no json"):
        st, sess, _ = _run(root, closes, [_final(text)], make_call=True)
        assert st["status"].startswith("invalid") and len(sess.bodies) == 1
        costs.append(st["cost_usd"])
    st, sess, lines = _run(root, closes, [_final("a third try")], make_call=True)
    assert st["status"] == "skipped:attempts_exhausted(2)" and sess.bodies == []
    assert st["month_to_date_usd"] == pytest.approx(sum(costs), abs=1e-3)
    raws = pm_service.attempts(str(root / "data/intel/pm_desk/raw"), AS_OF)
    assert [json.loads(p.read_text())["response"] for p in raws] == [
        "no json here", "still no json"]
    assert not (root / "data/intel/pm_desk/calls").exists()


class FakeClient:
    def __init__(self, closes):
        self.closes, self.asked = closes, []

    def fetch_daily_closes(self, symbols, lookback_days):
        self.asked.append((list(symbols), lookback_days))
        return {s: self.closes[s] for s in symbols if s in self.closes}


def test_runner_prices_every_name_a_filed_call_holds_back_to_the_first_call(root, closes):
    """A holding that has since left the index is still in the book, and a record that
    began more than the default look-back ago must still be replayed from its start."""
    closes["GONE"] = _series(60.0, 0.0003)
    first = "2025-06-16"                                     # 532 days before the run
    pm_service.persist_call(
        _stamped(first, [_pos("GONE", 0.2, review="2025-09-30")], closes),
        str(root / "data/intel/pm_desk/calls"))
    client = FakeClient(closes)
    lines = []
    st = runner.run(root, client=client, universe=UNIVERSE, now=NOW, out=lines.append)
    asked = {s for syms, _ in client.asked for s in syms}
    assert "GONE" in asked and set(UNIVERSE) <= asked
    assert all(days >= 532 + 30 for _, days in client.asked)
    assert st["status"] == "dry_run" and st["book"]["n_open"] == 1
    assert st["book"]["since"] == first


def test_runner_makes_no_call_when_the_record_cannot_be_built(root, closes, monkeypatch):
    """A held name whose prices did not arrive: the model is not shown a book without it."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    with_gone = {**closes, "GONE": _series(60.0, 0.0003)}
    pm_service.persist_call(
        _stamped("2026-11-20", [_pos("GONE", 0.2), _pos("AAA", 0.2)], with_gone),
        str(root / "data/intel/pm_desk/calls"))
    st, sess, lines = _run(root, closes, [_final(_reply([_pos("AAA", 0.2)]))], make_call=True)
    assert st["status"] == "error:record_unbuildable" and sess.bodies == []
    assert any("GONE" in ln for ln in lines)


def test_runner_refuses_to_run_on_the_etf_list_alone(root, monkeypatch):
    import paper_trader.altdata_archive as aa
    monkeypatch.setattr(aa, "tracked_universe", lambda root, as_of: [])
    with pytest.raises(RuntimeError, match="membership"):
        runner.resolve_universe(runner.load_config(root), root, AS_OF)
    monkeypatch.setattr(aa, "tracked_universe", lambda root, as_of: ["AAA", "BRK-B"])
    uni = runner.resolve_universe(runner.load_config(root), root, AS_OF)
    assert {"AAA", "BRK.B", "SPY", "TLT", "GLD"} <= set(uni) and "BRK-B" not in uni


def test_pick_mode_reviews_weekly_and_checks_daily(root):
    cfg = runner.load_config(root)
    wk = lambda d: {"as_of": d, "mode": "weekly_review"}     # noqa: E731
    assert runner.pick_mode(cfg, [], "2026-11-25") == "weekly_review"           # first call
    assert runner.pick_mode(cfg, [wk("2026-11-20")], "2026-11-24") == "daily_check"
    assert runner.pick_mode(cfg, [wk("2026-11-20")], "2026-11-27") == "weekly_review"  # Friday
    assert runner.pick_mode(cfg, [wk("2026-11-17")], "2026-11-24") == "weekly_review"  # 7d gap


def test_the_shipped_config_is_off_and_points_at_real_files():
    cfg = runner.load_config(REPO)
    assert cfg["enabled"] is False
    assert (REPO / cfg["prompt_path"]).exists()
    tier = json.loads((REPO / "config/llm_settings.json").read_text())["tiers"][cfg["tier"]]
    assert tier["model_id"] == "claude-opus-5-5" and tier["effort"] == "high"
    # the desk's budget is its own line, and the shared one is untouched
    assert cfg["budget"]["monthly_budget_usd"] == 30.0
    assert json.loads((REPO / "config/llm_settings.json").read_text())["llm"][
        "monthly_budget_usd"] == 30.0


def test_runner_reads_the_membership_file_and_the_news_panel_from_its_root(root, closes):
    """The two files the live run depends on, read from disk exactly as the image carries
    them: the point-in-time S&P 500 membership and the monthly news panel."""
    pytest.importorskip("pyarrow")
    (root / "data/universe").mkdir(parents=True)
    pd.DataFrame({"ticker": ["AAA", "BBB", "GONE", "CCC"],
                  "start": pd.to_datetime(["2020-01-01"] * 4),
                  "end": pd.to_datetime([None, None, "2026-06-30", None])}
                 ).to_parquet(root / "data/universe/sp500_membership_pit.parquet")
    (root / "data/intel/news_panel").mkdir(parents=True)
    pd.DataFrame({"created_at": pd.to_datetime(["2026-11-27 13:00", "2026-11-30 13:30",
                                                "2026-11-30 15:00"], utc=True),
                  "symbols": [["AAA"], ["AAA"], ["AAA"]],
                  "headline": ["friday", "monday pre-run", "after the run"],
                  "content": ["", "", ""]}
                 ).to_parquet(root / "data/intel/news_panel/news_2026-11.parquet")
    (root / "data/macro_data/alt").mkdir(parents=True)
    (root / "data/macro_data/alt/edgar_company_tickers.json").write_text(json.dumps(
        {"fetched_at": "2026-11-28", "data": {"0": {"cik_str": 1234, "ticker": "AAA"}}}))
    _short_file(root, {})
    lines = []
    st = runner.run(root, closes=_panel(closes), session=FakeSession([]), now=NOW,
                    sec_get_json=lambda url: FACTS, sec_get_text=lambda url: None,
                    out=lines.append)
    assert st["status"] == "dry_run"
    assert st["universe"] == 3 + 21 and st["tools_unavailable"] == []   # GONE left in June
    assert st["priced"] == 4                                 # AAA, BBB, CCC and SPY
    # the news reader the run built sees up to the run's own clock, newest first
    fn = runner._news_fn(root, NOW)
    assert [r["headline"] for r in fn("AAA", 5)] == ["monday pre-run", "friday"]


# ── dress rehearsal: runner → ledger → constructor → account, against the replay ──
def test_rehearsal_the_account_the_constructor_builds_matches_the_replayed_book(
        root, closes, monkeypatch):
    """Three weeks, end to end, offline. Each morning the runner files a call from a
    scripted model; the constructor turns the call in force into orders; a toy account
    fills them at that session's close. One name crashes through its stop and the model
    keeps asking for it. At the end the account must hold what the replayed record says —
    the two are built by different code from the same calls."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    sessions = [d for d in DAYS if pd.Timestamp("2026-11-09") <= d <= pd.Timestamp("2026-11-27")]
    crash = pd.Timestamp("2026-11-17")
    ref = float(closes["BBB"][pd.Timestamp("2026-11-06")])
    closes["BBB"][closes["BBB"].index >= crash] = ref * 0.75
    book_a = [_pos("AAA", 0.2), _pos("CCC", 0.2), _pos("BBB", 0.1, stop=0.15)]
    book_b = book_a + [_pos("DDD", 0.15)]

    cash, qty = 1_000_000.0, {}
    statuses, sold_on_stop = [], None
    for day in sessions:
        now = dt.datetime(day.year, day.month, day.day, 14, 0, tzinfo=dt.timezone.utc)
        panel = {k: v[v.index < day] for k, v in closes.items()}
        # the model: the same book every day, a bigger one from the second Friday's review
        want = book_b if day >= pd.Timestamp("2026-11-23") else book_a
        st = runner.run(root, closes=panel, universe=UNIVERSE, now=now, make_call=True,
                        # twice: a book with names it never read up on is sent back once
                        session=FakeSession([{**_final(_reply(want)), "usage": {
                            "input_tokens": 20_000, "output_tokens": 3_000}}] * 2),
                        out=lambda *_: None)
        statuses.append((str(day.date()), st["mode"], st["status"],
                         [r["symbol"] for r in (st.get("rejections") or [])]))
        equity = cash + sum(q * float(panel[s].iloc[-1]) for s, q in qty.items())
        plan = PMConstructor(trade_date=str(day.date()), root=str(root)).construct(
            equity, qty, panel)
        assert not plan.degraded and plan.reject_reason is None, (plan.reject_reason, statuses[-2:])
        for o in plan.orders:                                # fill at today's close
            px = float(closes[o.ticker][day])
            sign = 1 if o.side == "buy" else -1
            qty[o.ticker] = qty.get(o.ticker, 0) + sign * o.qty
            cash -= sign * o.qty * px
            if o.ticker == "BBB" and o.side == "sell":
                sold_on_stop = str(day.date())
        qty = {s: q for s, q in qty.items() if q}
        assert cash >= 0 and all(q > 0 for q in qty.values())

    # every session filed a call; the first is the review, and so is each Friday's close
    assert all(s[2] == "ok" for s in statuses)
    modes = {d: m for d, m, _, _ in statuses}
    assert statuses[0][1] == "weekly_review"                 # the first call (as_of 11-06)
    assert modes["2026-11-16"] == modes["2026-11-23"] == "weekly_review"
    assert modes["2026-11-18"] == "daily_check"
    # BBB closed through its stop on 11-17; it was sold the next session, by rule
    assert sold_on_stop == "2026-11-18"
    # ...and the model's request to keep it was refused during the cool-off, then re-entered
    # (five sessions from the exit; on the sixth, listing it is a new purchase)
    rejected_days = [d for d, _, _, rej in statuses if "BBB" in rej]
    assert rejected_days == ["2026-11-18", "2026-11-19", "2026-11-20", "2026-11-23",
                             "2026-11-24", "2026-11-25"]
    by_date = {c["as_of"]: {p["symbol"] for p in c["positions"]} for c in
               pm_service.load_calls(str(root / "data/intel/pm_desk/calls"))[0]}
    assert "BBB" not in by_date["2026-11-24"] and "BBB" in by_date["2026-11-25"]

    calls, bad = pm_service.load_calls(str(root / "data/intel/pm_desk/calls"))
    assert not bad and len(calls) == len(sessions)
    last = sessions[-1]
    book = pm_book.replay(calls, closes, upto=last)
    equity = cash + sum(q * float(closes[s][last]) for s, q in qty.items())
    acct_w = {s: q * float(closes[s][last]) / equity for s, q in qty.items()}
    book_w = {p["symbol"]: p["weight"] for p in book.positions}
    assert set(acct_w) == set(book_w), (acct_w, book_w)
    for s in acct_w:
        assert acct_w[s] == pytest.approx(book_w[s], abs=0.01), s
    # the record's stop is the same event the account traded
    stops = [c for c in book.closed if c["reason"] == "stop"]
    assert [(c["symbol"], c["exit_date"]) for c in stops][:1] == [("BBB", "2026-11-18")]
    # and the two NAVs agree to within rounding and the replay's 5 bps
    assert equity / 1_000_000.0 == pytest.approx(float(book.nav.iloc[-1]), abs=0.003)
