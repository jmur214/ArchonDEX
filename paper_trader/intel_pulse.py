"""T-310 — the intel pulse: the daily LLM report-only steps, wired into the paper
loop's account-1 branch (post-reconcile). Closes the four gaps the T-309 "what
did NOT wake" report named:

  1. the ANALYST actually runs (``run_daily_note``) and its validated note is
     PERSISTED to ``data/intel/analyst_notes/`` — which is what wakes C's shadow
     book (it reads yesterday's note) and feeds A's eval harness;
  2. A's OPS WATCHDOG runs a report-only pass over the pulse bundle;
  3. D's EVENT pulse_step fires (forward-only 8-K interpreter);
  4. all three SHARE one governed ≤$30/mo budget (durable spend ledger).

Every step is REPORT-ONLY and FAIL-OPEN: nothing here can raise into the trading
path or change a run's canonical verdict (an LLM hiccup is not a trading fault).
It is also KEY-OPTIONAL — with no ANTHROPIC_API_KEY the model_call is None and
every step CLEAN-SKIPS (an honest "no adapter" record, never a fabricated note).
The key is read from the environment (the Secrets-Manager-injected var in-cloud /
.env locally) at call time and never enters a prompt, a log, or a return value —
the adapter (``anthropic_adapter``) enforces that.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

# where C's shadow book + A's eval harness both read notes from
from paper_trader.artifact_paths import ANALYST_NOTE, ANALYST_NOTE_AGENTIC

NOTES_DIR = ANALYST_NOTE.directory
# T-325: the agentic analyst's OWN note dir (distinct source so C's 2nd shadow
# book + the A/B pair the two analysts separately). Same analyst_note/v1 shape.
AGENTIC_NOTES_DIR = ANALYST_NOTE_AGENTIC.directory
SPEND_LEDGER = "data/intel/llm_spend.jsonl"
EVENT_LEDGER_REL = "data/intel/event_calls.jsonl"  # D's event-call ledger (cloud_state DURABLE_PATHS)
STAGE2_LEDGER = "data/state/stage2_clock.jsonl"   # T-325 #5: the readiness record
RAW_DIR = "data/intel/llm_raw"
MONTHLY_BUDGET_USD = 30.0
# The shared governor's per-call cap when config/llm_settings.json is absent. The
# watchdog and the event interpreter hand it to their model calls; the two analyst
# arms hand over their own matched caps (`tiers.daily_constrained` /
# `tiers.daily_agentic`, T-360/T-430).
DAILY_MAX_OUTPUT_TOKENS = 1500
# T-430: the settings keys that carry each analyst arm's OWN output cap. Equal values
# by design (a lock holds it): output budget is not a difference between the A/B arms.
CONSTRAINED_CAP_TIER = "daily_constrained"
AGENTIC_CAP_TIER = "daily_agentic"
AGENTIC_MAX_TOOL_CALLS = 8       # hard investigation-depth cap (also budget-gated)

# projected per-step costs. The governor refuses a call when the month's spend plus
# its projection would pass the budget; the ACTUAL cost is recorded after the call.
# So a call that costs more than its projection can overshoot the budget by the
# difference, once. Whether each projection bounds its call (T-430 review, Haiku 4.5
# at $1 in / $5 out per MTok, observed 2026-07-28 -> 12-03):
#   * _PROJ_ANALYST bounds it at observed sizes: one call, input <= ~7.2k tokens
#     (~$0.007) + at most 4,000 output tokens ($0.020) ~= $0.027;
#   * _PROJ_AGENTIC does NOT bound it by construction: the loop can make up to 10
#     requests (one per tool call up to the 8-call cap, the turn after the last tool
#     batch, and the forced final answer), each capped at 4,000 output tokens — $0.20
#     of output alone, plus input that re-sends the growing conversation each request.
#     Observed maximum ~$0.066 a note, about 3x under;
#   * the others were not re-checked by T-430.
_PROJ_ANALYST = 0.05
_PROJ_AGENTIC = 0.20             # not a hard bound (above); ~3x the observed maximum
_PROJ_WATCHDOG = 0.05
_PROJ_EVENT = 0.10
_PROJ_SCAN = 0.30                # T-325 #4: the WEEKLY strong-tier thematic scan
_PROJ_SEED = 0.30               # the one-time (then per-new-seed) seed research
SCAN_NEWS_CAP = 40              # broad recent-headline digest fed to the blind scan
# The scan's own per-call token budget. NOT the daily governor cap (1500) — that
# TRUNCATED the strong-tier multi-thesis reply mid-JSON on Aug 12 (a 2-thesis reply
# needs ~2300 tokens). The governor still gates monthly cost. 4000 leaves headroom
# for 2-3 theses; a scan reply this size is ~$0.26.
SCAN_MAX_OUTPUT_TOKENS = 4000
# T-412: bounds on the event interpreter now that it has a live feed (~25-30 allowlisted
# 8-K items on a normal day; a peak earnings day can be 3x). Deferred documents are not
# marked seen, so they retry on the next run inside the 3-day forward window.
EVENT_MAX_DOCUMENTS_PER_RUN = 60
EVENT_TIME_BUDGET_S = 240.0      # checked before each call; one call (<=2 min) can overrun it
EVENT_BUDGET_RESERVE_USD = 10.0  # of the shared monthly budget, never spent by the event desk


@dataclass
class IntelPulseResult:
    analyst: Dict[str, Any] = field(default_factory=dict)
    agentic: Dict[str, Any] = field(default_factory=dict)
    watchdog: Dict[str, Any] = field(default_factory=dict)
    event: Dict[str, Any] = field(default_factory=dict)
    thesis: Dict[str, Any] = field(default_factory=dict)   # T-325 #4: the weekly scan
    note_written: Optional[str] = None          # constrained note path
    agentic_note_written: Optional[str] = None   # agentic note path
    stage2: Dict[str, Any] = field(default_factory=dict)   # readiness verdict
    model_available: bool = False

    def summary_line(self) -> str:
        a = self.analyst.get("status", "skip")
        ag = self.agentic.get("status", "skip")
        w = self.watchdog.get("status", "skip")
        e = self.event.get("status", "skip")
        nw = ("A" if self.note_written else "") + ("G" if self.agentic_note_written else "")
        nw = f" notes={nw}" if nw else ""
        # T-442: an input the model was told is broken is said HERE too, not only to the model
        bad = {**(self.agentic.get("inputs_degraded") or {}),
               **(self.analyst.get("inputs_degraded") or {})}
        nw += (" inputs_degraded=" + ",".join(f"{k}:{v}" for k, v in sorted(bad.items()))
               if bad else "")
        agn = self.agentic.get("n_tool_calls")
        agn = f"(tools={agn})" if agn else ""
        key = "" if self.model_available else " (no key → clean skips)"
        s2 = ""
        if self.stage2.get("n_required"):
            s2 = (f" stage2={self.stage2['consecutive_clean']}/{self.stage2['n_required']}"
                  + ("✓READY" if self.stage2.get("ready") else ""))
        th = ""
        sc = self.thesis.get("scan") if isinstance(self.thesis, dict) else None
        if self.thesis.get("due"):
            if sc:
                # self-explaining: a zero always states WHY (reason + docs it saw)
                th = (f" scan=filed{sc.get('n_filed', 0)}/seen{sc.get('n_theses_seen', sc.get('n_filed', 0))}"
                      f"[{sc.get('reason', '?')},docs={sc.get('n_documents', 0)}]")
            else:
                th = " scan=due"
            if self.thesis.get("seeds"):
                th += f" seeds={sum(1 for s in self.thesis['seeds'] if s.get('filed'))}"
        return f"analyst={a} agentic={ag}{agn} watchdog={w} event={e}{nw}{s2}{th}{key}"


def _model_call_or_none(tier: str, settings: Optional[dict]) -> Optional[Callable]:
    """Build the raw-REST adapter bound to a tier — or None if no key is present
    (→ every downstream step clean-skips rather than erroring)."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    from intelligence.analyst.anthropic_adapter import make_model_call
    return make_model_call(tier, settings=settings)


