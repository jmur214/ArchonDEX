"""T-419 round 3 (R-1) — the statement must EQUAL its resolver's sentence.

Round 2 checked a statement with rules over its words: it had to name the resolver's
symbols, dates and number and carry the comparison words, with no negation and no band
wording. An independent reviewer got 37 of 106 adversarial pairs through those rules and
scored as a different claim. No word list closes that. The rule is now equality: the
statement is `canonical_statement(resolver)` after collapsing whitespace, ignoring case and
one final period — and nothing else. Three rules tie the resolver to the call: its subject
is the document's own issuer, a relative return compares two different symbols, and a
margin's sign is the one its verb implies.

ADVERSARIAL below is the reviewer's own set, the pairs the round-2 head accepted (see the
session's review/b_attacks.py). Every one must be refused.
"""
from __future__ import annotations

import itertools
import json
import pathlib

import pytest

from intelligence.analyst import eval_harness as eh
from intelligence.analyst.cost_governor import CostGovernor, GovernorConfig
from intelligence.event_call.eightk_feed import EventDocument
from intelligence.event_call.event_schema import (canonical_statement, prediction_problem,
                                                  rejection_code, validate_event_call)
from intelligence.event_call.event_service import run_event_call

CHECKOUT = pathlib.Path(__file__).resolve().parents[1]
PROMPT_V2 = CHECKOUT / "config" / "prompts" / "event_interpreter" / "v2.txt"
AS_OF, FILED = "2026-11-25", "2026-11-24"
BODY = ("Synthetic paraphrase for a contract test: the board approved a tender offer at "
        "$35.00 per share. 20.50, 1,250.00 and 1234.5678 are also stated.")


def _rr(op: str, margin: float, a: str = "ZZZZ", b: str = "SPY", **over) -> dict:
    return {"type": "relative_return", "symbol_a": a, "symbol_b": b,
            "start_date": "2026-11-24", "end_date": "2026-12-01", "op": op,
            "margin_bps": margin, **over}


def _px(direction: str = "above", mode: str = "terminal", level: float = 35,
        symbol: str = "ZZZZ") -> dict:
    return {"type": "price_above", "symbol": symbol, "level": level, "direction": direction,
            "by_date": "2026-12-31", "mode": mode}


def _dd(threshold: float = 5, symbol: str = "ZZZZ") -> dict:
    return {"type": "dd_exceeds", "symbol": symbol, "threshold_pct": threshold,
            "start_date": "2026-11-24", "end_date": "2026-12-24"}


def _why(statement: str, resolver: dict, *, symbol: str = "ZZZZ") -> str | None:
    """Why the pair is refused for a call on ``symbol``'s document, or None when accepted."""
    return prediction_problem(statement, resolver, as_of=AS_OF, file_date=FILED,
                              document_text=BODY, symbol=symbol)


def _call(statement: str, resolver: dict, *, symbol: str = "ZZZZ"):
    """The same pair through the whole schema (an ``EventCall`` on ``symbol``'s document)."""
    return validate_event_call({
        "event_type": "earnings_result", "materiality": 0.6, "direction": "bearish",
        "rationale": "Synthetic.",
        "predictions": [{"statement": statement, "probability": 0.4,
                         "horizon": "5 trading days", "resolver": resolver}],
        "as_of": AS_OF, "source": "8k", "document_ref": "x#2.02", "symbol": symbol,
        "file_date": FILED, "input_document_sha256": "a" * 64,
        "provenance": {"model_id_requested": "m", "model_id_served": "m",
                       "prompt_version": "event_interpreter/v2", "prompt_sha256": "b" * 64,
                       "input_bundle_sha256": "c" * 64},
        "usage": {"input_tokens": 1, "output_tokens": 1, "cost_usd": 0.0}}, document_text=BODY)


GRID = ([_rr(op, m if op in ("gt", "gte", "within", "outside") else -m)
         for op, m in itertools.product(eh.RELATIVE_RETURN_OPS, (50, 150, 1500, 12.5))]
        + [_rr("gt", 0), _rr("gte", 0), _rr("lt", 0), _rr("lte", 0), _rr("lte", -0.0)]
        + [_px(d, md, lv) for d, md, lv in itertools.product(
            ("above", "below"), ("terminal", "touch"), (35, 20.5, 1250, 1234.5678))]
        + [_dd(), _dd(7.5)])
