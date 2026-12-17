"""T-292 — the analyst service: one governed, injection-hardened structured call.

Stage-0 is report-only. `run_daily_note` orchestrates:

  1. cost governor + kill switch check → refuse ⇒ NO call, a skip record;
  2. build the deterministic, secret-free input bundle (context_builder);
  3. ONE structured model call — NO tools, NO agent loop (the injection surface
     is minimized by construction); the raw response is always archived;
  4. independent local re-validation against note_schema → a bad field ⇒ NO note
     (raw kept for forensics), never a suspect note;
  5. semantic firewall on the validated note: every symbol referenced in an
     action must be on the caller's allowlist, else the ACTION is rejected and
     logged (the note survives; the attempt becomes signal);
  6. record spend; return the note (or a structured skip reason).

The live Anthropic call is injected as ``model_call`` (a callable) so the whole
service is unit-testable with zero network + zero key. Production passes a thin
adapter that reads ANTHROPIC_API_KEY from env/Secrets Manager and makes the
single Messages call with enforced JSON output + prompt caching. NO credentials
and NO account numbers ever enter the prompt (guaranteed by context_builder).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from intelligence.analyst.context_builder import (
    build_bundle, bundle_sha256, canonical_json, degraded_sections)
from intelligence.analyst.cost_governor import CostGovernor
from intelligence.analyst.note_schema import validate_note

# model_call(prompt_text, bundle_json, max_output_tokens)
#   -> {"text","model_id_served","usage","stop_reason"}   (stop_reason may be absent/None)
ModelCall = Callable[[str, str, int], Dict[str, Any]]


@dataclass
class AnalystResult:
    note: Optional[dict]            # the validated analyst_note/v1 dict, or None
    status: str                     # "ok" | "skipped:<reason>" | "invalid:<reason>"
    raw_path: Optional[str] = None  # where the raw response was archived
    firewall_rejections: Optional[List[dict]] = None


def _prompt_text(prompt_path: str) -> "tuple[str, str]":
    text = Path(prompt_path).read_text()
    return text, hashlib.sha256(text.encode("utf-8")).hexdigest()


def _strip_json_fence(text: str) -> str:
    """Tolerate a ```json … ``` markdown fence around the response. Models fence
    JSON routinely despite an explicit instruction not to; a fence is a FORMATTING
    artifact, not a content problem, so stripping it does NOT weaken the re-
    validation gate — the FULL note is still validated against note_schema after
    the parse. Only an outer fence is removed; anything else is left for json to
    reject (a genuinely malformed body still → invalid:not_json → NO note)."""
    s = text.strip()
    if s.startswith("```"):
        s = s[3:]
        if s[:4].lower() == "json":
            s = s[4:]
        if s.endswith("```"):
            s = s[:-3]
    return s.strip()


def _loads_lenient(text: str):
    """Locate + parse the JSON note object inside a model response. Models —
    especially tool-using ones — narrate PROSE before the JSON and append text
    AFTER it. So: strip an outer fence, skip any leading prose to the first
    ``{``, then ``raw_decode`` the first complete object and ignore the trailing
    remainder. The full note/report is still validated downstream, so this
    tolerance never weakens the gate (no ``{`` or a malformed body → raises →
    NO note/report). Shared by the analyst, the agentic analyst, and the
    watchdog (whose bare ``json.loads`` broke on a trailing sentence — T-312)."""
    import json as _json
    s = _strip_json_fence(text)
    i = s.find("{")
    if i > 0:
        s = s[i:]
    obj, _ = _json.JSONDecoder().raw_decode(s)
    return obj


def _unparseable_reason(text: Any, stop_reason: Any) -> str:
    """T-427 / T-429: THE ONE RULE that names WHY a model reply did not parse —
    ``"truncated"`` or ``"not_json"``. Call it ONLY after the parse has failed: it is
    a diagnosis of a parse failure, never a reason to void a reply that parsed (a
    complete reply can end exactly at ``max_tokens`` and be whole).

    A reply cut off at the output cap and a malformed one need opposite fixes (more
    budget vs. a prompt/schema problem); both used to read ``not_json``. Truncated =
    the provider says it stopped at ``max_tokens`` OR the text opens more ``{`` than
    it closes — the agentic arm's T-360 rule. Every model caller that labels a parse
    failure calls this (directly or through ``_unparseable_status``): the constrained
    and agentic analysts, the watchdog, the event interpreter, the thesis scan and the
    seed thesis. The parity lock is tests/test_t429_truncation_label_all_callers.py.
    Either label voids the reply; only the label differs."""
    # Known mislabels, shared by every caller. The reply is voided in every case; only
    # the LABEL is imprecise:
    #   * a complete but malformed reply with a `{` inside a string reads truncated;
    #   * a fenced reply that stopped short on its own (stop_reason end_turn) with
    #     an unclosed `{` reads truncated;
    #   * a reply cut inside a string that holds a `}` can balance the braces, so
    #     without a stop_reason (an API body that omits it, a test fake) it reads
    #     not_json; with stop_reason "max_tokens" it reads truncated;
    #   * a reply that opens with a complete `{}` (prose or a preamble object) and is
    #     then cut off PARSES under the lenient parser (it takes the first object), so
    #     it fails later, at validation, and never reaches this rule.
    # Callers name their own parser's extra cases beside their call.
    # Only the exact stop_reason "max_tokens" counts. A None text is "" here; any
    # other non-str is read as its str() — the rule never raises.
    t = "" if text is None else str(text)
    truncated = (t.count("{") > t.count("}")) or str(stop_reason or "") == "max_tokens"
    return "truncated" if truncated else "not_json"


# T-429 review: the label a caller falls back to if naming the parse failure itself
# raises. The rule above is written never to raise; this is the belt to its braces.
UNPARSEABLE_LABEL_ERROR = "label_error"


def _unparseable_status(text: Any, stop_reason: Any) -> str:
    """T-427: the status form of ``_unparseable_reason`` — ``invalid:truncated`` or
    ``invalid:not_json``. Either label voids the note (or report, or call).

    T-429 review: GUARDED. It runs after the call was paid for and the spend recorded,
    so a raise here must not escape and skip whatever the caller writes next; it reads
    ``invalid:label_error`` instead, and the reply is voided all the same."""
    try:
        return "invalid:" + _unparseable_reason(text, stop_reason)
    except Exception:   # noqa: BLE001 — a label must never cost the caller its next write
        return "invalid:" + UNPARSEABLE_LABEL_ERROR


def _arm_output_cap(governor_cap: int, arm_cap: Optional[int]) -> int:
    """T-360 / T-430: the output cap an analyst arm HANDS its model call — its own cap,
    or the governor's.

    Each arm (constrained and agentic) may carry its own cap (`tiers.daily_constrained` /
    `tiers.daily_agentic` in config/llm_settings.json), set equal since T-430 so output
    budget is not a difference between the A/B arms. The arm's cap may only RAISE the
    governor's per-call cap, never lower it: the governor's cap is a cost control and an
    arm's cap is a truncation fix. None or 0 means the arm has no cap of its own and hands
    over the governor's. Both arms call this ONE rule, and each records the result in its
    raw reply file (``max_output_tokens``). That is the value handed to the model call; the
    live adapter puts it on the wire as ``max_tokens`` unless it is 0, which the adapter
    replaces with ``tiers.<tier>.max_output_tokens`` (anthropic_adapter.make_model_call /
    make_agentic_call)."""
    return max(int(governor_cap), int(arm_cap or 0)) or int(governor_cap)


def _filter_actions(raw_actions: List[dict], allowlist: set) -> "tuple[List[dict], List[dict]]":
    """The semantic firewall over shadow actions. Each action is validated
    INDEPENDENTLY so a single malformed/out-of-bounds/non-allowlisted action is
    DROPPED + logged (signal), never a reason to void an otherwise-good note —
    the same "attacks are signal, not crashes" philosophy the symbol allowlist
    always used, extended to all shape/bound violations. (A non-``shadow``
    account is the ONE security-critical case and is caught EARLIER, voiding the
    note.) Returns (kept, rejected)."""
    from intelligence.analyst.note_schema import validate_action
    kept, rejected = [], []
    for a in raw_actions:
        action, why = validate_action(a)
        if action is None:
            rejected.append({"reason": f"schema:{why}", "action": a})
            continue
        if action.symbol.upper() not in allowlist:
            rejected.append({"reason": "symbol_not_allowlisted", "action": a})
            continue
        kept.append(action.model_dump())
    return kept, rejected


def run_daily_note(as_of, *, portfolios, allowlist, prompt_path,
                   model_call: ModelCall, governor: CostGovernor,
                   model_id_requested: str, prompt_version: str,
                   projected_cost_usd: float, raw_dir: str,
                   watchlist=None, event_state=None, load_panel=None,
                   now_iso: str = "1970-01-01T00:00:00",
                   max_output_tokens: Optional[int] = None) -> AnalystResult:
    """``max_output_tokens`` (T-430): this arm's OWN output cap, as the agentic arm has had
    since T-360 — it may raise the governor's per-call cap, never lower it
    (``_arm_output_cap``); None hands the model call the governor's cap."""
    month = str(now_iso)[:7]

    # 1. governor / kill switch — fail-closed, no call on refusal
    decision = governor.check(month, projected_cost_usd)
    if not decision.allowed:
        return AnalystResult(None, f"skipped:{decision.reason}")

    # 2. deterministic, secret-free bundle + the shared question anchor (T-325).
    # The agentic analyst injects the SAME anchor — identical questions, so the
    # A/B pairs like-for-like (the constrained analyst is instructed to answer the
    # anchor in daily/v2). Same function + same as_of ⇒ byte-identical anchor.
    from intelligence.analyst.question_anchor import anchor_questions
    bundle = build_bundle(as_of, portfolios=portfolios, watchlist=watchlist,
                          event_state=event_state, load_panel=load_panel)
    bundle["anchor_questions"] = anchor_questions(bundle["as_of"])
    bundle_json = canonical_json(bundle)
    prompt, prompt_sha = _prompt_text(prompt_path)

    # 3. ONE structured call (no tools, no loop); raw always archived
    cap = _arm_output_cap(decision.max_output_tokens, max_output_tokens)
    try:
        resp = model_call(prompt, bundle_json, cap)
    except Exception as e:   # noqa: BLE001
        return AnalystResult(None, f"skipped:model_call_error:{type(e).__name__}")

    Path(raw_dir).mkdir(parents=True, exist_ok=True)
    raw_path = str(Path(raw_dir) / f"raw_{bundle['as_of']}.json")
    Path(raw_path).write_text(json.dumps(
        {"as_of": bundle["as_of"], "response": resp.get("text", ""),
         "model_id_served": resp.get("model_id_served"),
         # T-427: the API's own stop verdict — "max_tokens" makes a cut-off
         # reply diagnosable from the archive at a glance
         "stop_reason": resp.get("stop_reason"),
         # T-430: the output cap HANDED to the model call (the adapter sends it
         # as max_tokens unless it is 0; see _arm_output_cap) — read beside
         # stop_reason, it says which cap a "max_tokens" stop hit
         "max_output_tokens": cap,
         "input_bundle_version": bundle.get("bundle_version"),
         "input_sections_degraded": degraded_sections(bundle),
         "input_bundle_sha256": bundle_sha256(bundle)}, default=str))

    # record spend regardless of validity (the call happened)
    usage = resp.get("usage", {}) or {}
    governor.record_spend(now_iso, float(usage.get("cost_usd", 0.0) or 0.0))

    # 4. parse + independent local re-validation → bad ⇒ NO note
    try:
        payload = _loads_lenient(resp.get("text", ""))
    except Exception:
        # T-427: `invalid:truncated` or `invalid:not_json` — NO note either way
        return AnalystResult(
            None, _unparseable_status(resp.get("text", ""), resp.get("stop_reason")),
            raw_path=raw_path)

    # Security gate BEFORE body validation: a hypothetical_action targeting a
    # REAL account (account != "shadow") is the one action-level violation that
    # is a hard fail — a real-account request is exactly the injection class the
    # gate exists to catch, so it VOIDS the note (loud fail-closed). Benign
    # shape/bound issues on SHADOW actions are handled later by _filter_actions
    # (drop + log, keep note). Strip actions from the body either way so a
    # malformed shadow action can't void the note during body validation.
    raw_actions = payload.pop("hypothetical_actions", []) or []
    if not isinstance(raw_actions, list):
        return AnalystResult(None, "invalid:hypothetical_actions_not_a_list",
                             raw_path=raw_path)
    for a in raw_actions:
        if isinstance(a, dict) and str(a.get("account", "shadow")) != "shadow":
            return AnalystResult(None, "invalid:non_shadow_account", raw_path=raw_path)
    payload["hypothetical_actions"] = []

    payload.setdefault("as_of", bundle["as_of"])
    payload["provenance"] = {
        "model_id_requested": model_id_requested,
        "model_id_served": str(resp.get("model_id_served", model_id_requested)),
        "prompt_version": prompt_version,
        "prompt_sha256": prompt_sha,
        "input_bundle_sha256": bundle_sha256(bundle),
    }
    payload["usage"] = {
        "input_tokens": int(usage.get("input_tokens", 0) or 0),
        "output_tokens": int(usage.get("output_tokens", 0) or 0),
        "cost_usd": float(usage.get("cost_usd", 0.0) or 0.0),
    }
    note, err = validate_note(payload)
    if note is None:
        return AnalystResult(None, f"invalid:{err}", raw_path=raw_path)

    # 5. semantic firewall — validate the stripped shadow actions per-item,
    # dropping (and logging) any malformed/out-of-bounds/non-allowlisted one;
    # the note survives regardless (attacks are signal, not crashes).
    note_dict = note.model_dump()
    kept, rejected = _filter_actions(raw_actions, {s.upper() for s in allowlist})
    note_dict["hypothetical_actions"] = kept
    return AnalystResult(note_dict, "ok", raw_path=raw_path,
                         firewall_rejections=rejected or None)
