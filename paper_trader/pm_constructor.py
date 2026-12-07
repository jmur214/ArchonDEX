# paper_trader/pm_constructor.py
"""PMConstructor — paper orders from the PM desk's latest portfolio call.

The sibling of ``LLMAnalystConstructor`` and the same interface
(``construct(equity, current_positions, closes) -> plan``), so it rides the existing
family pipeline (order manager, exec gates, reconcile, heartbeat) unchanged: the model
supplies target weights and nothing else.

NOT WIRED (2026-12-07). Nothing in ``scripts/run_paper_cloud_day.py`` builds this
constructor yet; connecting it to a paper account is a deploy and waits for the owner's
word. Until then it is exercised by its tests and by ``scripts/run_pm_desk.py --plan``.

Rules, all shared with the desk's own record (``intelligence.pm_desk.pm_book``) so the
orders and the record cannot disagree:

  * LOOK-AHEAD IMPOSSIBLE — the call in force is the latest with ``as_of < trade_date``.
  * STOPS BY RULE — a position whose stop was hit on any completed close is sold today,
    with no model call. A stopped name stays out until a later call re-enters it.
  * A STALE or REJECTED call is not acted on: nothing is bought or re-sized; stops still
    fire. A halt never liquidates.
  * NO-TRADE BAND — a held name is re-sized only when it is more than the band off
    target, so price drift does not send an order in every name every day.
  * FAIL-CLOSED — no call, an account value that is not a positive number, or any name
    we would trade or hold that cannot be priced → HOLD with a stated reason. Never a
    blind order.
  * FUNDED — the weights traded to never sum above 1: when leaving drifted names alone
    would not leave room for a top-up, the book is traded to its targets instead.
  * A held name that the call does not list is SOLD. On the day this constructor first
    takes over an account, that includes whatever the account held before.

Whole shares only: ``int()`` truncates toward zero, so a realized weight never exceeds
the requested one. On a small budget a high-priced stock can round to zero shares; the
plan reports the weight lost to rounding (``unfilled_weight``) rather than hiding it.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from intelligence.pm_desk import pm_book
from intelligence.pm_desk.pm_schema import MAX_POSITIONS, MAX_WEIGHT
from paper_trader.order_construction import OrderSpec

CALLS_DIR = "data/intel/pm_desk/calls"
EDGE = "pm_desk"
STREAM = "pm"


@dataclass
class PMPlan:
    orders: List[OrderSpec] = field(default_factory=list)
    targets: Dict[str, float] = field(default_factory=dict)      # weights traded TO
    target_qty: Dict[str, int] = field(default_factory=dict)
    held_qty: Dict[str, int] = field(default_factory=dict)
    signals: Dict[str, float] = field(default_factory=dict)      # the call's own weights
    call_as_of: Optional[str] = None
    call_mode: Optional[str] = None
    call_prompt_version: Optional[str] = None
    stream: str = STREAM
    degraded: bool = False
    reject_reason: Optional[str] = None      # non-None ⇒ the call was not acted on
    stops_only: bool = False                 # stale/rejected call: only stops traded
    stopped: Dict[str, str] = field(default_factory=dict)        # {symbol: stop date}
    no_view: bool = False                    # the call holds nothing, and says why
    no_view_reason: Optional[str] = None
    unfilled_weight: float = 0.0             # target weight lost to whole-share rounding
    bad_call_files: List[str] = field(default_factory=list)


class PMConstructor:
    def __init__(self, *, trade_date: str, root: Optional[str] = None,
                 calls_dir: str = CALLS_DIR, tif: str = "day", sub_budget: float = 1.0,
                 universe: Optional[Tuple[str, ...]] = None,
                 max_call_age_days: int = pm_book.MAX_CALL_AGE_DAYS,
                 band: float = pm_book.REBALANCE_BAND,
                 calls: Optional[List[dict]] = None, edge: str = EDGE):
        self.trade_date = str(trade_date)[:10]
        self.edge = edge            # the order label; the rule book passes its own
        self.root = root
        self.calls_dir = calls_dir
        self.tif = tif
        self.sub_budget = float(sub_budget)
        self.universe = {u.upper() for u in universe} if universe else None
        self.max_call_age_days = int(max_call_age_days)
        self.band = float(band)
        self._injected = calls
        self._bad: List[str] = []

    # ---- the call in force ----
    def _calls(self) -> List[dict]:
        if self._injected is not None:
            return self._injected
        from intelligence.pm_desk.pm_service import load_calls
        base = Path(self.root) if self.root else Path(__file__).resolve().parents[1]
        calls, self._bad = load_calls(str(base / self.calls_dir))
        return calls

    def call_in_force(self) -> Optional[dict]:
        return pm_book.effective_call(self._calls(), self.trade_date)

    def fetch_universe(self, held: Optional[Dict[str, int]] = None) -> Tuple[str, ...]:
        """Every symbol ``construct`` must price today: the call's names, the benchmark,
        and whatever the account holds."""
        call = self.call_in_force() or {}
        syms = {str(p["symbol"]).upper() for p in call.get("positions", []) or []}
        syms |= {t.upper() for t, q in (held or {}).items() if int(q or 0) != 0}
        syms.add(pm_book.BENCHMARK)
        return tuple(sorted(syms))

    def _firewall(self, call: dict) -> Optional[str]:
        pos = call.get("positions", []) or []
        if len(pos) > MAX_POSITIONS:
            return f"{len(pos)} positions exceeds {MAX_POSITIONS}"
        for p in pos:
            w = float(p.get("target_weight", 0.0))
            if not (0.0 < w <= MAX_WEIGHT + 1e-9):
                return f"name {p.get('symbol')} weight {w:.3f} outside (0, {MAX_WEIGHT}]"
            if self.universe is not None and str(p.get("symbol", "")).upper() not in self.universe:
                return f"name {p.get('symbol')} is not in the universe"
        gross = sum(float(p.get("target_weight", 0.0)) for p in pos)
        if gross > 1.0 + 1e-9:
            return f"gross {gross:.3f} exceeds 1.0"
        return None

    # ---- the fleet constructor interface ----
    def construct(self, equity: float, current_positions: Dict[str, int],
                  closes: Dict[str, pd.Series]) -> PMPlan:
        plan = PMPlan()
        call = self.call_in_force()
        plan.bad_call_files = list(self._bad)
        if call is None:
            plan.degraded = True
            plan.reject_reason = "no_call:no portfolio call with as_of < trade_date yet"
            return plan
        plan.call_as_of = call.get("as_of")
        plan.call_mode = call.get("mode")
        plan.call_prompt_version = (call.get("provenance") or {}).get("prompt_version")
        plan.signals = {str(p["symbol"]).upper(): round(float(p["target_weight"]), 4)
                        for p in call.get("positions", []) or []}

        # An account value that is zero, negative or not a number is a broken input, not a
        # book to size: every target quantity would come out 0 and the whole account would
        # be sold — on a stale call too. Hold instead ("a halt never liquidates").
        try:
            budget = float(equity) * self.sub_budget
        except (TypeError, ValueError):
            budget = float("nan")
        if not math.isfinite(budget) or budget <= 0.0:
            plan.degraded = True
            plan.reject_reason = f"bad_equity:{equity!r} — no order is sized on it"
            return plan

        # completed sessions only, whatever the caller passed
        cut = pd.Timestamp(self.trade_date)
        closes = {t: s[s.index < cut] for t, s in (closes or {}).items() if s is not None}
        upto = cut - pd.Timedelta(days=1)
        held = {t.upper(): int(q) for t, q in (current_positions or {}).items()
                if int(q or 0) != 0}
        targets, plan.stopped = pm_book.live_targets(call, closes, upto)
        # a held name the call no longer lists still answers to the exit rule it was last
        # filed with (the same rule the record applies — pm_book.replay)
        specs = pm_book.last_specs(self._calls(), self.trade_date)
        for t in held:
            sd = pm_book.stop_date(specs.get(t) or {}, closes.get(t), upto)
            if sd is not None and t not in targets:
                plan.stopped.setdefault(t, sd)

        need = set(targets) | set(plan.stopped) | set(held)
        px = {t: pm_book.last_close(closes.get(t), upto) for t in need}
        missing = sorted(t for t in need if px[t] is None)
        if missing:                                   # can't trade what we can't price
            plan.degraded = True
            plan.reject_reason = f"missing_price:{missing}"
            return plan

        held_w = {t: q * px[t] / budget for t, q in held.items()}

        age = pm_book.call_age_days(call, self.trade_date)
        if age is None or age > self.max_call_age_days:
            plan.reject_reason = (f"stale_call:as_of={call.get('as_of')} is {age}d old "
                                  f"(> {self.max_call_age_days}d) — the call feed has STALLED")
        else:
            fw = self._firewall(call)
            if fw is not None:
                plan.reject_reason = f"REJECTED:{fw}"
        if plan.reject_reason is not None:            # act on nothing but the stops
            plan.stops_only = True
            new_w = {t: w for t, w in held_w.items() if t not in plan.stopped}
        else:
            if not targets and not plan.stopped:
                plan.no_view = True
                plan.no_view_reason = (call.get("no_position_reason")
                                       or "UNSTATED (the call holds nothing and gives no reason)")
            new_w = pm_book.banded_weights(targets, held_w, self.band)

        for t in sorted(need):
            w = float(new_w.get(t, 0.0))
            have = held.get(t, 0)
            if w > 0 and have and abs(w - held_w.get(t, 0.0)) < 1e-12:
                qty = have                            # inside the band: leave it alone
            else:
                qty = int(budget * w / px[t]) if w > 0 else 0
                if w > 0:
                    plan.unfilled_weight += max(0.0, w - qty * px[t] / budget)
            plan.targets[t] = round(w, 4)
            plan.target_qty[t] = qty
            plan.held_qty[t] = have
            delta = qty - have
            if delta == 0:
                continue
            plan.orders.append(OrderSpec(
                ticker=t, side=("buy" if delta > 0 else "sell"), qty=abs(delta),
                tif=self.tif, engine_side=("long" if delta > 0 else "exit"), edge=self.edge))
        plan.unfilled_weight = round(plan.unfilled_weight, 4)
        return plan


def rule_book_constructor(*, trade_date: str, root: Optional[str] = None,
                          calls_dir: str = "data/intel/rule_book/calls",
                          **kw: Any) -> PMConstructor:
    """The same order builder with the RULE BOOK's settings (intelligence/rule_book), in
    one place so the daily job and the ``--plan`` command cannot drift apart: a monthly
    call stays in force until the next one (with the desk's 10 days it would go to
    stops-only for most of every month), and nothing is re-sized between calls (with the
    desk's band it would trade drift daily). NOT WIRED into any scheduled job."""
    from intelligence.rule_book import rule_book as rb
    return PMConstructor(trade_date=trade_date, root=root, calls_dir=calls_dir,
                         max_call_age_days=rb.MAX_CALL_AGE_DAYS, band=rb.BAND,
                         edge="rule_book", **kw)
