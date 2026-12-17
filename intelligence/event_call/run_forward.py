"""T-304b — the today-forward runner. Opens + accrues the event-interpreter's forward record.

Gets today's NEW documents (allowlisted 8-K items + special-sit deltas), fetches 8-K bodies from EDGAR
(special-sit deltas are already text-bearing), and fires ONE `run_event_call` per document via the injected
model adapter, appending each to `data/intel/event_calls.jsonl`.

`[NN-AI-GATE]` — the load-bearing guard: FORWARD-ONLY. `run_forward` REFUSES to run for an `as_of` more than
`max_lag_days` before `today` — a hard stop against ever firing a model call on a historical document
(memorization look-ahead). There is no backfill path, by construction.

The model adapter is E's shared seam (the injected `ModelCall`). This runner accepts it as a parameter; it
does not construct one. `pulse_step` is the fail-OPEN daily entrypoint (interpreter failure never fails the
pulse) — if no adapter is supplied it returns `degraded`, never raises.
"""
from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set

from intelligence.analyst.cost_governor import CostGovernor
from intelligence.event_call.eightk_body import (DOC_EMPTY, DOC_READ, EX_FAILED, EX_NONE,
                                                 EX_PARTIAL, EX_READ, EX_TIMED_OUT, ExhibitRead,
                                                 fetch_8k_exhibits, fetch_8k_text)
from intelligence.event_call.eightk_feed import (PANEL_8K, EventDocument, delisted_by,
                                                 load_delistings, new_documents, panel_status)
from intelligence.event_call.event_schema import rejection_code
from intelligence.event_call.event_service import (EVENT_CALLS_LEDGER, ModelCall,
                                                  input_version_for, load_seen,
                                                  reads_exhibits, run_event_call)

DEFAULT_MAX_LAG_DAYS = 3          # as_of must be within this many days of `today` — no historical firing


@dataclass
class ForwardRunResult:
    as_of: str
    n_documents: int = 0
    n_ok: int = 0
    n_skipped: int = 0
    n_invalid: int = 0
    n_no_body: int = 0
    degraded: bool = False
    reason: Optional[str] = None
    statuses: List[str] = field(default_factory=list)
    # T-412: what the 8-K feed looked like at read time (None = no panel_path given),
    # how many documents reached a model call, and how many the run budget deferred.
    feed: Optional[Dict[str, Any]] = None
    n_called: int = 0
    n_deferred: int = 0
    # T-419: WHY the invalid and skipped ones were — counts by cause (``reason_counts``).
    invalid_reasons: Dict[str, int] = field(default_factory=dict)
    skipped_reasons: Dict[str, int] = field(default_factory=dict)
    # T-422: what the run's prompt version is handed, and — when that includes the EX-99
    # exhibits — what reading them came to, per document whose exhibits were looked for:
    # read, the filing has none, or could not be read (failed or partial; by cause).
    input_version: Optional[str] = None
    reads_exhibits: bool = False
    n_exhibits_read: int = 0
    n_exhibits_none: int = 0
    n_exhibits_partial: int = 0          # some exhibits read, some not (review 2026-12-01)
    n_exhibits_failed: int = 0           # none could be read
    n_exhibits_empty: int = 0            # read, but >= 1 exhibit is images only (no text)
    exhibit_failed_reasons: Dict[str, int] = field(default_factory=dict)
    # the first few incomplete reads, each saying which exhibits were read and which not
    exhibit_incomplete: List[Dict[str, Any]] = field(default_factory=list)
    # T-436: documents NOT called because the issuer's own 8-K says its shares are gone, and
    # that filing, with how many documents it held back. Not a refusal, not a failure.
    n_issuer_delisted: int = 0
    issuer_delisted: Dict[str, int] = field(default_factory=dict)


REASONS_SHOWN = 5        # causes named in a day's line; the rest are summed as "(other)"


def _cause(status: str) -> str:
    """One per-document status → a short, countable cause.
    "invalid:1 validation error for EventCall [predictions.1: Value error,
    band_statement_one_sided_resolver: …]" → "band_statement_one_sided_resolver";
    "invalid:error:ValueError:<document>" → "error:ValueError";
    "skipped:budget_breach(spent=…)" → "budget_breach"."""
    kind, _, why = status.partition(":")
    if kind == "invalid" and why.startswith("error:"):
        return ":".join(why.split(":")[:2])
    if kind == "invalid":
        return rejection_code(why)
    return why.split("(", 1)[0].strip() or "unknown"


