# paper_trader/pm_desk_step.py
"""The PM desk's slot in account 1's run (T-450). SWITCHED OFF: ``enabled`` in
config/pm_desk.json is false, and while it is, this step reads one file and returns.

Switched on, each trading day it:
  1. asks the record whether the desk may still spend (``forward_limits.judge``);
  2. fetches ONE price panel and uses it for everything below;
  3. makes the desk's call (scripts/run_pm_desk.run), and files the rule book's monthly
     call (its no-model control) once the desk has a call of its own, so both start together;
  4. replays both books and appends one dated row to ``data/state/pm_desk_record.json``;
  5. saves the state again, because a paid call that is lost is paid for and gone.

It places NO order and touches no account: the record is the replay of the filed calls
(docs/Sources/prereg_pm_desk_scorecard_2026-12-07.md). It runs after the trading day's
state is saved and its verdict is sealed, and nothing it returns can change that verdict.

FAIL-CLOSED on the record ([NN-FAIL-CLOSED]): when the desk's book cannot be built no row
is written, so the clock ``pm_desk_rolled`` misses that day and says so. A row is never
written with a blank or a carried-forward value (the T-425 book did, for 88 days).
"""
from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from paper_trader import forward_limits as fl

CONFIG_REL = "config/pm_desk.json"
RECORD_REL = "data/state/pm_desk_record.json"
SCHEMA = "pm_desk_record/v1"
MIN_PRICED_SHARE = 0.95       # of the universe; below this the price fetch is broken
MOVED_TOLERANCE = 0.003       # a past value may differ this much when it is computed again
_FINE = ("ok", "skipped:already_filed")


def load_record(root: Path) -> Dict[str, Any]:
    """The record, or an empty one when none exists. RAISES on a file that is there and
    cannot be read: starting again over a damaged record would erase it."""
    p = Path(root) / RECORD_REL
    if not p.exists():
        return {"_schema": SCHEMA, "days": []}
    rec = json.loads(p.read_text())
    if not isinstance(rec, dict) or rec.get("_schema") != SCHEMA \
            or not isinstance(rec.get("days"), list):
        raise ValueError(f"{RECORD_REL} is not a {SCHEMA} file")
    return rec


def _save(root: Path, rec: Dict[str, Any]) -> None:
    p = Path(root) / RECORD_REL
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(rec, indent=1))
    tmp.replace(p)


def append_row(rec: Dict[str, Any], row: Dict[str, Any]) -> None:
    """Add today's row; a second run on the same date replaces that date's row. A row
    older than the newest one is refused: the record only moves forward."""
    days = rec["days"]
    if days and days[-1]["date"] == row["date"]:
        days[-1] = row
    elif days and days[-1]["date"] > row["date"]:
        raise ValueError(f"row dated {row['date']} is older than the record's newest "
                         f"({days[-1]['date']})")
    else:
        days.append(row)


def moved(rows: List[Dict[str, Any]], nav: Any) -> Optional[str]:
    """A value recorded earlier should come out the same when it is computed again today.
    When it does not, a past price changed under the record; say where and by how much."""
    now = {str(d.date()): float(v) for d, v in nav.items()}
    gaps = [(abs(now[r["as_of"]] - r["book"]), r["as_of"]) for r in rows if r["as_of"] in now]
    worst = max(gaps, default=(0.0, ""))
    return (f"the desk's value for {worst[1]} now computes {worst[0]:.4f} away from what was "
            f"recorded that day: a past price changed" if worst[0] > MOVED_TOLERANCE else None)


def _problems_of(st: Dict[str, Any], who: str) -> List[str]:
    out = [f"{who}: {st.get('status')}"] if st.get("status") not in _FINE else []
    if st.get("bad_call_files"):
        out.append(f"{who}: unreadable call files {st['bad_call_files'][:3]}")
    return out


