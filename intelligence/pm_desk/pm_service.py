"""One governed PM-desk call: budget check → bundle → tool loop → validate → firewall.

The safety stack is the agentic analyst's (``analyst_agentic.run_agentic_note``), reused
rather than re-invented: the governor is asked BEFORE the call and can refuse it; the raw
reply is archived whatever happens next; the spend is recorded; the reply is parsed
leniently and validated strictly; a reply that fails validation files NOTHING and the
previous call stands. It never raises into the caller.

Money first: the MOST the call can cost is written to the ledger before the first request
(``reserve_usd``), with a file for the attempt, and both are saved outside the machine when
the caller gives a ``save``. The difference is given back once the real cost is known. So a
run killed half-way leaves its attempt and its ceiling on the books, never a free retry.
Every attempt keeps its own raw archive (``pm_raw_<as_of>.json``, then ``.2.json`` …) — a
re-run never overwrites the reply an earlier attempt paid for, and the count of those
files is what lets the runner refuse to pay for the same date again and again.

What is specific to a portfolio:
  * the model's reply is the whole target book, so a firewall that silently dropped
    names would silently sell them. Names outside the universe, unpriceable names and
    names inside the post-stop cool-off are dropped WITH a recorded reason and their
    weight becomes cash — but if the drops remove more than half the call's weight the
    call is VOIDED instead (a glitch in the universe file must not liquidate the book);
  * a ``daily_check`` may not turn over more than ``daily_max_turnover`` of the book.
    The daily check exists to react to news, not to re-pick the portfolio every morning;
  * entry reference prices are stamped here from the price panel, never by the model.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import pandas as pd

from intelligence.analyst.analyst_service import (
    _arm_output_cap, _loads_lenient, _prompt_text, _unparseable_status)
from intelligence.analyst.context_builder import _scrub, bundle_sha256, canonical_json
from intelligence.analyst.cost_governor import CostGovernor
from intelligence.pm_desk import pm_book
from intelligence.pm_desk.pm_schema import (
    MAX_POSITIONS, MAX_STOP, MAX_WEIGHT, MIN_STOP, validate_portfolio_call)
from intelligence.pm_desk.pm_sources import has_data
from intelligence.pm_desk.pm_tools import (
    _FULL_KEYS, MAX_TICKERS, _row, one_spelling, unavailable_tools)

DAILY_MAX_TURNOVER = 0.30
MAX_REJECTED_WEIGHT_SHARE = 0.5
_MODEL_FIELDS = ("market_view", "positions", "changes", "no_position_reason",
                 "suspected_prompt_injection")

_MODE_BRIEF = {
    "weekly_review": "Full review. Re-underwrite every holding, screen the universe "
                     "for better ideas, and hand back the whole book you want held.",
    "daily_check": "Daily check. Read what changed since the last call (news, "
                   "filings, prices, stops). Hand back the whole book again; keep it "
                   "as it is unless something material changed. Turnover is capped.",
}


@dataclass
class PMResult:
    call: Optional[dict]
    status: str
    raw_path: Optional[str] = None
    rejections: Optional[List[dict]] = None
    tool_trace: Optional[List[dict]] = None
    n_tool_calls: int = 0
    cost_usd: float = 0.0


def build_pm_bundle(*, as_of: str, mode: str, data, tools, prev_call: Optional[dict],
                    daily_max_turnover: float = DAILY_MAX_TURNOVER) -> Dict[str, Any]:
    """The deterministic, secret-free input. DATA, never instructions."""
    book = data.book
    st = data.stats()
    bench = (_row(data.benchmark, st.loc[data.benchmark], _FULL_KEYS)
             if data.benchmark in st.index else None)
    sessions = list(data.closes[data.benchmark].index) if data.benchmark in data.closes else []
    # priced = it traded on the bundle's own date; a company that stopped trading still has an
    # old last price in the panel
    priced = sorted(s for s in data.universe
                    if s in st.index and sessions and st.loc[s, "last_date"] == sessions[-1])
    bundle: Dict[str, Any] = {
        "as_of": str(as_of)[:10],
        "mode": mode,
        "mode_brief": _MODE_BRIEF[mode],
        "timing": "Prices are closes through as_of. Orders from this call are placed "
                  "in the next session.",
        "constraints": {
            "long_only": True, "max_positions": MAX_POSITIONS,
            "max_weight_per_name": MAX_WEIGHT, "weights_sum_at_most": 1.0,
            "cash": "whatever the weights leave over; holding cash is allowed",
            "stop_loss_pct_range": [MIN_STOP, MAX_STOP],
            "daily_check_max_turnover": daily_max_turnover,
            "stop_cooloff_sessions": pm_book.STOP_COOLOFF_SESSIONS,
        },
        "benchmark": bench,
        "universe": priced,
        "universe_unpriced": sorted(set(data.universe) - set(priced)),
        "book": {
            "summary": book.summary() if book is not None else {"n_calls": 0},
            "positions": book.positions if book is not None else [],
            "recently_stopped": (book.recently_stopped(sessions) if book is not None else {}),
            "stale_call": bool(book.stale_call) if book is not None else False,
        },
        "previous_call": ({k: prev_call.get(k) for k in ("as_of", "mode", "market_view",
                                                         "changes")}
                          if prev_call else None),
        "tools_unavailable": unavailable_tools(tools),
    }
    return _scrub(bundle)


# ── what the prompt requires before a name goes into the book ──────────────────
REQUIRED_READS = ("price_stats", "fundamentals", "filings", "news", "short_interest")


def research_gaps(symbols: List[str], tools, *, prev_call: Optional[dict],
                  funds=frozenset()) -> Dict[str, List[str]]:
    """{new name: the required reads that were not made}, over the tools this run offered. The prompt says to read a name's
    prices, fundamentals, filings, news and short interest before it goes into the book; on the first paid
    call (2026-12-16) the desk bought seven names and had read the filings of two. A name
    already held needs no second introduction; a fund has no filings or fundamentals."""
    read: Dict[str, set] = {t: set() for t in REQUIRED_READS}
    for rec in tools.trace_dicts():
        if rec.get("is_error") or rec.get("tool") not in read:
            continue
        inp = rec.get("input") if isinstance(rec.get("input"), dict) else {}
        many = inp.get("tickers")
        many = list(many)[:MAX_TICKERS] if isinstance(many, (list, tuple)) else [many]
        for s in [inp.get("ticker")] + many:
            if s:
                read[rec["tool"]].add(one_spelling(s))
    held = {one_spelling(p["symbol"]) for p in (prev_call or {}).get("positions", []) or []}
    offered = {t["name"] for t in tools.specs()}
    gaps: Dict[str, List[str]] = {}
    for s in symbols:
        key = one_spelling(s)
        if key in held:
            continue
        need = ("price_stats", "news") if s in funds else REQUIRED_READS
        missing = [t for t in need if t in offered and key not in read[t]]
        if missing:
            gaps[s] = missing
    return gaps


def make_research_review(tools, *, prev_call: Optional[dict], funds=frozenset()) -> Callable:
    """review(answer text) -> the one message the desk is sent back when its book holds new
    names it has not read up on, or None. Never raises: an answer this cannot parse goes on
    to the firewall, which refuses it by name."""
    def review(text: str) -> Optional[str]:
        try:
            symbols = [str(p["symbol"]).upper().strip() for p in _loads_lenient(text)["positions"]]
            gaps = research_gaps(symbols, tools, prev_call=prev_call, funds=funds)
        except Exception:   # noqa: BLE001
            return None
        if not gaps:
            return None
        listed = "; ".join(f"{s}: {', '.join(t)}" for s, t in gaps.items())
        offered = {t["name"] for t in tools.specs()}
        rule = [t for t in REQUIRED_READS if t in offered]
        return ("This book is not filed yet. Your instructions say to read a name's "
                f"{', '.join(rule)} before it goes into the book. "
                f"Not read so far: {listed}. Read what is missing for the names you want to "
                "keep, or drop the name. Then return the whole final portfolio JSON again, "
                "changed or not.")
    return review


def sources_with_data(results: List[dict], names) -> List[str]:
    """Which of the sources ``names`` said something about a named stock in this call, from what
    each tool answered. Never raises: the call has been paid for by the time this is asked."""
    out = set()
    for r in results:
        try:
            if r["tool"] in names and not r["is_error"] and has_data(json.loads(r["result"])):
                out.add(r["tool"])
        except Exception:   # noqa: BLE001 — an answer cut short is not counted
            continue
    return sorted(out)


def _turnover(new: Dict[str, float], old: Dict[str, float]) -> float:
    return sum(abs(new.get(s, 0.0) - old.get(s, 0.0)) for s in set(new) | set(old))


def run_portfolio_call(as_of: str, *, mode: str, data, tools, prev_call: Optional[dict],
                       prompt_path: str, pm_call: Callable, governor: CostGovernor,
                       model_id_requested: str, prompt_version: str,
                       projected_cost_usd: float, raw_dir: str, max_tool_calls: int,
                       max_output_tokens: Optional[int] = None,
                       daily_max_turnover: float = DAILY_MAX_TURNOVER,
                       now_iso: str = "1970-01-01T00:00:00",
                       reserve_usd: Optional[float] = None,
                       save: Optional[Callable[[], bool]] = None) -> PMResult:
    """Run one governed portfolio call. ``pm_call`` is ``pm_adapter.make_pm_call(...)``;
    ``data`` a ``pm_tools.PMData``; ``tools`` its ``AgenticTools``. Never raises.

    ``reserve_usd`` is the most the call can cost (default: the projection): what the governor
    is asked about and what the ledger carries while the call runs. ``save()`` is called once
    that is on disk; unless it returns True the call is not made."""
    try:
        return _run(as_of, mode=mode, data=data, tools=tools, prev_call=prev_call,
                    prompt_path=prompt_path, pm_call=pm_call, governor=governor,
                    model_id_requested=model_id_requested, prompt_version=prompt_version,
                    projected_cost_usd=projected_cost_usd, raw_dir=raw_dir,
                    max_tool_calls=max_tool_calls, max_output_tokens=max_output_tokens,
                    daily_max_turnover=daily_max_turnover, now_iso=now_iso,
                    reserve=float(projected_cost_usd if reserve_usd is None else reserve_usd),
                    save=save)
    except Exception as e:   # noqa: BLE001 — a desk error files nothing; it never propagates
        return PMResult(None, f"error:{type(e).__name__}", tool_trace=tools.trace_dicts())


def _run(as_of, *, mode, data, tools, prev_call, prompt_path, pm_call, governor,
         model_id_requested, prompt_version, projected_cost_usd, raw_dir, max_tool_calls,
         max_output_tokens, daily_max_turnover, now_iso, reserve, save) -> PMResult:
    as_of = str(as_of)[:10]
    # 0. everything the firewall will need, checked BEFORE any money is spent
    if str(data.as_of)[:10] != as_of:
        return PMResult(None, f"error:as_of_mismatch({data.as_of}!={as_of})")
    if data.benchmark not in data.closes or len(data.closes[data.benchmark]) == 0:
        return PMResult(None, "error:no_benchmark_prices")
    sessions = list(data.closes[data.benchmark].index)
    blocked = data.book.recently_stopped(sessions) if data.book is not None else {}
    allowed = {s.upper() for s in data.universe}

    # 1. governor / kill switch — fail-closed, no call on refusal
    decision = governor.check(str(now_iso)[:7], reserve)
    if not decision.allowed:
        return PMResult(None, f"skipped:{decision.reason}")

    # 2. the bundle
    bundle = build_pm_bundle(as_of=as_of, mode=mode, data=data, tools=tools,
                             prev_call=prev_call, daily_max_turnover=daily_max_turnover)
    sha = bundle_sha256(bundle)
    prompt, prompt_sha = _prompt_text(prompt_path)
    cap = _arm_output_cap(decision.max_output_tokens, max_output_tokens)

    # 3. the tool loop
    # what each tool ANSWERED is kept beside the call: filings are amended and news files grow,
    # so a claim in a thesis can only be checked later against what the desk was shown
    results: List[dict] = []

    def execute(name: str, tool_input: Dict[str, Any]) -> "Tuple[str, bool]":
        text, is_error = tools.execute(name, tool_input)
        results.append({"tool": name, "input": tool_input, "is_error": is_error, "result": text})
        return text, is_error

    # the attempt and its ceiling go on the books first
    raw_path = _archive(raw_dir, as_of, {"as_of": as_of, "mode": mode, "response": "",
                                         "stopped": "started", "reserved_usd": reserve,
                                         "started": now_iso, "input_bundle_sha256": sha})
    governor.record_spend(now_iso, reserve)
    attempt = len(attempts(raw_dir, as_of))

    def settle(cost: float, record: Dict[str, Any]) -> None:
        """The money first, whatever happens next: give back what was not spent, then replace
        the attempt's own file with what came of it."""
        governor.record_spend(now_iso, cost - reserve)
        _write_archive(raw_path, {"as_of": as_of, "mode": mode, "attempt": attempt,
                                  "max_output_tokens": cap,
                                  "tool_trace": tools.trace_dicts(), "tool_results": results,
                                  "input_bundle_sha256": sha, **record})

    if save is not None and save() is not True:
        settle(0.0, {"response": "", "stopped": "not_saved", "unbilled": True})
        return PMResult(None, "skipped:cannot_save_before_paying", raw_path=raw_path)
    try:
        resp = pm_call(prompt, canonical_json(bundle), cap, tools.specs(),
                       execute, max_tool_calls)
    except Exception as e:   # noqa: BLE001
        # a loop that failed part-way has still been billed for the hops before the failure,
        # and perhaps for the request that got no answer: that one is booked at the projection
        usage = getattr(e, "usage", None) or {}
        assumed = float(projected_cost_usd) if getattr(e, "maybe_billed", False) else 0.0
        cost = float(usage.get("cost_usd", 0.0) or 0.0) + assumed
        settle(cost, {"response": "", "error": str(e)[:300],
                      "model_id_served": getattr(e, "model_id_served", None),
                      "n_tool_calls": getattr(e, "n_tool_calls", None),
                      "n_hops": getattr(e, "n_hops", None), "stopped": "model_call_error",
                      "usage": usage, "assumed_usd": assumed, "unbilled": cost <= 0})
        return PMResult(None, f"skipped:model_call_error:{type(e).__name__}",
                        raw_path=raw_path, tool_trace=tools.trace_dicts(),
                        n_tool_calls=int(getattr(e, "n_tool_calls", 0) or 0), cost_usd=cost)
    usage = resp.get("usage", {}) or {}
    assumed = float(projected_cost_usd) if resp.get("maybe_billed") else 0.0
    cost = float(usage.get("cost_usd", 0.0) or 0.0) + assumed
    n_calls = int(resp.get("n_tool_calls", 0) or 0)

    settle(cost, {
        "response": resp.get("text", ""), "first_response": resp.get("first_text"),
        "model_id_served": resp.get("model_id_served"), "n_tool_calls": n_calls,
        "n_hops": resp.get("n_hops"), "stopped": resp.get("stopped"),
        "stop_reason": resp.get("stop_reason"), "usage": usage, "assumed_usd": assumed,
        "input_bundle": bundle})

    def done(call, status, rejections=None) -> PMResult:
        return PMResult(call, status, raw_path=raw_path, rejections=rejections or None,
                        tool_trace=tools.trace_dicts(), n_tool_calls=n_calls, cost_usd=cost)

    if resp.get("stopped") in ("refusal", "loop_exhausted"):
        return done(None, f"skipped:{resp.get('stopped')}")

    # 4. tolerant parse → the model's fields only → strict validation
    raw, stopped = None, str(resp.get("stopped", "end_turn"))
    for text in (resp.get("text", ""), resp.get("first_text")):
        try:
            raw = _loads_lenient(text or "")
        except Exception:   # noqa: BLE001
            raw = None
        if isinstance(raw, dict):
            break
        stopped = "review_unanswered"     # words instead of the JSON: the first answer stands
    if not isinstance(raw, dict):
        return done(None, _unparseable_status(resp.get("text", ""), resp.get("stop_reason")))
    payload: Dict[str, Any] = {k: raw[k] for k in _MODEL_FIELDS if k in raw}
    positions = payload.get("positions")
    if not isinstance(positions, list):
        return done(None, "invalid:positions_not_a_list")
    for p in positions:                   # system-stamped fields are never model-authored
        if isinstance(p, dict):
            p.pop("entry_ref_price", None)
            p.pop("entry_ref_date", None)
            if isinstance(p.get("symbol"), str):
                p["symbol"] = p["symbol"].upper().strip()
    payload.update(
        as_of=as_of, mode=mode,
        provenance={
            "model_id_requested": model_id_requested,
            "model_id_served": str(resp.get("model_id_served", model_id_requested)),
            "prompt_version": prompt_version, "prompt_sha256": prompt_sha,
            "input_bundle_sha256": sha, "tool_trace": tools.trace_dicts(),
            "n_tool_calls": n_calls, "sources_on": sorted(data.extra),
            "sources_with_data": sources_with_data(results, data.extra),
            "agentic_stopped": stopped},
        usage={"input_tokens": int(usage.get("input_tokens", 0) or 0),
               "output_tokens": int(usage.get("output_tokens", 0) or 0),
               "cost_usd": cost})
    call, err = validate_portfolio_call(payload)
    if call is None:
        return done(None, f"invalid:{err}")
    call_d = call.model_dump()

    # 5. the firewall: universe → cool-off / price → majority rule → daily turnover
    asked = sum(p["target_weight"] for p in call_d["positions"])
    in_uni = [p for p in call_d["positions"] if p["symbol"] in allowed]
    rejected = [{"symbol": p["symbol"], "reason": "not_in_universe",
                 "target_weight": p["target_weight"]}
                for p in call_d["positions"] if p["symbol"] not in allowed]
    kept, rej2 = pm_book.stamp_entries(in_uni, prev_call=prev_call, closes=data.closes,
                                       as_of=as_of, blocked=blocked)
    rejected += rej2
    kept_w = sum(p["target_weight"] for p in kept)
    if asked > 0 and (asked - kept_w) / asked > MAX_REJECTED_WEIGHT_SHARE:
        return done(None, "invalid:firewall_rejected_majority", rejected)
    if mode == "daily_check" and prev_call is not None:
        old, _ = pm_book.live_targets(prev_call, data.closes, as_of)
        turn = _turnover({p["symbol"]: p["target_weight"] for p in kept}, old)
        if turn > daily_max_turnover + 1e-9:
            return done(None, f"invalid:daily_turnover({turn:.2f}>{daily_max_turnover:.2f})",
                        rejected)
    call_d["positions"] = kept
    call_d["provenance"]["research_gaps"] = research_gaps(
        [p["symbol"] for p in kept], tools, prev_call=prev_call, funds=data.funds)
    if not kept and not call_d.get("no_position_reason"):
        call_d["no_position_reason"] = "every position was rejected by the firewall"
    final, err = validate_portfolio_call(call_d)
    if final is None:                       # defensive: stamping broke the contract
        return done(None, f"invalid:post_firewall:{err}", rejected)
    return done(final.model_dump(), "ok", rejected)


