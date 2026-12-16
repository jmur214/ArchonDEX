"""intelligence/analyst/eval_harness.py
========================================
A/T-293 — the analyst PREDICTION-RESOLUTION harness (Info-Layer Lane 3).

Makes every claim the LLM analyst emits SCOREABLE, versioned, and immutable — the
accuracy record IS the future promotion evidence (G0/G1), so this harness carries
the program's honesty.

Runs daily post-prices: resolves EXPIRED predictions via their machine resolvers
(the `resolver/v1` spec — see the T-293 outbox), appends resolution records to the
APPEND-ONLY `data/intel/analyst_predictions.jsonl` (never rewritten), and maintains
rolling Brier + calibration-by-decile + per-category breakdowns → a
dashboard-consumable summary JSON.

FAIL-CLOSED LAW: an expired prediction whose data source is missing/unsettled
resolves to `resolvable=False` with a reason — it NEVER gets a fabricated outcome
and NEVER enters the Brier/calibration pool. (Kalshi/FOMC sources land with
B/T-290; until then those resolvers return `resolvable=False:source_absent`. The
price resolvers work today off `data/processed/<SYM>_1d.csv`.)

Resolvers are pure functions over injectable lookups (price/kalshi/fomc) so the
verification suite resolves synthetic predictions against fixtures.
"""
from __future__ import annotations

import json
import math
import re
from bisect import bisect_left
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any, Callable, Optional

import numpy as np
import pandas as pd

from core.nyse_calendar import is_session

ROOT = Path(__file__).resolve().parents[2]
# 2026-11-19: the run's files as paths RELATIVE to a state root. The module constants
# below join them onto THIS checkout (the standalone CLI's behaviour, unchanged);
# `run(root=...)` joins them onto the root the daily run was given instead. Before this,
# a daily run rooted anywhere else (a test, a reviewer's simulation, a worktree whose
# data/ is a symlink to the main repo's) wrote its summary into the CHECKOUT's data/ —
# on 2026-11-17 it replaced the main tree's summary with an empty one.
PRED_LOG_REL = Path("data/intel/analyst_predictions.jsonl")
SUMMARY_REL = Path("data/intel/analyst_eval_summary.json")
NOTES_REL = Path("data/intel/analyst_notes")
AGENTIC_NOTES_REL = Path("data/intel/analyst_notes_agentic")
EVENT_LEDGER_REL = Path("data/intel/event_calls.jsonl")
PRED_LOG = ROOT / PRED_LOG_REL
SUMMARY = ROOT / SUMMARY_REL
NOTES_DIR = ROOT / NOTES_REL
PROCESSED = ROOT / "data" / "processed"

RESOLVER_TYPES = {"price_above", "relative_return", "dd_exceeds", "event_occurs"}


def _cohort_for(source: str, note_date: str):
    """T-350 information-set cohort (None when the source declares no boundaries)."""
    try:
        from intelligence.analyst.information_cohorts import cohort_for
        return cohort_for(source, note_date)
    except Exception:              # noqa: BLE001 — labelling must never break the eval
        return None

# ── injectable lookups (defaults hit disk; tests inject fixtures) ──────────────
PriceFn = Callable[[str], Optional[pd.Series]]
EventFn = Callable[[str, str], Optional[str]]   # (source, event_id) -> settled outcome | None


def _disk_price(symbol: str) -> Optional[pd.Series]:
    f = PROCESSED / f"{symbol}_1d.csv"
    if not f.is_file():
        return None
    d = pd.read_csv(f)
    if "Date" not in d.columns or "Close" not in d.columns:
        return None
    s = pd.Series(d["Close"].astype(float).values, index=pd.to_datetime(d["Date"]))
    return s[~s.index.duplicated(keep="last")].sort_index()


ALT_REL = Path("data/macro_data/alt")
KALSHI_SNAP_NAME = "kalshi_kxfed_snapshots.parquet"
FRED_PATH_NAME = "fred_rate_path.parquet"
EIGHTK_PANEL_NAME = "edgar_8k_items.parquet"      # = eightk_feed.FORWARD_PANEL_REL's file
KALSHI_SNAP = ROOT / ALT_REL / KALSHI_SNAP_NAME
FRED_PATH = ROOT / ALT_REL / FRED_PATH_NAME
# Explicit overrides (tests set these). When None the frames are read from disk.
_KALSHI: Optional[pd.DataFrame] = None
_FRED: Optional[pd.DataFrame] = None
# T-412: disk reads are cached per (path, mtime), never as a process-wide singleton. The
# old singleton cached the FIRST frame it read, so a run whose alt-data arrived after an
# earlier read (or a second run in the same process, rooted elsewhere) kept the stale one.
_ALT_CACHE: dict[Path, tuple[int, pd.DataFrame]] = {}


def _read_alt(path: Path) -> Optional[pd.DataFrame]:
    try:
        mtime = path.stat().st_mtime_ns
    except OSError:
        return None                                 # absent → the resolver fails closed
    hit = _ALT_CACHE.get(path)
    if hit is not None and hit[0] == mtime:
        return hit[1]
    df = pd.read_parquet(path)
    _ALT_CACHE[path] = (mtime, df)
    return df


def _kalshi(alt_dir: Optional[Path] = None) -> Optional[pd.DataFrame]:
    """KXFED snapshots (B/T-290). None if absent → fail-closed. ``alt_dir`` is the run's
    alt-data directory (``<root>/data/macro_data/alt``); default = this checkout's."""
    if _KALSHI is not None:
        return _KALSHI
    return _read_alt(Path(alt_dir) / KALSHI_SNAP_NAME if alt_dir is not None else KALSHI_SNAP)


def _fred(alt_dir: Optional[Path] = None) -> Optional[pd.DataFrame]:
    if _FRED is not None:
        return _FRED
    return _read_alt(Path(alt_dir) / FRED_PATH_NAME if alt_dir is not None else FRED_PATH)


def _naive(x) -> pd.Timestamp:
    """Timestamp with tz dropped (Kalshi expiration_time is tz-aware '...Z')."""
    t = pd.Timestamp(x)
    return t.tz_convert(None) if t.tz is not None else t


def _fred_asof(series: str, d: pd.Timestamp,
               alt_dir: Optional[Path] = None) -> Optional[float]:
    """The series' value ON ``d`` — None until the series has actually REACHED ``d``.

    T-412 review (2026-11-24): this used to return the newest value at or before ``d``
    whatever ``d`` was, so a date in the FUTURE got today's value carried forward. A
    December meeting asked about in September "settled" as ``hold``, a December KXFED
    strike settled ``yes``, and a thesis falsifier on either FIRED — permanently, because
    a settled row is never re-resolved. It had never run in the cloud (the data was not
    there), so the early alt-data pull would have switched it on. An event is settled only
    once the series covers the date that decides it."""
    f = _fred(alt_dir)
    if f is None:
        return None
    obs = f[f["series"] == series]
    if obs.empty:
        return None
    dates = pd.to_datetime(obs["observation_date"])
    if dates.max() < pd.Timestamp(d).normalize():
        return None                                  # not reached yet → unsettled, never guessed
    s = obs[dates <= d]
    return float(s.sort_values("observation_date").iloc[-1]["value"]) if len(s) else None


def _disk_event(source: str, event_id: str, alt_dir: Optional[Path] = None) -> Optional[str]:
    """Real settlement (B/T-290). kalshi_settlement: the KXFED strike ticker settles
    via realized FRED DFEDTARU vs the ticker's strike after its expiration.
    fomc_calendar: the meeting's action = sign of the DFEDTARU change across it.
    None (→ fail-closed resolvable=False past by_date) if data absent/unsettled. Never guesses.
    ``alt_dir``: the run's alt-data directory (default: this checkout's)."""
    if source == "kalshi_settlement":
        k = _kalshi(alt_dir)
        if k is None:
            return None
        row = k[k["ticker"] == event_id]
        if not len(row):
            return None
        # The last RECORDED value of each field, not the newest row's: once a market is
        # finalized Kalshi's rows carry a null expiration_time, so reading the newest row
        # left every finalized strike unsettleable (all 22 of Sept/Oct 2026).
        def last(col: str) -> Any:
            v = row[col].dropna() if col in row.columns else pd.Series(dtype=object)
            return v.iloc[-1] if len(v) else None
        exp, strike = last("expiration_time"), last("floor_strike")
        if exp is None or strike is None:
            return None
        realized = _fred_asof("DFEDTARU", _naive(exp), alt_dir)
        if realized is None:                       # FRED not past expiration → unsettled
            return None
        if last("strike_type") == "greater":
            return "yes" if realized > float(strike) else "no"
        return None
    if source == "fomc_calendar":
        d = pd.Timestamp(event_id)
        before = _fred_asof("DFEDTARU", d - pd.Timedelta(days=1), alt_dir)
        after = _fred_asof("DFEDTARU", d + pd.Timedelta(days=7), alt_dir)
        if before is None or after is None:
            return None
        return "cut" if after < before else ("hike" if after > before else "hold")
    return None


def event_fn_for_root(root: Optional[Path | str]) -> EventFn:
    """The settlement lookup reading the RUN's alt-data (``<root>/data/macro_data/alt``),
    which is where the daily run's alt-data pull lands it. Before 2026-11-20 the harness
    read the module checkout's copy whatever root it was given."""
    if root is None:
        return _disk_event
    alt_dir = Path(root) / ALT_REL
    return lambda source, event_id: _disk_event(source, event_id, alt_dir)


# ── the relative_return comparisons ───────────────────────────────────────────
# With d = return(symbol_a) − return(symbol_b) over the window and m = margin_bps / 10,000
# (a SIGNED threshold; 0 when absent):
#     gt   d >  m        gte  d >= m        lt   d <  m        lte  d <= m
#     within   |d| <= m  (a two-sided band, m > 0 required)
#     outside  |d| >  m  (its complement)
# gt and lt are resolver/v1 and unchanged. The other four are T-419's (resolver/v2): the
# event interpreter kept asking for them (lte / within / between in 15 of its first 203
# predictions) and, where it could not, wrote a band ("within ±3 %") onto a one-sided
# resolver — 33 predictions that would have been scored on a claim nobody made. They are
# resolved from the same two price series, so nothing new has to be fetched.
RELATIVE_RETURN_OPS_V1 = ("gt", "lt")
RELATIVE_RETURN_OPS = ("gt", "gte", "lt", "lte", "within", "outside")
RELATIVE_RETURN_BAND_OPS = ("within", "outside")


def is_real_number(x: Any) -> bool:
    """A finite int or float — not a bool, not None, not NaN, not a numeric string."""
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and abs(x) != float("inf")


def _exact(x: Any) -> Fraction:
    """A close or a threshold as the exact decimal it is QUOTED as: 102.0 is 102, 0.1 is
    1/10 (``str`` of a float is the shortest decimal that reads back as that float).

    T-419: why the event desk's record is resolved with these and not with floats. A stock
    that goes 100.00 -> 102.00 against a flat benchmark has moved exactly 200 bps, and
    "within 200 bps" is TRUE. In floats 102.0 / 100.0 - 1 is 0.020000000000000018, which is
    more than 200 / 1e4, so the claim scored FALSE — and `gt 200` scored TRUE. Any move that
    lands exactly on its threshold was decided by the last bit of a division; a 10 % fall
    (100 -> 90) read 9.999999999999998 % and missed "10% or more".

    Used only where ``resolve`` is told ``extended=True`` (a record read from the event
    ledger). The analysts' record is resolved with the float expressions it always was,
    byte for byte: changing them would re-score a record that already exists. A
    `price_above` needs no such care on either path — it compares one close with one level,
    and two floats compare exactly."""
    if not is_real_number(x):
        raise ValueError(f"not a finite number: {x!r}")
    return Fraction(str(x)) if isinstance(x, float) else Fraction(x)


def relative_return_holds(op: str, d: Any, m: Any) -> bool:
    """Does ``d`` (a return difference) satisfy ``op`` against the threshold ``m``? Both
    are floats on the analysts' path and exact ``Fraction``s on the event desk's."""
    if op == "gt":
        return d > m
    if op == "gte":
        return d >= m
    if op == "lt":
        return d < m
    if op == "lte":
        return d <= m
    if op == "within":
        return abs(d) <= m
    if op == "outside":
        return abs(d) > m
    raise ValueError(f"unknown relative_return op {op!r}")


