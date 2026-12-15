# paper_trader/live_books.py
"""LiveBook — REPORT-ONLY NAV-vs-twin books for the performance laboratory (T-328).

Performance testing scales through BOOKS, not accounts. This is the NAV-tracking shape of
the shadow machinery (as in the BTC/DBMF shadows), parameterized so a new stream is a
`BookSpec`, not a module. Four instances shipped here at T-328 (MOMENTUM_SAT was added at
T-350; book 2 was retired at T-425):

  1. SPY_NULL        — plain buy-hold SPY. The explicit DOLLAR-DENOMINATED null every other
                       stream reads against; its twin is itself, so "vs just buying SPY" is
                       a first-class row in the digest rather than an implied comparison.
  2. (RETIRED)       — DAMPED_OFFENSE, the T-298 damped-offense book, retired 2026-12-01
                       (T-425). It never recorded a clean day: its stance feed could not be
                       reached from the account-1 run, so all 88 rows parked. The spec and
                       the reason are in Archive/paper_trader_damped_offense_t425/.
  3. QUALITY_SAT     — 80/20 SPY/quality: the gentle, non-decayed, CI-straddling tilt from
                       T-320. Twin = SPY.
  4. SLEEVE_TIER50K  — the validated sleeve at $50K notional. Twin = the SAME sleeve at
                       $10K, scaled — THE DIVERGENCE IS THE TIER LESSON (whole-share
                       granularity bites harder at $10K, which is why both sides are held
                       in WHOLE SHARES rather than abstract weights).

EVERY book holds SHARES + CASH from a starting notional — not abstract weights — because
rounding to whole shares is precisely the effect book 4 exists to measure, and a
weight-space book would silently hide it.

WHAT A BOOK CAN AND CANNOT EVIDENCE (stated at t=0, displayed with every report):
  CAN: live behavior — that the config runs, at what turnover/cost, with what realized
       path, against a named twin, over N ACCRUED DAYS (always displayed).
  CANNOT: make a straddling backtest significant on any short horizon. Days-accrued is
       shown on every line so a 20-day record can never be read as a verdict. No book
       promotes anything on its own; the pre-registered gates below are the only bar.

Report-only: zero effect on orders, ever. Fail-closed parking, S3-durable, zero new deps.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import pandas as pd

from paper_trader.corporate_actions import (near_basis, price_split_ratio,
                                            releases_on_feed_silence)

ETF_TXN_BPS = 0.00015          # 1.5 bps/side — liquid ETFs (the T-255 harness rate)

# --- T-332a CASH-DRAG ANNOTATION (measurement-side only; NEVER a restatement) --- #
# The backtest credits idle cash at the daily short rate (T-255), but Alpaca paper pays
# NOTHING on cash. Every live NAV is therefore biased AGAINST its own backtest spec by
# ~short-rate x time-in-cash — and the sleeve's regime-option premium depends on actually
# EARNING that yield. So each book accrues what its cash WOULD have earned and reports it
# ALONGSIDE the raw NAV. The raw number stays PRIMARY and is never overwritten: we
# annotate a record, we do not restate it.
# The rate comes from a T-bill ETF's own daily total return (BIL), fetched through the
# SAME Alpaca stock path the books already use — zero new deps, and it is the honest
# counterfactual (what a cash sweep could really have earned, net of the fund's ER).
CASH_RATE_TICKER = "BIL"

# --- T-352 RECONSTRUCTED POINTS (the laboratory's rule; ONE source of truth) -------------
# Ruled 2026-09-18 by C, who owns the books, on the director's referral of the 09-15/16
# deploy-candidate gap. My earlier "permanent holes" claim was WRONG and is retracted:
# E showed the durable ledger carries per-cycle shares and cash for both dates and the
# closes are historically fetchable. The points are reconstructible. The ruling is that
# we do not reconstruct them, and the reason is evidentiary rather than stylistic.
#
# A tracker point is NOT one number. It carries a NAV side (equity, closes) that a ledger
# replay CAN rebuild, and an `exec` side — slippage_bps, order_errors, canonical,
# target_w — that it CANNOT. Slippage needs the arrival price and timestamp captured at
# the moment of execution; `canonical` is a verdict a run reaches about itself. Those are
# properties of a run that happened and was not recorded, and no replay recovers them.
#
# So a reconstructed point would be NAV-real and exec-absent: a different KIND of record
# wearing the same shape as its neighbours. That is the silent-wrongness shape this
# program keeps closing, and it would be introduced into the measurement path deliberately.
#
# THE RULES, in force:
#   1. We do not reconstruct missing tracker points. The hole is the honest artifact —
#      the account traded and its record was not kept, which is a true fact about the
#      operation and should not be papered over with arithmetic.
#   2. If a point is EVER reconstructed (a future ruling may differ), it MUST be labelled
#      `reconstructed: true` and MUST NOT be blended into the live series.
#   3. A reconstructed point does NOT count toward the 60-day evaluable gate. Not merely
#      because the gate exists to prove live operation — though it does — but because the
#      digest counts ROBO-PAIRED evaluable days, and a point with no execution half is not
#      evaluable in that sense. Calling it evaluable would be a category error.
RECONSTRUCTED_POINT_POLICY: Dict[str, Any] = {
    "reconstruct": False,
    "why": ("a tracker point's exec half (slippage_bps, order_errors, canonical) is a "
            "property of a run that happened and was not recorded; a ledger replay "
            "rebuilds the NAV half only, so the result would be NAV-real and exec-absent "
            "— a different kind of record wearing the same shape"),
    "if_ever_reconstructed": ("label `reconstructed: true`; never blend into the live "
                              "series"),
    "counts_toward_evaluable_gate": False,
    "gate_reason": ("the digest counts robo-PAIRED evaluable days; a point with no "
                    "execution half is not evaluable in that sense"),
    "ruled": "2026-09-18 (T-352)",
}

def accrue_cash_adj(prev_total: float, idle_cash: float,
                    px_today, px_prev) -> "tuple[float, bool]":
    """Accrue what yesterday's IDLE CASH would have earned overnight, priced by
    BIL's realized daily return. Returns ``(new_total, rate_available)``.

    FAIL-CLOSED: with no usable rate the total is returned UNCHANGED and the
    caller counts a missing day — a missing rate is never silently treated as
    0%, which would read as "cash earned nothing" instead of "we don't know".

    Extracted T-360 so the LiveBooks annotation and the family trackers share
    ONE implementation. C found `cash_adj` had never been written on a family
    tracker point (0 of 43 on account-1's whole life) — the zero a reader would
    have taken as "the sleeve holds no idle cash" was a dead channel. Two copies
    of this arithmetic is how the two surfaces would start disagreeing once the
    channel is live, which is the same defect one layer over.
    """
    try:
        if px_today is None or not px_prev:
            return float(prev_total), False
        rate = float(px_today) / float(px_prev) - 1.0
    except (TypeError, ValueError, ZeroDivisionError):
        return float(prev_total), False
    return round(float(prev_total) + float(idle_cash or 0.0) * rate, 6), True

# --- T-333 SLEEVE FRAMING (the canonical wording; ONE source of truth) ------------------
# T-333 measured the sleeve's excess-of-cash attribution: timing ~80% / cash ~20%, and the
# TIMING component is significantly VALUE-DESTROYING net of cash in the modern era
# (−5.16pp/yr, CI excludes 0) — "a drawdown instrument bought with return, priced
# precisely." That does not invalidate the sleeve: the drawdown protection is real and the
# price of it is now known. But it DOES change the honest question a live sleeve record
# answers. A record that reads as "is the sleeve winning?" would be misleading even when
# every number in it is correct.
#
# This is a FRAMING field of the same class as the NOT-EVALUABLE guard: it travels WITH the
# numbers because a doc does not. Raw records are byte-unchanged.
#
# A's digest imports THIS constant rather than re-typing the wording, so the two surfaces
# cannot drift apart.
SLEEVE_HONEST_QUESTION = ("what does the drawdown insurance COST, live? — NOT 'is the "
                          "sleeve winning?'")
SLEEVE_INSURANCE_FRAMING = {
    "honest_question": SLEEVE_HONEST_QUESTION,
    "can_evidence": ("the live, realized PRICE of the sleeve's drawdown protection: its "
                     "return give-up vs the twin alongside the drawdown it actually "
                     "avoided, at measured costs."),
    "cannot_evidence": ("that the sleeve 'beats' its twin on return. T-333 measured the "
                        "timing component as significantly VALUE-DESTROYING net of cash in "
                        "the modern era (−5.16pp/yr, CI excludes 0); the sleeve is a "
                        "drawdown instrument bought WITH return. A live record showing the "
                        "sleeve behind its twin is the EXPECTED shape, not a failure — and "
                        "one showing it ahead over a short window is not a refutation of "
                        "T-333."),
    "source": "T-333 excess-of-cash attribution (2026-07-28)"}
DEFAULT_NOTIONAL = 100_000.0   # the book's own unit; twins share it unless stated


@dataclass(frozen=True)
class BookSpec:
    """One live book: what it holds, what it is measured against, and its frozen gate."""
    name: str
    state_path: str
    symbols: tuple                       # prices the book needs (book + twin)
    weights_fn: Callable[[Dict[str, float], float], Dict[str, float]]
    twin_weights_fn: Callable[[Dict[str, float], float], Dict[str, float]]
    notional: float = DEFAULT_NOTIONAL
    twin_notional: float = DEFAULT_NOTIONAL
    whole_shares: bool = True
    gate: str = ""                       # the FROZEN t=0 bar, verbatim
    can_evidence: str = ""
    cannot_evidence: str = ""


# ---------------- weight functions (pure; closes+equity → target weights) ---------------- #
def _static(w: Dict[str, float]) -> Callable[[Dict[str, float], float], Dict[str, float]]:
    return lambda closes, equity: dict(w)


def _sleeve_weights(closes: Dict[str, float], equity: float) -> Dict[str, float]:
    """The deploying {2,5,10}mo ensemble sleeve, in WEIGHT space, from the shared trend
    rule. Prices arrive as a single day's closes, so the trend state is supplied by the
    caller through `closes['_sleeve_expo_<TKR>']` when available; absent that the book
    parks (fail-closed) rather than inventing an exposure."""
    out: Dict[str, float] = {}
    legs = ("SPY", "AGG", "GLD")
    for t in legs:
        e = closes.get(f"_sleeve_expo_{t}")
        if e is None:
            return {}                    # → caller parks the day; never a fabricated stance
        out[t] = float(e) / len(legs)
    return out


SPY_NULL = BookSpec(
    name="spy_null", state_path="data/state/book_spy_null.json", symbols=("SPY",),
    weights_fn=_static({"SPY": 1.0}), twin_weights_fn=_static({"SPY": 1.0}),
    whole_shares=False,
    gate="NONE — this book IS the null. It is never promoted or refuted; it exists so every "
         "other stream's 'vs just buying SPY' is a first-class measured row, not an implied one.",
    can_evidence="the realized dollar path of plain buy-hold SPY over the accrual window.",
    cannot_evidence="anything about any other stream — it is the yardstick, not a contender.")

# DAMPED_OFFENSE (`damped_offense_t298`) — RETIRED 2026-12-01 (T-425), on the owner's
# approval, after 88 sessions that recorded nothing.
#
# The book needed a live stance (`_offense_expo_SSO`). The daily driver evaluates the
# books only inside its `trend_sleeve` branch, and set that stance behind an
# `args.strategy == "offense_sso"` check in the same block, which can never be true
# there. So the feed was unreachable from the book's first session (T-328, 2026-07-28),
# not only after account 2 moved to `deploy_candidate` (T-350). Every row in its state
# file `book_damped_offense.json` reads "strategy stance unavailable → parked"; no share
# was ever held. Meanwhile the clock census counted each parked row as the clock
# advancing, and fleet_health failed every night on the parked streak.
#
# The research thread it served is closed (T-298 straddled; the gated-offense family was
# refuted at T-312), so feeding it would be new live-path wiring for a dead question.
# Retired, not fed. The spec, its weight function and the driver's unreachable feed are
# kept verbatim in Archive/paper_trader_damped_offense_t425/README.md. The state object
# in S3 is left alone (out of DURABLE_PATHS, so it stays frozen as the record).

QUALITY_SAT = BookSpec(
    name="quality_satellite", state_path="data/state/book_quality_satellite.json",
    symbols=("SPY", "QUAL"), weights_fn=_static({"SPY": 0.80, "QUAL": 0.20}),
    twin_weights_fn=_static({"SPY": 1.0}),
    gate="T-320 carried forward: the tilt's log-wealth ratio vs SPY must exceed zero at "
         "block-bootstrap CI. T-320 measured the full-sample CI as STRADDLING (and quality "
         "as the only non-decayed premium) — the live record is a behavior check, not a "
         "significance shortcut.",
    can_evidence="the realized tracking behavior, turnover and regret path of the gentlest "
                 "tilt (T-320 regret −4.1%, $414 per $10k) in live conditions.",
    cannot_evidence="that the quality premium is significant. T-320's CI straddled zero over "
                    "63 YEARS; no live window of months can settle it.")

SLEEVE_TIER50K = BookSpec(
    name="sleeve_tier_50k", state_path="data/state/book_sleeve_tier50k.json",
    symbols=("SPY", "AGG", "GLD"), weights_fn=_sleeve_weights,
    twin_weights_fn=_sleeve_weights, notional=50_000.0, twin_notional=10_000.0,
    whole_shares=True,
    gate="No promotion gate — this is a MEASUREMENT of capital-adaptive behavior. The "
         "reported quantity is the $50K-vs-$10K divergence (whole-share granularity drag), "
         "annualized, with days-accrued displayed.",
    can_evidence="how much realized performance the $10K tier loses to whole-share rounding "
                 "and rebalance granularity vs the same sleeve at $50K — the capital-adaptive "
                 "lesson, measured live instead of assumed.",
    cannot_evidence="which tier is 'better' as a strategy — the STRATEGY is identical by "
                    "construction; only the granularity differs. AND (T-333): neither side "
                    "evidences that the sleeve 'wins' — " + SLEEVE_INSURANCE_FRAMING["cannot_evidence"])

MOMENTUM_SAT = BookSpec(
    name="momentum_satellite", state_path="data/state/book_momentum_satellite.json",
    symbols=("SPY", "MTUM"), weights_fn=_static({"MTUM": 1.0}),
    twin_weights_fn=_static({"SPY": 1.0}),
    gate="No promotion gate — this is ATTRIBUTION for the Act-2 deploy candidate "
         "(VOO+MTUM+SGOV). The reported quantity is the satellite's own path vs SPY, with "
         "days-accrued displayed. T-320's bar is carried, not re-litigated: long-only "
         "momentum is the only tilt in the program whose CI excludes zero — but the DECAYED "
         "variant straddles (premium halved 6.25 → 3.02%/yr), so no live window promotes it.",
    can_evidence="the tilt's realized path, turnover and regret SEPARATE FROM THE CORE. Held "
                 "satellite-only rather than blended like quality_satellite (80/20): inside a "
                 "blend the tilt's own signal is diluted by its weight, and the deploy account "
                 "holds the core itself, so attribution is only clean if the book isolates the "
                 "satellite. T-320 measured the smallest regret of any tilt here (−5.7%, $568 "
                 "per $10k, 6.1yr underwater) — this is whether that behavior recurs live.",
    cannot_evidence="that the momentum premium survives publication. T-320's significance "
                    "rests on PRE-publication data and the decayed arm straddles zero — and "
                    "the decayed arm is the regime this book actually lives in. A live record "
                    "of months cannot settle a premium whose 63-year decayed CI straddles. "
                    "Nor does it evidence the long-SHORT factor: the momentum crash lives in "
                    "the short leg (−37.6%, never recovered) that a long-only holder never "
                    "touches, so this book is silent about that risk by construction.")

ALL_BOOKS: tuple = (SPY_NULL, QUALITY_SAT, SLEEVE_TIER50K, MOMENTUM_SAT)   # T-425: no DAMPED_OFFENSE


@dataclass
class LiveBook:
    spec: BookSpec
    root: Optional[str] = None

    def _file(self) -> Path:
        base = Path(self.root) if self.root else Path(__file__).resolve().parents[1]
        p = base / self.spec.state_path
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def _state(self) -> Dict[str, Any]:
        try:
            return json.loads(self._file().read_text())
        except Exception:
            return {"_schema": "live_book/v1", "book": self.spec.name,
                    "side": {"book": None, "twin": None}, "days": []}

    def _write(self, st: Dict[str, Any]) -> None:
        self._file().write_text(json.dumps(st, indent=2, default=str))

    # ---------- one side (book or twin): shares + cash, rebalanced to target ----------
    @staticmethod
    def _step(side: Optional[Dict[str, Any]], targets: Dict[str, float],
              px: Dict[str, float], notional: float, whole: bool) -> Dict[str, Any]:
        if side is None:
            side = {"shares": {}, "cash": float(notional), "nav": float(notional)}
        nav = side["cash"] + sum(q * px[s] for s, q in side["shares"].items() if s in px)
        new_shares, cost = dict(side["shares"]), 0.0
        for s, w in targets.items():
            if s not in px or px[s] <= 0:
                continue
            want = (nav * w) / px[s]
            want = float(int(want)) if whole else want        # whole-share granularity
            delta = want - new_shares.get(s, 0.0)
            if abs(delta * px[s]) > 1e-9:
                cost += abs(delta * px[s]) * ETF_TXN_BPS
            new_shares[s] = want
        for s in list(new_shares):                            # exit names no longer targeted
            if s not in targets and new_shares[s] != 0.0 and s in px:
                cost += abs(new_shares[s] * px[s]) * ETF_TXN_BPS
                new_shares[s] = 0.0
        invested = sum(q * px[s] for s, q in new_shares.items() if s in px)
        cash = nav - invested - cost
        return {"shares": {k: round(v, 6) for k, v in new_shares.items()},
                "cash": round(cash, 4), "nav": round(cash + invested, 4)}

    # ---------- the daily record ----------
    def record(self, trade_date: str, closes: Dict[str, float],
               splits: Optional[Any] = None) -> Dict[str, Any]:
        """One session. Idempotent per date. REPORT-ONLY; parks fail-closed when a needed
        price or a strategy stance is missing (never fabricates either).

        ``splits`` — a ``corporate_actions.SplitFeedResult`` (2026-11-10). A book holds
        SHARES and is marked at the vendor's split-ADJUSTED closes, so on a split's
        ex-date the price falls to 1/ratio while the share count does not move: MTUM's
        4-for-1 printed momentum_satellite at −76% and quality_satellite at −16% on
        2026-11-05, ``degraded: False``. Two defences, in order:
          1. a CONFIRMED split with ex-date in (last clean day, trade_date] scales BOTH
             sides' share counts (and the stored mark) before the book is marked —
             exactly once, keyed in ``splits_applied``;
          2. a held symbol whose mark moved by a near-clean split ratio WITHOUT that
             confirmation PARKS the day (``degraded: True`` + reason). ``None`` means no
             feed was supplied and is treated as feed-unavailable."""
        st = self._state()
        if any(d["date"] == trade_date for d in st["days"]):
            return self.summary()
        closes = closes or {}
        missing = [s for s in self.spec.symbols if s not in closes]
        w_book = self.spec.weights_fn(closes, self.spec.notional)
        w_twin = self.spec.twin_weights_fn(closes, self.spec.twin_notional)
        reason = None
        if missing:
            reason = f"missing prices {missing} → parked (no fabricated marks)"
        elif not w_book or not w_twin:
            reason = "strategy stance unavailable → parked (no fabricated exposure)"
        applied_now: List[Dict[str, Any]] = []
        if not reason:
            reason, applied_now = self._corporate_actions(st, trade_date, closes, splits)
        if reason:
            st["days"].append({"date": trade_date, "degraded": True, "reason": reason,
                               "book_nav": (st["side"]["book"] or {}).get("nav"),
                               "twin_nav": (st["side"]["twin"] or {}).get("nav")})
            self._write(st)
            return self.summary()

        # --- T-332a: what the PREVIOUS day's idle cash would have earned overnight.
        # Uses the cash held BEFORE today's rebalance, priced by BIL's realized daily
        # return. FAIL-CLOSED: no rate today -> no accrual + the day is counted in
        # `cash_rate_missing_days`; a missing rate is never silently treated as 0%.
        _bil = closes.get(CASH_RATE_TICKER)
        _bil_prev = st.get("cash_rate_prev_px")
        if price_split_ratio(_bil_prev, _bil) is not None:
            _bil_prev = None      # a split-shaped move in the RATE ticker is not a rate
        prev_cash_book = (st["side"]["book"] or {}).get("cash", 0.0)
        prev_cash_twin = (st["side"]["twin"] or {}).get("cash", 0.0)

        st["side"]["book"] = self._step(st["side"]["book"], w_book, closes,
                                        self.spec.notional, self.spec.whole_shares)
        st["side"]["twin"] = self._step(st["side"]["twin"], w_twin, closes,
                                        self.spec.twin_notional, self.spec.whole_shares)
        b, t = st["side"]["book"]["nav"], st["side"]["twin"]["nav"]

        st["cash_adj_book"], _have = accrue_cash_adj(
            st.get("cash_adj_book", 0.0), prev_cash_book, _bil, _bil_prev)
        st["cash_adj_twin"], _ = accrue_cash_adj(
            st.get("cash_adj_twin", 0.0), prev_cash_twin, _bil, _bil_prev)
        _rate = True if _have else None
        if not _have:
            st["cash_rate_missing_days"] = int(st.get("cash_rate_missing_days", 0)) + 1
        if _bil is not None:
            st["cash_rate_prev_px"] = float(_bil)
        st["days"].append({
            "date": trade_date, "degraded": False,
            "book_nav": b, "twin_nav": t,
            "book_growth": round(b / self.spec.notional, 6),
            "twin_growth": round(t / self.spec.twin_notional, 6),
            # scale-free: the twin may start at a DIFFERENT notional (the tier book), so
            # the comparison is growth-vs-growth, never raw dollars.
            "excess_growth": round(b / self.spec.notional - t / self.spec.twin_notional, 6),
            # T-332a ANNOTATION — travels WITH the raw, never replaces it.
            "cash_adj_book": st.get("cash_adj_book"),
            "cash_adj_twin": st.get("cash_adj_twin"),
            "cash_rate_available": _rate is not None})
        if applied_now:
            st["days"][-1]["splits_applied"] = applied_now
        # the mark the NEXT session's price-basis guard reads against
        st["last_px"] = {**(st.get("last_px") or {}),
                         **{s_: float(closes[s_]) for s_ in self.spec.symbols if s_ in closes}}
        self._write(st)
        return self.summary()

    # ---------- corporate actions: share basis must follow the price basis ----------
    def oldest_reference(self) -> Optional[str]:
        """The earliest date a persisted freeze in this book refers to (the split
        feed's window must reach back to it), or None."""
        days = [str(v) for e in (self._state().get("frozen") or {}).values()
                for v in (e.get("ref_date"), e.get("frozen_on")) if v]
        return min(days) if days else None

    @staticmethod
    def _corporate_actions(st: Dict[str, Any], trade_date: str, closes: Dict[str, float],
                           splits: Optional[Any]) -> "tuple[Optional[str], List[Dict[str, Any]]]":
        """Apply confirmed splits to both sides IN PLACE; return ``(park_reason,
        applied)``. ``park_reason`` is None when the day may be marked.

        A freeze is PERSISTED in ``st["frozen"]`` with the mark it was measured
        from, and releases only by rule — never because a later price drifted out
        of the split-shaped band (that marked a 4-for-1 as a clean −71% day):
          * ``unconfirmed`` → a confirmed split whose ratio matches the move
            (shares are scaled, then it releases), or the feed AVAILABLE and
            silent about the symbol on 3 consecutive sessions (a real move —
            the book then records it);
          * ``basis_lag`` (split applied, vendor price not adjusted yet) → the
            price arriving in the split's basis."""
        sides = [sd for sd in (st["side"].get("book"), st["side"].get("twin")) if sd]
        held = sorted({s_ for sd in sides for s_, q in (sd.get("shares") or {}).items() if q})
        last_px: Dict[str, float] = dict(st.get("last_px") or {})
        keys: List[str] = list(st.get("splits_applied") or [])
        frozen: Dict[str, Dict[str, Any]] = {k: dict(v) for k, v in
                                             (st.get("frozen") or {}).items()}
        clean = [d["date"] for d in st["days"] if not d.get("degraded")]
        last_clean = max(clean) if clean else None
        feed_ok = bool(splits is not None and getattr(splits, "available", False))
        events = [e for e in dict.fromkeys(splits.events)
                  if e.ex_date.isoformat() <= trade_date] if feed_ok else []
        applied: List[Dict[str, Any]] = []
        applied_syms: set = set()
        if last_clean:
            for ev in events:
                if ev.ticker not in held or ev.key in keys:
                    continue
                if not (last_clean < ev.ex_date.isoformat() <= trade_date):
                    continue
                for sd in sides:
                    sh = sd.get("shares") or {}
                    if sh.get(ev.ticker):
                        sh[ev.ticker] = round(float(sh[ev.ticker]) * ev.ratio, 6)
                if ev.ticker in last_px:
                    last_px[ev.ticker] = last_px[ev.ticker] / ev.ratio
                if ev.ticker in frozen and frozen[ev.ticker].get("ref_px"):
                    frozen[ev.ticker]["ref_px"] = frozen[ev.ticker]["ref_px"] / ev.ratio
                keys.append(ev.key)
                applied.append(ev.to_dict())
                applied_syms.add(ev.ticker)
        why = ("the split feed answered and reports no split" if feed_ok else
               "the split feed is UNAVAILABLE"
               + (f" ({splits.reason})" if splits is not None else " (none supplied)"))
        covers = lambda day: bool(feed_ok and splits.start is not None  # noqa: E731
                                  and day and splits.start.isoformat() <= str(day))

        def count_no_split(fz: Dict[str, Any], sym: str) -> bool:
            """One step of the 'feed answered no-split' count; True on release."""
            if fz.get("streak_date") == trade_date:
                return False
            fz["streak_date"] = trade_date
            if (feed_ok and not any(e.ticker == sym for e in events)
                    and covers(fz.get("frozen_on"))
                    and releases_on_feed_silence(fz.get("ratio"))):
                fz["no_split_streak"] = int(fz.get("no_split_streak") or 0) + 1
                return fz["no_split_streak"] >= 3
            fz["no_split_streak"] = 0
            return False

        released: List[str] = []
        blind: List[str] = []
        for s_ in held:
            if s_ not in closes:
                continue
            px = float(closes[s_])
            fz = frozen.get(s_)
            if fz is not None:
                ref = fz.get("ref_px")
                if ref and near_basis(ref, px) and (
                        fz.get("kind") == "basis_lag" or s_ in applied_syms):
                    released.append(f"{s_}: price is in the confirmed split's basis")
                    del frozen[s_]
                elif fz.get("kind") == "unconfirmed" and s_ in applied_syms:
                    fz["kind"] = "basis_lag"       # split now applied; price still not adjusted
                elif fz.get("kind") == "unconfirmed" and count_no_split(fz, s_):
                    released.append(f"{s_}: feed answered no-split ×{fz['no_split_streak']} — "
                                    "treated as a real move")
                    del frozen[s_]
                continue
            prev = last_px.get(s_)
            if prev is None:
                if not feed_ok:
                    blind.append(f"{s_} has no prior mark and {why}")
                else:
                    # a HELD symbol with no mark: there is nothing to measure
                    # today's price against (the real 2026-11-04 file, no
                    # `last_px`, marked the split day at 0.2201 as a clean day).
                    # Lay the mark and park this one session.
                    last_px[s_] = px
                    blind.append(f"seeding last_px for {s_} (first session with the "
                                 "price-basis guard; no prior mark to measure against)")
                continue
            lag = s_ in applied_syms
            r = price_split_ratio(prev, px)
            if lag and r is None and not near_basis(prev, px):
                r = round(prev / px, 4)      # in a band GAP: still not the split's basis
            if r is None:
                continue
            frozen[s_] = {
                "kind": "basis_lag" if lag else "unconfirmed",
                "reason": (f"{s_} mark {prev:.4f} → {px:.4f} on {trade_date} is a ~{r:g}:1 "
                           "split-shaped move and "
                           + ("the confirmed split is applied but the price is not in its "
                              "basis yet" if lag else why)
                           + ("" if lag or releases_on_feed_silence(r) else
                              " — 2:1 or more: this park releases ONLY on a ratio-matching "
                              "confirmed split; feed silence never releases it and there "
                              "is no book ack tool, so if the feed never confirms, an "
                              "OPERATOR must repair this state file")),
                "frozen_on": trade_date, "ref_px": prev, "ref_date": last_clean, "ratio": r,
                "no_split_streak": 0, "streak_date": None}
            if not lag:
                count_no_split(frozen[s_], s_)
        st["splits_applied"], st["last_px"], st["frozen"] = keys, last_px, frozen
        if released:
            st.setdefault("freeze_journal", []).append(
                {"date": trade_date, "released": released})
        if frozen or blind:
            return ("share basis unverified → parked (no mark on an unconfirmed split): "
                    + "; ".join([str(e["reason"]) for e in frozen.values()] + blind)), applied
        return None, applied

    # ---------- reporting: days-accrued is ALWAYS displayed ----------
    def summary(self) -> Dict[str, Any]:
        st = self._state()
        clean = [d for d in st["days"] if not d.get("degraded")]
        s: Dict[str, Any] = {
            "book": self.spec.name, "n_days": len(st["days"]), "n_clean": len(clean),
            "n_degraded": len(st["days"]) - len(clean), "armed": True,
            "days_accrued": len(clean),                  # displayed on EVERY line, by design
            "notional": self.spec.notional, "twin_notional": self.spec.twin_notional}
        if clean:
            last = clean[-1]
            s.update({"book_nav": last["book_nav"], "twin_nav": last["twin_nav"],
                      "book_growth": last["book_growth"], "twin_growth": last["twin_growth"],
                      "excess_growth": last["excess_growth"]})
            navs = pd.Series([d["book_nav"] for d in clean])
            s["max_drawdown"] = round(float((navs / navs.cummax() - 1).min()), 5)
            # --- T-332a ANNOTATION: what idle cash WOULD have earned. Reported BESIDE the
            # raw NAV above, never in place of it — the raw keys are already set and are
            # not touched here. `*_cash_adj` is a SECOND number the reader may use; the
            # record itself is never restated. -------------------------------------------
            adj_b = float(st.get("cash_adj_book", 0.0))
            adj_t = float(st.get("cash_adj_twin", 0.0))
            miss = int(st.get("cash_rate_missing_days", 0))
            s["cash_adj"] = {
                "book_accrued": round(adj_b, 4), "twin_accrued": round(adj_t, 4),
                "book_nav_cash_adj": round(last["book_nav"] + adj_b, 4),
                "twin_nav_cash_adj": round(last["twin_nav"] + adj_t, 4),
                "excess_growth_cash_adj": round(
                    (last["book_nav"] + adj_b) / self.spec.notional
                    - (last["twin_nav"] + adj_t) / self.spec.twin_notional, 6),
                "rate_missing_days": miss,
                "note": ("ANNOTATION ONLY — the raw NAV above is the record. Live paper "
                         "cash earns 0%; the backtest spec credits the short rate, so this "
                         "shows what that gap is worth. Never a restatement."
                         + (f" INCOMPLETE: {miss} day(s) had no rate and accrued NOTHING "
                            f"(fail-closed, never assumed 0%)." if miss else ""))}
        return s

    def status(self) -> Dict[str, Any]:
        """The frozen t=0 contract + where the record stands. The CAN/CANNOT lines travel
        WITH the numbers so a short record is never read as a verdict."""
        s = self.summary()
        extra = ({"sleeve_framing": SLEEVE_INSURANCE_FRAMING}
                 if "sleeve" in self.spec.name else {})
        return {**s, **extra, "gate": self.spec.gate,
                "can_evidence": self.spec.can_evidence,
                "cannot_evidence": self.spec.cannot_evidence,
                "verdict": f"NOT EVALUABLE — {s['days_accrued']} clean days accrued; "
                           f"no book promotes anything on its own."}
