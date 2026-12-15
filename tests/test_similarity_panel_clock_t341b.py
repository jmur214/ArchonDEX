# tests/test_similarity_panel_clock_t341b.py
"""T-341b — the similarity panel had NO clock and went 8 weeks stale.

The design point under test: the clock ages the refresh RECEIPT, not the panel's
newest decision_date, because that date cannot distinguish "no new 10-Ks were filed"
(healthy — filings are sharply seasonal) from "the refresh never ran" (a dead clock).
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

from paper_trader.clock_census import _similarity_panel_refreshed, REGISTRY, ADVANCED, MISS

REL = "data/edgar/similarity_panel_refresh.json"


def _receipt(root, days_ago=0, budget=45, **kw):
    p = root / REL
    p.parent.mkdir(parents=True, exist_ok=True)
    ts = (datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat()
    p.write_text(json.dumps({"refreshed_at": ts, "budget_days": budget,
                             "newest_decision_date": "2026-06-23",
                             "rows_added": kw.get("rows_added", 0)}))
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def test_missing_receipt_is_a_MISS_not_a_skip(tmp_path):
    """FAIL-CLOSED: you cannot census what you cannot read."""
    r = _similarity_panel_refreshed(tmp_path, "2026-08-15")
    assert r.status == MISS and "no refresh receipt" in r.detail


def test_unparseable_receipt_is_a_MISS(tmp_path):
    p = tmp_path / REL
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("{ not json")
    assert _similarity_panel_refreshed(tmp_path, "2026-08-15").status == MISS


def test_fresh_refresh_advances(tmp_path):
    as_of = _receipt(tmp_path, days_ago=0)
    assert _similarity_panel_refreshed(tmp_path, as_of).status == ADVANCED


def test_refresh_that_found_NOTHING_still_advances(tmp_path):
    """THE POINT: a refresh that ran and added zero rows is HEALTHY. Aging the
    panel's decision_date instead would call this a stall during a filing lull."""
    as_of = _receipt(tmp_path, days_ago=3, rows_added=0)
    r = _similarity_panel_refreshed(tmp_path, as_of)
    assert r.status == ADVANCED, "a ran-and-found-nothing refresh must not be a MISS"


def test_stale_refresh_is_a_MISS_with_the_age(tmp_path):
    as_of = _receipt(tmp_path, days_ago=60)
    r = _similarity_panel_refreshed(tmp_path, as_of)
    assert r.status == MISS
    assert "EXCEEDS" in r.detail and "60d" in r.detail


def test_budget_boundary_is_inclusive(tmp_path):
    assert _similarity_panel_refreshed(tmp_path, _receipt(tmp_path, 45)).status == ADVANCED
    assert _similarity_panel_refreshed(tmp_path, _receipt(tmp_path, 46)).status == MISS


# T-428 (2026-12-03): this test used to assert the clock was REGISTERED. The clock is now
# RETIRED — the refresh was never scheduled (no plist, cron or pulse step; the only receipt
# is the 2026-08-15 ran=false bootstrap) and the panel has no consumer (the T-341 flag was
# never built; B-6 Lazy Prices was refuted in both arms), so it alarmed every day about a
# feed nothing feeds and nothing reads. The check's design, tested above, is kept intact
# for whoever re-registers it. Re-pointed, not deleted: the one-registry rule now reads
# "the receipt is either covered by a live clock or recorded as a retired one, with the
# condition for bringing it back".
def test_clock_is_RETIRED_with_its_reregister_condition_not_silently_dropped():
    from paper_trader.clock_census import CLOCK_NOTES, RETIRED_CLOCKS
    assert "similarity_panel_refreshed" not in {c.name for c in REGISTRY}
    assert "similarity_panel_refreshed" not in CLOCK_NOTES
    rec = RETIRED_CLOCKS["similarity_panel_refreshed"]
    assert rec["artifact"] == REL and rec["retired"] == "2026-12-03"
    assert "never been scheduled" in rec["reason"] and "REFUTED" in rec["reason"]
    assert "FIRST schedule the refresh" in rec["reregister_when"]
