#!/usr/bin/env python
"""Run the rule book — the PM desk's no-model control (15 highest 12-1 momentum S&P 500
stocks, equal weight, re-ranked once a calendar month).

    python -m scripts.run_rule_book              # DRY RUN: print this month's picks, file nothing
    python -m scripts.run_rule_book --file       # file the call if none is filed this month
    python -m scripts.run_rule_book --report     # the record so far, against SPY
    python -m scripts.run_rule_book --plan --equity 100000   # the orders it implies, NOT sent
    python -m scripts.run_rule_book --compare    # PM desk vs rule book vs SPY, same window

Nothing here places an order or calls a model. A filed call lives under
``data/intel/rule_book/calls`` in the PM desk's own format, so the desk's record
(``pm_book.replay``) and order builder (``PMConstructor``) read it unchanged.
Pre-registration: docs/Sources/prereg_rule_book_control_2026-12-07.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from intelligence.pm_desk import pm_book, pm_service  # noqa: E402
from intelligence.rule_book import rule_book as rb  # noqa: E402
from paper_trader.pm_desk_step import as_recorded  # noqa: E402
from scripts import run_pm_desk as desk  # noqa: E402

CONFIG_REL = "config/rule_book.json"
EDGE = "rule_book"
PANEL_DAYS = 430      # calendar days: the 252-session window plus a month of margin


def load_config(root: Path) -> Dict[str, Any]:
    return json.loads((Path(root) / CONFIG_REL).read_text())


def _panel(cfg, root: Path, calls: List[dict], universe: List[str], today: str,
           client: Any) -> Dict[str, pd.Series]:
    if client is None:
        from paper_trader.paper_client import AlpacaPaperClient
        client = AlpacaPaperClient()
    syms = sorted(set(universe) | desk.called_symbols(calls) | {cfg["benchmark"]})
    return desk.fetch_panel(
        client, syms, before=today,
        lookback_days=max(PANEL_DAYS, desk.panel_lookback_days(calls, today)))


def run(root: Path = ROOT, *, file: bool = False, client: Any = None,
        closes: Optional[Dict] = None, universe: Optional[List[str]] = None,
        now: Optional[dt.datetime] = None, out=print) -> Dict[str, Any]:
    """One run. Files at most one call a calendar month, always for the last completed
    session. Returns a small status dict; never places an order."""
    root = Path(root)
    cfg = load_config(root)
    now = now or dt.datetime.now(dt.timezone.utc)
    today = str(now.date())
    calls_dir = str(root / cfg["paths"]["calls_dir"])
    calls, bad = pm_service.load_calls(calls_dir)
    if universe is None:
        universe = desk.resolve_universe(cfg, root, today)
    if closes is None:
        closes = _panel(cfg, root, calls, universe, today, client)
    bench = closes.get(cfg["benchmark"])
    if bench is None or len(bench.dropna()) == 0:
        raise RuntimeError(f"no {cfg['benchmark']} prices — the rule book cannot run")
    as_of = str(bench.dropna().index[-1].date())
    closes = pm_service.closes_upto(closes, as_of)
    status: Dict[str, Any] = {"as_of": as_of, "rule": rb.RULE_VERSION,
                              "prior_calls": len(calls), "bad_call_files": bad}
    stale = (dt.date.fromisoformat(today) - dt.date.fromisoformat(as_of)).days
    if stale > 5:
        status["status"] = f"skipped:stale_prices({stale}d)"
    elif not rb.due(calls, as_of):
        status["status"] = "skipped:already_filed_this_month"
    else:
        stocks = [s for s in universe if s != cfg["benchmark"]]
        try:
            call = rb.build_rule_call(as_of, closes, stocks,
                                      prev_call=calls[-1] if calls else None)
        except ValueError as e:
            status["status"] = "error:no_call"
            out(f"RULE-BOOK  {status['status']} — {e}")
            return status
        status["picks"] = [p["symbol"] for p in call["positions"]]
        if file:
            status["call_path"] = pm_service.persist_call(call, calls_dir)
            status["status"] = "ok"
        else:
            status["status"] = "dry_run"
    out(f"RULE-BOOK  as_of={as_of} rule={rb.RULE_VERSION} status={status['status']} "
        f"picks={status.get('picks', '-')}"
        + ("" if file or status["status"] != "dry_run" else "  (DRY RUN — pass --file to file it)"))
    return status


def report(root: Path = ROOT, *, client: Any = None, closes: Optional[Dict] = None,
           out=print) -> Dict[str, Any]:
    """The record so far against SPY — the same replay the PM desk's record uses, with
    this book's own rules (a monthly call stays in force; nothing is re-sized in between)."""
    root = Path(root)
    cfg = load_config(root)
    calls, bad = pm_service.load_calls(str(root / cfg["paths"]["calls_dir"]))
    if not calls:
        out("RULE-BOOK  no calls filed yet — there is no record")
        return {"n_calls": 0, "bad_call_files": bad}
    today = str(dt.datetime.now(dt.timezone.utc).date())
    if closes is None:
        closes = _panel(cfg, root, calls, [], today, client)
    upto = str(closes[cfg["benchmark"]].dropna().index[-1].date())
    closes, _ = as_recorded(root, desk.load_config(root), closes)
    book = pm_book.replay(calls, closes, upto=upto, benchmark=cfg["benchmark"],
                          band=rb.BAND, max_age_days=rb.MAX_CALL_AGE_DAYS)
    s = book.summary()
    out(f"RULE-BOOK RECORD through {upto}: {s}")
    out("  Plain returns, replayed from the filed calls with 5 bps turnover cost.")
    return {**s, "bad_call_files": bad}


