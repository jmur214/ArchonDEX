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
from paper_trader.pm_constructor import PMConstructor, rule_book_constructor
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


def test_one_missing_bar_on_a_measuring_day_does_not_drop_a_name(closes):
    sc = rb.momentum_scores(closes, NAMES, AS_OF)
    days = closes["S039"][closes["S039"].index <= pd.Timestamp(AS_OF)].index
    gap = dict(closes)
    gap["S039"] = closes["S039"].drop(days[-1 - rb.SKIP])     # no bar 21 sessions ago
    got = rb.momentum_scores(gap, NAMES, AS_OF)
    assert "S039" in got.index and got["S039"] == pytest.approx(sc["S039"], rel=0.01)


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
    shutil.copy(REPO / "config/pm_desk.json", tmp_path / "config/pm_desk.json")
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


def test_compare_puts_the_desk_the_rule_and_spy_on_the_same_window(root, closes):
    """The desk started two weeks before the rule book; both are measured from the later
    start, so neither is credited with days the other did not trade."""
    shutil.copy(REPO / "config/pm_desk.json", root / "config/pm_desk.json")
    lines = []
    assert runner.compare(root, closes=closes, out=lines.append) == {
        "desk_calls": 0, "rule_calls": 0}
    desk_call = rb.build_rule_call("2026-10-30", closes, NAMES[:20], min_eligible=15)
    rule_call = rb.build_rule_call("2026-11-13", closes, NAMES, min_eligible=30)
    pm_service.persist_call(desk_call, str(root / "data/intel/pm_desk/calls"))
    pm_service.persist_call(rule_call, str(root / "data/intel/rule_book/calls"))
    res = runner.compare(root, closes=closes, out=lines.append)
    assert res["since"] == "2026-11-13" and res["through"] == str(DAYS[-1].date())
    since, end = pd.Timestamp("2026-11-13"), DAYS[-1]
    assert res["spy"] == pytest.approx(closes["SPY"][end] / closes["SPY"][since] - 1, abs=1e-4)
    desk_nav = pm_book.replay([desk_call], closes, upto=end).nav
    assert res["desk"] == pytest.approx(desk_nav[end] / desk_nav[since] - 1, abs=1e-4)
    # the rule book holds the faster names, so it leads the desk's slower fifteen here
    assert res["rule_book"] > res["desk"] and res["desk_minus_rule_book"] < 0
    assert res["sessions"] == len([d for d in DAYS if d > since])
    assert any("PM desk" in ln and "rule book" in ln and "SPY" in ln for ln in lines)


def test_runner_fetches_enough_history_to_rank_and_every_name_it_has_held(root, closes,
                                                                          monkeypatch):
    """The live path: prices come from the data client. The window must cover the 252
    sessions the score needs, and a held name that has left the index is still priced."""
    monkeypatch.setattr(rb, "MIN_ELIGIBLE", 30)
    # the price fetch only accepts symbols spelled like US equities, so letters here
    names = [f"{chr(65 + i // 26)}{chr(65 + i % 26)}Q" for i in range(40)]
    closes = {n: closes[s] for n, s in zip(names, NAMES)} | {"SPY": closes["SPY"]}
    closes["GONE"] = _series(60.0, 0.01)
    old = rb.build_rule_call("2026-10-30", closes, names[:20] + ["GONE"], min_eligible=15)
    assert "GONE" in {p["symbol"] for p in old["positions"]}     # held, no longer a member
    pm_service.persist_call(old, str(root / "data/intel/rule_book/calls"))

    class Client:
        asked = []

        def fetch_daily_closes(self, symbols, lookback_days):
            self.asked.append((list(symbols), lookback_days))
            return {s: closes[s] for s in symbols if s in closes}

    now = dt.datetime(2026, 11, 30, 14, 0, tzinfo=dt.timezone.utc)
    st = runner.run(root, client=Client(), universe=names + ["SPY"], now=now,
                    out=lambda *_: None)
    asked = {s for syms, _ in Client.asked for s in syms}
    assert {"GONE", "SPY", names[-1]} <= asked
    assert all(days >= 430 for _, days in Client.asked)
    # November's ranking is due; GONE is no longer a member, but it was priced for the record
    assert st["status"] == "dry_run" and st["as_of"] == AS_OF and len(st["picks"]) == 15
    assert "GONE" not in st["picks"]
    # and a universe whose prices never arrived files nothing, with a reason, not a crash
    st = runner.run(root, client=Client(), universe=["ZZZQ", "ZZYQ", "SPY"], now=now,
                    out=lambda *_: None)
    assert st["status"] == "error:no_call"


