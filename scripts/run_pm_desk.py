#!/usr/bin/env python
"""Run the PM desk — the model that manages a concentrated long-only stock book on paper.

    python -m scripts.run_pm_desk                 # DRY RUN: no model call, no spend
    python -m scripts.run_pm_desk --call          # make today's call (spends money)
    python -m scripts.run_pm_desk --report        # the record so far, against SPY
    python -m scripts.run_pm_desk --plan --equity 100000   # the orders the latest call implies

Nothing here places an order. ``--call`` asks the model for a portfolio and files it under
``data/intel/pm_desk/calls``; turning a filed call into paper orders is
``paper_trader/pm_constructor.PMConstructor``, which no scheduled job builds yet.

The default is a dry run on purpose: it fetches prices, builds the exact bundle the model
would get, lists the tools that are wired, and prints the projected cost — everything but
the paid call. Every external input is injectable (``run(...)``), so the whole path is
tested offline.

Config: config/pm_desk.json (universe, sources, budget, limits) and the ``pm`` tier in
config/llm_settings.json. Scorecard: docs/Sources/prereg_pm_desk_scorecard_2026-12-07.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from intelligence.analyst.cost_governor import CostGovernor, GovernorConfig  # noqa: E402
from intelligence.pm_desk import pm_book, pm_service, pm_sources  # noqa: E402
from intelligence.pm_desk.pm_adapter import HARD_COST  # noqa: E402
from paper_trader.pm_desk_step import as_recorded  # noqa: E402
from intelligence.pm_desk.pm_tools import (  # noqa: E402
    ExtraTool, PMData, build_pm_tools, make_cik_of, make_news_fn, unavailable_tools)

CONFIG_REL = "config/pm_desk.json"
LLM_SETTINGS_REL = "config/llm_settings.json"
TICKER_MAP_REL = "data/macro_data/alt/edgar_company_tickers.json"
NEWS_PANEL_REL = "data/intel/news_panel"
SHORT_INTEREST_REL = "data/positioning/finra_short_interest.parquet"
PRICE_CHUNK = 120
PANEL_LOOKBACK_DAYS = 400
# New York time. The record buys at the NEXT session's close after the call's date, which is
# today's: a call made after that close would be credited with news the price already had.
# 12:30 leaves a call its time before the earliest close (13:00 on a half day).
LATEST_CALL_ET = dt.time(12, 30)
OPTION_BAND = 0.20                 # strikes within 20% of the price
OPTION_EXPIRY_DAYS = (30, 90)      # the monthly expiry nearest each
OPTION_SECONDS = 20.0              # one stock, every request together


def load_config(root: Path) -> Dict[str, Any]:
    return json.loads((root / CONFIG_REL).read_text())


def resolve_universe(cfg: Dict[str, Any], root: Path, as_of: str) -> List[str]:
    """S&P 500 members on ``as_of`` plus the configured ETFs. RAISES when the membership
    file gives nothing — a universe of twenty ETFs is not the desk that was specified, and
    it must not run looking like it ([NN-FAIL-CLOSED])."""
    from paper_trader.altdata_archive import tracked_universe
    members = tracked_universe(str(root), as_of)
    if not members:
        raise RuntimeError("the S&P 500 membership file is missing or empty — refusing to "
                           "run the PM desk on the ETF list alone")
    extra = [str(s).upper() for s in cfg["universe"].get("extra", [])]
    # Spelled as the BROKER spells it (BRK-B → BRK.B). The call's symbols become order
    # tickers, and one name the data API does not recognise fails the whole price batch.
    from paper_trader.report_prices import broker_symbol
    return sorted({b for b in map(broker_symbol, set(members) | set(extra)) if b})


def fetch_panel(client: Any, symbols: List[str], *, before: str,
                lookback_days: int = PANEL_LOOKBACK_DAYS) -> Dict[str, pd.Series]:
    """Completed daily closes (strictly before ``before``) for the universe, in chunks, via
    the fetch that isolates a bad symbol instead of losing the batch. A symbol that could
    not be fetched is simply absent: a universe name then shows as unpriced, and a name a
    filed call holds stops the record from being built (``pm_book.replay`` raises)."""
    from paper_trader.report_prices import fetch_closes
    closes: Dict[str, pd.Series] = {}
    for i in range(0, len(symbols), PRICE_CHUNK):
        got = fetch_closes(client, symbols[i:i + PRICE_CHUNK], lookback_days=lookback_days,
                           before=before)
        closes.update({k.upper(): v for k, v in got.closes.items()})
    return closes


def panel_lookback_days(calls: List[dict], today: str) -> int:
    """Far enough back to carry the whole record: the default, or to the first filed call
    (plus a month), whichever is longer. A panel that starts after the first call cannot
    replay it."""
    if not calls:
        return PANEL_LOOKBACK_DAYS
    first = dt.date.fromisoformat(min(c["as_of"] for c in calls)[:10])
    return max(PANEL_LOOKBACK_DAYS, (dt.date.fromisoformat(today) - first).days + 30)


def called_symbols(calls: List[dict]) -> set:
    return {str(p["symbol"]).upper() for c in calls for p in c.get("positions", []) or []}


def pick_mode(cfg: Dict[str, Any], calls: List[dict], as_of: str) -> str:
    """Weekly review on the first call, on the configured weekday, or when the last review
    is older than the configured gap; otherwise the daily check."""
    lim = cfg["limits"]
    day = dt.date.fromisoformat(as_of)
    reviews = [c["as_of"] for c in calls if c.get("mode") == "weekly_review"]
    if not reviews:
        return "weekly_review"
    gap = (day - dt.date.fromisoformat(max(reviews))).days
    if gap > int(lim["weekly_review_max_gap_days"]):
        return "weekly_review"
    return "weekly_review" if day.weekday() == int(lim["weekly_review_weekday"]) and gap > 0 \
        else "daily_check"


def news_cutoff(as_of: str, last_session: str, now: dt.datetime) -> Any:
    """News is read up to the run's own clock — but a look back at an earlier date must not
    see what was published after it: there the cut is the end of ``as_of`` (UTC)."""
    if str(as_of)[:10] == str(last_session)[:10]:
        return now
    return pd.Timestamp(str(as_of)[:10]) + pd.Timedelta(days=1)


def _news_fn(root: Path, cutoff: Any) -> Optional[Callable]:
    frames = []
    for p in sorted((root / NEWS_PANEL_REL).glob("news_*.parquet")):
        try:
            frames.append(pd.read_parquet(p))
        except Exception:   # noqa: BLE001 — one unreadable month does not hide the rest
            continue
    if not frames:
        return None
    panel = pd.concat(frames, ignore_index=True)
    if not {"created_at", "symbols"}.issubset(panel.columns):
        return None
    return make_news_fn(panel, cutoff)


def _sec_readers(root: Path, sec_get_json: Optional[Callable],
                 sec_get_text: Optional[Callable] = None):
    """(sec_get_json, cik_of, sec_get_text) or Nones. The network reader is the event desk's
    own SEC helper — it stays on sec.gov and carries the project's existing request identity.
    A caller that injects the JSON reader injects the text one too, or has none."""
    try:
        cik_of = make_cik_of(json.loads((root / TICKER_MAP_REL).read_text()))
    except Exception:   # noqa: BLE001 — no map, no SEC tools; the bundle says so
        return None, None, None
    if sec_get_json is None:
        from intelligence.event_call.eightk_body import _get

        def sec_get_json(url: str) -> Dict[str, Any]:
            return _get(url, json_=True)
        sec_get_text = sec_get_text or _get
    return sec_get_json, cik_of, sec_get_text


def fetch_option_rows(client: Any, symbol: str, price: float, now: dt.datetime) -> Dict[str, Any]:
    """One stock's option rows at two monthly expiries, through the options archiver's own
    reader and its real-quote rule. Nothing is stored. The quotes say which session they are
    from: before the open that is still the last one."""
    from scripts import archive_options_snapshots as arch
    today = now.astimezone(arch.ET).date()
    client.set_budget(OPTION_SECONDS)
    lo, hi = round(price * (1 - OPTION_BAND), 2), round(price * (1 + OPTION_BAND), 2)
    listed = arch.contracts_frame(client.contracts(
        symbol, today + dt.timedelta(days=7), today + dt.timedelta(days=160), lo, hi))
    listed = listed[listed["root"].astype(str).eq(symbol)]
    monthly = arch.select_expiries(listed["expiry"], today, 0, 12)
    if not monthly:
        raise pm_sources.NoUsableQuotes
    expiries = sorted({min(monthly, key=lambda e: abs((e - today).days - n))
                       for n in OPTION_EXPIRY_DAYS})
    cfg = arch.ArchiveConfig(
        underlyings=(arch.UnderlyingSpec(symbol, "stock"),), feed="indicative",
        strike_band=OPTION_BAND, n_weekly=0, n_monthly=len(expiries), horizon_days=160,
        coverage_floor=1.0, min_real_per_underlying=1, wall_budget_seconds=OPTION_SECONDS, md5="")
    chain: Dict[str, Any] = {}
    for e in expiries:
        chain.update(client.chain(symbol, e, lo, hi, cfg.feed))
    stamped = arch.snapshots_frame(chain, today)[0]["quote_ts"].dropna()
    if stamped.empty:
        raise pm_sources.NoUsableQuotes
    day = stamped.dt.tz_convert(arch.ET).dt.date.mode().iloc[-1]      # most quotes' session
    ref = arch.reference_prices(client, cfg, day)[0].get(symbol)
    if ref is None:
        raise pm_sources.NoUsableQuotes
    rows = arch.build_rows(chain, listed, cfg.underlyings[0], ref, cfg, expiries, day, "desk", now)
    # yesterday's quotes belong to yesterday's close, not to this morning's price
    return {"rows": rows, "day": day,
            "price": ref.underlying_price if day == today else ref.underlying_day_close}


def _option_rows(root: Path, now: dt.datetime) -> Optional[Callable[[str, float], Dict[str, Any]]]:
    """fetch(symbol, price), or None without the paper data keys."""
    from scripts import archive_options_snapshots as arch
    try:
        client = arch.AlpacaReadClient(*arch.load_keys(root / ".env"))
    except arch.KeysError:
        return None
    return lambda symbol, price: fetch_option_rows(client, symbol, price, now)


def _estimates_service() -> Optional[pm_sources.AlphaVantage]:
    key = os.environ.get(pm_sources.AV_KEY_ENV, "").strip()
    return pm_sources.AlphaVantage(key) if key else None


def source_switches(cfg: Dict[str, Any]) -> Dict[str, bool]:
    """{source: is it on}. RAISES ValueError on an entry it does not understand: a misspelt
    name or a quoted "false" would otherwise pass for a decision nobody made."""
    out = {}
    for name, entry in (cfg.get("sources") or {}).items():
        if name.startswith("_"):
            continue
        on = entry.get("on") if isinstance(entry, dict) else None
        if name not in pm_sources.SOURCE_SPECS or not isinstance(on, bool):
            raise ValueError(f"sources.{name} in {CONFIG_REL} is not a known source with "
                             f'"on": true or false')
        out[name] = on
    return out


def build_sources(switches: Dict[str, bool], root: Path, data: PMData, *, backdated: bool,
                  sec_get_text: Optional[Callable], now: dt.datetime,
                  out=print) -> Dict[str, ExtraTool]:
    """The sources that are switched on, each with what it can read from in this run (None:
    nothing). Options and estimates only exist for today, so a look back has neither."""
    make = {
        "short_interest": lambda: pm_sources.short_interest_tool(root / SHORT_INTEREST_REL, data),
        "insider_trades": lambda: pm_sources.insider_trades_tool(data, sec_get_text),
        "options": lambda: (None if backdated
                            else pm_sources.options_tool(_option_rows(root, now), data)),
        "analyst_estimates": lambda: (None if backdated else pm_sources.analyst_estimates_tool(
            _estimates_service(), data)),
    }
    extra = {}
    for name in sorted(n for n, on in switches.items() if on):
        try:
            reader = make[name]()
        except Exception as e:   # noqa: BLE001 — one broken source does not stop the desk
            out(f"PM-DESK  source {name} could not be read: {type(e).__name__}")
            reader = None
        extra[name] = ExtraTool(pm_sources.SOURCE_SPECS[name], reader)
    return extra


def too_late_today(now: dt.datetime) -> bool:
    """Is it past the hour a call may still be made for today's close? Never on a weekend:
    the next close is Monday's."""
    ny = (now if now.tzinfo else now.replace(tzinfo=dt.timezone.utc)).astimezone(
        ZoneInfo("America/New_York"))
    return ny.weekday() < 5 and ny.time() >= LATEST_CALL_ET


