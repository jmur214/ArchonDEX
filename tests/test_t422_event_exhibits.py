"""T-422 — the event interpreter reads the 8-K's press-release exhibits (EX-99.*).

Before T-422 the interpreter read only the 8-K's primary document: the cover form, which for an
earnings filing says in one sentence that the release "is furnished herewith as Exhibit 99.1".
These lock what replaced that:

  * SELECTION — the EX-99.* documents of the filing's own document list, in filing order;
  * TRUNCATION — one character cap shared across them, each exhibit recording its full length,
    the length handed on and whether it was cut; a document limit past which an exhibit is
    listed, not fetched;
  * THE TWO FAILURE KINDS — "the filing has no EX-99" is said only of a document list that was
    fetched, parsed and holds the primary document; a list or an exhibit that could not be read
    is a failure, on the row and in the register, never an absence;
  * THE VERSION — the input is a function of the prompt version (v3 reads exhibits, v2 does
    not), every row carries ``input_version``, the v2 text and bundle are unchanged;
  * THE TRANSPORT — SEC hosts only, through the body fetch's own ``_get`` and User-Agent.

No literal contact address appears here: the header is read from the module's own constant.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import socket
import urllib.request
from typing import Any, Dict, List, Optional

import pytest

from intelligence.analyst.cost_governor import CostGovernor, GovernorConfig
from intelligence.event_call import eightk_body as eb
from intelligence.event_call import event_service as es
from intelligence.event_call.eightk_feed import EventDocument
from intelligence.event_call.run_forward import pulse_step, run_forward
from paper_trader import source_register as sr

CHECKOUT = pathlib.Path(__file__).resolve().parents[1]
PROMPTS = CHECKOUT / "config" / "prompts" / "event_interpreter"
V2_TEXT_SHA = "b6be18892cb4bd631f1c88c3f37e04cc21b97062e1f6cdb31e7eda965fd3ec2a"
CIK, ACC, MAIN = 1234, "0000001234-26-000777", "acme-20261124.htm"
AS_OF = "2026-11-24"


# ── a filing's document list, as EDGAR's index-headers page carries it ─────────────────────
def _block(doc_type: str, seq: Optional[int], name: str, desc: str = "") -> str:
    seq_line = f"&lt;SEQUENCE&gt;{seq}\n" if seq is not None else ""
    return (f"&lt;DOCUMENT&gt;\n&lt;TYPE&gt;{doc_type}\n{seq_line}&lt;FILENAME&gt;{name}\n"
            f"&lt;DESCRIPTION&gt;{desc or doc_type}\n&lt;TEXT&gt;\n"
            f'<a href="{name}">Document - file: {name}</a><br>\n&lt;/DOCUMENT&gt;\n')


def _page(*blocks: str) -> str:
    # the SEC-HEADER comment carries the FILING's type; it is not a document of the list
    return ("<HTML><HEAD><!--\n<SEC-HEADER>x.hdr.sgml\n<TYPE>8-K\n<ITEMS>2.02\n"
            "</SEC-HEADER>\n--></HEAD><BODY><PRE>&lt;SEC-DOCUMENT&gt;x\n" + "".join(blocks)
            + "</PRE></BODY></HTML>")


STANDARD = _page(_block("8-K", 1, MAIN), _block("EX-99.1", 2, "ex991.htm", "PRESS RELEASE"),
                 _block("EX-99.2", 3, "ex992.htm", "CFO COMMENTARY"),
                 _block("EX-101.SCH", 4, "acme.xsd"), _block("GRAPHIC", 5, "logo.jpg"),
                 _block("EX-10.1", 6, "ex101.htm"))


class _Sec:
    """``eightk_body._get`` faked by URL suffix: a page, or None (the fetch failed)."""

    def __init__(self, pages: Dict[str, Optional[str]]) -> None:
        self.pages, self.urls = pages, []

    def __call__(self, url: str, *, json_: bool = False, session: Any = None):
        assert url.startswith("https://www.sec.gov/Archives/edgar/data/"), url
        self.urls.append(url)
        for suffix, body in self.pages.items():
            if url.endswith("/" + suffix):
                return body
        return None


def _html(text: str) -> str:
    return f"<html><body><p>{text}</p></body></html>"


def _read(monkeypatch, pages: Dict[str, Optional[str]], **kw) -> eb.ExhibitRead:
    fake = _Sec(pages)
    monkeypatch.setattr(eb, "_get", fake)
    return eb.fetch_8k_exhibits(CIK, ACC, primary_document=kw.pop("primary", MAIN), **kw)


IDX = f"{ACC}-index-headers.html"


# ── selection ──────────────────────────────────────────────────────────────────────────────
def test_the_index_parser_lists_every_document_and_only_documents():
    docs = eb.parse_index_headers(STANDARD)
    assert [(d["type"], d["sequence"], d["filename"]) for d in docs] == [
        ("8-K", 1, MAIN), ("EX-99.1", 2, "ex991.htm"), ("EX-99.2", 3, "ex992.htm"),
        ("EX-101.SCH", 4, "acme.xsd"), ("GRAPHIC", 5, "logo.jpg"), ("EX-10.1", 6, "ex101.htm")]
    assert docs[1]["description"] == "PRESS RELEASE"
    assert eb.parse_index_headers("<html>no documents</html>") == []
    assert eb.parse_index_headers("") == [] and eb.parse_index_headers(None) == []


@pytest.mark.parametrize("doc_type,selected", [
    ("EX-99.1", True), ("EX-99.2", True), ("EX-99", True), ("EX-99.01", True), ("ex-99.3", True),
    ("EX-10.1", False), ("EX-101.SCH", False), ("EX-990", False), ("GRAPHIC", False),
    ("8-K", False), ("EX-9", False), ("", False)])
def test_only_ex99_types_are_selected(doc_type, selected):
    assert eb.is_ex99(doc_type) is selected


def test_the_ex99_documents_are_read_in_filing_order(monkeypatch):
    # listed out of order: the read follows SEQUENCE
    page = _page(_block("8-K", 1, MAIN), _block("EX-99.2", 3, "b.htm"),
                 _block("EX-99.1", 2, "a.htm"))
    got = _read(monkeypatch, {IDX: page, "a.htm": _html("first"), "b.htm": _html("second")})
    assert got.status == eb.EX_READ and not got.fetch_failed
    assert [(d.ref, d.type, d.text) for d in got.documents] == [
        ("a.htm", "EX-99.1", "first"), ("b.htm", "EX-99.2", "second")]


def test_non_ex99_documents_are_never_fetched(monkeypatch):
    fake = _Sec({IDX: STANDARD, "ex991.htm": _html("release"), "ex992.htm": _html("commentary")})
    monkeypatch.setattr(eb, "_get", fake)
    got = eb.fetch_8k_exhibits(CIK, ACC, primary_document=MAIN)
    assert [d.ref for d in got.documents] == ["ex991.htm", "ex992.htm"]
    assert [u.rsplit("/", 1)[-1] for u in fake.urls] == [IDX, "ex991.htm", "ex992.htm"]


def test_past_the_document_limit_an_exhibit_is_listed_not_fetched(monkeypatch):
    blocks = [_block("8-K", 1, MAIN)] + [_block(f"EX-99.{i}", i + 1, f"e{i}.htm")
                                         for i in range(1, 7)]
    pages = {IDX: _page(*blocks), **{f"e{i}.htm": _html(f"exhibit {i}") for i in range(1, 7)}}
    fake = _Sec(pages)
    monkeypatch.setattr(eb, "_get", fake)
    got = eb.fetch_8k_exhibits(CIK, ACC, primary_document=MAIN, max_docs=4)
    assert [d.status for d in got.documents] == ["read"] * 4 + ["over_doc_limit"] * 2
    assert got.status == eb.EX_READ and got.truncated            # read, but not all of it
    assert all(d.chars is None and d.truncated for d in got.documents[4:])
    assert len(fake.urls) == 1 + 4


# ── truncation ─────────────────────────────────────────────────────────────────────────────
def test_the_cap_is_shared_across_exhibits_in_filing_order(monkeypatch):
    got = _read(monkeypatch, {IDX: STANDARD, "ex991.htm": _html("a" * 70),
                              "ex992.htm": _html("b" * 50)}, max_chars=100)
    one, two = got.documents
    assert (one.chars, one.chars_read, one.truncated, one.text) == (70, 70, False, "a" * 70)
    assert (two.chars, two.chars_read, two.truncated, two.text) == (50, 30, True, "b" * 30)
    assert got.truncated and got.chars_read == 100 and got.status == eb.EX_READ


def test_once_the_cap_is_spent_no_further_exhibit_is_fetched(monkeypatch):
    """Review 2026-12-01 (MINOR 4): an 84,529-character EX-99.3 was downloaded and converted to
    hand on 0 of it. Past the cap an exhibit is listed (over_char_cap, truncated), not fetched."""
    fake = _Sec({IDX: STANDARD, "ex991.htm": _html("a" * 100), "ex992.htm": _html("b" * 40)})
    monkeypatch.setattr(eb, "_get", fake)
    got = eb.fetch_8k_exhibits(CIK, ACC, primary_document=MAIN, max_chars=100)
    assert [(d.status, d.chars, d.chars_read, d.truncated) for d in got.documents] == [
        ("read", 100, 100, False), ("over_char_cap", None, 0, True)]
    assert not any(u.endswith("/ex992.htm") for u in fake.urls)
    assert got.status == eb.EX_READ and not got.fetch_failed


def test_the_text_is_converted_the_way_the_body_is(monkeypatch):
    raw = "<html><body><p>Revenue&#160;rose</p><script>x()</script><p>18%</p></body></html>"
    got = _read(monkeypatch, {IDX: _page(_block("8-K", 1, MAIN), _block("EX-99.1", 2, "a.htm")),
                              "a.htm": raw})
    assert got.documents[0].text == eb._html_to_text(raw) == "Revenue rose 18%"


# ── the two failure kinds ──────────────────────────────────────────────────────────────────
def test_a_filing_without_ex99_is_none_and_not_a_failure(monkeypatch):
    got = _read(monkeypatch, {IDX: _page(_block("8-K", 1, MAIN), _block("EX-10.1", 2, "x.htm"))})
    assert (got.status, got.fetch_failed, got.documents, got.reason) == (eb.EX_NONE, False, [], "")


@pytest.mark.parametrize("pages,code", [
    ({}, "index_fetch_failed"),                                          # the list: no response
    ({IDX: "<html>Your Request Originates from an Undeclared Automated Tool</html>"},
     "index_unparseable"),                                               # the list: not a list
    ({IDX: _page(_block("8-K", 1, "other.htm"), _block("EX-99.1", 2, "a.htm"))},
     "index_without_primary_document"),                                  # another filing's list
])
def test_a_document_list_that_cannot_be_read_is_a_failure_never_none(monkeypatch, pages, code):
    got = _read(monkeypatch, pages)
    assert got.status == eb.EX_FAILED and got.fetch_failed and got.reason_code() == code
    assert got.documents == []


def test_without_a_primary_document_name_the_list_must_hold_an_8k(monkeypatch):
    no_8k = _page(_block("EX-99.1", 2, "a.htm"))
    assert _read(monkeypatch, {IDX: no_8k}, primary=None).reason_code() == \
        "index_without_8k_document"
    ok = _read(monkeypatch, {IDX: STANDARD, "ex991.htm": _html("r"), "ex992.htm": _html("c")},
               primary=None)
    assert ok.status == eb.EX_READ


def test_one_exhibit_failing_is_partial_and_all_failing_is_failed(monkeypatch):
    partial = _read(monkeypatch, {IDX: STANDARD, "ex991.htm": _html("release")})
    assert partial.status == eb.EX_PARTIAL and partial.fetch_failed
    assert [d.status for d in partial.documents] == ["read", "fetch_failed"]
    assert partial.reason == "exhibit_fetch_failed: ex992.htm"
    failed = _read(monkeypatch, {IDX: STANDARD})
    assert failed.status == eb.EX_FAILED and failed.reason_code() == "exhibit_fetch_failed"


def test_an_exhibit_that_is_not_text_or_has_an_unsafe_name_is_unread_not_absent(monkeypatch):
    page = _page(_block("8-K", 1, MAIN), _block("EX-99.1", 2, "release.pdf"),
                 _block("EX-99.2", 3, "../../etc/passwd"))
    fake = _Sec({IDX: page})
    monkeypatch.setattr(eb, "_get", fake)
    got = eb.fetch_8k_exhibits(CIK, ACC, primary_document=MAIN)
    assert [d.status for d in got.documents] == ["not_text", "unsafe_name"]
    assert got.status == eb.EX_FAILED and got.fetch_failed
    assert len(fake.urls) == 1                                  # neither was requested


def test_a_pdf_twin_of_a_text_exhibit_is_an_unofficial_copy_not_a_failure(monkeypatch):
    """Seen in the replay (2026-10-20 .. 11-30): two filings attached a PDF beside every HTML
    EX-99, under the same type. The HTML is the exhibit; the PDF is listed, not read, and
    neither makes the read partial nor uses up the document limit."""
    page = _page(_block("8-K", 1, MAIN),
                 *[_block(f"EX-99.{i}", i + 1, f"ex{i}.htm") for i in range(1, 5)],
                 *[_block(f"EX-99.{i}", None, f"ex{i}.pdf") for i in range(1, 5)])
    fake = _Sec({IDX: page, **{f"ex{i}.htm": _html(f"exhibit {i}") for i in range(1, 5)}})
    monkeypatch.setattr(eb, "_get", fake)
    got = eb.fetch_8k_exhibits(CIK, ACC, primary_document=MAIN, max_docs=4)
    assert got.status == eb.EX_READ and not got.fetch_failed and not got.truncated
    assert [d.ref for d in got.documents] == ["ex1.htm", "ex2.htm", "ex3.htm", "ex4.htm"]
    assert got.copies == ["ex1.pdf", "ex2.pdf", "ex3.pdf", "ex4.pdf"]
    assert not any(u.endswith(".pdf") for u in fake.urls)
    rec = es.inputs_record(_doc(exhibits=got))
    assert rec["unofficial_copies_skipped"] == got.copies and rec["exhibits_status"] == "read"


def test_the_fetch_never_raises(monkeypatch):
    def boom(url, **kw):
        raise RuntimeError("transport bug")
    monkeypatch.setattr(eb, "_get", boom)
    got = eb.fetch_8k_exhibits(CIK, ACC, primary_document=MAIN)
    assert got.status == eb.EX_FAILED and got.reason == "error: RuntimeError"
    assert eb.fetch_8k_exhibits(None, ACC).reason_code() == "no_accession"


# ── the transport: SEC hosts only, the body fetch's own User-Agent ─────────────────────────
class _Resp:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def read(self, n: int = -1) -> bytes:
        body, self._body = self._body, b""
        return body

    def __enter__(self) -> "_Resp":
        return self

    def __exit__(self, *exc: object) -> bool:
        return False


def _refuse(*_a: object, **_k: object) -> None:
    raise OSError("network refused by the T-422 lock")


def test_every_exhibit_request_goes_to_sec_with_the_body_fetchs_user_agent(monkeypatch):
    """Through the real transport (core/sec_http) with the wire stubbed: the same header the
    body fetch sends, to sec.gov and nowhere else — no new client identity (a past
    User-Agent change silently broke another host for twelve days)."""
    seen: List[tuple] = []
    bodies = {IDX: STANDARD.encode(), "ex991.htm": _html("release").encode(),
              "ex992.htm": _html("commentary").encode()}

    def fake_open(self, fullurl, data=None, timeout=None):  # noqa: ANN001
        req = fullurl if not isinstance(fullurl, str) else urllib.request.Request(fullurl)
        seen.append((req.full_url, req.get_header("User-agent") or ""))
        return _Resp(next(b for s, b in bodies.items() if req.full_url.endswith("/" + s)))

    monkeypatch.setattr(urllib.request.OpenerDirector, "open", fake_open)
    monkeypatch.setattr(socket.socket, "connect", _refuse)
    monkeypatch.setattr(socket, "create_connection", _refuse)
    monkeypatch.setattr(socket, "getaddrinfo", _refuse)
    monkeypatch.setattr(eb, "RATE_SLEEP", 0.0)
    got = eb.fetch_8k_exhibits(CIK, ACC, primary_document=MAIN)
    assert got.status == eb.EX_READ
    assert len(seen) == 3
    assert all(u.startswith("https://www.sec.gov/Archives/edgar/data/1234/000000123426000777/")
               for u, _ in seen)
    assert all(ua == eb.UA["User-Agent"] for _, ua in seen)    # the existing identity, unchanged


def test_each_request_is_followed_by_the_fair_access_sleep(monkeypatch):
    """The exhibit requests ride ``_get``'s own rate sleep (<= 10 req/s with the transport's
    latency on top): no request of this module bypasses it."""
    sleeps: List[float] = []
    monkeypatch.setattr(eb.time, "sleep", sleeps.append)
    monkeypatch.setattr(eb, "fetch", lambda url, headers, *, timeout: (
        STANDARD if url.endswith(IDX) else _html("x")).encode())
    eb.fetch_8k_exhibits(CIK, ACC, primary_document=MAIN)
    assert sleeps == [eb.RATE_SLEEP] * 3 and 1.0 / eb.RATE_SLEEP < 10


# ── the version: the input follows the prompt ──────────────────────────────────────────────
def test_the_input_version_follows_the_prompt_version():
    assert es.input_version_for("event_interpreter/v2") == es.INPUT_MAIN_ONLY == "8k_main/v1"
    assert es.input_version_for("event_interpreter/v1") == es.INPUT_MAIN_ONLY
    assert es.input_version_for("event_interpreter/v3") == es.INPUT_MAIN_AND_EX99
    assert es.input_version_for("something/else") == es.INPUT_MAIN_ONLY
    assert es.reads_exhibits("event_interpreter/v3") and not es.reads_exhibits(
        "event_interpreter/v2")


def test_the_caps_are_pinned_to_the_input_version_name():
    """Changing the selection or either cap changes what v3 rows read: it is a new input
    version (and prompt version), never a silent edit under the same name."""
    assert es.INPUT_MAIN_AND_EX99 == "8k_main+ex99/v1"
    assert (eb.EXHIBIT_MAX_CHARS, eb.EXHIBIT_MAX_DOCS, eb._MAX_CHARS) == (30_000, 4, 60_000)


def test_v2_is_frozen_and_v3_differs_only_by_its_version_line_and_the_exhibit_paragraph():
    v2 = (PROMPTS / "v2.txt").read_text()
    v3 = (PROMPTS / "v3.txt").read_text()
    assert hashlib.sha256(v2.encode()).hexdigest() == V2_TEXT_SHA
    l2, l3 = v2.splitlines(), v3.splitlines()
    assert (l2[0], l3[0]) == ("event_interpreter/v2", "event_interpreter/v3")
    start = l3.index("") + 5            # the inserted paragraph follows the first paragraph
    assert l3[start].startswith("AN 8-K DOCUMENT IS THE WHOLE FILING")
    end = l3.index("", start)
    assert l3[1:start] == l2[1:start] and l3[end + 1:] == l2[start:]    # all else byte-equal


def test_the_prompt_log_stamps_v3_with_its_hash_and_every_required_field():
    log = (CHECKOUT / "docs" / "Core" / "prompt_evolution_log.md").read_text()
    v3 = log[log.index("## `event_interpreter/v3`"):]
    for name in ("Scope of change", "Trigger", "Pre-stated outcome measure", "Revert ID",
                 "Cohort note"):
        assert name in v3, f"stamp missing required field: {name}"
    assert hashlib.sha256((PROMPTS / "v3.txt").read_bytes()).hexdigest() in v3
    assert V2_TEXT_SHA in v3 and es.INPUT_MAIN_AND_EX99 in v3


def test_the_v3_prompt_names_every_status_the_module_emits():
    v3 = " ".join((PROMPTS / "v3.txt").read_text().split())
    for status in (eb.EX_READ, eb.EX_NONE, eb.EX_PARTIAL, eb.EX_FAILED, eb.DOC_OVER_LIMIT,
                   eb.DOC_OVER_CAP, eb.DOC_EMPTY):
        assert f'"{status}"' in v3, status
    for key in ("document_text", "exhibits", "exhibits_status", "truncated", "status", "text"):
        assert f'"{key}"' in v3, key


def _doc(text: str = "ACME 8-K cover: the release is furnished herewith as Exhibit 99.1.",
         exhibits: Optional[eb.ExhibitRead] = None) -> EventDocument:
    return EventDocument(document_ref=f"{ACC}#2.02", source="8k", symbol="ACME",
                         file_date=AS_OF, item_code="2.02",
                         event_class_hint="results_of_operations", text=text,
                         meta={"cik": CIK, "accession": ACC, "primary_document": MAIN},
                         exhibits=exhibits)


def _ex(*texts: str, status: str = eb.EX_READ) -> eb.ExhibitRead:
    return eb.ExhibitRead(status, "", [eb.ExhibitDoc(f"e{i}.htm", f"EX-99.{i}", i + 1, "PR",
                                                     eb.DOC_READ, len(t), len(t), False, t)
                                       for i, t in enumerate(texts, 1)])


def test_without_exhibits_the_bundle_is_the_pre_t422_bundle_key_for_key():
    bundle = es.build_document_bundle(_doc(), as_of=AS_OF)
    assert list(bundle) == ["as_of", "document_ref", "source", "symbol", "file_date",
                            "item_code", "event_class_hint", "document_text"]
    assert es.interpreted_text(_doc()) == _doc().text


def test_with_exhibits_the_bundle_carries_their_text_and_their_status():
    d = _doc(exhibits=_ex("Revenue rose 18%."))
    bundle = es.build_document_bundle(d, as_of=AS_OF)
    assert bundle["exhibits_status"] == "read"
    assert bundle["exhibits"] == [{"document": "e1.htm", "type": "EX-99.1", "description": "PR",
                                   "status": "read", "truncated": False,
                                   "text": "Revenue rose 18%."}]
    # what is hashed and checked: the main document and the exhibit text, no labels
    assert es.interpreted_text(d) == d.text + "\n\nRevenue rose 18%."


# ── through the service: the row says what was read ────────────────────────────────────────
_REPLY = {"event_type": "earnings_result", "materiality": 0.7, "direction": "bullish",
          "rationale": "Results above the prior range.",
          "predictions": [{"statement": "ACME outperforms SPY by more than 0 bps from "
                                        "2026-11-24 to 2026-12-01.", "probability": 0.55,
                           "horizon": "5 trading days",
                           "resolver": {"type": "relative_return", "symbol_a": "ACME",
                                        "symbol_b": "SPY", "start_date": "2026-11-24",
                                        "end_date": "2026-12-01", "op": "gt",
                                        "margin_bps": 0}}]}


class _Model:
    def __init__(self, reply: Optional[dict] = None) -> None:
        self.reply, self.bundles = reply or _REPLY, []

    def __call__(self, prompt: str, bundle_json: str, max_out: int) -> Dict[str, Any]:
        self.bundles.append(json.loads(bundle_json))
        return {"text": json.dumps(self.reply), "model_id_served": "m",
                "usage": {"input_tokens": 10, "output_tokens": 5, "cost_usd": 0.001}}


def _gov(tmp_path) -> CostGovernor:
    return CostGovernor(GovernorConfig(), str(tmp_path / "spend.jsonl"))


def _call(tmp_path, doc: EventDocument, version: str, model: Optional[_Model] = None):
    model = model or _Model()
    res = es.run_event_call(doc, as_of=AS_OF, prompt_path=str(PROMPTS / f"{version}.txt"),
                            model_call=model, governor=_gov(tmp_path),
                            model_id_requested="m", prompt_version=f"event_interpreter/{version}",
                            projected_cost_usd=0.01, raw_dir=str(tmp_path / "raw"),
                            ledger_path=tmp_path / "ledger.jsonl", now_iso=f"{AS_OF}T21:00:00")
    return res, model


def test_a_v3_row_records_the_documents_read_and_the_input_version(tmp_path):
    res, model = _call(tmp_path, _doc(exhibits=_ex("Revenue rose 18%.", "Outlook raised.")), "v3")
    assert res.status == "ok", res.status
    rec = res.ledger_record
    assert (rec["prompt_version"], rec["input_version"]) == ("event_interpreter/v3",
                                                             "8k_main+ex99/v1")
    inputs = rec["event_call"]["inputs"]
    assert [(d["ref"], d["role"], d["chars_read"]) for d in inputs["documents"]] == [
        (MAIN, "main", len(_doc().text)), ("e1.htm", "exhibit", 17), ("e2.htm", "exhibit", 15)]
    assert (inputs["exhibits_status"], inputs["exhibit_fetch_failed"], inputs["truncated"]) == (
        "read", False, False)
    assert inputs["chars_read"] == len(_doc().text) + 17 + 15
    assert rec["event_call"]["input_document_sha256"] == hashlib.sha256(
        es.interpreted_text(_doc(exhibits=_ex("Revenue rose 18%.", "Outlook raised.")))
        .encode()).hexdigest()
    assert model.bundles[0]["exhibits"][1]["text"] == "Outlook raised."
    assert rec["event_call"]["schema_version"] == "event_call/v2"   # the output contract


def test_none_and_failed_are_different_rows(tmp_path):
    none_rec = _call(tmp_path / "a", _doc(exhibits=eb.ExhibitRead(eb.EX_NONE)), "v3")[0]
    fail = eb.ExhibitRead(eb.EX_FAILED, "index_fetch_failed: the filing's document list "
                                        "could not be fetched")
    fail_res, model = _call(tmp_path / "b", _doc(exhibits=fail), "v3")
    n = none_rec.ledger_record["event_call"]["inputs"]
    f = fail_res.ledger_record["event_call"]["inputs"]
    assert (n["exhibits_status"], n["exhibit_fetch_failed"], n["exhibits_reason"]) == (
        "none", False, "")
    assert (f["exhibits_status"], f["exhibit_fetch_failed"]) == ("failed", True)
    assert f["exhibits_reason"].startswith("index_fetch_failed")
    assert model.bundles[0]["exhibits_status"] == "failed"     # the model is told, too


def test_a_v2_row_says_its_exhibits_were_not_read(tmp_path):
    res, model = _call(tmp_path, _doc(), "v2")
    assert res.status == "ok"
    assert res.ledger_record["input_version"] == "8k_main/v1"
    inputs = res.ledger_record["event_call"]["inputs"]
    assert (inputs["exhibits_status"], inputs["exhibit_fetch_failed"]) == ("not_read", False)
    assert [d["role"] for d in inputs["documents"]] == ["main"]
    assert "exhibits" not in model.bundles[0]


def test_a_v3_call_without_its_exhibits_attached_is_not_made(tmp_path):
    res, model = _call(tmp_path, _doc(), "v3")
    assert res.status == "skipped:exhibits_not_attached" and model.bundles == []
    assert not (tmp_path / "spend.jsonl").exists()              # nothing spent


def test_exhibits_attached_under_a_main_only_prompt_are_not_sent(tmp_path):
    res, model = _call(tmp_path, _doc(exhibits=_ex("Revenue rose 18%.")), "v2")
    assert res.status == "skipped:exhibits_attached_to_a_main_only_prompt"
    assert model.bundles == []


def test_a_price_stated_only_in_the_exhibit_is_a_stated_price(tmp_path):
    """price_above is accepted only at a level the document states; the release is part of
    the document under v3."""
    reply = {**_REPLY, "event_type": "acquisition_target", "predictions": [{
        "statement": "ACME closes at or above 47.5 on 2026-12-01.", "probability": 0.6,
        "horizon": "5 trading days",
        "resolver": {"type": "price_above", "symbol": "ACME", "level": 47.5,
                     "direction": "above", "by_date": "2026-12-01", "mode": "terminal"}}]}
    with_ex = _call(tmp_path / "a", _doc(exhibits=_ex("Holders receive $47.50 per share.")),
                    "v3", _Model(reply))[0]
    assert with_ex.status == "ok", with_ex.status
    without = _call(tmp_path / "b", _doc(exhibits=eb.ExhibitRead(eb.EX_NONE)), "v3",
                    _Model(reply))[0]
    assert without.status.startswith("invalid:") and "price_level_not_in_document" in \
        without.status


# ── through the runner: once per filing, counted, flagged, reported ────────────────────────
def _panel(tmp_path, items: str = "2.02,7.01,9.01") -> pathlib.Path:
    import pandas as pd
    p = tmp_path / "panel.parquet"
    pd.DataFrame([{"ticker": "ACME", "cik": CIK, "accession": ACC, "filing_date": AS_OF,
                   "acceptance_dt": f"{AS_OF}T12:00:00.000Z", "items": items,
                   "primary_document": MAIN}]).to_parquet(p, index=False)
    return p


def _run(tmp_path, version: str, exhibit_fetch, model: Optional[_Model] = None):
    import datetime as dt
    model = model or _Model()
    out = pulse_step(AS_OF, model_call=model, governor=_gov(tmp_path),
                     prompt_path=str(PROMPTS / f"{version}.txt"), model_id_requested="m",
                     prompt_version=f"event_interpreter/{version}", projected_cost_usd=0.01,
                     raw_dir=str(tmp_path / "raw"), ledger_path=tmp_path / "ledger.jsonl",
                     panel_path=_panel(tmp_path), today=dt.date(2026, 11, 24),
                     body_fetch=lambda cik, acc, **kw: _doc().text,
                     exhibit_fetch=exhibit_fetch)
    rows = [json.loads(x) for x in (tmp_path / "ledger.jsonl").read_text().splitlines()] \
        if (tmp_path / "ledger.jsonl").exists() else []
    return out, rows, model


def test_the_runner_reads_a_filings_exhibits_once_for_all_its_items(tmp_path):
    calls: List[tuple] = []

    def fetch(cik, acc, *, primary_document=None, **kw):
        calls.append((cik, acc, primary_document))
        return _ex("Revenue rose 18%.")
    out, rows, model = _run(tmp_path, "v3", fetch)
    assert calls == [(CIK, ACC, MAIN)]                          # two items, one fetch
    assert (out["n_ok"], out["n_exhibits_read"], out["n_exhibits_failed"]) == (2, 2, 0)
    assert out["input_version"] == "8k_main+ex99/v1"
    assert [r["event_call"]["inputs"]["exhibits_status"] for r in rows] == ["read", "read"]
    assert all(b["exhibits"][0]["text"] == "Revenue rose 18%." for b in model.bundles)


def test_a_failed_exhibit_read_is_called_flagged_and_reported(tmp_path):
    fail = eb.ExhibitRead(eb.EX_FAILED, "index_fetch_failed: the filing's document list "
                                        "could not be fetched")
    out, rows, _ = _run(tmp_path, "v3", lambda cik, acc, **kw: fail)
    assert out["n_ok"] == 2 and out["n_exhibits_failed"] == 2 and out["status"] == "ok"
    assert out["exhibit_failed_reasons"] == {"index_fetch_failed (failed)": 2}
    assert all(r["event_call"]["inputs"]["exhibit_fetch_failed"] for r in rows)
    problems = " | ".join(sr.event_interpreter_problems(out))
    assert "no EX-99 exhibit could be read for 2 of 2 document(s)" in problems
    assert "interpreted on the main document alone" in problems
    assert "index_fetch_failed (failed) ×2" in problems
    line = sr.event_feed_line(out)
    assert "exhibits=read:0/none:0/partial:0/failed:2" in line
    assert "exhibit_failed_reasons={'index_fetch_failed (failed)': 2}" in line
    assert set(sr.EVENT_OUTCOME_KEYS) >= {"input_version", "n_exhibits_read", "n_exhibits_none",
                                          "n_exhibits_failed", "exhibit_failed_reasons"}


def test_an_exhibit_fetch_that_raises_is_a_failure_on_the_row(tmp_path):
    def boom(cik, acc, **kw):
        raise TimeoutError("slow")
    out, rows, _ = _run(tmp_path, "v3", boom)
    assert out["n_exhibits_failed"] == 2 and out["n_ok"] == 2
    assert rows[0]["event_call"]["inputs"]["exhibits_reason"] == "error: TimeoutError"


def test_a_filing_without_ex99_is_not_a_register_problem(tmp_path):
    out, rows, _ = _run(tmp_path, "v3", lambda cik, acc, **kw: eb.ExhibitRead(eb.EX_NONE))
    assert out["n_exhibits_none"] == 2 and out["n_exhibits_failed"] == 0
    assert not any("EX-99" in p for p in sr.event_interpreter_problems(out))
    assert [r["event_call"]["inputs"]["exhibits_status"] for r in rows] == ["none", "none"]


def test_under_v2_the_runner_never_looks_for_exhibits(tmp_path):
    def must_not(*a, **k):
        raise AssertionError("v2 reads the main document only")
    out, rows, model = _run(tmp_path, "v2", must_not)
    assert out["n_ok"] == 2 and out["input_version"] == "8k_main/v1"
    assert "n_exhibits_read" not in out and "exhibits=" not in sr.event_feed_line(out)
    assert all("exhibits" not in b for b in model.bundles)


def test_the_governor_still_refuses_a_v3_call_at_the_cap_and_stops_the_batch(tmp_path):
    """The exhibits make a call dearer, never ungoverned: with the month spent to the event
    desk's line, the first v3 call is refused before the model is asked and the rest of the
    batch is deferred — the same path as before T-422."""
    import datetime as dt
    gov = CostGovernor(GovernorConfig(monthly_budget_usd=20.0), str(tmp_path / "spend.jsonl"))
    gov.record_spend(f"{AS_OF}T09:00:00", 19.95)
    model = _Model()
    out = pulse_step(AS_OF, model_call=model, governor=gov,
                     prompt_path=str(PROMPTS / "v3.txt"), model_id_requested="m",
                     prompt_version="event_interpreter/v3", projected_cost_usd=0.10,
                     raw_dir=str(tmp_path / "raw"), ledger_path=tmp_path / "ledger.jsonl",
                     panel_path=_panel(tmp_path), today=dt.date(2026, 11, 24),
                     body_fetch=lambda cik, acc, **kw: _doc().text,
                     exhibit_fetch=lambda cik, acc, **kw: _ex("Revenue rose 18%."))
    assert model.bundles == [] and out["n_ok"] == 0
    assert out["n_skipped"] == 1 and out["n_deferred"] == 1
    assert list(out["skipped_reasons"]) == ["budget_breach"]
    assert gov.month_to_date_usd(AS_OF[:7]) == pytest.approx(19.95)     # nothing more spent


def test_the_run_result_carries_the_input_version_even_with_no_documents(tmp_path):
    import datetime as dt
    r = run_forward(AS_OF, model_call=_Model(), governor=_gov(tmp_path),
                    prompt_path=str(PROMPTS / "v3.txt"), model_id_requested="m",
                    prompt_version="event_interpreter/v3", projected_cost_usd=0.01,
                    raw_dir=str(tmp_path / "raw"), ledger_path=tmp_path / "l.jsonl",
                    panel_path=_panel(tmp_path, items="9.01"), today=dt.date(2026, 11, 24))
    assert (r.n_documents, r.input_version, r.reads_exhibits) == (0, "8k_main+ex99/v1", True)


# ══ review by execution, 2026-12-01 ═══════════════════════════════════════════════════════════
def _wrapped(doc_type: str, seq: int, name: str, html: str) -> str:
    """A document as EDGAR's Archives serve it: inside its SGML wrapper (seen live on UDR)."""
    return (f"<DOCUMENT>\n<TYPE>{doc_type}\n<SEQUENCE>{seq}\n<FILENAME>{name}\n"
            f"<DESCRIPTION>{doc_type}\n<TEXT>\n{html}\n</TEXT>\n</DOCUMENT>\n")


