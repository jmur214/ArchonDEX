"""T-447 — the re-measurement that decides whether two ideas may be opened as paper BETS.

Everything here runs on made-up data whose right answer is known, except the last test, which reproduces PUBLISHED
numbers and is skipped where data/ is absent. Each test was proven by planting the breakage it exists for (the
list is in the commit message)."""
import ast
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from scripts import offense_campaign_t312_t315 as oc
from scripts import t447_bet_candidates as t

CASH, SIG = 0.0445, 0.167


def world(seed=0, start="1990-01-01", years=20.0, mu=0.07, trend=0.0, rho=0.0) -> t.Market:
    """A market with a known answer. trend: the yearly drift added or taken away in regimes of about a year.
    rho: day-to-day autocorrelation, what stale closes leave in an old broad index."""
    idx = pd.bdate_range(start, periods=int(years * 261))
    g = np.random.default_rng(seed)
    z = g.standard_normal(len(idx))
    for i in range(1, len(z)) if rho else ():
        z[i] = rho * z[i - 1] + np.sqrt(1 - rho ** 2) * z[i]
    side = np.where(np.cumsum(g.random(len(idx)) < 1 / 250) % 2 == 0, 1.0, -1.0)
    r = pd.Series((CASH + mu + trend * side) / 252 + SIG / np.sqrt(252) * z, index=idx)
    px = pd.concat([pd.Series([1.0], index=[idx[0] - pd.Timedelta(days=1)]), (1 + r).cumprod()])
    return t.Market(px=px, ret=r, cash=pd.Series(CASH / 252, index=px.index))


def gap(m, **k) -> float:
    b = t.build(m, **k)
    return float(t.log_gap(b["damped"], b["bar"]).sum() / t.t399.span_years(b["bar"]))


# ------------------------------------------------------------------ the engine against the originals
def test_engine_equals_t312s_code_at_two_bars_of_lag_and_not_at_one():
    """The finding: ensemble_pos() already lags one bar and gated_t298() lags again, so T-312 traded two closes
    after the signal where T-298's frozen rule trades one after."""
    m = world(seed=3, years=6)
    g, viol, _ = oc.gated_t298(m.px, m.ret, m.cash.reindex(m.ret.index))
    f = t.make_funds(m.ret, m.cash.reindex(m.ret.index), fee="t312")
    gaps = {}
    for lag in (1, 2):
        tgt = t.exposure_target(m.px, lag).reindex(m.ret.index).dropna()
        e = t.damp(tgt)
        r = t.arm_returns(e, t.Funds(*(s.reindex(e.index) for s in (f.one, f.two, f.cash))), legs="t312")
        gaps[lag] = float((r - g.reindex(r.index)).iloc[250:].abs().max())
    assert viol == 0
    assert gaps[2] < 1e-15 and gaps[1] > 1e-3


def test_damping_equals_t298s_own_function():
    tree = ast.parse(t.T298_SCRIPT.read_text())
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "asym")
    ns = {"np": np, "pd": pd, "B": t.BAND, "TOL": t.TOL}
    exec(compile(ast.Module([fn], []), "asym", "exec"), ns)
    tgt = t.exposure_target(world(seed=5).px, 1).dropna()
    held = t.damp(tgt)
    assert (held != tgt).sum() > 100
    pd.testing.assert_series_equal(held, ns["asym"](tgt))


def test_damping_by_hand():
    third = 2.0 / 3.0
    tgt = pd.Series([2, 2 * third, 2, third, 2, 0, third, 2 * third], index=pd.bdate_range("2020-01-01", periods=8))
    assert t.damp(tgt).tolist() == [2, 2 * third, 2 * third, third, 2, 0, 0, 2 * third]


