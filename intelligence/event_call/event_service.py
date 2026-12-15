"""T-304 — the event-interpreter service. ONE structured model call per NEW document.

Clones the ordered seam of `analyst_service.run_daily_note`, scoped to a single document:
    governor.check → build per-document bundle → ONE model_call (no tools/loop) → archive raw →
    governor.record_spend → strict parse (bare JSON, or one fenced object) + validate_event_call →
    append to the forward ledger.

The ledger record is written in the shape A's `eval_harness.run()` consumes (a `note`-like dict
with `note_id`, `note_date`, `model_id`, `prompt_version`, and a `predictions:[...]` array whose
each element carries a `resolver`), so A's harness scores event calls as it scores notes. Since
event_call/v2 (T-419) a resolver may use the four resolver/v2 relative_return ops, which the harness
resolves from the same price series, and each ledger prediction carries the rendered `claim`.

FORWARD-ONLY, machine-scoreable, `[NN-AI-GATE]`. Live model calls await the shared adapter; this
runs today against the injected `ModelCall` seam (tests pass a closure).
"""
from __future__ import annotations

import hashlib
import json
import pathlib
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Set

from intelligence.analyst.analyst_service import _strip_json_fence, _unparseable_status
from intelligence.analyst.cost_governor import CostGovernor
from intelligence.analyst.eval_harness import render_claim
from intelligence.event_call import eightk_body
from intelligence.event_call.eightk_feed import EventDocument
from intelligence.event_call.event_schema import sha256_text, validate_event_call

# The model-adapter seam — identical to analyst_service.ModelCall (one source of truth):
#   model_call(prompt_text, bundle_json, max_output_tokens)
#     -> {"text","model_id_served","usage","stop_reason"}   (stop_reason may be absent/None)
ModelCall = Callable[[str, str, int], Dict[str, Any]]

ROOT = pathlib.Path(__file__).resolve().parents[2]
EVENT_CALLS_LEDGER = ROOT / "data" / "intel" / "event_calls.jsonl"

# ---- T-422: the INPUT is versioned with the prompt ------------------------------------------
# What a prompt version is handed. A prompt that describes the press-release exhibits must be
# handed them, and one that does not must not be — so the input is not a separate switch that
# could disagree with the prompt: it is a function of the prompt version, and every ledger row
# carries it (``input_version``) beside ``prompt_version``.
#   8k_main/v1      the 8-K's primary document (the cover form), at most
#                   eightk_body._MAX_CHARS characters; a special-situations delta's terms.
#   8k_main+ex99/v1 the same, plus the filing's EX-99.* exhibits in filing order: at most
#                   EXHIBIT_MAX_DOCS documents and EXHIBIT_MAX_CHARS characters between them.
# Changing the selection rule or either cap is a NEW input version (and a new prompt version):
# tests/test_t422_event_exhibits.py pins the caps to this name.
INPUT_MAIN_ONLY = "8k_main/v1"
INPUT_MAIN_AND_EX99 = "8k_main+ex99/v1"
INPUT_VERSION_BY_PROMPT: Dict[str, str] = {
    "event_interpreter/v1": INPUT_MAIN_ONLY,
    "event_interpreter/v2": INPUT_MAIN_ONLY,
    "event_interpreter/v3": INPUT_MAIN_AND_EX99,
}
# The exhibit state of a row whose input version does not read exhibits — said as such, so it
# can never be read as "the filing had no press release" (that is eightk_body.EX_NONE).
EXHIBITS_NOT_READ = "not_read"
EXHIBITS_NOT_APPLICABLE = "not_applicable"     # not an 8-K (a special-situations delta)
EXHIBITS_NOT_ATTACHED = "exhibits_not_attached"


def input_version_for(prompt_version: str) -> str:
    """The input a prompt version is handed (an unknown version: the main document only)."""
    return INPUT_VERSION_BY_PROMPT.get(str(prompt_version), INPUT_MAIN_ONLY)


def reads_exhibits(prompt_version: str) -> bool:
    return input_version_for(prompt_version) == INPUT_MAIN_AND_EX99


def interpreted_text(doc: EventDocument) -> str:
    """Everything the model is handed to read, as one string: the main document, then each
    exhibit's text in filing order. What ``input_document_sha256`` hashes and what a
    ``price_above`` level is looked for in. With no exhibits attached it is the main
    document's text exactly, as before T-422. The parts are joined by blank lines and NO
    label: a label such as "EX-99.1" would put a number in the text the document never
    stated, and a level of 99.1 would then be found in it."""
    text = doc.text or ""
    if doc.exhibits is None:
        return text
    return "\n\n".join([text] + [e.text for e in doc.exhibits.documents if e.text])


