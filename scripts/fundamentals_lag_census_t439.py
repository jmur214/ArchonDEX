#!/usr/bin/env python3
"""T-439: how often is "four rows back" NOT one year, in the cached SimFin panel? READ-ONLY.

Two places assume one fundamentals row per company per quarter:
  * `simfin_adapter.compute_factors`: asset_growth = total_assets against `shift(4)` by ticker;
  * `_fundamentals_helpers.ttm_sum`: the sum of the last four PUBLISHED rows.

This counts the rows and windows where that assumption is false and which registered edges read
the result. The yardstick is the FISCAL quarter (company, fiscal year, fiscal period), which is
unique in each raw SimFin file. Dates are not: SimFin rounds period ends to month ends, so the
same quarter can read 2020-07-31 one year and 2021-06-30 the next, and the income statement and
balance sheet of ONE quarter can carry different dates. The panel joins the statements on that
date, so such a quarter splits into two rows, one of them with no publish date.

It never builds, downloads or writes the panel, reads no price and no return, and spends no
trial (N_trials 0). It HALTS (exit 2) when an input or a needed column is missing, when its own
copy of the code's lag does not reproduce the stored `asset_growth`, or when the raw files are
not the ones the panel was built from: a census of something else would look just as tidy.

    python -m scripts.fundamentals_lag_census_t439 [--root <tree with data/>] [--json <path>]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PANEL_REL = "data/processed/fundamentals_simfin.parquet"
MEMBERSHIP_REL = "data/universe/sp500_membership_pit.parquet"
RAW_REL = "data/raw/simfin/us-{}-quarterly.csv"
REGISTRY_REL = "data/governor/_isolated_anchor/edges.yml"   # what a canonical run restores
UNIVERSE_REL = "config/backtest_settings.json"

YEAR_BAND = (350, 380)          # four rows back should be about a year
QUARTER_BAND = (80, 105)        # one row back should be about a quarter
TTM_SPAN_BAND = (255, 290)      # first to last report date of four quarters
LAG_DAYS, LAG_TOL_DAYS = 365, 15
IMPOSSIBLE_PUBLISH_DAYS = -60   # published this long BEFORE its own period end: not rounding
MIN_NAMES, TOP_QUANTILE = 30, 0.20      # accruals_inv_asset_growth_edge.DEFAULT_PARAMS
TTM_COLUMNS = ("net_income", "operating_income", "gross_profit")
FISCAL = ["Ticker", "Fiscal Year", "Fiscal Period"]
NEEDED = ("publish_date", "fiscal_year", "fiscal_period", "total_assets", "total_equity", "asset_growth", "revenue", *TTM_COLUMNS)

# edge id -> the field it reads and the assumption it inherits (read off the edge modules)
READERS = {
    "accruals_inv_asset_growth_v1": "asset_growth (four rows back)",
    "value_earnings_yield_v1": "ttm_sum(net_income)",
    "quality_roic_v1": "ttm_sum(operating_income)",
    "quality_gross_profitability_v1": "ttm_sum(gross_profit)",
    "accruals_inv_sloan_v1": "sloan_accruals (one row's flow over a balance)",
    "value_book_to_market_v1": "latest total_equity (missing while the quarter is split)",
}


class CensusHalt(RuntimeError):
    """A load-bearing input is missing or is not what this census models."""


def _require(path: Path) -> Path:
    if not path.is_file():
        raise CensusHalt(f"missing input: {path}")
    return path


def load_panel(path: Path) -> pd.DataFrame:
    """The cached panel as flat rows sorted by company and period, with every derived gap."""
    raw = pd.read_parquet(_require(path))
    if list(raw.index.names) != ["Ticker", "Report Date"]:
        raise CensusHalt(f"panel index is {list(raw.index.names)}, not ['Ticker', 'Report Date']")
    missing = [c for c in NEEDED if c not in raw.columns]
    if missing:
        raise CensusHalt(f"panel lacks column(s) {missing}")
    if raw.empty:
        raise CensusHalt("panel has no rows")
    return add_gaps(raw.reset_index())


def add_gaps(d: pd.DataFrame) -> pd.DataFrame:
    d = d.sort_values(["Ticker", "Report Date"], kind="stable").reset_index(drop=True)
    by = d.groupby("Ticker", sort=False)
    d["year"] = d["Report Date"].dt.year
    d["gap1"] = by["Report Date"].diff().dt.days
    d["gap4"] = (d["Report Date"] - by["Report Date"].shift(4)).dt.days
    d["unpublished"] = d["publish_date"].isna()      # a balance or cash-flow row with no income row
    lag = by["total_assets"].shift(4)
    d["growth_rows"] = _growth(d["total_assets"], lag)
    d["growth_dates"] = _growth(d["total_assets"], assets_a_year_earlier(d))
    return d


def load_statement(root: Path, kind: str) -> pd.DataFrame:
    x = pd.read_csv(_require(root / RAW_REL.format(kind)), sep=";",
                    parse_dates=["Report Date", "Publish Date"])
    if x.duplicated(FISCAL).any():
        raise CensusHalt(f"raw {kind}: {int(x.duplicated(FISCAL).sum())} repeated fiscal quarter(s)")
    return x


def _quarters(x: pd.DataFrame, year: str, period: str, published: str) -> pd.DataFrame:
    out = pd.DataFrame({"ticker": x["Ticker"].astype(str), "when": x["Report Date"],
                        "year": x[year].astype(float), "period": x[period].astype(str),
                        "published": x[published]})
    out[["when", "published"]] = out[["when", "published"]].astype("datetime64[us]")
    return out.sort_values(["ticker", "when"]).reset_index(drop=True)


def add_fiscal(d: pd.DataFrame, income: pd.DataFrame, balance: pd.DataFrame) -> pd.DataFrame:
    """What each published quarter would hold if the statements were joined on the fiscal
    quarter: its own total assets, and the same quarter's a fiscal year earlier."""
    mine = _quarters(d.loc[~d["unpublished"]], "fiscal_year", "fiscal_period", "publish_date")
    if not mine.equals(_quarters(income, "Fiscal Year", "Fiscal Period", "Publish Date")):
        raise CensusHalt("the raw income file is not the one the panel was built from")
    quarter = d["fiscal_period"].where(~d["unpublished"]).str.extract(r"^Q([1-4])$")[0].astype(float)
    d["fq"] = d["fiscal_year"] * 4 + quarter
    b = balance[[*FISCAL, "Total Assets", "Report Date"]].rename(columns={"Report Date": "balance_date"})
    b["fq"] = b["Fiscal Year"] * 4 + b["Fiscal Period"].str.extract(r"^Q([1-4])$")[0].astype(float)
    by_fq = b.dropna(subset=["fq"]).set_index(["Ticker", "fq"])
    for back, name in ((0, "assets_fq"), (4, "assets_fq_year_ago")):
        keys = pd.MultiIndex.from_arrays([d["Ticker"], d["fq"] - back])
        d[name] = by_fq["Total Assets"].reindex(keys).to_numpy()
    d["balance_date"] = by_fq["balance_date"].reindex(
        pd.MultiIndex.from_arrays([d["Ticker"], d["fq"]])).to_numpy()
    d["growth_fiscal"] = _growth(d["assets_fq"], d["assets_fq_year_ago"])
    d["fq_step"] = d["fq"] - d[~d["unpublished"]].groupby("Ticker")["fq"].shift(1)
    return d


