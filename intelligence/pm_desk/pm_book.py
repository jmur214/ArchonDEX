"""The PM desk's record: what its calls would have earned against SPY, the rule-based
stops, and what the book holds now.

Everything here is a PURE function of (the filed calls, a daily close panel). No broker,
no model, no clock. Three users read it and must agree, so they share this one file:

  * pm_service shows the model its own book and track record before each call;
  * paper_trader/pm_constructor turns the latest call into orders;
  * the scorecard reads the replayed NAV against SPY.

TIMING (one convention, used everywhere). A call with ``as_of = d`` saw closes through
session ``d``. Its orders go in on the NEXT session and this record marks them at that
session's close, so the call starts earning the session after that. A stop is observed
on a close and exits on the next session's close. The paper account's real fills are the
other record; this one exists so the desk has a number that does not depend on account
plumbing, and so the model can be shown its own results from the first week.

STOPS are applied by rule every session, with no model call: a position is stopped when
any close after its entry reference date is at or below
``reference × (1 − stop_loss_pct)``. The reference is read from the CURRENT price panel
at ``entry_ref_date`` rather than from the price stamped on the call — the panel is
split- and dividend-adjusted, and after a split a stamped price would sit on the old
basis and fire a false stop. The stamped price stays on the call as the record of what
the model saw.

A stale call (older than ``max_age_days``) is not acted on: nothing is bought or
rebalanced, stops still fire. A halt never liquidates (cost_governor's rule).

WITHOUT THE STOPS (``replay(..., stops=False)``, T-454) is a comparison and decides nothing:
the same calls, costs, band and pauses, except that a stop never sells. The desk may not list
a stopped name again for some sessions, so the name leaves the next call without the model
having chosen to sell it; that name alone is kept, at the weight it has drifted to, until a
call lists it again or its own ``review_by`` date has passed. See ``_targets_without_stops``.
"""
from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pandas as pd

BENCHMARK = "SPY"
REBALANCE_BAND = 0.02        # a held name is re-sized only when it is this far off target
COST_BPS = 5.0               # per unit of turnover, charged in the replay
MAX_CALL_AGE_DAYS = 10       # calendar days; a week's review plus slack
STOP_COOLOFF_SESSIONS = 5    # a stopped name cannot be bought back inside this window


def _ts(day: Any) -> pd.Timestamp:
    return pd.Timestamp(str(day)[:10])


def last_close(series: Optional[pd.Series], upto: Any) -> Optional[float]:
    """The last close at or before ``upto``; None when there is none or it is not positive."""
    if series is None or len(series) == 0:
        return None
    s = series[series.index <= _ts(upto)].dropna()
    if len(s) == 0:
        return None
    px = float(s.iloc[-1])
    return px if px > 0 else None


def stop_date(position: Dict[str, Any], series: Optional[pd.Series],
              upto: Any) -> Optional[str]:
    """The first session after the entry reference date, at or before ``upto``, whose
    close is at or below the stop level; None if the stop has not been hit (or the
    position cannot be priced — an unpriceable stop is reported by the caller, not
    assumed hit)."""
    ref_date = position.get("entry_ref_date")
    stop = (position.get("exit") or {}).get("stop_loss_pct")
    if not ref_date or stop is None or series is None or len(series) == 0:
        return None
    ref = last_close(series, ref_date) or position.get("entry_ref_price")
    if not ref:
        return None
    win = series[(series.index > _ts(ref_date)) & (series.index <= _ts(upto))].dropna()
    hit = win[win <= float(ref) * (1.0 - float(stop))]
    return str(hit.index[0].date()) if len(hit) else None


def call_age_days(call: Dict[str, Any], day: Any) -> Optional[int]:
    try:
        return (_dt.date.fromisoformat(str(day)[:10])
                - _dt.date.fromisoformat(str(call["as_of"])[:10])).days
    except Exception:   # noqa: BLE001
        return None


def effective_call(calls: List[Dict[str, Any]], day: Any) -> Optional[Dict[str, Any]]:
    """The latest call filed strictly before ``day`` (look-ahead impossible)."""
    d = str(day)[:10]
    elig = [c for c in calls if str(c.get("as_of", ""))[:10] < d]
    return max(elig, key=lambda c: str(c["as_of"])) if elig else None


