#!/usr/bin/env python
# scripts/derive_live_book_closes.py
"""Recover the prices a live_book/v1 file was marked at, from the file's OWN record.

T-401. ``repair_live_book_split_2026_11_05`` restates a book across a split it
missed, and needs the closes the live run marked it at. The run kept none of
them: ``last_px`` (since 2026-11-16) holds only the latest. They are not daily
closes either — the books are marked at the vendor's latest bar when the
account-1 run reaches them (~09:47 ET), so no end-of-day price file can stand
in. This tool rebuilds them from the record and PROVES them, for a static-weight,
whole-share book whose twin holds one symbol (momentum_satellite,
quality_satellite):

  1. TWIN. Replay the twin from inception with the real ``LiveBook._step``,
     solving its one symbol's price on each clean day so the replay reproduces
     the RECORDED twin nav exactly (to the record's 4-dp rounding). Only 4-dp
     prices are admitted — the vendor's ticks.
  2. BOOK. The same, with every symbol the twin priced PINNED and the book's one
     remaining symbol solved.
  3. PIN. Day 1 is under-determined: many (share count, price) pairs fit one
     nav. Every candidate start is replayed, and kept only if it lands EXACTLY on
     the file's recorded end state — the side's shares and cash, and ``last_px``
     where the file has it. The survivors must agree on every output price.
  4. CROSS-CHECK (``--cross-check NAME=PATH``, repeatable). Replay ANOTHER book
     copy whose symbols this derivation now prices (spy_null holds fractional
     SPY, so every tick of the derived SPY moves its nav) from its inception;
     every recorded nav and its end state must reproduce. A cross-check whose
     span the derivation does not cover is REFUSED, not skipped; with none, the
     provenance says so. ``--agree-with PATH`` (repeatable) requires another
     derivation's closes to EQUAL these on every (day, symbol) both price — e.g.
     momentum's SPY against quality's, the only check momentum's SPY can get
     (spy_null starts before momentum does).

Anything that cannot be proven REFUSES (exit 2) and nothing is written.

WHAT IT CANNOT PROVE. It proves the prices are the ones the RECORD implies; it
cannot prove the record. A nav altered on a day with no rebalance by a whole
number of price ticks would yield a wrong price for that day alone and still land
on the end state. Check the output against a second price source (each price
should sit inside that day's traded range) before restating anything with it.

LOCAL COPIES ONLY, with the repair script's guards: never an S3 path, never
under any repo ``data/``, never in place, never over an existing file. No price
is fetched.

Run (against scratch copies):
  python -m scripts.derive_live_book_closes \\
      --state /tmp/x/book_quality_satellite.json --book quality_satellite \\
      --out /tmp/x/closes_quality.json \\
      --cross-check spy_null=/tmp/x/book_spy_null.json
Writes the closes ``{"YYYY-MM-DD": {"SYM": px}}`` (the repair script's
``--closes`` input) and ``<out>.provenance.json`` beside it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from paper_trader.live_books import ETF_TXN_BPS, LiveBook
from scripts.repair_live_book_split_2026_11_05 import RepairRefused, _guard_paths, _spec

TICK = 1e-4               # the 4-dp price grid the vendor quotes on
NAV_TOL = 5.5e-5          # the record rounds navs and cash to 4 dp
MAX_PATHS = 250_000       # a search that branches past this is refused, not truncated

Side = Dict[str, Any]
Prices = Dict[str, Dict[str, float]]


class DeriveRefused(RepairRefused):
    """The prices cannot be PROVEN from the record, so nothing is written."""


@dataclass(frozen=True)
class _Path:
    side: Side
    px: Tuple[float, ...]          # the solved symbol's price, one per clean day so far


def _clean(st: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [d for d in st.get("days") or [] if not d.get("degraded")]


def _static(fn, notional: float, what: str) -> Dict[str, float]:
    w = fn({}, notional)
    if not w:
        raise DeriveRefused(f"{what} has no STATIC weights (it needs a live stance); only "
                            "static-weight books are derivable")
    return dict(w)


def _same_side(a: Optional[Side], b: Optional[Side]) -> bool:
    if not a or not b:
        return False
    sa = {k: float(v) for k, v in (a.get("shares") or {}).items() if float(v) != 0.0}
    sb = {k: float(v) for k, v in (b.get("shares") or {}).items() if float(v) != 0.0}
    return (sa == sb and abs(float(a["cash"]) - float(b["cash"])) < NAV_TOL
            and abs(float(a["nav"]) - float(b["nav"])) < NAV_TOL)


def _starts(nav1: float, w: Dict[str, float], notional: float, pinned: Dict[str, float],
            sym: str) -> List[_Path]:
    """Every 4-dp price for ``sym`` with which a book stepped from cash on day 1
    reproduces ``nav1``. Day 1 costs 1.5 bp of what it buys, so the nav fixes the
    purchase total X to about ±$0.34; each share count k then admits the ticks in
    (X ± 0.34)/k that also floor to k."""
    known = sum(math.floor(notional * w[s] / p) * p for s, p in pinned.items() if s in w)
    x = (notional - nav1) / ETF_TXN_BPS - known
    span = 2 * NAV_TOL / ETF_TXN_BPS + 0.01
    cap_w = notional * w[sym]
    if x <= 0 or cap_w - x - span <= 0:
        raise DeriveRefused(f"day-1 nav {nav1} does not bound {sym}'s share count")
    k_max = int((x + span) / (cap_w - x - span)) + 1
    out: List[_Path] = []
    for k in range(1, k_max + 1):
        lo = max((x - span) / k, cap_w / (k + 1))
        hi = min((x + span) / k, cap_w / k)
        for t in range(math.ceil(lo / TICK), math.floor(hi / TICK) + 1):
            p = round(t * TICK, 4)
            side = LiveBook._step(None, w, {**pinned, sym: p}, notional, True)
            if abs(side["nav"] - nav1) < NAV_TOL and side["shares"].get(sym) == float(k):
                out.append(_Path(side, (p,)))
    return out


def _next(path: _Path, nav: float, w: Dict[str, float], notional: float,
          pinned: Dict[str, float], sym: str) -> List[_Path]:
    """Every 4-dp price for ``sym`` that steps ``path`` onto the recorded ``nav``."""
    held = float(path.side["shares"].get(sym) or 0.0)
    if held <= 0:
        return []
    rest = path.side["cash"] + sum(q * pinned[s] for s, q in path.side["shares"].items()
                                   if s != sym and s in pinned)
    p = (nav - rest) / held

    def _ticks(centre: float, half: int) -> List[_Path]:
        hits: List[_Path] = []
        for t in range(round(centre / TICK) - half, round(centre / TICK) + half + 1):
            pp = round(t * TICK, 4)
            if pp > 0:
                side = LiveBook._step(path.side, w, {**pinned, sym: pp}, notional, True)
                if abs(side["nav"] - nav) < NAV_TOL:
                    hits.append(_Path(side, path.px + (pp,)))
        return hits

    if p <= 0:
        return []
    found = _ticks(p, 1)              # a day with no trade: nav = cash + held x price
    if found:
        return found
    for _ in range(3):                # a trade day: Newton on the cost (slope ~= held)
        if p <= 0:
            return []
        p += (nav - LiveBook._step(path.side, w, {**pinned, sym: p}, notional, True)["nav"]) / held
    return _ticks(p, 3) if p > 0 else []


def solve_symbol(days: Sequence[Dict[str, Any]], nav_key: str, w: Dict[str, float],
                 notional: float, sym: str, pinned: Prices, end_side: Optional[Side],
                 end_px: Optional[float]) -> Tuple[Dict[str, float], Dict[str, Any]]:
    """Solve ``sym``'s price on every clean day (see the module doc, steps 1-3).
    Returns ({date: px}, provenance)."""
    if not days:
        raise DeriveRefused("no clean day to derive from")
    for d in days:
        missing = [s for s in w if s != sym and s not in pinned.get(d["date"], {})]
        if missing:
            raise DeriveRefused(f"{d['date']}: no pinned price for {missing}")
    starts = _starts(float(days[0][nav_key]), w, notional,
                     {s: pinned[days[0]["date"]][s] for s in w if s != sym}, sym)
    paths, peak = starts, len(starts)
    if not paths:
        raise DeriveRefused(f"{days[0]['date']}: no 4-dp start for {sym} reproduces "
                            f"{nav_key} {days[0][nav_key]}")
    for d in days[1:]:
        pin = {s: pinned[d["date"]][s] for s in w if s != sym}
        paths = [q for p in paths for q in _next(p, float(d[nav_key]), w, notional, pin, sym)]
        peak = max(peak, len(paths))
        if not paths:
            raise DeriveRefused(f"{d['date']}: no 4-dp price for {sym} reproduces the "
                                f"recorded {nav_key} {d[nav_key]} from any start")
        if len(paths) > MAX_PATHS:
            raise DeriveRefused(f"{d['date']}: {len(paths)} live paths > {MAX_PATHS}")
    if end_side is None:
        raise DeriveRefused(f"the file records no end-state side for {nav_key}; "
                            "nothing pins day 1")
    won = [p for p in paths if _same_side(p.side, end_side)
           and (end_px is None or abs(p.px[-1] - float(end_px)) < 1e-9)]
    if not won:
        raise DeriveRefused(f"{len(paths)} path(s) reproduce every {nav_key}, but none lands "
                            f"on the recorded end state {end_side} / last_px {end_px}")
    if any(p.px != won[0].px for p in won[1:]):
        raise DeriveRefused(f"{len(won)} paths land on the end state with DIFFERENT prices — "
                            "ambiguous")
    return ({d["date"]: px for d, px in zip(days, won[0].px)},
            {"symbol": sym, "nav_key": nav_key, "clean_days": len(days),
             "day1_candidates": len(starts), "peak_live_paths": peak,
             "reproduced_every_nav": len(paths), "landed_on_end_state": len(won),
             "end_side": end_side, "end_px": end_px,
             "first_side": None if not won else _first_side(days, w, notional, pinned,
                                                            sym, won[0].px)})


def _first_side(days, w, notional, pinned, sym, px) -> Side:
    return LiveBook._step(None, w, {**{s: pinned[days[0]["date"]][s] for s in w if s != sym},
                                    sym: px[0]}, notional, True)


def replay_check(st: Dict[str, Any], spec, prices: Prices) -> Dict[str, Any]:
    """Replay a book copy from inception at ``prices``; every recorded nav and the
    end state must reproduce. REFUSES when a clean day is not priced."""
    book = twin = None
    n = 0
    for d in _clean(st):
        px = prices.get(d["date"])
        if px is None or any(s not in px for s in spec.symbols):
            raise DeriveRefused(f"cross-check {spec.name}: {d['date']} is not priced by this "
                                "derivation (its span does not cover the other book)")
        book = LiveBook._step(book, spec.weights_fn(px, spec.notional), px, spec.notional,
                              spec.whole_shares)
        twin = LiveBook._step(twin, spec.twin_weights_fn(px, spec.twin_notional), px,
                              spec.twin_notional, spec.whole_shares)
        gb, gt = abs(book["nav"] - d["book_nav"]), abs(twin["nav"] - d["twin_nav"])
        if gb >= NAV_TOL or gt >= NAV_TOL:
            raise DeriveRefused(f"cross-check {spec.name} FAILED on {d['date']}: replay "
                                f"{book['nav']} / {twin['nav']} vs recorded {d['book_nav']} / "
                                f"{d['twin_nav']}")
        n += 1
    side = st.get("side") or {}
    if not (_same_side(book, side.get("book")) and _same_side(twin, side.get("twin"))):
        raise DeriveRefused(f"cross-check {spec.name}: the replay's end side {book} / {twin} "
                            f"is not the recorded {side}")
    return {"book": spec.name, "clean_days_reproduced": n, "end_state": "matched"}


def derive(st: Dict[str, Any], spec,
           cross: Sequence[Tuple[Dict[str, Any], Any]] = (),
           agree_with: Sequence[Tuple[str, Prices]] = ()) -> Tuple[Prices, Dict[str, Any]]:
    """Pure: (book state, spec, [(other state, other spec)], [(label, other closes)])
    → (closes, provenance)."""
    if st.get("_schema") != "live_book/v1" or st.get("book") != spec.name:
        raise DeriveRefused(f"not a live_book/v1 file for {spec.name} "
                            f"({st.get('_schema')!r}, {st.get('book')!r})")
    if st.get("restatement"):
        raise DeriveRefused("this file has already been restated; derive from the original")
    if not spec.whole_shares:
        raise DeriveRefused(f"{spec.name} holds fractional shares; day 1 does not bound its "
                            "prices — use it as a --cross-check instead")
    w_b = _static(spec.weights_fn, spec.notional, f"{spec.name} book")
    w_t = _static(spec.twin_weights_fn, spec.twin_notional, f"{spec.name} twin")
    if len(w_t) != 1:
        raise DeriveRefused(f"{spec.name}'s twin holds {sorted(w_t)}; one symbol is required")
    (tsym,) = w_t
    days = _clean(st)
    side = st.get("side") or {}
    last_px = st.get("last_px") or {}
    # the cheap refusals BEFORE the search (it replays tens of thousands of starts)
    for key in ("book", "twin"):
        if not side.get(key):
            raise DeriveRefused(f"the file records no end-state side for its {key}; "
                                "nothing pins day 1")
    dates = {d["date"] for d in days}
    for o_st, o_spec in cross:
        gap = sorted({d["date"] for d in _clean(o_st)} - dates)
        if gap:
            raise DeriveRefused(f"cross-check {o_spec.name}: {len(gap)} clean day(s) from "
                                f"{gap[0]} are not priced by this derivation (its span does "
                                "not cover the other book)")
    t_px, t_prov = solve_symbol(days, "twin_nav", w_t, spec.twin_notional, tsym,
                                {d["date"]: {} for d in days}, side.get("twin"),
                                last_px.get(tsym))
    prices: Prices = {d: {tsym: p} for d, p in t_px.items()}
    unknown = [s for s in w_b if s != tsym]
    prov: Dict[str, Any] = {"book": spec.name, "twin": t_prov}
    if len(unknown) > 1:
        raise DeriveRefused(f"{spec.name}'s book holds {unknown} beyond the twin's {tsym}; "
                            "one unknown symbol per day is the most the navs determine")
    if unknown:
        (bsym,) = unknown
        b_px, b_prov = solve_symbol(days, "book_nav", w_b, spec.notional, bsym, prices,
                                    side.get("book"), last_px.get(bsym))
        for d, p in b_px.items():
            prices[d][bsym] = p
        prov["book_side"] = b_prov
    else:
        prov["book_side"] = replay_check(st, spec, prices)
    missing = [s for s in spec.symbols if s not in next(iter(prices.values()))]
    if missing:
        raise DeriveRefused(f"{spec.name} needs {missing}, which neither side prices")
    off_grid = {f"{d}:{s}": p for d, row in prices.items() for s, p in row.items()
                if abs(p / TICK - round(p / TICK)) > 1e-6}
    if off_grid:
        raise DeriveRefused(f"prices off the 4-dp grid: {off_grid}")
    prov["cross_checks"] = [replay_check(o_st, o_spec, prices) for o_st, o_spec in cross]
    if not cross:
        prov["cross_check_note"] = ("NO replay cross-check covers this derivation: no other "
                                    "book copy was supplied whose span this one prices")
    prov["agreements"] = [agree(prices, label, other) for label, other in agree_with]
    prov["degraded_days_held"] = [d["date"] for d in st["days"] if d.get("degraded")]
    return prices, prov


def agree(prices: Prices, label: str, other: Prices) -> Dict[str, Any]:
    """Every (day, symbol) this derivation and ``other`` both price must be EQUAL —
    two books marked on the same run at the same fetch saw the same price. No
    common (day, symbol) at all is a refusal, never a vacuous pass."""
    common = [(d, s) for d in sorted(set(prices) & set(other))
              for s in sorted(set(prices[d]) & set(other[d]))]
    if not common:
        raise DeriveRefused(f"--agree-with {label}: no common (day, symbol) to compare")
    off = [(d, s, prices[d][s], other[d][s]) for d, s in common
           if abs(prices[d][s] - other[d][s]) > 1e-9]
    if off:
        raise DeriveRefused(f"--agree-with {label}: {len(off)} disagreement(s), first {off[0]}")
    return {"with": label, "common_days": len({d for d, _ in common}),
            "symbols": sorted({s for _, s in common}),
            "span": [common[0][0], common[-1][0]], "agree": True}


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--state", required=True, help="a LOCAL COPY of the live_book/v1 file")
    ap.add_argument("--book", required=True, help="the BookSpec name, e.g. quality_satellite")
    ap.add_argument("--out", required=True, help="NEW closes path (must not exist)")
    ap.add_argument("--cross-check", action="append", default=[], metavar="NAME=PATH",
                    help="another book copy to replay at the derived prices (repeatable)")
    ap.add_argument("--agree-with", action="append", default=[], metavar="PATH",
                    help="another derivation's closes; every (day, symbol) both price must "
                         "be equal (repeatable)")
    args = ap.parse_args(argv)
    try:
        state_p, out_p = Path(args.state), Path(args.out)
        prov_p = out_p.with_name(out_p.name + ".provenance.json")
        _guard_paths(state_p, out_p)
        _guard_paths(state_p, prov_p)
        cross = []
        for item in args.cross_check:
            name, _, path = item.partition("=")
            if not path:
                raise DeriveRefused(f"--cross-check must be NAME=PATH, got {item!r}")
            if path.strip().lower().startswith("s3:"):
                raise DeriveRefused("S3 paths are refused — local copies only")
            cross.append((json.loads(Path(path).read_text()), _spec(name)))
        agree_with = []
        for path in args.agree_with:
            if path.strip().lower().startswith("s3:"):
                raise DeriveRefused("S3 paths are refused — local copies only")
            raw = Path(path).read_bytes()
            agree_with.append((f"{Path(path).name} (md5 {hashlib.md5(raw).hexdigest()})",
                               json.loads(raw)))
        prices, prov = derive(json.loads(state_p.read_text()), _spec(args.book), cross,
                              agree_with)
    except (RepairRefused, OSError, ValueError) as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(prices, indent=1, sort_keys=True))
    prov_p.write_text(json.dumps(prov, indent=1, sort_keys=True, default=str))
    t, b = prov["twin"], prov.get("book_side", {})
    print(f"book={args.book} clean_days={t['clean_days']} | twin {t['symbol']}: "
          f"{t['day1_candidates']} day-1 starts, {t['reproduced_every_nav']} reproduce every "
          f"nav, {t['landed_on_end_state']} land on the end state"
          + (f" | book {b['symbol']}: {b['day1_candidates']} starts, "
             f"{b['reproduced_every_nav']} reproduce every nav, {b['landed_on_end_state']} "
             f"land on the end state" if "symbol" in b else ""))
    for c in prov["cross_checks"]:
        print(f"cross-check {c['book']}: {c['clean_days_reproduced']} clean days reproduced, "
              f"end state {c['end_state']}")
    if prov.get("cross_check_note"):
        print(prov["cross_check_note"])
    for a in prov["agreements"]:
        print(f"agrees with {a['with']}: {a['symbols']} equal on all {a['common_days']} "
              f"common days {a['span'][0]}..{a['span'][1]}")
    print(f"wrote {out_p} and {prov_p} (the input was not modified)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