def reason_counts(statuses: List[str], kind: str) -> Dict[str, int]:
    """How many ``kind`` ("invalid" | "skipped") statuses there were, by cause: largest
    first, the top ``REASONS_SHOWN`` named and any others summed under "(other)".

    T-419: the run reported "invalid 55" for a week and the only way to learn why was to
    fetch the raw archive and replay it. The cause was computed per document all along
    (``ForwardRunResult.statuses``) and dropped before the daily line."""
    counts: Dict[str, int] = {}
    for s in statuses:
        if s.startswith(kind + ":"):
            counts[_cause(s)] = counts.get(_cause(s), 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    out = dict(ranked[:REASONS_SHOWN])
    if len(ranked) > REASONS_SHOWN:
        out["(other)"] = sum(n for _, n in ranked[REASONS_SHOWN:])
    return out


# T-331 item 6 — a body must be NON-TRIVIAL to justify a paid model call. Today
# `terms` serialized as the literal "{}" (or "null"/"[]"/whitespace) is a TRUTHY
# string, so an empty-terms doc would fire a call and burn budget on nothing. The
# durable seen-ledger already prevents replay; this closes the once-each waste.
_TRIVIAL_BODIES = {"", "{}", "[]", "null", "none", "{ }", "[ ]"}
MIN_BODY_CHARS = 40


def _is_nontrivial(text: Optional[str]) -> bool:
    t = (text or "").strip()
    return bool(t) and t.lower() not in _TRIVIAL_BODIES and len(t) >= MIN_BODY_CHARS


def _attach_body(doc: EventDocument, fetch=fetch_8k_text,
                 cache: Optional[Dict[str, Optional[str]]] = None) -> bool:
    """Fetch + attach the primary-document text. True only if a NON-TRIVIAL body is
    present (T-331 item 6) — an empty/placeholder body must never fire a paid call.

    T-412: ``cache`` (per run, keyed by accession) — one 8-K carries several allowlisted
    items, and each item is its own document, so without it the same filing body was
    fetched once per item. The forward panel's ``primary_document`` skips the
    submissions lookup."""
    if _is_nontrivial(doc.text):
        return True
    if doc.source != "8k":
        return False
    meta = doc.meta or {}
    cik, acc = meta.get("cik"), meta.get("accession")
    if cache is not None and acc in cache:
        text = cache[acc]
    else:
        pdoc = meta.get("primary_document")
        text = fetch(cik, acc, **({"primary_document": pdoc} if pdoc else {}))
        if cache is not None:
            cache[acc] = text
    if _is_nontrivial(text):
        doc.text = text
        return True
    return False


def _attach_exhibits(doc: EventDocument, fetch=fetch_8k_exhibits,
                     cache: Optional[Dict[str, ExhibitRead]] = None,
                     deadline: Optional[float] = None) -> ExhibitRead:
    """T-422 — read and attach the filing's EX-99 exhibits; returns what that came to.

    Always attaches an outcome, a failure included: a failed read is an ``ExhibitRead`` that
    says so (it reaches the bundle, the row and the run's counts), never a missing one that
    would read as "no press release". ``cache`` is per run, keyed by accession — the items of
    one filing share its exhibits, which are fetched once. ``deadline`` is the run's time
    budget as a ``time.monotonic()`` reading; a read it cuts short (``EX_TIMED_OUT``) is not
    cached and not attached — the runner defers the document."""
    meta = doc.meta or {}
    cik, acc = meta.get("cik"), meta.get("accession")
    if cache is not None and acc in cache:
        ex = cache[acc]
    else:
        try:
            ex = fetch(cik, acc, primary_document=meta.get("primary_document"),
                       deadline=deadline)
        except Exception as e:   # noqa: BLE001 — an injected fetch that raises is a failure
            ex = ExhibitRead(EX_FAILED, f"error: {type(e).__name__}")
        if not isinstance(ex, ExhibitRead):
            ex = ExhibitRead(EX_FAILED, "error: the exhibit fetch returned no outcome")
        if ex.status == EX_TIMED_OUT:
            return ex
        if cache is not None and acc:
            cache[acc] = ex
    doc.exhibits = ex
    return ex


def _incomplete(doc: EventDocument, ex: ExhibitRead) -> Dict[str, Any]:
    """One incomplete read, for the register: which exhibits were read and which were not."""
    return {"document_ref": doc.document_ref, "status": ex.status,
            "read": [d.ref for d in ex.documents if d.status == DOC_READ],
            "not_read": [f"{d.ref} ({d.status})" for d in ex.documents if d.status != DOC_READ]
            or [ex.reason_code()]}


EXHIBIT_INCOMPLETE_SHOWN = 5


def prompt_header_problem(prompt_path: str, prompt_version: str) -> Optional[str]:
    """None when the prompt file's first line IS ``prompt_version``; else why not.

    Review 2026-12-01: a half-revert — ``prompt_version`` "event_interpreter/v3" with the v2
    text — ran ok and labelled every row v3 (the input follows the version, the model read
    the other text). The file names its own version on line 1; a call is made only when that
    name and the label agree."""
    try:
        head = Path(prompt_path).read_text().splitlines()[:1]
    except Exception as exc:   # noqa: BLE001 — an unreadable prompt is a refusal, not a raise
        return f"prompt_unreadable: {type(exc).__name__}"
    if not head or head[0].strip() != str(prompt_version):
        return (f"prompt_version_mismatch: {prompt_path} says "
                f"{(head[0].strip() if head else '')!r}, the call is labelled {prompt_version!r}")
    return None


def _within_date_floor(doc: EventDocument, floor: Optional[str]) -> bool:
    """T-331 item 6 — file_date LOWER BOUND: a document older than the floor is stale
    context, not news; skip it rather than pay to interpret it. A doc with no parseable
    file_date is KEPT (fail-open on the filter; the seen-ledger still bounds it)."""
    if not floor:
        return True
    # file_date is a TOP-LEVEL EventDocument field (meta is a fallback only)
    fd = str(getattr(doc, "file_date", "") or (doc.meta or {}).get("file_date") or "")[:10]
    if not fd:
        return True
    try:
        return _dt.date.fromisoformat(fd) >= _dt.date.fromisoformat(floor)
    except Exception:
        return True


# A session this far back is not "the one before a long weekend" — a price series that
# stopped must not widen the window without limit.
MAX_SESSION_REACH_DAYS = 7


def _date_floor(aod: _dt.date, max_lag_days: int, prev_session: Optional[str]) -> str:
    """The oldest filing date this run may read (see ``run_forward`` on prev_session)."""
    floor = aod - _dt.timedelta(days=max_lag_days)
    try:
        prev = _dt.date.fromisoformat(str(prev_session)[:10]) if prev_session else None
    except ValueError:
        prev = None
    if prev is not None and aod - _dt.timedelta(days=MAX_SESSION_REACH_DAYS) <= prev < floor:
        floor = prev
    return floor.isoformat()


def run_forward(as_of, *, model_call: ModelCall, governor: CostGovernor,
                prompt_path: str, model_id_requested: str, prompt_version: str,
                projected_cost_usd: float, raw_dir: str,
                universe: Optional[Set[str]] = None, since: Optional[str] = None,
                ledger_path=EVENT_CALLS_LEDGER, now_iso: Optional[str] = None,
                today: Optional[_dt.date] = None, max_lag_days: int = DEFAULT_MAX_LAG_DAYS,
                body_fetch=fetch_8k_text, panel_path: Optional[Path] = None,
                max_documents: Optional[int] = None,
                time_budget_s: Optional[float] = None,
                prev_session: Optional[str] = None,
                exhibit_fetch=fetch_8k_exhibits) -> ForwardRunResult:
    """Fire one event call per NEW document dated on/around `as_of`. Forward-only (hard PIT guard).

    T-412 — ``panel_path`` names the 8-K panel this run reads (the daily pulse passes the
    FORWARD panel under its root). When it is given, a panel that is absent, unreadable,
    empty or stale makes the result ``degraded`` with that reason: "0 documents" from a
    panel that is not there is not a quiet day. Without it the research panel is read as
    before. ``since`` now defaults to the same forward window as the date floor
    (``as_of − max_lag_days``): a filing dated yesterday arrives in this morning's feed, so
    the old same-day default could never match a forward-fetched document.
    ``max_documents`` / ``time_budget_s`` bound one run (each call can take a minute; the
    pulse runs before the durable push); deferred documents stay unseen and are retried
    on the next run inside the window.
    ``prev_session`` is the date of the last completed market session (the driver's own
    price series): the window reaches back to it, because the filings of the session
    before a long weekend first appear in this run. Three calendar days alone dropped a
    Friday's filings on the Tuesday after a Monday holiday, and a Thursday's on the Monday
    after Good Friday or Christmas. It widens only which documents are read; the
    forward-only guard on ``as_of`` below is unchanged.
    T-422 — when ``prompt_version``'s input version reads the EX-99 exhibits
    (``event_service.reads_exhibits``), each 8-K document with a body also gets its filing's
    exhibits (``exhibit_fetch``, once per accession); the outcome is counted, and a document
    whose exhibits could not be read is still called — on what was read, flagged on its row.

    T-436 — a document whose issuer's own 8-K says its shares are gone (``delisted_by``, on
    or before ``as_of``, same CIK) is NOT called. Every event call must carry a forecast on
    the issuer's price (the schema's ``predictions``, at least one), and on 2026-12-03 the
    desk made them for Bio-Techne and AES the day after both reported their takeovers
    complete: nothing can ever settle those. A call with no forecast would need a new prompt
    and a new schema, so the document is skipped, before any fetch or spend, and the day's
    register names the filing and the count (``n_issuer_delisted`` / ``issuer_delisted``).
    It is re-counted on each run while the filing is inside the window, and never enters the
    ledger: there is no call to record.

    NO NEW PROMPT OR INPUT VERSION, AND NO COHORT BOUNDARY. The desk's scored record is the
    same with or without these calls: a return or drawdown window opens on ``as_of`` or
    later and a price level is judged on closes after it, so once the shares are gone none
    of them can be scored. One reader does see a difference: the agentic analyst's
    ``query_events`` lists every call, so it stops listing calls on companies that no longer
    trade (14 of the 137 rows written by 2026-12-15). Its channel, its tools and what each
    row says are unchanged, which is what config/information_cohorts.json labels."""
    import time as _time
    t0 = _time.monotonic()
    as_of_s = _dt.date.fromisoformat(str(as_of)[:10]).isoformat()
    today = today or _dt.date.today()
    aod = _dt.date.fromisoformat(as_of_s)
    # HARD forward-only guard: refuse any historical run (would be a memorization-look-ahead model call).
    if aod > today or (today - aod).days > max_lag_days:
        return ForwardRunResult(as_of_s, degraded=True,
                                reason=f"refused:not_forward (as_of {as_of_s} vs today {today}, max_lag {max_lag_days}d)")
    # Review 2026-12-01: the prompt file must name the version the rows will be labelled with
    # (and so the input the documents are handed); a half-revert is refused before any fetch.
    header = prompt_header_problem(prompt_path, prompt_version)
    if header:
        return ForwardRunResult(as_of_s, degraded=True, reason=f"refused:{header}",
                                input_version=input_version_for(prompt_version),
                                reads_exhibits=reads_exhibits(prompt_version))
    now_iso = now_iso or f"{as_of_s}T21:00:00"
    deadline = t0 + float(time_budget_s) if time_budget_s is not None else None
    # T-331 item 6: the file_date floor defaults to `as_of − max_lag_days` — the same
    # forward-only window the run itself is bounded by, so a stale document can't be
    # paid for even once.
    date_floor = _date_floor(aod, max_lag_days, prev_session)
    feed = panel_status(Path(panel_path), as_of_s) if panel_path is not None else None
    seen: Set[str] = load_seen(ledger_path)
    docs = new_documents(as_of_s, universe=universe, since=since or date_floor, seen=seen,
                         panel_path=Path(panel_path) if panel_path is not None else None)
    res = ForwardRunResult(as_of_s, n_documents=len(docs), feed=feed,
                           input_version=input_version_for(prompt_version),
                           reads_exhibits=reads_exhibits(prompt_version))
    if feed is not None and not feed["ok"]:
        res.degraded, res.reason = True, feed["reason"]
    docs = _without_delisted_issuers(docs, as_of_s, res,
                                     Path(panel_path) if panel_path is not None else PANEL_8K)
    bodies: Dict[str, Optional[str]] = {}
    exhibits: Dict[str, ExhibitRead] = {}
    exhibit_causes: List[str] = []
    for i, doc in enumerate(docs):
        if ((max_documents is not None and res.n_called >= max_documents)
                or (time_budget_s is not None and _time.monotonic() - t0 > time_budget_s)):
            res.n_deferred = len(docs) - i
            res.statuses.append(f"deferred:{res.n_deferred} (run budget reached)")
            break                                # the rest retry on the next run
        if not _within_date_floor(doc, date_floor):
            res.statuses.append(f"stale_file_date:{doc.document_ref}")
            continue                             # older than the floor → no paid call
        # One bad document must not cost the rest of the batch (recorded as invalid).
        try:
            if not _attach_body(doc, fetch=body_fetch, cache=bodies):
                res.n_no_body += 1
                res.statuses.append(f"no_body:{doc.document_ref}")
                continue                         # no interpretable/NON-TRIVIAL body → no call
            if res.reads_exhibits and doc.source == "8k":
                ex = _attach_exhibits(doc, fetch=exhibit_fetch, cache=exhibits,
                                      deadline=deadline)
                if ex.status == EX_TIMED_OUT:
                    # Review 2026-12-01: the time budget ran out between exhibit fetches. Half
                    # a filing is not called: this document and the rest retry next run.
                    res.n_deferred = len(docs) - i
                    res.statuses.append(f"deferred:{res.n_deferred} (run time budget reached "
                                        f"while reading the exhibits of {doc.document_ref})")
                    break
                if ex.status == EX_READ:
                    res.n_exhibits_read += 1
                    res.n_exhibits_empty += any(d.status == DOC_EMPTY for d in ex.documents)
                elif ex.status == EX_NONE:
                    res.n_exhibits_none += 1
                else:                            # partial / failed / anything unrecognised
                    if ex.status == EX_PARTIAL:
                        res.n_exhibits_partial += 1
                    else:
                        res.n_exhibits_failed += 1
                    exhibit_causes.append(f"{ex.status}:{ex.reason_code()}")
                    if len(res.exhibit_incomplete) < EXHIBIT_INCOMPLETE_SHOWN:
                        res.exhibit_incomplete.append(_incomplete(doc, ex))
            r = run_event_call(doc, as_of=as_of_s, prompt_path=prompt_path,
                               model_call=model_call, governor=governor,
                               model_id_requested=model_id_requested,
                               prompt_version=prompt_version,
                               projected_cost_usd=projected_cost_usd,
                               raw_dir=raw_dir, ledger_path=ledger_path, now_iso=now_iso)
        except Exception as e:   # noqa: BLE001
            res.n_invalid += 1
            res.statuses.append(f"invalid:error:{type(e).__name__}:{doc.document_ref}")
            continue
        res.statuses.append(r.status)
        # a call the governor refused never reached the model (an adapter error did)
        if not r.status.startswith("skipped:") or r.status.startswith("skipped:model_call_error"):
            res.n_called += 1
        if r.status == "ok":
            res.n_ok += 1
        elif r.status.startswith("skipped:"):
            res.n_skipped += 1
        else:
            res.n_invalid += 1
        if r.status.startswith("skipped:") and "budget" in r.status:
            res.n_deferred = len(docs) - i - 1   # governor exhausted → stop the batch; the
            break                                # rest were not looked at, and say so
    res.invalid_reasons = reason_counts(res.statuses, "invalid")
    res.skipped_reasons = reason_counts(res.statuses, "skipped")
    res.exhibit_failed_reasons = _exhibit_reason_counts(exhibit_causes)
    return res


def _without_delisted_issuers(docs: List[EventDocument], as_of: str, res: ForwardRunResult,
                              panel_path: Path) -> List[EventDocument]:
    """``docs`` less those whose issuer's shares are gone; each one held back is counted on
    ``res`` and named in its statuses (T-436, see ``run_forward``)."""
    delistings = load_delistings(panel_path)
    kept: List[EventDocument] = []
    for doc in docs:
        gone = delisted_by(delistings, doc.symbol, as_of, cik=(doc.meta or {}).get("cik"))
        if gone is None:
            kept.append(doc)
            continue
        res.n_issuer_delisted += 1
        res.issuer_delisted[str(gone)] = res.issuer_delisted.get(str(gone), 0) + 1
        res.statuses.append(f"issuer_delisted:{doc.document_ref} ({gone})")
    return kept


def _exhibit_reason_counts(causes: List[str]) -> Dict[str, int]:
    """"failed:index_fetch_failed" ×2 → {"index_fetch_failed (failed)": 2}, ranked and
    capped like ``reason_counts``."""
    counts: Dict[str, int] = {}
    for c in causes:
        status, _, code = c.partition(":")
        key = f"{code or 'unknown'} ({status})"
        counts[key] = counts.get(key, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    out = dict(ranked[:REASONS_SHOWN])
    if len(ranked) > REASONS_SHOWN:
        out["(other)"] = sum(n for _, n in ranked[REASONS_SHOWN:])
    return out


def pulse_step(as_of, *, model_call: Optional[ModelCall], governor: CostGovernor,
               prompt_path: str, model_id_requested: str, prompt_version: str,
               projected_cost_usd: float, raw_dir: str, **kw) -> Dict[str, Any]:
    """Fail-OPEN daily pulse entrypoint (interpreter failure NEVER fails the pulse). Report-only.

    The pulse supplies E's shared model adapter as `model_call`. If it is None (adapter not yet wired),
    this returns a degraded flag and fires NO call — the record simply does not open that day.
    T-412: the 8-K feed's state rides along as ``feed`` either way (when ``panel_path`` is
    passed), so a day with no adapter still says whether the documents were there."""
    def _feed() -> Dict[str, Any]:
        if kw.get("panel_path") is None:
            return {}
        try:
            return {"feed": panel_status(Path(kw["panel_path"]), as_of)}
        except Exception as e:   # noqa: BLE001
            return {"feed": {"ok": False, "reason": f"status_error:{type(e).__name__}"}}

    if model_call is None:
        return {"status": "degraded", "reason": "no_model_adapter", "n_ok": 0, **_feed()}
    try:
        r = run_forward(as_of, model_call=model_call, governor=governor, prompt_path=prompt_path,
                        model_id_requested=model_id_requested, prompt_version=prompt_version,
                        projected_cost_usd=projected_cost_usd, raw_dir=raw_dir, **kw)
        out = {"status": "degraded" if r.degraded else "ok", "reason": r.reason,
               "n_documents": r.n_documents, "n_ok": r.n_ok, "n_skipped": r.n_skipped,
               "n_invalid": r.n_invalid, "n_no_body": r.n_no_body,
               # T-419: a count of refusals explains nothing; these say why
               "invalid_reasons": r.invalid_reasons, "skipped_reasons": r.skipped_reasons,
               "input_version": r.input_version,
               # T-436: documents not called because the issuer's shares are gone, and the
               # filing that says so
               "n_issuer_delisted": r.n_issuer_delisted, "issuer_delisted": r.issuer_delisted}
        if r.reads_exhibits:
            # T-422: what reading the press-release exhibits came to, by document
            out.update(n_exhibits_read=r.n_exhibits_read, n_exhibits_none=r.n_exhibits_none,
                       n_exhibits_partial=r.n_exhibits_partial,
                       n_exhibits_failed=r.n_exhibits_failed,
                       n_exhibits_empty=r.n_exhibits_empty,
                       exhibit_failed_reasons=r.exhibit_failed_reasons,
                       exhibit_incomplete=r.exhibit_incomplete)
        if r.feed is not None:
            out.update(feed=r.feed, n_called=r.n_called, n_deferred=r.n_deferred)
        return out
    except Exception as e:   # noqa: BLE001 — never fail the pulse
        return {"status": "degraded", "reason": f"error:{type(e).__name__}", "n_ok": 0, **_feed()}