def last_specs(calls: List[Dict[str, Any]], day: Any) -> Dict[str, Dict[str, Any]]:
    """{symbol: the position spec it was LAST listed with} over calls filed strictly before
    ``day``. A held name keeps its exit rule after a later call stops listing it."""
    d = str(day)[:10]
    out: Dict[str, Dict[str, Any]] = {}
    for c in sorted((c for c in calls if str(c.get("as_of", ""))[:10] < d),
                    key=lambda c: str(c["as_of"])):
        for p in c.get("positions", []) or []:
            out[str(p["symbol"]).upper()] = p
    return out


def live_targets(call: Dict[str, Any], closes: Dict[str, pd.Series],
                 upto: Any) -> Tuple[Dict[str, float], Dict[str, str]]:
    """(targets, stopped) for a call given closes through ``upto``:
    ``targets`` = {symbol: weight} for positions whose stop has NOT been hit;
    ``stopped`` = {symbol: stop date} for those that have."""
    targets: Dict[str, float] = {}
    stopped: Dict[str, str] = {}
    for p in call.get("positions", []) or []:
        sym = str(p.get("symbol", "")).upper()
        sd = stop_date(p, closes.get(sym), upto)
        if sd is not None:
            stopped[sym] = sd
        else:
            targets[sym] = float(p.get("target_weight", 0.0))
    return targets, stopped


def banded_weights(targets: Dict[str, float], current: Dict[str, float],
                   band: float = REBALANCE_BAND) -> Dict[str, float]:
    """The weights to trade TO. A name being opened or closed trades in full; a name
    already held moves only when it is more than ``band`` off its target — otherwise
    price drift alone would generate a small order in every name every day."""
    out: Dict[str, float] = {}
    for sym in set(targets) | set(current):
        tgt, cur = float(targets.get(sym, 0.0)), float(current.get(sym, 0.0))
        if tgt <= 0.0:
            new = 0.0
        elif cur <= 0.0 or abs(tgt - cur) > band:
            new = tgt
        else:
            new = cur
        if new > 0.0:
            out[sym] = new
    buying = any(w > float(current.get(s, 0.0)) + 1e-12 for s, w in out.items())
    if buying and sum(out.values()) > 1.0 + 1e-9:
        # Winners left alone inside the band plus a loser topped up to its full target can
        # ask for more than the book holds (five names at 20%, one falls 30%: 105%). The
        # targets themselves always fit (the schema caps their sum at 1), so when a PURCHASE
        # would not be funded, trade to the targets — the top-up is paid for by trimming the
        # rest. A book that is a hair over 100% with nothing to buy (a full book filled a
        # little above the price it was sized at) is left alone: re-trading every name the
        # next day to recover a fraction of a percent is churn, not a repair.
        return {s: float(w) for s, w in targets.items() if float(w) > 0.0}
    return out


@dataclass
class BookState:
    as_of: str
    positions: List[Dict[str, Any]] = field(default_factory=list)   # held at the close of as_of
    closed: List[Dict[str, Any]] = field(default_factory=list)      # finished round trips
    pending_stops: Dict[str, str] = field(default_factory=dict)     # observed, exit next session
    nav: Optional[pd.Series] = None
    bench: Optional[pd.Series] = None
    cash_weight: float = 1.0
    stale_call: bool = False
    n_calls: int = 0
    carried: Dict[str, List[str]] = field(default_factory=dict)     # {session: held INTO it}

    def summary(self) -> Dict[str, Any]:
        """Headline numbers for the model's bundle. Plain returns only — no risk-adjusted
        figure is quoted here, so nothing needs a confidence interval this early."""
        out: Dict[str, Any] = {"as_of": self.as_of, "n_calls": self.n_calls,
                               "n_open": len(self.positions), "n_closed": len(self.closed),
                               "cash_weight": round(self.cash_weight, 4)}
        if self.nav is not None and len(self.nav) > 1:
            out["sessions"] = int(len(self.nav) - 1)
            out["since"] = str(self.nav.index[0].date())
            out["book_return"] = round(float(self.nav.iloc[-1] / self.nav.iloc[0] - 1.0), 4)
            out["spy_return"] = round(float(self.bench.iloc[-1] / self.bench.iloc[0] - 1.0), 4)
            out["excess_return"] = round(out["book_return"] - out["spy_return"], 4)
        if self.closed:
            beat = [c for c in self.closed if c.get("excess_return") is not None]
            if beat:
                out["closed_beating_spy"] = (
                    f"{sum(1 for c in beat if c['excess_return'] > 0)} of {len(beat)}")
        return out

    def recently_stopped(self, sessions: List[pd.Timestamp],
                         cooloff: int = STOP_COOLOFF_SESSIONS) -> Dict[str, str]:
        """{symbol: stop date} for stops inside the cool-off window ending at as_of."""
        out = dict(self.pending_stops)
        upto = [s for s in sessions if s <= _ts(self.as_of)]
        window_start = upto[-cooloff] if len(upto) >= cooloff else (upto[0] if upto else None)
        for c in self.closed:
            if c.get("reason") == "stop" and window_start is not None \
                    and _ts(c["exit_date"]) >= window_start:
                out[c["symbol"]] = c["exit_date"]
        return out


