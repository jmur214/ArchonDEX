"""The PM desk's read-only tools — what a trader looks at before buying a stock.

The audit's finding (F3) was that the existing AI is asked to trade without prices,
fundamentals, filings or a calendar. These tools are that missing desk:

  screen_universe   rank the whole tradable list on momentum / trend / volatility
  price_stats       multi-timeframe returns, trend and drawdown for named tickers
  price_history     the closes themselves (weekly or daily)
  fundamentals      revenue, earnings, cash flow, balance sheet and valuation, from
                    the company's own SEC XBRL filings (free, primary source)
  filings           the recent SEC filing list, with the last earnings release and
                    an estimate of the next one
  news              newest headlines for a ticker, or the market tape
  rates             our archived Fed-funds path
  event_calls       our 8-K event desk's forward calls
  track_record      this desk's own closed positions against SPY

``pm_sources`` holds four more, each behind its own switch (T-454): short interest, insider
trades, options and analyst estimates. They arrive here as ``PMData.extra``.

Same posture as ``intelligence.analyst.agentic_tools`` and the SAME dispatcher
(``AgenticTools`` with this catalogue): read-only, every backing reader INJECTED, every
result scrubbed and size-bounded, every failure an ``is_error`` result and never a
fabricated value. A tool whose reader is not wired is not offered, and the bundle says
which are missing so the model knows what it cannot see.

Nothing here reaches the open web. The only network reader is the SEC one, and it is
injected by the runner (``intelligence.event_call.eightk_body._get``, which stays on
sec.gov); tests inject a dict.
"""
from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from intelligence.analyst.agentic_readers import _symbols_of
from intelligence.analyst.agentic_tools import AgenticTools, Reader
from intelligence.pm_desk.pm_book import BENCHMARK, BookState

MAX_RESULT_CHARS = 9000
MAX_SCREEN_ROWS = 40
MAX_TICKERS = 12             # answered in one call by a tool that takes a list
_SEC_FACTS = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
_SEC_SUBS = "https://data.sec.gov/submissions/CIK{cik:010d}.json"

_SORT_KEYS = ("ret_1m", "ret_3m", "ret_6m", "ret_12m", "rel_3m", "rel_6m", "rel_12m",
              "from_52w_high", "vs_200d", "vol_3m", "max_dd_12m")

