"""T-419 fault 1 — the event interpreter kept none of its replies.

`event_service.run_event_call` parsed the model's text with a bare `json.loads`. Every live
reply (109 of 109 from 2026-11-25 to 11-30, claude-haiku-4-5) came back as valid JSON inside
one markdown fence, so every one was recorded `invalid:not_json` and the forward ledger never
opened.

The parse now accepts a bare JSON object or exactly ONE fenced one, and nothing looser. These
tests drive the real entry points (`run_event_call`, `run_forward`) with the model stubbed:

  * three REAL archived replies (tests/fixtures/t419/event_replies_2026_11.json): each is
    now PARSED (no longer `not_json`) and then refused for what it says — the schema gate
    did not loosen. Since event_call/v2 (see test_t419_event_resolver_contract.py) all three
    are refusals: a "within ±3%" statement on a one-sided resolver, an invented resolver
    type, a null price level. An object that does meet v2, in the same wrapper, is accepted;
  * the strict edge of the parse: prose around the fence, two blocks, a half-open fence or a
    fenced non-object stay invalid;
  * the consequence a rejected reply had in the daily run: the document was paid for again
    the next morning.

CONTAMINATION RULE ([NN-AI-GATE]): no test here calls a model, and no real filing text is
stored — the document body is synthetic. The fixture holds model REPLIES only.
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib

import pandas as pd
import pytest

from intelligence.analyst.cost_governor import CostGovernor, GovernorConfig
from intelligence.event_call.eightk_feed import EventDocument
from intelligence.event_call.event_schema import rejection_code
from intelligence.event_call.event_service import load_seen, run_event_call
from intelligence.event_call.run_forward import run_forward

CHECKOUT = pathlib.Path(__file__).resolve().parents[1]
PROMPT = str(CHECKOUT / "config" / "prompts" / "event_interpreter" / "v2.txt")
FIXTURE = CHECKOUT / "tests" / "fixtures" / "t419" / "event_replies_2026_11.json"
REAL = {r["case"]: r for r in json.loads(FIXTURE.read_text())["replies"]}
BODY = ("Synthetic paraphrase for a parser test: the company furnished a press release "
        "announcing results for its fiscal quarter. No real filing text is stored here.")


def _reply(text: str, served: str = "claude-haiku-4-5-20251001", cost: float = 0.002):
    def _model(prompt_text: str, bundle_json: str, max_out: int) -> dict:
        return {"text": text, "model_id_served": served,
                "usage": {"input_tokens": 400, "output_tokens": 120, "cost_usd": cost}}
    return _model


def _gov(tmp_path: pathlib.Path) -> CostGovernor:
    return CostGovernor(GovernorConfig(monthly_budget_usd=30.0), str(tmp_path / "spend.jsonl"))


def _doc(ref: str = "0000000000-26-000001#2.02", sym: str = "ZZZZ", fd: str = "2026-11-24",
         item: str = "2.02") -> EventDocument:
    return EventDocument(document_ref=ref, source="8k", symbol=sym, file_date=fd,
                         item_code=item, event_class_hint="results_of_operations", text=BODY)


def _run(tmp_path: pathlib.Path, text: str, *, doc: EventDocument | None = None,
         as_of: str = "2026-11-25"):
    return run_event_call(doc or _doc(), as_of=as_of, prompt_path=PROMPT,
                          model_call=_reply(text), governor=_gov(tmp_path),
                          model_id_requested="claude-haiku-4-5-20251001",
                          prompt_version="event_interpreter/v2", projected_cost_usd=0.01,
                          raw_dir=str(tmp_path / "raw"),
                          ledger_path=tmp_path / "event_calls.jsonl",
                          now_iso=f"{as_of}T21:00:00")


def _real_doc(case: str) -> EventDocument:
    r = REAL[case]
    return _doc(ref=r["document_ref"], sym=r["symbol"], fd=r["file_date"], item=r["item_code"])


# An object that meets event_call/v2: the statement is its resolver's own sentence, and its
# window opens on the call date (2026-11-25), not on the filing date before it.
OBJECT = json.dumps({
    "event_type": "earnings_result", "materiality": 0.6, "direction": "bearish",
    "rationale": "Synthetic: results came in below the company's prior guidance.",
    "predictions": [{"statement": "ZZZZ underperforms SPY by more than 100 bps from "
                                  "2026-11-25 to 2026-12-15.", "probability": 0.58,
                     "horizon": "15 trading days",
                     "resolver": {"type": "relative_return", "symbol_a": "ZZZZ",
                                  "symbol_b": "SPY", "start_date": "2026-11-25",
                                  "end_date": "2026-12-15", "op": "lt", "margin_bps": -100}}],
    "suspected_prompt_injection": False}, indent=2)


# ── the real replies ───────────────────────────────────────────────────────────────────
def test_the_fixture_is_what_the_model_really_sent():
    """Every archived reply had this exact wrapper; the fixture must keep it byte for byte."""
    assert set(REAL) == {"band_on_one_sided_resolver", "invented_resolver_type",
                         "price_level_null"}
    for r in REAL.values():
        assert r["response"].startswith("```json\n{") and r["response"].endswith("}\n```")
        with pytest.raises(json.JSONDecodeError):
            json.loads(r["response"])                     # what the old parse was handed


def test_an_object_in_the_real_wrapper_is_accepted_and_opens_the_ledger(tmp_path):
    """The exact wrapper every live reply had — ```json, newline, object, newline, ``` —
    around an object that meets the contract. This was `invalid:not_json`."""
    text = f"```json\n{OBJECT}\n```"
    res = _run(tmp_path, text)
    assert res.status == "ok", res.status
    assert res.call["event_type"] == "earnings_result" and res.call["symbol"] == "ZZZZ"
    assert res.call["provenance"]["prompt_version"] == "event_interpreter/v2"
    ledger = tmp_path / "event_calls.jsonl"
    rec = json.loads(ledger.read_text().splitlines()[0])
    assert rec["note_id"] == "eventcall:0000000000-26-000001#2.02"
    assert rec["note_date"] == "2026-11-25" and len(rec["predictions"]) == 1
    assert load_seen(ledger) == {"0000000000-26-000001#2.02"}     # never called again
    # the raw archive still holds the reply exactly as sent, fence and all
    raw = json.loads(pathlib.Path(res.raw_path).read_text().splitlines()[0])
    assert raw["response"] == text


@pytest.mark.parametrize("case,first_reason", [
    # the service records the FIRST failing prediction's reason; these are prediction 0's
    ("band_on_one_sided_resolver", "band_statement_one_sided_resolver"),   # "within ±3%" on lt
    ("invented_resolver_type", "statement_missing_date"),      # (its invented type is #1)
    ("price_level_null", "band_statement_one_sided_resolver"),  # "within 3%" on gt (null is #1)
])
def test_the_real_replies_are_parsed_then_refused_for_what_they_say(tmp_path, case,
                                                                    first_reason):
    """Unfencing must not let a bad reply in. Each real reply now reaches the schema and is
    refused there, with a reason that names a prediction and a rule — where the record used
    to say `not_json` for all 109 (and, once unfenced, "1 validation error for EventCall")."""
    r = REAL[case]
    res = _run(tmp_path, r["response"], doc=_real_doc(case), as_of=r["as_of"])
    assert res.call is None and res.status.startswith("invalid:")
    assert res.status not in ("invalid:not_json", "invalid:not_an_object")
    assert "[predictions.0:" in res.status, res.status
    assert rejection_code(res.status.split("invalid:", 1)[1]) == first_reason, res.status
    assert not (tmp_path / "event_calls.jsonl").exists()  # no suspect record
    assert pathlib.Path(res.raw_path).exists()            # kept for forensics


# ── the strict edge ────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("text", [
    OBJECT,                                               # bare — as before
    f"```json\n{OBJECT}\n```",                            # the shape every live reply had
    f"```\n{OBJECT}\n```",                                # no language tag
    f"```JSON\n{OBJECT}\n```",
    f"\n\n  ```json\n{OBJECT}\n```  \n",                  # whitespace around the fence
    f"```json{OBJECT}```",                                # no newlines inside the fence
], ids=["bare", "json_fence", "plain_fence", "upper_tag", "padded", "tight"])
def test_one_object_bare_or_in_one_fence_is_accepted(tmp_path, text):
    res = _run(tmp_path, text)
    assert res.status == "ok", res.status
    assert len((tmp_path / "event_calls.jsonl").read_text().splitlines()) == 1


@pytest.mark.parametrize("text,status", [
    (f"Here is the event call:\n```json\n{OBJECT}\n```", "invalid:not_json"),
    (f"```json\n{OBJECT}\n```\nLet me know if you need anything else.", "invalid:not_json"),
    (f"```json\n{OBJECT}\n```\n```json\n{OBJECT}\n```", "invalid:not_json"),
    (f"```json\n{OBJECT}\n```\n\n```\nnotes\n```", "invalid:not_json"),
    (f"```json\n{OBJECT}", "invalid:not_json"),           # opened, never closed
    (f"{OBJECT}\n```", "invalid:not_json"),               # closed, never opened
    (f"```python\n{OBJECT}\n```", "invalid:not_json"),    # some other language
    (f"Here is the call: {OBJECT}", "invalid:not_json"),  # what a lenient parser would take
    (f"{OBJECT}\nThat is my call.", "invalid:not_json"),
    (f"{OBJECT}\n{OBJECT}", "invalid:not_json"),          # two objects
    ("```json\n```", "invalid:not_json"),                 # an empty fence
    ("```", "invalid:not_json"),
    ("", "invalid:not_json"),
    (f"```json\n[{OBJECT}]\n```", "invalid:not_an_object"),
    ("```json\n\"just a string\"\n```", "invalid:not_an_object"),
    ("```json\n42\n```", "invalid:not_an_object"),
    ("```json\nnull\n```", "invalid:not_an_object"),
], ids=["prose_before", "prose_after", "two_fences", "second_block", "unclosed",
        "close_only", "other_language", "inline_prose", "trailing_prose", "two_objects",
        "empty_fence", "ticks_only", "empty", "fenced_list", "fenced_string",
        "fenced_number", "fenced_null"])
def test_anything_looser_than_one_object_stays_invalid(tmp_path, text, status):
    res = _run(tmp_path, text)
    assert res.status == status and res.call is None
    assert not (tmp_path / "event_calls.jsonl").exists()  # nothing reaches the ledger
    assert pathlib.Path(res.raw_path).exists()            # the reply is archived either way
    spend = (tmp_path / "spend.jsonl").read_text().splitlines()
    assert len(spend) == 1 and json.loads(spend[0])["cost_usd"] == 0.002   # the call happened


def test_a_fenced_object_is_still_validated_in_full(tmp_path):
    """Unfencing is formatting tolerance only: one bad field still voids the whole call."""
    bad = json.loads(OBJECT)
    bad["materiality"] = 1.7
    res = _run(tmp_path, f"```json\n{json.dumps(bad)}\n```")
    assert res.status.startswith("invalid:") and "[materiality:" in res.status, res.status
    assert not (tmp_path / "event_calls.jsonl").exists()


# ── what a rejected reply cost in the daily run ────────────────────────────────────────
def test_a_fenced_reply_is_kept_by_the_forward_run_and_not_paid_for_twice(tmp_path):
    """A rejected document is not in the ledger, so the next run inside the window calls the
    model for it again. With every fenced reply rejected, 29 documents were paid for twice
    (2026-11-25 and 11-27) and kept neither time."""
    panel = tmp_path / "panel.parquet"
    pd.DataFrame({"ticker": ["ZZZZ"], "cik": [1], "accession": ["0000000000-26-000001"],
                  "filing_date": ["2026-11-24"], "acceptance_dt": [""], "items": ["2.02,9.01"],
                  "primary_document": ["d.htm"]}).to_parquet(panel, index=False)
    calls: list[str] = []

    def model(prompt_text: str, bundle_json: str, max_out: int) -> dict:
        calls.append(json.loads(bundle_json)["document_ref"])
        return _reply(f"```json\n{OBJECT}\n```")(prompt_text, bundle_json, max_out)

    def go(day: str):
        return run_forward(day, model_call=model, governor=_gov(tmp_path), prompt_path=PROMPT,
                           model_id_requested="claude-haiku-4-5-20251001",
                           prompt_version="event_interpreter/v2", projected_cost_usd=0.01,
                           raw_dir=str(tmp_path / "raw"),
                           ledger_path=tmp_path / "event_calls.jsonl",
                           today=dt.date.fromisoformat(day), panel_path=panel,
                           body_fetch=lambda *a, **k: BODY)

    first = go("2026-11-25")
    assert (first.n_documents, first.n_ok, first.n_invalid) == (1, 1, 0), first
    second = go("2026-11-27")                             # the filing is still in the window
    assert second.n_documents == 0 and second.n_called == 0
    assert calls == ["0000000000-26-000001#2.02"]         # one paid call, ever