def replay(calls: List[Dict[str, Any]], closes: Dict[str, pd.Series], *, upto: Any,
           benchmark: str = BENCHMARK, band: float = REBALANCE_BAND,
           cost_bps: float = COST_BPS,
           max_age_days: int = MAX_CALL_AGE_DAYS,
           halted: Sequence[Tuple[str, Optional[str]]] = (),
           stops: bool = True) -> BookState:
    """Replay every filed call through the close panel and return the book at ``upto``.
    ``stops=False`` is the comparison described at the top of this file, not the record.

    ``halted`` is the record's own pauses (``forward_limits.pauses``): on sessions after the
    first date, up to and including the second (or with no end), nothing trades but stops.

    RAISES ValueError ([NN-FAIL-CLOSED]) when the panel cannot carry the record:
      * the benchmark has no prices — the record is "against SPY";
      * the panel starts after the first call — the book would read as empty and the model
        would be told it holds nothing;
      * a called name has no close at its call date — replaying around it would leave the
        name out of the book and silently rewrite the return.
    A caller that wants a record fetches every called name back to the first call."""
    bench = closes.get(benchmark)
    if bench is None or len(bench.dropna()) == 0:
        raise ValueError(f"no {benchmark} closes — the PM record cannot be built")
    calls = sorted((c for c in calls if c.get("as_of")), key=lambda c: str(c["as_of"]))
    state = BookState(as_of=str(upto)[:10], n_calls=len(calls))
    if not calls:
        return state
    sessions = [s for s in bench.dropna().index if s <= _ts(upto)]
    first = _ts(calls[0]["as_of"])
    start = [s for s in sessions if s <= first]
    run = [s for s in sessions if s > first]
    if not start:
        raise ValueError(f"the price panel starts after the first call "
                         f"({calls[0]['as_of']}) — the PM record cannot be built")
    unpriced = sorted({str(p["symbol"]).upper()
                       for c in calls if _ts(c["as_of"]) <= _ts(upto)
                       for p in c.get("positions", []) or []
                       if last_close(closes.get(str(p["symbol"]).upper()), c["as_of"]) is None})
    if unpriced:
        raise ValueError(f"no closes for called names {unpriced} — the PM record cannot "
                         f"be built")
    nav, cash = 1.0, 1.0
    val: Dict[str, float] = {}
    opened: Dict[str, Dict[str, Any]] = {}
    # The last position spec each name was listed with. A held name keeps its exit rule
    # even when a later call stops listing it — which is exactly what happens when the
    # desk's firewall drops a stopped name from the next call: without this the exit would
    # be labelled an ordinary sale and the cool-off would never see it.
    spec: Dict[str, Dict[str, Any]] = {}
    left_out: Dict[str, Any] = {}        # {held name: the date of the call that first left it out}
    nav_pts: List[Tuple[pd.Timestamp, float]] = [(start[-1], 1.0)]
    prev = start[-1]

    def px(sym: str, day: pd.Timestamp) -> Optional[float]:
        return last_close(closes.get(sym), day)

    for day in run:
        state.carried[str(day.date())] = sorted(val)
        # 1. earn the session on what was held at the previous close
        for sym in list(val):
            p0, p1 = px(sym, prev), px(sym, day)
            if p0 and p1:
                val[sym] *= p1 / p0
        nav = cash + sum(val.values())
        # 2. the call in force for a fill today, and its stops as of the previous close
        call = effective_call(calls, day)
        cur_w = {s: v / nav for s, v in val.items()} if nav > 0 else {}
        held_stops = _held_stops(val, spec, closes, prev)
        stopped: Dict[str, str] = {}
        if call is None:
            new_w = cur_w
        else:
            listed = {str(p["symbol"]).upper(): p for p in call.get("positions", []) or []}
            spec.update(listed)
            left_out = {s: left_out.get(s, call["as_of"]) for s in cur_w if s not in listed}
            targets, stopped = live_targets(call, closes, prev)
            stopped = {**held_stops, **stopped}
            if not stops:
                hit = {s: cur_w[s] for s, d in left_out.items()
                       if stop_date(spec.get(s) or {}, closes.get(s), d) is not None}
                targets = _targets_without_stops(call, hit, spec, day)
                held_stops = stopped = {}
            age = call_age_days(call, day)
            stale = age is None or age > max_age_days or _halted(day, halted)
            if stale:      # act on nothing but the stops
                targets = {s: w for s, w in cur_w.items() if s not in stopped}
                new_w = dict(targets)
            else:
                new_w = banded_weights(targets, cur_w, band)
        # 3. trade at today's close, charge turnover
        turnover = sum(abs(new_w.get(s, 0.0) - cur_w.get(s, 0.0))
                       for s in set(new_w) | set(cur_w))
        nav -= turnover * cost_bps / 1e4 * nav
        for sym in set(new_w) | set(cur_w):
            was, now = cur_w.get(sym, 0.0), new_w.get(sym, 0.0)
            if was <= 0.0 < now:
                opened[sym] = {"entry_date": str(day.date()), "entry_px": px(sym, day),
                               "bench_px": px(benchmark, day)}
            elif now <= 0.0 < was:
                o = opened.pop(sym, {})
                state.closed.append(_round_trip(
                    sym, o, str(day.date()), px(sym, day), px(benchmark, day),
                    "stop" if sym in stopped or sym in held_stops else "sold"))
        val = {s: w * nav for s, w in new_w.items()}
        cash = nav - sum(val.values())
        nav_pts.append((day, nav))
        prev = day

    last = effective_call(calls, _ts(upto) + pd.Timedelta(days=1))
    by_sym = {str(p["symbol"]).upper(): p for p in (last or {}).get("positions", []) or []}
    # pending = stopped on a close AND still held (the exit is next session). A name the
    # call still lists but that was sold on its stop earlier is not pending.
    state.pending_stops = _held_stops(val, spec, closes, upto) if stops else {}
    if last is not None:
        age = call_age_days(last, upto)
        state.stale_call = age is None or age > max_age_days
    for sym, v in sorted(val.items()):
        o, p = opened.get(sym, {}), by_sym.get(sym) or spec.get(sym, {})
        state.positions.append(_open_row(sym, v / nav if nav > 0 else 0.0, o, p,
                                         px(sym, upto), px(benchmark, upto),
                                         closes.get(sym), state.pending_stops.get(sym)))
    state.cash_weight = cash / nav if nav > 0 else 1.0
    idx = pd.DatetimeIndex([d for d, _ in nav_pts])
    state.nav = pd.Series([v for _, v in nav_pts], index=idx)
    b = bench.reindex(idx).ffill()
    state.bench = b / float(b.iloc[0])
    return state