# ── validity: the ONE definition E imports for note-validation ─────────────────
def is_resolvable_spec(r: dict, *, extended: bool = False) -> tuple[bool, str]:
    """True iff `r` is a fully-specified, resolvable-in-principle resolver spec.
    E's note_schema calls this and REJECTS predictions that fail (the design
    pressure that keeps every claim falsifiable).

    ``extended=False`` (the default) is resolver/v1, byte for byte what the analyst notes
    and the thesis desk have always been validated against — their gate does not move.
    ``extended=True`` also admits the four resolver/v2 relative_return ops (see above);
    ``resolve()`` is handed it only for a record read from the event ledger."""
    if not isinstance(r, dict) or r.get("type") not in RESOLVER_TYPES:
        return False, f"type not in {sorted(RESOLVER_TYPES)}"
    t = r["type"]
    try:
        if t == "price_above":
            ok = (isinstance(r.get("symbol"), str) and isinstance(r.get("level"), (int, float))
                  and r.get("direction") in ("above", "below") and _is_date(r.get("by_date"))
                  and r.get("mode", "terminal") in ("terminal", "touch"))
            return (ok, "" if ok else "price_above fields")
        if t == "relative_return":
            ops = RELATIVE_RETURN_OPS if extended else RELATIVE_RETURN_OPS_V1
            ok = (isinstance(r.get("symbol_a"), str) and isinstance(r.get("symbol_b"), str)
                  and _is_date(r.get("end_date")) and r.get("op") in ops
                  and (r.get("start_date") is None or _is_date(r.get("start_date"))))
            if ok and r["op"] not in RELATIVE_RETURN_OPS_V1:
                # The v2 ops are new, so they are strict from the start: the margin is a
                # real number, and a band must state a positive half-width.
                m = r.get("margin_bps", 0)
                ok = is_real_number(m) and (r["op"] not in RELATIVE_RETURN_BAND_OPS
                                            or ("margin_bps" in r and m > 0))
            return (ok, "" if ok else "relative_return fields")
        if t == "dd_exceeds":
            ok = (isinstance(r.get("symbol"), str) and isinstance(r.get("threshold_pct"), (int, float))
                  and r["threshold_pct"] > 0 and _is_date(r.get("start_date")) and _is_date(r.get("end_date")))
            return (ok, "" if ok else "dd_exceeds fields")
        if t == "event_occurs":
            ok = (r.get("source") in ("kalshi_settlement", "fomc_calendar")
                  and isinstance(r.get("event_id"), str) and isinstance(r.get("predicate"), dict)
                  and _is_date(r.get("by_date")))
            return (ok, "" if ok else "event_occurs fields")
    except Exception as e:  # noqa: BLE001
        return False, f"malformed:{type(e).__name__}"
    return False, "unknown"


def _is_date(x: Any) -> bool:
    if not isinstance(x, str):
        return False
    try:
        pd.Timestamp(x)
        return True
    except Exception:
        return False


# ── resolution ────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Resolution:
    resolvable: bool
    outcome: Optional[int]      # 0|1 when resolvable, else None
    resolve_date: str           # the expiry the harness keyed on
    source: str
    detail: str


def _asof(s: pd.Series, d: pd.Timestamp) -> Optional[float]:
    w = s[s.index <= d]
    return float(w.iloc[-1]) if len(w) else None


def _has_thru(s: pd.Series, d: pd.Timestamp) -> bool:
    return len(s) > 0 and s.index.max() >= d


def resolve(resolver: dict, note_date: str, as_of: str,
            price_fn: PriceFn = _disk_price, event_fn: EventFn = _disk_event, *,
            extended: bool = False) -> Optional[Resolution]:
    """Resolve one prediction as-of `as_of`. Returns None if NOT YET EXPIRED (wait);
    a Resolution otherwise (resolvable True with outcome, or False with a reason —
    NEVER a fabricated outcome).

    ``extended`` chooses the vocabulary (see ``is_resolvable_spec``). The default is
    resolver/v1: an analyst note or a thesis falsifier that carries gte / lte / within /
    outside is ``invalid_resolver``, exactly as before those ops existed. ``_run`` passes
    ``extended=True`` only for a record ``_load_event_ledger`` read from the event ledger
    under event_call/v2 — the one desk whose schema defines the four ops."""
    ok, why = is_resolvable_spec(resolver, extended=extended)
    t = resolver.get("type")
    exp = resolver.get("by_date") or resolver.get("end_date") or ""
    if not ok:
        return Resolution(False, None, exp, "validator", f"invalid_resolver:{why}")
    aod, exp_ts = pd.Timestamp(as_of), pd.Timestamp(exp)

    if t == "price_above":
        if aod < exp_ts:
            return None
        s = price_fn(resolver["symbol"])
        if s is None or not _has_thru(s, exp_ts):
            return Resolution(False, None, exp, "price", "source_absent_or_stale")
        lvl, up = resolver["level"], resolver["direction"] == "above"
        if resolver.get("mode", "terminal") == "touch":
            win = s[(s.index > pd.Timestamp(note_date)) & (s.index <= exp_ts)]
            if win.empty:              # no bar in the window is not "never touched"
                return Resolution(False, None, exp, "price", "insufficient_window_data")
            hit = (win >= lvl).any() if up else (win <= lvl).any()
            out = int(bool(hit))
        else:
            close = _asof(s, exp_ts)
            if close is None:          # the symbol's history starts after the expiry
                return Resolution(False, None, exp, "price", "insufficient_window_data")
            out = int(close >= lvl) if up else int(close <= lvl)
        return Resolution(True, out, exp, "price", f"close_asof={_asof(s, exp_ts)}")

    if t in ("relative_return", "dd_exceeds"):
        if aod < exp_ts:
            return None
        if t == "relative_return":
            sa, sb = price_fn(resolver["symbol_a"]), price_fn(resolver["symbol_b"])
            if sa is None or sb is None or not (_has_thru(sa, exp_ts) and _has_thru(sb, exp_ts)):
                return Resolution(False, None, exp, "price", "source_absent_or_stale")
            start = pd.Timestamp(resolver.get("start_date") or note_date)
            px = [_asof(sa, exp_ts), _asof(sa, start), _asof(sb, exp_ts), _asof(sb, start)]
            if any(v is None or not v > 0 for v in px):
                # a spin-off or a new listing: no price on the start date. It used to raise
                # TypeError and take the whole day's eval with it.
                return Resolution(False, None, exp, "price", "insufficient_window_data")
            if extended:
                # The event desk's record: exact arithmetic (see `_exact`).
                if not all(is_real_number(v) for v in px):
                    return Resolution(False, None, exp, "price", "insufficient_window_data")
                a1, a0, b1, b0 = (_exact(v) for v in px)
                d = (a1 / a0 - 1) - (b1 / b0 - 1)
                out = int(relative_return_holds(
                    resolver["op"], d, _exact(resolver.get("margin_bps", 0)) / 10000))
                return Resolution(True, out, exp, "price", f"ra-rb={float(d):.4f}")
            ra, rb = px[0] / px[1] - 1, px[2] / px[3] - 1
            m = resolver.get("margin_bps", 0) / 1e4
            out = int(relative_return_holds(resolver["op"], ra - rb, m))
            return Resolution(True, out, exp, "price", f"ra-rb={ra - rb:.4f}")
        # dd_exceeds
        s = price_fn(resolver["symbol"])
        if s is None or not _has_thru(s, exp_ts):
            return Resolution(False, None, exp, "price", "source_absent_or_stale")
        win = s[(s.index >= pd.Timestamp(resolver["start_date"])) & (s.index <= exp_ts)]
        if len(win) < 2:
            return Resolution(False, None, exp, "price", "insufficient_window_data")
        if extended:
            closes = win.tolist()
            if not all(is_real_number(v) and v > 0 for v in closes):
                return Resolution(False, None, exp, "price", "insufficient_window_data")
            peak, worst = _exact(closes[0]), Fraction(0)
            for close in map(_exact, closes):
                peak = max(peak, close)
                worst = max(worst, 1 - close / peak)
            out = int(worst * 100 >= _exact(resolver["threshold_pct"]))
            return Resolution(True, out, exp, "price", f"maxdd={float(worst * 100):.2f}%")
        dd = float((win / win.cummax() - 1).min()) * -100.0
        return Resolution(True, int(dd >= resolver["threshold_pct"]), exp, "price", f"maxdd={dd:.2f}%")

    if t == "event_occurs":
        settled = event_fn(resolver["source"], resolver["event_id"])
        if settled is None:
            if aod < exp_ts:
                return None                      # not settled yet, still within horizon → wait
            return Resolution(False, None, exp, resolver["source"], "source_absent_or_unsettled")
        pred = resolver["predicate"]
        want = pred.get("settles") or pred.get("action")
        return Resolution(True, int(str(settled) == str(want)), exp, resolver["source"], f"settled={settled}")
    return Resolution(False, None, exp, "validator", "unhandled_type")


def plain_number(x: Any) -> str:
    """A resolver's number in plain decimal digits, EXACTLY the value the harness compares
    against: no rounding and no exponent (100, 35.5, 0.0001, 1000000000). ``f"{x:g}"`` keeps
    six significant digits — it writes 1234.5678 as 1234.57 — so a sentence built with it
    could state a different number from the one that is scored. Raises on anything that is
    not a finite number."""
    if not is_real_number(x):
        raise ValueError(f"not a finite number: {x!r}")
    if isinstance(x, int):
        return str(x)
    s = format(Decimal(repr(x)), "f")      # repr: the shortest text that round-trips x
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def _bps(m: Any) -> str:
    """A signed threshold in basis points: '+50', '-150', '0'."""
    if not is_real_number(m):
        raise ValueError(f"margin_bps is not a finite number: {m!r}")
    return "0" if m == 0 else ("+" if m > 0 else "-") + plain_number(abs(m))


def render_claim(resolver: dict, note_date: Optional[str] = None) -> str:
    """What a resolver SCORES, in words — derived from the resolver alone, in the terms
    ``resolve()`` computes it. T-419: a model's ``statement`` is its own prose and nothing
    checks it against the resolver in full; this text is stored beside it so a reader sees
    the claim that is actually scored. Raises ValueError on a spec ``resolve()`` would not
    score: there is no claim to render, and a made-up one would read like a real one."""
    ok, why = is_resolvable_spec(resolver, extended=True)
    if not ok:
        raise ValueError(f"no claim to render: invalid resolver ({why})")
    t = resolver["type"]
    called = note_date or "the call date"
    if t == "price_above":
        side = "at or above" if resolver["direction"] == "above" else "at or below"
        level, sym, by = plain_number(resolver["level"]), resolver["symbol"], resolver["by_date"]
        if resolver.get("mode", "terminal") == "touch":
            return (f"{sym} closes {side} {level} on at least one session after {called} "
                    f"and on or before {by}")
        return f"{sym} closes {side} {level} on {by} (the last close on or before that date)"
    if t == "relative_return":
        a, b, op = resolver["symbol_a"], resolver["symbol_b"], resolver["op"]
        m = resolver.get("margin_bps", 0)
        how = {"gt": f"greater than {_bps(m)} bps", "gte": f"at least {_bps(m)} bps",
               "lt": f"less than {_bps(m)} bps", "lte": f"at most {_bps(m)} bps",
               "within": f"within ±{plain_number(abs(m))} bps (inclusive)",
               "outside": f"outside ±{plain_number(abs(m))} bps"}[op]
        return (f"{a} return minus {b} return, from the close on or before "
                f"{resolver.get('start_date') or called} to the close on or before "
                f"{resolver['end_date']}, is {how}")
    if t == "dd_exceeds":
        return (f"{resolver['symbol']} closes {plain_number(resolver['threshold_pct'])}% or "
                f"more below its highest close since {resolver['start_date']}, on at least one session "
                f"on or before {resolver['end_date']}")
    pred = resolver["predicate"]
    want = pred.get("settles") or pred.get("action")
    return (f"{resolver['source']} event {resolver['event_id']} settles as {want!r} "
            f"(judged by {resolver['by_date']})")