def build_governor(cfg: Dict[str, Any], root: Path, tier: Dict[str, Any]) -> CostGovernor:
    try:
        kill = bool(json.loads((root / LLM_SETTINGS_REL).read_text())
                    .get("llm", {}).get("kill_switch", False))
    except Exception:   # noqa: BLE001 — an unreadable switch reads as tripped
        kill = True
    b = cfg["budget"]
    return CostGovernor(
        GovernorConfig(monthly_budget_usd=float(b["monthly_budget_usd"]),
                       max_output_tokens=int(tier["max_output_tokens"]), kill_switch=kill),
        str(root / b["ledger_rel"]))


def run(root: Path = ROOT, *, as_of: Optional[str] = None, mode: str = "auto",
        make_call: bool = False, client: Any = None, closes: Optional[Dict] = None,
        session: Any = None, sec_get_json: Optional[Callable] = None,
        sec_get_text: Optional[Callable] = None,
        universe: Optional[List[str]] = None, now: Optional[dt.datetime] = None,
        save: Optional[Callable[[], bool]] = None, ask: Optional[str] = None,
        out=print) -> Dict[str, Any]:
    """One desk run. Returns a small status dict; never places an order. ``save`` puts the
    attempt and its ceiling outside this machine before the model is called. ``ask`` prints
    what each tool would tell the model about one stock, and stops there."""
    root = Path(root)
    cfg = load_config(root)
    settings = json.loads((root / LLM_SETTINGS_REL).read_text())
    tier = settings["tiers"][cfg["tier"]]
    now = now or dt.datetime.now(dt.timezone.utc)
    today = str(now.date())

    calls_dir = str(root / cfg["paths"]["calls_dir"])
    raw_dir = str(root / cfg["paths"]["raw_dir"])
    calls, bad = pm_service.load_calls(calls_dir)

    def stop(status: str, why: str) -> Dict[str, Any]:
        out(f"PM-DESK  {status} — {why}; no call")
        return {"as_of": as_of, "status": status, "bad_call_files": bad}

    try:
        switches = source_switches(cfg)
    except ValueError as e:
        return stop("error:config", str(e))

    # prices first: the call's date is the last COMPLETED session in the panel. The panel
    # carries every name a filed call ever held (a holding may have left the index since),
    # back to the first call — the record is replayed from it.
    if universe is None:
        universe = resolve_universe(cfg, root, as_of or today)
    if closes is None:
        if client is None:
            from paper_trader.paper_client import AlpacaPaperClient
            client = AlpacaPaperClient()
        closes = fetch_panel(
            client, sorted(set(universe) | called_symbols(calls) | {cfg["benchmark"]}),
            before=today, lookback_days=panel_lookback_days(calls, today))
    bench = closes.get(cfg["benchmark"])
    if bench is None or len(bench.dropna()) == 0:
        raise RuntimeError(f"no {cfg['benchmark']} prices — the PM desk cannot run")
    sessions = bench.dropna().index
    last_session = str(sessions[-1].date())
    as_of = str(as_of or last_session)[:10]
    # A call's date must be a session the panel has completed: a future date or a weekend
    # would file a call that outranks every real one filed after it.
    if pd.Timestamp(as_of) not in sessions:
        return stop("error:as_of_not_a_session",
                    f"{as_of} is not a completed session (the last one is {last_session})")
    backdated = as_of != last_session
    closes = pm_service.closes_upto(closes, as_of)
    stale_days = (dt.date.fromisoformat(today) - dt.date.fromisoformat(as_of)).days

    prior = [c for c in calls if c["as_of"] < as_of]
    prev_call = prior[-1] if prior else None
    closes, halted = as_recorded(root, cfg, closes)
    try:
        book = pm_book.replay(prior, closes, upto=as_of, benchmark=cfg["benchmark"],
                              halted=halted)
    except ValueError as e:        # the model must not be shown a record that is wrong
        return stop("error:record_unbuildable", str(e))
    if mode == "auto":
        mode = pick_mode(cfg, prior, as_of)
    news_cut = news_cutoff(as_of, last_session, now)

    sec_fn, cik_of, sec_text = _sec_readers(root, sec_get_json, sec_get_text)
    try:
        from intelligence.analyst.agentic_readers import build_readers
        shared = build_readers(root, as_of)
    except Exception:   # noqa: BLE001
        shared = {}
    data = PMData(as_of=as_of, closes=closes, universe=universe, benchmark=cfg["benchmark"],
                  book=book, news_fn=_news_fn(root, news_cut), sec_get_json=sec_fn,
                  funds=frozenset(str(x).upper() for x in cfg["universe"].get("extra", [])),
                  cik_of=cik_of,
                  rates_reader=shared.get("query_rate_path"),
                  events_reader=shared.get("query_events"))
    data.extra = build_sources(switches, root, data, backdated=backdated,
                               sec_get_text=sec_text, now=now, out=out)
    tools = build_pm_tools(data)
    projected = float(cfg["budget"]["projected_cost_usd"][mode])
    governor = build_governor(cfg, root, tier)
    reserve = HARD_COST * float(cfg["budget"]["max_cost_usd"][mode])
    paid_attempts = pm_service.paid_attempts(raw_dir, as_of)
    max_attempts = int(cfg["limits"].get("max_attempts_per_as_of", 2))
    status: Dict[str, Any] = {
        "as_of": as_of, "mode": mode, "universe": len(universe),
        "priced": len([s for s in universe if s in closes and len(closes[s])]),
        "tools": [t["name"] for t in tools.specs()],
        "tools_unavailable": unavailable_tools(tools),
        "prior_calls": len(prior), "bad_call_files": bad,
        "book": book.summary(), "projected_cost_usd": projected,
        "month_to_date_usd": round(governor.month_to_date_usd(today[:7]), 4),
        "paid_attempts": paid_attempts,
    }
    out(f"PM-DESK  as_of={as_of} mode={mode} universe={status['universe']} "
        f"priced={status['priced']} prior_calls={len(prior)}")
    out(f"PM-DESK  tools={status['tools']} unavailable={status['tools_unavailable']}")
    out(f"PM-DESK  book={status['book']}")
    if ask:
        for spec in tools.specs():
            field = next((f for f in ("tickers", "ticker", "symbol")
                          if f in spec["input_schema"]["properties"]), None)
            if field:
                said, _ = tools.execute(spec["name"], {field: [ask] if field == "tickers" else ask})
                out(f"PM-DESK  {spec['name']}({ask}): {said}")
        status["status"] = "dry_run"
        return status
    if stale_days > 5:
        status["status"] = f"skipped:stale_prices({stale_days}d)"
        out(f"PM-DESK  {status['status']} — the newest close is {as_of}; no call")
        return status
    if pm_service.call_path(calls_dir, as_of).exists():
        status["status"] = "skipped:already_filed"
        out(f"PM-DESK  a call for {as_of} is already filed; nothing to do")
        return status
    if make_call and backdated:
        # forward-only: the record is credited from the session after as_of, so a call
        # filed late for an earlier date would be paid for days it never traded
        status["status"] = "error:backdated_call"
        out(f"PM-DESK  {status['status']} — a paid call is always for the last completed "
            f"session ({last_session}), not {as_of}; no call")
        return status
    if make_call and too_late_today(now):
        status["status"] = "skipped:too_late_for_todays_close"
        out(f"PM-DESK  {status['status']} — the book would buy at today's close, so a call "
            f"must be made before {LATEST_CALL_ET:%H:%M} New York time; no call")
        return status
    if make_call and paid_attempts >= max_attempts:
        # a reply that filed nothing was still paid for; a job that keeps re-running must
        # not keep paying for the same date
        status["status"] = f"skipped:attempts_exhausted({paid_attempts})"
        out(f"PM-DESK  {status['status']} — {paid_attempts} paid attempt(s) for {as_of} "
            f"filed nothing (see {raw_dir}); no further call for this date")
        return status
    if not make_call:
        bundle = pm_service.build_pm_bundle(as_of=as_of, mode=mode, data=data, tools=tools,
                                            prev_call=prev_call)
        status["status"] = "dry_run"
        status["bundle_chars"] = len(pm_service.canonical_json(bundle))
        out(f"PM-DESK  DRY RUN — no model call. bundle={status['bundle_chars']} chars, "
            f"projected ${projected:.2f}, month to date ${status['month_to_date_usd']:.2f} "
            f"of ${cfg['budget']['monthly_budget_usd']:.2f}. Pass --call to spend.")
        return status

    from intelligence.pm_desk.pm_adapter import make_pm_call
    res = pm_service.run_portfolio_call(
        as_of, mode=mode, data=data, tools=tools, prev_call=prev_call,
        prompt_path=str(root / cfg["prompt_path"]),
        pm_call=make_pm_call(cfg["tier"], settings=settings, session=session,
                             max_cost_usd=float(cfg["budget"]["max_cost_usd"][mode]),
                             max_seconds=float(cfg["limits"]["max_seconds"][mode]),
                             review=pm_service.make_research_review(
                                 tools, prev_call=prev_call, funds=data.funds)),
        governor=governor, model_id_requested=tier["model_id"],
        prompt_version=cfg["prompt_version"], projected_cost_usd=projected,
        raw_dir=raw_dir,
        max_tool_calls=int(cfg["limits"]["max_tool_calls"][mode]),
        max_output_tokens=int(tier["max_output_tokens"]),
        daily_max_turnover=float(cfg["limits"]["daily_max_turnover"]),
        now_iso=now.isoformat(), reserve_usd=reserve, save=save)
    status.update(status=res.status, cost_usd=res.cost_usd, n_tool_calls=res.n_tool_calls,
                  rejections=res.rejections, raw_path=res.raw_path)
    if res.call is not None:
        status["call_path"] = pm_service.persist_call(res.call, calls_dir)
        w = {p["symbol"]: p["target_weight"] for p in res.call["positions"]}
        out(f"PM-DESK  FILED {status['call_path']} — {len(w)} positions, "
            f"cash {1 - sum(w.values()):.0%}: {w}")
        gaps = res.call["provenance"].get("research_gaps") or {}
        if gaps:
            out(f"PM-DESK  BOUGHT UNREAD: {len(gaps)} new name(s) filed without the reading "
                f"the prompt requires: {gaps}")
    out(f"PM-DESK  status={res.status} tool_calls={res.n_tool_calls} "
        f"cost=${res.cost_usd:.2f} rejections={res.rejections or 'none'}")
    return status