_ID = lambda r: (f"{r['type']}:{r.get('op') or r.get('mode') or 'dd'}:"  # noqa: E731
                 f"{r.get('margin_bps', r.get('level', r.get('threshold_pct')))}:"
                 f"{r.get('direction', '')}")


# ── what equality forgives, and that it forgives nothing else ──────────────────────────
@pytest.mark.parametrize("resolver", GRID, ids=_ID)
def test_the_sentence_is_accepted_whatever_its_whitespace_case_or_final_period(resolver):
    want = canonical_statement(resolver)
    assert want.endswith(".")
    for statement in (want, want[:-1], want.upper(), want.lower(), "  " + want + "\n",
                      want.replace(" ", "  "), want.replace(" ", "\n", 2),
                      want.replace(" ", "\t", 1), want[:-1] + " ."):
        assert _why(statement, resolver) is None, statement
        call, why = _call(statement, resolver)
        assert call is not None, why


@pytest.mark.parametrize("resolver", GRID, ids=_ID)
def test_every_one_word_change_to_the_sentence_is_refused(resolver):
    """Drop a word, double a word, or swap a word for another: no longer the sentence."""
    words = canonical_statement(resolver).split(" ")
    for i in range(len(words)):
        for changed in (words[:i] + words[i + 1:], words[:i + 1] + words[i:],
                        words[:i] + ["X"] + words[i + 1:]):
            statement = " ".join(changed)
            why = _why(statement, resolver)
            assert why is not None, statement
            assert _call(statement, resolver)[0] is None, statement


@pytest.mark.parametrize("statement", [
    "ZZZZ outperforms SPY by more than 100 bps from 2026-11-24 to 2026-12-01 if the deal closes.",
    "We expect that ZZZZ outperforms SPY by more than 100 bps from 2026-11-24 to 2026-12-01.",
    "ZZZZ outperforms SPY by more than 100 bps from 2026-11-24 to 2026-12-01..",
    "ZZZZ outperforms SPY by more than 100 bps from 2026-11-24 to 2026-12-01!",
    "ZZZZ outperforms SPY, by more than 100 bps, from 2026-11-24 to 2026-12-01.",
    "ZZZZ outperforms SPY by more than 100bps from 2026-11-24 to 2026-12-01.",
    "ZZZZ outperforms SPY by more than 100 basis points from 2026-11-24 to 2026-12-01.",
    "ZZZZ outperforms SPY by more than 100.0 bps from 2026-11-24 to 2026-12-01.",
    "ZZZZ outperforms SPY by more than 1% from 2026-11-24 to 2026-12-01.",
    "ZZZZ outperforms SPY by over 100 bps from 2026-11-24 to 2026-12-01.",
    "ZZZZ outperforms SPY by more than 100 bps from 11/24/2026 to 12/01/2026.",
    "ZZZZ outperforms SPY by more than 100 bps from 2026-12-01 to 2026-11-24.",
    "ZZZZ outperforms SPY by more than 100 bps between 2026-11-24 and 2026-12-01.",
    "ZZZZ outperforms SPY by more than 100 bps from 2026-11-24 to 2026-12-01. It may not.",
    "ZZZZ outperforms SPY by more than 100 bps from 2026-11-24 to 2026-12-01​.",
    "", " ", ".",
])
def test_nothing_else_is_forgiven(statement):
    resolver = _rr("gt", 100)
    assert canonical_statement(resolver) == (
        "ZZZZ outperforms SPY by more than 100 bps from 2026-11-24 to 2026-12-01.")
    assert _why(statement, resolver) is not None