def inputs_record(doc: EventDocument) -> Dict[str, Any]:
    """WHICH DOCUMENTS THIS ROW READ — refs, character counts, truncation, and the exhibit
    outcome — for the ledger (never shown to the model).

    The main document's ``truncated`` is True when its text reached the body cap
    (``eightk_body._MAX_CHARS``): the body fetch keeps the first that many characters and does
    not report the full length, so ``chars`` is then None (not measured)."""
    text = doc.text or ""
    is_8k = doc.source == "8k"
    at_cap = is_8k and len(text) >= eightk_body._MAX_CHARS
    main = {"ref": ((doc.meta or {}).get("primary_document") if is_8k else doc.document_ref),
            "role": "main" if is_8k else "terms", "type": "8-K" if is_8k else doc.source,
            "chars": None if at_cap else len(text), "chars_read": len(text),
            "truncated": bool(at_cap)}
    ex = doc.exhibits
    if ex is None:
        return {"documents": [main],
                "exhibits_status": EXHIBITS_NOT_READ if is_8k else EXHIBITS_NOT_APPLICABLE,
                "exhibits_reason": "", "exhibit_fetch_failed": False,
                "truncated": bool(at_cap), "chars_read": len(text)}
    return {"documents": [main] + [e.record() for e in ex.documents],
            "exhibits_status": ex.status, "exhibits_reason": ex.reason,
            "exhibit_fetch_failed": ex.fetch_failed,
            "truncated": bool(at_cap or ex.truncated), "chars_read": len(text) + ex.chars_read,
            "unofficial_copies_skipped": list(ex.copies)}


@dataclass
class EventCallResult:
    call: Optional[dict]                 # validated EventCall.model_dump(), or None
    status: str                          # "ok" | "skipped:<reason>" | "invalid:<reason>"
    document_ref: str = ""
    raw_path: Optional[str] = None
    ledger_record: Optional[dict] = None


def build_document_bundle(doc: EventDocument, *, as_of: str) -> dict:
    """Deterministic, secret-free serialization of the ONE document the model interprets.
    No account numbers, no portfolio, no credentials — a document interpreter needs none.

    T-422: when the filing's exhibits were read (``doc.exhibits``, attached only under an
    input version that reads them) the bundle also carries ``exhibits_status`` and each EX-99
    document — its text, whether it was cut, and what became of it — so the model can tell
    "this filing has no press release" from "the press release could not be retrieved".
    Without exhibits the bundle is exactly the pre-T-422 one, key for key."""
    bundle = {
        "as_of": as_of,
        "document_ref": doc.document_ref,
        "source": doc.source,
        "symbol": doc.symbol,
        "file_date": doc.file_date,
        "item_code": doc.item_code,
        "event_class_hint": doc.event_class_hint,
        "document_text": doc.text or "",
    }
    if doc.exhibits is not None:
        bundle["exhibits_status"] = doc.exhibits.status
        bundle["exhibits"] = [{"document": e.ref, "type": e.type, "description": e.description,
                               "status": e.status, "truncated": e.truncated, "text": e.text}
                              for e in doc.exhibits.documents]
    return bundle


def canonical_json(obj: dict) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _prompt_text(prompt_path: str) -> "tuple[str, str]":
    t = pathlib.Path(prompt_path).read_text()
    return t, _sha(t)


def _parse_reply(text: str) -> Any:
    """The JSON value of one model reply: bare, or inside exactly ONE complete markdown fence.

    T-419: the prompt says "no markdown fences", and every one of the first 109 live replies
    (2026-11-25 .. 11-30, claude-haiku-4-5) arrived as ```json … ``` anyway, so a bare
    ``json.loads`` kept none of them. A fence is formatting, not content: the object inside
    still passes ``validate_event_call`` in full or the call is discarded.

    The fence is removed by the analyst path's own helper (one definition), and nothing else
    is tolerated — this is NOT ``_loads_lenient``. Prose before or after the fence, a second
    fenced block, or a fence that is opened and never closed all raise here (→ ``not_json``,
    or ``truncated`` by the shared rule when the reply was cut off: T-429);
    a fence around anything but an object is caught by the caller (→ ``not_an_object``)."""
    s = (text or "").strip()
    if s.startswith("```") and not (len(s) >= 6 and s.endswith("```")):
        raise ValueError("a fence is opened and never closed")
    return json.loads(_strip_json_fence(s))


OVERRIDE_CODE = "reply_overrides_service_field"


def service_owned_fields(doc: EventDocument, as_of: str) -> Dict[str, Any]:
    """The five fields of an event call that say what was read and when. The service sets
    them from the document it handed the model and the date it was called on; a reply may
    repeat them, never change them."""
    return {"as_of": as_of, "source": doc.source, "document_ref": doc.document_ref,
            "symbol": doc.symbol, "file_date": doc.file_date}


