"""The analyst's ticker news must be the NEWEST items on file, not the oldest.

Found by the 2026-12-03 owner audit: `_news_section` sorted the whole panel
ascending and sliced the head, and `load_panel(as_of=...)` returns every month
since inception — so once more than 24 items matched, the slice froze on the
oldest 24 ever collected and never moved again.
"""
import datetime as dt

import pandas as pd

from intelligence.analyst.context_builder import _news_section, _newest_per_symbol


def _panel(n_days: int, symbols):
    rows = []
    start = pd.Timestamp("2026-08-01", tz="UTC")
    for d in range(n_days):
        for s in symbols:
            rows.append({"created_at": start + pd.Timedelta(days=d), "symbols": [s],
                         "headline": f"{s} day {d:03d}", "content": "..."})
    return pd.DataFrame(rows, columns=["created_at", "symbols", "headline", "content"])


def test_slice_holds_the_newest_items_when_the_panel_is_deep():
    df = _panel(100, ["SPY", "GLD"])
    as_of = dt.date(2026, 11, 9)          # inside the 14-day age limit (T-442)
    sec = _news_section(as_of, ["SPY", "AGG", "GLD"], load_panel=lambda as_of: df)
    heads = [it["headline"] for it in sec["items"]]
    assert len(heads) == 16                                # 8 per covered symbol
    assert "SPY day 099" in heads and "GLD day 099" in heads
    assert "SPY day 000" not in heads                       # the frozen-oldest defect
    assert min(it["created_at"] for it in sec["items"]).startswith("2026-11-01")
    # still returned oldest-first, so the bundle stays deterministic and readable
    assert [it["created_at"] for it in sec["items"]] == sorted(
        it["created_at"] for it in sec["items"])


def test_slice_moves_forward_as_days_are_added():
    a = _news_section(dt.date(2026, 9, 30), ["SPY"], load_panel=lambda as_of: _panel(50, ["SPY"]))
    b = _news_section(dt.date(2026, 9, 30), ["SPY"], load_panel=lambda as_of: _panel(60, ["SPY"]))
    assert a["items"][-1]["headline"] == "SPY day 049"
    assert b["items"][-1]["headline"] == "SPY day 059"


def test_one_busy_symbol_cannot_crowd_out_another():
    busy = _panel(40, ["SPY"])
    quiet = pd.DataFrame([{"created_at": pd.Timestamp("2026-09-01", tz="UTC"),
                           "symbols": ["GLD"], "headline": "GLD lone item", "content": "..."}])
    df = pd.concat([busy, quiet], ignore_index=True)
    sec = _news_section(dt.date(2026, 9, 10), ["SPY", "GLD"], load_panel=lambda as_of: df)
    heads = [it["headline"] for it in sec["items"]]
    assert "GLD lone item" in heads
    assert sum(h.startswith("SPY") for h in heads) == 8


def test_multi_symbol_item_counts_against_each_symbol():
    items = [{"created_at": f"2026-08-{d:02d}", "headline": f"h{d}", "symbols": ["A", "B"]}
             for d in range(1, 6)]
    kept = _newest_per_symbol(items, 2)
    assert [it["headline"] for it in kept] == ["h4", "h5"]
    assert _newest_per_symbol(items, 0) == []
