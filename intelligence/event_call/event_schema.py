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
resolver, so the statement is not free: each resolver has ONE sentence
(`canonical_statement`, spelled out in the v2 prompt), rendered from the resolver alone,
and THE STATEMENT MUST EQUAL IT — after collapsing whitespace, ignoring case and one final
period, and nothing else. A claim that "will not" happen is the same sentence at a low
probability; a claim the three resolvers cannot express is not made.

Round 2 checked the statement with rules over its words instead (it must name the symbols,
the dates, the number and the comparison words, and hold no negation or band wording). A
reviewer got 37 of 106 adversarial pairs through them and scored as a different claim:
"fails to outperform", "more than 0 bps but less than 100 bps", the two symbols swapped
against the sentence, a rise worded as a drawdown. No list of words closes that; equality
does. The word patterns that remain below only NAME, for the day's count of refusals, the
most recognisable way a refused statement differs — they can never accept one.

Equality ties the statement to the resolver. Three more rules tie the resolver to the call:
its subject (`symbol` / `symbol_a`) is the document's own issuer, a relative return
compares two different symbols, and an outperformance margin is not negative (nor an
underperformance margin positive) — the sentence prints the margin without its sign.

The ledger also stores `claim`, rendered by the harness from the resolver in the harness's
own terms (`event_service._to_ledger_record`, `eval_harness.render_claim`).
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import re
from typing import List, Literal, Optional

from pydantic import (BaseModel, ConfigDict, Field, ValidationInfo, field_validator,
                      model_validator)

from core.nyse_calendar import has_session
from intelligence.analyst.eval_harness import (RELATIVE_RETURN_BAND_OPS, is_real_number,
                                               is_resolvable_spec, plain_number)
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
# A ticker: a letter, up to five more letters or digits, and at most ONE class suffix of one
# or two characters after a single '.' or '-' (BRK-B, BF.B). The first cut,
# `[A-Z][A-Z0-9.\-]{0,9}`, also passed "ZZZZ.", "ZZZZ-", "A..B" and "A-.-": strings no
# price series is keyed by, which would have sat in the ledger unresolvable. Every one of
# the 1,202 tickers of the S&P 500 membership panel (the 8-K universe) matches this rule.
_SYM = r"^[A-Z][A-Z0-9]{0,5}(?:[.\-][A-Z0-9]{1,2})?$"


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

# ---- what a resolver may be measured against, and how large its numbers may be (T-419) ----
# Each of these refuses a claim that is CERTAIN BY CONSTRUCTION, or cannot fail, or cannot
# hold. The sentence of such a resolver is exactly what it says, so the equality rule passes
# it; what it says is not a forecast. The v2 prompt states every bound below, and
# tests/test_t419_event_claim_bounds.py holds the prompt and these constants together.
#
# THE BENCHMARKS — the only symbols a relative return may be measured against: the S&P 500
# and the eleven Select Sector SPDR funds ("SPY, or a sector ETF", as the prompt always
# said). A closed list, in this one place. It is also what refuses a pair of share classes
# of one issuer (GOOG against GOOGL, BRK-A against BRK-B — "within 200 bps" of each other
# is as good as certain): no share class is a benchmark.
EVENT_BENCHMARKS = ("SPY", "XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU",
                    "XLV", "XLY")
# A MARGIN is at most 10,000 bps — 100 percentage points of relative return. Past that a
# `within` cannot realistically fail and a `gt` cannot realistically hold.
MAX_MARGIN_BPS = 10_000
# A BAND (`within` / `outside`) is at least 1 bp wide each side: narrower, `within` cannot
# realistically hold and `outside` cannot realistically fail.
MIN_BAND_MARGIN_BPS = 1
# A DRAWDOWN threshold is at least 1 % (a smaller fall from the high happens in almost any
# window of a few sessions) and under 100 % (a close cannot be 100 % below a positive one).
MIN_DD_THRESHOLD_PCT, MAX_DD_THRESHOLD_PCT_EXCLUSIVE = 1, 100
# A PRICE LEVEL is greater than 0: every close is at or above 0, and none at or below it.
# A claim ENDS (end_date / by_date) within 365 days of the call. An event call is about the
# weeks after a filing; a claim that ends in 2099 is accepted, logged and never scored, and
# one dated 9999 is past what the harness's timestamps can hold.
MAX_HORIZON_DAYS = 365