# ── the raw archive: one file per ATTEMPT, never overwritten ───────────────────
def attempts(raw_dir: str, as_of: str) -> List[Path]:
    """The raw archives already written for ``as_of`` — one per attempt, oldest first
    (``pm_raw_<as_of>.json``, then ``.2.json``, ``.3.json`` …)."""
    d = Path(raw_dir)
    if not d.is_dir():
        return []
    return sorted(d.glob(f"pm_raw_{str(as_of)[:10]}*.json"), key=lambda f: (len(f.name), f.name))


def _archive(raw_dir: str, as_of: str, record: Dict[str, Any]) -> str:
    Path(raw_dir).mkdir(parents=True, exist_ok=True)
    n = len(attempts(raw_dir, as_of)) + 1
    while True:
        path = Path(raw_dir) / (f"pm_raw_{as_of}.json" if n == 1 else f"pm_raw_{as_of}.{n}.json")
        if not path.exists():
            break
        n += 1
    _write_archive(str(path), {**record, "attempt": n})
    return str(path)


def _write_archive(path: str, record: Dict[str, Any]) -> None:
    Path(path).write_text(json.dumps(record, default=str))


def paid_attempts(raw_dir: str, as_of: str) -> int:
    """How many attempts for ``as_of`` were, or may have been, paid for. One whose run was
    killed counts, and so does a file that cannot be read; one known to be unbilled does not."""
    n = 0
    for f in attempts(raw_dir, as_of):
        try:
            n += json.loads(f.read_text()).get("unbilled") is not True
        except Exception:   # noqa: BLE001
            n += 1
    return n


