# T-439 — where four fundamentals rows are not one year, and the proposed fix (2026-12-16)

Point-in-time, read-only census of the cached SimFin panel. No backtest, no price, no return, N_trials 0.
**Nothing in the code was changed. The fix below is a proposal for the owner.**
Reproduce: `python -m scripts.fundamentals_lag_census_t439` (execution manual, T-439).

## Answer

- The defect is real but small today. Of 37,344 company-quarters whose year-over-year asset growth can be known, the
  panel has it **right for 37,215 (99.65 %)**, wrong for 67, missing for 62, and gives 27 values that have no basis.
- The cause is not missing quarters. **The panel has none.** One quarter sometimes splits into two rows, so four rows
  back lands 7 to 11 months back.
- The date-based fix suggested in the T-437 review is better than today but still wrong. **Match on the fiscal quarter
  instead.**
- No half-year filer is in the panel. The "doubled earnings" case has happened **zero** times. It is a trap for the
  day the SEC rule is adopted, not a current error.
- It can move a canonical number, slightly: four of the six affected edges are in the active set.

## The cause

`build_panel` joins the income statement, balance sheet and cash flow on the **period-end date**. SimFin rounds those
dates to month ends and not always the same way. In Costco's fiscal Q3 2022 the income statement reads 2022-04-30
and the balance sheet 2022-05-31. The join makes two rows: one with earnings and no assets, and one with assets and no
publish date. The second counts as a "row" for `shift(4)`, and no edge can ever read it.

| | count |
|---|---|
| Panel rows / companies / periods | 51,133 / 3,985 / 2020-06-30 → 2025-04-30 |
| Rows with no publish date (the split halves) | 96 |
| Quarters whose balance sheet sits on another date | 64, in 43 companies |
| of these, balance sheet invisible to every edge | 62 (ADBE, COST and DIS are in the production book) |
| Four rows back is not 350–380 days | 212 of 37,436 (0.57 %): all too short, none too long |
| of these, caused by a split quarter | 198 |
| Missing quarters | 0 (longest gap between rows: 123 days) |
| Fiscal periods | Q1 13,207 · Q2 12,674 · Q3 12,645 · Q4 12,511 · none 96 |

By report year, four rows back not a year: 2020 3 of 3 · 2021 98 of 6,583 · 2022 34 of 9,734 · 2023 23 of 9,589 ·
2024 41 of 9,118 · 2025 13 of 2,409.

## Why the fiscal quarter, not the date

The fiscal quarter (company, fiscal year, fiscal period) is unique in all three raw files. It was checked against the
dates: of 37,351 pairs four fiscal quarters apart, 37,318 are 349–380 days apart and only 4 exceed 400.

The date is not reliable. Johnson & Johnson's June 2020 quarter is dated 2020-07-31 and June 2021 is dated
2021-06-30. They are the right pair, 334 days apart, and a 365 ± 15 day rule throws a correct value away.

| Asset growth, published quarters | right | wrong | missing but knowable | given without basis |
|---|---|---|---|---|
| Today (four rows back) | 37,215 | 67 | 62 | 27 |
| Date rule, 365 ± 15 days | 37,270 | 4 | 70 | 8 |
| S&P 500 names, today | 7,349 | 41 | 28 | 11 |
| S&P 500 names, date rule | 7,382 | 4 | 32 | 5 |

Median error where wrong: 0.025 (2.5 points of growth). The largest, 1.97, is a different fault: SimFin records MIR's
Q1 2021 assets as $753 billion.

## The trailing-year sum (`ttm_sum`)

Split rows do not reach it, because they have no publish date. **54 of 40,449 windows (0.13 %, 29 companies) are not
four consecutive fiscal quarters**, and none is in the production book. The cause is late filing: the function takes the last
four quarters *published*. One late report breaks the sum twice, until it arrives and again about a year later.

The review's date band (255–290 days) would drop 161 windows, and **107 of those are perfectly good**.

## Who reads it

Statuses are from the registry a canonical run restores (`_isolated_anchor/edges.yml`).

| Edge | Reads | Status |
|---|---|---|
| `accruals_inv_asset_growth_v1` | asset growth | **active** |
| `value_earnings_yield_v1` | trailing-year net income | **active** |
| `value_book_to_market_v1` | latest equity (missing while a quarter is split) | **active** |
| `accruals_inv_sloan_v1` | one quarter's accruals over assets (same) | **active** |
| `quality_roic_v1`, `quality_gross_profitability_v1` | trailing-year sums | failed |

