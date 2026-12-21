"""
scripts/archive_altdata_t136.py
===============================
T-2026-06-10-136 Part D — alt-data pulls + forward archivers ($0).

ONE-TIME BULK (backtestable-now indices; revision semantics noted per source):
  - GPR (Caldara-Iacoviello geopolitical risk): daily-recent + monthly-history
    XLS from matteoiacoviello.com. REVISION NOTE: GPR is reconstructed from
    newspaper archives and the full series is re-released monthly — values
    can revise; archive every vintage (dated pulls), use as point-in-time
    only from our archive dates forward.
  - EPU (Baker-Bloom-Davis policy uncertainty): daily US series CSV from
    policyuncertainty.com. Same revision caveat (constructed index).
  - GDELT: the 1979+ BULK event archive is GB-scale (BigQuery/bulk job) —
    out of scope here, FLAGGED as follow-up. What we archive forward: the
    GDELT v2 doc-API tone timelines for fixed macro query buckets (shallow
    but ours from today).

FORWARD ARCHIVERS (the hoard-now principle; cron-able, idempotent):
  - Polymarket (gamma-api.polymarket.com, public): daily snapshot of active
    markets in macro/Fed/recession/election/geopolitics buckets.
  - Kalshi (public market-data API): the macro SERIES listed in the reviewed, committed
    config/kalshi_macro_series.json (T-405, 2026-11-19). One request per listed series,
    under a time budget and a request cap.

KALSHI SNAPSHOT HISTORY (T-405 — read before using kalshi_snapshots.parquet):
  Every row written June → 2026-11-18 (21,294 rows) is a multivariate sports parlay
  (ticker prefix KXMVE). The old selector paged the first 2,000 OPEN markets — on the
  current API almost all of them parlays — and kept titles containing a keyword as a
  SUBSTRING, so "powell" matched Norman Powell and "gold" matched Golden State. Those rows
  carry no quote (0.0 bid, 0.0 last, 0 volume). They are KEPT, never rewritten
  ([NN-ARCHIVE]), and stay identifiable: `selector` is null and the ticker starts with
  KXMVE. Rows from T-405 on carry `selector == "series_v1"` and `series_ticker`. Filter on
  `selector` before using this file. The old selector's code is in git history (b74a490).

  Which series are listed: `--discover-kalshi-series` reads /series and the open events,
  keeps macro series by a whole-word match on the series title (or an exact Kalshi tag),
  drops parlays/combos, KXFED (snapshot_kxfed has it), intraday series and state/city
  series, and writes the config for review. Re-run it when Kalshi lists new series.

  A "real quote" (T-405) is bid > 0, or last > 0, or 0 < ask < 1. A zero bid, a zero last
  and a 1.00 ask are an empty book. The snapshot's priced count and its fail-closed check,
  and both resolvers' choice of what to look up, use this rule.

Output: data/macro_data/alt/*.parquet (+ dated snapshot rows appended)
Usage: python -m scripts.archive_altdata_t136                       (the daily run)
       python -m scripts.archive_altdata_t136 --discover-kalshi-series
       python -m scripts.archive_altdata_t136 --kalshi-only --out-dir DIR   (smoke)
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import sys
import threading
import time
import urllib.request
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote, quote_plus, urlencode, urlparse

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

OUT_DIR = ROOT / "data" / "macro_data" / "alt"
# Generic client name for every NON-SEC host (privacy, 2026-11-17): the owner's contact
# address is approved for SEC EDGAR hosts ONLY (user ruling 2026-11-11). Before this fix the
# contact UA went to every host this script calls (Polymarket, Kalshi, FRED, Wayback,
# USASpending, policyuncertainty.com, matteoiacoviello.com). `_get` picks SEC_UA only for
# sec.gov hosts.
UA = {"User-Agent": "ArchonDEX-research/1.0"}
# T-419 (2026-11-30): FRED is asked under urllib's OWN client name, not the one above.
# FRED's edge serves or refuses a request by its User-Agent. Measured from this laptop:
#   served, 0.3-0.7 s      "python-urllib" (curl and urllib), "Python-urllib/3.14" (urllib)
#   refused                "Example-research/1.0", "research-client/1.0",
#                          "Example-client/1.0", "Example Research", "Mozilla/5.0"
# A refusal is an immediate stream reset over HTTP/2 and, over HTTP/1.1 (what urllib
# speaks), a connection held open with no byte sent — 75 s and still nothing — which the
# pull reports as "TimeoutError: The read operation timed out". A control request under
# "python-urllib" straight after the refusals was served, so it is the name and not a rate
# limit — and a longer timeout or a retry cannot help: the request is refused, not slow.
# The name above first went to FRED with the 2026-11-17 privacy fix (21:42). On the laptop
# the pull last worked at 17:30 that day and has timed out from the next run (11-18); the
# cloud's copy ends 11-18, the day the fleet was redeployed with the fix (21:31). One laptop
# run, 11-28, got through — unexplained. The exact string above was NOT re-sent for this
# diagnosis (it names the project); names of its shape were, and were refused.
# Why urllib's default rather than another served name: it is what the client is, it names
# neither the project nor the owner, and it is what every `pandas.read_csv(<FRED url>)`
# sends. Exact host only: a Wayback URL that embeds a FRED URL is not FRED.
# T-452 (2026-12-21): from the afternoon of 2026-12-18 FRED's CDN answers 403 Access Denied
# to EVERY scripted request for fredgraph.csv — this name and curl alike, from the laptop and
# from AWS. No other name or header is tried against that: it would be evading FRED's block.
# The two FRED pulls read FRED's official API instead when the key is set (see the T-452
# block below); its host gets this same name — what the client is.
FRED_HOST = "fred.stlouisfed.org"
FRED_API_HOST = "api.stlouisfed.org"
FRED_UA = {"User-Agent": f"Python-urllib/{urllib.request.__version__}"}
SNAP_DATE = pd.Timestamp.now().strftime("%Y-%m-%d")

KEYWORDS = ["fed", "rate", "recession", "inflation", "cpi", "gdp", "election",
            "president", "war", "china", "tariff", "geopolit", "nuclear",
            "oil", "opec", "treasury", "shutdown", "debt ceiling",
            # widened 2026-07-07 (info-layer program day-1): filtering later is
            # possible, un-missing markets is not. Dedup keys make this safe.
            "fomc", "powell", "rate cut", "rate hike", "payroll", "jobs report",
            "unemployment", "pce", "ppi", "vix", "volatility", "s&p", "sp500",
            "nasdaq", "stock market", "bitcoin", "crypto", "taiwan", "sanction",
            "bank", "default", "yield", "bond", "dollar", "gold", "housing",
            "mortgage", "energy", "gas price", "strike", "congress", "senate"]


def _is_sec_host(url: str) -> bool:
    from urllib.parse import urlparse
    host = (urlparse(url).hostname or "").lower()
    return host == "sec.gov" or host.endswith(".sec.gov")


def _is_fred_host(url: str) -> bool:
    """FRED's site or its API (T-452), by exact host."""
    return (urlparse(url).hostname or "").lower() in (FRED_HOST, FRED_API_HOST)


def _headers_for(url: str) -> dict:
    """SEC hosts get the declared-contact UA their fair-access policy requires; FRED (site
    and API) gets urllib's own client name (its edge refused names shaped like the generic
    one — see FRED_UA); every other host gets the generic client name. Never send the contact
    address anywhere else."""
    if _is_sec_host(url):
        return SEC_UA
    return FRED_UA if _is_fred_host(url) else UA


