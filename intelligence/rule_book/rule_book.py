"""The rule: each month, hold the N S&P 500 stocks with the highest 12-month return
measured up to one month ago, in equal weight, fully invested.

That is the textbook "12-1" price momentum sort, long-only and concentrated. It is chosen
because it is simple, fixed in advance and has no free parameter tuned here — NOT because
it is expected to beat the index (the project's own decile sorts found no selection skill
in price signals on large caps). It is a control for the PM desk, not a claim.

Pure functions of (closes, universe, as_of): no clock, no network, no model.
FAIL-CLOSED ([NN-FAIL-CLOSED]): fewer than ``MIN_ELIGIBLE`` rankable names raises — a
book picked from a handful of survivors of a broken price fetch is not this rule.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from intelligence.pm_desk import pm_book
from intelligence.pm_desk.pm_schema import MAX_STOP, validate_portfolio_call

RULE_VERSION = "mom_12_1_top15/v1"
N_NAMES = 15
LOOKBACK = 252            # sessions: the 12-month window
SKIP = 21                 # sessions: the most recent month is left out
STALE_SESSIONS = 5        # a name this far behind the panel is not ranked
MIN_ELIGIBLE = 200        # of ~500 members; below this the panel is broken
HORIZON_DAYS = 30
MAX_CALL_AGE_DAYS = 45    # one monthly call stays in force until the next
BAND = 1.0                # rank-and-hold: nothing is re-sized between rebalances


def momentum_scores(closes: Dict[str, pd.Series], universe: List[str], as_of: Any,
                    *, lookback: int = LOOKBACK, skip: int = SKIP) -> pd.Series:
    """{symbol: close[t-skip] / close[t-lookback] - 1} for every universe name with a full
    window and a current price, highest first (ties by symbol). Names without one are
    simply absent — never scored on a shorter window."""
    cut = pd.Timestamp(str(as_of)[:10])
    px = pd.DataFrame({s: closes[s] for s in sorted(set(universe))
                       if closes.get(s) is not None and len(closes[s])})
    if px.empty:                                      # no universe name has prices at all
        return pd.Series(dtype=float)
    px = px[px.index <= cut].sort_index()
    if len(px) <= lookback:
        return pd.Series(dtype=float)
    fresh = px.apply(lambda c: c.last_valid_index()) >= px.index[-1 - STALE_SESSIONS]
    # one missing bar on a measuring day must not drop a name: carry the last close forward
    # a few sessions (never backward — a name listed after the window opens stays unranked)
    held = px.ffill(limit=STALE_SESSIONS)
    then, base = held.iloc[-1 - skip], held.iloc[-1 - lookback]
    score = (then / base - 1.0)[fresh & then.gt(0) & base.gt(0)]
    score = score[np.isfinite(score)]
    return score.rename_axis("symbol").reset_index(name="score") \
        .sort_values(["score", "symbol"], ascending=[False, True]) \
        .set_index("symbol")["score"]


def _sha(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()


def build_rule_call(as_of: Any, closes: Dict[str, pd.Series], universe: List[str], *,
                    prev_call: Optional[Dict[str, Any]] = None, n: int = N_NAMES,
                    min_eligible: Optional[int] = None) -> Dict[str, Any]:
    """This month's call: the top ``n`` names by 12-1 momentum, equal weight. Returns a
    validated ``portfolio_call/v1`` dict. RAISES ValueError when too few names can be
    ranked, or the call would not validate — nothing is filed on a broken input."""
    as_of = str(as_of)[:10]
    min_eligible = MIN_ELIGIBLE if min_eligible is None else min_eligible
    scores = momentum_scores(closes, universe, as_of)
    if len(scores) < max(n, min_eligible):
        raise ValueError(f"only {len(scores)} of {len(set(universe))} names can be ranked "
                         f"on {as_of} (need {max(n, min_eligible)}) — the rule book files "
                         f"nothing on a broken price panel")
    picks = scores.head(n)
    weight = int(1e4 / n) / 1e4                       # equal, rounded DOWN: the sum never tops 1
    review = str(_dt.date.fromisoformat(as_of) + _dt.timedelta(days=HORIZON_DAYS + 5))
    positions = [{
        "symbol": sym, "target_weight": weight,
        "thesis": f"Rule {RULE_VERSION}: rank {i} of {len(scores)} by 12-month return "
                  f"to one month ago ({sc:+.1%}). No judgement is applied.",
        "entry_basis": "monthly rebalance of the fixed rule",
        "exit": {"stop_loss_pct": MAX_STOP, "review_by": review,
                 "invalidation": "drops out of the top names at the next monthly ranking"},
        "horizon_days": HORIZON_DAYS, "conviction": 0.5,
    } for i, (sym, sc) in enumerate(picks.items(), 1)]
    kept, rejected = pm_book.stamp_entries(positions, prev_call=prev_call, closes=closes,
                                           as_of=as_of)
    if rejected:                                      # ranked names are priced by construction
        raise ValueError(f"rule picks could not be stamped: {rejected}")
    prev = {p["symbol"] for p in (prev_call or {}).get("positions", []) or []}
    now = {p["symbol"] for p in kept}
    params = {"rule": RULE_VERSION, "n": n, "lookback": LOOKBACK, "skip": SKIP,
              "weight": weight, "stop_loss_pct": MAX_STOP}
    call, err = validate_portfolio_call({
        "as_of": as_of, "mode": "weekly_review",
        "market_view": f"None. {RULE_VERSION} is a fixed rule with no market view: the "
                       f"{n} highest 12-1 momentum S&P 500 names, equal weight.",
        "positions": kept,
        "changes": (f"in: {sorted(now - prev)}; out: {sorted(prev - now)}" if prev_call
                    else "first call")[:2000],
        "provenance": {"model_id_requested": f"rule:{RULE_VERSION}",
                       "model_id_served": f"rule:{RULE_VERSION}",
                       "prompt_version": RULE_VERSION, "prompt_sha256": _sha(params),
                       "input_bundle_sha256": _sha({"as_of": as_of, "n_ranked": len(scores),
                                                    "top": [[s, round(float(v), 6)]
                                                            for s, v in picks.items()]})},
        "usage": {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0}})
    if call is None:
        raise ValueError(f"the rule call does not validate: {err}")
    return call.model_dump()


def due(calls: List[Dict[str, Any]], as_of: Any) -> bool:
    """A new call is due when none is filed for ``as_of``'s calendar month."""
    month = str(as_of)[:7]
    return not any(str(c.get("as_of", ""))[:7] == month for c in calls)