PM_TOOL_SPECS: Dict[str, Dict[str, Any]] = {
    "screen_universe": {
        "description": "Rank the whole tradable universe by one price metric and return "
                       "the top rows with their key stats. Use it to find candidates; "
                       "it is the only way to see names you did not think of. "
                       "rel_* are returns minus SPY's over the same window.",
        "input_schema": {
            "type": "object",
            "properties": {
                "sort_by": {"type": "string", "enum": list(_SORT_KEYS)},
                "order": {"type": "string", "enum": ["desc", "asc"]},
                "trend": {"type": "string", "enum": ["any", "above_200d", "below_200d"]},
                "limit": {"type": "integer", "description": f"1-{MAX_SCREEN_ROWS}"}},
            "required": ["sort_by"], "additionalProperties": False},
    },
    "price_stats": {
        "description": f"Multi-timeframe price statistics for up to {MAX_TICKERS} tickers: returns "
                       "over 1w/1m/3m/6m/12m, the same minus SPY, distance from the "
                       "50- and 200-day averages and the 52-week high, 3-month "
                       "volatility and 12-month max drawdown.",
        "input_schema": {
            "type": "object",
            "properties": {"tickers": {"type": "array", "items": {"type": "string"}}},
            "required": ["tickers"], "additionalProperties": False},
    },
    "price_history": {
        "description": "Adjusted closes for one ticker: weekly (default, up to 80 "
                       "weeks) or daily (up to 60 sessions).",
        "input_schema": {
            "type": "object",
            "properties": {"ticker": {"type": "string"},
                           "bars": {"type": "string", "enum": ["weekly", "daily"]},
                           "n": {"type": "integer"}},
            "required": ["ticker"], "additionalProperties": False},
    },
    "fundamentals": {
        "description": "Reported fundamentals from the company's SEC XBRL filings: "
                       "annual and quarterly revenue, operating income, net income, "
                       "diluted EPS, operating cash flow and capex; latest cash, debt, "
                       "equity and shares; growth, margins and valuation at the last "
                       "close. Only facts filed on or before as_of. Not available for "
                       "ETFs or foreign filers.",
        "input_schema": {
            "type": "object", "properties": {"ticker": {"type": "string"}},
            "required": ["ticker"], "additionalProperties": False},
    },
    "filings": {
        "description": "The company's recent SEC filings (10-K, 10-Q, 8-K with item "
                       "codes), its last earnings release (8-K item 2.02) and an "
                       "ESTIMATE of the next one. Check this before buying into a "
                       "report.",
        "input_schema": {
            "type": "object",
            "properties": {"ticker": {"type": "string"}, "limit": {"type": "integer"}},
            "required": ["ticker"], "additionalProperties": False},
    },
    "news": {
        "description": "Newest headlines first. With a ticker: that company's news. "
                       "Without: the whole market tape.",
        "input_schema": {
            "type": "object",
            "properties": {"ticker": {"type": "string"}, "limit": {"type": "integer"}},
            "required": [], "additionalProperties": False},
    },
    "rates": {
        "description": "Our archived Fed funds target range and effective rate.",
        "input_schema": {
            "type": "object",
            "properties": {"date_from": {"type": "string"}, "date_to": {"type": "string"}},
            "required": [], "additionalProperties": False},
    },
    "event_calls": {
        "description": "Our 8-K event desk's forward calls (event type, materiality, "
                       "direction), optionally for one symbol.",
        "input_schema": {
            "type": "object",
            "properties": {"symbol": {"type": "string"}, "limit": {"type": "integer"}},
            "required": [], "additionalProperties": False},
    },
    "track_record": {
        "description": "This desk's own closed positions: return, SPY's return over "
                       "the same days, and why each ended. Read it to learn what you "
                       "get wrong.",
        "input_schema": {
            "type": "object", "properties": {"limit": {"type": "integer"}},
            "required": [], "additionalProperties": False},
    },
}


# ── price statistics ───────────────────────────────────────────────────────────
STALE_SESSIONS = 5      # a symbol this far behind the panel has no current statistics


def _std_ok(x: Any) -> bool:
    """[NN-FP-GUARDS]: a sample std is usable only above tolerance and finite."""
    return x is not None and np.isfinite(x) and x >= 1e-12


def stats_table(closes: Dict[str, pd.Series], as_of: Any,
                benchmark: str = BENCHMARK) -> pd.DataFrame:
    """One row of price statistics per symbol, vectorised over the panel. A window with
    too little history is NaN (shown as null), never zero — and so is every statistic of a
    symbol whose last bar is more than ``STALE_SESSIONS`` behind the panel: a carried-forward
    price would otherwise report a flat 0.0 return that reads like a real one."""
    px = pd.DataFrame({s: v for s, v in closes.items() if v is not None and len(v)})
    px = px[px.index <= pd.Timestamp(str(as_of)[:10])].sort_index()
    if px.empty:
        return pd.DataFrame()
    last = px.ffill().iloc[-1]
    out = pd.DataFrame({"last": last})
    out["last_date"] = px.apply(lambda c: c.last_valid_index())
    for name, n in (("ret_1w", 5), ("ret_1m", 21), ("ret_3m", 63),
                    ("ret_6m", 126), ("ret_12m", 252)):
        out[name] = (last / px.shift(n).ffill().iloc[-1] - 1.0) if len(px) > n else np.nan
    if benchmark in out.index:
        for w in ("3m", "6m", "12m"):
            out[f"rel_{w}"] = out[f"ret_{w}"] - out.loc[benchmark, f"ret_{w}"]
    else:
        for w in ("3m", "6m", "12m"):
            out[f"rel_{w}"] = np.nan
    for name, n in (("vs_50d", 50), ("vs_200d", 200)):
        win = px.tail(n)
        # an average over a handful of bars is not that average: need 90% of the window
        out[name] = (last / win.mean() - 1.0).where(win.count() >= int(0.9 * n))
    yr = px.tail(252)
    out["from_52w_high"] = last / yr.max() - 1.0
    rets = np.log(px / px.shift(1)).tail(63)
    vol = rets.std() * np.sqrt(252.0)
    out["vol_3m"] = vol.where(vol.map(_std_ok))
    out["max_dd_12m"] = (yr / yr.cummax() - 1.0).min()
    stale = out["last_date"] < px.index[max(0, len(px) - 1 - STALE_SESSIONS)]
    out.loc[stale, [c for c in out.columns if c not in ("last", "last_date")]] = np.nan
    return out


