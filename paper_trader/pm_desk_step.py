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
corrected in place, keeps its first value beside it, and is reported. So a STOP is final only
when a LATER DAY's prices show the same one again, however long ago the session it belongs to;
nothing is spent in between.

Beside the book and its control each row carries ``no_stops`` (T-454): the same filed calls
replayed as if no stop ever sold. It decides nothing, and when it cannot be valued the row is
written without it, as it is without the control.
"""
from __future__ import annotations

import copy
import datetime as _dt
import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from paper_trader import forward_limits as fl

CONFIG_REL = "config/pm_desk.json"
RECORD_REL = "data/state/pm_desk_record.json"
CLOSES_REL = "data/intel/pm_desk/closes.json"
SCHEMA = "pm_desk_record/v1"
MIN_PRICED_SHARE = 0.95       # of the universe, at the last session; below it the fetch is broken
MOVED_TOLERANCE = 0.003       # a past value may differ this much when it is computed again
# A close this near to one of these multiples of the day before looks like a split whose price
# history has not been adjusted yet. The row waits one day; after that the move is believed.
SPLIT_RATIOS = (1.5, 2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 25, 30, 40, 50, 100)
SPLIT_TOLERANCE = 0.03
NO_RUN = "none:no_run"        # the call of a session on which the desk did not run
NOT_ASKED = "none:not_asked"  # ...and of today's, until the call has been made
RUN_DIED = "error:run_died"   # ...and while the model is being asked: what a killed run leaves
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


def _put(p: Path, text: str) -> None:
    """Whole or not at all: a run can be killed at any moment."""
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(text)
    tmp.replace(p)


def _save(root: Path, rec: Dict[str, Any]) -> None:
    _put(Path(root) / RECORD_REL, json.dumps(rec, indent=1))


def _rules(rec: Dict[str, Any], run_cfg: Dict[str, Any]) -> Dict[str, Any]:
    """The card's stops, with the reviews the RECORD has seen and the session each counts from."""
    seen = rec.get("reviews") or {}
    return {**(run_cfg.get("stops") or {}), "drawdown_reviews": sorted(seen), "reviews_seen": seen}


def as_recorded(root: Any, cfg: Dict[str, Any], closes: Dict[str, Any]
                ) -> Tuple[Dict[str, Any], List[Tuple[str, Optional[str]]]]:
    """(closes, halted) for ``pm_book.replay`` of the DESK's calls, for every reader of the
    record: a called name the price source has dropped keeps the closes the desk saw, holdings
    a person settled carry their last worth, and nothing is bought while the record's own rules
    had paused it. A replay without all three is not the record."""
    rec = load_record(Path(root))
    return (settle(known_closes(root, closes), settled(cfg), cfg["benchmark"]),
            fl.pauses(rec["days"], _rules(rec, cfg.get("forward_run") or {})))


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


def check_held(carried: Dict[str, List[str]], closes: Dict[str, Any], upto: str) -> None:
    """Every name carried into a session must still have had prices then, or NotToday. It was
    held INTO the session, so one that is sold in it counts. A name that only missed a day has
    a later close; one whose prices have ended has not, and a person settles it."""
    ended = sorted({s for day, names in carried.items() for s in names
                    if _last_day(closes.get(s)) < day})
    if ended:
        raise NotToday("error:held_name_unpriced",
                       f"no close up to {upto} for held {ended}; if it no longer trades, a person "
                       f"writes its last worth into `forward_run.settled`")
    for s in carried.get(upto, []):
        x = closes[s].dropna()
        if len(x) > 1 and float(x.iloc[-2]) > 0:
            move = float(x.iloc[-1]) / float(x.iloc[-2])
            ratio = max(move, 1 / move) if move > 0 else 0.0
            if any(abs(ratio / k - 1) <= SPLIT_TOLERANCE for k in SPLIT_RATIOS):
                raise NotToday("error:split_suspected",
                               f"held {s} went from {x.iloc[-2]:.2f} to {x.iloc[-1]:.2f}, which "
                               f"looks like an unadjusted split; the row waits one day")


def known_closes(root: Any, closes: Dict[str, Any]) -> Dict[str, Any]:
    """The panel, and for a called name the price source no longer answers for (or answers for
    only in part: it starts later, a ticker given to another company, or ends earlier) the
    closes this desk last saw. They end there, so a holding then waits to be settled and a past
    one keeps its result."""
    import pandas as pd
    p = Path(root) / CLOSES_REL
    out = dict(closes)
    for sym, days in (json.loads(p.read_text()) if p.exists() else {}).items():
        old = pd.Series(list(days.values()), index=pd.to_datetime(list(days)), dtype=float)
        now = closes.get(sym)
        now = now.dropna() if now is not None else old[:0]
        if not len(now) or now.index[0] > old.index[0] or now.index[-1] < old.index[-1]:
            out[sym] = old
    return out