_ISO_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
# LABELS ONLY (see `_why_not_canonical`): two recognisable ways a refused statement differs
# from its resolver's sentence. Neither pattern is ever a reason to accept a statement.
# A negation ("will not outperform by more than 150 bps" was scored as outperforming):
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
# A number as a document writes it (1,500 or 1500 or 20.50): what a price level is looked
# for in the document with.
_ANY_NUMBER = re.compile(r"(?<![\w.,])\$?(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)")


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
    """THE sentence for a resolver — what the v2 prompt tells the model to write and what
    the statement must equal. One per op; each states the event the resolver scores TRUE,
    positively, and every value in it is the resolver's own: the numbers are written out
    exactly (``plain_number`` — no rounding), a margin without its sign (the sign rule in
    ``_resolver_problem`` is what makes that safe). (`eval_harness.render_claim` is the
    longer text stored in the ledger: the same claim in the harness's own terms.)"""
    t = resolver["type"]
    if t == "relative_return":
        a, b = resolver["symbol_a"], resolver["symbol_b"]
        m = plain_number(abs(resolver["margin_bps"]))
        window = f"from {resolver['start_date']} to {resolver['end_date']}"
        return {
            "gt": f"{a} outperforms {b} by more than {m} bps {window}.",
            "gte": f"{a} outperforms {b} by at least {m} bps {window}.",
            "lt": f"{a} underperforms {b} by more than {m} bps {window}.",
            "lte": f"{a} underperforms {b} by at least {m} bps {window}.",
            "within": f"{a}'s return is within {m} bps of {b}'s {window}.",
            "outside": f"{a}'s return is outside {m} bps of {b}'s {window}.",
        }[resolver["op"]]
    if t == "price_above":
        side = "at or above" if resolver["direction"] == "above" else "at or below"
        when = (f"on at least one day through {resolver['by_date']}"
                if resolver["mode"] == "touch" else f"on {resolver['by_date']}")
        return f"{resolver['symbol']} closes {side} {plain_number(resolver['level'])} {when}."
    return (f"{resolver['symbol']} falls {plain_number(resolver['threshold_pct'])}% or more "
            f"below its highest close from {resolver['start_date']} to {resolver['end_date']}.")


def _normalised(text: object) -> str:
    """A sentence for comparison: runs of whitespace are one space, case is ignored, and one
    final period is optional. Nothing else is forgiven."""
    s = " ".join(str(text or "").split()).casefold()
    return s[:-1].rstrip() if s.endswith(".") else s


def _bounds_problem(resolver: dict) -> Optional[str]:
    """A number outside the stated bounds (see the constants above): a claim that cannot
    fail or cannot hold. The resolver's numbers are already known to be finite."""
    t = resolver["type"]
    if t == "price_above" and not resolver["level"] > 0:
        return (f"resolver_value_out_of_bounds: level {plain_number(resolver['level'])} — a "
                f"price level is greater than 0")
    if t == "dd_exceeds" and not (MIN_DD_THRESHOLD_PCT <= resolver["threshold_pct"]
                                  < MAX_DD_THRESHOLD_PCT_EXCLUSIVE):
        return (f"resolver_value_out_of_bounds: threshold_pct "
                f"{plain_number(resolver['threshold_pct'])} — a drawdown threshold is at "
                f"least {MIN_DD_THRESHOLD_PCT} and under {MAX_DD_THRESHOLD_PCT_EXCLUSIVE}")
    if t == "relative_return":
        size = abs(resolver["margin_bps"])
        if size > MAX_MARGIN_BPS:
            return (f"resolver_value_out_of_bounds: margin_bps {plain_number(size)} — a "
                    f"margin is at most {MAX_MARGIN_BPS} bps")
        if resolver["op"] in RELATIVE_RETURN_BAND_OPS and size < MIN_BAND_MARGIN_BPS:
            return (f"resolver_value_out_of_bounds: margin_bps {plain_number(size)} — a "
                    f"within / outside band is at least {MIN_BAND_MARGIN_BPS} bps")
    return None


