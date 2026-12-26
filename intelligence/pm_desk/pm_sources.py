"""The desk's four extra sources (T-454): what short sellers, insiders, the option market and
analysts are doing.

  short_interest      shares sold short, from the FINRA file our archive keeps
  insider_trades      insiders' own purchases and sales, from their Form 4 filings at the SEC
  options             what the option market charges for movement (derived, delayed quotes)
  analyst_estimates   earnings and sales estimates and how they were revised (Alpha Vantage)

Each has a switch under ``sources`` in config/pm_desk.json. Off: the desk is not offered the
tool and nothing reports it. On with nothing to read from: the reader is None, and the desk,
the log and the report name it like any other tool without data.

They are context for a judgement; nothing here moves a weight. Every input is INJECTED by the
runner, nothing dated after the call is shown, and a source that cannot answer raises one of
the errors below. Only the error's NAME reaches the model, the log and the archive, never a
service's own words: Alpha Vantage's limit message quotes the caller's key.
"""
from __future__ import annotations

import datetime as _dt
import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from core.finra_calendar import file_overdue_after, settlement_dates
from core.sec_http import _read_all
from intelligence.analyst.agentic_tools import Reader
from intelligence.pm_desk.pm_tools import _SEC_SUBS, MAX_TICKERS, PMData, one_spelling


def _spec(description: str, **properties: Any) -> Dict[str, Any]:
    return {"description": description,
            "input_schema": {"type": "object", "properties": properties,
                             "required": list(properties), "additionalProperties": False}}


_TICKER = {"type": "string"}
SOURCE_SPECS: Dict[str, Dict[str, Any]] = {
    "short_interest": _spec(
        f"Shares sold short in up to {MAX_TICKERS} tickers, from FINRA's twice-monthly file: "
        "the count, its change since the file before, how many days of average volume it "
        "would take to buy them back, and where that ranks in the tradable list. The "
        "positions are two to five weeks old.",
        tickers={"type": "array", "items": {"type": "string"}}),
    "insider_trades": _spec(
        "Purchases and sales of its shares that the company's own directors, officers and "
        "10% owners chose to make in the last 90 days, read from their Form 4 filings at the "
        "SEC. Grants, option exercises, shares withheld for tax and trades in options are "
        "counted, not listed. Two studies here found no edge in following insider purchases: "
        "this is context.", ticker=_TICKER),
    "options": _spec(
        "What the option market charges for movement in one stock, at the monthly expiries "
        "nearest 30 and 90 days: implied volatility, the cost of an at-the-money straddle, "
        "the extra price of downside protection, and put and call open interest. Derived "
        "quotes, about 15 minutes old. It prices movement, not direction.", ticker=_TICKER),
    "analyst_estimates": _spec(
        "Analysts' consensus for one company's current and next fiscal quarter and year: "
        "earnings per share and revenue, how far apart the analysts are, and how the "
        "earnings estimate moved over 7, 30 and 90 days. No price targets. About 20 "
        "companies a run at most: ask for finalists and holdings.", ticker=_TICKER),
}


class SourceError(RuntimeError):
    """A source could not answer. The class name is the whole message (see the module)."""


class SecDidNotAnswer(SourceError):
    pass


class UnexpectedAnswer(SourceError):
    pass


class NoFilingCouldBeRead(SourceError):
    pass


class OutOfTimeForThisSource(SourceError):
    pass


class NoUsableQuotes(SourceError):
    pass


class RequestLimitReached(SourceError):
    pass


class KeyRefused(SourceError):
    pass


class ServiceDidNotAnswer(SourceError):
    pass


def has_data(answer: Any) -> bool:
    """Did a source say something about a named stock? "Nothing found" is an answer too, and it
    is no proof that the source works."""
    parts = answer.get("rows") or answer.get("expiries") or [answer]
    return any("error" not in p and p.get("read") != 0 for p in parts)


def _num(v: Any) -> Optional[float]:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if np.isfinite(x) else None


def _round(v: Optional[float], n: int) -> Optional[float]:
    return None if v is None else round(v, n)


def _count(v: Any) -> Optional[int]:
    x = _num(v)
    return None if x is None else round(x)