def source_use(calls: List[dict]) -> Dict[str, List[int]]:
    """{source: [weekly reviews it was asked and answered in, weekly reviews it was on in,
    calls of either kind in which it said something about a named stock]}: what the scorecard's
    4-week read asks of each of them."""
    out: Dict[str, List[int]] = {}
    for c in calls:
        prov, weekly = c["provenance"], c["mode"] == "weekly_review"
        used = {t["tool"] for t in prov.get("tool_trace") or [] if not t["is_error"]}
        for name in prov.get("sources_on") or []:
            n = out.setdefault(name, [0, 0, 0])
            n[0] += weekly and name in used
            n[1] += weekly
            n[2] += name in (prov.get("sources_with_data") or [])
    return out


def cohort_changes(calls: List[dict]) -> List[str]:
    """Each filed call whose model, prompt or switched-on sources differ from the call before.
    By the scorecard a new cohort starts there, and cohorts are never pooled."""
    def made_by(c: dict) -> Dict[str, Any]:
        p = c["provenance"]
        return {"model": p["model_id_served"], "prompt": p["prompt_sha256"][:8],
                "sources": p.get("sources_on") or []}
    pairs = [(b["as_of"], made_by(a), made_by(b)) for a, b in zip(calls, calls[1:])]
    return [f"{day}: " + "; ".join(f"{k} {was[k]} → {now[k]}" for k in was if was[k] != now[k])
            for day, was, now in pairs if was != now]


