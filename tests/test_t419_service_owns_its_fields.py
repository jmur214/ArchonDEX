"""T-419 round 3 (R-2) — a reply cannot overwrite what the service knows.

`run_event_call` filled as_of, source, document_ref, symbol and file_date with
`payload.setdefault(...)`, so a reply that carried its own value KEPT it. The reviewer
drove three consequences through the real service:
  * its own as_of / file_date moved the dates the expiry and window rules are checked
    against — a window that closed ten days before the call was accepted and logged under
    the reply's date;
  * its own symbol put the ledger row under another company;
  * its own document_ref went into the idempotency set in place of the real one, so the
    real document is called and paid for again on every run.

The five fields are now assigned from the service, and a reply that states a different
value for any of them is refused under its own code (`reply_overrides_service_field`).
No model is called here.
"""
from __future__ import annotations

import json
import pathlib

import pytest

from intelligence.analyst.cost_governor import CostGovernor, GovernorConfig
from intelligence.event_call.eightk_feed import EventDocument
from intelligence.event_call.event_schema import canonical_statement, rejection_code
from intelligence.event_call.event_service import (OVERRIDE_CODE, load_seen, run_event_call,
                                                   service_owned_fields)
from intelligence.event_call.run_forward import reason_counts

CHECKOUT = pathlib.Path(__file__).resolve().parents[1]
PROMPT_V2 = CHECKOUT / "config" / "prompts" / "event_interpreter" / "v2.txt"
AS_OF, FILED, REF = "2026-11-30", "2026-11-27", "0000000000-26-000001#2.02"
BODY = "Synthetic paraphrase: the board approved a tender offer at $35.00 per share."


def _rr(a: str = "ZZZZ", start: str = "2026-11-27", end: str = "2026-12-04") -> dict:
    return {"type": "relative_return", "symbol_a": a, "symbol_b": "SPY", "start_date": start,
            "end_date": end, "op": "gt", "margin_bps": 100}


def _payload(resolver: dict, **top) -> dict:
    return {"event_type": "earnings_result", "materiality": 0.6, "direction": "bullish",
            "rationale": "Synthetic.",
            "predictions": [{"statement": canonical_statement(resolver), "probability": 0.6,
                             "horizon": "5 trading days", "resolver": resolver}], **top}


def _serve(tmp: pathlib.Path, payload: dict, ref: str = REF):
    doc = EventDocument(document_ref=ref, source="8k", symbol="ZZZZ", file_date=FILED,
                        item_code="2.02", text=BODY)
    return run_event_call(
        doc, as_of=AS_OF, prompt_path=str(PROMPT_V2),
        model_call=lambda p, b, m: {"text": json.dumps(payload),
                                    "model_id_served": "claude-haiku-4-5-20251001",
                                    "usage": {"cost_usd": 0.001}},
        governor=CostGovernor(GovernorConfig(), str(tmp / "spend.jsonl")),
        model_id_requested="claude-haiku-4-5-20251001", prompt_version="event_interpreter/v2",
        projected_cost_usd=0.01, raw_dir=str(tmp / "raw"),
        ledger_path=tmp / "event_calls.jsonl", now_iso=f"{AS_OF}T21:00:00")


def _refused_for(res, *fields: str) -> None:
    assert res.call is None and res.ledger_record is None
    assert res.status == f"invalid:{OVERRIDE_CODE}: {', '.join(sorted(fields))}", res.status
    assert rejection_code(res.status.split("invalid:", 1)[1]) == OVERRIDE_CODE
    assert pathlib.Path(res.raw_path).exists()               # the reply is still archived


# ── each of the five fields ────────────────────────────────────────────────────────────
@pytest.mark.parametrize("field,value", [
    ("as_of", "2026-11-09"), ("as_of", "2026-12-01"), ("file_date", "2026-11-09"),
    ("symbol", "TSLA"), ("symbol", "zzzz"), ("document_ref", "something-else#9.99"),
    ("source", "special_situation"), ("as_of", None), ("symbol", ""), ("file_date", 20261127),
])
def test_a_reply_that_states_another_value_for_a_service_field_is_refused(tmp_path, field, value):
    res = _serve(tmp_path, _payload(_rr(), **{field: value}))
    _refused_for(res, field)
    assert not (tmp_path / "event_calls.jsonl").exists()