def test_the_exposure_of_a_day_does_not_know_that_days_price():
    m = world(seed=1, years=4)
    a = t.exposure_target(m.px, 1)
    k = int(np.nonzero(a.to_numpy() == 2.0)[0][200]) - 1                    # fully invested on the bar after k
    px = m.px.copy()
    px.iloc[k:] *= 0.5
    b = t.exposure_target(px, 1)
    pd.testing.assert_series_equal(a.iloc[:k + 1], b.iloc[:k + 1])
    assert a.iloc[k + 1] != b.iloc[k + 1]                                  # and it does react one bar later
    with pytest.raises(t.T447Halt):
        t.exposure_target(m.px, 0)


# ------------------------------------------------------------------ fees and costs
def test_the_fund_fee_is_taken_once_on_each_side_of_the_splice():
    idx = pd.bdate_range("1993-01-25", "1993-02-10")
    zero = pd.Series(0.0, index=idx)
    f = t.make_funds(zero, zero)
    old = idx < t.SPLICE
    assert old.any() and (~old).any()
    fee, carry = 0.0009 / 252, (0.0060 + 0.0089) / 252
    assert np.allclose(f.one[old], -fee, rtol=1e-12) and np.allclose(f.one[~old], 0.0, atol=1e-18)
    assert np.allclose(f.two[old], -carry, rtol=1e-12)                      # a gross index: nothing to add back
    assert np.allclose(f.two[~old], 2 * fee - carry, rtol=1e-12)            # SPY is net of its fee: add it back
    at_one = t.arm_returns(pd.Series(1.0, index=idx), f)
    pd.testing.assert_series_equal(at_one, f.one, check_names=False)        # the bar IS the arm at 1x


def test_a_switch_pays_both_funds_and_only_on_the_day_it_happens():
    idx = pd.bdate_range("2020-01-01", periods=6)
    e = pd.Series([1.0, 1.0, 2.0, 2.0, 0.0, 0.0], index=idx)
    c = t.trade_costs(e)
    assert c.tolist() == pytest.approx([0, 0, 0.51e-4 + 2.2e-4, 0, 2.2e-4, 0])
    t.audit_costs(e, c, t.SLIP_1X, t.SLIP_2X)


def test_the_cost_audit_catches_a_daily_charge_and_a_missing_leg(monkeypatch):
    m = world(seed=2, years=4)
    real = t.trade_costs
    monkeypatch.setattr(t, "trade_costs", lambda e, a, b, legs: real(e, a, b, legs) + 0.51e-4)   # T-315's bug
    with pytest.raises(t.T447Halt, match="without a trade"):
        t.build(m)
    monkeypatch.setattr(t, "trade_costs", lambda e, a, b, legs: real(e, a, b, "t312"))           # T-312's omission
    with pytest.raises(t.T447Halt, match="for the trades made"):
        t.build(m)


# ------------------------------------------------------------------ known answers
def test_a_planted_trend_is_found():
    m = world(seed=0, years=45, trend=0.35)
    b = t.build(m)
    s = t.interval(t.log_gap(b["damped"], b["bar"]), t.t399.span_years(b["bar"]), None)
    assert s["point"] > 0.03 and s["ci_low"] > 0


def test_no_trend_is_not_found(monkeypatch):
    monkeypatch.setattr(t, "N_BOOT", 200)
    points, sig = [], 0
    for seed in range(20):
        b = t.build(world(seed=100 + seed, years=25))
        s = t.interval(t.log_gap(b["damped"], b["bar"]), t.t399.span_years(b["bar"]), None)
        points.append(s["point"])
        sig += s["ci_low"] > 0
    assert np.mean(points) < 0 and sig <= 2


def test_stale_closes_flatter_the_same_close_fill_and_not_the_later_one():
    """Autocorrelation and no trend at all: the rule 'earns' only if it trades at the signal's own close."""
    ms = [world(seed=s, years=25, rho=0.2) for s in range(8)]
    now, later = np.mean([gap(m) for m in ms]), np.mean([gap(m, lag=2) for m in ms])
    assert now > 0.015 and later < 0.005


def test_a_lower_equity_premium_is_seen_by_the_rule_and_by_the_bar():
    m = world(seed=4, years=10)
    p = t.haircut_market(m, 0.02)
    assert np.allclose(m.ret - p.ret, 0.02 / 252) and not np.allclose(p.px.iloc[-1], m.px.iloc[-1])
    assert np.allclose(p.px.pct_change().dropna(), p.ret)
    assert (t.build(p)["e_parent"] != t.build(m)["e_parent"]).any()