def _day(v: Any) -> _dt.date:
    return _dt.date.fromisoformat(str(v)[:10])


class _RunTime:
    """How long one source may take in one run, all companies together. The job this runs in
    is killed at 30 minutes, and a slow service must not use them up."""

    def __init__(self, seconds: float, clock: Callable[[], float]) -> None:
        self.left, self._clock, self.began = seconds, clock, 0.0

    def __enter__(self) -> "_RunTime":
        if self.left <= 0:
            raise OutOfTimeForThisSource
        self.began = self._clock()
        return self

    def __exit__(self, *exc: Any) -> None:
        self.left -= self.elapsed()

    def elapsed(self) -> float:
        return self._clock() - self.began


# ── short interest ─────────────────────────────────────────────────────────────
SHORT_HISTORY = 5             # settlement dates shown
SHORT_MAX_AGE_DAYS = 60       # the newest is ordinarily under 37 days old; past this, no data
SHORT_SPAN_DAYS = 150         # holds five files whose newest is 60 days old; the rest stays on disk
_SHORT_COLUMNS = {"settlementDate", "archive_vintage", "symbolCode", "issueName",
                  "marketClassCode", "stockSplitFlag", "currentShortPositionQuantity",
                  "previousShortPositionQuantity", "averageDailyVolumeQuantity"}


def _short_rows(path: Path, day: _dt.date) -> Optional[pd.DataFrame]:
    """The archive's rows that had arrived by ``day``, or None when there is nothing recent.
    A row from before the archive stamped arrivals (T-432) counts from the last day its file
    could have been on time."""
    if not path.exists():
        return None
    import pyarrow.parquet as pq
    df = pd.read_parquet(
        path, columns=[c for c in pq.read_schema(path).names if c in _SHORT_COLUMNS],
        filters=[("settlementDate", ">=", str(day - _dt.timedelta(days=SHORT_SPAN_DAYS)))])
    settled = df["settlementDate"].astype(str).str[:10]
    on_time = settled.map({d: str(file_overdue_after(_day(d))) for d in settled.unique()})
    arrived = df["archive_vintage"].astype(object) if "archive_vintage" in df else on_time
    arrived = arrived.where(arrived.notna(), on_time).astype(str).str[:10]
    df = df.assign(settlementDate=settled)[(arrived <= str(day)).to_numpy()]
    if df.empty or (day - _day(df["settlementDate"].max())).days > SHORT_MAX_AGE_DAYS:
        return None
    shown = sorted(df["settlementDate"].unique())[-SHORT_HISTORY:]
    return df[df["settlementDate"].isin(shown)].drop_duplicates(
        ["settlementDate", "symbolCode"], keep="last")


def _missing_file(day: _dt.date, newest: str) -> Optional[str]:
    """The settlement date whose file was due by ``day`` and is not in the archive."""
    due = [d for d in settlement_dates(day - _dt.timedelta(days=75), day)
           if file_overdue_after(d) < day]
    return str(max(due)) if due and str(max(due)) > newest else None


def _days_to_cover(r: pd.Series) -> Optional[float]:
    """Ours, not FINRA's column: that one is shown as 1 for everything at or under a day."""
    short, volume = _num(r["currentShortPositionQuantity"]), _num(r["averageDailyVolumeQuantity"])
    return short / volume if short is not None and volume and volume > 0 else None


