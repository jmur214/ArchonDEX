"""T-443: the fundamentals tool against the shapes real filings have.

The first free run on real filings (2026-12-16, 67 companies) showed 21% of companies with a
derived figure mixing two different years, and 93% with an old series shown as current.
Each test is one of those shapes. A dead company must not be bought at its last price either.
"""
from __future__ import annotations

import pandas as pd
import pytest

from intelligence.pm_desk import pm_book, pm_service
from intelligence.pm_desk.pm_tools import PMData, build_pm_tools, fundamentals_from_facts

AS_OF = "2026-12-16"
FY25, NINE_M26, NINE_M25 = ("2025-01-01", "2025-12-31"), ("2026-01-01", "2026-09-30"), ("2025-01-01", "2025-09-30")


def _row(period, val, filed, form="10-K"):
    start, end = period if isinstance(period, tuple) else (None, period)
    return {**({"start": start} if start else {}), "end": end, "val": val, "filed": filed, "form": form}


def _flow(fy, ytd, ytd_prior):
    """A company's usual trail for one item: a 10-K, then year-to-date figures in 10-Qs."""
    return [_row(FY25, fy, "2026-02-10"), _row(NINE_M25, ytd_prior, "2026-11-01", "10-Q"),
            _row(NINE_M26, ytd, "2026-11-01", "10-Q")]


def _doc(shares=100, **gaap):
    units = {"EarningsPerShareDiluted": "USD/shares",
             "WeightedAverageNumberOfDilutedSharesOutstanding": "shares"}
    facts = {"us-gaap": {c: {"units": {units.get(c, "USD"): rows}} for c, rows in gaap.items()}}
    if shares:
        facts["dei"] = {"EntityCommonStockSharesOutstanding": {
            "units": {"shares": [_row("2026-10-25", shares, "2026-11-01", "10-Q")]}}}
    return {"entityName": "Acme", "facts": facts}


BASE = dict(Revenues=_flow(1200, 1100, 900), NetIncomeLoss=_flow(240, 220, 180),
            NetCashProvidedByUsedInOperatingActivities=_flow(300, 290, 220))


def _shape(doc, px=60.0):
    return fundamentals_from_facts(doc, AS_OF, px)


def test_an_abandoned_tag_is_named_as_missing_and_never_mixed_into_a_ratio():
    """NVIDIA: 2012 capital spending under the old tag, subtracted from 2026 cash flow."""
    old = [_row(("2011-01-01", "2011-12-31"), 139, "2012-03-13")]
    f = _shape(_doc(**BASE, PaymentsToAcquirePropertyPlantAndEquipment=old))
    assert "capex" not in f["annual"] and not [k for k in f["derived"] if "cash_flow" in k or "fcf" in k]
    assert f["not_current"]["annual capex"] == "last reported for 2011-12-31"
    f = _shape(_doc(**BASE, PaymentsToAcquirePropertyPlantAndEquipment=old,
                    PaymentsToAcquireProductiveAssets=_flow(50, 45, 35)))
    assert f["derived"]["free_cash_flow_fy"] == 250 and f["derived"]["free_cash_flow_ttm"] == 370 - 60


def test_a_ratio_needs_both_figures_from_the_same_period():
    """Last fiscal year's revenue under one tag, the year before under the other."""
    f = _shape(_doc(Revenues=[_row(("2024-12-30", "2025-12-29"), 1200, "2026-02-10")],
                    NetIncomeLoss=[_row(FY25, 240, "2026-02-10")]))
    assert f["annual"]["revenue"] and f["annual"]["net_income"]
    assert "net_margin_fy" not in f["derived"]


def test_trailing_year_and_the_quarters_hidden_in_year_to_date_figures():
    ytd = [_row(("2026-01-01", "2026-03-31"), 80, "2026-05-01", "10-Q"),
           _row(("2026-01-01", "2026-06-30"), 190, "2026-08-01", "10-Q")]
    f = _shape(_doc(**{**BASE, "NetCashProvidedByUsedInOperatingActivities":
                       BASE["NetCashProvidedByUsedInOperatingActivities"] + ytd}))
    assert f["ttm"]["operating_cash_flow"] == {"end": "2026-09-30", "value": 300 + 290 - 220}
    q = {r["end"]: (r["value"], r.get("derived", False)) for r in f["quarterly"]["operating_cash_flow"]}
    assert q == {"2025-12-31": (80, True), "2026-03-31": (80, False),
                 "2026-06-30": (110, True), "2026-09-30": (100, True)}