def keep_closes(root: Path, closes: Dict[str, Any], calls: List[dict]) -> None:
    """The closes of every called name since the first call, for ``known_closes``."""
    first = min(str(c["as_of"]) for c in calls)
    names = sorted({str(p["symbol"]).upper() for c in calls for p in c["positions"]})
    kept = {s: {d: v for d, v in by_session(closes[s].dropna()).items() if d >= first}
            for s in names if closes.get(s) is not None}
    _put(Path(root) / CLOSES_REL, json.dumps({s: d for s, d in kept.items() if d}))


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
    the first value beside the new one; a value a row never had (the control could not be
    valued that day) is filled in and marked. Returns what changed (the largest change of
    each value, so one of the comparisons cannot hide the book's own), or None."""
    changed = []
    for key, now in values.items():
        worst = (0.0, "")
        for r in rows:
            if key not in r and r["as_of"] in now:
                r[key], r[f"{key}_filled"] = now[r["as_of"]], True
            gap = abs(now[r["as_of"]] - r[key]) if key in r and r["as_of"] in now else 0.0
            if gap > MOVED_TOLERANCE:
                r.setdefault(f"{key}_first", r[key])
                r[key] = now[r["as_of"]]
                worst = max(worst, (gap, r["as_of"]))
        if worst[1]:
            changed.append(f"{key} on {worst[1]} by {worst[0]:.4f}")
    return (f"a past value changed: {', '.join(changed)}; the record is corrected and keeps "
            f"the first value" if changed else None)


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
             sec_get_text: Optional[Callable] = None,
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
             universe=universe, session=session, sec_get_json=sec_get_json,
             sec_get_text=sec_get_text, out=out)
    except NotToday as e:
        block["status"] = e.status
        block["problems"].append(f"{e}; no row written"
                                 + ("" if block.get("call") else " and no call made"))
    return block