def short_interest_tool(path: Any, data: PMData) -> Optional[Reader]:
    day = _day(data.as_of)
    rows = _short_rows(Path(path), day)
    if rows is None:
        return None
    by_date = {str(d): g.set_index("symbolCode") for d, g in rows.groupby("settlementDate")}
    dates = sorted(by_date)
    newest, missing = dates[-1], _missing_file(day, dates[-1])

    def find(date: str, sym: str) -> Optional[pd.Series]:
        table, code = by_date[date], sym.replace(".", "")
        if code not in table.index:
            return None
        r = table.loc[code]
        # FINRA joins a share class to its ticker (BRK.B is BRKB), which can spell an
        # unrelated fund's name (BRKC): a class share counts only where class shares list
        return None if "." in sym and r["marketClassCode"] not in ("NYSE", "AMEX") else r

    cover = {}
    for s in {one_spelling(u) for u in data.universe}:
        r = find(newest, s)
        if r is not None:
            cover[s] = _days_to_cover(r)
    ranked = pd.Series(cover, dtype="float64").dropna().rank(pct=True)

    def one(sym: str) -> Dict[str, Any]:
        seen = [(d, r) for d in dates if (r := find(d, sym)) is not None]
        if not seen:
            return {"symbol": sym, "error": f"not in FINRA's files from {dates[0]} to {newest}"}
        date, r = seen[-1]
        now, before = (_count(r["currentShortPositionQuantity"]),
                       _count(r["previousShortPositionQuantity"]))
        split = pd.notna(r["stockSplitFlag"]) and str(r["stockSplitFlag"]).strip() != ""
        out = {"symbol": sym, "company": str(r["issueName"])[:60], "settlement_date": date,
               "shares_short": now, "avg_daily_volume": _count(r["averageDailyVolumeQuantity"]),
               "change_pct": (round(100.0 * (now / before - 1.0), 1)
                              if now is not None and before and not split else None),
               "days_to_cover": _round(_days_to_cover(r), 2),
               "days_to_cover_percentile": (round(100 * float(ranked[sym]))
                                            if date == newest and sym in ranked else None),
               "earlier": [[d, _count(q["currentShortPositionQuantity"]),
                            _round(_days_to_cover(q), 2)] for d, q in seen[:-1]]}
        if split:
            out["split_since_the_file_before"] = True
        if date != newest:
            out["not_in_the_newest_file"] = True
        return out

    def read(inp: Dict[str, Any]) -> Any:
        asked = inp.get("tickers") or []
        asked = [asked] if isinstance(asked, str) else list(asked)
        names = list(dict.fromkeys(one_spelling(t) for t in asked if t))
        if not names:
            return {"error": "tickers must name at least one stock"}
        out = {"newest_settlement_date": newest, "rows": [one(s) for s in names[:MAX_TICKERS]],
               "notes": "earlier = [settlement date, shares short, days to cover]; share counts "
                        "are not adjusted for splits. The percentile ranks days to cover in "
                        "the tradable list; 100 is the heaviest. For the part of the company "
                        "sold short, divide by shares_outstanding in fundamentals."}
        if missing:
            out["stale"] = f"the file for {missing} was due and is not in our archive"
        if len(names) > MAX_TICKERS:
            out["not_answered"] = names[MAX_TICKERS:]
        return out

    return read


# ── insider trades ─────────────────────────────────────────────────────────────
INSIDER_DAYS = 90
INSIDER_MAX_FILINGS = 20      # the newest; about a quarter of a second each
INSIDER_MAX_ROWS = 15
INSIDER_SECONDS = 20.0        # one company
INSIDER_RUN_SECONDS = 90.0    # every company of one run
MAX_FORM4_CHARS = 1_000_000
_FORM4_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{folder}/{name}"
_ACCESSION = re.compile(r"\d{10}-\d{2}-\d{6}")
_FORM4_NAME = re.compile(r"(?:xsl[\w.\-]+/)?([\w\-][\w.\-]*\.xml)", re.I)   # drop the display folder


def _text(node: ET.Element, path: str) -> Optional[str]:
    """The text at ``path``; most Form 4 fields wrap theirs in <value>."""
    el = node.find(path)
    if el is None:
        return None
    inner = el.find("value")
    return ((el if inner is None else inner).text or "").strip() or None


def _yes(v: Optional[str]) -> bool:
    return str(v).lower() in ("1", "true", "y", "yes")


def _standing(owner: ET.Element) -> int:
    """0 for an officer, then a director, a 10% owner, and anyone else (a family trust)."""
    rel = [_yes(_text(owner, "reportingOwnerRelationship/" + k))
           for k in ("isOfficer", "isDirector", "isTenPercentOwner")]
    return (rel + [True]).index(True)


def _role(owner: ET.Element, remarks: Optional[str]) -> str:
    rel = "reportingOwnerRelationship/"
    out = []
    if _yes(_text(owner, rel + "isOfficer")):
        title = _text(owner, rel + "officerTitle") or "officer"
        out.append(remarks if remarks and title.lower().startswith("see remark") else title)
    if _yes(_text(owner, rel + "isDirector")):
        out.append("director")
    if _yes(_text(owner, rel + "isTenPercentOwner")):
        out.append("10% owner")
    return ", ".join(x[:60] for x in out) or "other"