# ── G1 baselines (amended gate: beat market-implied + persistence per category) ──
def market_implied_prob(resolver: dict, note_date: str,
                        price_fn: Optional[PriceFn] = None,
                        alt_dir: Optional[Path] = None) -> Optional[float]:
    """Market-implied probability at the NOTE's date (PIT).

    - `event_occurs`/kalshi_settlement → the Kalshi yes-mid (the true market price).
    - `price_above` → T-331 item 7: a market-implied estimate so "beats market" is
      ENFORCEABLE OUTSIDE KXFED. We have no option-surface on disk, so the honest
      instrument is the driftless log-normal probability from the symbol's own
      TRAILING realized vol as of the note date — the standard no-forecast market
      prior (a random walk at the market's own current volatility). It is labelled
      what it is: a realized-vol-implied prior, NOT an option-implied one. Beating it
      is a real bar (it embeds no view); claiming it is option-implied would be a lie.
    """
    if resolver.get("type") == "price_above":
        return persistence_prob(resolver, note_date, price_fn or _disk_price)
    if resolver.get("type") != "event_occurs" or resolver.get("source") != "kalshi_settlement":
        return None
    k = _kalshi(alt_dir)
    if k is None:
        return None
    row = k[(k["ticker"] == resolver["event_id"]) & (k["snap_date"].astype(str) == str(note_date))]
    if not len(row):
        return None                                # no PIT snapshot at note date → no baseline
    r = row.iloc[-1]
    yb, ya = r.get("yes_bid"), r.get("yes_ask")
    if pd.notna(yb) and pd.notna(ya):
        return float((float(yb) + float(ya)) / 2)  # yes mid
    lp = r.get("last_price")
    return float(lp) if pd.notna(lp) else None


def persistence_prob(resolver: dict, note_date: str, price_fn: PriceFn = _disk_price) -> Optional[float]:
    """Driftless random-walk P(outcome) for a `price_above` prediction, from the price
    at note_date + trailing-63d vol — a no-skill persistence baseline the model must beat."""
    if resolver.get("type") != "price_above":
        return None
    import math
    from statistics import NormalDist
    s = price_fn(resolver["symbol"])
    if s is None:
        return None
    nd = pd.Timestamp(note_date)
    p0 = _asof(s, nd)
    hist = s[s.index <= nd].pct_change().dropna().tail(63)
    if p0 is None or p0 <= 0 or len(hist) < 20:
        return None
    days = max(1, (pd.Timestamp(resolver["by_date"]) - nd).days)
    sigma = float(hist.std()) * math.sqrt(days)
    if sigma <= 0:
        return None
    z = math.log(resolver["level"] / p0) / sigma
    p_above = 1.0 - NormalDist().cdf(z)
    return p_above if resolver["direction"] == "above" else (1.0 - p_above)


def _baseline(fn: Callable[..., Optional[float]], *args: Any) -> Optional[float]:
    """A baseline that cannot be computed is None (not scored against), never a raise that
    costs the resolution beside it (a level of 0 makes the log in persistence_prob raise)."""
    try:
        return fn(*args)
    except Exception:              # noqa: BLE001
        return None


# ── driver: notes -> resolutions -> append-only log -> summary ─────────────────
def _pred_id(note_id: str, i: int, p: dict) -> str:
    return p.get("prediction_id") or f"{note_id}#{i}"


AGENTIC_NOTES_DIR = ROOT / AGENTIC_NOTES_REL

# T-331 — THE BROKEN CLOCK. This harness globbed `analyst_note_*.json` while
# `intel_pulse.py` writes `note_<date>.json` → the analyst pool was ALWAYS EMPTY
# (event calls were fine; they arrive via the ledger). Nothing had ever been scored:
# G1's ≥150-resolved bar could not accrue and the T-323 A/B could never populate.
# Fix = glob what the pulse actually writes (BOTH patterns, so any pre-existing or
# externally-archived file is picked up too) AND project the note's real fields —
# a note carries `as_of` + a nested `provenance`, NOT note_date/note_id/model_id, so
# fixing only the glob would still have produced unresolvable rows.
# T-348: these patterns are no longer spelled here. They come from the ONE declaration
# the pulse writes through and the census reads through — this harness was the FIRST
# instance of the drift (T-331), so it is the last place that should keep its own copy.
try:
    from paper_trader.artifact_paths import ANALYST_NOTE as _AN
    NOTE_GLOBS = _AN.globs()
except Exception:                      # off-tree: keep the harness runnable standalone
    NOTE_GLOBS = ("note_*.json", "analyst_note_*.json")

# WHICH RECORDS MAY USE THE resolver/v2 OPS (T-419). The four new relative_return ops are
# the event desk's: its schema (event_call/v2) defines them and ties the statement to the
# resolver. Nothing does that for an analyst note, so on an analyst's record they must stay
# what they were before the ops existed — `invalid_resolver`, never a score. The vocabulary
# is therefore decided by WHERE a record was read from, not by anything the record says:
# `_load_event_ledger` sets this key (True only under a schema listed below) and
# `_project_note` — every analyst note, live or backfilled — sets it False, over whatever
# the note's own JSON carries. A note that dresses as an event call gains nothing.
_LEDGER_V2 = "_event_ledger_v2"
V2_OPS_EVENT_SCHEMAS = ("event_call/v2",)


def _project_note(raw: dict, path: Optional[Path] = None, source: str = "analyst_constrained") -> dict:
    """Project an analyst_note/v1 into the note shape run() consumes — the same
    projection `event_service._to_ledger_record` already does correctly for events."""
    prov = raw.get("provenance") or {}
    as_of = raw.get("as_of") or raw.get("note_date") or ""
    note_id = raw.get("note_id") or (f"{source}:{as_of}" if as_of else (path.stem if path else "?"))
    return {**raw,
            "note_id": note_id,
            "note_date": as_of,
            "model_id": raw.get("model_id") or prov.get("model_id_served")
                        or prov.get("model_id_requested", ""),
            "prompt_version": raw.get("prompt_version") or prov.get("prompt_version", ""),
            "source": raw.get("source") or source,
            # An analyst note is resolver/v1 whatever its own text says (see _LEDGER_V2).
            _LEDGER_V2: False}


def _load_notes(notes_dir: Path, source: str = "analyst_constrained") -> list[dict]:
    """Load + project every note the pulse wrote. Deduped by resolved path so a dir
    matching both globs never double-counts."""
    out: list[dict] = []
    if not notes_dir.is_dir():
        return out
    seen: set[Path] = set()
    for pat in NOTE_GLOBS:
        for f in sorted(notes_dir.rglob(pat)):
            if f in seen:
                continue
            seen.add(f)
            try:
                out.append(_project_note(json.loads(f.read_text()), f, source))
            except Exception:
                continue
    return out


def _load_raw_backfill(raw_dir: Path, seen_dates: Optional[set] = None) -> list[dict]:
    """T-331 item 4 — BACKFILL from the raw-note archive.

    Raw notes are archived PRE-validation (analyst_service writes them before the
    schema gate), so the history lost to the broken glob is recoverable. We accept a
    raw note ONLY if it parses AND carries an `as_of` + a `predictions` array with
    resolver blocks — a raw note that never validated is NOT resurrected into the
    scored pool (fail-closed: an unvalidated note is not evidence). Dates already
    present from the live dirs are skipped, so backfill can never double-count."""
    out: list[dict] = []
    if not raw_dir or not Path(raw_dir).is_dir():
        return out
    seen = seen_dates or set()
    for f in sorted(Path(raw_dir).rglob("*.json")):
        try:
            raw = json.loads(f.read_text())
        except Exception:
            continue
        if not isinstance(raw, dict):
            continue
        as_of = raw.get("as_of") or raw.get("note_date")
        preds = raw.get("predictions")
        if not as_of or as_of in seen or not isinstance(preds, list) or not preds:
            continue
        if not all(isinstance(p, dict) and isinstance(p.get("resolver"), dict) for p in preds):
            continue                       # unvalidated/malformed → not evidence
        src = "analyst_agentic" if "agentic" in str(f).lower() else "analyst_constrained"
        rec = _project_note(raw, f, src)
        rec["backfilled"] = True           # provenance: this row came from the archive
        out.append(rec)
    return out


# The two analyst arms whose predictions feed back into an analyst's own input.
ANALYST_SOURCES = ("analyst_constrained", "analyst_agentic")


def is_analyst_row(rec: dict) -> bool:
    """True for a prediction-log row an ANALYST wrote (either arm); False for the event
    interpreter's. The log holds both. A row with no ``source`` predates source tagging and
    is an analyst's unless its note id says it came from an event call."""
    src = rec.get("source")
    if src:
        return src in ANALYST_SOURCES
    return not str(rec.get("note_id", "")).startswith("eventcall:")


# ── T-436: a forecast that can never settle is closed, once ──────────────────────
# An unresolvable prediction is retried on every run, because "no data today" is not a
# verdict (T-349). Two kinds can never settle, and each is told by EVIDENCE WE HOLD, never
# by how often it has failed:
#   void:delisted       a leg's shares are gone: the filer's own 8-K, filed on or before the
#                       prediction's resolve date, reports 3.01 together with 2.01 or 5.01
#                       (``eightk_feed.delisted_by``, the event desk's own rule);
#   void:not_a_symbol   a leg is not a US equity symbol at all ("NVIDIA", a six-letter
#                       company name where NVDA belongs), by the price source's own rule
#                       (``report_prices.broker_symbol``: it can never be asked for).
# The closing row is appended like any other: ``resolvable`` false, no outcome, the detail
# above, and ``void_evidence`` naming the filing or the symbol. It is never retried and
# never scored. The rows of its earlier tries stay where they are.
#
# PRICES COME FIRST: only a prediction the prices could NOT settle is looked at here. A
# holding-company reorganisation files the same items while its ticker trades on, and a
# forecast on it settles as it always did.
VOID_PREFIX = "void:"
VOID_DELISTED = VOID_PREFIX + "delisted"
VOID_NOT_A_SYMBOL = VOID_PREFIX + "not_a_symbol"
# The evidence is contradicted by a close this many calendar days after the filing: the
# symbol still trades and the missing bar is the price source's, so the prediction waits.
# (A few days, not zero: one stray print after the last session must not keep it open.)
STILL_TRADING_DAYS = 5

try:
    from paper_trader.report_prices import broker_symbol as _broker_symbol
except Exception:                      # off-tree: no symbol rule, so no such void
    _broker_symbol = None


def is_void(rec: dict) -> bool:
    """True for the row that CLOSED a prediction as unsettleable (T-436)."""
    return str(rec.get("resolve_detail") or "").startswith(VOID_PREFIX)


def is_closed(rec: dict) -> bool:
    """True for a row after which its prediction is never looked at again: settled, or void."""
    return bool(rec.get("resolvable")) or is_void(rec)


def _load_delistings(alt_dir: Optional[Path]) -> tuple[dict, str]:
    """``(delistings by symbol, the panel's state)`` from the run's 8-K panel. Without a
    readable panel nothing is closed as delisted and every forecast is retried as before;
    the state goes into the summary, so a day with no evidence to look at says so."""
    path = (alt_dir if alt_dir is not None else ROOT / ALT_REL) / EIGHTK_PANEL_NAME
    if not path.is_file():
        return {}, "absent"
    try:
        # imported here: the event_call package imports this module
        from intelligence.event_call.eightk_feed import load_delistings
        return load_delistings(path), "ok"
    except Exception as exc:       # noqa: BLE001 — no evidence, and it says why
        return {}, f"unreadable ({type(exc).__name__})"


def _void(spec: dict, res: Resolution, as_of: str, price_fn: PriceFn,
          delistings: dict) -> Optional[tuple[Resolution, str]]:
    """``(closing resolution, evidence)`` when ``res`` — a price claim that did not settle —
    can never settle (see the note above); None when it must be retried."""
    if res.resolvable or res.source != "price":
        return None
    expiry, legs = _expiry(spec), _price_symbols(spec)
    series = {sym: price_fn(sym) for sym in legs}
    if _broker_symbol is not None:
        bad = [sym for sym in legs if series[sym] is None and _broker_symbol(sym) is None]
        if bad:
            return (Resolution(False, None, res.resolve_date, "price", VOID_NOT_A_SYMBOL),
                    f"{', '.join(bad)}: not a US equity symbol")
    if not delistings or pd.Timestamp(expiry) > last_completed_session(as_of):
        return None                # its own last bar does not exist yet: judged next run
    from intelligence.event_call.eightk_feed import delisted_by
    evidence = []
    for sym, s in series.items():
        last = s.index.max() if s is not None and len(s) else None
        if last is not None and last >= pd.Timestamp(expiry):
            continue               # this leg has its price
        gone = delisted_by(delistings, sym, expiry)
        if gone is None or (last is not None and last > pd.Timestamp(gone.filing_date)
                            + pd.Timedelta(days=STILL_TRADING_DAYS)):
            return None            # a missing price no filing explains: retried
        evidence.append(str(gone))
    if not evidence:
        return None
    return (Resolution(False, None, res.resolve_date, "edgar_8k", VOID_DELISTED),
            "; ".join(evidence))