# UDR 0000074208-26-000090's only exhibit: 43 slide images and a caption
DECK = ("<html><body>" + "".join(f'<p><img src="slide{i}.jpg"></p>' for i in range(43))
        + "<p>Exhibit 99.1</p></body></html>")
ONE_EX = _page(_block("8-K", 1, MAIN), _block("EX-99.1", 2, "x.htm"))


def test_REQUIRED_1_an_image_only_exhibit_is_empty_never_read(monkeypatch):
    """The SGML wrapper alone converts to ~45 characters; with it counted, an exhibit of 43
    images came back READ and a v3 call judged a deck it never saw. Reversions caught: no
    wrapper strip (chars counts the wrapper); no image rule (the caption reads as READ)."""
    got = _read(monkeypatch, {IDX: ONE_EX, "x.htm": _wrapped("EX-99.1", 2, "x.htm", DECK)})
    d = got.documents[0]
    assert (d.status, d.chars_read, d.text, d.images) == ("empty", 0, "", 43)
    assert d.chars == len("Exhibit 99.1")                    # the wrapper is not text
    assert got.status == eb.EX_READ and d.record()["images"] == 43


def test_REQUIRED_1_a_wrapper_with_nothing_inside_is_empty(monkeypatch):
    got = _read(monkeypatch, {IDX: ONE_EX,
                              "x.htm": _wrapped("EX-99.1", 2, "x.htm", "<html><body></body></html>")})
    assert (got.documents[0].status, got.documents[0].chars) == ("empty", 0)


