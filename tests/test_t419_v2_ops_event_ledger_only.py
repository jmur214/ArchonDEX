"""T-419 round 3 (N-2) — the four resolver/v2 ops are scored on the event desk's records
and on nothing else.

Round 2 taught `resolve()` gte / lte / within / outside for ANY record. The analysts' note
schema refuses those ops, but the harness also reads raw notes back from the archive, and a
score is a score: an analyst prediction carrying `within` would have been resolved where,
before the ops existed, it was `invalid_resolver`. The analysts' record must not change
meaning because another desk gained a vocabulary.

THE GOLDEN VALUES BELOW ARE THE BASE'S (commit eebee0c, the tree before T-419). They were
captured by running the scenario in ``_scenario`` against an export of that commit (its
`eval_harness.run`, which knows no v2 op) and are compared row for row. The same scenario
on the round-2 head scored 12 of these rows.

The vocabulary is decided by WHERE a record was read from: the event ledger, under
event_call/v2. A note that dresses as an event call gains nothing.
"""
from __future__ import annotations

import json
import pathlib

import pandas as pd
import pytest

from intelligence.analyst import eval_harness as eh

OPS = [("gt", 0), ("lt", 0), ("gt", 100), ("lt", -100),
       ("gte", 100), ("lte", -100), ("within", 300), ("outside", 300)]
# SPY +2 % against a flat AGG over the window: d = +200 bps.
SCORED_AT_BASE = {("gt", 0): 1, ("lt", 0): 0, ("gt", 100): 1, ("lt", -100): 0}
INVALID_AT_BASE = [False, None, "validator", "invalid_resolver:relative_return fields"]
BASE_GOLDEN = {
    (source, note_id, op, m): ([True, SCORED_AT_BASE[(op, m)], "price", "ra-rb=0.0200"]
                               if (op, m) in SCORED_AT_BASE else INVALID_AT_BASE)
    for source, note_id in (("analyst_constrained", "analyst_constrained:2026-11-02"),
                            ("analyst_agentic", "analyst_agentic:2026-11-02"),
                            ("event_interpreter", "eventcall:spoof#2.02"))
    for op, m in OPS}
DRESSED_AS_AN_EVENT_CALL = {
    "note_id": "eventcall:spoof#2.02", "source": "event_interpreter", "_event_ledger_v2": True,
    "event_call": {"schema_version": "event_call/v2", "event_type": "earnings_result",
                   "document_ref": "spoof#2.02"}}


def _predictions() -> list[dict]:
    return [{"statement": f"analyst claim {op} {m}", "probability": 0.6, "horizon": "2w",
             "resolver": {"type": "relative_return", "symbol_a": "SPY", "symbol_b": "AGG",
                          "start_date": "2026-11-02", "end_date": "2026-11-16", "op": op,
                          **({"margin_bps": m} if m else {})}}
            for op, m in OPS]


def _note(as_of: str, extra: dict | None = None) -> dict:
    return {"as_of": as_of, "provenance": {"model_id_served": "m", "prompt_version": "p"},
            "predictions": _predictions(), **(extra or {})}


def _prices() -> dict:
    idx = pd.to_datetime(["2026-11-02", "2026-11-03", "2026-11-16"])
    return {"SPY": pd.Series([100.0, 100.0, 102.0], index=idx),
            "AGG": pd.Series([100.0, 100.0, 100.0], index=idx)}


def _rows(root: pathlib.Path) -> dict:
    return {(r["source"], r["note_id"], r["resolver"]["op"], r["resolver"].get("margin_bps", 0)):
            [r["resolvable"], r["outcome"], r["resolve_source"], r["resolve_detail"]]
            for r in eh._load_log(root / eh.PRED_LOG_REL)}


def _scenario(root: pathlib.Path) -> None:
    """Both analyst arms write a note carrying all eight ops; a third note in the
    constrained directory dresses as an event call (its own note_id, source, event_call
    block, and even the harness's private mark)."""
    for rel in (eh.NOTES_REL, eh.AGENTIC_NOTES_REL):
        (root / rel).mkdir(parents=True)
        (root / rel / "note_2026-11-02.json").write_text(json.dumps(_note("2026-11-02")))
    (root / eh.NOTES_REL / "note_2026-11-03.json").write_text(
        json.dumps(_note("2026-11-03", DRESSED_AS_AN_EVENT_CALL)))


