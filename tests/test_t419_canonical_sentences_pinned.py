"""T-419 round 4 (RQ-1) — the eleven canonical sentences, pinned.

An event statement is accepted only if it EQUALS its resolver's sentence, so the sentences
are the contract — and nothing fixed them. Two mutants survived the round-3 suite:

  * the `lte` sentence rewritten to read like `lt` ("underperforms by more than"): every
    test compared a statement with `canonical_statement(...)` itself, so a wrong sentence
    agreed with itself;
  * the margin-sign rule loosened from `m < 0` to `m < -1`: `gt` with a margin of -0.5 was
    accepted as "outperforms by more than 0.5 bps" while being scored as d > -0.5 bps.

Here each sentence is written out as a literal, compared with what `canonical_statement`
renders AND with the row of the v2 prompt's table that the model reads; the eleven are
pairwise distinct; and the sign rule is exercised at margins of 0.5 and 1e-9.
"""
from __future__ import annotations

import itertools
import pathlib
import re

import pytest

from intelligence.analyst import eval_harness as eh
from intelligence.event_call.event_schema import canonical_statement, prediction_problem

CHECKOUT = pathlib.Path(__file__).resolve().parents[1]
PROMPT = (CHECKOUT / "config" / "prompts" / "event_interpreter" / "v2.txt").read_text()
AS_OF, FILED = "2026-11-24", "2026-11-20"

# (resolver type, op or (mode, direction)) -> the sentence, values as the prompt names them
PINNED = {
    ("relative_return", "gt"): "A outperforms B by more than M bps from START to END.",
    ("relative_return", "gte"): "A outperforms B by at least M bps from START to END.",
    ("relative_return", "lt"): "A underperforms B by more than M bps from START to END.",
    ("relative_return", "lte"): "A underperforms B by at least M bps from START to END.",
    ("relative_return", "within"): "A's return is within M bps of B's from START to END.",
    ("relative_return", "outside"): "A's return is outside M bps of B's from START to END.",
    ("price_above", ("terminal", "above")): "S closes at or above LEVEL on BY_DATE.",
    ("price_above", ("terminal", "below")): "S closes at or below LEVEL on BY_DATE.",
    ("price_above", ("touch", "above")):
        "S closes at or above LEVEL on at least one day through BY_DATE.",
    ("price_above", ("touch", "below")):
        "S closes at or below LEVEL on at least one day through BY_DATE.",
    ("dd_exceeds", None): "S falls T% or more below its highest close from START to END.",
}
# what each op scores, as the prompt's table prints it and as the harness computes it
COMPARISON = {"gt": "d >  margin", "gte": "d >= margin", "lt": "d <  margin",
              "lte": "d <= margin", "within": "|d| <= margin", "outside": "|d| >  margin"}


def _rr(op: str, margin: float) -> dict:
    return {"type": "relative_return", "symbol_a": "ZZZZ", "symbol_b": "SPY",
            "start_date": "2026-11-24", "end_date": "2026-12-01", "op": op, "margin_bps": margin}


def _rendered(key: tuple) -> str:
    """`canonical_statement` for one of the eleven, with its values replaced by the
    prompt's placeholder names."""
    kind, sub = key
    if kind == "relative_return":
        r = _rr(sub, -150 if sub in ("lt", "lte") else 150)
        swaps = (("ZZZZ", "A"), ("SPY", "B"), ("150", "M"), ("2026-11-24", "START"),
                 ("2026-12-01", "END"))
    elif kind == "price_above":
        r = {"type": "price_above", "symbol": "ZZZZ", "level": 35, "direction": sub[1],
             "by_date": "2026-12-31", "mode": sub[0]}
        swaps = (("ZZZZ", "S"), ("35", "LEVEL"), ("2026-12-31", "BY_DATE"))
    else:
        r = {"type": "dd_exceeds", "symbol": "ZZZZ", "threshold_pct": 5,
             "start_date": "2026-11-24", "end_date": "2026-12-24"}
        swaps = (("ZZZZ", "S"), ("5%", "T%"), ("2026-11-24", "START"), ("2026-12-24", "END"))
    text = canonical_statement(r)
    for old, new in swaps:
        text = text.replace(old, new)
    return text