def run_step(root: Any, *, now: _dt.datetime, client: Any = None, elapsed_s: float = 0.0,
             push: Optional[Callable[[], Any]] = None, closes: Optional[Dict] = None,
             universe: Optional[List[str]] = None, session: Any = None,
             sec_get_json: Optional[Callable] = None, out: Callable = print) -> Dict[str, Any]:
    """One day of the desk. Returns the block for the heartbeat: ``status`` is "off" while
    the switch is off, else the desk's state; ``problems`` is what a person should know."""
    root = Path(root)
    cfg = json.loads((root / CONFIG_REL).read_text())
    if cfg.get("enabled") is not True:
        return {"status": "off", "problems": []}

    from intelligence.pm_desk import pm_book, pm_service
    from intelligence.rule_book import rule_book as rb
    from scripts import run_pm_desk as desk
    from scripts import run_rule_book as rule

    run_cfg, today = cfg["forward_run"], str(now.date())
    utc = now.astimezone(_dt.timezone.utc) if now.tzinfo else now
    rec = load_record(root)
    rows = rec["days"]
    # yesterday's rows decide whether today may spend; today's own row is judged afterwards
    verdict = fl.judge([r for r in rows if r["date"] < today], run_cfg["stops"], today=today,
                       max_days=run_cfg["max_days"])
    problems: List[str] = []
    block: Dict[str, Any] = {"as_of": None, "status": verdict.state, "why": verdict.why,
                             "problems": problems, "cost_usd": 0.0}
    if verdict.state in (fl.STOPPED, fl.ENDED):     # over: no price fetch, no row, no call
        problems.append(f"the desk has {verdict.state} ({verdict.why}, {verdict.since}); "
                        f"switch it off and write it up")
        return block

    rule_cfg = rule.load_config(root)
    desk_dir = str(root / cfg["paths"]["calls_dir"])
    rule_dir = str(root / rule_cfg["paths"]["calls_dir"])
    desk_calls, rule_calls = (pm_service.load_calls(d)[0] for d in (desk_dir, rule_dir))
    if universe is None:
        universe = desk.resolve_universe(cfg, root, today)
    if closes is None:
        called = desk.called_symbols(desk_calls) | desk.called_symbols(rule_calls)
        closes = desk.fetch_panel(
            client, sorted(set(universe) | called | {cfg["benchmark"]}), before=today,
            lookback_days=max(rule.PANEL_DAYS,
                              desk.panel_lookback_days(desk_calls + rule_calls, today)))
    priced = sum(1 for s in universe if s in closes and len(closes[s]))
    if priced < MIN_PRICED_SHARE * len(universe):
        problems.append(f"only {priced} of {len(universe)} names have prices; no call made")
        block["status"] = "error:prices"
        return block

    # the paid call
    if not verdict.may_spend:
        st: Dict[str, Any] = {"status": f"skipped:{verdict.state}"}
        problems.append(f"no new call: {verdict.why} (since {verdict.since})")
    elif elapsed_s > float(run_cfg["latest_start_s"]):
        st = {"status": "skipped:late"}
        problems.append(f"no call: the run was already {elapsed_s:.0f}s old and the job is "
                        f"killed at a fixed limit")
    else:
        st = desk.run(root, make_call=True, closes=closes, universe=universe, now=utc,
                      session=session, sec_get_json=sec_get_json, out=out)
        problems += _problems_of(st, "desk")
        if st.get("tools_unavailable"):
            problems.append(f"desk tools with no data: {st['tools_unavailable']}")
    block.update(call=st.get("status"), mode=st.get("mode"), cost_usd=st.get("cost_usd") or 0.0)
    if push is not None and block["cost_usd"] > 0 and push() is not True:
        problems.append("the paid call was NOT saved outside this machine")

    # the control: same stock list without the funds, same prices, files once a month
    desk_calls = pm_service.load_calls(desk_dir)[0]
    if desk_calls and verdict.may_spend:
        funds = {str(s).upper() for s in cfg["universe"].get("extra", [])}
        try:
            rst = rule.run(root, file=True, closes=closes, now=utc, out=out,
                           universe=[s for s in universe if s not in funds])
            if rst["status"] != "skipped:already_filed_this_month":
                problems += _problems_of(rst, "rule book")
        except Exception as e:   # noqa: BLE001 — the control must not cost the desk its row
            problems.append(f"rule book: raised {type(e).__name__}: {str(e)[:120]}")
    rule_calls = pm_service.load_calls(rule_dir)[0]

    # the record
    if not desk_calls:
        problems.append("no call is filed yet, so there is no record to add to")
        return block
    bench = cfg["benchmark"]
    upto = str(closes[bench].dropna().index[-1].date())
    book = pm_book.replay(desk_calls, closes, upto=upto, benchmark=bench)   # raises if unpriced
    row: Dict[str, Any] = {
        "date": today, "as_of": upto, "call": st.get("status"),
        "book": round(float(book.nav.iloc[-1]), 6), "bench": round(float(book.bench.iloc[-1]), 6),
        "n_open": len(book.positions), "cash": round(book.cash_weight, 4),
        "cost_usd": block["cost_usd"]}
    if rows and rows[-1]["date"] == today:          # a second run today: keep what the first paid
        row["cost_usd"] += rows[-1]["cost_usd"]
        if row["call"] == "skipped:already_filed":
            row["call"] = rows[-1]["call"]
    try:
        ctl = pm_book.replay(rule_calls, closes, upto=upto, benchmark=bench, band=rb.BAND,
                             max_age_days=rb.MAX_CALL_AGE_DAYS)
        if ctl.nav is not None:
            row["rule_book"] = round(float(ctl.nav.iloc[-1]), 6)
            row["rule_book_bench"] = round(float(ctl.bench.iloc[-1]), 6)
    except ValueError as e:
        problems.append(f"rule book: {e}")
    if "rule_book" not in row:
        problems.append("the control has no value today, so the desk cannot be compared with it")
    past = moved([r for r in rows if r["date"] < today], book.nav)
    if past:
        problems.append(past)
    append_row(rec, row)
    _save(root, rec)

    # the written rules, with today's row in
    after = fl.judge(rows, run_cfg["stops"], today=today, max_days=run_cfg["max_days"])
    if after.state != verdict.state and after.state not in (fl.RUNNING, fl.NOT_STARTED):
        problems.append(f"the desk is now {after.state}: {after.why}")
    problems += fl.reads_due(rows, run_cfg["reads"], today=today)
    share = fl.voided_share(rows, run_cfg["voided_window"])
    if share is not None and share > float(run_cfg["voided_share"]):
        problems.append(f"{share:.0%} of the last {run_cfg['voided_window']} calls were voided; "
                        f"fix the cause")
    block.update(status=after.state, why=after.why, as_of=upto, n_days=len(rows),
                 book=row["book"], bench=row["bench"], rule_book=row.get("rule_book"),
                 behind_points=round(fl.behind(row), 2))
    if push is not None and push() is not True:
        problems.append("today's record row was NOT saved outside this machine")
    return block


def step_line(block: Dict[str, Any]) -> str:
    """One printed line for the run's log."""
    if block.get("status") == "off":
        return "off (config/pm_desk.json `enabled` is false)"
    out = f"{block.get('status')} call={block.get('call')} cost=${block.get('cost_usd', 0):.2f}"
    if block.get("book") is not None:
        out += (f" day {block['n_days']}: desk {block['book'] - 1:+.2%}, rule book "
                + (f"{block['rule_book'] - 1:+.2%}" if block.get("rule_book") is not None else "-")
                + f", SPY {block['bench'] - 1:+.2%}")
    return out + (f" | PROBLEMS: {block['problems']}" if block.get("problems") else "")