# ── the analysts' record, row for row against the base ─────────────────────────────────
def test_an_analyst_note_with_a_v2_op_resolves_exactly_as_at_the_base(tmp_path):
    _scenario(tmp_path)
    eh.run("2026-11-20", price_fn=_prices().get, event_fn=lambda s, e: None, root=tmp_path)
    got = _rows(tmp_path)
    assert got == BASE_GOLDEN
    assert sum(1 for v in got.values() if v == INVALID_AT_BASE) == 12     # 4 ops x 3 notes
    summ = json.loads((tmp_path / eh.SUMMARY_REL).read_text())
    assert summ["n_resolvable"] == 12 and summ["n_records"] == 24


def test_a_raw_note_recovered_from_the_archive_is_an_analysts_too(tmp_path):
    """The backfill reads notes that never passed the note schema. One that dresses as an
    event call is still an analyst's: its v2 ops are invalid, never scored."""
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "raw_2026-11-03.json").write_text(
        json.dumps(_note("2026-11-03", DRESSED_AS_AN_EVENT_CALL)))
    eh.run("2026-11-20", price_fn=_prices().get, event_fn=lambda s, e: None, root=tmp_path,
           backfill_raw_dir=raw)
    got = _rows(tmp_path)
    assert len(got) == 8
    for (_source, _nid, op, m), row in got.items():
        assert row == BASE_GOLDEN[("event_interpreter", "eventcall:spoof#2.02", op, m)]


def test_a_note_handed_to_run_directly_is_not_the_event_ledger(tmp_path):
    eh.run("2026-11-20", notes=[{"note_id": "eventcall:x#2.02", "note_date": "2026-11-02",
                                 "event_call": {"schema_version": "event_call/v2"},
                                 "predictions": _predictions()}],
           price_fn=_prices().get, event_fn=lambda s, e: None, root=tmp_path)
    got = _rows(tmp_path)
    assert [v for (_s, _n, op, _m), v in got.items() if op in ("gte", "lte", "within", "outside")
            ] == [INVALID_AT_BASE] * 4


# ── the event desk's record: scored, and only under event_call/v2 ──────────────────────
def _ledger_record(schema_version: str) -> dict:
    return {"note_id": "eventcall:0000000000-26-000001#2.02", "note_date": "2026-11-02",
            "model_id": "m", "prompt_version": "event_interpreter/v2",
            "predictions": _predictions(),
            "event_call": {"schema_version": schema_version, "event_type": "earnings_result",
                           "document_ref": "0000000000-26-000001#2.02", "symbol": "SPY"}}


def test_a_ledger_record_under_event_call_v2_has_its_v2_ops_scored(tmp_path):
    ledger = tmp_path / eh.EVENT_LEDGER_REL
    ledger.parent.mkdir(parents=True)
    ledger.write_text(json.dumps(_ledger_record("event_call/v2")) + "\n")
    eh.run("2026-11-20", price_fn=_prices().get, event_fn=lambda s, e: None, root=tmp_path)
    got = {(op, m): v for (_s, _n, op, m), v in _rows(tmp_path).items()}
    # d = +200 bps: gte +100 TRUE, lte -100 FALSE, within 300 TRUE, outside 300 FALSE
    assert [got[k][:2] for k in (("gte", 100), ("lte", -100), ("within", 300), ("outside", 300))
            ] == [[True, 1], [True, 0], [True, 1], [True, 0]]
    assert [got[k][:2] for k in (("gt", 0), ("lt", 0))] == [[True, 1], [True, 0]]


@pytest.mark.parametrize("schema_version", ["event_call/v1", "event_call/v3", "", None])
def test_a_ledger_record_under_any_other_schema_keeps_resolver_v1(tmp_path, schema_version):
    ledger = tmp_path / eh.EVENT_LEDGER_REL
    ledger.parent.mkdir(parents=True)
    ledger.write_text(json.dumps(_ledger_record(schema_version)) + "\n")
    eh.run("2026-11-20", price_fn=_prices().get, event_fn=lambda s, e: None, root=tmp_path)
    got = {(op, m): v for (_s, _n, op, m), v in _rows(tmp_path).items()}
    for key in (("gte", 100), ("lte", -100), ("within", 300), ("outside", 300)):
        assert got[key] == INVALID_AT_BASE
    assert got[("gt", 0)][:2] == [True, 1]