def test_REQUIRED_1_the_wrapper_never_reaches_the_text_and_short_prose_stays_read(monkeypatch):
    got = _read(monkeypatch, {IDX: ONE_EX, "x.htm": _wrapped(
        "EX-99.1", 2, "x.htm", _html("Buy-back notification: 1,000 shares."))})
    d = got.documents[0]
    assert (d.status, d.text) == ("read", "Buy-back notification: 1,000 shares.")
    assert eb.strip_sgml_wrapper("<html>plain</html>") == "<html>plain</html>"   # unwrapped: as is


def test_REQUIRED_1_an_empty_exhibit_is_counted_and_shown_to_the_model_as_empty(tmp_path):
    deck = eb.ExhibitRead(eb.EX_READ, "", [eb.ExhibitDoc("x.htm", "EX-99.1", 2, "PR", eb.DOC_EMPTY,
                                                         12, 0, False, "", 43)])
    out, rows, model = _run(tmp_path, "v3", lambda cik, acc, **kw: deck)
    assert out["n_exhibits_empty"] == 2 and out["n_exhibits_read"] == 2
    assert "exhibits_empty=2" in sr.event_feed_line(out)
    assert model.bundles[0]["exhibits"] == [{"document": "x.htm", "type": "EX-99.1",
                                            "description": "PR", "status": "empty",
                                            "truncated": False, "text": ""}]
    assert rows[0]["event_call"]["inputs"]["documents"][1]["images"] == 43