def _row(sym: str, r: pd.Series, keys: List[str]) -> Dict[str, Any]:
    rec: Dict[str, Any] = {"symbol": sym}
    for k in keys:
        v = r.get(k)
        if k == "last_date":
            rec[k] = str(v.date()) if isinstance(v, pd.Timestamp) else None
        else:
            rec[k] = (round(float(v), 4) if v is not None and np.isfinite(v) else None)
    return rec


_SCREEN_KEYS = ["last", "ret_1m", "ret_3m", "ret_6m", "ret_12m", "rel_6m",
                "vs_200d", "from_52w_high", "vol_3m"]
_FULL_KEYS = ["last", "last_date", "ret_1w", "ret_1m", "ret_3m", "ret_6m", "ret_12m",
              "rel_3m", "rel_6m", "rel_12m", "vs_50d", "vs_200d", "from_52w_high",
              "vol_3m", "max_dd_12m"]


# ── SEC fundamentals ───────────────────────────────────────────────────────────
# label → XBRL concepts. The concept with the newest period wins; on a tie, the first one.
_FLOW = {
    "revenue": ("RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues",
                "RevenuesNetOfInterestExpense", "SalesRevenueNet",
                "RevenueFromContractWithCustomerIncludingAssessedTax"),
    "operating_income": ("OperatingIncomeLoss",),
    "net_income": ("NetIncomeLoss", "NetIncomeLossAvailableToCommonStockholdersBasic",
                   "ProfitLoss"),
    "eps_diluted": ("EarningsPerShareDiluted", "IncomeLossFromContinuingOperationsPerDilutedShare"),
    "operating_cash_flow": ("NetCashProvidedByUsedInOperatingActivities",
                            "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"),
    "capex": ("PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets",
              "PaymentsToAcquireOtherPropertyPlantAndEquipment"),
}
_STOCK = {
    "cash": ("CashAndCashEquivalentsAtCarryingValue",
             "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"),
    "long_term_debt": ("LongTermDebt", "LongTermDebtNoncurrent",
                       "LongTermDebtAndCapitalLeaseObligations"),
    "equity": ("StockholdersEquity",
               "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"),
}
_DILUTED = ("WeightedAverageNumberOfDilutedSharesOutstanding",)
_ANNUAL_FORMS = ("10-K", "20-F", "40-F")          # and their /A and T variants
# How old a period may be and still be shown as the company's current figure: a fiscal year
# is reported up to ~90 days after it ends and replaced a year later; a quarter likewise.
MAX_AGE_ANNUAL, MAX_AGE_QUARTER = 480, 200

Period = Tuple[Optional[str], str]


def _periods(doc: Dict[str, Any], concept: str, as_of: _dt.date,
             taxonomy: str = "us-gaap") -> Dict[Period, Dict[str, Any]]:
    """(start, end) → the latest filing of that period on or before ``as_of`` (a restatement
    wins). Proxy statements are skipped: they repeat net income ROUNDED. One unit only."""
    units = (((doc.get("facts") or {}).get(taxonomy) or {}).get(concept) or {}).get("units") or {}
    rows = next((units[u] for u in ("USD", "USD/shares", "shares") if u in units), [])
    out: Dict[Period, Dict[str, Any]] = {}
    for e in rows:
        try:
            filed, form, key = str(e["filed"])[:10], str(e.get("form", "")), (e.get("start"), e["end"])
            if _dt.date.fromisoformat(filed) > as_of or "14A" in form:
                continue
            old = out.get(key)
            annual = form.startswith(_ANNUAL_FORMS) or bool(old and old["annual"])
            if old is None or filed > old["filed"]:
                out[key] = {"value": float(e["val"]), "filed": filed, "annual": annual}
            else:
                old["annual"] = annual
        except Exception:   # noqa: BLE001 — skip a malformed entry
            continue
    return out