def _get(url: str, timeout: int = 90) -> bytes:
    if _is_sec_host(url):
        # sec.gov: the contact user agent must not follow a redirect off the host, and
        # `timeout` bounds the whole request, not each read (core/sec_http.py).
        from core.sec_http import fetch
        return fetch(url, _headers_for(url), timeout=timeout)
    req = urllib.request.Request(url, headers=_headers_for(url))
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _append(df: pd.DataFrame, path: Path, keys: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        df = pd.concat([pd.read_parquet(path), df], ignore_index=True)
    df.drop_duplicates(subset=keys, keep="last").to_parquet(path, index=False)


def pull_gpr() -> str:
    from scripts._xlsx_min import read_xlsx_first_sheet
    got = []
    # No Excel engine installed (no-new-deps): try .xlsx variants (stdlib
    # parser); legacy binary .xls is unsupported -> flagged if only .xls exists.
    for name, urls in [
        ("gpr_daily_recent", [
            "https://www.matteoiacoviello.com/gpr_files/data_gpr_daily_recent.xlsx",
            "https://www.matteoiacoviello.com/gpr_files/data_gpr_daily_recent.xls"]),
        ("gpr_monthly_full", [
            "https://www.matteoiacoviello.com/gpr_files/data_gpr_export.xlsx",
            "https://www.matteoiacoviello.com/gpr_files/data_gpr_export.xls"]),
    ]:
        ok = False
        for url in urls:
            try:
                blob = _get(url)
                if url.endswith(".xlsx"):
                    df = read_xlsx_first_sheet(blob)
                else:
                    # legacy binary .xls — xlrd dep user-approved 2026-06-10
                    try:
                        import io
                        import pandas as _pd
                        df = _pd.read_excel(io.BytesIO(blob), engine="xlrd")
                    except ImportError:
                        got.append(f"{name}: only legacy .xls reachable — "
                                   f"UNPARSEABLE without xlrd (dep approval needed)")
                        ok = True
                        break
                df.columns = [str(c).strip().lower() for c in df.columns]
                df["archive_vintage"] = SNAP_DATE
                dcol = next((c for c in df.columns if "date" in c or c in ("day", "month")),
                            df.columns[0])
                _append(df, OUT_DIR / f"{name}.parquet", [dcol, "archive_vintage"])
                got.append(f"{name}({len(df)})")
                ok = True
                break
            except Exception:
                continue
        if not ok:
            got.append(f"{name} FAILED (no variant reachable)")
        time.sleep(0.3)
    return "gpr: " + ", ".join(got) + " | revision-prone constructed index; vintage-stamped"


def pull_epu() -> str:
    got = []
    from scripts._xlsx_min import read_xlsx_first_sheet
    for name, url in [
        ("epu_daily_us", "https://www.policyuncertainty.com/media/All_Daily_Policy_Data.csv"),
        ("epu_monthly_us", "https://www.policyuncertainty.com/media/US_Policy_Uncertainty_Data.xlsx"),
    ]:
        try:
            blob = _get(url)
            df = (pd.read_csv(io.BytesIO(blob)) if url.endswith(".csv")
                  else read_xlsx_first_sheet(blob))
            df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
            df["archive_vintage"] = SNAP_DATE
            _append(df, OUT_DIR / f"{name}.parquet",
                    list(df.columns[:3]) + ["archive_vintage"])
            got.append(f"{name}({len(df)})")
        except Exception as e:
            got.append(f"{name} FAILED ({type(e).__name__})")
        time.sleep(0.3)
    return "epu: " + ", ".join(got) + " | revision-prone constructed index; vintage-stamped"



def snapshot_polymarket() -> str:
    try:
        rows, offset = [], 0
        while offset <= 1000:
            url = (f"https://gamma-api.polymarket.com/markets?closed=false"
                   f"&limit=100&offset={offset}")
            page = json.loads(_get(url, timeout=60))
            if not page:
                break
            rows += page
            offset += 100
            time.sleep(0.2)
        recs = []
        for m in rows:
            text = (str(m.get("question", "")) + " " + str(m.get("category", ""))).lower()
            if not any(k in text for k in KEYWORDS):
                continue
            recs.append({
                "snap_date": SNAP_DATE,
                "id": m.get("id"),
                "question": m.get("question"),
                "category": m.get("category"),
                "outcomes": str(m.get("outcomes")),
                "prices": str(m.get("outcomePrices")),
                "volume": m.get("volume"),
                "end_date": m.get("endDate"),
                # 2026-11-17: the quote fields the probe audit (T-403) found missing.
                "best_bid": _num(m.get("bestBid")),
                "best_ask": _num(m.get("bestAsk")),
                "last_trade_price": _num(m.get("lastTradePrice")),
                "spread": _num(m.get("spread")),
                "liquidity": _num(m.get("liquidityNum")),
                "volume_24h": _num(m.get("volume24hr")),
                "condition_id": m.get("conditionId"),
            })
        df = pd.DataFrame(recs)
        if df.empty:
            return "polymarket: 0 matching markets (keyword set?)"
        # T-405: a real quote, not merely a non-null field (a 0 bid / 1.00 ask is empty).
        quoted = int(_real_quote(df["best_bid"], df["best_ask"], df["last_trade_price"]).sum())
        if quoted == 0:
            # Fail closed: a day of rows with no quote at all is a changed schema, not a
            # quiet market. Write nothing, so the verifier's zero-fresh-rows gate fires.
            return (f"polymarket: FAILED — {len(df)} matching markets but NONE carries a real "
                    f"quote (API field names changed?); nothing written — LOUD")
        _append(df, OUT_DIR / "polymarket_snapshots.parquet", ["snap_date", "id"])
        return f"polymarket: snapped {len(df)} macro-bucket markets ({quoted} quoted)"
    except Exception as e:
        return f"polymarket: FAILED ({type(e).__name__}: {e})"


# --- T-405 (2026-11-19): the Kalshi archive selects by SERIES ------------------------------ #
# See the module docstring for why: the old open-market paging + substring keywords archived
# nothing but parlays. Discovery (rare, reviewed) writes the series list; the daily snapshot
# reads only that list and never falls back to paging the open-market firehose.
KALSHI_API = "https://api.elections.kalshi.com/trade-api/v2"
KALSHI_SERIES_CONFIG = ROOT / "config" / "kalshi_macro_series.json"
KALSHI_SELECTOR = "series_v1"
KALSHI_TIME_BUDGET_S = 180.0        # the daily snapshot's wall-clock cap
KALSHI_MAX_REQUESTS = 600           # and its request cap (one per series, + cursor pages)
# Concurrency, measured 2026-11-19 on the public endpoint: 1 worker = 403 requests in 177 s,
# 0 errors; 4 workers = ~68 s but 21-30 series lost to HTTP 429. Two workers with backoff.
KALSHI_WORKERS = 2                  # concurrent series fetches (I/O-bound; see snapshot_kalshi)
KALSHI_PAUSE_S = 0.1                # per worker, between requests
KALSHI_429_RETRIES = 3              # per request, backing off 1/2/4 s (or Retry-After)
KALSHI_TIMEOUT_S = 20               # per request; bounds the overrun past the deadline
KALSHI_MAX_PAGES_PER_SERIES = 5     # 5 x 1000 markets; one endless cursor cannot eat the budget
KALSHI_DISCOVERY_MAX_PAGES = 400    # /events?status=open pages (200 each) before discovery gives up
# A recurring series BETWEEN events (last one settled, next not listed yet) is still listed if
# its latest settled event closed within this window. 120 days = a quarterly cycle (~92 days,
# the longest normal gap of a monthly/quarterly series) plus four weeks of listing slack.
# one_off series never list again, so they need an open event. Annual series can gap longer;
# a re-discovery picks them up when relisted (the snapshot WARNs past KALSHI_CONFIG_STALE_DAYS).
KALSHI_DISCOVERY_LOOKBACK_DAYS = 120
KALSHI_DISCOVERY_MAX_ERROR_SHARE = 0.10   # more lookup errors than this -> config not written
KALSHI_CONFIG_STALE_DAYS = 60       # the snapshot line WARNs when the series list is older
# The snapshot writes what came back (hoard), but the day is a FAILED day — main() exits
# non-zero so the wrapper alarms — when fewer than this share of listed series completed
# (an empty pull is a completed series) or the budget cut the run short.
KALSHI_MIN_COMPLETE_SHARE = 0.90
# ... and it writes NOTHING when fewer than this share of rows carry a real quote (measured
# 2026-11-19: 5,653 of 5,681 = 99.5 %), or when any price is outside [0, 1] (a units change,
# e.g. cents: the numbers would be wrong, not just empty).
KALSHI_MIN_QUOTED_SHARE = 0.50
_KALSHI_PRICE_COLS = ("yes_bid", "yes_ask", "no_bid", "no_ask", "last_price")

# Intraday series are skipped: a once-a-day snapshot of a market that lives 15 minutes or an
# hour is one random intraday point on an underlying whose price we already have, and the
# hourly ladders are the heaviest series per row (6 open events x a strike ladder each).
KALSHI_SKIP_FREQUENCIES = frozenset({"fifteen_min", "hourly"})


def _word_pattern(words: Iterable[str], capture: bool = True) -> str:
    """A regex matching any of ``words`` as a WHOLE word (use with re.IGNORECASE); one
    capture group when ``capture`` (for str.extract), none otherwise (for str.contains).

    Alphanumeric lookarounds rather than ``\\b``: ``\\b`` misfires on tokens that begin or
    end with punctuation ("s&p 500", "eur/usd"). Whole-word matching is what stops "gold"
    matching "Golden State". It does not stop a person's name ("Norman Powell" contains the
    word "powell"), so no person names are keywords and the category gate comes first."""
    alts = "|".join(re.escape(w) for w in sorted(set(words), key=len, reverse=True))
    group = "(" if capture else "(?:"
    return rf"(?<![a-z0-9]){group}{alts})(?![a-z0-9])"


# Title keywords for Economics / Financials / Commodities series. Words, not stems.
_MACRO_TITLE_WORDS = (
    # prices
    "inflation", "deflation", "cpi", "pce", "ppi",
    # labour
    "unemployment", "payrolls", "jobs numbers", "jobs report", "jobless claims",
    "initial claims", "nonfarm", "job openings", "jolts", "adp", "hourly earnings",
    "labor force participation", "sahm rule",
    # activity
    "gdp", "recession", "recessions", "retail sales", "ism", "pmi", "consumer sentiment",
    "industrial production", "durable goods", "productivity", "trade deficit",
    "balance of trade",
    # housing
    "housing starts", "home sales", "building permits", "mortgage", "case-shiller",
    # rates, money, credit
    "fed", "fomc", "federal reserve", "fed funds", "rate cut", "rate cuts", "rate hike",
    "rate hikes", "interest rate", "dot plot", "balance sheet", "sofr", "effr", "treasury",
    "treasuries", "ust", "2y", "5y", "7y", "10y", "30y", "m2", "money supply", "central bank",
    "credit rating", "default", "defaults", "debt ceiling", "deficit",
    # equity indices and risk
    "s&p 500", "s&p500", "s&p", "sp500", "nasdaq", "nasdaq-100", "dow jones", "djia",
    "russell 2000", "vix", "fear and greed", "stock market", "nyse",
    # currencies
    "eur/usd", "eurusd", "usd/jpy", "usdjpy", "gbp/usd", "gbpusd", "usd/cad", "usdcad",
    "aud/usd", "audusd", "usd/mxn", "usdmxn", "dxy", "dollar index", "usd index",
    "de-dollarization",
    # energy and metals
    "wti", "brent", "crude", "oil price", "opec", "spr", "natural gas", "gas price",
    "gasoline", "diesel", "gold", "silver", "copper", "platinum", "palladium",
)
# Exact Kalshi tags (case-insensitive) that qualify a macro-category series on their own.
_MACRO_TAGS = frozenset({
    "fed", "federal reserve", "interest rates", "gdp", "global central banks", "s&p 500",
    "nasdaq-100", "indices", "foreign exchange", "credit & bonds", "precious metals",
    "oil & gas",
})
# Politics qualifies by one of these exact tags (monetary, trade and fiscal policy) or by a
# NARROW title phrase (Fed chair / FOMC / government shutdown; several such series carry only
# a "Trump" or "Congress" tag). Generic words are not enough there ("tax" alone is a thousand
# state and city bills; bare "shutdown" is "Federal AI model shutdown authority").
_POLICY_TAGS = frozenset({"federal reserve", "trade & tariffs", "budget & shutdowns"})
_POLICY_TITLE_WORDS = (
    "fed chair", "fomc", "federal reserve", "government shutdown", "government shut down",
    "shutdown by", "shutdown this year", "shutdown vote",
)
# ... but a policy phrase inside a NOVELTY market is not policy: "Will Trump visit the
# Federal Reserve?", "Will the Fed chair attend the dinner?". Politics only, whole words.
_POLITICS_NOVELTY_PATTERN = _word_pattern(
    ("visit", "visits", "attend", "attends", "dinner", "lunch", "golf"), capture=False)
# Crypto: the two majors only (the system has a BTC arm in forward validation, T-272).
_CRYPTO_TITLE_WORDS = ("bitcoin", "btc", "ethereum", "eth")

# category -> (title pattern or None, qualifying tags). A category absent here is never
# archived. Excluded, with the reason: Elections (8.9k open events, candidate races — not a
# market input, and it would swamp the rest); World (3 open events, none macro); Sports,
# Entertainment, Mentions, Exotics (the parlays), Climate, Science, Companies (per-firm KPIs).
_KALSHI_RULES: dict[str, tuple[str | None, frozenset[str]]] = {
    "Economics": (_word_pattern(_MACRO_TITLE_WORDS), _MACRO_TAGS),
    "Financials": (_word_pattern(_MACRO_TITLE_WORDS), _MACRO_TAGS),
    "Commodities": (_word_pattern(_MACRO_TITLE_WORDS), _MACRO_TAGS),
    "Politics": (_word_pattern(_POLICY_TITLE_WORDS), _POLICY_TAGS),
    "Crypto": (_word_pattern(_CRYPTO_TITLE_WORDS), frozenset()),
}
_US_STATES = (
    "alabama", "alaska", "arizona", "arkansas", "california", "colorado", "connecticut",
    "delaware", "florida", "georgia", "hawaii", "idaho", "illinois", "indiana", "iowa",
    "kansas", "kentucky", "louisiana", "maine", "maryland", "massachusetts", "michigan",
    "minnesota", "mississippi", "missouri", "montana", "nebraska", "nevada",
    "new hampshire", "new jersey", "new mexico", "new york", "north carolina",
    "north dakota", "ohio", "oklahoma", "oregon", "pennsylvania", "rhode island",
    "south carolina", "south dakota", "tennessee", "texas", "utah", "vermont", "virginia",
    "washington", "west virginia", "wisconsin", "wyoming", "district of columbia", "nyc",
)
# State and city series (50 state gas prices a day, state employment by industry) are
# regional detail, not market inputs. Dropped by title or by Kalshi's own local tags.
_REGIONAL_PATTERN = _word_pattern(_US_STATES, capture=False)
_REGIONAL_TAGS = frozenset({"local", "nyc"})
# ... and titles that START with an upper-case postal code AND go on to name a local retail
# price ("TX gas price"). A bare code is ambiguous with country codes — "IN CPI" (India),
# "DE GDP" (Germany), "CA unemployment", "ID rate decision" (Indonesia) — so a code in front
# of a macro statistic is read as national/foreign and KEPT: a wrongly kept state series costs
# one request a day, a wrongly dropped national one loses information. Case-sensitive code,
# anchored (measured 2026-11-19: of 52 candidate titles opening with two capitals, TX gas
# price was the only state series).
_STATE_CODE_PREFIX = (r"^(?:AK|AL|AR|AZ|CA|CO|CT|DC|DE|FL|GA|HI|IA|ID|IL|IN|KS|KY|LA|MA|MD|"
                      r"ME|MI|MN|MO|MS|MT|NC|ND|NE|NH|NJ|NM|NV|NY|OH|OK|OR|PA|RI|SC|SD|TN|TX|"
                      r"UT|VA|VT|WA|WI|WV|WY)\s(?i:.*(?<![a-z0-9])(?:gas prices?|diesel(?: prices?)?"
                      r"|home prices?|home values?|house prices?|rents?|electricity prices?)"
                      r"(?![a-z0-9]))")
# ... except national series NAMED after a state: the University of Michigan survey.
_NATIONAL_TITLE_PATTERN = _word_pattern(
    ("university of michigan", "michigan consumer sentiment", "umich"), capture=False)
_COMBO_PATTERN = _word_pattern(("combo",), capture=False)
# The "<X> after economic events" family ("Will the 10Y yield be above 4.59% on Nov 19 at
# 1:15pm ET?") is an intraday point-price ladder keyed to a release minute — the same class
# as the hourly series — and measured 2026-11-19 it was 8,010 of 13,691 rows (58%), most
# with zero volume (51-strike market-maker ladders). Skipped for the same reason.
_EVENT_LADDER_PATTERN = r"(?<![a-z0-9])after (?:economic )?events(?![a-z0-9])"


def _parse_ts(values: pd.Series | list, utc: bool = True) -> pd.Series:
    """API timestamps -> datetimes. format="ISO8601" is REQUIRED: Kalshi sends both
    "…:00Z" and "…:00.484355Z" (the historical API carries microseconds), and pandas 3
    otherwise infers one format from the first value and silently coerces the other shape
    to NaT — which once dropped every between-events series from a discovery."""
    return pd.to_datetime(pd.Series(values), utc=utc, errors="coerce", format="ISO8601")


def _tag_match(tags: pd.Series, allowed: frozenset[str]) -> pd.Series:
    """Per row: the first of the row's tags (a list) that equals an allowed tag,
    case-insensitively, lower-cased; NA when none does."""
    flat = tags.explode().astype("string").str.strip().str.lower()
    first = flat.where(flat.isin(allowed).fillna(False)).groupby(level=0).first()
    return first.reindex(tags.index).astype("string")


def _classify_series(series: list[dict], open_events: dict[str, int]) -> pd.DataFrame:
    """Every /series row with `matched` (the qualifying keyword/tag, or NA), `excluded`
    (a parlay, combo, KXFED, intraday, event-minute ladder or state/city series) and
    n_open_events. Pure. A candidate is matched & ~excluded."""
    cols = ["ticker", "title", "category", "frequency", "tags"]
    df = pd.DataFrame.from_records(series, columns=cols) if series else pd.DataFrame(columns=cols)
    for c in ("ticker", "title", "category", "frequency"):
        df[c] = df[c].astype("string").fillna("").str.strip()
    df["tags"] = df["tags"].map(lambda t: list(t) if isinstance(t, (list, tuple)) else [])
    df["n_open_events"] = df["ticker"].map(open_events).fillna(0).astype(int)

    matched = pd.Series(pd.NA, index=df.index, dtype="string")
    for category, (pattern, tags) in _KALSHI_RULES.items():
        in_cat = df["category"] == category
        if pattern is not None:
            word = df["title"].str.extract(pattern, flags=re.IGNORECASE)[0]
            matched = matched.mask(in_cat & matched.isna() & word.notna(),
                                   "title:" + word.str.lower())
        if tags:
            tag = _tag_match(df["tags"], tags)
            matched = matched.mask(in_cat & matched.isna() & tag.notna(), "tag:" + tag)
    df["matched"] = matched

    upper = df["ticker"].str.upper()
    title = df["title"]
    regional = ((title.str.contains(_REGIONAL_PATTERN, flags=re.IGNORECASE, regex=True)
                 | title.str.contains(_STATE_CODE_PREFIX, regex=True))
                & ~title.str.contains(_NATIONAL_TITLE_PATTERN, flags=re.IGNORECASE, regex=True))
    df["excluded"] = (
        upper.str.startswith("KXMVE")                       # multivariate parlays
        | (upper == KXFED_SERIES)                           # snapshot_kxfed archives it whole
        | upper.str.endswith("COMBO")                       # joint-outcome bundles
        | title.str.contains(_COMBO_PATTERN, flags=re.IGNORECASE, regex=True)
        | df["frequency"].isin(KALSHI_SKIP_FREQUENCIES)
        | title.str.contains(_EVENT_LADDER_PATTERN, flags=re.IGNORECASE, regex=True)
        | regional
        | _tag_match(df["tags"], _REGIONAL_TAGS).notna()
        | (df["category"].eq("Politics")
           & title.str.contains(_POLITICS_NOVELTY_PATTERN, flags=re.IGNORECASE, regex=True))
    ).astype(bool)
    return df


def _is_candidate(df: pd.DataFrame) -> pd.Series:
    return df["matched"].notna() & ~df["excluded"]


def select_kalshi_series(series: list[dict], open_events: dict[str, int],
                         last_close: dict[str, str] | None = None,
                         now: pd.Timestamp | None = None) -> pd.DataFrame:
    """The macro series to archive. Pure (no network).

    A candidate (rule-matched, not excluded) is kept when it has an OPEN event, or — for a
    recurring (not one_off) series between events — when its latest settled event closed
    within KALSHI_DISCOVERY_LOOKBACK_DAYS (``last_close``: ticker -> ISO close time).
    Returns ticker, title, category, frequency, tags, n_open_events, last_close and
    `matched`, sorted by category then ticker."""
    df = _classify_series(series, open_events)
    now = now if now is not None else pd.Timestamp.now(tz="UTC")
    closes = _parse_ts(df["ticker"].map(last_close or {}))
    recent = (closes.notna() & (now - closes <= pd.Timedelta(days=KALSHI_DISCOVERY_LOOKBACK_DAYS))
              & df["frequency"].ne("one_off"))
    keep = _is_candidate(df) & ((df["n_open_events"] > 0) | recent)
    df["last_close"] = closes.dt.strftime("%Y-%m-%dT%H:%M:%SZ").astype(object).where(
        closes.notna(), None)
    out = df.loc[keep, ["ticker", "title", "category", "frequency", "tags",
                        "n_open_events", "last_close", "matched"]]
    return out.sort_values(["category", "ticker"]).reset_index(drop=True)


def _last_settled_close(ticker: str, budget: _RequestBudget) -> str | None:
    """The latest market close of the series' most recent SETTLED event (Kalshi lists
    settled events newest first), or None when it has none. The event's last_updated_ts is
    NOT a close time (KXGDP's reads its creation date), so the nested markets are read —
    and when that list is EMPTY (the event settled before /historical/cutoff, ~2 months
    back, so its markets moved to the historical API) the historical listing is read.
    Without that, the 120-day lookback would silently act as ~61 days."""
    if not budget.take():
        raise RuntimeError("discovery budget exhausted")
    data = _kalshi_json(f"{KALSHI_API}/events?series_ticker={quote(ticker, safe='')}"
                        f"&status=settled&limit=1&with_nested_markets=true", budget)
    time.sleep(KALSHI_PAUSE_S)
    events = [e for e in (data.get("events") or [])[:1] if isinstance(e, dict)]
    if not events:
        return None
    markets = [m for m in (events[0].get("markets") or []) if isinstance(m, dict)]
    if not markets and events[0].get("event_ticker"):
        if not budget.take():
            raise RuntimeError("discovery budget exhausted")
        hist = _kalshi_json(f"{KALSHI_API}/historical/markets?event_ticker="
                            f"{quote(str(events[0]['event_ticker']), safe='')}&limit=1000", budget)
        markets = [m for m in (hist.get("markets") or []) if isinstance(m, dict)]
        time.sleep(KALSHI_PAUSE_S)
    closes = [str(m["close_time"]) for m in markets if m.get("close_time")]
    if not closes:
        return None
    parsed = _parse_ts(closes)       # compare instants, not strings ("…:00Z" vs "…:00.48Z")
    if parsed.isna().any():
        raise _UnparseableClose(f"{ticker}={closes[int(parsed.isna().argmax())]!r}")
    return closes[int(parsed.argmax())]


class _UnparseableClose(ValueError):
    """A close time the API returned that does not parse: discovery fails closed on it
    (not a tolerated lookup error — a silent drop is the defect class T-405 is about)."""


def _recent_closes(tickers: list[str]) -> tuple[dict[str, str], int, list[str]]:
    """ticker -> latest settled close for each series, fetched with the snapshot's worker
    pool; returns (closes, n_lookup_errors, unparseable 'ticker=value' strings)."""
    budget = _RequestBudget(len(tickers) * 3 + 25, time.monotonic() + 900.0)

    def one(t: str) -> tuple[str, str | None, str]:
        try:
            return t, _last_settled_close(t, budget), ""
        except _UnparseableClose as e:
            return t, None, f"unparseable:{e}"
        except Exception:
            return t, None, "error"

    with ThreadPoolExecutor(max_workers=KALSHI_WORKERS) as pool:
        got = list(pool.map(one, tickers))
    return ({t: c for t, c, _ in got if c}, sum(why == "error" for _, _, why in got),
            [why.split(":", 1)[1] for _, _, why in got if why.startswith("unparseable:")])


def _open_event_counts(max_pages: int | None = None) -> dict[str, int]:
    """Open events per series ticker, from the full /events?status=open scan. Raises if the
    scan does not finish inside ``max_pages`` (default KALSHI_DISCOVERY_MAX_PAGES, read at
    call time) — a partial scan would silently drop series."""
    max_pages = max_pages or KALSHI_DISCOVERY_MAX_PAGES
    counts: dict[str, int] = {}
    cursor: str | None = None
    for _ in range(max_pages):
        url = f"{KALSHI_API}/events?status=open&limit=200"
        if cursor:
            url += f"&cursor={quote(cursor, safe='')}"
        data = json.loads(_get(url, timeout=60))
        if not isinstance(data, dict):
            raise ValueError("events: response is not a JSON object")
        for e in data.get("events") or []:
            t = str(e.get("series_ticker") or "")
            counts[t] = counts.get(t, 0) + 1
        cursor = data.get("cursor") or None
        if not cursor:
            return counts
        time.sleep(KALSHI_PAUSE_S)
    raise RuntimeError(f"events scan incomplete after {max_pages} pages")


def _config_text(doc: dict) -> str:
    """The config as JSON with ONE LINE PER SERIES, so a re-discovery reviews as a diff."""
    head = {k: v for k, v in doc.items() if k != "series"}
    rows = ",\n  ".join(json.dumps(r, ensure_ascii=False) for r in doc["series"])
    return json.dumps(head, indent=1, ensure_ascii=False)[:-2] + (
        f',\n "series": [\n  {rows}\n ]\n}}\n')


def discover_kalshi_series(out_path: Path | None = None) -> str:
    """Write the reviewed series list (``config/kalshi_macro_series.json`` by default) from
    the live /series and open-events listings. Writes nothing on any failure."""
    path = out_path or KALSHI_SERIES_CONFIG
    try:
        data = json.loads(_get(f"{KALSHI_API}/series", timeout=120))
        series = data.get("series") if isinstance(data, dict) else None
        if not series:
            return "kalshi_discover: FAILED — /series returned no series; config not written — LOUD"
        opened = _open_event_counts()
        if not opened:
            return "kalshi_discover: FAILED — 0 open events; config not written — LOUD"
        cls = _classify_series(series, opened)
        between = cls[_is_candidate(cls) & (cls["n_open_events"] == 0)
                      & cls["frequency"].ne("one_off")]["ticker"].tolist()
        closes, lookup_errors, bad = _recent_closes(between)
        if between and lookup_errors > KALSHI_DISCOVERY_MAX_ERROR_SHARE * len(between):
            return (f"kalshi_discover: FAILED — {lookup_errors}/{len(between)} settled-event "
                    f"lookups errored; config not written — LOUD")
        bad += [f"{t}={c!r}" for t, c, ok in zip(closes, closes.values(),
                                                  _parse_ts(list(closes.values())).notna())
                if not ok]
        if bad:      # a silent NaT here drops a series from the list without a trace
            return (f"kalshi_discover: FAILED — {len(bad)} returned close times do not parse "
                    f"(e.g. {bad[0]}); config not written — LOUD")
        picked = select_kalshi_series(series, opened, closes)
        if picked.empty:
            return "kalshi_discover: FAILED — 0 series selected; config not written — LOUD"
        n_between = int((picked["n_open_events"] == 0).sum())
        doc = {
            "selector": KALSHI_SELECTOR,
            "discovered": SNAP_DATE,
            "source": (f"{KALSHI_API}/series + /events?status=open + per-series latest settled"
                       " event"),
            "n_series_listed": len(series),
            "n_series_with_open_events": len(opened),
            "n_kept_between_events": n_between,
            "rule": ("category in " + ", ".join(_KALSHI_RULES)
                     + "; whole-word title keyword or exact tag (Politics: policy tags or a"
                       " Fed-chair/FOMC/shutdown title phrase, never visit/attend/dinner"
                       " novelty; Crypto: BTC/ETH only); excludes KXMVE parlays, *COMBO, KXFED, "
                     + "/".join(sorted(KALSHI_SKIP_FREQUENCIES))
                     + " series, 'after economic events' intraday ladders, state/city series"
                       " (not the University of Michigan survey; a postal code only before a"
                       " local price); keeps a series with an open event, or a recurring one"
                       " whose latest settled event (live or historical API) closed within "
                     + f"{KALSHI_DISCOVERY_LOOKBACK_DAYS} days"),
            "series": [{**r, "discovered": SNAP_DATE} for r in picked.to_dict("records")],
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(_config_text(doc))
        tmp.replace(path)
        by_cat = picked["category"].value_counts().to_dict()
        by_freq = picked["frequency"].value_counts().to_dict()
        return (f"kalshi_discover: wrote {len(picked)} series to {path} "
                f"(of {len(series)} listed, {len(opened)} with open events; {n_between} kept "
                f"between events from {len(between)} settled-event lookups, {lookup_errors} "
                f"errors); by category {by_cat}; by frequency {by_freq}")
    except Exception as e:
        return f"kalshi_discover: FAILED ({type(e).__name__}: {e}); config not written — LOUD"


def load_kalshi_series(path: Path | None = None) -> tuple[pd.DataFrame, str | None]:
    """(the listed series — ticker, category — and the config's `discovered` date). The
    frame is EMPTY when the file is missing, unparseable or lists nothing. Parlays and KXFED
    are dropped even if listed."""
    try:
        doc = json.loads((path or KALSHI_SERIES_CONFIG).read_text())
        rows = doc.get("series") if isinstance(doc, dict) else None
        df = pd.DataFrame.from_records(rows or [], columns=["ticker", "category"])
        discovered = str(doc.get("discovered")) if doc.get("discovered") else None
    except Exception:          # missing, unreadable or malformed: the caller fails closed
        return pd.DataFrame(columns=["ticker", "category"]), None
    df["ticker"] = df["ticker"].astype("string").fillna("").str.strip()
    upper = df["ticker"].str.upper()
    ok = df["ticker"].ne("") & ~upper.str.startswith("KXMVE") & upper.ne(KXFED_SERIES)
    return df[ok].drop_duplicates("ticker").reset_index(drop=True), discovered


def _config_age_note(discovered: str | None) -> str:
    """'list discovered D' — with a WARN when D is older than KALSHI_CONFIG_STALE_DAYS or
    unreadable (new series are then missing until --discover-kalshi-series is re-run)."""
    when = pd.to_datetime(discovered, errors="coerce", format="ISO8601")
    if pd.isna(when):
        return "series list discovered ? — WARN: no readable discovered date"
    age = int((pd.Timestamp(SNAP_DATE) - when.normalize()).days)
    warn = (f" — WARN: {age} days old (> {KALSHI_CONFIG_STALE_DAYS}); re-run "
            f"--discover-kalshi-series" if age > KALSHI_CONFIG_STALE_DAYS else "")
    return f"series list discovered {when.date()}{warn}"


@dataclass
class _RequestBudget:
    """A request cap and a wall-clock deadline (time.monotonic()) shared by one run's
    worker threads. ``take`` is the only shared mutation, under a lock."""
    max_requests: int
    deadline: float
    used: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def take(self) -> bool:
        with self._lock:
            if self.used >= self.max_requests or time.monotonic() >= self.deadline:
                return False
            self.used += 1
            return True


def _retry_wait(e: Exception, attempt: int) -> float:
    """Seconds to wait after a 429: the server's Retry-After (capped at 10 s) when it sends
    one, else 1, 2, 4 s."""
    try:
        return min(10.0, max(0.0, float(e.headers.get("Retry-After"))))  # type: ignore[attr-defined]
    except (AttributeError, TypeError, ValueError):
        return float(2 ** attempt)


def _kalshi_json(url: str, budget: _RequestBudget) -> dict:
    """GET one Kalshi URL as a JSON object. A 429 is retried up to KALSHI_429_RETRIES times
    with backoff, each retry spending one request of the budget; any other error raises."""
    from urllib.error import HTTPError
    attempt = 0
    while True:
        try:
            data = json.loads(_get(url, timeout=KALSHI_TIMEOUT_S))
            break
        except HTTPError as e:
            if e.code != 429 or attempt >= KALSHI_429_RETRIES or not budget.take():
                raise
            time.sleep(_retry_wait(e, attempt))
            attempt += 1
    if not isinstance(data, dict):
        raise ValueError("response is not a JSON object")
    return data


def _series_markets(ticker: str, budget: _RequestBudget) -> tuple[list[dict], str]:
    """The OPEN markets of one series, cursor-paged. Returns (markets, outcome): "ok" (an
    empty list is a successful empty pull), "budget" (the run's budget ran out first) or
    "page cap" (KALSHI_MAX_PAGES_PER_SERIES pages and the cursor still going; the markets
    read so far are kept). Network and parse errors propagate.

    One request per series: /markets takes ONE series_ticker (a comma list silently returns
    0 markets; a repeated parameter is a 400 — measured 2026-11-19). /events with nested
    markets costs the same (0.33 vs 0.35 s median, same bytes, same markets)."""
    markets: list[dict] = []
    cursor: str | None = None
    for _ in range(KALSHI_MAX_PAGES_PER_SERIES):
        if not budget.take():
            return markets, "budget"
        url = f"{KALSHI_API}/markets?series_ticker={quote(ticker, safe='')}&status=open&limit=1000"
        if cursor:
            url += f"&cursor={quote(cursor, safe='')}"
        data = _kalshi_json(url, budget)
        markets += [m for m in (data.get("markets") or []) if isinstance(m, dict)]
        cursor = data.get("cursor") or None
        time.sleep(KALSHI_PAUSE_S)
        if not cursor:
            return markets, "ok"
    return markets, "page cap"


@dataclass
class _SeriesResult:
    ticker: str
    markets: list[dict]
    complete: bool
    error: str | None = None


def _error_label(e: Exception) -> str:
    """A short, countable label: 'HTTP 429', 'URLError', 'ValueError'."""
    code = getattr(e, "code", None)
    return f"HTTP {code}" if isinstance(code, int) else type(e).__name__


def _fetch_series(ticker: str, budget: _RequestBudget) -> _SeriesResult:
    """One series, never raising: an error is recorded on the result and counted. A page-cap
    hit keeps the markets read but counts as an error and as an incomplete series."""
    try:
        got, outcome = _series_markets(ticker, budget)
    except Exception as e:
        return _SeriesResult(ticker, [], False, _error_label(e))
    return _SeriesResult(ticker, got, outcome == "ok",
                         "page cap" if outcome == "page cap" else None)


# snapshot column -> the current API field (the legacy yes_bid/last_price/volume fields are
# null; 2026-11-17). Prices are dollars per contract, 0..1.
_KALSHI_NUMERIC = {
    "yes_bid": "yes_bid_dollars", "yes_ask": "yes_ask_dollars",
    "no_bid": "no_bid_dollars", "no_ask": "no_ask_dollars",
    "yes_bid_size": "yes_bid_size_fp", "yes_ask_size": "yes_ask_size_fp",
    "last_price": "last_price_dollars", "previous_price": "previous_price_dollars",
    "volume": "volume_fp", "volume_24h": "volume_24h_fp", "open_interest": "open_interest_fp",
    "floor_strike": "floor_strike", "cap_strike": "cap_strike",
}
_KALSHI_TEXT = ("ticker", "event_ticker", "title", "yes_sub_title", "strike_type", "status",
                "close_time", "expiration_time")


def _kalshi_frame(markets: list[dict], series_of: list[str], category_of: dict[str, str]
                  ) -> pd.DataFrame:
    """Snapshot rows: the pre-T-405 columns, plus series_ticker, selector and the strike
    fields (a ladder row means nothing without its threshold)."""
    # Text columns keep pandas' inferred dtype (as the pre-T-405 rows were built), so the
    # append concatenates like-with-like; numerics are coerced to float64.
    raw = pd.DataFrame.from_records(markets)
    out = pd.DataFrame({"snap_date": SNAP_DATE}, index=raw.index)
    for col in _KALSHI_TEXT:
        out[col] = raw[col] if col in raw else None
    for col, src in _KALSHI_NUMERIC.items():
        out[col] = (pd.to_numeric(raw[src], errors="coerce").astype("float64") if src in raw
                    else np.nan)
    out["series_ticker"] = pd.Series(series_of, index=raw.index)
    out["category"] = out["series_ticker"].map(category_of)
    out["selector"] = KALSHI_SELECTOR
    return out


def snapshot_kalshi() -> str:
    """Daily snapshot of the OPEN markets in every series listed in the reviewed config.

    Writes NOTHING and returns a LOUD "FAILED" line when the config is missing or empty, when
    no market comes back, when any price is outside [0, 1] (a units change), or when fewer
    than KALSHI_MIN_QUOTED_SHARE of the rows carry a real quote. On a SHORT day — fewer than
    KALSHI_MIN_COMPLETE_SHARE of the listed series completed, or the budget cut the run — it
    still writes the real rows that came back (hoard), and the line says FAILED so main()
    exits non-zero and the wrapper alarms. It never falls back to paging the open-market
    list (the parlay defect, T-405). Never raises: main() evaluates every pull, and the
    cloud pulse reports this line as is."""
    try:
        return _snapshot_kalshi()
    except Exception as e:
        return f"kalshi: FAILED ({type(e).__name__}: {e}) — LOUD"


def _bad_units(df: pd.DataFrame) -> pd.Series:
    """Rows with any price outside [0, 1] (dollars per contract): a units change upstream."""
    prices = pd.concat([_num_col(df, c) for c in _KALSHI_PRICE_COLS], axis=1)
    return ((prices > 1) | (prices < 0)).any(axis=1)


def _snapshot_kalshi() -> str:
    t0 = time.monotonic()
    listed, discovered = load_kalshi_series()
    age = _config_age_note(discovered)
    if listed.empty:
        return (f"kalshi: FAILED — no series listed in {KALSHI_SERIES_CONFIG} (missing, empty "
                f"or unparseable; run --discover-kalshi-series); nothing written — LOUD")
    budget = _RequestBudget(KALSHI_MAX_REQUESTS, t0 + KALSHI_TIME_BUDGET_S)
    tickers = [str(t) for t in listed["ticker"]]
    # Threads, not asyncio: urllib is blocking and the work is I/O. No deadlock is possible —
    # workers share only the budget's lock (held for a counter update, never across I/O),
    # none waits on another, and every request has a timeout, so leaving the pool waits at
    # most one KALSHI_TIMEOUT_S per worker past the deadline. map() keeps the listed order.
    with ThreadPoolExecutor(max_workers=KALSHI_WORKERS) as pool:
        results = list(pool.map(lambda t: _fetch_series(t, budget), tickers))
    markets = [mk for r in results for mk in r.markets]
    series_of = [r.ticker for r in results for _ in r.markets]
    errs = [r.error for r in results if r.error]
    cut = sum(r.error is None and not r.complete for r in results)
    done = sum(r.complete for r in results)
    df = (_kalshi_frame(markets, series_of, dict(zip(listed["ticker"], listed["category"])))
          if markets else pd.DataFrame(columns=["ticker"]))
    no_ticker = df["ticker"].isna() | df["ticker"].astype("string").fillna("").str.strip().eq("")
    errs += ["no ticker"] * int(no_ticker.sum())          # never counted, never written
    df = df[~no_ticker.to_numpy(dtype=bool)]
    df = df[~df["ticker"].astype("string").str.upper().str.startswith("KXMVE").fillna(False)]
    err_by = pd.Series(errs, dtype="object").value_counts()
    kinds = f" {err_by.to_dict()}" if len(errs) else ""
    stats = (f"{done}/{len(tickers)} series, {len(errs)} errors{kinds}, "
             f"{budget.used} requests, {time.monotonic() - t0:.0f}s; {age}")
    if df.empty:
        return f"kalshi: FAILED — 0 open markets ({stats}); nothing written — LOUD"
    bad_units = int(_bad_units(df).sum())
    if bad_units:
        return (f"kalshi: FAILED — {bad_units} of {len(df)} markets carry a price outside "
                f"[0, 1] (units changed?) ({stats}); nothing written — LOUD")
    quoted = int(_kalshi_quoted(df).sum())
    if quoted == 0:
        return (f"kalshi: FAILED — {len(df)} markets but NONE carries a real quote (bid > 0, "
                f"last > 0 or 0 < ask < 1) ({stats}); nothing written — LOUD")
    if quoted < KALSHI_MIN_QUOTED_SHARE * len(df):
        return (f"kalshi: FAILED — only {quoted} of {len(df)} markets carry a real quote "
                f"(< {KALSHI_MIN_QUOTED_SHARE:.0%}) ({stats}); nothing written — LOUD")
    _append(df, OUT_DIR / "kalshi_snapshots.parquet", ["snap_date", "ticker"])
    head = (f"snapped {len(df)} markets ({quoted} priced = a real quote) from {stats}; "
            f"selector {KALSHI_SELECTOR}")
    if done < KALSHI_MIN_COMPLETE_SHARE * len(tickers) or cut:
        why = (f"the budget ({KALSHI_MAX_REQUESTS} requests / {KALSHI_TIME_BUDGET_S:.0f}s) ran "
               f"out before {cut} series" if cut else
               f"fewer than {KALSHI_MIN_COMPLETE_SHARE:.0%} of listed series completed")
        return f"kalshi: FAILED — PARTIAL day, {why}; the real rows were kept: {head} — LOUD"
    return f"kalshi: {head}"


# --- 2026-11-17: OUTCOMES for the markets we snapshot ------------------------ #
# A probability archive is worth nothing without what happened. Each run looks up the
# markets we captured WITH A REAL QUOTE whose close/end time has passed and that have no
# final outcome recorded yet, capped per run, and appends the outcome. Rows without a real
# quote are never looked up: there is nothing to score. That covers the July-November
# Kalshi rows (prices null).
#
# Kalshi (T-405 follow-up, 2026-11-19): only rows with selector == "series_v1" are resolved —
# every older row is a parlay by construction — and the lookup is ONE GET PER EVENT
# (/events/{event_ticker}, which lists every market of the event with status / result /
# settlement_value_dollars / expiration_value, and 404s for a gone event). The series archive
# closes ~750 strikes a day (each daily ladder is new tickers) in ~33 events; one GET per
# market against a 300 cap would fall ~450 a day further behind, forever.
MAX_RESOLVE_PER_RUN = 300                  # Polymarket: markets per run (one GET each)
# Kalshi: events per run. ~35-50 events close a day at the 2026-11-19 list (31 daily series,
# plus the weekly/monthly/one-off ones); 150 is ~3x that, so a backlog from a missed day or
# two drains within days, and a full run stays ~1 minute.
MAX_RESOLVE_EVENTS_PER_RUN = 150
# A snapped ticker missing from its own event's live response — or whose event GET is a
# 404 — is first looked for in the HISTORICAL API by event (markets settled before
# /historical/cutoff, ~2 months back, move there), then on its own: live /markets/{ticker},
# and on its 404 /historical/markets/{ticker}. Only when BOTH 404 is it recorded final
# "not_found". It is never marked final from an event listing that lacks it, and it is not
# left to ride on the event: its event would then be re-fetched every day forever. Beyond
# this cap (tickers per run) it simply stays pending.
MAX_RESOLVE_MARKET_FALLBACKS_PER_RUN = 50
KALSHI_RESOLVE_TIME_BUDGET_S = 120.0
# Order: events never asked before go first (earliest close first), then re-asks of events
# that came back not yet settled (least recently asked first), so re-asks cannot starve new
# events. A non-final event whose earliest pending close is older than this many days
# (settlement is normally hours to a few days after close; 30 days means a dispute or a
# delayed source) is re-asked at most once every KALSHI_STALE_REASK_EVERY_DAYS. Nothing is
# ever marked final that the API does not report final.
KALSHI_STALE_REASK_DAYS = 30
KALSHI_STALE_REASK_EVERY_DAYS = 7


def _num_col(df: pd.DataFrame, col: str) -> pd.Series:
    """Column ``col`` as floats; all-NaN when the column is absent (older rows)."""
    if col not in df.columns:
        return pd.Series(np.nan, index=df.index, dtype="float64")
    return pd.to_numeric(df[col], errors="coerce").astype("float64")


def _real_quote(bid: pd.Series, ask: pd.Series, last: pd.Series) -> pd.Series:
    """T-405: a row carries a real quote only if bid > 0, or last > 0, or 0 < ask < 1.

    A zero bid, a zero last and a 1.00 ask (nobody selling YES below a dollar) are an empty
    book, and so is a null. A tiny positive ask (Polymarket's 0.001 on a long shot) IS a
    quote. Applied wherever a row is judged priced: the snapshots' counts and fail-closed
    checks, and the resolvers' choice of what to look up."""
    b, a, lp = (pd.to_numeric(s, errors="coerce").astype("float64") for s in (bid, ask, last))
    return (b > 0) | (lp > 0) | ((a > 0) & (a < 1))


def _kalshi_quoted(df: pd.DataFrame) -> pd.Series:
    return _real_quote(_num_col(df, "yes_bid"), _num_col(df, "yes_ask"),
                       _num_col(df, "last_price"))


def _outcome_price_inside(prices: pd.Series) -> pd.Series:
    """Per row: does the outcomePrices string ('["0.42", "0.58"]') hold any price strictly
    between 0 and 1. "None", "[]", 0 and 1 do not count."""
    nums = prices.astype("string").str.findall(r"\d*\.?\d+(?:[eE][-+]?\d+)?").explode()
    v = pd.to_numeric(nums, errors="coerce")
    inside = ((v > 0) & (v < 1)).groupby(level=0).any()
    return inside.reindex(prices.index, fill_value=False).astype(bool)


def _polymarket_quoted(df: pd.DataFrame) -> pd.Series:
    """The book rule on best_bid/best_ask/last_trade_price; rows from before 2026-11-17
    carry only `prices`, so a displayed price strictly inside (0, 1) also counts."""
    book = _real_quote(_num_col(df, "best_bid"), _num_col(df, "best_ask"),
                       _num_col(df, "last_trade_price"))
    if "prices" not in df.columns:
        return book
    return book | _outcome_price_inside(df["prices"])


def _num(x):
    """A float, or None for a missing / unparseable value (the APIs send strings)."""
    if x is None or x == "":
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v == v else None


def _pending_frame(snap_path: Path, res_path: Path, key: str, end_col: str,
                   quoted: Callable[[pd.DataFrame], pd.Series],
                   keep: Callable[[pd.DataFrame], pd.Series] | None = None) -> pd.DataFrame:
    """Snapshot rows to look up, one per ``key``, earliest close first: a real quote
    (``quoted``), an optional extra row filter (``keep``), a close/end in the past, and no
    final outcome recorded yet. Uncapped; the callers cap."""
    if not snap_path.exists():
        return pd.DataFrame(columns=[key, "_end"])
    snaps = pd.read_parquet(snap_path)
    if key not in snaps.columns or end_col not in snaps.columns:
        return pd.DataFrame(columns=[key, "_end"])
    mask = quoted(snaps).to_numpy(dtype=bool)
    if keep is not None:          # not `&=`: to_numpy() can hand back a read-only view
        mask = mask & keep(snaps).to_numpy(dtype=bool)
    snaps = snaps[mask]
    snaps = snaps.assign(_end=_parse_ts(snaps[end_col]))        # index-aligned
    snaps = snaps[snaps["_end"] < pd.Timestamp.now(tz="UTC")]
    done: set = set()
    if res_path.exists():
        res = pd.read_parquet(res_path)
        done = set(res.loc[res["final"].astype(bool), key].astype(str))
    out = snaps.sort_values("_end", kind="stable").assign(**{key: lambda d: d[key].astype(str)})
    out = out.drop_duplicates(key)
    return out[~out[key].isin(done)].reset_index(drop=True)


def _pending(snap_path: Path, res_path: Path, key: str, end_col: str,
             quoted: Callable[[pd.DataFrame], pd.Series]) -> list[str]:
    """Keys to look up one GET each (Polymarket), capped at MAX_RESOLVE_PER_RUN."""
    frame = _pending_frame(snap_path, res_path, key, end_col, quoted)
    return frame[key].tolist()[:MAX_RESOLVE_PER_RUN]


def _is_series_v1(df: pd.DataFrame) -> pd.Series:
    """Rows written by the series selector. Every older row is a parlay (T-405)."""
    if "selector" not in df.columns:
        return pd.Series(False, index=df.index)
    return df["selector"].astype("string").eq(KALSHI_SELECTOR).fillna(False).astype(bool)


def _last_asked(res_path: Path) -> dict[str, pd.Timestamp]:
    """ticker -> the date it was last looked up and came back NOT final."""
    if not res_path.exists():
        return {}
    res = pd.read_parquet(res_path)
    nf = res[~res["final"].astype(bool)]
    return dict(zip(nf["ticker"].astype(str), _parse_ts(nf["looked_up"], utc=False)))


def _kalshi_pending_events(snap: Path, res_path: Path
                           ) -> tuple[list[tuple[str, list[str]]], list[str], int]:
    """(events to ask, in order; the pending tickers without an event_ticker, looked up one
    by one; the number of stale re-asks held back this run). Order: never-asked events by
    earliest close, then re-asks by least recently asked (see KALSHI_STALE_REASK_DAYS)."""
    pend = _pending_frame(snap, res_path, "ticker", "close_time", _kalshi_quoted,
                          keep=_is_series_v1)
    if pend.empty:
        return [], [], 0
    pend["_asked"] = pd.to_datetime(pend["ticker"].map(_last_asked(res_path)), errors="coerce")
    ev = (pend["event_ticker"].astype("string").str.strip() if "event_ticker" in pend
          else pd.Series(pd.NA, index=pend.index, dtype="string"))
    has_ev = (ev.notna() & ev.ne("")).fillna(False).astype(bool)
    g = (pend[has_ev].assign(_ev=ev[has_ev].astype(str))
         .groupby("_ev", sort=False)
         .agg(tickers=("ticker", list), first_close=("_end", "min"), last_asked=("_asked", "max")))
    today = pd.Timestamp(SNAP_DATE)
    fresh = g[g["last_asked"].isna()].sort_values("first_close", kind="stable")
    again = g[g["last_asked"].notna()]
    stale = again["first_close"] < pd.Timestamp.now(tz="UTC") - pd.Timedelta(
        days=KALSHI_STALE_REASK_DAYS)
    held = stale & (today - again["last_asked"] < pd.Timedelta(days=KALSHI_STALE_REASK_EVERY_DAYS))
    again = again[~held].sort_values("last_asked", kind="stable")
    ordered = pd.concat([fresh, again])
    return (list(zip(ordered.index.astype(str), ordered["tickers"])),
            pend.loc[~has_ev, "ticker"].tolist(), int(held.sum()))


def _kalshi_resolution(ticker: str, m: dict, via: str) -> dict:
    """One resolutions row from a market object (event listing or single-market GET)."""
    status, result = m.get("status"), m.get("result")
    return {"ticker": ticker, "event_ticker": m.get("event_ticker"), "title": m.get("title"),
            "status": status, "result": result,
            "settlement_value": _num(m.get("settlement_value_dollars")),
            "expiration_value": _num(m.get("expiration_value")),
            "close_time": m.get("close_time"), "settlement_ts": m.get("settlement_ts"),
            "final": status in ("settled", "finalized") and bool(result),
            "resolved_via": via, "looked_up": SNAP_DATE}


def _kalshi_gone(ticker: str, event_ticker: str | None, via: str) -> dict:
    """A market that neither the live API nor the historical API has (both 404 on its own
    ticker). Recorded final so it is not retried daily. A live 404 alone is NOT this: Kalshi
    moves markets settled before /historical/cutoff to the historical API."""
    return {"ticker": ticker, "event_ticker": event_ticker, "status": "not_found",
            "result": None, "final": True, "resolved_via": via, "looked_up": SNAP_DATE}


def _event_markets(data: dict) -> list[dict]:
    """The markets of an /events/{ticker} response: top-level `markets`, or nested under
    `event` when with_nested_markets=true (both shapes measured 2026-11-19)."""
    event = data.get("event")
    nested = event.get("markets") if isinstance(event, dict) else None
    return [m for m in (data.get("markets") or nested or []) if isinstance(m, dict)]


def resolve_kalshi_snapshots() -> str:
    """Outcomes for the series_v1 snapshot rows, one GET per event. Never raises."""
    try:
        return _resolve_kalshi()
    except Exception as e:
        return f"kalshi_resolve: FAILED ({type(e).__name__}: {e}) — LOUD"


def _resolve_kalshi() -> str:
    snap, res_path = OUT_DIR / "kalshi_snapshots.parquet", OUT_DIR / "kalshi_resolutions.parquet"
    events, loose, held = _kalshi_pending_events(snap, res_path)
    if not events and not loose:
        return ("kalshi_resolve: nothing pending" if not held else
                f"kalshi_resolve: nothing due ({held} stale non-final events held to a weekly "
                f"re-ask)")
    due, events = len(events), events[:MAX_RESOLVE_EVENTS_PER_RUN]
    # Each event costs at most 2 GETs (live, then historical for what the live listing
    # lacks); each single-market fallback at most 2 (live, then historical); + 429 retries.
    budget = _RequestBudget(
        2 * MAX_RESOLVE_EVENTS_PER_RUN + 2 * MAX_RESOLVE_MARKET_FALLBACKS_PER_RUN + 25,
        time.monotonic() + KALSHI_RESOLVE_TIME_BUDGET_S)
    recs, missing, ev_errored, asked = _resolve_live_events(events, budget)
    hist_recs, absent, hist_errs, hist_asked = _resolve_historical_events(missing, budget)
    one_recs, one_errored, fallbacks = _resolve_single_markets(list(loose) + absent, budget)
    recs += hist_recs + one_recs
    event_of = {t: ev for ev, ts in events for t in ts}
    attempts = ([_kalshi_attempt(t, ev) for t, ev in ev_errored.items()]
                + [_kalshi_attempt(t, event_of.get(t)) for t in one_errored])
    if recs or attempts:
        _append(pd.DataFrame(recs + attempts), res_path, ["ticker"])
    n_final = sum(1 for r in recs if r["final"])
    n_hist = sum(1 for r in recs if r.get("resolved_via") == "historical")
    errs = len(set(ev_errored.values())) + hist_errs + len(one_errored)   # events + tickers
    return (f"kalshi_resolve: {asked}/{due} due events looked up "
            f"(cap {MAX_RESOLVE_EVENTS_PER_RUN}), {len(recs)} markets recorded, {n_final} final, "
            f"{len(recs) - n_final} not yet settled, {n_hist} from the historical API; "
            f"{sum(map(len, missing.values()))} missing from their live event -> {hist_asked} "
            f"historical event lookups; {len(loose) + len(absent)} still unresolved or without "
            f"an event -> {fallbacks} single-market lookups; {held} stale re-asks held; "
            f"{errs} errors ({len(attempts)} tickers kept pending as lookup_error attempts); "
            f"{budget.used} requests")


def _resolve_live_events(events: list[tuple[str, list[str]]], budget: _RequestBudget
                         ) -> tuple[list[dict], dict[str, list[str]], dict[str, str], int]:
    """One live /events/{ev} GET per event. Returns (records, event -> snapped tickers the
    live listing lacks — all of them on a 404 or an empty listing, ticker -> event for the
    tickers whose event GET errored (left pending), events asked)."""
    from urllib.error import HTTPError
    recs: list[dict] = []
    missing: dict[str, list[str]] = {}
    errored: dict[str, str] = {}
    asked = 0
    for ev, tickers in events:
        if not budget.take():
            break
        asked += 1
        lacking: list[str] = []
        try:
            data = _kalshi_json(f"{KALSHI_API}/events/{quote(ev, safe='')}", budget)
            listed = {str(m.get("ticker")): m for m in _event_markets(data)}
            recs += [_kalshi_resolution(t, listed[t], "event") for t in tickers if t in listed]
            lacking = [t for t in tickers if t not in listed]
        except HTTPError as e:
            if e.code == 404:                      # not authoritative per market
                lacking = tickers
            else:
                errored.update(dict.fromkeys(tickers, ev))
        except Exception:
            errored.update(dict.fromkeys(tickers, ev))
        if lacking:
            missing[ev] = lacking
        time.sleep(KALSHI_PAUSE_S)
    return recs, missing, errored, asked


def _resolve_historical_events(missing: dict[str, list[str]], budget: _RequestBudget
                               ) -> tuple[list[dict], list[str], int, int]:
    """Markets settled before /historical/cutoff (~2 months back) leave the live API: the
    live event lists 0 markets and /markets/{t} 404s, while /historical/markets keeps the full
    outcome (measured 2026-11-19 on KXCPI-26AUG). One /historical/markets?event_ticker= GET
    per event with missing tickers. Returns (records, tickers still unresolved, errors,
    events asked). A ticker absent from the historical listing goes on to the single-market
    lookups; nothing is marked final here unless the historical API says it is."""
    recs: list[dict] = []
    still: list[str] = []
    errs = asked = 0
    for ev, lacking in missing.items():
        if not budget.take():
            break                                   # the rest stay pending until next run
        asked += 1
        try:
            data = _kalshi_json(f"{KALSHI_API}/historical/markets?event_ticker="
                                f"{quote(ev, safe='')}&limit=1000", budget)
            hist = {str(m.get("ticker")): m for m in (data.get("markets") or [])
                    if isinstance(m, dict)}
            recs += [_kalshi_resolution(t, hist[t], "historical") for t in lacking if t in hist]
            still += [t for t in lacking if t not in hist]
        except Exception:
            errs += 1
            still += lacking
        time.sleep(KALSHI_PAUSE_S)
    return recs, still, errs, asked


def _lookup_one_market(t: str, budget: _RequestBudget) -> tuple[dict | None, bool]:
    """(record or None, errored) for one ticker: live /markets/{t}; on its 404,
    /historical/markets/{t}; final "not_found" only when BOTH 404. The answer must BE the
    market asked for (a payload for another ticker is an error, never recorded under t).
    (None, False) means the budget ran out before the historical step."""
    from urllib.error import HTTPError
    url_t = quote(t, safe="")
    try:
        m, via = _kalshi_json(f"{KALSHI_API}/markets/{url_t}", budget).get("market"), "market"
    except HTTPError as e:
        if e.code != 404:
            return None, True
        if not budget.take():
            return None, False
        try:
            m, via = (_kalshi_json(f"{KALSHI_API}/historical/markets/{url_t}", budget)
                      .get("market"), "historical")
        except HTTPError as e2:
            return ((_kalshi_gone(t, None, "market+historical"), False) if e2.code == 404
                    else (None, True))
        except Exception:
            return None, True
    except Exception:
        return None, True
    if isinstance(m, dict) and str(m.get("ticker")) == t:
        return _kalshi_resolution(t, m, via), False
    return None, True                    # empty, or another market's payload: not t's outcome


def _resolve_single_markets(tickers: list[str], budget: _RequestBudget
                            ) -> tuple[list[dict], list[str], int]:
    """Per ticker (≤ MAX_RESOLVE_MARKET_FALLBACKS_PER_RUN), see _lookup_one_market. Returns
    (records, tickers whose lookup errored — left pending, tickers attempted)."""
    recs: list[dict] = []
    errored: list[str] = []
    tried = 0
    for t in tickers[:MAX_RESOLVE_MARKET_FALLBACKS_PER_RUN]:
        if not budget.take():
            break
        tried += 1
        rec, err = _lookup_one_market(t, budget)
        time.sleep(KALSHI_PAUSE_S)
        if rec is not None:
            recs.append(rec)
        if err:
            errored.append(t)
    return recs, errored, tried


def _kalshi_attempt(ticker: str, event_ticker: str | None) -> dict:
    """A NON-final row for a ticker whose lookup errored this run. Without it the ticker has
    no resolutions row at all, so its event reads as never asked every run: it sorts first
    and escapes the stale-event weekly hold. Never final; a later real answer replaces it."""
    return {"ticker": ticker, "event_ticker": event_ticker, "status": "lookup_error",
            "result": None, "final": False, "resolved_via": "error", "looked_up": SNAP_DATE}


def resolve_polymarket_snapshots() -> str:
    """Outcomes for the Polymarket snapshot rows, one GET per market. Never raises (one
    corrupt parquet must not turn main()'s log into a bare traceback); a FAILED line makes
    main() exit non-zero, because no other gate watches the resolvers."""
    try:
        return _resolve_polymarket()
    except Exception as e:
        return f"polymarket_resolve: FAILED ({type(e).__name__}: {e}) — LOUD"


def _resolve_polymarket() -> str:
    from urllib.error import HTTPError
    snap, res_path = (OUT_DIR / "polymarket_snapshots.parquet",
                      OUT_DIR / "polymarket_resolutions.parquet")
    todo = _pending(snap, res_path, "id", "end_date", _polymarket_quoted)
    if not todo:
        return "polymarket_resolve: nothing pending"
    recs, errs = [], 0
    for i in todo:
        try:
            m = json.loads(_get(f"https://gamma-api.polymarket.com/markets/{int(i)}", timeout=30))
            status = m.get("umaResolutionStatus")
            final = bool(m.get("closed")) and status == "resolved"
            recs.append({"id": str(i), "question": m.get("question"),
                         "closed": bool(m.get("closed")), "resolution_status": status,
                         "outcomes": str(m.get("outcomes")),
                         "final_prices": str(m.get("outcomePrices")),
                         "closed_time": m.get("closedTime"),
                         "final": final, "looked_up": SNAP_DATE})
        except HTTPError as e:
            if e.code == 404:
                recs.append({"id": str(i), "resolution_status": "not_found",
                             "final": True, "looked_up": SNAP_DATE})
            else:
                errs += 1
        except Exception:
            errs += 1
        time.sleep(0.2)
    if recs:
        _append(pd.DataFrame(recs), res_path, ["id"])
    n_final = sum(1 for r in recs if r["final"])
    return (f"polymarket_resolve: looked up {len(todo)}, {n_final} final, "
            f"{len(recs) - n_final} not yet resolved, {errs} errors")


# --- T-290 d2: the rate-path store (our free FedWatch equivalent) --------- #
#
# When this was written the generic snapshot_kalshi() keyword-filtered and read the
# legacy yes_bid/last_price fields — blind to the Fed rate-decision market. (Since
# T-405 it reads a series list, from which KXFED is excluded because this fetch has
# it.) This dedicated fetch is UNFILTERED, keyed on
# the KXFED series prefix, and archives the FULL target-range bucket
# distribution every day. For each FOMC meeting Kalshi lists threshold markets
# ("upper bound above X% following the <meeting>") whose yes prices ARE the
# market-implied probabilities the CME FedWatch tool sells — free, and ours
# forward from today. History accrues from the first run; thin far-future
# buckets may have null prices now (archived anyway so the series is complete
# once liquidity appears). Paired with the FRED resolution series (the realized
# target range + effective rate the markets settle against).
KXFED_SERIES = "KXFED"
# The resolution series, from FRED (its API when FRED_API_KEY is set, else the keyless
# fredgraph.csv?id= — T-452). DFEDTARL/U = the realized target-range lower/upper bound;
# EFFR = the effective fed funds rate.
FRED_RATE_SERIES = ["DFEDTARL", "DFEDTARU", "EFFR"]


def snapshot_kxfed() -> str:
    """Daily snapshot of the FULL KXFED (Fed funds rate) bucket distribution —
    the free FedWatch-equivalent. Unfiltered, keyed on the series prefix; reads
    the current *_dollars/*_fp fields (the legacy yes_bid/last_price are null)."""
    try:
        rows, cursor = [], None
        for _ in range(20):
            url = (f"https://api.elections.kalshi.com/trade-api/v2/markets?"
                   f"series_ticker={KXFED_SERIES}&limit=200")
            if cursor:
                url += f"&cursor={cursor}"
            data = json.loads(_get(url, timeout=60))
            rows += data.get("markets", [])
            cursor = data.get("cursor")
            if not cursor:
                break
            time.sleep(0.2)
        recs = []
        for m in rows:
            recs.append({
                "snap_date": SNAP_DATE,
                "series": KXFED_SERIES,
                "event_ticker": m.get("event_ticker"),   # the FOMC meeting
                "ticker": m.get("ticker"),                # the threshold bucket
                "title": m.get("title"),
                "yes_sub_title": m.get("yes_sub_title"),
                "floor_strike": m.get("floor_strike"),    # the % threshold
                "cap_strike": m.get("cap_strike"),
                "strike_type": m.get("strike_type"),
                # implied probabilities (dollars = 0..1 yes price on this API)
                "yes_bid": m.get("yes_bid_dollars"),
                "yes_ask": m.get("yes_ask_dollars"),
                "no_bid": m.get("no_bid_dollars"),
                "no_ask": m.get("no_ask_dollars"),
                "last_price": m.get("last_price_dollars"),
                "previous_price": m.get("previous_price_dollars"),
                "volume": m.get("volume_fp"),
                "volume_24h": m.get("volume_24h_fp"),
                "open_interest": m.get("open_interest_fp"),
                "liquidity": m.get("liquidity_dollars"),
                "status": m.get("status"),
                "result": m.get("result"),
                "close_time": m.get("close_time"),
                "expiration_time": m.get("expiration_time"),
            })
        df = pd.DataFrame(recs)
        if df.empty:
            return "kxfed: 0 markets (API empty/changed — report if persistent)"
        _append(df, OUT_DIR / "kalshi_kxfed_snapshots.parquet",
                ["snap_date", "ticker"])
        n_meet = df["event_ticker"].nunique()
        return f"kxfed: snapped {len(df)} buckets across {n_meet} FOMC meetings"
    except Exception as e:
        return f"kxfed: FAILED ({type(e).__name__}: {e})"


def _fred_series_frame(sid: str, blob: bytes) -> pd.DataFrame:
    """One fredgraph.csv body as (series, observation_date, value). RAISES unless the body
    is THE SERIES THAT WAS ASKED FOR, WHOLE: a 200 that carries a block page, another
    series, a bare header or a body cut short is not a quiet day, and writing what is left
    of it would pass off a failed pull as an archived one. Checked, in order:

      * the header line is exactly ``observation_date,<sid>`` — what all seven real bodies
        carry (three rate series and two OAS series live, two OAS Wayback captures; read
        2026-11-30). A header that names another series, or a notice page that happens to
        have two columns, used to be relabelled to (observation_date, value) and archived
        under ``sid``;
      * the body ends with a newline. A body cut mid-line otherwise had its last row
        archived with part of its value ("9." reads as 9.0) or dropped as a blank;
      * every row is one date and one value;
      * every row's date is a real YYYY-MM-DD date — on every row, not only on those that
        survive the blank-value filter;
      * every value is a finite number, or blank / "." (FRED's no-print day; those rows
        are dropped);
      * at least one observation is left."""
    text = blob.decode("utf-8-sig")         # not text (a gzip, a binary page) -> raises
    header = text.split("\n", 1)[0].rstrip("\r")
    if header != f"observation_date,{sid}":
        raise ValueError(f"{sid}: the body's header is {header[:60]!r}, not "
                         f"'observation_date,{sid}' — another series, or not a series")
    if not text.endswith("\n"):
        cut = text.rsplit("\n", 1)[-1]
        raise ValueError(f"{sid}: the body does not end with a newline — its last line "
                         f"({cut[:40]!r}) is cut short")
    # Split by hand, not with read_csv: given a row with one field more than the header,
    # read_csv quietly takes the first field as an index and shifts the rest left.
    rows = [ln.rstrip("\r").split(",") for ln in text.split("\n")[1:-1]]
    odd = [r for r in rows if len(r) != 2]
    if odd:
        raise ValueError(f"{sid}: a row that is not one date and one value "
                         f"({','.join(odd[0])[:40]!r})")
    return _fred_observations_frame(
        sid, pd.DataFrame(rows, columns=["observation_date", "value"], dtype="str"))


def _fred_observations_frame(sid: str, df: pd.DataFrame,
                             key: str | None = None) -> pd.DataFrame:
    """(series, observation_date, value) from one series' TEXT rows (observation_date,
    value): the checks BOTH routes share (T-452), so the API route writes what the CSV route
    wrote — the same columns, dtypes, dates and blanks. RAISES unless every row's date is a
    real YYYY-MM-DD date (on every row, not only on those that survive the blank filter),
    every value is a finite number or blank / "." (FRED's no-print day; "." is the API's
    marker; those rows are dropped), and at least one observation is left. A served date or
    value quoted in a message is redacted against ``key`` BEFORE it is cut (_fred_snip)."""
    dates = df["observation_date"]
    real = dates.str.fullmatch(r"\d{4}-\d{2}-\d{2}") & pd.to_datetime(
        dates, errors="coerce", format="%Y-%m-%d").notna()
    if not real.all():
        raise ValueError(f"{sid}: an observation whose date is not a YYYY-MM-DD date "
                         f"({_fred_snip(dates[~real].iloc[0], key)})")
    raw = df["value"].str.strip()
    blank = raw.isin(["", "."])             # FRED leaves the value blank on a no-print day
    value = pd.to_numeric(raw.where(~blank), errors="coerce")
    bad = ~blank & ~np.isfinite(value.to_numpy(dtype="float64", na_value=np.nan))
    if bad.any():
        raise ValueError(f"{sid}: a value that is not a finite number "
                         f"({_fred_snip(raw[bad].iloc[0], key)} on {dates[bad].iloc[0]})")
    df["value"] = value.astype("float64")
    df = df[~blank].copy()
    if df.empty:
        raise ValueError(f"{sid}: no numeric observation in the response")
    df.insert(0, "series", sid)
    return df


# --- T-452 (2026-12-21): FRED's official API, when the key is set ---------------------------- #
# From the afternoon of 2026-12-18 FRED's CDN answers 403 Access Denied to every scripted
# request for fredgraph.csv (see FRED_UA); its official API answers with the project's key. So
# both live FRED pulls — the rate path and the credit_oas live tail — read the API when
# FRED_API_KEY is in the environment, and the keyless CSV when it is not. The key alone picks
# the route: neither route falls back to the other, and a failure line names its route.
#   * The key comes from the environment only. On the laptop the `__main__` block loads the
#     repo's .env (core/env.py: never on import, never over a variable already set). The
#     cloud pulse calls these functions in a job whose environment does not carry the key
#     (adding it is the owner's decision), so it stays on the CSV route — failing, visibly.
#   * The key goes to FRED_API_HOST only, over https, and no redirect is followed (urllib
#     would carry the query string, and so the key, to the redirect's target). It is never
#     printed, logged or stored: every message from the API route is redacted
#     (_fred_redact), and the request's own error — whose attributes hold the URL — is not
#     chained to the one raised. Anything the API served (an error_message, a count, a date,
#     a value) is redacted BEFORE it is cut to length (_fred_snip): a cut first can leave a
#     piece of the key that a whole-key redaction no longer recognises (review, 2026-12-21).
#     As a backstop, any run of _FRED_KEY_RUN_MIN or more of the key's consecutive characters
#     is redacted, and each pull's whole line passes _fred_redact once more on the way out.
#   * The rows are the CSV route's: (series, observation_date, value) through the same checks
#     (_fred_observations_frame); "." (the API's no-print marker) is dropped as a blank was.
#     The API's realtime_start / realtime_end are not kept: the archive keeps no vintages
#     (one value per series and date — the newest, as fredgraph.csv served it).
#   * Paging: the API serves at most 100,000 observations a request. The longest series here
#     is EFFR, daily from 2000-07-03 (6,642 rows on 2026-12-17), so each series is one page;
#     the loop pages anyway, and a series served short of the API's own `count` FAILS.
FRED_API_URL = f"https://{FRED_API_HOST}/fred/series/observations"
FRED_API_KEY_ENV = "FRED_API_KEY"
FRED_API_PAGE_LIMIT = 100_000           # the API's maximum `limit`
FRED_API_MAX_PAGES = 5                  # beyond 500,000 rows a series FAILS, never truncates
FRED_API_TIMEOUT_S = 60                 # per request, as the CSV route's
FRED_API_ERROR_CHARS = 160              # of the API's own error_message, in a report line
FRED_ROUTE_API = "FRED API route"
FRED_ROUTE_CSV = f"keyless CSV route, no {FRED_API_KEY_ENV}"
FRED_SNIP_CHARS = 20                    # of a served count, date or value, in a message
_REDACTED = "<redacted>"
_API_KEY_PARAM = re.compile(r"(api_key=)[^&\s'\"<>]*")
_FRED_KEY_RUN_MIN = 8                   # a run of this many of the key's characters is redacted


class FredApiError(OSError):
    """A failed request on the FRED API route. Its message is redacted at construction:
    it never carries the key or the request URL."""


def _fred_api_key() -> str | None:
    """FRED_API_KEY from the environment, or None when it is unset or blank."""
    return os.environ.get(FRED_API_KEY_ENV, "").strip() or None


def _fred_route(key: str | None) -> str:
    return FRED_ROUTE_API if key else FRED_ROUTE_CSV


def _fred_key_runs(key: str) -> re.Pattern[str]:
    """Every run of _FRED_KEY_RUN_MIN or more consecutive characters of ``key`` (the whole key
    when it is shorter), longest first, case-insensitively — one pass, so a replacement is
    never scanned again."""
    n = len(key)
    shortest = min(_FRED_KEY_RUN_MIN, n)
    runs = sorted({key[i:j] for i in range(n) for j in range(i + shortest, n + 1)},
                  key=len, reverse=True)
    return re.compile("|".join(map(re.escape, runs)), re.IGNORECASE)


def _fred_redact(text: str, key: str | None) -> str:
    """``text`` with the key (as written and URL-encoded either way), any run of
    _FRED_KEY_RUN_MIN or more of its consecutive characters, and any ``api_key=`` value
    replaced by <redacted>. Redact BEFORE cutting a text to length, never after."""
    if key:
        for form in {key, quote(key, safe=""), quote_plus(key)}:
            text = text.replace(form, _REDACTED)
        text = _fred_key_runs(key).sub(_REDACTED, text)
    return _API_KEY_PARAM.sub(rf"\g<1>{_REDACTED}", text)


def _fred_snip(value: object, key: str | None, chars: int = FRED_SNIP_CHARS) -> str:
    """A served value quoted in a message: redacted first, then cut to ``chars``, then repr."""
    return repr(_fred_redact(str(value), key)[:chars])


def _fred_failure(e: BaseException, key: str | None) -> str:
    """'<route>: <error>' for a report line, redacted."""
    what = str(e) if isinstance(e, FredApiError) else f"{type(e).__name__}: {e}"
    return _fred_redact(f"{_fred_route(key)}: {what}", key)


class _RefuseRedirect(urllib.request.HTTPRedirectHandler):
    """Follow no redirect on the API route: urllib would send the key on to the target."""

    def redirect_request(self, req: urllib.request.Request, fp: object, code: int, msg: str,
                         headers: object, newurl: str) -> urllib.request.Request | None:
        try:
            fp.close()                                     # type: ignore[attr-defined]
        except Exception:
            pass
        raise FredApiError(f"HTTP {code}: refused a redirect (to host "
                           f"{urlparse(newurl).hostname!r}); the key goes to "
                           f"{FRED_API_HOST} only")


def _fred_api_error_detail(body: bytes, key: str | None) -> str:
    """': <the API's error_message>' from an HTTP error's JSON body — redacted, THEN cut to
    FRED_API_ERROR_CHARS — else a fixed label."""
    try:
        doc = json.loads(body.decode("utf-8", "replace"))
        said = doc.get("error_message") if isinstance(doc, dict) else None
    except ValueError:
        said = None
    if said:
        return ": " + _fred_redact(" ".join(str(said).split()), key)[:FRED_API_ERROR_CHARS]
    return ": a body that is not FRED's JSON error" if body.strip() else ""


def _fred_api_get(url: str, key: str, timeout: float) -> bytes:
    """GET one API URL — it carries the key — from FRED_API_HOST over https, following no
    redirect. Every failure is raised as a FredApiError with a redacted message, raised
    outside the handler so the original error (its attributes hold the URL) is not chained."""
    parts = urlparse(url)
    if parts.scheme != "https" or (parts.hostname or "").lower() != FRED_API_HOST:
        raise FredApiError(_fred_redact(f"not an https {FRED_API_HOST} URL (host "
                                        f"{parts.hostname!r})", key))
    from urllib.error import HTTPError
    opener = urllib.request.build_opener(_RefuseRedirect())
    failure: str
    try:
        with opener.open(urllib.request.Request(url, headers=_headers_for(url)),
                         timeout=timeout) as resp:
            return resp.read()
    except FredApiError as e:
        failure = str(e)
    except HTTPError as e:
        failure = f"HTTP {e.code}{_fred_api_error_detail(_error_body(e), key)}"
    except Exception as e:
        failure = f"{type(e).__name__}: {e}"
    raise FredApiError(_fred_redact(failure, key))


def _fred_api_url(sid: str, key: str, offset: int) -> str:
    """One page's observations request. It carries the key: never print it."""
    return f"{FRED_API_URL}?" + urlencode({
        "series_id": sid, "api_key": key, "file_type": "json", "sort_order": "asc",
        "limit": FRED_API_PAGE_LIMIT, "offset": offset})


def _fred_api_page(sid: str, blob: bytes, key: str | None) -> tuple[int, list[str], list[str]]:
    """(the API's `count` — the series' observations in all — and this page's dates and
    values, as text). RAISES ValueError unless the body is the API's JSON: an object with a
    non-negative integer `count` and an `observations` list of objects, each with a text
    `date` and a text `value`. The dates and values are judged by _fred_observations_frame."""
    doc = json.loads(blob.decode("utf-8-sig"))       # not text or not JSON -> ValueError
    if not isinstance(doc, dict):
        raise ValueError(f"{sid}: the API body is a JSON {type(doc).__name__}, not an object")
    count, obs = doc.get("count"), doc.get("observations")
    if type(count) is not int or count < 0 or not isinstance(obs, list):
        raise ValueError(f"{sid}: the API body carries no observation count and list "
                         f"(count {_fred_snip(count, key)})")
    if not all(isinstance(o, dict) and isinstance(o.get("date"), str)
               and isinstance(o.get("value"), str) for o in obs):
        raise ValueError(f"{sid}: an API observation without a text date and a text value")
    return count, [o["date"] for o in obs], [o["value"] for o in obs]


def _fred_api_ascending(sid: str, before: str | None, page_dates: list[str],
                        key: str | None) -> None:
    """RAISES unless ``page_dates`` ascend strictly, and start strictly after ``before`` (the
    previous page's last date). The request sorts ascending, so a repeated page (a server
    that ignores `offset`) or a duplicated date is a fault: the count would still add up, and
    _append's de-duplication would hide the row it cost. ISO dates order as text; a date that
    is not one fails here or in _fred_observations_frame."""
    seq = np.asarray(([before] if before is not None else []) + page_dates, dtype=object)
    if len(seq) < 2:
        return
    back = np.flatnonzero(seq[1:] <= seq[:-1])
    if back.size:
        i = int(back[0]) + 1
        raise ValueError(f"{sid}: the API's dates do not ascend ({_fred_snip(seq[i - 1], key)} "
                         f"then {_fred_snip(seq[i], key)}) — a repeated or out-of-order page")


def _fred_api_frame(sid: str, key: str) -> pd.DataFrame:
    """One series from FRED's API in the CSV route's frame, paged (FRED_API_PAGE_LIMIT a
    request, at most FRED_API_MAX_PAGES). RAISES unless the API served every observation its
    `count` names, under one count throughout, in strictly ascending date order."""
    dates: list[str] = []
    values: list[str] = []
    count: int | None = None
    for _ in range(FRED_API_MAX_PAGES):
        body = _fred_api_get(_fred_api_url(sid, key, len(dates)), key, FRED_API_TIMEOUT_S)
        n, page_dates, page_values = _fred_api_page(sid, body, key)
        if count is not None and n != count:
            raise ValueError(f"{sid}: the API's observation count changed between pages "
                             f"({count} -> {n})")
        _fred_api_ascending(sid, dates[-1] if dates else None, page_dates, key)
        count = n
        dates += page_dates
        values += page_values
        if len(dates) >= count or not page_dates:
            break
    if len(dates) != count:
        raise ValueError(f"{sid}: the API served {len(dates)} of the {count} observations it "
                         f"counts — the series is not whole")
    return _fred_observations_frame(
        sid, pd.DataFrame({"observation_date": dates, "value": values}, dtype="str"), key)


def _fred_live_frame(sid: str, key: str | None) -> pd.DataFrame:
    """One series' live rows: from FRED's API when ``key`` is given, else from the keyless
    fredgraph.csv. One route per call; neither falls back to the other."""
    if key:
        return _fred_api_frame(sid, key)
    return _fred_series_frame(sid, _get(f"https://{FRED_HOST}/graph/fredgraph.csv?id={sid}",
                                        timeout=60))


def pull_fred_rate_path() -> str:
    """The FRED resolution series (DFEDTARL/U + EFFR) — what the KXFED markets
    settle against. From FRED's API when FRED_API_KEY is set, else the keyless
    fredgraph.csv (T-452); long-form (series, observation_date, value), deduped so it
    re-fetches the full history idempotently each run. The line names the route.

    All or nothing: every series must come back usable (``_fred_observations_frame``) or
    the line says FAILED and the file is not touched. One attempt per series — see FRED_UA
    for why a retry or a longer timeout is not the remedy for the 2026-11 timeouts."""
    key = _fred_api_key()
    return _fred_redact(_pull_fred_rate_path(key), key)     # the whole line, on the way out


def _pull_fred_rate_path(key: str | None) -> str:
    try:
        frames = [_fred_live_frame(sid, key) for sid in FRED_RATE_SERIES]
        if not frames:
            return "fred_rate_path: FAILED (no series listed)"
        allf = pd.concat(frames, ignore_index=True)
        _append(allf, OUT_DIR / "fred_rate_path.parquet",
                ["series", "observation_date"])
        last = {s: g["observation_date"].iloc[-1]
                for s, g in allf.groupby("series")}
        return (f"fred_rate_path: archived {len(allf)} rows for {FRED_RATE_SERIES}; "
                f"last {last}; via the {_fred_route(key)}")
    except Exception as e:
        return f"fred_rate_path: FAILED ({_fred_failure(e, key)})"


# --- T-334: the archive queue (hoard-now; each feed's VALUE accrues with history) --- #
# SEC requires a declared UA with contact info (their fair-access policy).
SEC_UA = {"User-Agent": "ArchonDEX Research jsm13700@gmail.com"}
# The CEF fields worth keeping: the discount-capture signal set the parked T-267 alpha
# needed (its data objection dissolves PROSPECTIVELY — nobody sells this PIT panel).
CEF_FIELDS = ["Ticker", "Name", "SponsorName", "CategoryName", "NAV", "Price",
              "Discount", "Discount52WkAvg", "IsDiscountBelow52WkAvg", "Price52WkAvg",
              "ZScore3M", "ZScore6M", "ZScore1Yr", "ZScoreDate", "DistributionRateNAV",
              "DistributionRatePrice", "DistributionFrequency", "DistributionDate",
              "CurrentDistribution", "UNIIPerShare", "IsManagedDistribution",
              "LeverageRatioPercentage", "IsLeveraged", "ExpenseRatio", "AvgDailyVolume",
              "MarketCapUSDm", "TotalAssetsUSDm", "NAVPublished", "LastUpdated", "Cusip"]


def snapshot_cef() -> str:
    """Daily CEF panel: NAV, price, DISCOUNT (+52wk avg, z-scores), distribution rate.
    CEFConnect's public DailyPricing endpoint. This is the point-in-time discount panel
    T-267's alpha was parked for want of (paid CRSP); archived forward it becomes a
    5-year-fuse asset nobody can buy retroactively."""
    try:
        # BROWSER UA required: CEFConnect stalls on our contact-info UA but serves a
        # generic one in <1s (verified). Same UA-sensitivity class as the T-295 Yahoo
        # 429 — a per-endpoint header quirk, not a rate limit.
        _req = urllib.request.Request("https://www.cefconnect.com/api/v3/DailyPricing",
                                      headers={"User-Agent": "Mozilla/5.0"})
        rows = json.loads(urllib.request.urlopen(_req, timeout=120).read())
        if not rows:
            return "cef: 0 funds returned (endpoint changed?) — LOUD"
        df = pd.DataFrame(rows)
        keep = [c for c in CEF_FIELDS if c in df.columns]
        df = df[keep].copy()
        df.insert(0, "snap_date", SNAP_DATE)
        _append(df, OUT_DIR / "cef_daily.parquet", ["snap_date", "Ticker"])
        n = len(pd.read_parquet(OUT_DIR / "cef_daily.parquet"))
        disc = pd.to_numeric(df.get("Discount"), errors="coerce")
        return (f"cef: snapped {len(df)} funds ({len(keep)} fields); "
                f"median discount {disc.median():.2f}%, "
                f"{int((disc < -10).sum())} at >10% discount; parquet {n}")
    except Exception as e:
        return f"cef: FAILED ({type(e).__name__}: {e})"


EDGAR_FORM4_INDEX = "edgar_form4_index.parquet"
# T-431: what each run asked and was answered, and the days recorded as not published by SEC
# (asked again while inside the reach). Small; rides the alt-data directory sync like the 8-K
# one.
EDGAR_FORM4_RECEIPT = "edgar_form4_fetch_receipt.json"
EDGAR_FORM4_RECEIPT_SCHEMA = "edgar_form4_fetch_receipt/v1"
EDGAR_FORM4_TIMEOUT_S = 30              # per request, in total (core/sec_http.py)
EDGAR_FORM4_TIME_BUDGET_S = 240.0       # wall-clock cap on the whole pull (T-431)
_FORMS_4 = frozenset({"4"})             # exactly "4": 4/A is not archived (as before)


def _form4_frame(rows: pd.DataFrame) -> pd.DataFrame:
    """The Form 4 archive's columns (as before T-431) from one day's index rows
    (``_read_daily_index``): form_type, company, cik and date_filed (as the index prints
    them, e.g. '20261204'), file_name, archive_vintage."""
    r = rows[rows["form_type"].eq("4")] if len(rows) else rows
    cols = ["form_type", "company", "cik", "date_filed", "file_name"]
    return pd.DataFrame({**{c: r[c].to_numpy() for c in cols}, "archive_vintage": SNAP_DATE},
                        columns=[*cols, "archive_vintage"])


def _form4_held_days(path: Path) -> set[pd.Timestamp]:
    """The filing dates the Form 4 archive holds (an unreadable archive raises: FAILED)."""
    if not path.exists():
        return set()
    filed = pd.read_parquet(path, columns=["date_filed"])["date_filed"].dropna().unique()
    days = pd.to_datetime(pd.Series(filed).astype(str), format="%Y%m%d", errors="coerce")
    return set(days.dropna())


def pull_form4_index(days_back: int = 5, *, as_of: str | None = None) -> str:
    """EDGAR Form 4 (insider transactions) DAILY-INDEX archive.

    Scope note (honest): this archives the INDEX — who filed a Form 4, for which CIK,
    when, and the accession path — NOT the parsed per-transaction XML. That is the
    deliberate prerequisite the dispatch asked for: the opportunistic-vs-routine
    classification needs accumulated HISTORY, and the index is what makes the filings
    retrievable later. Per-filing XML parsing is a separate, larger task.

    T-431: a day is read from SEC's JSON index first, then its form file
    (``_read_daily_index``), and the line carries what each source answered for every day
    asked. Days the archive does not hold within EDGAR_REACH_BACK_BDAYS business days are
    asked again (``_edgar_reach_back``). Two columns were added: ``index_source`` (the file
    that served the row's day) and ``recovered`` (True when the day was asked only by that
    reach-back, i.e. the row was archived late; rows from before T-431 hold null).
    ``archive_vintage`` is still the date of the LAST run that saw a row (the append keeps
    the newest copy, so a row seen on four mornings carries the fourth): it never was a
    first-seen stamp, and a recovered row carries its recovering run's date, never an
    earlier one. A receipt (EDGAR_FORM4_RECEIPT) keeps each run's answers and the days
    recorded as not published by SEC (EDGAR_NOT_PUBLISHED), which are asked again while
    inside the reach (SEC has published a day late, out of order)."""
    try:
        t0 = time.monotonic()
        today = pd.Timestamp(as_of or pd.Timestamp.now()).normalize()
        # The days_back calendar days ENDING today (today included, as before T-431), on the
        # EDGAR business-day calendar the 8-K window and the reach-back use: no weekend and no
        # federal holiday — EDGAR publishes no index on one, so a holiday is never asked, never
        # missing and never recorded as not published.
        window = _edgar_business_days_through(today, days_back)
        path = OUT_DIR / EDGAR_FORM4_INDEX
        _, closed_before, receipt_note = _receipt_carry(OUT_DIR / EDGAR_FORM4_RECEIPT)
        closed = {pd.Timestamp(d) for d in closed_before}
        reach = _edgar_reach_back(today, window, _form4_held_days(path), recheck=closed)
        late = set(reach.ask) | closed        # a closed day served now was published late
        planned = [*window, *reach.ask]
        frames, hit, days = [], [], []
        for d in planned:
            if time.monotonic() - t0 > EDGAR_FORM4_TIME_BUDGET_S:
                break                                     # the rest: "not asked" below
            day = _read_daily_index(d, _FORMS_4, timeout=EDGAR_FORM4_TIMEOUT_S)
            days.append(day)
            if day.rows is not None:
                part = _form4_frame(day.rows)
                frames.append(part.assign(index_source=day.source, recovered=d in late))
                hit.append(f"{d.date()}:{len(part)}")
        served = {day.day for day in days if day.rows is not None}
        keep_from = str(reach.oldest_kept.date()) if reach.oldest_kept is not None else ""
        cl = _closures(days, closed_before, keep_from)
        not_pub = set(cl.record)
        miss = [ds for ds in _iso_days(planned) if pd.Timestamp(ds) not in served
                and ds not in not_pub]
        sources = _sources_text(days, planned[len(days):])
        _write_form4_receipt({
            "as_of": str(today.date()), "days_back": days_back,
            "index_answers": {str(x.day.date()): x.details for x in days},
            "index_sources": {str(x.day.date()): x.source for x in days if x.source},
            "index_missing": miss, "not_asked": _iso_days(planned[len(days):]),
            "index_not_published": cl.record,
            "reach_back": {"bdays": EDGAR_REACH_BACK_BDAYS, "asked": _iso_days(reach.ask),
                           **cl.receipt(), "gave_up": reach.gave_up},
            "notes": [receipt_note] if receipt_note else []})
        said = cl.said() + (f"; {receipt_note}" if receipt_note else "")
        if not frames:
            return (f"form4: 0 rows across {days_back}d (missing {miss}) — LOUD{said}; "
                    f"sources [{sources}]")
        allf = pd.concat(frames, ignore_index=True)
        _append(allf, path, ["cik", "date_filed", "file_name"])
        n = len(pd.read_parquet(path, columns=["file_name"]))
        line = (f"form4: archived {len(allf)} filings [{', '.join(hit)}]; "
                f"{allf['cik'].nunique()} distinct CIKs; parquet {n} (INDEX only, not XML)")
        loud = False
        if reach.ask:
            line += (f"; reach-back asked {_iso_days(reach.ask)}: "
                     f"{int(allf['recovered'].sum())} filing(s) recovered from "
                     f"{_iso_days(d for d in reach.ask if d in served)} (recovered=True)")
        if window and not served.intersection(window):
            loud = True
            line += (f"; the {days_back}d window gave no row (missing "
                     f"{[ds for ds in _iso_days(window) if ds not in not_pub]})")
        if reach.gave_up:
            loud = True
            line += (f"; GAVE UP on {reach.gave_up} and any older day it does not hold "
                     f"(past the {EDGAR_REACH_BACK_BDAYS}-business-day reach)")
        return line + said + f"; sources [{sources}]" + (" — LOUD" if loud else "")
    except Exception as e:
        return f"form4: FAILED ({type(e).__name__}: {e})"


def _write_form4_receipt(receipt: dict) -> None:
    """The Form 4 pull's receipt (T-431). Never raises: the returned line carries the
    outcome either way."""
    try:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        receipt = {"_schema": EDGAR_FORM4_RECEIPT_SCHEMA,
                   "fetched_at": pd.Timestamp.now(tz="UTC").isoformat(), **receipt}
        (OUT_DIR / EDGAR_FORM4_RECEIPT).write_text(json.dumps(receipt, indent=2, default=str))
    except Exception:
        pass


# --- T-412: the event desk's FORWARD 8-K feed ---------------------------------------- #
# The event interpreter (intelligence/event_call/) read a batch-built research panel
# (data/edgar/8k/panel_8k_items.parquet) that is in no image and no sync and ends
# 2026-06-10, so in the cloud it saw no document on any day (T-411 Part 3 row 6). This is
# its forward feed, built from the same two SEC sources the research panel and the Form 4
# pull already use:
#   1. the EDGAR daily index (one request per business day; since T-431 the JSON index
#      first, then the form file — see _read_daily_index) -> the day's 8-K rows (form ==
#      "8-K" exactly; 8-K/A excluded, as T-137) for the tracked universe's CIKs;
#   2. ONE submissions request per filing company -> the item codes, acceptance time and
#      primary document for each new accession (the research panel's own field names).
# Accessions already in the panel are never asked for again. SEC fair access: SEC_UA (via
# _get, sec.gov hosts only), ~7.7 req/s, a request cap and a wall-clock budget. The result
# lands in OUT_DIR (the synced alt-data directory) beside a receipt that states what was
# asked and what came back, so a zero is never silent.
# T-431: days the panel does not hold within EDGAR_REACH_BACK_BDAYS business days are asked
# again (the self-heal), and so are days the last receipt left UNFINISHED (a filing listed
# that day but not recorded: the budget ran out, or its submissions request failed). New
# rows carry `index_source` ("json" / "form") and `recovered` (True when the row's day was
# asked only by that reach-back); `fetched_at` is the run that first recorded the row and
# is never rewritten (an accession in the panel is never fetched again), so a recovered
# row reads days after its `index_date` — it is never back-dated. Under the request/time
# budget the companies with the NEWEST pending filing go first: the event desk reads only
# the last few days, and the older remainder is carried to the next run.
EDGAR_8K_PANEL = "edgar_8k_items.parquet"
EDGAR_8K_RECEIPT = "edgar_8k_fetch_receipt.json"
EDGAR_8K_RECEIPT_SCHEMA = "edgar_8k_fetch_receipt/v2"   # v2 (T-431): + the index answers,
                                                        # sources, reach-back, unfinished days
EDGAR_TICKERS_CACHE = "edgar_company_tickers.json"
EDGAR_TICKERS_MAX_AGE_DAYS = 7          # SEC's ticker map changes slowly; refresh weekly
EDGAR_8K_RATE_SLEEP_S = 0.13            # ~7.7 req/s, under SEC's 10 req/s ceiling
EDGAR_8K_MAX_SUBMISSIONS = 150          # a normal day needs ~25 (one per filing company)
EDGAR_8K_TIME_BUDGET_S = 120.0          # wall-clock cap on the whole pull
EDGAR_8K_TIMEOUT_S = 20                 # per request, in total (core/sec_http.py)
# When the feed is not whole, the report line starts FAILED or PARTIAL and the source
# register flags it. A feed that "worked" on a block page, a missing index or a changed
# JSON shape used to read as a quiet day.
EDGAR_8K_MAX_UNRECORDED_SHARE = 0.20    # of the filings it should have recorded
EDGAR_8K_MIN_TICKER_COVERAGE = 0.90     # of the tracked tickers the SEC map must resolve
EDGAR_8K_REQUIRED_DAYS = 3              # each EDGAR business day this recent must be readable
EDGAR_8K_COLUMNS = ["ticker", "cik", "accession", "filing_date", "acceptance_dt", "items",
                    "primary_document", "company", "index_date", "fetched_at",
                    "index_source", "recovered"]                  # the last two: T-431
_FORMS_8K = frozenset({"8-K"})


def _sec_ticker_key(t: str) -> str:
    """SEC's ticker map spells share classes with '-' (BRK-B); the membership file and
    Alpaca use '.' (BRK.B). Compare on one spelling."""
    return str(t).strip().upper().replace(".", "-")


def _map_tickers(data: dict, universe: list[str]) -> tuple[dict[int, str], float]:
    """({CIK: the universe ticker that files under it}, the share of the universe mapped).
    Where one CIK carries several universe tickers (GOOG/GOOGL) the first in sorted order is
    used, so a filing is recorded once."""
    by_key = {_sec_ticker_key(t): t for t in universe}
    out: dict[int, str] = {}
    mapped: set[str] = set()
    for v in data.values():
        t = by_key.get(_sec_ticker_key(v.get("ticker", "")))
        if t is None:
            continue
        cik = int(v["cik_str"])
        out[cik] = min(out.get(cik, t), t)
        mapped.add(t)
    return out, (len(mapped) / len(universe) if universe else 0.0)


def _edgar_cik_map(universe: list[str], today: pd.Timestamp) -> tuple[dict[int, str], float]:
    """SEC's ticker map for the universe, cached in OUT_DIR and refreshed weekly.

    A map that resolves too few tracked tickers is never CACHED: a truncated download used
    to be kept for a week, silently narrowing the feed. If the fresh one is short and an
    older cached one covers more, the older one is used."""
    cache = OUT_DIR / EDGAR_TICKERS_CACHE
    cached: dict = {}
    try:
        doc = json.loads(cache.read_text())
        if isinstance(doc.get("data"), dict):
            cached = doc
            age = (today - pd.Timestamp(doc["fetched_at"][:10])).days
            ciks, cover = _map_tickers(doc["data"], universe)
            if age <= EDGAR_TICKERS_MAX_AGE_DAYS and cover >= EDGAR_8K_MIN_TICKER_COVERAGE:
                return ciks, cover
    except Exception:
        cached = {}
    try:
        data = json.loads(_get("https://www.sec.gov/files/company_tickers.json",
                               timeout=EDGAR_8K_TIMEOUT_S))
        ciks, cover = _map_tickers(data, universe)
    except Exception:
        if not cached:
            raise
        return _map_tickers(cached["data"], universe)      # an old whole map beats none
    finally:
        time.sleep(EDGAR_8K_RATE_SLEEP_S)
    if cover >= EDGAR_8K_MIN_TICKER_COVERAGE:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"fetched_at": str(today.date()), "data": data}))
    elif cached:
        old, old_cover = _map_tickers(cached["data"], universe)
        if old_cover > cover:
            return old, old_cover
    return ciks, cover