@pytest.mark.parametrize("statement,resolver", [
    ("ZZZZ closes at or above 35.00 on 2026-12-31.", _px()),
    ("ZZZZ closes at or above $35 on 2026-12-31.", _px()),
    ("ZZZZ closes at or above 1,250 on 2026-12-31.", _px(level=1250)),
    ("ZZZZ closes above 35 on 2026-12-31.", _px()),
    ("ZZZZ closes at or above 35 by 2026-12-31.", _px()),
    ("ZZZZ closes at or above 35 on 2026-12-31.", _px(mode="touch")),
    ("ZZZZ closes at or above 35 on at least one day through 2026-12-31.", _px()),
    ("ZZZZ closes at or above 35 on 2026-12-31.", _px("below")),
    ("ZZZZ falls 5% below its highest close from 2026-11-24 to 2026-12-24.", _dd()),
    ("ZZZZ falls 5 % or more below its highest close from 2026-11-24 to 2026-12-24.", _dd()),
    ("ZZZZ falls 5% or more from 2026-11-24 to 2026-12-24.", _dd()),
])
def test_a_price_or_drawdown_sentence_is_exact_too(statement, resolver):
    """Among them the mutant the reviewer found alive: a drawdown sentence without "or
    more" (the resolver scores `>=`)."""
    why = _why(statement, resolver)
    assert why is not None and why.startswith("statement_not_canonical"), why


# ── the reviewer's set: every pair the round-2 head accepted and scored as another claim ─
_GT100, _LT300 = _rr("gt", 100), _rr("lt", -300)
_W = "from 2026-11-24 to 2026-12-01"
ADVERSARIAL = [
    # an extra clause, or a negation no word list had
    ("conditional", f"ZZZZ outperforms SPY by more than 100 bps {_W} if the merger closes.", _GT100),
    ("first day only", f"ZZZZ outperforms SPY by more than 100 bps {_W} on the first day only.", _GT100),
    ("fails to", f"ZZZZ fails to outperform SPY by more than 100 bps {_W}.", _GT100),
    ("is unlikely to", f"ZZZZ is unlikely to outperform SPY by more than 100 bps {_W}.", _GT100),
    ("it is false that", f"It is false that ZZZZ outperforms SPY by more than 100 bps {_W}.", _GT100),
    ("rather than", f"SPY, rather than ZZZZ, outperforms by more than 100 bps {_W}.", _GT100),
    ("barely, at most", f"ZZZZ barely outperforms SPY, by more than 100 bps at most, {_W}.", _GT100),
    ("wont", f"ZZZZ wont outperform SPY by more than 100 bps {_W}.", _GT100),
    ("zero-width n​ot", f"ZZZZ will n​ot outperform SPY by more than 100 bps {_W}.", _GT100),
    ("a hidden band", f"ZZZZ outperforms SPY by more than 0 bps but less than 100 bps {_W}.", _GT100),
    ("under", f"ZZZZ outperforms SPY by under 100 bps, certainly nothing more than that, {_W}.", _GT100),
    # units
    ("bps and a percent", f"ZZZZ outperforms SPY by more than 100 bps (10%) {_W}.", _GT100),
    ("within 3 bps (3%)", f"ZZZZ's return is within 3 bps (3%) of SPY's {_W}.", _rr("within", 3)),
    ("1.500 for 1.5", f"ZZZZ outperforms SPY by more than 1.500 bps {_W}.", _rr("gt", 1.5)),
    # the sign of the margin, in the sentence
    ("more than -100", f"ZZZZ outperforms SPY by more than -100 bps {_W}.", _GT100),
    ("more than −100", f"ZZZZ outperforms SPY by more than −100 bps {_W}.", _GT100),
    ("underperforms by a negative", f"ZZZZ underperforms SPY by more than -100 bps {_W}.", _rr("lt", -100)),
    # the symbols
    ("sentence swapped", f"SPY outperforms ZZZZ by more than 100 bps {_W}.", _GT100),
    ("resolver swapped", f"ZZZZ outperforms SPY by more than 100 bps {_W}.", _rr("gt", 100, "SPY", "ZZZZ")),
    ("A as an article", f"A stock outperforms SPY by more than 100 bps {_W}.", _rr("gt", 100, "A")),
    # the dates
    ("dates reversed", "ZZZZ outperforms SPY by more than 100 bps from 2026-12-01 to 2026-11-24.", _GT100),
    ("a third date", f"ZZZZ outperforms SPY by more than 100 bps {_W}, measured again on 2026-12-31.", _GT100),
    # two-sided wording beside the one-sided words
    ("+-", f"ZZZZ underperforms SPY by more than 300 bps (+-3%) {_W}.", _LT300),
    ("plus-minus", f"ZZZZ underperforms SPY by more than 300 bps (plus-minus 3%) {_W}.", _LT300),
    ("give or take", f"ZZZZ underperforms SPY by more than 300 bps, give or take, {_W}.", _LT300),
    ("in line with", f"ZZZZ trades in line with SPY; underperforms SPY by more than 300 bps is the miss case, {_W}.", _LT300),
    ("three percent", f"ZZZZ stays within three percent of SPY; it underperforms SPY by more than 300 bps otherwise, {_W}.", _LT300),
    ("either side", f"ZZZZ underperforms SPY by more than 300 bps on either side {_W}.", _LT300),
    ("a 3% band", f"ZZZZ stays inside a 3% band; underperforms SPY by more than 300 bps {_W}.", _LT300),
    ("flat, range", f"ZZZZ is flat (range 300 bps); underperforms SPY by more than 300 bps {_W}.", _LT300),
    ("abs()", f"|ZZZZ - SPY| underperforms SPY by more than 300 bps {_W}.", _LT300),
    ("in absolute terms", f"In absolute terms ZZZZ underperforms SPY by more than 300 bps {_W}.", _LT300),
    ("out- or underperforms", f"ZZZZ moves, i.e. out- or underperforms SPY, by more than 300 bps {_W}.", _LT300),
    ("w/in", f"ZZZZ stays w/in 3% of SPY; underperforms SPY by more than 300 bps otherwise {_W}.", _LT300),
    # a rise worded as a drawdown, and other drawdown readings
    ("a rally", "ZZZZ rises 5% or more above its lowest close from 2026-11-24 to 2026-12-24.", _dd()),
    ("gains", "ZZZZ gains 5% or more from 2026-11-24 to 2026-12-24.", _dd()),
    ("point to point", "ZZZZ falls 5% or more in total from 2026-11-24 to 2026-12-24.", _dd()),
    ("less than, or more", "ZZZZ falls less than 5%, or more precisely stays flat, from 2026-11-24 to 2026-12-24.", _dd()),
]


