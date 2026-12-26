"""T-443: what the first paid call (2026-12-16) showed, read by hand.

It bought seven names and had read the filings of two and the news of four, although its
prompt requires both before a name goes into the book. Nothing noticed. What the tools had
answered was not kept, so a claim could only be checked by asking again the same evening. And
Berkshire's news came back empty: the tape writes BRK/B, the desk asked for BRK.B.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest
import requests

from intelligence.pm_desk import pm_service
from intelligence.pm_desk.pm_tools import make_news_fn
from tests.test_pm_desk import (  # noqa: F401 — fixtures and the desk's own fakes
    AS_OF, _call_adapter, _final, _pos, _reply, _run, _service, _tool_turn,
    closes, root)


class _Tools:
    def __init__(self, *trace, offered=pm_service.REQUIRED_READS):
        self.trace, self.offered = trace, offered

    def trace_dicts(self):
        return [{"tool": t, "input": i, "is_error": e} for t, i, e in self.trace]

    def specs(self):
        return [{"name": n} for n in self.offered]


def _full(sym):
    return [(t, {"ticker": sym}, False) for t in pm_service.REQUIRED_READS]


def test_a_new_name_owes_every_required_read_and_a_failed_read_is_not_a_read():
    t = _Tools(("price_stats", {"tickers": ["AMGN", "BRK-B"]}, False), ("fundamentals", {"ticker": "AMGN"}, False),
               ("news", {"ticker": "AMGN"}, True), *_full("REGN"))
    gaps = pm_service.research_gaps(["AMGN", "REGN", "BRK.B"], t, prev_call=None)
    assert gaps == {"AMGN": ["filings", "news", "short_interest"],
                    "BRK.B": ["fundamentals", "filings", "news", "short_interest"]}


def test_a_held_name_a_fund_and_an_unavailable_tool_owe_nothing_extra():
    held = {"positions": [{"symbol": "KO"}]}
    t = _Tools(("price_stats", {"tickers": ["GLD", "LH"]}, False), ("news", {"ticker": "GLD"}, False))
    assert pm_service.research_gaps(["KO", "GLD"], t, prev_call=held, funds=frozenset({"GLD"})) == {}
    t.offered = ("price_stats", "screen_universe")
    assert pm_service.research_gaps(["LH"], t, prev_call=None) == {}


def test_a_list_counts_only_as_far_as_the_tool_answers_it():
    """The tools that take a list answer the first 12 names; a 13th was asked, not read."""
    names = [f"N{i:02d}" for i in range(14)]
    t = _Tools(("price_stats", {"tickers": names}, False), offered=("price_stats",))
    assert pm_service.research_gaps(names, t, prev_call=None) == {
        "N12": ["price_stats"], "N13": ["price_stats"]}


def test_the_message_names_each_gap_and_an_unreadable_answer_goes_to_the_firewall():
    review = pm_service.make_research_review(_Tools(*_full("REGN")), prev_call=None)
    msg = review("Here is my book.\n" + _reply([_pos("REGN", 0.1), _pos("LH", 0.1)]))
    assert "LH: price_stats, fundamentals, filings, news, short_interest" in msg
    assert "REGN" not in msg
    assert review(_reply([_pos("REGN", 0.1)])) is None
    assert review("no json here") is None and review(json.dumps({"positions": [1]})) is None


def test_an_answer_is_sent_back_once_and_the_second_one_is_used(monkeypatch):
    asked = []
    out, sess, ran = _call_adapter([_final("first"), _tool_turn("news"), _final("second")], monkeypatch=monkeypatch,
                                   review=lambda text: asked.append(text) or "read LH")
    assert asked == ["first"]                                    # never a second time
    assert sess.bodies[1]["messages"][1:] == [
        {"role": "assistant", "content": [{"type": "text", "text": "first"}]}, {"role": "user", "content": "read LH"}]
    assert out["text"] == "second" and out["first_text"] == "first" and ran == ["news"]
    assert out["stopped"] == "end_turn"


def test_no_message_means_no_extra_turn(monkeypatch):
    out, sess, _ = _call_adapter([_final("first")], monkeypatch=monkeypatch, review=lambda text: None)
    assert len(sess.bodies) == 1 and out["text"] == "first" and out["first_text"] is None


@pytest.mark.parametrize("second", [
    {**_final(""), "stop_reason": "refusal"}, requests.exceptions.ReadTimeout("slow")])
def test_a_paid_answer_survives_a_second_round_that_fails(monkeypatch, second):
    out, _, _ = _call_adapter([_final("first"), second], monkeypatch=monkeypatch, review=lambda text: "read LH")
    assert out["text"] == "first" and out["stopped"] == "review_unanswered" and out["usage"]["cost_usd"] > 0


def test_an_answer_given_under_a_cap_is_not_sent_back(monkeypatch):
    out, sess, _ = _call_adapter([_tool_turn("news", "news"), _final("capped")], max_calls=1, monkeypatch=monkeypatch,
                                 review=lambda text: "read LH")
    assert out["text"] == "capped" and out["stopped"] == "max_calls" and len(sess.bodies) == 2
    out, sess, _ = _call_adapter([_final("dear")], monkeypatch=monkeypatch, max_cost_usd=0.01,
                                 review=lambda text: "read LH")
    assert out["text"] == "dear" and len(sess.bodies) == 1


def test_the_run_sends_an_unread_book_back_and_files_the_gap_that_is_left(root, closes, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    look = _tool_turn("price_stats")
    look["content"][1]["input"] = {"tickers": ["AAA"]}
    book = _final(_reply([_pos("AAA", 0.2), _pos("CCC", 0.1)]))
    st, sess, lines = _run(root, closes, [book, look, book], make_call=True)
    assert st["status"] == "ok" and len(sess.bodies) == 3
    assert "AAA: price_stats; CCC: price_stats" in sess.bodies[1]["messages"][-1]["content"]
    filed = json.loads(Path(st["call_path"]).read_text())
    assert filed["provenance"]["research_gaps"] == {"CCC": ["price_stats"]}
    assert [ln for ln in lines if "BOUGHT UNREAD: 1 new name" in ln and "CCC" in ln]
    raw = json.loads(Path(st["raw_path"]).read_text())
    assert raw["first_response"] == raw["response"]
    assert [r["tool"] for r in raw["tool_results"]] == ["price_stats"] and "AAA" in raw["tool_results"][0]["result"]
    assert raw["input_bundle"]["as_of"] == AS_OF


def test_a_fund_in_the_book_does_not_owe_filings(root, closes, monkeypatch):  # noqa: F811
    """SPY is in the config's fund list; the SEC tools are on offer in this run."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    (root / "data/macro_data/alt").mkdir(parents=True)
    (root / "data/macro_data/alt/edgar_company_tickers.json").write_text(json.dumps(
        {"data": {"0": {"cik_str": 1234, "ticker": "AAA"}}}))
    look = _tool_turn("price_stats")
    look["content"][1]["input"] = {"tickers": ["SPY"]}
    st, sess, _ = _run(root, closes, [look, _final(_reply([_pos("SPY", 0.2)]))], make_call=True,
                       sec_get_json=lambda url: {})
    assert "filings" in st["tools"] and st["status"] == "ok" and len(sess.bodies) == 2


