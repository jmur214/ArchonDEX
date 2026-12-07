"""tests/test_rule_book.py — the rule book (intelligence/rule_book, scripts/run_rule_book):
the PM desk's no-model control. Offline, synthetic prices.

Locks: the ranking is 12-1 momentum and nothing else; a short or stale history is not
ranked; a broken panel files nothing; the call is the desk's own format, fully invested;
one call a calendar month; the desk's order builder and record read it unchanged, hold
between rebalances and trade to the new ranking at the next one.
"""
import datetime as dt
import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from intelligence.pm_desk import pm_book, pm_service
from intelligence.rule_book import rule_book as rb
from paper_trader.pm_constructor import PMConstructor
from scripts import run_rule_book as runner

REPO = Path(__file__).resolve().parents[1]
DAYS = pd.bdate_range("2025-06-02", "2026-12-04")
AS_OF = "2026-11-27"
NAMES = [f"S{i:03d}" for i in range(40)]


def _series(start, drift, days=DAYS):
    return pd.Series(start * np.cumprod(np.full(len(days), 1.0 + drift)), index=days)


@pytest.fixture
def closes():
    """Forty stocks whose drift rises with their number: S039 has the most momentum."""
    c = {s: _series(50.0 + i, 0.0002 * i) for i, s in enumerate(NAMES)}
    c["SPY"] = _series(400.0, 0.0004)
    return c


def test_scores_are_the_12_month_return_to_one_month_ago(closes):
    sc = rb.momentum_scores(closes, NAMES, AS_OF)
    assert list(sc.index[:3]) == ["S039", "S038", "S037"]
    assert sc["S010"] == pytest.approx(1.002 ** (252 - 21) - 1, rel=1e-9)
    # the last month does not count: a crash inside it leaves the score where it was
    crashed = dict(closes)
    crashed["S039"] = closes["S039"].copy()
    crashed["S039"][crashed["S039"].index > pd.Timestamp("2026-11-10")] *= 0.5
    assert rb.momentum_scores(crashed, NAMES, AS_OF)["S039"] == pytest.approx(sc["S039"])
    # nothing after as_of leaks in
    late = dict(closes)
    late["S000"] = closes["S000"].copy()
    late["S000"][late["S000"].index > pd.Timestamp(AS_OF)] *= 9.0
    assert rb.momentum_scores(late, NAMES, AS_OF)["S000"] == pytest.approx(sc["S000"])


def test_a_short_or_stopped_history_is_not_ranked(closes):
    closes["NEW"] = _series(10.0, 0.01, DAYS[-120:])          # too short for 12 months
    closes["HALT"] = _series(10.0, 0.01, DAYS[:-40])          # stopped trading
    sc = rb.momentum_scores(closes, NAMES + ["NEW", "HALT", "ABSENT"], AS_OF)
    assert not {"NEW", "HALT", "ABSENT"} & set(sc.index) and len(sc) == 40


def test_the_call_is_fifteen_equal_weights_in_the_desks_own_format(closes):
    call = rb.build_rule_call(AS_OF, closes, NAMES, min_eligible=30)
    pos = call["positions"]
    assert [p["symbol"] for p in pos] == [f"S{i:03d}" for i in range(39, 24, -1)]
    assert {p["target_weight"] for p in pos} == {0.0666}
    assert 0.99 < sum(p["target_weight"] for p in pos) <= 1.0          # fully invested
    assert all(p["entry_ref_date"] == AS_OF and p["entry_ref_price"] > 0 for p in pos)
    assert call["provenance"]["model_id_served"] == "rule:mom_12_1_top15/v1"
    assert call["usage"]["cost_usd"] == 0.0
    # the same inputs give the same call, byte for byte
    assert call == rb.build_rule_call(AS_OF, closes, NAMES, min_eligible=30)


def test_a_broken_price_panel_files_nothing(closes):
    with pytest.raises(ValueError, match="only 40 of 40 names can be ranked"):
        rb.build_rule_call(AS_OF, closes, NAMES)                # the real floor is 200
    few = {k: v for k, v in closes.items() if k in NAMES[:10] + ["SPY"]}
    with pytest.raises(ValueError, match="only 10"):
        rb.build_rule_call(AS_OF, few, NAMES, min_eligible=0)   # fewer than 15 to hold


def test_one_call_a_calendar_month():
    calls = [{"as_of": "2026-11-02"}]
    assert not rb.due(calls, "2026-11-27") and rb.due(calls, "2026-12-01") and rb.due([], AS_OF)