def test_the_five_fields_are_exactly_these():
    doc = EventDocument(document_ref=REF, source="8k", symbol="ZZZZ", file_date=FILED,
                        item_code="2.02", text=BODY)
    assert service_owned_fields(doc, AS_OF) == {
        "as_of": AS_OF, "source": "8k", "document_ref": REF, "symbol": "ZZZZ",
        "file_date": FILED}


def test_a_reply_that_repeats_the_services_values_is_accepted(tmp_path):
    """The bundle shows the model all five; echoing them back is not an override."""
    res = _serve(tmp_path, _payload(_rr(), as_of=AS_OF, source="8k", document_ref=REF,
                                    symbol="ZZZZ", file_date=FILED))
    assert res.status == "ok", res.status
    block = res.ledger_record["event_call"]
    assert (res.ledger_record["note_date"], block["symbol"], block["document_ref"],
            block["file_date"], block["source"]) == (AS_OF, "ZZZZ", REF, FILED, "8k")


def test_a_reply_that_leaves_them_out_gets_the_services_values(tmp_path):
    res = _serve(tmp_path, _payload(_rr()))
    assert res.status == "ok", res.status
    assert {k: res.call[k] for k in ("as_of", "source", "document_ref", "symbol", "file_date")
            } == {"as_of": AS_OF, "source": "8k", "document_ref": REF, "symbol": "ZZZZ",
                  "file_date": FILED}


# ── the reviewer's three attacks ───────────────────────────────────────────────────────
def test_a_reply_cannot_backdate_the_call_to_pass_an_expired_window(tmp_path):
    """Window 2026-11-10 .. 11-20, called 2026-11-30: over ten days before the call. With
    the reply's own as_of and file_date (2026-11-09) every date rule passed."""
    expired = _rr(start="2026-11-10", end="2026-11-20")
    res = _serve(tmp_path, _payload(expired, as_of="2026-11-09", file_date="2026-11-09"))
    _refused_for(res, "as_of", "file_date")
    plain = _serve(tmp_path, _payload(expired))              # and without the override:
    assert plain.call is None                                # refused by the date rules
    assert rejection_code(plain.status.split("invalid:", 1)[1]) in (
        "window_starts_before_file_date", "expiry_not_after_as_of")
    assert not (tmp_path / "event_calls.jsonl").exists()


def test_a_reply_cannot_file_its_row_under_another_company(tmp_path):
    res = _serve(tmp_path, _payload(_rr("TSLA"), symbol="TSLA"))
    _refused_for(res, "symbol")
    assert not (tmp_path / "event_calls.jsonl").exists()


def test_a_reply_cannot_poison_the_idempotency_set(tmp_path):
    """The set of documents already called is read back from the ledger. A row carrying the
    reply's document_ref left the real one out of it, so the real document was called and
    paid for again on every run."""
    res = _serve(tmp_path, _payload(_rr(), document_ref="something-else#9.99"))
    _refused_for(res, "document_ref")
    assert load_seen(tmp_path / "event_calls.jsonl") == set()
    ok = _serve(tmp_path, _payload(_rr()))                   # an honest reply for the same document
    assert ok.status == "ok"
    assert load_seen(tmp_path / "event_calls.jsonl") == {REF}
    assert ok.ledger_record["note_id"] == f"eventcall:{REF}"


# ── what the model never could set stays the service's ─────────────────────────────────
def test_provenance_usage_and_the_document_hash_are_the_services(tmp_path):
    res = _serve(tmp_path, _payload(_rr(), provenance={"prompt_version": "made-up"},
                                    usage={"cost_usd": 0}, input_document_sha256="f" * 64))
    assert res.status == "ok", res.status
    assert res.call["provenance"]["prompt_version"] == "event_interpreter/v2"
    assert res.call["usage"]["cost_usd"] == 0.001
    assert res.call["input_document_sha256"] != "f" * 64


# ── counted by its own cause ───────────────────────────────────────────────────────────
def test_the_days_count_names_the_override(tmp_path):
    statuses = [_serve(tmp_path / str(i), _payload(_rr(), **over)).status
                for i, over in enumerate(({"symbol": "TSLA"}, {"as_of": "2026-11-09"}, {}))]
    assert reason_counts(statuses, "invalid") == {OVERRIDE_CODE: 2}
