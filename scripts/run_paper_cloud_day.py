#!/usr/bin/env python
# scripts/run_paper_cloud_day.py
"""T-186 — one paper day in the cloud (EventBridge → Fargate → here).

The host-bound trigger fires this once per day. Everything host-INDEPENDENT
(calendar self-skip, auction-window DEFER, the dead-man's-switch heartbeat,
reconcile-on-restart) is T-185; this driver adds the cloud glue:

  1. PULL durable state from S3 (orders journal / ledger / heartbeat /
     alert log) → local disk, so a fresh container resumes yesterday's
     memory (Fargate disk is ephemeral). A first-ever run starts clean.
  2. Run the T-185 calendar-aware daily cycle (run_trading_day) — it
     self-skips weekends/holidays and DEFERS out-of-window auctions.
  3. PUSH durable state back to S3 + EMIT the CloudWatch dead-man's-switch
     datapoints (PaperRunHappened / PaperRunCanonical).
  4. EXIT NON-ZERO if the run was non-canonical, so Batch marks the job
     FAILED and the failure alarm fires (defence-in-depth with the
     metric alarm + the heartbeat status file the dashboard reads).

By default this runs the daily PULSE (reconcile broker truth + record the
heartbeat) with NO staged orders — it proves the loop ran and the account
state reconciles, WITHOUT accumulating a position. The engine-driven order
set (PaperOrderConstructor, the content layer) is wired separately; this
is the trigger/persistence/heartbeat milestone.

Creds: ALPACA_API_KEY / ALPACA_SECRET_KEY arrive as env vars injected by
the Batch job definition's ``secrets`` block (AWS Secrets Manager) — this
script never fetches or logs them. PAPER endpoint only.

Run (locally, against the paper account, durable state in S3):
  ARCHONDEX_PAPER_STATE_BUCKET=archondex-results-407539788432 \\
  AWS_PROFILE=archondex \\
  python -m scripts.run_paper_cloud_day --allocator mean_variance
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

from paper_trader import (
    AlpacaPaperClient,
    LedgerStore,
    MarketCalendar,
    OrderManager,
    OrderState,
    PaperConfig,
    PaperHeartbeat,
    PaperScheduler,
    ReconcileInputs,
    load_designated_allocator,
    now_et,
)
from paper_trader.cloud_state import CloudState
from paper_trader.held_reconcile import (
    adopt_explained_broker_truth,
    known_tickers_for,
)
from paper_trader.trading_halt import HaltStatus, check_trading_halt

STATE_DIR = "data/paper_state"

# T-329 §3: the coid STREAM token per strategy — applied from ORDER #1 so the
# record is attributable to its decision-source without a retrofit. Absent ⇒
# the legacy untagged id (accounts 1/2 are byte-unchanged). When account-3's
# second stream lands (the event desk, on its T-304 bar), it gets its own token
# here and `stage(stream=...)` per order — never a shared one, because sharing
# tokens is how two independent decisions silently net into one fill.
STREAM_TOKEN = {"llm_analyst": "analyst-a3", "deploy_candidate": "deploycand-a2"}
# T-350: which accounts the cross-account wash guard ENFORCES on. Account-1 is
# deliberately absent — its gate-d record must stay byte-neutral for single-account
# Roth-only operation (a locked property). The guard READS all accounts' lots.
WASH_GUARDED_STRATEGIES = {"deploy_candidate"}

# Strategies whose OrderManager consults the TRADING kill switch before every
# submit. Deliberately an explicit allow-list, not "everything": account-1's
# live path must consult NOTHING new ([NN-FIRST-ARTIFACT]'s sibling discipline —
# a safety feature added to a working record is still a change to that record).
# T-327 ruling 2026-08-28: the halt gate is FLEET-WIDE — the old
# HALT_GATED_STRATEGIES = {"llm_analyst"} opt-in set is retired; every
# OrderManager consults check_trading_halt (see om_halt below).

# The state prefix the analyst NOTES live under. `intel_pulse` runs only on the
# account-1 branch, so account-3 must read account-1's notes across prefixes,
# read-only. Overridable per-jobdef so the source is configuration, not a
# hard-coded assumption that would silently rot if account-1 ever moved.
NOTES_SOURCE_PREFIX_ENV = "ARCHONDEX_NOTES_SOURCE_PREFIX"
NOTES_RELS = ("data/intel/analyst_notes",)


def _news_universe_collapse_reason(universe, special_sits) -> "str | None":
    """T-290c: return a LOUD degraded reason if the news universe collapsed to
    just the (mostly-delisted) special-sits fallback — i.e. the PIT membership
    file is missing from the image, which yields n_new=0 every day while
    ``degraded`` would otherwise read False. None when the universe is healthy."""
    if len(universe) > len(special_sits):
        return None
    return (f"news universe COLLAPSED to {len(universe)} tickers "
            f"(sp500_membership_pit.parquet missing from image?) "
            f"— near-zero news is an artifact, not a quiet day")


class _FailClosed(Exception):
    """A [NN-FAIL-CLOSED] halt inside a strategy pipeline — carries the driver
    exit code + a message; main() emits a non-canonical metric + returns it."""
    def __init__(self, code: int, msg: str):
        super().__init__(msg)
        self.code, self.msg = code, msg


def _account_value_or_halt(client) -> float:
    """The account value every order is sized from. [NN-FAIL-CLOSED], T-445: a value that is
    missing, zero, negative or not a number HALTS the run (exit 71). The broker client reads a
    missing value as 0.0, and every target sized on 0 is 0 shares, so each constructor answered
    it by selling the whole book with nothing marked degraded."""
    raw = client.get_account().get("equity")
    try:
        equity = float(raw)
    except (TypeError, ValueError):
        equity = math.nan
    if not math.isfinite(equity) or equity <= 0.0:
        raise _FailClosed(71, f"the broker's account value is unusable ({raw!r}); sizing on it "
                              f"would sell every holding")
    return equity


def _account_value_after_orders(client, before: float) -> float:
    """The value the trackers record. An unusable second read is announced and replaced by
    ``before``, which this run read and checked just ahead of its orders. Recorded as it comes
    it would be a 100% loss; raised, it would skip the rest of account 1's day, since the shadow
    books and the analyst's note share the tracker's try."""
    try:
        return _account_value_or_halt(client)
    except _FailClosed:
        print(f"   TRACK warn: the account value was unusable after the orders; recording "
              f"${before:,.2f}, read before them")
        return before


# T-412: the EARLY alt-data pull's bound per directory. It fetches only the handful of
# files account 1's early readers need (cloud_state.ALTDATA_EARLY_FILES, about 1.5 MB), so
# this only caps a stalled sync. What is new before the main state push is bounded at about
# 11 minutes in the worst case (this pull 60 s; the 8-K feed's 120 s budget plus one 30 s
# request; the event interpreter's 240 s budget plus one body fetch of 45 s and one model
# call of up to 2 minutes) inside the 30-minute job timeout, and adds one to two minutes on
# a normal day. The order journal no longer depends on it: see the POST-TRADE PUSH in main().
ALTDATA_EARLY_PULL_TIMEOUT_S = 60.0


class _AltdataSync:
    """The run's two alt-data pulls (S3 -> local, read-only for trading).

    ``ensure(timeout_s=...)`` is the EARLY one, on account 1 only: the few files read before
    step 7. The eval harness, the thesis book's falsifier checks and the event interpreter
    read ``data/macro_data/alt/`` earlier in the run than the hoard used to arrive, so in a
    fresh container they read nothing.

    ``ensure()`` is step 7's full pull, unbounded and immediately before the archive, where
    it always was. It runs every time, so an early pull that failed or stopped half-way is
    made good before anything is archived on top of it. Each returns True only when every
    directory it asked for synced; a raise passes through to the caller's handler."""

    def __init__(self, cloud) -> None:
        self._cloud = cloud

    def ensure(self, timeout_s: "float | None" = None) -> bool:
        if timeout_s is None:
            return bool(self._cloud.pull_altdata())
        from paper_trader.cloud_state import ALTDATA_EARLY_FILES
        try:
            return bool(self._cloud.pull_altdata(timeout_s=timeout_s,
                                                 only=ALTDATA_EARLY_FILES))
        except TypeError as exc:                 # a CloudState stand-in without the keywords
            if "unexpected keyword" not in str(exc):
                raise
            return bool(self._cloud.pull_altdata())


class _AnyName:
    """Stands in for the source_register module if it cannot even be imported: every
    constant the call sites name resolves to its own name, so they stay valid no-ops."""

    def __getattr__(self, name: str) -> str:
        return name

    @staticmethod
    def event_interpreter_problems(*_a, **_k) -> list:
        return []                     # the one function the call sites use


class _NullRegister:
    """Stands in when the source register cannot be built: the run goes on, and the tail
    records the failure as a degraded block instead of a missing one."""

    def __init__(self, why: str) -> None:
        self.why = why

    def arrived(self, *_a, **_k) -> None:
        return None

    def read(self, *_a, **_k) -> None:
        return None

    def outcome(self, *_a, **_k) -> None:
        return None

    def raised(self, *_a, **_k) -> None:
        return None

    def block(self) -> dict:
        return {"_schema": "source_register/v1", "degraded": True, "failed": True,
                "n_sources": None,
                "problems": [f"the source register could not be built: {self.why}"],
                "n_problems": 1}


def _fresh_fill_slippage_bps(staged, arrival_px, arrival_ts):
    """Gate-(b) slippage from ONLY the fills that happened AFTER we captured the
    arrival price.

    T-288: ``client_order_id`` is a deterministic hash of (trade_date, ticker,
    side, qty, config) and ``target_qty`` is computed off the prior CLOSE — so a
    same-day re-submit produces the SAME coid, the broker returns the ALREADY-
    FILLED order, and its hours-old fill price gets measured against a fresh
    arrival. That fabricated a 146 bps "SSO slippage" that was pure artifact.
    A fill older than the arrival capture is not this run's execution.

    FAIL-CLOSED ON MEASUREMENT: an unknown/unparseable ``filled_at`` is EXCLUDED,
    never assumed fresh — a missing sample is honest, a fabricated one is not.
    Returns the mean bps over qualifying fills, or None when none qualify.

    T-301: the freshness gate now lives in ONE place — ``extract_fresh_fills`` —
    which the exec-cost ledger also consumes, so the gate-b headline and the
    ledger can never disagree on which fills counted."""
    from paper_trader.exec_cost_ledger import extract_fresh_fills
    rows, stale = extract_fresh_fills(staged, arrival_px, arrival_ts,
                                      account="_gateb", trade_date="_gateb")
    if stale:
        print(f"   SLIPPAGE   EXCLUDED {stale} — fill predates this run's arrival "
              f"capture (stale/re-discovered order); not measurable, not fabricated.",
              file=sys.stderr)
    return round(sum(r.slippage_bps for r in rows) / len(rows), 2) if rows else None


def _run_family_strategy(*, constructor, fetch_universe, tracking_universe,
                         client, om, cfg, today, broker_positions, cap,
                         stream=None, stage_orders=True, ca_gate=None):
    """Shared sleeve-FAMILY pipeline (T-288 fleet — offense_sso, sleeve_btc, and
    the future Stage-2 LLM account). Byte-for-byte the same steps the live
    trend_sleeve block runs, parameterised only by the constructor + universe:
    fetch daily closes → DROP the forming today-bar (causal) → [NN-FAIL-CLOSED]
    stale-bar HALT → size off min(equity, cap) → construct → capture ARRIVAL
    price → stage. The live account-1 (trend_sleeve) block stays INLINE +
    untouched (regression-safe); it can migrate here later under its own lock.

    Returns (plan, closes_latest, staged, arrival_px, arrival_ts, sizing_equity,
    equity, latest_bar_date). Raises _FailClosed(code, msg) on a fetch failure /
    stale bar."""
    import pandas as _pd
    try:
        closes = client.fetch_daily_closes(list(fetch_universe), lookback_days=400)
    except Exception as exc:
        raise _FailClosed(67, f"bars fetch failed: {type(exc).__name__}")
    closes = {t: s[s.index < _pd.Timestamp(today)] for t, s in closes.items()}
    stale = [t for t in fetch_universe
             if t not in closes or closes[t].empty
             or (_pd.Timestamp(today) - closes[t].index[-1]).days > 5]
    if stale:
        raise _FailClosed(68, f"price data missing/stale for {stale}")
    equity = _account_value_or_halt(client)
    sizing_equity = min(equity, cap) if cap else equity
    # 2026-11-10 corporate-action gate. A confirmed split the broker has not
    # applied yet is sized in the POST-split share basis the (vendor-adjusted)
    # price series is already in — the 2026-11-05 run sized 5 pre-split MTUM at
    # a post-split price and bought 18 shares it did not need.
    sizing_positions = (ca_gate.positions_for_sizing(broker_positions)
                        if ca_gate is not None else broker_positions)
    plan = constructor.construct(sizing_equity, sizing_positions, closes)
    closes_latest = {t: float(closes[t].iloc[-1]) for t in tracking_universe
                     if t in closes and not closes[t].empty}
    # The price-basis guard and the screen: any FROZEN ticker stands the whole
    # book down — the plan above is kept (it is the record of what was
    # prevented) but nothing is staged.
    stageable = list(plan.orders)
    if ca_gate is not None:
        ca_gate.check_prices(
            closes_latest,
            held=[t for t, q in sizing_positions.items() if int(q) != 0],
            traded=list(getattr(plan, "target_qty", {}) or {})
                   + [o.ticker for o in plan.orders])
        stageable = ca_gate.screen(plan.orders)
    # Stamp WHEN we captured arrival: gate-(b) may only measure fills that
    # happened after this instant (see _fresh_fill_slippage_bps).
    import datetime as _dt
    arrival_ts = _dt.datetime.now(_dt.timezone.utc)
    arrival_px = (client.fetch_latest_prices([o.ticker for o in stageable])
                  if stageable else {})
    # T-329: ``stage_orders=False`` (a TRADING HALT) still CONSTRUCTS and returns
    # the plan but stages nothing. Constructing under a halt is deliberate: the
    # record then shows what the halt prevented, which is the only evidence that
    # tells "the switch is doing something" apart from "the switch is pointed at
    # a dead stream". Nothing can reach the broker — there is no staged order to
    # submit, and submit() re-checks the halt anyway (defence in depth).
    staged = ([om.stage(str(today), s.ticker, s.side, s.qty,
                        s.stage_args()["tif"], cfg.config_hash(), stream=stream)
               for s in stageable] if stage_orders else [])
    # Freshest completed bar in the panel — the econ-health stale-data tripwire.
    latest_bar_date = max(
        (closes[t].index[-1].date() for t in fetch_universe
         if t in closes and not closes[t].empty), default=None)
    return (plan, closes_latest, staged, arrival_px, arrival_ts, sizing_equity,
            equity, latest_bar_date)


def _live_series_for(client, symbols, have=None, *, before) -> dict:
    """T-412: live daily closes for every symbol in ``symbols`` not already in ``have``,
    COMPLETED bars only (strictly before ``before``). Never raises and one bad symbol never
    empties the rest (paper_trader/report_prices.py); a symbol with no price is absent and
    its resolver fails closed, naming it."""
    from paper_trader.report_prices import fetch_closes
    need = sorted({str(s).upper() for s in (symbols or ()) if s} - set(have or {}))
    if not need:
        return {}
    got = fetch_closes(client, need, lookback_days=400, before=before)
    if got.dropped:
        print(f"   PRICES     no price for {got.dropped} (those resolvers fail closed)")
    return {k.upper(): v for k, v in got.closes.items()}


