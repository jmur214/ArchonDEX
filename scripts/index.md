# CLI Scripts Directory
**Purpose:** Command-line wrappers to invoke specific workflows or execute tests without burying the user in Python imports.
**Architectural Role:** The user-facing execution layer.

**Key Categories:**
- *One-Button Orchestrators:* `run_autonomous_cycle.py` (Full ML Loop).
- *Execution:* `run_backtest.py`, `run_paper_loop.py`.
- *Diagnostics:* `run_healthcheck.py` (true math test), `system_validity_check.py`.
- *Documentation:* `sync_docs.py` (AST markdown generator).

*Note: Over 10 legacy proof-of-concept scripts were purged to `Archive/scripts/` during the Phase 6 Code Audit. See `docs/Audit/codebase_findings.md` for historical mapping.*

<!-- AUTO-GENERATED: DO NOT EDIT BELOW -->

## Auto-Generated Code Reference

*This section is automatically built by `scripts/sync_docs.py`. Do not edit manually.*

### `_hmm_causal_proba.py`
**Module Docstring:** T-2026-05-31-089 — canonical CAUSAL HMM posterior helper for validators.
- **Function `causal_proba_sequence()`**: Compute CAUSAL (filtered) HMM posteriors over a panel.

### `_xlsx_min.py`
**Module Docstring:** scripts/_xlsx_min.py — minimal stdlib .xlsx reader (T-136).
- **Function `read_xlsx_first_sheet()`**: No docstring
- **Function `excel_serial_to_datetime()`**: No docstring

### `accumulation_model_t283.py`
**Module Docstring:** scripts/accumulation_model_t283.py
- **Function `spy_buyhold()`**: No docstring
- **Function `sleeve()`**: No docstring
- **Function `robo()`**: No docstring
- **Function `accumulate()`**: DCA: contribute `contrib` each Jan (first trading day of the year); compound
- **Function `main()`**: No docstring

### `accumulation_model_t283b.py`
**Module Docstring:** scripts/accumulation_model_t283b.py
- **Function `gated_2x_spy()`**: (e) 100% SPY, 2× when the ensemble trend is on, cash (short rate) when off.
- **Function `gated_2x_sleeve()`**: (f) T-282 3-asset arm: SPY leg 2×-when-on (SPY+SSO blend), BOND/GOLD 1×.
- **Function `main()`**: No docstring

### `accumulation_model_t283c.py`
**Module Docstring:** scripts/accumulation_model_t283c.py
- **Function `main()`**: No docstring

