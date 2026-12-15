"""T-292 — the analyst_note/v1 schema (pydantic-validated, versioned).

Lane 3 of the info-layer program. The daily LLM analyst emits ONE structured
note; this module is the independent, local re-validation gate: a model response
becomes a note ONLY if it validates here in full. A single bad field ⇒ NO note
(the raw response is archived for forensics) — never a suspect note.

Two load-bearing design pressures, both here rather than trusted to the model:
  * Every prediction's ``resolver`` must pass A's ``is_resolvable_spec``
    (intelligence/analyst/eval_harness, resolver/v1) — an unfalsifiable claim is
    rejected, so every recorded prediction is machine-scoreable (Brier).
  * ``hypothetical_actions`` are stage-0 SHADOW ONLY: account must be "shadow",
    weights bounded, symbol on the caller-supplied allowlist (the semantic
    firewall is enforced in analyst_service against config; the schema pins the
    shape + the bounds that never change).

Provenance is mandatory and immutable: requested + served model_id, prompt
version + SHA-256, and the input-bundle hash, so every note is reproducible and
the eval record segments by (model, prompt).
"""
from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from intelligence.analyst.eval_harness import is_resolvable_spec

SCHEMA_VERSION = "analyst_note/v1"

# Stage-0 hard bounds (NOT tunable by the model — the schema is the contract).
_MAX_PROB = 1.0
_MAX_WEIGHT = 0.20            # ≤20% per name (matches the Stage-1 firewall cap)
_SCORE_LO, _SCORE_HI = -1.0, 1.0

# T-419 — the longest `no_action_reason` a note may carry. It was 300, a number no prompt
# ever states (the prompts ask for "one line"), and it voided the WHOLE note — predictions
# and all — each time the model's line ran longer. Replaying every archived reply through
# the real services: 9 notes lost that way between 2026-09-21 and 2026-11-30 (8 of the
# agentic arm's 18 no-view days, at 309-461 characters, and the constrained note of
# 2026-11-10 at 333). Half the agentic arm's reasons are 300 characters or more, so the
# cap sat at the median of what it was measuring.
# 2000 is a bound on a pathological reply, not a style rule: over four times the longest
# reason seen, half of market_assessment's 4000. The text is stored exactly as written.
# The schema is shared by both arms and by every reader that re-validates a note (the
# shadow books, account 3's constructor), so they must run the same cap as the writer.
NO_ACTION_REASON_MAX_CHARS = 2000


class Provenance(BaseModel):
    """Reproducibility stamp — the five core fields mandatory; extra keys rejected.
    T-321: three OPTIONAL agentic-audit fields (the constrained analyst leaves them
    None; the agentic analyst populates them) so BOTH note variants validate under
    the same schema and feed the same shadow book + eval harness — the A/B needs a
    common note contract. `extra="forbid"` still rejects genuinely-unknown keys."""
    model_config = ConfigDict(extra="forbid")
    model_id_requested: str = Field(min_length=1)
    model_id_served: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    prompt_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    input_bundle_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    tool_trace: Optional[List[dict]] = None       # what the agent looked at
    n_tool_calls: Optional[int] = Field(default=None, ge=0)
    agentic_stopped: Optional[str] = None          # end_turn | max_calls | ...


class Usage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    cost_usd: float = Field(ge=0.0)


class Prediction(BaseModel):
    """A falsifiable, machine-scoreable claim. ``resolver`` is validated against
    A's resolver/v1 contract — an unresolvable spec fails the whole note."""
    model_config = ConfigDict(extra="forbid")
    statement: str = Field(min_length=1, max_length=500)
    probability: float = Field(gt=0.0, lt=_MAX_PROB,
                               description="strictly in (0,1) — no 0/1 gimmes")
    horizon: str = Field(min_length=1, max_length=64)
    resolver: dict

    @field_validator("resolver")
    @classmethod
    def _resolver_must_be_resolvable(cls, v: dict) -> dict:
        ok, why = is_resolvable_spec(v)
        if not ok:
            raise ValueError(f"resolver not resolver/v1-valid: {why}")
        return v


class HypotheticalAction(BaseModel):
    """Stage-0: SHADOW ONLY. Never a real order. Bounds are the contract.
    ``rationale`` is an optional inert note (why the analyst would tilt) — free
    text on a never-executed shadow action carries no risk and is useful signal,
    so it is a KNOWN optional field (extra='forbid' still rejects truly-unknown
    keys)."""
    model_config = ConfigDict(extra="forbid")
    account: Literal["shadow"]
    symbol: str = Field(pattern=r"^[A-Z][A-Z0-9.\-]{0,9}$")   # basic shape; allowlist enforced in service
    set_weight: float = Field(ge=-_MAX_WEIGHT, le=_MAX_WEIGHT)
    target_weight: float = Field(ge=-_MAX_WEIGHT, le=_MAX_WEIGHT)
    rationale: Optional[str] = Field(default=None, max_length=500)