def _growth(now: pd.Series, then: pd.Series) -> pd.Series:
    ok = then.notna() & now.notna() & (then != 0)
    return ((now - then) / then.where(ok)).where(ok)


def assets_a_year_earlier(d: pd.DataFrame) -> pd.Series:
    """Total assets of the same company's row whose period ended nearest to a year before,
    within the tolerance; NaN when there is none."""
    have = d.loc[d["total_assets"].notna(), ["Ticker", "Report Date", "total_assets"]]
    have = have.rename(columns={"Report Date": "when", "total_assets": "then"}).sort_values("when")
    want = d[["Ticker", "Report Date"]].assign(row=d.index)
    want["when"] = want["Report Date"] - pd.Timedelta(days=LAG_DAYS)
    got = pd.merge_asof(want.sort_values("when"), have, on="when", by="Ticker",
                        direction="nearest", tolerance=pd.Timedelta(days=LAG_TOL_DAYS))
    return got.set_index("row")["then"].reindex(d.index)


def check_models_the_code(d: pd.DataFrame) -> None:
    """Our four-rows-back growth must equal the column the edges really read."""
    a, b = d["growth_rows"], d["asset_growth"]
    same = (a.isna() & b.isna()) | ((a - b).abs() <= 1e-9 * (1 + b.abs()))
    if not same.all():
        raise CensusHalt(f"{int((~same).sum())} stored asset_growth value(s) are not four rows "
                         f"back; this census would describe different code")