def _prompt_row(key: tuple) -> str:
    """The one line of the v2 prompt that gives this resolver's sentence."""
    kind, sub = key
    if kind == "relative_return":
        shape = rf'"{sub}"\s+\|?d\|?\s'             # a table row: "op"   d <= margin   …
    elif kind == "price_above":
        shape = rf"{sub[0]}, {sub[1]}:\s"
    else:
        shape = r'"S falls'
    rows = [ln.strip() for ln in PROMPT.splitlines() if re.match(shape, ln.strip())]
    assert len(rows) == 1, (key, rows)
    return rows[0]


@pytest.mark.parametrize("key", list(PINNED), ids=[f"{k[0]}:{k[1]}" for k in PINNED])
def test_each_sentence_is_the_pinned_one_and_the_one_the_prompt_prints(key):
    assert _rendered(key) == PINNED[key]
    row = _prompt_row(key)
    assert row.endswith(f'"{PINNED[key]}"'), row
    assert row.count('"' + PINNED[key] + '"') == 1


def test_there_are_eleven_sentences_and_no_two_are_the_same():
    assert len(PINNED) == 11
    assert len(set(PINNED.values())) == 11
    assert len({_rendered(k) for k in PINNED}) == 11
    # the six relative_return sentences stay distinct with real values filled in
    six = [canonical_statement(_rr(op, -150 if op in ("lt", "lte") else 150))
           for op in eh.RELATIVE_RETURN_OPS]
    assert len(set(six)) == 6
    for a, b in itertools.combinations(six, 2):
        assert a != b


@pytest.mark.parametrize("op", list(COMPARISON))
def test_the_prompts_row_states_the_comparison_the_harness_makes(op):
    """The table's middle column ("d <= margin") against `relative_return_holds`, at the
    margin and one step either side of it."""
    row = _prompt_row(("relative_return", op))
    assert re.match(rf'"{op}"\s+{re.escape(COMPARISON[op])}\s', row), row
    m = 0.01
    want = {"gt": lambda d: d > m, "gte": lambda d: d >= m, "lt": lambda d: d < m,
            "lte": lambda d: d <= m, "within": lambda d: abs(d) <= m,
            "outside": lambda d: abs(d) > m}[op]
    for d in (-0.02, -0.01, 0.0, 0.005, 0.01, 0.02):
        assert eh.relative_return_holds(op, d, m) is want(d), (op, d)


def test_the_sentence_of_each_op_says_what_that_op_scores():
    """`gt` and `lte` differ from `gte` and `lt` only in "more than" / "at least": the strict
    ops say "more than", the inclusive ones "at least"; the verb follows the side."""
    words = {op: PINNED[("relative_return", op)] for op in eh.RELATIVE_RETURN_OPS}
    assert "outperforms" in words["gt"] and "more than" in words["gt"]
    assert "outperforms" in words["gte"] and "at least" in words["gte"]
    assert "underperforms" in words["lt"] and "more than" in words["lt"]
    assert "underperforms" in words["lte"] and "at least" in words["lte"]
    assert "within" in words["within"] and "outside" in words["outside"]


# ── the margin's sign, at margins a loosened rule would let through ────────────────────
def _why(resolver: dict) -> str | None:
    return prediction_problem(canonical_statement(resolver), resolver, as_of=AS_OF,
                              file_date=FILED, symbol="ZZZZ")


@pytest.mark.parametrize("op,margin", [
    ("gt", -0.5), ("gt", -1e-9), ("gt", -1), ("gte", -0.5), ("gte", -1e-9), ("gte", -1),
    ("lt", 0.5), ("lt", 1e-9), ("lt", 1), ("lte", 0.5), ("lte", 1e-9), ("lte", 1),
])
def test_a_margin_of_the_wrong_sign_is_refused_however_small(op, margin):
    """`gt, -0.5` is scored d > -0.5 bps; its sentence reads "outperforms by more than 0.5
    bps". Refused at any size, not from 1 bp."""
    why = _why(_rr(op, margin))
    assert why and why.startswith("margin_sign_not_allowed"), why


@pytest.mark.parametrize("op,margin", [
    ("gt", 0.5), ("gt", 1e-9), ("gt", 0), ("gte", 0.5), ("gte", 1e-9), ("gte", 0),
    ("lt", -0.5), ("lt", -1e-9), ("lt", 0), ("lte", -0.5), ("lte", -1e-9), ("lte", -0.0),
])
def test_a_margin_of_the_right_sign_is_accepted_however_small(op, margin):
    assert _why(_rr(op, margin)) is None
    if margin:
        assert f"{abs(margin):.10f}".rstrip("0").rstrip(".") in canonical_statement(_rr(op, margin))
