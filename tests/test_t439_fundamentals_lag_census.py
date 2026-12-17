"""T-439: the census describes the code the edges run, and halts rather than describe another.

The panels here are built by the REAL `build_panel` + `compute_factors`, and the trailing-year
windows and the edge's pick are compared with the REAL `ttm_sum` and the REAL edge."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from engines.data_manager.fundamentals.simfin_adapter import build_panel, compute_factors
from engines.engine_a_alpha.edges import _fundamentals_helpers as helpers
from scripts import fundamentals_lag_census_t439 as census

QUARTER_ENDS = pd.date_range("2021-03-31", periods=9, freq="QE")
KEYS = ["Ticker", "Fiscal Year", "Fiscal Period", "Report Date", "Publish Date"]


def company(ticker, ends=QUARTER_ENDS, fiscal=None, assets=None, balance_ends=None):
    """(income, balance) rows. `balance_ends` moves a balance sheet to another date."""
    fiscal = fiscal or [(e.year, f"Q{e.quarter}") for e in ends]
    assets = assets or [1000.0 * 1.1 ** i for i in range(len(ends))]
    rows = [dict(zip(KEYS, (ticker, y, q, e, e + pd.Timedelta(days=40))))
            for e, (y, q) in zip(ends, fiscal)]
    inc = pd.DataFrame(rows).assign(**{"Revenue": [50.0 + i for i in range(len(ends))],
                                       "Gross Profit": 20.0, "Operating Income (Loss)": 10.0,
                                       "Net Income (Common)": [5.0 + i for i in range(len(ends))]})
    bal = pd.DataFrame(rows).assign(**{"Total Assets": assets, "Total Equity": 400.0})
    if balance_ends is not None:
        bal["Report Date"] = list(balance_ends)
    return inc, bal


def tree(tmp_path: Path, companies, status="active") -> Path:
    inc = pd.concat([c[0] for c in companies]).sort_values(["Ticker", "Report Date"])
    bal = pd.concat([c[1] for c in companies]).sort_values(["Ticker", "Report Date"])
    cash = bal[KEYS].assign(**{"Net Cash from Operating Activities": 4.0})
    for d in ("data/raw/simfin", "data/processed", "data/universe", "data/governor/_isolated_anchor",
              "config"):
        (tmp_path / d).mkdir(parents=True, exist_ok=True)
    for kind, frame in (("income", inc), ("balance", bal), ("cashflow", cash)):
        frame.to_csv(tmp_path / census.RAW_REL.format(kind), sep=";", index=False)
    on = ["Ticker", "Report Date"]
    panel = compute_factors(build_panel(inc.set_index(on), bal.set_index(on), cash.set_index(on)))
    panel["publish_date"] = panel["publish_date"].astype("datetime64[us]")
    panel.to_parquet(tmp_path / census.PANEL_REL)
    names = sorted(inc["Ticker"].unique())
    pd.DataFrame({"ticker": names, "start": pd.Timestamp("2000-01-01"), "end": pd.NaT}).to_parquet(
        tmp_path / census.MEMBERSHIP_REL)
    (tmp_path / census.UNIVERSE_REL).write_text(json.dumps({"tickers": names[:1]}))
    (tmp_path / census.REGISTRY_REL).write_text(
        "edges:\n" + "".join(f"- {{edge_id: {e}, status: {status}}}\n" for e in census.READERS))
    return tmp_path


def run(root: Path, capsys) -> dict:
    assert census.main(["--root", str(root)]) == 0
    return json.loads(capsys.readouterr().out)


def test_a_company_with_four_clean_quarters_a_year_is_not_flagged(tmp_path, capsys):
    out = run(tree(tmp_path, [company("CLEAN")]), capsys)
    assert out["four_rows_back_not_a_year"]["bad"] == 0
    assert out["split_quarters"]["balance_sheet_on_another_date"] == 0
    g = out["asset_growth_now_vs_fiscal"]
    assert (g["right"], g["wrong"], g["missing_but_knowable"], g["given_but_unfounded"]) == (5, 0, 0, 0)
    assert out["ttm_windows_not_four_fiscal_quarters"]["net_income"] == {
        "bad": 0, "of": 6, "share": 0.0, "companies": 0, "by_year": {
            "2022": {"bad": 0, "of": 4}, "2023": {"bad": 0, "of": 2}}}


def test_a_balance_sheet_on_another_date_splits_the_quarter_and_shortens_the_year(tmp_path, capsys):
    # Costco, fiscal Q3 2022: income statement dated 2022-04-30, balance sheet 2022-05-31
    moved = list(QUARTER_ENDS)
    moved[4] = moved[4] + pd.Timedelta(days=30)
    out = run(tree(tmp_path, [company("SPLIT", balance_ends=moved)]), capsys)
    assert out["panel"]["rows_without_a_publish_date"] == 1
    assert out["split_quarters"]["balance_sheet_on_another_date"] == 1
    assert out["split_quarters"]["balance_sheet_hidden_from_every_edge"] == 1
    assert out["split_quarters"]["hidden_production_companies"] == ["SPLIT"]
    g = out["asset_growth_now_vs_fiscal"]
    assert g["published_rows_with_a_true_value"] == 5
    assert g["missing_but_knowable"] >= 1 and g["wrong"] >= 1
    assert out["four_rows_back_too_short"] >= 1 and out["four_rows_back_too_long"] == 0


def test_a_rounded_period_end_is_right_today_and_a_date_band_would_drop_it(tmp_path, capsys):
    # Johnson & Johnson: the 2020 June quarter reads 07-31, so June 2021 is 334 days later
    ends = list(QUARTER_ENDS)
    ends[1] = ends[1] + pd.Timedelta(days=31)
    fiscal = [(e.year, f"Q{e.quarter}") for e in QUARTER_ENDS]
    out = run(tree(tmp_path, [company("ROUND", ends=ends, fiscal=fiscal)]), capsys)
    assert out["four_rows_back_not_a_year"]["bad"] == 1          # the date says wrong ...
    assert out["asset_growth_now_vs_fiscal"]["right"] == 5       # ... the fiscal quarter says right
    assert out["dated_lag_vs_fiscal"]["missing_but_knowable"] == 1
    assert out["ttm_windows_not_four_fiscal_quarters"]["net_income"]["bad"] == 0
    assert out["ttm_windows_a_date_band_would_drop"]["of_which_really_four_quarters"] >= 1


def test_a_twice_a_year_filer_is_caught_everywhere(tmp_path, capsys):
    ends = pd.date_range("2020-06-30", periods=7, freq="2QE")
    out = run(tree(tmp_path, [company("HALF", ends=ends)]), capsys)
    assert out["four_rows_back_too_long"] == 3                    # two years, not one
    assert out["asset_growth_now_vs_fiscal"]["wrong"] == 3
    t = out["ttm_windows_not_four_fiscal_quarters"]["net_income"]
    assert t["bad"] == t["of"] == 4                               # two years of earnings as one
    assert out["published_rows_not_one_fiscal_quarter_on"] == 6
    assert out["missing_quarters_by_date"] == 6


def test_the_windows_are_the_ones_ttm_sum_adds_up(tmp_path):
    shifted = company("BBB", balance_ends=[e + pd.Timedelta(days=30 * (i == 3))
                                           for i, e in enumerate(QUARTER_ENDS)])
    blank = company("CCC")
    blank[0].loc[4, "Net Income (Common)"] = None
    late = company("DDD")                       # the fifth quarter is filed after the sixth
    late[0].loc[4, "Publish Date"] = late[0].loc[5, "Publish Date"] + pd.Timedelta(days=5)
    root = tree(tmp_path, [company("AAA"), shifted, blank, late])
    d = census.add_fiscal(census.load_panel(root / census.PANEL_REL),
                          census.load_statement(root, "income"), census.load_statement(root, "balance"))
    w = census.ttm_windows(d)
    assert w["publish_date"].notna().all() and len(w) == 4 * 6
    w = w.set_index(["Ticker", "publish_date"])
    panel = pd.read_parquet(root / census.PANEL_REL)
    real = {}
    for _, r in d[~d["unpublished"]].iterrows():
        real[(r["Ticker"], r["publish_date"])] = helpers.ttm_sum(panel, r["Ticker"],
                                                                 r["publish_date"], "net_income")
    assert {k for k, v in real.items() if v is not None} == set(w.index[w["uses_net_income"]])
    assert sum(v is not None for v in real.values()) == 6 + 6 + 2 + 6
    # One late filing breaks the sum TWICE: until it arrives (quarters 2, 3, 4, 6), and again when
    # it is the oldest of the last four PUBLISHED (5, 7, 8, 9), because the sum goes by filing date.
    broken = w.index[~w["fiscal_year_whole"]]
    assert list(broken) == [("DDD", late[0].loc[i, "Publish Date"]) for i in (5, 8)]


def test_the_pick_is_the_one_the_real_edge_makes(tmp_path):
    from engines.engine_a_alpha.edges.accruals_inv_asset_growth_edge import AccrualsInvAssetGrowthEdge
    names = [f"N{i:02d}" for i in range(40)]
    root = tree(tmp_path, [company(n, assets=[1000.0 * (1 + 0.003 * ((i * 7) % 40)) ** k for k in range(9)])
                           for i, n in enumerate(names)])
    d = census.load_panel(root / census.PANEL_REL)
    day = pd.Timestamp("2023-06-30")
    last = d[d["publish_date"] <= day].sort_values("publish_date").groupby("Ticker").tail(1)
    mine = census.lowest_fifth(last.set_index("Ticker")["asset_growth"])
    helpers.reset_panel_cache()
    helpers.set_panel(pd.read_parquet(root / census.PANEL_REL))
    try:
        edge = AccrualsInvAssetGrowthEdge()
        assert (edge.params["top_quantile"], edge.params["min_universe"]) == (census.TOP_QUANTILE,
                                                                             census.MIN_NAMES)
        got = edge.compute_signals({n: None for n in names}, day)
    finally:
        helpers.reset_panel_cache()
    assert mine == {n for n, v in got.items() if v > 0} and len(mine) == 8
    assert census.lowest_fifth(last.set_index("Ticker")["asset_growth"].head(29)) == set()


def _drop_column(root):
    f = root / census.PANEL_REL
    pd.read_parquet(f).drop(columns="total_equity").to_parquet(f)


def _other_growth(root):
    f = root / census.PANEL_REL
    p = pd.read_parquet(f)
    p["asset_growth"] = p["asset_growth"] + 0.01
    p.to_parquet(f)


def _other_raw(root):
    f = root / census.RAW_REL.format("income")
    x = pd.read_csv(f, sep=";")
    x.loc[0, "Publish Date"] = "2021-06-01"
    x.to_csv(f, sep=";", index=False)


def _repeated_quarter(root):
    f = root / census.RAW_REL.format("balance")
    x = pd.read_csv(f, sep=";")
    pd.concat([x, x.tail(1)]).to_csv(f, sep=";", index=False)


@pytest.mark.parametrize("damage, says", [
    (lambda r: (r / census.PANEL_REL).rename(r / "gone"), "missing input"),
    (lambda r: (r / census.RAW_REL.format("balance")).rename(r / "gone"), "missing input"),
    (lambda r: (r / census.REGISTRY_REL).write_text("edges: []\n"), "no edges"),
    (lambda r: (r / census.UNIVERSE_REL).write_text("{}"), "no tickers"),
    (_drop_column, "total_equity"),
    (_other_growth, "not four rows back"),
    (_other_raw, "not the one the panel was built from"),
    (_repeated_quarter, "repeated fiscal quarter"),
])
def test_it_halts_instead_of_describing_something_else(tmp_path, capsys, damage, says):
    root = tree(tmp_path, [company("CLEAN")])
    damage(root)
    assert census.main(["--root", str(root)]) == 2
    got = capsys.readouterr()
    assert got.out == "" and "[T-439][HALT]" in got.err and says in got.err


def test_it_writes_nothing_into_the_tree_it_reads(tmp_path, capsys):
    root = tree(tmp_path, [company("CLEAN")])
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    run(root, capsys)
    assert {p: p.read_bytes() for p in root.rglob("*") if p.is_file()} == before


def test_an_edges_status_is_reported_as_registered(tmp_path, capsys):
    out = run(tree(tmp_path, [company("CLEAN")], status="failed"), capsys)
    assert {r["status"] for r in out["readers"].values()} == {"failed"}