def test_runner_files_nothing_on_a_thin_panel_and_the_shipped_config_is_off(root, closes):
    now = dt.datetime(2026, 11, 30, 14, 0, tzinfo=dt.timezone.utc)
    panel = {k: v[v.index < pd.Timestamp(now.date())] for k, v in closes.items()}
    st = runner.run(root, file=True, closes=panel, universe=NAMES + ["SPY"], now=now,
                    out=lambda *_: None)
    assert st["status"] == "error:no_call" and not (root / "data").exists()
    assert runner.load_config(REPO)["enabled"] is False


def test_rehearsal_three_months_the_account_matches_the_replayed_record(root, closes,
                                                                         monkeypatch):
    """Runner -> ledger -> order builder -> a toy account, every session for three months,
    against the replay. Five names overtake the bottom five part-way, so one monthly call
    rotates the book. The account built by the order builder must hold what the record
    says — the two are computed by different code from the same calls."""
    monkeypatch.setattr(rb, "MIN_ELIGIBLE", 30)
    for s in NAMES[:5]:                                   # enters the ranking for November
        closes[s] = closes[s] * np.where(closes[s].index >= pd.Timestamp("2026-09-15"), 20.0, 1.0)
    sessions = [d for d in DAYS if pd.Timestamp("2026-09-01") <= d <= pd.Timestamp("2026-11-27")]
    kw = dict(max_call_age_days=rb.MAX_CALL_AGE_DAYS, band=rb.BAND, edge=runner.EDGE)
    cash, qty, filed, trade_days = 1_000_000.0, {}, [], []
    for day in sessions:
        now = dt.datetime(day.year, day.month, day.day, 14, 0, tzinfo=dt.timezone.utc)
        panel = {k: v[v.index < day] for k, v in closes.items()}
        st = runner.run(root, file=True, closes=panel, universe=NAMES + ["SPY"], now=now,
                        out=lambda *_: None)
        if st["status"] == "ok":
            filed.append(st["as_of"])
        equity = cash + sum(q * float(panel[s].iloc[-1]) for s, q in qty.items())
        plan = rule_book_constructor(trade_date=str(day.date()), root=str(root)).construct(
            equity, qty, panel)
        assert not plan.degraded and plan.reject_reason is None, plan.reject_reason
        if plan.orders:
            trade_days.append(str(day.date()))
        for o in plan.orders:                             # fill at today's close
            sign = 1 if o.side == "buy" else -1
            qty[o.ticker] = qty.get(o.ticker, 0) + sign * o.qty
            cash -= sign * o.qty * float(closes[o.ticker][day])
        qty = {s: q for s, q in qty.items() if q}
        assert len(qty) <= 15 and all(q > 0 for q in qty.values())

    # one call per calendar month of its date, and the account traded only on rebalances
    assert [d[:7] for d in filed] == ["2026-08", "2026-09", "2026-10", "2026-11"]
    assert trade_days == ["2026-09-01", "2026-11-03"]
    assert set(NAMES[:5]) <= set(qty)                     # November's rotation happened
    calls, bad = pm_service.load_calls(str(root / "data/intel/rule_book/calls"))
    last = sessions[-1]
    book = pm_book.replay(calls, closes, upto=last, band=rb.BAND,
                          max_age_days=rb.MAX_CALL_AGE_DAYS)
    equity = cash + sum(q * float(closes[s][last]) for s, q in qty.items())
    acct_w = {s: q * float(closes[s][last]) / equity for s, q in qty.items()}
    book_w = {p["symbol"]: p["weight"] for p in book.positions}
    assert not bad and set(acct_w) == set(book_w)
    for s in acct_w:
        assert acct_w[s] == pytest.approx(book_w[s], abs=0.01), s
    assert equity / 1_000_000.0 == pytest.approx(float(book.nav.iloc[-1]), abs=0.005)


def test_the_command_line_flags_reach_their_commands_without_a_network(root, capsys):
    """--report and --compare with nothing filed must say so and exit 0 — they return
    before any price fetch, so this also proves no flag falls through to a live call."""
    shutil.copy(REPO / "config/pm_desk.json", root / "config/pm_desk.json")
    assert runner.main(["--root", str(root), "--report"]) == 0
    assert "no calls filed yet" in capsys.readouterr().out
    assert runner.main(["--root", str(root), "--compare"]) == 0
    assert "nothing to compare yet" in capsys.readouterr().out
    from scripts import run_pm_desk
    assert run_pm_desk.main(["--root", str(root), "--report"]) == 0
    assert "no calls filed yet" in capsys.readouterr().out
