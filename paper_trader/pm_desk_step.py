# paper_trader/pm_desk_step.py
"""The PM desk's slot in account 1's run (T-450). SWITCHED OFF: ``enabled`` in
config/pm_desk.json is false, and while it is, this step reads one file and returns.

Switched on, each trading day it:
  1. loads the desk's own files, and stops there if any could not be loaded or if they do
     not fit together (a lost file reads as "never happened": the desk would pay again, tell
     the model it holds nothing, or start a stopped test over);
  2. fetches ONE price panel, and stops if it is not complete through the last session;
  3. values both books from the calls already filed, adds the day's row to
     ``data/state/pm_desk_record.json``, and only THEN asks the written rules
     (``forward_limits.judge``) whether the desk may still spend;
  4. makes the desk's call (scripts/run_pm_desk.run), and files the rule book's monthly
     call (its no-model control) once the desk has a call of its own, so both start together;
  5. saves everything outside this machine, the record last.

It places NO order and touches no account: the record is the replay of the filed calls
(docs/Sources/prereg_pm_desk_scorecard_2026-12-07.md). It runs after the trading day's
state is saved and its verdict is sealed, and nothing it returns can change that verdict.

THE RECORD has one row per trading session and fails closed ([NN-FAIL-CLOSED]): when the
desk's book cannot be valued no row is written, the clock ``pm_desk_rolled`` misses that day
and says so, and the next good day fills the gap from the same replay, marked as filled. A
past value that computes differently later (a split the price source had not applied yet) is
corrected in place, keeps its first value beside it, and is reported. A STOP is therefore
final only after a second day's prices have confirmed it; nothing is spent in between.
"""
from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from paper_trader import forward_limits as fl

CONFIG_REL = "config/pm_desk.json"
RECORD_REL = "data/state/pm_desk_record.json"
SCHEMA = "pm_desk_record/v1"
MIN_PRICED_SHARE = 0.95       # of the universe, at the last session; below it the fetch is broken
MOVED_TOLERANCE = 0.003       # a past value may differ this much when it is computed again
# A close this near to one of these multiples of the day before looks like a split whose price
# history has not been adjusted yet. The row waits one day; after that the move is believed.
SPLIT_RATIOS = (1.5, 2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 25, 30, 40, 50, 100)
SPLIT_TOLERANCE = 0.03
NO_RUN = "none:no_run"        # the call of a session on which the desk did not run
NOT_ASKED = "none:not_asked"  # ...and of today's, until the call has been made
_FINE = ("ok", "skipped:already_filed")


class NotToday(RuntimeError):
    """The desk's book cannot be valued today. Nothing is written and nothing is spent."""

    def __init__(self, status: str, why: str):
        super().__init__(why)
        self.status = status


# ── the record file ────────────────────────────────────────────────────────────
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


def as_recorded(root: Any, cfg: Dict[str, Any], closes: Dict[str, Any]
                ) -> Tuple[Dict[str, Any], List[Tuple[str, Optional[str]]]]:
    """(closes, halted) for ``pm_book.replay`` of the DESK's calls, for every reader of the
    record: holdings a person settled carry their last worth, and nothing is bought while the
    record's own rules had paused it. A replay without both is not the record."""
    run_cfg = cfg.get("forward_run") or {}
    return (settle(closes, settled(cfg), cfg["benchmark"]),
            fl.pauses(load_record(Path(root))["days"], run_cfg.get("stops") or {}))