def report(root: Path = ROOT, *, client: Any = None, closes: Optional[Dict] = None,
           out=print) -> Dict[str, Any]:
    """The record so far: the replayed book against SPY, and what is held."""
    root = Path(root)
    cfg = load_config(root)
    calls, bad = pm_service.load_calls(str(root / cfg["paths"]["calls_dir"]))
    if not calls:
        out("PM-DESK  no calls filed yet — there is no record")
        return {"n_calls": 0, "bad_call_files": bad}
    today = str(dt.datetime.now(dt.timezone.utc).date())
    if closes is None:
        if client is None:
            from paper_trader.paper_client import AlpacaPaperClient
            client = AlpacaPaperClient()
        closes = fetch_panel(client, sorted(called_symbols(calls) | {cfg["benchmark"]}),
                             before=today, lookback_days=panel_lookback_days(calls, today))
    upto = str(closes[cfg["benchmark"]].index[-1].date())
    closes, halted = as_recorded(root, cfg, closes)
    book = pm_book.replay(calls, closes, upto=upto, benchmark=cfg["benchmark"],
                          halted=halted)
    s = book.summary()
    out(f"PM-DESK RECORD through {upto}: {s}")
    out("  Plain returns, replayed from the filed calls with 5 bps turnover cost. Too short "
        "for any risk-adjusted figure until the scorecard's first read.")
    s["stops_fired"] = sum(c["reason"] == "stop" for c in book.closed)
    kept = pm_book.replay(calls, closes, upto=upto, benchmark=cfg["benchmark"], halted=halted,
                          stops=False)
    s["return_without_stops"] = round(float(kept.nav.iloc[-1] - 1.0), 4)
    out(f"  The same calls if no stop ever sold: {s['return_without_stops']:+.2%} "
        f"({s['stops_fired']} stop(s) fired). A comparison; it decides nothing.")
    s["source_use"], s["cohort_changes"] = source_use(calls), cohort_changes(calls)
    for name, (used, on, data) in s["source_use"].items():
        out(f"  source {name}: used in {used} of {on} weekly reviews"
            + (" — UNUSED" if on and not used else "")
            + (f", data on a named stock in {data} call(s)" if data else ", NO DATA YET"))
    for change in s["cohort_changes"]:
        out(f"  NEW COHORT from {change} (never pooled with the calls before it)")
    for p in book.positions:
        out(f"  {p['symbol']:<6} w={p['weight']:.3f} since {p['entry_date']} "
            f"ret={p['return_since_entry']} spy={p['spy_return_since_entry']} "
            f"stop={p['stop_level']} [{p['status']}]")
    for c in book.closed[-15:]:
        out(f"  closed {c['symbol']:<6} {c['entry_date']}→{c['exit_date']} ret={c['return']} "
            f"spy={c['spy_return']} ({c['reason']})")
    return {**s, "bad_call_files": bad}