def _run(root: Path, cfg: Dict[str, Any], block: Dict[str, Any], *, now, client, elapsed, cloud,
         closes, universe, session, sec_get_json, sec_get_text, out) -> None:
    from intelligence.pm_desk import pm_book, pm_schema, pm_service
    from intelligence.rule_book import rule_book as rb
    from paper_trader.cloud_state import PM_DESK_STATE
    from scripts import run_pm_desk as desk
    from scripts import run_rule_book as rule

    problems: List[str] = block["problems"]
    run_cfg, bench = cfg["forward_run"], cfg["benchmark"]
    utc = now.astimezone(_dt.timezone.utc) if now.tzinfo else now
    today = str(now.date())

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

    if rows:
        _came_of(rows[-1], desk_calls, _spent(ledger))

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
    panel = known_closes(root, closes)
    closes = settle(panel, ends, bench)
    block["as_of"] = upto

    def trading(book: Any) -> Dict[str, List[str]]:
        return {day: [s for s in names if s not in ends] for day, names in book.carried.items()}

    def control() -> Dict[str, Dict[str, float]]:
        try:
            ctl = pm_book.replay(rule_calls, closes, upto=upto, benchmark=bench, band=rb.BAND,
                                 max_age_days=rb.MAX_CALL_AGE_DAYS)
            check_held(trading(ctl), closes, upto)
        except (ValueError, NotToday) as e:
            problems.append(f"rule book: {e}")
            return {}
        return ({} if ctl.nav is None else
                {"rule_book": by_session(ctl.nav), "rule_book_bench": by_session(ctl.bench)})

    def without_stops(halted: List[Tuple[str, Optional[str]]]
                      ) -> Tuple[Dict[str, Dict[str, float]], List[str]]:
        """({"no_stops": its values}, []) or, when it cannot be valued, ({}, [why])."""
        try:
            kept = pm_book.replay(desk_calls, closes, upto=upto, benchmark=bench, halted=halted,
                                  stops=False)
            check_held(trading(kept), closes, upto)
        except (ValueError, NotToday) as e:
            return {}, [f"the book without stops: {e}"]
        return {"no_stops": by_session(kept.nav)}, []

    def write_row() -> None:
        """Value both books and write the session's row. A call dated ``upto`` starts on the
        next session, so it changes no value here."""
        for day in run_cfg["stops"].get("drawdown_reviews") or []:
            if day not in rec.setdefault("reviews", {}):
                rec["reviews"][day] = upto
                if day < upto:
                    problems.append(f"the review dated {day} reached the desk only now: it buys "
                                    f"again from today's close, not from the day after {day}")
        rules, beside = _rules(rec, run_cfg), control()
        halted = fl.pauses(rows, rules)
        # A value corrected or filled in just now can begin or undo a pause, and a pause changes
        # every value after it: go round until the rows and their own pauses agree. Each pause
        # depends only on the values before it, so one more of them is right every time.
        for _ in range(len(rows) + 3):
            try:
                book = pm_book.replay(desk_calls, closes, upto=upto, benchmark=bench, halted=halted)
            except ValueError as e:
                raise NotToday("error:record_unbuildable", str(e)) from e
            new = copy.deepcopy(rows)
            free, why_not = without_stops(halted)
            values = {"book": by_session(book.nav), "bench": by_session(book.bench),
                      **free, **beside}
            changed = correct(new, values)
            filled = add_rows(new, values, {
                "date": today, "as_of": upto, "call": NOT_ASKED, "cost_usd": 0.0,
                **{k: v[upto] for k, v in values.items()},
                "n_open": len(book.positions), "cash": round(book.cash_weight, 4),
                "n_calls": len(desk_calls), "n_rule_calls": len(rule_calls),
                "spent": round(_spent(ledger), 6)})
            before, halted = halted, fl.pauses(new, rules)
            if halted == before:
                break
        else:
            raise NotToday("error:record_unbuildable", "the rows and their pauses do not agree")
        check_held(trading(book), closes, upto)
        rows[:] = new
        block["stops_fired"] = sum(c["reason"] == "stop" for c in book.closed)
        problems.extend(why_not)
        if changed:
            problems.append(changed)
        if filled:
            problems.append(f"{filled} session(s) without a run were filled in from the replay")
        _save(root, rec)

    # 3. today's value first, then the rules, with it in
    if desk_calls:
        write_row()
    verdict = fl.judge(rows, _rules(rec, run_cfg), today=today, max_days=run_cfg["max_days"])
    seen = rec.pop("breach", None) or {}
    if verdict.state == fl.STOPPED:         # final when a LATER day's prices show the same stop
        rec["breach"] = (seen if seen.get("since") == verdict.since
                         else {"since": verdict.since, "seen": today})
    if verdict.state == fl.ENDED or (verdict.state == fl.STOPPED and rec["breach"]["seen"] < today):
        rec["closed"] = {"state": verdict.state, "why": verdict.why, "since": verdict.since,
                         "on": today}
        _save(root, rec)

    # 4. the paid call
    row_before = dict(rows[-1]) if rows else None

    def before_paying() -> bool:
        """If this run dies while the model answers, the row must say so. It is put back as it
        was the moment the answer is in. What it cost is left to the next run (``_came_of``):
        the ceiling on the ledger now is given back later, and a record that claimed it would
        not fit the ledger again."""
        if row_before is not None:
            rows[-1] = {**row_before, "call": RUN_DIED}
            _save(root, rec)
        return save()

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
                          session=session, sec_get_json=sec_get_json,
                          sec_get_text=sec_get_text, out=out, save=before_paying)
        except Exception as e:   # noqa: BLE001 — the day's row and the save still follow
            st = {"status": f"error:{type(e).__name__}"}
            problems.append(f"desk: raised {type(e).__name__}: {str(e)[:120]}")
        else:
            problems += _problems_of(st, "desk")
        if row_before is not None:
            rows[-1] = row_before
        if st.get("tools_unavailable"):
            problems.append(f"desk tools with no data: {st['tools_unavailable']}")
    block.update(call=st["status"], mode=st.get("mode"), cost_usd=st.get("cost_usd") or 0.0)

    # the control: same stock list without the funds, same prices, files once a month. It costs
    # nothing, so a pause of the desk does not stop it
    had_a_row, filed_before = bool(desk_calls), {c["as_of"] for c in desk_calls}
    desk_calls, bad = pm_service.load_calls(desk_dir)
    new = [p for c in desk_calls if c["as_of"] not in filed_before for p in c["positions"]]
    if desk_calls:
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
        keep_closes(root, panel, desk_calls + rule_calls)
        _save(root, rec)
        row = rows[-1]
        if "rule_book" not in row:
            problems.append("the control has no value today, so the desk cannot be compared "
                            "with it")
        state = rec.get("closed") or {"state": fl.RUNNING if verdict.state == fl.NOT_STARTED
                                      else verdict.state, "why": verdict.why}
        block.update(status=state["state"], why=state["why"], n_days=len(rows), book=row["book"],
                     bench=row["bench"], rule_book=row.get("rule_book"),
                     no_stops=row.get("no_stops"),
                     behind_points=round(fl.behind(row), 2))
        problems += fl.reads_due(rows, run_cfg["reads"], today=today)
        share = fl.voided_share(rows, run_cfg["voided_window"])
        if share is not None and share > float(run_cfg["voided_share"]):
            problems.append(f"{share:.0%} of the last {run_cfg['voided_window']} sessions' calls "
                            f"were voided; fix the cause")
    if not save():
        problems.append("the desk's files were NOT saved outside this machine")


def _came_of(row: Dict[str, Any], calls: List[dict], spent: float) -> None:
    """The last run died with the model's answer outstanding, or before it could save the row.
    The other files say what came of it: what the ledger gained, and whether a call is filed."""
    if row["call"] == RUN_DIED:
        row.update(cost_usd=round(row["cost_usd"] + spent - row["spent"], 6), spent=round(spent, 6))
        if any(c["as_of"] == row["as_of"] for c in calls):
            row["call"] = "ok"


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
        if block.get("no_stops") is not None:
            out += (f", without its stops {block['no_stops'] - 1:+.2%} "
                    f"({block.get('stops_fired', 0)} fired)")
    return out + (f" | PROBLEMS: {block['problems']}" if block.get("problems") else "")