def _scan_model_call_or_none(settings: Optional[dict]) -> Optional[Callable]:
    """The STRONG-tier (weekly) adapter for the thematic scan — or None with no key
    (→ the scan step clean-skips). Separate from the daily adapter so tests can inject
    a fake weekly call without touching the daily one."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    from intelligence.analyst.anthropic_adapter import make_model_call
    return make_model_call("weekly", settings=settings)


def _arm_cap(settings: Optional[dict], tier_key: str) -> Optional[int]:
    """T-360 / T-430: an analyst arm's OWN output cap, ``tiers.<tier_key>.max_output_tokens``.

    ABSENT -> None: ``settings`` is None, or it has no ``tiers``, or ``tiers`` has no
    ``<tier_key>`` block, or the block has no ``max_output_tokens``. The arm then hands its
    model call the shared governor's cap, and its raw reply file records that cap, so the
    fallback is visible.

    PRESENT -> it must be a positive Python ``int`` (not a ``bool``), or this raises
    ValueError naming the key; the arm's step reports ``error:ValueError`` and makes no
    call, and the other steps run. A ``tiers`` or ``<tier_key>`` that is present but not an
    object raises the same way. Never a silent default: before the T-430 review, -1 and
    ``true`` fell back to the governor's 1500 while the other arm sent 4000 (the arms
    de-matched under a normal-looking status), and ``"4000"`` / ``4000.9`` read as 4000."""
    if settings is None:
        return None
    where = f"tiers.{tier_key}.max_output_tokens"
    if not isinstance(settings, dict):
        raise ValueError(f"{where}: the settings are a {type(settings).__name__}, not an object")
    if "tiers" not in settings:
        return None
    tiers = settings["tiers"]
    if not isinstance(tiers, dict):
        raise ValueError(f"{where}: `tiers` is a {type(tiers).__name__}, not an object")
    if tier_key not in tiers:
        return None
    block = tiers[tier_key]
    if not isinstance(block, dict):
        raise ValueError(f"{where}: `tiers.{tier_key}` is a {type(block).__name__}, "
                         f"not an object")
    if "max_output_tokens" not in block:
        return None
    value = block["max_output_tokens"]
    if type(value) is not int or value <= 0:     # type() also refuses bool, an int subclass
        raise ValueError(f"{where} must be a positive integer; got {value!r}")
    return value


def _model_id(settings: Optional[dict], tier: str) -> str:
    try:
        return settings["tiers"][tier]["model_id"]
    except Exception:
        return "claude-haiku-4-5-20251001"


def _atomic_write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, default=str))
    tmp.replace(path)


def _degraded_inputs(raw_path: Optional[str]) -> Dict[str, str]:
    """The bundle sections an analyst arm was told are broken, from its archived raw reply.
    No archive (the call never happened) is {}; one that cannot be read says so."""
    if not raw_path:
        return {}
    try:
        return dict(json.loads(Path(raw_path).read_text())["input_sections_degraded"])
    except Exception as exc:   # noqa: BLE001 — report-only, never raise
        return {"raw_archive": f"unreadable:{type(exc).__name__}"}


def _watchdog_bundle(root: Path, as_of: str,
                     prev_heartbeat: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Assemble the report-only ops bundle via A's own ``build_bundle`` (correct
    shape + secret-scrub), fed from THIS run's persisted heartbeat status
    (last_run / altdata / news / econ_health blocks), and — T-448 — the PREVIOUS run's
    values of the same blocks: the watchdog is asked to compare today with yesterday and had
    only ever been given today. Same blocks only, because at this point of the run today's
    file is not finished: a block that yesterday's final file has and today's does not yet
    would read as one that vanished."""
    from intelligence.watchdog import build_watchdog_bundle
    hb_path = root / "data/state/paper_heartbeat.json"
    try:
        heartbeats = json.loads(hb_path.read_text())
    except Exception:
        heartbeats = {}
    prev = prev_heartbeat if isinstance(prev_heartbeat, dict) else {}
    prev_date = str((prev.get("last_run") or {}).get("run_date") or "")
    if not prev_date or prev_date >= str(as_of)[:10]:     # a second run of one day: no pair
        prev = {}
    return build_watchdog_bundle(
        as_of=as_of, heartbeats=heartbeats,
        heartbeats_previous={k: prev[k] for k in heartbeats if k in prev})