Also: `screens/defensive_tilt.py` (Engine C phase-1 composition), Discovery's feature list, and a private copy,
`_ttm_sum`, in `scripts/path_c_synthetic_compounder.py:488`.

**Size of the change in what would be held.** Lowest-fifth asset-growth pick at 46 month ends, names only, no returns:

| Universe | name-months picked | replaced by the fix | month ends with any change |
|---|---|---|---|
| S&P 500 members at the time | 3,010 | 7 (0.2 %) | 19 |
| Production book (109 names) | 720 | 3 (0.4 %) | 4 (MRK, PEP, SPGI, TMUS) |

## Proposal (owner's decision; nothing applied)

1. **`build_panel`**: join the three statements on (company, fiscal year, fiscal period). Keep the income statement's
   report and publish dates. This removes the split rows and makes the 62 hidden balance sheets readable.
2. **`asset_growth`**: the same fiscal period one fiscal year earlier. NaN, and counted, when there is none or when
   the two dates are not 300–430 days apart (4 pairs today).
3. **`ttm_sum`**: the latest four *consecutive fiscal* quarters already published. `None`, and counted, otherwise.
4. **Refuse any `fiscal_period` that is not Q1–Q4** in both. This is what protects against a half-year filer.
5. Replace the private copy in `path_c_synthetic_compounder.py` with the shared function.

**Cost.** Rebuilding the panel from the raw files already on disk needs no download, but it changes a pinned file. That
means a re-pin and a fresh canonical anchor, and earlier verdicts on the four active edges become "re-verify".

**Recommendation.** Approve it, and apply it inside the **next planned re-pin** rather than as its own event. At
0.2–0.4 % of picks it does not justify a re-anchor alone, and the half-year risk cannot arrive before the SEC acts.

## Also seen, not part of the proposal

- **17 rows in 6 companies (AY, JUPW, LAND, SNCE, TELL, TRKA) carry a publish date more than 60 days before their own
  quarter ended**, some by 12 years, so a backtest could read them early. None is in the production book.
- The smaller cases (47 rows published on or before the period end, JNJ and COST among them) are the same month-end
  rounding, not early knowledge.

## Limits

- The yardstick trusts SimFin's fiscal labels. They agree with the dates in all but a handful of pairs, but a wrong
  label would go unseen.
- "S&P 500 names" in the first table matches tickers, so a reused ticker (MIR) is included. The pick table uses
  membership dates and is not affected.
- The panel ends 2025-04-30. A rebuild with newer data would need this census again.

## Addendum, 2026-12-16 (night): the fix as built, and where it departs from the proposal

Built on branch `t439-fiscal-quarter` (`e3716e00`, 22 new test cases, all 21 planted bugs caught). **Not merged, on purpose:**
`ttm_sum` changes canonical numbers the moment it is in the code, so it goes in with the next re-pin, as approved.

**1. Matching on the fiscal label alone would have put future numbers into the past.** The labels are wrong in one
statement for some companies (TDG, AFRM, AE, PRGO, UA, HRB, PTE found so far), so proposal step 1 would join, for
example, a June income statement to a September balance sheet. The uniqueness check stopped on TDG's rows, which is how
it was found. The branch uses the dates, with the label as a witness:

| step | proposed | as built |
|---|---|---|
| join the statements | same fiscal year and period | same label **and** dates at most 45 days apart; else the same date (within 5 days); else blank |
| a year earlier | same period, one fiscal year back | the quarter dated 365 ± 45 days earlier |
| four quarters | four consecutive labels | dates 91 ± 45 days apart, and periods Q1–Q4 |

Checked against the stored panel: the old code reproduces it exactly; the new code has 51,051 rows instead of 51,133,
reads 53 balance sheets and 61 cash-flow statements that were hidden, and loses nothing that was right. Fifteen growth
figures disagree with the label yardstick above; read one by one, fourteen are the label's mistake and HRB's is a
changed fiscal year. Of the 54 broken yearly sums, 25 are now right and 29 are blank and counted.

**2. A balance sheet can be shown before it was filed (found while checking; not fixed, the owner's decision).** Every
row carries the INCOME statement's publish date. SimFin dates the same quarter's balance sheet or cash flow later in
some rows: by more than 5 days in 464 of 51,037 (15 of them in the production book, 11 companies), by more than 30 days
in 225, at most 174. Where that later date is right, a backtest reads the number early. **Proposed for the same
re-pin:** a row becomes visible on the latest of its three publish dates.

**3. Small, not fixed:** `latest_value` takes the newest publish date, so an old quarter filed late can replace a newer
one (34 rows, none in the production book).