# ------------------------------------------------------------------ statistics
def test_rolling_windows_by_hand():
    """Two years at -10 %/yr for the arm, then +10 %: the worst 2-year stretch is the first, and it is the only
    part of the record spent behind a flat bar."""
    idx = pd.bdate_range("2000-01-03", "2007-12-31")
    g = np.where(idx < "2002-01-01", -0.10, 0.10) / 261
    a, b = pd.Series(np.expm1(g), index=idx), pd.Series(0.0, index=idx)
    r = t.rolling(a, b, 2)
    assert r["worst_arm_start"] == "2000-01-03" and r["worst_arm_log_per_yr"] == pytest.approx(-0.10, abs=2e-3)
    assert r["n_windows"] == 72                                             # Jan 2000 .. Dec 2005
    assert r["share_behind"] == pytest.approx(12 / 72, abs=1.01 / 72)       # starts before Jan 2001 end behind
    assert t.rolling(a, b, 10) == {"n_windows": 0}


def test_the_point_is_the_whole_gap_over_the_years_and_a_dead_series_halts():
    idx = pd.bdate_range("2000-01-03", periods=3000)
    d = pd.Series(np.random.default_rng(0).normal(0.0002, 0.01, 3000), index=idx)
    s = t.interval(d, 11.5, 21)
    assert s["point"] == pytest.approx(d.sum() / 11.5) and s["ci_low"] < s["point"] < s["ci_high"] and s["block"] == 21
    with pytest.raises(t.T447Halt, match="degenerate"):
        t.interval(d * 0, 11.5, 21)
    with pytest.raises(t.T447Halt, match="degenerate"):
        t.interval(d.iloc[:3], 0.01, None)
    with pytest.raises(t.T447Halt, match="same bars"):
        t.log_gap(d, d.iloc[1:])


def test_dropping_1929_32_drops_those_bars_and_those_years():
    idx = pd.bdate_range("1927-03-16", "1940-12-31")
    b = {k: pd.Series(1.0, index=idx) for k in ("bar", "damped")}
    kept, yrs = t.excise(b, *t.CUT_1929)
    assert kept["bar"].index.equals(kept["damped"].index)
    assert not ((kept["bar"].index >= "1929-09-01") & (kept["bar"].index <= "1932-07-31")).any()
    assert len(kept["bar"]) == len(idx) - len(pd.bdate_range("1929-09-01", "1932-07-31"))
    assert yrs == pytest.approx(13.79 - 2.91, abs=0.02)
    with pytest.raises(t.T447Halt):
        t.excise(kept, *t.CUT_1929)


# ------------------------------------------------------------------ after tax
@pytest.mark.parametrize("st,lt,cf_st,cf_lt,want", [
    (100, 50, 0, 0, (100 * .3 + 50 * .2, 0, 0)),
    (100, 50, 30, 10, (70 * .3 + 40 * .2, 0, 0)),
    (-40, 100, 0, 0, (60 * .2, 0, 0)),                # a short loss eats the long gain
    (100, -40, 0, 0, (60 * .3, 0, 0)),
    (-100, 40, 0, 0, (0, 60, 0)),
    (40, -100, 0, 0, (0, 0, 60)),
    (-10, -20, 5, 5, (0, 15, 25)),
])
def test_netting_gains_and_losses(st, lt, cf_st, cf_lt, want):
    assert t.net_year(st, lt, cf_st, cf_lt, .3, .2) == pytest.approx(want)


def _acct(e, one, t_ord, t_lt, two=None, dy=0.0, cash=0.0):
    idx = e.index
    f = t.Funds(one=pd.Series(one, index=idx), two=pd.Series(0.0 if two is None else two, index=idx),
                cash=pd.Series(cash, index=idx))
    return t.simulate_account(e, f, np.full(len(idx), dy), t_ord, t_lt, slip_1x=0.0, slip_2x=0.0)