### `adaptation_rule_t314.py`
**Module Docstring:** T-314 (#1) — the bounded regime-conditional adaptation RULE, on the deep substrate.
- **Function `frozen_exposure()`**: The deployed ensemble exposure: mean binary long/flat over SPEEDS, lagged.
- **Function `stress_signal()`**: CAUSAL vol-stress s[t] ∈ [0,1] (T-273 lag discipline): 60d realized vol vs its
- **Function `sleeve_at()`**: Sleeve returns with exposure scaled by the bounded adaptation rule.
- **Function `main()`**: No docstring

### `aggressive_tilt_adversary_probe_t320.py`
**Module Docstring:** T-320 aggressive-tilt ADVERSARY probe (reproduces the measured priors; scope only, 0 N_trials).
- **Function `ff_monthly()`**: No docstring
- **Function `main()`**: No docstring

### `analyze_13f_crowding_t145.py`
**Module Docstring:** scripts/analyze_13f_crowding_t145.py
- **Function `load_prices()`**: No docstring
- **Function `build_strategy()`**: Quarterly-rebalanced low-minus-high-crowding long-short.
- **Function `factor_report()`**: No docstring
- **Function `main()`**: No docstring

### `analyze_8k_events_t137.py`
**Module Docstring:** scripts/analyze_8k_events_t137.py
- **Function `build_close_returns()`**: No docstring
- **Function `anchor_events()`**: Map acceptance datetime (UTC) -> anchor trading-day close index pos.
- **Function `calendar_time_series()`**: Daily mean abnormal return over events within (anchor, anchor+horizon].
- **Function `factor_gate()`**: No docstring
- **Function `main()`**: No docstring

### `analyze_bab_deep_t129.py`
**Module Docstring:** scripts/analyze_bab_deep_t129.py
- **Function `build_returns_panel()`**: No docstring
- **Function `build_bab_streams()`**: Monthly-rebalanced FP BAB — identical to T-123 except the window and the
- **Function `factor_report()`**: No docstring
- **Function `book_correlation()`**: No docstring
- **Function `main()`**: No docstring

### `analyze_bab_factor_t123.py`
**Module Docstring:** scripts/analyze_bab_factor_t123.py
- **Function `build_returns_panel()`**: No docstring
- **Function `build_bab_streams()`**: Monthly-rebalanced BAB. Returns (longshort_daily, longonly_daily).
- **Function `factor_report()`**: No docstring
- **Function `book_correlation()`**: No docstring
- **Function `main()`**: No docstring

### `analyze_discovery_diagnostic.py`
**Module Docstring:** scripts/analyze_discovery_diagnostic.py
- **Function `load_records()`**: No docstring
- **Function `fmt_pct()`**: No docstring
- **Function `main()`**: No docstring

### `analyze_engine_e_hmm_ab.py`
**Module Docstring:** scripts/analyze_engine_e_hmm_ab.py
- **Function `main()`**: No docstring

### `analyze_form4_clusters_t144.py`
**Module Docstring:** scripts/analyze_form4_clusters_t144.py
- **Function `load_buys()`**: No docstring
- **Function `cluster_events()`**: Cluster-buy events: >=k distinct insiders, >=MIN_VALUE total, within a
- **Function `anchor()`**: No docstring
- **Function `main()`**: No docstring

### `analyze_oos_2025.py`
**Module Docstring:** scripts/analyze_oos_2025.py
- **Function `load_trades()`**: No docstring
- **Function `pivot_pnl()`**: No docstring
- **Function `pivot_fills()`**: No docstring
- **Function `regime_pnl_crosstab()`**: No docstring
- **Function `regime_fill_crosstab()`**: No docstring
- **Function `regime_by_month()`**: No docstring
- **Function `cumulative_top_bottom()`**: No docstring
- **Function `spy_monthly_return()`**: No docstring
- **Function `rivalry_probe()`**: No docstring
- **Function `main()`**: No docstring

### `analyze_overnight_intraday_t135.py`
**Module Docstring:** scripts/analyze_overnight_intraday_t135.py
- **Function `build_panels()`**: Return (total, overnight, intraday) daily log-return panels.
- **Function `build_strategy()`**: Monthly-rebalanced LPS overnight-persistence long-short.
- **Function `persistence_check()`**: LPS structure diagnostic: Spearman corr of past-21d mean r_on rank vs
- **Function `factor_report()`**: No docstring
- **Function `book_correlation()`**: No docstring
- **Function `ann_stats()`**: No docstring
- **Function `main()`**: No docstring

### `analyze_per_edge_isolation.py`
**Module Docstring:** scripts/analyze_per_edge_isolation.py
- **Function `load_grid()`**: No docstring
- **Function `cross_year_sharpe_ci()`**: Cross-year bootstrap CI on mean Sharpe.
- **Function `build_edge_daily_returns()`**: Aggregate the per-edge daily PnL stream across all yearly isolated
- **Function `trade_count_per_edge()`**: Count closed trades across all yearly isolated runs for one edge.
- **Function `per_edge_verdict()`**: Assign verdict per spec line:
- **Function `render_markdown()`**: No docstring
- **Function `main()`**: No docstring

### `analyze_t118r.py`
**Module Docstring:** scripts/analyze_t118r.py
- **Function `analyze_cell()`**: No docstring
- **Function `main()`**: No docstring

### `anchors_registry.py`
**Module Docstring:** The canon-anchor REGISTRY — `config/anchors.json`, D's half of the campaign submit gate (2026-11-05).
- **Class `AnchorsDefect`**: `config/anchors.json` cannot be trusted (unparseable, wrong schema, a malformed entry).
- **Class `NotCommitted`**: A tracked file in the tree is not a pin — uncommitted (staged or not), absent at HEAD,
- **Class `ManifestNotCommitted`**: P2: the tree's manifest is not a pin — uncommitted, absent at HEAD, or not a checkout.
- **Function `committed_file_sha256()`**: sha256 of `git show HEAD:<rel>` in `tree` — HEAD's bytes of one tracked file.
- **Function `head_blob_mode()`**: HEAD's tree-entry mode at `rel` — `100644`/`100755` a regular blob, `120000` a SYMLINK blob
- **Function `check_file_committed()`**: The on-disk file's sha256 (`core.substrate_stamp.manifest_digest`, the one identity
- **Function `committed_manifest_digest()`**: sha256 of `git show HEAD:config/substrate_manifest.sha256` in `tree` (`ManifestNotCommitted`
- **Function `check_manifest_committed()`**: P2 as the gate and `add` apply it: the on-disk manifest's digest, REQUIRED equal to HEAD's.
- **Function `image_tag()`**: The tag of an image reference, lowercase: `sha-3863ef8`, `archondex-backtest:sha-3863ef8`
- **Function `normalize_canon()`**: A spec's or an entry's canon md5 as lowercase hex of 8..32 chars; ValueError otherwise.
- **Function `canon_matches()`**: THE MATCH RULE: the shorter is a prefix of the longer (both already normalized).
- **Function `find_anchors()`**: Every entry whose canon matches `canon_md5` under the match rule, in file order.
- **Function `verify_anchors()`**: Every defect in a parsed registry document; [] when it is sound.
- **Function `load_anchors()`**: The registry, validated. FileNotFoundError when absent; `AnchorsDefect` when untrustworthy.
- **Function `write_anchors()`**: Atomic: a temp file in the same directory, fsync, `os.replace`. Validates first. On any
- **Function `add_anchor()`**: A new document with `entry` appended; every existing entry is the same object, untouched.
- **Function `build_parser()`**: No docstring
- **Function `main()`**: No docstring

### `anon_historical_eval_t339.py`
**Module Docstring:** scripts/anon_historical_eval_t339.py — RUN the frozen T-339 evaluation.
- **Function `price()`**: No docstring
- **Function `sample_questions()`**: §2: 24 months from 2015-01..2023-12 (2024+ RESERVED), <=20/month, N=300.
- **Function `anonymize()`**: §2: entity -> per-question random token; absolute dates REMOVED (relative only);
- **Function `make_spec()`**: Resolver spec on the NORMALIZED series (§3). Deterministic per index — no sweep.
- **Function `resolve()`**: Real outcome from real prices (internal, never shown to the model).
- **Function `parse_json()`**: No docstring
- **Function `main()`**: No docstring

### `anon_historical_eval_t339b.py`
**Module Docstring:** scripts/anon_historical_eval_t339b.py — RUN the frozen T-339b evaluation (ATTEMPT 2).
- **Function `price()`**: No docstring
- **Function `sample_questions()`**: §2: 24 months from 2015-01..2023-12 (2024+ RESERVED), <=20/month, N=300.
- **Function `company_of()`**: SEC ticker->company title, for the exact-match pass alongside NER (§A.1).
- **Function `anonymize()`**: T-339b §A: NER + exact-name + date scrubbing, then MANDATORY verification.
- **Function `make_spec()`**: Resolver spec on the NORMALIZED series (§3). Deterministic per index — no sweep.
- **Function `resolve()`**: Real outcome from real prices (internal, never shown to the model).
- **Function `parse_json()`**: No docstring
- **Function `main()`**: No docstring

### `anon_historical_score_t339.py`
**Module Docstring:** scripts/anon_historical_score_t339.py — score the frozen T-339 run.
- **Function `murphy()`**: BS = reliability - resolution + uncertainty (Murphy 1973).
- **Function `skill()`**: Block-bootstrap CI on the per-question Brier DIFFERENTIAL, gimmes excluded.
- **Function `main()`**: No docstring

### `anon_historical_score_t339b.py`
**Module Docstring:** scripts/anon_historical_score_t339.py — score the frozen T-339 run.
- **Function `murphy()`**: BS = reliability - resolution + uncertainty (Murphy 1973).
- **Function `skill()`**: Block-bootstrap CI on the per-question Brier DIFFERENTIAL, gimmes excluded.
- **Function `main()`**: No docstring

### `approvals_queue.py`
**Module Docstring:** The approvals queue — Phase-6 rung 0, the gate the ferry does NOT retire.
- **Class `Approval`**: No docstring
  - `def is_open()`
- **Function `slugify()`**: No docstring
- **Function `render()`**: The on-disk form. Evidence is REQUIRED and rendered as its own block: an
- **Function `parse()`**: Read an entry. Returns None if it is not a well-formed approval file — a
- **Function `load_all()`**: No docstring
- **Function `open_items()`**: No docstring
- **Function `already_asked()`**: Has this exact decision been raised before, in ANY state?

### `archive_altdata_t136.py`
**Module Docstring:** scripts/archive_altdata_t136.py
- **Class `_UnparseableClose`**: A close time the API returned that does not parse: discovery fails closed on it
- **Class `_RequestBudget`**: A request cap and a wall-clock deadline (time.monotonic()) shared by one run's
  - `def take()`
- **Class `_SeriesResult`**: No docstring
- **Class `FredApiError`**: A failed request on the FRED API route. Its message is redacted at construction:
- **Class `_RefuseRedirect`**: Follow no redirect on the API route: urllib would send the key on to the target.
  - `def redirect_request()`
- **Class `_IndexDay`**: One business day's daily index as read: the rows of the asked forms (None when no
  - `def note()`
  - `def all_missing()`: Every source answered definitively that SEC does not have the file.
- **Class `_Closures`**: One run's days not published by SEC (EDGAR_NOT_PUBLISHED), from the record the last
  - `def said()`
  - `def receipt()`
- **Class `_ReachBack`**: The self-heal's plan for one run (T-431): the days to ask beyond the window.
- **Function `pull_gpr()`**: No docstring
- **Function `pull_epu()`**: No docstring
- **Function `snapshot_polymarket()`**: No docstring
- **Function `select_kalshi_series()`**: The macro series to archive. Pure (no network).
- **Function `discover_kalshi_series()`**: Write the reviewed series list (``config/kalshi_macro_series.json`` by default) from
- **Function `load_kalshi_series()`**: (the listed series — ticker, category — and the config's `discovered` date). The
- **Function `snapshot_kalshi()`**: Daily snapshot of the OPEN markets in every series listed in the reviewed config.
- **Function `resolve_kalshi_snapshots()`**: Outcomes for the series_v1 snapshot rows, one GET per event. Never raises.
- **Function `resolve_polymarket_snapshots()`**: Outcomes for the Polymarket snapshot rows, one GET per market. Never raises (one
- **Function `snapshot_kxfed()`**: Daily snapshot of the FULL KXFED (Fed funds rate) bucket distribution —
- **Function `pull_fred_rate_path()`**: The FRED resolution series (DFEDTARL/U + EFFR) — what the KXFED markets
- **Function `snapshot_cef()`**: Daily CEF panel: NAV, price, DISCOUNT (+52wk avg, z-scores), distribution rate.
- **Function `pull_form4_index()`**: EDGAR Form 4 (insider transactions) DAILY-INDEX archive.
- **Function `pull_8k_items()`**: The forward 8-K feed for the tracked universe (see the block comment above). Never
- **Function `pull_usaspending()`**: USASpending.gov federal contract awards (free, structured, underexplored).
- **Function `pull_credit_spread_oas()`**: Deep ICE BofA OAS history: recover from Wayback, then append the live rolling tail
- **Function `main()`**: No docstring

### `archive_options_snapshots.py`
**Module Docstring:** scripts/archive_options_snapshots.py
- **Class `ConfigError`**: The universe config is missing or malformed: the run cannot know what to expect.
- **Class `KeysError`**: Alpaca keys are missing or cannot go into a header (the message names no value).
- **Class `SlotError`**: The requested slot does not match the clock; the rows would be mislabelled.
- **Class `UnderlyingSpec`**: One declared underlying; an index declares a price proxy and may have no IV.
- **Class `ArchiveConfig`**: The validated universe config (see config/options_archive_universe.json).
  - `def declared()`
  - `def required()`
  - `def no_iv()`
  - `def subset()`: The same rules on a declared subset (a smoke run); the subset is the denominator.
- **Class `CalendarView`**: Alpaca's calendar around ``today`` next to the rules. ``is_open`` is the union: a day is
  - `def is_open()`
  - `def close_time()`
  - `def disagreement()`
  - `def record()`
- **Class `Verdict`**: The day's judgement: status, whether to write, and the coverage detail.
- **Class `ApiError`**: An Alpaca call failed for good. The message is built here (path, status, redacted
  - `def __init__()`
- **Class `AuthError`**: 401: the keys are wrong — every later call would fail the same way.
- **Class `BudgetSpent`**: The run's wall-clock budget is gone; no further request is made.
- **Class `AlpacaReadClient`**: GET-only Alpaca client: per-host pacing under the published limits, retries with backoff
  - `def __init__()`
  - `def set_budget()`
  - `def budget_spent()`
  - `def get()`
  - `def calendar()`
  - `def stock_snapshots()`
  - `def contracts()`
  - `def chain()`
- **Class `RefPrice`**: The band/bound references and the stored underlying fields for one underlying.
- **Class `UnderlyingResult`**: One underlying's rows plus what was expected, returned, and any error.
- **Class `RunOutcome`**: A run's exit code, status, one-line message and its run-log record.
- **Function `load_config()`**: Parse and validate the universe config. Every malformation is a ConfigError.
- **Function `load_keys()`**: Alpaca keys from the process environment, else from ``env_file`` (read, not loaded into
- **Function `nyse_holidays()`**: Full-day NYSE closures by rule (ad-hoc closures are only in Alpaca's calendar).
- **Function `is_trading_day_rules()`**: No docstring
- **Function `previous_trading_day_rules()`**: The latest rule-based trading day strictly before ``d``.
- **Function `read_calendar()`**: Alpaca's calendar for +/-7 days. Usable only if every entry parses and the list holds a
- **Function `resolve_session()`**: (session to capture, reason). None = nothing is due (closed day, near_close slot).
- **Function `select_expiries()`**: The next ``n_weekly`` weekly expiries, then the next ``n_monthly`` monthlies.
- **Function `parse_occ()`**: Vectorized OCC symbol parse: root (1-6 chars), YYMMDD, C/P, strike x1000 (8 digits).
- **Function `real_quote_mask()`**: Rule v2: a row is a REAL quote only when its values are usable, never merely present:
- **Function `coverage_table()`**: Per declared underlying: rows, real, listed (returned AND in the contract listing),
- **Function `judge()`**: Fail closed, against what was EXPECTED. An underlying is covered when all hold:
- **Function `empty_frame()`**: No docstring
- **Function `to_table()`**: Coerce a frame to the fixed SCHEMA, value by value (an odd value becomes null).
- **Function `snapshots_frame()`**: Flatten an Alpaca option-snapshot payload ({OCC symbol: snapshot}) into stored columns.
- **Function `contracts_frame()`**: The trading API's option_contracts listing -> contract, root, expiry, style, OI.
- **Function `dedup()`**: Union and dedup on (snap_date, slot, contract): a real-quote row beats a non-real one,
- **Function `day_path()`**: No docstring
- **Function `read_day()`**: A day file, or ValueError if it is unreadable or lacks a stored column.
- **Function `write_day()`**: Merge with the session's existing file (dedup) and write atomically (temp +
- **Function `reference_prices()`**: Delayed-SIP latest trade and this session's close for every stock/ETF and every declared
- **Function `build_rows()`**: One underlying's stored rows in the fixed schema, with the real-quote flag.
- **Function `fetch_underlying()`**: Contracts (expiries + OI), then one chain call per selected expiry. Any failure becomes
- **Function `append_run_log()`**: No docstring
- **Function `run_archive()`**: One archive run. Whatever happens, one record of it reaches the run log.
- **Function `verify_store()`**: Is every session that is due captured? (now: a datetime in ET, or a date = 18:30 ET.)
- **Function `main()`**: No docstring

### `archive_positioning_t136.py`
**Module Docstring:** scripts/archive_positioning_t136.py
- **Function `pull_regsho_short_volume()`**: No docstring
- **Function `pull_sec_ftd()`**: No docstring
- **Function `pull_naaim()`**: No docstring
- **Function `pull_finra_margin()`**: No docstring
- **Function `pull_finra_short_interest()`**: No docstring
- **Function `main()`**: No docstring

### `archive_short_interest.py`
**Module Docstring:** FINRA's twice-monthly short-interest files, asked for by SETTLEMENT DATE (T-432).
- **Class `BadFile`**: The body is not the short-interest file of the date asked for.
- **Class `Answer`**: No docstring
- **Class `Outcome`**: What one run came to. ``line`` is the sentence the daily report prints.
- **Function `wanted()`**: The unheld settlement dates to ask for on ``today``, NEWEST FIRST: the current file
- **Function `beyond_reach()`**: Holes older than the reach: no longer asked for, so they are said out loud.
- **Function `ask_once()`**: One GET, classified. Never raises.
- **Function `ask()`**: ``ask_once`` with retries for a transient failure, inside the run's time budget.
- **Function `parse()`**: The 14 columns, typed as the archive types them. Raises ``BadFile`` unless the body is
- **Function `load()`**: The archive, or None when there is none yet. Raises when it exists and cannot be
- **Function `held_dates()`**: Raises ValueError when a date in the archive does not parse.
- **Function `append()`**: Old rows, then new ones, in one atomic replace. The rows are read back and counted
- **Function `collect()`**: Ask for each date; fill ``out``; return the marked frames to append.
- **Function `describe()`**: The report line; see the module docstring for what each opening word promises.
- **Function `pull_short_interest()`**: One run against ``out_dir``'s archive. Returns the report line.
- **Function `main()`**: No docstring

### `assess_vol_collapse_t153.py`
**Module Docstring:** scripts/assess_vol_collapse_t153.py
- **Function `portfolio_sweep()`**: No docstring
- **Function `per_name_sweep()`**: No docstring
- **Function `main()`**: No docstring

### `asymmetric_damping_t298.py`
**Module Docstring:** T-298 — asymmetric damping: damp re-entry (B=2/3), NEVER damp de-risking. Frozen; no sweep.
- **Function `spy_close()`**: No docstring
- **Function `macro()`**: No docstring
- **Function `asym()`**: FROZEN: de-risking always executes; re-entry only when target - held > band.
- **Function `arm()`**: No docstring
- **Function `stats()`**: No docstring
- **Function `paired()`**: No docstring
- **Function `first_below()`**: No docstring

### `asymmetric_exits_gauntlet_t269.py`
**Module Docstring:** scripts/asymmetric_exits_gauntlet_t269.py
- **Function `main()`**: No docstring

### `audit_feature_archive.py`
**Module Docstring:** 90-day archive enforcement for the Feature Foundry.
- **Class `AuditDecision`**: No docstring
- **Function `evaluate_card()`**: Decide whether `card` should be flagged review_pending.
- **Function `apply_decision()`**: Mutate the card in-place and write it back when the action is
- **Function `reset_pending()`**: Optional: clear all `review_pending` flags before re-running.
- **Function `run_audit()`**: Iterate over every card in `root`, evaluate, and (unless
- **Function `main()`**: No docstring

### `audit_per_edge_substrate.py`
**Module Docstring:** scripts/audit_per_edge_substrate.py
- **Function `main()`**: No docstring

### `b10_gold_leg.py`
**Module Docstring:** T-385 (B-10) — a permanent 10% gold leg: 90% equity / 10% gold, monthly rebalance, vs 1x SPY.
- **Class `B10Halt`**: A fail-closed guard fired. Never converted into a number.
- **Function `md5_file()`**: No docstring
- **Function `check_pins()`**: No docstring
- **Function `read_native()`**: No docstring
- **Function `assert_native_integrity()`**: G2 — on the NATIVE series, before any reindex/ffill.
- **Function `native_span()`**: Native prints covering [base, end]: the last print at/before base through end.
- **Function `max_native_gap()`**: No docstring
- **Function `assert_native_gaps()`**: G3 — a data outage hidden by a later ffill shows here as a long native gap.
- **Function `asof_staleness()`**: No docstring
- **Function `assert_staleness()`**: G4 — the price carried onto each equity date is at most `max_days` old.
- **Function `assert_end_within_native()`**: G5 — no window may end after a leg's last NATIVE print (T-311's loader ffills past it).
- **Function `assert_base_print()`**: G6 — each leg has a native print within `max_days` at/before the base close.
- **Function `rebal_returns()`**: Vectorized monthly-rebalanced constant-mix book (the T-311 `robo_returns` convention, no cash).
- **Function `t311_rebal()`**: The sensitivity arm, literally T-311's function (gold ER 0.40%); zero cash, no `_cash` weight.
- **Function `assert_parity()`**: G9 parity lock: own vectorized function at T-311's ER == t311.robo_returns to 1e-12.
- **Function `slice_legs()`**: No docstring
- **Function `paired_diff()`**: G7 — identical dates, finite.
- **Function `boot()`**: G8 then the project-standard block bootstrap of Σd.
- **Function `curve()`**: Equity curve INCLUDING the base value 1.0 (a first-day loss counts — §5).
- **Function `drawdown()`**: No docstring
- **Function `ann_ir()`**: No docstring
- **Function `window_arms()`**: No docstring
- **Function `run_window()`**: No docstring
- **Function `segment_mdd()`**: No docstring
- **Function `crisis_table()`**: No docstring
- **Function `decade_table()`**: No docstring
- **Function `w22()`**: No docstring
- **Function `gld_validation()`**: G11 — the local GLD file vs the substrate gold leg, 2020-04-09 → 2025-12-31.
- **Function `outcome()`**: No docstring
- **Function `labels()`**: No docstring
- **Function `load_all()`**: No docstring
- **Function `write_json()`**: No docstring
- **Function `smoke()`**: No docstring
- **Function `main()`**: No docstring

### `b5_levered_diversified.py`
**Module Docstring:** T-382 (B-5) — levered diversified book vs 1x SPY under honest Roth financing.
- **Class `B5Halt`**: A fail-closed halt in the measurement path. Never caught inside the harness.
- **Class `Boot`**: Caches block-start draws per (n, L) so every spread on a cell uses identical resamples.
  - `def __init__()`
  - `def sums()`
  - `def stat()`
- **Class `Substrate`**: T-306 legs on the equity calendar via T-311 load_substrate, with a REAL ffill guard.
  - `def __init__()`
  - `def ffill_runs()`
  - `def window()`
- **Function `md5_file()`**: No docstring
- **Function `write_json()`**: No docstring
- **Function `mm_from_discount()`**: T-bill discount yield (decimal) -> money-market (act/360) yield: 360d/(360-91d).
- **Function `daily_reset()`**: Brief formula, daily reset: R = L*u - (L-1)*f - ER/252.
- **Function `stacked_fund()`**: Stacked fund (NTSX/RSSB-type): equity E and Treasury overlay F drift between rebalances;
- **Function `drifting_portfolio_init()`**: Unlevered drifting portfolio starting at weights w0; after the close of each rebal day t the
- **Function `apply_cost()`**: No docstring
- **Function `arm_iv_monthly()`**: (1-w) NAV SPY sleeve (ER 0.09 %) + w NAV RSST-class sleeve (equity + 1.0 overlay at
- **Function `auto_block()`**: MetricsEngine.bootstrap_distribution's block_length=None rule, verbatim.
- **Function `mbb_starts()`**: Replays MetricsEngine.bootstrap_distribution's exact draws (A1.1-6).
- **Function `mbb_sums()`**: Sum of each moving-block resample (concatenation truncated to n), via prefix sums.
- **Function `ci_from_samples()`**: No docstring
- **Function `me_sum_stat()`**: MetricsEngine's own bootstrap on Σd (the project standard; quoted for H1).
- **Function `crossing()`**: First grid crossing of `stat` through 0 (linear interpolation). Monotone decreasing in s.
- **Function `binding_sentence()`**: Prereg §9 / R-12, three cases, exhaustive.
- **Function `cmd_fetch()`**: No docstring
- **Function `cmd_er_check()`**: Informational (R-5): UGL / UST expense ratios from yfinance fund data. Alters nothing.
- **Function `parse_h15_bill()`**: Dispatch: the full-release SDMX/ZIP (A2.1, the production path) or a DDP CSV package.
- **Function `parse_h15_sdmx_zip()`**: The full H.15 SDMX/ZIP -> the 3-month bill (decimal), by SERIES_NAME (A2.1 identity check).
- **Function `parse_h15_csv()`**: A DDP H.15 CSV package -> the 3-month bill (decimal, discount basis), by its Unique Identifier.
- **Function `parse_nyfed_sofr()`**: NY Fed Markets API search.csv -> SOFR (decimal) by Effective Date (amendment 2).
- **Function `guard_financing()`**: Amendment 2: each publisher series vs its on-disk FRED sibling (read-only). HALT-only.
- **Function `verify_snapshot()`**: No docstring
- **Function `load_yf()`**: No docstring
- **Function `financing_base()`**: Annual act/360 rate (decimal): the 3-month bill (H.15; = FRED DTB3) money-market-converted
- **Function `financing_arrays()`**: For return dates[1:]: r_{t-1} (last base rate on or before dates[t-1]) and Δcal_t.
- **Function `fin_gap_check()`**: No docstring
- **Function `load_aqr()`**: No docstring
- **Function `fin()`**: No docstring
- **Function `cash_acc()`**: No docstring
- **Function `quarter_end_flags()`**: No docstring
- **Function `month_end_flags()`**: No docstring
- **Function `rp_weights()`**: Inverse-vol weights at every date (used only at month-ends): 252-day trailing std of daily log
- **Function `arm_returns()`**: No docstring
- **Function `log_diff()`**: No docstring
- **Function `wealth_stats()`**: No docstring
- **Function `sortino_ci()`**: No docstring
- **Function `ir_of()`**: No docstring
- **Function `honest_n()`**: No docstring
- **Function `mbl_line()`**: No docstring
- **Function `to_monthly()`**: No docstring
- **Function `monthly_inputs()`**: No docstring
- **Function `validate_daily()`**: No docstring
- **Function `cmd_validate()`**: No docstring
- **Function `load_validation()`**: No docstring
- **Function `cmd_smoke()`**: No docstring
- **Function `rho_years()`**: No docstring
- **Function `cell_daily()`**: No docstring
- **Function `curve_daily()`**: No docstring
- **Function `subsample()`**: No docstring
- **Function `arithmetic()`**: No docstring
- **Function `cmd_run()`**: No docstring
- **Function `main()`**: No docstring

### `backfill_decision_diary.py`
**Module Docstring:** One-shot backfill of decision diary with this week's load-bearing decisions.
- **Function `main()`**: No docstring

### `backfill_run_registry_t336.py`
**Module Docstring:** T-336 Part 1(a) — refresh the run registry that feeds compute_n_effective.
- **Function `parse_ledger()`**: -> (rows, total_increment, zero_rows). One entry per task row that records N.
- **Function `ensure_source_column()`**: No docstring
- **Function `backfill()`**: No docstring
- **Function `main()`**: No docstring

### `backfill_t052_macro_data.py`
**Module Docstring:** T-2026-05-12-052 macro/ETF data backfill.
- **Function `fetch_anfci()`**: No docstring
- **Function `fetch_etf()`**: No docstring

### `backtest_transition_warning.py`
**Module Docstring:** scripts/backtest_transition_warning.py
- **Function `build_extended_panel()`**: Build an extended daily feature panel covering `start` → `end`.
- **Function `detect_real_transitions()`**: Identify durable argmax-state transitions in a posterior sequence.
- **Function `evaluate_anchor_events()`**: For each anchor event, find lead time of the first warning fire.
- **Function `main()`**: No docstring

### `barbell_gauntlet_t251.py`
**Module Docstring:** T-251 barbell gauntlet — inverse-vol SAFE CORE + convex trend SATELLITE vs both robos.
- **Function `load_close()`**: No docstring
- **Function `net_asset_rets()`**: Per-asset daily returns net of expense ratio.
- **Function `robo()`**: No docstring
- **Function `satellite_with_cost()`**: Trend overlay sleeve net of turnover trading cost (the active leg).
- **Function `maxdd()`**: No docstring
- **Function `cagr()`**: No docstring
- **Function `metric_ci()`**: No docstring
- **Function `updown()`**: No docstring
- **Function `main()`**: No docstring

### `breadth_tilt_t273.py`
**Module Docstring:** T-273 — market-breadth sizing tilt on the SPY leg of the multi-speed ensemble sleeve (fair T-255 harness).
- **Function `spy_close()`**: No docstring
- **Function `cser()`**: No docstring
- **Function `macro()`**: No docstring
- **Function `cash_on()`**: No docstring
- **Function `build_breadth()`**: No docstring
- **Function `sleeve_tilted()`**: No docstring
- **Function `stats()`**: No docstring
- **Function `ddwin()`**: No docstring
- **Function `cagrwin()`**: No docstring
- **Function `paired()`**: No docstring

### `btc_arm_t272.py`
**Module Docstring:** T-272 — the BTC 4th-asset ARM (completeness-critic hole #8; the last uncovered asset).
- **Function `spy_close()`**: No docstring
- **Function `cser()`**: No docstring
- **Function `btc_close()`**: No docstring
- **Function `dgs3_cash()`**: No docstring
- **Function `multi_expo()`**: No docstring
- **Function `sleeve()`**: weighted multi-speed long/flat sleeve; flat earns cash; ER when exposed; txn on Δexpo.
- **Function `stats()`**: No docstring
- **Function `ddwin()`**: No docstring
- **Function `paired()`**: No docstring
- **Function `main()`**: No docstring

### `build_13f_panel_t145.py`
**Module Docstring:** scripts/build_13f_panel_t145.py
- **Function `zip_urls()`**: No docstring
- **Function `cusip_lookup()`**: No docstring
- **Function `process_quarter()`**: No docstring
- **Function `main()`**: No docstring

### `build_fair_inputs_t255.py`
**Module Docstring:** T-2026-07-02-255: build the T-236 gauntlet inputs as COMMITTED, reproducible artifacts
- **Function `build_bond_synth()`**: No docstring
- **Function `build_gold()`**: No docstring

### `build_market_cap_tiers_t210.py`
**Module Docstring:** T-2026-06-18-210 — build the market-cap snapshot join for the realistic-retail
- **Function `main()`**: No docstring

### `build_membership_panel_t136.py`
**Module Docstring:** scripts/build_membership_panel_t136.py
- **Function `build_intervals()`**: No docstring
- **Function `internal_consistency_check()`**: Cross-check the intervals against the repo's own date-stamped
- **Function `wikipedia_cross_check()`**: Second source: Wikipedia current constituents vs the panel TODAY.
- **Function `main()`**: No docstring

### `build_multidecade_substrate_t306.py`
**Module Docstring:** T-2026-07-10-306 D-A — the multi-decade substrate (2-asset equity+bond core).
- **Function `fred_dgs10()`**: No docstring
- **Function `ff_factors_daily()`**: Fama-French 3-factor daily (Mkt-RF, RF), 1926+. Daily % returns.
- **Function `spy_tr_ret()`**: No docstring
- **Function `agg_tr_ret()`**: No docstring
- **Function `lbma_gold()`**: LBMA daily gold AM fix, USD (v[0]), 1968+. Off-FRED, free, refreshable.
- **Function `gold_gcf()`**: No docstring
- **Function `build_bond()`**: No docstring
- **Function `build_equity()`**: Spliced daily equity TR RETURN then a TR index. FF broad-market before the
- **Function `build_gold()`**: Spliced daily gold TR return + index. LBMA fix before the gcf splice date,
- **Function `main()`**: No docstring

### `build_news_panel_t289.py`
**Module Docstring:** T-289b — resumable PIT news-panel backfill. Writes data/intel/news_panel/news_YYYYMM.parquet per month,
- **Function `full_universe()`**: No docstring
- **Function `months()`**: No docstring
- **Function `run_month()`**: No docstring

### `build_ohlc_features_t150.py`
**Module Docstring:** scripts/build_ohlc_features_t150.py
- **Function `load_ohlc_features()`**: Loader for the Part-A feature panel (long format).
- **Function `main()`**: No docstring

### `build_pit_cap_history_t219.py`
**Module Docstring:** T-2026-06-18-219 — cap-AT-DELISTING for the delisted PIT cohort, in two EXPLICIT modes.
- **Class `CacheEndUnresolved`**: The price cache has no established end (no files, or no last-bar date shared by
- **Function `cap_at_delist()`**: THE T-219 ARITHMETIC, UNCHANGED from the June live-fetch main(): align shares to price
- **Function `tier_entry()`**: No docstring
- **Function `fetch_shares_snapshot()`**: ONE `get_shares_full(start=...)` per name. Returns the LONG frame (ticker, date, shares; the
- **Function `snapshot_meta_path()`**: `<same stem>.meta.json` beside the parquet.
- **Function `write_snapshot()`**: No docstring
- **Function `load_snapshot()`**: No docstring
- **Function `last_bar_date()`**: The date on the file's last line — the cache's last bar for the name — read from the file's
- **Function `price_cache_ends()`**: ticker → last bar for EVERY `data/processed/*_1d.csv` (the same glob as `_names_with_price`).
- **Function `cache_end_from()`**: `cache_end` = the last-bar date shared by the MAJORITY of the price files — the bulk refresh's
- **Function `delisted_by_cache()`**: Rule (1): the name's last bar is STRICTLY earlier than `cache_end` less the tolerance in
- **Function `may_overwrite()`**: Rule (2): this script may write over an ABSENT entry, its OWN (`source == "delist_shares"`),
- **Function `recompute_from_snapshot()`**: A snapshot name with a price file that passes the SELECTION RULE (module docstring: (2) the
- **Function `default_scratch_out()`**: Where `--from-snapshot` writes when `--out` is absent: the system temp dir, never data/.
- **Function `main()`**: No docstring

### `build_rate_path_history_t295.py`
**Module Docstring:** scripts/build_rate_path_history_t295.py
- **Function `build_frontcont_path()`**: ZQ=F front-continuous → implied_effr = 100 − price. Validated vs FRED
- **Function `build_meeting_probs()`**: FedWatch TWO-OUTCOME implied 25bp-move prob per FOMC meeting, computed
- **Function `ingest_minneapolis()`**: Minneapolis Fed Market-Based Probabilities (option-implied MPDs). The
- **Function `ingest_atlanta()`**: Atlanta Fed Market Probability Tracker — BEST-EFFORT (the task: if the
- **Function `main()`**: No docstring

### `build_signal_panel_b1.py`
**Module Docstring:** scripts/build_signal_panel_b1.py — B-1 month-end signal panel + census.
- **Function `env_pin_violations()`**: No docstring
- **Function `disk_free_gb()`**: No docstring
- **Function `assert_disk_floor()`**: No docstring
- **Function `provenance()`**: Resolved file of each module that does real work. All must sit under ROOT — a run
- **Function `provenance_violations()`**: No docstring
- **Function `month_ends()`**: The LAST trading day of each calendar month in [start, end] (YYYY-MM).
- **Function `load_ohlcv()`**: No docstring
- **Function `pit_slice()`**: THE point-in-time boundary — the ONLY way any signal sees prices. Rows strictly
- **Function `forward_return()`**: Close(next month-end) / Close(month-end) - 1. If the series ends inside the next
- **Function `foundry_values()`**: No docstring
- **Function `make_edges()`**: No docstring
- **Function `edge_values()`**: No docstring
- **Function `month_usable()`**: None, NaN and a constant (incl. the foundry's 0.0 fallback) are all 'missing'.
- **Function `modal_share()`**: No docstring
- **Function `build_census()`**: No docstring
- **Function `orientation_check()`**: Pooled Spearman of an edge's native score vs its foundry reference, over every
- **Function `input_manifest()`**: No docstring
- **Function `canonical_md5()`**: Identity of CONTENT, not of parquet bytes (writer metadata is not the measurement).
- **Function `main()`**: No docstring

### `c1_concentration_gauntlet_t241.py`
**Module Docstring:** T-241 C1 concentration gauntlet — base vs C1 vs robos on a cached-equity window.
- **Function `load_close()`**: No docstring
- **Function `etf_rets()`**: No docstring
- **Function `robo_returns()`**: No docstring
- **Function `equity_returns()`**: No docstring
- **Function `maxdd()`**: No docstring
- **Function `cagr()`**: No docstring
- **Function `sortino_ci()`**: No docstring
- **Function `updown()`**: No docstring
- **Function `mskew()`**: No docstring
- **Function `main()`**: No docstring

### `calendar_flow_probe_t250.py`
**Module Docstring:** T-250 calendar/flow probe: FOMC even-week + turn-of-month on SPY. Pre-registered, no sweep.
- **Function `even_week()`**: No docstring
- **Function `measure()`**: No docstring
- **Function `tilt()`**: No docstring

### `calibrate_divergence_monitors_t152.py`
**Module Docstring:** T-152 calibration — false-alarm grid + injected-divergence power.
- **Function `main()`**: No docstring

### `capital_tier_gauntlet_t278.py`
**Module Docstring:** scripts/capital_tier_gauntlet_t278.py
- **Function `main()`**: No docstring

### `carry_sleeve_gauntlet_t247.py`
**Module Docstring:** scripts/carry_sleeve_gauntlet_t247.py
- **Function `macro_series()`**: No docstring
- **Function `etf_close()`**: No docstring
- **Function `maxdd()`**: No docstring
- **Function `cagr()`**: No docstring
- **Function `sortino_ci()`**: No docstring
- **Function `sharpe_ci()`**: No docstring
- **Function `updown()`**: No docstring
- **Function `crisis_dd()`**: No docstring
- **Function `beta_or_edge()`**: PRIME KILL-TEST: regress the sleeve on FF5+Mom + a bond-DURATION factor.
- **Function `report()`**: No docstring
- **Function `main()`**: No docstring

### `cef_data_probe_t264.py`
**Module Docstring:** T-264 CEF-discount data-feasibility probe (reproduces the audit's load-bearing checks).
- **Function `main()`**: No docstring

### `cef_lowerbound_probe_t267.py`
**Module Docstring:** T-267 — CEF discount-capture SURVIVOR-ONLY LOWER-BOUND probe (pre-registered, N_trials+=1).
- **Function `tr_close()`**: No docstring
- **Function `dgs3_cash()`**: No docstring
- **Function `build_panel()`**: price(raw), tr(adj close), nav per CEF → cached. discount = raw price / nav - 1.
- **Function `maxdd()`**: No docstring
- **Function `cagr()`**: No docstring
- **Function `sortino_ci()`**: No docstring
- **Function `paired_dci()`**: No docstring
- **Function `newey_west_t()`**: No docstring
- **Function `monthly()`**: No docstring
- **Function `main()`**: No docstring

### `cef_wide_lagged_probe_t379.py`
**Module Docstring:** T-379 — CEF discount reversion, WIDE survivor universe, one-day execution skip.
- **Function `tr_close()`**: No docstring
- **Function `build_panel()`**: Daily raw Close, Adj Close, Volume and NAV per fund → cached parquet (columns: field|ticker).
- **Function `field()`**: No docstring
- **Function `newey_west_t()`**: T-267's estimator, unchanged.
- **Function `signal_days()`**: No docstring
- **Function `run_arm()`**: No docstring
- **Function `boot_ci_low()`**: No docstring
- **Function `ratio_ci()`**: No docstring
- **Function `report()`**: No docstring
- **Function `main()`**: No docstring

### `census_fail_closed_reversion_proof.py`
**Module Docstring:** Census fail-closed unit — proof by reversion: revert ONE fix, run ONLY its locks, require FAIL.

### `check_marks_in_day_range.py`
**Module Docstring:** Second-source check for recovered live-book marks: every price must sit inside that
- **Class `FetchFailed`**: The second source could not be fetched; nothing usable was written.
- **Function `read_bars()`**: No docstring
- **Function `parse_splits()`**: No docstring
- **Function `check()`**: One row per (day, symbol) on/after ``since``; ``ok`` False when the price is
- **Function `fetch()`**: yfinance daily bars, split-adjusted (auto_adjust=False), into a NEW directory.
- **Function `main()`**: No docstring

### `ci_coverage_audit_t257.py`
**Module Docstring:** scripts/ci_coverage_audit_t257.py
- **Function `simulate_garch_t()`**: GARCH(1,1) with standardized Student-t innovations.
- **Function `main()`**: No docstring

### `closure_manifest_t339.py`
**Module Docstring:** T-339 — the CLOSURE MANIFEST: make closure-grade artifacts un-deletable.
- **Function `parse_ledger()`**: No docstring
- **Function `resolve_receipts()`**: Locate the receipt set for one closure. Presence is checked, never assumed.
- **Function `build_manifest()`**: No docstring
- **Function `archive()`**: Push each surviving receipt set to closures/<TASK>/ — immutable, task-keyed.
- **Function `verify()`**: INTEGRATION BAR: restore one receipt set from S3 and prove it reads back.
- **Function `main()`**: No docstring

### `cloud_pipeline_smoke.py`
**Module Docstring:** scripts/cloud_pipeline_smoke.py — MANDATORY both-paths pre-flight before any
- **Class `SmokeCell`**: No docstring
  - `def cell_id()`
  - `def submit()`
- **Function `aws()`**: No docstring
- **Function `build_cells()`**: No docstring
- **Function `poll()`**: No docstring
- **Function `check_uploads()`**: No docstring
- **Function `main()`**: No docstring

### `cointegration_pair_screen.py`
**Module Docstring:** scripts/cointegration_pair_screen.py
- **Function `load_close_series()`**: Load adjusted closes from data/processed/<ticker>_1d.csv as a
- **Function `aligned_log_prices()`**: Restrict both series to [start, end], align on common dates,
- **Function `estimate_beta_ols()`**: OLS: log_y = α + β·log_x + ε. Returns (alpha, beta) via
- **Function `half_life_ar1()`**: Estimate half-life of mean reversion via AR(1) on Δspread vs
- **Function `beta_stability()`**: Compute β per yearly subsample. Returns (per_year_betas, instability_pct)
- **Function `screen_pair()`**: Run the full screen on one pair. Returns a dict with diagnostics
- **Function `main()`**: No docstring

### `cointegration_pair_screen_t031.py`
**Module Docstring:** scripts/cointegration_pair_screen_t031.py
- **Function `main()`**: No docstring

### `compose_voltarget_t262.py`
**Module Docstring:** scripts/compose_voltarget_t262.py
- **Function `sleeve_fair()`**: D's fair sleeve; when voltarget=True, the SPY leg's long exposure is
- **Function `main()`**: No docstring

### `conditional_voltarget_gauntlet_t252.py`
**Module Docstring:** scripts/conditional_voltarget_gauntlet_t252.py
- **Function `main()`**: No docstring

### `contribution_rule_t299.py`
**Module Docstring:** T-2026-07-09-299 — the contribution-vs-gate rule (FROZEN pre-reg run).
- **Function `arm()`**: Net daily return of holding exposure e (verbatim T-298). At e=0 -> RF.
- **Function `accumulate_rule_a()`**: No docstring
- **Function `run_config()`**: No docstring
- **Function `main()`**: No docstring

### `corporate_action_ack.py`
**Module Docstring:** Acknowledge a corporate-action FREEZE in a local copy of the price-basis marks file.
- **Function `describe()`**: The freeze an operator is about to acknowledge, in full.
- **Function `ack()`**: Stamp the acknowledgement; return the line that was journaled. Raises
- **Function `reset_unreadable()`**: The operator's answer to a marks file that EXISTS but cannot be parsed.
- **Function `main()`**: No docstring

### `crisis_replay_t118b.py`
**Module Docstring:** T-143 — Crisis-replay harness implementing the LOCKED T-118b
- **Class `Episode`**: No docstring
- **Class `EpisodeResult`**: No docstring
- **Class `Criterion`**: No docstring
- **Class `CrisisReplayResult`**: No docstring
  - `def verdict_line()`
- **Function `derive_episodes_mechanical()`**: Mechanically derive ≥threshold peak-to-trough drawdown episodes.
- **Function `pin_locked_episodes()`**: Pin the LOCKED episode set's exact trading dates from the TR
- **Function `check_mechanical_derivation()`**: The honest-derivation check the T-143 brief requires: does the
- **Function `evaluate_crisis_replay()`**: Run the locked T-118b evaluation on one config's artifact pair.
- **Function `format_report()`**: No docstring
- **Function `main()`**: No docstring

### `cutover_step1_pass.py`
**Module Docstring:** Cutover step 1 (the user's OPTION (a) ruling, 2026-10-22): drive the total-return writer over a
- **Class `_Tee`**: No docstring
  - `def __init__()`
  - `def write()`
  - `def flush()`
- **Function `assert_is_a_copy()`**: Refuse anything that is, or could be, the canonical cache.
- **Function `cmd_fresh_copy()`**: No docstring
- **Function `capture_provider_output()`**: Everything the provider prints or logs during one file, UNFILTERED, under the file's name.
- **Function `cmd_pass()`**: No docstring
- **Function `yf_cache_manifest()`**: `<sha256>  <relative path>` for EVERY regular file under the reference cache, sorted — the
- **Function `verify_yf_manifest()`**: The cache's manifest must EQUAL the pinned one, line for line — or REFUSE (SystemExit) with
- **Function `yf_fetch_state()`**: The reference cache's own fetch log, last row per ticker. The log is what makes an ABSENT
- **Function `reference_for()`**: (px, divs, status) for one name from the cached reference — refusing a name the fetch log
- **Function `cmd_era_tr()`**: Rewrite every merged file's PRE-seam span in the copy from the drip to era_tr — offline,
- **Function `cmd_guard()`**: No docstring
- **Function `cmd_label()`**: No docstring
- **Function `cmd_stage()`**: A root whose data/processed IS the copy and whose other substrate dirs are the main tree's,
- **Function `main()`**: No docstring

### `dbmf_kmlm_phase0_t110.py`
**Module Docstring:** T-110 Phase 0 — DBMF + KMLM managed-futures ETFs diagnostic.
- **Function `load_stooq_etf()`**: No docstring
- **Function `daily_returns()`**: No docstring
- **Function `sharpe_ratio()`**: No docstring
- **Function `sortino_ratio()`**: No docstring
- **Function `max_drawdown()`**: No docstring
- **Function `politis_white_block()`**: No docstring
- **Function `block_bootstrap_ci()`**: No docstring
- **Function `analyze()`**: No docstring
- **Function `verdict_for()`**: Map ETF result to PROCEED-INTEGRATE / MIXED / DEAD.
- **Function `main()`**: No docstring

### `deep_reverify_sleeve_t311.py`
**Module Docstring:** T-2026-07-27-311 — DEEP re-verify the trend sleeve on the T-306 multi-decade substrate.
- **Function `load_substrate()`**: TR index per leg + the daily cash rate, aligned onto the EQUITY calendar
- **Function `ensemble_pos()`**: Mean of binary long/flat signals across the FROZEN speeds, lagged 1 day
- **Function `sleeve_returns()`**: EW long/flat sleeve; flat leg earns the short rate; ER when long; txn on flips.
- **Function `robo_returns()`**: Monthly-rebal; legs net of ER; _cash earns cash_rate; 1.5bps rebal cost.
- **Function `buyhold_equity()`**: No docstring
- **Function `maxdd()`**: No docstring
- **Function `cagr()`**: No docstring
- **Function `sortino()`**: No docstring
- **Function `sharpe()`**: No docstring
- **Function `ci_low_sortino()`**: No docstring
- **Function `paired()`**: Paired block-bootstrap of sleeve − baseline: ΔSortino, Δwealth, ΔMaxDD.
- **Function `run()`**: No docstring
- **Function `main()`**: No docstring

### `deep_reverify_speeds_t260.py`
**Module Docstring:** T-260-deep — DEEP re-verify of the multi-speed ensemble selection (T-306 substrate).
- **Function `sleeve()`**: EW long/flat sleeve at the given speed set — T-255 fair conventions.
- **Function `run()`**: No docstring
- **Function `main()`**: No docstring

### `defensive_tilt_screens_t205.py`
**Module Docstring:** T-205 standalone validation harness for the defensive-tilt signals.
- **Function `main()`**: No docstring

### `demo_after_tax_t141.py`
**Module Docstring:** T-141 demonstration — pre-tax vs after-tax (taxable-IL) on a real book.
- **Function `main()`**: No docstring

### `demo_auction_execution_t146.py`
**Module Docstring:** T-146 demonstration — what auction execution is WORTH at our turnover.
- **Function `main()`**: No docstring

### `demo_dynamic_optimization_t139.py`
**Module Docstring:** T-139 payoff demonstration — frozen-fixture comparison, NOT a backtest.
- **Function `build_fixture()`**: No docstring
- **Function `annualized_te()`**: No docstring
- **Function `main()`**: No docstring

### `demo_position_buffering_t148.py`
**Module Docstring:** T-148 demonstration — what buffering is worth, COUPLED through costs
- **Function `main()`**: No docstring

### `demo_safef_car25_t151.py`
**Module Docstring:** T-151 demonstration — safe-f / CAR25 on a real book, per account.
- **Function `main()`**: No docstring

### `derive_live_book_closes.py`
**Module Docstring:** Recover the prices a live_book/v1 file was marked at, from the file's OWN record.
- **Class `DeriveRefused`**: The prices cannot be PROVEN from the record, so nothing is written.
- **Class `_Path`**: No docstring
- **Function `solve_symbol()`**: Solve ``sym``'s price on every clean day (see the module doc, steps 1-3).
- **Function `replay_check()`**: Replay a book copy from inception at ``prices``; every recorded nav and the
- **Function `derive()`**: Pure: (book state, spec, [(other state, other spec)], [(label, other closes)])
- **Function `agree()`**: Every (day, symbol) this derivation and ``other`` both price must be EQUAL —
- **Function `main()`**: No docstring

### `diff_live_paper_infra.py`
**Module Docstring:** Diff the CHECKED-IN paper-fleet templates against the LIVE AWS resources.
- **Function `aws()`**: No docstring
- **Function `check_job_role()`**: No docstring
- **Function `check_exec_role()`**: The exec-role policy is legitimately a SUPERSET of what any one script
- **Function `binding()`**: `<secret NAME>:<json key>:<stage>:<version>` — the valueFrom with the ARN prefix
- **Function `template_secrets()`**: The `secrets` block the checked-in template renders for account ``key``, and any
- **Function `live_scheduled_jobdef()`**: The LIVE revision that actually FIRES for ``key`` — the schedule's pinned target
- **Function `compare_secrets()`**: (what, detail) findings for one account. Both directions, plus double entries.
- **Function `check_jobdef_secrets()`**: Every ACTIVE account's firing revision binds exactly the secrets its template
- **Function `check_schedules()`**: No docstring
- **Function `check_scheduler_submit_policy()`**: Every EXISTING schedule's target jobdef must be covered by the scheduler
- **Function `check_alarm_suppression()`**: T-327 ruling (2026-08-28): a disabled alarm must SAY WHY. Dormant accounts'
- **Function `main()`**: No docstring

### `director_pass.py`
**Module Docstring:** The scheduled director pass — Phase-6 rung 0, second half.
- **Class `MergeCandidate`**: No docstring
  - `def ident()`
- **Function `collect_merge_candidates()`**: Branches that are ahead of origin/main — the machine-checkable fact.
- **Function `prepare_merge_approvals()`**: Raise one approval per merge candidate. NEVER merges; never re-asks.
- **Function `withdraw_stale()`**: Withdraw open merge approvals whose branch is no longer ahead of origin/main.
- **Function `dispatch_allowed()`**: A finding that persists must not be re-dispatched every night — that is how
- **Function `append_ledger()`**: Append one pass row.
- **Function `write_report()`**: No docstring
- **Function `main()`**: No docstring

### `discovery_diag_analytics.py`
**Module Docstring:** scripts/discovery_diag_analytics.py
- **Function `load_jsonl()`**: No docstring
- **Function `first_failed_histogram()`**: Count of candidates by first_failed_gate label.
- **Function `per_gate_pass_rate()`**: For each gate, count (n_evaluated, n_passed). A gate is
- **Function `wall_time_stats()`**: Per-candidate wall-time distribution.
- **Function `candidate_origin_distribution()`**: Distribution of candidate archetypes — informs GA vocabulary diagnostic.
- **Function `gene_type_distribution()`**: What gene primitives is the GA composing candidates from?
- **Function `bootstrap_survival_ci()`**: Bootstrap 95% CI on the binary survive-the-gauntlet rate.
- **Function `summarize()`**: No docstring
- **Function `main()`**: No docstring

### `discovery_generate_candidates.py`
**Module Docstring:** Generate Discovery candidates only (no validation) and save them.
- **Function `main()`**: No docstring

### `dividend_reconcile_t287.py`
**Module Docstring:** scripts/dividend_reconcile_t287.py
- **Function `robo_clean()`**: 60/40-style robo, NO dividend double-count — processed SPY is already TR.
- **Function `main()`**: No docstring

### `dividend_strip_audit_t337.py`
**Module Docstring:** T-337 — the dividend-strip audit (FROZEN pre-reg; N_trials += 1).
- **Function `load_trades()`**: Arm-1 trades from the run_ids the decomposition itself uses (same substrate).
- **Function `tr_residual_rates()`**: Per-ticker annualized panel-vs-TR residual + the COVERAGE CENSUS (Ruling 1).
- **Function `main()`**: No docstring

### `doc_lint.py`
**Module Docstring:** doc_lint — anti-rot guard for the documentation system.
- **Class `CheckResult`**: No docstring
- **Class `_HighRow`**: No docstring
- **Function `check_memory_size()`**: No docstring
- **Function `check_current_state_freshness()`**: No docstring
- **Function `check_memory_supersession_markers()`**: No docstring
- **Function `check_memory_audit_doc_refs()`**: No docstring
- **Function `check_memory_entries_have_dates()`**: No docstring
- **Function `check_task_ledger_columns()`**: No docstring
- **Function `check_scripts_in_execution_manual()`**: No docstring
- **Function `check_no_numbered_nonneg_refs()`**: No docstring
- **Function `check_closure_receipts()`**: T-339: a MEASURED closure must have a locatable receipt set.
- **Function `check_high_row_anchors()`**: Every `- Anchor:` on an open HIGH row still matches its cited line.
- **Function `main()`**: No docstring

### `drip_fix_candidate_t384.py`
**Module Docstring:** T-384 — candidate fix ("option (a′)") for the era-wrong pre-seam drip in the price cache.
- **Function `assert_outside_canon()`**: Refuse any output directory inside the repository's data tree or the canonical cache.
- **Function `load_meta()`**: No docstring
- **Function `preseam_universe()`**: Every merged ('both') file that carries pre-seam (Stooq) bars.
- **Function `raw_stooq_index()`**: No docstring
- **Function `read_cache_text()`**: The cached CSV as (header, data lines) — text, so post-seam rows can be copied verbatim.
- **Function `read_cache_frame()`**: No docstring
- **Function `read_t265()`**: No docstring
- **Function `fetch_dividends()`**: yfinance dividend history (split-adjusted per-share cash, by ex-date). Returns (series,
- **Function `cmd_fetch()`**: No docstring
- **Function `approx_log_factor()`**: v1–v3 ONLY — v4's `build_file` never calls this (independent review, MAJOR-1, 2026-11-11: with
- **Function `xs_median_yield()`**: Median annual dividend log-yield across reference-backed names (non-payers count as 0).
- **Function `write_pair()`**: csv (the text, verbatim) + parquet (parsed from that text), mirroring the cache layout —
- **Function `cmd_build()`**: No docstring
- **Function `cmd_manifest()`**: No docstring
- **Function `yearly_periods()`**: Calendar-year log returns of a and b on their common dates: from the last common date of
- **Function `check_post_seam_bytes()`**: Test (iv) on text. Returns the list of violations (empty = pass).
- **Function `year_diagnostics()`**: Per calendar year, from the labelled ex-dates: the witnesses the §1.2 cause classes read.
- **Function `classify_failure()`**: The §1.2 cause classes, in order. A class EXPLAINS a failure; it never excuses one.
- **Function `cmd_accept()`**: No docstring
- **Function `run_acceptance()`**: The pre-declared §1 test on the candidate under `out` (records, labels) — or, for T-390, on a candidate
- **Function `summarize_acceptance()`**: No docstring
- **Function `main()`**: No docstring

### `edge_compression_t117.py`
**Module Docstring:** scripts/edge_compression_t117.py
- **Function `build_panel()`**: Per-edge daily-return panel stitched across the yearly runs.
- **Function `factor_residual_stream()`**: Date-indexed FF5+Mom residual (idiosyncratic) return stream.
- **Function `factor_information_ratio()`**: Annualized factor-adjusted (cost-adjusted, since PnL is net) IR =
- **Function `cluster_residuals()`**: Hierarchical clustering on residual-return correlation distance.
- **Function `combined_stream()`**: Equal- or custom-weighted sum of per-edge daily return streams.
- **Function `joint_alpha()`**: HAC FF5+Mom alpha t-stat with residual moving-block bootstrap CI
- **Function `sharpe_with_ci()`**: Block-bootstrap Sharpe CI of a combined attribution stream.
- **Function `main()`**: No docstring

### `era_tr_tier1_measure_t394.py`
**Module Docstring:** T-394 — export the pinned Tier-1 corrections table, and measure the wired writer path against T-390's render.
- **Class `Tier1InMemory`**: No docstring
  - `def __init__()`
  - `def build_all()`
  - `def candidate()`
  - `def labels_for()`
  - `def changes_for()`
- **Function `check_disk()`**: No docstring
- **Function `out_dir()`**: No docstring
- **Function `cmd_export_table()`**: No docstring
- **Function `cmd_run()`**: No docstring
- **Function `cmd_manifest()`**: No docstring
- **Function `main()`**: No docstring

### `era_tr_v5_delta_t393.py`
**Module Docstring:** T-393 — measure the era_tr DISTRIBUTION GUARD against (a′) v4 without writing a full candidate (disk).
- **Class `V5InMemory`**: Every file rebuilt through the guarded era_tr; only the texts that differ from v4 are kept.
  - `def __init__()`
  - `def build_all()`
  - `def candidate()`
  - `def labels_for()`
- **Function `check_disk()`**: No docstring
- **Function `out_dir()`**: No docstring
- **Function `v4_state()`**: No docstring
- **Function `v4_missed()`**: No docstring
- **Function `cmd_run()`**: No docstring
- **Function `summary_vs_v4()`**: No docstring
- **Function `cmd_manifest()`**: No docstring
- **Function `main()`**: No docstring

### `event_desk_options_overlap_t440.py`
**Module Docstring:** T-440: how many event-desk calls have an option-implied move to compare with, and how long
- **Class `CountHalt`**: An input is missing, empty or not what this count describes.
- **Function `load_calls()`**: No docstring
- **Function `option_captures()`**: One row per (session, symbol): does the end-of-day capture hold a usable straddle?
- **Function `filing_times()`**: Accession -> when EDGAR accepted the filing, in New York time (the panel stores UTC).
- **Function `last_session_before()`**: The newest captured session whose close came before the filing was accepted.
- **Function `overlap()`**: No docstring
- **Function `yearly_rate()`**: How many filings a year the desk would read on these names, from the research panel.
- **Function `moves_needed_to_add()`**: Distinct moves to show a partial rank correlation this large (the desk's score against the
- **Function `moves_needed_to_beat()`**: Distinct moves to show the desk's rank correlation exceeds the implied move's (Steiger's
- **Function `power_table()`**: No docstring
- **Function `size_lean()`**: Does `materiality` lean toward bigger companies WITHIN an event type? Descriptive: ranks of
- **Function `main()`**: No docstring

### `event_interaction_t291.py`
**Module Docstring:** T-291 Deliverable 2 — even_week x is_fomc_week interaction (frozen pre-reg, N_trials+=1).
- **Function `spy_returns()`**: No docstring
- **Function `even_week()`**: No docstring
- **Function `is_fomc_week()`**: dt is in the same ISO calendar week as an FOMC decision (cycle week 0).
- **Function `block_ci()`**: 95% CI of (mean(a) - mean(b)) via independent block bootstrap of each group.
- **Function `run()`**: No docstring
- **Function `main()`**: No docstring

### `evenweek_sleeve_t268.py`
**Module Docstring:** T-268 — FOMC even-week tilt on the SPY leg of the multi-speed ensemble sleeve (fair T-255 harness).
- **Function `spy_close()`**: No docstring
- **Function `cser()`**: No docstring
- **Function `macro()`**: No docstring
- **Function `cash_on()`**: No docstring
- **Function `even_week()`**: No docstring
- **Function `sleeve_tilted()`**: No docstring
- **Function `stats()`**: No docstring
- **Function `ddwin()`**: No docstring
- **Function `cagrwin()`**: No docstring
- **Function `paired()`**: No docstring

### `excess_of_cash_attribution_t333.py`
**Module Docstring:** T-333 — the EXCESS-OF-CASH attribution: is the sleeve's regime dependency an identity?
- **Function `block_ci()`**: Stationary block-bootstrap CI (the [NN-SHARPE-CI] standard).
- **Function `ann()`**: No docstring
- **Function `main()`**: No docstring

### `factor_decomp_book_t206.py`
**Module Docstring:** T-206 Task 1 diagnostic — book-level factor decomposition (HAC).
- **Function `main()`**: No docstring

### `factor_decomp_substrate_honest.py`
**Module Docstring:** scripts/factor_decomp_substrate_honest.py
- **Function `newey_west_lag()`**: Politis-style automatic lag: floor(4 * (T/100)^(2/9)).
- **Function `newey_west_cov()`**: Hand-rolled Newey-West (Bartlett-kernel) HAC covariance.
- **Function `load_arm1_attribution()`**: Build per-edge daily-PnL-as-return series from the 5 Arm 1 yearly runs.
- **Function `regress_with_hac()`**: OLS with Newey-West HAC SE; returns alpha + t-stats + betas + R².
- **Function `verdict_bucket()`**: Apply the spec's verdict framing to volume_anomaly_v1's result.
- **Function `render_markdown()`**: No docstring
- **Function `build()`**: No docstring
- **Function `main()`**: No docstring

### `factor_decomposition_baseline.py`
**Module Docstring:** scripts/factor_decomposition_baseline.py
- **Function `find_latest_trade_log()`**: No docstring
- **Function `edge_daily_returns()`**: Group trades by edge_id and compute a daily return stream per edge.
- **Function `regress_edge_on_factors()`**: OLS: edge_excess_return ~ alpha + sum(beta_i * factor_i).
- **Function `write_report()`**: No docstring
- **Function `main()`**: No docstring

### `factor_momentum_t254.py`
**Module Docstring:** T-254 factor momentum (Ehsani-Linnainmaa): do factors' own returns predict their next? Pre-registered.
- **Function `parse_ff()`**: Ken French daily CSV: skip metadata, read the YYYYMMDD data block.
- **Function `stats()`**: No docstring
- **Function `hac_alpha()`**: No docstring

### `fair_t236_rerun_t255.py`
**Module Docstring:** T-255 FAIR T-236 re-run — corrects the biases the 2026-07-02 gap audit verified (all AGAINST the sleeve):
- **Function `spy_close()`**: No docstring
- **Function `csv_ser()`**: No docstring
- **Function `macro()`**: No docstring
- **Function `cash_on()`**: No docstring
- **Function `sleeve_returns_fair()`**: EW SPY/BOND/GOLD long-flat; FLAT leg earns the short rate; ER when long; txn cost on flips.
- **Function `robo_fair()`**: monthly-rebal; ETF legs net of ER; _cash earns cash_rate (a daily Series); 1.5bps rebal cost.
- **Function `win()`**: No docstring
- **Function `maxdd()`**: No docstring
- **Function `cagr()`**: No docstring
- **Function `so()`**: No docstring
- **Function `so_ci()`**: No docstring
- **Function `paired()`**: No docstring

### `feature_foundry_gate.py`
**Module Docstring:** Feature Foundry CI gate.
- **Class `FeatureCheck`**: No docstring
- **Function `load_margin()`**: Resolve the adversarial margin: env var > YAML config > default.
- **Function `run_pytest()`**: Run the Feature Foundry test module. Returns the pytest exit code.
- **Function `import_feature_modules()`**: Import each changed feature file so its `@feature` decorator runs.
- **Function `validate_model_cards()`**: Run the existing card validator scoped to changed features.
- **Function `adversarial_check()`**: Real-vs-twin lift comparison.
- **Function `resolve_changed_paths()`**: Decide which feature files to gate.
- **Function `main()`**: No docstring

### `feed_watch.py`
**Module Docstring:** Tell the owner when an information feed goes dark or has a hole in it (T-433).
- **Class `Remote`**: Reads objects with retries. ``absent`` is an answer and is not retried. Once one
  - `def __init__()`
  - `def get()`
  - `def nothing_answered()`
- **Class `Seen`**: Everything one look found.
- **Class `Known`**: No docstring
- **Class `Record`**: What the watch remembers about one fault.
  - `def to_json()`
  - `def from_json()`
- **Class `State`**: No docstring
  - `def to_json()`
  - `def from_json()`
- **Class `Decision`**: No docstring
  - `def send()`
- **Function `accounts()`**: The fleet, from scripts/fleet_health.ACCOUNTS ("account-1 trend sleeve" -> prefix).
- **Function `dates_in()`**: (the days a parquet holds, "") or (None, why). Reads the date column only. With ``by``
- **Function `look()`**: Read everything once and judge it.
- **Function `load_known()`**: The declared exceptions. A bad entry is ignored and becomes a fault of its own.
- **Function `apply_known()`**: (faults still to report, log notes). An expired entry hides nothing and says so.
- **Function `load_state()`**: (state, fault). No file is a first run. A file that cannot be used is a fault, and the
- **Function `decide()`**: Compare what is wrong now with what was already told.
- **Function `subject_of()`**: One ASCII line under SNS's 100 characters.
- **Function `compose()`**: Plain text. The first line says what is wrong and since when.
- **Function `write_json()`**: No docstring
- **Function `save_state()`**: Replace the state. One that cannot be read is renamed first, never overwritten.
- **Function `state_path()`**: No docstring
- **Function `commit()`**: No docstring
- **Function `run()`**: Look, compare, decide. Writes nothing. Returns (decision, log lines).
- **Function `main()`**: No docstring

### `feed_watch_rules.py`
**Module Docstring:** What the feed watch (scripts/feed_watch.py, T-433) counts as a fault. Pure: no I/O, no clock.
- **Class `Fault`**: One thing that is wrong. ``what`` is the sentence a person reads first.
- **Class `Clock`**: What the calendars are judged against. ``runs``: the days the cloud's archive step
  - `def had_chances()`: Have at least ``n`` archive runs happened since day ``d``?
- **Class `Check`**: How one feed's days are judged. ``first`` is the first day its archive holds, stated
- **Class `Account`**: No docstring
- **Class `_Account`**: Collects one account's faults; every fault it makes names its source.
  - `def __init__()`
  - `def add()`
  - `def dark()`: The cloud says this feed has a problem.
  - `def run()`
  - `def blocks()`
- **Function `last_due_session()`**: The newest NYSE session whose cloud runs should be finished at ``now`` (aware).
- **Function `sessions()`**: No docstring
- **Function `federal_business_days()`**: Weekdays less US federal holidays: the days SEC's EDGAR and the Fed's markets keep.
- **Function `on_run_days()`**: A snapshot per cloud run: stamped with the run's own day.
- **Function `on_nyse_sessions()`**: Published that evening, collected the next morning; one more run of grace.
- **Function `on_federal_days()`**: As above, on the federal calendar.
- **Function `on_finra_settlements()`**: FINRA short interest: a run has happened after the file was overdue.
- **Function `ftd_due()`**: When SEC's fails-to-deliver file holding settlement day ``d`` should have been
- **Function `on_ftd_settlements()`**: NYSE sessions that are also bank business days: the archive holds neither 2026-10-12
- **Function `topic_of_source()`**: The feed a register source is, or its own topic.
- **Function `unclassified()`**: Feeds the cloud's health table lists that nobody has given a calendar, an exemption or
- **Function `not_checked()`**: Every feed whose days are NOT judged here, with the reason.
- **Function `plain_name()`**: No docstring
- **Function `affects_of()`**: No docstring
- **Function `parse_dates()`**: (dates, how many values are not dates). Two shapes occur: 2026-12-14 and 20261214.
- **Function `judge_feed()`**: The missing days of one feed: at most one ``dark`` fault, and one per hole.
- **Function `judge_archive_runs()`**: Sessions on which NO feed got a row from the cloud's archive step.
- **Function `unreadable()`**: A feed whose file is there but whose dates cannot be read, or whose file is gone.
- **Function `clean()`**: One line of provider or program text, safe to email: no addresses, no user paths, no
- **Function `judge_heartbeat()`**: (faults, current). ``current`` is False when the account did not run on the last due
- **Function `merge()`**: One fault per id. A later reading adds its own words only when they differ, and its
- **Function `fold_consequences()`**: A reader that failed while a source it reads is dark is part of that source's fault.

### `fetch_8k_edgar_t137.py`
**Module Docstring:** scripts/fetch_8k_edgar_t137.py
- **Function `panel_tickers()`**: No docstring
- **Function `ticker_cik_map()`**: No docstring
- **Function `fetch_company()`**: No docstring
- **Function `main()`**: No docstring

### `fetch_all.py`
- **Function `main()`**: No docstring

### `fetch_alpaca_minute_t150.py`
**Module Docstring:** scripts/fetch_alpaca_minute_t150.py
- **Function `fetch_symbol()`**: No docstring
- **Function `main()`**: No docstring

### `fetch_data.py`
- **Function `main()`**: No docstring

### `fetch_leading_indicators.py`
**Module Docstring:** fetch_leading_indicators — cache copper, gold, XLP, XLY closes to data/macro/.
- **Function `fetch_one()`**: No docstring
- **Function `main()`**: No docstring

### `fetch_missing_delisted.py`
**Module Docstring:** scripts/fetch_missing_delisted.py
- **Class `FetchResult`**: No docstring
  - `def as_record()`
- **Function `fetch_via_yfinance()`**: Returns (DataFrame, yahoo_symbol_used). Empty DataFrame on failure.
- **Function `fetch_via_alpaca()`**: Pull daily bars from Alpaca Market Data v2.
- **Function `fetch_via_stooq()`**: Stooq returns full history as CSV; we slice to [start, end] post-fetch.
- **Function `save_ticker()`**: Persist OHLCV; returns the row count after truncation/cleaning.
- **Function `load_provenance()`**: No docstring
- **Function `save_provenance()`**: No docstring
- **Function `fetch_one()`**: No docstring
- **Function `discover_missing_tickers()`**: No docstring
- **Function `parse_args()`**: No docstring
- **Function `run()`**: No docstring
- **Function `main()`**: No docstring

### `fetch_shiller_ie_data.py`
**Module Docstring:** fetch_shiller_ie_data — download Robert Shiller's `ie_data` workbook and cache
- **Function `parse_data_sheet()`**: No docstring
- **Function `main()`**: No docstring

### `fetch_universe.py`
**Module Docstring:** scripts/fetch_universe.py
- **Class `FetchSummary`**: No docstring
  - `def report()`
- **Function `parse_args()`**: No docstring
- **Function `load_ticker_list()`**: Resolve --source into a deduped, sorted ticker list.
- **Function `split_cached_vs_missing()`**: Partition the universe into already-cached vs. missing tickers.
- **Function `credentials_available()`**: True if DataManager will be able to talk to Alpaca.
- **Function `fetch_one()`**: Fetch a single ticker and return (success, message).
- **Function `run()`**: No docstring
- **Function `main()`**: No docstring

### `fetch_vix_term_structure.py`
**Module Docstring:** fetch_vix_term_structure — cache CBOE VIX-family closes to data/macro/.
- **Function `fetch_one()`**: No docstring
- **Function `main()`**: No docstring

### `firing_curve_sweep_t118fc.py`
**Module Docstring:** scripts/firing_curve_sweep_t118fc.py
- **Function `main()`**: No docstring

### `first_real_fill_t186.py`
**Module Docstring:** T-186 — put the FIRST REAL paper fill on the board.
- **Function `main()`**: No docstring

### `fleet_health.py`
**Module Docstring:** Fleet health — does anything in the autonomous loop READ the paper fleet's own alarms?
- **Class `FleetVerdict`**: No docstring
  - `def detail()`
- **Function `judge_heartbeat()`**: Problems in one account's heartbeat. An absent field is a problem, never a pass.
- **Function `judge_source_register()`**: (problems, notes) in one account's ``source_register`` block. A MISSING block (when
- **Function `judge_book()`**: Problems in one live_book/v1 state file.
- **Function `evaluate()`**: No docstring
- **Function `main()`**: No docstring

### `fullequity_gated_leverage_t284.py`
**Module Docstring:** T-284 — trend-gated leverage on a FULL-EQUITY base. PRIMARY = 100% SPY 2x-when-trend-on;
- **Function `spy_close()`**: No docstring
- **Function `cser()`**: No docstring
- **Function `macro()`**: No docstring
- **Function `cash_on()`**: No docstring
- **Function `ens_frac()`**: No docstring
- **Function `leg_ret()`**: return series of a strategy that is `weight` in the k-leg, gated at up to `lev`x when trend on, cash off.
- **Function `combine()`**: No docstring
- **Function `stats()`**: No docstring
- **Function `paired()`**: No docstring
- **Function `win()`**: No docstring

### `fundamentals_lag_census_t439.py`
**Module Docstring:** T-439: how often is "four rows back" NOT one year, in the cached SimFin panel? READ-ONLY.
- **Class `CensusHalt`**: A load-bearing input is missing or is not what this census models.
- **Function `load_panel()`**: The cached panel as flat rows sorted by company and period, with every derived gap.
- **Function `add_gaps()`**: No docstring
- **Function `load_statement()`**: No docstring
- **Function `add_fiscal()`**: What each published quarter would hold if the statements were joined on the fiscal
- **Function `assets_a_year_earlier()`**: Total assets of the same company's row whose period ended nearest to a year before,
- **Function `check_models_the_code()`**: Our four-rows-back growth must equal the column the edges really read.
- **Function `against_fiscal()`**: A growth column on the PUBLISHED rows (the only ones an edge can read) against the same
- **Function `growth_change()`**: No docstring
- **Function `ttm_windows()`**: One row per (company, publish date): the four rows `ttm_sum` would add up from that day on.
- **Function `lowest_fifth()`**: The names accruals_inv_asset_growth_v1 would pick: lowest growth, or nobody when too few
- **Function `baskets()`**: How far the asset-growth edge's own pick (the lowest fifth) moves when the statements are
- **Function `active_readers()`**: No docstring
- **Function `member_fn()`**: No docstring
- **Function `census()`**: No docstring
- **Function `main()`**: No docstring

### `gen_substrate_manifest.py`
**Module Docstring:** Generate (or verify) the pinned data-substrate manifest — and STAMP the verdict.
- **Class `SubstrateIncomplete`**: The verify cannot run COMPLETELY against this root (a substrate dir missing or
- **Class `VerifyResult`**: No docstring
  - `def ok()`
  - `def counts()`
  - `def first_paths()`: MISSING, then CHANGED, then EXTRA — the order a reader needs: a pinned file gone
- **Function `iter_substrate_files()`**: No docstring
- **Function `hash_file()`**: No docstring
- **Function `build_manifest()`**: No docstring
- **Function `diff_manifest()`**: No docstring
- **Function `full_verify()`**: The COMPLETE verify: every substrate dir must exist and walk, every file must hash.
- **Function `drift_hidden()`**: The footer's number: total − shown, shown = Σ min(20, len(class)) over the three classes.
- **Function `generate()`**: R2, the re-pin step: build, write the manifest to a TEMP path beside the target, run
- **Function `foreign_manifest_refusal()`**: Re-pin #1 C3 (2026-11-05): with no `--stamp-root`, `generate` stamps the MAIN tree's real
- **Function `main()`**: No docstring

### `gen_t118_campaign_spec.py`
**Module Docstring:** scripts/gen_t118_campaign_spec.py
- **Function `build_arms()`**: No docstring
- **Function `main()`**: No docstring

### `harvest_data.py`
- **Function `harvest()`**: Run a simulation to collect (Features, Label) pairs for ML training.

### `honest_n_pin.py`
**Module Docstring:** Pin or verify the honest-N gate's two inputs — the ρ̄ artifact and the run registry (RR-3 §9.3).
- **Class `PinExistsError`**: A pin already exists and `replace` was not requested.
- **Function `write_pin()`**: Pin the gate to `artifact_dir/artifact_name` AND the current run registry, recording each file's
- **Function `main()`**: No docstring

### `honest_n_trials.py`
**Module Docstring:** The standalone-trials record behind the honest-N gate (T-391): the ONE recorder, the lint, a read-only show.
- **Class `RecordError`**: A recorder refusal: the row would make the record wrong or uncitable.
- **Class `LedgerRow`**: No docstring
- **Function `write_record()`**: Serialise with ONE row per line (a row's diff is one line) and the digest the gate re-derives.
- **Function `record_trial()`**: Append ONE standalone trial row. Refuses a duplicate trial_id, a non-ISO date, a negative count,
- **Function `latest_date()`**: The LATEST date a ledger date cell names (None when it names none). A range closes on its
- **Function `parse_ledger()`**: No docstring
- **Function `lint()`**: The findings; [] is a pass.
- **Function `check()`**: No docstring
- **Function `main()`**: No docstring

### `income_leg_screener_t261.py`
**Module Docstring:** T-261 income-leg SCREENER ($0, screening only — NO gauntlet, NO N_trials consumed).
- **Function `tr_close()`**: No docstring
- **Function `cboe_cdn()`**: No docstring
- **Function `cboe_xls()`**: No docstring
- **Function `splice_returns()`**: Chain two index levels by RETURNS, level-matched at the seam (NOT raw levels).
- **Function `put_returns()`**: No docstring
- **Function `bxmd_returns()`**: No docstring
- **Function `maxdd()`**: No docstring
- **Function `cagr()`**: No docstring
- **Function `sortino_ci()`**: No docstring
- **Function `win()`**: No docstring
- **Function `main()`**: No docstring

### `index_deletion_t271.py`
**Module Docstring:** T-271 — S&P 500 deletion-reversal event study. Reuses the T-265 SIP path + event machinery.
- **Function `fetch_prices()`**: No docstring
- **Function `load()`**: No docstring
- **Function `build()`**: No docstring
- **Function `table()`**: No docstring

### `industry_momentum_t213.py`
**Module Docstring:** T-213 standalone validation for sector-neutral industry momentum.
- **Function `main()`**: No docstring

### `ingest_stooq_us_daily.py`
**Module Docstring:** scripts/ingest_stooq_us_daily.py
- **Function `normalize_ticker_for_stooq()`**: Convert project-shape ticker to Stooq-shape filename stem.
- **Function `build_stooq_index()`**: Walk the Stooq tree and build {ticker_lower: path} index.
- **Function `parse_stooq_file()`**: Parse a Stooq .us.txt file → DataFrame in project schema.
- **Function `write_processed()`**: No docstring
- **Function `get_target_tickers()`**: No docstring
- **Function `main()`**: No docstring

### `integer_share_sleeve_t257.py`
**Module Docstring:** scripts/integer_share_sleeve_t257.py
- **Function `main()`**: No docstring

### `inter_edge_correlation.py`
**Module Docstring:** Inter-edge correlation matrix on the 6 active edges + recent paused (0.25x) edges.
- **Function `load_trades()`**: No docstring
- **Function `daily_pnl_by_edge()`**: Aggregate realized PnL per edge per day. Open trades have empty pnl; we keep
- **Function `compute_correlations()`**: Daily-PnL Pearson correlation among the requested edges.
- **Function `render_report()`**: No docstring
- **Function `main()`**: No docstring

### `interaction_diagnostic_t132.py`
**Module Docstring:** scripts/interaction_diagnostic_t132.py
- **Function `assemble_panel()`**: No docstring
- **Function `decorrelate()`**: No docstring
- **Function `make_shifted_targets()`**: Yield y vectors where the (date×ticker) forward-return matrix is rolled
- **Function `h2_pair()`**: No docstring
- **Function `fit_gbm()`**: No docstring
- **Function `main()`**: No docstring

### `intl_stream_corr_probe_t313.py`
**Module Docstring:** T-313 international-stream data-reality probe (reproduces the crisis-correlation finding).
- **Function `ff_market()`**: Ken French regional market total return (Mkt-RF + RF), monthly.
- **Function `main()`**: No docstring

### `intraday_probe_t270.py`
**Module Docstring:** scripts/intraday_probe_t270.py — the ONE intraday probe (FROZEN pre-reg T-270).
- **Function `fetch_daily()`**: No docstring
- **Function `cross_check()`**: Sanity-bound the SIP first-30min extremes vs Stooq daily H/L on a sample.
- **Function `cash_on()`**: No docstring
- **Function `trend_sleeve()`**: No docstring
- **Function `robo()`**: No docstring
- **Function `realized()`**: Frozen frictions: active day → 0.5·(gross−cost) + 0.5·cash; flat day → cash.
- **Function `stats()`**: No docstring
- **Function `main()`**: No docstring

### `janitor_guard.py`
**Module Docstring:** The janitor's constitutional guard — Phase-6 rung 0.
- **Class `GuardVerdict`**: No docstring
  - `def report()`
- **Function `classify()`**: Vet a list of repo-relative changed paths against the constitution.
- **Function `changed_paths()`**: Files the working branch changes relative to `base` (committed + working tree).
- **Function `vet_branch()`**: No docstring

### `janitor_nightly.py`
**Module Docstring:** The nightly janitor — Phase-6 rung 0 (autonomous development pilot).
- **Class `Check`**: No docstring
  - `def status()`: The one rendering of a check's state — report, ledger, and log all use it.
- **Function `forensic_lines()`**: The FAILED/ERROR names from a pytest run, in order.
- **Function `check_suite()`**: Run the fast tier; on FAILURE, persist WHICH tests failed.
- **Function `check_doc_lint()`**: No docstring
- **Function `check_index_drift()`**: The sync_docs index drift: index.md auto-generated sections that no longer match the code's
- **Function `check_census()`**: The LAPTOP's clock census (T-428). Read-only; the census is the referee — the
- **Function `laptop_census()`**: The laptop clock census as a NOTIFYING step, for a job that is not the janitor.
- **Function `check_worktree_canon()`**: Worktree hygiene: is this worktree clean — apart from what this run wrote —
- **Function `check_launchd_canon()`**: Registered launchd jobs must map to LIVE tasks, or carry an exemption.
- **Function `check_relay_gap()`**: WHICH TREE DO TONIGHT'S CHECKS CERTIFY? A statement, never a gate (2026-10-14).
- **Function `check_runner_canon()`**: Is the janitor running CANONICAL code?
- **Function `check_ledger_backup()`**: Does a readable REMOTE copy of the authority record exist, and is it current?
- **Function `check_observability_backup()`**: Last night's push of the honest-N inputs (run registry + ρ̄ artifacts): is each
- **Function `check_fleet_health()`**: Is the paper fleet healthy BY ITS OWN RECORD — every account canonical, no book
- **Function `check_substrate_verify()`**: The FULL data-hashing verify of the canonical substrate against the manifest committed
- **Function `survival_syncs()`**: The nightly pushes of single-copy records. Never `allow_rewrite` here: a nightly
- **Function `run_checks()`**: No docstring
- **Function `write_report()`**: No docstring
- **Function `schedule_health()`**: Was this run on time, late, and how many nights have no row at all?
- **Function `append_ledger()`**: The autonomy ledger — every autonomous action, so the stream can be SCORED and
- **Function `open_merge_request()`**: No docstring
- **Function `run_fix_phase()`**: Invoke the headless session. Returns its stdout tail (for the record).
- **Function `main()`**: No docstring

### `journal_apply.py`
**Module Docstring:** journal_apply — apply LifecycleJournal entries to data/governor/edges.yml.
- **Class `ApplyResult`**: No docstring
  - `def to_dict()`
- **Function `read_mark()`**: No docstring
- **Function `write_mark()`**: No docstring
- **Function `apply()`**: Apply pending journal entries to edges.yml.
- **Function `main()`**: No docstring

### `land_held_position_t201.py`
**Module Docstring:** T-201 — land a REAL held position the cloud loop can explain.
- **Function `main()`**: No docstring

### `launchd_canon.py`
**Module Docstring:** Launchd canon — registered jobs must map to LIVE tasks, or carry an exemption.
- **Class `LaunchdVerdict`**: No docstring
  - `def report()`
- **Function `audit()`**: No docstring
- **Function `registered_jobs()`**: Labels launchd currently has registered for this user.
- **Function `audit_live()`**: No docstring

### `ledger_backup.py`
**Module Docstring:** Survival for the autonomy ledger — Phase-6 rung 0.
- **Class `PushVerdict`**: No docstring
  - `def ok()`: DEFERRED counts as ok: a transient network is not a backup failure.
  - `def needs_push()`
- **Function `classify_push()`**: Is pushing `local` over `remote` an APPEND, or a loss of history?
- **Function `read_remote()`**: Remote object bytes, or (None, why). A MISSING object and an UNREACHABLE
- **Function `sync()`**: Guarded push of the ledger to the canonical key AND a dated key.
- **Function `verify()`**: Is the remote copy current with local? Run at the START of a session so a
- **Function `classify_registry()`**: Is pushing the local registry over the remote one safe for the gate's N?
- **Function `classify_artifact()`**: A dated ρ̄ artifact: pushed once, then immutable by name.
- **Function `sync_observability()`**: Guarded push of the honest-N inputs. Never `allow_rewrite` on the nightly path.
- **Function `verify_observability()`**: Start-of-run check: does a readable remote copy of each honest-N input exist and

### `lifecycle_factor_alpha_reeval_t043.py`
**Module Docstring:** scripts/lifecycle_factor_alpha_reeval_t043.py
- **Function `main()`**: No docstring

### `managed_futures_sleeve_phase1_t112.py`
**Module Docstring:** T-112 Phase 1 — managed-futures crisis-diversifier sleeve A/B.
- **Function `crisis_mask()`**: True where index falls inside ANY crisis window.
- **Function `load_base_returns()`**: Load T-092 arm0_off equity curve, return daily returns.
- **Function `load_etf_returns()`**: DBMF / KMLM daily returns from Stooq mirror.
- **Function `load_spot_basket_returns()`**: Reuse T-108's exact harness to compute spot 8-ETF basket daily returns.
- **Function `sharpe_ratio()`**: No docstring
- **Function `max_drawdown_from_returns()`**: Block-bootstrap-friendly MDD: works on a daily-returns array directly.
- **Function `calmar_from_returns()`**: No docstring
- **Function `politis_white_block()`**: No docstring
- **Function `block_bootstrap_ci()`**: No docstring
- **Function `crisis_period_return()`**: No docstring
- **Function `analyze_sleeve()`**: No docstring
- **Function `evaluate_arm()`**: No docstring
- **Function `main()`**: No docstring

### `managed_futures_trend_t108.py`
**Module Docstring:** T-108 Phase 0 — managed-futures / diversified-ETF trend sleeve on
- **Function `load_stooq_etf()`**: No docstring
- **Function `build_data_map()`**: No docstring
- **Function `sharpe_ratio()`**: No docstring
- **Function `sortino_ratio()`**: No docstring
- **Function `max_drawdown()`**: No docstring
- **Function `equity_curve()`**: No docstring
- **Function `politis_white_block()`**: No docstring
- **Function `block_bootstrap_ci()`**: No docstring
- **Function `run_phase0()`**: No docstring
- **Function `main()`**: No docstring

### `measure_pit_strategy_t154.py`
**Module Docstring:** scripts/measure_pit_strategy_t154.py
- **Class `_ArmTimeout`**: No docstring
- **Function `build_data_map()`**: LOCAL-ONLY data_map: resolve the historical universe (pure, reads the
- **Function `arm0_edges()`**: No docstring
- **Function `membership_mask()`**: No docstring
- **Function `canon_md5()`**: No docstring
- **Function `run_arm()`**: No docstring
- **Function `trade_filter_estimate()`**: ROBUST per-strategy survivor-inflation via membership-filtering the
- **Function `main()`**: No docstring

### `measure_survivor_inflation_t136.py`
**Module Docstring:** scripts/measure_survivor_inflation_t136.py
- **Function `load_price_panel()`**: No docstring
- **Function `exchange_map()`**: SEC company_tickers_exchange.json → ticker -> exchange (best-effort).
- **Function `classify_exits()`**: One row per membership exit inside the window, with classification.
- **Function `ew_series()`**: No docstring
- **Function `stats()`**: No docstring
- **Function `main()`**: No docstring

### `merge_stooq_alpaca_substrate.py`
**Module Docstring:** scripts/merge_stooq_alpaca_substrate.py
- **Function `fit_ratio_loglinear()`**: Fit log(alpaca_close / stooq_close) ~ a + b*days_from_epoch on overlap.
- **Function `apply_dividend_strip()`**: Apply ratio(t) = exp(a + b*(t - epoch)) to Stooq's OHLC.
- **Function `apply_constant_rescale()`**: Fallback when overlap is too short: scale by a single constant.
- **Function `merge_ticker()`**: Merge one ticker. Returns provenance record (no IO of the result).
- **Function `main()`**: No docstring

### `metalearner_falsification_t149.py`
**Module Docstring:** scripts/metalearner_falsification_t149.py
- **Function `fit_predict()`**: No docstring
- **Function `main()`**: No docstring

### `metrics_report.py`
**Module Docstring:** scripts/metrics_report.py
- **Function `load_equity_curve()`**: Load equity from a run's portfolio_snapshots.csv (cockpit-fixed schema).
- **Function `compute_metrics_for_run()`**: Apply T-059..T-065 metrics to a single run's equity curve.
- **Function `compute_aggregate()`**: Cross-run summary stats.
- **Function `compute_pbo_across_runs()`**: Run PBO via CSCV using runs as trials, common-bar-count as time.
- **Function `resolve_run_ids()`**: Return list of (run_id, label) tuples per CLI args.
- **Function `render_per_run_table()`**: ASCII table of per-run metrics for terminal output.
- **Function `render_markdown()`**: Generate the audit-doc Markdown.
- **Function `main()`**: No docstring

### `mf_etf_satellite_t253.py`
**Module Docstring:** T-253 — bought MF-ETF (DBMF/KMLM) vs our trend overlay as the barbell's
- **Function `crisis_returns()`**: No docstring
- **Function `main()`**: No docstring

### `mf_sleeve_deep_crisis_t171.py`
**Module Docstring:** T-171/T-173: deep-crisis backtest of a bought managed-futures sleeve.
- **Function `load_aqr_monthly()`**: No docstring
- **Function `load_base_monthly_returns()`**: No docstring
- **Function `mdd()`**: No docstring
- **Function `cum()`**: No docstring
- **Function `main()`**: No docstring

### `migrate_edge_graveyard_tags.py`
**Module Docstring:** One-time migration: tag failed edges with structured graveyard metadata.
- **Function `migrate()`**: Apply graveyard tags. Returns map of edge_id -> action taken.
- **Function `main()`**: No docstring

### `moonshot_rescore_t239.py`
**Module Docstring:** T-239 moonshot/return-side re-score: Wide-9 + 3-asset + robos on Sortino/up-capture/skew.
- **Function `find()`**: No docstring
- **Function `load()`**: No docstring
- **Function `dr()`**: No docstring
- **Function `robo()`**: No docstring
- **Function `win()`**: No docstring
- **Function `maxdd()`**: No docstring
- **Function `cagr()`**: No docstring
- **Function `sortino_ci()`**: No docstring
- **Function `updown()`**: No docstring
- **Function `mskew()`**: No docstring

### `multiasset_carry_gauntlet_t263.py`
**Module Docstring:** scripts/multiasset_carry_gauntlet_t263.py
- **Function `spy_close()`**: No docstring
- **Function `csv_ser()`**: No docstring
- **Function `macro()`**: No docstring
- **Function `tr_close()`**: No docstring
- **Function `cash_on()`**: No docstring
- **Function `carry_sleeve()`**: Diversified bond/equity/gold carry, z-score long/flat, flat=cash@short-rate.
- **Function `trend_sleeve()`**: T-255 fair trend sleeve (SPY/BOND/GOLD long-flat, flat=cash) — for the corr test.
- **Function `robo_fair()`**: No docstring
- **Function `win()`**: No docstring
- **Function `maxdd()`**: No docstring
- **Function `cagr()`**: No docstring
- **Function `so()`**: No docstring
- **Function `so_ci()`**: No docstring
- **Function `sortino_np()`**: No docstring

### `multispeed_robustness_t260.py`
**Module Docstring:** T-260 multi-speed ensemble + robustness scans on the FAIR T-255 harness (same corrections).
- **Function `spy_close()`**: No docstring
- **Function `cser()`**: No docstring
- **Function `macro()`**: No docstring
- **Function `cash_on()`**: No docstring
- **Function `sleeve()`**: exposure_fn(close)->daily target exposure in [0,1]; flat portion earns cash; ER when exposed; txn on Δexposure.
- **Function `single()`**: No docstring
- **Function `multi()`**: No docstring
- **Function `monthly_offset()`**: monthly-rebal: hold the signal evaluated on the k-th trading day of each month for that month.
- **Function `stats()`**: No docstring
- **Function `ddwin()`**: No docstring
- **Function `paired()`**: No docstring

### `news_interaction_tests_t289.py`
**Module Docstring:** T-289 tests — the 4 FROZEN news-interaction tests (a1 a2 a3 b1) + amendments F1-F4.
- **Function `px()`**: No docstring
- **Function `car()`**: No docstring
- **Function `load_hist()`**: No docstring
- **Function `run_a1()`**: No docstring
- **Function `run_a2()`**: No docstring
- **Function `report_f3()`**: F3: delisted-vs-survivor news coverage + differential decay near delisting (a1/a3 samples).
- **Function `run_a3()`**: No docstring
- **Function `run_b1()`**: No docstring
- **Function `main()`**: No docstring

### `offense_campaign_t312_t315.py`
**Module Docstring:** T-312 + T-315 — the offense campaign (ONE family, jointly reported), FROZEN terms.
- **Function `lev_daily()`**: Daily-reset L-x LETF (the honest SSO mechanic): L*gross - (L-1)*(cash+spread) - ER.
- **Function `year_change_mask()`**: True on the first bar of the series and on the first bar of each later calendar year.
- **Function `static_arm()`**: Held FOREVER: no gate, no turnover except the annual rebalance (0.51bps on that only).
- **Function `glide_arm()`**: Age-glide: hold L0, then de-lever linearly to 1x over the FINAL taper_yrs.
- **Function `gated_t298()`**: T-298: e = min(2*ensemble,2); damp re-entry (band 2/3 on e2), NEVER damp de-risking.
- **Function `eqc()`**: No docstring
- **Function `wealth()`**: No docstring
- **Function `paired_dw()`**: No docstring
- **Function `win_stats()`**: No docstring
- **Function `years_to_recover()`**: From the post-crisis trough, how long to regain the prior peak (the 'what's left to compound' test).
- **Function `report()`**: No docstring
- **Function `erp_haircut()`**: Forward-ERP sensitivity: subtract a constant annualized haircut from the equity return.
- **Function `main()`**: No docstring

### `offleg_ab_t259.py`
**Module Docstring:** scripts/offleg_ab_t259.py — RUN the FROZEN T-258 off-leg pre-registration.
- **Function `spy_close()`**: No docstring
- **Function `csv_ser()`**: No docstring
- **Function `macro()`**: No docstring
- **Function `tr_close()`**: No docstring
- **Function `build_offleg()`**: Frozen off-leg: hold IEF iff (mom_IEF > mom_BIL AND mom_IEF > 0), else BIL.
- **Function `sleeve()`**: EW SPY/BOND/GOLD long-flat; flat leg earns offleg_ret; ER when long; txn on
- **Function `robo_fair()`**: No docstring
- **Function `win()`**: No docstring
- **Function `maxdd()`**: No docstring
- **Function `cagr()`**: No docstring
- **Function `so()`**: No docstring
- **Function `so_ci()`**: No docstring
- **Function `paired()`**: block-bootstrap paired diff (a − b): ΔSortino CI, Δterminal-wealth CI, P(Δ>0).
- **Function `yr()`**: No docstring

### `offleg_rescue_t266.py`
**Module Docstring:** scripts/offleg_rescue_t266.py — RUN the FROZEN T-266 off-leg RESCUE (family N=2, FINAL).
- **Function `spy_close()`**: No docstring
- **Function `csv_ser()`**: No docstring
- **Function `macro()`**: No docstring
- **Function `tr_close()`**: No docstring
- **Function `build_offleg_rescue()`**: T-259 base selection + the RESCUE 63d IEF fast-trend eligibility gate.
- **Function `sleeve()`**: T-255 fair sleeve; flat leg earns offleg_ret; ER when long; txn on flips +
- **Function `robo_fair()`**: No docstring
- **Function `win()`**: No docstring
- **Function `maxdd()`**: No docstring
- **Function `cagr()`**: No docstring
- **Function `so()`**: No docstring
- **Function `so_ci()`**: No docstring
- **Function `paired()`**: No docstring
- **Function `yr()`**: No docstring

### `operational_pattern_audit.py`
**Module Docstring:** scripts/operational_pattern_audit.py
- **Function `audit_edge_population()`**: Edge-curation pattern audit.
- **Function `audit_oos_lock_status()`**: Is the F8 frozen-code OOS window declared and active?
- **Function `audit_discovery_cycle_activity()`**: When did Engine D last promote a candidate?
- **Function `audit_metalearner_status()`**: Is the autonomous portfolio meta-learner enabled in production?
- **Function `audit_recent_param_sweeps()`**: Scan recent measurement docs for parameter-sweep activity.
- **Function `render_markdown_report()`**: No docstring
- **Function `render_summary()`**: One-paragraph stdout summary.
- **Function `main()`**: No docstring

### `optimize.py`
- **Function `main()`**: No docstring

### `pairs_manifest_pin.py`
**Module Docstring:** Pin or verify the pairs edge's input — the cointegration screen's survivor manifest (T-389, cutover P6).
- **Class `PairsPinInvalid`**: The pin, or the file it names, cannot be verified. Never degraded to a pass.
- **Class `PinExistsError`**: A pin already exists and `replace` was not requested.
- **Function `sha256_file()`**: No docstring
- **Function `survivor_edge_ids()`**: The edge ids the pairs module registers from `payload`, as the screen recorded them.
- **Function `load_pin()`**: No docstring
- **Function `verify()`**: Verify the committed pin against `root/<pin.file>`: present, sha256-equal, and its survivor
- **Function `write_pin()`**: Pin `root/<rel_file>`: its sha256 and the survivor edge ids it registers. Refuses what the
- **Function `main()`**: No docstring

### `path1_revalidation_grid.py`
**Module Docstring:** scripts/path1_revalidation_grid.py
- **Function `run_cell()`**: No docstring
- **Function `main()`**: No docstring

### `path_c_overlays.py`
**Module Docstring:** Path C overlays — standalone risk-overlay helpers for the compounder backtest.
- **Class `VolOverlayDiagnostics`**: Per-rebalance overlay diagnostics — used for clip-frequency analysis.
  - `def clip_state()`: Categorize the overlay action this rebalance.
- **Function `estimate_portfolio_vol()`**: Estimate annualized portfolio volatility from a wide price panel.
- **Function `apply_vol_target()`**: Scale weights to hit `target_vol`, clipped to [clip_low, clip_high].
- **Function `apply_exposure_cap()`**: Hard-cap gross exposure at `cap`.
- **Function `summarize_overlay_diagnostics()`**: Aggregate per-rebalance diagnostics into clip-frequency summary stats.

### `path_c_synthetic_compounder.py`
**Module Docstring:** Path C — compounder sleeve feasibility backtest.
- **Class `RebalanceEvent`**: No docstring
- **Class `BacktestResult`**: No docstring
- **Function `build_universe()`**: S&P 500 current-constituents ∩ ex-financials ∩ SimFin coverage.
- **Function `fetch_prices()`**: Fetch adjusted close prices via yfinance, with parquet caching.
- **Function `compute_composite_score_synthetic()`**: SYNTHETIC (price-derived) composite — preserved as Cell C baseline.
- **Function `apply_defensive_prescreen()`**: Keep the ``top_n`` lowest-trailing-vol names from ``universe`` as-of ``as_of``.
- **Function `compute_composite_score_real()`**: REAL-fundamentals composite — 6 V/Q/A factors via SimFin panel.
- **Function `get_first_trading_day_of_january()`**: Find the first available trading day in January of `year`.
- **Function `run_compounder_backtest()`**: Long-only annual-rebalance equal-weighted top-quintile compounder.
- **Function `run_spy_buy_and_hold()`**: Pure buy-and-hold of SPY. Tax applies only at terminal sale (LT).
- **Function `run_60_40_benchmark()`**: No docstring
- **Function `main()`**: Run the 5-cell harness comparing real-fundamentals vs synthetic vs vol-overlay.

### `per_edge_contribution.py`
**Module Docstring:** Per-edge contribution analysis on the 6 active edges.
- **Function `load_trades()`**: No docstring
- **Function `per_edge_year_stats()`**: Per-edge stats for one year. Returns {edge_id: {pnl, n_trades, ...}}.
- **Function `render_report()`**: No docstring
- **Function `main()`**: No docstring

### `per_edge_per_year_attribution.py`
**Module Docstring:** Phase 2.10c diagnostic: per-edge per-year PnL attribution across the
- **Function `attribute_by_edge_regime()`**: Per-edge × per-regime PnL attribution with per-cell N + bootstrap CI.
- **Function `load_trades()`**: Concatenate trades.csv from one or more run dirs/UUIDs (under
- **Function `main()`**: No docstring

### `pin_earnings_dates.py`
**Module Docstring:** T-2026-06-11-155 — one-time pin of earnings dates into the substrate.
- **Function `main()`**: No docstring

### `pit_universe_dryrun_t207.py`
**Module Docstring:** T-2026-06-18-207 — DRY-RUN the PIT (survivorship-corrected) universe expansion.
- **Function `restore_clean_governor()`**: No docstring
- **Function `main()`**: No docstring

### `premium_tier_t279.py`
**Module Docstring:** T-279 — the $65-70K+ TIER test: DIRECT premium harvesting (N_trials += 1, tier-labeled).
- **Function `sleeve()`**: No docstring
- **Function `put_leg()`**: No docstring
- **Function `robo()`**: No docstring
- **Function `combine()`**: monthly-rebalanced (1-w) sleeve + w premium.
- **Function `maxdd()`**: No docstring
- **Function `cagr()`**: No docstring
- **Function `sortino_ci()`**: No docstring
- **Function `paired()`**: No docstring
- **Function `ddwin()`**: No docstring
- **Function `main()`**: No docstring

### `probe_engine_c_reachability_t158.py`
**Module Docstring:** scripts/probe_engine_c_reachability_t158.py
- **Function `install_probes()`**: No docstring
- **Function `cancellation_replay()`**: Offline S-vs-0.5S replays on captured real inputs, both modes.
- **Function `main()`**: No docstring

### `probe_engine_f_retirement_burden.py`
**Module Docstring:** probe_engine_f_retirement_burden.py — simulate the Engine F retirement gate's
- **Function `gate2_gate3_retire()`**: Verbatim logic of _check_retirement_gates Gates 2-3 (Gate 1 min-trades assumed met).
- **Function `main()`**: No docstring

### `probe_gate4_permutation_null.py`
**Module Docstring:** probe_gate4_permutation_null.py — deterministic probe of the Engine D Gate 4
- **Function `make_series()`**: Return (signal, asset_returns) such that strategy = signal * asset_returns
- **Function `correct_null_signal_permutation()`**: Permute the SIGNAL against the returns. Preserves marginals; destroys alignment.
- **Function `sign_flip_null()`**: Sign-flip null around zero mean (valid H0: E[r]=0, symmetric).
- **Function `main()`**: No docstring

### `probe_mbl_n_effective.py`
**Module Docstring:** probe_mbl_n_effective.py — data-free arithmetic on the MBL / DSR bar.
- **Function `emax_approx()`**: No docstring
- **Function `emax_exact()`**: No docstring
- **Function `main()`**: No docstring

### `probe_news_depth_t289.py`
**Module Docstring:** T-289a — Alpaca News (Benzinga) depth/survivorship/breadth PROBE. Gates the whole news lane.
- **Function `fetch()`**: No docstring

### `probe_rr1_sizing_equity.py`
**Module Docstring:** RR-1 probe — does the backtester SIZE from a different equity than it REPORTS?
- **Class `_P`**: No docstring

### `probe_spy_ci_low_kill_threshold.py`
**Module Docstring:** probe_spy_ci_low_kill_threshold.py — does the project's own `ci_low < 0.4` kill
- **Function `analytic_lower_bound()`**: No docstring
- **Function `simulate_spy_like()`**: No docstring
- **Function `bootstrap_ci()`**: No docstring
- **Function `main()`**: No docstring

### `provision_paper_fleet.py`
**Module Docstring:** T-288 — provision the paper FLEET accounts 2 & 3 (offense_sso, sleeve_btc).
- **Function `aws()`**: No docstring
- **Function `secret_arn()`**: No docstring
- **Function `fred_secret_arn()`**: The shared FRED secret's ARN (describe-secret; the value is never read).
- **Function `role_arn()`**: No docstring
- **Function `extend_exec_secret_policy()`**: Grant the exec role GetSecretValue on the account-1 secret + the new ones —
- **Function `extend_scheduler_submit_policy()`**: Grant the SCHEDULER role batch:SubmitJob on every fleet jobdef — as a UNION
- **Function `render_jobdef()`**: The jobdef this provisioner registers for ``acct`` — pure, no AWS call, so the
- **Function `register_jobdef()`**: No docstring
- **Function `create_schedule()`**: No docstring
- **Function `create_alarms()`**: No docstring
- **Function `exec_grant_arns()`**: Every secret the exec role must be able to read for this FLEET, by account key,
- **Function `main()`**: No docstring

### `raw_signal_decile_b1.py`
**Module Docstring:** scripts/raw_signal_decile_b1.py — B-1 raw-signal decile harness (IC, Arms L/LS, wealth leg).
- **Function `nw_mean_t()`**: Mean, Newey-West (Bartlett) t and two-sided p of a series' mean — OLS on a constant
- **Function `nw_slope()`**: Slope, Newey-West t and two-sided p of y on [1, x].
- **Function `nw_auto_lags()`**: Newey-West (1994) rule of thumb: floor(4 (T/100)^(2/9)).
- **Function `bh_adjust()`**: Benjamini-Hochberg within one family; NaN p-values never reject and are not counted
- **Function `spearman()`**: Pearson on average ranks (ties averaged — §4.2: IC is Spearman on the tied values).
- **Function `select_legs()`**: (top, bottom) names for one month from the SIGNED values of the eligible names.
- **Function `leg_series()`**: Gross return, turnover (sum |w - w_drifted|) and cost of an equal-weight leg rebalanced
- **Function `max_drawdown()`**: No docstring
- **Function `boot()`**: The project-standard moving-block bootstrap on the MONTH INDICES: the same seed and
- **Function `dlogw()`**: Δ log terminal wealth of (75% SPY + 25% arm) vs 100% SPY, or vs (75% SPY + 25% bench).
- **Function `window_frames()`**: No docstring
- **Function `evaluate_signal()`**: No docstring
- **Function `classify()`**: Clears IC = BH rejects AND the statistic is in the declared direction (§2.1).
- **Function `calendar_values()`**: No docstring
- **Function `calendar_census()`**: A feature-YEAR is unusable when the feature is NaN or takes ONE value on every trading
- **Function `ew_daily()`**: Equal-weight daily return of the PIT universe: on day t, the names in the panel at the
- **Function `evaluate_calendar()`**: Daily dummy regression: EW return from t to t+1 on the feature value at t (the
- **Function `canonical_results_md5()`**: Rows sorted by (family, signal); floats to 12 significant digits; JSON sort_keys.
- **Function `load_panel_checked()`**: The panel must be the content its name claims and its census must have passed.
- **Function `run()`**: No docstring
- **Function `main()`**: No docstring

### `rebake_fundamentals.py`
**Module Docstring:** The fundamentals RE-BAKE: a deliberate, NON-canonical refresh of NAMED tickers' per-ticker
- **Class `RebakeRefused`**: A re-bake that must not run: the canonical switch, hermetic mode, or no names.
- **Class `_RecordingTicker`**: Passes every attribute through to the provider's object and records the public names read.
  - `def __init__()`
- **Function `names_from_census()`**: The census's refused fundamentals misses: the names a canonical run left blind.
- **Function `rebake()`**: Fetch each NAMED ticker's missing fundamentals and record every attempt. Returns the records.
- **Function `main()`**: No docstring

### `rebake_simfin_panel.py`
**Module Docstring:** The SimFin panel RE-BAKE: the one declared entrypoint that rebuilds
- **Function `main()`**: No docstring

### `reconcile_stooq_tr_t256.py`
**Module Docstring:** T-2026-07-02-256 Part 2 — TR reconciliation of the Stooq-ingested ETFs.
- **Function `load_stooq_close()`**: No docstring
- **Function `fetch_yf_tr()`**: yfinance total-return OHLC (T-167 basis) + split-adj Close for the basis check.
- **Function `compute_atr_prevclose()`**: No docstring
- **Function `ann_ret()`**: No docstring
- **Function `reconcile()`**: No docstring
- **Function `main()`**: No docstring

### `redeploy_one_account.py`
**Module Docstring:** Redeploy ONE paper account to a new image, touching nothing else.
- **Function `aws_call()`**: One aws CLI call → (returncode, stdout, stderr). Never exits: the caller
- **Function `aws()`**: No docstring
- **Function `live_jobdef()`**: No docstring
- **Function `fired_revision()`**: The revision ``schedule`` FIRES — its pinned target — read BEFORE anything is
- **Function `assert_clones_the_fired_revision()`**: Clone only what the schedule actually fires. The newest ACTIVE revision can be
- **Function `jobdef_revision()`**: Exactly the revision ``name:rev`` — the one this run registered.
- **Function `parse_add_secret()`**: ``ENV=SECRET_ID`` → (ENV, SECRET_ID). The right-hand side is never echoed in
- **Function `secret_arn()`**: (a) The secret EXISTS: describe-secret → its ARN. Never reads the value.
- **Function `policy_grants_secret()`**: True = an unconditional Allow of GetSecretValue on ``arn``; False = a Deny of
- **Function `exec_role_name()`**: No docstring
- **Function `granting_policy()`**: (b) Which LIVE inline policy on ``role`` grants GetSecretValue on ``arn``
- **Function `plan_secret()`**: (c) The binding to APPEND, or None when the identical binding is already on
- **Function `resolve_declared_secrets()`**: Run (a)(b)(c) for every declared secret; return the entries to APPEND.
- **Function `clone_with_image()`**: No docstring
- **Function `assert_declared_delta()`**: The clone must differ from LIVE in the image and in the declared secret
- **Function `assert_image_only()`**: The clone must differ from LIVE in the image and in NOTHING else.
- **Function `print_changes()`**: Exactly what registering ``reg`` changes against LIVE. ARNs only — a jobdef
- **Function `verify_registered()`**: Read the REGISTERED revision back: the image, each declared binding exactly
- **Function `repoint()`**: No docstring
- **Function `main()`**: No docstring

### `refresh_similarity_panel_t341b.py`
**Module Docstring:** T-341b — the similarity-panel REFRESH job + its receipt.
- **Function `panel_stats()`**: No docstring
- **Function `refresh()`**: Run the T-237 similarity stage, then write the receipt REGARDLESS of whether
- **Function `main()`**: No docstring

### `regen_spy_full_history_t167.py`
**Module Docstring:** T-2026-06-13-167 GAP 3 — regenerate data/processed/SPY_1d.csv with FULL history.
- **Function `fetch_deep_tr()`**: yfinance SPY on total-return basis (matches the existing file).
- **Function `compute_atr_prevclose()`**: Project convention: ATR = 14d rolling MEAN of True Range (min 14).
- **Function `main()`**: No docstring

### `regime_conditional_overlay_t220.py`
**Module Docstring:** T-220 — always-on vs regime-gated trend overlay (the SHAPE verdict for C).
- **Function `causal_p_crisis()`**: Frozen-HMM causal p_crisis: train on [start, train_end] (crisis-state =
- **Function `regime_label()`**: No docstring
- **Function `main()`**: No docstring

### `regime_ground_truth_deepwindow_t221.py`
**Module Docstring:** T-221 — regime ground-truth + defensive-behavior pre-spec for the deep-window
- **Function `main()`**: No docstring

### `regime_oos_loco_t172.py`
**Module Docstring:** T-172 — regime-detector leave-one-crisis-out OOS generalization test.
- **Function `build_deep_panel()`**: No docstring
- **Function `loco_fold()`**: No docstring
- **Function `main()`**: No docstring

### `regime_sleeve_sizer_t178.py`
**Module Docstring:** T-178 — dynamic MF-sleeve SIZER A/B vs always-on 20% (Step 2).
- **Function `main()`**: No docstring

### `registry_fail_closed_reversion_proof.py`
**Module Docstring:** edges.yml fail-closed unit — proof by reversion: revert ONE fix, run ONLY its locks, require FAIL.

### `registry_single_writer_reversion_proof.py`
**Module Docstring:** edges.yml single-writer unit — proof by reversion: revert ONE fix, run ONLY its locks, require FAIL.

### `repair_live_book_split_2026_11_05.py`
**Module Docstring:** Restate a LOCAL COPY of a live_book/v1 state file across a split it missed.
- **Class `RepairRefused`**: The repair cannot be PROVEN, so nothing is written.
- **Function `forbidden_data_roots()`**: Every ``data/`` this script must never write under: this checkout's, the MAIN
- **Function `parse_split()`**: No docstring
- **Function `derive_side()`**: The side a book held AFTER a day's rebalance, from that day's recorded
- **Function `load_feed_events()`**: The corroborating feed payload: the provider's corporate-actions response,
- **Function `restate()`**: Pure: (recorded state, splits, closes) → (restated state, table rows).
- **Function `main()`**: No docstring

### `reprice_lps_auction_t157.py`
**Module Docstring:** T-157: re-price T-135's LPS overnight harvest under the SHIPPED
- **Function `cost_per_day_decimal()`**: All channels in decimal daily return units (of capital).
- **Function `ann_ret_pct()`**: No docstring
- **Function `ann_vol_pct()`**: No docstring
- **Function `sharpe()`**: No docstring
- **Function `block_bootstrap_ann_ci()`**: No docstring
- **Function `account_views()`**: Roth (pre-tax) and taxable-IL (annual-netting approximation).
- **Function `main()`**: No docstring

### `rescore_b1_ey_exposure.py`
**Module Docstring:** scripts/rescore_b1_ey_exposure.py — POST-HOC exposure re-score of the two B-1 value signals.
- **Function `rescore()`**: No docstring
- **Function `forbid_network()`**: OFFLINE BY CONSTRUCTION, not by declaration. This script reads three local files (the
- **Function `main()`**: No docstring

### `rescore_rr1.py`
**Module Docstring:** RR-1 RE-SCORE driver — one cell, one arm, one record.
- **Function `main()`**: No docstring

### `reset_base_edges.py`
**Module Docstring:** scripts/reset_base_edges.py
- **Function `load_edges()`**: No docstring
- **Function `save_edges()`**: No docstring
- **Function `preview()`**: Return edge_ids that would be demoted.
- **Function `demote()`**: Mutate in place: active → candidate. Returns count.
- **Function `main()`**: No docstring

### `return_stack_arm_t296.py`
**Module Docstring:** T-296 RUN — return-stack (synthetic-RSST) composition arm (frozen pre-reg, N_trials+=1).
- **Function `m_ret()`**: No docstring
- **Function `aqr_tsmom_scaled()`**: AQR diversified TSMOM factor (monthly, excess-over-cash), scaled to DBMF vol.
- **Function `multi_expo_m()`**: monthly multi-speed long/flat: mean of (close > SMA(n months)) over {2,5,10}.
- **Function `sleeve()`**: EW multi-speed long/flat over the given leg monthly-return series; flat→cash; ER; txn.
- **Function `stats()`**: No docstring
- **Function `paired()`**: No docstring
- **Function `ddwin()`**: No docstring
- **Function `main()`**: No docstring

### `return_stack_basis_probe_t296.py`
**Module Docstring:** T-296 return-stack data-reality probe (reproduces the RSST synthetic basis finding).
- **Function `main()`**: No docstring

### `reviewer_liveness_sweep.py`
**Module Docstring:** reviewer_liveness_sweep.py — the independent reviewer's instrument (Agent R, director-approved 2026-09-18).
- **Class `FieldRow`**: No docstring
- **Class `LabelRow`**: No docstring
- **Function `scan_fields()`**: No docstring
- **Function `check_labels()`**: No docstring
- **Function `render()`**: No docstring
- **Function `main()`**: No docstring

### `rr1_paired_delta.py`
**Module Docstring:** RR-1 RE-SCORE — the pre-registered paired test on one before/after pair.
- **Function `sharpe()`**: No docstring
- **Function `sortino()`**: No docstring
- **Function `paired()`**: Every Δ is computed on the SAME resampled indices — that is what makes it paired.
- **Function `anchor()`**: No docstring
- **Function `feature()`**: No docstring
- **Function `main()`**: No docstring

### `rr1_window_vs_book.py`
**Module Docstring:** RR-1 RE-SCORE — window vs book, on series already recorded (N_trials 0).
- **Function `main()`**: No docstring

### `rr3_empirical_rho.py`
**Module Docstring:** RR-3 — the EMPIRICAL trial correlation: ρ̄, ONC clusters, and N_eff.
- **Function `discover_runs()`**: {run_id: {"snapshot": Path, "summary": Path|None, "campaign": str}}.
- **Function `census_md5()`**: No docstring
- **Function `trial_key()`**: THE trial identity used to dedupe determinism reps: md5 of the daily equity series as CSV
- **Function `daily_equity()`**: No docstring
- **Function `mean_offdiag()`**: No docstring
- **Function `bootstrap_rho()`**: No docstring
- **Function `onc_top()`**: López de Prado ONC (2020, MLAM snippet 4.2) — the PUBLISHED algorithm, recursive.
- **Function `onc_base_k()`**: Base-form cluster count. `sil_metric="precomputed"` scores the silhouette on the
- **Function `run()`**: No docstring
- **Function `main()`**: No docstring

### `rr3b_population_pass.py`
**Module Docstring:** RR-3 Option B — the population pass (pre-registered in the proposal's §8 before the pull).
- **Function `trial_keys()`**: {run_id: {"trial_key", "campaign", "source"}} for VALID runs — the same filters and the same equity
- **Function `campaign_tasks()`**: Task ids carried by a campaign prefix ('s3:foundry-t196' -> ['T-196']). Pre-stated rule, §8 item 3.
- **Function `run()`**: No docstring
- **Function `main()`**: No docstring

### `rr6a_gate4_size_skewed.py`
**Module Docstring:** R's F4 (RR-6a) — does Gate 4's sign-flip null hold its SIZE on skewed zero-mean streams?
- **Function `generate()`**: No docstring
- **Function `wilson()`**: No docstring
- **Function `run()`**: No docstring
- **Function `main()`**: No docstring

### `rr6a_reversion_proof.py`
**Module Docstring:** RR-6a proof by reversion: revert ONE fix, run ONLY its lock, require it to FAIL, restore + verify sha.

### `run.py`
*No public classes or functions found.*

### `run_autonomous_cycle.py`
- **Function `is_market_open()`**: Simple check: Mon-Fri, 9:30 AM - 4:00 PM EST.
- **Function `run_cycle()`**: No docstring

### `run_backtest.py`
**Module Docstring:** scripts/run_backtest.py
- **Function `run_backtest_logic()`**: Backward-compatible programmatic entry point for running a backtest.
- **Function `main()`**: No docstring

### `run_benchmark.py`
**Module Docstring:** Performance Benchmark
- **Function `profit_factor()`**: Gross profit / gross loss.
- **Function `max_consecutive()`**: Longest streak of consecutive winning (or losing) trades.
- **Function `avg_trade_duration()`**: Average holding period in bars (approximate from trade timestamps).
- **Function `per_edge_metrics()`**: Compute per-edge performance from trade log.
- **Function `spy_benchmark()`**: Compute SPY buy-and-hold metrics over the same period.
- **Function `print_scorecard()`**: Print a formatted performance scorecard.
- **Function `run_benchmark()`**: Run benchmark and return full report dict.
- **Function `main()`**: No docstring

### `run_c2_walkforward.py`
**Module Docstring:** scripts/run_c2_walkforward.py
- **Function `find_run_id()`**: No docstring
- **Function `build_filtered_run()`**: Copy the source run's trades + snapshots, filter out test_year rows,
- **Function `retrain_metalearner()`**: Invoke train_metalearner.py on the filtered run. Returns the
- **Function `backtest_year()`**: Backtest single-year window with the currently-loaded metalearner.
- **Function `attach_benchmarks()`**: No docstring
- **Function `main()`**: No docstring

### `run_combined_scorecard.py`
**Module Docstring:** scripts/run_combined_scorecard.py
- **Function `main()`**: No docstring

### `run_deterministic.py`
**Module Docstring:** scripts/run_deterministic.py
- **Function `md5()`**: No docstring
- **Function `canonical_md5()`**: MD5 of the CSV with per-run identifier columns (run_id, meta) excluded.
- **Function `save_anchor()`**: No docstring
- **Function `restore_anchor()`**: No docstring
- **Function `run_once()`**: No docstring
- **Function `main()`**: No docstring

### `run_diagnostics.py`
- **Function `run()`**: No docstring
- **Function `check_file()`**: No docstring

### `run_discovery_diagnostic.py`
**Module Docstring:** scripts/run_discovery_diagnostic.py
- **Function `main()`**: No docstring

### `run_discovery_diagnostic_standalone.py`
**Module Docstring:** scripts/run_discovery_diagnostic_standalone.py
- **Function `load_data_map()`**: Load slim ticker set from data/processed/*_1d.csv.
- **Function `emit_timeout()`**: No docstring
- **Function `main()`**: No docstring

### `run_diversified_futures_trend.py`
**Module Docstring:** Run the trend Phase-0 verdict on R2's 8-ETF diversified-futures basket
- **Function `run_sleeve_with_history()`**: Same as scripts.sleeve_phase0_verdict.run_sleeve, but also returns
- **Function `asset_class_contribution()`**: Sum of per-bar weighted returns, grouped by asset class.
- **Function `main()`**: No docstring

### `run_evaluator.py`
- **Function `main()`**: No docstring

### `run_evolution_controller_cycle.py`
**Module Docstring:** Run one EvolutionController cycle (Engine F).
- **Function `main()`**: No docstring

### `run_evolution_cycle.py`
- **Class `AutonomousEvolution`**: The Master Learning Loop.
  - `def __init__()`
  - `def run_cycle()`

### `run_falsifiable_spec.py`
**Module Docstring:** Capture falsifiable-spec results for the gauntlet architectural fix.
- **Function `build_candidate_spec()`**: No docstring
- **Function `load_data_map()`**: No docstring
- **Function `main()`**: No docstring

### `run_foundry_eval_t195.py`
**Module Docstring:** T-2026-06-17-195 — CORRECTED discovery eval harness for a valid foundry test.
- **Function `restore_clean_governor()`**: FIX 2a: restore the canonical 6-edge production book from the anchor.
- **Function `select_features()`**: Tier-A/B features, limited to `only` when given. FAILS CLOSED (RR-1 §6.6).
- **Function `foundry_record()`**: One sweep row from one `validate_candidate` result (or an `{"error": …}` row).
- **Function `main()`**: No docstring

### `run_healthcheck.py`
**Module Docstring:** Trading Machine - Unified Healthcheck Script
- **Function `run_cmd()`**: Run a shell command, stream output, and return success boolean.
- **Function `run_pytests()`**: Run only the high‑signal tests that verify portfolio math + controller logic.
- **Function `run_dev_backtest()`**: Run the small/fast dev backtest. User may later customize flags.
- **Function `run_invariants()`**: Perform core snapshot/trade invariants.
- **Function `main()`**: No docstring

### `run_isolated.py`
**Module Docstring:** scripts/run_isolated.py
- **Function `reset_module_globals()`**: Reset all registered cross-run-contaminating module globals.
- **Function `save_anchor()`**: Snapshot `data/governor/<file>` for every name in ISOLATED_FILES.
- **Function `restore_anchor()`**: Restore the full set of governor files from the anchor.
- **Function `isolated()`**: Context manager: restore anchor on entry, restore again on exit.
- **Function `enforce_canonical_data_feed()`**: A canonical/hermetic run REFUSES the yfinance fallback (ruling C-2, 2026-10-15).
- **Function `main()`**: No docstring

### `run_live.py`
*No public classes or functions found.*

### `run_multi_year.py`
**Module Docstring:** scripts/run_multi_year.py
- **Function `main()`**: No docstring

### `run_oos_validation.py`
**Module Docstring:** scripts/run_oos_validation.py
- **Function `sample_universe_b()`**: Mirror engines/engine_d_discovery/discovery.py::_load_universe_b
- **Function `find_run_id()`**: No docstring
- **Function `run_q1()`**: 2025 OOS on prod universe. Same costs, shifted window, reset governor.
- **Function `run_q2()`**: Universe-B (50 held-out tickers, seed=42) on same in-sample window.
- **Function `run_q3()`**: 2021-2024 IS on prod universe with production-equivalent ensemble.
- **Function `attach_benchmarks()`**: Add SPY / QQQ / 60-40 metrics over the same window.
- **Function `main()`**: No docstring

### `run_paper_cloud_day.py`
**Module Docstring:** T-186 — one paper day in the cloud (EventBridge → Fargate → here).
- **Class `_FailClosed`**: A [NN-FAIL-CLOSED] halt inside a strategy pipeline — carries the driver
  - `def __init__()`
- **Class `_AltdataSync`**: The run's two alt-data pulls (S3 -> local, read-only for trading).
  - `def __init__()`
  - `def ensure()`
- **Class `_AnyName`**: Stands in for the source_register module if it cannot even be imported: every
  - `def event_interpreter_problems()`
- **Class `_NullRegister`**: Stands in when the source register cannot be built: the run goes on, and the tail
  - `def __init__()`
  - `def arrived()`
  - `def read()`
  - `def outcome()`
  - `def raised()`
  - `def block()`
- **Function `main()`**: Run one cloud paper day. ``now``/``client``/``cloud``/``root`` are injectable

### `run_paper_day_t163.py`
**Module Docstring:** T-163 Part C — run ONE armed paper day end-to-end on the PAPER account.
- **Function `main()`**: No docstring

### `run_paper_day_t185.py`
**Module Docstring:** T-185 — a window-aware, calendar-aware, heartbeat-recording paper day.
- **Function `main()`**: No docstring

### `run_paper_loop.py`
- **Function `main()`**: No docstring

### `run_path2_revalidation.py`
**Module Docstring:** scripts/run_path2_revalidation.py
- **Function `write_config()`**: Edit alpha_settings.prod.json in place: set metalearner.enabled
- **Function `find_run_id()`**: No docstring
- **Function `trades_canon_md5()`**: No docstring
- **Function `attach_benchmarks()`**: No docstring
- **Function `run_q2_under_harness()`**: Single Universe-B (q2) backtest under isolated() context.
- **Function `run_single_year_under_harness()`**: Single-year prod-109 backtest under isolated() context.
- **Function `cell_runs()`**: No docstring
- **Function `task_c1()`**: No docstring
- **Function `build_filtered_run()`**: No docstring
- **Function `retrain_metalearner_on_fold()`**: No docstring
- **Function `task_c2()`**: No docstring
- **Function `main()`**: No docstring

### `run_path2_ub.py`
**Module Docstring:** Path-2 Universe-B driver — runs Q2 with optional metalearner override.
- **Function `sample_universe_b()`**: No docstring
- **Function `find_run_id()`**: No docstring
- **Function `run_q2_with_metalearner()`**: No docstring
- **Function `attach_benchmarks()`**: No docstring
- **Function `main()`**: No docstring

### `run_per_edge_isolation.py`
**Module Docstring:** scripts/run_per_edge_isolation.py
- **Function `main()`**: No docstring

### `run_per_ticker_oos.py`
**Module Docstring:** scripts/run_per_ticker_oos.py
- **Function `main()`**: No docstring

### `run_phase0b_foundry_discover_t193.py`
**Module Docstring:** T-2026-06-17-193 Phase-0b — the first HONEST test of the Foundry vocabulary.
- **Function `main()`**: No docstring

### `run_pm_desk.py`
**Module Docstring:** Run the PM desk — the model that manages a concentrated long-only stock book on paper.
- **Function `load_config()`**: No docstring
- **Function `resolve_universe()`**: S&P 500 members on ``as_of`` plus the configured ETFs. RAISES when the membership
- **Function `fetch_panel()`**: Completed daily closes (strictly before ``before``) for the universe, in chunks, via
- **Function `panel_lookback_days()`**: Far enough back to carry the whole record: the default, or to the first filed call
- **Function `called_symbols()`**: No docstring
- **Function `pick_mode()`**: Weekly review on the first call, on the configured weekday, or when the last review
- **Function `news_cutoff()`**: News is read up to the run's own clock — but a look back at an earlier date must not
- **Function `too_late_today()`**: Is it past the hour a call may still be made for today's close? Never on a weekend:
- **Function `build_governor()`**: No docstring
- **Function `run()`**: One desk run. Returns a small status dict; never places an order. ``save`` puts the
- **Function `report()`**: The record so far: the replayed book against SPY, and what is held.
- **Function `plan()`**: The orders the latest call implies for an account of ``equity`` holding
- **Function `main()`**: No docstring

### `run_rule_book.py`
**Module Docstring:** Run the rule book — the PM desk's no-model control (15 highest 12-1 momentum S&P 500
- **Function `load_config()`**: No docstring
- **Function `run()`**: One run. Files at most one call a calendar month, always for the last completed
- **Function `report()`**: The record so far against SPY — the same replay the PM desk's record uses, with
- **Function `compare()`**: The three records side by side — the PM desk, the rule book and SPY — over the SAME
- **Function `plan()`**: The orders the call in force implies — printed, never sent.
- **Function `main()`**: No docstring

### `run_shadow_paper.py`
- **Function `load_candidates()`**: Load 'Candidate' edges from the registry.
- **Function `run_shadow_session()`**: No docstring

### `run_short_term_reversal_3rep.py`
**Module Docstring:** scripts/run_short_term_reversal_3rep.py
- **Function `main()`**: No docstring

### `run_spinoff_gauntlet_t041b.py`
**Module Docstring:** scripts/run_spinoff_gauntlet_t041b.py
- **Function `main()`**: No docstring

### `run_str_3rep_t036.py`
**Module Docstring:** scripts/run_str_3rep_t036.py
- **Function `main()`**: No docstring

### `run_substrate_arms.py`
**Module Docstring:** scripts/run_substrate_arms.py
- **Function `hmm_patch()`**: Patch config/regime_settings.json to enable HMM Variant C, restore on exit.
- **Function `run_smoke()`**: Run 2021 Arm 1 single rep and check zero-trade kill condition.
- **Function `run_full()`**: Run both arms end-to-end. Optionally do smoke gate first.
- **Function `main()`**: No docstring

### `run_trend_wider_universe.py`
**Module Docstring:** Run the trend Phase-0 verdict on the wider universe (all 722 tickers
- **Function `main()`**: No docstring

### `run_vol_target_arms_full.py`
**Module Docstring:** scripts/run_vol_target_arms_full.py
- **Function `vol_target_patch()`**: Patch risk_settings.json to enable/disable vol-targeting, restore on exit.
- **Function `run_full()`**: No docstring
- **Function `main()`**: No docstring

### `screen_features_t150.py`
**Module Docstring:** scripts/screen_features_t150.py
- **Function `load_returns()`**: No docstring
- **Function `mi_with_nulls()`**: Pooled MI per feature vs forward return, with circular-shift nulls.
- **Function `main()`**: No docstring

### `secondary_basis_check_t285.py`
**Module Docstring:** T-285 — basis-check the SECONDARY's bond/gold 2x legs vs REAL 2x ETFs (UGL 2x gold, UBT 2x 20yr tsy),
- **Function `spy_close()`**: No docstring
- **Function `cser()`**: No docstring
- **Function `macro()`**: No docstring
- **Function `yf_close()`**: No docstring
- **Function `cash_on()`**: No docstring
- **Function `synth2x()`**: No docstring
- **Function `basis()`**: No docstring
- **Function `ens_frac()`**: No docstring
- **Function `leg_ret()`**: No docstring
- **Function `stats()`**: No docstring
- **Function `combine()`**: No docstring

### `sleeve_phase0_verdict.py`
**Module Docstring:** Sleeve Phase-0 verdict harness — drives a Sleeve through a measurement-
- **Function `run_sleeve()`**: Run the sleeve through a sequence of rebalance dates. Returns
- **Function `run_trend_verdict()`**: No docstring
- **Function `run_moonshot_verdict()`**: No docstring
- **Function `main()`**: No docstring

### `smallcap_insider_t265_b2.py`
**Module Docstring:** scripts/smallcap_insider_t265_b2.py — B-2 (T-381) insider-buying clusters on the T-265 panel.
- **Function `bad_field_lines()`**: Lines whose tab count differs from the header's (too many OR too few fields — pandas
- **Function `strict_parse()`**: Parse; a non-empty raw value that does not parse HALTS (never coerced to NaN).
- **Function `scan_zips()`**: All P/A original-Form-4 non-derivative rows (2006q1-2026q1), one quarter at a time.
- **Function `routine_from_year()`**: Y* per (owner, issuer): the first calendar year in which the insider is ROUTINE — they
- **Function `count_rows()`**: Rows that count toward a cluster. tenb51: 'base' (AFF or footnote) | 'no_pre2023_fn'.
- **Function `detect_clusters()`**: PIT clusters with a cool-off of one live event per issuer (A1.5 / §4.2).
- **Function `event_path()`**: Daily returns k=1..n_days after the entry close at calendar index e. Alive: the change in
- **Function `build_events()`**: No docstring
- **Function `attach_paths()`**: Per event and D: the daily return path (up to 126 days, truncated at the calendar end).
- **Function `car_table()`**: No docstring
- **Function `study_stats()`**: Event-study statistics. Too few cohorts: the GATE halts (NotEvaluable propagates); a
- **Function `simulate_book()`**: Daily calendar-time EW book; positions enter at the entry close, earn days 1..126, exit at
- **Function `monthly_from_daily()`**: No docstring
- **Function `form4_census_observed()`**: §3.5/§3.6 counts with census_form4.py / census_join.py definitions (priced = a file with
- **Function `main()`**: No docstring

### `smallcap_momentum_gauntlet_t249.py`
**Module Docstring:** T-249 small-cap 12-1 momentum gauntlet — gross vs HONEST small-cap cost. Survivor-biased universe (upper bound).
- **Function `load_monthly()`**: Return (month-end close Series, month-end trailing dollar-ADV Series) or None.
- **Function `run()`**: No docstring
- **Function `stats()`**: No docstring

### `smallcap_momentum_t265_b2.py`
**Module Docstring:** scripts/smallcap_momentum_t265_b2.py — B-2 (T-381) small-cap 12-1 momentum on the T-265 panel.
- **Function `formation_frame()`**: Every segment's signal / ADV / tradability at formation month-end me[i].
- **Function `select_decile()`**: No docstring
- **Function `holding_returns()`**: Per-name return over (me[i], me[i+1]]; a death inside the month takes D at its last
- **Function `run_arm()`**: Monthly net returns of one arm over the formation list (drifted-weight turnover).
- **Function `build_formations()`**: No docstring
- **Function `per_year()`**: No docstring
- **Function `main()`**: No docstring

### `smallcap_pead_pilot_t265.py`
**Module Docstring:** T-265 — survivorship-complete small-cap panel + PEAD low-coverage event-study pilot.
- **Function `stage_edgar()`**: No docstring
- **Function `stage_map()`**: No docstring
- **Function `stage_prices()`**: No docstring
- **Function `stage_study()`**: No docstring
- **Function `stage_announce()`**: No docstring

### `smallcap_t265_b2_common.py`
**Module Docstring:** scripts/smallcap_t265_b2_common.py — shared machinery for the B-2 (T-381) harnesses.
- **Class `Halt`**: A fail-closed stop ([NN-FAIL-CLOSED]): the harness exits 2 and writes no headline.
- **Class `NotEvaluable`**: Too few observations for a statistic. Halts on the gate path; descriptive cells catch it.
- **Class `Segment`**: No docstring
- **Function `enforce_census()`**: §4.5: every declared count must equal its recomputation; any mismatch (or a missing
- **Function `write_census_check()`**: No docstring
- **Function `env_pin_violations()`**: No docstring
- **Function `load_twin()`**: No docstring
- **Function `market_calendar()`**: Trading days of the SPY TR twin (prereg §4.1).
- **Function `twins_on()`**: SPY / IWM / BIL TR closes on the calendar; any gap HALTS.
- **Function `month_ends()`**: No docstring
- **Function `file_census()`**: Per-file census, computed EXACTLY as census_prices.py / census_zerovol.py /
- **Function `split_segments()`**: Traded bars only; split where the census_splice gap (market days without a trade between
- **Function `load_universe()`**: Every T-265 price file -> segments, with the A1.2 recount (HALT on mismatch).
- **Function `price_census_observed()`**: The §3.3 counts from the per-file census, with the census scripts' definitions.
- **Function `price_matrices()`**: (traded close on the calendar, 20-day median dollar ADV on the calendar). ADV counts a
- **Function `side_cost()`**: Per-side cost by ADV bucket; ADV missing or < $20M -> the micro rate (A1.3).
- **Function `boot()`**: Project-standard moving-block bootstrap on the MONTH INDICES (auto block length).
- **Function `dlogw()`**: Δ log terminal wealth of (75% SPY + 25% arm) vs 100% SPY, or vs (75% SPY + 25% bench).
- **Function `sharpe_fn()`**: No docstring
- **Function `sortino_fn()`**: No docstring
- **Function `max_dd()`**: No docstring
- **Function `cagr()`**: No docstring
- **Function `nw_mean_t()`**: Mean and Newey-West (Bartlett, statsmodels HAC) t of a series' mean.
- **Function `nw_alpha()`**: Intercept (x12, annualized) and slope of y on [1, x] with HAC t (A1.6 diagnostics).
- **Function `arm_block()`**: Standalone + satellite statistics for one monthly arm on one paired bootstrap draw.
- **Function `satellite_label()`**: A1.6 binding labelling rule.
- **Function `r12()`**: No docstring
- **Function `canonical_md5()`**: No docstring
- **Function `write_results()`**: No docstring

### `special_situations_monitor_t277.py`
**Module Docstring:** scripts/special_situations_monitor_t277.py
- **Function `scan()`**: No docstring
- **Function `persist()`**: No docstring
- **Function `main()`**: No docstring

### `spot_basket_extended_sweep_t115.py`
**Module Docstring:** T-115 — extend the T-112 spot-basket sweep to {25%, 30%} on the deep
- **Function `main()`**: No docstring

### `spot_sleeve_closeout_analysis_t128.py`
**Module Docstring:** T-128 spot-sleeve close-out analysis — the definitive 16/26-yr integrated A/B.
- **Function `fetch_snapshots()`**: No docstring
- **Function `daily_returns()`**: No docstring
- **Function `sharpe()`**: No docstring
- **Function `cagr()`**: No docstring
- **Function `max_drawdown()`**: No docstring
- **Function `year_return()`**: No docstring
- **Function `block_bootstrap_ci()`**: Block bootstrap on the DIFFERENCE series; returns (ci_low, ci_high)
- **Function `analyze()`**: No docstring
- **Function `main()`**: No docstring

### `spot_sleeve_cloud_ab_spec_t121.py`
**Module Docstring:** T-121 cloud A/B spec for the spot sleeve integration — full 16/26-yr.
- **Function `write_spec_json()`**: No docstring
- **Function `verify_locally()`**: Pre-flight check: confirm both arms produce different canon md5s
- **Function `launch_to_cloud()`**: NOT IMPLEMENTED in this branch — cloud submit holds for T-109 image.
- **Function `main()`**: No docstring

### `start_stack.py`
- **Function `run_background()`**: No docstring
- **Function `main()`**: No docstring

### `strategy_riskparity_frontier_t248.py`
**Module Docstring:** T-248 strategy-level risk-parity frontier — naive vs HRP over {base, trend} vs robos.
- **Function `load_close()`**: No docstring
- **Function `etf_rets()`**: No docstring
- **Function `robo_returns()`**: No docstring
- **Function `base_returns()`**: No docstring
- **Function `maxdd()`**: No docstring
- **Function `cagr()`**: No docstring
- **Function `sortino_ci()`**: No docstring
- **Function `updown()`**: No docstring
- **Function `main()`**: No docstring

### `submit_arms_campaign.py`
**Module Docstring:** scripts/submit_arms_campaign.py
- **Class `Cell`**: No docstring
  - `def cell_id()`
  - `def s3_prefix()`
  - `def year_int_for_legacy()`: Return integer year iff the window is a single calendar year
  - `def submit()`: Submit one Batch job for this cell. Returns the AWS job ID.
- **Function `aws()`**: Run an AWS CLI command via the `archondex` profile + `us-east-1`.
- **Function `load_spec()`**: Load + validate the campaign spec JSON, then run the two gates.
- **Function `enforce_substrate_gate()`**: The substrate gate (P2/P3 + the anchor registry), in the agreed order (a)→(e).
- **Function `build_cells()`**: Build the list of cells from spec. Desugars `years` to single-year
- **Function `build_canary_cells()`**: 3-rep single-year canary on the spec's first arm.
- **Function `check_canary()`**: True if all canary canons are present and identical.
- **Function `submit_all()`**: Submit cells in parallel (Batch handles N concurrent submits fine).
- **Function `poll_until_terminal()`**: Poll Batch describe-jobs until all cells reach SUCCEEDED or FAILED.
- **Function `fetch_manifests()`**: Pull per-cell manifest.json from S3 for cells that SUCCEEDED.
- **Function `write_summary()`**: The CSV + JSON summary; the JSON carries the substrate gate's record (`substrate_gate`:
- **Function `main()`**: No docstring

### `submit_foundry_eval_t196.py`
**Module Docstring:** T-196 foundry-eval cloud submit. Runs D's BAKED run_foundry_eval_t195.py
- **Function `submit()`**: No docstring

### `submit_substrate_run.py`
**Module Docstring:** scripts/submit_substrate_run.py
- **Class `Cell`**: No docstring
- **Function `aws()`**: Run an AWS CLI command via the `archondex` profile in `us-east-1`.
- **Function `submit()`**: Submit one Batch job for this cell.
- **Function `poll_once()`**: Update status on every non-terminal cell with one describe-jobs call.
- **Function `fetch_manifest()`**: Pull the entrypoint-written manifest from S3 to populate canon_md5 etc.
- **Function `main()`**: No docstring

### `substrate_arms_analytics.py`
**Module Docstring:** scripts/substrate_arms_analytics.py
- **Function `load_records()`**: No docstring
- **Function `daily_returns_for_run()`**: No docstring
- **Function `concat_arm_returns()`**: Concatenate daily returns from rep 1 of each year for an arm.
- **Function `per_arm_headline()`**: No docstring
- **Function `bootstrap_arm()`**: No docstring
- **Function `per_edge_attribution()`**: Per-arm per-edge realized PnL aggregated across years (rep 1 only,
- **Function `correlation_matrix()`**: Daily-PnL Pearson correlation matrix using rep-1 of each year, concatenated.
- **Function `verdict_bucket()`**: Apply spec verdict framing to (Arm 1, Arm 2) headline Sharpes.
- **Function `render_markdown()`**: No docstring
- **Function `build()`**: No docstring
- **Function `main()`**: No docstring

### `sweep_cap_recalibration.py`
**Module Docstring:** scripts/sweep_cap_recalibration.py
- **Function `snapshot_lifecycle_state()`**: Copy lifecycle/governor files into _cap_recal_anchor/. Idempotent.
- **Function `restore_lifecycle_state()`**: Restore lifecycle/governor files from _cap_recal_anchor/.
- **Function `patched_configs()`**: Patch alpha_settings.prod.json + regime_settings.json with the
- **Function `find_run_id()`**: No docstring
- **Function `run_one()`**: Run a single 2025 Q1 OOS under the given preset.
- **Function `main()`**: No docstring

### `sync_docs.py`
- **Function `parse_file()`**: No docstring
- **Function `render_index()`**: The index.md content `sync_directory` WOULD write for `dir_path`: the hand-written top half
- **Function `sync_directory()`**: No docstring
- **Function `drifted()`**: The index files whose committed content differs from what a sync would write — the drift a

### `sync_edge_registry.py`
**Module Docstring:** scripts/sync_edge_registry.py — the ONE explicit step that persists what the edge modules register.
- **Class `SyncReport`**: No docstring
  - `def changes_file()`
  - `def lines()`
- **Function `auto_registering_modules()`**: Bare module names under the edges package whose module-level code calls `.ensure(` — the
- **Function `network_dead_ended()`**: By construction: while the edge modules import, no socket can be created.
- **Function `collect_registrations()`**: Import `modules` (bare names under the edges package) with the network dead-ended and return
- **Function `sync()`**: Merge every auto-registering module's registration into `registry_path` and write it through
- **Function `main()`**: No docstring

### `system_validity_check.py`
- **Function `run_system_check()`**: No docstring

### `t139_fixture_data.py`
**Module Docstring:** Frozen T-139 fixture — REAL closes from data/processed/<T>_1d.csv,

### `t315_static_cost_rerun_t399.py`
**Module Docstring:** T-399 — the defect-corrected re-run of T-315 (static un-gated leverage), ORIGINAL beside CORRECTED.
- **Class `T399Halt`**: A fail-closed halt in the measurement path. Never caught inside the runner.
- **Function `static_arm_as_published()`**: THE DEFECT, REPRODUCED ON PURPOSE for the ORIGINAL column: the 0.51 bp cost on EVERY bar.
- **Function `blend_arm()`**: S1: hold (2-L) of the 1x fund and (L-1) of the 2x fund; SSO's ER on the SSO slice only.
- **Function `b5_cash_argument()`**: S2: the `cash` argument that makes lev_daily's `(cash + SPREAD/TD)` equal B-5's daily charge,
- **Function `paired_boot()`**: oc.paired_dw's draws EXACTLY (same generator, same order, same np.prod), returning the frozen
- **Function `span_years()`**: Calendar years from the first to the last bar (the convention of T-311's `cagr`).
- **Function `arm_stats()`**: Terminal wealth, CAGR, MaxDD, d(log growth)/yr vs the bar and (boot=True) the frozen paired CI.
- **Function `accumulate()`**: The July race, verbatim (offense_campaign_t312_t315.main.accumulate is nested, so it is copied).
- **Function `crisis_1929()`**: The July 1929 read: drawdown and trough from $10,000 over 1929-09..1932-07, years to recover.
- **Function `run()`**: Every table of amendment A1.4 and A1.5, then the fail-closed acceptance check.
- **Function `acceptance()`**: The reproduced ORIGINAL must equal the published record, and S1 at 2.0x must equal the corrected
- **Function `tables_md()`**: The result dict as markdown tables (headline first, then S1 and S2, each labelled).
- **Function `main()`**: Run once and write results.json + tables.md under <out>/run_<tag>/; print the result md5.

### `t398_independent_recompute.py`
**Module Docstring:** T-398 — an INDEPENDENT recomputation of the decision cell from the raw snapshot files.
- **Function `main()`**: No docstring

### `t398_stacked_trend_overlay.py`
**Module Docstring:** T-398 — a buy-and-hold stacked trend overlay (100 % equity + trend, the RSST structure) vs 1x
- **Class `T398Halt`**: A fail-closed halt in the measurement path. Never caught inside the harness.
- **Class `Panel`**: Everything the measurement reads, built once from the md5-verified snapshot.
  - `def __init__()`: The measurement always calls Panel() — the md5-verified snapshot, B-5's financing base and
  - `def excess()`: §4.1: x_f = r_f − c + ER_f/252 (cash subtracted ONCE; the fund's own fee added back).
  - `def composite()`: Equal-weight mean of member excess returns per equity-calendar day, and the member count.
  - `def window()`
- **Function `er_unit_from_spy()`**: A1.1-2: the ER field's units are fixed by SPY's value in the same field.
- **Function `convert_er()`**: Metadata ER -> decimal, or None when unusable (outside [0.20 %, 5.00 %], A1.1-2).
- **Function `cmd_meta()`**: One-time metadata fetch: BEFORE any price (R-10). Stores the provider's output raw.
- **Function `read_meta()`**: No docstring
- **Function `meta_table()`**: The mechanical reading of the metadata (A1.1-2). Prints what amendment 2 freezes.
- **Function `cmd_meta_table()`**: No docstring
- **Function `cmd_fetch()`**: One-time price fetch + byte copies of the pinned inputs. Refuses before amendment 2.
- **Function `verify_snapshot()`**: E4: every pinned input and every snapshot file matches its md5, or HALT.
- **Function `load_px()`**: No docstring
- **Function `load_actions()`**: No docstring
- **Function `equity_calendar()`**: No docstring
- **Function `have_prices()`**: No docstring
- **Function `distribution_dates()`**: No docstring
- **Function `integrity_flags()`**: A1.1-12, exactly. Returns one dict per flag; never fixes anything.
- **Function `cmd_integrity()`**: D1-D4 on every candidate with prices. An unruled flag on a candidate HALTS (exit 2).
- **Function `cmd_record_rulings()`**: Amendment 3, ruling 1: the director accepted every flag as-is. One entry per flag in the
- **Function `cmd_screen()`**: S3 (A1.1-10): ONE yfinance fund-screen call on the category; the response is stored raw.
- **Function `financing_base()`**: B-5 §5.1 unchanged: the H.15 3-month bill (money-market-converted) to 2018-04-02, SOFR from
- **Function `member_returns()`**: A1.1-4/5: Adj Close on the equity calendar from first to last price, forward-filled inside;
- **Function `equity_sleeve()`**: No docstring
- **Function `stacked_sleeve()`**: R^S = e + (x − h_surv/252) − s·Δcal/360 − ER_S/252. x is already an EXCESS return, so no cash
- **Function `arm_returns()`**: +100 %: the stacked sleeve. +50 % / +25 %: two drifting sleeves reset at each month-end,
- **Function `honest_n()`**: No docstring
- **Function `mbl_line()`**: No docstring
- **Function `ratio_ci()`**: [NN-SHARPE-CI]: a Sharpe or an IR with its block-bootstrap interval, from
- **Function `cell()`**: One arm on one window: Δ log wealth with the three bootstraps, wealth stats, IR, MBL.
- **Function `curve()`**: §8.5: Δ per year at each spread 0..400 bp with the SAME draws (monotone by construction).
- **Function `worst_rolling()`**: No docstring
- **Function `drought()`**: Longest stretch with cumulative Σd below its running maximum, and the deepest point below.
- **Function `span_sum()`**: No docstring
- **Function `find_episodes()`**: A1.1-9: stretches between successive all-time highs of the benchmark's wealth whose deepest
- **Function `paired_corr_boot()`**: Pearson correlation with a PAIRED moving-block bootstrap: both series are drawn at the same
- **Function `episode_table()`**: No docstring
- **Function `accumulation()`**: A1.1-14: $10k at the base date; $5k at the close before the first trading day of each later year.
- **Function `load_aqr()`**: No docstring
- **Function `monthly_block()`**: A1.1-8: the AQR arm on the months of the window, the composite's monthly excess, h_L, V3.
- **Function `transport_reading()`**: §10, pre-named. Closing rows read h_L alone; the surviving row reads h_L + h_surv.
- **Function `gates_payload()`**: No docstring
- **Function `check_bindings()`**: MINOR-9a: `run` does not trust gates.json / integrity.json by existence. Each must have been
- **Function `cmd_gates()`**: No docstring
- **Function `cmd_smoke()`**: Mechanics on the FIRST 12 months of each window. Booleans and counts only.
- **Function `composite_stats()`**: No docstring
- **Function `window_block()`**: All arms on one window. `full` adds the curve, §8.4, the regime split and the scorecard.
- **Function `sensitivity()`**: One sensitivity on the +100 % arm (A1.1-10). A composite with fewer than three members on
- **Function `b5_quoted()`**: Level 3: B-5's arm (iv) results, QUOTED from its results file (never re-run).
- **Function `cmd_run()`**: No docstring
- **Function `sensitivity_spread_zero()`**: Reported (§5.1): the decision cell at s = 0 instead of 50 bp.
- **Function `fund_family()`**: A fund's name without its trailing share-class token (S3's 'one share class per fund').
- **Function `s3_selection()`**: S3, mechanically: every fund family the screen returns that the decision composite does not
- **Function `cmd_fetch_s3()`**: S3 only: prices for the additional fund families the one screener call returned. Once.
- **Function `screener_sensitivity()`**: S3: the decision composite plus one share class of every additional fund family the one
- **Function `compare_runs()`**: File-for-file md5 comparison of two run directories. Identical only if both hold the same
- **Function `cmd_determinism()`**: Prereg §18: runs A and B must match by md5, file for file, or the harness exits non-zero.
- **Function `since_start_frame()`**: Relative wealth SINCE THE WINDOW START (cumulative Σd), as opposed to relative to the arm's
- **Function `share_behind()`**: No docstring
- **Function `cmd_probes()`**: POST-HOC DESCRIPTIONS requested by the independent review (round 1). NOT pre-registered, NOT a
- **Function `cmd_btop50_get()`**: One GET to barclayhedge.com with a generic client name and no contact detail; the response
- **Function `main()`**: No docstring

### `t409_real_money_home.py`
**Module Docstring:** T-409 — where the owner's real money should sit: an after-tax household decision study.
- **Class `InputError`**: A load-bearing input is missing, unparseable, stale or md5-mismatched. The run halts.
- **Class `ControlFailed`**: A positive control did not reproduce its published number. The run halts.
- **Class `Owner`**: Owner facts (2026-11-20 answers) and labelled defaults; real 2026 dollars.
- **Class `Config`**: No docstring
- **Class `LotBook`**: Tax lots of one fund in the taxable account. All lots share the fund's price-only index.
  - `def __init__()`
  - `def buy()`
  - `def value()`
  - `def gain()`
  - `def live()`
  - `def sell_hifo()`: Highest basis per share first (the lowest gain per dollar sold).
  - `def harvest()`: Realise every lot whose value is >= theta below its basis; the replacement keeps the shares.
  - `def realize_gains_prorata()`: The robo's sell-and-rebuy: `frac` of every lot is sold and immediately rebought. A gain lot realises
  - `def realize_lt_gains_upto()`: Sell long-term gain lots, largest gain per dollar first, until `room` of gain is realised.
- **Class `TaxYear`**: No docstring
- **Class `Arm`**: No docstring
- **Class `PathInputs`**: One path: monthly arrays of length T (months), plus derived price-only indices.
- **Class `ArmResult`**: No docstring
- **Class `Progress`**: Arm-path progress on stderr. Never part of the results.
  - `def __init__()`
  - `def add()`
- **Function `md5_of()`**: No docstring
- **Function `require_file()`**: No docstring
- **Function `read_manifest()`**: No docstring
- **Function `load_french_daily()`**: Ken French daily factors -> DataFrame[mkt_rf, rf] in decimals, DatetimeIndex. Sentinels halt.
- **Function `load_cpi()`**: No docstring
- **Function `load_dividend_yield()`**: Shiller D/P (annual) by month from the repo CSV; carried forward past the last dividend, capped.
- **Function `accrual_fractions()`**: Per-bar year fractions (fee basis 365.25, financing basis 360). 'bar252' reproduces T-315.
- **Function `levered_fund_returns()`**: Daily-reset L-x fund: L*gross - (L-1)*(financing + spread) - ER, all per bar.
- **Function `year_change_mask()`**: True on the first bar and on the first bar of each later calendar year (positional, T-399).
- **Function `control_t399()`**: T-399 corrected static 2x on T-306 D-B, $10k, frozen T-315 conventions (bar252, add-back).
- **Function `robo_daily()`**: Monthly-rebalanced proxy (T-287 robo_clean): legs net of ER, cash at the bill, 1.5 bp turnover.
- **Function `accumulate_annual()`**: Contribute each January (first bar of each calendar year from `start`), compound daily.
- **Function `control_t287()`**: T-287 canonical: buy-hold SPY TR and the schwab_like proxy, $7k each January from 2000-10-30.
- **Function `run_controls()`**: Both controls must reproduce to within $1; otherwise HALT before any arm is computed.
- **Function `build_monthly_panel()`**: Daily funds compounded to calendar months. Columns are monthly simple returns unless named.
- **Function `apply_belief()`**: Shift the arithmetic equity return by h per year of calendar time, scaled by each fund's exposure.
- **Function `stationary_bootstrap()`**: Politis-Romano stationary bootstrap of month indices (circular), shape (n_paths, length).
- **Function `bracket_tax()`**: Ordinary federal tax on `taxable` with 2026 single brackets scaled by the CPI index `idx`.
- **Function `annual_tax()`**: Incremental tax caused by the taxable account in one year (nominal), Form 1040 order.
- **Function `zero_rate_room()`**: Largest extra long-term gain this year that adds no federal tax (income tax + NIIT), found by bisection
- **Function `make_path()`**: No docstring
- **Function `roth_contribution()`**: Real Roth contribution in January of 0-based year `year0` (prereg rev. 5 §2).
- **Function `contribution_schedule()`**: Real contributions per month (taxable, Roth) and the real PV of all contributions after month t.
- **Function `phase_of()`**: No docstring
- **Function `wages_of()`**: No docstring
- **Function `simulate()`**: Run one arm on one path, month by month (nominal dollars; reported in real 2026 dollars).
- **Function `liquidation_tax()`**: The year-40 sale of every taxable lot, taxed through `annual_tax` (20 % bracket and NIIT included)
- **Function `panel_arrays()`**: No docstring
- **Function `run_paths()`**: No docstring
- **Function `summarize()`**: Bootstrap paths carry Monte Carlo SEs and probabilities. Overlapping historical cohorts are NOT
- **Function `cohort_index_paths()`**: Every pre-registered January start must fit the panel; one that does not HALTS (never a silent skip).
- **Function `choose()`**: The owner's rule (prereg rev. 5 §3.4), per decision.
- **Function `static_mix_returns()`**: No docstring
- **Function `gate_and_sortino()`**: No docstring
- **Function `load_jst()`**: No docstring
- **Function `jst_cohorts()`**: Per JST country: 40-year cohorts of household 1x vs annual-reset leverage (pre-tax, uncapped by Roth
- **Function `us_reset_calibration()`**: On the L1 panel: the same household rule with the daily-reset SSO blend (monthly steps, January
- **Function `decision_rows()`**: Every row name `--decision-row` may take; the pair is offered only if both of its rows are run.
- **Function `check_decision_row()`**: No docstring
- **Function `resolve_pair()`**: Read each decision in both rows. Agreement is the choice; disagreement is the default arm, flagged. The
- **Function `arm_path_total()`**: How many arm-paths `study` runs for `cfg` (the runtime is this times roughly 5-9 ms).
- **Function `main_tree_of()`**: The main working tree behind `tree`: itself if it is one, the owner of a linked worktree, else None.
- **Function `guarded_data_dirs()`**: Every data/ tree the run may not write under: the control root's, this checkout's, and the main tree's
- **Function `logw()`**: No docstring
- **Function `study()`**: No docstring
- **Function `canonical_md5()`**: No docstring
- **Function `independent_ref_terminal()`**: REF re-derived without the study's lot book, tax engine or schedule code. Valid only with zero
- **Function `control_study_path()`**: The study's own path (French loader -> monthly panel -> simulate -> lots -> annual_tax at the final
- **Function `cmd_run()`**: No docstring
- **Function `print_summary()`**: No docstring
- **Function `cmd_fetch()`**: No docstring
- **Function `main()`**: No docstring

### `t415_e2_coverage_census.py`
**Module Docstring:** scripts/t415_e2_coverage_census.py
- **Class `CensusError`**: A load-bearing input is missing or a control failed. Never degrade to a plausible count.
- **Class `Inputs`**: No docstring
  - `def membership()`
  - `def calendar_csv()`
  - `def processed_dir()`
  - `def t265_dir()`
  - `def calendar_pinned()`
  - `def panel_8k()`
  - `def live_tickers()`
  - `def form345_glob()`
  - `def wiki_html()`
  - `def wanted_csv()`
  - `def firstrate_csv()`
- **Class `BarIndex`**: Dates with a usable bar (close > 0, volume > 0) per ticker, per coverage mode.
  - `def processed_file()`
  - `def t265_file()`
  - `def dates()`
- **Function `require()`**: No docstring
- **Function `md5_file()`**: No docstring
- **Function `md5_manifest()`**: md5 over sorted 'name:md5' lines — one pin for a directory's files actually read.
- **Function `load_calendar()`**: No docstring
- **Function `load_membership()`**: No docstring
- **Function `load_issuer_symbols()`**: (sym, cik, first, last, n) from every Form 345 SUBMISSION table on disk.
- **Function `normalize_symbol()`**: No docstring
- **Function `load_live_maps()`**: No docstring
- **Function `member_cik()`**: The CIK filing Forms 3/4/5 under this symbol around the membership interval (most filings).
- **Function `resolve_candidates()`**: (own-ticker candidates, successor candidates, identity status) for one member interval.
- **Function `departure_kind()`**: No docstring
- **Function `classify_reason()`**: No docstring
- **Function `load_changes()`**: No docstring
- **Function `interval_coverage()`**: One row per (member interval, calendar year) with member-days and covered days per mode.
- **Function `pct()`**: No docstring
- **Function `coverage_by_year()`**: No docstring
- **Function `coverage_by_kind()`**: No docstring
- **Function `window_summary()`**: No docstring
- **Function `earnings_events()`**: Deduped earnings releases with the first trading day the market can react on.
- **Function `predict()`**: Each release at date d predicts the same-quarter release at d + 364, rolled to a trading day.
- **Function `prediction_census()`**: How far "last year's release + 364 days" lands from the actual release, in TRADING days.
- **Function `calendar_crosscheck()`**: 8-K reaction days against the pinned vendor calendar (`earnings_dates_pinned`, 2008+):
- **Function `week_ends()`**: No docstring
- **Function `announcers_per_week()`**: Distinct PIT members whose predicted reaction day falls in (week_end[i-1], week_end[i]].
- **Function `weeks_summary()`**: No docstring
- **Function `dated_member_share()`**: No docstring
- **Function `departed_cik_share()`**: No docstring
- **Function `firstrate_unlock()`**: Weekdays of under-covered wanted-list members a FirstRate `-DELISTED` series would reach
- **Function `positive_controls()`**: Known answers on this module's own code path. A miss HALTS the census.
- **Function `refuse_data_path()`**: The census never writes into any data tree (the worktree's, the main checkout's, or --data-root).
- **Function `run()`**: No docstring
- **Function `main()`**: No docstring

### `t447_bet_candidates.py`
**Module Docstring:** T-447 — may the damped offense (T-298) or the 5 % bitcoin leg (T-272) be opened as a labelled paper BET?
- **Class `T447Halt`**: A fail-closed halt in the measurement path. Never caught inside this module.
- **Class `FreezeGuard`**: The study was started without the frozen pre-registration.
- **Class `Funds`**: Daily returns of the three things held: the 1x fund (also THE BAR), the 2x fund, and cash.
- **Class `Market`**: No docstring
- **Function `file_hash()`**: No docstring
- **Function `check_freeze()`**: The prereg must say FROZEN and its SHA-256 must be the one named on the command line.
- **Function `check_out()`**: Never under a data/ tree, never over an earlier run.
- **Function `pointed_at()`**: The imported engines read data/ under their own checkout; point them at `data_root` and put them back.
- **Function `require()`**: No docstring
- **Function `check_inputs()`**: Every file this study reads, by md5. A stale or rebuilt file halts here, before a return is parsed.
- **Function `exposure_target()`**: T-284/T-298's target exposure: 2 x the share of the three averages the close is above, held `lag` bars
- **Function `damp()`**: T-298: cut at once, add only when the target is more than `band` above what is held.
- **Function `make_funds()`**: fee="splice" (the study): the 1x fund's fee is taken out once, and the 2x fund levers the index before that
- **Function `weights()`**: Dollars in the 1x and the 2x fund per dollar of wealth; the rest is cash.
- **Function `trade_costs()`**: Slippage per bar. legs="both" (the study): every dollar traded in either fund. legs="t312" (controls): the
- **Function `audit_costs()`**: T-315 charged a yearly cost every day and nothing noticed. Cost may fall only on a bar where the exposure
- **Function `arm_returns()`**: Daily net return of holding exposure `e`: cash below 1x, a 1x/2x mix above.
- **Function `log_gap()`**: Daily log-growth difference on identical bars.
- **Function `interval()`**: d(log growth) a year with the project's block bootstrap (MetricsEngine.bootstrap_distribution, moving
- **Function `rolling()`**: Every `years`-long window that starts on the first bar of a month and fits inside the series.
- **Function `describe()`**: No docstring
- **Function `turnover()`**: No docstring
- **Function `load_market()`**: T-306 equity and cash through T-311's loader (calendar guard asserted). The last bar must be the frozen one.
- **Function `haircut_market()`**: The same market with `a_year` less equity return. The price is rebuilt, so the trend rule sees it too.
- **Function `build()`**: The damped arm, its undamped parent and the bar on every bar where the rule is defined. The exposure is
- **Function `cut()`**: No docstring
- **Function `read()`**: The two differences with intervals, and the description of the three series.
- **Function `gap_only()`**: No docstring
- **Function `excise()`**: Drop the bars a..z from every series (the exposures keep their full-history values); the years kept.
- **Function `bridge()`**: From T-312's published point to the study's, one correction at a time (d log growth a year, primary window).
- **Function `idea_a()`**: No docstring
- **Function `eligibility_a()`**: Prereg section 4, applied mechanically. Intervals are quoted and never decide. The comparison with the
- **Function `net_year()`**: Schedule D netting at flat rates: each kind against its own carryover, then one against the other. Unused
- **Function `simulate_account()`**: One account in dollars and tax lots (T-409's LotBook: highest basis sold first, one lot a month, held 12
- **Function `after_tax()`**: Prereg section 5: the damped arm against buy-and-hold in the same account, Roth beside taxable.
- **Function `load_btc_paths()`**: T-272's own daily paths ($10,000 each): A = the base sleeve, B = 95 % of it + the 5 % bitcoin leg.
- **Function `implied_leg()`**: The bitcoin leg's daily return, solved from B = 0.95 A + 0.05 leg. No bitcoin price is on disk.
- **Function `corrected_sleeve()`**: T-311's sleeve with two conventions put right, for a window after the splice. (1) SPY's price is already
- **Function `idea_b()`**: No docstring
- **Function `run_t298_script()`**: Execute T-298's own script unchanged except for its hard-coded checkout, which no longer exists.
- **Function `settle()`**: One missed target halts everything.
- **Function `controls()`**: Published numbers only. Raises unless every one is met.
- **Function `input_identity()`**: Idea B: are T-272's three base-sleeve price files the same series as today's substrate on its window (with
- **Function `print_controls()`**: No docstring
- **Function `cmd_controls()`**: No docstring
- **Function `cmd_run()`**: No docstring
- **Function `main()`**: No docstring

### `tail_rescore_t234.py`
**Module Docstring:** T-234 tail re-score — robos (monthly-rebal) vs T-215 base/composition. No new backtest.
- **Function `load_close()`**: No docstring
- **Function `etf_daily_returns()`**: No docstring
- **Function `robo_returns()`**: monthly-rebal robo daily returns. weights: {SPY:..,AGG:..,GLD:..,_cash:..}
- **Function `equity_returns()`**: No docstring
- **Function `maxdd()`**: No docstring
- **Function `cagr()`**: No docstring
- **Function `sortino_ci()`**: No docstring
- **Function `updown_capture()`**: monthly up/down capture vs robo.
- **Function `win()`**: No docstring
- **Function `dd_in_window()`**: No docstring

### `taxable_futures_vehicle_t294b.py`
**Module Docstring:** T-294b — taxable-margin vehicle: gated 2x SPY via MES futures (§1256, annual mark-to-market)
- **Function `blended()`**: No docstring
- **Function `spy_close()`**: No docstring
- **Function `macro()`**: No docstring
- **Function `roth_sso()`**: V1 = T-284 PRIMARY blend, zero tax.
- **Function `taxable_sso()`**: Same ETF blend in taxable: gains DEFER (never sold); only dividends/distributions taxed annually.
- **Function `taxable_bh_spy()`**: Buy-hold SPY in taxable: dividend taxed annually; NO terminal cap-gains (never-sell / step-up).
- **Function `taxable_futures()`**: MES futures on T-bill collateral. Notional reset only on gate change (no daily reset).
- **Function `stats()`**: No docstring

### `third_stream_battery.py`
**Module Docstring:** Third-stream candidate battery — the standing same-day verdict tool (free data, $0).
- **Function `load_candidate()`**: Daily simple returns for the candidate + a display label.
- **Function `load_cash()`**: No docstring
- **Function `block_ci_pairs()`**: Paired stationary block-bootstrap CI (the `[NN-SHARPE-CI]` standard).
- **Function `window_panel()`**: Coverage-checked, CI-aware correlation verdict for one window.
- **Function `drag_vs_cash()`**: Long-run carry: annualized excess-of-cash return, CI-aware (T-333 framing).
- **Function `main()`**: No docstring

### `tilt_decision_measure_t318_t320.py`
**Module Docstring:** T-318 + T-320 — the tilt DECISION measurements (frozen pre-regs; N += 2, one per family).
- **Class `B9Halt`**: A fail-closed census/validation failure: no results file is written ([NN-FAIL-CLOSED]).
- **Function `ff_factor()`**: A single FF factor/portfolio column, monthly decimal returns.
- **Function `load_legs()`**: All legs, monthly, TOTAL return (market = MktRF + RF).
- **Function `nasdaq_monthly()`**: ^IXIC monthly TR proxy (price index — dividends light for a growth index; named caveat).
- **Function `blend()`**: Monthly-rebalanced (1-w) benchmark + w tilt, each net of its annual ER.
- **Function `regret()`**: THE REGRET METRIC: worst rolling-15yr RELATIVE drawdown + time to recover.
- **Function `rolling_win_and_ci()`**: Fraction of rolling-40yr windows the blend wins + block-bootstrap log-wealth CI.
- **Function `report_arm()`**: No docstring
- **Function `main()`**: No docstring
- **Function `b9_snapshot()`**: ONE-TIME input snapshot (prereg §3.2 Option A, §16). Refuses to overwrite an existing one.
- **Function `b9_simulate()`**: Annual-rebalance portfolio (§5). Holdings drift monthly; at each December close that is not
- **Function `b9_run()`**: No docstring

### `train_gate.py`
- **Function `train_gate_model()`**: Train the SignalGate model using harvested data.

### `train_metalearner.py`
**Module Docstring:** scripts/train_metalearner.py
- **Function `find_latest_run()`**: Locate the run directory whose trades.csv + portfolio_snapshots.csv
- **Function `load_per_edge_daily_raw_scores()`**: Build a (date × edge) matrix of MEAN RAW SCORES from the trade
- **Function `load_per_edge_daily_pnl()`**: Aggregate trade-level fills into a (date × edge) daily PnL matrix.
- **Function `load_portfolio_returns()`**: Daily portfolio return series from portfolio_snapshots.csv.
- **Function `build_features_from_raw_scores()`**: Build per-bar features from a (date × edge) raw-score matrix.
- **Function `build_features()`**: Build a (date × feature) DataFrame from per-edge daily PnL.
- **Function `build_profile_aware_target()`**: Build the training target: profile-aware fitness over the next
- **Function `walk_forward_train()`**: Train the meta-learner via walk-forward folds and report per-fold
- **Function `write_validation_report()`**: No docstring
- **Function `main()`**: No docstring

### `train_minimal_hmm.py`
**Module Docstring:** train_minimal_hmm — train a 3-state HMM on the leading-feature subset.
- **Function `train_one()`**: No docstring
- **Function `main()`**: No docstring

### `train_multires_hmm.py`
**Module Docstring:** scripts/train_multires_hmm.py
- **Function `main()`**: No docstring

### `train_per_ticker_metalearner.py`
**Module Docstring:** scripts/train_per_ticker_metalearner.py
- **Function `find_latest_per_ticker_parquet()`**: No docstring
- **Function `load_per_ticker_scores()`**: No docstring
- **Function `assert_no_leakage()`**: Refuse to train if the corpus contains any rows >= cutoff. Returns
- **Function `per_ticker_features()`**: Pivot per-ticker rows to (date × edge_id) of raw_score.
- **Function `per_ticker_forward_return()`**: Forward H-day return on the ticker's CLOSE series.
- **Function `walk_forward_train_ticker()`**: Walk-forward training for ONE ticker.
- **Function `main()`**: No docstring

### `train_signal_gate.py`
- **Function `train_gate()`**: No docstring

### `transition_acct2_to_deploy_candidate_t350.py`
**Module Docstring:** T-350 — the ONE-TIME account-2 transition: offense sleeve → deploy candidate.
- **Function `aws()`**: No docstring
- **Function `snapshot()`**: Step 1 — what is there, written down BEFORE anything moves.
- **Function `close_legacy_position()`**: Step 2 — close the offense-era position via a READ-ONLY-SAFE container job.
- **Function `archive_state()`**: Step 3 — [NN-ARCHIVE]: copy the offense-era state aside, never delete.
- **Function `main()`**: No docstring

### `trend_gated_leverage_t282.py`
**Module Docstring:** T-282 — trend-gated leverage: the validated ensemble sleeve with its SPY leg at up to 2x WHEN trend on.
- **Function `spy_close()`**: No docstring
- **Function `cser()`**: No docstring
- **Function `macro()`**: No docstring
- **Function `cash_on()`**: No docstring
- **Function `real_sso()`**: No docstring
- **Function `build_sleeve()`**: No docstring
- **Function `stats()`**: No docstring
- **Function `paired()`**: No docstring
- **Function `win()`**: No docstring

### `trend_overlay_validation_t204.py`
**Module Docstring:** T-204 — standalone validation of the trend overlay (the PRE-REGISTERED
- **Function `load_close()`**: No docstring
- **Function `metrics()`**: No docstring
- **Function `crisis_mdds()`**: No docstring
- **Function `position_stats()`**: No docstring
- **Function `main()`**: No docstring

### `trend_sleeve_gauntlet_t236.py`
**Module Docstring:** T-236 trend-sleeve gauntlet — full-cycle (incl dotcom) on index substrate.
- **Function `spy_close()`**: No docstring
- **Function `csv_series()`**: No docstring
- **Function `daily_ret()`**: No docstring
- **Function `robo()`**: No docstring
- **Function `win()`**: No docstring
- **Function `maxdd()`**: No docstring
- **Function `cagr()`**: No docstring
- **Function `sortino_ci()`**: No docstring
- **Function `sharpe()`**: No docstring
- **Function `updown()`**: No docstring
- **Function `ddw()`**: No docstring

### `trend_wider_breadth_validation_t214.py`
**Module Docstring:** T-214 — does WIDER cross-asset breadth strengthen the trend sleeve's
- **Function `load_all()`**: No docstring
- **Function `common_window()`**: No docstring
- **Function `inverse_vol_sleeve()`**: Wide sleeve, each asset long/flat (cash off-leg), combined with
- **Function `equal_weight_sleeve()`**: No docstring
- **Function `buyhold_sleeve()`**: No docstring
- **Function `mean_pairwise_corr()`**: No docstring
- **Function `main()`**: No docstring

### `turnover_reduction_t297.py`
**Module Docstring:** T-297 — turnover reduction on the offense config (execution-bound lever).
- **Function `spy_close()`**: No docstring
- **Function `macro()`**: No docstring
- **Function `cser()`**: No docstring
- **Function `deadband()`**: Carver buffering: hold unless |target - held| > band, then re-trade to target.
- **Function `monthly_hold()`**: Decide on the first trading day of each month; hold that exposure for the month.
- **Function `arm_returns()`**: T-284 PRIMARY blend structure, exposure path = e. Fair slippage: extra bps on the SSO leg only.
- **Function `stats()`**: No docstring
- **Function `first_at_or_below()`**: No docstring
- **Function `lag_days()`**: No docstring

### `update_data.py`
- **Function `update_all_data()`**: Programmatic entry point for data updating.
- **Function `main()`**: No docstring

### `validate_lifecycle_triggers.py`
**Module Docstring:** Phase 2.10d Task A validation driver.
- **Function `main()`**: No docstring

### `validate_minimal_hmm.py`
**Module Docstring:** validate_minimal_hmm — read-only validation of E-rebuild phase-1 variants.
- **Function `auc_score()`**: No docstring
- **Function `forward_drawdown()`**: No docstring
- **Function `forward_return()`**: No docstring
- **Function `trailing_return()`**: No docstring
- **Function `load_spy()`**: No docstring
- **Function `load_states()`**: No docstring
- **Function `per_state_dd_breakdown()`**: No docstring
- **Function `evaluate_variant()`**: No docstring
- **Function `main()`**: No docstring

### `validate_regime_signals.py`
**Module Docstring:** validate_regime_signals — read-only validation of HMM + WS-C signals.
- **Function `load_spy()`**: No docstring
- **Function `load_fred()`**: No docstring
- **Function `compute_hyg_lqd_z()`**: 60-business-day z-score of (BAMLH0A0HYM2 - BAMLC0A0CM).
- **Function `compute_dxy_change_20d()`**: No docstring
- **Function `compute_vvix_proxy()`**: No docstring
- **Function `forward_drawdown()`**: For each t, the worst forward drawdown over (t, t+horizon].
- **Function `forward_return()`**: Forward arithmetic return over `horizon` bars.
- **Function `auc_score()`**: ROC AUC from scratch (avoids sklearn dependency).
- **Function `hit_rate_and_fpr()`**: Hit rate (TPR) and false-positive rate.
- **Function `cond_mean_dd()`**: Mean forward drawdown conditional on a boolean mask.
- **Function `lead_time_stats()`**: For each forward window with drawdown ≤ threshold, find the lead
- **Function `main()`**: No docstring

### `validate_regime_signals_t087.py`
**Module Docstring:** T-087 — Engine E regime re-diagnosis on 12-yr extended substrate.
- **Function `load_spy_extended()`**: Load SPY close from Stooq (covers 2005+). Returns tz-naive daily series.
- **Function `load_tlt_extended()`**: Load TLT close from Stooq (covers 2005+). Returns tz-naive daily series.
- **Function `load_fred()`**: No docstring
- **Function `compute_vvix_proxy()`**: 30d rolling annualized std of log(VIX) — same as production script.
- **Function `vvix_z_score()`**: Trailing z-score of VVIX-proxy over `window` business days.
- **Function `build_extended_panel()`**: Build the HMM feature panel using extended-substrate SPY.
- **Function `forward_drawdown()`**: No docstring
- **Function `auc_score()`**: No docstring
- **Function `auc_block_bootstrap_ci()`**: Block-bootstrap CI for AUC. Block respects serial correlation
- **Function `lead_vs_lag_corr()`**: For each lag k:
- **Function `per_event_tpr()`**: Did `signal >= threshold` fire at any point in (trough - lookback, trough]?
- **Function `main()`**: No docstring

### `validate_regime_signals_vix_term.py`
**Module Docstring:** validate_regime_signals_vix_term — slice-1 panel-rebuild validation.
- **Function `load_spy()`**: No docstring
- **Function `load_fred()`**: No docstring
- **Function `forward_drawdown()`**: No docstring
- **Function `forward_return()`**: No docstring
- **Function `auc_score()`**: No docstring
- **Function `hit_rate_and_fpr()`**: No docstring
- **Function `cond_mean_dd()`**: No docstring
- **Function `lead_time_stats()`**: No docstring
- **Function `main()`**: No docstring

### `vehicle_bakeoff_t294.py`
**Module Docstring:** T-294 — leverage-vehicle bake-off. Is the offense edge leaking through SSO's daily reset?
- **Function `spy_close()`**: No docstring
- **Function `cser()`**: No docstring
- **Function `macro()`**: No docstring
- **Function `yf_close()`**: No docstring
- **Function `rf_on()`**: No docstring
- **Function `lev_monthly()`**: L-x position reset MONTHLY (no daily reset): fixed notional within the month, NAV drifts.
- **Function `basis()`**: No docstring
- **Function `blend_2x()`**: T-284 PRIMARY structure: e<=1 hold SPY(1x); e>1 hold SPY + the 2x vehicle. Exposure = e2 either way.
- **Function `gate_fund()`**: Hold the (unleverable) fund at weight = ensemble fraction; rest cash.
- **Function `stats()`**: No docstring
- **Function `win()`**: No docstring
- **Function `cagr()`**: No docstring

### `verify_altdata_snapshot.py`
**Module Docstring:** scripts/verify_altdata_snapshot.py
- **Function `main()`**: No docstring

### `verify_gate1_cache_determinism.py`
**Module Docstring:** scripts/verify_gate1_cache_determinism.py
- **Function `load_data_map()`**: No docstring
- **Function `build_candidate_spec()`**: No docstring
- **Function `main()`**: No docstring

### `vixterm_tilt_t274.py`
**Module Docstring:** scripts/vixterm_tilt_t274.py
- **Function `sleeve()`**: Fair sleeve; SPY leg optionally tilted by mode ∈ {none, t252, vixterm}.
- **Function `main()`**: No docstring

### `vrp_edge_t174.py`
**Module Docstring:** T-174: VRP (variance risk premium) equity-implementable edge backtest.
- **Function `sharpe()`**: No docstring
- **Function `mdd()`**: No docstring
- **Function `boot_diff()`**: No docstring
- **Function `main()`**: No docstring

### `walk_forward_affinity.py`
**Module Docstring:** scripts/walk_forward_affinity.py
- **Function `backup()`**: No docstring
- **Function `restore()`**: No docstring
- **Function `write_gov_config()`**: No docstring
- **Function `latest_run_summary()`**: No docstring
- **Function `phase_train()`**: No docstring
- **Function `phase_eval()`**: No docstring
- **Function `main()`**: No docstring

### `walk_forward_factor_edge.py`
**Module Docstring:** scripts/walk_forward_factor_edge.py
- **Function `backup()`**: No docstring
- **Function `restore()`**: No docstring
- **Function `set_edge_weight()`**: No docstring
- **Function `latest_run_summary()`**: No docstring
- **Function `run_eval()`**: No docstring
- **Function `main()`**: No docstring

### `walk_forward_phase210.py`
**Module Docstring:** scripts/walk_forward_phase210.py
- **Function `main()`**: No docstring

### `walk_forward_risk_advisory.py`
**Module Docstring:** scripts/walk_forward_risk_advisory.py
- **Function `backup()`**: No docstring
- **Function `restore()`**: No docstring
- **Function `write_cfg()`**: No docstring
- **Function `latest_run_summary()`**: No docstring
- **Function `phase_train()`**: No docstring
- **Function `phase_eval()`**: No docstring
- **Function `main()`**: No docstring

### `wash_sale_multi_year.py`
**Module Docstring:** scripts/wash_sale_multi_year.py
- **Function `main()`**: No docstring

### `watch_coordination.py`
**Module Docstring:** Coordination outbox watcher — notify the director when any agent finishes.
- **Function `main()`**: No docstring

### `wire_sec_insider_feed_t136.py`
**Module Docstring:** scripts/wire_sec_insider_feed_t136.py
- **Function `quarters()`**: No docstring
- **Function `fetch_zip()`**: No docstring
- **Function `parse_quarter()`**: No docstring
- **Function `main()`**: No docstring