def _broad_news_digest(root: Path, as_of: str, cap: int = SCAN_NEWS_CAP) -> list:
    """A BROAD, ticker-agnostic recent-headline slice for the blind thematic scan
    (the agentic readers are ticker-scoped; the scan needs the whole tape). PIT-
    guarded (``created_at`` strictly < as_of) and fail-closed (``[]`` on any
    trouble) — a thin digest yields fewer theses, never a fabricated one."""
    try:
        import pandas as pd
        panel = root / "data" / "intel" / "news_panel"
        if not panel.is_dir():
            return []
        cutoff = pd.Timestamp(str(as_of)[:10], tz="UTC")
        frames = []
        for p in sorted(panel.glob("news_*.parquet")):
            try:
                frames.append(pd.read_parquet(p, columns=["created_at", "headline"]))
            except Exception:  # noqa: BLE001 — skip one bad monthly file
                continue
        if not frames:
            return []
        df = pd.concat(frames, ignore_index=True)
        created = pd.to_datetime(df["created_at"], utc=True, errors="coerce")
        df = df.assign(_ca=created)[created.notna() & (created < cutoff)]
        df = df.dropna(subset=["headline"]).drop_duplicates("headline")
        df = df.sort_values("_ca").tail(cap)
        return [{"created_at": str(r["_ca"])[:19], "headline": str(r["headline"])[:300]}
                for _, r in df.iterrows()]
    except Exception:  # noqa: BLE001 — fail-closed
        return []