def parse_form4(text: str) -> Dict[str, Any]:
    """One Form 4: whose shares, who traded, and the trades in shares the insider chose to make
    (codes P and S). One day's tranches in one account are added up. Counted apart: ``other``,
    rows with any other code; ``derivatives``, every row about options and the like;
    ``unclear``, purchases and sales that could not be understood. RAISES ValueError on
    anything that is not a plain ownership document."""
    if len(text) > MAX_FORM4_CHARS or re.search(r"<!\s*(DOCTYPE|ENTITY)", text, re.I):
        raise ValueError("not a plain ownership document")
    try:
        root = ET.fromstring(text.lstrip("\ufeff \r\n\t"))
    except ET.ParseError as e:
        raise ValueError("unreadable XML") from e
    cik = _text(root, "issuer/issuerCik") or ""
    owners = root.findall("reportingOwner")
    if root.tag != "ownershipDocument" or not cik.isdigit() or not owners:
        raise ValueError("not an ownership document")
    first = min(owners, key=_standing)      # of joint filers, the person before the trust
    who = (_text(first, "reportingOwnerId/rptOwnerName") or "unnamed")[:60]
    if len(owners) > 1:                     # they list the same trade once
        who += f" and {len(owners) - 1} more"
    role = _role(first, _text(root, "remarks"))

    derivatives = Counter((_text(t, "transactionCoding/transactionCode") or "?").upper()
                          for t in root.findall("derivativeTable/derivativeTransaction"))
    other: Counter = Counter()
    unclear = 0
    exercised: set = set()
    groups: Dict[Tuple, Dict[str, Any]] = {}
    for t in root.findall("nonDerivativeTable/nonDerivativeTransaction"):
        code = (_text(t, "transactionCoding/transactionCode") or "").upper()
        side = _text(t, "transactionAmounts/transactionAcquiredDisposedCode")
        date = (_text(t, "transactionDate") or "")[:10]
        shares = _num(_text(t, "transactionAmounts/transactionShares"))
        if code == "M":
            exercised.add(date)
        if code and code not in ("P", "S"):
            other[code] += 1
            continue
        if ((code, side) not in (("P", "A"), ("S", "D")) or not shares or shares <= 0
                or not re.fullmatch(r"\d{4}-\d\d-\d\d", date)):
            unclear += 1
            continue
        direct = _text(t, "ownershipNature/directOrIndirectOwnership") != "I"
        key = (code, date, (_text(t, "securityTitle") or "")[:40], direct,
               _text(t, "ownershipNature/natureOfOwnership"))
        g = groups.setdefault(key, {"shares": 0.0, "priced": 0.0, "value": 0.0})
        price = _num(_text(t, "transactionAmounts/transactionPricePerShare"))
        g["shares"] += shares
        if price and price > 0:             # a price may be only a footnote
            g["priced"] += shares
            g["value"] += shares * price
        g["left"] = _num(_text(t, "postTransactionAmounts/sharesOwnedFollowingTransaction"))

    trades = []
    for (code, date, title, direct, _), g in groups.items():
        rec = {"who": who, "role": role, "trade": "bought" if code == "P" else "sold",
               "date": date, "shares": round(g["shares"]),
               "avg_price": round(g["value"] / g["priced"], 2) if g["priced"] else None,
               "value_usd": round(g["value"]) if g["priced"] else None,
               "holds_after": _round(g["left"], 0), "security": title,
               "held": "directly" if direct else "indirectly"}
        if g["priced"] < g["shares"]:
            rec["shares_without_a_price"] = round(g["shares"] - g["priced"])
        if code == "S" and date in exercised:
            rec["option_exercise_same_day"] = True
        trades.append(rec)
    return {"issuer_cik": int(cik), "plan_10b5_1": _yes(_text(root, "aff10b5One")),
            "trades": trades, "other": other, "derivatives": derivatives, "unclear": unclear}