def _resolve_open_falsifiers(book, *, today, client, root, live) -> dict:
    """T-412 (T-411 C6): ``{thesis_id: [{index, status, detail}]}`` for every falsifier on
    an OPEN basket of ``book``, resolved with the eval harness's own resolvers. Statuses:
    fired / not_fired / pending / unresolvable (eval_harness.resolve_falsifier)."""
    from intelligence.analyst import eval_harness as _eh
    opens = book.open_falsifiers()
    if not opens:
        return {}
    syms = {s for o in opens
            for s in _eh._price_symbols((o.get("falsifier") or {}).get("resolver") or {})}
    series = {str(k).upper(): v for k, v in (live or {}).items()}
    series.update(_live_series_for(client, syms, series, before=today))
    event_fn = _eh.event_fn_for_root(root)
    out: dict = {}
    for o in opens:
        status, detail = _eh.resolve_falsifier(
            o["falsifier"], o["filed_date"], str(today),
            price_fn=lambda sym: series.get(str(sym).upper()), event_fn=event_fn)
        out.setdefault(o["thesis_id"], []).append(
            {"index": o["index"], "status": status, "detail": str(detail)[:200]})
    return out


def _last_closes(closes):
    """Latest price per ticker from either a {ticker: float} or {ticker: Series}
    map. A missing/empty series is OMITTED, not zero-filled — the mirror treats
    an absent price as UNKNOWN and refuses to publish a partial total."""
    out = {}
    for t, v in (closes or {}).items():
        if v is None:
            continue
        try:
            out[t] = float(v.iloc[-1]) if hasattr(v, "iloc") else float(v)
        except (TypeError, ValueError, IndexError):
            continue
    return out


def _mirror_book(orders, pre_trade_positions, filled_at_capture):
    """(basis, post-trade positions) for the fleet mirror, from ONE pass over the
    journal with ONE fill predicate and ONE sign rule, so the two cannot drift.

    basis     — net dollars this account has paid: Σ ±filled_qty x avg price over
                every journal fill (unchanged from T-357). It is ZERO OR NEGATIVE on
                real days: a short's proceeds, or a closed book that made money
                (account 3, 23 sessions of 2026-08-31..11-04). None ONLY when the
                journal holds no priced fill at all, where nothing is known.
    positions — broker truth at the PRE-TRADE capture plus every fill the journal
                recorded SINCE that capture (T-401 item 4). The mirror used the
                pre-trade capture alone, so on a rebalance day it paired
                yesterday's shares with today's basis: an arrival day read
                tier_equity 0.0 (no positions, all the cap spent). A fill the
                journal has not seen yet is in NEITHER number, so the slice is a
                consistent pre-fill view instead of a half-updated one. With no
                fill since the capture the positions are the capture, unchanged."""
    basis = None
    positions = {t: int(q) for t, q in (pre_trade_positions or {}).items()}
    for o in orders:
        fq = int(getattr(o, "filled_qty", 0) or 0)
        fp = getattr(o, "filled_avg_price", None)
        if fq > 0 and fp:
            basis = basis or 0.0
            sign = 1 if str(o.side).lower() in ("buy", "long", "cover") else -1
            basis += sign * fq * float(fp)
            new = fq - int(filled_at_capture.get(o.client_order_id, 0) or 0)
            if new:
                t = str(o.ticker).upper()
                positions[t] = positions.get(t, 0) + sign * new
    return basis, positions


def _cash_rate(client) -> "float | None":
    """BIL's realized daily return, fetched ON ITS OWN and FAIL-OPEN.

    DELIBERATELY NOT part of any trading fetch universe. Those are fail-CLOSED
    on a missing or stale ticker (`_FailClosed(68)`), so adding BIL there would
    let a cash-ANNOTATION ticker refuse the day's trading — a display concern
    with veto power over the trading path. It gets its own call and its own
    failure mode: no rate, no annotation, trading untouched.

    Returns None when it cannot be computed, and the tracker then writes no
    cash annotation at all — "we don't know what cash earned" and "cash earned
    nothing" are different facts, and only one of them is true."""
    from paper_trader.live_books import CASH_RATE_TICKER
    try:
        got = client.fetch_daily_closes([CASH_RATE_TICKER], lookback_days=10)
    except Exception:
        return None
    s_ = (got or {}).get(CASH_RATE_TICKER)
    try:
        if s_ is None or len(s_) < 2:
            return None
        prev, last = float(s_.iloc[-2]), float(s_.iloc[-1])
        return (last / prev - 1.0) if prev else None
    except (TypeError, ValueError, ZeroDivisionError, AttributeError, IndexError):
        return None


def _record_family_tracker(*, tracker_path, plan, closes_latest, equity,
                           sizing_equity, broker_positions, staged, arrival_px,
                           arrival_ts, summary, canonical, root, robo_closes,
                           strategy="trend_sleeve", cash_rate=None):
    """Record a family strategy's forward tracker + report-only execution gates,
    reusing the exact T-238 gate logic (held_qty vs the achievable whole-share
    target on the sizing basis; slippage vs arrival; order-state errors; clean
    days). Per-strategy tracker file (accounts never collide). ``robo_closes``
    is the SPY/AGG/GLD benchmark; the account's equity is tracked vs it. Never
    raises to the caller (report-only) — a tracker failure must not fail the run."""
    from paper_trader.sleeve_tracker import SleeveTracker
    did_rebalance = bool(plan.orders)
    order_errs = ((summary.reconcile_total_cycles - summary.reconcile_clean_cycles)
                  + (1 if summary.halted else 0))
    trade = list(plan.target_qty)                 # tickers this strategy trades
    tgt_w = ({t: (plan.target_qty.get(t, 0) * closes_latest[t]) / sizing_equity
              for t in trade if t in closes_latest} if sizing_equity > 0 else {})
    held_w = None
    if not did_rebalance and sizing_equity > 0:
        held_w = {t: (broker_positions.get(t, 0) * closes_latest[t]) / sizing_equity
                  for t in trade if t in closes_latest}
    slippage_bps = _fresh_fill_slippage_bps(staged, arrival_px, arrival_ts)
    # T-360: FEED the cash_adj channel. C found it had never been written on any
    # family tracker point — 0 of 43 on account-1's whole life — so the zero a
    # reader would have taken as "this book holds no idle cash" was a DEAD
    # CHANNEL, not a measurement. The tracker's machinery was complete; it was
    # only ever missing its caller.
    #
    # Idle cash is what the TIER did not deploy: the sizing basis minus the
    # market value of what is held. Not the broker's cash, which carries the
    # ~$90k this account may not touch. Passed only when BOTH the cash and the
    # rate are known — the tracker writes the annotation only then, so a missing
    # rate leaves the day unannotated rather than accruing a silent zero.
    invested = sum(int(q) * closes_latest[t]
                   for t, q in (broker_positions or {}).items()
                   if int(q) != 0 and t in closes_latest)
    idle_cash = max(float(sizing_equity) - invested, 0.0) if sizing_equity else None
    return SleeveTracker(path=tracker_path, root=str(root),
                         strategy=strategy).record(
        str(summary.trade_date), equity, robo_closes,
        target_weights=tgt_w, held_weights=held_w, slippage_bps=slippage_bps,
        order_errors=order_errs, canonical=canonical,
        cash_balance=idle_cash, cash_rate=cash_rate)


def _digest_streams(root) -> dict:
    """T-344 wiring — assemble the 8 digest streams from PERSISTED state.

    Per stream fail-open to {} (the generator lists it under 'Not reporting',
    never drops it). THE UNIT TRAP (stated in the wiring spec so it cannot be
    re-introduced): the live books publish DOLLAR NAVs against DIFFERENT
    notionals — pass each book's own NORMALIZED growth ratios, which
    ``LiveBook.summary()`` already provides; raw nav pairs only for the
    index-at-1.0 shadow streams."""
    import json as _json
    from pathlib import Path as _Path
    streams: dict = {}

    def _load(rel):
        p = _Path(root) / rel
        return _json.loads(p.read_text()) if p.exists() else None

    def _dd(navs):
        """Current drawdown off the running peak of a nav series."""
        try:
            peak, last = max(navs), navs[-1]
            return round(float(last) / float(peak) - 1.0, 5) if peak else None
        except Exception:  # noqa: BLE001
            return None

    try:
        from paper_trader.live_books import ALL_BOOKS, LiveBook
        for spec in ALL_BOOKS:
            key = f"book: {spec.name}"
            try:
                lb = LiveBook(spec, root=str(root))
                s = lb.summary()
                clean = [d for d in lb._state()["days"] if not d.get("degraded")]
                s["current_drawdown_pct"] = _dd([d["book_nav"] for d in clean])
                streams[key] = s
            except Exception:  # noqa: BLE001
                streams[key] = {}
    except Exception:  # noqa: BLE001
        pass

    # account-1 sleeve vs the 60/40 robo twin: book growth EXACT from the equity
    # series; twin growth inverted from the tracker's own robo CAGR over the same
    # window (cagr = growth**(252/n) - 1 round-trips, so the inversion is faithful).
    try:
        t = _load("data/state/sleeve_tracking.json") or {}
        pts = [p for p in (t.get("points") or []) if p.get("sleeve_equity")]
        robo = ((t.get("summary") or {}).get("robos") or {}).get("60_40") or {}
        n = int(robo.get("n_days") or 0)
        if pts and n and robo.get("cagr") is not None:
            eqs = [float(p["sleeve_equity"]) for p in pts]
            streams["account-1 trend sleeve (paper)"] = {
                "book_growth": eqs[-1] / eqs[0],
                "twin_growth": (1.0 + float(robo["cagr"])) ** (n / 252.0),
                "n_days": n, "current_drawdown_pct": _dd(eqs),
                "cash_adj": (t.get("summary") or {}).get("cash_adj") or {}}
        else:
            streams["account-1 trend sleeve (paper)"] = {}
    except Exception:  # noqa: BLE001
        streams["account-1 trend sleeve (paper)"] = {}

    # the three shadow streams publish index-at-1.0 nav pairs
    for name, rel, va, ba in (
            ("btc 5% shadow (exploratory)",
             "data/state/btc_shadow_tracking.json", "variant_nav", "base_nav"),
            ("dbmf shadow (3rd-stream clock)",
             "data/state/dbmf_shadow_tracking.json", "variant_nav", "base_nav"),
            ("llm analyst shadow book",
             "data/state/llm_shadow_book.json", "book_nav", "twin_nav")):
        try:
            d = _load(rel) or {}
            pts = d.get("points") or d.get("days") or []
            last = pts[-1] if pts else {}
            if last.get(va) is not None and last.get(ba) is not None:
                streams[name] = {
                    "book_nav": last[va], "twin_nav": last[ba], "n_days": len(pts),
                    "current_drawdown_pct": _dd(
                        [p[va] for p in pts if p.get(va) is not None])}
            else:
                streams[name] = {}
        except Exception:  # noqa: BLE001
            streams[name] = {}
    return streams