def _edgar_business_days(today: pd.Timestamp, days_back: int) -> list[pd.Timestamp]:
    """EDGAR's business days before ``today`` inside the window, newest first: weekdays less
    US federal holidays (EDGAR publishes no index on those; it does on Good Friday)."""
    from pandas.tseries.holiday import USFederalHolidayCalendar
    first = today - pd.Timedelta(days=max(days_back - 1, 0))
    closed = set(USFederalHolidayCalendar().holidays(first - pd.Timedelta(days=7), today))
    days = pd.date_range(first, today - pd.Timedelta(days=1), freq="D") if first < today else []
    return [d for d in reversed(list(days)) if d.weekday() < 5 and d not in closed]


def _edgar_business_days_through(today: pd.Timestamp, days_back: int) -> list[pd.Timestamp]:
    """The EDGAR business days among the ``days_back`` calendar days ENDING ``today`` (today
    included), newest first: the Form 4 window, on _edgar_business_days's calendar."""
    return _edgar_business_days(today + pd.Timedelta(days=1), days_back + 1)


# --- T-431 (2026-12-13): the EDGAR daily index, from either file SEC publishes ------------ #
# SEC stopped publishing the daily FORM index (form.YYYYMMDD.idx) after 2026-12-04. From
# 12-07 the QTR folder holds company.YYYYMMDD.idx and a NEW index.YYYYMMDD.json (no form.,
# master., crawler. or sitemap. file), and a request for the missing form file is answered
# HTTP 403 with an S3 "AccessDenied" body — SEC's storage answer for an object it does not
# have: the same client reads form.20261204.idx and the folder listing. The 8-K feed and
# the Form 4 archive read only the form file, so both archived nothing from 12-07; the
# reason (the 403) was discarded by an `except Exception: continue`.
#
# A 403 is NOT always "not there": the Archives host also answers 403 — with an HTML page,
# "Your Request Originates from an Undeclared Automated Tool" — when it REFUSES the client.
# So the body of a 403/404 is read (_error_body: at most EDGAR_INDEX_ERROR_BODY_BYTES,
# never a header, and never recorded — only a fixed label is) and the answer says which:
# "HTTP 403 missing" (an S3 AccessDenied body, or any 404) or "HTTP 403 REFUSED (<label>)"
# (any other 403 body, an empty one included). A refused day is never "not posted".
#
# A day is now read from the JSON FIRST, then the form file:
#   * the JSON is what SEC publishes now. Asking the form file first costs a 403 on every
#     day from 12-07, and it is the lossier layout (fixed-width, names cut at 60
#     characters, a line read from its end because company names hold spaces);
#   * on 2026-12-04, the one day SEC published both, they give the same (CIK, accession,
#     date filed) for 8-K (197), 8-K/A (8), 4 (1,085) and 4/A (2), and the same frame for
#     each consumer (tests/test_t431_edgar_index_json.py, on trimmed real files);
#   * the form file stays the fallback: days before 12-04 have no JSON, and a JSON that is
#     unusable or holds no row of the form asked for is followed by the form file.
# Every source's answer is kept — an HTTP status and what it means, an exception name,
# "unusable (...)" or "no <form> row" — so a missing day says why. A 403/404 is asked once,
# whichever it means (a missing object does not appear, and a refusal does not lift, a
# fraction of a second later); any other failure (a timeout, a 5xx, a 429, a refused
# redirect) twice, as before. A body most of whose rows are dated another day is unusable
# for the day asked (EDGAR_INDEX_MIN_ON_DAY_SHARE). The old reader (_index_text) and the
# form-only parse are in git history (f6ae6470).
EDGAR_INDEX_SOURCES: tuple[str, ...] = ("json", "form")
EDGAR_INDEX_ASK_ONCE_CODES = frozenset({403, 404})
EDGAR_INDEX_ATTEMPTS = 2                # for any other failure
# Enough of an error body to find SEC's refusal phrase past an HTML page's head, bounded in
# time too: a trickling server must not hold the run (a blocked read can add the socket
# timeout once). Read to classify, never stored.
EDGAR_INDEX_ERROR_BODY_BYTES = 4096
EDGAR_INDEX_ERROR_BODY_S = 2.0
# S3's error code element. SEC's real missing-object body (captured 2026-12-13 from
# form.20261207.idx) begins `<?xml version="1.0" encoding="UTF-8"?>\n<Error><Code>AccessDenied
# </Code><Message>Access Denied</Message><RequestId>` (one line); an Akamai block page says
# "Access Denied" in prose and carries no such element.
_S3_MISSING_MARK = b"<Code>AccessDenied</Code>"
_SEC_REFUSAL_PHRASES = (b"Undeclared Automated Tool", b"Request Rate Threshold Exceeded",
                        b"Access Denied")