def settled(cfg: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    got = (cfg.get("forward_run") or {}).get("settled") or {}
    return {str(s).upper(): end for s, end in got.items()}


def _spent(ledger: Path) -> float:
    """Everything ever booked on the desk's ledger. RAISES on a line it cannot read."""
    if not ledger.exists():
        return 0.0
    return sum(float(json.loads(x)["cost_usd"]) for x in ledger.read_text().splitlines() if x.strip())


def misfit(rows: List[Dict[str, Any]], *, n_calls: int, n_rule_calls: int,
           spent: float) -> List[str]:
    """What is missing, when the desk's files do not fit together. Each row says how many
    calls and how much spend stood behind it; none of them can ever go down."""
    if not rows:
        # A run can die between the first call and the first row; two calls cannot be there
        # without one.
        return (["calls are filed but the record is gone"] if n_calls > 1 else [])
    last, out = rows[-1], []
    for name, now, then in (("desk calls", n_calls, last["n_calls"]),
                            ("rule book calls", n_rule_calls, last["n_rule_calls"]),
                            ("dollars on the spend ledger", spent, last["spent"])):
        if now < then - 0.005:
            out.append(f"{name}: {now:g} found, {then:g} when the last row was written")
    return out


# ── the day's values ───────────────────────────────────────────────────────────
def _last_day(s: Any) -> str:
    s = s.dropna() if s is not None else []
    return str(s.index[-1].date()) if len(s) else ""


def session_before(today: str) -> str:
    """The last session the exchange completed before ``today``."""
    from core.nyse_calendar import is_session
    d = _dt.date.fromisoformat(today) - _dt.timedelta(days=1)
    while not is_session(d):
        d -= _dt.timedelta(days=1)
    return str(d)


def check_panel(closes: Dict[str, Any], universe: List[str], bench: str, today: str) -> str:
    """The session the panel is complete through, or NotToday. A name whose newest close is
    an older one counts as missing: an old price looks like a day with no move."""
    want, have = session_before(today), _last_day(closes.get(bench))
    if have != want:
        raise NotToday("error:prices", f"the newest {bench} close is {have or 'missing'}, "
                                       f"not {want}")
    fresh = sum(1 for s in universe if _last_day(closes.get(s)) == want)
    if fresh < MIN_PRICED_SHARE * len(universe):
        raise NotToday("error:prices", f"only {fresh} of {len(universe)} names have a close "
                                       f"for {want}")
    return want


def check_held(held: List[str], closes: Dict[str, Any], upto: str) -> None:
    """Every name the book holds must have a believable close on ``upto``, or NotToday."""
    stopped = [s for s in held if _last_day(closes.get(s)) != upto]
    if stopped:
        raise NotToday("error:held_name_unpriced",
                       f"no close on {upto} for held {stopped}; if it no longer trades, a person "
                       f"writes its last worth into `forward_run.settled`")
    for s in held:
        x = closes[s].dropna()
        if len(x) > 1 and float(x.iloc[-2]) > 0:
            move = float(x.iloc[-1]) / float(x.iloc[-2])
            ratio = max(move, 1 / move) if move > 0 else 0.0
            if any(abs(ratio / k - 1) <= SPLIT_TOLERANCE for k in SPLIT_RATIOS):
                raise NotToday("error:split_suspected",
                               f"held {s} went from {x.iloc[-2]:.2f} to {x.iloc[-1]:.2f}, which "
                               f"looks like an unadjusted split; the row waits one day")


def settle(closes: Dict[str, Any], ends: Dict[str, Dict[str, Any]], bench: str) -> Dict[str, Any]:
    """A name whose prices have ended (bought out, delisted) is worth what a person wrote down
    for it, from that date on. Without this the desk would stand still for good."""
    import pandas as pd
    out = dict(closes)
    for sym, end in ends.items():
        day, days, old = pd.Timestamp(end["date"]), closes[bench].dropna().index, closes.get(sym)
        tail = pd.Series(float(end["price"]), index=days[days >= day])
        out[sym] = tail if old is None else pd.concat([old[old.index < day], tail])
    return out


def by_session(series: Any) -> Dict[str, float]:
    return {str(d.date()): round(float(v), 6) for d, v in series.items()}


def correct(rows: List[Dict[str, Any]], values: Dict[str, Dict[str, float]]) -> Optional[str]:
    """Bring recorded values in line with what the same sessions compute to today, keeping
    the first value beside the new one. Returns what changed, or None."""
    worst = (0.0, "")
    for key, now in values.items():
        for r in rows:
            gap = abs(now[r["as_of"]] - r[key]) if key in r and r["as_of"] in now else 0.0
            if gap > MOVED_TOLERANCE:
                r.setdefault(f"{key}_first", r[key])
                r[key] = now[r["as_of"]]
                worst = max(worst, (gap, f"{key} on {r['as_of']}"))
    return (f"a past value changed: {worst[1]} by {worst[0]:.4f}; the record is corrected and "
            f"keeps the first value" if worst[1] else None)


def add_rows(rows: List[Dict[str, Any]], values: Dict[str, Dict[str, float]],
             today_row: Dict[str, Any]) -> int:
    """Add a row for every session since the last one, today's last. Sessions on which the
    desk did not run are filled from the same replay and say so. Returns how many were
    filled. A second run for the same session updates that row."""
    last = rows[-1]["as_of"] if rows else ""
    if last > today_row["as_of"]:
        raise ValueError(f"a row for {today_row['as_of']} would be older than the record's "
                         f"newest ({last})")
    counts = {k: today_row[k] for k in ("n_calls", "n_rule_calls", "spent")}
    missed = [d for d in sorted(values["book"]) if last < d < today_row["as_of"]]
    for d in missed:
        rows.append({"date": today_row["date"], "as_of": d, "call": NO_RUN, "cost_usd": 0.0,
                     "filled": True, **counts,
                     **{k: v[d] for k, v in values.items() if d in v}})
    if last == today_row["as_of"]:
        rows[-1] = {**rows[-1], **today_row, "call": rows[-1]["call"],
                    "cost_usd": rows[-1]["cost_usd"]}
    else:
        rows.append(today_row)
    return len(missed)


# ── one day ────────────────────────────────────────────────────────────────────
def _problems_of(st: Dict[str, Any], who: str) -> List[str]:
    return [f"{who}: {st.get('status')}"] if st.get("status") not in _FINE else []


def run_step(root: Any, *, now: _dt.datetime, client: Any = None,
             elapsed: Callable[[], float] = lambda: 0.0, cloud: Any = None,
             closes: Optional[Dict] = None, universe: Optional[List[str]] = None,
             session: Any = None, sec_get_json: Optional[Callable] = None,
             out: Callable = print) -> Dict[str, Any]:
    """One day of the desk. Returns the block for the heartbeat: ``status`` is "off" while
    the switch is off, else the desk's state or the error that kept it from running;
    ``problems`` is what a person should know. ``elapsed()`` is the age of the whole run in
    seconds; ``cloud`` a CloudState, which loads and saves the desk's files."""
    root = Path(root)
    cfg = json.loads((root / CONFIG_REL).read_text())
    if cfg.get("enabled") is not True:
        return {"status": "off", "problems": []}
    block: Dict[str, Any] = {"as_of": None, "status": "error", "problems": [], "cost_usd": 0.0}
    try:
        _run(root, cfg, block, now=now, client=client, elapsed=elapsed, cloud=cloud, closes=closes,
             universe=universe, session=session, sec_get_json=sec_get_json, out=out)
    except NotToday as e:
        block["status"] = e.status
        block["problems"].append(f"{e}; no row written"
                                 + ("" if block.get("call") else " and no call made"))
    return block


def _run(root: Path, cfg: Dict[str, Any], block: Dict[str, Any], *, now, client, elapsed, cloud,
         closes, universe, session, sec_get_json, out) -> None:
    from intelligence.pm_desk import pm_book, pm_schema, pm_service
    from intelligence.rule_book import rule_book as rb
    from paper_trader.cloud_state import PM_DESK_STATE
    from scripts import run_pm_desk as desk
    from scripts import run_rule_book as rule

    problems: List[str] = block["problems"]
    run_cfg, bench = cfg["forward_run"], cfg["benchmark"]
    utc = now.astimezone(_dt.timezone.utc) if now.tzinfo else now
    today = str(now.date())
    stops, max_days = run_cfg["stops"], run_cfg["max_days"]

    # 1. the desk's own files, all of them or nothing
    lost = cloud.pull_set(PM_DESK_STATE) if cloud is not None else []
    if lost:
        raise NotToday("error:state_not_loaded", f"could not load {lost}")
    rule_cfg = rule.load_config(root)
    desk_dir, rule_dir = (str(root / c["paths"]["calls_dir"]) for c in (cfg, rule_cfg))
    ledger = root / cfg["budget"]["ledger_rel"]
    rec = load_record(root)
    rows: List[Dict[str, Any]] = rec["days"]
    desk_calls, bad = pm_service.load_calls(desk_dir)
    rule_calls, bad2 = pm_service.load_calls(rule_dir)
    wrong = [f"unreadable call file {b}" for b in bad + bad2] + misfit(
        rows, n_calls=len(desk_calls), n_rule_calls=len(rule_calls), spent=_spent(ledger))
    if wrong:
        raise NotToday("error:state_incomplete", "the desk's files do not fit together: "
                                                 + "; ".join(wrong))
    if rec.get("closed"):                           # over: no price fetch, no row, no call
        c = rec["closed"]
        block.update(status=c["state"], why=c["why"], n_days=len(rows))
        problems.append(f"the desk has {c['state']} ({c['why']}, {c['since']}); switch it off "
                        f"and write it up")
        problems += fl.reads_due(rows, run_cfg["reads"], today=today)
        return

    def save() -> bool:
        return cloud is None or cloud.push_set(PM_DESK_STATE) == []

    # 2. one price panel
    if universe is None:
        universe = desk.resolve_universe(cfg, root, today)
    ends = settled(cfg)
    universe = [s for s in universe if s not in ends]        # so the next call must sell it
    if closes is None:
        called = desk.called_symbols(desk_calls) | desk.called_symbols(rule_calls)
        closes = desk.fetch_panel(
            client, sorted(set(universe) | called | {bench}), before=today,
            lookback_days=max(rule.PANEL_DAYS,
                              desk.panel_lookback_days(desk_calls + rule_calls, today)))
    upto = check_panel(closes, universe, bench, today)
    closes = settle(closes, ends, bench)
    block["as_of"] = upto

    def trading(book: Any) -> List[str]:
        return [p["symbol"] for p in book.positions if p["symbol"] not in ends]

    def write_row() -> None:
        """Value both books and write the session's row. A call dated ``upto`` starts on the
        next session, so it changes no value here."""
        halted = fl.pauses(rows, stops)
        try:
            book = pm_book.replay(desk_calls, closes, upto=upto, benchmark=bench, halted=halted)
        except ValueError as e:
            raise NotToday("error:record_unbuildable", str(e)) from e
        check_held(trading(book), closes, upto)
        values = {"book": by_session(book.nav), "bench": by_session(book.bench)}
        try:
            ctl = pm_book.replay(rule_calls, closes, upto=upto, benchmark=bench, band=rb.BAND,
                                 max_age_days=rb.MAX_CALL_AGE_DAYS)
            check_held(trading(ctl), closes, upto)
            if ctl.nav is not None:
                values.update(rule_book=by_session(ctl.nav), rule_book_bench=by_session(ctl.bench))
        except (ValueError, NotToday) as e:
            problems.append(f"rule book: {e}")
        changed = correct(rows, values)
        filled = add_rows(rows, values, {
            "date": today, "as_of": upto, "call": NOT_ASKED, "cost_usd": 0.0,
            **{k: v[upto] for k, v in values.items()},
            "n_open": len(book.positions), "cash": round(book.cash_weight, 4),
            "n_calls": len(desk_calls), "n_rule_calls": len(rule_calls),
            "spent": round(_spent(ledger), 6)})
        if changed:
            problems.append(changed)
        if filled:
            problems.append(f"{filled} session(s) without a run were filled in from the replay")
            if any(p not in halted and p[0] < upto for p in fl.pauses(rows, stops)):
                write_row()                 # a session filled in just now paused the desk:
                return                      # nothing after it may trade
        _save(root, rec)

    # 3. today's value first, then the rules, with it in
    if desk_calls:
        write_row()
    verdict = fl.judge(rows, stops, today=today, max_days=max_days)
    if verdict.state == fl.ENDED or (verdict.state == fl.STOPPED and any(
            r["as_of"] == verdict.since and r["date"] < today for r in rows)):
        rec["closed"] = {"state": verdict.state, "why": verdict.why, "since": verdict.since,
                         "on": today}
        _save(root, rec)

    # 4. the paid call
    age = elapsed()                                 # asked again here: the price fetch took time
    if not verdict.may_spend:
        st: Dict[str, Any] = {"status": f"skipped:{verdict.state}"}
        problems.append(f"no new call, the desk is {verdict.state}: {verdict.why} "
                        f"(since {verdict.since})"
                        + (", to be confirmed with the next session's prices"
                           if verdict.state == fl.STOPPED and not rec.get("closed") else ""))
    elif age > float(run_cfg["latest_start_s"]):
        st = {"status": "skipped:late"}
        problems.append(f"no call: the run was already {age:.0f}s old and the job is killed at "
                        f"a fixed limit")
    else:
        try:
            st = desk.run(root, make_call=True, closes=closes, universe=universe, now=utc,
                          session=session, sec_get_json=sec_get_json, out=out, save=save)
        except Exception as e:   # noqa: BLE001 — the day's row and the save still follow
            st = {"status": f"error:{type(e).__name__}"}
            problems.append(f"desk: raised {type(e).__name__}: {str(e)[:120]}")
        else:
            problems += _problems_of(st, "desk")
        if st.get("tools_unavailable"):
            problems.append(f"desk tools with no data: {st['tools_unavailable']}")
    block.update(call=st["status"], mode=st.get("mode"), cost_usd=st.get("cost_usd") or 0.0)

    # the control: same stock list without the funds, same prices, files once a month
    had_a_row = bool(desk_calls)
    desk_calls, bad = pm_service.load_calls(desk_dir)
    new = [p for c in desk_calls if c["as_of"] == upto for p in c["positions"]]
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
    if st.get("cost_usd"):          # what was paid for is saved before anything else can fail
        save()

    # 5. finish the row, and stop on the one thing a call itself can break
    if not desk_calls:
        problems.append("no call is filed yet, so there is no record to add to")
    else:
        if not had_a_row:
            write_row()
        _note_call(rows[-1], st["status"], block["cost_usd"])
        rows[-1].update(n_calls=len(desk_calls), n_rule_calls=len(rule_calls),
                        spent=round(_spent(ledger), 6))
        broken = bad + sorted({p["symbol"] for p in new if p["symbol"] not in universe
                               or p["target_weight"] > pm_schema.MAX_WEIGHT + 1e-9})
        if broken:
            rec["closed"] = {"state": fl.STOPPED, "since": upto, "on": today,
                             "why": f"a filed call breaks the mandate (a name outside the "
                                    f"universe, a weight above the cap, or not valid): {broken}"}
            problems.append(rec["closed"]["why"])
        _save(root, rec)
        row = rows[-1]
        if "rule_book" not in row:
            problems.append("the control has no value today, so the desk cannot be compared "
                            "with it")
        state = rec.get("closed") or {"state": fl.RUNNING if verdict.state == fl.NOT_STARTED
                                      else verdict.state, "why": verdict.why}
        block.update(status=state["state"], why=state["why"], n_days=len(rows), book=row["book"],
                     bench=row["bench"], rule_book=row.get("rule_book"),
                     behind_points=round(fl.behind(row), 2))
        problems += fl.reads_due(rows, run_cfg["reads"], today=today)
        share = fl.voided_share(rows, run_cfg["voided_window"])
        if share is not None and share > float(run_cfg["voided_share"]):
            problems.append(f"{share:.0%} of the last {run_cfg['voided_window']} sessions' calls "
                            f"were voided; fix the cause")
    if not save():
        problems.append("the desk's files were NOT saved outside this machine")


def _note_call(row: Dict[str, Any], status: str, cost: float) -> None:
    """What came of the session's call. A second run adds what it paid, and its "nothing to
    do" does not hide what the first run's call came to."""
    if row["call"].startswith(("none:", "skipped:late")) or not status.startswith("skipped:"):
        row["call"] = status
    row["cost_usd"] = round(row["cost_usd"] + cost, 6)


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