def _targets_without_stops(call: Dict[str, Any], hit: Dict[str, float],
                           spec: Dict[str, Dict[str, Any]],
                           day: pd.Timestamp) -> Dict[str, float]:
    """The call's own weights, plus ``hit``: the held names whose stop had been hit when a call
    first left them out, at the weight they have drifted to, until their review date. Those are
    left alone; when the two come to more than the book, the call's weights are scaled down to
    what the kept names leave. (Scaling both would sell a little of every kept name every day.)"""
    listed = {str(p["symbol"]).upper(): float(p.get("target_weight", 0.0))
              for p in call.get("positions", []) or []}
    kept = {s: w for s, w in hit.items()
            if day <= _ts((spec[s].get("exit") or {}).get("review_by") or day)}
    room, asked = 1.0 - sum(kept.values()), sum(listed.values())
    if asked > room:
        listed = {s: w * max(room, 0.0) / asked for s, w in listed.items()}
    return {**listed, **kept}


def _halted(day: pd.Timestamp, halted: Sequence[Tuple[str, Optional[str]]]) -> bool:
    return any(_ts(a) < day and (b is None or day <= _ts(b)) for a, b in halted)


def _held_stops(val: Dict[str, float], spec: Dict[str, Dict[str, Any]],
                closes: Dict[str, pd.Series], upto: Any) -> Dict[str, str]:
    """{symbol: stop date} for HELD names whose own exit rule has been hit by ``upto``."""
    out: Dict[str, str] = {}
    for sym in val:
        sd = stop_date(spec.get(sym) or {}, closes.get(sym), upto)
        if sd is not None:
            out[sym] = sd
    return out


