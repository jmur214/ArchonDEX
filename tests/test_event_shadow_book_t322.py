"""T-322 — EventShadowBook: the report-only virtual event desk.

Modeled on test_btc_shadow_t276 / test_dbmf_shadow_t316. Verifies the frozen construction
(materiality floor, direction gate, size ∝ materiality, firewall caps), signal-t/fill-t+1,
own-horizon holding, the SPY twin, fail-closed parking, idempotency, the shared D/T-304
promotion bar, and that the SECOND desk is a parameterization (not a fork).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from paper_trader.event_shadow_book import (  # noqa: E402
    DeskConfig, EVENT_DESK, GATE_MIN_CLOSED_PER_TYPE, MATERIALITY_FLOOR, MAX_WEIGHT,
    EventShadowBook, one_call_per_company, parse_horizon_days, trades)


def _call(sym="ACME", direction="bullish", mat=0.8, horizon="5 trading days",
          etype="going_concern", as_of="2026-07-27"):
    return {"schema_version": "event_call/v1", "as_of": as_of, "symbol": sym,
            "event_type": etype, "materiality": mat, "direction": direction,
            "predictions": [{"statement": "s", "probability": 0.6, "horizon": horizon,
                             "resolver": {}}]}


# ---------- horizon parsing is FAIL-CLOSED ----------
@pytest.mark.parametrize("h,exp", [
    ("5 trading days", 5), ("3 days", 3), ("2 weeks", 10), ("1 month", 21),
    ("next day", 1), ("", None), ("soon", None), ("whenever the market realizes", None),
    ("900 days", None),                      # beyond MAX_HORIZON_DAYS → park
])
def test_parse_horizon_fail_closed(h, exp):
    assert parse_horizon_days(h, "2026-07-27") == exp


def test_unparseable_horizon_parks_never_guesses(tmp_path):
    b = EventShadowBook(root=str(tmp_path))
    b.record("2026-07-28", closes={"ACME": 10.0, "SPY": 600.0},
             calls=[_call(horizon="when the dust settles")])
    st = b._state()
    assert st["open"] == []                                   # nothing opened
    assert any("horizon unparseable" in r for r in st["days"][-1]["reasons"])


# ---------- the qualification gate ----------
def test_neutral_and_low_materiality_never_open(tmp_path):
    b = EventShadowBook(root=str(tmp_path))
    b.record("2026-07-28", closes={"ACME": 10.0, "SPY": 600.0},
             calls=[_call(direction="neutral"), _call(direction="uncertain"),
                    _call(sym="LOWM", mat=MATERIALITY_FLOOR - 0.01)])
    assert b._state()["open"] == []


def test_size_scales_with_materiality_and_signs_by_direction(tmp_path):
    b = EventShadowBook(root=str(tmp_path))
    b.record("2026-07-28", closes={"BULL": 10.0, "BEAR": 20.0, "SPY": 600.0},
             calls=[_call(sym="BULL", mat=1.0, direction="bullish"),
                    _call(sym="BEAR", mat=0.5, direction="bearish")])
    pos = {p["symbol"]: p for p in b._state()["open"]}
    assert pos["BULL"]["weight"] == pytest.approx(MAX_WEIGHT * 1.0)
    assert pos["BULL"]["sign"] == 1
    assert pos["BEAR"]["weight"] == pytest.approx(MAX_WEIGHT * 0.5)
    assert pos["BEAR"]["sign"] == -1


def test_gross_cap_rejects_and_logs_never_clamps(tmp_path):
    b = EventShadowBook(root=str(tmp_path))
    calls = [_call(sym=f"S{i}", mat=1.0) for i in range(15)]     # 15 × 0.20 = 3.0 > 2.0
    closes = {f"S{i}": 10.0 for i in range(15)}
    closes["SPY"] = 600.0
    b.record("2026-07-28", closes=closes, calls=calls)
    st = b._state()
    gross = sum(abs(p["weight"]) for p in st["open"])
    assert gross <= 2.0 + 1e-9
    assert any("gross" in r and "REJECTED" in r for r in st["days"][-1]["reasons"])
    # rejected, not silently clamped: every OPEN position keeps its full intended weight
    assert all(p["weight"] == pytest.approx(MAX_WEIGHT) for p in st["open"])


# ---------- the desk mechanics ----------
def test_position_closes_at_its_own_horizon_with_costs_and_twin(tmp_path):
    b = EventShadowBook(root=str(tmp_path))
    b.record("2026-07-28", closes={"ACME": 100.0, "SPY": 600.0},
             calls=[_call(horizon="2 trading days")])
    b.record("2026-07-29", closes={"ACME": 105.0, "SPY": 606.0})     # held=1, still open
    assert len(b._state()["open"]) == 1
    b.record("2026-07-30", closes={"ACME": 110.0, "SPY": 612.0})     # held=2 → CLOSE
    st = b._state()
    assert st["open"] == [] and len(st["closed"]) == 1
    c = st["closed"][0]
    assert c["gross_ret"] == pytest.approx(0.10)                     # +10% long
    assert c["net_ret"] == pytest.approx(0.10 - 2 * 0.0025)          # both sides costed
    assert c["twin_ret"] == pytest.approx(0.02)                      # SPY over the SAME window
    assert c["excess_vs_twin"] == pytest.approx(0.10 - 0.005 - 0.02)


def test_bearish_position_profits_when_name_falls(tmp_path):
    b = EventShadowBook(root=str(tmp_path))
    b.record("2026-07-28", closes={"ACME": 100.0, "SPY": 600.0},
             calls=[_call(direction="bearish", horizon="1 trading day")])
    b.record("2026-07-29", closes={"ACME": 90.0, "SPY": 600.0})
    c = b._state()["closed"][0]
    assert c["gross_ret"] == pytest.approx(0.10)                     # short gained 10%


def test_missing_price_at_horizon_holds_degraded_not_fabricated(tmp_path):
    b = EventShadowBook(root=str(tmp_path))
    b.record("2026-07-28", closes={"ACME": 100.0, "SPY": 600.0},
             calls=[_call(horizon="1 trading day")])
    b.record("2026-07-29", closes={"SPY": 600.0})                    # ACME price missing
    st = b._state()
    assert len(st["open"]) == 1 and st["closed"] == []               # held, not closed
    assert st["days"][-1]["degraded"] is True


def test_idempotent_per_date(tmp_path):
    b = EventShadowBook(root=str(tmp_path))
    b.record("2026-07-28", closes={"ACME": 10.0, "SPY": 600.0}, calls=[_call()])
    b.record("2026-07-28", closes={"ACME": 10.0, "SPY": 600.0}, calls=[_call()])
    assert len(b._state()["open"]) == 1 and len(b._state()["days"]) == 1


# ---------- dormancy + the second desk is a PARAMETERIZATION ----------
def test_dormant_but_armed_when_no_source(tmp_path):
    b = EventShadowBook(root=str(tmp_path))
    s = b.record("2026-07-28", closes={"SPY": 600.0})                # no calls injected
    assert s["armed"] is True and s["n_open"] == 0
    assert any("dormant-but-armed" in r for r in b._state()["days"][-1]["reasons"])


def test_a_second_desk_is_same_machinery_different_state(tmp_path):
    """The parameterized-not-forked property, which is what this test was always
    for. It used to be demonstrated with ANALYST_DESK; that config was RETIRED in
    T-355 (its feed never existed and the agentic arm emits weights, not calls),
    so the property is now shown with an ad-hoc second config. Reframed to its
    intent rather than deleted — the machinery must still take a config."""
    other = DeskConfig(name="other_desk",
                       state_path="data/state/other_desk_book.json",
                       source_path="data/intel/other_calls.jsonl")
    ev = EventShadowBook(cfg=EVENT_DESK, root=str(tmp_path))
    an = EventShadowBook(cfg=other, root=str(tmp_path))
    assert type(ev) is type(an)                                      # no fork
    assert ev._file() != an._file()                                  # separate books
    ev.record("2026-07-28", closes={"ACME": 10.0, "SPY": 600.0}, calls=[_call()])
    assert len(ev._state()["open"]) == 1
    assert an._state()["open"] == []                                 # independent state


def test_the_retired_analyst_desk_stays_retired(tmp_path):
    """T-355 lock. ANALYST_DESK burned 36 sessions writing a durable book with
    open:0 / closed:0 and no call ever, because `agentic_analyst_calls.jsonl` had
    no writer anywhere. Re-adding it here would silently restart that: durable,
    green, and recording nothing. The agentic arm belongs to LlmShadowBook."""
    import paper_trader.event_shadow_book as esb
    assert not hasattr(esb, "ANALYST_DESK"), (
        "ANALYST_DESK is retired — the agentic arm emits target weights, which "
        "LlmShadowBook books; this machinery consumes event-style calls")
    import paper_trader.cloud_state as cs
    assert "data/state/analyst_desk_book.json" not in cs.DURABLE_PATHS
    assert "data/state/llm_shadow_book_agentic.json" in cs.DURABLE_PATHS


# ---------- the SHARED D/T-304 gate ----------
def _closed(n, etype, excess, *, per_day=1, hold=5):
    """``n`` closed trades, each its own company, ``per_day`` entered per session."""
    days = pd.bdate_range("2026-12-07", periods=n // per_day + 1)
    return [{"symbol": f"C{i}", "event_type": etype, "sign": 1, "materiality": 0.8,
             "entry_date": str(days[i // per_day].date()),
             "exit_date": str((days[i // per_day] + pd.tseries.offsets.BDay(hold)).date()),
             "net_ret": excess, "excess_vs_twin": excess} for i in range(n)]


def test_promotion_gate_uses_D_bar_and_never_passes_prematurely(tmp_path):
    b = EventShadowBook(root=str(tmp_path))
    st = b._state()
    st["closed"] = _closed(GATE_MIN_CLOSED_PER_TYPE - 1, "going_concern", 0.02)   # one short
    b._write(st)
    g = b.promotion_gates()
    assert g["per_event_type"]["going_concern"]["status"].startswith("accruing")
    assert g["promote_to_paper_leg"] is False
    assert "D/T-304" in g["standard"]                                 # ONE shared standard


def test_promotion_gate_can_pass_on_consistent_positive_excess(tmp_path):
    b = EventShadowBook(root=str(tmp_path))
    st = b._state()
    st["closed"] = _closed(40, "tender_offer", 0.03)        # 40 dates = 8 blocks of 5 sessions
    b._write(st)
    g = b.promotion_gates()
    row = g["per_event_type"]["tender_offer"]
    assert row["status"] == "PASS" and row["ci_low"] > 0
    assert g["promote_to_paper_leg"] is True


def test_thirty_trades_entered_on_few_days_are_not_thirty_results(tmp_path):
    """T-451: five trades a day for eight days share eight market moves. The old bootstrap
    drew them one by one and passed this."""
    b = EventShadowBook(root=str(tmp_path))
    st = b._state()
    st["closed"] = _closed(40, "earnings_result", 0.02, per_day=5)
    b._write(st)
    row = b.promotion_gates()["per_event_type"]["earnings_result"]
    assert row["n"] == 40 and "ci_low" not in row and "insufficient independent" in row["status"]


def test_long_holds_that_overlap_need_more_dates(tmp_path):
    """Forty daily entries pass at 5 sessions each; held 28 sessions they are barely two
    separate stretches of market."""
    b = EventShadowBook(root=str(tmp_path))
    st = b._state()
    st["closed"] = _closed(40, "earnings_result", 0.02, hold=28)
    b._write(st)
    row = b.promotion_gates()["per_event_type"]["earnings_result"]
    assert "ci_low" not in row and "H=28" in row["status"]


def test_a_mean_that_rests_on_one_stretch_of_days_fails(tmp_path):
    b = EventShadowBook(root=str(tmp_path))
    st = b._state()
    st["closed"] = _closed(80, "earnings_result", -0.01)
    for c in st["closed"][30:40]:
        c["excess_vs_twin"] = 0.12                          # ten neighbouring days carry it all
    b._write(st)
    row = b.promotion_gates()["per_event_type"]["earnings_result"]
    assert row["mean_excess"] > 0 and row["ci_low"] < 0 and row["status"] == "FAIL"


# ---------- one company, one position (T-451) ----------
def test_five_items_of_one_filing_open_one_position(tmp_path):
    """The real 2026-12-03 TECH filing: five tradable calls and a neutral one."""
    calls = [_call("TECH", "bearish", m, h, t, "2026-12-03") for m, h, t in (
        (0.95, "5 trading days", "acquisition_target"), (1.0, "7 trading days", "acquisition_target"),
        (0.95, "7 trading days", "delisting_deficiency"), (0.95, "5 trading days", "acquisition_target"),
        (0.95, "5 trading days", "acquisition_target"))]
    calls += [_call("TECH", "neutral", 0.95, "5 trading days", "acquisition_target", "2026-12-03"),
              _call("HSY", "bullish", 0.78, "10 trading days", "acquisition_acquirer", "2026-12-03")]
    b = EventShadowBook(root=str(tmp_path))
    s = b.record("2026-12-04", closes={"TECH": 60.0, "HSY": 180.0, "SPY": 600.0}, calls=calls)
    assert s["n_open"] == 2
    tech, hsy = b._state()["open"]
    assert (tech["symbol"], tech["materiality"], tech["horizon_days"], tech["weight"]) == ("TECH", 1.0, 7, 0.2)
    assert hsy["symbol"] == "HSY"
    why = b._state()["days"][0]["reasons"]
    assert "TECH: 5 calls on one company → one position" in why
    assert any("direction=neutral" in r for r in why)


def test_calls_that_disagree_on_one_company_open_nothing(tmp_path):
    calls = [_call(direction="bullish"), _call(direction="bearish"), _call("OTHR")]
    b = EventShadowBook(root=str(tmp_path))
    b.record("2026-07-28", closes={"ACME": 10.0, "OTHR": 10.0, "SPY": 600.0}, calls=calls)
    assert [p["symbol"] for p in b._state()["open"]] == ["OTHR"]
    assert "ACME: 2 calls disagree on direction → PARKED" in b._state()["days"][0]["reasons"]


def test_the_most_material_call_with_a_readable_horizon_is_the_one_kept():
    a, b, c = _call(mat=0.9, horizon="soon"), _call(mat=0.7), _call(mat=0.8, horizon="2 weeks")
    kept, why = one_call_per_company([a, b, c], "2026-07-28")
    assert kept == [a, c] and len(why) == 1                 # `a` goes on to be parked, with its reason


def test_the_name_limit_counts_what_is_already_open(tmp_path):
    b = EventShadowBook(root=str(tmp_path))
    px = {"ACME": 10.0, "SPY": 600.0}
    b.record("2026-07-28", closes=px, calls=[_call(mat=0.6, horizon="20 days")])
    b.record("2026-07-29", closes=px, calls=[_call(mat=0.8, horizon="20 days")])
    assert len(b._state()["open"]) == 1
    assert any("0.28 in one name > 0.2 → REJECTED" in r for r in b._state()["days"][1]["reasons"])


def test_old_duplicates_count_once_in_the_scores(tmp_path):
    """The eight rows closed by 2026-12-16 are three companies."""
    def row(sym, etype, ex, mat=0.95, exit_="2026-12-11"):
        return {"symbol": sym, "event_type": etype, "sign": -1, "materiality": mat,
                "entry_date": "2026-12-04", "exit_date": exit_, "gross_ret": 0.0,
                "net_ret": -0.005, "twin_ret": 0.04, "excess_vs_twin": ex}
    rows = [row("TECH", "acquisition_target", -0.04, exit_="2026-12-15"), row("TECH", "delisting_deficiency", -0.06, 1.0),
            row("AES", "acquisition_target", -0.02), {**row("DUK", "other_material", 0.01), "sign": 1}]
    got = {t["symbol"]: t for t in trades(rows)}
    assert len(got) == 3 and got["TECH"]["excess_vs_twin"] == pytest.approx(-0.05)
    assert (got["TECH"]["event_type"], got["TECH"]["exit_date"]) == ("delisting_deficiency", "2026-12-15")
    assert len(trades([rows[0], {**rows[0], "sign": 1}])) == 2     # two sides are two trades
    b = EventShadowBook(root=str(tmp_path))
    st = b._state()
    st["closed"] = rows
    b._write(st)
    s = b._summary(st)
    assert (s["n_closed"], s["n_trades"]) == (4, 3)
    assert s["mean_excess_vs_twin"] == pytest.approx((-0.05 - 0.02 + 0.01) / 3, abs=1e-5)
    assert b.promotion_gates()["n_closed_scored"] == 3


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
