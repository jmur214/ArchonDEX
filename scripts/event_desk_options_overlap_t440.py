#!/usr/bin/env python3
"""T-440: how many event-desk calls have an option-implied move to compare with, and how long
until that comparison could say anything? COUNTS ONLY: reads no realised price move, calls no
model, writes nothing into the tree, spends no trial (N_trials 0).

The question it sizes: does the desk's `materiality` rank the size of the move after a filing
better than the option market already did? A pair is usable when the LAST capture taken before
the filing was accepted holds a real call and put at the strike nearest the price, in the first
expiry after the filing. A capture from after the filing already knows the answer.

    python -m scripts.event_desk_options_overlap_t440 --calls <event_calls.jsonl> \\
        --filings <edgar_8k_items.parquet> [--root <tree with data/>] [--json <path>]

Both inputs are the cloud's own files (S3 `paper_state/data/intel/event_calls.jsonl` and
`altdata/data/macro_data/alt/edgar_8k_items.parquet`); the laptop keeps no current copy.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from statistics import NormalDist
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
UNIVERSE_REL = "config/options_archive_universe.json"
OPTIONS_REL = "data/macro_data/options"
HISTORY_REL = "data/edgar/8k/panel_8k_items.parquet"
CAPS_REL = "data/universe/market_cap_tiers.json"
ARCHIVE_START = "2026-11-24"
RATE_YEARS = ("2023", "2024", "2025")       # the last full years of the research filing panel
CLOSE_ET = pd.Timedelta(hours=16)
MAX_CAPTURE_AGE_DAYS = 5                    # a long weekend; older than that is not "before the event"
Z_PROJECT, Z_PLAIN, POWER = 2.96, 1.96, 0.80
RANK_VARIANCE = 1.06                        # Fieller: a rank correlation is ~6 % noisier


class CountHalt(RuntimeError):
    """An input is missing, empty or not what this count describes."""


def _need(path: Path) -> Path:
    if not path.exists():
        raise CountHalt(f"missing input: {path}")
    return path


def load_calls(path: Path) -> pd.DataFrame:
    rows = [json.loads(x) for x in _need(path).read_text().splitlines() if x.strip()]
    if not rows:
        raise CountHalt(f"no calls in {path}")
    c = pd.DataFrame([{**{k: r["event_call"][k] for k in ("symbol", "file_date", "document_ref",
                                                          "event_type", "materiality")},
                       "note_date": r["note_date"]} for r in rows])
    ref = c["document_ref"].str.split("#", n=1, expand=True)
    c["accession"], c["item"] = ref[0], ref[1]
    if c.duplicated(["document_ref"]).any():
        raise CountHalt("the same filing item was called twice")
    return c


def option_captures(folder: Path, symbols: set) -> pd.DataFrame:
    """One row per (session, symbol): does the end-of-day capture hold a usable straddle?"""
    files = sorted(_need(folder).glob("options_snapshot_*.parquet"))
    if not files:
        raise CountHalt(f"no option captures in {folder}")
    cols = ["snap_date", "slot", "underlying", "expiry", "strike", "option_type", "real_quote",
            "underlying_day_close"]
    out = []
    for f in files:
        x = pd.read_parquet(f, columns=cols)
        x = x[(x["slot"] == "eod") & x["underlying"].isin(symbols)]
        for sym, g in x.groupby("underlying"):
            g = g[pd.to_datetime(g["expiry"]) > pd.Timestamp(g["snap_date"].iloc[0])]
            out.append({"session": g["snap_date"].iloc[0] if len(g) else f.stem[-10:],
                        "symbol": sym, "straddle": _has_straddle(g)})
    return pd.DataFrame(out, columns=["session", "symbol", "straddle"])


def _has_straddle(g: pd.DataFrame) -> bool:
    """A real call AND put at the strike nearest the close, in at least one listed expiry."""
    if g.empty or not np.isfinite(g["underlying_day_close"].iloc[0]):
        return False
    real = g[g["real_quote"]].assign(away=(g["strike"] - g["underlying_day_close"]).abs())
    for _, e in real.groupby("expiry"):
        near = e[e["away"] == e["away"].min()]
        if set(near["option_type"]) >= {"C", "P"}:
            return True
    return False


def filing_times(path: Path) -> pd.Series:
    """Accession -> when EDGAR accepted the filing, in New York time (the panel stores UTC)."""
    f = pd.read_parquet(_need(path), columns=["accession", "acceptance_dt"]).drop_duplicates("accession")
    t = pd.to_datetime(f["acceptance_dt"], utc=True, errors="coerce").dt.tz_convert("America/New_York")
    return pd.Series(t.array, index=f["accession"])


def last_session_before(accepted: pd.Timestamp, sessions: List[str]) -> Optional[str]:
    """The newest captured session whose close came before the filing was accepted."""
    if accepted is None or pd.isna(accepted):
        return None
    day = accepted.tz_localize(None)
    ok = [s for s in sessions if pd.Timestamp(s) + CLOSE_ET <= day
          and (day.normalize() - pd.Timestamp(s)).days <= MAX_CAPTURE_AGE_DAYS]
    return ok[-1] if ok else None


def overlap(calls: pd.DataFrame, captures: pd.DataFrame, accepted: pd.Series,
            names: set) -> Dict[str, Any]:
    c = calls[calls["file_date"] >= ARCHIVE_START]
    mine = c[c["symbol"].isin(names)].copy()
    sessions = sorted(captures["session"].unique())
    have = set(map(tuple, captures.loc[captures["straddle"], ["session", "symbol"]].to_numpy()))
    mine["same_day"] = [(d, s) in have for d, s in zip(mine["file_date"], mine["symbol"])]
    mine["before"] = [last_session_before(accepted.get(a), sessions) for a in mine["accession"]]
    mine["usable"] = [b is not None and (b, s) in have for b, s in zip(mine["before"], mine["symbol"])]
    use = mine[mine["usable"]]
    return {"calls": len(c), "run_days": int(c["note_date"].nunique()),
            "calls_on_archived_names": len(mine), "filings_on_archived_names": int(mine["accession"].nunique()),
            "archived_names_seen": int(mine["symbol"].nunique()),
            "calls_with_a_same_day_capture": int(mine["same_day"].sum()),
            "calls_with_a_capture_before_the_filing": len(use),
            "usable_filings": int(use["accession"].nunique()),
            "usable_moves": int(use.drop_duplicates(["symbol", "file_date"]).shape[0]),
            "filings_without_an_acceptance_time": int(mine["accession"].map(
                lambda a: pd.isna(accepted.get(a))).sum()),
            "captured_sessions": len(sessions)}


def yearly_rate(path: Path, names: set) -> Dict[str, Any]:
    """How many filings a year the desk would read on these names, from the research panel."""
    from intelligence.event_call.eightk_feed import ITEM_ALLOWLIST
    h = pd.read_parquet(_need(path), columns=["ticker", "accession", "filing_date", "items"])
    h["year"] = pd.to_datetime(h["filing_date"]).dt.strftime("%Y")
    h = h[h["ticker"].isin(names) & h["year"].isin(RATE_YEARS)]
    h = h.assign(item=h["items"].fillna("").str.split(",")).explode("item")
    h["item"] = h["item"].str.strip()
    h = h[h["item"].isin(ITEM_ALLOWLIST)]
    if h.empty:
        raise CountHalt("the research panel has no filing on the archived names")
    n = len(RATE_YEARS)
    moves = h.drop_duplicates(["ticker", "filing_date"])
    earnings = h[h["item"] == "2.02"].drop_duplicates(["ticker", "filing_date"])
    return {"years": list(RATE_YEARS), "names": int(h["ticker"].nunique()),
            "calls_a_year": round(len(h) / n, 1), "filings_a_year": round(h["accession"].nunique() / n, 1),
            "moves_a_year": round(len(moves) / n, 1), "earnings_moves_a_year": round(len(earnings) / n, 1),
            "moves_by_year": {y: int((moves["year"] == y).sum()) for y in RATE_YEARS}}


def moves_needed_to_add(partial: float, z: float, controls: int = 2, power: float = POWER) -> int:
    """Distinct moves to show a partial rank correlation this large (the desk's score against the
    size of the move, holding the implied move and the filing type fixed)."""
    need = (z + NormalDist().inv_cdf(power)) / math.atanh(partial)
    return math.ceil(RANK_VARIANCE * need ** 2 + 3 + controls)


def moves_needed_to_beat(desk: float, implied: float, between: float, z: float,
                         power: float = POWER) -> int:
    """Distinct moves to show the desk's rank correlation exceeds the implied move's (Steiger's
    test for two correlations sharing the realised move)."""
    mean = (desk + implied) / 2
    psi = between * (1 - 2 * mean ** 2) - 0.5 * mean ** 2 * (1 - 2 * mean ** 2 - between ** 2)
    shared = psi / (1 - mean ** 2) ** 2
    gap = math.atanh(desk) - math.atanh(implied)
    need = (z + NormalDist().inv_cdf(power)) * math.sqrt(2 * (1 - shared)) / gap
    return math.ceil(RANK_VARIANCE * need ** 2 + 3)


def power_table(moves_a_year: float) -> Dict[str, Any]:
    def row(n: int) -> Dict[str, float]:
        return {"moves": n, "years": round(n / moves_a_year, 2)}
    add = {str(p): {"z_2.96": row(moves_needed_to_add(p, Z_PROJECT)),
                    "z_1.96": row(moves_needed_to_add(p, Z_PLAIN))} for p in (0.05, 0.10, 0.15, 0.20, 0.30)}
    beat = {f"{d} vs 0.35": {"z_2.96": row(moves_needed_to_beat(d, 0.35, 0.3, Z_PROJECT)),
                             "z_1.96": row(moves_needed_to_beat(d, 0.35, 0.3, Z_PLAIN))}
            for d in (0.40, 0.45, 0.50)}
    return {"adds_something_the_options_market_did_not_have": add,
            "ranks_better_than_the_options_market": beat,
            "assumed_for_the_second_table": {"implied_move_rank_correlation": 0.35,
                                             "desk_vs_implied_correlation": 0.3}}


def size_lean(calls: pd.DataFrame, caps_path: Path, archived: set, draws: int = 5000) -> Dict[str, Any]:
    """Does `materiality` lean toward bigger companies WITHIN an event type? Descriptive: ranks of
    score and of market cap are centred inside each type; p-value from shuffling scores inside types."""
    caps = {k: v.get("marketCap") for k, v in json.loads(_need(caps_path).read_text()).items()
            if isinstance(v, dict)}
    c = calls.assign(cap=calls["symbol"].map(caps)).dropna(subset=["cap"])
    c = c[c.groupby("event_type")["symbol"].transform("nunique") >= 3].reset_index(drop=True)
    if len(c) < 10:
        return {"calls": len(c), "correlation": None}
    g = c.groupby("event_type")
    size, score = g["cap"].rank(), g["materiality"].rank()
    size = (size - size.groupby(c["event_type"]).transform("mean")).to_numpy()
    score = (score - score.groupby(c["event_type"]).transform("mean")).to_numpy()
    scale = math.sqrt(float(size @ size) * float(score @ score))
    if scale < 1e-12:
        return {"calls": len(c), "correlation": None}
    rng, seen = np.random.default_rng(440), np.empty(draws)
    blocks = [np.flatnonzero(c["event_type"] == t) for t in c["event_type"].unique()]
    for k in range(draws):
        mix = score.copy()
        for b in blocks:
            mix[b] = score[rng.permutation(b)]
        seen[k] = size @ mix / scale
    r = float(size @ score) / scale
    top = c["symbol"].isin(archived)
    return {"calls": len(c), "event_types": len(blocks), "correlation": round(r, 3),
            "p_two_sided": round(float((1 + (np.abs(seen) >= abs(r)).sum()) / (draws + 1)), 4),
            "mean_materiality_archived_megacaps": round(float(c.loc[top, "materiality"].mean()), 3) if top.any() else None,
            "mean_materiality_others": round(float(c.loc[~top, "materiality"].mean()), 3) if (~top).any() else None}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--calls", type=Path, required=True)
    ap.add_argument("--filings", type=Path, required=True)
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--json", type=Path, default=None)
    a = ap.parse_args(argv)
    try:
        listed = json.loads(_need(a.root / UNIVERSE_REL).read_text())["underlyings"]
        names = {u["symbol"] for u in listed if u["kind"] == "stock"}
        calls = load_calls(a.calls)
        rate = yearly_rate(a.root / HISTORY_REL, names)
        out = {"archived_single_names": len(names),
               "overlap": overlap(calls, option_captures(a.root / OPTIONS_REL, names),
                                  filing_times(a.filings), names),
               "rate": rate, "power": power_table(rate["moves_a_year"]),
               "size_lean": size_lean(calls, a.root / CAPS_REL, names)}
    except CountHalt as exc:
        print(f"[T-440][HALT] {exc}", file=sys.stderr)
        return 2
    text = json.dumps(out, indent=2)
    print(text)
    if a.json:
        a.json.write_text(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