def _insider_totals(trades: List[Dict[str, Any]]) -> Dict[str, Any]:
    def total(key: str, rows: List[Dict[str, Any]]) -> int:
        return sum(t.get(key) or 0 for t in rows)
    planned = [t for t in trades if t["plan_10b5_1"]]
    out = {"trades": len(trades), "insiders": len({t["who"] for t in trades}),
           "value_usd": total("value_usd", trades),
           "value_usd_under_10b5_1_plans": total("value_usd", planned)}
    unpriced = total("shares_without_a_price", trades)      # not in value_usd
    return {**out, "shares_without_a_price": unpriced} if unpriced else out


def insider_trades_tool(data: PMData, get_text: Optional[Callable[[str], Optional[str]]], *,
                        clock: Callable[[], float] = time.monotonic) -> Optional[Reader]:
    if data.sec_get_json is None or data.cik_of is None or get_text is None:
        return None
    day = _day(data.as_of)
    since = str(day - _dt.timedelta(days=INSIDER_DAYS))
    kept: Dict[str, Any] = {}
    run = _RunTime(INSIDER_RUN_SECONDS, clock)

    def listed(cik: int) -> Tuple[str, List[tuple]]:
        doc = data.sec_get_json(_SEC_SUBS.format(cik=cik))
        if not doc:
            raise SecDidNotAnswer
        recent = (doc.get("filings") or {}).get("recent") or {}
        cols = [recent.get(k) for k in ("form", "filingDate", "accessionNumber",
                                        "primaryDocument")]
        if not all(isinstance(c, list) for c in cols) or len({len(c) for c in cols}) != 1:
            raise UnexpectedAnswer
        rows = [r for r in zip(*cols) if r[0] in ("4", "4/A") and since <= str(r[1]) <= str(day)]
        return str(doc.get("name") or ""), sorted(rows, key=lambda r: str(r[1]), reverse=True)

    def read_company(sym: str, cik: int) -> Dict[str, Any]:
        name, rows = listed(cik)
        form4 = [r for r in rows if r[0] == "4"]
        n: Counter = Counter()
        other: Counter = Counter()
        derivatives: Counter = Counter()
        left_out: Counter = Counter()
        trades: List[Dict[str, Any]] = []
        for _, filed, accession, document in form4[:INSIDER_MAX_FILINGS]:
            if run.elapsed() > INSIDER_SECONDS:
                break
            m = _FORM4_NAME.fullmatch(str(document))
            text = (get_text(_FORM4_URL.format(cik=cik, folder=accession.replace("-", ""),
                                               name=m.group(1)))
                    if m and _ACCESSION.fullmatch(str(accession)) else None)
            try:
                f = parse_form4(text or "")
            except ValueError:
                n["could not be read"] += 1
                continue
            if f["issuer_cik"] != cik:      # this company as the owner of another one's shares
                n["about another company's shares"] += 1
                continue
            n["read"] += 1
            other.update(f["other"])
            derivatives.update(f["derivatives"])
            left_out["unclear in the filing"] += f["unclear"]
            for t in f["trades"]:
                if t["date"] < since:
                    left_out[f"made before {since}, reported late"] += 1
                elif t["date"] > str(filed):
                    left_out["unclear in the filing"] += 1
                else:
                    trades.append({**t, "filed": str(filed), "plan_10b5_1": f["plan_10b5_1"]})
        if form4 and not n["read"] and (n["could not be read"]
                                        or not n["about another company's shares"]):
            raise NoFilingCouldBeRead       # never "no insider traded"
        n["not reached"] = len(form4) - sum(n.values())
        n["amendments (4/A), not read"] = len(rows) - len(form4)
        bought = [t for t in trades if t["trade"] == "bought"]
        sold = [t for t in trades if t["trade"] == "sold"]
        shown = sorted(trades, key=lambda t: (
            t["trade"] != "bought", "shares_without_a_price" not in t, -(t["value_usd"] or 0)))
        out = {"symbol": sym, "company": name[:60], "from": since, "to": str(day),
               "form4_filings": len(form4), "read": n.pop("read", 0),
               "not_read": {k: v for k, v in n.items() if v},
               "bought": _insider_totals(bought), "sold": _insider_totals(sold),
               "trades": shown[:INSIDER_MAX_ROWS],
               "purchases_and_sales_left_out": {k: v for k, v in left_out.items() if v},
               "other_transactions": dict(other.most_common(8)),
               "derivative_transactions": dict(derivatives.most_common(8)),
               "notes": "Purchases first, then sales by size. A sale under a 10b5-1 plan was "
                        "scheduled in advance. A trade without a price is often a transfer "
                        "between related owners, not a market trade. Owners who report the same "
                        "shares in separate filings are counted separately. other_transactions "
                        "counts what is not a choice to buy or sell: A grant, M option exercise, "
                        "F withheld for tax, G gift, D returned to the company. "
                        "derivative_transactions counts options and the like by the same codes; "
                        "a P or S there is a trade that is not listed here."}
        if len(shown) > INSIDER_MAX_ROWS:
            out["trades_not_shown"] = len(shown) - INSIDER_MAX_ROWS
        return out

    def read(inp: Dict[str, Any]) -> Any:
        sym = one_spelling(inp.get("ticker") or "")
        if sym in data.funds:
            return {"symbol": sym, "error": "a fund: it has no insiders"}
        cik = data.cik_of(sym)
        if not cik:
            return {"symbol": sym, "error": "no SEC registrant found"}
        if sym not in kept:
            with run:
                kept[sym] = read_company(sym, int(cik))
        return kept[sym]

    return read