# ── REQUIRED 2: the $20 event line, through the real pulse ─────────────────────────────────
PULSE_DAY = "2026-11-24"


def _pulse(tmp_path, monkeypatch, spent: float):
    """`run_intel_pulse` as the daily run calls it, with the month already spent to `spent`
    on the shared ledger; returns the prompts the model was asked, by their version line."""
    import pandas as pd
    import intelligence.analyst.anthropic_adapter as aa
    import paper_trader.intel_pulse as ip
    monkeypatch.chdir(CHECKOUT)
    alt = tmp_path / "data/macro_data/alt"
    alt.mkdir(parents=True)
    pd.DataFrame([{"ticker": "ACME", "cik": CIK, "accession": ACC, "filing_date": PULSE_DAY,
                   "acceptance_dt": f"{PULSE_DAY}T12:00:00.000Z", "items": "2.02,9.01",
                   "primary_document": MAIN}]).to_parquet(alt / "edgar_8k_items.parquet")
    led = tmp_path / ip.SPEND_LEDGER
    led.parent.mkdir(parents=True)
    led.write_text(json.dumps({"ts": f"{PULSE_DAY}T09:00:00", "cost_usd": spent}) + "\n")
    monkeypatch.setattr(eb, "_get", _Sec({MAIN: _html(_doc().text), IDX: ONE_EX,
                                          "x.htm": _html("Revenue rose 18%.")}))
    asked: List[str] = []

    def model(prompt: str, bundle_json: str, max_out: int) -> Dict[str, Any]:
        asked.append(prompt.splitlines()[0] if prompt else "")
        return {"text": "not json", "model_id_served": "m",
                "usage": {"input_tokens": 1, "output_tokens": 1, "cost_usd": 0.001}}
    monkeypatch.setattr(ip, "_model_call_or_none", lambda tier, settings: model)
    monkeypatch.setattr(ip, "_scan_model_call_or_none", lambda settings: None)
    monkeypatch.setattr(aa, "make_agentic_call", lambda *a, **k: (
        lambda *a2, **k2: (_ for _ in ()).throw(RuntimeError("no agentic model here"))))
    res = ip.run_intel_pulse(PULSE_DAY, portfolios={"sleeve": {}}, allowlist=["SPY"],
                             root=str(tmp_path), now_iso=f"{PULSE_DAY}T13:00:00",
                             load_panel=lambda *a, **k: pd.DataFrame(
                                 columns=["created_at", "symbols", "headline", "content"]))
    return res, asked