def _to_ledger_record(call: dict, doc: EventDocument) -> dict:
    """Project a validated event call into A's eval_harness.run() note-shape (zero harness change):
    a `note_id`/`note_date`, `model_id`, `prompt_version`, and a `predictions` array of resolver
    predictions. The event-specific fields ride alongside for the per-event-type Brier breakdown.

    T-419: each prediction also carries ``claim`` — what its resolver scores, in words, rendered
    by the harness from the resolver alone. ``statement`` is the model's own sentence; ``claim``
    is what is scored. The model cannot supply it (the schema forbids the key).

    T-422: ``input_version`` (what the prompt version is handed; ``INPUT_VERSION_BY_PROMPT``)
    and ``event_call.inputs`` (which documents this row read: refs, character counts, the
    truncated flag, the exhibit outcome and ``exhibit_fetch_failed``). A row without them was
    written before T-422 and read the main document only."""
    return {
        "note_id": f"eventcall:{doc.document_ref}",
        "note_date": call["as_of"],
        "model_id": call["provenance"]["model_id_served"],
        "prompt_version": call["provenance"]["prompt_version"],
        "input_version": input_version_for(call["provenance"]["prompt_version"]),
        "predictions": [{**p, "claim": render_claim(p["resolver"], call["as_of"])}
                        for p in call["predictions"]],     # each resolver schema-gated
        # event-call context (for per-type scoring; ignored by the generic harness):
        "event_call": {
            "schema_version": call["schema_version"], "source": call["source"],
            "document_ref": call["document_ref"], "symbol": call["symbol"],
            "file_date": call["file_date"], "event_type": call["event_type"],
            "materiality": call["materiality"], "direction": call["direction"],
            "suspected_prompt_injection": call["suspected_prompt_injection"],
            "input_document_sha256": call["input_document_sha256"],
            "inputs": inputs_record(doc),
        },
    }