def test_an_untaxed_holder_earns_the_fund():
    m = world(seed=6, years=5)
    e = pd.Series(1.0, index=m.ret.index)
    got = _acct(e, m.ret.to_numpy(), 0.0, 0.0, dy=0.03)
    assert got["liquidated"] == pytest.approx(10_000 * float((1 + m.ret).prod()), rel=1e-9)
    assert got["tax_paid"] == got["final_tax"] == 0


def test_a_holder_owes_dividend_tax_each_year_and_gain_tax_only_at_the_end():
    idx = pd.bdate_range("2020-01-01", "2022-12-30")
    one = np.full(len(idx), 1.10 ** (1 / 261) - 1)
    held = _acct(pd.Series(1.0, index=idx), one, 0.3, 0.2, dy=0.0)
    total = float(np.prod(1 + one))
    assert held["tax_paid"] == 0
    assert held["liquidated"] == pytest.approx(10_000 * (total - 0.2 * (total - 1)), rel=1e-6)
    assert _acct(pd.Series(1.0, index=idx), one, 0.3, 0.2, dy=0.02)["tax_paid"] == pytest.approx(
        10_000 * 0.2 * 0.02 * (1 + total) / 2 * 3, rel=0.03)


@pytest.mark.parametrize("out,rate", [("2020-07-01", 0.30), ("2021-07-01", 0.20)])
def test_a_sale_inside_a_year_pays_the_ordinary_rate(out, rate):
    """Up 10 %, sold, then cash for good: 1,000 of gain, taxed once, at the rate its holding period earns."""
    idx = pd.bdate_range("2020-01-01", "2021-12-31")
    one = np.zeros(len(idx))
    one[60] = 0.10
    e = pd.Series(np.where(idx < out, 1.0, 0.0), index=idx)
    got = _acct(e, one, 0.30, 0.20)
    assert got["tax_paid"] == pytest.approx(1_000 * rate) and got["liquidated"] == pytest.approx(11_000 - 1_000 * rate)


@pytest.mark.parametrize("back,tax", [("2020-07-15", 0.0), ("2020-09-15", 0.0)])
def test_a_loss_bought_back_within_30_days_is_deferred_not_lost(back, tax):
    """Down 20 %, sold 2020-07-01, bought back, up 25 % to where it began. Deferred or carried, the loss must
    cancel the gain: no tax in the end either way. The year it is usable differs (next test)."""
    idx = pd.bdate_range("2020-01-01", "2021-12-31")
    one = np.zeros(len(idx))
    one[60], one[400] = -0.20, 0.25
    e = pd.Series(np.where((idx >= "2020-07-01") & (idx < back), 0.0, 1.0), index=idx)
    got = _acct(e, one, 0.30, 0.20)
    assert got["tax_paid"] + got["final_tax"] == pytest.approx(tax) and got["liquidated"] == pytest.approx(10_000)


def test_a_wash_sale_gives_no_loss_this_year():
    """Two round trips in one year: a gain of 1,000, then a loss. The loss shelters the gain only when the fund is
    not bought back within 30 days."""
    idx = pd.bdate_range("2020-01-01", "2020-12-31")
    one = np.zeros(len(idx))
    one[20], one[120] = 0.10, -0.05
    def path(back):
        out1, in1, out2 = "2020-03-02", "2020-05-01", "2020-08-03"
        return pd.Series(np.where((idx < out1) | ((idx >= in1) & (idx < out2)) | (idx >= back), 1.0, 0.0), index=idx)
    washed, clean = _acct(path("2020-08-10"), one, .3, .2), _acct(path("2020-10-01"), one, .3, .2)
    assert clean["tax_paid"] == pytest.approx(.3 * (1_000 - 550)) and washed["tax_paid"] == pytest.approx(300)
    assert washed["final_tax"] == 0.0                                       # the deferred loss sits in the basis