@pytest.mark.parametrize("statement,resolver", [(s, r) for _, s, r in ADVERSARIAL],
                         ids=[label for label, _, _ in ADVERSARIAL])
def test_the_reviewers_adversarial_pairs_are_refused(statement, resolver):
    assert _why(statement, resolver) is not None
    assert _call(statement, resolver)[0] is None


def test_the_labels_name_a_refusal_and_never_grant_one():
    """The word patterns left in the schema only label an already-refused statement."""
    for _, statement, resolver in ADVERSARIAL:
        code = rejection_code(_why(statement, resolver))
        assert code in ("negated_statement", "band_statement_one_sided_resolver",
                        "statement_missing_symbol", "statement_missing_date",
                        "statement_not_canonical", "resolver_symbol_not_the_issuer"), code


# ── the resolver's subject is the document's issuer; two different symbols ─────────────
@pytest.mark.parametrize("resolver", [
    _rr("gt", 100, "TSLA"),                   # a claim about another company
    _rr("gt", 100, "SPY", "ZZZZ"),            # the two symbols swapped
    _px(symbol="TSLA"), _dd(symbol="TSLA"),
    _rr("within", 300, "zzzz"),               # not a ticker as written, either
])
def test_a_claim_about_another_symbol_than_the_documents_is_refused(resolver):
    """Each with its OWN canonical sentence: the statement and the resolver agree with each
    other and are still not about this filing's issuer."""
    statement = canonical_statement(resolver)
    why = _why(statement, resolver)
    assert why and why.split(":")[0] in ("resolver_symbol_not_the_issuer",
                                         "symbol_not_a_ticker"), why
    call, reason = _call(statement, resolver)
    # (through the whole schema the swapped pair is met first by the prediction's own
    # validator, which knows no issuer: its "benchmark" is ZZZZ, and that is not one)
    assert call is None and rejection_code(reason) in (
        "resolver_symbol_not_the_issuer", "symbol_not_a_ticker", "resolver_benchmark_not_allowed")
    if resolver.get("symbol_a", resolver.get("symbol")) in ("TSLA",):
        assert _why(statement, resolver, symbol="TSLA") is None      # it IS fine in TSLA's filing