def _resolver_problem(resolver: object, as_of: Optional[str], file_date: Optional[str],
                      symbol: Optional[str] = None) -> Optional[str]:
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
    if t == "relative_return" and resolver["symbol_a"] == resolver["symbol_b"]:
        # A return against itself is 0: `within` is certain, `gt 0` impossible.
        return (f"resolver_same_symbol_both_sides: symbol_a and symbol_b are both "
                f"{resolver['symbol_a']!r}")
    subject = "symbol_a" if t == "relative_return" else "symbol"
    if symbol is not None and resolver[subject] != symbol:
        return (f"resolver_symbol_not_the_issuer: {subject}={resolver[subject]!r}, but the "
                f"document interpreted is {symbol}'s")
    if t == "relative_return" and resolver["symbol_b"] not in EVENT_BENCHMARKS:
        return (f"resolver_benchmark_not_allowed: symbol_b={resolver['symbol_b']!r} — a "
                f"relative return is measured against one of {', '.join(EVENT_BENCHMARKS)}")
    bound = _bounds_problem(resolver)
    if bound:
        return bound
    expiry, start = dates.get("by_date") or dates.get("end_date"), dates.get("start_date")
    if start is not None and expiry is not None and start >= expiry:
        return f"window_start_not_before_end: {start} .. {expiry}"
    filed = _iso_date(file_date) if file_date else None
    if start is not None and filed is not None and start < filed:
        return f"window_starts_before_file_date: start {start} < filed {filed}"
    called = _iso_date(as_of) if as_of else None
    if called is not None and expiry is not None and expiry <= called:
        return f"expiry_not_after_as_of: {expiry} <= {called}"
    if called is not None and start is not None and start < called:
        # A FORWARD record: the window of a return or a drawdown opens at the call or after
        # it, never at the filing date before it. A window that opens earlier counts closes
        # already known when the model is asked — a drawdown that has happened, a relative
        # move already made — so the prediction is partly or wholly decided before it is
        # written. (18 of the first smoke's 19 windows opened at the filing date, up to
        # three days before the call.) `price_above` is judged on closes after the call.
        return (f"window_starts_before_as_of: start {start} is before the call date "
                f"{called} — a move already made when the call is made is not a forecast")
    if called is not None and expiry is not None and (expiry - called).days > MAX_HORIZON_DAYS:
        return (f"expiry_too_far: {expiry} is {(expiry - called).days} days after the call "
                f"({called}); a claim ends within {MAX_HORIZON_DAYS} days of it")
    # A window that holds no trading session is decided by closes that already exist: a
    # relative return from Friday to Saturday is 0 for certain (`gte 0` scores TRUE, `gt 0`
    # FALSE), and a level "by" a day with no session after the call is the last close
    # before it. The window is (start, end] for a return or a drawdown and (as_of, by_date]
    # for a level. Sessions are core.nyse_calendar's: weekdays less the scheduled holidays.
    opens = called if t == "price_above" else start
    if opens is not None and expiry is not None:
        try:
            held = has_session(opens, expiry)
        except ValueError as exc:      # a year the calendar has no rules for (before 1998)
            return f"window_outside_calendar: {exc}"
        if not held:
            return (f"window_has_no_session: no NYSE session after {opens} and on or before "
                    f"{expiry}")
    return None


def _margin_sign_problem(resolver: dict) -> Optional[str]:
    """The sentence prints a margin WITHOUT its sign ("outperforms by more than 100 bps"),
    so the sign must be the one the verb implies: `gt, -100` is scored d > -1 % while its
    sentence says "by more than 100 bps". Checked after the statement, so a refusal is
    counted under what the sentence says where it says something recognisable."""
    if resolver["type"] != "relative_return":
        return None
    op, m = resolver["op"], resolver["margin_bps"]
    if (op in ("gt", "gte") and m < 0) or (op in ("lt", "lte") and m > 0):
        return (f"margin_sign_not_allowed: {op} with margin_bps {m:+g} — gt/gte take a "
                f"margin ≥ 0 (outperformance), lt/lte a margin ≤ 0 (underperformance); "
                f"the opposite claim is the same resolver at a low probability")
    return None


def _why_not_canonical(text: str, resolver: dict) -> str:
    """A LABEL for a statement that has ALREADY been refused: the most recognisable way it
    differs from its resolver's sentence, so a day's refusals can be counted by cause. It is
    called only after the equality test has failed and always returns a code — it can name a
    refusal, never grant an acceptance."""
    neg = _NEGATION.search(text)
    if neg:
        return (f"negated_statement: {neg.group(0)!r} — a claim that will not happen is the "
                f"same sentence at a low probability")
    said = _BAND_WORDING.search(_ISO_DATE.sub(" <date> ", text))
    if said and resolver.get("op") not in RELATIVE_RETURN_BAND_OPS:
        return (f"band_statement_one_sided_resolver: {said.group(0)!r} on a resolver that "
                f"scores one side only")
    absent = [str(resolver[k]) for k in _SYMBOL_KEYS
              if k in resolver and not _names(str(resolver[k]), text)]
    if absent:
        return f"statement_missing_symbol: {', '.join(absent)}"
    absent = [resolver[k] for k in _DATE_KEYS if k in resolver and resolver[k] not in text]
    if absent:
        return f"statement_missing_date: {', '.join(absent)}"
    return "statement_not_canonical: it is not the resolver's sentence"


def _statement_problem(statement: str, resolver: dict) -> Optional[str]:
    """None when the statement IS its resolver's sentence (``canonical_statement``, compared
    by ``_normalised``); otherwise why not. The resolver has passed ``_resolver_problem``."""
    want = canonical_statement(resolver)
    if _normalised(statement) == _normalised(want):
        return None
    return f"{_why_not_canonical(statement or '', resolver)}; write {want!r}"