def test_the_untaxed_account_tracks_the_daily_engine():
    m = world(seed=8, years=12)
    b = t.build(m)
    f = t.make_funds(m.ret, m.cash.reindex(m.ret.index))
    f = t.Funds(*(s.reindex(b["e"].index) for s in (f.one, f.two, f.cash)))
    got = t.simulate_account(b["e"], f, np.full(len(b["e"]), 0.02), 0.0, 0.0)["liquidated"]
    daily = 10_000 * float((1 + b["damped"]).prod())
    assert abs(np.log(got / daily)) / 12 < 0.002


# ------------------------------------------------------------------ Idea B
def test_the_bitcoin_leg_is_recovered_from_the_two_paths():
    idx = pd.bdate_range("2015-04-27", periods=500)
    g = np.random.default_rng(0)
    a, leg = pd.Series(g.normal(0, .005, 500), index=idx), pd.Series(g.normal(0, .04, 500), index=idx)
    d = pd.DataFrame({"A": (1 + a).cumprod(), "B": (1 + .95 * a + .05 * leg).cumprod()})
    pd.testing.assert_series_equal(t.implied_leg(d), leg.iloc[1:], check_names=False, atol=1e-12)


def test_the_published_sleeve_undercharges_a_flip_and_the_corrected_one_does_not(monkeypatch):
    """T-311's sleeve_returns (and T-272's) multiplies a flip's 1.5 bp by the leg's weight twice."""
    idx = pd.bdate_range("2000-01-03", periods=300)
    zero = pd.Series(0.0, index=idx)
    flat = {k: pd.Series(1.0, index=idx) for k in ("equity", "bond", "gold")}
    pos = pd.Series(np.where(np.arange(300) < 250, 0.0, 1.0), index=idx)
    monkeypatch.setattr(t.t311, "ensemble_pos", lambda px: pos)
    monkeypatch.setattr(t.t311, "ER", {"equity": 0.0, "bond": 0.0, "gold": 0.0})
    due = 0.00015                                                           # every leg trades its whole third
    assert float(-t.t311.sleeve_returns(flat, zero).sum()) == pytest.approx(due / 3)
    before = t.t311.TXN
    with t.corrected_sleeve(3):
        assert float(-t.t311.sleeve_returns(flat, zero).sum()) == pytest.approx(due)
    assert t.t311.TXN == before


def _btc_world(monkeypatch, leg_per_yr):
    m = world(seed=9, start="2013-01-01", years=13, mu=0.07)
    idx = m.ret.index[m.ret.index >= "2015-04-27"]
    g = np.random.default_rng(1)
    a = pd.Series(g.normal(.0002, .004, len(idx)), index=idx)
    leg = pd.Series(g.normal(leg_per_yr / 252, .03, len(idx)), index=idx)
    d = pd.DataFrame({"A": 1e4 * (1 + a).cumprod(), "B": 1e4 * (1 + .95 * a + .05 * leg).cumprod()})
    monkeypatch.setattr(t, "load_btc_paths", lambda p: d)
    monkeypatch.setattr(t, "N_BOOT", 50)
    px = {k: m.px * (1 if k == "equity" else 0) + (0 if k == "equity" else 1.0) for k in ("equity", "bond", "gold")}
    monkeypatch.setattr(t.t311, "load_substrate", lambda assets: ({k: px[k] for k in assets}, m.cash))
    return t.idea_b(m, Path("unused"))


def test_idea_b_is_judged_against_buy_and_hold_not_against_its_own_base(monkeypatch):
    res = _btc_world(monkeypatch, 0.30)
    assert res["with_btc_vs_base"]["auto"]["point"] > 0 > res["with_btc_vs_bar"]["auto"]["point"]
    assert res["eligibility"]["verdict"] == "INELIGIBLE"
    json.dumps(res, allow_nan=False)
    assert _btc_world(monkeypatch, 5.0)["eligibility"]["verdict"] == "ELIGIBLE"


