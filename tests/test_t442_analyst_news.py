"""T-442: the analyst's ticker news was broken on every cloud run, and only the model was told.

The earlier tests built the panel from Python LISTS. The real panel comes back from parquet with
`symbols` as numpy ARRAYS, and `array or []` raises on two or more names. So every test here
writes parquet and reads it through the real `load_panel`.
"""
from __future__ import annotations

import datetime as dt
import json

import pandas as pd
import pytest

import intelligence.news_panel as news_panel
from intelligence.analyst import context_builder as cb
from paper_trader import intel_pulse

AS_OF = dt.date(2026, 11, 12)
BOOK = ["SPY", "AGG", "GLD"]


def _row(day: str, symbols, headline: str, content: str = "body", summary: str = "") -> dict:
    row = dict.fromkeys(news_panel.SCHEMA, "")
    row.update(article_id=headline, created_at=pd.Timestamp(day, tz="UTC"), symbols=symbols,
               updated_at=pd.Timestamp(day, tz="UTC"), headline=headline, content=content, summary=summary)
    return row


@pytest.fixture
def panel(tmp_path, monkeypatch):
    monkeypatch.setattr(news_panel, "PANEL_DIR", tmp_path)

    def write(rows):
        df = pd.DataFrame(rows, columns=news_panel.SCHEMA)
        for month, g in df.groupby(df["created_at"].dt.strftime("%Y%m")):
            g.to_parquet(tmp_path / f"news_{month}.parquet", index=False)
    return write


def _heads(section):
    return [i["headline"] for i in section["items"]]


def test_an_article_naming_two_companies_does_not_break_the_section(panel):
    panel([_row("2026-11-10", ["NVDA", "AMD", "SPY"], "chips"), _row("2026-11-11", ["MU"], "memory")])
    got = cb._news_section(AS_OF, BOOK)
    assert got["degraded"] is False and _heads(got) == ["chips"]
    assert got["items"][0]["symbols"] == ["SPY"]


def test_the_newest_items_are_kept_per_symbol_and_read_oldest_first(panel):
    spy = [_row(f"2026-11-{d:02d} 0{h}:00", ["SPY"], f"spy-{d:02d}-{h}") for d in range(1, 11) for h in (1, 2)]
    panel(spy + [_row("2026-11-01 05:00", ["GLD", "NEM"], "gold")])
    got = cb._news_section(AS_OF, BOOK, max_per_symbol=3)
    assert _heads(got) == ["gold", "spy-09-2", "spy-10-1", "spy-10-2"]


def test_old_items_are_counted_not_shown_and_the_newest_match_is_named(panel):
    panel([_row("2026-10-28", ["SPY", "QQQ"], "fifteen days"), _row("2026-10-29", ["SPY"], "fourteen days"),
           _row("2026-11-11", ["WFC"], "bank")])
    cov = (got := cb._news_section(AS_OF, BOOK))["coverage"]
    assert _heads(got) == ["fourteen days"]
    assert (cov["matched_items"], cov["matched_items_too_old"]) == (1, 1)
    assert cov["newest_match_created_at"].startswith("2026-10-29")


def test_a_feed_that_stopped_tagging_the_book_shows_nothing_stale(panel):
    """Alpaca's supplier since 2026-11-16 names one company per article and never an ETF."""
    panel([_row("2026-10-16", ["SPY", "QQQ"], "last one"), _row("2026-11-11", ["WFC"], "bank")])
    got = cb._news_section(AS_OF, BOOK)
    assert got["items"] == [] and got["degraded"] is False
    assert got["coverage"]["thin_coverage"] is True
    assert got["coverage"]["newest_match_created_at"].startswith("2026-10-16")


def test_the_summary_is_used_when_the_article_has_no_body(panel):
    panel([_row("2026-11-11", ["SPY"], "h", content="", summary="the short version")])
    assert cb._news_section(AS_OF, BOOK)["items"][0]["summary"] == "the short version"


def test_nothing_from_the_day_itself_leaks_in(panel):
    panel([_row("2026-11-12 00:00", ["SPY"], "today"), _row("2026-11-11 23:59", ["SPY"], "yesterday")])
    assert _heads(cb._news_section(AS_OF, BOOK)) == ["yesterday"]


def test_the_bundle_names_its_version_and_its_broken_sections(monkeypatch):
    def broken(as_of):
        raise RuntimeError("down")
    bundle = cb.build_bundle(AS_OF, watchlist=BOOK, load_panel=broken)
    assert bundle["bundle_version"] == "analyst_input/v3"
    assert cb.degraded_sections(bundle)["news"] == "news_error:RuntimeError"
    assert "portfolios" not in cb.degraded_sections(bundle)


def test_the_daily_line_says_which_inputs_are_broken(tmp_path):
    raw = tmp_path / "raw.json"
    raw.write_text(json.dumps({"input_sections_degraded": {"news": "news_error:ValueError"}}))
    assert intel_pulse._degraded_inputs(str(raw)) == {"news": "news_error:ValueError"}
    assert intel_pulse._degraded_inputs(None) == {}
    raw.write_text("{}")
    assert intel_pulse._degraded_inputs(str(raw)) == {"raw_archive": "unreadable:KeyError"}


def test_both_arms_report_a_broken_input_through_the_real_daily_step(tmp_path, monkeypatch):
    from intelligence.analyst import anthropic_adapter
    from tests.test_intel_pulse_t310 import VALID_NOTE
    reply = {"text": VALID_NOTE, "model_id_served": "m", "usage": {"cost_usd": 0.001}, "n_tool_calls": 0}
    monkeypatch.setattr(intel_pulse, "_model_call_or_none", lambda tier, settings: lambda *a, **k: reply)
    monkeypatch.setattr(anthropic_adapter, "make_agentic_call", lambda *a, **k: lambda *b, **c: reply)
    monkeypatch.setattr("intelligence.event_call.run_forward.pulse_step",
                        lambda *a, **k: {"status": "ok", "reason": "no_new_docs", "n_ok": 0})

    def broken(as_of=None, **k):
        raise ValueError("The truth value of an array is ambiguous")
    run = intel_pulse.run_intel_pulse("2026-07-10", portfolios={"sleeve": {"SPY": 0.66}}, allowlist=["SPY"],
                                      root=str(tmp_path), now_iso="2026-07-10T13:00:00", load_panel=broken)
    for arm in (run.analyst, run.agentic):
        assert arm["status"] == "ok"
        assert arm["inputs_degraded"]["news"] == "news_error:ValueError"
    assert "news:news_error:ValueError" in run.summary_line()
    for name in ("raw", "agentic_raw"):
        saved = json.loads(next(tmp_path.rglob(f"{name}_2026-07-10.json")).read_text())
        assert saved["input_bundle_version"] == "analyst_input/v3"
        assert "news" in saved["input_sections_degraded"]