# ── options ────────────────────────────────────────────────────────────────────
MIN_REAL_QUOTES = 10          # per expiry, calls and puts together
ATM_MAX_DISTANCE = 0.05       # of the price
SKEW_DELTA, SKEW_SLACK = 0.25, 0.10
OPTIONS_RUN_SECONDS = 120.0   # every stock of one run


def _expiry_block(g: pd.DataFrame, price: float, day: _dt.date) -> Dict[str, Any]:
    """One expiry, from the archiver's rows. Prices and volatilities use real quotes only."""
    expiry = _day(g["expiry"].iloc[0])
    out: Dict[str, Any] = {"expiry": str(expiry), "days": (expiry - day).days}
    for name, kind in (("puts", "P"), ("calls", "C")):       # none reported is None, not 0
        held = pd.to_numeric(g.loc[g["option_type"] == kind, "open_interest"], errors="coerce")
        out[f"open_interest_{name}"] = _count(held.sum(min_count=1))
    q = g[g["real_quote"].astype(bool)].assign(mid=lambda d: (d["bid"] + d["ask"]) / 2.0)
    out["usable_quotes"] = len(q)
    if len(q) < MIN_REAL_QUOTES:
        out["error"] = "too few usable quotes to price this expiry"
        return out
    c, p = (q[q["option_type"] == k].drop_duplicates("strike").set_index("strike")
            for k in ("C", "P"))
    both = c.index.intersection(p.index)
    if len(both):
        k = min(both, key=lambda s: abs(s / price - 1.0))
        if abs(k / price - 1.0) <= ATM_MAX_DISTANCE:
            mid = c.at[k, "mid"] + p.at[k, "mid"]
            spread = c.at[k, "ask"] - c.at[k, "bid"] + p.at[k, "ask"] - p.at[k, "bid"]
            out.update(implied_vol=round(float(c.at[k, "iv"] + p.at[k, "iv"]) / 2.0, 4),
                       straddle_pct_of_price=round(100.0 * float(mid / price), 1),
                       straddle_spread_pct=round(100.0 * float(spread / mid), 1))

    def iv_at(side: pd.DataFrame, delta: float) -> Optional[float]:
        gap = (side["delta"] - delta).abs().dropna()
        return (float(side.at[gap.idxmin(), "iv"])
                if len(gap) and gap.min() <= SKEW_SLACK else None)

    low, high = iv_at(p, -SKEW_DELTA), iv_at(c, SKEW_DELTA)
    if low is not None and high is not None:
        out["put_minus_call_vol_25_delta"] = round(low - high, 4)
    return out