#: Tools whose store always holds something for any recent window: an empty answer is a fault
#: in what the arm was given, never a quiet day. (A quiet day is normal for news and events.)
NEVER_EMPTY_TOOLS = ("query_prices", "query_rate_path")


def tool_answers(trace) -> Dict[str, Dict[str, int]]:
    """``{tool: {asked, empty}}`` from the arm's tool trace (T-448). 90 of the arm's 94 price
    questions came back empty over 45 runs and nothing counted it."""
    out: Dict[str, Dict[str, int]] = {}
    for t in trace or []:
        row = out.setdefault(str(t.get("tool")), {"asked": 0, "empty": 0})
        row["asked"] += 1
        row["empty"] += bool(t.get("is_error")) or not t.get("n_results")
    return out


def tool_answer_problems(answers) -> List[str]:
    """Why the arm's tools did not do their job today: a tool that should always have an
    answer gave none to ANY question. One empty answer among several is a bad question."""
    return [f"agentic analyst: {t} answered none of its {a['asked']} question(s)"
            for t, a in sorted((answers or {}).items())
            if t in NEVER_EMPTY_TOOLS and a.get("asked") and a["empty"] >= a["asked"]]


def _scan_inputs(base: Path, as_of: str) -> "tuple[list, list, dict]":
    """Assemble the MACHINE-VISIBLE context for the blind scan: broad news + recent
    events + the latest rate-path row. Events/rate reuse the PIT-guarded readers;
    all three fail-closed to empty (4-of-6 stores are still dark by design)."""
    news = _broad_news_digest(base, as_of)
    events, rate_path = [], {}
    try:
        from intelligence.analyst.agentic_readers import build_coverage, build_readers
        readers = build_readers(base, as_of)
        events = readers["query_events"]({"limit": 30}) or []
        rp = readers["query_rate_path"]({}) or []
        rate_path = (rp[-1] if isinstance(rp, list) and rp else {}) or {}
    except Exception:  # noqa: BLE001 — fail-closed; a dark store is honest emptiness
        pass
    return news, events, rate_path