def test_REQUIRED_2_the_event_desk_stops_at_its_20_dollar_line_and_the_analyst_does_not(
        tmp_path, monkeypatch):
    """$19.95 spent: the analyst steps (the $30 line) still run; the event desk ($30 less the
    $10 reserve, checked at its projected $0.10) is refused before the model is asked.
    Reversions caught: EVENT_BUDGET_RESERVE_USD = 0; the event step on the shared governor;
    _PROJ_EVENT = 0 (each lets the event call through)."""
    res, asked = _pulse(tmp_path, monkeypatch, spent=19.95)
    assert any(a and not a.startswith("event_interpreter/") for a in asked)   # analyst ran
    assert not any(a.startswith("event_interpreter/") for a in asked), asked
    assert res.event["skipped_reasons"] == {"budget_breach": 1}, res.event
    assert res.event["n_called"] == 0


def test_REQUIRED_2_below_its_line_the_event_desk_is_asked(tmp_path, monkeypatch):
    res, asked = _pulse(tmp_path, monkeypatch, spent=19.80)        # 19.80 + 0.10 <= 20
    assert "event_interpreter/v3" in asked and res.event["n_called"] == 1, res.event


# ── MINOR 3: a half-revert is refused ─────────────────────────────────────────────────────
def test_MINOR_3_a_v3_label_on_the_v2_text_is_refused_before_any_fetch(tmp_path):
    import datetime as dt
    fetched: List[str] = []
    model = _Model()
    r = run_forward(AS_OF, model_call=model, governor=_gov(tmp_path),
                    prompt_path=str(PROMPTS / "v2.txt"), model_id_requested="m",
                    prompt_version="event_interpreter/v3", projected_cost_usd=0.01,
                    raw_dir=str(tmp_path / "raw"), ledger_path=tmp_path / "l.jsonl",
                    panel_path=_panel(tmp_path), today=dt.date(2026, 11, 24),
                    body_fetch=lambda *a, **k: fetched.append("body") or _doc().text,
                    exhibit_fetch=lambda *a, **k: fetched.append("ex") or _ex("x"))
    assert r.degraded and r.reason.startswith("refused:prompt_version_mismatch"), r.reason
    assert fetched == [] and model.bundles == [] and not (tmp_path / "l.jsonl").exists()