@pytest.mark.parametrize("op,m", [("within", 50), ("outside", 50), ("gt", 0), ("lte", 0)])
def test_a_symbol_is_not_compared_with_itself(op, m):
    resolver = _rr(op, m, "ZZZZ", "ZZZZ")
    why = _why(canonical_statement(resolver), resolver)
    assert why and why.startswith("resolver_same_symbol_both_sides"), why
    assert prediction_problem(canonical_statement(resolver), resolver) == why  # no call needed


def test_the_issuer_rule_through_the_real_service(tmp_path):
    """A reply whose claim is about TSLA, inside ZZZZ's filing: no call, nothing in the
    ledger, and the refusal is counted under its own code."""
    resolver = _rr("gt", 100, "TSLA")
    payload = {"event_type": "earnings_result", "materiality": 0.6, "direction": "bullish",
               "rationale": "Synthetic.",
               "predictions": [{"statement": canonical_statement(resolver), "probability": 0.4,
                                "horizon": "5 trading days", "resolver": resolver}]}
    doc = EventDocument(document_ref="0000000000-26-000001#2.02", source="8k", symbol="ZZZZ",
                        file_date=FILED, item_code="2.02", text=BODY)
    res = run_event_call(
        doc, as_of=AS_OF, prompt_path=str(PROMPT_V2),
        model_call=lambda p, b, m: {"text": json.dumps(payload), "model_id_served": "m",
                                    "usage": {}},
        governor=CostGovernor(GovernorConfig(), str(tmp_path / "spend.jsonl")),
        model_id_requested="m", prompt_version="event_interpreter/v2",
        projected_cost_usd=0.01, raw_dir=str(tmp_path / "raw"),
        ledger_path=tmp_path / "event_calls.jsonl", now_iso=f"{AS_OF}T21:00:00")
    assert res.call is None and res.status.startswith("invalid:")
    assert rejection_code(res.status.split("invalid:", 1)[1]) == "resolver_symbol_not_the_issuer"
    assert not (tmp_path / "event_calls.jsonl").exists()


# ── the margin's sign is the one the verb implies ──────────────────────────────────────
@pytest.mark.parametrize("op,m", [("gt", -100), ("gte", -100), ("lt", 100), ("lte", 100)])
def test_the_sentence_of_a_wrong_signed_margin_is_refused(op, m):
    """`gt, -100` is scored d > -1 %; its sentence prints "by more than 100 bps"."""
    resolver = _rr(op, m)
    why = _why(canonical_statement(resolver), resolver)
    assert why and why.startswith("margin_sign_not_allowed"), why


# ── the numbers in the sentence are the resolver's, exactly ────────────────────────────
@pytest.mark.parametrize("value,text", [
    (100, "100"), (100.0, "100"), (12.5, "12.5"), (0, "0"), (-0.0, "0"), (0.0001, "0.0001"),
    (1e9, "1000000000"), (1234.5678, "1234.5678"), (712345.67, "712345.67"), (1e-7, "0.0000001"),
    (0.1 + 0.2, "0.30000000000000004"), (10 ** 20, "100000000000000000000"),
])
def test_a_number_is_written_out_exactly(value, text):
    assert eh.plain_number(value) == text
    assert float(text) == float(value)                     # it reads back as the same number


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), True, "100", None])
def test_there_is_no_text_for_what_is_not_a_finite_number(bad):
    with pytest.raises(ValueError):
        eh.plain_number(bad)


def test_a_rounded_number_is_not_the_resolvers_number():
    """`{x:g}` wrote 1234.5678 as 1234.57 — a sentence about a different level."""
    resolver = _px(level=1234.5678)
    assert canonical_statement(resolver) == "ZZZZ closes at or above 1234.5678 on 2026-12-31."
    assert _why(canonical_statement(resolver), resolver) is None
    why = _why("ZZZZ closes at or above 1234.57 on 2026-12-31.", resolver)
    assert why and why.startswith("statement_not_canonical"), why
    assert "1234.5678" in eh.render_claim(resolver, AS_OF)