# ------------------------------------------------------------------ the rule
def _res(e1=.01, e2=.01, e3=.01, parent=.01, late=.01, tax=.01):
    p = lambda x: {"vs_bar": {"auto": {"point": x}}, "vs_parent": {"auto": {"point": parent}}}
    return {"windows": {t.PRIMARY: p(e1), t.SPY_ERA: p(e3)},
            "financing": {"b5_bill_sofr": {"vs_bar": {"point": e2}}},
            "fill_one_close_later": {t.PRIMARY: {"vs_bar": {"point": late}}},
            "after_tax": {"taxable_working": {"gap_liquidated": tax}}}


@pytest.mark.parametrize("change,verdict,label", [
    ({}, "ELIGIBLE", "NO_TAX_LABEL"),
    ({"e1": -1e-6}, "INELIGIBLE", None), ({"e2": -1e-6}, "INELIGIBLE", None), ({"e3": -1e-6}, "INELIGIBLE", None),
    ({"late": -1e-6}, "ELIGIBLE_ONLY_IF_FILLED_AT_THE_CLOSE", "NO_TAX_LABEL"),
    ({"tax": -1e-6}, "ELIGIBLE", "ROTH_ONLY"), ({"parent": -.05}, "ELIGIBLE", "NO_TAX_LABEL")])
def test_the_eligibility_rule(change, verdict, label):
    got = t.eligibility_a(_res(**change))
    assert (got["verdict"], got["label"]) == (verdict, label)


def test_a_deciding_number_that_is_not_a_number_halts():
    with pytest.raises(t.T447Halt, match="not finite"):
        t.eligibility_a(_res(e3=float("nan")))


# ------------------------------------------------------------------ guards
def _prereg(tmp_path, status="FROZEN"):
    p = tmp_path / "prereg.md"
    p.write_text(f"---\ntask_id: T-447\nstatus: {status} 2026-12-17 by the director\n---\n# plan\nstatus: FROZEN\n")
    return p, t.file_hash(p, "sha256")


def test_the_study_refuses_without_the_frozen_plan(tmp_path):
    p, sha = _prereg(tmp_path)
    assert t.check_freeze(sha, p) == sha
    for bad in (None, "", "abc", sha.upper(), "0" * 64):
        with pytest.raises(t.FreezeGuard) as e:
            t.check_freeze(bad, p)
        assert sha not in str(e.value) and sha[:12] not in str(e.value)
    d, dsha = _prereg(tmp_path, "DRAFT")                                   # the right hash of an unfrozen draft
    with pytest.raises(t.FreezeGuard, match="status: FROZEN"):
        t.check_freeze(dsha, d)
    with pytest.raises(t.FreezeGuard, match="missing"):
        t.check_freeze(sha, tmp_path / "absent.md")


def test_run_checks_the_freeze_before_it_opens_anything(monkeypatch, tmp_path):
    def boom(*a, **k):
        raise AssertionError("an input was touched before the freeze was checked")
    for name in ("check_inputs", "controls", "load_market", "check_out"):
        monkeypatch.setattr(t, name, boom)
    with pytest.raises(t.FreezeGuard):
        t.main(["run", "--data-root", str(tmp_path), "--out", str(tmp_path / "o")])


def test_output_never_lands_in_data_or_on_an_earlier_run(tmp_path):
    (tmp_path / "data").mkdir()
    for bad in (tmp_path / "data" / "x", t.ROOT / "data" / "x"):
        with pytest.raises(t.T447Halt, match="data/ tree"):
            t.check_out(bad, tmp_path)
    ok = t.check_out(tmp_path / "run_A", tmp_path)
    ok.mkdir()
    (ok / "results.json").write_text("{}")
    with pytest.raises(t.T447Halt, match="never overwritten"):
        t.check_out(ok, tmp_path)


def test_a_missing_or_changed_input_halts(tmp_path):
    f = tmp_path / "equity.csv"
    with pytest.raises(t.T447Halt, match="missing"):
        t.require(f, "0" * 32)
    f.write_text("1")
    assert t.require(f, t.file_hash(f, "md5")) == f
    with pytest.raises(t.T447Halt, match="not the frozen one"):
        t.require(f, "0" * 32)
    with pytest.raises(t.T447Halt, match="missing"):
        t.check_inputs(tmp_path)