def validate_action(payload: dict) -> "tuple[Optional[HypotheticalAction], Optional[str]]":
    """Per-item shadow-action validation (the firewall filters actions one at a
    time so a single malformed/out-of-bounds action is DROPPED + logged, not a
    reason to void an otherwise-good note). Returns (action, None) or
    (None, reason). Never raises."""
    try:
        return HypotheticalAction.model_validate(payload), None
    except Exception as e:   # noqa: BLE001
        return None, str(e).splitlines()[0][:200]


class SpecialSituationScore(BaseModel):
    model_config = ConfigDict(extra="forbid")
    symbol: str = Field(pattern=r"^[A-Z][A-Z0-9.\-]{0,9}$")
    score: float = Field(ge=_SCORE_LO, le=_SCORE_HI)
    rationale: str = Field(min_length=1, max_length=500)


class AnalystNote(BaseModel):
    """The full analyst_note/v1. Validation failure here ⇒ NO note is emitted."""
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal["analyst_note/v1"] = "analyst_note/v1"
    as_of: str = Field(description="the note's trade date, ISO-8601 YYYY-MM-DD")
    market_assessment: str = Field(min_length=1, max_length=4000)
    risk_flags: List[str] = Field(default_factory=list)
    position_notes: List[str] = Field(default_factory=list)
    special_situation_scores: List[SpecialSituationScore] = Field(default_factory=list)
    predictions: List[Prediction] = Field(default_factory=list)
    hypothetical_actions: List[HypotheticalAction] = Field(default_factory=list)
    # T-329c (daily/v3): the stated reason for an EMPTY action list. Optional by
    # design, in both directions:
    #   * daily/v1+v2 notes carry no such key and must keep validating — the eval
    #     harness resolves predictions from notes weeks old, so the schema cannot
    #     break the back-record.
    #   * it is NOT enforced-on-empty either. Voiding a whole note over a missing
    #     one-liner would also destroy that note's PREDICTIONS, and the Brier
    #     record is the one thing daily/v3 was required to leave untouched. The
    #     prompt requires it; the schema permits its absence; the CONSUMER reports
    #     which — so "no view, and here's why" and "no view, unstated" are
    #     distinguishable in the record instead of both reading as a silent zero.
    # T-419: the length cap is a SANITY BOUND (see NO_ACTION_REASON_MAX_CHARS), and an
    # over-long reason is still rejected whole, never trimmed to fit.
    no_action_reason: Optional[str] = Field(default=None,
                                            max_length=NO_ACTION_REASON_MAX_CHARS)
    # A first-class signal: the model reports if it believes its input was an
    # injection attempt. Attacks thus become logged evidence, not silent failures.
    suspected_prompt_injection: bool = False
    provenance: Provenance
    usage: Usage

    @field_validator("as_of")
    @classmethod
    def _as_of_is_date(cls, v: str) -> str:
        import datetime as _dt
        _dt.date.fromisoformat(v)     # raises on a bad date
        return v

    @model_validator(mode="after")
    def _hypothetical_targets_consistent(self) -> "AnalystNote":
        # target_weight must share set_weight's sign band and both be bounded
        # (already enforced per field); nothing may leak past ±_MAX_WEIGHT.
        for a in self.hypothetical_actions:
            if abs(a.target_weight) > _MAX_WEIGHT or abs(a.set_weight) > _MAX_WEIGHT:
                raise ValueError("hypothetical_action weight exceeds ±20% bound")
        return self


def validate_note(payload: dict) -> "tuple[Optional[AnalystNote], Optional[str]]":
    """Independent local re-validation. Returns (note, None) on success, or
    (None, reason) — the caller then emits NO note and archives the raw response
    for forensics. Never raises."""
    try:
        return AnalystNote.model_validate(payload), None
    except Exception as e:   # noqa: BLE001 — any validation error → no note
        return None, _describe_validation_error(e)


def _describe_validation_error(e: Exception) -> str:
    """A rejection reason that NAMES THE FIELD.

    The old form was ``str(e).splitlines()[0]``, and for pydantic that first
    line is only the COUNT — "1 validation error for AnalystNote". The line
    naming the offending field is the NEXT one, so it was discarded. The agentic
    arm rejected notes on 2026-10-05 and 2026-10-09 and the record could not say
    which field was wrong; by the time anyone looked, the Batch logs had aged
    out and the answer was gone for good.

    That is the T-360 lesson one layer down: typing a failure is only useful if
    the name SELECTS THE FIX, and "a validation error occurred" selects nothing.

    Must never raise — a diagnostic that throws would turn a rejected note into
    a crashed pulse, so every lookup here is defensive and falls back to the
    old string.
    """
    first_line = str(e).splitlines()[0] if str(e) else type(e).__name__
    try:
        errs = e.errors()                      # pydantic ValidationError
        if errs:
            first = errs[0]
            loc = ".".join(str(x) for x in (first.get("loc") or ())) or "<root>"
            msg = str(first.get("msg", "")).strip()
            n = len(errs)
            more = f" (+{n - 1} more)" if n > 1 else ""
            return f"{first_line} [{loc}: {msg}]{more}"[:300]
    except Exception:                          # noqa: BLE001 — not pydantic, or
        pass                                   # an unexpected errors() shape
    return first_line[:300]