def plan(root: Path = ROOT, *, equity: float, client: Any = None,
         closes: Optional[Dict] = None, positions: Optional[Dict[str, int]] = None,
         trade_date: Optional[str] = None, out=print):
    """The orders the latest call implies for an account of ``equity`` holding
    ``positions`` — printed, never sent."""
    from paper_trader.pm_constructor import PMConstructor
    root = Path(root)
    trade_date = trade_date or str(dt.datetime.now(dt.timezone.utc).date())
    con = PMConstructor(trade_date=trade_date, root=str(root),
                        calls_dir=load_config(root)["paths"]["calls_dir"])
    if closes is None:
        if client is None:
            from paper_trader.paper_client import AlpacaPaperClient
            client = AlpacaPaperClient()
        closes = fetch_panel(client, list(con.fetch_universe(positions)), before=trade_date)
    p = con.construct(equity, positions or {}, closes)
    out(f"PM-DESK PLAN for {trade_date} (equity ${equity:,.0f}) call_as_of={p.call_as_of} "
        f"reason={p.reject_reason or 'none'} stops_only={p.stops_only} stopped={p.stopped}")
    out(f"  targets={p.targets} unfilled_weight={p.unfilled_weight}")
    out(f"  {len(p.orders)} order(s), NOT SENT: {[(o.ticker, o.side, o.qty) for o in p.orders]}")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--call", action="store_true",
                    help="make the paid model call and file the result (default: dry run)")
    ap.add_argument("--mode", default="auto", choices=["auto", "weekly_review", "daily_check"])
    ap.add_argument("--as-of", default=None, help="YYYY-MM-DD (default: last completed session)")
    ap.add_argument("--ask", metavar="TICKER", default=None,
                    help="print what each tool says about one stock (no model call, no spend)")
    ap.add_argument("--report", action="store_true", help="print the record against SPY")
    ap.add_argument("--plan", action="store_true",
                    help="print the orders the latest call implies (sends nothing)")
    ap.add_argument("--equity", type=float, default=100_000.0, help="for --plan")
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args(argv)
    if a.ask and a.call:
        ap.error("--ask makes no call; leave out --call")
    root = Path(a.root)
    if a.report:
        report(root)
    elif a.plan:
        plan(root, equity=a.equity)
    else:
        st = run(root, as_of=a.as_of, mode=a.mode, make_call=a.call, ask=a.ask)
        return 0 if str(st.get("status", "")).split(":")[0] in ("ok", "dry_run", "skipped") else 1
    return 0


if __name__ == "__main__":
    from core.env import load_local_env
    load_local_env()             # the laptop's keys; a container has its own
    sys.exit(main())