def options_tool(fetch: Optional[Callable[[str, float], Dict[str, Any]]], data: PMData, *,
                 clock: Callable[[], float] = time.monotonic) -> Optional[Reader]:
    """``fetch(symbol, price)`` returns {"rows": the archiver's rows, "day": the session the
    quotes are from, "price": the stock's price in that session}, or raises."""
    if fetch is None:
        return None
    kept: Dict[str, Any] = {}
    run = _RunTime(OPTIONS_RUN_SECONDS, clock)

    def read(inp: Dict[str, Any]) -> Any:
        sym = one_spelling(inp.get("ticker") or "")
        if "." in sym:
            return {"symbol": sym, "error": "a share class: its options trade under another "
                                            "name, which this source does not map"}
        st = data.stats()
        last = _num(st.at[sym, "last"]) if sym in st.index else None
        if not last:
            return {"symbol": sym, "error": "no price data for this symbol"}
        if sym not in kept:
            with run:
                got = fetch(sym, last)
            rows, price, day = got["rows"], float(got["price"]), got["day"]
            real = rows[rows["real_quote"].astype(bool)] if len(rows) else rows
            if str(day) < str(data.as_of)[:10] or not len(real) or not price > 0:
                raise NoUsableQuotes
            blocks = [_expiry_block(g, price, day) for _, g in rows.groupby("expiry")]
            vol = _num(st.at[sym, "vol_3m"])
            near = next((b["implied_vol"] for b in blocks if "implied_vol" in b), None)
            kept[sym] = {
                "symbol": sym, "price": round(price, 2),
                "newest_quote_utc": str(real["quote_ts"].max())[:16], "expiries": blocks,
                "realised_vol_3m": _round(vol, 4),
                "implied_over_realised": round(near / vol, 2) if near and vol else None,
                "notes": "straddle_pct_of_price is what a buyer pays for a move either way by "
                         "the expiry; it says nothing about direction. put_minus_call_vol is "
                         "the extra price of downside protection. Open interest counts "
                         "strikes within 20% of the price."}
        return kept[sym]

    return read


# ── analyst estimates ──────────────────────────────────────────────────────────
AV_KEY_ENV = "ALPHAVANTAGE_API_KEY"
AV_URL = "https://www.alphavantage.co/query"
AV_MAX_REQUESTS = 20          # of the free key's 25 a day
AV_PACE_S = 1.3               # it takes one request a second
AV_HEADERS = {"User-Agent": "research-client/1.0"}      # nameless on purpose
AV_TIMEOUT_S = 20.0           # one request, connecting included; one stalled read can overrun it
RECENT_PERIOD_DAYS = 60       # a period that ended this recently may still be unreported


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """The key is in the address, so the request goes to no other host."""

    def redirect_request(self, *a: Any, **k: Any) -> None:
        return None


def _av_get(params: Dict[str, str]) -> Any:
    deadline = time.monotonic() + AV_TIMEOUT_S
    req = urllib.request.Request(f"{AV_URL}?{urllib.parse.urlencode(params)}", headers=AV_HEADERS)
    with urllib.request.build_opener(_NoRedirect()).open(req, timeout=AV_TIMEOUT_S / 2) as resp:
        return json.loads(_read_all(resp, deadline, time.monotonic))