def run_intel_pulse(as_of, *, portfolios: Dict[str, Dict[str, float]],
                    allowlist, root: str, now_iso: str,
                    load_panel=None, tier: str = "daily",
                    prev_session: Optional[str] = None,
                    live_closes: Any = None,
                    prev_heartbeat: Optional[Dict[str, Any]] = None) -> IntelPulseResult:
    """Run the report-only LLM steps for ``as_of``. ``prev_session`` (T-412) is the last
    completed market session, for the event interpreter's window. ``live_closes`` (T-448) =
    the daily closes the run already fetched to trade on; the agentic arm's ``query_prices``
    answers from them. No extra market data is requested. ``prev_heartbeat`` (T-448) = the
    previous run's status file, for the watchdog's today-against-yesterday comparison.

    Every STEP is fail-open: an exception inside a step becomes that step's
    ``error:<type>`` status and the next step runs. The pulse ITSELF can raise before any
    step runs: with ANTHROPIC_API_KEY set and config/llm_settings.json missing or
    unparseable at the working directory, building the model adapter
    (``_model_call_or_none`` -> ``make_model_call`` -> ``load_settings``) raises. The daily
    run's caller catches that (``INTEL warn``, ``register.raised``)."""
    base = Path(root)
    res = IntelPulseResult()

    try:
        from intelligence.analyst.anthropic_adapter import load_settings
        settings = load_settings()
    except Exception:
        settings = None

    model_call = _model_call_or_none(tier, settings)
    res.model_available = model_call is not None
    model_id = _model_id(settings, tier)
    raw_dir = str(base / RAW_DIR)

    # one shared governor over a durable spend ledger → the ≤$30/mo budget spans
    # analyst + watchdog + event together (not per-step).
    # T-331 item 5: build the governor from config/llm_settings.json's `llm` block via
    # load_governor, so the documented OPERATOR CONTROLS (kill_switch / budget /
    # max_output_tokens) have a REAL PATH into the running machine. Previously this
    # built a hardcoded governor and load_governor had ZERO callers — the kill switch
    # was unreachable. Falls back to the hardcoded defaults when the file is absent
    # (and load_governor itself falls back on a parse error: a broken settings file
    # must never ENABLE spending).
    from intelligence.analyst.cost_governor import CostGovernor, GovernorConfig, load_governor
    _settings_path = base / "config" / "llm_settings.json"
    if _settings_path.is_file():
        gov = load_governor(str(_settings_path), str(base / SPEND_LEDGER))
    else:
        gov = CostGovernor(
            GovernorConfig(monthly_budget_usd=MONTHLY_BUDGET_USD,
                           max_output_tokens=DAILY_MAX_OUTPUT_TOKENS),
            str(base / SPEND_LEDGER))

    # --- 1. analyst note → persist to data/intel/analyst_notes/ --------------- #
    try:
        from intelligence.analyst.analyst_service import run_daily_note
        if model_call is None:
            res.analyst = {"status": "skipped:no_model_adapter"}
        else:
            r = run_daily_note(
                as_of, portfolios=portfolios, allowlist=allowlist,
                # T-325: daily/v2 adds the shared question anchor (fresh common
                # A/B start; the eval segments by prompt_version, which is intended).
                # T-329c: daily/v3 opens the hypothetical_actions channel, which v2
                # had closed by its own words ("never executed", "omit the whole
                # list") — 0 of 15 notes carried an action. ONLY that section
                # changed; the predictions contract is byte-identical, so the Brier
                # record stays comparable across the cohort boundary the version
                # bump creates. Stamped in docs/Core/prompt_evolution_log.md.
                # T-331bc: daily/v4 describes the new ticker-agnostic market_tape
                # bundle section (the input repair for the 19/19 structural news
                # starvation). Predictions contract again byte-identical; stamped
                # as evolution #2 in docs/Core/prompt_evolution_log.md.
                prompt_path="config/prompts/analyst/daily_v4.md",
                model_call=model_call, governor=gov,
                model_id_requested=model_id, prompt_version="daily/v4",
                projected_cost_usd=_PROJ_ANALYST, raw_dir=raw_dir,
                load_panel=load_panel, now_iso=now_iso,
                # T-430: the control arm's OWN output cap (`tiers.daily_constrained`),
                # equal to the agentic arm's, so output budget is not a difference
                # between the arms. The watchdog and the event interpreter keep the
                # shared governor cap (`llm.max_output_tokens`).
                max_output_tokens=_arm_cap(settings, CONSTRAINED_CAP_TIER))
            res.analyst = {"status": r.status,
                           "firewall_rejections": r.firewall_rejections,
                           "inputs_degraded": _degraded_inputs(r.raw_path)}
            if r.note is not None:
                as_of_s = str(r.note.get("as_of", as_of))
                # T-348: the name comes from the ONE declaration the
                # census reads through, so writer and reader cannot drift.
                note_path = ANALYST_NOTE.path_for(base, as_of_s)
                _atomic_write_json(note_path, r.note)
                res.note_written = str(note_path)
    except Exception as exc:   # noqa: BLE001 — report-only, never raise
        res.analyst = {"status": f"error:{type(exc).__name__}"}

    # --- 1b. AGENTIC analyst (T-321/T-325) — the A/B treatment arm. SAME bundle
    # date + SAME shared governor as the constrained note (the ≤$30/mo budget
    # spans both); the ONLY difference is read-only tools over our own stores +
    # a capped tool-use loop. Persists to its OWN dir → C's 2nd shadow book pairs
    # it against the constrained note. Key-optional + fail-open, like everything
    # here. -------------------------------------------------------------------- #
    try:
        from intelligence.analyst.analyst_agentic import run_agentic_note
        from intelligence.analyst.agentic_tools import AgenticTools
        from intelligence.analyst.agentic_readers import build_coverage, build_readers
        if model_call is None:
            res.agentic = {"status": "skipped:no_model_adapter"}
        else:
            from intelligence.analyst.anthropic_adapter import make_agentic_call
            tools = AgenticTools(readers=build_readers(base, as_of, live_closes),
                                 coverage=build_coverage(base, as_of, live_closes))
            ar = run_agentic_note(
                as_of, portfolios=portfolios, allowlist=allowlist,
                # T-348a (A drafts, E ships): daily_agentic/v2 opens the agentic
                # hypothetical_actions channel SYMMETRICALLY (the ruling: asymmetry
                # doesn't create a baseline, it creates a confound). Actions section
                # ONLY; predictions/tools contract byte-identical to v1 (A's locks).
                # Evolution #3 in docs/Core/prompt_evolution_log.md; the paired
                # book comparison runs on the COMMON WINDOW from the agentic open.
                prompt_path="config/prompts/analyst/daily_agentic_v2.md",
                agentic_call=make_agentic_call(tier, settings=settings), tools=tools,
                governor=gov, model_id_requested=model_id,
                prompt_version="daily_agentic/v2", projected_cost_usd=_PROJ_AGENTIC,
                raw_dir=raw_dir, load_panel=load_panel,
                max_tool_calls=AGENTIC_MAX_TOOL_CALLS, now_iso=now_iso,
                # T-360: the agentic arm's OWN output cap. It shares the daily
                # tier's model with the constrained arm but narrates its tool
                # trace before the note, and that preamble grew until the 1500-
                # token cap cut the JSON mid-value on three consecutive sessions.
                # T-360 put it in its own key so that fix could not touch the
                # control arm mid-experiment. T-430 (the user's word): both arms
                # now read their own keys, set EQUAL (4000), so the arms are
                # deliberately matched on output budget.
                max_output_tokens=_arm_cap(settings, AGENTIC_CAP_TIER))
            res.agentic = {"status": ar.status, "n_tool_calls": ar.n_tool_calls,
                           "tool_answers": tool_answers(ar.tool_trace),
                           "firewall_rejections": ar.firewall_rejections,
                           "inputs_degraded": _degraded_inputs(ar.raw_path)}
            if ar.note is not None:
                as_of_s = str(ar.note.get("as_of", as_of))
                ap = ANALYST_NOTE_AGENTIC.path_for(base, as_of_s)
                _atomic_write_json(ap, ar.note)
                res.agentic_note_written = str(ap)
    except Exception as exc:   # noqa: BLE001 — report-only, never raise
        res.agentic = {"status": f"error:{type(exc).__name__}"}

    # --- 2. ops watchdog (report-only) --------------------------------------- #
    try:
        from intelligence.watchdog import run_watchdog
        if model_call is None:
            res.watchdog = {"status": "skipped:no_model_adapter"}
        else:
            wr = run_watchdog(
                _watchdog_bundle(base, str(as_of), prev_heartbeat),
                model_call=model_call, governor=gov,
                prompt_path="config/prompts/watchdog/watchdog_v1.md",
                model_id_requested=model_id, prompt_version="watchdog/v1",
                projected_cost_usd=_PROJ_WATCHDOG, raw_dir=raw_dir,
                out_dir=str(base / "data/intel"),
                log_path=str(base / "data/state/paper_alerts.log"),
                now_iso=now_iso)
            rep = getattr(wr, "report", None)
            res.watchdog = {"status": getattr(wr, "status", "unknown"),
                            "n_anomalies": len(rep.get("anomalies", []))
                            if isinstance(rep, dict) else 0}
    except Exception as exc:   # noqa: BLE001
        res.watchdog = {"status": f"error:{type(exc).__name__}"}

    # --- 3. D's event pulse_step (forward-only 8-K interpreter, report-only) -- #
    try:
        import dataclasses as _dc
        import datetime as _dt
        from intelligence.event_call.eightk_feed import FORWARD_PANEL_REL
        from intelligence.event_call.run_forward import pulse_step
        # T-412: the interpreter's feed existed in no container, so it had never made a
        # call. It now reads the FORWARD panel this run fetched (under its own root), and
        # — because a live feed means ~25-30 calls a day where there were none — it runs
        # on the SAME governor ledger with a RESERVE held back: the event desk can never
        # spend the last EVENT_BUDGET_RESERVE_USD of the month, so the analyst note that
        # account 3 trades on cannot be starved by it. The per-run document and time caps
        # bound how long the step can hold the run before the durable push.
        ev_gov = CostGovernor(_dc.replace(gov.cfg, monthly_budget_usd=max(
            0.0, gov.cfg.monthly_budget_usd - EVENT_BUDGET_RESERVE_USD)), str(gov.ledger))
        # 2026-11-19: the event-call ledger lives under THIS run's root, like the raw
        # archive beside it. pulse_step's default is the module's own checkout, so a
        # pulse rooted elsewhere appended to (and de-duplicated against) a ledger the
        # cloud sync never moves. Identical where the root is the checkout.
        # T-419: event_interpreter/v2 — the resolver is the claim (the prompt states the
        # resolver vocabulary and the one sentence per resolver; event_schema refuses the
        # rest). The ledger was empty at the bump, so no record crosses it. Stamped in
        # docs/Core/prompt_evolution_log.md; v1.txt stays on disk as the revert target.
        # T-422: event_interpreter/v3 — the same contract, and the filing's EX-99 press-
        # release exhibits are read with the main document (input version 8k_main+ex99/v1,
        # which follows from the prompt version: run_forward reads the exhibits because v3
        # is named here, and only then). v2 rows (from 2026-12-02 to this deploy) read the
        # main document only; every row carries prompt_version and input_version, so the two
        # segments score apart. Stamped in docs/Core/prompt_evolution_log.md; v2.txt stays
        # on disk, unmodified, as the revert target (revert = these two strings).
        ev = pulse_step(
            as_of, model_call=model_call, governor=ev_gov,
            prompt_path="config/prompts/event_interpreter/v3.txt",
            model_id_requested=model_id, prompt_version="event_interpreter/v3",
            projected_cost_usd=_PROJ_EVENT, raw_dir=raw_dir,
            ledger_path=base / EVENT_LEDGER_REL,
            panel_path=base / FORWARD_PANEL_REL,
            # the forward-only guard compares as_of with the RUN's date (the pulse's
            # now_iso), not the container clock's
            today=_dt.date.fromisoformat(str(now_iso)[:10]),
            max_documents=EVENT_MAX_DOCUMENTS_PER_RUN,
            time_budget_s=EVENT_TIME_BUDGET_S, prev_session=prev_session)
        res.event = ev if isinstance(ev, dict) else {"status": "unknown"}
    except Exception as exc:   # noqa: BLE001
        res.event = {"status": f"error:{type(exc).__name__}"}

    # --- 3b. THE MACHINE-ORIGINATED THEMATIC SCAN (T-325 #4) — the desk's PRIMARY
    # engine, WEEKLY on the STRONG tier. Blind to the user's seed BY CONSTRUCTION
    # (context assembled ONLY through D's build_scan_bundle → assert_bundle_is_blind);
    # its theses file FIRST, then any held/new user seed files AFTER (later-dated).
    # Report-only + fail-OPEN like every step here — EXCEPT a FirewallBreach, which
    # is a build bug (our own data leaked a seed) and MUST surface loudly: we record
    # it as an error status and file NOTHING (never a clean skip). The weekly cadence
    # gate (due()) means most daily pulses no-op this step cheaply. ------------------ #
    try:
        from intelligence.thesis_desk.thesis_scan_runner import run_thesis_pulse
        from intelligence.thesis_desk.thesis_scan import FirewallBreach
        scan_call = _scan_model_call_or_none(settings)
        if scan_call is None:
            res.thesis = {"status": "skipped:no_model_adapter", "due": False}
        else:
            import datetime as _dt
            weekly_id = _model_id(settings, "weekly")
            news, events, rate_path = _scan_inputs(base, str(as_of))
            try:
                out = run_thesis_pulse(
                    str(as_of), scan_model_call=scan_call, seed_model_call=scan_call,
                    governor=gov, model_id_requested=weekly_id,
                    max_output_tokens=SCAN_MAX_OUTPUT_TOKENS,
                    scan_prompt_path="config/prompts/thesis/scan_v1.md",
                    seed_prompt_path="config/prompts/thesis/seed_v1.md", raw_dir=raw_dir,
                    scan_projected_cost_usd=_PROJ_SCAN, seed_projected_cost_usd=_PROJ_SEED,
                    news=news, events=events, rate_path=rate_path,
                    ledger=base / "data/intel/thesis_calls.jsonl",
                    scan_state=base / "data/intel/thesis_scan_state.json",
                    prov_log=base / "data/intel/thesis_scan_provenance.jsonl",
                    inbox=base / "data/coordination/thesis_inbox.md",
                    now_iso=now_iso, today=_dt.date.fromisoformat(str(now_iso)[:10]))
                out["status"] = "ok"
                res.thesis = out
            except FirewallBreach as fb:   # LOUD fail-closed — never swallowed
                res.thesis = {"status": "FIREWALL_BREACH", "error": str(fb)[:200], "due": True}
    except Exception as exc:   # noqa: BLE001 — report-only, never raise into the trading path
        res.thesis = {"status": f"error:{type(exc).__name__}", "due": False}

    # --- 4. stage-2 operational-proof clock (T-325 #5) — READINESS, not calendar.
    # Record today's readiness signals (both analysts valid + cost in envelope)
    # and evaluate the streak. Report-only: the clock never flips anything; when
    # it reads ready, E proposes the flip with the evidence. Skipped cleanly when
    # there's no key (a no-adapter day is neither clean nor a reset — not recorded).
    try:
        if model_call is not None:
            from paper_trader.stage2_clock import record_day, evaluate
            month = str(now_iso)[:7]
            cost_mtd = gov.month_to_date_usd(month)
            record_day(str(base / STAGE2_LEDGER), as_of=str(as_of),
                       analyst_ok=(res.analyst.get("status") == "ok"),
                       agentic_ok=(res.agentic.get("status") == "ok"),
                       cost_mtd=cost_mtd, budget=MONTHLY_BUDGET_USD)
            res.stage2 = evaluate(str(base / STAGE2_LEDGER)).to_dict()
    except Exception as exc:   # noqa: BLE001 — report-only, never raise
        res.stage2 = {"error": type(exc).__name__}

    return res