# ── the calls ledger: one file per as_of, never overwritten ────────────────────
def call_path(calls_dir: str, as_of: str) -> Path:
    return Path(calls_dir) / f"call_{str(as_of)[:10]}.json"


def persist_call(call: dict, calls_dir: str) -> str:
    """File a call. REFUSES to overwrite: the record of what the desk said on a date is
    append-only, and a re-run of the same date must not replace it."""
    p = call_path(calls_dir, call["as_of"])
    if p.exists():
        raise FileExistsError(f"a call for {call['as_of']} is already filed: {p}")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(call, indent=1, sort_keys=True, default=str))
    return str(p)


def load_calls(calls_dir: str) -> Tuple[List[dict], List[str]]:
    """(valid calls sorted by as_of, names of files that did not validate). A file that
    fails re-validation is NOT used and is named, never silently skipped."""
    calls: List[dict] = []
    bad: List[str] = []
    d = Path(calls_dir)
    if not d.is_dir():
        return calls, bad
    for f in sorted(d.glob("call_*.json")):
        try:
            call, err = validate_portfolio_call(json.loads(f.read_text()))
        except Exception:   # noqa: BLE001
            call, err = None, "unreadable"
        if call is None:
            bad.append(f"{f.name}:{err}")
        else:
            calls.append(call.model_dump())
    calls.sort(key=lambda c: c["as_of"])
    return calls, bad


def closes_upto(closes: Dict[str, pd.Series], as_of: str) -> Dict[str, pd.Series]:
    """The panel cut at ``as_of`` (inclusive) — completed sessions only."""
    cut = pd.Timestamp(str(as_of)[:10])
    return {s: v[v.index <= cut] for s, v in closes.items() if v is not None}
