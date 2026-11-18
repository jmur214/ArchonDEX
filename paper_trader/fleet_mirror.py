"""T-357 — the fleet mirror: the honest, tier-scaled view of each paper account.

WHY THIS EXISTS. The broker shows ~$100,000 in every paper account because that
is what Alpaca seeded them with, and Alpaca's reset button no longer exists. The
machine does not trade $100,000 — each account is capped to its tier (the
notional cap, contribution-grown). So the broker's number is real and almost
entirely meaningless, and any surface that shows it is telling the user
something true and misleading at once. This writes the number the machine
actually acts on.

DISPLAY-ONLY, per the advisor doctrine: it informs, it never steers. No
recommendation, no proposal, no pressure word, no date. Read-only end to end —
nothing here can mutate machine state and there is no route from the display
back into the trading path.

THE SLICE DESIGN (ruled 2026-09-17). Each account writes its OWN slice into its
OWN prefix; the serving layer assembles the pinned `accounts[]` array at read
time. The alternative — one account writing a whole-fleet object — cannot work
and would not be honest if it did: the accounts run in separate containers with
separate prefixes at separate times (09:45 / 09:50 / later), so no account can
see today's result for its siblings, and whichever wrote last would overwrite
the others. A single writer guessing for absent siblings is the sibling-number
tell in the one surface the user actually looks at. With slices, an account that
did not run today carries its own stale `run_date` and grays itself out on its
own evidence.

`canonical` is load-bearing for the same reason: the app grays a non-canonical
day rather than showing stale-as-fresh. The silent-wrongness rule, extended to
the user's pocket.

`[NN-FAIL-CLOSED]` in the numbers: a position whose price is missing makes
`tier_equity` UNKNOWN (null), never a partial sum that looks like a total. A
missing mark is reported as missing, never marked at a guess.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

SCHEMA = "fleet_mirror/v1"
SLICE_REL = "data/state/fleet_mirror_slice.json"
# The arithmetic revision of a slice, stamped on every slice written. A change is
# only a change between two slices built the same way. Rev 1 (unmarked, T-357)
# read the base cap, valued the PRE-trade positions and clipped tier cash at zero;
# rev 2 (T-401) does none of those. Bump it whenever the arithmetic changes.
MIRROR_REV = 2

# Display names. Deliberately descriptive of the STRATEGY, not of the broker
# account, because the strategy is what the number means.
DISPLAY_NAMES = {
    "trend_sleeve": "Trend Sleeve",
    "deploy_candidate": "Deploy Candidate",
    "llm_analyst": "AI Analyst",
}


@dataclass(frozen=True)
class MirrorSlice:
    payload: Dict[str, Any]

    def write(self, root: str) -> Path:
        p = Path(root) / SLICE_REL
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.payload, indent=2, sort_keys=True, default=str))
        return p


@dataclass(frozen=True)
class PrevSlice:
    """What day_change needs from the PREVIOUS session's slice. ``reason`` is set
    exactly when ``tier_equity`` is None, so an absent value always says why."""
    tier_equity: Optional[float]
    tier_cap: Optional[float]
    run_date: Optional[str]
    reason: Optional[str]


def _num(x: Any) -> Optional[float]:
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def read_prev_slice(root: str, run_date: str) -> PrevSlice:
    """The previous session's slice, read BEFORE today's overwrites it.

    T-401: the driver used to read this inline with ``json`` it never imported,
    inside ``except Exception: _prev = None`` — the NameError was swallowed on
    every run and ``day_change`` was null on every slice ever written. So this
    catches ONLY what a missing or damaged FILE raises (``OSError``, and
    ``ValueError`` for bad JSON or bytes); a programming error propagates to the
    driver's display-only guard, which prints it and writes no slice, instead of
    turning into a plausible null. Every way the value can be absent returns a
    reason the slice carries."""
    def _absent(why: str, prev_date: Optional[str] = None) -> PrevSlice:
        return PrevSlice(None, None, prev_date, why)

    p = Path(root) / SLICE_REL
    try:
        prev = json.loads(p.read_text())
    except FileNotFoundError:
        return _absent(f"no previous slice at {SLICE_REL} (a first run, or the "
                       "durable pull brought none)")
    except (OSError, ValueError) as exc:
        return _absent(f"the previous slice is unreadable ({type(exc).__name__}: {exc})")
    if not isinstance(prev, dict):
        return _absent(f"the previous slice is not a JSON object ({type(prev).__name__})")
    rev = prev.get("mirror_rev")
    if not isinstance(rev, int) or isinstance(rev, bool) or rev != MIRROR_REV:
        # The first run after a deploy: yesterday's slice was built by older
        # arithmetic (base cap, pre-trade positions, tier cash clipped at 0). On
        # account 2's real 2026-11-17 slice the difference read -1,656.02 — the
        # old clipping, not a day. A NEWER revision (this code running after a
        # rollback) is just as incomparable: only an exact match is a day.
        newer = isinstance(rev, int) and not isinstance(rev, bool) and rev > MIRROR_REV
        return _absent(f"the previous slice ({prev.get('run_date')}) is from mirror rev "
                       f"{'1 (unmarked)' if rev is None else repr(rev)}, not {MIRROR_REV}"
                       + (" — NEWER than this code (a rollback?)" if newer else "")
                       + ": it was built with different arithmetic, so a change against "
                       "it is not a day's change", prev.get("run_date"))
    prev_date = prev.get("run_date")
    if not isinstance(prev_date, str) or not prev_date:
        return _absent("the previous slice carries no run_date, so it cannot be "
                       "shown to be an earlier session")
    if prev_date >= str(run_date):
        # A same-day re-run: the first run already overwrote the prior session's
        # slice, and a change against today's own earlier number is not a day's.
        return _absent(f"the previous slice is dated {prev_date}, not before "
                       f"{run_date} (a re-run; the prior session's value is gone)",
                       prev_date)
    te = _num(prev.get("tier_equity"))
    if not te:
        why = prev.get("tier_equity_unknown_reason")
        return _absent(f"the previous slice ({prev_date}) has no tier_equity"
                       + (f": {why}" if why else ""), prev_date)
    return PrevSlice(te, _num(prev.get("tier_cap")), prev_date, None)


def _round(x: Optional[float], n: int = 2) -> Optional[float]:
    return None if x is None else round(float(x), n)


def build_slice(*, account_id: str, strategy: str, run_date: str, as_of: str,
                canonical: bool, positions: Dict[str, int],
                closes: Dict[str, float], tier_cap: float,
                tier_cash: Optional[float] = None,
                prev_tier_equity: Optional[float] = None,
                basis_dollars: Optional[float] = None,
                vs_spy_at_tier: Optional[float] = None,
                prev_tier_cap: Optional[float] = None,
                prev_unavailable_reason: Optional[str] = None,
                prev_run_date: Optional[str] = None,
                withhold_reason: Optional[str] = None) -> Dict[str, Any]:
    """One account's slice of `fleet_mirror/v1`.

    `tier_equity` is the number: positions x prices + tier cash. NOT the broker's
    equity — `sleeve_equity` in the family trackers is broker equity by fleet
    convention (~$100k), and reading it here would reintroduce the exact number
    this surface exists to replace.

    `tier_cap` is the cap SIZING used — contribution-grown on the deploy
    candidate (T-401). `prev_tier_cap` lets `day_change` exclude a cap step: a
    contribution raises tier cash and tier_equity together, so without it the
    day a contribution lands would read the $583 as a day's gain.
    `prev_unavailable_reason` (from `read_prev_slice`) is carried into
    `day_change_unknown_reason` when there is no previous value; `prev_run_date`
    is published as `day_change_since`, so a change across a skipped session is
    never read as one day's. `withhold_reason` makes tier_equity AND tier cash
    UNKNOWN with that reason — the caller's own consistency check failed (T-401:
    the positions and the broker disagree after trading), and no figure it cannot
    vouch for is published.
    """
    rows: List[Dict[str, Any]] = []
    unpriced: List[str] = []
    invested = 0.0
    for tkr, qty in sorted((positions or {}).items()):
        q = int(qty)
        if q == 0:
            continue
        last = (closes or {}).get(tkr)
        if last is None:
            unpriced.append(tkr)
            rows.append({"ticker": tkr, "qty": q, "last": None, "value": None})
            continue
        val = q * float(last)
        invested += val
        rows.append({"ticker": tkr, "qty": q, "last": _round(last),
                     "value": _round(val)})

    # Cash INSIDE the tier — what the tier has NOT deployed. Never the broker's
    # cash balance, which carries the ~$90k the machine may not touch.
    #
    # CAUGHT IN THE FIRST SMOKE RUN, and worth the comment because it shipped a
    # plausible constant: deriving cash as `tier_cap - invested` makes
    # tier_equity == invested + (tier_cap - invested) == tier_cap, ALWAYS. The
    # headline number would have been the tier, frozen, for the life of the app,
    # with day_change and total_change computed off it and equally meaningless —
    # a number that is always exactly right and never true.
    #
    # Tier cash is what the tier did not SPEND: cap minus the BASIS of the
    # positions (their cost), not minus their current market value. Then
    # tier_equity moves with prices, which is the entire point.
    #
    # T-401: NOT clipped at zero. A basis above the cap means the tier spent
    # more than its capital (the broker's cash outside the tier paid for it);
    # clipping hid that overdraft and credited it to total_change as if it were
    # gain. The negative balance is shown, and the slice says why.
    overdrawn: Optional[str] = None
    if tier_cash is not None:
        cash: Optional[float] = float(tier_cash)
    elif basis_dollars is not None:
        cash = float(tier_cap) - float(basis_dollars)
        if cash < -0.005:
            overdrawn = (f"the positions' basis ${float(basis_dollars):,.2f} exceeds the "
                         f"tier cap ${float(tier_cap):,.2f}: the tier has spent "
                         f"${-cash:,.2f} more than its capital, paid from broker cash "
                         "outside the tier; shown negative, never clipped to zero")
    elif not rows:
        cash = float(tier_cap)          # nothing deployed yet: the tier is all cash
    else:
        cash = None                     # [NN-FAIL-CLOSED] — do not invent it

    if cash is None:
        unpriced.append("(tier cash unknown — no tier_cash and no basis supplied)")

    if withhold_reason:
        # The caller cannot vouch for the book (positions and broker disagree), so
        # NOTHING derived from it is a number — tier cash included: cash is
        # cap - journal basis, and published beside rows from another source it
        # pairs two views that disagree (the review's world G: rows [] from a
        # lagging endpoint beside cash 63.32). The rows stay as the broker
        # reported them; the reason states both views.
        tier_equity: Optional[float] = None
        unknown_reason: Optional[str] = withhold_reason
        cash, overdrawn = None, None
    elif unpriced:
        # [NN-FAIL-CLOSED]: a partial sum presented as a total is a wrong number
        # that looks right. The app renders "—" and the reason, not a subtotal.
        tier_equity = None
        unknown_reason = (
            f"no price for {', '.join(unpriced)} this session — tier_equity is "
            f"UNKNOWN rather than a partial sum")
    else:
        tier_equity = invested + float(cash)
        unknown_reason = None

    day_change = None
    day_change_reason: Optional[str] = None
    cap_step = 0.0
    if tier_equity is None:
        day_change_reason = "tier_equity is UNKNOWN this session"
    elif not prev_tier_equity:
        day_change_reason = (prev_unavailable_reason
                             or "no previous tier_equity was supplied")
    elif (prev_tier_cap is None) != (not tier_cap):
        # [NN-FAIL-CLOSED]: a cap that appeared or vanished cannot be netted out.
        day_change_reason = (f"the tier cap changed from {prev_tier_cap} to "
                             f"{tier_cap}; the change cannot be separated from it")
    else:
        if prev_tier_cap is not None:
            cap_step = float(tier_cap) - float(prev_tier_cap)
        day_change = _round(tier_equity - float(prev_tier_equity) - cap_step)
    # Total change is measured against CONTRIBUTED CAPITAL (the tier cap), not
    # against the positions' basis. Measuring vs basis double-counts the
    # undeployed residue — with cash = cap - basis, tier_equity - basis credits
    # the tier with cash it merely failed to spend. It read +30.79 on a day the
    # book was actually +9.21. And measuring vs the cap stays correct as
    # contributions grow it, because a contribution raises capital and value
    # together.
    total_change = None
    if tier_equity is not None and tier_cap:
        total_change = _round(tier_equity - float(tier_cap))

    return {
        "id": account_id,
        "display_name": DISPLAY_NAMES.get(strategy, strategy),
        "tier_equity": _round(tier_equity),
        "tier_cap": _round(tier_cap),
        "cash": _round(cash),
        "day_change": day_change,
        "total_change": total_change,
        # null until evaluable — NEVER a fake 0. An unevaluable comparison shown
        # as 0.0 reads as "dead even", which is a claim the record cannot make.
        "vs_spy_at_tier": _round(vs_spy_at_tier, 4),
        "positions": rows,
        "canonical": bool(canonical),
        "run_date": run_date,
        "as_of": as_of,
        "schema": SCHEMA,
        "mirror_rev": MIRROR_REV,
        **({"tier_equity_unknown_reason": unknown_reason} if unknown_reason else {}),
        **({"tier_cash_overdrawn_reason": overdrawn} if overdrawn else {}),
        **({"day_change_unknown_reason": day_change_reason}
           if day_change is None and day_change_reason else {}),
        **({"day_change_excludes_cap_step": _round(cap_step)}
           if day_change is not None and abs(cap_step) > 0.005 else {}),
        **({"day_change_since": prev_run_date}
           if day_change is not None and prev_run_date else {}),
    }


def assemble(slices: List[Dict[str, Any]], as_of: str) -> Dict[str, Any]:
    """The serving layer's read-time assembly into the pinned envelope."""
    return {"schema": SCHEMA, "as_of": as_of,
            "accounts": sorted(slices, key=lambda a: str(a.get("id", "")))}