# The real 2026-12-07 JSON: 4,091 of 4,166 rows dated 12-07, 40 dated 12-04 and 25 dated
# 11-04 (filings disseminated late). A body in which fewer than half of ALL rows carry the
# day asked is another day's file (or a stale copy) and is unusable for that day. Both
# sources are judged by the same rule.
EDGAR_INDEX_MIN_ON_DAY_SHARE = 0.5
# A day EVERY source answered "missing" for (never refused, never a transient failure) while
# a LATER day asked in the same run was served: SEC has not published it — a closure off the
# federal calendar (Christmas Eve 2026 is plausible), or a day it posts late: it published
# index.20261204.json on 12-10, after the JSONs of 12-07, 12-08 and 12-09. So the day is
# said in the line and kept in the receipt, never counted as missing, PARTIAL or given up,
# and ASKED AGAIN on every run while it is inside the reach (_closures): served later, its
# rows are archived recovered=True ("published late") and the record clears; past the reach
# unserved, it is reported once. No hand-kept closure list.
EDGAR_NOT_PUBLISHED = "not published by SEC (every source missing; a later day served)"
# The form file's company column is 60 characters wide; a longer name is cut there (1 of
# 1,085 Form 4 rows on 2026-12-04). The JSON's whole name is cut to the same width, so the
# two sources give the same frame and one filer keeps one spelling in each archive.
EDGAR_FORM_INDEX_NAME_WIDTH = 60
_INDEX_COLUMNS = ["form_type", "company", "cik", "date_filed", "file_name"]
_JSON_INDEX_FIELDS = ("formType", "companyName", "cik", "dateFiled", "fileName")
_INDEX_FILE_RE = r"edgar/data/\d+/[0-9A-Za-z-]+\.txt"
# The self-heal (T-431): days an archive does not hold, inside this many EDGAR business
# days before the run, are asked again (_edgar_reach_back). 15 business days is three
# weeks: an outage of that length is recovered whole in one run (plus the submissions
# requests the 8-K feed's budget spreads over the next runs); an older gap is reported as
# given up, never silently. SEC keeps the daily files for the whole quarter and more, so
# the bound is a cost cap, not what SEC offers.
EDGAR_REACH_BACK_BDAYS = 15