def _outside(s: pd.Series, band: tuple) -> pd.Series:
    return s.notna() & ((s < band[0]) | (s > band[1]))


def _by_year(d: pd.DataFrame, bad: pd.Series, base: pd.Series, year: str = "year") -> Dict[str, Any]:
    t = pd.DataFrame({"y": d[year], "bad": bad, "base": base}).groupby("y")[["bad", "base"]].sum()
    return {str(int(y)): {"bad": int(r["bad"]), "of": int(r["base"])} for y, r in t.iterrows()}


def _count(d: pd.DataFrame, bad: pd.Series, base: pd.Series, year: str = "year") -> Dict[str, Any]:
    n, of = int(bad.sum()), int(base.sum())
    return {"bad": n, "of": of, "share": round(n / of, 5) if of else None,
            "companies": int(d.loc[bad, "Ticker"].nunique()), "by_year": _by_year(d, bad, base, year)}


def against_fiscal(d: pd.DataFrame, column: str) -> Dict[str, Any]:
    """A growth column on the PUBLISHED rows (the only ones an edge can read) against the same
    fiscal quarter a year earlier."""
    p = d[~d["unpublished"]]
    got, true = p[column], p["growth_fiscal"]
    both = got.notna() & true.notna()
    wrong = both & ((got - true).abs() > 1e-9)
    lost, unfounded = got.isna() & true.notna(), got.notna() & true.isna()
    size = (got - true).abs()[wrong]
    return {"published_rows_with_a_true_value": int(true.notna().sum()),
            "right": int((both & ~wrong).sum()), "wrong": int(wrong.sum()),
            "missing_but_knowable": int(lost.sum()), "given_but_unfounded": int(unfounded.sum()),
            "companies_wrong_or_missing": int(p.loc[wrong | lost | unfounded, "Ticker"].nunique()),
            "median_abs_error": round(float(size.median()), 4) if len(size) else None,
            "max_abs_error": round(float(size.max()), 4) if len(size) else None}


def growth_change(d: pd.DataFrame) -> Dict[str, Any]:
    old, new = d["growth_rows"], d["growth_dates"]
    both = old.notna() & new.notna()
    moved = both & ((old - new).abs() > 1e-9)
    lost, gained = old.notna() & new.isna(), old.isna() & new.notna()
    size = (old - new).abs()[moved]
    return {"had_a_value": int(old.notna().sum()), "value_changes": int(moved.sum()),
            "turns_to_nan": int(lost.sum()), "gains_a_value": int(gained.sum()),
            "companies": int(d.loc[moved | lost | gained, "Ticker"].nunique()),
            "median_abs_change": round(float(size.median()), 4) if len(size) else None,
            "max_abs_change": round(float(size.max()), 4) if len(size) else None,
            "by_year": _by_year(d, moved | lost, old.notna())}


def ttm_windows(d: pd.DataFrame) -> pd.DataFrame:
    """One row per (company, publish date): the four rows `ttm_sum` would add up from that day on.
    Rows with no publish date never enter, exactly as `publish_date <= asof` leaves them out."""
    p = d[~d["unpublished"]].sort_values(["Ticker", "publish_date"], kind="stable").copy()
    by = p.groupby("Ticker", sort=False)["Report Date"]
    ends = pd.concat([by.shift(k).rename(k) for k in range(4)], axis=1)
    fq = p.groupby("Ticker", sort=False)["fq"]
    fqs = pd.concat([fq.shift(k).rename(k) for k in range(4)], axis=1)
    full = ends.notna().all(axis=1)
    w = p.loc[full, ["Ticker", "publish_date", "Report Date"]].copy()
    days = np.sort(ends[full].to_numpy(dtype="datetime64[D]").astype("int64"), axis=1)
    steps = np.diff(days, axis=1)
    w["span"] = days[:, 3] - days[:, 0]
    w["contiguous"] = ((steps >= QUARTER_BAND[0]) & (steps <= QUARTER_BAND[1])).all(axis=1)
    order = np.sort(fqs[full].to_numpy(dtype=float), axis=1)
    w["fiscal_year_whole"] = (np.diff(order, axis=1) == 1).all(axis=1)
    for c in TTM_COLUMNS:
        col = p.groupby("Ticker", sort=False)[c]
        w[f"uses_{c}"] = pd.concat([col.shift(k).notna() for k in range(4)], axis=1).all(axis=1)[full]
    w["year"] = w["publish_date"].dt.year
    return w