def test_the_order_builder_holds_between_rebalances_and_trades_to_the_next_ranking(closes):
    """A month-old call is still in force (the desk's 10-day rule would have gone to
    stops-only), a drifted winner is NOT trimmed, and the next call's new names are funded
    by selling the ones that dropped out."""
    first = rb.build_rule_call("2026-10-30", closes, NAMES, min_eligible=30)
    px = lambda s, d: float(closes[s][pd.Timestamp(d)])                 # noqa: E731
    held = {p["symbol"]: int(100_000 * p["target_weight"] / px(p["symbol"], "2026-10-30"))
            for p in first["positions"]}
    kw = dict(max_call_age_days=rb.MAX_CALL_AGE_DAYS, band=rb.BAND, edge=runner.EDGE)
    equity = sum(q * px(s, AS_OF) for s, q in held.items()) * 1.001
    plan = PMConstructor(trade_date="2026-11-30", calls=[first], **kw).construct(
        equity, held, closes)
    assert plan.reject_reason is None and plan.orders == []
    # December's ranking: five laggards have overtaken the bottom five of the old book
    for s in NAMES[:5]:
        closes[s] = closes[s] * np.where(closes[s].index >= pd.Timestamp("2026-05-01"), 20.0, 1.0)
    second = rb.build_rule_call("2026-12-01", closes, NAMES, prev_call=first, min_eligible=30)
    assert set(NAMES[:5]) <= {p["symbol"] for p in second["positions"]}
    assert "out: ['S025', 'S026', 'S027', 'S028', 'S029']" in second["changes"]
    plan = PMConstructor(trade_date="2026-12-02", calls=[first, second], **kw).construct(
        equity, held, closes)
    sides = {o.ticker: o.side for o in plan.orders}
    assert all(sides[s] == "buy" for s in NAMES[:5])
    assert all(sides[s] == "sell" for s in ("S025", "S026", "S027", "S028", "S029"))
    assert all(o.edge == "rule_book" for o in plan.orders)
    last = {s: px(s, "2026-12-01") for s in plan.target_qty}
    assert sum(q * last[s] for s, q in plan.target_qty.items()) <= equity


def test_the_record_is_the_desks_replay_and_stays_fully_invested(closes):
    first = rb.build_rule_call("2026-10-30", closes, NAMES, min_eligible=30)
    book = pm_book.replay([first], closes, upto=DAYS[-1], band=rb.BAND,
                          max_age_days=rb.MAX_CALL_AGE_DAYS)
    s = book.summary()
    assert s["n_open"] == 15 and not book.stale_call and 0.0 <= book.cash_weight < 0.01
    assert s["excess_return"] == pytest.approx(s["book_return"] - s["spy_return"], abs=1e-4)


@pytest.fixture
def root(tmp_path):
    (tmp_path / "config").mkdir()
    shutil.copy(REPO / "config/rule_book.json", tmp_path / "config/rule_book.json")
    return tmp_path


def test_runner_dry_runs_by_default_files_once_a_month_and_reports(root, closes, monkeypatch):
    monkeypatch.setattr(rb, "MIN_ELIGIBLE", 30)
    now = dt.datetime(2026, 11, 30, 14, 0, tzinfo=dt.timezone.utc)
    panel = {k: v[v.index < pd.Timestamp(now.date())] for k, v in closes.items()}
    lines = []
    kw = dict(closes=panel, universe=NAMES + ["SPY"], now=now, out=lines.append)
    st = runner.run(root, **kw)
    assert st["status"] == "dry_run" and st["as_of"] == AS_OF and len(st["picks"]) == 15
    assert "SPY" not in st["picks"] and not (root / "data").exists()
    st = runner.run(root, file=True, **kw)
    assert st["status"] == "ok"
    call = json.loads(Path(st["call_path"]).read_text())
    assert call["as_of"] == AS_OF and len(call["positions"]) == 15
    assert runner.run(root, file=True, **kw)["status"] == "skipped:already_filed_this_month"
    rec = runner.report(root, closes=closes, out=lines.append)
    assert rec["n_calls"] == 1 and rec["n_open"] == 15
    p = runner.plan(root, equity=100_000, closes=closes, positions={},
                    trade_date="2026-11-30", out=lines.append)
    assert len(p.orders) == 15 and all(o.side == "buy" for o in p.orders)


def test_runner_files_nothing_on_a_thin_panel_and_the_shipped_config_is_off(root, closes):
    now = dt.datetime(2026, 11, 30, 14, 0, tzinfo=dt.timezone.utc)
    panel = {k: v[v.index < pd.Timestamp(now.date())] for k, v in closes.items()}
    st = runner.run(root, file=True, closes=panel, universe=NAMES + ["SPY"], now=now,
                    out=lambda *_: None)
    assert st["status"] == "error:no_call" and not (root / "data").exists()
    assert runner.load_config(REPO)["enabled"] is False