def compare(root: Path = ROOT, *, client: Any = None, closes: Optional[Dict] = None,
            out=print) -> Dict[str, Any]:
    """The three records side by side — the PM desk, the rule book and SPY — over the SAME
    window: from the later of the two books' first calls to the last completed session.
    Plain returns; the pre-registrations say when anything more may be quoted."""
    root = Path(root)
    cfg, desk_cfg = load_config(root), desk.load_config(root)
    rule_calls, _ = pm_service.load_calls(str(root / cfg["paths"]["calls_dir"]))
    desk_calls, _ = pm_service.load_calls(str(root / desk_cfg["paths"]["calls_dir"]))
    if not rule_calls or not desk_calls:
        out(f"COMPARE  nothing to compare yet — PM desk calls: {len(desk_calls)}, "
            f"rule book calls: {len(rule_calls)}")
        return {"desk_calls": len(desk_calls), "rule_calls": len(rule_calls)}
    today = str(dt.datetime.now(dt.timezone.utc).date())
    if closes is None:
        closes = _panel(cfg, root, rule_calls + desk_calls, [], today, client)
    bench = cfg["benchmark"]
    upto = str(closes[bench].dropna().index[-1].date())
    closes, halted = as_recorded(root, desk_cfg, closes)
    books = {
        "desk": pm_book.replay(desk_calls, closes, upto=upto, benchmark=bench, halted=halted),
        "desk_without_stops": pm_book.replay(desk_calls, closes, upto=upto, benchmark=bench,
                                             halted=halted, stops=False),
        "rule_book": pm_book.replay(rule_calls, closes, upto=upto, benchmark=bench,
                                    band=rb.BAND, max_age_days=rb.MAX_CALL_AGE_DAYS)}
    since = max(b.nav.index[0] for b in books.values())

    def ret(series: pd.Series) -> float:
        s = series[series.index >= since]
        return round(float(s.iloc[-1] / s.iloc[0] - 1.0), 4)

    res: Dict[str, Any] = {"since": str(since.date()), "through": upto,
                           "sessions": int((books["desk"].nav.index > since).sum()),
                           "desk": ret(books["desk"].nav),
                           "desk_without_stops": ret(books["desk_without_stops"].nav),
                           "rule_book": ret(books["rule_book"].nav),
                           "spy": ret(books["desk"].bench)}
    res["desk_minus_rule_book"] = round(res["desk"] - res["rule_book"], 4)
    res["desk_minus_spy"] = round(res["desk"] - res["spy"], 4)
    out(f"COMPARE  {res['since']} → {upto} ({res['sessions']} sessions): "
        f"PM desk {res['desk']:+.2%} (without its stops {res['desk_without_stops']:+.2%}) | "
        f"rule book {res['rule_book']:+.2%} | "
        f"SPY {res['spy']:+.2%}")
    out("  Plain returns from the replayed calls, 5 bps turnover cost. One path each: "
        "see the pre-registrations for how little a short window says.")
    return res


def plan(root: Path = ROOT, *, equity: float, client: Any = None,
         closes: Optional[Dict] = None, positions: Optional[Dict[str, int]] = None,
         trade_date: Optional[str] = None, out=print):
    """The orders the call in force implies — printed, never sent."""
    from paper_trader.pm_constructor import rule_book_constructor
    root = Path(root)
    trade_date = trade_date or str(dt.datetime.now(dt.timezone.utc).date())
    con = rule_book_constructor(trade_date=trade_date, root=str(root),
                                calls_dir=load_config(root)["paths"]["calls_dir"])
    if closes is None:
        if client is None:
            from paper_trader.paper_client import AlpacaPaperClient
            client = AlpacaPaperClient()
        closes = desk.fetch_panel(client, list(con.fetch_universe(positions)),
                                  before=trade_date)
    p = con.construct(equity, positions or {}, closes)
    out(f"RULE-BOOK PLAN for {trade_date} (equity ${equity:,.0f}) call_as_of={p.call_as_of} "
        f"reason={p.reject_reason or 'none'}")
    out(f"  {len(p.orders)} order(s), NOT SENT: {[(o.ticker, o.side, o.qty) for o in p.orders]}")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--file", action="store_true",
                    help="file this month's call (default: dry run)")
    ap.add_argument("--report", action="store_true", help="print the record against SPY")
    ap.add_argument("--plan", action="store_true",
                    help="print the orders the call in force implies (sends nothing)")
    ap.add_argument("--compare", action="store_true",
                    help="print the PM desk, the rule book and SPY over the same window")
    ap.add_argument("--equity", type=float, default=100_000.0, help="for --plan")
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args(argv)
    root = Path(a.root)
    if a.report:
        report(root)
    elif a.compare:
        compare(root)
    elif a.plan:
        plan(root, equity=a.equity)
    else:
        st = run(root, file=a.file)
        return 0 if str(st.get("status", "")).split(":")[0] in ("ok", "dry_run", "skipped") else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