def lowest_fifth(growth: pd.Series) -> set:
    """The names accruals_inv_asset_growth_v1 would pick: lowest growth, or nobody when too few
    companies have a value."""
    s = growth.dropna().sort_values(kind="stable")
    return set(s.index[:max(1, int(round(len(s) * TOP_QUANTILE)))]) if len(s) >= MIN_NAMES else set()


def baskets(d: pd.DataFrame, names_on: Any, dates: Iterable[pd.Timestamp]) -> Dict[str, Any]:
    """How far the asset-growth edge's own pick (the lowest fifth) moves when the statements are
    matched by fiscal quarter. Membership only: no price, no return."""
    p = d[~d["unpublished"]].sort_values("publish_date", kind="stable")
    tested = changed_dates = swapped = picks = 0
    touched: set = set()
    for day in dates:
        live = p[(p["publish_date"] <= day) & p["Ticker"].isin(names_on(day))]
        last = live.groupby("Ticker").tail(1).set_index("Ticker")
        pick: List[set] = []
        for col in ("asset_growth", "growth_fiscal"):
            pick.append(lowest_fifth(last[col]))
        if not pick[0] and not pick[1]:
            continue
        tested += 1
        picks += len(pick[0])
        diff = pick[0] ^ pick[1]
        touched |= diff
        changed_dates += bool(diff)
        swapped += len(pick[0] - pick[1])
    return {"month_ends": tested, "month_ends_changed": changed_dates, "name_months_picked": picks,
            "name_months_dropped": swapped, "companies_touched": sorted(touched)}


def active_readers(path: Path) -> Dict[str, Any]:
    import yaml
    doc = yaml.safe_load(_require(path).read_text())
    rows = doc.get("edges") if isinstance(doc, dict) else None
    status = {e.get("edge_id"): e.get("status") for e in rows or []}
    if not status:
        raise CensusHalt(f"no edges in {path}")
    return {e: {"reads": what, "status": status.get(e, "not registered")}
            for e, what in READERS.items()}


def member_fn(membership: pd.DataFrame) -> Any:
    start = pd.to_datetime(membership["start"])
    end = pd.to_datetime(membership["end"])
    return lambda day: set(membership.loc[(start <= day) & (end.isna() | (end >= day)), "ticker"])