def test_words_instead_of_json_the_second_time_leave_the_first_book_standing(root, closes, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    st, _, _ = _run(root, closes, [_final(_reply([_pos("AAA", 0.2)])), _final("It stands as filed.")], make_call=True)
    assert st["status"] == "ok"
    filed = json.loads(Path(st["call_path"]).read_text())
    assert [p["symbol"] for p in filed["positions"]] == ["AAA"]
    assert filed["provenance"]["agentic_stopped"] == "review_unanswered"


def test_an_ordinary_answer_keeps_its_own_stop_mark(tmp_path, closes):  # noqa: F811
    res = _service(tmp_path, closes, _reply([_pos("AAA", 0.2)]))
    res = res[0] if isinstance(res, tuple) else res
    assert res.status == "ok" and res.call["provenance"]["agentic_stopped"] == "end_turn"


@pytest.mark.parametrize("asked", ["BRK.B", "BRK-B", "BRK/B"])
def test_a_share_class_finds_its_news_under_any_spelling(asked):
    panel = pd.DataFrame({"created_at": pd.to_datetime(["2026-12-01", "2026-12-02", "2026-12-03"], utc=True),
                          "symbols": [["BRK/B"], ["BRK/A"], ["BRK"]], "headline": ["b", "a", "bare"],
                          "content": ["", "", ""]})
    assert [r["headline"] for r in make_news_fn(panel, "2026-12-10")(asked, 5)] == ["b"]