def main(argv=None, *, now=None, client=None, cloud=None, root=None,
         ca_fetch=None) -> int:
    """Run one cloud paper day. ``now``/``client``/``cloud``/``root`` are injectable
    for tests (drive a non-trading day, a held position, etc. without a
    real broker); production passes none and they are constructed live.

    ``root`` is the state/config base. Without it a test that drives ``main()`` writes
    its journal, ledger and heartbeat into the REPO's own ``data/`` — which is how a
    smoke test silently edits the state a developer is looking at."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--allocator", required=True,
                    help="EXPLICIT runtime allocator; designation is the "
                         "independent config/paper_designated_allocator.json")
    ap.add_argument("--dry-run", action="store_true",
                    help="run the cycle WITHOUT arming submission (observe only)")
    ap.add_argument("--strategy",
                    choices=["reconcile_only", "trend_sleeve", "offense_sso", "deploy_candidate",
                             "sleeve_btc", "llm_analyst"],
                    default="reconcile_only",
                    help="reconcile_only = the daily pulse (no orders, the proven "
                         "default); trend_sleeve = the T-238 defensive sleeve "
                         "(Account 1, LIVE); offense_sso = the T-284 gated-2× SSO "
                         "offense (Account 2); sleeve_btc = the T-272 sleeve+IBIT "
                         "(RETIRED — its science moved to the virtual btc_shadow "
                         "book; kept runnable for the record); llm_analyst = the "
                         "T-329 stage-2 AI trader (Account 3): yesterday's VALIDATED "
                         "analyst note → real paper orders. One account per jobdef. "
                         "trend_sleeve = construct + submit the T-204 "
                         "3-asset trend sleeve (T-238 paper validation)")
    ap.add_argument("--sleeve-notional-cap", type=float, default=None,
                    help="cap the $ the sleeve sizes to (cautious FIRST armed run); "
                         "unset = full account equity (the real validation)")
    args = ap.parse_args(argv)
    began = time.monotonic()

    if client is None and not (os.getenv("ALPACA_API_KEY") and os.getenv("ALPACA_SECRET_KEY")):
        print("FATAL: no Alpaca creds in env (expected from Secrets Manager).",
              file=sys.stderr)
        return 64
    designated = load_designated_allocator()
    if designated is None:
        print("FATAL: no designated allocator.", file=sys.stderr)
        return 65

    root = Path(root) if root else Path(__file__).resolve().parents[1]
    cloud = cloud if cloud is not None else CloudState(root=str(root))
    now = now or now_et()
    today = now.date()
    client = client or AlpacaPaperClient()
    print(f"=== T-186 cloud paper day | {now.isoformat()} ({now.strftime('%A')}) "
          f"| state={'S3:' + cloud.cfg.s3_root if cloud.cfg.enabled else 'LOCAL'} ===")

    # --- 1. pull durable state (resume yesterday's memory) ------------- #
    pulled = cloud.pull()
    # T-327j: a DENIED read is not a clean start — the run would proceed from empty
    # or stale state and every held position would read as unexplained. Denials are
    # now distinguished from first-run missing keys and carried into the verdict
    # (the same treatment the push already gets); a missing key stays benign.
    pull_denied = list(getattr(cloud, "pull_denied", []) or [])
    print(f"1. STATE     pulled-from-s3={pulled} (clean start if False)"
          + (f" | ⚠ {len(pull_denied)} DENIED read(s): {pull_denied[:3]}" if pull_denied else ""))
    if pull_denied:
        print("FATAL: durable-state READ was DENIED (not a missing key) — the run "
              "would resume from EMPTY/STALE state and held positions would read as "
              "unexplained. Marking NON-CANONICAL so the dead-man's-switch fires.",
              file=sys.stderr)

    cal = MarketCalendar(client=client)
    # root-relative, like every other state surface this driver owns. (It used to
    # take the module default — identical in production, where root IS the repo
    # root, but it meant an injected root could not fully redirect the run's state.)
    hb = PaperHeartbeat(root=str(root))
    # T-448: the previous run's status file, as pulled, before this run replaces it. The ops
    # watchdog compares today with it. Absent or unreadable = no comparison today.
    try:
        prev_heartbeat = json.loads(hb.status_path.read_text())
    except (OSError, ValueError):
        prev_heartbeat = None

    # Non-trading day: skip cleanly. Still emit a 'happened' pulse so the
    # silent-stop alarm sees the schedule fired (the calendar — not a dead
    # loop — is why nothing traded). The heartbeat check() treats it alive.
    if not cal.is_trading_day(today):
        print(f"2. CALENDAR  {today} is not a trading day → SKIP (no run).")
        cloud.emit_metrics(happened=True, canonical=True)
        cloud.push()
        v = hb.check(today, is_trading_day=False)
        print(f"3. HEARTBEAT alive={v.alive} alert={v.alert} ({v.reason})")
        return 0

    # --- T-412 source register: every information source this account's run reads,
    # observed at each reader's call site and re-probed at the tail. Report-only — it
    # never touches `canonical`. Built defensively: a register that cannot be built is
    # itself recorded as a degraded block, and the trading run is untouched. ---------- #
    try:
        from paper_trader import source_register as _sr
        register = _sr.SourceRegister(root, args.strategy, str(today))
        register.arrived(_sr.DURABLE_PULL, ok=not pull_denied,
                         detail=(f"{len(pull_denied)} DENIED read(s)" if pull_denied
                                 else ("pulled" if pulled else
                                       "nothing pulled (S3 disabled or first run)")))
    except Exception as exc:   # noqa: BLE001 — reporting must never break the trading path
        _sr = _AnyName()              # the call sites below stay valid; they record nothing
        register = _NullRegister(f"{type(exc).__name__}: {exc}")
    alt_sync = _AltdataSync(cloud)
    # T-412: account 1 alone fetches, gates and pushes the event desk's 8-K files; the
    # three accounts share the altdata/ prefix and any other account's copy is older.
    try:
        cloud.altdata_owner_8k = args.strategy == "trend_sleeve"
    except Exception:   # noqa: BLE001 — a stand-in that refuses attributes
        pass

    # --- 2. armed daily cycle ----------------------------------------- #
    cfg = PaperConfig(allocator=args.allocator)
    state = root / STATE_DIR
    state.mkdir(parents=True, exist_ok=True)
    acct = client.get_account()
    # T-329 account-3: this account's orders carry a per-STREAM coid token from
    # ORDER #1 (None for the others — the coid record stays byte-identical).
    # T-327 RULING (2026-08-28): the TRADING kill switch is a FLEET PROPERTY —
    # EVERY strategy's OrderManager consults it before every submit, from birth.
    # Semantics unchanged: a halt STOPS NEW ORDERS (buys AND sells) and NEVER
    # liquidates. With no halt set, check_trading_halt returns not-halted and
    # submit proceeds identically — the no-halt path stays behaviorally
    # byte-equivalent for accounts 1/2 (locked by test).
    om_stream = STREAM_TOKEN.get(args.strategy)
    om_halt = (lambda: check_trading_halt(root=str(root)))
    # T-327j: the control went fleet-wide in rev31; its VISIBILITY did not. Resolve
    # it once here — for EVERY strategy, not just llm_analyst — and surface it in
    # the heartbeat so an operator can confirm the switch is in force on any
    # account. Read-only; the enforcement still happens in OrderManager.submit().
    _fleet_halt = check_trading_halt(root=str(root))
    try:
        hb.record_halt(_fleet_halt.halted, _fleet_halt.reason)
    except Exception:  # noqa: BLE001 — reporting must never break the trading path
        pass
    if _fleet_halt.halted:
        print(f"   TRADING-HALT in force: {_fleet_halt.reason}")
    # T-350 Act 2 item 3 — the CROSS-ACCOUNT WASH GUARD, ENFORCING on the deploy
    # candidate and on NOTHING else. The seam has existed inert since T-319; this
    # is the first account to pass a guard through it.
    #
    # WHY ONLY THIS ACCOUNT: account-1's gate-d record must stay byte-neutral for
    # single-account Roth-only operation — that is a locked property, not a
    # preference — so it keeps `wash_guard=None` and its submit path is unchanged.
    # ⚠️ IT IS NOT CROSS-ACCOUNT YET. This comment previously asserted that the
    # guard read every account's lots by design, and that a VOO buy here could be
    # refused for an account-1 SPY loss. (The old wording is not reproduced here
    # on purpose: a false claim left verbatim in the file is still grep-able as
    # if it were true.) BOTH CLAIMS WERE FALSE IN CODE
    # (found by the 2026-09-17 fresh-eyes audit, finding A1; verified from the
    # artifacts before this rewrite). The guard is single-account TWICE OVER:
    #
    #   1. `TaxLotLedger` below is rooted at THIS container's own prefix, so the
    #      only lots it can read are this account's. Nothing pulls a sibling's.
    #   2. The only writer of lot events is inside the guard itself, and
    #      WASH_GUARDED_STRATEGIES is {"deploy_candidate"} — so account-1 runs
    #      with wash_guard=None and HAS NEVER WRITTEN A LOT EVENT AT ALL. There
    #      is no tax_lots.jsonl under account-1's prefix; account-2's holds 3
    #      events, all its own (VOO/MTUM/SGOV), no SPY.
    #
    # Consequence for the record, stated plainly because I got this wrong in
    # writing: deferred drill 12 CANNOT fire as things stand. I previously
    # reported its silence as "account-1 evidently had no SPY loss in the 61-day
    # window" — a plausible explanation for an absence whose real cause is that
    # the channel has never been fed. That is silent-wrongness (T-342 channel
    # liveness: has the consumed field EVER been non-empty? Here: never).
    #
    # What the guard DOES do today, which is real and worth keeping: it enforces
    # the 61-day rule WITHIN account-2, and it fails closed if it cannot build.
    # The intended coupling, kept on the record so nobody re-derives it: VOO and
    # SPY share the US_LARGE_BLEND equivalence class, and account-1 holds SPY, so
    # once lots actually flow a VOO buy here SHOULD be refusable for an account-1
    # loss inside the 61-day window. That is the design. It is not the behaviour.
    #
    # Making it genuinely cross-account needs (a) account-1 to write lots and
    # (b) each guarded container to read its siblings' ledgers read-only — both
    # touch a live account's path and (b) touches Engine B, so they are PROPOSED,
    # not done here.
    #
    # FAIL-CLOSED on its own config: if the guard is requested but cannot be built
    # (missing//unreadable classes or ledger), the run REFUSES rather than trading
    # unguarded — an enforcing guard that silently becomes None is worse than no
    # guard, because the record would claim protection it did not have.
    om_wash = None
    if args.strategy in WASH_GUARDED_STRATEGIES:
        try:
            from engines.engine_b_risk.cross_account_wash_guard import (
                CrossAccountWashGuard, EquivalenceClasses, TaxLotLedger)
            om_wash = CrossAccountWashGuard(
                ledger=TaxLotLedger(str(root / "data/state/tax_lots.jsonl")),
                classes=EquivalenceClasses.load(
                    str(root / "config/substantially_identical.json")))
            print(f"   WASH-GUARD ENFORCING on {args.strategy} "
                  f"(classes v{om_wash.classes.version}) — SINGLE-ACCOUNT: this "
                  f"account's own lots only; siblings are NOT consulted")
        except Exception as exc:   # noqa: BLE001
            print(f"FATAL: [NN-FAIL-CLOSED] wash guard requested for "
                  f"{args.strategy} but could not be built "
                  f"({type(exc).__name__}: {exc}) — refusing to trade unguarded.",
                  file=sys.stderr)
            cloud.emit_metrics(happened=True, canonical=False); cloud.push()
            return 69
    # T-359 (audit A1 phase 1): every UNGUARDED account records lots WITHOUT
    # being able to refuse. Phase 1 gives the ledger a feed; phase 2 (guarded
    # containers reading siblings' ledgers read-only) is a separate unit, and
    # DRILL 12 UNBLOCKS ONLY WHEN PHASE 2 IS LIVE.
    #
    # ACCOUNT-1'S SUBMIT PATH IS BYTE-IDENTICAL, and here is the mechanism
    # rather than the assurance: the refuse branch in OrderManager.submit() is
    # gated on `wash_guard`, which stays None for this account, so that branch
    # is NOT ENTERED. The recorder writes at the post-submit fill-observation
    # site only, on a broker-CONFIRMED fill. `lot_ledger` is a bare TaxLotLedger
    # with no `check_order` at all, and the constructor rejects anything that
    # has one — structurally refusal-incapable, not refusal-disabled.
    #
    # THE GATE-D PROPERTY THIS PROTECTS: account-1's forward record is the
    # program's longest live clock. Any change to what it SUBMITS restarts that
    # record's comparability. Recording a fill after the fact changes nothing it
    # submits — which is exactly why the recorder goes here and enforcement
    # does not.
    om_lots = None
    if om_wash is None:
        try:
            from engines.engine_b_risk.cross_account_wash_guard import TaxLotLedger
            om_lots = TaxLotLedger(str(root / "data/state/tax_lots.jsonl"))
        except Exception as exc:   # noqa: BLE001
            # Recorder-only: it feeds a window that is not yet consulted, so a
            # failure here must NOT stop an account trading. Loud, not fatal —
            # and the missing artifact is itself the alarm (the ledger simply
            # does not appear in S3).
            print(f"   LOT-RECORDER WARN {type(exc).__name__} — not recording "
                  f"lots this run (trading unaffected)", file=sys.stderr)
    om = OrderManager(client, journal_path=str(state / "orders.jsonl"),
                      stream=om_stream, halt_check=om_halt,
                      wash_guard=om_wash, lot_ledger=om_lots,
                      account=args.strategy)
    if om_lots is not None:
        print(f"   LOT-RECORDER on {args.strategy} — records fills, CANNOT "
              f"refuse (no check_order exists); submit path unchanged")
    led = LedgerStore(str(state / "ledger.jsonl"),
                      starting_cash=acct["cash"], account="roth")
    armed = not args.dry_run
    try:
        sched = PaperScheduler(
            om, reconcile_log_path=str(state / "recon.jsonl"),
            dry_run=args.dry_run, armed=armed,
            paper_config=cfg if armed else None,
            designated_allocator=designated if armed else None,
            calendar=cal, heartbeat=hb)
    except ValueError as e:
        print(f"FATAL: ARM REFUSED (interlock): {e}", file=sys.stderr)
        cloud.emit_metrics(happened=True, canonical=False)
        cloud.push()
        return 66
    print(f"2. ARMED     armed={sched.armed} (runtime {cfg.allocator!r} "
          f"== designated {designated!r})")

    # --- T-198: converge the ledger to broker truth for the EXPLAINED part
    # BEFORE the reconcile cycles run, so a legitimately-held position (e.g.
    # the manual first fill, filled at the open) does NOT read as drift. ---
    # Poll non-terminal orders so the journal reflects any fills.
    for o in list(om.orders.values()):
        st = OrderState(o.state)
        if not st.is_terminal and st != OrderState.STAGED:
            try:
                om.poll(o)
            except Exception:
                pass   # FAIL-SAFE: an indeterminate poll ⇒ assume nothing
    broker_positions = {p["symbol"]: int(p["qty"]) for p in client.list_positions()}
    broker_cash = client.get_account()["cash"]
    journal_orders = list(om.orders.values())
    # T-401 (4): what the journal had filled when `broker_positions` was read. The
    # records are mutated in place by later polls, so the numbers are copied now;
    # the fleet mirror adds only the fills recorded after this point.
    filled_at_capture = {o.client_order_id: int(o.filled_qty or 0) for o in journal_orders}

    # --- 2026-11-10 CORPORATE-ACTION GATE, before the ledger converges and
    # before preflight. Ask the split feed about every ticker this account
    # holds or has ever ordered; journal each CONFIRMED split into the ledger
    # exactly once; then compare the ledger's share basis with the broker's.
    # `ca_fetch` is injectable; production uses the client's read-only data-API
    # call. A feed that cannot be asked is UNAVAILABLE-with-a-reason, never an
    # empty list (paper_trader/corporate_actions.py states the full decision).
    from paper_trader.corporate_actions import (
        MARKS_REL, CorporateActionGate, GateState, fetch_splits, gate_query_window)
    from paper_trader.held_reconcile import journal_net_positions
    # The gate's durable state FIRST: a persisted freeze widens the window back
    # to the mark it was measured from, so the split that explains it is asked
    # about however long ago it was (capped; the cap is stated in the block).
    ca_state = GateState.load(root / MARKS_REL)
    _ca_since, _ca_capped = gate_query_window(
        led.last_event_date(), today, ca_state.oldest_reference())
    ca_feed = fetch_splits(
        ca_fetch if ca_fetch is not None
        else getattr(client, "fetch_corporate_actions", None),
        set(led.positions()) | set(broker_positions) | set(ca_state.frozen)
        | {o.ticker.upper() for o in journal_orders},
        _ca_since, today)
    ca_gate = CorporateActionGate(today=today, feed=ca_feed,
                                  marks_path=root / MARKS_REL, state=ca_state,
                                  window_capped=_ca_capped,
                                  # the account this marks file belongs to — the ack
                                  # tool refuses a file stamped for another account
                                  account=str(getattr(cloud.cfg, "prefix", None)
                                              or args.strategy))
    ca_gate.apply_to_ledger(led, journal_orders)
    ca_splits = led.applied_splits()
    ca_gate.assess_broker(led.positions(), broker_positions)
    print(f"   CORP-ACT   feed={'OK' if ca_feed.available else 'UNAVAILABLE'}"
          + (f" ({ca_feed.reason})" if ca_feed.reason else "")
          + f" window=({ca_feed.start}..{ca_feed.end}] "
          f"splits={[e.to_dict() for e in ca_feed.events]} "
          f"journaled-now={ca_gate.applied}")
    for _t, _why in sorted(ca_gate.frozen.items()):
        print(f"   CORP-ACT   FROZEN {_t}: {_why}", file=sys.stderr)

    account_explained = adopt_explained_broker_truth(
        led, broker_positions, broker_cash, journal_orders,
        reason=f"cloud cycle {today}", splits=ca_splits)
    if not account_explained and ca_gate.sizing_overrides:
        # A confirmed split the broker has not applied yet is EXPLAINED (by the
        # feed) — the ledger is still not adopted on it, and the day is
        # non-canonical through the gate's stand-down, with the true reason.
        try:
            account_explained = ca_gate.explained_modulo_lag(
                broker_positions, journal_net_positions(journal_orders, ca_splits))
        except ValueError:
            account_explained = False
    ktickers = known_tickers_for(journal_orders, led.positions())
    print(f"   RECONCILE  broker_positions={broker_positions} "
          f"account_explained={account_explained} (adopted into ledger)"
          if broker_positions else "   RECONCILE  account flat")

    def inputs_fn(step):
        bpos = {p["symbol"]: int(p["qty"]) for p in client.list_positions()}
        bcash = client.get_account()["cash"]
        # T-238 Option A: a market DAY order fills IN THIS SAME cycle (after the
        # pre-submit adopt above), unlike an OPG that fills on a later run. So
        # re-converge the ledger to EXPLAINED broker truth before each reconcile
        # — else the just-filled, ledger-unadopted position reads as a spurious
        # position_drift → non-canonical. Explained-ONLY: a genuine UNEXPLAINED
        # position stays unadopted and is still flagged as drift (safety intact).
        adopt_explained_broker_truth(led, bpos, bcash, list(om.orders.values()),
                                     reason=f"cloud cycle {today} reconcile",
                                     splits=ca_splits)
        return ReconcileInputs(
            ledger_positions=led.positions(), ledger_cash=led.cash(),
            broker_positions=bpos, broker_cash=bcash,
            orders=list(om.orders.values()),
            known_tickers=ktickers,
            window_closed=False,
            # T-163 crit-5's explicit feed, FED for the first time (2026-11-10):
            # only tickers whose ledger-vs-broker morph MATCHES a feed-confirmed
            # split. Anything else still HALTs as position_drift.
            corporate_action_tickers=(set(ca_gate.reconcile_tickers) or None),
        )

    # --- content layer: reconcile-only pulse OR the trend sleeve (T-238) -- #
    staged: list = []
    sleeve_closes: dict = {}
    # T-331: the FULL PIT-trimmed close SERIES (ticker -> pd.Series), handed to the
    # eval harness so predictions resolve against LIVE prices. Without it the harness
    # falls back to the BAKED data/processed/*.csv substrate (which ends 2026-04-17 and
    # is never refreshed) → every resolution would fail closed as `source_absent_or_stale`
    # forever: a SECOND broken clock sitting behind the first.
    eval_price_series: dict = {}
    arrival_px: dict = {}                       # gate-(b) slippage reference
    arrival_ts = None                           # when arrival was captured
    latest_bar_date = None                      # econ-health stale-data tripwire
    plan = None                                 # set by the content-layer block
    family_state = None                         # T-288 fleet Accounts 2/3 context
    deploy_cap = None       # T-350: the contribution-grown cap (deploy candidate only)
    if args.strategy == "trend_sleeve":
        from paper_trader.sleeve_constructor import SleeveOrderConstructor, SLEEVE_UNIVERSE
        try:
            closes = client.fetch_daily_closes(list(SLEEVE_UNIVERSE), lookback_days=400)
        except Exception as exc:
            print(f"FATAL: [NN-FAIL-CLOSED] sleeve bars fetch failed: "
                  f"{type(exc).__name__}", file=sys.stderr)
            cloud.emit_metrics(happened=True, canonical=False); cloud.push()
            return 67
        # Causal guarantee: use ONLY completed prior-day closes — drop any
        # forming TODAY bar so the signal can never read an intraday price
        # (the 09:00 ET schedule is pre-open, but this holds at any run time).
        import pandas as _pd
        closes = {t: s[s.index < _pd.Timestamp(today)] for t, s in closes.items()}
        # T-331: hand LIVE series to the eval harness (below) — COMPLETED bars only.
        # T-349 handed it the UNTRIMMED series so that a prediction expiring on a pulse day
        # could see "its own expiry bar". At 09:45 ET that bar is a PARTIAL one: the review
        # of 2026-11-24 showed it settling predictions, and firing thesis falsifiers, on
        # fifteen minutes of trading. The retry rule T-349 added at the same time is what
        # makes trimming safe: the row is logged unresolvable today and settles on the next
        # run, when the session has closed.
        eval_price_series = closes
        # [NN-FAIL-CLOSED]: never trade a STALE signal — every asset's last
        # completed bar must be recent (the prior session), else HALT.
        stale = [t for t in SLEEVE_UNIVERSE
                 if t not in closes or closes[t].empty
                 or (_pd.Timestamp(today) - closes[t].index[-1]).days > 5]
        if stale:
            print(f"FATAL: [NN-FAIL-CLOSED] sleeve price data missing/stale for "
                  f"{stale} — refusing to trade a stale signal.", file=sys.stderr)
            cloud.emit_metrics(happened=True, canonical=False); cloud.push()
            return 68
        try:
            equity = _account_value_or_halt(client)
        except _FailClosed as fc:
            print(f"FATAL: [NN-FAIL-CLOSED] sleeve {fc.msg} — refusing to trade.", file=sys.stderr)
            cloud.emit_metrics(happened=True, canonical=False); cloud.push()
            return fc.code
        sizing_equity = min(equity, args.sleeve_notional_cap) if args.sleeve_notional_cap else equity
        if args.sleeve_notional_cap:
            print(f"   SLEEVE     notional cap ${args.sleeve_notional_cap:,.0f} "
                  f"(account equity ${equity:,.0f}) — cautious first run")
        # T-238 Option A: env-gate the TIF. PAPER trades market DAY (Alpaca
        # paper fills DAY orders but EXPIRES OPG auction orders unfilled); a
        # future LIVE path sets ARCHONDEX_SLEEVE_TIF=opg to hit the real opening
        # auction the T-236/T-255 backtest assumes.
        sleeve_tif = os.getenv("ARCHONDEX_SLEEVE_TIF", "day").lower()
        if sleeve_tif not in ("day", "opg"):
            print(f"FATAL: [NN-FAIL-CLOSED] invalid ARCHONDEX_SLEEVE_TIF="
                  f"{sleeve_tif!r} (want day|opg).", file=sys.stderr)
            cloud.emit_metrics(happened=True, canonical=False); cloud.push()
            return 69
        # 2026-11-10 corporate-action gate (same three calls as the family
        # pipeline): size on the split-consistent share basis, run the
        # price-basis guard, screen. With no split in play and consistent marks
        # all three are the identity — this account's orders are unchanged.
        _sizing_pos = ca_gate.positions_for_sizing(broker_positions)
        plan = SleeveOrderConstructor(tif=sleeve_tif).construct(
            sizing_equity, _sizing_pos, closes)
        sleeve_closes = {t: float(closes[t].iloc[-1]) for t in SLEEVE_UNIVERSE}
        ca_gate.check_prices(
            sleeve_closes,
            held=[t for t, q in _sizing_pos.items() if int(q) != 0],
            traded=list(getattr(plan, "target_qty", {}) or {})
                   + [o.ticker for o in plan.orders])
        _stageable = ca_gate.screen(plan.orders)
        latest_bar_date = max((closes[t].index[-1].date() for t in SLEEVE_UNIVERSE
                               if t in closes and not closes[t].empty), default=None)
        # Arrival price (latest trade) captured BEFORE submission = the gate-(b)
        # slippage reference (paper controls |fill − arrival| on a DAY order).
        # arrival_ts stamps WHEN: only fills after it are this run's execution.
        if _stageable:
            import datetime as _dt
            arrival_ts = _dt.datetime.now(_dt.timezone.utc)
            arrival_px = client.fetch_latest_prices([o.ticker for o in _stageable])
        print(f"   SLEEVE     tif={sleeve_tif} signals={plan.signals} "
              f"targets={plan.targets} → {len(plan.orders)} order(s): "
              f"{[(o.ticker, o.side, o.qty) for o in plan.orders]}")
        for spec in _stageable:
            staged.append(om.stage(str(today), spec.ticker, spec.side, spec.qty,
                                   spec.stage_args()["tif"], cfg.config_hash()))

    elif args.strategy in ("offense_sso", "sleeve_btc", "llm_analyst", "deploy_candidate"):
        # T-288 fleet Accounts 2/3 — the sleeve-FAMILY shared pipeline. The live
        # account-1 (trend_sleeve) block above stays inline + untouched.
        # T-329 joins account-3's LLM analyst to the SAME pipeline: the point of
        # stage 2 is that the model's decision rides the existing deterministic
        # order/exec/reconcile stack unchanged — the AI supplies target weights and
        # nothing else. A separate order path for the AI would be the special
        # pleading `[NN-AI-GATE]` forbids.
        sleeve_tif = os.getenv("ARCHONDEX_SLEEVE_TIF", "day").lower()
        if sleeve_tif not in ("day", "opg"):
            print(f"FATAL: [NN-FAIL-CLOSED] invalid ARCHONDEX_SLEEVE_TIF="
                  f"{sleeve_tif!r} (want day|opg).", file=sys.stderr)
            cloud.emit_metrics(happened=True, canonical=False); cloud.push()
            return 69
        # Only the halt-gated strategies resolve a halt; for the others this
        # stays a literal "clear" and the pipeline is byte-identical.
        halt, note_pull = HaltStatus(False), None
        if args.strategy == "offense_sso":
            from paper_trader.offense_sso_constructor import OffenseSSOConstructor
            # T-298 flip: damping is a CONFIG flip (a jobdef env var), not a code
            # fork — default "symmetric" is byte-preserved for the undamped arm.
            # "asymmetric" damps future RE-ENTRY only (never de-risking); the held
            # position is unaffected the day of the flip.
            damping = os.getenv("ARCHONDEX_OFFENSE_DAMPING", "symmetric").lower()
            if damping not in ("symmetric", "asymmetric"):
                print(f"FATAL: [NN-FAIL-CLOSED] invalid ARCHONDEX_OFFENSE_DAMPING="
                      f"{damping!r} (want symmetric|asymmetric).", file=sys.stderr)
                cloud.emit_metrics(happened=True, canonical=False); cloud.push()
                return 69
            constructor = OffenseSSOConstructor(tif=sleeve_tif, damping=damping)
            fetch_u = ("SPY", "SSO", "AGG", "GLD")   # SPY signal, SSO trade, AGG/GLD robo bench
            family_state = {"tracker_file": "offense_tracking.json", "label": "OFFENSE-SSO"}
            # Config visible in the dead-man banner (silent-wrongness doctrine:
            # a flip must announce itself, not just be true in the jobdef).
            print(f"   OFFENSE-SSO  damping={damping}"
                  f"{' (T-298: damp re-entry, never de-risk)' if damping=='asymmetric' else ''}")
        elif args.strategy == "deploy_candidate":
            # --- T-350 ACCOUNT 2, THE DEPLOY CANDIDATE (Act 2). The allocation a
            # real-money option would eventually read: VOO core + MTUM satellite +
            # SGOV cash leg, static targets with quantum-scaled asymmetric bands.
            # The account is REPURPOSED IN PLACE — same key, same secret, same alarm
            # names — because a rename touches IAM ARNs and the jobdef binding, which
            # is the deploy-drift class that produced the July outage. Only the
            # STRATEGY changes.
            from paper_trader.deploy_candidate_constructor import (
                DeployCandidateConstructor, contributed_cap)
            # T-350 item 4 FIRST — Rule-B contributions grow the CAP (the existing
            # fleet pattern); no broker money moves and the uplift is printed every
            # day so the budget can never grow silently. Computed BEFORE anything
            # consumes a budget, so reading order matches dependency order.
            #
            # [NN-FAIL-CLOSED]: this account IS a tier rehearsal — an uncapped run
            # would size off full equity (~$100k) and call it a $10k arrival. The
            # cap is not optional here.
            if not args.sleeve_notional_cap:
                print("FATAL: [NN-FAIL-CLOSED] deploy_candidate requires "
                      "--sleeve-notional-cap (the tier IS the rehearsal); refusing "
                      "to size off full equity.", file=sys.stderr)
                cloud.emit_metrics(happened=True, canonical=False); cloud.push()
                return 69
            deploy_cap, contrib_why = contributed_cap(
                args.sleeve_notional_cap, str(today), root=str(root))
            print(f"   DEPLOY-CAND  {contrib_why}")
            # SEMANTIC, stated because the crash came from getting it wrong:
            # `sub_budget` is a FRACTION of sizing equity, never a dollar figure
            # (the fleet idiom — llm_analyst passes 1.0 the same way). The DOLLARS
            # arrive via `cap=deploy_cap` at the _run_family_strategy call below,
            # where sizing_equity = min(equity, deploy_cap). So the CONTRIBUTED cap
            # is what sizes the book — item 4's whole point — and 1.0 means "this
            # stream gets the entire capped budget", true while it is the only
            # stream on the account.
            constructor = DeployCandidateConstructor(
                trade_date=str(today), root=str(root), tif=sleeve_tif,
                sub_budget=1.0)
            fetch_u = (constructor.core_ticker, constructor.sat_ticker,
                       constructor.cash_ticker, "SPY", "AGG", "GLD")
            family_state = {"tracker_file": "deploy_candidate_tracking.json",
                            "label": "DEPLOY-CAND"}
            # The allocation announces itself in the banner — a config-driven
            # weight that is only true in a JSON file is the silent-wrongness shape.
            print(f"   DEPLOY-CAND  {constructor.core_ticker} "
                  f"{constructor.core_weight:.0%} / {constructor.sat_ticker} "
                  f"{constructor.sat_weight:.0%} / cash→{constructor.cash_ticker} | "
                  f"bands buy {constructor.buy_band_q}q > sell "
                  f"{constructor.sell_band_q}q (stricter to add), "
                  f"max_drift {constructor.max_drift:.0%}")
        elif args.strategy == "llm_analyst":
            # --- T-329 ACCOUNT 3, the stage-2 AI trader. Day-1 stream = the
            # CONSTRAINED analyst only (the ladder's event desk joins on its T-304
            # bar, the thesis book on promotion_check — NOT here). ------------- #
            from paper_trader.llm_analyst_constructor import LLMAnalystConstructor
            from paper_trader.sleeve_constructor import SLEEVE_UNIVERSE

            # 1. THE CROSS-ACCOUNT NOTE PULL. The notes are written by intel_pulse,
            # which runs on the ACCOUNT-1 branch only, so they live in account-1's
            # state prefix. Without this the constructor would find an empty dir and
            # HOLD every day forever while reporting a perfectly plausible
            # "no_note:no notes dir yet" — a stopped clock with a good excuse.
            notes_src = os.getenv(NOTES_SOURCE_PREFIX_ENV, "paper_state")
            note_pull = cloud.pull_readonly_from(notes_src, NOTES_RELS)
            _npf = note_pull["rels"].get(NOTES_RELS[0], {})
            print(f"   NOTE-PULL  from s3://…/{notes_src}/ ok={note_pull['ok']} "
                  f"notes_on_disk={_npf.get('n_files', 0)}"
                  + (f" — {note_pull['reason']}" if note_pull.get("reason") else ""))
            register.arrived(_sr.CROSS_ACCOUNT_NOTE_PULL, ok=bool(note_pull.get("ok")),
                             detail=str(note_pull.get("reason") or ""))

            # 2. THE TRADING KILL SWITCH, resolved BEFORE construction. On a trip
            # the day is reconcile-only: the plan is still built (so the record
            # shows what was prevented) but NOTHING is staged. A halt stops new
            # actions; it never liquidates, so held positions are untouched.
            halt = check_trading_halt(root=str(root))
            if halt.halted:
                print(f"   {halt.banner()}")

            constructor = LLMAnalystConstructor(
                trade_date=str(today), root=str(root), tif=sleeve_tif,
                # Day 1 the analyst is the ONLY stream, so it gets the whole
                # capped budget (sub_budget=1.0 × min(equity, $10k cap)). The
                # per-stream structure is already here for stream 2 — no netting
                # decision is deferred, only a second number.
                sub_budget=float(os.getenv("ARCHONDEX_LLM_SUB_BUDGET", "1.0")),
                # Defence in depth: intel_pulse already allowlists the constrained
                # analyst to the sleeve universe, but the constructor re-enforces
                # it so a note written under some OTHER pulse configuration can
                # never reach a name this run cannot price or halt on.
                allowlist=tuple(SLEEVE_UNIVERSE))
            fetch_u = tuple(SLEEVE_UNIVERSE)          # SPY/AGG/GLD — also the robo bench
            family_state = {"tracker_file": "llm_analyst_tracking.json",
                            "label": "LLM-ANALYST"}
        else:
            from paper_trader.sleeve_btc_constructor import SleeveBtcConstructor
            constructor = SleeveBtcConstructor(tif=sleeve_tif)
            fetch_u = ("SPY", "AGG", "GLD", "IBIT")
            family_state = {"tracker_file": "sleeve_btc_tracking.json", "label": "SLEEVE-BTC"}
        if args.strategy == "llm_analyst":
            register.read(_sr.LLM_ANALYST_CONSTRUCTOR)   # construct() reads the note now
        try:
            (plan, sleeve_closes, staged2, arrival_px, arrival_ts, sizing_equity,
             equity, latest_bar_date) = \
                _run_family_strategy(
                    constructor=constructor, fetch_universe=fetch_u,
                    tracking_universe=fetch_u, client=client, om=om, cfg=cfg,
                    today=today, broker_positions=broker_positions,
                    cap=(deploy_cap if deploy_cap is not None
                         else args.sleeve_notional_cap),
                    stream=STREAM_TOKEN.get(args.strategy),
                    stage_orders=not halt.halted, ca_gate=ca_gate)
            staged.extend(staged2)
        except _FailClosed as fc:
            print(f"FATAL: [NN-FAIL-CLOSED] {args.strategy} {fc.msg} — refusing "
                  f"to trade.", file=sys.stderr)
            cloud.emit_metrics(happened=True, canonical=False); cloud.push()
            return fc.code
        if args.sleeve_notional_cap:
            print(f"   {family_state['label']}  notional cap "
                  f"${args.sleeve_notional_cap:,.0f} (equity ${equity:,.0f})")
        print(f"   {family_state['label']}  tif={sleeve_tif} signals={plan.signals} "
              f"targets={plan.targets} → {len(plan.orders)} order(s): "
              f"{[(o.ticker, o.side, o.qty) for o in plan.orders]}"
              + (f" [HALTED — {len(plan.orders)} order(s) NOT staged]"
                 if halt.halted else ""))
        if args.strategy == "llm_analyst":
            print(f"   LLM-ANALYST note_as_of={plan.note_as_of} "
                  f"degraded={plan.degraded} "
                  f"reason={plan.reject_reason or 'none'} halted={halt.halted}")

    summary = sched.run_trading_day(str(today), staged, inputs_fn,
                                    account_explained=account_explained)

    # --- 2026-11-10: the corporate-action gate's verdict goes INTO the heartbeat
    # before the verdict is read back. AFTER record_run (which replaces the
    # status file) and BEFORE check(): a stand-down, a seeding day or a feed
    # dead for three runs rewrites last_run.canonical / reason / alert, so the
    # file, the metric and the exit code cannot disagree. (They did: a
    # price-guard stand-down exited 70 with the heartbeat reading
    # canonical/clean/no-alert.) The block is written whether or not anything
    # was frozen — "the feed was asked and said nothing" must be visible to be
    # told apart from "the feed was never asked". ------------------------- #
    ca_recorded = False
    try:
        ca_gate.save()
        hb.record_corporate_actions(ca_gate.to_block())
        ca_recorded = True
    except Exception as exc:   # noqa: BLE001 — the verdict below still stands
        print(f"   CORP-ACT   heartbeat-record WARN {type(exc).__name__}: {exc}",
              file=sys.stderr)
    for _n in ca_gate.notices:
        print(f"   CORP-ACT   {_n}")

    # --- 3. heartbeat verdict → metrics + exit code ------------------- #
    v = hb.check(today, is_trading_day=True)
    # T-327j: a DENIED durable read is an integrity failure of the same class as a
    # denied push — the run's inputs were not what it believes they were — so it
    # flips the verdict here rather than merely printing (the T-288 lesson: never a
    # cheerful line where a failure occurred).
    canonical = bool(v.alive and not v.alert) and not pull_denied
    print(f"3. CYCLE     reconcile {summary.reconcile_clean_cycles}/"
          f"{summary.reconcile_total_cycles} clean | halted={summary.halted}")
    print(f"4. HEARTBEAT alive={v.alive} alert={v.alert} | {v.reason}")

    # The gate's verdict also flips the local variable directly — belt and
    # braces with the heartbeat rewrite above, so a failed heartbeat write can
    # never let a stood-down run exit 0.
    # INTENDED, and locked: if the gate's block could NOT be written to the
    # heartbeat, even an otherwise clean day exits 70. The block is the only
    # place "the feed was asked and what it said" is recorded; a run whose
    # corporate-action verdict left no trace is not a certified run.
    if ca_gate.noncanonical_reasons or not ca_recorded:
        canonical = False
        print("FATAL: [NN-FAIL-CLOSED] corporate-action gate — NON-CANONICAL"
              + (f"; book STOOD DOWN, {len(ca_gate.refused_orders)} order(s) refused, "
                 "nothing staged" if ca_gate.stand_down else "") + ": "
              + (" || ".join(ca_gate.noncanonical_reasons)
                 or "the gate's verdict could not be written to the heartbeat"),
              file=sys.stderr)

    # --- T-329: the STREAM's own daily verdict. AFTER record_run, like every other
    # heartbeat block — record_run REPLACES the status file, so anything stamped
    # before it is silently erased. A zero-order day is ambiguous between four very
    # different things (no note yet / the note asked for no change / the firewall
    # REJECTED it / the switch is pulled) and only a named reason tells them apart;
    # the notes-pull outcome rides along because a fail-closed HOLD is honest
    # evidence only if the note was actually reachable. Report-only. ---------- #
    if args.strategy == "llm_analyst" and plan is not None:
        try:
            hb.record_stream("llm_analyst", {
                "stream": STREAM_TOKEN["llm_analyst"], "note_as_of": plan.note_as_of,
                "n_orders": len(plan.orders), "targets": plan.targets,
                "degraded": bool(plan.degraded), "reject_reason": plan.reject_reason,
                # T-329c: a zero-order day now always names its cause. `no_view`
                # is the HEALTHY zero (the analyst looked and chose to hold, with
                # a stated reason); a bare zero with neither this nor a
                # reject_reason would mean the channel is dead again.
                "no_view": bool(plan.no_view), "no_view_reason": plan.no_view_reason,
                "prompt_version": (plan.note_prompt_version or "unknown"),
                "halted": bool(halt.halted), "halt_reason": halt.reason or None,
                "notes_pull_ok": bool((note_pull or {}).get("ok")),
                "notes_on_disk": (note_pull or {}).get(
                    "rels", {}).get(NOTES_RELS[0], {}).get("n_files"),
                "sub_budget_usd": (min(equity, args.sleeve_notional_cap)
                                   if args.sleeve_notional_cap else equity),
            })
        except Exception as exc:
            print(f"   LLM-ANALYST stream-record WARN {type(exc).__name__} "
                  f"(non-fatal, report-only)", file=sys.stderr)

    # --- T-412 review (item 7) POST-TRADE PUSH, account 1 only. Everything new between
    # the orders and the main push (the early alt-data pull, the 8-K feed, the event
    # interpreter's model calls) can take minutes, and a container killed in there used to
    # lose the day's order journal: tomorrow would resume from yesterday's state with every
    # fill unexplained. The trading record is made durable HERE, before any of it. It is
    # best-effort and seals nothing: step 5's push is still the one that decides canonical,
    # and a killed run still emits no metric, so the silent-stop alarm still fires. ------- #
    if args.strategy == "trend_sleeve":
        try:
            _early_push = cloud.push()
        except Exception as exc:   # noqa: BLE001 — step 5 pushes again and decides
            _early_push = f"raised {type(exc).__name__}"
        if _early_push is not True and cloud.cfg.enabled:
            print(f"   POST-TRADE PUSH WARN: {_early_push} — the order journal is not yet "
                  f"durable; step 5 pushes again", file=sys.stderr)
        else:
            print("   POST-TRADE PUSH ok (the order journal is durable before the slow steps)")

    # --- T-238 Part 2: forward-track the sleeve vs both robos + feed the
    # pre-registered EXECUTION-fidelity gates (report-only, never changes
    # trading). Tracking-error is recorded ONLY on SETTLED (non-rebalance)
    # days — a rebalance morning's book is pre-fill, so its held≠target is
    # intent, not a fidelity failure; rebalance-day fill quality is the
    # slippage gate's job (fed once the auction print is observed). --------- #
    if args.strategy == "trend_sleeve" and sleeve_closes:
        try:
            from paper_trader.sleeve_tracker import SleeveTracker
            equity = _account_value_after_orders(client, equity)
            did_rebalance = bool(plan.orders)
            # order-state errors this cycle: any un-clean reconcile + a halt.
            order_errs = ((summary.reconcile_total_cycles
                           - summary.reconcile_clean_cycles)
                          + (1 if summary.halted else 0))
            # Gate (a) EXECUTION fidelity = held vs the ACHIEVABLE WHOLE-SHARE
            # target, both on the SIZING basis (min(equity, cap)). The fractional
            # →whole-share rounding AND the notional cap are INTENDED, not
            # fidelity failures — plan.target_qty already embeds both. (Comparing
            # held-on-full-equity vs the fractional exposure spuriously fails on a
            # capped sleeve: 4 SPY of a $10k slice reads 0.03 of $100k vs a 0.33
            # target → te 0.60.) On a settled day held_qty==target_qty → te≈0.
            tgt_w = ({t: (plan.target_qty.get(t, 0) * sleeve_closes[t]) / sizing_equity
                      for t in sleeve_closes} if sizing_equity > 0 else dict(plan.targets))
            held_w = None
            if not did_rebalance and sizing_equity > 0:
                held_w = {t: (broker_positions.get(t, 0) * sleeve_closes[t]) / sizing_equity
                          for t in sleeve_closes}
            # gate (b): realized DAY-fill slippage vs the ARRIVAL price, counting
            # ONLY fills that happened after the arrival capture (a stale/
            # re-discovered fill is not this run's execution — T-288).
            slippage_bps = _fresh_fill_slippage_bps(staged, arrival_px, arrival_ts)
            tracker = SleeveTracker(root=str(root))
            # T-360: idle cash = the tier basis not deployed. NOT the broker's
            # cash, which holds the ~$90k this account may not touch.
            _invested = sum(int(q) * sleeve_closes[t]
                            for t, q in (broker_positions or {}).items()
                            if int(q) != 0 and t in sleeve_closes)
            _idle = max(float(sizing_equity) - _invested, 0.0) if sizing_equity else None
            tsum = tracker.record(
                str(today), equity, sleeve_closes,
                target_weights=tgt_w,
                held_weights=held_w,
                slippage_bps=slippage_bps,   # DAY fill vs arrival price (gate b)
                order_errors=order_errs,
                canonical=canonical,
                cash_balance=_idle, cash_rate=_cash_rate(client))
            eg = tsum.get("execution_gates", {})
            print(f"6. TRACK     sleeve forward vs robos: {tsum.get('status')} "
                  f"({tsum.get('n_days', tsum.get('sleeve', {}).get('n_days'))} pts)"
                  + (f" | sleeve MaxDD shallower than both robos="
                     f"{tsum.get('sleeve_mdd_shallower_than_both')}"
                     if tsum.get('status') == 'tracking' else ""))
            if eg:
                print(f"   EXEC-GATE  overall={eg.get('overall')} "
                      f"(execution fidelity only — NOT a performance verdict)")
            # --- T-276 BTC shadow: REPORT-ONLY forward validation of the +5%
            # BTC arm (never touches orders/weights/canonical). Reuses the REAL
            # sleeve daily return + a trend-ruled BTC leg. T-307: the BTC-USD signal
            # + IBIT basis price are now THREADED via Alpaca (crypto data is public,
            # IBIT via the stock client — both on alpaca-py already in the image), so
            # the shadow un-degrades and the T-272 clocks genuinely run. Fail-OPEN:
            # a None fetch → the shadow degrades that day (never fabricates). -------- #
            try:
                from paper_trader.btc_shadow import BtcShadowTracker
                from paper_trader.sleeve_tracker import RF_ANNUAL
                _prev = [p for p in tracker._load() if p["date"] < str(today)]
                _sleeve_ret = (equity / _prev[-1]["sleeve_equity"] - 1.0) if _prev else 0.0
                _btc_hist = client.fetch_btc_usd_history()          # Alpaca crypto (public)
                _ibit = None
                try:
                    _ir = client.fetch_daily_closes(["IBIT"])       # Alpaca stock (keyed)
                    if _ir.get("IBIT") is not None and len(_ir["IBIT"]):
                        _ibit = float(_ir["IBIT"].iloc[-1])
                except Exception:
                    _ibit = None
                bsum = BtcShadowTracker(root=str(root)).record(
                    str(today), _sleeve_ret, cash_daily_rate=RF_ANNUAL / 252.0,
                    btc_hist=_btc_hist, ibit_close=_ibit)
                print(f"   BTC-SHADOW n_days={bsum.get('n_days')} "
                      f"clean={bsum.get('n_clean')} degraded={bsum.get('n_degraded')} "
                      f"(report-only T-272 forward validation; BTC threaded via Alpaca)")
            except Exception as exc:
                print(f"   BTC-SHADOW warn: {type(exc).__name__} (non-fatal)")
            # --- T-316 DBMF SHADOW: the 5% managed-futures leg, report-only. This is
            # the ONLY live clock that can answer the "3rd uncorrelated stream" question
            # (T-248/T-263 tripwire #2) — every BACKTEST proxy hit a data wall, not a
            # verdict (T-296 basis-walled; T-313 refuted at the data stage). The leg is
            # deliberately UNGATED (DBMF is itself a trend program; T-296 measured that
            # stacking our gate on an internally-overlaid fund INTERFERES). Fail-OPEN:
            # no price → the day degrades, the leg parks at 0, never fabricated. ------ #
            try:
                from paper_trader.dbmf_shadow import DBMF_TICKER, DbmfShadowBook
                _prev_d = [p for p in tracker._load() if p["date"] < str(today)]
                _sleeve_ret_d = (equity / _prev_d[-1]["sleeve_equity"] - 1.0) if _prev_d else 0.0
                _dbmf = None
                try:
                    _dr = client.fetch_daily_closes([DBMF_TICKER])   # Alpaca stock (keyed)
                    if _dr.get(DBMF_TICKER) is not None and len(_dr[DBMF_TICKER]):
                        _dbmf = float(_dr[DBMF_TICKER].iloc[-1])
                except Exception:
                    _dbmf = None
                dsum = DbmfShadowBook(root=str(root)).record(
                    str(today), _sleeve_ret_d, dbmf_close=_dbmf)
                print(f"   DBMF-SHADOW n_days={dsum.get('n_days')} "
                      f"clean={dsum.get('n_clean')} degraded={dsum.get('n_degraded')}"
                      + (f" corr={dsum.get('corr_dbmf_sleeve_todate')}"
                         if dsum.get('corr_dbmf_sleeve_todate') is not None else "")
                      + " (report-only T-316 3rd-stream forward clock)")
            except Exception as exc:
                print(f"   DBMF-SHADOW warn: {type(exc).__name__} (non-fatal)")
            # --- T-412 STEP ORDER: the alt-data files account 1 reads before step 7
            # (S3 -> local, read-only for trading) arrive HERE, before their first reader —
            # the thesis book's falsifier checks, the intel pulse (agentic rate-path tool,
            # scan context, the event interpreter's 8-K feed) and the eval harness
            # (Kalshi/FOMC settlement, the market-implied baseline). They used to arrive
            # only with the hoard in step 7, so in a fresh container every one of those
            # read an empty directory. Orders were submitted and the journal pushed ABOVE;
            # this pull is about 1.5 MB, bounded, and cannot raise out of this block. The
            # hoard pull and the ARCHIVE (the network fetch) are NOT moved: step 7, after
            # the main push, fail-open. ---------------------------------------------------- #
            try:
                _alt_ok = alt_sync.ensure(timeout_s=ALTDATA_EARLY_PULL_TIMEOUT_S)
                print(f"   ALTDATA-PULL early={_alt_ok} (the files read before step 7; "
                      f"S3 {'enabled' if cloud.cfg.enabled else 'disabled — local files only'})")
                register.arrived(_sr.ALTDATA_PULL, ok=_alt_ok or not cloud.cfg.enabled,
                                 detail=("synced" if _alt_ok else
                                         ("S3 disabled — local files only"
                                          if not cloud.cfg.enabled else
                                          "early sync FAILED or timed out")))
            except Exception as exc:
                print(f"   ALTDATA-PULL warn: {type(exc).__name__}: {exc} (non-fatal; "
                      f"step 7 records it)", file=sys.stderr)
                register.arrived(_sr.ALTDATA_PULL, ok=False,
                                 detail=f"raised {type(exc).__name__}")
            # --- T-412 THE EVENT DESK'S FEED: the forward EDGAR 8-K item feed, fetched
            # into the synced alt-data directory BEFORE the intel pulse reads it (step 7
            # pushes it to S3 with the rest of the hoard). SEC hosts only, the project's
            # SEC user agent, a request cap and a wall-clock budget; fail-open. --------- #
            try:
                from paper_trader.altdata_archive import run_8k_feed
                _k8 = run_8k_feed(str(root), as_of=str(today))
                print(f"   EDGAR-8K   {_k8.report}")
                register.arrived(_sr.EDGAR_8K_FETCH, ok=_k8.ok, detail=_k8.report)
            except Exception as exc:
                print(f"   EDGAR-8K   warn: {type(exc).__name__} (non-fatal)", file=sys.stderr)
                register.arrived(_sr.EDGAR_8K_FETCH, ok=False,
                                 detail=f"raised {type(exc).__name__}")
            # --- T-322 EVENT DESK: D's typed event calls become a TRADING record, not
            # just Brier predictions ("act like a trader" — a filing drops, you size it).
            # Two desks on ONE machinery (parameterized, not forked): D's event feed and
            # E/T-321's agentic-analyst feed (the latter dormant until its feed lands).
            # The gate is D's OWN T-304 bar #5, so the desk record and the Brier record
            # share one standard. Report-only; fail-closed parking, never a fake fill. --- #
            try:
                from intelligence.analyst.eval_harness import last_completed_session
                from intelligence.event_call.eightk_feed import (FORWARD_PANEL_REL,
                                                                 delisted_by, load_delistings)
                from paper_trader.event_shadow_book import EVENT_DESK, EventShadowBook
                from paper_trader.report_prices import (fetch_closes, fresh_prices, last_bars,
                                                        last_prices)
                # ANALYST_DESK retired T-355: its feed never existed and the agentic
                # arm's output is weights, not calls — it is booked by LlmShadowBook
                # below instead. One desk on this machinery now.
                register.read(_sr.EVENT_DESK)
                try:
                    _gone = load_delistings(root / FORWARD_PANEL_REL)
                except Exception as exc:       # no evidence today: nothing closes or voids on it
                    _gone = {}
                    print(f"   EVENT-DESK no delisting evidence: {type(exc).__name__}")
                for _cfg in (EVENT_DESK,):
                    _bk = EventShadowBook(cfg=_cfg, root=str(root))
                    _calls, _why = _bk._load_calls(str(today))
                    # T-412: prices FOLLOW the book — open positions + the PRIOR session's
                    # calls (what record() opens: signal t, fill t+1) + the twin, plus any
                    # call dated today. Before, only today's calls were priced, so the
                    # desk's first call would have parked for want of a price.
                    _syms = sorted(set(_bk.pending_symbols(str(today)))
                                   | {str(c.get("symbol", "")).upper() for c in _calls})
                    # one bad symbol must not park every other call (report_prices)
                    _got = fetch_closes(client, _syms, lookback_days=10)
                    # T-436: only a price from the last completed session or later stands
                    # for today; an older one is a company that stopped trading.
                    _px = fresh_prices(_got, since=last_completed_session(str(today)).date())
                    if _got.dropped:
                        print(f"   EVENT-DESK no price for {_got.dropped}")
                        # a takeover's missing price is explained by its own filing
                        _odd = {k: v for k, v in _got.dropped.items()
                                if not delisted_by(_gone, k, str(today))}
                        register.outcome(_sr.EVENT_DESK, {"unpriced": _got.dropped}, problem=(
                            f"no price for {len(_odd)} of {len(_syms)} symbol(s): "
                            f"{_odd}") if _odd else None)
                    _es = _bk.record(str(today), closes=_px, calls=_calls or None,
                                     bars=last_bars(_got), final=last_prices(_got),
                                     delistings=_gone)
                    print(f"   EVENT-DESK[{_cfg.name}] days={_es.get('n_days')} "
                          f"open={_es.get('n_open')} closed={_es.get('n_closed')}"
                          + (f" void={_es['n_void']}" if _es.get("n_void") else "")
                          + f" trades={_es.get('n_trades')}"
                          + (f" mean_excess_vs_twin={_es.get('mean_excess_vs_twin')}"
                             if _es.get('mean_excess_vs_twin') is not None else "")
                          + " (report-only T-322; gate = D/T-304 bar)")
            except Exception as exc:
                print(f"   EVENT-DESK warn: {type(exc).__name__} (non-fatal)")
                register.raised(_sr.EVENT_DESK, exc)
            # --- T-326 THESIS BOOKS: D's thesis desk gets a virtual book. Differs from
            # the fixed-horizon desks: months-long holds, FALSIFIER-triggered exits, and
            # multi-leg baskets. Two channel sub-books (machine / user_seeded) so the
            # records never blend. Scoring defers to D's OWN T-324 promotion_check —
            # one standard, not a second. Report-only, fail-closed. -------------------- #
            try:
                from paper_trader.report_prices import fetch_closes, last_prices
                from paper_trader.thesis_book import (MACHINE_DESK, USER_DESK, ThesisBook)
                register.read(_sr.THESIS_BOOK)
                for _tcfg in (MACHINE_DESK, USER_DESK):
                    _tb = ThesisBook(cfg=_tcfg, root=str(root))
                    # T-412 (T-411 C6): RESOLVE the open baskets' falsifiers with A's own
                    # eval-harness resolvers, from data this run has — live closes for
                    # every symbol a falsifier names (untrimmed: resolution looks back at
                    # bars that already exist) and the alt-data pulled above for Kalshi/
                    # FOMC ones. A falsifier that cannot be decided here is recorded as
                    # `unresolvable` with the reason, never as 'not fired'; its check_by
                    # deadline still closes the thesis (fail-closed).
                    _fstat = _resolve_open_falsifiers(_tb, today=today, client=client,
                                                      root=root, live=eval_price_series)
                    _fc = {}
                    for _st in (s["status"] for v in _fstat.values() for s in v):
                        _fc[_st] = _fc.get(_st, 0) + 1
                    if _fstat:
                        print(f"   THESIS-FALSIFIERS[{_tcfg.name}] {_fc} across "
                              f"{len(_fstat)} open thesis(es)")
                    # T-343: the fetch FOLLOWS the book — pending legs + open legs + the
                    # twin + the legs of the session `record()` will actually consume.
                    # The old gather read theses dated TODAY while record() consumes the
                    # PRIOR session, so a newly-filed leg was never priced and the thesis
                    # parked. Nobody can pre-list what the machine will pick (FN, AMTM).
                    _tsyms = _tb.pending_symbols(str(today))
                    # one unpriceable leg must not park every other basket (report_prices)
                    _tpx = last_prices(fetch_closes(client, _tsyms, lookback_days=10))
                    _miss = [s for s in _tsyms if s not in _tpx]
                    # record() loads the prior session's theses itself; do NOT pass today's.
                    _ts = _tb.record(str(today), closes=_tpx, falsifier_status=_fstat)
                    # T-347: an approaching expiry must reach the NOTIFY path, not
                    # just the book's own reasons — the window is a deadline on us.
                    if _ts.get("expiring"):
                        try:
                            hb.record_thesis_expiry(_tcfg.name, _ts["expiring"])
                        except Exception as _e:
                            print(f"   THESIS-EXPIRY warn: {type(_e).__name__} (non-fatal)")
                    print(f"   THESIS-BOOK[{_tcfg.name}] days={_ts.get('n_days')} "
                          f"open={_ts.get('n_open')} closed={_ts.get('n_closed')}"
                          + (f" falsified={_ts.get('n_falsified')}"
                             if _ts.get('n_falsified') else "")
                          + (f" pending={_ts.get('n_pending')}"
                             if _ts.get('n_pending') else "")
                          + (f" fetched={len(_tpx)}/{len(_tsyms)}"
                             f" no-price={','.join(_miss)}" if _miss
                             else f" fetched={len(_tpx)}/{len(_tsyms)}")
                          + " (report-only T-326; gate = D/T-324 bar)")
            except Exception as exc:
                print(f"   THESIS-BOOK warn: {type(exc).__name__} (non-fatal)")
                register.raised(_sr.THESIS_BOOK, exc)
            # --- T-328 LIVE BOOKS: the performance laboratory. Four report-only NAV-vs-twin
            # books (SPY null / quality satellite / sleeve-at-$50K / momentum satellite,
            # T-350). Performance testing scales through BOOKS, not accounts. The sleeve-tier
            # book needs a live STANCE, supplied from this run's own plan signals — absent
            # it it parks (never a fabricated exposure). Report-only, zero order effect.
            # (T-425, 2026-12-01: the damped-offense book is retired; its original wording
            # of this comment is kept in Archive/paper_trader_damped_offense_t425/.) ---- #
            try:
                from paper_trader.live_books import (ALL_BOOKS, CASH_RATE_TICKER,
                                                     LiveBook)
                # T-332a: BIL rides the SAME fetch — its daily total return prices the
                # cash-drag ANNOTATION (live paper cash earns 0%; the backtest spec credits
                # the short rate). Absent it the books accrue NOTHING and say so.
                _bsyms = sorted({s for bk in ALL_BOOKS for s in bk.symbols}
                                | {CASH_RATE_TICKER})
                _bpx = {}
                try:
                    _bf = client.fetch_daily_closes(_bsyms, lookback_days=10)
                    _bpx = {t: float(v.iloc[-1]) for t, v in _bf.items()
                            if v is not None and len(v)}
                except Exception:
                    _bpx = {}
                # the live stances this run already computed (never re-derived)
                for _t, _e in (getattr(plan, "signals", {}) or {}).items():
                    _bpx[f"_sleeve_expo_{_t}"] = float(_e)
                # T-425: the `_offense_expo_*` stance feed is archived with the retired
                # damped-offense book. It sat here behind `args.strategy == "offense_sso"`,
                # inside the trend_sleeve branch, so it never ran
                # (Archive/paper_trader_damped_offense_t425/).
                # 2026-11-10: the books hold SHARES and are marked at split-ADJUSTED
                # closes, so they need the split feed too (MTUM's 4-for-1 printed
                # momentum_satellite at −76%, degraded: False). 30 days back, so a
                # book parked on an unconfirmed move is released when the feed
                # finally confirms. An UNAVAILABLE feed is passed through AS
                # unavailable — the book then parks on a split-shaped move.
                import datetime as _dtb
                # …and back to the oldest mark a PARKED book is still frozen
                # against (capped at 60 days), so its split is still asked about.
                _bfirst = today - _dtb.timedelta(days=30)
                for _spec in ALL_BOOKS:
                    _ref = LiveBook(_spec, root=str(root)).oldest_reference()
                    if _ref:
                        _bfirst = min(_bfirst, _dtb.date.fromisoformat(_ref[:10])
                                      - _dtb.timedelta(days=1))
                _bfirst = max(_bfirst, today - _dtb.timedelta(days=60))
                _bsplits = fetch_splits(
                    ca_fetch if ca_fetch is not None
                    else getattr(client, "fetch_corporate_actions", None),
                    [s for bk in ALL_BOOKS for s in bk.symbols],
                    _bfirst, today)
                for _spec in ALL_BOOKS:
                    _lb = LiveBook(_spec, root=str(root))
                    _ls = _lb.record(str(today), _bpx, splits=_bsplits)
                    print(f"   LIVE-BOOK[{_spec.name}] days_accrued={_ls.get('days_accrued')} "
                          f"nav={_ls.get('book_nav')} twin={_ls.get('twin_nav')}"
                          + (f" excess_growth={_ls.get('excess_growth')}"
                             if _ls.get('excess_growth') is not None else "")
                          + " (report-only T-328; NOT EVALUABLE on a short record)")
            except Exception as exc:
                print(f"   LIVE-BOOK warn: {type(exc).__name__} (non-fatal)")
            # (T-329d3: the T-338 clock census + T-342 channel liveness used to run
            # HERE — before the intel pulse, shadow book, eval, and news append whose
            # artifacts five of its clocks measure, so those clocks false-MISSED every
            # day. Both now run at the TRUE tail of the run, after step 8. Found by
            # the census's own first in-cloud emission on 2026-08-26.)
            # --- T-310 INTEL PULSE: the day's report-only LLM steps — the analyst
            # note (PERSISTED to data/intel/analyst_notes/, which is what wakes the
            # shadow book below the NEXT day + feeds the eval harness), A's ops
            # watchdog, and D's forward-only event interpreter. All fail-open +
            # KEY-OPTIONAL: with no ANTHROPIC_API_KEY every step clean-skips (an
            # honest "no adapter" record, never a fabricated note). Runs on the
            # account-1 branch only; report-only, never touches the trading verdict.
            # --- T-325 (post-Wed zero-thesis fix): pull the recent news TAPE from
            # S3 BEFORE the intel pulse. The whole pulse (analyst + agentic + weekly
            # scan) reads the news panel, but the current-month append/push happens
            # LATER (step 8) — so without this the panel is EMPTY at read time and
            # the strong-tier scan files 0 on an empty bundle (the Wed 2026-07-29
            # defect: n_documents=0). Weekly scan-due → deeper 4-month pull for a rich
            # thematic tape; else current month only (cheap daily read-path). Report-
            # only, never fatal. ------------------------------------------------- #
            try:
                from intelligence.thesis_desk.thesis_scan import due as _scan_due
                _sd = _scan_due(str(today), path=root / "data/intel/thesis_scan_state.json")
                # ≥3 months every day so the daily analysts have real recent depth
                # (early in a month the current partition alone is thin); 4 when the
                # weekly scan is due for a richer thematic tape. ~25MB, not the 264MB
                # history — the read-path cost the original 1-month design guarded.
                _npm = cloud.pull_news_recent(today, n_months=(4 if _sd else 3))
                print(f"   NEWS-TAPE  pulled {_npm} recent month(s) before the pulse "
                      f"(scan_due={_sd})")
                register.arrived(_sr.NEWS_RECENT_PULL,
                                 ok=bool(_npm) or not cloud.cfg.enabled,
                                 detail=(f"{_npm} month partition(s)" if cloud.cfg.enabled
                                         else "S3 disabled — local files only"))
            except Exception as exc:
                print(f"   NEWS-TAPE warn: {type(exc).__name__} (non-fatal)")
                register.arrived(_sr.NEWS_RECENT_PULL, ok=False,
                                 detail=f"raised {type(exc).__name__}")
            try:
                from paper_trader.intel_pulse import run_intel_pulse
                _eq = equity      # the value this run checked before sizing (T-445)
                _held_w = {t: round(broker_positions.get(t, 0) * sleeve_closes[t] / _eq, 4)
                           for t in sleeve_closes} if sleeve_closes else {}
                register.read(_sr.INTEL_PULSE)
                _ip = run_intel_pulse(
                    str(today), portfolios={"sleeve": _held_w},
                    allowlist=list(SLEEVE_UNIVERSE), root=str(root),
                    now_iso=now_et().isoformat(),
                    # the last completed session, from this run's own price series: the
                    # event interpreter's window must reach back to it across a holiday
                    prev_session=str(latest_bar_date) if latest_bar_date else None,
                    # T-448: the closes this run traded on (completed sessions, already in
                    # memory) answer the agentic arm's price questions. No extra request.
                    live_closes=eval_price_series, prev_heartbeat=prev_heartbeat)
                print(f"   INTEL      {_ip.summary_line()}")
                # T-412: the event interpreter's view of its feed, on the record.
                # T-419: with the causes of its invalid and refused calls (counts by
                # cause), in the line and in the register outcome.
                _ev = _ip.event if isinstance(_ip.event, dict) else {}
                print(_sr.event_feed_line(_ev))
                register.outcome(_sr.INTEL_PULSE, {"event": {
                    k: _ev.get(k) for k in _sr.EVENT_OUTCOME_KEYS}},
                    problem=_sr.event_interpreter_problems(_ev))
                # T-448: what the agentic arm's tools answered. A tool that should always
                # have an answer and gave none to any question is a fault in its feed.
                from paper_trader.intel_pulse import tool_answer_problems
                _ta = (_ip.agentic or {}).get("tool_answers") or {}
                print(f"   AGENT-TOOLS {_ta or 'no tool calls'}")
                register.outcome(_sr.INTEL_PULSE, {"agentic_tools": _ta},
                                 problem=tool_answer_problems(_ta))
            except Exception as exc:
                print(f"   INTEL warn: {type(exc).__name__} (non-fatal, report-only)")
                register.raised(_sr.INTEL_PULSE, exc)
            # --- T-302 LLM shadow book: REPORT-ONLY virtual book of the analyst's
            # hypothetical actions vs a 60/40 twin (never touches orders/weights).
            # Gated on a note EXISTING → ships dormant-but-armed; wakes the day E's
            # first validated note lands. Fill = yesterday's note @ today's close
            # (signal-t/fill-t+1, no look-ahead); firewall re-enforced fail-closed. -- #
            # T-355: TWO ARMS on this ONE machinery (parameterized, not forked — the
            # same discipline the desk used). The constrained arm is unchanged and is
            # STILL the only book that feeds `_shadow_twin` → the eval harness's
            # directional G1 leg: that is a running measurement with its own accrued
            # history, and quietly swapping or blending its input would corrupt it.
            # The agentic arm gets its OWN book and its own t=0, so the A/B compares
            # two records rather than one record and an assumption.
            _shadow_twin = None
            for _arm, _kw, _feeds_eval in (
                ("", {}, True),
                ("agentic", {"path": "data/state/llm_shadow_book_agentic.json",
                             "notes_dir": "data/intel/analyst_notes_agentic"}, False)):
                _tag = f"LLM-SHADOW[{_arm}]" if _arm else "LLM-SHADOW"
                register.read(_sr.LLM_SHADOW_AGENTIC if _arm else _sr.LLM_SHADOW)
                try:
                    from paper_trader.llm_shadow_book import LlmShadowBook
                    _lsb = LlmShadowBook(root=str(root), **_kw)
                    _note, _reason = _lsb._load_yesterday_note(str(today))
                    _held = list(_lsb._state()["book"]["positions"].keys())
                    if _note is None and not _held:
                        print(f"   {_tag} dormant (no analyst note yet — armed, waiting on first note)")
                        continue
                    _syms = set(_held) | {"SPY", "AGG"} | {
                        a["symbol"] for a in (_note or {}).get("hypothetical_actions", [])
                        if a.get("account") == "shadow"}
                    _closes = None
                    try:
                        _raw = client.fetch_daily_closes(sorted(_syms))
                        _closes = {s: float(v.iloc[-1]) for s, v in _raw.items() if len(v)}
                    except Exception:
                        _closes = None      # fail-closed → degraded (positions hold)
                    lsum = _lsb.record(str(today), closes=_closes, note=_note, note_reason=_reason)
                    if _feeds_eval:
                        _shadow_twin = {"book_nav": lsum.get("book_nav"),
                                        "twin_nav": lsum.get("twin_nav"),
                                        "n_days": lsum.get("n_days")}
                    print(f"   {_tag} n_days={lsum['n_days']} clean={lsum['n_clean']} "
                          f"book_nav={lsum['book_nav']} vs twin={lsum['twin_nav']} "
                          f"rejected={lsum['n_rejected']} (report-only analyst record)")
                except Exception as exc:
                    print(f"   {_tag} warn: {type(exc).__name__} (non-fatal)")
                    register.raised(_sr.LLM_SHADOW_AGENTIC if _arm else _sr.LLM_SHADOW, exc)
            # --- T-308 EVAL HARNESS: resolve expired analyst + event-call predictions
            # against prices/Kalshi/FRED/calendar; append-only log + summary (skill,
            # calibration, g1_skill). REPORT-ONLY, fully fail-open (never blocks trading).
            # Consumes analyst notes + D's event_calls.jsonl (note-shaped, unchanged) +
            # the shadow-book twin for the directional G1 leg. -------------------------- #
            try:
                from intelligence.analyst import eval_harness as _eh

                # T-412: live closes for EVERY symbol a due-and-unsettled prediction
                # names, not just the sleeve's three. The fallback below reads
                # data/processed/<SYM>_1d.csv, which is not in the paper image, so any
                # other symbol could never resolve in the cloud.
                _eval_live = dict(eval_price_series)
                try:
                    _eval_live.update(_live_series_for(
                        client, _eh.pending_price_symbols(str(today), root=root),
                        _eval_live, before=today))
                except Exception as _e:   # noqa: BLE001
                    print(f"   EVAL       price pre-fetch warn: {type(_e).__name__} "
                          f"(non-fatal; unresolved symbols are named below)")

                def _price_fn(sym, _live=_eval_live):
                    """T-331: prefer the LIVE PIT-trimmed series fetched this pulse;
                    fall back to the baked substrate for symbols outside the sleeve
                    universe. Without this every resolution fails closed forever on
                    the stale baked CSVs (the second broken clock)."""
                    s = _live.get(sym)
                    if s is None:
                        s = _live.get(str(sym).upper())
                    if s is not None and len(s):
                        return s
                    return _eh._disk_price(sym)

                # root=: the log + summary are WRITTEN, and the notes + event ledger
                # READ, under this run's root (where cloud_state syncs them) — not the
                # module's checkout, which an off-root run would overwrite (2026-11-19).
                # T-412: and the Kalshi/FRED settlement data is read under it too.
                register.read(_sr.EVAL_HARNESS)
                _es = _eh.run(str(today), price_fn=_price_fn, directional=_shadow_twin,
                              root=root)
                _g1 = _es.get("g1_skill", {}).get("vs_market_implied") or {}
                _rt = _eh.resolved_today(str(today), root=root)
                print(f"   EVAL resolved={_es.get('n_resolvable', 0)}/{_es.get('n_records', 0)} "
                      f"brier={_es.get('brier')} g1_vs_implied_ci_low={_g1.get('diff_ci_low')} "
                      f"clears={_g1.get('clears')}{_eh.g1_log_flags(_es)} | today: {_rt['n_resolved']}/{_rt['n_judged']} "
                      f"judged resolved (due {_rt['n_due']}, awaiting their data "
                      f"{_rt['n_awaiting']}, chronic {_rt['n_chronic']})"
                      + (f", unresolved {_rt['unresolvable_reasons']} "
                         f"symbols={_rt['unresolvable_price_symbols']}"
                         if _rt["n_due"] > _rt["n_resolved"] else "")
                      + " (report-only prediction ledger)")
                register.outcome(_sr.EVAL_HARNESS, _rt, problem=_eh.resolution_problem(_rt))
            except Exception as exc:
                print(f"   EVAL warn: {type(exc).__name__} (non-fatal)")
                register.raised(_sr.EVAL_HARNESS, exc)
            # --- T-344 DIGEST: the weekly performance digest as a FRIDAY pulse
            # step (docs/Core/digest_wiring_spec_t344.md — closing 'the surface
            # built to watch everything was the last unwatched clock').
            # REPORT-ONLY + FAIL-OPEN, exactly the T-308 eval contract. Runs LAST
            # in this branch: it reads the trackers/books/shadow state the steps
            # above just wrote. NO Monday catch-up — a digest is a weekly
            # snapshot; back-dating one would stamp Monday's state as Friday's
            # (the miss is made visible by C's artifact-derived census clock,
            # never repaired here). ------------------------------------------ #
            try:
                import datetime as _dt
                if _dt.date.fromisoformat(str(today)).weekday() == 4:   # Friday
                    from intelligence.analyst.performance_digest import generate
                    _dg = generate(_digest_streams(root), as_of=str(today), root=root)
                    print(f"   DIGEST     streams={_dg.get('streams')} "
                          f"ok={_dg.get('ok')} path={_dg.get('path')}"
                          + ("" if _dg.get("ok") else f" err={_dg.get('error')}"))
                    # Durability: the container cannot git-commit, so push the
                    # render to S3 under the account's own (already-granted)
                    # paper_state prefix — a digest that renders and evaporates
                    # is the failure class this step exists to close.
                    if _dg.get("ok") and cloud.cfg.enabled:
                        for _p in filter(None, (_dg.get("path"), _dg.get("archived"))):
                            _r = cloud._aws("s3", "cp", str(_p),
                                            f"{cloud.cfg.s3_root}/docs/{Path(_p).name}")
                            if getattr(_r, "returncode", 1) != 0:
                                print("   DIGEST     WARN s3 push failed "
                                      f"({Path(_p).name}) — render is container-local only",
                                      file=sys.stderr)
            except Exception as exc:
                print(f"   DIGEST warn: {type(exc).__name__} (non-fatal, report-only)")
            # --- T-345 ADVISOR SURFACE: monthly OR on-change (the wiring spec's
            # second half; same report-only/fail-open contract as the digest).
            # Cadence is ARTIFACT-DERIVED (the rendered file's own date — never a
            # run-flag): render on the first pulse of a new month, or when the
            # wrapper census's as_of is newer than the artifact (a changed input
            # must not leave a quietly-wrong page). The artifact rides
            # DURABLE_PATHS, so the S3-synced copy — not the image-baked one —
            # is what the cadence reads and the census clock checks. Inputs match
            # the committed first render exactly (v0 $10k ASSUMED, $7k/yr Roth,
            # 7%/yr, extra from the census's own capacity figure); the generator
            # itself refuses to write if any banned pressure word appears.
            try:
                import datetime as _dt2
                import json as _json2
                import re as _re2
                _surf = root / "docs/State/advisor_surface.md"
                _cens_p = root / "config/wrapper_census.json"
                _cens = _json2.loads(_cens_p.read_text()) if _cens_p.exists() else None
                _m = (_re2.search(r"(\d{4}-\d{2}-\d{2})", _surf.read_text()[:200])
                      if _surf.exists() else None)
                _last = _m.group(1) if _m else None
                _due = (_last is None
                        or _last[:7] != str(today)[:7]
                        or (bool(_cens) and str(_cens.get("as_of", "")) > _last))
                if _due:
                    from intelligence.analyst.advisor_surface import generate as _adv_gen
                    _extra = float(((_cens or {}).get("capacity") or {})
                                   .get("extra_annual_capacity", 1000.0))
                    _ad = _adv_gen(10_000.0, 7_000.0, 0.07, as_of=str(today),
                                   wrapper_census=_cens, extra=_extra, out_path=_surf)
                    print(f"   ADVISOR    ok={_ad.get('ok')} "
                          f"census={_ad.get('census_present')}"
                          + ("" if _ad.get("ok") else f" err={_ad.get('error')}"))
                else:
                    print(f"   ADVISOR    not due (last={_last}, month unchanged, "
                          f"census as_of not newer)")
            except Exception as exc:
                print(f"   ADVISOR warn: {type(exc).__name__} (non-fatal, report-only)")
        except Exception as exc:
            print(f"   TRACK warn: {type(exc).__name__} (non-fatal)")

    elif (args.strategy in ("offense_sso", "sleeve_btc", "llm_analyst", "deploy_candidate")
          and sleeve_closes and family_state):
        # T-288 fleet Accounts 2/3 forward tracker + report-only execution gates
        # (shared helper; per-strategy tracker file; robo benchmark = SPY/AGG/GLD).
        try:
            equity = _account_value_after_orders(client, equity)
            robo_closes = {t: sleeve_closes[t] for t in ("SPY", "AGG", "GLD")
                           if t in sleeve_closes}
            tsum = _record_family_tracker(
                strategy=args.strategy,
                cash_rate=_cash_rate(client),
                tracker_path=f"data/state/{family_state['tracker_file']}",
                plan=plan, closes_latest=sleeve_closes, equity=equity,
                sizing_equity=sizing_equity, broker_positions=broker_positions,
                staged=staged, arrival_px=arrival_px, arrival_ts=arrival_ts,
                summary=summary,
                canonical=canonical, root=root, robo_closes=robo_closes)
            eg = tsum.get("execution_gates", {})
            print(f"6. TRACK     {family_state['label']} forward: {tsum.get('status')} "
                  f"({tsum.get('n_days', tsum.get('sleeve', {}).get('n_days'))} pts)"
                  + (f" | exec-gate overall={eg.get('overall')}" if eg else ""))
            # Account 3 (sleeve_btc): the live IBIT-vs-BTC-USD basis is the T-272
            # construction check. T-307 threaded the BTC-USD leg (Alpaca crypto) into
            # Account 1's BtcShadowTracker, which now records IBIT + BTC-USD daily —
            # its forward_gates() basis line accrues a real number (≥30 clean days).
            # We still print Account-3's own IBIT leg here; the cross-account basis
            # reads off Account 1's shadow, never a fabricated number.
            if args.strategy == "sleeve_btc":
                ibit_w = plan.targets.get("IBIT")
                print(f"   IBIT-BASIS  account-3 IBIT target_w={ibit_w} | "
                      f"divergence-vs-BTC-USD shadow = PENDING BTC-data thread "
                      f"(D panel) — report-only")
        except Exception as exc:
            print(f"   TRACK warn: {type(exc).__name__} (non-fatal)")

    # --- T-288 econ-health: the economic/behavioral tripwires the dead-man's-
    # switch can't see (no-trade-in-N-days, stale bars, orphan holdings). RUNS
    # BEFORE the push so the econ_health status block persists this run (the
    # heartbeat json is in DURABLE_PATHS). REPORT-ONLY + fully fail-open: it must
    # NEVER touch `canonical` (an economically-stale day is investigate-signal,
    # not an operational failure) — the whole block is try/excepted so it can't
    # raise into the trading path. A trip fires the heartbeat's separate loud
    # notify channel so silent economic drift can't hide behind a green light. -- #
    try:
        import datetime as _dt
        from paper_trader.econ_health import evaluate_econ_health
        # The managed universe is "what has an exit rule", NOT "what carries a
        # target weight". deploy_candidate's cash leg (SGOV) absorbs the residue
        # and therefore holds no weight, so reading `targets` alone reported the
        # deliberate cash leg as an orphan — permanently, since the condition can
        # never clear. A heartbeat that is degraded every single day teaches its
        # reader to ignore `degraded`, which is the one thing that field cannot
        # afford. Constructors that manage anything off-target declare it; the
        # rest fall through to `targets`, which is exactly right for them.
        managed_universe = None
        if plan is not None:
            managed_universe = list(getattr(plan, "managed_universe", None)
                                    or plan.targets.keys())
        last_trade_date = max(
            (_dt.date.fromisoformat(o.trade_date) for o in om.orders.values()),
            default=None)
        # exact (start, end] trading-day count, calendar-backed (holiday-aware).
        def _td_count(a, b):
            return sum(1 for n in range(1, (b - a).days + 1)
                       if cal.is_trading_day(a + _dt.timedelta(n)))
        report = evaluate_econ_health(
            today=today, managed_universe=managed_universe,
            broker_positions=broker_positions, last_trade_date=last_trade_date,
            latest_bar_date=latest_bar_date, trading_day_counter=_td_count)
        hb.record_econ_health(report)
        print(f"9. ECON-HEALTH {report.summary_line()}")
    except Exception as exc:
        # Fail-open: an econ-health miss must never touch the trading exit code.
        print(f"9. ECON-HEALTH WARN {type(exc).__name__} (non-fatal, report-only)",
              file=sys.stderr)

    # --- T-357 FLEET MIRROR slice: the tier-honest view of THIS account, written
    # into THIS account's prefix. The serving layer assembles the pinned
    # `accounts[]` array at read time — one account cannot write a whole-fleet
    # object, because the accounts run in separate containers at separate times
    # and the last writer would overwrite its siblings. DISPLAY-ONLY and
    # read-only: nothing downstream of this can move machine state. Runs BEFORE
    # the push so the slice persists this run (it is in DURABLE_PATHS). Fully
    # fail-open — a display surface must never touch the trading exit code. ---- #
    try:
        import datetime as _dt    # bound HERE, not borrowed from an earlier block
        from paper_trader.fleet_mirror import build_slice, MirrorSlice, read_prev_slice
        # Basis = what this account ACTUALLY paid, from its own filled orders —
        # the same thing A's digest means by `lots`, so the two surfaces cannot
        # report different money. T-401 (4): the positions come from the SAME
        # pass — the pre-trade broker capture plus the fills journaled since —
        # so a rebalance day no longer pairs yesterday's shares with today's basis.
        _basis, _positions = _mirror_book(om.orders.values(), broker_positions,
                                          filled_at_capture)
        # T-401 review: the capture can ALREADY hold a fill the journal records only
        # later — a resting order that fills between the capture-time poll and
        # list_positions(), or whose capture poll raised (swallowed above). The
        # fill is then counted twice (the review's attack_race: MTUM 50 vs the
        # broker's 25, tier_equity 22,255 vs 11,166). So the broker is read again
        # AFTER trading; if it disagrees with capture + journal, the rows show the
        # broker's holdings and tier_equity AND tier cash are withheld with the
        # reason (build_slice) — no figure this run cannot vouch for is published.
        _withhold = None
        try:
            _after = {p["symbol"]: int(p["qty"]) for p in client.list_positions()}
        except Exception as exc:    # a failed READ: nothing to vouch for the book with
            _withhold = (f"broker positions could not be re-read after trading "
                         f"({type(exc).__name__}); tier_equity withheld, not unverified")
        else:
            _seen = {t: q for t, q in _after.items() if q}
            _ours = {t: q for t, q in _positions.items() if q}
            if _seen != _ours:
                _withhold = (f"positions disagree after trading: the broker holds {_seen}, "
                             f"the pre-trade capture plus the journal's fills since give "
                             f"{_ours}; tier_equity and tier cash withheld, the rows show "
                             "the broker")
                _positions = _after
        # Yesterday's slice, for day_change. T-401: this read used `json` without
        # importing it inside `except Exception`, so the NameError was swallowed
        # and day_change was null on every slice ever written. The reader now
        # catches only a missing/damaged FILE and says why; a code error reaches
        # the WARN below instead of becoming a plausible null.
        _prev = read_prev_slice(str(root), str(today))
        # T-401 (runbook F9 / R8): measure against the cap SIZING used. The
        # deploy candidate sizes off the contribution-grown cap (`deploy_cap`,
        # passed as `cap=` to _run_family_strategy above); reading the base cap
        # here made total_change read every contribution as performance. Every
        # other account has deploy_cap None, so its tier_cap is unchanged.
        _mirror_cap = (deploy_cap if deploy_cap is not None
                       else args.sleeve_notional_cap)
        _slice = build_slice(
            account_id=args.strategy, strategy=args.strategy,
            run_date=str(today), as_of=_dt.datetime.now(_dt.timezone.utc).isoformat(),
            canonical=bool(canonical), positions=_positions,
            # `sleeve_closes` is a dict of FLOATS on the trend_sleeve path and a
            # dict of Series elsewhere. Accept both rather than assume one — the
            # first driver run raised "object of type 'float' has no len()" here,
            # inside a fail-open block that would have swallowed it in production
            # and written no mirror at all, silently, forever.
            closes=_last_closes(sleeve_closes),
            tier_cap=float(_mirror_cap or 0) or None,
            # None only when the journal has no fill (T-401 refresh). The old
            # `_basis > 0` test dropped a zero/negative basis: a flat book that had
            # made money read exactly its cap, a short read "no basis supplied".
            basis_dollars=_basis,
            prev_tier_equity=_prev.tier_equity,
            prev_tier_cap=_prev.tier_cap,
            prev_unavailable_reason=_prev.reason,
            prev_run_date=_prev.run_date,
            withhold_reason=_withhold)
        MirrorSlice(_slice).write(str(root))
        print(f"11. MIRROR   tier_equity={_slice['tier_equity']}"
              + (f" ({_slice['tier_equity_unknown_reason']})"
                 if _slice.get('tier_equity_unknown_reason') else "")
              + f" cap={_slice['tier_cap']} cash={_slice['cash']} "
              f"day_change={_slice['day_change']}"
              + (f" ({_slice['day_change_unknown_reason']})"
                 if _slice.get('day_change_unknown_reason') else "")
              + f" canonical={_slice['canonical']}")
    except Exception as exc:
        print(f"11. MIRROR   WARN {type(exc).__name__}: {exc} "
              f"(non-fatal, display-only)", file=sys.stderr)

    # --- T-301 / P2.1 exec-cost ledger: append THIS run's proven-fresh fills
    # (per account, per instrument) to the append-only ledger + surface the
    # per-instrument aggregate in the heartbeat. Runs BEFORE the push so the
    # ledger + its status block persist this run (both are in DURABLE_PATHS).
    # Uses the SAME extract_fresh_fills gate as gate-b (no divergence), inherits
    # the no-fabricated-samples doctrine, and is REPORT-ONLY (never flips
    # canonical). Fully fail-open — the whole block is try/excepted. ---------- #
    try:
        from paper_trader.exec_cost_ledger import ExecCostLedger, extract_fresh_fills
        acct_label = os.getenv("ARCHONDEX_PAPER_ACCOUNT", "account-1")
        rows, _stale = extract_fresh_fills(staged, arrival_px, arrival_ts,
                                           account=acct_label, trade_date=str(today))
        ecl = ExecCostLedger("data/state/exec_cost_ledger.jsonl", root=str(root))
        n_appended = ecl.append(rows)
        agg = ecl.aggregate()
        hb.record_exec_cost_ledger(agg)
        print(f"10. EXEC-COST +{n_appended} fill(s) → ledger "
              f"({agg['n_rows']} rows, {agg['n_instruments']} instruments)"
              + "".join(
                  f" | {v['instrument']}@{v['account']} med={v['median_slippage_bps']}bps n={v['n']}"
                  for v in agg["per_instrument"].values()))
    except Exception as exc:
        print(f"10. EXEC-COST WARN {type(exc).__name__} (non-fatal, report-only)",
              file=sys.stderr)

    # PUSH BEFORE emitting metrics: a durable-state push that silently failed
    # means the NEXT run starts from stale state and a held position reads as
    # unexplained. That is an integrity failure, so it must flip canonical (→
    # non-zero exit → Batch FAILED → alarm), never a cheerful "pushed=True".
    # (T-288: the fleet's first armed runs lost their ledger/journal/tracker to
    # an IAM prefix denial while this line printed cfg.enabled, not the result.)
    pushed = cloud.push()
    if cloud.cfg.enabled and not pushed:
        print("FATAL: durable-state push FAILED — the next run would resume from "
              "STALE state (held positions would read as unexplained). Marking "
              "NON-CANONICAL so the dead-man's-switch fires.", file=sys.stderr)
        canonical = False
    cloud.emit_metrics(happened=True, canonical=canonical)
    print(f"5. STATE     pushed-to-s3={pushed} | "
          f"metrics: PaperRunHappened=1 PaperRunCanonical={int(canonical)}")

    # --- T-290 d1: POST-reconcile alt-data + positioning archiving. Runs
    # LAST, AFTER every reconcile/tracking/state-push, and is FAIL-OPEN: the
    # whole block is try/excepted so a network hiccup, a changed endpoint, or a
    # broken archiver can NEVER raise into the trading path or change the run's
    # canonical verdict (alt-data is not load-bearing for orders). A zero-
    # snapshot day — which the parquet dedup would otherwise hide on disk —
    # flags LOUDLY via the heartbeat's separate alt-data channel. The hoard is
    # persisted under the distinct S3 ``altdata/`` prefix. ------------------- #
    try:
        from paper_trader.altdata_archive import ACCOUNT_1_FEEDS, run_altdata_archive
        # history down → dedup accrues, unbounded, immediately before the archive.
        _hoard_clean = alt_sync.ensure()
        _owner = args.strategy == "trend_sleeve"   # account 1 writes and gates the 8-K files
        ar = (run_altdata_archive(str(root)) if _owner else
              run_altdata_archive(str(root), not_collected_here=ACCOUNT_1_FEEDS))
        for line in ar.reports:
            print(f"7. ALTDATA   {line}")
        # T-325 (2026-08-05): push BEFORE recording, and fold a failed push into the
        # degraded flag (altdata/ had the same missing-grant silent-push failure as
        # news_panel/). record_altdata was previously called before the push, so a
        # push failure could never reach the heartbeat.
        # T-412 review (B2): after an incomplete pull the local hoard is a FRAGMENT of the
        # history; pushing it replaced 117 rows in S3 with 1. It is not pushed. (CloudState
        # refuses too; this is the driver's own statement of it.)
        _partial = bool(cloud.cfg.enabled) and not _hoard_clean
        altdata_pushed = False if _partial else cloud.push_altdata()
        _held = list(getattr(cloud, "altdata_push_notes", None) or [])
        _ad_degraded = ar.degraded or (not altdata_pushed) or bool(_held)
        _why = ("hoard_pull_incomplete: the altdata hoard was NOT pushed (a partial copy "
                "would overwrite the history in S3); today's rows are not durable"
                if _partial else
                "; ".join(_held) if _held else
                None if altdata_pushed else
                "s3_push_failed: altdata hoard did NOT persist to S3")
        _ad_reason = (ar.reason if _why is None else
                      (f"{ar.reason} | " if ar.reason else "") + _why)
        hb.record_altdata(degraded=_ad_degraded, reason=_ad_reason,
                          fresh_rows=ar.fresh_rows)
        print(f"7. ALTDATA   degraded={_ad_degraded} pushed={altdata_pushed} | {_ad_reason}")
    except Exception as exc:
        # Fail-open: even the orchestrator dying must not touch the trading
        # exit code. Record the miss loudly so it isn't silent.
        print(f"7. ALTDATA   WARN orchestrator failed ({type(exc).__name__}: "
              f"{exc}) — fail-open, trading unaffected", file=sys.stderr)
        try:
            hb.record_altdata(degraded=True,
                              reason=f"archiver orchestrator raised: {type(exc).__name__}",
                              fresh_rows={})
        except Exception:
            pass

    # --- T-290b: POST-reconcile news-panel forward append (D's T-289). Same
    # fail-open contract as the alt-data block — runs LAST, wrapped so nothing
    # here can touch the trading exit code. Touches ONLY the current month's
    # partition (pull it so the within-month idempotent upsert accumulates,
    # append today, push it) — NOT the ~264 MB history. ``append_today`` is
    # itself fail-open (returns degraded=True, never raises); the degraded flag
    # is recorded for measurement gates (which treat it as a FAIL) but never
    # flips the trading verdict. This is the forward-accrual clock — every
    # un-wired day is a day of news lost from the S3 record. --------------- #
    try:
        from intelligence import news_panel
        from scripts.build_news_panel_t289 import full_universe, SPECIAL_SITS
        cloud.pull_news_month(today)            # current month only (small)
        run_id = f"pulse_{today.isoformat()}"
        # T-290c: guard the SILENT universe collapse. full_universe() falls back
        # to just the ~10 hardcoded SPECIAL_SITS (nearly all delisted: SIVB/FRC/
        # TWTR/BBBY/ATVI…) when data/universe/sp500_membership_pit.parquet is
        # absent from the image — yielding n_new=0 EVERY day while degraded reads
        # False (looks like a benign quiet day; is actually a dead forward clock).
        # Proven: the special-sits-only universe returns 0 articles on a busy
        # market day. Flag it LOUD via append_today's degraded_reason so a missing
        # panel universe can't masquerade as "no news today."
        universe = full_universe()
        degraded_reason = _news_universe_collapse_reason(universe, SPECIAL_SITS)
        nres = news_panel.append_today(today, universe, run_id,
                                       degraded_reason=degraded_reason, root=root)
        # T-325 (2026-08-05): the push now RETURNS a bool. A failed push (e.g. the
        # missing news_panel/* grant that lost the panel silently for weeks) MUST
        # degrade the heartbeat's news channel — a lost news day can never again be
        # a log-only WARN (the append can look perfect while nothing lands in S3).
        news_pushed = cloud.push_news_month(today)   # push current month only
        if not news_pushed:
            nres = dict(nres)
            nres["degraded"] = True
            nres["reason"] = ((f"{nres.get('reason')} | " if nres.get("reason") else "")
                              + "s3_push_failed: news panel did NOT persist to S3 "
                                "(the forward tape cannot accrue)")
        hb.record_news(nres)
        print(f"8. NEWS      append_today n_new={nres.get('n_new')} "
              f"n_total={nres.get('n_total')} degraded={nres.get('degraded')} "
              f"pushed={news_pushed} | {nres.get('reason')}")
    except Exception as exc:
        # Fail-open: even importing D's module failing must not touch trading.
        print(f"8. NEWS      WARN append failed ({type(exc).__name__}: {exc}) "
              f"— fail-open, trading unaffected", file=sys.stderr)
        try:
            hb.record_news({"n_new": 0, "n_total": 0, "degraded": True,
                            "reason": f"news append raised: {type(exc).__name__}"})
        except Exception:
            pass

    # --- T-450 PM DESK (switched off in config/pm_desk.json). Here because it can take ten
    # minutes and spends money: the trading day is saved and its verdict sealed above, and
    # today's news is on disk. Replay record only, no orders; report-only, fail-open. It
    # loads and saves its own files (cloud_state.PM_DESK_STATE), only when switched on. The
    # census below reads the row it writes. Never in a dry run: the call is real money. -- #
    if args.strategy == "trend_sleeve" and not args.dry_run:
        try:
            from paper_trader.pm_desk_step import run_step, step_line
            _pd = run_step(root, now=now, client=client, cloud=cloud,
                           elapsed=lambda: time.monotonic() - began)
            print(f"13. PM-DESK  {step_line(_pd)}")
            if _pd["status"] != "off":
                hb.record_stream("pm_desk", _pd)
                register.outcome("pm_desk", {"status": _pd["status"]}, problem=_pd["problems"])
        except Exception as exc:   # noqa: BLE001 — report-only, never the trading verdict
            print(f"13. PM-DESK  WARN raised {type(exc).__name__}: {str(exc)[:160]} (non-fatal)",
                  file=sys.stderr)
            register.raised("pm_desk", exc)

    # --- T-338 CLOCK CENSUS + T-342 CHANNEL LIVENESS — at the TRUE tail (T-329d3).
    # The census asserts every forward-accruing record ACTUALLY ADVANCED today,
    # verified from the ARTIFACT never the config; fail-closed (unreadable = MISS);
    # read-only. It originally ran before the intel pulse / shadow book / news
    # append, so five clocks measured state their producing steps had not yet
    # written and false-MISSED every day — the cry-wolf shape that gets a census
    # tuned away (caught by its own first in-cloud emission, 2026-08-26). Account-1
    # only: the fleet accounts' records are gated in their own containers (see the
    # per-clock exemptions in clock_census.py). ------------------------------- #
    if args.strategy == "trend_sleeve":
        try:
            from paper_trader.clock_census import (census_line, channel_liveness,
                                                   liveness_line, run_census)
            _cc = run_census(root=str(root), as_of=str(today))
            print(f"9. CENSUS    {census_line(_cc)}")
            hb.record_clock_census(_cc)
            # T-342: the census asks whether clocks ADVANCED; this asks whether the
            # fields they CONSUME have ever been non-empty. The shadow book ran 17
            # honest days over a structurally empty channel — only this sees that.
            _lv = channel_liveness(root=str(root))
            print(f"   {liveness_line(_lv)}")
            hb.record_channel_liveness(_lv)
        except Exception as exc:
            # even the census failing must be LOUD — a silent census is the disease
            print(f"   [CLOCK-CENSUS][ALERT] census itself failed: {type(exc).__name__} "
                  f"— clocks UNVERIFIED today")

    # --- T-412 SOURCE REGISTER — at the tail, on EVERY account. Did each declared reader
    # run AFTER its input arrived, and was that input present and fresh? Each source is
    # re-probed now, so one that was absent or stale when read but here by the end is
    # named READ BEFORE ARRIVAL. Its own heartbeat block + notify line; it never touches
    # `canonical` (the verdict above is sealed). --------------------------------------- #
    try:
        _srb = register.block()
        print(f"12. SOURCES  "
              + (_sr.register_line(_srb) if callable(getattr(_sr, "register_line", None))
                 else f"[SOURCE-REGISTER][DEGRADED] {_srb.get('problems')}"))
        hb.record_source_register(_srb)
    except Exception as exc:   # noqa: BLE001 — loud, never fatal
        _srw = (f"[SOURCE-REGISTER][ALERT] the register's block could not be recorded: "
                f"{type(exc).__name__} — information paths UNVERIFIED today")
        print(f"12. SOURCES  {_srw}", file=sys.stderr)
        # A stderr line is read by nobody. Say it on the notify channel, and leave a block
        # that says FAILED; if even that cannot be written the block is MISSING, which
        # scripts/fleet_health.py reports.
        try:
            hb._notify(_srw)
            _st = hb._read_status() or {}
            _st["source_register"] = {
                "_schema": "source_register/v1", "as_of": str(today),
                "strategy": args.strategy, "degraded": True, "failed": True,
                "n_sources": None, "n_problems": 1, "problems": [_srw]}
            hb._atomic_write(hb.status_path, _st)
        except Exception:   # noqa: BLE001
            pass

    # --- Tail heartbeat re-sync (T-329d3). The main durable push (step 5) sealed
    # the day's canonical verdict, but steps 7 (altdata), 8 (news), and the census
    # above all mutate the heartbeat AFTER it — without this second push their
    # records (including, ironically, step 8's s3_push_failed degraded flag from
    # the T-325 loud-push fix) never left the container: the S3 heartbeat carried
    # no news block at all. Best-effort and NEVER touches canonical — the verdict
    # is sealed; a failure here is loud but only delays these blocks one day. --- #
    try:
        if not cloud.push():
            print("   TAIL-PUSH  WARN: heartbeat tail re-sync failed — census/news "
                  "blocks reach S3 on the next run's push", file=sys.stderr)
    except Exception as exc:
        print(f"   TAIL-PUSH  WARN: {type(exc).__name__} (non-fatal)", file=sys.stderr)

    if not canonical:
        print("RESULT: NON-CANONICAL — exiting non-zero so the job is marked "
              "FAILED and the alarm fires.", file=sys.stderr)
        return 70
    print("RESULT: canonical/alive.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