def _daily_index_url(d: pd.Timestamp, source: str) -> str:
    name = (f"index.{d.strftime('%Y%m%d')}.json" if source == "json"
            else f"form.{d.strftime('%Y%m%d')}.idx")
    return (f"https://www.sec.gov/Archives/edgar/daily-index/{d.year}/"
            f"QTR{(d.month - 1) // 3 + 1}/{name}")


def _error_body(err: BaseException) -> bytes:
    """At most EDGAR_INDEX_ERROR_BODY_BYTES of an HTTP error's BODY (never its headers), read
    as it arrives and abandoned after EDGAR_INDEX_ERROR_BODY_S. Never raises; closes the
    error (its connection) either way."""
    buf = bytearray()
    try:
        fp = getattr(err, "fp", None)
        if fp is not None:
            read = getattr(fp, "read1", None) or fp.read
            deadline = time.monotonic() + EDGAR_INDEX_ERROR_BODY_S
            while len(buf) < EDGAR_INDEX_ERROR_BODY_BYTES and time.monotonic() < deadline:
                chunk = read(EDGAR_INDEX_ERROR_BODY_BYTES - len(buf))
                if not chunk:
                    break
                buf += chunk
    except Exception:
        pass
    finally:
        try:
            err.close()                            # type: ignore[attr-defined]
        except Exception:
            pass
    return bytes(buf)


