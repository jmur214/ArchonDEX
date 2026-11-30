"""T-304 — the event-call schema (pydantic-validated, versioned). Now event_call/v2 (T-419).

One discrete document (an 8-K item, or a special-situations delta) → ONE typed,
machine-scoreable event call. Same discipline as `analyst_note/v1`: a model response
becomes an event call ONLY if it validates here in full; a single bad field ⇒ NO call
(raw archived for forensics), never a suspect record.

`Provenance` and `Usage` are reused verbatim from the analyst schema. The PREDICTION is
the event desk's own (`EventPrediction`), because its contract is deliberately tighter
than the analyst's:

    THE RESOLVER IS THE CLAIM. A prediction is scored by its resolver and by nothing
    else, so its statement must be that same claim in words — or the call is refused.

v1 reused the analyst `Prediction`, which checks only that the resolver is well-formed.
Replaying the first 109 live replies (2026-11-25 .. 11-30) through it, the 134
predictions it would have ACCEPTED include:
  * 33 that state a two-sided band ("within ±3 %") on a one-sided resolver — a stock
    that fell 20 % would have scored that claim TRUE;
  * 9 that say "underperforms by more than X" with the margin's sign reversed;
  * negations scored as their opposite ("will not outperform by more than 150 bps" on
    a resolver that scores outperforming by more than 150 bps);
  * 8 already expired on the day they were made.
The forward ledger was still empty when v2 replaced v1, so no record crosses the boundary.

HOW v2 MAKES THAT IMPOSSIBLE TO ACCEPT. A free sentence cannot be checked against a
resolver, so the statement is no longer free. Each resolver has ONE sentence shape
(`canonical_statement`, spelled out in the v2 prompt), and `prediction_problem` refuses a
statement that does not carry that shape's parts: every symbol, every date, the number,
the comparison words — and no negation, and no two-sided wording on a one-sided resolver.
A claim that "will not" happen is the same event at a low probability; a claim the three
resolvers cannot express is not made.

These are rules over text, so they prove less than they refuse: a statement can carry
every required part and still add a qualifier a rule cannot read. What is scored is
therefore also rendered from the resolver alone and stored beside the model's sentence
(`event_service._to_ledger_record`, `eval_harness.render_claim`).
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import re
from typing import List, Literal, Optional

from pydantic import (BaseModel, ConfigDict, Field, ValidationInfo, field_validator,
                      model_validator)

from intelligence.analyst.eval_harness import (RELATIVE_RETURN_BAND_OPS, is_real_number,
                                               is_resolvable_spec)
from intelligence.analyst.note_schema import Provenance, Usage, _describe_validation_error

SCHEMA_VERSION = "event_call/v2"

# ---- the CLOSED event taxonomy (the model MUST pick exactly one) --------------------
# Designed from the 8-K item semantics + the special-situations classes. `direction`
# carries the sign (e.g. guidance raise vs cut, dividend initiate vs suspend), so the
# taxonomy stays compact. `routine_non_material` is the honest-null; `other_material`
# is the escape hatch — BOTH still require ≥1 resolvable prediction (no dodging).
_8K_EVENT_TYPES = (
    "going_concern", "bankruptcy", "acquisition_target", "acquisition_acquirer",
    "divestiture_spinoff", "guidance_change", "earnings_result", "material_agreement",
    "debt_event", "impairment_restructuring", "management_change",
    "restatement_nonreliance", "delisting_deficiency", "capital_return",
    "legal_regulatory",
)
_SPECIAL_SIT_EVENT_TYPES = ("odd_lot_tender", "cef_action", "rights_going_private")
_META_EVENT_TYPES = ("routine_non_material", "other_material")
EVENT_TYPES = _8K_EVENT_TYPES + _SPECIAL_SIT_EVENT_TYPES + _META_EVENT_TYPES

_MATERIALITY_ROUTINE_MAX = 0.30      # a 'routine_non_material' call cannot claim high materiality
_SYM = r"^[A-Z][A-Z0-9.\-]{0,9}$"


def sha256_text(s: str) -> str:
    """SHA-256 of the single interpreted document (PIT provenance)."""
    return hashlib.sha256((s or "").encode("utf-8")).hexdigest()


# ---- the event desk's resolver vocabulary (stated word for word in the v2 prompt) ----
# Every type here is resolved from the daily closes the eval harness already fetches.
# `event_occurs` (Kalshi / the FOMC calendar) is the analysts' and is not an 8-K claim.
# Every field is REQUIRED: nothing about what is scored is left to a default.
EVENT_RESOLVER_FIELDS = {
    "relative_return": ("type", "symbol_a", "symbol_b", "start_date", "end_date", "op",
                        "margin_bps"),
    "price_above": ("type", "symbol", "level", "direction", "by_date", "mode"),
    "dd_exceeds": ("type", "symbol", "threshold_pct", "start_date", "end_date"),
}
_SYMBOL_KEYS = ("symbol", "symbol_a", "symbol_b")
_DATE_KEYS = ("start_date", "end_date", "by_date")

_ISO_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
# A negation reverses or blurs the comparison ("will not outperform by more than 150 bps"
# was scored as outperforming by more than 150 bps). No rule can read one reliably, so the
# statement may not contain one: the event that will not happen is the same event at a
# low probability.
_NEGATION = re.compile(r"\b(?:not|never|no|nor|neither|without|cannot)\b|n't\b|n’t\b", re.I)
# Two-sided wording: a symbol (±, +/-), "within <number><unit>", "between <number> and
# <number>", "<number>–<number> <unit>", or "range-bound". "within 5 trading days" is a
# time window, not a band — the number must carry a %, percent, bps or basis-points unit.
# (ISO dates are blanked first, so "between 2026-11-24 and 2026-12-08" is not a band.)
_NUM = r"\$?\d+(?:[.,]\d+)?"
_UNIT = r"(?:%|percent(?:age\s+points?)?|pp\b|bps?\b|basis\s+points?)"
_BAND_WORDING = re.compile(
    r"±|\+\s*/\s*[-−–]|\bplus\s+or\s+minus\b|\bplus/minus\b"
    rf"|\bwithin\s+(?:a\s+|an\s+)?(?:range\s+of\s+)?{_NUM}\s*{_UNIT}"
    rf"|\bbetween\s+[-+−]?{_NUM}\s*{_UNIT}?\s*(?:and|to)\s+[-+−]?{_NUM}"
    rf"|{_NUM}\s*{_UNIT}?\s*(?:–|—|-|\bto\b)\s*{_NUM}\s*{_UNIT}"
    r"|\brange[-\s]bound\b|\btrading\s+range\b|\beither\s+(?:direction|way)\b", re.I)
_VALUE = r"(?<![\w.,])\$?(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"   # 1,500 or 1500 or 20.50
_BPS = re.compile(_VALUE + r"\s*(?:bps?|basis\s+points?)\b", re.I)
_PCT = re.compile(_VALUE + r"\s*(?:%|percent\b)", re.I)
_ANY_NUMBER = re.compile(_VALUE)
_TOUCH_WORDING = re.compile(r"\bat\s+least\s+one\b|\bany\s+(?:close|day|session)\b|\btouch", re.I)
# The comparison words each relative_return op's sentence carries, and the words that
# belong to a different op (see `canonical_statement`).
_OP_WORDS = {
    "gt": ((r"\boutperform", r"\bmore\s+than\b"), (r"\bunderperform", r"\bat\s+least\b")),
    "gte": ((r"\boutperform", r"\bat\s+least\b"), (r"\bunderperform", r"\bmore\s+than\b")),
    "lt": ((r"\bunderperform", r"\bmore\s+than\b"), (r"\boutperform", r"\bat\s+least\b")),
    "lte": ((r"\bunderperform", r"\bat\s+least\b"), (r"\boutperform", r"\bmore\s+than\b")),
    "within": ((r"\bwithin\b",), (r"\boutside\b", r"\boutperform", r"\bunderperform")),
    "outside": ((r"\boutside\b",), (r"\bwithin\b", r"\boutperform", r"\bunderperform")),
}


def _iso_date(x: object) -> Optional[_dt.date]:
    """A strict YYYY-MM-DD date, or None. The harness orders expiries as ISO strings, so
    "Dec 8", "2026-12" and "20261208" are not dates here."""
    if not isinstance(x, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", x):
        return None
    try:
        return _dt.date.fromisoformat(x)
    except ValueError:
        return None


def _names(symbol: str, statement: str) -> bool:
    """Is ``symbol`` in the statement as a word of its own (any case)?"""
    return re.search(rf"(?<![A-Za-z0-9]){re.escape(symbol)}(?![A-Za-z0-9])", statement,
                     re.I) is not None


def _has_number(pattern: "re.Pattern[str]", text: str, value: float) -> bool:
    return any(abs(float(m.group(1).replace(",", "")) - float(value)) < 1e-9
               for m in pattern.finditer(text))


def canonical_statement(resolver: dict) -> str:
    """THE sentence for a resolver — the shape the v2 prompt tells the model to write and
    `prediction_problem` checks for. One per op; each states the event the resolver scores
    TRUE, positively. (`eval_harness.render_claim` is the longer text stored in the ledger:
    the same claim in the harness's own terms.)"""
    t = resolver["type"]
    if t == "relative_return":
        a, b, m = resolver["symbol_a"], resolver["symbol_b"], abs(resolver["margin_bps"])
        window = f"from {resolver['start_date']} to {resolver['end_date']}"
        return {
            "gt": f"{a} outperforms {b} by more than {m:g} bps {window}.",
            "gte": f"{a} outperforms {b} by at least {m:g} bps {window}.",
            "lt": f"{a} underperforms {b} by more than {m:g} bps {window}.",
            "lte": f"{a} underperforms {b} by at least {m:g} bps {window}.",
            "within": f"{a}'s return is within {m:g} bps of {b}'s {window}.",
            "outside": f"{a}'s return is outside {m:g} bps of {b}'s {window}.",
        }[resolver["op"]]
    if t == "price_above":
        side = "at or above" if resolver["direction"] == "above" else "at or below"
        when = (f"on at least one day through {resolver['by_date']}"
                if resolver["mode"] == "touch" else f"on {resolver['by_date']}")
        return f"{resolver['symbol']} closes {side} {resolver['level']:g} {when}."
    return (f"{resolver['symbol']} falls {resolver['threshold_pct']:g}% or more below its "
            f"highest close from {resolver['start_date']} to {resolver['end_date']}.")


def _resolver_problem(resolver: object, as_of: Optional[str],
                      file_date: Optional[str]) -> Optional[str]:
    if not isinstance(resolver, dict):
        return "resolver_fields: the resolver is not an object"
    t = resolver.get("type")
    if t not in EVENT_RESOLVER_FIELDS:
        return (f"resolver_type_not_allowed: {t!r} — an event call may use "
                f"{', '.join(EVENT_RESOLVER_FIELDS)}")
    extra = sorted(set(resolver) - set(EVENT_RESOLVER_FIELDS[t]))
    if extra:
        return f"resolver_unknown_field: {', '.join(map(str, extra))} on {t}"
    missing = [k for k in EVENT_RESOLVER_FIELDS[t] if resolver.get(k) is None]
    if missing:
        return f"resolver_fields: {t} needs {', '.join(missing)}"
    ok, why = is_resolvable_spec(resolver, extended=True)
    if not ok:
        return f"resolver_fields: {why}"
    for key in ("level", "threshold_pct", "margin_bps"):
        if key in resolver and not is_real_number(resolver[key]):
            return f"resolver_fields: {key} is not a number"
    dates = {k: _iso_date(resolver[k]) for k in _DATE_KEYS if k in resolver}
    bad = sorted(k for k, d in dates.items() if d is None)
    if bad:
        return f"resolver_date_not_iso: {', '.join(bad)} (YYYY-MM-DD)"
    for k in _SYMBOL_KEYS:
        if k in resolver and not re.fullmatch(_SYM, str(resolver[k])):
            return f"symbol_not_a_ticker: {k}={resolver[k]!r}"
    expiry, start = dates.get("by_date") or dates.get("end_date"), dates.get("start_date")
    if start is not None and expiry is not None and start >= expiry:
        return f"window_start_not_before_end: {start} .. {expiry}"
    filed = _iso_date(file_date) if file_date else None
    if start is not None and filed is not None and start < filed:
        return f"window_starts_before_file_date: start {start} < filed {filed}"
    called = _iso_date(as_of) if as_of else None
    if called is not None and expiry is not None and expiry <= called:
        return f"expiry_not_after_as_of: {expiry} <= {called}"
    return None


def _statement_problem(statement: str, resolver: dict) -> Optional[str]:
    """Does the statement carry every part of its resolver's sentence, and nothing that
    contradicts it? (The resolver has already passed ``_resolver_problem``.)"""
    text = statement or ""
    neg = _NEGATION.search(text)
    if neg:
        return (f"negated_statement: {neg.group(0)!r} — state the event the resolver scores "
                f"TRUE; if it is unlikely, give it a low probability")
    t = resolver["type"]
    op = resolver.get("op")
    plain = _ISO_DATE.sub(" <date> ", text)
    said = _BAND_WORDING.search(plain)
    if said and op not in RELATIVE_RETURN_BAND_OPS:
        return (f"band_statement_one_sided_resolver: the statement says {said.group(0)!r} "
                f"but {t}{' ' + op if op else ''} scores one side only")
    if t == "relative_return":
        m = resolver["margin_bps"]
        if (op in ("gt", "gte") and m < 0) or (op in ("lt", "lte") and m > 0):
            return (f"margin_sign_not_allowed: {op} with margin_bps {m:+g} — gt/gte take a "
                    f"margin ≥ 0 (outperformance), lt/lte a margin ≤ 0 (underperformance); "
                    f"the opposite claim is the same resolver at a low probability")
    absent = [str(resolver[k]) for k in _SYMBOL_KEYS
              if k in resolver and not _names(str(resolver[k]), text)]
    if absent:
        return f"statement_missing_symbol: {', '.join(absent)}"
    absent = [resolver[k] for k in _DATE_KEYS if k in resolver and resolver[k] not in text]
    if absent:
        return f"statement_missing_date: {', '.join(absent)}"
    if t == "relative_return":
        m = abs(resolver["margin_bps"])
        if not _has_number(_BPS, plain, m):
            return f"statement_missing_number: {m:g} bps"
        need, forbid = _OP_WORDS[op]
    elif t == "price_above":
        if not _has_number(_ANY_NUMBER, plain, resolver["level"]):
            return f"statement_missing_number: the level {resolver['level']:g}"
        above = resolver["direction"] == "above"
        need = (r"\bat\s+or\s+above\b",) if above else (r"\bat\s+or\s+below\b",)
        forbid = (r"\bat\s+or\s+below\b",) if above else (r"\bat\s+or\s+above\b",)
        touch = bool(_TOUCH_WORDING.search(plain))
        if touch != (resolver["mode"] == "touch"):
            return (f"statement_wording_mismatch: mode {resolver['mode']!r} but the statement "
                    f"{'says' if touch else 'does not say'} 'on at least one day'")
        # "by <date>" and "within 15 days" read as either mode; a terminal claim says "on".
        if not touch and not re.search(rf"\bon\s+{re.escape(resolver['by_date'])}", text, re.I):
            return (f"statement_wording_mismatch: mode 'terminal' is the close ON "
                    f"{resolver['by_date']}; write {canonical_statement(resolver)!r}")
    else:
        if not _has_number(_PCT, plain, resolver["threshold_pct"]):
            return f"statement_missing_number: {resolver['threshold_pct']:g}%"
        need, forbid = (r"\bor\s+more\b",), ()
    lacks = [w for w in need if not re.search(w, plain, re.I)]
    wrong = [w for w in forbid if re.search(w, plain, re.I)]
    if lacks or wrong:
        return (f"statement_wording_mismatch: for {t}{' ' + op if op else ''} write "
                f"{canonical_statement(resolver)!r}")
    return None


def prediction_problem(statement: str, resolver: object, *, as_of: Optional[str] = None,
                       file_date: Optional[str] = None,
                       document_text: Optional[str] = None) -> Optional[str]:
    """Why an event prediction may NOT be accepted, as ``"<code>: <detail>"`` — or None.

    The resolver first, then the statement against it. The codes, in the order checked (a
    day's refusals are counted by code):
      resolver_type_not_allowed   not relative_return / price_above / dd_exceeds
      resolver_unknown_field      a key the harness would silently ignore
      resolver_fields             a missing or mistyped field (a null price level, an op
                                  the harness does not have, a band with no positive margin)
      resolver_date_not_iso       a date that is not YYYY-MM-DD
      symbol_not_a_ticker         "DS Smith" where a ticker belongs
      window_start_not_before_end
      window_starts_before_file_date     (when ``file_date`` is given)
      expiry_not_after_as_of      already over when the call was made (when ``as_of`` is)
      price_level_not_in_document a price_above level the document does not state (when
                                  ``document_text`` is given): the model is shown no
                                  prices, so any other level is a guess from memory
      negated_statement           "will not …"
      band_statement_one_sided_resolver  "within ±3 %" scored as one side only
      margin_sign_not_allowed     gt/gte with a negative margin, lt/lte with a positive one
      statement_missing_symbol / _date / _number   a part of the resolver the sentence omits
      statement_wording_mismatch  the comparison words belong to a different op
    """
    problem = _resolver_problem(resolver, as_of, file_date)
    if problem:
        return problem
    assert isinstance(resolver, dict)
    if (document_text is not None and resolver["type"] == "price_above"
            and not _has_number(_ANY_NUMBER, _ISO_DATE.sub(" ", document_text),
                                resolver["level"])):
        return (f"price_level_not_in_document: {resolver['level']:g} is not a number the "
                f"document states")
    return _statement_problem(statement, resolver)


class EventPrediction(BaseModel):
    """A falsifiable claim whose resolver IS the claim (see ``prediction_problem``). The
    rules that need the call's own dates (expiry, window start) run in ``EventCall``."""
    model_config = ConfigDict(extra="forbid")
    statement: str = Field(min_length=1, max_length=500)
    probability: float = Field(gt=0.0, lt=1.0, description="strictly in (0,1) — no 0/1 gimmes")
    horizon: str = Field(min_length=1, max_length=64)
    resolver: dict

    @model_validator(mode="after")
    def _resolver_is_the_claim(self) -> "EventPrediction":
        problem = prediction_problem(self.statement, self.resolver)
        if problem:
            raise ValueError(problem)
        return self


class EventCall(BaseModel):
    """A typed interpretation of ONE document. Validation failure ⇒ NO call is emitted."""
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal["event_call/v2"] = "event_call/v2"

    # --- what was read (PIT provenance) ---
    as_of: str = Field(description="decision date, ISO-8601 YYYY-MM-DD (the call is made at/after this)")
    source: Literal["8k", "special_situation"]
    document_ref: str = Field(min_length=1, max_length=128,
                              description="'{accession}#{item}' for 8-K, or the special-sit event_id")
    symbol: str = Field(pattern=_SYM)
    file_date: str = Field(description="the document's own PIT date, ISO-8601 YYYY-MM-DD (must be ≤ as_of)")
    input_document_sha256: str = Field(pattern=r"^[0-9a-f]{64}$",
                                       description="hash of the ONE document interpreted")

    # --- the typed interpretation ---
    event_type: Literal[EVENT_TYPES] = Field(  # type: ignore[valid-type]
        description="exactly one of the CLOSED taxonomy")
    materiality: float = Field(ge=0.0, le=1.0)
    direction: Literal["bullish", "bearish", "neutral", "uncertain"]
    rationale: str = Field(min_length=1, max_length=800)

    # --- the falsifiable claim(s): ≥1, each one's resolver IS its claim ---
    predictions: List[EventPrediction] = Field(min_length=1)

    # first-class injection signal (mirrors the analyst): attacks become logged evidence
    suspected_prompt_injection: bool = False

    provenance: Provenance
    usage: Usage

    @field_validator("as_of", "file_date")
    @classmethod
    def _is_date(cls, v: str) -> str:
        _dt.date.fromisoformat(v)     # raises on a bad date
        return v

    @model_validator(mode="after")
    def _consistency(self, info: ValidationInfo) -> "EventCall":
        # PIT: the document must not be dated after the decision (no reading the future).
        if _dt.date.fromisoformat(self.file_date) > _dt.date.fromisoformat(self.as_of):
            raise ValueError("file_date is after as_of (PIT violation)")
        # a 'routine_non_material' call cannot smuggle high materiality.
        if self.event_type == "routine_non_material" and self.materiality > _MATERIALITY_ROUTINE_MAX:
            raise ValueError(f"routine_non_material with materiality {self.materiality} > {_MATERIALITY_ROUTINE_MAX}")
        # source ↔ taxonomy: special-sit event types only from the special-sit feed, and vice-versa.
        if self.event_type in _SPECIAL_SIT_EVENT_TYPES and self.source != "special_situation":
            raise ValueError(f"{self.event_type} requires source=special_situation")
        # The rules that need more than the prediction itself: a claim already over when it
        # was made, a window that opens before the document existed, and — when the caller
        # hands over the document (validation context) — a price level it does not state.
        document_text = (info.context or {}).get("document_text")
        for i, p in enumerate(self.predictions):
            problem = prediction_problem(p.statement, p.resolver, as_of=self.as_of,
                                         file_date=self.file_date,
                                         document_text=document_text)
            if problem:
                raise ValueError(f"predictions.{i}: {problem}")
        return self


def validate_event_call(payload: dict, *, document_text: Optional[str] = None
                        ) -> "tuple[Optional[EventCall], Optional[str]]":
    """Independent local re-validation. Returns (call, None) or (None, reason); never raises.
    On failure the caller emits NO event call and archives the raw response for forensics.
    ``document_text`` is the one document the call interprets; the service always passes it
    (it is what a ``price_above`` level is checked against).

    T-419: the reason NAMES THE FIELD (the analyst schema's own describer, T-364). It used to
    be the first line of the pydantic error, which is only the count — "1 validation error
    for EventCall" — so once replies stopped failing on their fence, the 34 of 109 that break
    the resolver contract would have been recorded with a reason that says nothing."""
    try:
        return EventCall.model_validate(
            payload, context={"document_text": document_text}), None
    except Exception as e:   # noqa: BLE001 — any validation error → no call
        return None, _describe_validation_error(e)


def rejection_code(reason: Optional[str]) -> str:
    """A short, countable label for one refusal reason: ``prediction_problem``'s code where
    there is one ("band_statement_one_sided_resolver"), else the field and message with the
    list index taken out. Used to count a day's refusals by cause."""
    text = str(reason or "").strip()
    start = text.find("[")
    if start < 0:                                  # "not_json", "not_an_object", …
        return re.sub(r"\s+", " ", text)[:80] or "unknown"
    # "<count> validation error(s) for EventCall [<loc>: <msg>] (+k more)"; the describer
    # cuts at 300 characters, so the closing bracket may be gone.
    body = re.sub(r"\](?: \(\+\d+ more\))?$", "", text[start + 1:], flags=re.S)
    loc, _, msg = body.partition(": ")
    msg = re.sub(r"^Value error, ", "", msg)
    msg = re.sub(r"^predictions\.\d+: ", "", msg)  # a call-level rule names its prediction
    code = re.match(r"([a-z][a-z0-9]*(?:_[a-z0-9]+)+)(?:: |$)", msg)
    if code:
        return code.group(1)
    loc = re.sub(r"\.\d+", "", loc)                # predictions.1.probability -> predictions.probability
    return re.sub(r"\s+", " ", f"{loc}: {msg}")[:80]