def _ret(a: Optional[float], b: Optional[float]) -> Optional[float]:
    return round(b / a - 1.0, 4) if a and b else None


def _round_trip(sym: str, o: Dict[str, Any], exit_date: str, exit_px: Optional[float],
                bench_exit: Optional[float], reason: str) -> Dict[str, Any]:
    r, br = _ret(o.get("entry_px"), exit_px), _ret(o.get("bench_px"), bench_exit)
    return {"symbol": sym, "entry_date": o.get("entry_date"), "exit_date": exit_date,
            "return": r, "spy_return": br,
            "excess_return": (round(r - br, 4) if r is not None and br is not None else None),
            "reason": reason}


def _open_row(sym: str, weight: float, o: Dict[str, Any], p: Dict[str, Any],
              last: Optional[float], bench_last: Optional[float],
              series: Optional[pd.Series], pending_stop: Optional[str]) -> Dict[str, Any]:
    ex = p.get("exit") or {}
    ref = (last_close(series, p["entry_ref_date"]) if p.get("entry_ref_date") else None) \
        or p.get("entry_ref_price")
    level = (round(float(ref) * (1.0 - float(ex["stop_loss_pct"])), 4)
             if ref and ex.get("stop_loss_pct") is not None else None)
    r, br = _ret(o.get("entry_px"), last), _ret(o.get("bench_px"), bench_last)
    return {
        "symbol": sym, "weight": round(weight, 4),
        "target_weight": p.get("target_weight"),
        "entry_date": o.get("entry_date"), "return_since_entry": r,
        "spy_return_since_entry": br,
        "last": last, "stop_level": level,
        "to_stop": (round(last / level - 1.0, 4) if last and level else None),
        "review_by": ex.get("review_by"), "invalidation": ex.get("invalidation"),
        "thesis": p.get("thesis"),
        "status": (f"STOPPED on {pending_stop} — exits next session" if pending_stop
                   else "open"),
    }


def stamp_entries(positions: List[Dict[str, Any]], *, prev_call: Optional[Dict[str, Any]],
                  closes: Dict[str, pd.Series], as_of: Any,
                  blocked: Optional[Dict[str, str]] = None
                  ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Stamp each position's entry reference. A name carried over from the previous call
    (and not stopped) keeps its reference; a new name gets the close at ``as_of``.
    Returns (kept, rejected): a name that cannot be priced, or that is inside the
    post-stop cool-off (``blocked``), is REJECTED with a reason — its weight becomes
    cash; it is never entered blind. A new name must have traded ON ``as_of``: the last close
    of a company that stopped trading weeks ago is not a price it can be bought at."""
    prev = {str(p["symbol"]).upper(): p for p in (prev_call or {}).get("positions", []) or []}
    kept: List[Dict[str, Any]] = []
    rejected: List[Dict[str, Any]] = []
    for p in positions:
        sym = str(p.get("symbol", "")).upper()
        if blocked and sym in blocked:
            rejected.append({"symbol": sym,
                             "reason": f"stopped_cooloff:stopped {blocked[sym]}"})
            continue
        old = prev.get(sym)
        if old and old.get("entry_ref_date") \
                and stop_date(old, closes.get(sym), as_of) is None:
            p = {**p, "entry_ref_price": old.get("entry_ref_price"),
                 "entry_ref_date": old.get("entry_ref_date")}
        else:
            series = closes.get(sym)
            px = last_close(series, as_of)
            if px is None or pd.Timestamp(str(as_of)[:10]) not in series.dropna().index:
                rejected.append({"symbol": sym, "reason": "no_price_at_as_of"})
                continue
            p = {**p, "entry_ref_price": round(px, 4), "entry_ref_date": str(as_of)[:10]}
        kept.append(p)
    return kept, rejected