def _http_answer(code: int, body: bytes) -> tuple[str, str]:
    """(kind, what to record) for an HTTP error: 'missing' — a 404, or a 403 carrying S3's
    AccessDenied (SEC's storage answer for an object it does not have); 'refused' — any
    other 403 (SEC refusing the client; the label is a fixed phrase, never the body's own
    text, so nothing the page echoes from the request is recorded); 'failed' — the rest."""
    if code == 404 or (code == 403 and _S3_MISSING_MARK in body):
        return "missing", f"HTTP {code} missing"
    if code == 403:
        label = next((p.decode() for p in _SEC_REFUSAL_PHRASES if p in body),
                     "an unrecognised body" if body.strip() else "an empty body")
        return "refused", f"HTTP 403 REFUSED ({label})"
    return "failed", f"HTTP {code}"


def _fetch_index(url: str, timeout: float) -> tuple[bytes | None, str, str]:
    """(the body, or None; what was answered — 'ok', 'HTTP 403 missing', 'HTTP 403 REFUSED
    (Undeclared Automated Tool)', 'TimeoutError x2', ...; its kind — 'ok', 'missing',
    'refused' or 'failed')."""
    from urllib.error import HTTPError
    why, kind = "not asked", "failed"
    for _attempt in range(EDGAR_INDEX_ATTEMPTS):
        try:
            return _get(url, timeout=timeout), "ok", "ok"
        except HTTPError as e:
            kind, why = _http_answer(e.code, _error_body(e))
            if e.code in EDGAR_INDEX_ASK_ONCE_CODES:
                return None, why, kind             # missing, or refused: once is enough
        except Exception as e:
            kind, why = "failed", _error_label(e)
        finally:
            time.sleep(EDGAR_8K_RATE_SLEEP_S)
    return None, f"{why} x{EDGAR_INDEX_ATTEMPTS}", kind


def _index_frame(form_type: Iterable, company: Iterable, cik: Iterable, date_filed: Iterable,
                 file_name: Iterable) -> pd.DataFrame:
    """The rows both sources are read into (all text, in the form file's terms), in ONE
    order — CIK, then file name — whichever source served them: the form file lists by
    form type and company, the JSON by CIK."""
    df = pd.DataFrame({c: np.asarray(list(v), dtype=object) for c, v in zip(
        _INDEX_COLUMNS, (form_type, company, cik, date_filed, file_name))})
    if df.empty:
        return pd.DataFrame(columns=_INDEX_COLUMNS)
    order = np.lexsort((df["file_name"].to_numpy(dtype=object),
                        pd.to_numeric(df["cik"], errors="coerce").to_numpy(dtype="float64")))
    return df.iloc[order].reset_index(drop=True)


def _form_index_parse(txt: str, forms: frozenset[str]) -> tuple[pd.DataFrame, pd.Series]:
    """(the rows of one daily FORM index whose form type is in ``forms``; the date filed of
    EVERY row, of any form). Fixed-width (form, company..., CIK, date filed, file name):
    split on whitespace and read from the END, as company names hold spaces — which is also
    why only one-word form types can be asked for (a two-word type cannot be told from the
    name; its date can). Vectorised over the ~4,000 lines of a business day; a line that is
    not a row (the header, a block page) drops."""
    parts = pd.Series(txt.splitlines(), dtype=object).str.split()
    parts = parts[parts.str.len() >= 5]
    parts = parts[parts.str[-3].str.isdigit().fillna(False).astype(bool)]
    asked = parts[parts.str[0].isin(forms)]
    return (_index_frame(asked.str[0], asked.str[1:-3].str.join(" "), asked.str[-3],
                         asked.str[-2], asked.str[-1]), parts.str[-2])


def _form_index_rows(txt: str, forms: frozenset[str]) -> pd.DataFrame:
    """The rows of one daily FORM index whose form type is in ``forms`` (_form_index_parse)."""
    return _form_index_parse(txt, forms)[0]


def _json_index_rows(raw: bytes, forms: frozenset[str]) -> pd.DataFrame:
    """The rows of one daily JSON index whose form type is in ``forms`` (_json_index_parse)."""
    return _json_index_parse(raw, forms)[0]