def _load_log(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return [json.loads(ln) for ln in path.read_text().splitlines() if ln.strip()]


EVENT_LEDGER = ROOT / EVENT_LEDGER_REL


def _load_event_ledger(path: Path) -> list[dict]:
    """D's event-call ledger (T-304, event_call/v1). VERIFIED against the merged
    `event_service._to_ledger_record`: records are ALREADY note-shaped
    (note_id / note_date / model_id / prompt_version / predictions[resolver/v1]) →
    CONSUMED UNCHANGED, zero harness or ledger change (claim holds, no drift). We only
    tag each prediction's `category` with `event:<event_type>` (from the `event_call`
    block that rides alongside) so the summary segments per event type, as D intended.

    T-419: a record written under event_call/v2 may carry the four resolver/v2 ops, and is
    marked so here (``_LEDGER_V2``) — the only place the mark is ever set True."""
    out = []
    for rec in _load_log(path):
        block = rec.get("event_call") if isinstance(rec.get("event_call"), dict) else {}
        et = block.get("event_type")
        if et:
            for p in rec.get("predictions", []):
                if isinstance(p, dict):
                    p.setdefault("category", f"event:{et}")
        rec[_LEDGER_V2] = block.get("schema_version") in V2_OPS_EVENT_SCHEMAS
        out.append(rec)
    return out


def _under_root(explicit: Optional[Path | str], root: Optional[Path | str], rel: Path,
                checkout_default: Path) -> Path:
    """An explicitly passed path wins; else `rel` under the run's state root; else this
    checkout's own location (the standalone CLI)."""
    if explicit is not None:
        return Path(explicit)
    return Path(root) / rel if root is not None else checkout_default


SUMMARY_OK, SUMMARY_FAILED = "ok", "failed"

# T-426: which scoring method wrote a summary. Before it, the recalibration history was
# every prediction RESOLVED before this one in resolve-date order (look-ahead: a 30-day
# prediction was mapped with outcomes that resolved after its note was written) and the
# bootstrap treated each prediction as independent (same-date claims are not). A summary
# without this field was written by that older method; its `recalibrated` block and every
# `diff_ci_low` read optimistic and are not comparable with one that carries it.
#   t426/v1  point-in-time recalibration; a note-date cluster bootstrap with L ~ K^(1/3).
#   t426/v2  the bound only where K >= 8 x L, L = max(longest horizon, K^(1/3)) (the
#            director's pre-registered rule; see `_note_date_bound`); a G1 block with rows
#            left out for their dates is `degraded` and clears nothing.
# NOT bumped for T-436 (void rows): the version says which SCORING wrote a summary, and a
# void row has no outcome, so it enters no scored pool. The same log gives the same scored
# numbers on either side of it; only `n_void`, `void_reasons` and `delisting_evidence` are new.
EVAL_METHOD_VERSION = "t426/v2"


def summary_failure(summ: Any) -> Optional[str]:
    """Why a summary must NOT be read as a result, or None when it is one. A summary is a
    failure when it says so (``status: failed`` / ``degraded``) or is not a summary at all.
    Every reader of the file asks this first: a failed run's summary carries no metrics, and
    an older summary's numbers are not today's."""
    if not isinstance(summ, dict):
        return "the summary is not a JSON object"
    if summ.get("status") == SUMMARY_FAILED or summ.get("degraded"):
        return (f"the eval step FAILED on {summ.get('as_of')} "
                f"({summ.get('error') or 'no error recorded'}); it holds no metrics")
    return None


G1_LOG_READS = ("vs_base_rate", "vs_market_implied", "vs_persistence")


def g1_log_flags(summ: Any) -> str:
    """What the daily EVAL log line must add about the summary's G1 block (T-426 round 3):
    `` DEGRADED(n_excluded=<n>)`` when rows were left out for their dates, and
    `` no-bound: <ci_none_reason> [<read>]`` for each raw read that has no bound. Empty
    when there is nothing to say. A print aid: it never raises, whatever it is handed."""
    try:
        g1 = summ.get("g1_skill") if isinstance(summ, dict) else None
        if not isinstance(g1, dict):
            return ""
        out = ""
        if g1.get("degraded"):
            out += f" DEGRADED(n_excluded={g1.get('n_excluded_bad_date')})"
        for read in G1_LOG_READS:
            skill = g1.get(read)
            if isinstance(skill, dict) and skill.get("ci_none_reason"):
                out += f" no-bound: {skill['ci_none_reason']} [{read}]"
        return out
    except Exception:                                   # noqa: BLE001 — a log line, never fatal
        return " G1-FLAGS-UNREADABLE"


def _write_failed_summary(summary: Path, as_of: str, exc: BaseException) -> None:
    """Replace the summary with one that says the run failed. Best effort: this is called
    while an exception is already on its way out and must never hide it.

    T-419: before this, a run that raised left the PREVIOUS summary in place — and the
    durable push re-uploaded it every day with a fresh timestamp. The cloud's read "as_of
    2026-09-03, 0 of 59 resolvable" for twelve weeks while the eval raised on every run that
    reached it. A failed summary names the date, the error class and the last date a real
    one was written, and carries NO metric."""
    try:
        try:
            prev = json.loads(summary.read_text())
        except Exception:                               # noqa: BLE001 — absent or unreadable
            prev = {}
        prev = prev if isinstance(prev, dict) else {}
        last_ok = (prev.get("last_ok_as_of") if summary_failure(prev)
                   else prev.get("as_of"))
        summary.parent.mkdir(parents=True, exist_ok=True)
        summary.write_text(json.dumps({
            "as_of": as_of, "status": SUMMARY_FAILED, "degraded": True,
            "error": type(exc).__name__, "error_detail": str(exc)[:200],
            "last_ok_as_of": last_ok, "eval_method_version": EVAL_METHOD_VERSION,
            "note": ("the eval step raised on this date and computed nothing; this file "
                     "carries no metric. Rows already resolved are in the prediction log."),
        }, indent=2))
    except Exception:                                   # noqa: BLE001 — never mask `exc`
        pass


def run(as_of: str, notes: Optional[list[dict]] = None, *, price_fn: PriceFn = _disk_price,
        event_fn: EventFn = _disk_event, root: Optional[Path | str] = None,
        pred_log: Optional[Path] = None, summary: Optional[Path] = None,
        notes_dir: Optional[Path] = None, event_ledger: Optional[Path] = None,
        agentic_notes_dir: Optional[Path] = None,
        backfill_raw_dir: Optional[Path] = None,
        directional: Optional[dict] = None) -> dict:
    """Resolve every EXPIRED, not-yet-logged prediction as-of `as_of`; append records
    (idempotent — a prediction_id already in the log is never re-resolved); rewrite
    the summary. Returns the summary dict. Consumes BOTH the analyst notes and D's
    event-call ledger (note-shaped → unchanged). `directional` (the
    LLM-shadow-book twin comparison — Δwealth vs the 60/40 twin) rides into the summary
    so the dashboard has the FULL G1 picture (prediction skill + directional) in one JSON.

    `root` is the run's STATE root: the prediction log and summary are written, and the
    notes and the event ledger are read, under it (the same `data/intel/...` layout
    `paper_trader/cloud_state.py` syncs). An explicit path argument still wins. With
    neither, the paths are this checkout's (the module constants).

    T-412: the Kalshi/FRED settlement data is read under ``root`` too (when ``event_fn`` is
    the default) — the run's alt-data pull lands it there, and the harness used to read
    the checkout's copy, which in a fresh cloud container did not exist when it ran.

    T-419: if anything here RAISES, the summary is first rewritten as a failed one
    (``status: failed``, the error class, no metrics) and the exception then propagates
    as before — the caller still sees the failure, and the file no longer shows an older
    run's numbers. A summary that was written normally carries ``status: ok``.

    T-426: both kinds of summary carry ``eval_method_version`` (EVAL_METHOD_VERSION): the
    G1 recalibration is point-in-time and its bound is clustered by note date from that
    version on. A summary without the field was scored by the older method."""
    summary_path = _under_root(summary, root, SUMMARY_REL, SUMMARY)
    try:
        return _run(as_of, notes, price_fn=price_fn, event_fn=event_fn, root=root,
                    pred_log=pred_log, summary=summary, notes_dir=notes_dir,
                    event_ledger=event_ledger, agentic_notes_dir=agentic_notes_dir,
                    backfill_raw_dir=backfill_raw_dir, directional=directional)
    except Exception as exc:
        _write_failed_summary(summary_path, as_of, exc)
        raise


def _run(as_of: str, notes: Optional[list[dict]] = None, *, price_fn: PriceFn = _disk_price,
         event_fn: EventFn = _disk_event, root: Optional[Path | str] = None,
         pred_log: Optional[Path] = None, summary: Optional[Path] = None,
         notes_dir: Optional[Path] = None, event_ledger: Optional[Path] = None,
         agentic_notes_dir: Optional[Path] = None,
         backfill_raw_dir: Optional[Path] = None,
         directional: Optional[dict] = None) -> dict:
    """The body of ``run`` (see there)."""
    alt_dir = Path(root) / ALT_REL if root is not None else None
    if event_fn is _disk_event and root is not None:
        event_fn = event_fn_for_root(root)
    pred_log = _under_root(pred_log, root, PRED_LOG_REL, PRED_LOG)
    summary = _under_root(summary, root, SUMMARY_REL, SUMMARY)
    notes_dir = _under_root(notes_dir, root, NOTES_REL, NOTES_DIR)
    agentic_notes_dir = _under_root(agentic_notes_dir, root, AGENTIC_NOTES_REL,
                                    AGENTIC_NOTES_DIR)
    event_ledger = _under_root(event_ledger, root, EVENT_LEDGER_REL, EVENT_LEDGER)
    if notes is None:
        # T-331: BOTH analyst dirs (the A/B needs the agentic arm) + the event ledger.
        # Each note is source-tagged so fleet_scoring can segment constrained vs agentic.
        notes = (_load_notes(notes_dir, "analyst_constrained")
                 + _load_notes(agentic_notes_dir, "analyst_agentic")
                 + _load_event_ledger(event_ledger))
        if backfill_raw_dir is not None:
            notes += _load_raw_backfill(backfill_raw_dir, seen_dates={
                n.get("note_date") for n in notes})
    # T-349: idempotency applies to SETTLED rows only. A `resolvable: false` row is a
    # FAIL-CLOSED "could not settle yet" (missing/stale source), NOT a verdict — and
    # treating it as terminal killed the entire record: a prediction expiring ON a pulse
    # day sees prices causally trimmed to `< today`, fails `_has_thru`, is logged
    # unresolvable, and was then NEVER RETRIED. 55/57 rows sat permanently dead this way
    # while every one of them resolves cleanly against live prices. Settled rows are
    # still never re-resolved, so the log stays idempotent where it matters.
    # T-436: a VOID row is the other terminal one — the prediction can never settle.
    _prior = _load_log(pred_log)
    logged = {r["prediction_id"] for r in _prior if is_closed(r)}
    _retryable = {r["prediction_id"] for r in _prior if not r.get("resolvable")}
    delistings, panel_state = _load_delistings(alt_dir)
    new_records = []
    for note in notes:
        nid = note.get("note_id") or note.get("note_date", "?")
        for i, p in enumerate(note.get("predictions", [])):
            if not isinstance(p, dict):
                continue
            pid = _pred_id(nid, i, p)
            if pid in logged:
                continue                    # idempotent: a CLOSED row is never re-resolved
            spec = p.get("resolver") if isinstance(p.get("resolver"), dict) else {}
            # Every prediction is logged on its OWN date, never before. The price types
            # already waited; an event that settles early used to be logged early. Now
            # that the settlement data is really there, that would put the row into the
            # log — and so into the analyst bundle account 3 trades on
            # (context_builder's open_predictions) — days sooner than it ever was.
            if _expiry(spec) > str(as_of)[:10]:
                continue
            # One bad prediction must not cost the rest: before this guard a single
            # raising resolver left the whole day's log and summary unwritten, every day.
            evidence = None
            try:
                res = resolve(spec, note.get("note_date", ""), as_of, price_fn, event_fn,
                              extended=note.get(_LEDGER_V2) is True)
                void = (None if res is None
                        else _void(spec, res, as_of, price_fn, delistings))
                if void is not None:
                    res, evidence = void
            except Exception as exc:              # noqa: BLE001 — recorded, never fabricated
                res = Resolution(False, None, _expiry(spec), "resolver",
                                 f"error:{type(exc).__name__}")
            if res is None:
                continue                          # not yet expired — resolve on a later run
            rec = {
                "prediction_id": pid, "note_id": nid, "note_date": note.get("note_date", ""),
                "retry_of_unresolvable": pid in _retryable,   # T-349: visible, not silent
                # T-350: the INFORMATION SET this row was produced under. Not always a
                # prompt bump — the agentic arm was price-blind while its prompt_version
                # never changed, so by_prompt_version cannot see that boundary.
                "information_cohort": _cohort_for(
                    note.get("source") or "analyst_constrained", note.get("note_date", "")),
                # T-331: fleet source tag (constrained / agentic / event) — the T-323
                # A/B segments on this; `backfilled` marks archive-recovered rows.
                "source": note.get("source") or ("event_interpreter"
                                                 if str(nid).startswith("eventcall:") else
                                                 "analyst_constrained"),
                "backfilled": bool(note.get("backfilled")),
                "model_id": note.get("model_id", ""), "prompt_version": note.get("prompt_version", ""),
                "category": p.get("category") or spec.get("type"),
                "statement": p.get("statement", ""), "probability": p.get("probability"),
                "resolver": spec, "resolve_date": res.resolve_date, "resolved_at": as_of,
                "outcome": res.outcome, "resolvable": res.resolvable,
                "resolve_source": res.source, "resolve_detail": res.detail,
                "baseline_implied": _baseline(
                    market_implied_prob, spec, note.get("note_date", ""), price_fn, alt_dir),
                "baseline_persistence": _baseline(
                    persistence_prob, spec, note.get("note_date", ""), price_fn),
            }
            if evidence is not None:
                rec["void_evidence"] = evidence       # T-436: on a void row only
            new_records.append(rec)
            logged.add(pid)
    if new_records:
        pred_log.parent.mkdir(parents=True, exist_ok=True)
        with pred_log.open("a") as fh:            # APPEND-ONLY, never rewritten
            for r in new_records:
                fh.write(json.dumps(r) + "\n")
    summ = summarize(_load_log(pred_log))
    summ["as_of"] = as_of
    summ["status"] = SUMMARY_OK
    summ["eval_method_version"] = EVAL_METHOD_VERSION      # T-426: which scoring wrote this
    # T-436: what a void could be based on today ("absent"/"unreadable": nothing was)
    summ["delisting_evidence"] = {"edgar_8k_panel": panel_state,
                                  "symbols": sorted(delistings)}
    # T-348: make a VOIDED/missing note VISIBLE. A note that was never written leaves
    # no trace in the prediction log — the harness just sees fewer rows. This reports
    # note-days present vs business days expected, per source, and names the gaps.
    summ["note_coverage"] = note_coverage(notes, as_of)
    if directional is not None:
        summ["directional_twin"] = directional     # shadow-book Δwealth vs 60/40 twin (G1 directional leg)
    summary.parent.mkdir(parents=True, exist_ok=True)
    summary.write_text(json.dumps(summ, indent=2))
    return summ


# ── scoring ───────────────────────────────────────────────────────────────────
def _brier(recs: list[dict]) -> Optional[float]:
    scored = [(r["probability"], r["outcome"]) for r in recs
              if r.get("resolvable") and r.get("probability") is not None and r.get("outcome") is not None]
    if not scored:
        return None
    return round(sum((p - o) ** 2 for p, o in scored) / len(scored), 6)


def _calibration_deciles(recs: list[dict]) -> list[dict]:
    out = []
    for lo in [i / 10 for i in range(10)]:
        hi = lo + 0.1
        b = [(r["probability"], r["outcome"]) for r in recs
             if r.get("resolvable") and r.get("probability") is not None
             and (lo <= r["probability"] < hi or (hi == 1.0 and r["probability"] == 1.0))]
        if b:
            out.append({"bin": f"[{lo:.1f},{hi:.1f})", "n": len(b),
                        "mean_pred": round(sum(p for p, _ in b) / len(b), 4),
                        "mean_obs": round(sum(o for _, o in b) / len(b), 4)})
    return out


import random as _random

# No recalibration until a prediction has at least this many predictions RESOLVED STRICTLY
# BEFORE its note date (T-426; the value is unchanged). Below it the raw probability stands.
MIN_RECAL_HISTORY = 30

# ── T-426: the dates a G1 row is placed by ────────────────────────────────────────
# 'YYYY-MM-DD', optionally followed by a clock time after 'T' or a space (HH:MM, optional
# seconds, fraction and zone). Anything else is unparseable: pd.Timestamp would read
# "2026" as 1 January, a plausible wrong day.
_ISO_DAY = re.compile(r"(\d{4}-\d{2}-\d{2})"
                      r"(?:[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?)?")
G1_DATE_FIELDS = ("note_date", "resolve_date")


def _iso_day(x: Any) -> Optional[date]:
    """The calendar day an ISO date string names, or None when it names none."""
    m = _ISO_DAY.fullmatch(x) if isinstance(x, str) else None
    if m is None:
        return None
    try:
        return date.fromisoformat(m.group(1))
    except ValueError:                               # 2026-02-30
        return None


def _date_problem(r: dict) -> Optional[str]:
    """Why a row cannot be placed in time — ``'<field>_missing'`` or
    ``'<field>_unparseable'`` for the first bad one of note_date / resolve_date — or None.
    A row that cannot be placed has no knowable recalibration history and no bootstrap
    cluster, so it is never given either (see ``_g1_pool``)."""
    for field in G1_DATE_FIELDS:
        v = r.get(field)
        if v is None or (isinstance(v, str) and not v.strip()):
            return f"{field}_missing"
        if _iso_day(v) is None:
            return f"{field}_unparseable"
    return None


def _days(r: dict) -> tuple[date, date]:
    """(note day, resolve day) of a G1 row. RAISES on a row that cannot be placed: a
    caller that reaches here with one has skipped ``_g1_pool``, and giving such a row a
    history (or a cluster) it cannot be shown to have had is not an option."""
    why = _date_problem(r)
    if why is not None:
        raise ValueError(f"G1 row {r.get('prediction_id')!r}: {why} "
                         f"(note_date={r.get('note_date')!r}, "
                         f"resolve_date={r.get('resolve_date')!r})")
    return _iso_day(r["note_date"]), _iso_day(r["resolve_date"])    # type: ignore[return-value]


def _g1_pool(recs: list[dict]) -> tuple[list[dict], dict[str, int]]:
    """The G1 scoring pool and what was kept out of it for its dates.

    The pool: resolvable rows with a probability and an outcome, whose note_date and
    resolve_date are both ISO days, in NOTE-DATE order (then resolve date, then id) — the
    order of the bootstrap's clusters. Returns ``(pool, excluded)``, where ``excluded``
    counts, by reason (see ``_date_problem``), the otherwise-scoreable rows left OUT
    because they cannot be placed in time. ``_g1_block`` reports that count in every
    block; a row is never scored as if its dates were known."""
    pool: list[dict] = []
    excluded: dict[str, int] = {}
    for r in recs:
        if not (r.get("resolvable") and r.get("probability") is not None
                and r.get("outcome") is not None):
            continue
        why = _date_problem(r)
        if why is not None:
            excluded[why] = excluded.get(why, 0) + 1
            continue
        pool.append(r)
    pool.sort(key=lambda r: (*_days(r), str(r.get("prediction_id") or "")))
    return pool, dict(sorted(excluded.items()))


def _order(recs: list[dict]) -> list[dict]:
    """The G1 pool (``_g1_pool``) without the exclusion counts: resolvable rows placeable
    in time, in note-date order. A row with a missing or unparseable date is LEFT OUT —
    ``_g1_block`` counts it; callers that need the count use ``_g1_pool``."""
    return _g1_pool(recs)[0]


def _block_boot_ci_low(d: list[float], seed: int = 0, n_iter: int = 1000) -> float:
    """Circular moving-block bootstrap (Politis-Romano) ci_low of the MEAN of a serial
    series `d`. Block length round(n ** (1/3)) — a heuristic, not a data-driven choice
    (this repo has no Politis-White selector), and its coverage is not measured.

    Each element is ONE observation in serial order. Do not use it for forecasts that
    share a date: several claims from one note are correlated, and this bound comes out
    too narrow for them — the G1 differential uses ``_cluster_block_boot_ci_low``
    (T-426). Unchanged for its other callers: fleet_scoring (daily excess returns, and
    paired per-question differentials, which share dates too — outside T-426's scope)
    and the T-339 scripts."""
    n = len(d)
    L = max(1, round(n ** (1.0 / 3.0)))
    rng = _random.Random(seed)
    nb = -(-n // L)                              # ceil(n/L) blocks
    means = []
    for _ in range(n_iter):
        idx: list[int] = []
        for _ in range(nb):
            st = rng.randrange(0, n)
            idx.extend((st + k) % n for k in range(L))
        idx = idx[:n]
        means.append(sum(d[j] for j in idx) / n)
    means.sort()
    return means[int(0.025 * len(means))]


def _cluster_block_boot_ci_low(d: list[float], clusters: list[Any], seed: int = 0,
                               n_iter: int = 1000,
                               block: Optional[int] = None) -> Optional[float]:
    """T-426: the 2.5 % bound of the MEAN of ``d`` under a cluster-aware circular
    moving-block bootstrap. ``clusters[i]`` is the cluster of ``d[i]`` — for the G1
    differential, the prediction's note day. This is the RESAMPLER only; the G1 and fleet
    code reach it through ``_note_date_bound``, which decides whether a bound may be
    computed at all and with what block length.

    The unit resampled is the CLUSTER, not the prediction. Clusters are taken in sorted
    (note-date) order; each draw takes ceil(K / L) circular blocks of L consecutive
    clusters for K clusters, truncated to K clusters, and its mean is (sum of the diffs in
    the drawn clusters) / (number of predictions in them). L is ``block`` when given, else
    max(1, round(K ** (1/3))) — a heuristic. Seeded (``random.Random(seed)``) and ``n_iter``
    draws, so the same input gives the same bound. The bound is the draw at index
    int(0.025 * n_iter) of the sorted means, the same quantile rule as ``_block_boot_ci_low``.

    Returns None with fewer than two clusters: one date carries no between-date variation,
    and the one-cluster "bound" would be the point estimate itself — a flattering number,
    not an interval. A non-finite diff RAISES."""
    if len(d) != len(clusters):
        raise ValueError(f"cluster bootstrap: {len(d)} value(s) for {len(clusters)} cluster key(s)")
    vals = [float(v) for v in d]
    if not all(np.isfinite(v) for v in vals):
        raise ValueError("cluster bootstrap: a non-finite value in the series")
    members: dict[Any, list[float]] = {}
    for v, c in zip(vals, clusters):
        members.setdefault(c, []).append(v)
    keys = sorted(members)
    k_clusters = len(keys)
    if k_clusters < 2:
        return None
    sums = [math.fsum(members[c]) for c in keys]
    counts = [len(members[c]) for c in keys]
    L = max(1, round(k_clusters ** (1.0 / 3.0))) if block is None else int(block)
    if not 1 <= L <= k_clusters:
        raise ValueError(f"cluster bootstrap: block length {L} for {k_clusters} clusters")
    nb = -(-k_clusters // L)                     # ceil(K/L) blocks
    rng = _random.Random(seed)
    means = []
    for _ in range(n_iter):
        idx: list[int] = []
        for _ in range(nb):
            st = rng.randrange(0, k_clusters)
            idx.extend((st + j) % k_clusters for j in range(L))
        idx = idx[:k_clusters]
        means.append(math.fsum(sums[j] for j in idx) / sum(counts[j] for j in idx))
    means.sort()
    return means[int(0.025 * len(means))]


# ── T-426 v2: when a note-date bound may be computed at all ─────────────────────────
# PRE-REGISTERED by the director (2026-12-01, T-426 round 2), not fitted to any data. A
# reviewer's simulation with 87 note dates, horizons drawn from the real log and outcomes
# driven by factors shared across overlapping windows found the v1 bound (L ~ K^(1/3))
# cleared a true-zero differential 11-23 % of the time against a nominal 2.5 %: a 4-week
# claim written on Monday and one written on Tuesday are scored on almost the same prices,
# so neighbouring note dates are not independent windows (on the real log, 155 of 333
# rows resolve on 4 month-ends; the per-date differential's lag-1 autocorrelation is 0.60).
# The rule: L = max(round(K^(1/3)), H), H = the longest horizon in business days, counted
# as that many note dates; and no bound unless K >= CI_MIN_WINDOWS x L, so the resample
# always holds at least that many non-overlapping blocks.
CI_MIN_WINDOWS = 8


def _horizon_bdays(note_day: date, resolve_day: date) -> int:
    """Business days (Monday to Friday; NYSE holidays are NOT removed, which can only make
    the count larger) from the note day to the resolve day, as a magnitude: a row dated
    after its own resolution has a window too."""
    return abs(int(np.busday_count(np.datetime64(note_day, "D"), np.datetime64(resolve_day, "D"))))


@dataclass(frozen=True)
class NoteDateBound:
    """A note-date bound and how it was reached. ``ci_low`` is None exactly when
    ``none_reason`` says why."""
    ci_low: Optional[float]
    none_reason: Optional[str]
    n_clusters: int
    max_horizon_bdays: int
    block_len: Optional[int]


def _note_date_bound(d: list[float], note_days: list[date], resolve_days: list[date], *,
                     seed: int = 0, n_iter: int = 1000) -> NoteDateBound:
    """The ONE gate and resampler for a forecast differential's 2.5 % bound (T-426 v2):
    ``eval_harness._brier_skill`` and ``fleet_scoring._paired_brier_diff`` both call it.

    K = the distinct note days, H = the longest horizon (``_horizon_bdays``), L =
    max(round(K ** (1/3)), H) — the block, in note dates, spans the longest horizon.
      * K < 2:   no bound ("one note date ...").
      * K < CI_MIN_WINDOWS x L:  no bound ("insufficient independent windows ..."). With
        L = H this is the director's rule K < 8 x H; when the cube-root term is the larger
        it refuses as well, so K / L >= 8 holds for every bound returned.
      * else:    ``_cluster_block_boot_ci_low`` with block L.

    UNMEASURED: the calibration (true coverage) of the bound at the sizes where it is
    allowed has NOT been measured. It must be re-verified by simulation — overlapping
    horizons, the real horizon mix — before any ``clears`` it produces is quoted. On the
    real record (K = 87, H about 60 on 2026-12-01) no bound is computed; at about one note
    date per business day the threshold is roughly two years away."""
    if not (len(d) == len(note_days) == len(resolve_days)):
        raise ValueError(f"note-date bound: {len(d)} values, {len(note_days)} note days, "
                         f"{len(resolve_days)} resolve days")
    k = len(set(note_days))
    h = max((_horizon_bdays(n, r) for n, r in zip(note_days, resolve_days)), default=0)
    if k < 2:
        return NoteDateBound(None, f"one note date (K={k}): no between-date variation to "
                                   f"resample", k, h, None)
    cube = max(1, round(k ** (1.0 / 3.0)))
    block = max(cube, h)
    if k < CI_MIN_WINDOWS * block:
        return NoteDateBound(
            None, f"insufficient independent windows: K={k} < {CI_MIN_WINDOWS}×{block}="
                  f"{CI_MIN_WINDOWS * block} (pre-registered {CI_MIN_WINDOWS}× rule; block = "
                  f"max(H={h} business days, round(K^(1/3))={cube}))", k, h, block)
    return NoteDateBound(_cluster_block_boot_ci_low(d, note_days, seed=seed, n_iter=n_iter,
                                                    block=block), None, k, h, block)


# Two x values closer than this are ONE point (scikit-learn's own rule, `_make_unique`:
# float64 resolution). 0.1 + 0.2 and 0.3 differ in the last bit and must pool together.
_ISOTONIC_TIE_EPS = float(np.finfo(np.float64).resolution)


def _finite_1d(values: Any, what: str) -> np.ndarray:
    """``values`` as a 1-d float64 array. A missing or non-finite entry RAISES: a probability
    that is not a number has no recalibrated value, and inventing one is not an option."""
    a = np.asarray(values, dtype=np.float64).reshape(-1)
    if not np.isfinite(a).all():
        raise ValueError(f"isotonic: {what} holds a non-finite value")
    return a


def _isotonic_fit(x: Any, y: Any, *, y_min: float = 0.0,
                  y_max: float = 1.0) -> tuple[np.ndarray, np.ndarray]:
    """Increasing isotonic regression of ``y`` on ``x`` by pooling adjacent violators.
    Returns ``(thresholds, fitted)``: strictly increasing x, non-decreasing fitted y.

    The steps are scikit-learn's ``IsotonicRegression.fit``, in its order:
      1. TIES FIRST — every group of equal x becomes one point carrying the MEAN of its y,
         weighted by how many observations it holds. (Pooling without this step gives a
         different answer: tied x have no order, so their y cannot "violate" each other.)
      2. pool adjacent violators over those weighted points;
      3. clip the fitted values to ``[y_min, y_max]``."""
    xs, ys = _finite_1d(x, "x"), _finite_1d(y, "y")
    if xs.size == 0 or xs.size != ys.size:
        raise ValueError(f"isotonic: {xs.size} x value(s) for {ys.size} y value(s)")
    ux, inverse = np.unique(xs, return_inverse=True)
    weight = np.bincount(inverse, minlength=ux.size).astype(np.float64)
    total = np.bincount(inverse, weights=ys, minlength=ux.size)
    if ux.size > 1 and bool((np.diff(ux) < _ISOTONIC_TIE_EPS).any()):
        # Near-ties: a point joins the group whose FIRST x is within the tolerance.
        gx, gt, gw = [float(ux[0])], [float(total[0])], [float(weight[0])]
        for xv, tv, wv in zip(ux[1:].tolist(), total[1:].tolist(), weight[1:].tolist()):
            if xv - gx[-1] >= _ISOTONIC_TIE_EPS:
                gx.append(xv)
                gt.append(tv)
                gw.append(wv)
            else:
                gt[-1] += tv
                gw[-1] += wv
        ux, total, weight = np.array(gx), np.array(gt), np.array(gw)
    # Pool adjacent violators. A block is (sum of y, weight, points); its value is sum/weight.
    sums: list[float] = []
    weights: list[float] = []
    counts: list[int] = []
    for tv, wv in zip(total.tolist(), weight.tolist()):
        n = 1
        while sums and sums[-1] / weights[-1] >= tv / wv:   # the block before is not below
            tv += sums.pop()
            wv += weights.pop()
            n += counts.pop()
        sums.append(tv)
        weights.append(wv)
        counts.append(n)
    fitted = np.repeat(np.array(sums) / np.array(weights), counts)
    return ux, np.clip(fitted, y_min, y_max)


def _isotonic_fit_predict(x: Any, y: Any, x_new: Any, *, y_min: float = 0.0,
                          y_max: float = 1.0) -> np.ndarray:
    """Fit on ``(x, y)`` and evaluate at ``x_new``: linear between fitted points, and the
    end value outside them. Pure NumPy.

    Reproduces ``sklearn.isotonic.IsotonicRegression(out_of_bounds="clip", y_min=y_min,
    y_max=y_max).fit(x, y).predict(x_new)`` (tests/test_t419_isotonic_recalibration.py
    holds it to 1e-9 against scikit-learn wherever scikit-learn is installed). Raises
    ValueError on an empty or non-finite input; it never returns a made-up number."""
    thresholds, fitted = _isotonic_fit(x, y, y_min=y_min, y_max=y_max)
    return np.interp(_finite_1d(x_new, "x_new"), thresholds, fitted)


def _recalibrate_inplace(ordered: list[dict]) -> None:
    """POINT-IN-TIME isotonic recalibration (T-426). For a prediction whose note is dated
    D, the history is every OTHER row in ``ordered`` whose ``resolve_date`` is STRICTLY
    before D — the outcomes that were known when the note was written. A row resolving ON
    D is not in it: it settles on D's close, after the 09:45 ET note. The prediction itself
    is never in it. The isotonic map fit on that history is applied to the prediction's
    probability and stored as ``_recal_prob``; with fewer than MIN_RECAL_HISTORY rows in
    the history, ``_recal_prob`` is the raw probability. RLHF models hedge toward 0.5, and
    the recalibrated Brier is a DIAGNOSTIC of that hedging, not the skill read (on the live
    record it is worse than raw; see ``_g1_block``).

    The result does not depend on the order of ``ordered``. Every row must carry an ISO
    note_date and resolve_date (``_g1_pool`` keeps out the rows that do not); a row
    without them RAISES here rather than being given a history it could not have had.

    T-426: before this, ``ordered`` was in resolve-date order and each row's history was
    every row before it in that order. A note's 30-day prediction was then mapped with
    outcomes that resolved on days 2–29 after the note — look-ahead the docstring called
    "never in-sample". The ``recalibrated`` block read optimistic as a result.

    T-419: the fit is ``_isotonic_fit`` (NumPy). It used to be a scikit-learn import made
    lazily inside this branch (T-310), which only DEFERRED the failure: the lean paper
    image has no scikit-learn, so from the first run with more than MIN_RECAL_HISTORY
    resolved predictions — 2026-09-04, when 61 resolved — every run that reached the
    summary raised ModuleNotFoundError after appending its log rows. The cloud summary
    stayed at "as_of 2026-09-03, 0 of 59" while the log grew to 289 resolved rows."""
    days = [_days(r) for r in ordered]                  # raises on an unplaceable row
    by_resolve = sorted(range(len(ordered)), key=lambda j: days[j][1])
    resolve_days = [days[j][1] for j in by_resolve]
    fits: dict[int, tuple[np.ndarray, np.ndarray]] = {}  # one fit per history prefix
    for i, r in enumerate(ordered):
        note_day, resolve_day = days[i]
        k = bisect_left(resolve_days, note_day)         # rows resolved strictly before D
        hist = by_resolve[:k]
        own = resolve_day < note_day                    # a row resolving before its note
        if own:
            hist = [j for j in hist if j != i]          # is never its own history
        if len(hist) < MIN_RECAL_HISTORY:
            r["_recal_prob"] = r["probability"]
            continue
        fit = None if own else fits.get(k)
        if fit is None:
            fit = _isotonic_fit([ordered[j]["probability"] for j in hist],
                                [ordered[j]["outcome"] for j in hist])
            if not own:
                fits[k] = fit
        r["_recal_prob"] = float(np.interp(_finite_1d([r["probability"]], "x_new"),
                                           fit[0], fit[1])[0])


def _require_recalibrated(rows: list[dict], what: str) -> None:
    """RAISE (one ValueError, with the count) unless every row carries ``_recal_prob``.
    Called before any recalibrated number is computed, so a row that was never
    recalibrated can neither be scored on its raw probability nor surface as a bare
    KeyError halfway through a block (T-426 round 3)."""
    missing = sum(1 for r in rows if "_recal_prob" not in r)
    if missing:
        raise ValueError(f"{what}: {missing} of {len(rows)} row(s) were never recalibrated")


def _brier_skill(recs: list[dict], baseline: str, use_recal: bool = False) -> Optional[dict]:
    """Model-vs-baseline Brier with a BLOCK-BOOTSTRAP CI on the DIFFERENTIAL (2nd G1
    amendment) + GIMME EXCLUSION (drop near-certain predictions, baseline >0.9/<0.1).
    baseline ∈ {'base_rate','implied','persistence'}. Amended-G1 clears iff the mean
    Brier improvement's `diff_ci_low > 0` — calibration is necessary-not-sufficient, and
    a base-rate hedger cannot pass (vs its own base rate the differential ≈ 0). With
    `use_recal` the model's point-in-time recalibrated probs are scored — a DIAGNOSTIC (see
    ``_g1_block``); the caller must have run ``_recalibrate_inplace`` on these rows, and a
    row without ``_recal_prob`` RAISES rather than being scored on its raw probability.

    The pool is ``_order(recs)``: rows with an unplaceable date are left out (counted by
    ``_g1_block``). The 'base_rate' baseline is the mean outcome of that WHOLE pool — a
    hindsight constant (the best constant forecast), which works against the model.

    T-426: the bound is ``_note_date_bound`` over the pooled rows (after the gimme
    exclusion): clusters are note dates, and no bound is computed unless there are at
    least CI_MIN_WINDOWS x L of them, L = max(longest horizon, K^(1/3)). Without a bound,
    ``diff_ci_low`` is None, ``ci_none_reason`` says why and ``clears`` is False. Also
    reported: ``n_clusters`` (K), ``max_horizon_bdays`` (H) and ``ci_block_len`` (the L the
    rule sets). A bound that IS computed has UNMEASURED coverage (see ``_note_date_bound``).
    The point estimates are unchanged."""
    good = _order(recs)
    if use_recal:
        _require_recalibrated(good, "G1 skill")

    def mp(r: dict) -> float:
        return r["_recal_prob"] if use_recal else r["probability"]
    if baseline == "base_rate":
        base = sum(r["outcome"] for r in good) / len(good) if good else None
        pool = [(mp(r), base, r["outcome"], r) for r in good] if base is not None else []
    else:
        key = f"baseline_{baseline}"
        pool = [(mp(r), float(r[key]), r["outcome"], r) for r in good if r.get(key) is not None]
    pool = [(p, b, o, r) for (p, b, o, r) in pool if 0.1 <= b <= 0.9]   # gimme exclusion
    if len(pool) < 5:
        return None
    bm = sum((p - o) ** 2 for p, _, o, _ in pool) / len(pool)
    bb = sum((b - o) ** 2 for _, b, o, _ in pool) / len(pool)
    diff = [(b - o) ** 2 - (p - o) ** 2 for (p, b, o, _) in pool]  # per-pred Brier improvement (>0 = model better)
    days = [_days(r) for (_, _, _, r) in pool]                     # (note day, resolve day)
    mean_diff = sum(diff) / len(diff)
    bound = _note_date_bound(diff, [n for n, _ in days], [r for _, r in days])
    ci_low = bound.ci_low
    return {"n": len(pool), "n_clusters": bound.n_clusters,
            "max_horizon_bdays": bound.max_horizon_bdays, "ci_block_len": bound.block_len,
            "brier_model": round(bm, 5), "brier_baseline": round(bb, 5),
            "skill": round(1 - bm / bb, 4) if bb > 0 else None,
            "mean_brier_diff": round(mean_diff, 5),
            "diff_ci_low": round(ci_low, 5) if ci_low is not None else None,
            "ci_none_reason": bound.none_reason,
            "clears": bool(ci_low is not None and ci_low > 0)}


def _g1_block(recs: list[dict]) -> dict:
    """The amended-G1 block for ``recs``: raw and recalibrated Brier, and the skill read
    against each baseline, raw and recalibrated. Rows are recalibrated point-in-time
    (``_recalibrate_inplace``) within THIS block's rows. ``n_excluded_bad_date`` (with
    ``excluded_bad_date_reasons``) counts the scoreable rows left out of every number in
    the block because a note_date or resolve_date is missing or unparseable (T-426).

    THE HEADLINE IS THE RAW READ (``vs_base_rate`` etc.). The ``recalibrated`` block and
    ``brier_recalibrated`` are a DIAGNOSTIC: with the look-ahead removed (T-426) the
    point-in-time map makes the live record WORSE than raw (Brier 0.2921 against 0.2457 on
    2026-12-01; 54 of 191 recalibrated rows mapped to exactly 0 or 1, 23 of those wrong) —
    an isotonic map fit on a short early history does not transfer. Quote it, if at all,
    as a diagnostic of hedging, never as the skill read.

    DEGRADED (T-426 v2): when any row is left out for its dates, the block is computed on
    the rest but carries ``degraded: true`` and a ``degraded_reason``, and EVERY ``clears``
    in it — raw and recalibrated, every baseline — is forced False (each forced dict also
    carries ``degraded: true``). A row the harness could not place is not evidence, and
    leaving it out can move the mean either way."""
    ordered, excluded = _g1_pool(recs)
    _recalibrate_inplace(ordered)
    _require_recalibrated(ordered, "G1 block")       # before brier_recalibrated reads it
    raw_brier = _brier(ordered)
    recal_brier = (round(sum((r["_recal_prob"] - r["outcome"]) ** 2 for r in ordered) / len(ordered), 5)
                   if ordered else None)
    n_excluded = sum(excluded.values())
    block = {
        "vs_base_rate": _brier_skill(ordered, "base_rate"),
        "vs_market_implied": _brier_skill(ordered, "implied"),
        "vs_persistence": _brier_skill(ordered, "persistence"),
        "brier_raw": raw_brier, "brier_recalibrated": recal_brier,     # the latter: diagnostic
        "recalibrated": {                     # DIAGNOSTIC (point-in-time map), not the headline
            "vs_base_rate": _brier_skill(ordered, "base_rate", use_recal=True),
            "vs_market_implied": _brier_skill(ordered, "implied", use_recal=True),
            "vs_persistence": _brier_skill(ordered, "persistence", use_recal=True),
        },
        "n_excluded_bad_date": n_excluded,
        "excluded_bad_date_reasons": excluded,
        "degraded": n_excluded > 0,
        "degraded_reason": (f"{n_excluded} scoreable row(s) left out for an unreadable date "
                            f"({excluded}); no clears from this block" if n_excluded else None),
    }
    if n_excluded:
        for skill in (block["vs_base_rate"], block["vs_market_implied"], block["vs_persistence"],
                      *block["recalibrated"].values()):
            if skill is not None:
                skill["clears"] = False
                skill["degraded"] = True
    return block


def note_coverage(notes: list[dict], as_of: str, until: Optional[str] = None) -> dict:
    """T-348: a VOIDED note surfaces NOWHERE today.

    On 2026-08-27 the constrained analyst produced no note (the model fenced its JSON;
    fail-loud correctly voided it; the staleness fallback held) — and nothing announced
    it. My harness simply saw one fewer note, which is the silent-gap class: a clock
    that looks fine because the missing thing leaves no trace.

    Reports, per source, the note-days PRESENT vs the business days EXPECTED in the
    window, and names the missing dates. A missing day is now a visible number rather
    than an absence."""
    out: dict[str, Any] = {}
    by_src: dict[str, set] = {}
    for n in notes or []:
        d = (n or {}).get("note_date")
        if d:
            by_src.setdefault((n or {}).get("source") or "analyst_constrained", set()).add(str(d)[:10])
    for src, days in sorted(by_src.items()):
        # T-360: an ERA is bounded. Without `until`, a pre-boundary cohort's expected
        # window ran to today and counted every POST-boundary day as a missing note —
        # scoring an era for days that were never its own. Surfaced the first time a
        # pre/post split was actually run.
        end = (until or as_of)[:10]
        first = min(days)
        last = max(end, max(days)) if until is None else end
        try:
            # T-353: business days MINUS market holidays. bdate_range alone counts every
            # NYSE holiday as a "missing note" — on 2026-09-07 (Labor Day) it flagged
            # BOTH arms for a day the market was shut and the pulse correctly never ran.
            # A coverage alarm that fires on closed days trains its reader to ignore it,
            # which is exactly what a missing-note alarm cannot afford.
            # T-419: the holidays come from core.nyse_calendar (rules, standard library
            # only). They used to be the feature foundry's list behind a broad `except`,
            # and that import needs PyYAML, which the lean paper image does not have: in
            # the cloud the list was EMPTY and this subtraction did nothing, silently.
            expected = {d.date().isoformat()
                        for d in pd.bdate_range(first, last)
                        if is_session(d.date())}
        except Exception:
            expected = set(days)
        missing = sorted(expected - days)
        out[src] = {"note_days_present": len(days), "business_days_expected": len(expected),
                    "missing_days": missing[:20], "n_missing": len(missing),
                    "coverage_pct": round(100.0 * len(days) / max(1, len(expected)), 1)}
    return out


def summarize(recs: list[dict]) -> dict:
    resolvable = [r for r in recs if r.get("resolvable")]
    cats = sorted({r.get("category") for r in resolvable})
    prompts = sorted({r.get("prompt_version") or "" for r in resolvable})
    model_prompts = sorted({(r.get("model_id") or "", r.get("prompt_version") or "")
                            for r in resolvable})
    by_cat = {c: {"n": sum(1 for r in resolvable if r.get("category") == c),
                  "brier": _brier([r for r in resolvable if r.get("category") == c])} for c in cats}
    return {
        "n_records": len(recs), "n_resolvable": len(resolvable),
        "n_unresolvable": len(recs) - len(resolvable),
        # T-436: of those rows, the ones that CLOSED a prediction nothing can ever settle
        # (one row each, so this counts predictions). The others are tries.
        "n_void": sum(1 for r in recs if is_void(r)),
        "void_reasons": _reason_counts([r for r in recs if is_void(r)]),
        "brier": _brier(resolvable),
        "base_rate": round(sum(r["outcome"] for r in resolvable) / len(resolvable), 4) if resolvable else None,
        "calibration_deciles": _calibration_deciles(resolvable),
        "by_category": by_cat,
        # T-292 requires the eval record to segment by (model, PROMPT). prompt_version
        # was recorded per row but nothing segmented on it, so a prompt bump (daily/v2 ->
        # daily/v3) would POOL the two regimes and hide whatever the bump changed. A
        # prompt change is a different analyst; it gets a different bucket.
        "by_prompt_version": {
            pv: {"n": sum(1 for r in resolvable if r.get("prompt_version") == pv),
                 "brier": _brier([r for r in resolvable if r.get("prompt_version") == pv])}
            for pv in prompts},
        # T-350: segment by INFORMATION SET too. A boundary with no prompt bump is
        # invisible to by_prompt_version, and pooling across one averages an arm that
        # could see prices with one that could not.
        "by_information_cohort": {
            ic: {"n": sum(1 for r in resolvable if r.get("information_cohort") == ic),
                 "brier": _brier([r for r in resolvable if r.get("information_cohort") == ic])}
            for ic in sorted({r.get("information_cohort") for r in resolvable
                              if r.get("information_cohort")})},
        "by_source_information_cohort": {
            f"{sc[0]}|{sc[1]}": sum(1 for r in resolvable
                                    if (r.get("source"), r.get("information_cohort")) == sc)
            for sc in sorted({(r.get("source") or "", r.get("information_cohort") or "")
                              for r in resolvable if r.get("information_cohort")})},
        "by_model_prompt": {
            f"{mp[0]}|{mp[1]}": {
                "n": sum(1 for r in resolvable
                         if (r.get("model_id"), r.get("prompt_version")) == mp),
                "brier": _brier([r for r in resolvable
                                 if (r.get("model_id"), r.get("prompt_version")) == mp])}
            for mp in model_prompts},
        # amended-G1: calibration necessary-not-sufficient; skill = beat market-implied
        # + persistence + base-rate per category at ci_low>0, gimmes excluded.
        "g1_skill": _g1_block(resolvable),
        "g1_skill_by_category": {c: _g1_block([r for r in resolvable if r.get("category") == c]) for c in cats},
        "g1_skill_by_prompt_version": {
            pv: _g1_block([r for r in resolvable if r.get("prompt_version") == pv])
            for pv in prompts},
        "unresolvable_reasons": _reason_counts(recs),
    }


def _reason_counts(recs: list[dict]) -> dict:
    from collections import Counter
    return dict(Counter(r.get("resolve_detail", "?") for r in recs if not r.get("resolvable")))


# ── T-412: what the daily run must hand the harness, and what it got ─────────────
def _price_symbols(resolver: dict) -> list[str]:
    """The symbols a price resolver reads (empty for event_occurs)."""
    t = (resolver or {}).get("type")
    if t in ("price_above", "dd_exceeds"):
        syms = [resolver.get("symbol")]
    elif t == "relative_return":
        syms = [resolver.get("symbol_a"), resolver.get("symbol_b")]
    else:
        syms = []
    return [str(s).upper() for s in syms if isinstance(s, str) and s]


def _expiry(resolver: dict) -> str:
    return str(resolver.get("by_date") or resolver.get("end_date") or "")[:10]


def pending_price_symbols(as_of: str, *, root: Optional[Path | str] = None) -> list[str]:
    """Every symbol a price resolver will read on this run: predictions past their expiry
    that are not yet CLOSED (settled or void) — the same selection ``run()`` makes.

    Why it exists: the daily run handed the harness live closes for the three sleeve ETFs
    only, and every other symbol fell back to ``data/processed/<SYM>_1d.csv`` — a baked
    research substrate that is NOT in the paper image. Any prediction on another symbol
    could never resolve in the cloud (``source_absent_or_stale``, retried forever). The
    run fetches live closes for exactly these symbols instead."""
    root_p = Path(root) if root is not None else None
    notes = (_load_notes(_under_root(None, root_p, NOTES_REL, NOTES_DIR), "analyst_constrained")
             + _load_notes(_under_root(None, root_p, AGENTIC_NOTES_REL, AGENTIC_NOTES_DIR),
                           "analyst_agentic")
             + _load_event_ledger(_under_root(None, root_p, EVENT_LEDGER_REL, EVENT_LEDGER)))
    closed = {r.get("prediction_id") for r in
              _load_log(_under_root(None, root_p, PRED_LOG_REL, PRED_LOG)) if is_closed(r)}
    out: set[str] = set()
    for note in notes:
        nid = note.get("note_id") or note.get("note_date", "?")
        for i, p in enumerate(note.get("predictions", []) or []):
            r = (p or {}).get("resolver") or {}
            if _pred_id(nid, i, p) in closed or not _expiry(r) or _expiry(r) > str(as_of)[:10]:
                continue
            out.update(_price_symbols(r))
    return sorted(out)


# A prediction is JUDGED for the day's resolution share only when the data that settles it
# should exist. Excluded, and counted separately:
#   awaiting — a price prediction whose expiry is after the last completed session (its own
#     bar does not exist yet; it settles on the next run), or an event whose settlement
#     source publishes after the event (FRED needs the week after an FOMC meeting);
#   chronic — already unresolvable on CHRONIC_ATTEMPTS earlier runs. One dead symbol must
#     not turn the daily share into a permanent alarm, so it is reported on its own line;
#   void — closed today as never settleable (T-436): reported on its own line, once.
EVENT_SETTLE_GRACE_DAYS = 14
CHRONIC_ATTEMPTS = 3
MIN_RESOLVED_SHARE = 0.5        # fewer than half of the judged predictions resolved → problem
MAX_CHRONIC = 5                 # this many chronically unresolvable predictions → problem


def last_completed_session(as_of: str) -> pd.Timestamp:
    """The last NYSE session strictly before ``as_of`` (weekdays less the scheduled
    holidays, ``core.nyse_calendar``) — the newest bar a pre-close run can legitimately
    have."""
    d = pd.Timestamp(str(as_of)[:10]) - pd.Timedelta(days=1)
    while not is_session(d.date()):
        d -= pd.Timedelta(days=1)
    return d


def resolved_today(as_of: str, *, root: Optional[Path | str] = None) -> dict:
    """What THIS run's resolution pass produced: the rows appended with ``resolved_at ==
    as_of``, how many settled, how many were judged (see the exclusions above), and — for
    the ones that did not settle — why, and on which symbols."""
    from collections import Counter
    day = str(as_of)[:10]
    log = _load_log(_under_root(None, root, PRED_LOG_REL, PRED_LOG))
    rows = [r for r in log if str(r.get("resolved_at", ""))[:10] == day]
    tries = Counter(r.get("prediction_id") for r in log
                    if not r.get("resolvable") and str(r.get("resolved_at", ""))[:10] < day)
    session, today = last_completed_session(day), pd.Timestamp(day)

    def kind(r: dict) -> str:
        if r.get("resolvable"):
            return "resolved"
        if is_void(r):
            return "void"
        try:
            due = pd.Timestamp(str(r.get("resolve_date"))[:10])
        except (TypeError, ValueError):
            due = None
        if due is not None and not pd.isna(due):
            if r.get("resolve_source") == "price" and due > session:
                return "awaiting"
            if ((r.get("resolver") or {}).get("type") == "event_occurs"
                    and r.get("resolve_source") in ("kalshi_settlement", "fomc_calendar")
                    and (today - due).days <= EVENT_SETTLE_GRACE_DAYS):
                return "awaiting"
        return "chronic" if tries[r.get("prediction_id")] >= CHRONIC_ATTEMPTS else "failed"

    kinds = Counter(kind(r) for r in rows)
    bad = [r for r in rows if not r.get("resolvable")]
    syms: Counter = Counter()
    for r in bad:
        if r.get("resolve_source") == "price" and kind(r) not in ("awaiting", "void"):
            syms.update(_price_symbols(r.get("resolver") or {}))
    judged = kinds["resolved"] + kinds["failed"]
    return {"n_due": len(rows), "n_resolved": kinds["resolved"], "n_failed": kinds["failed"],
            "n_awaiting": kinds["awaiting"], "n_chronic": kinds["chronic"],
            # T-436: closed today, and on what evidence (the filing, with its predictions)
            "n_void": kinds["void"],
            "void_evidence": dict(Counter(str(r.get("void_evidence", "?"))
                                          for r in rows if kind(r) == "void")),
            "n_judged": judged,
            "resolved_share": (round(kinds["resolved"] / judged, 3) if judged else None),
            "unresolvable_reasons": dict(Counter(str(r.get("resolve_detail", "?"))
                                                 for r in bad)),
            "unresolvable_price_symbols": dict(syms)}


def resolution_problem(rt: dict) -> Optional[str]:
    """The degraded reason in one run's ``resolved_today``, or None. Two stated thresholds:
    fewer than MIN_RESOLVED_SHARE of the judged predictions resolved, or MAX_CHRONIC or
    more predictions unresolvable for over CHRONIC_ATTEMPTS runs."""
    out = []
    if rt.get("n_judged") and (rt.get("resolved_share") or 0.0) < MIN_RESOLVED_SHARE:
        out.append(f"resolved {rt['n_resolved']} of {rt['n_judged']} prediction(s) whose data "
                   f"should exist (threshold {MIN_RESOLVED_SHARE:.0%})")
    if (rt.get("n_chronic") or 0) >= MAX_CHRONIC:
        out.append(f"{rt['n_chronic']} prediction(s) unresolvable for over "
                   f"{CHRONIC_ATTEMPTS} runs (threshold {MAX_CHRONIC})")
    if not out:
        return None
    return (" and ".join(out) + f"; reasons {rt.get('unresolvable_reasons')}, price symbols "
            f"{rt.get('unresolvable_price_symbols')}")


def _determined_early(resolver: dict, note_date: str, as_of: str,
                      price_fn: PriceFn) -> Optional[Resolution]:
    """A falsifier is a kill condition, and two resolver shapes are DECIDED before their
    end date: a 'touch' level once touched, and a drawdown once it has exceeded the
    threshold. (A terminal level, a relative return and an unsettled event are not.)
    ``resolve()`` waits for the end date — right for scoring a forecast, wrong for a desk
    watching its invalidation point."""
    t = resolver.get("type")
    if t not in ("price_above", "dd_exceeds"):
        return None
    if t == "price_above" and resolver.get("mode", "terminal") != "touch":
        return None
    s = price_fn(str(resolver["symbol"]).upper())
    if s is None or not len(s):
        return None
    aod, exp = min(pd.Timestamp(as_of), pd.Timestamp(_expiry(resolver))), _expiry(resolver)
    if t == "price_above":
        win = s[(s.index > pd.Timestamp(note_date)) & (s.index <= aod)]
        lvl = resolver["level"]
        hit = (win >= lvl).any() if resolver["direction"] == "above" else (win <= lvl).any()
        return Resolution(True, 1, exp, "price", f"touched by {as_of}") if hit else None
    win = s[(s.index >= pd.Timestamp(resolver["start_date"])) & (s.index <= aod)]
    if len(win) < 2:
        return None
    dd = float((win / win.cummax() - 1).min()) * -100.0
    return (Resolution(True, 1, exp, "price", f"maxdd={dd:.2f}% by {as_of}")
            if dd >= resolver["threshold_pct"] else None)


FALSIFIER_FIRED, FALSIFIER_NOT_FIRED = "fired", "not_fired"
FALSIFIER_PENDING, FALSIFIER_UNRESOLVABLE = "pending", "unresolvable"


def resolve_falsifier(falsifier: dict, filed_date: str, as_of: str, *,
                      price_fn: PriceFn = _disk_price,
                      event_fn: EventFn = _disk_event) -> tuple[str, str]:
    """T-412 (T-411 C6): resolve ONE thesis falsifier with this harness's own resolvers.

    Returns ``(status, detail)``:
      * ``fired``        — its resolver resolved TRUE: the kill condition happened;
      * ``not_fired``    — it resolved FALSE at its end date: checked, and it did not;
      * ``pending``      — not decided yet (before its end date, nothing decisive seen);
      * ``unresolvable`` — this run cannot decide it: a qualitative falsifier (no machine
        resolver), an invalid spec, or a resolver whose data is absent. NEVER reported as
        'not fired' — an unchecked kill condition is not a passed one; the book's
        ``check_by`` deadline still applies to it (fail-closed)."""
    if not isinstance(falsifier, dict):
        return FALSIFIER_UNRESOLVABLE, "malformed falsifier (not an object)"
    kind = str(falsifier.get("kind", ""))
    if kind == "qualitative":
        return FALSIFIER_UNRESOLVABLE, ("qualitative: no machine resolver — only its "
                                        "check_by deadline can close the thesis")
    if kind != "resolver":
        return FALSIFIER_UNRESOLVABLE, f"unknown falsifier kind {kind!r}"
    spec = falsifier.get("resolver") or {}
    ok, why = is_resolvable_spec(spec)
    if not ok:
        return FALSIFIER_UNRESOLVABLE, f"invalid resolver: {why}"
    try:
        # COMPLETED bars only. The daily run is at 09:45 ET, when the vendor already
        # returns a partial bar dated today; a bad print in it FIRED a terminal, a touch
        # and a drawdown falsifier — a permanent close (review 2026-11-24). Trimmed here,
        # not only by the caller, because firing is irreversible.
        cut = pd.Timestamp(str(as_of)[:10])

        def done(sym: str) -> Optional[pd.Series]:
            s = price_fn(str(sym).upper())
            return None if s is None else s[s.index < cut]

        # A kill condition whose symbol has no prices is not being watched — say so now,
        # not on its end date ("pending" would read as "checked, not yet").
        series = {sym: done(sym) for sym in _price_symbols(spec)}
        blind = [sym for sym, s in series.items() if s is None or not len(s)]
        if blind:
            return FALSIFIER_UNRESOLVABLE, f"no price series for {', '.join(blind)}"
        if series and pd.Timestamp(_expiry(spec)) > last_completed_session(as_of):
            # its end date's own bar does not exist yet; only an already-decided shape can
            # resolve before it does
            res = _determined_early(spec, filed_date, as_of, done)
            if res is None:
                return FALSIFIER_PENDING, f"not decided before {_expiry(spec)} has closed"
        else:
            res = resolve(spec, filed_date, as_of, done, event_fn)
            if res is None:
                return FALSIFIER_PENDING, f"not decided before {_expiry(spec)}"
    except Exception as exc:                         # noqa: BLE001 — a lookup that raised
        return FALSIFIER_UNRESOLVABLE, f"resolver raised {type(exc).__name__}"
    if not res.resolvable:
        return FALSIFIER_UNRESOLVABLE, f"{res.source}: {res.detail}"
    return (FALSIFIER_FIRED if res.outcome == 1 else FALSIFIER_NOT_FIRED), res.detail


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Analyst prediction-resolution harness (T-293).")
    ap.add_argument("--as-of", required=True, help="resolution date YYYY-MM-DD (post-prices)")
    args = ap.parse_args()
    summ = run(args.as_of)
    print(json.dumps(summ, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