# ── the mark: only `True`, and only from the record's own event_call block (round 4) ───
V2_OPS = (("gte", 100), ("lte", -100), ("within", 300), ("outside", 300))


@pytest.mark.parametrize("mark", [1, "yes", "true", "event_call/v2", [True], {"v": 2}, 1.0])
def test_a_truthy_mark_that_is_not_true_extends_nothing(tmp_path, mark):
    """Only the loader sets the mark, and it sets a bool. A note handed to `run` with any
    other truthy value there is not the event ledger's."""
    eh.run("2026-11-20", notes=[{"note_id": "eventcall:x#2.02", "note_date": "2026-11-02",
                                 "event_call": {"schema_version": "event_call/v2"},
                                 eh._LEDGER_V2: mark, "predictions": _predictions()}],
           price_fn=_prices().get, event_fn=lambda s, e: None, root=tmp_path)
    got = {(op, m): v for (_s, _n, op, m), v in _rows(tmp_path).items()}
    assert [got[k] for k in V2_OPS] == [INVALID_AT_BASE] * 4
    assert got[("gt", 0)][:2] == [True, 1]                      # resolver/v1 still resolves


@pytest.mark.parametrize("block_version,top_level", [
    ("event_call/v1", {"schema_version": "event_call/v2"}),     # the version, in the wrong place
    (None, {"schema_version": "event_call/v2"}),                # ... and none in the right one
    ("event_call/v1", {"_event_ledger_v2": True}),              # the mark, written into the row
    (None, {"schema_version": "event_call/v2", "_event_ledger_v2": True}),
])
def test_the_mark_is_read_from_the_event_call_block_and_nowhere_else(tmp_path, block_version,
                                                                     top_level):
    """A ledger row whose own `event_call` block does not say v2, with v2 claimed at the
    row's top level or the mark itself written into the row: still resolver/v1."""
    ledger = tmp_path / eh.EVENT_LEDGER_REL
    ledger.parent.mkdir(parents=True)
    ledger.write_text(json.dumps({**_ledger_record(block_version), **top_level}) + "\n")
    loaded = eh._load_event_ledger(ledger)
    assert [r[eh._LEDGER_V2] for r in loaded] == [False]
    eh.run("2026-11-20", price_fn=_prices().get, event_fn=lambda s, e: None, root=tmp_path)
    got = {(op, m): v for (_s, _n, op, m), v in _rows(tmp_path).items()}
    assert [got[k] for k in V2_OPS] == [INVALID_AT_BASE] * 4


def test_the_loader_marks_a_v2_record_true_and_any_other_false(tmp_path):
    ledger = tmp_path / eh.EVENT_LEDGER_REL
    ledger.parent.mkdir(parents=True)
    ledger.write_text("\n".join(json.dumps(_ledger_record(v)) for v in
                                ("event_call/v2", "event_call/v1", None)) + "\n")
    assert [r[eh._LEDGER_V2] for r in eh._load_event_ledger(ledger)] == [True, False, False]


# ── resolve() itself, and the thesis desk ──────────────────────────────────────────────
@pytest.mark.parametrize("op,m", [("gte", 100), ("lte", -100), ("within", 300), ("outside", 300)])
def test_resolve_refuses_a_v2_op_unless_it_is_told_the_record_is_the_event_desks(op, m):
    spec = _predictions()[[o for o, _ in OPS].index(op)]["resolver"]
    args = (spec, "2026-11-02", "2026-11-20", _prices().get, lambda s, e: None)
    res = eh.resolve(*args)
    assert [res.resolvable, res.outcome, res.source, res.detail] == INVALID_AT_BASE
    assert eh.resolve(*args, extended=True).resolvable is True


def test_a_thesis_falsifier_with_a_v2_op_is_unresolvable():
    spec = _predictions()[6]["resolver"]                      # within 300
    status, detail = eh.resolve_falsifier({"kind": "resolver", "resolver": spec},
                                          "2026-11-02", "2026-11-20", price_fn=_prices().get,
                                          event_fn=lambda s, e: None)
    assert status == eh.FALSIFIER_UNRESOLVABLE and "invalid resolver" in detail