def _gap(a: Optional[str], b: Optional[str]) -> int:
    """Days from ``a`` to ``b``; -1 when either is missing."""
    try:
        return (_dt.date.fromisoformat(str(b)) - _dt.date.fromisoformat(str(a))).days
    except ValueError:
        return -1


def _rows(found: Dict[str, Dict[str, Any]], n: int) -> List[Dict[str, Any]]:
    return [{"end": end, **found[end]} for end in sorted(found)[-n:]]


def _annual(per: Dict[Period, Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Fiscal years only: a year-long period counts when an annual report carried it. (Some
    10-Qs also report trailing twelve months, which are not fiscal years.)"""
    return _rows({e: {"value": v["value"], "filed": v["filed"]} for (s, e), v in per.items()
                  if 350 <= _gap(s, e) <= 380 and v["annual"]}, 4)


def _quarterly(per: Dict[Period, Dict[str, Any]], additive: bool) -> List[Dict[str, Any]]:
    """Reported quarters, plus the ones a company reports only inside a year-to-date figure:
    cash flows after the first quarter, and every fourth quarter. ``derived`` marks those."""
    out = {e: {"value": v["value"], "filed": v["filed"]} for (s, e), v in per.items()
           if 80 <= _gap(s, e) <= 120}
    if additive:
        by_start: Dict[str, List[str]] = {}
        for s, e in per:
            if 80 <= _gap(s, e) <= 380:
                by_start.setdefault(str(s), []).append(e)
        for s, ends in by_start.items():
            ends.sort()
            for a, b in zip(ends, ends[1:]):
                if b not in out and 80 <= _gap(a, b) <= 120:
                    late, early = per[(s, b)], per[(s, a)]
                    out[b] = {"value": late["value"] - early["value"],
                              "filed": max(late["filed"], early["filed"]), "derived": True}
    return _rows(out, 6)


def _ttm(per: Dict[Period, Dict[str, Any]], annual: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Trailing twelve months: the last fiscal year, plus this year to date, less the same
    stretch of last year. The fiscal year itself when nothing newer is out."""
    if not annual:
        return None
    fy = annual[-1]
    ytd = [(s, e) for s, e in per if -3 <= _gap(fy["end"], s) <= 10 and s and _gap(s, e) >= 80
           and s > fy["end"]]
    if not ytd:
        return {"end": fy["end"], "value": fy["value"]}
    s1, e1 = max(ytd, key=lambda k: k[1])
    prior = [k for k in per if 350 <= _gap(k[0], s1) <= 380 and 350 <= _gap(k[1], e1) <= 380]
    if not prior:
        return None
    return {"end": e1, "value": fy["value"] + per[(s1, e1)]["value"] - per[prior[0]]["value"]}


def _newest(options: List[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """The option whose last period is newest; the first such on a tie."""
    best: List[Dict[str, Any]] = []
    for rows in options:
        if rows and (not best or rows[-1]["end"] > best[-1]["end"]):
            best = rows
    return best


def _yoy(per: List[Dict[str, Any]]) -> Optional[float]:
    """Latest period against the one ending about a year before it."""
    for p in reversed(per[:-1]):
        if 350 <= _gap(p["end"], per[-1]["end"]) <= 380 and p["value"] > 0:
            return round(per[-1]["value"] / p["value"] - 1.0, 4)
    return None


def fundamentals_from_facts(doc: Dict[str, Any], as_of: Any,
                            last_px: Optional[float]) -> Dict[str, Any]:
    """Shape a SEC companyfacts document into the fundamentals the tool returns. Only CURRENT
    figures are shown: companies change tags, and the last value under an abandoned tag can be
    ten years old. What is missing is named in ``not_current``. A ratio needs both of its
    figures from the same period."""
    day = _dt.date.fromisoformat(str(as_of)[:10])
    out: Dict[str, Any] = {"entity": doc.get("entityName"), "source": "SEC XBRL companyfacts",
                           "annual": {}, "quarterly": {}, "ttm": {}, "latest": {},
                           "derived": {}, "not_current": {}}
    d = out["derived"]

    def keep(block: str, label: str, rows: List[Dict[str, Any]], max_age: int) -> bool:
        if rows and _gap(rows[-1]["end"], str(day)) <= max_age:
            return True
        out["not_current"][f"{block} {label}"] = (
            f"last reported for {rows[-1]['end']}" if rows else "not reported under the tags we read")
        return False

    for label, concepts in _FLOW.items():
        per = [_periods(doc, c, day) for c in concepts]
        additive = label != "eps_diluted"
        years = [_annual(p) for p in per]
        ann, qtr = _newest(years), _newest([_quarterly(p, additive) for p in per])
        if keep("annual", label, ann, MAX_AGE_ANNUAL):
            out["annual"][label] = ann
            if (g := _yoy(ann)) is not None:
                d[f"{label}_yoy_annual"] = g
        if keep("quarterly", label, qtr, MAX_AGE_QUARTER):
            out["quarterly"][label] = qtr
            if (g := _yoy(qtr)) is not None:
                d[f"{label}_yoy_latest_quarter"] = g
        if additive:
            t = _newest([[x] for p, y in zip(per, years) if (x := _ttm(p, y))])
            if t and _gap(t[-1]["end"], str(day)) <= MAX_AGE_QUARTER:
                out["ttm"][label] = t[-1]

    def stock(label: str, concepts: tuple, taxonomy: str = "us-gaap") -> Optional[Dict[str, Any]]:
        rows = _newest([_rows({e: {"value": v["value"]} for (s, e), v in
                               _periods(doc, c, day, taxonomy).items() if s is None}, 1)
                        for c in concepts])
        return rows[-1] if keep("latest", label, rows, MAX_AGE_QUARTER) else None

    for label, concepts in _STOCK.items():
        if (got := stock(label, concepts)) is not None:
            out["latest"][label] = got
    shares = stock("shares_outstanding", ("EntityCommonStockSharesOutstanding",), "dei")
    if shares is None:        # several share classes: the cover count is not in this feed
        rows = _quarterly(_periods(doc, _DILUTED[0], day), additive=False)
        if rows and _gap(rows[-1]["end"], str(day)) <= MAX_AGE_QUARTER:
            shares = {"end": rows[-1]["end"], "value": rows[-1]["value"],
                      "basis": "average diluted shares of the last reported quarter"}
            out["not_current"].pop("latest shares_outstanding")
    if shares:
        out["latest"]["shares_outstanding"] = shares

    def same(basis: str, *labels: str) -> Optional[List[float]]:
        """The labels' values on one basis, or None unless they all end on the same day."""
        got = [out["ttm"].get(x) if basis == "ttm" else (out["annual"].get(x) or [None])[-1]
               for x in labels]
        if any(g is None for g in got) or len({g["end"] for g in got}) != 1:
            return None
        return [g["value"] for g in got]

    for b in ("ttm", "fy"):
        for name, label in (("operating_margin", "operating_income"), ("net_margin", "net_income")):
            v = same(b, label, "revenue")
            if v and v[1] > 0:
                d[f"{name}_{b}"] = round(v[0] / v[1], 4)
        v = same(b, "operating_cash_flow", "capex")
        if v:
            d[f"free_cash_flow_{b}"] = v[0] - v[1]

    if shares and last_px:
        cap = shares["value"] * float(last_px)
        ratios: Dict[str, float] = {}
        for label, name in (("net_income", "price_to_earnings"), ("revenue", "price_to_sales")):
            for b in ("ttm", "fy"):
                v = same(b, label)
                if v:            # the newest basis decides: a trailing loss has no P/E,
                    if v[0] > 0:  # and last year's profit must not stand in for it
                        ratios[f"{name}_{b}"] = round(cap / v[0], 2)
                    break
        # a count for another share class (Berkshire's is in A shares) gives a market cap
        # hundreds of times too small
        if any(v < (1.0 if k.startswith("price_to_earnings") else 0.02) for k, v in ratios.items()):
            out["not_current"]["market_cap"] = "the share count on file is for another share class"
        else:
            d["market_cap"] = round(cap)
            d.update(ratios)
            for b in ("ttm", "fy"):
                if f"free_cash_flow_{b}" in d:
                    d[f"fcf_yield_{b}"] = round(d[f"free_cash_flow_{b}"] / cap, 4)
                    break
    out["notes"] = ("ttm = trailing twelve months, fy = last fiscal year. A quarter marked "
                    "derived is the difference of two year-to-date figures. not_current names "
                    "what this company does not report under the tags we read: treat it as "
                    "unknown, not as zero. A split, buyback or issue since the last filing "
                    "makes market_cap approximate, and per-share figures from before a split "
                    "stay on the old basis until the company refiles them. Fourth-quarter "
                    "eps is not reported.")
    if not out["annual"] and not out["quarterly"]:
        return {"error": "no current XBRL fundamentals on file for this registrant "
                         "(an ETF, a foreign filer, or a very recent listing)"}
    return out


def filings_from_submissions(doc: Dict[str, Any], as_of: Any, limit: int) -> Dict[str, Any]:
    day = str(as_of)[:10]
    rec = (doc.get("filings") or {}).get("recent") or {}
    forms, dates = rec.get("form") or [], rec.get("filingDate") or []
    items, reports = rec.get("items") or [], rec.get("reportDate") or []
    rows, last_er, n4 = [], None, 0
    cut90 = str(_dt.date.fromisoformat(day) - _dt.timedelta(days=90))
    for i, form in enumerate(forms):
        fdate = str(dates[i]) if i < len(dates) else ""
        if not fdate or fdate > day:
            continue
        if form == "4":
            n4 += fdate >= cut90
            continue
        if form not in ("10-K", "10-Q", "8-K", "10-K/A", "10-Q/A", "SC 13D", "SC 13G",
                        "DEF 14A", "S-1", "424B5", "20-F", "6-K"):
            continue
        it = str(items[i]) if i < len(items) else ""
        if form == "8-K" and "2.02" in it and (last_er is None or fdate > last_er):
            last_er = fdate
        rows.append({"form": form, "filed": fdate,
                     "period": (str(reports[i]) if i < len(reports) else "") or None,
                     "items": it or None})
    rows.sort(key=lambda r: r["filed"], reverse=True)
    out: Dict[str, Any] = {"entity": doc.get("name"), "filings": rows[:limit],
                           "insider_form4_count_90d": int(n4),
                           "last_earnings_release": last_er}
    if last_er:
        est = _dt.date.fromisoformat(last_er) + _dt.timedelta(days=91)
        while str(est) <= day:           # the last release is old — roll forward a quarter
            est += _dt.timedelta(days=91)
        out["next_earnings_ESTIMATE"] = str(est)
        out["next_earnings_note"] = ("last release + 91 days; companies move their "
                                     "dates by a week or two — not a confirmed date")
    return out


# ── news and the ticker → CIK map (pure helpers the runner wires in) ────────────
def one_spelling(symbol: str) -> str:
    """One spelling per share class: BRK/B, BRK-B and BRK.B are the same stock."""
    return str(symbol).upper().strip().replace("/", ".").replace("-", ".")


def make_news_fn(panel: pd.DataFrame, cutoff: Any
                 ) -> Callable[[Optional[str], int], List[Dict[str, Any]]]:
    """A newest-first news reader over our panel (columns created_at, symbols, headline,
    content). Only items created strictly before ``cutoff`` are visible."""
    created = pd.to_datetime(panel["created_at"], utc=True, errors="coerce")
    cut = pd.Timestamp(cutoff)
    cut = cut.tz_localize("UTC") if cut.tzinfo is None else cut.tz_convert("UTC")
    df = panel.assign(_ca=created)[created.notna() & (created < cut)].sort_values("_ca")

    def news_fn(ticker: Optional[str], limit: int) -> List[Dict[str, Any]]:
        # the news tape writes a share class as BRK/B, the broker as BRK.B, our lists as BRK-B
        want = one_spelling(ticker or "")
        sub = df if not ticker else df[df["symbols"].map(
            lambda c: want in {one_spelling(x) for x in _symbols_of(c)})]
        return [{"created_at": str(r["_ca"])[:16],
                 "headline": str(r.get("headline", ""))[:300],
                 "summary": str(r.get("content") or r.get("summary") or "")[:400],
                 "symbols": sorted(_symbols_of(r.get("symbols")))[:8]}
                for _, r in sub.tail(int(limit)).iloc[::-1].iterrows()]

    return news_fn


def make_cik_of(ticker_map: Dict[str, Any]) -> Callable[[str], Optional[int]]:
    """ticker → CIK from SEC's company_tickers.json (or our cached copy of it, which
    wraps the same mapping under ``data``). Share classes are matched in either
    spelling (BRK-B / BRK.B)."""
    rows = ticker_map.get("data") if isinstance(ticker_map.get("data"), dict) else ticker_map
    table: Dict[str, int] = {}
    for rec in (rows or {}).values():
        try:
            table[str(rec["ticker"]).upper().replace(".", "-")] = int(rec["cik_str"])
        except Exception:   # noqa: BLE001 — skip a malformed row
            continue

    def cik_of(ticker: str) -> Optional[int]:
        return table.get(str(ticker or "").upper().replace(".", "-"))

    return cik_of


# ── the reader set ─────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class ExtraTool:
    """One switched-on source from ``pm_sources``: what the model is told about it, and what
    answers. ``reader`` None: it is on and has nothing to read from, which is named like any
    other tool without data. A source that is switched off is simply not in ``PMData.extra``."""
    spec: Dict[str, Any]
    reader: Optional[Reader] = None


@dataclass
class PMData:
    """Everything the tools may read, injected by the runner (or a test)."""
    as_of: str
    closes: Dict[str, pd.Series]
    universe: List[str]
    benchmark: str = BENCHMARK
    book: Optional[BookState] = None
    funds: frozenset = frozenset()      # the ETFs: no company behind them, no filings to read
    news_fn: Optional[Callable[[Optional[str], int], List[Dict[str, Any]]]] = None
    sec_get_json: Optional[Callable[[str], Dict[str, Any]]] = None
    cik_of: Optional[Callable[[str], Optional[int]]] = None
    rates_reader: Optional[Reader] = None
    events_reader: Optional[Reader] = None
    extra: Dict[str, ExtraTool] = field(default_factory=dict)      # the sources switched on
    _stats: Optional[pd.DataFrame] = field(default=None, repr=False)

    def stats(self) -> pd.DataFrame:
        if self._stats is None:
            self._stats = stats_table(self.closes, self.as_of, self.benchmark)
        return self._stats


def _limit(v: Any, default: int, cap: int) -> int:
    try:
        return max(1, min(int(v), cap))
    except Exception:   # noqa: BLE001
        return default


def build_pm_readers(data: PMData) -> Dict[str, Reader]:
    """The readers backed by what ``data`` actually carries. A tool with no backing is
    simply absent (and named in ``unavailable_tools``)."""
    allowed = {s.upper() for s in data.universe} | {data.benchmark}
    readers: Dict[str, Reader] = {}

    def _sym(v: Any) -> str:
        return str(v or "").upper().strip()

    def screen_universe(inp: Dict[str, Any]) -> Any:
        key = str(inp.get("sort_by", ""))
        if key not in _SORT_KEYS:
            return {"error": f"sort_by must be one of {list(_SORT_KEYS)}"}
        st = data.stats()
        st = st[st.index.isin(allowed)].dropna(subset=[key])
        trend = inp.get("trend", "any")
        if trend == "above_200d":
            st = st[st["vs_200d"] > 0]
        elif trend == "below_200d":
            st = st[st["vs_200d"] < 0]
        st = st.sort_values(key, ascending=(inp.get("order") == "asc"))
        n = _limit(inp.get("limit"), 25, MAX_SCREEN_ROWS)
        return {"sorted_by": key, "matched": int(len(st)), "universe": len(allowed),
                "rows": [_row(s, r, _SCREEN_KEYS) for s, r in st.head(n).iterrows()]}

    def price_stats(inp: Dict[str, Any]) -> Any:
        st = data.stats()
        out = []
        for t in [_sym(x) for x in (inp.get("tickers") or [])][:MAX_TICKERS]:
            out.append(_row(t, st.loc[t], _FULL_KEYS) if t in st.index
                       else {"symbol": t, "error": "no price data for this symbol"})
        return out

    def price_history(inp: Dict[str, Any]) -> Any:
        t = _sym(inp.get("ticker"))
        s = data.closes.get(t)
        if s is None or len(s) == 0:
            return {"error": f"no price data for {t}"}
        s = s[s.index <= pd.Timestamp(data.as_of)].dropna()
        if inp.get("bars") == "daily":
            s = s.tail(_limit(inp.get("n"), 30, 60))
        else:
            # the last close of each week, under the date it actually traded — a resample
            # would label a part-week with a Friday that has not happened yet
            s = s.groupby(s.index.to_period("W-FRI")).tail(1).tail(_limit(inp.get("n"), 52, 80))
        return {"symbol": t, "closes": [[str(d.date()), round(float(v), 4)]
                                        for d, v in s.items()]}

    def _sec(ticker: str, template: str) -> Any:
        cik = data.cik_of(ticker) if data.cik_of else None
        if not cik:
            return None
        return data.sec_get_json(template.format(cik=int(cik)))

    def fundamentals(inp: Dict[str, Any]) -> Any:
        t = _sym(inp.get("ticker"))
        doc = _sec(t, _SEC_FACTS)
        if doc is None:
            return {"error": f"no SEC registrant found for {t}"}
        st = data.stats()
        last = float(st.loc[t, "last"]) if t in st.index else None
        return {"symbol": t, **fundamentals_from_facts(doc, data.as_of, last)}

    def filings(inp: Dict[str, Any]) -> Any:
        t = _sym(inp.get("ticker"))
        doc = _sec(t, _SEC_SUBS)
        if doc is None:
            return {"error": f"no SEC registrant found for {t}"}
        return {"symbol": t,
                **filings_from_submissions(doc, data.as_of, _limit(inp.get("limit"), 15, 25))}

    def news(inp: Dict[str, Any]) -> Any:
        t = _sym(inp.get("ticker")) or None
        return data.news_fn(t, _limit(inp.get("limit"), 15, 30))

    def track_record(inp: Dict[str, Any]) -> Any:
        b = data.book
        if b is None:
            return {"summary": {"n_calls": 0}, "closed": []}
        return {"summary": b.summary(),
                "closed": b.closed[-_limit(inp.get("limit"), 20, 40):]}

    readers.update(screen_universe=screen_universe, price_stats=price_stats,
                   price_history=price_history, track_record=track_record)
    if data.sec_get_json is not None and data.cik_of is not None:
        readers.update(fundamentals=fundamentals, filings=filings)
    if data.news_fn is not None:
        readers["news"] = news
    if data.rates_reader is not None:
        readers["rates"] = data.rates_reader
    if data.events_reader is not None:
        readers["event_calls"] = data.events_reader
    readers.update({name: t.reader for name, t in data.extra.items() if t.reader is not None})
    return readers


def build_pm_tools(data: PMData) -> AgenticTools:
    catalogue = {**PM_TOOL_SPECS, **{name: t.spec for name, t in data.extra.items()}}
    return AgenticTools(readers=build_pm_readers(data), catalogue=catalogue,
                        max_result_chars=MAX_RESULT_CHARS)


def unavailable_tools(tools: AgenticTools) -> List[str]:
    return sorted(set(tools.catalogue) - set(tools.readers))