def _json_index_parse(raw: bytes, forms: frozenset[str]) -> tuple[pd.DataFrame, pd.Series]:
    """(the rows of one daily JSON index (a list of {cik, companyName, formType, dateFiled,
    fileName, url}) whose form type is in ``forms``, in the form file's terms; the
    dateFiled of EVERY row, of any form).

    RAISES ValueError when the body is not that shape — not JSON (a block page), not a
    list of objects, a field missing, or a row of an asked form whose CIK, date filed
    (YYYYMMDD) or file name (edgar/data/<cik>/<accession>.txt) is not what the form file
    carries. A changed JSON is then an unusable source on record, never a quiet day and
    never rows in a new spelling. Rows of other forms are not inspected."""
    # not UTF-8 -> UnicodeDecodeError, not JSON -> JSONDecodeError: both ValueErrors
    doc = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(doc, list):
        raise ValueError(f"the body is a JSON {type(doc).__name__}, not a list")
    if not all(isinstance(r, dict) for r in doc):
        raise ValueError("an entry that is not an object")
    df = pd.DataFrame.from_records(doc) if doc else pd.DataFrame(columns=_JSON_INDEX_FIELDS)
    absent = [f for f in _JSON_INDEX_FIELDS if f not in df.columns]
    if absent:
        raise ValueError(f"no field {', '.join(absent)}")
    txt = {f: df[f].astype("string").str.strip() for f in _JSON_INDEX_FIELDS}
    every_date = txt["dateFiled"]
    keep = txt["formType"].isin(forms).fillna(False).to_numpy(dtype=bool)
    txt = {f: s[keep] for f, s in txt.items()}

    def _shape(s: pd.Series, pattern: str) -> pd.Series:
        return s.str.fullmatch(pattern).fillna(False).astype(bool)
    bad = ~(_shape(txt["cik"], r"\d{1,10}") & _shape(txt["dateFiled"], r"\d{8}")
            & _shape(txt["fileName"], _INDEX_FILE_RE))
    if bad.any():
        k = bad.to_numpy().argmax()
        raise ValueError(f"{int(bad.sum())} {'/'.join(sorted(forms))} row(s) not in the form "
                         f"file's terms, e.g. cik={txt['cik'].iloc[k]!r} "
                         f"dateFiled={txt['dateFiled'].iloc[k]!r} "
                         f"fileName={txt['fileName'].iloc[k]!r}")
    name = (txt["companyName"].fillna("").str.slice(0, EDGAR_FORM_INDEX_NAME_WIDTH)
            .str.split().str.join(" "))
    cik = txt["cik"].str.lstrip("0")                  # the form file prints no leading zero
    return (_index_frame(txt["formType"], name, cik.where(cik.ne(""), "0"),
                         txt["dateFiled"], txt["fileName"]), every_date)


@dataclass
class _IndexDay:
    """One business day's daily index as read: the rows of the asked forms (None when no
    source served one), the source that served them, every source's answer ("json HTTP
    403 missing") and its detail (counts, an error's message — for the receipt), whether
    any source returned a body at all (a body holding no row is a block page or a format
    change, not a missing day), and each answer's kind: ok, missing, refused, failed (a
    transient failure), unusable or blank."""
    day: pd.Timestamp
    rows: pd.DataFrame | None
    source: str | None
    answers: list[str]
    details: list[str]
    readable: bool
    kinds: list[str] = field(default_factory=list)

    @property
    def note(self) -> str:
        return f"{self.day.date()}: " + ", ".join(self.answers)

    @property
    def all_missing(self) -> bool:
        """Every source answered definitively that SEC does not have the file."""
        return self.rows is None and bool(self.kinds) and all(k == "missing" for k in self.kinds)


def _read_daily_index(d: pd.Timestamp, forms: frozenset[str], *, timeout: float) -> _IndexDay:
    """Day ``d``'s index rows of ``forms``, from the first source in EDGAR_INDEX_SOURCES that
    serves at least one; each source asked is recorded with its answer. A body in which
    fewer than EDGAR_INDEX_MIN_ON_DAY_SHARE of ALL rows are dated ``d`` is unusable for
    ``d`` (another day's file), whichever source it is."""
    label = "/".join(sorted(forms))
    ymd = d.strftime("%Y%m%d")
    answers: list[str] = []
    details: list[str] = []
    kinds: list[str] = []
    readable = False

    def _say(kind: str, answer: str, detail: str | None = None) -> None:
        kinds.append(kind)
        answers.append(answer)
        details.append(detail or answer)
    for source in EDGAR_INDEX_SOURCES:
        body, why, kind = _fetch_index(_daily_index_url(d, source), timeout)
        if body is None:
            _say(kind, f"{source} {why}")
            continue
        readable = True
        try:
            rows, dates = (_json_index_parse(body, forms) if source == "json"
                           else _form_index_parse(body.decode("latin-1"), forms))
        except (ValueError, TypeError, KeyError) as e:
            _say("unusable", f"{source} unusable ({type(e).__name__})",
                 f"{source} unusable ({type(e).__name__}: {str(e)[:160]})")
            continue
        on_day = int(dates.eq(ymd).sum())
        if len(dates) and on_day < EDGAR_INDEX_MIN_ON_DAY_SHARE * len(dates):
            _say("unusable", f"{source} unusable (only {on_day} of {len(dates)} rows dated "
                             f"{d.date()})")
            continue
        if rows.empty:
            _say("blank", f"{source} no {label} row",
                 f"{source} readable ({len(body)} bytes) but holds no {label} row")
            continue
        _say("ok", f"{source} ok", f"{source} ok ({len(rows)} {label} rows)")
        return _IndexDay(d, rows, source, answers, details, True, kinds)
    return _IndexDay(d, None, None, answers, details, readable, kinds)


def _not_published(days: list[_IndexDay]) -> list[pd.Timestamp]:
    """The days asked in one run that SEC did not publish (EDGAR_NOT_PUBLISHED): every
    source answered 'missing', and a LATER day asked in the same run was served."""
    served = [x.day for x in days if x.rows is not None]
    newest = max(served) if served else None
    return [x.day for x in days if newest is not None and x.day < newest and x.all_missing]


@dataclass
class _Closures:
    """One run's days not published by SEC (EDGAR_NOT_PUBLISHED), from the record the last
    receipt kept and what this run was answered."""
    record: list[str]                # the record after this run: asked again next run
    new: list[str]                   # recorded by this run
    still: list[str]                 # recorded before, still not served
    late: list[tuple[str, str]]      # (day, source): recorded before, served now
    expired: list[str]               # recorded before, now past the reach unserved

    def said(self) -> str:
        n = EDGAR_REACH_BACK_BDAYS
        parts = ([f"{EDGAR_NOT_PUBLISHED}: {self.new}"] if self.new else [])
        if self.still:
            parts.append(f"still not published by SEC, asked again while inside the "
                         f"{n}-business-day reach: {self.still}")
        parts += [f"{d}: published late, served {src}" for d, src in self.late]
        if self.expired:
            parts.append(f"not published by SEC within the {n}-business-day reach: "
                         f"{self.expired}")
        return "".join(f"; {p}" for p in parts)

    def receipt(self) -> dict:
        return {"not_published_new": self.new, "published_late": [d for d, _ in self.late],
                "not_published_expired": self.expired}


def _closures(days: list[_IndexDay], before: Iterable[str], keep_from: str) -> _Closures:
    """Bring the not-published record up to date: a recorded day served now was published
    late (its record clears); one older than ``keep_from`` (the oldest day inside the
    reach) and still unserved leaves the record, reported once; a day this run found is
    added. A recorded day asked again and answered otherwise than "missing" (refused, a
    timeout) stays recorded: that answer says nothing new about whether SEC published it."""
    served = {str(x.day.date()): x.source for x in days if x.rows is not None}
    found, had = set(_iso_days(_not_published(days))), set(before)
    record = sorted(d for d in had | found if d not in served and d >= keep_from)
    return _Closures(record=record, new=sorted(found - had),
                     still=[d for d in record if d in had],
                     late=[(d, str(served[d])) for d in sorted(had) if d in served],
                     expired=sorted(d for d in had if d < keep_from and d not in served))


def _iso_days(days: Iterable[pd.Timestamp]) -> list[str]:
    return [str(pd.Timestamp(d).date()) for d in days]


def _sources_text(days: list[_IndexDay], unasked: Iterable[pd.Timestamp] = ()) -> str:
    """'2026-12-07: json ok | 2026-12-04: json HTTP 403 missing, form ok | ...' for a line."""
    return " | ".join([*(d.note for d in days),
                       *(f"{s}: not asked (time budget spent)" for s in _iso_days(unasked))])


