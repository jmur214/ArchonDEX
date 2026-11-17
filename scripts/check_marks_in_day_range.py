#!/usr/bin/env python
# scripts/check_marks_in_day_range.py
"""Second-source check for recovered live-book marks: every price must sit inside that
day's traded range from an INDEPENDENT daily bar (T-401).

``scripts.derive_live_book_closes`` proves its prices are the ones a book file's record
implies; it cannot prove the record. This checks them against another vendor's daily
OHLC: each derived price must lie in [Low, High] of its own date. The second source is
split-ADJUSTED, so a price dated before a split's ex-date is divided by the ratio first
(a 4-for-1 on 2026-11-05 turns an 11-04 mark of 276.56 into 69.14).

FAIL-CLOSED: a (day, symbol) with no bar in the second source is a FAILURE, never a
skip, and an empty comparison fails. Exit 0 = every price inside its day's range;
exit 1 = any outside or unverifiable (a table names them); exit 2 = unreadable input.

``--ohlc-dir`` holds ``<SYM>.csv`` with ``Date``, ``Low`` and ``High`` columns (a
yfinance ``history(auto_adjust=False)`` export). ``--fetch`` first downloads those for
the symbols in ``--closes`` into ``--ohlc-dir``, which must NOT exist (public market
data over the network; nothing else is written).

Run:
  python -m scripts.check_marks_in_day_range --closes /tmp/x/closes_momentum.json \\
      --ohlc-dir /tmp/x/yf --fetch --split MTUM:2026-11-05:4 [--since 2026-11-18]
"""
from __future__ import annotations

import argparse
import csv
import datetime as _dt
import hashlib
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

Bars = Dict[str, Dict[str, Tuple[float, float]]]      # sym -> date -> (low, high)


def read_bars(ohlc_dir: Path, symbols: Sequence[str]) -> Bars:
    out: Bars = {}
    for sym in symbols:
        rows: Dict[str, Tuple[float, float]] = {}
        p = ohlc_dir / f"{sym}.csv"
        if p.exists():
            with p.open() as f:
                for r in csv.DictReader(f):
                    rows[str(r["Date"])[:10]] = (float(r["Low"]), float(r["High"]))
        out[sym] = rows
    return out


def parse_splits(items: Sequence[str]) -> Dict[str, List[Tuple[str, float]]]:
    out: Dict[str, List[Tuple[str, float]]] = {}
    for it in items:
        tkr, ex, ratio = it.split(":")
        _dt.date.fromisoformat(ex)
        out.setdefault(tkr.upper(), []).append((ex, float(ratio)))
    return out


def check(closes: Dict[str, Dict[str, float]], bars: Bars,
          splits: Dict[str, List[Tuple[str, float]]], since: Optional[str] = None,
          tol: float = 1e-6) -> List[Dict[str, object]]:
    """One row per (day, symbol) on/after ``since``; ``ok`` False when the price is
    outside its day's range OR the second source has no bar for it."""
    rows: List[Dict[str, object]] = []
    for day in sorted(closes):
        if since and day < since:
            continue
        for sym, px in sorted(closes[day].items()):
            adj = float(px)
            for ex, ratio in splits.get(sym, []):
                if day < ex:
                    adj /= ratio
            bar = bars.get(sym, {}).get(day)
            ok = bar is not None and bar[0] - tol <= adj <= bar[1] + tol
            rows.append({"date": day, "symbol": sym, "price": px, "compared": round(adj, 6),
                         "low": bar[0] if bar else None, "high": bar[1] if bar else None,
                         "ok": ok, "why": None if ok else ("NO BAR in the second source"
                                                           if bar is None else "OUTSIDE")})
    return rows


def fetch(ohlc_dir: Path, symbols: Sequence[str], start: str, end: str) -> Dict[str, str]:
    """yfinance daily bars, split-adjusted (auto_adjust=False), into a NEW directory."""
    import yfinance as yf
    ohlc_dir.mkdir(parents=True, exist_ok=False)
    end_x = (_dt.date.fromisoformat(end) + _dt.timedelta(days=1)).isoformat()
    md5s: Dict[str, str] = {}
    for sym in symbols:
        df = yf.Ticker(sym).history(start=start, end=end_x, auto_adjust=False)
        df.index = df.index.tz_localize(None).normalize()
        p = ohlc_dir / f"{sym}.csv"
        df.to_csv(p, index_label="Date")
        md5s[sym] = hashlib.md5(p.read_bytes()).hexdigest()
    return md5s


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--closes", required=True, help='{"YYYY-MM-DD": {"SYM": px}}')
    ap.add_argument("--ohlc-dir", required=True, help="<SYM>.csv daily bars (Date, Low, High)")
    ap.add_argument("--split", action="append", default=[], metavar="TICKER:YYYY-MM-DD:RATIO")
    ap.add_argument("--since", default=None, help="check only days on/after this date")
    ap.add_argument("--fetch", action="store_true",
                    help="download the bars into --ohlc-dir first (it must not exist)")
    args = ap.parse_args(argv)
    try:
        closes = json.loads(Path(args.closes).read_text())
        syms = sorted({s for row in closes.values() for s in row})
        splits = parse_splits(args.split)
        if args.fetch:
            days = sorted(closes)
            for sym, m in fetch(Path(args.ohlc_dir), syms, days[0], days[-1]).items():
                print(f"fetched {sym}.csv md5 {m}")
        rows = check(closes, read_bars(Path(args.ohlc_dir), syms), splits, args.since)
    except (OSError, ValueError, KeyError) as exc:
        print(f"REFUSED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    bad = [r for r in rows if not r["ok"]]
    for r in bad:
        print(f"FAIL {r['date']} {r['symbol']} {r['price']} -> {r['compared']} "
              f"range [{r['low']}, {r['high']}] {r['why']}")
    print(f"{len(rows) - len(bad)}/{len(rows)} prices inside their day's range"
          + ("" if rows else " — NOTHING compared (a failure)"))
    return 0 if rows and not bad else 1


if __name__ == "__main__":
    sys.exit(main())