def prediction_problem(statement: str, resolver: object, *, as_of: Optional[str] = None,
                       file_date: Optional[str] = None, document_text: Optional[str] = None,
                       symbol: Optional[str] = None) -> Optional[str]:
    """Why an event prediction may NOT be accepted, as ``"<code>: <detail>"`` — or None.

    The resolver first, then the statement against it. The codes, in the order checked (a
    day's refusals are counted by code):
      resolver_type_not_allowed   not relative_return / price_above / dd_exceeds
      resolver_unknown_field      a key the harness would silently ignore
      resolver_fields             a missing or mistyped field (a null price level, an op
                                  the harness does not have, a band with no positive margin)
      resolver_date_not_iso       a date that is not YYYY-MM-DD
      symbol_not_a_ticker         "DS Smith" where a ticker belongs
      resolver_same_symbol_both_sides    a relative return of a symbol against itself
      resolver_symbol_not_the_issuer     the claim is about another company than the one
                                  whose document this is (when ``symbol`` is given)
      resolver_benchmark_not_allowed     symbol_b is not one of ``EVENT_BENCHMARKS``
      resolver_value_out_of_bounds       a level ≤ 0, a drawdown threshold outside [1, 100),
                                  a margin over 10,000 bps, a band under 1 bp
      window_start_not_before_end
      window_starts_before_file_date     (when ``file_date`` is given)
      expiry_not_after_as_of      already over when the call was made (when ``as_of`` is)
      window_starts_before_as_of  a return or drawdown window that opens before the call:
                                  it counts closes already known when the call is made
      expiry_too_far             ends more than ``MAX_HORIZON_DAYS`` after the call
      window_outside_calendar     a window dated before 1998 (the calendar's first year)
      window_has_no_session       no trading session inside the window, so the outcome is
                                  already decided: (start, end] for a return or a drawdown,
                                  (as_of, by_date] for a price level (when ``as_of`` is)
      price_level_not_in_document a price_above level the document does not state (when
                                  ``document_text`` is given): the model is shown no
                                  prices, so any other level is a guess from memory
    and then the statement, which must EQUAL the resolver's sentence. A statement that does
    not is refused under the most recognisable of these labels (``_why_not_canonical``):
      negated_statement           "will not …"
      band_statement_one_sided_resolver  "within ±3 %" beside a one-sided resolver
      statement_missing_symbol / statement_missing_date
      statement_not_canonical     any other difference
    and last, because the sentence prints a margin without its sign:
      margin_sign_not_allowed     gt/gte with a negative margin, lt/lte with a positive one
    """
    problem = _resolver_problem(resolver, as_of, file_date, symbol)
    if problem:
        return problem
    assert isinstance(resolver, dict)
    if (document_text is not None and resolver["type"] == "price_above"
            and not _has_number(_ANY_NUMBER, _ISO_DATE.sub(" ", document_text),
                                resolver["level"])):
        return (f"price_level_not_in_document: {plain_number(resolver['level'])} is not a "
                f"number the document states")
    return _statement_problem(statement, resolver) or _margin_sign_problem(resolver)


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
            raise ValueError(f"file_date_after_as_of: the document is dated {self.file_date}, "
                             f"after the call date {self.as_of} (PIT violation)")
        # a 'routine_non_material' call cannot smuggle high materiality.
        if self.event_type == "routine_non_material" and self.materiality > _MATERIALITY_ROUTINE_MAX:
            raise ValueError(f"routine_non_material with materiality {self.materiality} > {_MATERIALITY_ROUTINE_MAX}")
        # source ↔ taxonomy: special-sit event types only from the special-sit feed, and vice-versa.
        if self.event_type in _SPECIAL_SIT_EVENT_TYPES and self.source != "special_situation":
            raise ValueError(f"{self.event_type} requires source=special_situation")
        # The rules that need more than the prediction itself: a claim about another company
        # than the document's, a claim already over when it was made, a window that opens
        # before the document existed, and — when the caller hands over the document
        # (validation context) — a price level it does not state.
        document_text = (info.context or {}).get("document_text")
        for i, p in enumerate(self.predictions):
            problem = prediction_problem(p.statement, p.resolver, as_of=self.as_of,
                                         file_date=self.file_date,
                                         document_text=document_text, symbol=self.symbol)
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
    start = text.find("[") if re.match(r"\d+ validation errors? for ", text) else -1
    if start < 0:              # the service's own reasons, or a bare "<code>: <detail>"
        bare = re.match(r"([a-z][a-z0-9]*(?:_[a-z0-9]+)+)(?:: |$)", text)
        return bare.group(1) if bare else (re.sub(r"\s+", " ", text)[:80] or "unknown")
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
