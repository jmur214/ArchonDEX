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


def _fake_yfinance(monkeypatch, history):
    """A stand-in `yfinance` module: Ticker(sym).history(...) -> history(sym)."""
    import sys
    import types
    mod = types.ModuleType("yfinance")

    class Ticker:
        def __init__(self, sym):
            self.sym = sym

        def history(self, **kw):
            return history(self.sym)
    mod.Ticker = Ticker
    monkeypatch.setitem(sys.modules, "yfinance", mod)


def _real_bars(sym):
    import pandas as pd
    return pd.read_csv(YF / f"{sym}.csv", index_col="Date", parse_dates=True)


def test_REVIEW_C_yfinances_empty_frame_is_exit_2_and_a_retry_is_not_blocked(
        tmp_path, monkeypatch, capsys):
    """yfinance's usual failure is an EMPTY frame with a RangeIndex, no error; it
    crashed the tool (AttributeError, exit 1) and left --ohlc-dir behind, so the
    retry was refused."""
    import pandas as pd
    out = tmp_path / "yf"
    args = ["--closes", str(MOM), "--ohlc-dir", str(out), "--fetch", "--split",
            "MTUM:2026-11-05:4", "--since", SINCE]
    _fake_yfinance(monkeypatch, lambda sym: pd.DataFrame())
    assert ck.main(args) == 2
    assert "returned no daily bars" in capsys.readouterr().err
    assert not out.exists(), "a failed fetch must not leave the target behind"
    _fake_yfinance(monkeypatch, _real_bars)                  # the retry, now healthy
    assert ck.main(args) == 0
    assert sorted(p.name for p in out.iterdir()) == ["MTUM.csv", "SPY.csv"]


class YFRateLimitError(Exception):
    """Like yfinance's own: NOT an OSError/ValueError, so only the fetch's wrap
    turns it into exit 2."""


def test_REVIEW_C_a_raising_fetch_and_an_existing_target_are_exit_2(tmp_path, monkeypatch,
                                                                     capsys):
    def _second_symbol_fails(sym):
        if sym == "SPY":                      # MTUM fetched, then SPY raises mid-run
            raise YFRateLimitError("Too Many Requests. Rate limited.")
        return _real_bars(sym)
    _fake_yfinance(monkeypatch, _second_symbol_fails)
    out = tmp_path / "yf"
    args = ["--closes", str(MOM), "--ohlc-dir", str(out), "--fetch"]
    assert ck.main(args) == 2 and not out.exists()
    assert "SPY: the fetch raised YFRateLimitError" in capsys.readouterr().err
    partial = [p for p in tmp_path.iterdir() if p.name.startswith(".yf.fetching-")]
    assert len(partial) == 1 and [f.name for f in partial[0].iterdir()] == ["MTUM.csv"], \
        "the partial fetch is left beside, under its own name (nothing is deleted)"
    # a HEALTHY second source, so only the existing target can refuse (the failing
    # fetch above would have returned 2 whatever the guard did)
    _fake_yfinance(monkeypatch, _real_bars)
    out.mkdir()
    assert ck.main([*args, "--split", "MTUM:2026-11-05:4", "--since", SINCE]) == 2
    assert "already exists" in capsys.readouterr().err
    assert list(out.iterdir()) == []


def test_REVIEW_C_unparseable_inputs_are_exit_2(tmp_path):
    bad = tmp_path / "c.json"
    bad.write_text("[1, 2]")                                  # not a {day: {sym: px}}
    assert ck.main(["--closes", str(bad), "--ohlc-dir", str(YF)]) == 2
    bars = tmp_path / "bars"
    bars.mkdir()
    (bars / "MTUM.csv").write_text("Date,Open\n2026-11-17,1\n")   # no Low/High
    one = tmp_path / "one.json"
    one.write_text(json.dumps({"2026-11-17": {"MTUM": 65.6501}}))
    assert ck.main(["--closes", str(one), "--ohlc-dir", str(bars)]) == 2


def test_nothing_compared_is_a_failure(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"2026-11-17": {"MTUM": 65.6501}}))
    assert ck.main(["--closes", str(p), "--ohlc-dir", str(YF), "--since", "2026-12-01"]) == 1