def test_MINOR_3_the_service_itself_refuses_a_label_its_prompt_file_does_not_carry(tmp_path):
    model = _Model()
    res = es.run_event_call(_doc(exhibits=_ex("Revenue rose 18%.")), as_of=AS_OF,
                            prompt_path=str(PROMPTS / "v2.txt"), model_call=model,
                            governor=_gov(tmp_path), model_id_requested="m",
                            prompt_version="event_interpreter/v3", projected_cost_usd=0.01,
                            raw_dir=str(tmp_path / "raw"), ledger_path=tmp_path / "l.jsonl")
    assert res.status == "skipped:prompt_version_mismatch" and model.bundles == []
    assert not (tmp_path / "spend.jsonl").exists()


# ── MINOR 4: the time budget between exhibit fetches ──────────────────────────────────────
def test_MINOR_4_the_time_budget_is_checked_before_every_exhibit_fetch(monkeypatch):
    now = [0.0]

    class _Slow(_Sec):
        def __call__(self, url: str, **kw: Any):
            now[0] += 10.0                                   # each GET takes 10 s
            return super().__call__(url, **kw)
    fake = _Slow({IDX: STANDARD, "ex991.htm": _html("release"), "ex992.htm": _html("deck")})
    monkeypatch.setattr(eb, "_get", fake)
    got = eb.fetch_8k_exhibits(CIK, ACC, primary_document=MAIN, deadline=15.0,
                               clock=lambda: now[0])
    # list at t=0, EX-99.1 at t=10 (<= 15), EX-99.2 would start at t=20 (> 15): stopped
    assert got.status == eb.EX_TIMED_OUT and got.reason_code() == "time_budget"
    assert [u.rsplit("/", 1)[-1] for u in fake.urls] == [IDX, "ex991.htm"]