class AlphaVantage:
    """The estimates endpoint inside its free limits. It refuses with HTTP 200 and a sentence;
    the sentence is classified here and goes no further, because it can quote the key."""

    def __init__(self, key: str, *, get: Optional[Callable[[Dict[str, str]], Any]] = None,
                 sleep: Callable[[float], None] = time.sleep,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._key, self._get, self._sleep, self._clock = key, get, sleep, clock
        self._left, self._last, self._failed = AV_MAX_REQUESTS, float("-inf"), 0
        self._stop: Optional[type] = None       # why no further request is worth making

    def _ask(self, symbol: str) -> Dict[str, Any]:
        if self._stop is not None:
            raise self._stop
        if self._left <= 0:
            raise RequestLimitReached
        wait = self._last + AV_PACE_S - self._clock()
        if wait > 0:
            self._sleep(wait)
        self._left -= 1
        answered = True
        try:
            doc = (self._get or _av_get)({"function": "EARNINGS_ESTIMATES", "symbol": symbol,
                                          "apikey": self._key})
        except Exception:   # noqa: BLE001 — it may quote the address, and so the key: not kept
            answered = False
        self._last = self._clock()
        self._failed = 0 if answered else self._failed + 1
        if not answered:
            if self._failed >= 2:
                self._stop = ServiceDidNotAnswer
            raise ServiceDidNotAnswer
        if not isinstance(doc, dict):
            raise UnexpectedAnswer
        return doc

    def estimates(self, symbol: str) -> List[Any]:
        """The company's rows; an empty list when the service has none."""
        doc = self._ask(symbol)
        if "spreading out" in _said(doc):       # asked too fast: once more
            doc = self._ask(symbol)
        if isinstance(doc.get("estimates"), list):
            if one_spelling(doc.get("symbol") or "") != one_spelling(symbol):
                raise UnexpectedAnswer
            return doc["estimates"]
        if not doc:
            return []
        said = _said(doc)
        if "spreading out" in said:             # this one mentions the daily limit as well
            raise ServiceDidNotAnswer
        if "per day" in said or "rate limit" in said:
            self._stop = RequestLimitReached
        elif "apikey" in said or "premium" in said:
            self._stop = KeyRefused
        raise self._stop or UnexpectedAnswer


def _said(doc: Dict[str, Any]) -> str:
    return " ".join(v for v in doc.values() if isinstance(v, str)).lower()


def _estimate(r: Dict[str, Any], day: _dt.date) -> Optional[Dict[str, Any]]:
    """One fiscal period, or None when it is over and done with, or empty. RAISES on a row that
    is not one: that must not read as "no estimates"."""
    end = _day(r["date"])
    eps, sales = _num(r["eps_estimate_average"]), _num(r["revenue_estimate_average"])
    if end < day - _dt.timedelta(days=RECENT_PERIOD_DAYS) or (eps is None and sales is None):
        return None

    def eps_of(k: str) -> Optional[float]:
        return _round(_num(r.get(f"eps_estimate_{k}")), 4)

    out = {"period": str(r.get("horizon"))[:20], "ends": str(end), "eps": eps_of("average"),
           "eps_low": eps_of("low"), "eps_high": eps_of("high"),
           "analysts": _count(r.get("eps_estimate_analyst_count")),
           **{f"eps_{n}d_ago": eps_of(f"average_{n}_days_ago") for n in (7, 30, 90)},
           "raised_30d": _count(r.get("eps_estimate_revision_up_trailing_30_days")),
           "cut_30d": _count(r.get("eps_estimate_revision_down_trailing_30_days")),
           "revenue": sales, "revenue_low": _num(r.get("revenue_estimate_low")),
           "revenue_high": _num(r.get("revenue_estimate_high"))}
    before = _num(r.get("eps_estimate_average_90_days_ago"))
    if eps is not None and before is not None and before > 0.01:
        out["eps_change_90d_pct"] = round(100.0 * (eps / before - 1.0), 1)
    if end <= day:
        out["already_ended"] = True
    return out


def analyst_estimates_tool(service: Optional[AlphaVantage], data: PMData) -> Optional[Reader]:
    if service is None:
        return None
    day = _day(data.as_of)
    kept: Dict[str, Any] = {}

    def read(inp: Dict[str, Any]) -> Any:
        sym = one_spelling(inp.get("ticker") or "")
        if not sym or sym in data.funds:
            return {"symbol": sym, "error": "name one company; a fund has no estimates"}
        if sym not in kept:
            periods, odd = [], 0
            for r in service.estimates(sym.replace(".", "-")):    # it writes BRK-B
                try:
                    periods.append(_estimate(r, day))
                except (KeyError, TypeError, ValueError):
                    odd += 1
            periods = [p for p in periods if p]
            if odd and not periods:
                raise UnexpectedAnswer
            if periods:
                kept[sym] = {
                    "symbol": sym, "periods": sorted(periods, key=lambda e: e["ends"])[:6],
                    "notes": "Analysts' consensus as of today, in the currency the company "
                             "reports in. raised_30d and cut_30d count analysts. A period that "
                             "has already ended may still be unreported: see filings."}
            else:
                kept[sym] = {"symbol": sym, "error": "no current estimates for this company"}
        return kept[sym]

    return read