def _edgar_recent_business_days(today: pd.Timestamp, n: int) -> list[pd.Timestamp]:
    """The ``n`` most recent EDGAR business days before ``today``, newest first."""
    return _edgar_business_days(today, n * 7 // 5 + 14)[:n]


@dataclass
class _ReachBack:
    """The self-heal's plan for one run (T-431): the days to ask beyond the window."""
    ask: list[pd.Timestamp]          # beyond the normal window, newest first
    gave_up: str | None              # the day just past the reach, when it is not held
    # The oldest day INSIDE the reach: a carried-over day older than this is never asked
    # again, so it leaves the carried list (and is reported as given up), never "asked again".
    oldest_kept: pd.Timestamp | None


def _edgar_reach_back(today: pd.Timestamp, window: list[pd.Timestamp],
                      held: set[pd.Timestamp],
                      pending: Iterable[pd.Timestamp] = (),
                      recheck: Iterable[pd.Timestamp] = ()) -> _ReachBack:
    """The self-heal (T-431): the EDGAR business days to ask BEYOND the normal window —
    every day within EDGAR_REACH_BACK_BDAYS business days before ``today`` that falls after
    the OLDEST day the archive holds and that it does not hold, and every ``pending`` day
    (one a previous run left unfinished) whatever the archive holds. A ``recheck`` day (one
    recorded as not published by SEC) is asked again whatever the archive holds, and is
    never given up (_closures reports it when it leaves the reach).

    Not only the days after the NEWEST it holds: that misses a hole between two held days
    (one day's index lost, the next one read). After the oldest, so an archive does not
    reach back over days from before it existed; an empty archive reaches back over
    nothing but its pending days. ``gave_up`` names the business day just past the reach
    when it is not held either (or is pending): the gap is older than the reach and that
    day is given up (reported once, on the run it passes the edge).

    "Held" is judged on the dates the archive's own rows carry. A day with no row of the
    form (a day with no tracked 8-K) reads as not held and is asked again — one index
    request a run — until it passes the reach. A day could read as held by a row FILED
    that day but disseminated in a later day's index; such rows — 18 in the 2026-12-04
    form file, 75 in the 12-07 JSON — were EFFECT, DRS, ATS-N, MA-I, ..., none an 8-K or
    a Form 4."""
    days = _edgar_recent_business_days(today, EDGAR_REACH_BACK_BDAYS + 1)
    reach, edge = days[:EDGAR_REACH_BACK_BDAYS], days[EDGAR_REACH_BACK_BDAYS:]
    first, again, in_window = (min(held) if held else None), set(pending), set(window)
    closed = set(recheck)

    def _unheld(d: pd.Timestamp) -> bool:
        return d in again or (first is not None and d > first and d not in held)
    ask = [d for d in reach if d not in in_window and (d in closed or _unheld(d))]
    gave_up = next((str(d.date()) for d in edge if d not in closed and _unheld(d)), None)
    return _ReachBack(ask, gave_up, reach[-1] if reach else None)


def _index_8k_frame(rows: pd.DataFrame) -> pd.DataFrame:
    """The 8-K feed's frame — cik, accession, index_date (the date filed the index prints),
    company — from one day's index rows (``_read_daily_index``)."""
    empty = pd.DataFrame(columns=["cik", "accession", "index_date", "company"])
    rows = rows[rows["form_type"].eq("8-K")] if len(rows) else rows
    if rows.empty:
        return empty
    dates = pd.to_datetime(rows["date_filed"], format="mixed", errors="coerce")
    rows, dates = rows[dates.notna()], dates[dates.notna()]
    if rows.empty:
        return empty
    return pd.DataFrame({
        "cik": rows["cik"].astype(int).to_numpy(),
        # edgar/data/<cik>/<accession>.txt -> the accession
        "accession": rows["file_name"].str.rsplit("/", n=1).str[-1]
                                      .str.replace(".txt", "", regex=False).to_numpy(),
        "index_date": dates.dt.strftime("%Y-%m-%d").to_numpy(),
        "company": rows["company"].to_numpy(),
    })


def _parse_form_index_8k(txt: str) -> pd.DataFrame:
    """The 8-K rows of one EDGAR daily FORM index (the form-file path of _index_8k_frame)."""
    return _index_8k_frame(_form_index_rows(txt, _FORMS_8K))


def pull_8k_items(universe: Iterable[str] | None = None, *, as_of: str | None = None,
                  days_back: int = 5, max_submissions: int | None = None,
                  time_budget_s: float | None = None) -> str:
    """The forward 8-K feed for the tracked universe (see the block comment above). Never
    raises: every failure is a 'FAILED (...)' line, and the receipt records it."""
    try:
        return _pull_8k_items(universe, as_of=as_of, days_back=days_back,
                              max_submissions=max_submissions, time_budget_s=time_budget_s)
    except Exception as e:
        _write_8k_receipt({"ok": False, "error": f"{type(e).__name__}: {e}"})
        return f"edgar_8k: FAILED ({type(e).__name__}: {e})"


def _write_8k_receipt(receipt: dict) -> None:
    try:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        if "index_unfinished" not in receipt or "index_not_published" not in receipt:
            # A run that stopped before reading any index (T-431) must not forget the days
            # an earlier run left unfinished, or recorded as not published by SEC: they are
            # carried over as they stood.
            unfinished, closed, _ = _receipt_carry(OUT_DIR / EDGAR_8K_RECEIPT)
            receipt = {"index_unfinished": unfinished, "index_not_published": closed,
                       **receipt}
        receipt = {"_schema": EDGAR_8K_RECEIPT_SCHEMA,
                   "fetched_at": pd.Timestamp.now(tz="UTC").isoformat(), **receipt}
        (OUT_DIR / EDGAR_8K_RECEIPT).write_text(json.dumps(receipt, indent=2, default=str))
    except Exception:
        pass                               # the returned line still carries the outcome


def _receipt_carry(path: Path) -> tuple[list[str], list[str], str | None]:
    """(the index days the last receipt at ``path`` left UNFINISHED — a filing listed that
    day but not recorded; the days it recorded as not published by SEC; a note when that
    receipt exists but cannot be read — the returned line says so)."""
    if not path.exists():
        return [], [], None
    try:
        doc = json.loads(path.read_text())

        def _days(key: str) -> list[str]:
            return sorted({str(pd.Timestamp(str(d)).date()) for d in (doc.get(key) or [])})
        return _days("index_unfinished"), _days("index_not_published"), None
    except Exception as e:
        return [], [], (f"the last receipt is unreadable ({type(e).__name__}): the days it "
                        f"left unfinished or recorded as not published by SEC are not known")


def _8k_panel_state(panel: Path) -> tuple[set[str], set[pd.Timestamp]]:
    """(the accessions the panel holds, the index dates its rows carry). An unreadable panel
    raises — FAILED, never "empty"."""
    if not panel.exists():
        return set(), set()
    cur = pd.read_parquet(panel)
    have = set(cur["accession"].astype(str))
    if "index_date" not in cur.columns:
        return have, set()
    dates = pd.Series(cur["index_date"].dropna().astype(str).unique())
    return have, set(pd.to_datetime(dates, format="%Y-%m-%d", errors="coerce").dropna())


def _pull_8k_items(universe: Iterable[str] | None, *, as_of: str | None, days_back: int,
                   max_submissions: int | None, time_budget_s: float | None) -> str:
    t0 = time.monotonic()
    max_submissions = max_submissions or EDGAR_8K_MAX_SUBMISSIONS     # call-time reads,
    time_budget_s = time_budget_s or EDGAR_8K_TIME_BUDGET_S           # so tests can patch
    today = pd.Timestamp(as_of or pd.Timestamp.now()).normalize()
    uni = sorted({str(t).strip().upper() for t in (universe or []) if str(t).strip()})
    if not uni:
        _write_8k_receipt({"ok": False, "error": "empty universe"})
        return "edgar_8k: FAILED (empty universe — no tracked tickers to ask about)"
    cik_of, coverage = _edgar_cik_map(uni, today)
    if not cik_of:
        _write_8k_receipt({"ok": False, "error": "no universe ticker mapped to a CIK",
                           "universe_size": len(uni)})
        return f"edgar_8k: FAILED (none of {len(uni)} tickers mapped to an SEC CIK)"

    panel = OUT_DIR / EDGAR_8K_PANEL
    have, held = _8k_panel_state(panel)                  # unreadable = FAILED, never "empty"
    carried, closed_before, receipt_note = _receipt_carry(OUT_DIR / EDGAR_8K_RECEIPT)
    closed = {pd.Timestamp(d) for d in closed_before}    # recorded: SEC had not published
    # Newest first: the prior business day's index is the one this run must not miss. The
    # normal window is asked first, then the days the panel does not hold, the days the last
    # receipt left unfinished, and the days recorded as not published by SEC (T-431).
    window = _edgar_business_days(today, days_back)
    reach = _edgar_reach_back(today, window, held, pending=[pd.Timestamp(d) for d in carried],
                              recheck=closed)
    late = set(reach.ask) | closed          # a closed day served now was published late
    planned = [*window, *reach.ask]
    index_ok: dict[str, int] = {}                        # date -> 8-K rows in that index
    frames: list[pd.DataFrame] = []
    days: list[_IndexDay] = []
    for d in planned:
        if (time.monotonic() - t0) > time_budget_s:
            if not days:
                _write_8k_receipt({"ok": False, "error": "time budget spent, nothing asked"})
                return (f"edgar_8k: FAILED (the {time_budget_s:g}s time budget was spent before "
                        f"any daily index was asked for)")
            break
        day = _read_daily_index(d, _FORMS_8K, timeout=EDGAR_8K_TIMEOUT_S)
        days.append(day)
        ds = str(d.date())
        if day.rows is not None:
            part = _index_8k_frame(day.rows)
            index_ok[ds] = len(part)
            frames.append(part.assign(index_source=day.source, recovered=d in late,
                                      index_day=ds))
        elif day.readable:
            index_ok[ds] = 0                             # a body, but no 8-K row in it
    unasked = planned[len(days):]
    sources = _sources_text(days, unasked)
    keep_from = str(reach.oldest_kept.date()) if reach.oldest_kept is not None else ""
    cl = _closures(days, closed_before, keep_from)
    not_pub = set(cl.record)
    missing = [ds for ds in _iso_days(planned) if ds not in index_ok and ds not in not_pub]
    served = {ds for ds, n in index_ok.items() if n}
    still_carried = sorted(d for d in carried if d not in served and d >= keep_from)
    # carried days now older than the reach are never asked again: given up, out loud
    dropped = sorted(d for d in carried if d < keep_from and d != reach.gave_up)
    asked_late = _iso_days(reach.ask)
    common = {
        "index_ok": index_ok, "index_missing": missing,
        # every day asked: what each source answered (T-431), and which one served it
        "index_answers": {**{str(x.day.date()): x.details for x in days},
                          **{ds: ["not asked (time budget spent)"]
                             for ds in _iso_days(unasked)}},
        "index_sources": {str(x.day.date()): x.source for x in days if x.source},
        "index_not_published": cl.record,
        "reach_back": {"bdays": EDGAR_REACH_BACK_BDAYS, "asked": asked_late,
                       "recovered_days": [ds for ds in asked_late if ds in served],
                       "still_missing": [ds for ds in asked_late
                                         if ds not in served and ds not in not_pub],
                       "carried_unfinished": carried, "carried_given_up": dropped,
                       **cl.receipt(), "gave_up": reach.gave_up},
        "notes": [receipt_note] if receipt_note else []}
    said = cl.said() + (f"; {receipt_note}" if receipt_note else "")

    def _why(ds_list: list[str]) -> str:
        gone = [ds for ds in ds_list if ds not in index_ok and ds not in not_pub]
        empty = [ds for ds in ds_list if index_ok.get(ds) == 0]
        return (f"missing {gone}" if gone else "") + (
            f"; readable but holding no 8-K row (a block page, another day's file or a format "
            f"change): {empty}"
            if empty else "")

    if not served:
        why = _why(_iso_days(planned))
        _write_8k_receipt({"ok": False, **common, "index_unfinished": still_carried,
                           "error": f"no usable daily index: {why}"})
        return (f"edgar_8k: FAILED (no usable EDGAR daily index in {days_back}d: {why}{said}; "
                f"sources [{sources}])")
    idx = pd.concat(frames, ignore_index=True)
    n_8k_in_index = len(idx)
    idx = idx[idx["cik"].isin(list(cik_of))].drop_duplicates("accession")
    n_universe = len(idx)
    todo = idx[~idx["accession"].isin(have)]
    # Under the request/time budget, the companies with the NEWEST pending filing go first:
    # the event desk reads the last few days; an older remainder is carried to the next run.
    newest = (todo.groupby("cik")["index_day"].max()
              .sort_values(ascending=False, kind="stable"))
    groups = dict(list(todo.groupby("cik")))

    rows: list[dict] = []
    n_sub = n_sub_fail = n_unmatched = 0
    truncated = False
    fetched_at = pd.Timestamp.now(tz="UTC").isoformat()
    for cik in newest.index:
        grp = groups[cik]
        if n_sub >= max_submissions or (time.monotonic() - t0) > time_budget_s:
            truncated = True
            break
        n_sub += 1
        try:
            sub = json.loads(_get(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json",
                                  timeout=EDGAR_8K_TIMEOUT_S))
        except Exception:
            n_sub_fail += 1
            continue
        finally:
            time.sleep(EDGAR_8K_RATE_SLEEP_S)
        recent = (sub.get("filings") or {}).get("recent") or {}
        accs = list(recent.get("accessionNumber") or [])
        pos = {a: k for k, a in enumerate(accs)}

        def _col(name: str, k: int):
            vals = recent.get(name) or []
            return vals[k] if k < len(vals) else None

        for r in grp.itertuples(index=False):
            k = pos.get(r.accession)
            if k is None or _col("form", k) != "8-K":
                n_unmatched += 1                         # not in this CIK's recent block
                continue
            rows.append({"ticker": cik_of[int(cik)], "cik": int(cik), "accession": r.accession,
                         # the submissions date where SEC gives one, else the index's own
                         "filing_date": str(_col("filingDate", k) or r.index_date)[:10],
                         "acceptance_dt": str(_col("acceptanceDateTime", k) or ""),
                         "items": str(_col("items", k) or ""),
                         "primary_document": str(_col("primaryDocument", k) or ""),
                         "company": r.company, "index_date": r.index_date,
                         "fetched_at": fetched_at,
                         "index_source": r.index_source, "recovered": bool(r.recovered)})
    new = pd.DataFrame(rows, columns=EDGAR_8K_COLUMNS)
    if len(new) or not panel.exists():
        _append(new, panel, ["accession"])
    recorded = pd.read_parquet(panel, columns=["accession"])["accession"].astype(str)
    n_total = len(recorded)
    n_todo, n_lost = len(todo), len(todo) - len(new)
    n_recovered = int(new["recovered"].astype(bool).sum())
    # A day with a tracked filing still not in the panel is asked again next run (T-431).
    unfinished = sorted(set(idx.loc[~idx["accession"].isin(set(recorded)), "index_day"])
                        | set(still_carried))
    # What is wrong with this pull, in words. `failed` = it delivered nothing usable;
    # `partial` = it delivered, but not everything it should have.
    failed: list[str] = []
    partial: list[str] = []
    win = _iso_days(window)
    recent_days = [str(d.date()) for d in window
                   if d >= today - pd.Timedelta(days=EDGAR_8K_REQUIRED_DAYS)]
    need = [d for d in (recent_days or win[:1]) if d not in not_pub]
    prior = win[0] if win else None
    if not any(index_ok.get(ds) for ds in win):
        # Only days outside the window served (the reach-back): today's filings are not here.
        failed.append(f"no usable EDGAR daily index in {days_back}d: {_why(win)}")
    elif prior and prior in not_pub:
        pass                                 # SEC did not publish it (said in the line)
    elif prior and prior not in index_ok:
        partial.append(f"the prior business day's index ({prior}) is missing")
    elif prior and index_ok[prior] == 0:
        partial.append(f"the prior business day's index ({prior}) holds no 8-K row "
                       f"(a block page, another day's file or a format change)")
    older = [d for d in need if d != prior and not index_ok.get(d)] if not failed else []
    if older:
        partial.append(f"recent index missing or blank: {older}")
    if reach.gave_up:
        partial.append(f"the gap runs past the {EDGAR_REACH_BACK_BDAYS}-business-day reach: "
                       f"{reach.gave_up} (and any older day the panel does not hold) is "
                       f"given up")
    if dropped:
        partial.append(f"unfinished day(s) carried past the {EDGAR_REACH_BACK_BDAYS}-business-"
                       f"day reach are given up, never asked again: {dropped}")
    if n_todo and n_sub == 0:
        failed.append(f"the time budget ran out before any of {n_todo} filing(s) was asked for")
    elif n_todo and n_lost == n_todo:
        failed.append(f"none of {n_todo} filing(s) could be recorded ({n_sub_fail} of {n_sub} "
                      f"submissions requests failed, {n_unmatched} filing(s) not in the "
                      f"company's recent list — a changed JSON shape?)")
    elif n_todo and n_lost / n_todo > EDGAR_8K_MAX_UNRECORDED_SHARE:
        partial.append(f"{n_lost} of {n_todo} filing(s) not recorded "
                       f"(threshold {EDGAR_8K_MAX_UNRECORDED_SHARE:.0%})")
    if truncated and not failed:
        partial.append("TRUNCATED by the request/time budget (the rest retry next run)")
    if coverage < EDGAR_8K_MIN_TICKER_COVERAGE:
        partial.append(f"the SEC ticker map resolves {coverage:.0%} of {len(uni)} tracked "
                       f"tickers (threshold {EDGAR_8K_MIN_TICKER_COVERAGE:.0%})")
    _write_8k_receipt({
        "ok": not (failed or partial), "failed": failed, "partial": partial,
        "as_of": str(today.date()), "days_back": days_back,
        "universe_size": len(uni), "universe_ciks": len(cik_of),
        "ticker_coverage": round(coverage, 4),
        **common, "prior_business_day": prior,
        "n_8k_in_index": n_8k_in_index, "n_universe_filings": n_universe,
        "n_already_in_panel": n_universe - n_todo, "n_new": len(new),
        "n_recovered": n_recovered,
        "n_submissions": n_sub, "n_submission_failures": n_sub_fail,
        "n_unmatched": n_unmatched, "n_not_recorded": n_lost, "truncated": truncated,
        "index_unfinished": unfinished,
        "panel_rows": n_total, "elapsed_s": round(time.monotonic() - t0, 1)})
    late_got = common["reach_back"]["recovered_days"]
    late_gone = common["reach_back"]["still_missing"]
    line = (f"+{len(new)} new 8-K filing(s) for {len(uni)} tracked tickers "
            f"({len(cik_of)} CIKs) from index {sorted(index_ok)}"
            + (f" (missing {missing})" if missing else "")
            + f"; {n_sub} submissions asked, {n_sub_fail} failed"
            + (f", {n_unmatched} unmatched" if n_unmatched else "") + f"; panel {n_total}"
            + (f"; reach-back (<= {EDGAR_REACH_BACK_BDAYS} business days) asked {asked_late}: "
               f"{n_recovered} filing(s) recovered (recovered=True) from {late_got}"
               + (f", still missing {late_gone}" if late_gone else "") if asked_late else "")
            + (f"; unfinished, asked again next run: {unfinished}" if unfinished else "")
            + said + f"; sources [{sources}]")
    if failed:
        return "edgar_8k: FAILED (" + "; ".join([*failed, *partial]) + f") — {line}"
    return (f"edgar_8k: PARTIAL ({'; '.join(partial)}) — {line}" if partial
            else f"edgar_8k: {line}")


def pull_usaspending(days_back: int = 7) -> str:
    """USASpending.gov federal contract awards (free, structured, underexplored).
    Prime contract awards (types A-D) over the trailing window, largest first."""
    try:
        end = pd.Timestamp.now().normalize()
        start = end - pd.Timedelta(days=days_back)
        body = json.dumps({
            "filters": {"time_period": [{"start_date": str(start.date()),
                                         "end_date": str(end.date())}],
                        "award_type_codes": ["A", "B", "C", "D"]},
            "fields": ["Award ID", "Recipient Name", "Award Amount", "Awarding Agency",
                       "Awarding Sub Agency", "Start Date", "End Date",
                       "Description", "recipient_id"],
            "page": 1, "limit": 100, "sort": "Award Amount", "order": "desc"}).encode()
        req = urllib.request.Request(
            "https://api.usaspending.gov/api/v2/search/spending_by_award/",
            data=body, headers={**UA, "Content-Type": "application/json"})
        res = json.loads(urllib.request.urlopen(req, timeout=90).read()).get("results", [])
        if not res:
            return f"usaspending: 0 awards in {days_back}d window — LOUD"
        df = pd.DataFrame(res)
        df.insert(0, "snap_date", SNAP_DATE)
        key = "Award ID" if "Award ID" in df.columns else "internal_id"
        _append(df, OUT_DIR / "usaspending_awards.parquet", ["snap_date", key])
        n = len(pd.read_parquet(OUT_DIR / "usaspending_awards.parquet"))
        amt = pd.to_numeric(df.get("Award Amount"), errors="coerce")
        return (f"usaspending: archived {len(df)} awards (top-100 by $) "
                f"total ${amt.sum()/1e9:.2f}B, max ${amt.max()/1e6:.0f}M; parquet {n}")
    except Exception as e:
        return f"usaspending: FAILED ({type(e).__name__}: {e})"



# --- T-336 / C5: the CREDIT-SPREAD RECOVERY (preservation first) --------------
# FRED now serves only a ~3yr ROLLING window on the ICE BofA OAS series (verified
# 2026-07-30: BAMLH0A0HYM2 returns 786 obs from 2023-07-31; `cosd=1996-12-31` does
# NOT restore it, so the truncation is at source — consistent with an ICE licensing
# change, which also explains why ALFRED vintage_date 404s). The 1996+ history is
# recoverable ONLY from archived snapshots. Recovered once, then archived by us
# forever: the live tail is appended daily onto the preserved deep history.
OAS_SERIES = ["BAMLH0A0HYM2", "BAMLC0A4CBBB"]      # HY OAS, BBB OAS
OAS_WAYBACK_SNAPSHOTS = ["20251104204105"]          # pre-truncation captures (CSV endpoint)
# Where each series' DEEP history begins: what "the archive holds the deep history" is
# tested against (T-419). The test used to be "the archive is not empty", which a single
# night of live rows satisfies — a deep history that was never recovered stopped being
# reported on night 2. "Earlier than the live feed's first date" is no better: the live
# window rolls forward, so yesterday's live rows are before today's window within days.
# The date is a fact about the series, so it is written down.
#   BAMLH0A0HYM2  1996-12-31: the first row of the Wayback capture above and of the laptop's
#                 archive (7,810 obs on 2026-11-30).
#   BAMLC0A4CBBB  None — THERE IS NO DEEP HISTORY TO HOLD IT TO. The Wayback Machine has no
#                 pre-truncation capture of this series' CSV: its index lists four, the
#                 earliest 2026-04-22, and a request for the timestamp above is answered
#                 with that one (2023-04-24..2026-04-20). The laptop's archive of it starts
#                 2023-04-24 (944 obs on 2026-11-30) and has never held more. Read
#                 2026-11-30; other URL spellings were not searched. The nightly line says
#                 NO DEEP HISTORY for it every night rather than failing every night.
# Every series in OAS_SERIES must have an entry (a missing one fails that series).
OAS_DEEP_START: dict[str, str | None] = {"BAMLH0A0HYM2": "1996-12-31", "BAMLC0A4CBBB": None}


def _oas_archive(sid: str) -> pd.DataFrame:
    """The archived rows of one series (empty when there is no archive, or none of it)."""
    path = OUT_DIR / "credit_spread_oas.parquet"
    if not path.exists():
        return pd.DataFrame(columns=["series", "observation_date", "value"])
    cur = pd.read_parquet(path)
    return cur[cur["series"] == sid]


def _oas_held(cur: pd.DataFrame) -> str:
    """'N obs first..last' for a series' archived rows, or 'no archive on disk'."""
    if cur.empty:
        return "no archive on disk"
    return f"{len(cur)} obs {cur.observation_date.min()}..{cur.observation_date.max()}"


def _pull_one_oas(sid: str, key: str | None) -> tuple[bool, str]:
    """(ok, '<sid>: …') for one series; its live tail from FRED's API when ``key`` is given,
    else the keyless CSV (T-452). The archive is only ever ADDED to. A live row
    replaces the archived one for its date (FRED's revisions flow in, as before); a Wayback
    row is written only for a date the archive does not hold, so an old snapshot can never
    overwrite a newer value; and a night that brings nothing new does not touch the file.

    T-419: the live FRED fetch was wrapped in ``except Exception: pass``. On nine nights
    from 2026-11-18 to 11-27 (FRED was not serving the archiver's client name — see FRED_UA)
    the nightly line read '<sid>: 7802 obs 1996-12-31..2026-11-16' — a success by every
    word in it, the only tell being a last date that had stopped moving. A live tail that was
    not fetched is now a FAILED series, with the reason, beside what the archive still holds.

    The deep history is judged on what the archive HOLDS after the run: its first date must
    reach the series' own (``OAS_DEEP_START``). It was judged on whether a file existed
    before the run, so a deep history that was never recovered was a failure on the first
    night only — the live rows that night wrote made the archive "exist"."""
    import gzip
    deep_start = OAS_DEEP_START[sid]              # an undeclared series raises: FAILED
    have = _oas_archive(sid)                      # an unreadable archive raises: FAILED
    archived_dates = set(have["observation_date"].astype(str))
    frames, deep_err, live_err = [], None, None
    # (1) the DEEP history, from pre-truncation archived snapshots
    for ts in OAS_WAYBACK_SNAPSHOTS:
        try:
            raw = _get(f"https://web.archive.org/web/{ts}id_/"
                       f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", timeout=120)
            if raw[:2] == b"\x1f\x8b":
                raw = gzip.decompress(raw)
            deep = _fred_series_frame(sid, raw)
            frames.append(deep[~deep["observation_date"].astype(str).isin(archived_dates)])
        except Exception as e:
            deep_err = f"{type(e).__name__}: {e}"
    # (2) the LIVE rolling tail (keeps the series current going forward)
    try:
        frames.append(_fred_live_frame(sid, key))
    except Exception as e:
        live_err = _fred_failure(e, key)                 # names the route; redacted
    frames = [f for f in frames if len(f)]
    if frames:
        _append(pd.concat(frames, ignore_index=True),
                OUT_DIR / "credit_spread_oas.parquet", ["series", "observation_date"])
    cur = _oas_archive(sid)
    held = _oas_held(cur)
    if live_err is not None:
        return False, (f"{sid}: FAILED — the live FRED tail was not fetched ({live_err}); "
                       f"archive kept: {held}")
    if deep_start is None:
        return True, (f"{sid}: {held} — NO DEEP HISTORY (no pre-truncation capture of this "
                      f"series exists; see OAS_DEEP_START)")
    first = None if cur.empty else str(cur["observation_date"].astype(str).min())
    if first is None or first > deep_start:
        # The archive does not reach back to where the series begins. Tested on what is on
        # disk after this run, every night — not on whether a file existed before it.
        why = (f"was not recovered ({deep_err})" if deep_err is not None
               else "is not in the Wayback capture either")
        return False, (f"{sid}: FAILED — the deep history {why}: the archive starts {first}, "
                       f"the series {deep_start}; live rows written: {held}")
    # A Wayback miss with the deep history already archived loses nothing: say so, not FAILED.
    return True, f"{sid}: {held}" + (" (wayback unreachable; archived history kept)"
                                     if deep_err is not None else "")


def pull_credit_spread_oas() -> str:
    """Deep ICE BofA OAS history: recover from Wayback, then append the live rolling tail
    daily. Idempotent — rows are only ever added, so the deep history is preserved.

    The line says FAILED (and ends LOUD) when any series' live tail was not fetched or its
    deep history is missing; ``_daily_rc`` then makes the run exit non-zero. Never raises.
    The live tail's route (T-452: FRED's API when FRED_API_KEY is set) is named in the line."""
    key = _fred_api_key()
    parts, ok = [], True
    for sid in OAS_SERIES:
        try:
            good, part = _pull_one_oas(sid, key)
        except Exception as e:
            good, part = False, _fred_redact(f"{sid}: FAILED ({type(e).__name__}: {e})", key)
        ok = ok and good
        parts.append(part)
    tail = (f"  [deep history from archived snapshots; FRED live serves ~3yr only; "
            f"live tail via the {_fred_route(key)}]")
    line = ("credit_oas: " + " | ".join(parts) + tail if ok
            else "credit_oas: FAILED — " + " | ".join(parts) + " — LOUD" + tail)
    return _fred_redact(line, key)                       # the whole line, on the way out


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="T-136 alt-data pulls + forward archivers")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--discover-kalshi-series", action="store_true",
                      help="rewrite the Kalshi series list from the live API (review the diff)")
    mode.add_argument("--kalshi-only", action="store_true",
                      help="run only the Kalshi snapshot + resolver (smoke)")
    ap.add_argument("--out-dir", type=Path, default=None,
                    help="write parquets here instead of data/macro_data/alt (smoke/tests)")
    ap.add_argument("--kalshi-config", type=Path, default=None,
                    help="the series-list path (default config/kalshi_macro_series.json)")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    global OUT_DIR, KALSHI_SERIES_CONFIG
    args = _parse_args(argv)
    if args.out_dir is not None:
        OUT_DIR = args.out_dir
    if args.kalshi_config is not None:
        KALSHI_SERIES_CONFIG = args.kalshi_config
    if args.discover_kalshi_series:
        r = discover_kalshi_series()
        print(f"[T136-D] {r}", flush=True)
        return 1 if "FAILED" in r else 0
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if args.kalshi_only:
        rs = [snapshot_kalshi(), resolve_kalshi_snapshots()]
        for r in rs:
            print(f"[T136-D] {r}", flush=True)
        return 1 if any("FAILED" in r for r in rs) else 0
    lines = [pull_gpr(), pull_epu(),
             snapshot_polymarket(), snapshot_kalshi(),
             resolve_polymarket_snapshots(), resolve_kalshi_snapshots(),
             snapshot_kxfed(), pull_fred_rate_path(),
             snapshot_cef(), pull_form4_index(), pull_usaspending(),
             pull_credit_spread_oas()]
    for r in lines:
        print(f"[T136-D] {r}", flush=True)
    return _daily_rc(lines)


# The daily run's exit code. Most feeds are gated by the freshness verifier (zero fresh
# rows) and by their cadence budgets, so their FAILED lines keep exit 0 (no double alarm,
# no cry-wolf on known-flaky feeds). These are not fully seen by any other gate — a
# Kalshi PARTIAL day still writes rows, and nothing watches the resolvers — so their FAILED
# line makes the run exit 1, which the launchd wrapper turns into its alarm.
# T-419: credit_oas joins them. It is collected by this laptop job only, the cloud's feed
# gate declares it exempt for that reason, and the local verifier does not look at it — so
# its nine silent nights (2026-11-18 to 11-27) had no gate at all.
_RC_GATED_PREFIXES = ("kalshi:", "kalshi_resolve:", "polymarket_resolve:", "credit_oas:")


def _daily_rc(lines: list[str]) -> int:
    return int(any(r.startswith(_RC_GATED_PREFIXES) and "FAILED" in r for r in lines))


if __name__ == "__main__":
    # T-452: the FRED pulls read FRED_API_KEY from the environment; on the laptop it lives in
    # the repo's .env (the launchd wrapper does not source it). Loaded at the process entry
    # only — never on import, never over a variable already set (core/env.py).
    from core.env import load_local_env
    load_local_env()
    sys.exit(main())
