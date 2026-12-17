# paper_trader/baked_data.py
"""How old are the data files built INTO the live image? (T-448)

Everything else the daily run reads is fetched or pulled, and the source register judges its
age. Two items are copied into the image when it is built, and nothing asked how old they
were: the S&P 500 list stood still from 2026-06-02, and the price files behind the agentic
analyst's price tool ended on 2026-05-22, for months, through many rebuilds.

Each item below states the newest date it holds, how old that may get, and what it is for.
Two places ask:
  * the build (``scripts/build_paper_image.sh``) runs this file on the staged copy and
    REFUSES to build when an item is too old;
  * the daily run's source register records the ages and reports an item past its limit.

A limit can be waived only here, with a reason and an END DATE. A waived item is still named
in both places; when the date passes it is a problem again, so a waiver cannot become the
silence it was meant to prevent.

ABSENT is not this module's question: the build already refuses to run without either item
(exits 66 and 67), and the news step has its own guard (T-290c).
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

OK, TOO_OLD, WAIVED, ABSENT, UNDATED = "ok", "too_old", "waived", "absent", "undated"


@dataclass(frozen=True)
class Baked:
    """One file, or one folder of ``*.csv`` files, copied into the image at build time.
    A folder is as old as its OLDEST file: one refreshed file must not hide the others."""
    rel: str
    date_cols: Tuple[str, ...]
    max_age_days: int
    used_for: str
    waived_until: Optional[str] = None
    waived_why: str = ""


BAKED: Tuple[Baked, ...] = (
    Baked("data/universe/sp500_membership_pit.parquet", ("start", "end"), 120,
          "the S&P 500 list: which companies' news is collected, and which filings the event "
          "desk may read (the index changes at least once a quarter)",
          waived_until="2027-01-31",
          waived_why="T-446: the refresh is built and held until the user has read Alpaca's "
                     "terms (2026-12-16)"),
    Baked("data/processed/tr_reconciled", ("Date",), 400,
          "price HISTORY for the agentic analyst's price tool; recent prices come from the "
          "run itself, and the tool states this file's last date in every answer"),
)


def _newest(p: Path, cols: Tuple[str, ...]) -> Optional[dt.date]:
    import pandas as pd
    df = (pd.read_parquet(p, columns=list(cols)) if p.suffix == ".parquet"
          else pd.read_csv(p, usecols=list(cols)))
    got = [pd.to_datetime(df[c], errors="coerce").max() for c in cols]
    got = [g for g in got if pd.notna(g)]
    return max(got).date() if got else None


def state_of(item: Baked, root: Path, as_of: dt.date) -> Dict[str, Any]:
    """The item's age on ``as_of``. Never raises: unreadable is a state (``undated``), and
    it is a problem."""
    p = Path(root) / item.rel
    out: Dict[str, Any] = {"rel": item.rel, "newest": None, "age_days": None,
                           "max_age_days": item.max_age_days, "used_for": item.used_for}
    try:
        files = sorted(p.glob("*.csv")) if p.is_dir() else ([p] if p.is_file() else [])
        if not files:
            return {**out, "state": ABSENT}
        dates = [_newest(f, item.date_cols) for f in files]
    except Exception as exc:          # noqa: BLE001
        return {**out, "state": UNDATED, "why": type(exc).__name__}
    if any(d is None for d in dates):
        return {**out, "state": UNDATED, "why": "a file with no readable date"}
    newest = min(dates)
    out.update(newest=str(newest), age_days=(as_of - newest).days)
    if out["age_days"] <= item.max_age_days:
        return {**out, "state": OK}
    if item.waived_until and as_of <= dt.date.fromisoformat(item.waived_until):
        return {**out, "state": WAIVED, "waived_until": item.waived_until,
                "why": item.waived_why}
    return {**out, "state": TOO_OLD}


def check(root: Path, as_of: dt.date,
          items: Tuple[Baked, ...] = BAKED) -> Tuple[List[Dict[str, Any]], List[str]]:
    """(the state of every item, the problems). Absent is stated, not a problem here."""
    states = [state_of(i, root, as_of) for i in items]
    return states, [line(s) for s in states if s["state"] in (TOO_OLD, UNDATED)]


def line(s: Dict[str, Any]) -> str:
    head = f"built-in data {s['rel']}: {s['state']}"
    if s.get("newest"):
        head += f" — newest {s['newest']}, {s['age_days']}d old (limit {s['max_age_days']}d)"
    if s.get("waived_until"):
        head += f"; waived until {s['waived_until']}"
    return head + (f" ({s['why']})" if s.get("why") else "")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", required=True, help="the folder the image is built from")
    ap.add_argument("--as-of", default=None, help="YYYY-MM-DD (default: today)")
    a = ap.parse_args(argv)
    as_of = dt.date.fromisoformat(a.as_of) if a.as_of else dt.date.today()
    states, problems = check(Path(a.root), as_of)
    for s in states:
        print("[baked-data] " + line(s))
    absent = [s["rel"] for s in states if s["state"] == ABSENT]
    if problems or absent:            # at BUILD time a missing item is also a refusal
        print("[baked-data] REFUSED: " + "; ".join(problems + [f"{r} is missing" for r in absent]),
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