def test_trailing_twelve_months_in_a_quarterly_report_is_not_a_fiscal_year():
    """Amazon reports trailing-year net income in every 10-Q."""
    rows = BASE["NetIncomeLoss"] + [_row(("2025-10-01", "2026-09-30"), 777, "2026-11-01", "10-Q")]
    f = _shape(_doc(**{**BASE, "NetIncomeLoss": rows}))
    assert [r["end"] for r in f["annual"]["net_income"]] == ["2025-12-31"]
    assert f["derived"]["net_margin_fy"] == 0.2


def test_a_proxy_statements_rounded_figure_does_not_replace_the_reported_one():
    rows = BASE["NetIncomeLoss"] + [_row(FY25, 200, "2026-04-06", "DEF 14A")]
    assert _shape(_doc(**{**BASE, "NetIncomeLoss": rows}))["annual"]["net_income"][-1]["value"] == 240


@pytest.mark.parametrize("listed_first", [False, True])
def test_a_restated_year_wins_and_stays_a_fiscal_year(listed_first):
    new = [_row(FY25, 230, "2026-06-01", "8-K")]
    rows = new + BASE["NetIncomeLoss"] if listed_first else BASE["NetIncomeLoss"] + new
    assert _shape(_doc(**{**BASE, "NetIncomeLoss": rows}))["annual"]["net_income"][-1]["value"] == 230


def test_a_trailing_loss_is_not_hidden_behind_last_years_profit():
    """Amazon: cash flow turned negative; the old code fell back to last year's yield."""
    f = _shape(_doc(**{**BASE, "NetIncomeLoss": _flow(240, -300, 180)},
                    PaymentsToAcquireProductiveAssets=_flow(50, 900, 35)))
    d = f["derived"]
    assert not [k for k in d if k.startswith("price_to_earnings")]
    assert d["fcf_yield_ttm"] < 0 and "fcf_yield_fy" not in d


def test_several_share_classes_use_the_diluted_count_and_say_so():
    diluted = [_row(("2026-07-01", "2026-09-30"), 110, "2026-11-01", "10-Q")]
    f = _shape(_doc(shares=None, **BASE, WeightedAverageNumberOfDilutedSharesOutstanding=diluted))
    assert f["derived"]["market_cap"] == 6600 and "diluted" in f["latest"]["shares_outstanding"]["basis"]
    assert "latest shares_outstanding" not in f["not_current"]


def test_a_share_count_for_another_class_gives_no_market_cap():
    """Berkshire counts in A shares; on the B price the company looked worth 0.01x earnings."""
    f = _shape(_doc(shares=0.01, **BASE))
    assert not [k for k in f["derived"] if k.startswith(("market_cap", "price_to", "fcf_yield"))]
    assert "another share class" in f["not_current"]["market_cap"]


def _closes():
    days = pd.bdate_range(end=AS_OF, periods=300)
    live = pd.Series(range(100, 400), index=days, dtype=float)
    return {"SPY": live, "AAA": live, "DEAD": live.iloc[:-40], "HALT": live.iloc[:-1]}


def test_a_company_that_stopped_trading_is_not_offered_and_cannot_be_bought():
    closes = _closes()
    data = PMData(as_of=AS_OF, closes=closes, universe=["AAA", "DEAD", "HALT"])
    bundle = pm_service.build_pm_bundle(as_of=AS_OF, mode="weekly_review", data=data,
                                        tools=build_pm_tools(data), prev_call=None)
    assert bundle["universe"] == ["AAA"] and bundle["universe_unpriced"] == ["DEAD", "HALT"]
    want = [{"symbol": s, "target_weight": 0.1} for s in ("AAA", "DEAD", "HALT")]
    kept, rejected = pm_book.stamp_entries(want, prev_call=None, closes=closes, as_of=AS_OF)
    assert [p["symbol"] for p in kept] == ["AAA"]
    assert {r["symbol"]: r["reason"] for r in rejected} == {"DEAD": "no_price_at_as_of", "HALT": "no_price_at_as_of"}


def test_a_holding_that_is_halted_for_a_day_is_kept():
    closes = _closes()
    prev = {"as_of": "2026-12-14", "positions": [{"symbol": "HALT", "target_weight": 0.1, "stop_loss_pct": 0.2,
                                                  "entry_ref_price": 390.0, "entry_ref_date": "2026-12-14"}]}
    kept, rejected = pm_book.stamp_entries([{"symbol": "HALT", "target_weight": 0.1, "stop_loss_pct": 0.2}],
                                           prev_call=prev, closes=closes, as_of=AS_OF)
    assert kept[0]["entry_ref_date"] == "2026-12-14" and rejected == []


@pytest.mark.parametrize("px", [None, 60.0])
def test_nothing_current_is_an_error_not_an_empty_answer(px):
    old = _doc(Revenues=[_row(("2015-01-01", "2015-12-31"), 5, "2016-02-01")])
    assert "no current" in _shape(old, px)["error"]