def test_a_substrate_with_another_last_bar_halts(monkeypatch):
    m = world(years=5)
    monkeypatch.setattr(t.t311, "load_substrate", lambda a: ({"equity": m.px}, m.cash))
    with pytest.raises(t.T447Halt, match="ends"):
        t.load_market()


def test_one_missed_control_halts():
    rows = []
    t._row(rows, "a", 100, 100.4, 0.5)
    assert t.settle(rows)["all_pass"]
    t._row(rows, "b", 100, 100.6, 0.5)
    with pytest.raises(t.T447Halt, match="b"):
        t.settle(rows)
    with pytest.raises(t.T447Halt):
        t.settle([])


# ------------------------------------------------------------------ end to end, on a made-up century
@pytest.fixture(scope="module")
def century(tmp_path_factory):
    m = world(seed=12, start="1926-07-02", years=99.8 * 260.9 / 261)
    tax = tmp_path_factory.mktemp("tax")
    months = pd.period_range("1926-01", "2026-12", freq="M").to_timestamp()
    pd.DataFrame({"date": months, "price": 100.0, "dividend": 2.7}).to_csv(tax / "shiller_ie_data.csv", index=False)
    return m, tax


def _study(century, mp):
    m, tax = century
    mp.setattr(t, "N_BOOT", 10)
    mp.setattr(t, "TAX_ROWS", t.TAX_ROWS[:2])
    mp.setattr(t.b5, "financing_base", lambda: pd.Series(0.06, index=pd.bdate_range("1960-01-01", "2026-12-31")))
    return t.idea_a(m, tax)


def test_the_whole_study_runs_twice_to_the_same_bytes(century, monkeypatch):
    a, b = (json.dumps(_study(century, monkeypatch), sort_keys=True, allow_nan=False) for _ in range(2))
    assert a == b
    r = json.loads(a)
    assert set(r["windows"]) == {w[0] for w in t.WINDOWS}
    prim = r["windows"][t.PRIMARY]
    assert set(prim["vs_bar"]) == {"auto", "21d", "63d", "252d"} and prim["rolling_20y"]["n_windows"] > 400
    assert r["bridge_from_t312"]["both_fund_costs"] == pytest.approx(prim["vs_bar"]["auto"]["point"], abs=1e-12)
    assert r["financing"]["b5_bill_sofr"]["vs_bar"]["point"] < r["financing"]["t306_cash"]["vs_bar"]["point"]
    for lag, got in ((1, prim["vs_bar"]["auto"]), (2, r["fill_one_close_later"][t.PRIMARY]["vs_bar"])):
        b1 = t.cut(t.build(century[0], lag=lag), *t.WINDOWS[0][1:])
        assert got["point"] == pytest.approx(float(t.log_gap(b1["damped"], b1["bar"]).sum()) / prim["years"], abs=1e-12)
    slip = [r["slippage_2x_bp"][k]["vs_bar"]["point"] for k in ("0", "5", "10")]
    assert slip[0] > prim["vs_bar"]["auto"]["point"] > slip[1] > slip[2]
    assert r["after_tax"]["taxable_working"]["gap_liquidated"] < r["after_tax"]["roth"]["gap_liquidated"]
    assert r["eligibility"]["verdict"] == "INELIGIBLE"                     # a century with no trend in it


# ------------------------------------------------------------------ published numbers, where the data exists
_DATA = Path(os.environ.get("T447_DATA_ROOT", str(t.ROOT)))


@pytest.mark.skipif(not (_DATA / "data/research/substrate_multidecade/equity_tr_daily.csv").exists()
                    or not t.BTC_PATHS.exists() or not t.TAX_SNAPSHOT.exists(),
                    reason="the substrate or the two pinned snapshots are not on this machine")
def test_the_published_numbers_are_reproduced():
    with t.pointed_at(_DATA):
        t.check_inputs(_DATA)
        rows = t.controls(_DATA)["rows"]
    assert len(rows) == 38 and all(r["pass"] for r in rows)
