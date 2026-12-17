# Brief for the laptop session: T-437 → T-441 (the reel-ideas review and its follow-ups)

Written 2026-12-17 by the cloud session that wrote the review, on the user's word ("I want the session on my laptop to start working through this"). The laptop has what the cloud container lacked: `data/`, the SimFin panel, the event desk's ledger and the options archive. That is why the work moves there.

**All of it is N_trials 0.** No backtest, no model call, no trade, no prereg consumed. Every fix to measurement code is **propose-first**: describe it and ask the user, do not apply it.

## 0. Start here

1. `git fetch origin claude/optimistic-bell-19eutm`, then work on a branch of your own made from it (for example `git checkout -b t439-census FETCH_HEAD`, or a worktree per `docs/Core/MULTI_SESSION_ORCHESTRATION.md`). Do not push to `claude/optimistic-bell-19eutm`: the cloud session appends its agents' reports there (§5). Pushing anything needs the user's word, as usual.
2. Read `docs/Sources/reel_ideas_review_t437_2026-12-17.md`: §0 (the answer), §2 (seven errors in the cloud session's own chat reply; X7 closed item 1), §3 (the items), §7 (27 numbered claims).
3. The ledger rows are T-437 to T-441 in `docs/State/TASK_LEDGER.md`.

## 1. T-439 first: the "four rows = one year" census (read-only)

Two places assume each company has exactly one fundamentals row per quarter:

- `engines/data_manager/fundamentals/simfin_adapter.py:251–256`: asset growth is computed as `total_assets.shift(4)` by ticker. A missing quarter gives a 15-month change; a twice-a-year filer would get a 2-year change.
- **Found after the ledger row was written:** `engines/engine_a_alpha/edges/_fundamentals_helpers.py` `ttm_sum(..., n_quarters=4)` sums the last four *published* rows.
  - For a twice-a-year filer that is two years of earnings. That doubles the TTM figure, so earnings yield and ROIC double and the company ranks as a top-quintile value/quality name.
  - Callers: `value_earnings_yield_edge.py:80`, `quality_roic_edge.py:82`, `quality_gross_profitability_edge.py:70`, `screens/defensive_tilt.py:54` and `:65`.
  - Add this to the T-439 row.

Build `scripts/fundamentals_lag_census_t439.py` with tests. It reads the cached panel `data/processed/fundamentals_simfin.parquet` (index `Ticker`, `Report Date`), never rebuilds it, and halts non-zero if the panel or a needed column is missing. Report, overall and by report year:

- rows whose four-rows-back report date is not about one year earlier (suggested band 350–380 days; 52/53-week years give 364/371);
- rows whose gap to the previous row is not about a quarter (suggested 80–105 days);
- TTM windows (the last four published rows) whose first and last report dates are not about three quarters apart (suggested 255–290 days);
- the values of `fiscal_period`;
- how many `asset_growth` values a date-based lag (match by period end, about 365 days, ±15) would change or turn to NaN;
- which of the edges above are in the active set of the canonical config, so the user knows whether a canonical number can move.

Then write the fix as a **proposal**:

- `shift(4)`: find the prior row by date, NaN plus a census count when there is none;
- `ttm_sum`: require four contiguous quarters by date, else None, counted;
- report the census numbers that size it.

Do not edit either file. Add the new script to `docs/Core/execution_manual.md` (`[NN-NO-GUESS-CLI]`).

## 2. T-440: the overlap count (read-only)

Count the event desk's calls since 2026-11-24 (`data/intel/event_calls.jsonl`; `paper_trader/source_register.py` and `paper_trader/cloud_state.py` say where the laptop's copy comes from) whose `event_call.symbol` is one of the 49 names in `config/options_archive_universe.json`, and how many of those have an options snapshot on the filing date in `data/macro_data/options/`. Give the rate per year.

Then the power arithmetic: how many such pairs a rank-correlation comparison (desk materiality vs straddle-implied move, each against the realised |move|) would need to detect a plausible difference at the project's bar. The expected verdict is to close it on power until T-423 unblocks. If so, close the row the way T-408 and T-413 were closed.

## 3. T-441: pension rebalancing, the pre-data power check

- **Inputs.** The paper's published numbers only: effect per event, event frequency, daily return noise, subperiods. Apply the McLean–Pontiff post-publication haircut (about 58%). Use the frozen bar (N_eff ≈ 372, z ≈ 2.96, 80% power). Treat 1961–1997 as a placebo, not extra power.
- **Paper numbers.** A cloud agent is extracting them from NBER WP 33554, Kent Daniel's discussion and L&G's rebuttal, with page references. It will land as a file on the branch (§5). Pull before starting. If it is not there, do the extraction yourself, from the URLs in review §3 item 4.
- **Neighbours closed on power:** B-8 (T-386) and T-408. Expected verdict: close on power.
- **Read no return from project data.**

## 4. T-437: finish the independent review

A cloud agent is checking all 27 claims independently. Its report lands on the branch (§5).

- **Your part is the claims it cannot check from the cloud**, because the cloud container has no `data/`: anything about SimFin gaps, the event ledger and the options archive.
- **Then reconcile.** For each claim, accept the agent's verdict or overrule it with evidence.
- **Correct the review doc** where the agent is right. It is a source doc, not a frozen measurement, so fix it in place and record each correction in its §2.
- **Close T-437**, as `done` once every claim is settled.

## 5. What the cloud session will add to `claude/optimistic-bell-19eutm`

New files only, never edits to existing ones, so pulling them cannot conflict with your work:

- `docs/Sources/reel_ideas_t437_independent_review_2026-12-17.md`: the independent reviewer's report.
- `docs/Sources/pension_rebalancing_t441_paper_numbers_2026-12-17.md`: the extracted paper numbers.

## 6. Do not

- Edit `simfin_adapter.py`, `_fundamentals_helpers.py`, any edge, Engine B or `live_trader/`. The fixes are proposals for the user.
- Run any backtest, model call or measured run.
- Spend a trial: everything here is N_trials 0.
- Reopen T-438. It reopens only to explain a forward failure of the event desk.

## 7. When done

Update the five ledger rows; reconcile `docs/State/CURRENT_STATE.md` if anything moved; run `python scripts/doc_lint.py`; write a session summary in `docs/Sessions/2026-12/`; commit, then ask the user before pushing.