def census(d: pd.DataFrame, *, membership: pd.DataFrame, book: Iterable[str],
           readers: Dict[str, Any]) -> Dict[str, Any]:
    check_models_the_code(d)
    w = ttm_windows(d)
    in_book = set(book)
    published = ~d["unpublished"]
    split = published & d["balance_date"].notna() & (d["balance_date"] != d["Report Date"])
    hidden = published & d["total_assets"].isna() & d["assets_fq"].notna()
    sp = d[d["Ticker"].isin(set(membership["ticker"]))]
    ever_member = set(membership["ticker"])
    bad4, bad1 = _outside(d["gap4"], YEAR_BAND), _outside(d["gap1"], QUARTER_BAND)
    bad_ttm = ~w["fiscal_year_whole"]
    bad_ttm_by_date = _outside(w["span"], TTM_SPAN_BAND) | ~w["contiguous"]
    publish_lag = (d["publish_date"] - d["Report Date"]).dt.days
    impossible = publish_lag < IMPOSSIBLE_PUBLISH_DAYS
    same_revenue = (d["revenue"].eq(d.groupby("Ticker")["revenue"].shift(1)) & d["revenue"].ne(0)
                    & d["revenue"].notna())
    months = pd.date_range(d["publish_date"].quantile(0.001), d["Report Date"].max(), freq="ME")
    first = d.loc[d["growth_rows"].notna(), "publish_date"].min()
    months = [m for m in months if m >= first]
    ttm = {c: _count(w, bad_ttm & w[f"uses_{c}"], w[f"uses_{c}"]) for c in TTM_COLUMNS}
    return {
        "panel": {"rows": len(d), "companies": int(d["Ticker"].nunique()),
                  "first_period": str(d["Report Date"].min().date()),
                  "last_period": str(d["Report Date"].max().date()),
                  "fiscal_period": {str(k): int(v) for k, v in
                                    d["fiscal_period"].value_counts(dropna=False).items()},
                  "rows_without_a_publish_date": int(d["unpublished"].sum()),
                  "longest_gap_days": int(d["gap1"].max()) if d["gap1"].notna().any() else None},
        "four_rows_back_not_a_year": _count(d, bad4, d["gap4"].notna()),
        "four_rows_back_too_long": int((d["gap4"] > YEAR_BAND[1]).sum()),
        "four_rows_back_too_short": int((d["gap4"] < YEAR_BAND[0]).sum()),
        "bad_lag_explained_by_a_row_without_publish_date":
            int((bad4 & _touches_unpublished(d)).sum()),
        "one_row_back_not_a_quarter": _count(d, bad1, d["gap1"].notna()),
        "missing_quarters_by_date": int((d["gap1"] > QUARTER_BAND[1] + 45).sum()),
        "published_rows_not_one_fiscal_quarter_on": int((published & d["fq_step"].notna()
                                                         & (d["fq_step"] != 1)).sum()),
        "split_quarters": {"balance_sheet_on_another_date": int(split.sum()),
                           "companies": int(d.loc[split, "Ticker"].nunique()),
                           "balance_sheet_hidden_from_every_edge": int(hidden.sum()),
                           "hidden_sp500_companies": sorted(set(d.loc[hidden, "Ticker"]) & ever_member),
                           "hidden_production_companies": sorted(set(d.loc[hidden, "Ticker"]) & in_book)},
        "asset_growth_now_vs_fiscal": against_fiscal(d, "asset_growth"),
        "asset_growth_now_vs_fiscal_sp500": against_fiscal(sp, "asset_growth"),
        "dated_lag_vs_fiscal": against_fiscal(d, "growth_dates"),
        "dated_lag_vs_fiscal_sp500": against_fiscal(sp, "growth_dates"),
        "ttm_windows_not_four_fiscal_quarters": ttm,
        "ttm_windows_a_date_band_would_drop": {
            "all": int(bad_ttm_by_date.sum()),
            "of_which_really_four_quarters": int((bad_ttm_by_date & w["fiscal_year_whole"]).sum())},
        "dated_lag_on_asset_growth": growth_change(d),
        "published_long_before_period_end": {"rows": int(impossible.sum()),
                                             "companies": sorted(set(d.loc[impossible, "Ticker"]))},
        "same_revenue_as_prior_quarter": {"rows": int(same_revenue.sum()),
                                          "companies": int(d.loc[same_revenue, "Ticker"].nunique())},
        "asset_growth_pick_sp500": baskets(d, member_fn(membership), months),
        "asset_growth_pick_production_book": baskets(d, lambda _day: in_book, months),
        "affected_sp500_companies": sorted(set(d.loc[bad4, "Ticker"]) & ever_member),
        "affected_production_companies": sorted(set(d.loc[bad4, "Ticker"]) & in_book),
        "affected_ttm_sp500_companies": sorted(set(w.loc[bad_ttm, "Ticker"]) & ever_member),
        "affected_ttm_production_companies": sorted(set(w.loc[bad_ttm, "Ticker"]) & in_book),
        "readers": readers,
    }


def _touches_unpublished(d: pd.DataFrame) -> pd.Series:
    """True where one of this row and the four before it has no publish date."""
    by = d.groupby("Ticker", sort=False)["unpublished"]
    return pd.concat([by.shift(k, fill_value=False) for k in range(5)], axis=1).any(axis=1)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=ROOT, help="tree whose data/ is read")
    ap.add_argument("--json", type=Path, default=None, help="also write the result here")
    a = ap.parse_args(argv)
    try:
        membership = pd.read_parquet(_require(a.root / MEMBERSHIP_REL))
        book = json.loads(_require(a.root / UNIVERSE_REL).read_text()).get("tickers") or []
        if not book:
            raise CensusHalt(f"no tickers in {UNIVERSE_REL}")
        d = add_fiscal(load_panel(a.root / PANEL_REL), load_statement(a.root, "income"),
                       load_statement(a.root, "balance"))
        out = census(d, membership=membership, book=book,
                     readers=active_readers(a.root / REGISTRY_REL))
    except CensusHalt as exc:
        print(f"[T-439][HALT] {exc}", file=sys.stderr)
        return 2
    text = json.dumps(out, indent=2)
    print(text)
    if a.json:
        a.json.write_text(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
