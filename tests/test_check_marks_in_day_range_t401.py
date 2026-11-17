# tests/test_check_marks_in_day_range_t401.py
"""T-401 — the second-source check on recovered live-book marks.

Fixtures: the derived 2026-11-17 closes of both books, and the Yahoo daily bars
(split-adjusted) fetched on 2026-11-17 for 2026-10-26..11-17 (MTUM.csv 9adc3eca…,
QUAL.csv d375b2f9…, SPY.csv 2c6d975e…). No network here.
"""
from __future__ import annotations

import json
from pathlib import Path

import scripts.check_marks_in_day_range as ck

FIX = Path(__file__).parent / "fixtures" / "corporate_actions"
YF = FIX / "yahoo_ohlc_fetched_2026_11_17"
MOM = FIX / "momentum_closes_derived_2026_11_17.json"
QUAL = FIX / "quality_closes_derived_2026_11_17.json"
SINCE = "2026-10-26"


def test_every_recovered_mark_sits_inside_its_days_range(capsys):
    assert ck.main(["--closes", str(MOM), "--ohlc-dir", str(YF), "--split",
                    "MTUM:2026-11-05:4", "--since", SINCE]) == 0
    assert "32/32 prices inside" in capsys.readouterr().out      # 16 days x {MTUM, SPY}
    assert ck.main(["--closes", str(QUAL), "--ohlc-dir", str(YF), "--split",
                    "QUAL:2026-11-05:4", "--since", SINCE]) == 0


def test_the_split_ratio_is_load_bearing():
    """Without the 4:1, every pre-split MTUM mark is 4x its day's range."""
    rows = ck.check(json.loads(MOM.read_text()), ck.read_bars(YF, ["MTUM", "SPY"]),
                    {}, SINCE)
    bad = {(r["date"], r["symbol"]) for r in rows if not r["ok"]}
    assert ("2026-11-04", "MTUM") in bad and ("2026-11-05", "MTUM") not in bad


def test_a_price_outside_the_range_fails(tmp_path, capsys):
    c = json.loads(MOM.read_text())
    c["2026-11-17"]["MTUM"] = 66.5                     # Yahoo 11-17 high is 66.01
    p = tmp_path / "c.json"
    p.write_text(json.dumps(c))
    assert ck.main(["--closes", str(p), "--ohlc-dir", str(YF), "--split",
                    "MTUM:2026-11-05:4", "--since", SINCE]) == 1
    assert "FAIL 2026-11-17 MTUM 66.5" in capsys.readouterr().out


def test_a_day_with_no_second_source_bar_FAILS_never_skips(capsys):
    """The closes start 2026-09-14; the bars 2026-10-26. Unverifiable is a failure."""
    assert ck.main(["--closes", str(MOM), "--ohlc-dir", str(YF), "--split",
                    "MTUM:2026-11-05:4"]) == 1
    assert "NO BAR in the second source" in capsys.readouterr().out


def test_nothing_compared_is_a_failure(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"2026-11-17": {"MTUM": 65.6501}}))
    assert ck.main(["--closes", str(p), "--ohlc-dir", str(YF), "--since", "2026-12-01"]) == 1