def test_MINOR_4_a_read_the_time_budget_cut_short_defers_the_document(tmp_path):
    cut = eb.ExhibitRead(eb.EX_TIMED_OUT, "time_budget: ran out before ex992.htm")
    out, rows, model = _run(tmp_path, "v3", lambda cik, acc, **kw: cut)
    assert model.bundles == [] and rows == [] and out["n_called"] == 0
    assert out["n_deferred"] == 2                    # both items retry on the next run
    assert any("deferred" in p for p in sr.event_interpreter_problems(out))


# ── MINOR 5: a partial read says what was read ────────────────────────────────────────────
def test_MINOR_5_a_partial_read_names_the_exhibits_read_and_not_read(tmp_path):
    part = eb.ExhibitRead(eb.EX_PARTIAL, "exhibit_fetch_failed: ex992.htm", [
        eb.ExhibitDoc("ex991.htm", "EX-99.1", 2, "PR", eb.DOC_READ, 7, 7, False, "Release"),
        eb.ExhibitDoc("ex992.htm", "EX-99.2", 3, "CFO", eb.DOC_FETCH_FAILED)])
    out, rows, _ = _run(tmp_path, "v3", lambda cik, acc, **kw: part)
    assert (out["n_exhibits_partial"], out["n_exhibits_failed"]) == (2, 0)
    problems = " | ".join(sr.event_interpreter_problems(out))
    assert "were read only in part" in problems
    assert "read ex991.htm, not read ex992.htm (fetch_failed)" in problems
    assert "main document alone" not in problems and "without them" not in problems
    assert "exhibits=read:0/none:0/partial:2/failed:0" in sr.event_feed_line(out)