def run_event_call(doc: EventDocument, *, as_of: str, prompt_path: str,
                   model_call: ModelCall, governor: CostGovernor,
                   model_id_requested: str, prompt_version: str,
                   projected_cost_usd: float, raw_dir: str,
                   ledger_path: pathlib.Path = EVENT_CALLS_LEDGER,
                   now_iso: str = "1970-01-01T00:00:00") -> EventCallResult:
    """Interpret ONE document. Fail-closed on the governor; a bad response ⇒ NO call (raw archived)."""
    month = str(now_iso)[:7]

    # 0. T-422: the input must be the one the prompt version is handed. A prompt that
    # describes the exhibits, called on an 8-K whose exhibits were never looked for, would
    # write a row that reads as "exhibit-informed" and is not; the converse would put
    # exhibit text under a main-document-only prompt. Neither is called (no spend).
    if doc.exhibits is None and doc.source == "8k" and reads_exhibits(prompt_version):
        return EventCallResult(None, f"skipped:{EXHIBITS_NOT_ATTACHED}",
                               document_ref=doc.document_ref)
    if doc.exhibits is not None and not reads_exhibits(prompt_version):
        return EventCallResult(None, "skipped:exhibits_attached_to_a_main_only_prompt",
                               document_ref=doc.document_ref)
    # Review 2026-12-01: the prompt file names its own version on line 1. A label that is not
    # that name (prompt_version v3 with the v2 text) would put one text's replies under the
    # other's version — and the input follows the label. Refused before any spend.
    prompt, prompt_sha = _prompt_text(prompt_path)
    head = prompt.splitlines()[0].strip() if prompt.strip() else ""
    if head != str(prompt_version):
        return EventCallResult(None, "skipped:prompt_version_mismatch",
                               document_ref=doc.document_ref)

    # 1. governor / kill switch — fail-closed, no call on refusal
    decision = governor.check(month, projected_cost_usd)
    if not decision.allowed:
        return EventCallResult(None, f"skipped:{decision.reason}", document_ref=doc.document_ref)

    # 2. deterministic, secret-free per-document bundle
    bundle = build_document_bundle(doc, as_of=as_of)
    bundle_json = canonical_json(bundle)
    # T-422: the hash (and the price-level check below) cover everything the model was
    # handed to read; with no exhibits this is the main document's text, as before.
    read_text = interpreted_text(doc)
    doc_sha = sha256_text(read_text)
    bundle_sha = _sha(bundle_json)

    # 3. ONE structured call (no tools, no loop); raw always archived
    try:
        resp = model_call(prompt, bundle_json, decision.max_output_tokens)
    except Exception as e:   # noqa: BLE001
        return EventCallResult(None, f"skipped:model_call_error:{type(e).__name__}",
                               document_ref=doc.document_ref)

    # One append-only file a month, not one file a call: the directory is synced whole at
    # every container start, and a live feed makes ~25-30 calls a day.
    raw_file = pathlib.Path(raw_dir) / f"raw_event_calls_{str(as_of)[:7]}.jsonl"
    raw_file.parent.mkdir(parents=True, exist_ok=True)
    raw_path = str(raw_file)
    with raw_file.open("a") as fh:
        fh.write(json.dumps(
            {"document_ref": doc.document_ref, "as_of": as_of,
             "response": resp.get("text", ""), "model_id_served": resp.get("model_id_served"),
             # T-429: the API's own stop verdict ("max_tokens" = cut off at the cap),
             # additive, on the RAW row only. The ledger row (event_calls.jsonl) is
             # unchanged: a reply that fails to parse never reaches it, and a kept reply's
             # stop_reason is here, keyed by document_ref.
             "stop_reason": resp.get("stop_reason"),
             "input_bundle_sha256": bundle_sha}, default=str) + "\n")

    # record spend regardless of validity (the call happened)
    usage = resp.get("usage", {}) or {}
    governor.record_spend(now_iso, float(usage.get("cost_usd", 0.0) or 0.0))

    # 4. parse + independent local re-validation → bad ⇒ NO call
    try:
        payload = _parse_reply(resp.get("text", ""))
    except Exception:
        # T-429: `invalid:truncated` or `invalid:not_json` by the ONE shared rule
        # (analyst_service._unparseable_reason, whose known mislabels apply here too).
        # NO call either way; only the label names the cause. This site's parser is
        # STRICT, which adds its own imprecise cases:
        #   * a complete object followed by prose that opens an unclosed `{` reads
        #     truncated (it is malformed: prose after the object);
        #   * a complete object in a fence whose closing ``` the cap cut off reads
        #     truncated only on stop_reason "max_tokens" (braces balance) — with no
        #     stop_reason recorded it reads not_json.
        return EventCallResult(
            None, _unparseable_status(resp.get("text", ""), resp.get("stop_reason")),
            document_ref=doc.document_ref, raw_path=raw_path)
    if not isinstance(payload, dict):      # valid JSON, wrong shape — one bad reply, not a crash
        return EventCallResult(None, "invalid:not_an_object", document_ref=doc.document_ref,
                               raw_path=raw_path)

    # The service (not the model) owns provenance and the PIT document identity: which
    # document was read, whose it is, when it was filed and when the call was made.
    # T-419: these five were `payload.setdefault(...)`, so a reply that carried its own
    # value KEPT it. Its own as_of / file_date moved the dates the expiry and window rules
    # are checked against (a window that closed ten days before the call was accepted and
    # logged under the reply's date); its own symbol put the row under another company;
    # its own document_ref went into the idempotency set in place of the real one, so the
    # real document was called, paid for and recorded again on every run. They are now
    # ASSIGNED, and a reply that states a different value for any of them is refused by
    # name — a reply that contradicts what it was shown is not one to repair silently.
    owned = service_owned_fields(doc, as_of)
    clash = sorted(k for k, v in owned.items() if k in payload and payload[k] != v)
    if clash:
        return EventCallResult(None, f"invalid:{OVERRIDE_CODE}: {', '.join(clash)}",
                               document_ref=doc.document_ref, raw_path=raw_path)
    payload.update(owned)
    payload["input_document_sha256"] = doc_sha
    payload["provenance"] = {
        "model_id_requested": model_id_requested,
        "model_id_served": str(resp.get("model_id_served", model_id_requested)),
        "prompt_version": prompt_version, "prompt_sha256": prompt_sha,
        "input_bundle_sha256": bundle_sha,
    }
    payload["usage"] = {
        "input_tokens": int(usage.get("input_tokens", 0) or 0),
        "output_tokens": int(usage.get("output_tokens", 0) or 0),
        "cost_usd": float(usage.get("cost_usd", 0.0) or 0.0),
    }
    call, err = validate_event_call(payload, document_text=read_text)
    if call is None:
        return EventCallResult(None, f"invalid:{err}", document_ref=doc.document_ref, raw_path=raw_path)

    # 5. append to the forward ledger (A's harness consumes this), in A's note-shape
    record = _to_ledger_record(call.model_dump(), doc)
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    with ledger_path.open("a") as fh:
        fh.write(json.dumps(record, default=str) + "\n")
    return EventCallResult(call.model_dump(), "ok", document_ref=doc.document_ref,
                           raw_path=raw_path, ledger_record=record)


def load_seen(ledger_path: pathlib.Path = EVENT_CALLS_LEDGER) -> Set[str]:
    """The idempotency set: document_refs already called (one call per document, ever)."""
    seen: Set[str] = set()
    if not ledger_path.exists():
        return seen
    for line in ledger_path.read_text().splitlines():
        try:
            seen.add(json.loads(line)["event_call"]["document_ref"])
        except Exception:
            continue
    return seen
