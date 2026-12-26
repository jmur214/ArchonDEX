# ArchonDEX Execution Manual

> **AI Agent Notice:** Use the commands below as your absolute reference for interacting with ArchonDEX. Never guess arbitrary python scripts or pathways. If you are tasked with a specific operation, search this manual for the exact execution syntax. When using the command line, you must track what works, what fails, and what it does in your reasoning. If you utilize or create a NEW command that is not in this document, you MUST immediately add it here.

---

### RUNTIME FLAGS (`run_backtest.py` and related scripts)

Two orthogonal axes control which configs and which state files a run uses. They are independent — choose each based on what you're doing.

**`--env {dev, prod}`** — selects which *config file* pair to load. Parsed in `ModeController.__init__` ([mode_controller.py:522, 551](orchestration/mode_controller.py#L522)).

| env | Alpha config | Risk config | Purpose |
|-----|--------------|-------------|---------|
| `dev` | `alpha_settings.dev.json` | `risk_settings.dev.json` | Debug on, loose thresholds (enter=0.10, exit=0.03), only `rsi_mean_reversion` + `xsec_meanrev` weighted. Use for quick iteration. |
| `prod` | `alpha_settings.prod.json` | `risk_settings.prod.json` | Debug off, tight thresholds (enter=0.01, exit=0.005), full edge roster with curated weights. This is the canonical settings. |

Default: `prod`. Use `--env dev` for rapid parameter experiments without editing the prod config.

**`--mode {sandbox, prod}`** — selects where *Governor state* is read from and written to. Parsed in `ModeController.run_backtest()` ([mode_controller.py:772-774](orchestration/mode_controller.py#L772-L774)).

| mode | Governor state path | Purpose |
|------|---------------------|---------|
| `prod` | `data/governor/edge_weights.json` + `regime_edge_performance.json` | Main learned state. Every run reads from and writes to these files. |
| `sandbox` | `data/governor/sandbox/edge_weights.json` + `regime_edge_performance.json` | Isolated scratch state. Use to test changes without contaminating main governor memory. |

Default: `prod`. Use `--mode sandbox` when you want to run backtests that should not update the main governor's learned weights.

**`--no-governor`** — skips the post-run `governor.update_from_trades()` + `save_weights()` call entirely ([mode_controller.py:838-840](orchestration/mode_controller.py#L838-L840)). The backtest still *reads* current governor state at startup, but does not write. Use for deterministic A/B tests where you want identical state between runs.

**`--reset-governor`** — resets governor learned weights to neutral (1.0 for all edges) at run startup, without touching the persisted `edge_weights.json`. The governor still runs and updates weights during the run, and if `--no-governor` is not also passed, writes the newly learned weights at the end. Use for clean in-sample measurement runs where stale OOS affinity would inject forward-looking signal. Rule of thumb: `--reset-governor` for measurement, `--no-governor` for deterministic A/B anchoring, both together for a completely isolated run. See: `engines/engine_f_governance/governor.py::reset_weights`, `tests/test_governor_reset.py`.

**Note on combining flags:** `--env` and `--mode` are independent. Typical combinations:
- `--env prod --mode prod` (default): real backtest that updates learned state.
- `--env prod --mode sandbox`: test a code change against prod configs without polluting main governor.
- `--env dev --mode sandbox`: quick iteration on debug configs in isolated state.

### DETERMINISTIC A/B TESTING

Backtests are *not* naturally deterministic across runs because every run that doesn't pass `--no-governor` writes `data/governor/edge_weights.json` and `regime_edge_performance.json`. Run 2 then reads post-run-1 state and produces different results — not because the code is non-deterministic, but because its inputs are.

To get reproducible results for A/B comparisons:

```bash
# 1. Create an anchor snapshot of governor state (one-time)
cp data/governor/regime_edge_performance.json data/governor/regime_edge_performance.json.anchor
cp data/governor/edge_weights.json data/governor/edge_weights.json.anchor

# 2. Before each test run, restore the anchor
cp data/governor/regime_edge_performance.json.anchor data/governor/regime_edge_performance.json
cp data/governor/edge_weights.json.anchor data/governor/edge_weights.json

# 3. Run with --no-governor so the run does not mutate the anchor for the next test
python -m scripts.run_backtest --no-governor

# 4. Verify determinism across two runs
md5 data/trade_logs/trades.csv      # run 1 md5
# (restore anchor, run again)
md5 data/trade_logs/trades.csv      # should match run 1
```

`scripts/run_deterministic.py` (wrapper that handles anchor save/restore + md5 comparison) is the preferred entry point for this workflow.

**Determinism also requires `PYTHONHASHSEED=0`** — Python 3 randomizes string hashing per-process by default, which makes `set()` iteration order differ across invocations. `run_deterministic.py` sets this automatically via a self-reexec guard at the top of the module; no manual action needed. When running `scripts/run_backtest` directly for A/B comparisons, prefix with `PYTHONHASHSEED=0 python -m scripts.run_backtest --no-governor`.

### Regime / HMM — THE CANONICAL PATH (T-222 consolidation)

There are exactly **two** live regime-HMM paths; everything else under
`scripts/*hmm*` / `scripts/*regime*` was early exploration and is now in
`Archive/scripts/` (superseded — see the T-222 archive list). Do NOT re-derive
or re-tune the HMM; the regime science is settled (see the **"Validated regime
findings"** block in `docs/Core/engine_charters.md` → Engine E — canonical).

1. **Production regime HMM** — `engines/engine_e_regime/regime_detector.py`
   (+ `hmm_classifier.py`, `macro_features.py`). The backtest's ModeController
   calls `RegimeDetector.detect_regime()` once per bar; it trains the HMM at
   init from the macro feature panel and publishes the causal posterior at
   `regime_meta["hmm_regime"]["probabilities"]` (the lookahead-clean
   `predict_proba_at` forward filter; T-089). Consumers read **`hmm_regime`**,
   NOT the 5-axis `advisory["regime_summary"]` (which is not a validated
   predictor). This is the live, load-bearing path — do not touch its model.

2. **Canonical RESEARCH / measurement HMM** — `scripts/regime_oos_loco_t172.py`
   (`build_deep_panel()` + `_causal_filtered_posterior()`). The deep reduced
   feature panel (spy_ret_5d, spy_vol_20d, bond_ret_20d, vix_level,
   yield_curve_spread, credit_spread; sources: `data/processed/SPY_1d.csv`,
   `data/macro/{DGS10,DGS3MO,BAA10Y,AAA10Y}.parquet`,
   `data/research/vix_deep_t172.csv`), a seed-pinned GaussianHMM, and the
   causal forward filter. **Single source of truth** for offline regime
   labels; reused (not forked) by `regime_conditional_overlay_t220.py`,
   `regime_ground_truth_deepwindow_t221.py`, and `regime_sleeve_sizer_t178.py`.
   Deterministic (SEED=0). To regenerate the deep-window regime ground-truth:
   `python -m scripts.regime_ground_truth_deepwindow_t221`.

   The HMM is **regime-grade, not timing-grade**: it fires only ~20% into
   every historical drawdown. Tail protection is the always-on trend overlay
   (`core/trend_overlay.py`, T-204/T-220/T-221), NOT the regime flip.
   Regime-GATING a defensive signal net-negatives (T-178 sizer, T-220 overlay)
   — always-on is the ceiling.

A minimal-HMM variant path (`scripts/train_minimal_hmm.py` +
`validate_minimal_hmm.py`, artifacts `engines/engine_e_regime/models/hmm_minimal_*_v1.pkl`)
is retained for the `test_minimal_hmm` fixture but is not on the canonical
deploy path.

### WALK-FORWARD VALIDATION (regime-conditional governor) — the principle

Any regime-conditional mechanism (governor-per-regime weights, per-edge
kill-switches conditioned on regime stats) must pass **walk-forward** before
re-enabling. In-sample A/B hides overfitting — on 2026-04-23 an in-sample
Sharpe penalty of −0.15 revealed itself as −0.50 under walk-forward,
falsifying the per-edge-per-regime kill mechanism. Acceptance: **OOS Sharpe of
the activated variant ≥ OOS baseline Sharpe** — anything below is a no-go
regardless of in-sample result. (The original `walk_forward_regime` harness is
archived; the canonical walk-forward for the HMM regime is the LOCO design in
`regime_oos_loco_t172.py`, and the standing finding is that regime-conditional
defensive gating does NOT clear this bar — T-178/T-220.)

```bash
# Phase 2.10 year-by-year walk-forward: run all 9 Phase 2.10 edges on each
# calendar year (2021-2024) independently with --no-governor. Reports per-year
# Sharpe vs SPY delta table. Backs up + restores governor state automatically.
PYTHONHASHSEED=0 python -m scripts.walk_forward_phase210

# Run specific years only:
PYTHONHASHSEED=0 python -m scripts.walk_forward_phase210 --years 2022 2023 2024
```

---

### MULTI-YEAR FOUNDATION MEASUREMENT

```bash
# Default (legacy static-list universe):
PYTHONHASHSEED=0 python -m scripts.run_multi_year \
    --years 2021,2022,2023,2024,2025 --runs 3 \
    --output docs/Measurements/<year-month>/multi_year_foundation_measurement.md

# Survivorship-bias-aware universe (F6 wire, 2026-05-09):
# Resolves S&P 500 historical membership union over the backtest window
# instead of the 109-ticker static list in config/backtest_settings.json.
# Requires data/universe/sp500_membership.parquet (run
# `python -m scripts.fetch_universe --membership-only` first if absent).
PYTHONHASHSEED=0 python -m scripts.run_multi_year \
    --years 2021,2022,2023,2024,2025 --runs 3 \
    --use-historical-universe \
    --output docs/Measurements/<year-month>/multi_year_universe_aware.md \
    --json-output docs/Measurements/<year-month>/multi_year_universe_aware.json
```

The `--use-historical-universe` flag wires `engines/data_manager/universe_resolver.py::resolve_universe` into `ModeController.run_backtest`. Behavior is opt-in (default false) — the static path is preserved for backward-compat with prior measurement campaigns.

### AUTONOMOUS MODE (THE "ONE BUTTON")
Runs the full cycle: Data -> Hunt -> Navigate -> Trade
```bash
python scripts/run_autonomous_cycle.py
# Run in infinite loop (Master Controller)
python scripts/run_autonomous_cycle.py --loop
```

### ENVIRONMENT SETUP
```bash
python3 -m venv .venv
source .venv/bin/activate            # macOS / Linux
# .venv\Scripts\activate             # Windows
pip install -r requirements.txt
deactivate                           # Environment Management
```

### SYSTEM HEALTH & DIAGNOSTICS
```bash
# Run full system health diagnostics (edges, backtest, governor, trades)
python -m scripts.run_diagnostics

# Run diagnostics in sandbox mode (isolated governor updates)
python -m scripts.run_diagnostics --mode sandbox

# Run edge feedback update in sandbox mode (safe learning)
python -m analytics.edge_feedback --mode sandbox

# Verify recency-decay weighting behavior
python -m analytics.edge_feedback --mode sandbox --debug

# Run unified health check (pytest + backtest + invariant checks)
python -m scripts.run_healthcheck
python -m scripts.run_healthcheck --skip-tests    # Skip pytest, run backtest only
python -m scripts.run_healthcheck --skip-backtest  # Skip backtest, run pytest only
```

### CORE SYSTEM COMMANDS
```bash
# Run full backtest (Alpha → Risk → OMS → Portfolio → Governor)
python -m scripts.run_backtest

# Run with fresh logs (clears prior trades/snapshots)
python -m scripts.run_backtest --fresh

# Run AlphaEngine signal generation only (diagnostic)
python -m scripts.run_backtest --mode alpha --alpha-debug
python -m scripts.run_backtest --mode alpha --debug # (Legacy)

# Launch Cockpit dashboard V2 (Modern)
python -m cockpit.dashboard_v2.app
# Launch on custom port (default 8050)
python -m cockpit.dashboard_v2.app --port 8055
# Live mode (2s pulse refresh) — drives the Paper tab (T-182): census/health
# banner, paper run status, §5 scorecard, equity-vs-robo. Read-only.
python -m cockpit.dashboard_v2.app --live --port 8050

# Run Governor weight update from latest results
python -m analytics.edge_feedback
python -m analytics.edge_feedback --history     # show weight history
```

### RESEARCH & EDGE HARNESS
```bash
# Run parameter sweep / walk-forward for a single edge
python -m research.edge_harness \
  --edge <EDGE_NAME> \
  --param-grid config/grids/<EDGE>.json \
  --walk-forward "YYYY-MM-DD:YYYY-MM-DD" \
  --backtest-config config/backtest_settings.json \
  --risk-config config/risk_settings.json

# Run edge evaluator (rank edges by time-decay composite score)
python -m scripts.run_evaluator

# Clear old research results
rm -rf data/research/*
```

### EVOLUTION & OPTIMIZATION (DARWIN)
```bash
# EDGE REGISTRY SYNC — the ONE explicit step that persists what the edge modules register
# (the edges.yml single-writer unit, 2026-10-22). Importing an edge module NEVER writes
# data/governor/edges.yml any more; this does, through the one atomic writer, key-wise
# (code-owned fields and params keys take the code value; every other key, status and tier
# are preserved). STEP ONE on a fresh checkout: every consumer REFUSES an absent or empty
# registry until this has run once (ModeController: EdgeLoadRefusal naming this command).
python scripts/sync_edge_registry.py                 # sync; prints the four classes: never registered,
                                                     # drift applied, type changes, registry-only keys preserved
python scripts/sync_edge_registry.py --check         # write nothing; exit 1 if a sync WOULD change the file
                                                     # (the image build runs this; exit 2 = unreadable registry)
python scripts/sync_edge_registry.py --registry PATH # another registry (an isolated run's); --json for the report
# Reversion proof for the unit's locks (revert ONE fix, run ONLY its locks, require FAIL; ~10 min):
python scripts/registry_single_writer_reversion_proof.py
python scripts/registry_single_writer_reversion_proof.py R5 R12   # only the cases whose name starts with a token

# FULL DISCOVERY CYCLE (Recommended — post-backtest)
# Runs: regime detection → feature hunt (LightGBM+DTree) → GA evolution →
#       4-gate validation (backtest → PBO → WFO → significance) → auto-promote
python -m scripts.run_backtest --discover
python -m scripts.run_backtest --fresh --discover    # with fresh logs

# GENERATE CANDIDATES ONLY (no validation)
# Creates template mutations + GA-evolved composite genomes
python -m scripts.discovery_generate_candidates      # moved from the engine module's __main__ (2026-10-15)

# ONE EvolutionController CYCLE (Engine F) — moved from the engine module's __main__ (2026-10-15)
python -m scripts.run_evolution_controller_cycle

# VALIDATE CANDIDATES (Evolutionary Selector)
# Runs walk-forward optimization on 'candidate' edges.
# Promotes winners to 'active' status.
python -m scripts.optimize

# ML DATA HARVEST (Experimental)
# Collects trade signals and outcomes for ML training
python -m scripts.harvest_data
```

### PHASE 2: RESEARCH & SHADOW TRADING
```bash
# Run the Shadow Loop (Hunter + Gatherer)
# - Discovers new 'Hunter' rules using Decision Trees.
# - Validates candidates in a Shadow Broker simulation.
# - Requires NO risk; uses 'Ghost Money'.
python scripts/run_shadow_paper.py
```

### DATA & MARKET INTELLIGENCE
```bash
# Update OHLCV data for the tickers in config/universe.json
# (corrected 2026-10-15: it does NOT fetch fundamentals — see the re-bake below)
python scripts/update_data.py

# Fundamentals RE-BAKE: the deliberate, NON-canonical fetch of NAMED tickers' missing per-ticker
# fundamentals (re-pin #1's declared step). Names are explicit; there is no sweep. Misses only:
# a non-empty cached file is untouched, and an EMPTY one is reported present_empty and left alone.
# Refused under ARCHONDEX_REFUSE_YFINANCE_FALLBACK and ARCHONDEX_HERMETIC. It writes into the
# pinned scope plus a record per name (data/processed/parquet/_fundamentals_records/<T>.json:
# the source and version, the attributes read, the time, rows/columns, first/last date, md5).
# The manifest's verify then reads red until a re-pin. Exit: 0 = all fetched or present;
# 1 = an empty result or present_empty; 2 = refused.
python -m scripts.rebake_fundamentals --tickers CVNA,KG
python -m scripts.rebake_fundamentals --from-census path/to/performance_summary.json   # the census's refused set

# The static fundamentals TEST FIXTURE (T-392a, 2026-11-12): TESTS ONLY. Nothing reads a default
# static file (data/fundamentals_static.csv is dead). A test names its own planted fixture:
#   ARCHONDEX_FUNDAMENTALS_FIXTURE=/abs/path/fixture.csv   (columns Ticker,Date,...)
# Refused (FundamentalsFixtureRefused) under ARCHONDEX_REFUSE_YFINANCE_FALLBACK or ARCHONDEX_HERMETIC,
# and when the path is not a file — at run start (ModeController.run_backtest) and at the static path;
# scripts.rebake_fundamentals refuses it too. Served rows carry fundamentals_source=fixture; the census FAILS
# the run (fundamentals_misses.fixture, invariant 7c).

# SimFin panel RE-BAKE (2026-10-22): the ONE declared entrypoint that rebuilds
# data/processed/fundamentals_simfin.parquet, and with --download refreshes data/raw/simfin from
# SimFin first (needs SIMFIN_API_KEY). A READ of the panel (simfin_adapter.load_panel) never
# rebuilds and never downloads; raw files newer than the panel are recorded, not acted on.
# Refused under ARCHONDEX_REFUSE_YFINANCE_FALLBACK, ARCHONDEX_MEASURED and ARCHONDEX_HERMETIC.
# The manifest's verify then reads red until a re-pin. Exit: 0 = written; 2 = refused.
python -m scripts.rebake_simfin_panel
python -m scripts.rebake_simfin_panel --download

# Fetch entire universe history (defined in config/backtest_settings.json)
python scripts/fetch_all.py

# Fetch specific normalized OHLCV data (via Alpaca or Yahoo fallback)
python scripts/fetch_data --tickers AAPL MSFT SPY \
  --start 2022-01-01 --end 2025-01-01 --timeframe 1d

# Verify DataManager integrity and source availability
python debug/verify_dm_integrity.py

# Collect and summarize latest financial news
python -m intelligence.news_collector
python -m intelligence.news_summarizer
```

### ANALYTICS & PERFORMANCE
```bash
# PERFORMANCE BENCHMARK (full scorecard)
# Runs a standardized backtest and outputs:
#   Portfolio metrics (Sharpe, Sortino, Calmar, CAGR, MDD, profit factor)
#   Per-edge breakdown (PnL, win rate, trade count)
#   SPY buy-and-hold comparison (alpha measurement)
python -m scripts.run_benchmark
python -m scripts.run_benchmark --start 2023-01-01 --end 2024-12-31
python -m scripts.run_benchmark --capital 50000
python -m scripts.run_benchmark --json     # JSON output only
# Report saved to: data/research/benchmark_report.json

# View research and backtest outputs
cat data/trade_logs/trades.csv
cat data/trade_logs/portfolio_snapshots.csv
cat data/governor/edge_weights.json

# View Parquet research results (binary format, requires Python)
python -c "import pandas as pd; print(pd.read_parquet('data/research/edge_results.parquet'))"
```

### MACRO DATA (FRED)
```bash
# The FRED macro pipeline lives at engines/data_manager/macro_data.py.
# It is a library — no CLI script. Cache in data/macro/<SERIES_ID>.parquet.
# Requires FRED_API_KEY in .env (free key: https://fredaccount.stlouisfed.org/apikeys).
# Without a key the manager runs in cache-only mode.

# Bootstrap / refresh the curated panel from a Python shell:
python -c "from engines.data_manager.macro_data import MacroDataManager; \
mgr = MacroDataManager(); panel = mgr.fetch_panel(); \
print(panel.tail()); print(mgr.cache_status())"

# Refresh a single series:
python -c "from engines.data_manager.macro_data import MacroDataManager; \
print(MacroDataManager().fetch_series('DGS10', force=True).tail())"

# Inspect the on-disk cache state without hitting the network:
python -c "from engines.data_manager.macro_data import MacroDataManager; \
print(MacroDataManager(api_key=None).cache_status().to_string())"

# E-rebuild phase-1 (added 2026-05-07): yfinance leading-indicator series
# (HG=F copper, GC=F gold, XLP, XLY) for copper-gold + defensive-cyclical
# rotation features. Cached as data/macro/{HG_F,GC_F,XLP,XLY}.parquet.
python scripts/fetch_leading_indicators.py
python scripts/fetch_leading_indicators.py --start 2010-01-01 --end 2026-05-07

# Train minimal-HMM variants (A: 4 long-history FRED features, B: A + HY-IG
# OAS, C: B + intermarket RS). All trained on shared 2023-10 → 2024-12
# window. Model artifacts at engines/engine_e_regime/models/hmm_minimal_*_v1.pkl,
# state series at data/macro/minimal_hmm_states_<variant>.parquet.
python scripts/train_minimal_hmm.py --variant all
python scripts/train_minimal_hmm.py --variant C --test-end 2026-04-17

# Validate variants vs forward SPY drawdowns at 5d/20d/60d horizons.
# Writes data/research/hmm_minimal_validation_2026_05.json + stdout summary.
python scripts/validate_minimal_hmm.py --test-end 2026-04-17
```

### EARNINGS DATA (yfinance)
```bash
# The earnings pipeline lives at engines/data_manager/earnings_data.py.
# It is a library — no CLI script. Cache in data/earnings/<SYMBOL>_calendar.parquet.
# Backend: yfinance (no API key required). Finnhub was the original
# backend but its free tier returns 0 historical earnings — see
# memory/project_finnhub_free_tier_no_historical_2026_04_25.md.
# Manager rate-limits to 1.1s/call by default to be polite to Yahoo.
# Online by default; pass offline=True for cache-only mode.

# Bootstrap the cache for a universe (loops with rate limiting):
python -c "from engines.data_manager.earnings_data import EarningsDataManager; \
mgr = EarningsDataManager(offline=False); df = mgr.fetch_universe(['AAPL','MSFT','NVDA']); \
print(df.tail()); print(mgr.cache_status())"

# Refresh a single symbol (force-bypass the 24h freshness window):
python -c "from engines.data_manager.earnings_data import EarningsDataManager; \
print(EarningsDataManager(offline=False).fetch_calendar('AAPL', force=True).tail())"

# Inspect the on-disk cache state without hitting the network:
python -c "from engines.data_manager.earnings_data import EarningsDataManager; \
print(EarningsDataManager(offline=True).cache_status().to_string())"

# Re-bootstrap the full universe (115 tickers, ~150s with default rate limit):
python -c "import json, warnings; warnings.filterwarnings('ignore'); \
from engines.data_manager.earnings_data import EarningsDataManager; \
mgr = EarningsDataManager(offline=False); \
mgr.fetch_universe(json.load(open('config/universe.json')), force=True); \
print(mgr.cache_status().to_string())"
```

### INSIDER TRANSACTIONS (OPENINSIDER)
```bash
# The OpenInsider scraper lives at engines/data_manager/insider_data.py.
# It is a library — no CLI script. Cache in data/insider/<TICKER>.parquet.
# OpenInsider is unauthenticated — no API key required.
# Be a good citizen: rate-limited to 1.5s/call by default; never spam.

# Bootstrap the cache for a universe (loops with rate limiting):
python -c "from engines.data_manager.insider_data import InsiderDataManager; \
mgr = InsiderDataManager(); df = mgr.fetch_universe(['AAPL','MSFT','NVDA']); \
print(df.tail()); print(mgr.cache_status())"

# Refresh a single ticker (force-bypass the 24h freshness window):
python -c "from engines.data_manager.insider_data import InsiderDataManager; \
print(InsiderDataManager().fetch_filings('AAPL', force=True).tail())"

# Inspect the on-disk cache state without hitting the network:
python -c "from engines.data_manager.insider_data import InsiderDataManager; \
print(InsiderDataManager().cache_status().to_string())"
```

### UNIVERSE MEMBERSHIP (S&P 500 historical)
```bash
# The membership loader lives at engines/data_manager/universe.py.
# Source: Wikipedia "List of S&P 500 companies". No API key required.
# Cache at data/universe/sp500_membership.parquet (refresh window: 7 days).

# Refresh the cached membership history (one network call):
python -c "from engines.data_manager.universe import SP500MembershipLoader; \
loader = SP500MembershipLoader(); df = loader.fetch_membership(force=True); \
print(loader.cache_status()); print('current:', len(loader.current_constituents()))"

# Survivorship-bias-aware snapshot for an arbitrary historical date:
python -c "from engines.data_manager.universe import SP500MembershipLoader; \
print(SP500MembershipLoader().historical_constituents('2018-01-01')[:10])"

# Inspect the cache state without hitting the network:
python -c "from engines.data_manager.universe import SP500MembershipLoader; \
print(SP500MembershipLoader().cache_status())"
```

The companion CLI `scripts/fetch_universe.py` uses the membership list
to populate `data/processed/` (OHLCV bars) via the existing
`DataManager` pipeline. It is **explicit user action only** — running
it for the full historical universe is a 30-60 minute job that hits
Alpaca's rate limit, so it is never invoked by tests, hooks, or
backtests.

```bash
# Preview which tickers would be fetched without touching the API:
python -m scripts.fetch_universe --source sp500_historical --dry-run

# Fetch only today's S&P 500 constituents:
python -m scripts.fetch_universe --source sp500_current --start 2018-01-01

# Fetch the full historical union (every ticker that's ever been in the index)
# — recommended for survivorship-bias-aware backtests:
python -m scripts.fetch_universe --source sp500_historical --start 2018-01-01

# Fetch from a custom newline-separated ticker file:
python -m scripts.fetch_universe --source file --file my_tickers.txt

# Cap the number of fetches per run (useful for incremental backfills):
python -m scripts.fetch_universe --source sp500_historical --max-tickers 50

# Re-fetch tickers that already have a cached parquet (forces refresh):
python -m scripts.fetch_universe --source sp500_current --refresh
```

Idempotent by default: tickers whose
`data/processed/parquet/<TICKER>_<TF>.parquet` already exists are
skipped. The script exits with code 0 on full success, 1 if any
ticker failed to fetch, 2 if Alpaca credentials are missing for a
non-empty fetch list.

#### Sourcing delisted / share-class names

`fetch_universe.py` works for active tickers. For S&P 500 names that
were delisted during the backtest window (FRC, SIVB, ATVI, TWTR, …),
yfinance now 404s on most non-trading symbols and the public Stooq
CSV endpoint requires a captcha-issued API key. Use
`scripts/fetch_missing_delisted.py` instead — it tries Alpaca v2
historical bars (which retains delisted-name history because the
broker held positions) before falling back to yfinance and Stooq.
Provenance is tracked at
`data/processed/_data_provenance_delisted.json`.

```bash
# Discover the missing 2021-2025 S&P 500 union and source from the chain:
python -m scripts.fetch_missing_delisted

# List what would be fetched without hitting any API:
python -m scripts.fetch_missing_delisted --dry-run

# Targeted retry of specific names:
python -m scripts.fetch_missing_delisted --tickers FRC SIVB ATVI

# Different membership window or backfill start:
python -m scripts.fetch_missing_delisted \
    --window-start 2018-01-01 --window-end 2025-12-31 \
    --start 2018-01-01

# Skip a particular source in the chain (for debugging):
python -m scripts.fetch_missing_delisted --skip-yfinance
```

The script applies a `HARD_DELIST_DATES` map for names whose equity
stub kept trading at penny prices post-failure (FRC, SIVB) and
truncates everything else at the membership table's `included_until +
7d` — so backtests don't see post-removal phantom data. Stray odd-lot
leading bars (Alpaca occasionally emits one isolated row months
before real coverage starts) are dropped automatically.

Coverage achieved on the 2026-05-08 run: 48/48 legitimate
delisted-S&P-500 names sourced (100%); 7 false-positive names whose
ticker changed pre-2021 (HRS, JEC, JOYG, KORS, LUK, TSO, WLP) are
documented in
`docs/Measurements/2026-05/missing_csv_closure_2026_05_08.md`.

### DEBUGGING & DIAGNOSTICS
```bash
# The 'debug/' folder contains ad-hoc verification scripts
# Verify Assets API (Alpaca)
python debug/verify_assets_api.py

# Run full system diagnostics
python -m scripts.run_diagnostics
```

### PYTEST QUICK REFERENCE
```bash
# Run all system tests (full regression)
pytest -v

# Run specific subsystem tests
pytest -v tests/test_edge_outputs_extended.py        # Edge output format
pytest -v tests/test_collector_integration.py        # SignalCollector
pytest -v tests/test_alpha_pipeline.py               # AlphaEngine pipeline
pytest -v tests/test_portfolio.py                    # Portfolio accounting
pytest -v tests/test_backtest_controller.py          # Backtest orchestration
pytest -v tests/test_golden_path.py                  # Edge cases (data gaps, crashes)

# Typical Usage:
#   After editing an edge → test_edge_outputs_extended.py
#   After modifying pipeline logic → test_alpha_pipeline.py
#   Before committing code → pytest -v
```

### UTILITY & CLEANUP
```bash
# Generated per-directory index.md files (engines/*, orchestration, scripts): regenerate,
# or only report drift (exit 1 + "DRIFT <file>" when a docstring/class change is not
# reflected; exit 0 + "index drift: none" when clean). Run --check before committing a
# change that adds/renames a class or function in a synced directory.
python scripts/sync_docs.py
python scripts/sync_docs.py --check

# Backup and start fresh backtest
python -m scripts.run_backtest --fresh

# Clean generated files
rm -rf data/trade_logs/*
rm -rf data/research/*
rm -rf data/governor/*
```

### OBSERVABILITY (WS-J cross-cutting)
```bash
# One-time edge-graveyard tagging migration. Idempotent — running
# twice produces the same on-disk state. Tags failed/marked-failed
# canonical edges with structured `failure_reason` per project memory.
python -m scripts.migrate_edge_graveyard_tags
python -m scripts.migrate_edge_graveyard_tags --dry-run
python -m scripts.migrate_edge_graveyard_tags \
    --registry-path data/governor/edges.yml

# Read decision diary entries (from a quick Python snippet — no
# dedicated CLI yet because the diary is small enough to grep):
python -c "from core.observability import read_entries; \
    [print(e) for e in read_entries()]"
```

---

### DEPRECATED COMMANDS
> These commands reference modules or paths that no longer exist or have been replaced. Kept for historical reference.

```bash
# V1 Dashboard (replaced by dashboard_v2)
python -m cockpit.dashboard --live

# continuous_validation (replaced by run_healthcheck)
python -m scripts.continuous_validation
python -m scripts.continuous_validation --once
python -m scripts.continuous_validation --interval 30
python -m scripts.continuous_validation --no-tests
python -m scripts.continuous_validation --debug

# DuckDB datastore (never implemented)
python -m datastore.inspect --path data/trading.duckdb
python -m datastore.migrate --mirror-csv true
duckdb data/trading.duckdb "SELECT run_id, mode, started_at FROM runs;"

# edge_db_viewer (use run_evaluator instead)
python -m research.edge_db_viewer

# performance_summary module (metrics computed inline by backtest)
python -m analytics.performance_summary

# Parquet files are binary (use Python to read, not cat)
cat data/research/edge_results.parquet

# File logging (system uses print(), no log files)
tail -f data/logs/latest.log
grep ALPHA data/logs/latest.log | tail
```

### DYNAMIC OPTIMIZATION FIXTURE DEMO (T-139, 2026-06-10)

```bash
# Frozen-fixture comparison: naive rounding vs Carver dynamic
# optimization vs unrounded ideal at $5K / $50K. Engineering
# verification only — no backtest, no N_trials consumed. Fixture data
# embedded (scripts/t139_fixture_data.py, pinned 2024-05-10).
python -m scripts.demo_dynamic_optimization_t139
```

The optimizer itself is Engine C: `dynamic_optimization_enabled` in
`config/portfolio_settings.json` (default false — OFF is canon-inert,
see docs/Audit/dynamic_optimization_t139_2026_06_10.md).

### AFTER-TAX REPORTING DEMO (T-141, 2026-06-10)

```bash
# Pre-tax vs after-tax (taxable-IL) Sharpe/CAGR with block-bootstrap CIs
# on a backtest's trade logs (default: flat data/trade_logs pair).
# Report-only — no backtest, no N_trials. Rates from
# backtest_settings.json `tax_drag_model` (federal + IL 4.95%).
python -m scripts.demo_after_tax_t141 [run_dir]
```

Every performance summary now carries `after_tax_sharpe_taxable`,
`sharpe_roth`, `tax_drag_pct` + `after_tax_detail` (report-only; the
canon-changing `tax_drag_model.enabled` flag is separate). Router
validation: `core/account_router.py::validate_routing` against
`config/account_routing.json`. See
docs/Audit/after_tax_gate_t141_2026_06_10.md.

### CRISIS-REPLAY ANALYSIS — T-118b locked gate (T-143, 2026-06-10)

```bash
# The pre-registered T-118b second-read, push-button (director runs
# post-relaunch on REAL artifacts; fixture-only until then):
python -m scripts.crisis_replay_t118b \
    --on <overlay_on.csv> --off <overlay_off.csv> \
    --spx <sp500_tr.csv> --primary-config
# artifacts: date,equity,gross_notional per bar. Verdict line shows
# every locked criterion's value. Non-primary configs: drop
# --primary-config -> SENSITIVITY (no gate; addendum v2 §4).
```

Locked criteria + episode month-pinning live in the module's constants
block (transcribed from docs/Audit/t118b_preregistration_2026_06_10.md).
NOTE: no on-disk S&P 500 TR series covers 1999→present — see
docs/Audit/crisis_replay_harness_t143_2026_06_10.md (episode-list
findings + the ^SP500TR caching decision).

### AUCTION-EXECUTION CONVENTION + COST ACCOUNTING (T-146, 2026-06-10)

```bash
# Execution-cost accounting: current realistic-model convention vs
# OPG/CLS auction fills, per-fill ADV-bucketed, on an existing book.
# Accounting only — no backtest, no N_trials.
python -m scripts.demo_auction_execution_t146 [run_dir]
```

Backtest convention flag: `auction_execution` in backtest_settings.json
(`off`|`moo`|`moc`|`moo_moc`, default off = legacy bitwise) +
`auction_safety_bps` (1.0). moo = conservative timing-identical choice.
See docs/Audit/auction_execution_t146_2026_06_10.md (incl. the live-side
OPG/CLS design one-pager: 9:28 ET cutoff, dyn-opt whole-share coupling,
router/account batching).

### POSITION-BUFFERING COUPLED ACCOUNTING (T-148, 2026-06-11)

```bash
# Turnover/cost/tax-drag deltas between an OFF and ON run pair
# (accounting only — no performance comparison, zero N_trials):
python -m scripts.demo_position_buffering_t148 <off_run_dir> <on_run_dir>
```

Flag: `position_buffering_enabled` (false) + `buffer_fraction` (0.10)
in portfolio_settings.json. Composes AFTER dynamic optimization.
POSITION-level trade-to-edge — NOT T-098's refuted weight band; see
docs/Audit/position_buffering_t148_2026_06_11.md (incl. the
pre-registered enable-A/B spec).

### SAFE-F / CAR25 SIZING HEALTH (T-151, 2026-06-11)

```bash
# Bandy sizing-health metrics per account (Roth=pre-tax vs taxable-IL
# via the T-141 tax model). Reporting only — zero N_trials.
python -m scripts.demo_safef_car25_t151 [run_dir]
```

Every performance summary now carries `safe_f` + `car25_pct` +
`safef_detail` (seed-pinned block-MC; defaults are documented
reconstructions, configurable via optional `safef_car25` block in
backtest_settings.json). Record-dependent — sizing decisions use the
deep-window number. See docs/Audit/safef_car25_t151_2026_06_11.md.

### DIVERGENCE-MONITOR CALIBRATION (T-152, 2026-06-11)

```bash
# False-alarm grids -> operating points -> injected-divergence power
# (seed-deterministic; zero N_trials). Re-run on deeper run dirs to
# refresh the calibration.
python -m scripts.calibrate_divergence_monitors_t152 [run_dir]
```

Operating points (calibrated 2026-06-11, ~<=1 FA/yr): CUSUM-mean
k=1.0/h=5.0, CUSUM-var k=2.0/h=12.0, PH delta=0.05/lambda=20 (sigma
units — research params were mis-scaled ~80x; documented). Summaries
carry `divergence_alarms` + `divergence_detail` (shadow only). See
docs/Audit/divergence_monitors_t152_2026_06_11.md.

### COORDINATION — outbox watcher (T-114, 2026-06-06)

Run in the DIRECTOR worktree to get notified when any agent finishes a task
(automates the manual "X done, see outbox" relay). Read-only; globs
`agent_*_outbox.md` so it scales to agent C / specialists with no change.

```bash
python scripts/watch_coordination.py                 # poll forever (10s)
python scripts/watch_coordination.py --interval 5    # custom interval
python scripts/watch_coordination.py --once          # one snapshot + exit
```

Protocol: agents no longer write `docs/State/TASK_LEDGER.md` (conflict source);
the director writes the ledger row at merge time from the agent's outbox
"Proposed TASK_LEDGER row" section. See `docs/Coordination/PROTOCOL.md`.

### REPRODUCIBLE IMAGE BUILDS + SUBSTRATE PIN (T-127/T-131/T-133, 2026-06-10)

The ONLY sanctioned way to build the cloud backtest image. Raw
`docker build -f Dockerfile.backtest .` is DEPRECATED — it bakes live
worktree state (host __pycache__ → stale-bytecode execution, untracked
junk, uncommitted files); the T-125→T-127 saga came from exactly that.

```bash
# Build from a COMMIT (git archive; worktree-independent), verify the
# data substrate against the committed manifest, label provenance:
scripts/build_backtest_image.sh HEAD                      # → :dev + :sha-<short>
scripts/build_backtest_image.sh <ref> archondex-backtest:<tag>
# Inside the build (Dockerfile.backtest), after the data COPYs: the two pinned honest-N files
# are COPYd by name into /app/data/observability/ and `python -m scripts.honest_n_pin --verify`
# runs — exit 3 (PIN INVALID) fails the build, so the image cannot ship an N its pin disagrees
# with (re-pin #1, T-375 C6); then `scripts/sync_edge_registry.py --check --registry
# data/governor/_isolated_anchor/edges.yml` — the ANCHOR's registry, the one run_isolated restores and a cell
# executes from (the live edges.yml is not baked, T-133); it FAILS while the anchor disagrees with the code
# (2026-11-05: 9 code-registered edges absent from the May anchor — the re-anchor is a canon change). The staging mirrors
# the manifest scope: base_curve (verify only), the snapshot when present, the two files
# (absent = a named exit 65).

# Substrate manifest (pins data/processed + data/raw + data/macro + governor ANCHORS;
# the 9 live mutable governor files are excluded — T-131 policy). SCOPE since re-pin #1
# (T-375 C1, 2026-11-05): SUBSTRATE_DIRS += data/external/base_curve (the frozen 26-yr
# arm0 curve); SUBSTRATE_FILES += data/universe/delist_shares_snapshot.parquet + its .meta.json (the T-219
# shares snapshot; absent until written — WARNed and skipped, MISSING once pinned) and the
# honest-N gate's two inputs BY NAME, never the directory: data/observability/
# n_effective_2026-09-30.json + run_registry.sqlite — the names config/honest_n_pin.json
# carries (a `--pin --replace` must edit the manifest scope, the Dockerfile COPYs, the
# .dockerignore exceptions and build_backtest_image.sh's staging in the same act; locked).
# The drift footer counts hidden = total − shown (shown = up to 20 per class).
python3 scripts/gen_substrate_manifest.py verify           # check current state
python3 scripts/gen_substrate_manifest.py generate         # after a DELIBERATE change; commit in same PR — the MAIN tree, the committed default manifest, no --stamp-root (anything else REFUSES, exit 4: see below)

# Anchor update (deliberate, director-coordinated, 3 steps):
python -m scripts.run_isolated --save-anchor               # writes + chmods anchors 0o444
python3 scripts/gen_substrate_manifest.py generate         # re-pin
# commit the manifest in the SAME PR with the reason for the seed change

# THE VERIFY STAMP (2026-10-22; `core/substrate_stamp.py` — B's half of the campaign
# submit gate, docs/Sources/proposal_substrate_verify_stamp_janitor_2026-10-15.md §7).
# `generate` ALWAYS stamps: after writing the manifest it re-hashes the data a SECOND
# time against the file just written and records PASS (writer `repin`) for the new
# manifest's sha256 in the MAIN tree's data/state/substrate_verify_stamp.json; exit 1
# + a FAIL stamp if the data moved between the two passes; exit 3 + an ERROR stamp —
# never PASS — if the verify could not run. A bare `verify` NEVER writes the stamp.
# Exactly two writers exist: the re-pin step above, and the nightly janitor's
python3 scripts/gen_substrate_manifest.py verify --stamp-writer janitor_nightly   # the nightly's invocation ONLY
# Scratch runs: point BOTH the data root and the stamp elsewhere, so the real stamp is
# never touched (the manifest path may be absolute — the janitor verifies the runner
# tree's committed manifest against the MAIN tree's data this way):
python3 scripts/gen_substrate_manifest.py generate --root /tmp/x --stamp-root /tmp/x
python3 scripts/gen_substrate_manifest.py verify --root /path/to/data-root --manifest /abs/manifest.sha256 --stamp-root /tmp/x
# Exit codes: 0 PASS · 1 FAIL (drift; true counts + first paths on stderr) · 2 no manifest · 3 ERROR
# · 4 REFUSED (generate: a --manifest other than the committed default with no --stamp-root; nothing written).
# Reading: `core.substrate_stamp.read_stamp(manifest_digest(path))` — None is ABSENT
# (fix: run the nightly or re-pin); `StampUnreadable` is a torn write or a writer bug
# (fix: investigate; the writer sets an unreadable file aside, never deletes it).
# `FRESHNESS` = 48 h: a stamp older than that — a LOCAL re-pin never pushed, or two
# dead nightlies — is refused at the gate (ruled a FEATURE; the refusal names relay_gap).

# The cutover's write pass on a COPY (option (a), 2026-10-22; scripts/cutover_step1_pass.py).
# The WRITING subcommands (fresh-copy, pass, stage) REFUSE a path that resolves to any repo's
# data/processed; a copy lives under Dev/_substrate_candidates/. guard and label are READ-ONLY on
# any --cache, including the canonical one (which label exists to lock). The real-cache write is
# cutover day, a separate approved act.
python -m scripts.cutover_step1_pass fresh-copy --to /Users/jacksonmurphy/Dev/_substrate_candidates/<copy>   # from the canonical; refuses an existing target
python -m scripts.cutover_step1_pass pass --copy <copy> --today YYYY-MM-DD --tag <tag> [--only A,B]   # resumable; pass_<tag>.jsonl, write_log_<tag>.jsonl, provider_<tag>.log (UNFILTERED) beside the copy
python -m scripts.cutover_step1_pass guard --cache <dir> --start 2000-01-03 --end 2025-12-31 --out x.json   # the stale/holed-files guard's reading (exit 3 on defects); read-only on <dir>
python -m scripts.cutover_step1_pass label --cache <dir> --out x.json                                      # the universal convention label over every file (exit 3 if any unlabelled)
python -m scripts.cutover_step1_pass stage --copy <copy> --root <staging_root>                             # data/processed -> the copy; raw/governor/macro/universe -> the main tree
# T-387 option (a′) on the cutover copy (USER RULING 2026-11-12; runbook_cutover_day_2026-11-05.md §6). OFFLINE:
# raw Stooq from --raw-stooq (default the main tree's data/raw/stooq/daily/us), the yfinance reference from the
# cached --yf-dir (default v3's yf/; REFUSED without its _fetch_log.jsonl). Rewrites the PRE-seam span of every
# merged file with pre-seam bars (575) from drip to era_tr via tr_writer.era_tr_rewrite. Post-seam: Date/OHLCV
# and close_unadj (every row) byte-identical; ATR on the first 14 post-seam rows and PrevClose on the seam row
# change by construction (functions of pre-seam bars). Resumable (era_tr_<tag>.jsonl beside the copy, or --out-dir). Exit 0 all written,
# 2 a refusal, 3 below --min-free-gb. Run it on a DUPLICATE of the step-1 copy, never the pinned one.
python -m scripts.cutover_step1_pass fresh-copy --from <step1_copy> --to /Users/jacksonmurphy/Dev/_substrate_candidates/<new_copy>   # duplicate a copy (refuses an existing target)
python -m scripts.cutover_step1_pass era-tr --copy <copy> --tag <tag> [--yf-dir D] [--yf-manifest P|none] [--raw-stooq D] [--only A,B] [--out-dir D] [--min-free-gb 11]   # --yf-manifest default config/era_tr_reference_yf_manifest.sha256: the reference cache must EQUAL it, per file, or the run refuses; --yf-manifest none (rows marked UNVERIFIED) is scratch/test only and HALTS cutover day
python -m scripts.cutover_step1_pass era-tr --copy <copy> --dry-run --out-dir <scratch> --tag <tag>        # measure only: nothing in the copy is written
python3 scripts/gen_substrate_manifest.py generate --root <staging_root> --manifest ../<candidate>.sha256 --stamp-root <staging_root>  # the CANDIDATE manifest, beside the copy — never config/substrate_manifest.sha256
# --stamp-root ALWAYS on a candidate manifest (merged 2026-11-04): canonical_root() resolves the MAIN tree
# regardless of --root, so without it the candidate's PASS stamp would land in the real
# data/state/substrate_verify_stamp.json — harmless to the gate (it keys on the committed manifest's
# digest) but never to be written. ENFORCED since re-pin #1 (T-375 C3, 2026-11-05): `generate` REFUSES
# (exit 4, BEFORE any write, naming --stamp-root and the hazard) any --manifest that does not resolve to
# the MAIN tree's committed config/substrate_manifest.sha256 when --stamp-root is absent — a candidate
# manifest, a worktree's own config/, a scratch file all refuse. The one bare `generate` is the
# director's re-pin in the MAIN tree; the verify-stamp block above documents the flag.

# T-384 option (a′) — the era-aware drip repair, a CANDIDATE on a copy (2026-11-11;
# docs/Sources/proposal_drip_fix_a_prime_2026-11-11.md). Every subcommand REFUSES an --out inside any
# repo's data tree; the default --out is Dev/_substrate_candidates/drip_fix_a_prime_v4_2026_11_11/ (v4;
# v3 stays at drip_fix_a_prime_2026_11_11/). --yf-dir defaults to v3's yf/ cache (read-only from v4 on).
# Network: yfinance only (fetch); build/accept/manifest are offline on the cached yf/ directory.
python scripts/drip_fix_candidate_t384.py fetch [--yf-dir D] [--tickers A B] [--refetch] [--sleep 0.4]   # yfinance prices (fetch_yf_tr) + Ticker.dividends -> <yf-dir>/ ; resumable; _fetch_log.jsonl
python scripts/drip_fix_candidate_t384.py build [--yf-dir D] [--tickers A B] [--min-free-gb 15]         # pass 1 every reference (labels), pass 2 writes <out>/processed/; exit 2 on any refusal, 3 below --min-free-gb free
python scripts/drip_fix_candidate_t384.py accept [--yf-dir D]                                           # the §1 pre-declared test (+ v4's (iii)(c) and step audit) -> <out>/acceptance/summary.json + CSVs
python scripts/drip_fix_candidate_t384.py manifest                                           # <out>/MANIFEST.md5 over every file under <out>
# T-387: the era model, probe, labels and per-file build MOVED to engines/data_manager/era_tr.py (shared with the
# cutover writer); the script imports them — its commands and outputs are unchanged (build re-verified on 12 names
# byte-identical to v4, 2026-11-12).
# T-393 (2026-11-13, as amended): era_tr now runs a DISTRIBUTION GUARD — a missed dividend is refused only where no
# aligned bar of the reference close shows the drop (z* > 6), and a refused one with an unapplied Stooq spin-off is
# repaired from the close; `build` therefore differs from v4 on 3 files (DHR, ETN, XRX) — config/era_tr_v5_delta_t393.json.
# `accept` runs through run_acceptance(out, yf_dir, adir, candidate=None, extra_steps=None, labels=None): the providers
# let the SAME test run on a candidate held in memory; the defaults are the on-disk behaviour.
# Measure v5 against v4 WITHOUT a full copy (offline; verifies the pinned yf cache; halts below 9.5 GiB free; ~3 min):
python scripts/era_tr_v5_delta_t393.py run        # rebuild 575 files in memory; write ONLY the changed ones + label_changes.csv, unresolved_distributions.csv, delta.json, acceptance/ -> Dev/_substrate_candidates/era_tr_v5_delta_t393/ (29 MB)
python scripts/era_tr_v5_delta_t393.py manifest   # <out>/MANIFEST.md5; exit 5 above the 50 MB budget
# T-394 (2026-11-14): `cutover_step1_pass era-tr` applies the 11 PINNED Tier-1 Stooq corrections by default
# (config/stooq_corrections_tier1.json, pinned in engines/data_manager/stooq_tier1.py; refused on a sha256
# mismatch or a row naming a file the copy lacks); Tier 2 rides as a label in each write record.
python -m scripts.cutover_step1_pass era-tr --copy <copy> [--stooq-corrections none]   # 'none' = v5 only, recorded in every row; NOT the cutover's setting
#   a copy written with 'none' is a SCRATCH copy: `label` exits 5 on it, `stage` REFUSES it, and the run census FAILS it
#   (substrate_convention.n_stooq_label_not_recorded > 0). Exit codes of `label`: 0 ok · 3 unlabelled names · 5 no Stooq label.
python scripts/era_tr_tier1_measure_t394.py export-table   # (re)write the two config tables from T-390's v5-based corrections.parquet; prints the sha256s for the pins
python scripts/era_tr_tier1_measure_t394.py run            # rebuild 575 files in memory with the pinned table; bytes vs T-390's render; T-384's acceptance -> Dev/_substrate_candidates/era_tr_tier1_t394/ (~2 min)
python scripts/era_tr_tier1_measure_t394.py manifest       # <out>/MANIFEST.md5
```

Anchors are SHARED across worktrees by symlink (setup_agent_worktree.sh
does this for new worktrees; the 4 existing ones were converted
2026-06-10). Cloud `--job-timeout`: 26-yr cells = 21600 (6h), never
14400 — see CLOUD_USAGE.md timeout table.

### THE CAMPAIGN SUBMIT GATE — D's half: the stamp read + the anchor registry (2026-11-05)

`scripts/submit_arms_campaign.py` runs `enforce_substrate_gate` inside `load_spec`, BEFORE the
T-140 canon-anchor rule and before ANY AWS call — under `--dry-run` too. The agreed interface is
`docs/Sources/proposal_substrate_verify_stamp_janitor_2026-10-15.md` §7 (P2/P3/P5 are this side);
the ruling is the HIGH row in `docs/State/health_check.md` ("the campaign submit gate checks only
that the anchor KEYS exist"). Refusal order — each a `SystemExit` whose message names the STEP and
the FIX; the first refusal is the whole output:

- **(a) manifest committed** — the on-disk `config/substrate_manifest.sha256` must hash
  (`core.substrate_stamp.manifest_digest`) equal to `git show HEAD:config/substrate_manifest.sha256`.
  Uncommitted (both digests named), absent at HEAD, not a git checkout → refuse. FIX: commit the
  re-pin (`gen_substrate_manifest.py generate`, in the same PR) or run from the pinned checkout.
- **(b) stamp present** — `read_stamp(digest)` in the MAIN tree's `data/state/substrate_verify_stamp.json`
  (resolved via the git common dir, so a worktree reads the one real stamp). ABSENT (no file, or
  only other digests — named) → "run the nightly or re-pin"; `StampSchemaUnknown` / `StampUnreadable`
  → named (a torn write or a writer bug; the writer sets an unreadable file aside); an unresolvable
  location → refuse.
- **(c) stamp PASS** — FAIL or ERROR refuse naming result, writer, verified_at, counts, first paths
  (FAIL = drift: re-pin or restore; ERROR = the verify could not run: fix that first, never a PASS).
- **(d) stamp fresh** — older than `FRESHNESS` (48 h): "stamp expired; is the re-pin pushed? (the
  relay_gap row)" — an unpushed LOCAL re-pin's PASS cannot license cloud submits for long (ruled a
  FEATURE, R3); dated more than 5 min in the future → refuse (a stamp cannot extend its own freshness).
- **(e: anchor registry committed)** — FIRST, the registry a submit honours is the COMMITTED one
  (review F3): the on-disk `config/anchors.json` must hash equal to `git show HEAD:config/anchors.json`.
  An uncommitted edit (both sha256s named — a forged digest on disk is not a pin), a staged-not-
  committed edit, a file absent at HEAD, or absent on disk → refuse. FIX: "commit the registry —
  `anchors_registry.py add` writes history, a submit never does; restore config/anchors.json from git
  if it is missing". The rule for a registry path given explicitly (`anchors_path`, the locks' hook):
  it must lie INSIDE the checkout and is checked by its path relative to the tree; a registry outside
  the checkout is "not a pin", however sound its content. The path is taken LEXICALLY — no symlink is
  followed — and a symlink at or above `config/anchors.json` on disk ("… is a symlink (→ target) — the
  registry must be a regular committed file"), a non-regular file, or a symlink blob (mode 120000) at
  that path in HEAD each refuse, so a link cannot re-point the check at another committed file's blob
  (review F11).
- **(e) the anchor** — then a spec `anchor` block must be in the registry: matched by `canon_md5`
  (the SHORTER of the two lowercase hex strings is a prefix of the longer, both ≥ 8 hex; so the
  recorded prefix `158fe678` matches), on the SAME image (a full ECR ref reduces to its `sha-<short>`
  tag), measured under the CURRENT manifest's digest. Absent → named with the registered ids; image
  mismatch → both named; digest mismatch → "(e: anchor substrate)" names EVERY same-image candidate
  (`id → the digest it was measured under`) beside the current digest (review F2), FIX: re-run the
  anchor on this substrate (N≥3 bitwise-unanimous arm0), `anchors_registry.py add` a NEW entry; the
  old stays as history. More than ONE candidate under the current digest → "(e: anchor ambiguous)"
  names every id — file order never picks (review F1); FIX: cite a longer `canon_md5` or the full
  value. A spec with NO anchor block passes (e); the T-140 baseline-arm rule then decides.
  (a)–(d) apply to every spec, single-arm included.

The record `{manifest_digest, manifest_s3_prefix_md5, tree_head, stamp: {result, writer, verified_at,
counts, tree_head}, anchor: <the registry entry or null>, anchors_path, checked_at}` is printed as
`[gate] …`, stored on the spec as `_substrate_gate`, and written into
`data/cloud_runs/<campaign>_<launch_ts>.json` as `substrate_gate`, so a post-run reader sees which
substrate the cells ran under. The gate NEVER writes the stamp or the registry and makes no AWS call.

```bash
python -m scripts.submit_arms_campaign --spec <spec.json> --dry-run   # the gate runs first; a refusal is the whole output
python scripts/anchors_registry.py verify                              # schema + every digest hex + no duplicate ids; exit 3 on a defect
python scripts/anchors_registry.py add --anchor-id <id> --canon-md5 <32 hex> [--canon-md5-is-prefix] \
    --window-start YYYY-MM-DD --window-end YYYY-MM-DD --label <label> --image sha-<short> \
    --source "<doc path:line>" --measured-on YYYY-MM-DD [--status current|history] [--job-definition ...] [--notes ...] \
    [--anchors <path>] [--tree <checkout>]
# add: substrate_manifest_digest = the CURRENT committed manifest's, P2-checked (uncommitted / absent at HEAD /
# not a checkout → exit 4, nothing written); an ABSENT --anchors path → exit 4 ("restore config/anchors.json from
# git" — add appends to an existing registry, never creates one; the bootstrap is over, review F4); an existing
# id → exit 4; a prefix without the flag → exit 4; an unwritable directory → exit 4 with the message, never a
# traceback; never edits another entry; atomic write; records the S3-prefix md5 beside the digest. COMMIT the
# result in the same PR — the gate honours only the committed registry. Run it ONLY after an N≥3
# bitwise-unanimous arm0 run on THIS substrate + image — never from a submit, never by hand-editing the file.
# Exit codes: 0 ok · 2 usage · 3 defective registry (verify) · 4 refused (add).
```

State on 2026-11-05: the four registered anchors are `history` — the three T-167 anchors (2022
`eb48742e`, 16yr `3e9ea427`, 26yr `158fe678`; image `sha-4c0fc16`) were measured under the T-167
manifest `a4767e20…` (md5 `be219d7f`, proven from the image's commit and the T-175 doc), the T-215
GFC anchor (`67784c1b…`, `sha-3863ef8`) under the T-219 manifest `4b34ea82…` (md5 `9fe5c27e`) — so
every multi-arm submit citing one REFUSES at (e) under re-pin #1's manifest (`48da855e…`) until
cutover day's re-anchor adds new entries. Locks: `tests/test_submit_gate_d_half_2026_11_05.py`.

### PAPER CLOUD LOOP — build / deploy / fire the sleeve (T-186 / T-238)

The daily paper loop is a SEPARATE lean image (`Dockerfile.paper`, ~600MB,
no data substrate) built by its OWN sanctioned wrapper (git-archive
provenance, same discipline as the backtest image). ECR repo is shared
(`archondex-backtest`); paper images are tagged `paper-sha-<short>`.

```bash
# 1. ECR login (once per shell; needs the docker daemon up)
aws ecr get-login-password --profile archondex --region us-east-1 \
  | docker login --username AWS --password-stdin \
      407539788432.dkr.ecr.us-east-1.amazonaws.com

# 2. Build+push the lean paper image from a COMMIT (never the worktree)
REF=407539788432.dkr.ecr.us-east-1.amazonaws.com/archondex-backtest:paper-sha-$(git rev-parse --short HEAD)
scripts/build_paper_image.sh HEAD "$REF"

# 3. Register the jobdef rev + (re-)point the schedule DISABLED. --no-secret
#    reuses the existing Secrets Manager creds; NEVER pass --alert-email here
#    (the director owns the SNS subscription). The jobdef env carries
#    ARCHONDEX_PAPER_STRATEGY=trend_sleeve + ARCHONDEX_SLEEVE_NOTIONAL_CAP.
scripts/deploy_paper_cloud_trigger.sh --image "$REF" --no-secret --schedule-disabled
#    CAUTION (read 2026-12-21): NOT for the live fleet. This script PUTs
#    iam_exec_secret_policy.json, a ONE-ARN document, which revokes the other grants
#    (every account then fails to start). --schedule-disabled writes State=DISABLED
#    onto the live account-1 schedule. job_definition.json's retryStrategy is
#    attempts=1, but live has the T-350e pull retry. To move account 1 to a new image,
#    use scripts/redeploy_one_account.py (the "Redeploy ONE account" section below).

# 4. Fire ONE armed run manually (in-window: OPG submit window is 7pm-9:28am
#    ET; fills at the next 9:30 open). The jobdef env already selects the
#    sleeve + $10k cap, so no container-overrides are needed.
aws batch submit-job --profile archondex --region us-east-1 \
  --job-name paper-armed-sleeve-t238 --job-queue archondex-backtest-queue \
  --job-definition archondex-paper-cloud-day

# 5. ENABLING the schedule is USER-ONLY and gated (armed-run-clean AND T-255):
#    aws scheduler update-schedule --name archondex-paper-daily --state ENABLED ...
#    Do NOT run this from an agent — it is the go-live trigger.
```

The build refuses (exit 68) when a data file it copies into the image is too old. To see the
ages without building (T-448; rules and waivers are in `paper_trader/baked_data.py`):

```bash
python paper_trader/baked_data.py --root .
```

Verify a run: `aws batch describe-jobs --jobs <id>` (SUCCEEDED = canonical
exit 0), CloudWatch log group `/aws/batch/job` stream prefix `paper-cloud`,
and the durable state under `s3://archondex-results-407539788432/paper_state/`.

### FLEET DRIFT CHECK — run BEFORE any provisioning touch (T-329b)

```bash
# READ-ONLY. Diffs the checked-in templates against the LIVE AWS resources.
# Exit 1 = drift. Non-negotiable pre-flight: a live hand-fix that was never
# written back is silently REVERTED by the next provisioner re-run, while
# every log line still reads success. Already caught three: a live
# archondex/anthropic-api grant the template didn't render (a blind PUT =
# fleet-wide LLM blackout), missing DLQ + fast-fail on the schedules, and
# each new S3 state prefix needing an explicit job-role grant.
python scripts/diff_live_paper_infra.py
```

### PRE-IGNITION FLAT-CHECK — verify a paper account from the BROKER (T-329b)

The CLI user deliberately has NO `secretsmanager:GetSecretValue`, so an
account's true state cannot be read from the laptop. Ask the container
instead: a read-only Batch job on that account's jobdef, with the command
overridden so the paper entrypoint never runs. Never trust dashboard memory
that an account is flat — check it ([NN-FIRST-ARTIFACT]).

```bash
cat > /tmp/flatcheck.py <<'PY'
import json
from paper_trader.paper_client import AlpacaPaperClient
c = AlpacaPaperClient(); a = c.get_account(); pos = c.list_positions()
TERM = {"filled","canceled","expired","rejected","done_for_day","replaced"}
op = [o for o in c.list_orders() if str(o.get("status","")).lower() not in TERM]
print("FLATCHECK " + json.dumps({"status": a.get("status"), "equity": a.get("equity"),
      "n_positions": len(pos), "n_open_orders": len(op), "positions": pos}, default=str))
print("FLAT=%s" % (not pos and not op))
PY
python -c "import json;print(json.dumps({'command':['python','-c',open('/tmp/flatcheck.py').read()]}))" > /tmp/ov.json
aws batch submit-job --profile archondex --region us-east-1 \
  --job-name preignition-flatcheck --job-queue archondex-backtest-queue \
  --job-definition archondex-paper-<acct> --container-overrides file:///tmp/ov.json
# then read the log stream from describe-jobs → container.logStreamName
```

### Redeploy ONE account without touching the others (surgical clone)

`provision_paper_fleet.py --image "$REF"` bumps the WHOLE fleet. Use it when the
fleet should move together. When a fix is account-specific — or when another
account is mid-observation and must not gain a variable — clone that account's
LIVE jobdef and change ONLY the image. Used for account-2 at T-350g (rev 17→18,
paper-sha-8901ef5) while accounts 1 and 3 deliberately stayed on c288c42.

```bash
# 1. Read the LIVE revision and assert the ONLY delta is the image. Never
#    re-render from a template: hand-fixes that were never written back get
#    silently reverted (the stranded-fix class, 2026-07-28).
#    scripts/redeploy_one_account.py does exactly this and refuses on any
#    other diff; it prints "diff-vs-LIVE: image ONLY ✓" before registering.
python scripts/redeploy_one_account.py --account offense-sso --image "$REF"
#    ^ DRY RUN by default: prints the diff verdict and the schedule repoint it
#      WOULD make, and writes nothing. Add --execute to register + repoint.

# 2. Repoint the schedule at the NEW revision-pinned ARN, PRESERVING State.
#    A bare revisionless ARN fails the scheduler role's `:*` IAM pattern and
#    every submit AccessDenies silently (the 2026-07 two-week outage). The
#    script asserts ":" is present in the ARN tail and never writes State.
# 3. Verify by READBACK, then the drift gate:
aws scheduler get-schedule --name archondex-paper-<acct>-daily \
  --profile archondex --region us-east-1
python scripts/diff_live_paper_infra.py     # must print "No drift."
```

Verification is the NEXT SCHEDULED FIRING, never a manual submit — a manual run
proves the image, not the wiring that invokes it.

**Adding ONE secret binding to an account (`--add-secret`, T-452 deploy half).**
`--add-secret ENV=SECRET_ID` appends `{"name": ENV, "valueFrom": "<ARN>:ENV::"}` to
the clone (the JSON key inside the secret is the env name). The guard widens to the
image plus exactly the declared entries APPENDED. It refuses unless (a) the secret
exists (`describe-secret`; the value is never read), (b) the LIVE exec role grants
`GetSecretValue` on its ARN (an unconditional Allow; a Deny or a Condition fails
closed), and (c) the name is not already bound. An identical binding already on LIVE
prints `ALREADY PRESENT` and the run is image-only, so a re-run never double-binds.
After `--execute` the registered revision is read back (image, the binding exactly
once) before the schedule is touched. SECRET_ID must be `archondex/<name>` or its
ARN; anything else is refused without being echoed, in case a value was pasted.
Every run, with or without `--add-secret`, reads the schedule FIRST. It refuses, naming
both revisions, when the newest ACTIVE revision is not the one the schedule fires (an
orphan: registered by hand, or left by a refused readback). It never clones a
revision the schedule does not run.

```bash
python scripts/redeploy_one_account.py --account offense-sso --image "$REF" \
  --add-secret FRED_API_KEY=archondex/fred-api            # dry run; add --execute
```

The grant for (b) is its own step, the provisioner's union (live ∪ fleet ∪ FRED,
never revokes, readback-verified, no write when nothing is missing). No jobdef,
schedule or alarm is touched:

```bash
python scripts/provision_paper_fleet.py --exec-grants-only             # plan only
python scripts/provision_paper_fleet.py --exec-grants-only --execute   # PUT + readback
```

#### RUNBOOK — the FRED API key on all three paper accounts (T-452, director)

`REF` = a paper image built from a commit at or after `9c6a37c2` (T-452's code),
using steps 1–2 of the PAPER CLOUD LOOP section; the same `REF` goes to all three. Do
NOT use `deploy_paper_cloud_trigger.sh` or the full provisioner for this: both
re-render jobdefs from templates.

**The rollout is STAGED.** Fargate fetches EVERY bound secret before the container
starts. A malformed `archondex/fred-api` (plaintext instead of key/value, a key not
spelled exactly `FRED_API_KEY`, a customer-managed KMS key) or a missing grant fails
the WHOLE run of every account that binds it, at task start: no reconcile, no
trading, no alt-data. So account 2 (`offense-sso`, halted by design) goes first as
the canary. Accounts 1 and 3 follow only after the canary's scheduled firing passes.

```bash
# 0. Pre-flight. Expect exit 1 and EXACTLY 4 findings: "exec-role policy: MISSING a
#    grant matching 'archondex/fred-api'" and "FRED_API_KEY NOT YET DEPLOYED" on
#    cloud-day, offense-sso and ai-trader. Any other finding: stop and reconcile it first.
python scripts/diff_live_paper_infra.py
```

**1. Create the secret: the USER, in the console (primary route).** The director's
CLI user cannot create secrets outside `archondex/alpaca-paper*`.

- AWS console → Secrets Manager, region **US East (N. Virginia) `us-east-1`** →
  *Store a new secret*.
- Secret type: **Other type of secret**.
- Key/value pairs, on the **Key/value** tab (not Plaintext): one row, key
  **`FRED_API_KEY`** (exact case), value = the 32-character key from `.env`.
- Encryption key: **`aws/secretsmanager`** (the default). A customer-managed key
  breaks every run: the exec role has no `kms:Decrypt`.
- Next → Secret name **`archondex/fred-api`** (exact). Resource permissions:
  **none**. Replication: none.
- Next → Rotation: **off** (no rotation) → Next → *Store*.

Alternative, ONLY for a CLI principal that has `secretsmanager:CreateSecret` on that
name. Run it from the main checkout (a worktree has no `.env`). The value goes
`.env` → a pipe → Secrets Manager: never argv, a file or the terminal.

```bash
python3 - <<'PY'
import json, re, subprocess, sys
line = next((l for l in open(".env") if l.startswith("FRED_API_KEY=")), "")
v = line.split("=", 1)[-1].strip()
if not re.fullmatch(r"[0-9a-f]{32}", v):
    sys.exit("FRED_API_KEY in .env is not 32 hex characters (value not shown)")
r = subprocess.run(["aws", "secretsmanager", "create-secret", "--name", "archondex/fred-api",
                    "--description", "FRED API key for the paper fleet alt-data step (T-452)",
                    "--secret-string", "file:///dev/stdin", "--query", "ARN",
                    "--output", "text", "--profile", "archondex", "--region", "us-east-1"],
                   input=json.dumps({"FRED_API_KEY": v}), text=True)
sys.exit(r.returncode)
PY
```

```bash
# Readback (either route). Metadata only: the CLI user has no GetSecretValue, so the
# key/value SHAPE cannot be read from here. The canary in step 3a is what proves it.
# Kms must be null (the default key):
aws secretsmanager describe-secret --secret-id archondex/fred-api \
  --query '{Name:Name,ARN:ARN,Kms:KmsKeyId}' --profile archondex --region us-east-1

# 2. Grant the exec role: the union, dry run then write. The write is read back by the
#    tool ("readback verified"). It REFUSES, with no write, if any live statement is
#    not a plain unconditional Allow secretsmanager:GetSecretValue. Confirm 5 ARNs,
#    the 4 old ones unchanged:
python scripts/provision_paper_fleet.py --exec-grants-only            # "+ grant archondex/fred-api-…"
python scripts/provision_paper_fleet.py --exec-grants-only --execute
aws iam get-role-policy --role-name archondex-paper-exec-role \
  --policy-name read-alpaca-paper-secret --query PolicyDocument --profile archondex

# 3a. CANARY — offense-sso ONLY. Dry run, read it, then the same line + --execute.
#     The dry run must print "schedule archondex-paper-offense-sso-daily fires
#     archondex-paper-offense-sso:31 = the newest ACTIVE ✓", "secret FRED_API_KEY:
#     exists ✓ granted … ✓ not yet bound ✓", "CHANGE secrets + FRED_API_KEY" and
#     "diff-vs-LIVE: image + 1 declared secret(s) appended (FRED_API_KEY) ONLY ✓".
#     NOTE the LIVE revision it prints (31 on 2026-12-21): that is the rollback target.
python scripts/redeploy_one_account.py --account offense-sso \
  --image "$REF" --add-secret FRED_API_KEY=archondex/fred-api
```

**Read the canary's next SCHEDULED firing** (09:50 ET on the next trading day; never a
manual submit):

```bash
JID=$(aws batch list-jobs --job-queue archondex-backtest-queue \
  --filters name=JOB_NAME,values=paper-offense-sso-day \
  --query 'sort_by(jobSummaryList,&createdAt)[-1].jobId' --output text \
  --profile archondex --region us-east-1)
aws batch describe-jobs --jobs "$JID" --profile archondex --region us-east-1 \
  --query 'jobs[0].{def:jobDefinition,status:status,reason:statusReason,exit:container.exitCode,creason:container.reason,stream:container.logStreamName}'
aws logs tail /aws/batch/job --log-stream-name-prefix <stream from above> --since 1d \
  --filter-pattern '"fred_rate_path"' --format short --profile archondex --region us-east-1
```

- **PASS:** `def` ends with the NEW revision; the container STARTED, so an `exit` code
  is present; and the log line reads `7. ALTDATA … fred_rate_path: archived … ; via the
  FRED API route`. Account 2 halts by design, so `status` FAILED with `exit` 70 is its
  normal day. On 2026-12-21 it read exit 70 and
  `fred_rate_path: FAILED (HTTPError: HTTP Error 403: Forbidden)`.
- **FAILED AT TASK START:** `status` FAILED with NO `exit` code and no log stream. For a
  secret, `reason`/`creason` typically names a `ResourceInitializationError` retrieving
  it. This means the secret's SHAPE (plaintext, wrong key case, a customer KMS key) or
  the GRANT is wrong. Do NOT redeploy accounts 1 and 3. Before the canary's next
  firing, repoint its schedule back to the previous revision. This does by hand what
  `redeploy_one_account.repoint()` does, using the get-schedule / update-schedule
  procedure under "ENABLE with a StartDate". State is kept verbatim:

```bash
aws scheduler get-schedule --name archondex-paper-offense-sso-daily \
  --profile archondex --region us-east-1 --output json > /tmp/sched.json
python3 - <<'PY'
import json
PREV = "31"   # the LIVE revision step 3a's dry run printed (31 on 2026-12-21)
s = json.load(open("/tmp/sched.json"))
inp = json.loads(s["Target"]["Input"])
inp["JobDefinition"] = inp["JobDefinition"].rsplit(":", 1)[0] + ":" + PREV
s["Target"]["Input"] = json.dumps(inp)
for k in ("Arn", "CreationDate", "LastModificationDate", "Version"):
    s.pop(k, None)
json.dump(s, open("/tmp/sched_update.json", "w"))
PY
aws scheduler update-schedule --cli-input-json file:///tmp/sched_update.json \
  --profile archondex --region us-east-1
aws scheduler get-schedule --name archondex-paper-offense-sso-daily \
  --profile archondex --region us-east-1 --query '{State:State,Input:Target.Input}'
#   READ BACK: Input ends ":31", State unchanged.
```

Then correct the secret in the console (key/value `FRED_API_KEY`, `aws/secretsmanager`)
or the grant (step 2). Then repoint to the new revision the same way (`PREV` = the new
revision). The jobdef was right; only its input was wrong. Read the next firing
again. While the schedule fires the older revision, `redeploy_one_account.py` refuses
for this account: the newest ACTIVE revision is not the one fired, and the refusal
names both. That is by design.

- **STARTED, BUT FRED STILL FAILS** (added by the director 2026-12-21 on the second
  review): the new revision ran and the container started (exit 70 on account 2), but
  the line reads `fred_rate_path: FAILED (FRED API route: …)`, for example an HTTP 400
  for a mistyped key. Or it reads `keyless CSV route, no FRED_API_KEY`, meaning the stored
  value is empty. The binding works and the VALUE is wrong. Runs are unaffected, so do NOT
  roll back. Correct the value in the console (same name, same key `FRED_API_KEY`), read
  the next firing again, and hold 3b until it PASSES.
- **Rollback for 3b** (if account 1 or 3 later fails at task start): the same procedure as
  above, with `--name archondex-paper-daily` and `PREV = "49"` for account 1, and
  `--name archondex-paper-ai-trader-daily` and `PREV = "19"` for account 3. Those are the
  live revisions of 2026-12-21; use the ones the 3b dry runs print if they have moved.

```bash
# 3b. ONLY after the canary PASSES: account 1, then account 3, each dry run then
#     --execute. Not within minutes of a firing (09:45 / 09:50 / 09:55 ET). Read each
#     one's next scheduled firing the same way (JOB_NAME paper-cloud-day /
#     paper-ai-trader-day). Account 1's schedule predates the naming convention.
python scripts/redeploy_one_account.py --account cloud-day --schedule archondex-paper-daily \
  --image "$REF" --add-secret FRED_API_KEY=archondex/fred-api
python scripts/redeploy_one_account.py --account ai-trader \
  --image "$REF" --add-secret FRED_API_KEY=archondex/fred-api
#    Until all three are done, the drift gate still lists the accounts not yet
#    redeployed (2 findings after the canary alone); that is expected. A re-run after a
#    partial deploy prints ALREADY PRESENT.

# 4. After all three: the drift gate must print "No drift." (exit 0):
python scripts/diff_live_paper_infra.py
```

The first artifact is each account's next SCHEDULED firing, not a manual submit
([NN-FIRST-ARTIFACT]): its `7. ALTDATA … ; via the FRED API route` line. Rollback is
a schedule repoint, never a deregistration.

### ACCOUNT 3 — the stage-2 AI trader (`--strategy llm_analyst`, T-329/T-329b)

```bash
# Provision (jobdef + DISABLED schedule + alarms). Run the drift check FIRST.
python scripts/provision_paper_fleet.py --image "$REF"
```

Jobdef env specific to this account: `ARCHONDEX_PAPER_STRATEGY=llm_analyst`,
`ARCHONDEX_PAPER_STATE_PREFIX=paper_state_ai_trader` (a NEW prefix — the
inherited btc-sleeve prefix stays intact as the archive),
`ARCHONDEX_NOTES_SOURCE_PREFIX=paper_state` (where it cross-reads account-1's
analyst notes read-only), `ARCHONDEX_TRADING_KILL_SWITCH=0`,
`ARCHONDEX_SLEEVE_NOTIONAL_CAP=10000` (the analyst stream's sub-budget).
Secret is the INHERITED `archondex/alpaca-paper-btc-sleeve` — aliased in
config, never renamed (a rename touches IAM ARNs and the jobdef binding).

**Tripping the trading kill switch** — three surfaces, by latency. Any one
halts; a halt STOPS NEW ORDERS and NEVER liquidates:

```bash
# 1. FASTEST — one S3 object, effective next run, no deploy at all:
echo "halted <who/why/when>" | aws s3 cp - \
  s3://archondex-results-407539788432/paper_state_ai_trader/data/state/TRADING_HALT \
  --profile archondex
#    clear it by deleting that object.
# 2. jobdef env ARCHONDEX_TRADING_KILL_SWITCH=1 (a jobdef revision, no rebuild)
# 3. config/llm_settings.json → llm.trading_kill_switch (needs an image rev).
#    NB llm.kill_switch (the SPEND switch) also halts trading: the constructor
#    consumes YESTERDAY's note, so halting spend alone still trades one more day.
```

Read the day's stream verdict from the heartbeat's `streams.llm_analyst`
block (`note_as_of`, `n_orders`, `reject_reason`, `halted`, `notes_pull_ok`)
— "0 orders" alone never says which of the four reasons applied.

### ENABLE with a StartDate — skip occurrences BEFORE a dependency exists (T-329d)

Used at account-3 ignition (2026-08-20): the constructor consumes YESTERDAY's
note, so the first firing had to land the day AFTER the first daily/v3 note.
EventBridge Scheduler's `StartDate` makes that mechanical — the schedule is
ENABLED tonight but every cron occurrence before StartDate is skipped, so no
human has to be present in between to flip it at the right moment.

```bash
# update-schedule REPLACES the whole schedule config: always GET the live
# schedule first, mutate only State+StartDate, and send everything back
# (dropping Target/RetryPolicy/DLQ here silently reverts the July lessons).
aws scheduler get-schedule --name archondex-paper-ai-trader-daily \
  --profile archondex --region us-east-1 > /tmp/sched.json
# ... keep Name/ScheduleExpression/Timezone/FlexibleTimeWindow/Target verbatim,
#     set State=ENABLED + StartDate=<ISO8601 with offset>, then:
aws scheduler update-schedule --cli-input-json file:///tmp/sched_update.json \
  --profile archondex --region us-east-1
# READ BACK State + StartDate + Target.Input's :N pin after every update.
# First firing = first cron occurrence AFTER StartDate in the schedule's TZ.
```

### DIAGNOSE a schedule that never fires — DLQ count first (T-329d postmortem)

A scheduler-side AccessDenied leaves ZERO trace in Batch (no FAILED job — the
submit never arrives); the only artifacts are DLQ messages. Found 2026-08-25:
the ai-trader schedule was ENABLED and correct, but the SCHEDULER role's
`submit-paper-job` policy had never learned the new jobdef ARN — the same class
as the July outage, one IAM layer over.

```bash
# 1. Message COUNT (the CLI user has this; one message per dead firing):
aws sqs get-queue-attributes --profile archondex --region us-east-1 \
  --queue-url https://sqs.us-east-1.amazonaws.com/407539788432/archondex-scheduler-dlq \
  --attribute-names ApproximateNumberOfMessages
# NB: sqs:ReceiveMessage is DENIED for the CLI user — the count is the signal,
# the message bodies need the console (or a policy grant, the user's call).
# 2. The likely cause when count > 0 and the schedule is new:
aws iam get-role-policy --role-name archondex-paper-scheduler-role \
  --policy-name submit-paper-job --query PolicyDocument --profile archondex
#    → is the new jobdef's ":*" ARN in Resource? provision_paper_fleet.py now
#      extends this policy itself (union+readback), and diff_live_paper_infra.py
#      asserts every scheduled jobdef is covered — run the drift check first.
# 3. Alarm subtlety: a dead-man alarm that went ALARM at CREATION (missing-data
#    = breaching, before the first scheduled run was ever due) never TRANSITIONS
#    on the real miss — so no new notification fires. Check StateUpdatedTimestamp,
#    not just StateValue.
```

## Alt-data daily archivers (Info-Layer program, Lane 2.1 Phase A — 2026-07-07)

```bash
# Run both snapshot archivers once (idempotent; dedup on (snap_date,id) /
# (date, archive_vintage)). Kalshi+Polymarket+GPR/EPU/GDELT, then FINRA
# regsho/FTD/short-interest/NAAIM/margin. Output: data/macro_data/alt/*.parquet
.venv/bin/python scripts/archive_altdata_t136.py
.venv/bin/python scripts/archive_positioning_t136.py
# 2026-11-17 — the prediction-market archive:
#  - kalshi_snapshots.parquet now reads the *_dollars / *_fp fields; every row from July
#    to 2026-11-17 is price-less (the legacy fields went null);
#  - polymarket_snapshots.parquet gains best_bid/best_ask/last_trade_price/spread/liquidity;
#  - both REFUSE to write a day in which every price is null (a "FAILED … LOUD" line; the
#    verifier's zero-fresh-rows gate then fails the wrapper);
#  - kalshi_resolutions.parquet / polymarket_resolutions.parquet: each run looks up
#    ≤ 300 captured-with-a-price markets past their close/end with no final outcome yet
#    (local launchd path only; the cloud pulse runs the snapshots, not the resolvers).
# Privacy: the owner's contact UA goes to sec.gov hosts ONLY; every other host gets
# "ArchonDEX-research/1.0" (locks: tests/test_archive_altdata_ua_privacy.py).
#   (Since T-419/T-452 the FRED hosts — fred.stlouisfed.org and api.stlouisfed.org — get
#   urllib's own client name instead; tests/test_t419_fred_client_name.py.)
# 2026-12-21 (T-452) — the two FRED pulls (fred_rate_path.parquet, and the live tail of
#   credit_spread_oas.parquet) read FRED's official API (api.stlouisfed.org/fred/series/
#   observations) when FRED_API_KEY is in the environment, and the keyless fredgraph.csv
#   when it is not. FRED's CDN has answered 403 to every scripted fredgraph.csv request
#   since the afternoon of 2026-12-18, so WITHOUT the key both pulls fail. The script's
#   __main__ loads the repo's .env (core/env.py: never over a variable already set), so
#   the laptop's launchd run uses the key; the cloud pulse imports the module and reads
#   the job's own environment, whose job definitions do NOT carry the key (adding it is
#   the owner's decision) — so the cloud stays on the CSV route and fails visibly.
#   Every FRED line names its route: "... via the FRED API route" / "FAILED (FRED API
#   route: ...)" or "keyless CSV route, no FRED_API_KEY". No fallback between routes. The
#   key goes to api.stlouisfed.org only (https, no redirect followed) and is redacted
#   from every line; rows are unchanged ((series, observation_date, value); "." dropped).
# 2026-11-19 (T-405) — the Kalshi archive selects by SERIES:
#  - every kalshi_snapshots.parquet row before 2026-11-19 is a KXMVE sports parlay with no
#    quote (kept, never rewritten); use rows with selector == "series_v1" (+ series_ticker);
#  - the daily snapshot reads ONLY config/kalshi_macro_series.json (reviewed + committed;
#    401 series on 2026-11-19: ~5.7k rows, ~400 requests, ~86 s, 2 workers). It writes
#    NOTHING (FAILED … LOUD) when the list is missing/empty, no market comes back, any price
#    is outside [0, 1] (a units change), or < 50 % of rows carry a real quote (bid > 0,
#    last > 0, or 0 < ask < 1; 99.4 % on 2026-11-19). On a PARTIAL day (< 90 % of listed
#    series completed — an empty pull counts as completed — or the budget cut the run) it
#    keeps the real rows but the line says FAILED and the daily run exits 1, so the
#    wrapper alarms. The line names the list's discovered date and WARNs past 60 days.
#    The daily run exits 1 ONLY on a FAILED kalshi / kalshi_resolve / polymarket_resolve
#    line (the other feeds stay gated by the freshness verifier and cadence budgets).
#    The resolvers look up only rows with a real quote (locks:
#    tests/test_archive_kalshi_series.py).
#  - discovery keeps a series with an open event, or a recurring (not one_off) series whose
#    latest settled event closed within 120 days (one quarterly cycle + 4 weeks; the close
#    is read from the historical API when the event settled before the cutoff), so
#    weekly/monthly/quarterly series between events stay listed; ~650 extra lookups.
#  - kalshi_resolutions.parquet: resolves ONLY selector == "series_v1" rows, ONE GET PER
#    EVENT (/events/{event_ticker}; ≤ 150 events/run, earliest close first; ~35-45 events
#    close a day, so ~40 requests/day). Never-asked events go first; re-asks of events not
#    yet settled follow, least recently asked first, and one whose close is > 30 days old is
#    re-asked at most weekly. Markets settled before /historical/cutoff (~2 months back)
#    leave the live API (the live event lists 0 markets, /markets/{t} 404s) but stay in
#    the historical API: a ticker missing from its live event listing, or in an event that
#    404s, is looked up by event in /historical/markets?event_ticker=, then on its own
#    (live /markets/{t}, then /historical/markets/{t}; ≤ 50 tickers/run). It is recorded
#    final "not_found" ONLY when both single-market endpoints 404, and never marked final
#    from a listing that lacks it, nor from a single-market answer for another ticker.
#    A ticker whose lookup errors gets a NON-final row (status "lookup_error",
#    resolved_via "error") so the stale-event weekly hold applies to it — filter
#    final == True for outcomes. New columns: expiration_value (the underlying's settle
#    value), resolved_via (event | historical | market | market+historical | error).
#    Kalshi timestamps come as "…:00Z" and "…:00.484355Z"; the module parses them with
#    format="ISO8601" (pandas 3 otherwise NaTs the second shape silently), and discovery
#    FAILS (config not written) if a returned lookback close does not parse.
# Re-discover the series list from the live API (rewrites the config; ~3 min, ~600
# requests; review the one-line-per-series diff before committing):
.venv/bin/python scripts/archive_altdata_t136.py --discover-kalshi-series
# Smoke the Kalshi snapshot + resolver into a scratch dir (NEVER data/):
.venv/bin/python scripts/archive_altdata_t136.py --kalshi-only --out-dir /tmp/kalshi_smoke
#   --kalshi-config PATH reads (snapshot) or writes (discovery) a different series list.

# The scheduled path: launchd runs the wrapper daily at 17:30 CT (= 18:30 ET).
# Wrapper logs to data/macro_data/alt/logs/archive_YYYY-MM-DD.log and prints
# ALTDATA_ARCHIVER_FAILED on any non-zero exit (grep target).
bash scripts/run_altdata_archivers.sh          # manual invocation of the wrapper

# launchd job management (plist source-of-truth: scripts/launchd/)
cp scripts/launchd/com.archondex.altdata-archive.plist ~/Library/LaunchAgents/
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.archondex.altdata-archive.plist
launchctl kickstart gui/$(id -u)/com.archondex.altdata-archive   # fire now (test)
launchctl list | grep archondex                                  # confirm loaded
# Retire (when Lane 2.1 Phase B cloud-pulse integration supersedes, ~2wk overlap):
launchctl bootout gui/$(id -u)/com.archondex.altdata-archive
```

## Alt-data daily archivers (Info-Layer program, Lane 2.1 Phase A — 2026-07-07)

```bash
# Run both snapshot archivers once (idempotent; dedup on (snap_date,id) /
# (date, archive_vintage)). Kalshi+Polymarket+GPR/EPU/GDELT, then FINRA
# regsho/FTD/short-interest/NAAIM/margin. Output: data/macro_data/alt/*.parquet
.venv/bin/python scripts/archive_altdata_t136.py
.venv/bin/python scripts/archive_positioning_t136.py

# The scheduled path: launchd runs the wrapper daily at 17:30 CT (= 18:30 ET).
# Wrapper logs to data/macro_data/alt/logs/archive_YYYY-MM-DD.log and prints
# ALTDATA_ARCHIVER_FAILED on any non-zero exit (grep target).
bash scripts/run_altdata_archivers.sh          # manual invocation of the wrapper

# launchd job management (plist source-of-truth: scripts/launchd/)
cp scripts/launchd/com.archondex.altdata-archive.plist ~/Library/LaunchAgents/
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.archondex.altdata-archive.plist
launchctl kickstart gui/$(id -u)/com.archondex.altdata-archive   # fire now (test)
launchctl list | grep archondex                                  # confirm loaded
# Retire (when Lane 2.1 Phase B cloud-pulse integration supersedes, ~2wk overlap):
launchctl bootout gui/$(id -u)/com.archondex.altdata-archive
```

### T-295 rate-path population — the gated Yahoo retry (transient, self-unloads)

```bash
# WHY a scheduler: Yahoo (the only free ZQ source) globally 429-throttles its
# unauthenticated chart API — confirmed from 3 IPs (dev/AWS/hotspot) 2026-07-08.
# The ban resets on contact, so patience is the fix and each attempt must spend
# AT MOST ONE Yahoo contact. The wrapper's gated protocol enforces that:
#   FRED health-gate (non-Yahoo) -> ONE no-retry Yahoo probe -> populate ONLY on 200.
# On success it writes the 2 parquets, uploads them to s3://…/altdata/…, prints
# the meeting-prob confirmation, and touches data/macro_data/alt/logs/
# t295_population.DONE (idempotent: a later firing sees DONE and no-ops).
bash scripts/run_t295_gated_population.sh        # manual invocation of the wrapper

# launchd job management (plist source-of-truth: scripts/launchd/). Fires TWICE
# daily — 22:30 + 06:30 CT — until it succeeds once.
cp scripts/launchd/com.archondex.t295-population.plist ~/Library/LaunchAgents/
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.archondex.t295-population.plist
launchctl list | grep t295-population            # confirm loaded
tail -30 data/macro_data/alt/logs/t295_launchd_stdout.log   # read the last firing
# UNLOAD once T-295 closes (parquets exist + "T-295 done" ledger call made):
launchctl bootout gui/$(id -u)/com.archondex.t295-population
rm -f ~/Library/LaunchAgents/com.archondex.t295-population.plist
```

### Launchd path hardening (2026-07-08, fresh-eyes finding #1)

```bash
# Freshness verifier — did TODAY's snapshot rows actually land? (The T-136
# archivers exit 0 unconditionally; this is the real failure gate.)
# rc 0 = all 24/7 sources fresh; 1 = zero-row source(s) or the T-416 options check
# failed; 2 = verifier broke.
.venv/bin/python scripts/verify_altdata_snapshot.py

# The wrapper runs it automatically after both archivers and alarms on ANY
# failure: SNS topic archondex-paper-alerts (needs sns:Publish for the
# claude-code-cli IAM user — pending grant) + local macOS notification.
# NOTE: the launchd job is PERMANENT (canonical ~EOD 18:30 ET local series);
# the cloud pulse's 09:45 ET capture is a separate pre-open series on S3.
# Do NOT retire one into the other (program-doc amendment 2026-07-08).
```

### Where four fundamentals rows are not one year (T-439, 2026-12-16)

```bash
# Read-only census of the cached SimFin panel: how often "four rows back" (asset growth) and
# "the last four published rows" (ttm_sum) are not a year, which edges read them, and how many
# of the asset-growth edge's picks a fiscal-quarter match would replace. Never builds, downloads
# or writes the panel; reads no price and no return. From a worktree pass --root <main checkout>.
python -m scripts.fundamentals_lag_census_t439 [--root TREE_WITH_DATA] [--json PATH]
# rc 0 = counted; 2 = HALT (an input or column is missing, the lag does not reproduce the stored
# asset_growth, or the raw files are not the ones the panel was built from).
```

### Can the damped leverage rule or the 5 % bitcoin leg be opened as a bet (T-447, 2026-12-16)

```bash
# Both need the data tree; nothing is written there. `controls` only reproduces published numbers.
python -m scripts.t447_bet_candidates controls --data-root TREE_WITH_DATA
# The study, once, against the frozen plan; refuses a changed plan, a missed control or a used DIR.
python -m scripts.t447_bet_candidates run --data-root TREE_WITH_DATA --out DIR \
  --frozen-prereg-sha256 186e877e50bfb6073f3018585cac54123fe86bdde333e789a89594ec9262c15a
```

### Event desk against the options market's expected move: the count (T-440, 2026-12-16)

```bash
# How many event-desk calls have an option price captured BEFORE the filing, the yearly rate, and
# the years a rank-correlation test would need. Counts only: reads no realised move. Both inputs
# are the cloud's files; the laptop keeps no current copy, so download them to a scratch directory:
aws s3 cp --profile archondex s3://archondex-results-407539788432/paper_state/data/intel/event_calls.jsonl DIR/
aws s3 cp --profile archondex s3://archondex-results-407539788432/altdata/data/macro_data/alt/edgar_8k_items.parquet DIR/
python -m scripts.event_desk_options_overlap_t440 --calls DIR/event_calls.jsonl --filings DIR/edgar_8k_items.parquet [--root TREE_WITH_DATA] [--json PATH]
# THE TEST ITSELF IS NOT THIS SCRIPT. One look, at 676 usable company-days (about mid-2028); the
# design is fixed in docs/Measurements/2026-12/event_desk_vs_implied_move_t440_2026_12_16.md.
```

### FINRA short interest by settlement date (T-432, 2026-12-15)

```bash
# The cloud's daily run calls this reader in place of the positioning archiver's
# pull_finra_short_interest, which never asked for the mid-month file when the 15th fell on a
# weekend (2026-08-14 and 2026-11-13 were missed). It lists the settlement dates from
# core/finra_calendar.py and asks for every published date the archive does not hold, at most
# 400 days back; a held date is never asked for again. Same parquet, same 14 columns, plus
# archive_vintage (the UTC date a row entered the archive) and recovered (it came late);
# both are null on rows written before 2026-12-15. Key a row's availability on
# archive_vintage, never on settlementDate.
.venv/bin/python scripts/archive_short_interest.py --out-dir DIR --plan   # what it would ask; no request
.venv/bin/python scripts/archive_short_interest.py --out-dir DIR          # ask, check, append
# --out-dir has no default, so a smoke cannot land in data/ by accident: copy the S3 parquet
# into a scratch directory and point it there.
# rc 0 = "ok" or "archived"; 1 = "PARTIAL" (current, but a date has a problem) or "FAILED".
# NOT in scripts/run_altdata_archivers.sh: the laptop's old puller rewrites the newest file
# every evening and would erase the two added columns on it (locked by
# tests/test_t432_short_interest.py::test_the_laptops_old_writer_would_erase_the_marks).
```

### Options snapshot archive (T-416, 2026-11-20; hardened 2026-11-24) — our own quotes + IV history, forward

```bash
# Daily snapshot of option quotes, last trade, implied vol, greeks and OCC open interest
# for the universe in config/options_archive_universe.json (SPY, QQQ, IWM, XSP + 45 large
# S&P names; 4 weekly + 2 monthly expiries; strikes in [0.8 x min, 1.2 x max] of the session
# close and the delayed-SIP last trade), from Alpaca's FREE "indicative" feed. GET-only.
# Output: data/macro_data/options/options_snapshot_YYYY-MM-DD.parquet (one per ET session,
# zstd, fixed schema, deduped on (snap_date, slot, contract)) + one JSON line per run,
# including refused and crashed runs, in data/macro_data/options/_archive_runs.jsonl
# (--verify needs it: it says what each run EXPECTED). An unreadable day file is renamed
# _corrupt_...; nothing is deleted. Keys: env, else --env-file (default <repo>/.env).
# rc 0 = OK or SKIP; 1 = FAILED; 2 = broken (keys/config/slot/crash); 142 = the wrapper's
# hard bound killed it.
.venv/bin/python scripts/archive_options_snapshots.py

# SLOT. Default --slot eod captures the last session that has CLOSED: after the close it is
# today; after midnight, before the open, on weekends and holidays it is the previous session,
# captured late if it is missing (else SKIP). Between the open and the close eod is REFUSED
# (rc 2): an intraday capture needs --slot near_close, which is refused outside the session.
# Both slots live in one day file and never overwrite each other.
.venv/bin/python scripts/archive_options_snapshots.py --slot near_close

# Smoke into a scratch dir (NEVER data/). From an agent worktree pass the main .env:
.venv/bin/python scripts/archive_options_snapshots.py --out-dir /tmp/opt_smoke \
    --env-file /Users/jacksonmurphy/Dev/trading_machine-2/.env
#   --underlyings SPY,AAPL,XSP  a declared SUBSET (it becomes the coverage denominator)
#   --config PATH               a different universe file

# COVERED = >= 10 real rows (rule v2) AND >= 30 % of the name's rows real AND >= 90 % of the
# contracts the listing named came back AND >= 4 expiries came back AND no single (bid, ask)
# on > 25 % of its real rows. FAILED = zero real quotes (nothing written), < 90 % of names
# covered, or a REQUIRED one (SPY/QQQ/IWM/XSP) not covered (rows kept). The OK line names
# every name that was not covered.

# Store check only (no API call): re-judges the last due session BY CONTENT against the run
# log, and requires an eod capture for EVERY session since the first file. A gap alarms every
# day until it is recorded in the config: "acknowledged_gaps": {"2026-12-01": "reason"}.
# rc 0 / 1.
.venv/bin/python scripts/archive_options_snapshots.py --verify

# CALENDAR: a day is skipped only when Alpaca's calendar AND the NYSE rules both say closed.
# On an ad-hoc closure the run says CALENDAR DISAGREEMENT and fails (no fresh quotes) that day;
# --verify excuses it from the next session on.

# Scheduled path: run_altdata_archivers.sh runs it (rc printed as options=<rc>, its own
# term in the ALTDATA_ARCHIVER_FAILED condition; the drill forces it to 99) under a 2400 s
# hard bound (ARCHONDEX_OPTIONS_TIMEOUT_S) BEFORE verify_altdata_snapshot.py, whose LOCAL-ONLY
# options check runs the same --verify logic. launchd fires at 17:30 LOCAL time: in a time zone
# where that is before 16:00 ET the eod slot is refused, loudly.

# INTRADAY capture (T-418): a second launchd job fires 11:30 CT = 12:30 ET, Monday-Friday,
# and runs --slot near_close through its own wrapper. Log:
# data/macro_data/alt/logs/options_intraday_YYYY-MM-DD.log. Outside 09:35-12:55 ET (a late
# firing after the laptop woke) it logs OPTIONS_INTRADAY_MISSED and captures nothing; inside
# the window a non-zero rc prints OPTIONS_INTRADAY_FAILED and alarms (SNS + local).
bash scripts/run_options_intraday.sh           # manual invocation of the wrapper
cp scripts/launchd/com.archondex.options-intraday.plist ~/Library/LaunchAgents/
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.archondex.options-intraday.plist
launchctl kickstart gui/$(id -u)/com.archondex.options-intraday   # fire now (test)
launchctl bootout gui/$(id -u)/com.archondex.options-intraday     # retire
# The cloud paper path is unchanged (paper_trader/altdata_archive.py lists untouched).
# Read the store:  pd.read_parquet("data/macro_data/options")  (the run log is skipped);
#                  filter slot == "eod" for the daily series.
```

### THIRD-STREAM CANDIDATE BATTERY — same-day $0 verdict (2026-08-25, T-313 formalized)

The standing screen for any candidate proposed as the genuinely-independent 3rd return
stream (tripwire #2). Run it BEFORE pre-registering a probe — a candidate that co-falls
with equity in a fast crash is refuted by free data alone, so no trial should be spent
discovering that.

```bash
# a TR-reconciled ticker (T-256 substrate: data/processed/tr_reconciled/)
python scripts/third_stream_battery.py --ticker DBMF

# an arbitrary series; --file-kind is REQUIRED and never guessed
python scripts/third_stream_battery.py --file data/research/mycand.csv \
       --file-kind price --label MYCAND [--json out.json]
```

Panel → `data/research/third_stream_battery_<label>.json` (also printed).

Reading it:
- Bar is `+0.30`, **imported** from `paper_trader.dbmf_shadow.GATE_A_CORR_MAX` (T-316 frozen)
  so the screen and the live gate cannot drift apart.
- Verdicts are **CI-aware**: `PASS` (whole CI clears) / `FAIL` (whole CI above) /
  `UNRESOLVED` (CI straddles — the window cannot settle it) / `NOT_COVERED` (+ reason) /
  `PARTIAL` (<90% coverage, deliberately not scored). A point estimate under the bar is
  NOT a pass.
- `SCREEN: REJECT` → SKIP it. `CLEARS` → eligible for pre-registration (necessary, not
  sufficient). `INCONCLUSIVE` → the T-316 situation: needs a live forward clock, not a
  longer backtest.

Papers-pipeline route: `docs/Sources/Papers/README.md` flags third-stream submissions
through this battery at triage. Full design + the DBMF first artifact:
`docs/Audit/third_stream_battery_2026_08_25.md`.

### DORMANT-ACCOUNT ALARMS + the ARMING PROTOCOL (T-327 ruling, 2026-08-28)

A dormant account's dead-man alarm sits in standing ALARM (missing-data =
breaching) — weeks of noise that blunt the channel AND make a real miss
un-notifiable (an alarm already in ALARM never re-alerts). The ruling:

```bash
# While an account is deliberately dark: alarms provisioned ACTIONS-DISABLED
# with the reason STAMPED in the description ("[DORMANT-SUPPRESSED: …]").
# provision_paper_fleet.py renders this from the FLEET entry's `dormant` key.
# The drift gate FAILS on any actions-disabled alarm without the marker —
# a reasonless disabled alarm is indistinguishable from a quietly-silenced one.
python scripts/diff_live_paper_infra.py     # includes the alarm-suppression check

# ARMING PROTOCOL (mandatory when the account goes live — e.g. Act-2):
# 1. remove `dormant` from the FLEET entry; re-provision (alarms re-arm).
# 2. PROVE one full ALARM→OK→ALARM transition before trusting the alarm
#    (the drill-3 pattern: one metric-only Batch job on the account's own
#    jobdef emits the datapoint → OK; the next missing 24h window → ALARM).
#    An alarm that has never transitioned is a claim, not a control.
```

### TRADING KILL SWITCH — FLEET PROPERTY (T-327 ruling, 2026-08-28)

Every strategy's OrderManager consults `check_trading_halt` before every
submit — no longer an llm_analyst opt-in. Semantics unchanged: a halt REFUSES
new BUYS and SELLS with a typed journaled reason and NEVER liquidates. The
per-account surfaces (S3 TRADING_HALT object in the account's own state
prefix / jobdef env / config flag) are documented in the ACCOUNT 3 section
above and now apply to every account.

### THE REVIEWER LIVENESS SWEEP — Agent R's instrument (2026-09-18, director-approved)

Read-only, advisory, registry-reusing. Makes two questions mechanical over EVERY rendered
field and EVERY schedule-class ledger label: "has this field EVER been non-default?" and
"does this 'scheduled' row's time match the installed launchd schedule?". Born from the
two misses of the 2026-09-17 fresh-eyes audit. It gates nothing and alarms nothing; its
table is read into a DEFECT round or the checkpoint addendum by a person.

```bash
# 1. pull the real artifacts OUTSIDE the tool (it has no write path by construction)
S=/tmp/sweep && B=archondex-results-407539788432
for p in paper_state paper_state_offense_sso paper_state_ai_trader; do
  aws s3 sync s3://$B/$p/data/state $S/$p/data/state --profile archondex --quiet
  aws s3 sync s3://$B/$p/data/intel $S/$p/data/intel --profile archondex --quiet \
      --exclude "*" --include "analyst_notes*/*" --include "*.jsonl"
done

# 2. the sweep (stdout = the fixed-format table; exit 0 rendered / 2 an input unreadable, NO table)
.venv/bin/python scripts/reviewer_liveness_sweep.py \
    --root acct1=$S/paper_state --root acct2=$S/paper_state_offense_sso \
    --root acct3=$S/paper_state_ai_trader \
    --ledger data/state/autonomy_ledger.jsonl \
    --plist ops/com.archondex.janitor.plist --plist ops/com.archondex.director-pass.plist \
    [--as-of YYYY-MM-DD] [--tz America/Chicago] [--all]
```

Sections: (1) the registries reused verbatim per root (`channel_liveness` + `run_census`
from `paper_trader/clock_census.py`); (2) the over-inclusive field scan — a never-non-default
field the T-342 registry does not declare is marked **undeclared** = file it against the
registry owner, never add a private list; (3) schedule-class ledger labels vs the plists
(±20 min), with B's `trigger_correction` annotations honoured by prefix match.
The three rails are PROVEN in `tests/test_reviewer_liveness_sweep.py` (AST scan + tree hash
+ mutation of the guard itself).

### FLEET HEALTH — read the paper fleet's own record (2026-11-10)

```bash
python -m scripts.fleet_health      # exit 0 healthy, 1 not; read-only (S3 GETs through the janitor's reader)
```

Reads each account's `paper_heartbeat.json` and every live book's state file and prints one
verdict: an account NON-CANONICAL, HALTED or SILENT (> 4 days); a book carrying a one-day gap
vs its twin beyond 10 pp recorded as clean (a split or a bad mark — the record is corrupt from
that date); a book parked 5+ sessions. An unreadable object is a FAIL, never a pass. The
nightly janitor runs the same function as its `fleet_health` check. Run it at the start of any
session that will say anything about the fleet.

To read ONE paper-state object read-only (T-425, 2026-12-01), copy it to a scratch directory
OUTSIDE `data/` (in a worktree `data/` is a symlink to main's live data):

```bash
aws s3 ls --profile archondex --recursive s3://archondex-results-407539788432/ | grep <name>   # find the key
aws s3 cp --profile archondex --only-show-errors \
  s3://archondex-results-407539788432/paper_state/data/state/<file>.json <scratch>/<file>.json
```

Account prefixes: `paper_state` (account 1), `paper_state_offense_sso` (account 2),
`paper_state_ai_trader` (account 3). These are reads; never `cp` the other way.

### FEED WATCH — an email when an information feed goes dark or has a gap (T-433, 2026-12-15)

```bash
# Runs by itself: the last step of scripts/run_director_pass.sh (07:00 daily, laptop). It reads
# each account's heartbeat and every cloud-written archive from S3 (16 objects, about 90 s),
# compares the dates held with the dates each feed's own calendar owes, and the wrapper sends at
# most one email: when a fault is new, then at most every 7 days while anything is open.
.venv/bin/python scripts/feed_watch.py --dry-run                 # print it all; write nothing
.venv/bin/python scripts/feed_watch.py --out-dir DIR             # rc 10 = subject.txt + message.txt
.venv/bin/python scripts/feed_watch.py --out-dir DIR --commit    # ONLY after that email went out
# rc 0 = nothing to send; anything but 0 or 10 = the watch broke (the wrapper emails that too).
# --state-root DIR reads and writes the state elsewhere: use it in any trial without --dry-run.

# DRILL: the wrapper's real publish, under launchd's environment, with a message labelled DRILL.
# Only this step runs (no sync, no director pass, no census) and the state is not touched.
env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$HOME" ARCHONDEX_FEED_WATCH_DRILL=1 \
  /bin/bash scripts/run_director_pass.sh; echo rc=$?             # rc 0 = published
tail -40 data/logs/director_pass/director_$(date +%Y-%m-%d).log  # expect an SNS MessageId
```

- **State:** `data/state/feed_watch_state.json` in the canonical worktree. It moves only after a
  successful publish, so a failed one is retried the next morning. An unreadable state is renamed,
  reported, and everything open is listed again.
- **Declared exceptions:** `config/feed_watch_known.json` (tracked). `known_states` = exact fault
  ids with a reason and an expiry at most 120 days out. `acknowledged_holes` = a feed, exact days
  and why they can never be recovered. Fault ids are in the 07:00 log and in `--dry-run`. Never
  acknowledge a hole without knowing why it exists.
- **A new feed** in `paper_trader/altdata_archive.py::_FEED_HEALTH` needs a calendar in
  `scripts/feed_watch_rules.py::CHECKS`, or a reason in `NOT_CHECKABLE`; a test fails until then.
- **It cannot see** rows that arrived but are junk, nor anything while the laptop is off.

### T-412 — does the information reach the desks? (2026-11-20)

```bash
python -m pytest tests/test_information_reaches_desks_t412.py -q       # two real main() days, hermetic
python -m pytest tests/test_t412_review_locks_2026_11_24.py -q         # the 2026-11-24 review, one lock per finding
```

No new CLI: the daily run (`scripts/run_paper_cloud_day.py`) does the work and prints it. On
account 1, after the orders: `POST-TRADE PUSH` (the order journal is durable BEFORE the slow
steps), then `ALTDATA-PULL early=` (only the few files read before step 7; step 7 still pulls the
whole hoard, and pushes nothing when that pull was incomplete), `EDGAR-8K` (the forward 8-K item
feed into `data/macro_data/alt/edgar_8k_items.parquet` + `edgar_8k_fetch_receipt.json`, SEC hosts
only; a line starting `FAILED` or `PARTIAL` is a degraded feed and says why),
`THESIS-FALSIFIERS[<desk>]` (fired / not_fired / pending / unresolvable), `EVENT-FEED` (what the
event interpreter saw and called; since T-419 also `invalid=` / `skipped=` and, when either is
non-zero, `invalid_reasons={cause: count}` / `skipped_reasons={…}` — the top five causes, the rest
under `(other)`; the same counts ride in the register's `intel_pulse` outcome) and an `EVAL` line
with the share of today's judged predictions that resolved, and the reasons and symbols of those
that did not (if the eval step raises, the line is `EVAL warn: <error>` and
`data/intel/analyst_eval_summary.json` is rewritten with `status: failed` and no metrics — the
census clock `eval_scored_when_due` then reads MISS; it advances only on a summary with
`status: ok` and today's `as_of`, and says what it found otherwise).
Since T-422 (event_interpreter/v3) the `EVENT-FEED` line also carries
`exhibits=read:<n>/none:<n>/failed:<n>` — per document called, whether the filing's EX-99
press-release exhibits were read, the filing has none, or they could not be read (failed or
partial) — and, when any failed, `exhibit_failed_reasons={cause (status): count}`; a failed
read is a register problem by name, and its ledger row carries `exhibit_fetch_failed: true`.
Each row of `data/intel/event_calls.jsonl` carries `input_version` and
`event_call.inputs` (the documents read, their character counts, `truncated`).
`python -m pytest tests/test_t422_event_exhibits.py -q` holds it. On EVERY account, at the tail:
`12. SOURCES` — the
source register (`paper_trader/source_register.py`), also written to the heartbeat as
`source_register`. Read it as: each declared source, each reader, a verdict (fresh / absent /
empty / stale / undated / read_before_arrival / not_run / retired) and the arrival steps; any
verdict but fresh/retired is in `problems` and makes the block `degraded`. It never changes
`canonical`.

### T-379 — CEF discount reversion, wide universe, one-day execution skip (2026-11-10)

```bash
python scripts/cef_wide_lagged_probe_t379.py --roster <cef_daily.parquet> --smoke   # counts only, first 12 signal months
python scripts/cef_wide_lagged_probe_t379.py --roster <cef_daily.parquet> --out data/research/t379/result.json
```

Runs the frozen pre-registration `docs/Sources/prereg_cef_wide_lagged_t379_2026-11-10.md`. `--roster` is
the archived CEFConnect panel (S3 `altdata/data/macro_data/alt/cef_daily.parquet`); the daily panel is
fetched once from yfinance and cached at `data/research/cef_panel_t379.parquet`. Exploratory, survivor-only.

### B-9 / T-380 — multi-factor combination tilts at deployable weights (2026-11-11)

```bash
python -m scripts.tilt_decision_measure_t318_t320 --b9-snapshot   # ONE-TIME: French zips + yfinance Adj Close/Close
                                                                  # (SPY/VOO/MTUM/AVUV) -> data/research/b9/inputs/ + md5 manifest;
                                                                  # refuses if a snapshot already exists
python -m scripts.tilt_decision_measure_t318_t320 --b9-smoke      # legs + mechanics on the window's FIRST 12 months; no CI
python -m scripts.tilt_decision_measure_t318_t320 --b9            # the frozen measurement -> data/research/b9/b9_results.json
md5 -q data/research/b9/b9_results.json                           # determinism: run --b9 twice, md5s must match
```

Runs the frozen pre-registration `docs/Sources/prereg_b9_combo_tilts_2026-11-11.md` (16432da + amendment 1,
60e51a5). It extends the T-318/T-320 harness: with no flag, the original `main()` runs unchanged. The B-9 path
reads ONLY the md5-verified snapshot and HALTs (`B9Halt`, no results file) on any failed input check (a)–(d),
a missing or non-finite month, a splice-month mismatch, or an honest-N pin mismatch. Verdict:
`docs/Audit/b9_combo_tilts_verdict_2026-11-11.md`.

### PHASE-6 RUNG 0 — the nightly janitor (2026-08-27)

The autonomous-development pilot's first rung
(`docs/Core/autonomous_development_prestatement.md`). Runs checks, reports, and —
only when explicitly enabled — makes mechanical fixes on a branch. **It never merges.**

```bash
# checks-only (the DEFAULT, and what the schedule runs during the pilot)
.venv/bin/python scripts/janitor_nightly.py

# with the autonomous fix phase (opt-in; director enables it on the checks record)
.venv/bin/python scripts/janitor_nightly.py --fix [--branch janitor/2026-08-27]

# the scheduled entry point (launchd; PATH-hardened, alarms only if the JANITOR fails)
bash scripts/run_janitor_nightly.sh
```

Artifacts it writes each run:
- `docs/State/janitor_report.md` — the nightly report. **Watched by the
  `janitor_ran_nightly` clock** (budget 2d): a silent janitor alarms like any dead feed.
- `data/state/autonomy_ledger.jsonl` — one row per run (session, trigger, checks,
  diff summary, outcome) so the autonomy stream can be SCORED and a bad class demoted.
- `data/coordination/janitor_merge_requests.md` — appended only when a vetted branch
  is offered. The director pass decides; the janitor does not merge.
- `data/state/substrate_verify_stamp.json` (the MAIN tree's, resolved through the
  common dir like the ledger) — the `substrate_verify` check's stamp (2026-10-22): the
  FULL hash of the canonical substrate against the manifest committed in the runner's
  tree, keyed by that manifest's sha256 (`core/substrate_stamp.py`). GREEN only on an
  exact match; RED on FAIL with the true counts, the first paths and the fix (re-pin,
  committed in the same PR); RED on ERROR when the verify could not run (the stamp then
  says ERROR, never a stale PASS). RED until re-pin #1 lands — the known B-7 blocker,
  and the row says so — and every cloud campaign submit refuses meanwhile. That is the
  honest state, not a defect.

**The guard is the safety mechanism, not the prompt.** `scripts/janitor_guard.py`
vets the diff against the constitution's exclusions after the session and before
anything is offered: deny-wins-over-allow, deny-by-default for unfamiliar paths, and
**all-or-nothing** (one forbidden path refuses the whole branch). To inspect it:

```bash
.venv/bin/python -c "import sys;sys.path.insert(0,'.');\
from scripts.janitor_guard import vet_branch;from pathlib import Path;\
print(vet_branch(Path('.')).report())"
```

### TEST TIERS (2026-08-27)

```bash
.venv/bin/python -m pytest              # DEFAULT = fast tier (pytest.ini deselects `slow`)
.venv/bin/python -m pytest -m ""        # everything (what the nightly janitor runs)
.venv/bin/python -m pytest -m slow      # the slow tier alone (~95s, 4 tests)
```

**The suite stops itself before it can freeze the machine (T-435, 2026-12-15).** Past half of
physical memory (4 GB on the 8 GB laptop) the run ends with exit status 70 and one line,
`FAILED <test> - memory ceiling: …`, naming the test that was running. Override with
`ARCHONDEX_SUITE_MEM_MB=<MB>`; `0` turns it off. If it fires, fix that test: do not raise the
limit. A test reads an EMPTY news archive unless it points `news_panel.PANEL_DIR` at its own
directory (`tests/conftest.py`).

`slow` is for expensive replays and explicit PERFORMANCE tests. **Determinism pins,
census/contract gates, and anything in the measurement path stay in the default tier**
— a determinism regression that waits for the next nightly is a measurement-integrity
gap the seconds do not buy back. Measured 2026-08-27: full suite 4:15-5:13 for ~3,590
tests (the "20+ min" report did not reproduce); `pytest-xdist` is NOT installed and
adding it is propose-first (a new dependency).

### AUTONOMY-LEDGER SURVIVAL (2026-09-16, D's T-356 Finding 1)

The record on which autonomous authority is granted and demoted is gitignored and
single-copy. The janitor now **verifies at the start** and **syncs at the end** of every
nightly run; these are the manual equivalents.

```bash
# is a readable remote copy current with local?
.venv/bin/python -c "import sys;sys.path.insert(0,'.');from pathlib import Path;\
from scripts.ledger_backup import verify;\
print(verify(Path('data/state/autonomy_ledger.jsonl')).detail)"

# guarded push (canonical key + a dated key)
.venv/bin/python -c "import sys;sys.path.insert(0,'.');from pathlib import Path;\
from scripts.ledger_backup import sync;\
print(sync(Path('data/state/autonomy_ledger.jsonl')).detail)"
```

**The sync is APPEND-ONLY and refuses anything else.** A local file that is not a
byte-exact extension of the remote is REFUSED — truncated, emptied, or reordered all
stop the push, because a naive mirror is a rewrite path wearing a backup's clothes.
A legitimate reconciliation (the 2026-09-14 re-sort) needs `allow_rewrite=True`,
which the nightly path can never pass.

Keys: `s3://archondex-results-407539788432/ops/phase6/autonomy_ledger.jsonl` plus
`ops/phase6/daily/autonomy_ledger_<date>.jsonl`. The dated key exists because
`s3:GetBucketVersioning` is **denied** to this IAM user — versioning could not be
verified, so the design does not depend on it.

⚠ **The `aws` CLI is resolved by absolute path, never by bare name** — launchd's PATH
is `/usr/bin:/bin:/usr/sbin:/sbin` and the CLI lives in `/opt/homebrew/bin`. A bare
name works in every interactive test and resolves to nothing at 03:00.

### ALARM DRILL — exercise a loud-failure channel without a real failure (2026-09-16)

```bash
# Fire the archiver's SNS alarm under launchd's EXACT environment. Archivers are
# NOT run and no data is touched; the wrapper takes its real failure branch.
env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$HOME" ARCHONDEX_ALARM_DRILL=1 \
  /bin/bash scripts/run_altdata_archivers.sh
tail -12 data/macro_data/alt/logs/archive_$(date +%Y-%m-%d).log   # expect an SNS MessageId
```

**Why this exists.** The channel fires only when an archiver fails, so it had never
run on the scheduled path — and its `aws sns publish` was a BARE name, which resolves
to nothing under launchd's `PATH=/usr/bin:/bin:/usr/sbin:/sbin` (the CLI lives in
`/opt/homebrew/bin`). The alarm was dead for as long as it had existed. Measured
2026-09-16: bare → `command not found, rc=127`; absolute → rc=0; the drilled wrapper →
SNS MessageId returned.

**An alarm you cannot exercise is the defect.** Testing it used to require something
to break first, so nobody ever did. Drill any channel you have just repaired — a
fixed-but-never-fired alarm is half repaired.

## Alpha-frontier review probes and proposed referee-repair tests (added 2026-09-30)

Deterministic, seeded, no market data required (the container had none). Each probe prints JSON.

```bash
python scripts/probe_gate4_permutation_null.py            # Gate-4 null is a point mass; correct nulls shown
python scripts/probe_mbl_n_effective.py                   # 2·ln N vs exact E[max]²; SR_req vs rho-bar
python scripts/probe_spy_ci_low_kill_threshold.py         # ci_low<0.4 on a SPY-shaped 12yr series (calibrated)
python scripts/probe_spy_ci_low_kill_threshold.py --csv data/processed/tr_reconciled/SPY_1d.csv   # real data when present
python scripts/probe_engine_f_retirement_burden.py --sims 30   # ~5-10 min; false-retire rate of true-SR edges
python -m pytest tests/test_referee_repairs_proposed.py -q      # 16 xfail(strict=True); an XPASS means a repair landed
```

Read `docs/Sources/alpha_frontier_review_2026_09_30/01_gap_report.md` before touching any of these;
the referee is propose-first and the tests document defects, they do not fix them.

## RR-1 RE-SCORE — the before/after campaign and its paired test (added 2026-10-13)

One cell, one arm, one record; N_trials 0. Run cells **sequentially** (both harnesses write
the worktree's live governor files) and **always** with the re-exec environment exported
first. Without it the driver refuses (exit 4), because `run_isolated` would `os.execv` and
silently run the fixed code in both arms.

```bash
export PYTHONHASHSEED=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_DYNAMIC=FALSE
caffeinate -i python scripts/rescore_rr1.py --arm before --cell baseline --start 2000-01-01 --end 2025-12-31 \
    --label anchor26 --census-expected-dormant news_sentiment_edge
caffeinate -i python scripts/rescore_rr1.py --arm after --cell feature --feature mom_12_1 \
    --label t196_mom_12_1 --census-expected-dormant news_sentiment_edge   # --feature = the REGISTRY id, exactly
bash scripts/run_rr1_rescore_campaign.sh          # all eight cells; stops on any non-zero exit
# the pre-registered paired test (sanity gate first: exit 2 and no Δ if a series fails to reproduce).
# Without --out these PRINT ONLY, so a re-check never overwrites a record; --out writes the JSON.
python scripts/rr1_paired_delta.py anchor --records docs/Measurements/2026-09/rr1_rescore --cell anchor26 --trade-logs data/trade_logs
python scripts/rr1_paired_delta.py feature --records docs/Measurements/2026-09/rr1_rescore --cell t196_mom_12_1 \
    --out docs/Measurements/2026-09/rr1_rescore/t196_mom_12_1_paired_delta.json
# window vs book (pre-registered, WINDOW_VS_BOOK_PREREG.md): the anchor on the feature pairs' days
python scripts/rr1_window_vs_book.py --records docs/Measurements/2026-09/rr1_rescore --trade-logs data/trade_logs
```

Feature ids are checked against the registry, never typed from memory. An id that matches
nothing makes the foundry harness sweep zero features and print an "honest null" with exit 0
(RR-1 §6.6). List the ids with `get_feature_registry().list_features()`.

## Discovery's registry write — fail closed, atomic (added 2026-10-14)

`DiscoveryEngine.save_candidates` / `get_queued_candidates` REFUSE (`RegistryUnreadableError`) when
`data/governor/edges.yml` exists but is unparseable, empty, or not an edge registry. They never treat it as empty,
and the file is left byte-untouched. An absent file is the only empty registry. Writes are atomic: the registry is
serialised first, written to `.edges.yml.tmp-<pid>`, fsynced, then renamed over `edges.yml`. A failed attempt
leaves that temp file behind as evidence.

```bash
python scripts/registry_fail_closed_reversion_proof.py   # each fix reverted alone; its lock must fail (restores by sha256)
```

## Census fail-closed — proof by reversion (added 2026-10-15)

`assert_census` fails a run whose census carries any `<block>_error` record or an errored `data_feed` /
`data_exclusions` record. A census block that crashed measured nothing. The Layer-2d contract EXECUTES every
except branch in `_build_census`; the gate must fail each one.

No silent zero: a backtest census whose `n_resolved` or regime counters were never set (absent), or are
measured at 0, is NON-CANONICAL. A run WITHOUT the regime layer (no detector) is canonical only when it
carries its pre-registration label. Set `CENSUS_REGIME_OFF_LABEL=<path of the brief that declares the layer
off>` for that run; the census then records `regime_layer: "off"` together with the label.

```bash
python scripts/census_fail_closed_reversion_proof.py   # each fix reverted alone; its lock must fail (restores by sha256)
```

## Honest N — the gate's inputs (RR-3, added 2026-10-13)

Discovery Gate 0/8 read two inputs, both FAIL CLOSED and both **PINNED** by the committed pointer
`config/honest_n_pin.json` (file name + sha256 for each): the run registry (`data/observability/run_registry.sqlite`)
and the ρ̄ artifact (`data/observability/n_effective_<date>.json`).

```bash
python -m scripts.honest_n_pin --verify                    # PIN OK / PIN INVALID (exit 3) — do BOTH files match the pin?
python -m scripts.rr3_empirical_rho --s3-mirror <dir>      # measure ρ̄ / ONC over S3 + local runs -> data/observability/n_effective_<today>.json
python -m scripts.rr3b_population_pass --s3-mirror <dir>   # Option B population numbers -> data/observability/rr3b_population_<today>.json (never n_effective_*)
python -m scripts.honest_n_pin --pin n_effective_<date>.json --note "why" --replace   # re-pin BOTH files; refuses without --replace if a pin exists; takes effect only when COMMITTED
```

Since re-pin #1 (T-375, 2026-11-05) both files are also substrate-pinned BY NAME (`gen_substrate_manifest.py`
SUBSTRATE_FILES, locked equal to the pin's names), ride the content-addressed S3 prefix, are COPYd by name into the
backtest image, and `python -m scripts.honest_n_pin --verify` runs at image build (exit 3 fails it) — before this the
image created `data/observability/` EMPTY and Discovery's Gate 0 raised `HonestNUnavailableError` on every cloud run.

**Neither a re-run of `rr3_empirical_rho` nor a registry rebuild or backfill changes the gate.** A new artifact is
ignored until pinned; a registry whose bytes changed (rebuilt, backfilled, recreated after loss) makes the gate
REFUSE until re-pinned. Before 2026-10-13 the gate took the newest artifact by filename and read the registry
unpinned — a rebuild after loss would have handed it a smaller N with no alarm. Changing either input = `--pin` + a
reviewed commit of the pointer. The writer lives in `scripts/honest_n_pin.py`; the referee module
`core/measurement/mbl_gate.py` only reads and verifies, and reads the registry read-only, so the gate cannot change the
bytes it pins. An existing pin is never overwritten silently: `--pin` refuses (exit 4) unless `--replace` is given.

### Standalone-harness trials — the third input (T-391, PROPOSAL branch `referee/honest-n-trials-recorder-t391`)

The registry cannot see a trial a research script ran, so the committed record `config/honest_n_trials.json` carries
them. The gate (rule R3, the director's ruling 9.2) is N_eff(executed runs, measured correlation) + the registry's
curve-less rows at raw + these trials at raw, with no borrowed credit. It FAILS CLOSED on an absent, empty, edited or
registry-inconsistent record.
Design and inventory: `docs/Sources/proposal_honest_n_trials_recorder_t391_2026-11-13.md`.

```bash
python -m scripts.honest_n_trials check     # the lint: every ledger N>0 recorded; forward verdicts state N (exit 0 / 1 findings / 3 unreadable)
python -m scripts.honest_n_trials show      # the gate's itemised N, read-only: executed, registry, S; R3 (gated); R2′ and R0 (reported)
python -m scripts.honest_n_trials record --trial-id T-xxx --task-id T-xxx --date YYYY-MM-DD --n-trials k \
    --family "..." --substrate "..." --prereg docs/Sources/prereg_x.md --verdict docs/Audit/x_verdict.md \
    --source docs/Audit/x_verdict.md:<line> [--ledger-id T-xxx] [--note "..."]   # the ONE writer, at each verdict merge; commit with the verdict
```

From the activation date (2026-11-13; a date range reads by its LATEST date) EVERY closed ledger row needs a record
row, infra included (`--n-trials 0`), and so does any row that states a trial count, whatever its status
(`dispatched` and `in-flight` included). A row is exempt only while it states no count and is not closed. Add
`--pending-ruling` for a trial that ran but whose count awaits the user's ruling (counted until ruled otherwise), and
`--also-in-registry-as <registry trial_id>` for a DIFFERENT trial of a task the registry already counts.
`honest_n_pin --pin` refuses a record with a missing citation and writes `citations_verified` into the v2 pin.

`record` refuses a duplicate trial_id and any citation that does not exist (a path, or a line past EOF). After re-pin #2
the pin names the record's sha256 (`honest_n_pin --pin … --replace` writes `honest_n_pin/v2`), so every `record` is
followed by a re-pin in the same commit. `honest_n_pin --verify` now also loads the record and reconciles it with the
registry.

## T-219 cap-at-delist — the shares snapshot and the hermetic recompute (re-pin #1, added 2026-11-05)

`scripts/build_pit_cap_history_t219.py` has two EXPLICIT modes (T-375 C4); the bare live-fetch `main()` that
fetched and rewrote `data/universe/market_cap_tiers.json` in place is retired. `_tier` and the cap arithmetic
(`cap_at_delist`: late-period median of Close × ffilled shares over the last 12 months of overlap) are unchanged.

```bash
python scripts/build_pit_cap_history_t219.py --write-snapshot data/universe/delist_shares_snapshot.parquet   # NETWORK, ONCE (re-pin #1 D1): one get_shares_full(start="2010-01-01") per delisted-cohort name with a price file; long (ticker, date, shares) parquet + <stem>.meta.json {fetched, empty, failed} with every per-name reason; exit 1 if nothing fetched
python scripts/build_pit_cap_history_t219.py --from-snapshot data/universe/delist_shares_snapshot.parquet     # HERMETIC (re-pin #2's recompute): caps from the snapshot + the price cache into a COPY of the tiers, written to a SCRATCH file under the system temp dir (the path is printed); never fetches, never imports yfinance
python scripts/build_pit_cap_history_t219.py --from-snapshot <snapshot> --out <path>                           # the same, to an explicit path; the real data/universe/market_cap_tiers.json only when named here (re-pin #2's act)
python scripts/build_pit_cap_history_t219.py --from-snapshot <snapshot> --root <dir>                           # a scratch/test checkout holding data/ (default: this one)
```

The snapshot is substrate-pinned by name (`gen_substrate_manifest.py` SUBSTRATE_FILES), so re-pin #2's recompute is
deterministic; its meta beside it (`delist_shares_snapshot.meta.json`), the record of what was and was not fetched, is pinned by name too.

**The SELECTION rule (added 2026-11-05, owed before re-pin #2; reviewer F1).** `cap_at_delist` keys its window on the
price file's LAST BAR, so for a name that still trades it is a trailing median, not a cap at leaving the index — the
bare recompute would have replaced the 55 cohort names carrying a current-snapshot cap and moved the 8 still-trading
`delist_shares` entries whose shares history grew (the D1 diff, `docs/Measurements/2026-11/repin1_d1_shares_snapshot_recompute_diff_2026-11-05.md`).
**What rule (1) measures is CACHE STALENESS, not listing status** (reviewer F2, 2026-11-05): a file that ends early
reads as "delisted by the cache" whether the name died or the cache simply stopped — on the 2026-11-05 cache 7 of the 48
written names are LIVE (JBL, MCK, R, SII, SNDK, TER, TMC: the cutover pass served every one through 2026-10-22), and on
the step-1 copy LEG and QRVO (span-refused, live) and POM and SLE (class (i)) read as delisted too. Harmless today
(identity: what is written rewrites identically), but a RE-FETCHED snapshot would give such names fresh trailing medians
under `source: delist_shares`. The guard is a DECLARED list from the pass record's classes (`unfetchable` → delisted;
`span` / `convention` / `class_i_declared` → declared, never written) — OWED before any re-fetch; not needed for re-pin #2.
`--from-snapshot` WRITES a snapshot name only when BOTH hold, else SKIPS it and prints the reason:

- `current_snapshot_kept` — rule (2), checked FIRST: the current tiers entry must be absent, this script's own
  (`source: "delist_shares"`), or a null placeholder (`marketCap` None — no cap to keep; June's rule). An entry with a cap
  and no `source` (the T-210/T-215 current-snapshot shape) is kept byte-for-byte, even for a name the cache says is
  delisted. A current-snapshot cap is never replaced by this script.
- `still_trading` — rule (1): the name's last bar must be STRICTLY before `cache_end − 5` trading days
  (`CACHE_END_TOLERANCE_BDAYS`, the stale-files guard's slack). `cache_end` is the last-bar date shared by the MAJORITY
  of `data/processed/*_1d.csv` (the bulk refresh's date; ≥ 50% of files or the run REFUSES with exit 2 — the cache has no
  established end). Not the literal maximum: on the 2026-11-05 cache five files end after the bulk (AGG/EFA/VNQ
  2026-05-21, BF.B/BRK.B 2026-05-07) while 492/730 end 2026-04-24, and the maximum would class the whole bulk as
  delisted. Not SPY: it ends 2026-04-17 there, itself an early-ender. The evidence prints both ways (the majority's
  share, the latest end and its holders, SPY's own last bar). A LIVE name whose file ends early (the 33 files ending at
  their ATHs) looks delisted under (1) alone — (2) is what keeps its current-snapshot cap.

Names the snapshot lacks stay as they are (the wall); a `delist_shares` entry among them is counted under
`kept_absent_from_snapshot` (COL, ESRX: June-fetched, `empty` in the November meta) — the D1 reading "resolved 191 vs 193
in the file" was those two, not a counter defect. `resolved` is exactly the entries WRITTEN; the skipped names are listed
per reason. **The invariant on an UNCHANGED cache:** the recompute on the pinned snapshot reproduces the pinned
`market_cap_tiers.json` exactly — 0 changed, 0 new (2026-11-05: written 48, all identical; `still_trading` 95;
`current_snapshot_kept` 55; wall 1 (SRCL); kept absent 2), locked by
`tests/test_t219_selection_rule_2026_11_05.py::test_REAL_DATA_the_recompute_on_the_pinned_snapshot_EQUALS_the_pinned_tiers_file`.
**The identity ALSO holds on the step-1 cutover copy** (measured by the reviewer 2026-11-05, locked by
`::test_REAL_DATA_the_recompute_on_the_CUTOVER_COPY_also_EQUALS_the_pinned_tiers_file`, skipped where the copy is absent):
`cache_end 2026-10-22` (648/730), written 45 — every one a file the pass did NOT write, rewritten identically; 7 names flip
delisted → still_trading (JBL, MCK, R, SII, SNDK, TER, TMC) and 4 flip the other way (LEG, POM, QRVO, SLE); 0 changed, 0
new. It is structural, not luck: the writer writes only what the provider serves, so every cohort name it wrote now ends
at the bulk (kept), and every one it did not write is byte-identical to June's input (written identically). So the lock is
NOT a cutover detector, and re-pin #2's whole-file diff on the step-1 copy is EMPTY — that empty diff IS the artifact.
**What the rule FREEZES, stated plainly:** 88 of the 138 `delist_shares` entries are trailing medians at June's window for
names the cache says still trade (`still_trading` 95 = delist_shares 88 + absent 4 + null 3); rule (1) keeps them until
the name actually delists, when the rule self-corrects at the true last bar. The honest cap-at-leaving-the-index is a
window keyed on `included_until` — a follow-up, not this unit. Nine delisted-cohort names carry a REUSED ticker's file
(first bar 2019–2026, ending with the bulk): CA, CAM, EMC, INFO, PCL, SHLD, SPLS are `still_trading` by the file and
never cappable from this cache (no overlap with the old entity's shares); POM (Pepco, delisted 2016) and SLE (Sara Lee,
2012) DO carry caps — the reused entity's shares × price as their "cap at delist", a pre-existing June defect this rule
affirms rather than fixes: owed a declaration or a null.

## Gate verdicts — PASSED | FAILED | NOT_EVALUATED (RR-6a, added 2026-10-14)

Every `validate_candidate` result carries `gate_verdicts` (gates 0–8, each `{"verdict", "reason"}`) and
`promotion_refusals`. `passed_all_gates` is True only when every gate in `config/discovery_settings.json`
`required_gates` is PASSED; a required gate that never ran REFUSES and the refusal names it. Gate 3 is recorded
only. Gate 6 binds only when `factor_gate_mode` is `kill`, and then it must be listed in `required_gates`;
`engines/engine_d_discovery/thresholds.py` refuses a file where the two disagree. Read a killer with
`gate_verdicts.first_failed_gate(result)`. Never read `result.get("gate_N_passed", <default>)`.

A Discovery cycle that hits an error now **fails**: `run_backtest(discover=True)` raises, after printing
`[DISCOVERY][FAIL] … at stage '<stage>'` and appending an `event: cycle_failure` row (stage, error, notes) to
`data/research/discovery_log.jsonl`. It no longer ends as one WARN line. The only per-candidate failure
it absorbs is the diagnostic wall-time alarm (`DISCOVERY_DIAG_TIMEOUT_SEC`), which refuses that candidate
with every gate NOT_EVALUATED. A cycle with no regime context (no SPY bars in its data map) REFUSES
with `RegimeContextUnavailable`, at stage `regime context`; it never hunts context-free.

```bash
# R's F4: Gate 4's sign-flip null SIZE on skewed zero-mean streams (pre-registered in the script's docstring).
# Without --out it PRINTS ONLY; ~1 min, synthetic, N_trials 0.
python -m scripts.rr6a_gate4_size_skewed
python -m scripts.rr6a_gate4_size_skewed --out docs/Measurements/2026-10/rr6a_f4_gate4_size_skewed.json
```

## B-1 raw-signal decile panel (added 2026-10-14)

The month-end signal panel for the FROZEN B-1 pre-registration
(`docs/Sources/prereg_b1_raw_signal_decile_2026-09-30.md` §11.1). A standalone harness: it never
runs through `BacktestController`. Run it **from the worktree root**: the foundry reads
`data/processed` relative to the cwd, and the script refuses (exit 5) anywhere else. Export the
pins **before** python starts. A mismatch is refused (exit 3) and never re-exec'd.

```bash
export PYTHONHASHSEED=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_DYNAMIC=FALSE
# §11.1 step 2 — the smoke covers each window's FIRST twelve months, never an arbitrary year
# (a mid-window year cannot see a warm-up; the 2024 smoke missed the SimFin edges' blank start)
/usr/bin/time -l python -m scripts.build_signal_panel_b1 --start 2000-01 --end 2000-12 --out data/research/b1/smoke_main/
/usr/bin/time -l python -m scripts.build_signal_panel_b1 --start 2021-07 --end 2022-06 --out data/research/b1/smoke_short/
# §11.1 step 3 — the full panel (only on the director's word, with G3 passing outright)
/usr/bin/time -l python -m scripts.build_signal_panel_b1 --start 2000-01 --end 2025-12 --out data/research/b1/
python -m pytest tests/test_build_signal_panel_b1.py -q
```

Writes `census_<md5>.json` always, and `signal_panel_<md5>.parquet` **only if the census
passes**. Exit codes: 0 ok · 2 census HALT · 3 env pins wrong · 4 disk below 5 GB (checked
before every write) · 5 cwd or code provenance outside this worktree.

### B-1 harness — IC, Arms L/LS, wealth leg, calendar (added 2026-10-14)
`scripts.raw_signal_decile_b1` (§11.1 steps 4–6; the open choices fixed in §11.4). It reads a
panel only if the content md5 matches the filename AND the census beside it passed. Same env
pins, same refusals.

```bash
export PYTHONHASHSEED=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_DYNAMIC=FALSE
P=data/research/b1/full_2a/signal_panel_<md5>.parquet
# smoke — each window's FIRST twelve months; writes smoke_12m_<md5>.json, never a measurement
/usr/bin/time -l python -m scripts.raw_signal_decile_b1 --panel $P --out data/research/b1/harness_smoke/ --smoke-months 12
# step 4 + step 5 (determinism: the two canonical md5s must match)
python -m scripts.raw_signal_decile_b1 --panel $P --out data/research/b1/run1/ --seed 0 --boot-iter 1000 --boot-block-months 6
python -m scripts.raw_signal_decile_b1 --panel $P --out data/research/b1/run2/ --seed 0 --boot-iter 1000 --boot-block-months 6
# step 6 — the one pre-named sensitivity window (reported beside the headline, never instead)
python -m scripts.raw_signal_decile_b1 --panel $P --out data/research/b1/run_2012/ --start 2012-01
python -m pytest tests/test_raw_signal_decile_b1.py -q
```

Writes `results_<md5>.json` (the canonical md5 is in the name and in `meta`) or, on a HALT,
`halt.json` with the reasons. Exit codes match the builder's. `--no-calendar` skips the daily
calendar family (tests only; a measured run includes it).

### B-1 post-hoc exposure re-score — the two value signals without AZO/MTD/NVR (added 2026-10-15)
This is a POST-HOC check (director rulings `1bb076b` and the 2026-10-15 extension), not a
measurement of record. AZO, MTD and NVR sit at 1/10 price in the cache. `value_earnings_yield_v1`
and `value_book_to_market_v1` both take the price level through market cap. The script removes
the three from the existing panel and re-scores both signals with the harness's own functions,
the run's seed and bootstrap, and their short-window BH family: both re-scored p-values enter,
and the other four keep their recorded p. It reads; it never writes outside `--out`.

```bash
export PYTHONHASHSEED=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_DYNAMIC=FALSE
python -m scripts.rescore_b1_ey_exposure \
  --panel data/research/b1/full_2a/signal_panel_d9d449d17f8f.parquet \
  --recorded data/research/b1/run1/results_5de36b89e0ad.json --out data/research/b1/rescore_value_ex3/
python -m pytest tests/test_rescore_b1_ey_exposure.py -q
```

### Corporate-action (split) feed, and the live-book split repair (added 2026-11-10)
The daily paper run (`scripts.run_paper_cloud_day`) now asks Alpaca's corporate-actions DATA
endpoint about every ticker the account holds or has ever ordered, on every run — no new flag.
A confirmed split is journaled into the ledger once (`split:<TICKER>:<ex_date>:ratio=<r>`); a
ticker whose share basis or price basis cannot be proven consistent FREEZES the book for the day
(nothing staged, exit 70, the reason in the heartbeat's `corporate_actions` block). The design
and the one decision it makes are in `paper_trader/corporate_actions.py`.

The repair script restates a LOCAL COPY of a `live_book/v1` state file across a split it missed.
It derives the pre-split share state from the last clean day's recorded nav, PROVES that by
replaying the recorded (wrong) days to within `--tol`, then replays them with the split applied.
It writes to a NEW path, refuses to overwrite, refuses any path under this repo's `data/`, and
never touches S3. `--closes` is a JSON file `{"YYYY-MM-DD": {"SYM": px}}` covering the last clean
pre-split day (in that day's pre-split basis) and every recorded day from the ex-date on.

```bash
python -m scripts.repair_live_book_split_2026_11_05 \
  --state /path/to/copy/book_momentum_satellite.json --book momentum_satellite \
  --split MTUM:2026-11-05:4 --closes /path/to/closes.json \
  --feed-json tests/fixtures/corporate_actions/alpaca_corporate_actions_2026_11_05.json \
  --out /path/to/book_momentum_satellite.restated.json
python -m pytest tests/test_corporate_action_feed_2026_11_10.py -q
```

`--feed-json` is required: the provider's corporate-actions payload (the captured-fixture format
or the bare response) must contain the exact split (ticker, ex-date, ratio), the ticker must be
held at the anchor, and the restated ex-date day must not itself be split-shaped — otherwise
REFUSED. Exit 2 = REFUSED (the reason is printed; nothing was written). It refuses any output
under a `data/` of this checkout, the main repo, or any worktree, and any spelling of `s3:`.
Publishing a restated file to the live S3 prefix is a separate, manual, propose-first step.

#### Recovering the `--closes` a live book was marked at (added 2026-11-17, T-401)
The live run never persisted the prices it marked the books at (`last_px` holds only the
latest, since 2026-11-16), and they are not daily closes — the books are marked at the vendor's
latest bar when the account-1 run reaches them (~09:47 ET). `scripts.derive_live_book_closes`
rebuilds them from the book file's OWN record: it replays the book and its twin from inception
with the real `LiveBook._step`, solves one 4-dp price per day so every recorded nav reproduces
exactly, and accepts only the start that lands EXACTLY on the file's recorded end state (side
shares and cash, and `last_px`). For a static-weight, whole-share book whose twin holds one
symbol (momentum_satellite, quality_satellite). `--cross-check NAME=PATH` (repeatable) replays
another book copy (e.g. spy_null, fractional SPY) at the derived prices and refuses on any
mismatch or on a span it does not cover. Same path guards as the repair script (local copies
only; never `s3:`, never under a repo `data/`, never in place, never over an existing file).
Writes the closes and `<out>.provenance.json`. Exit 2 = REFUSED, nothing written. ~15-30 s per
book (tens of thousands of day-1 starts are replayed).

```bash
python -m scripts.derive_live_book_closes \
  --state /path/to/copy/book_quality_satellite.json --book quality_satellite \
  --out /path/to/closes_quality.json \
  --cross-check spy_null=/path/to/copy/book_spy_null.json
python -m scripts.derive_live_book_closes \
  --state /path/to/copy/book_momentum_satellite.json --book momentum_satellite \
  --out /path/to/closes_momentum.json --agree-with /path/to/closes_quality.json
python -m pytest tests/test_derive_live_book_closes_t401.py -q -m ""   # incl. the slow tier
```

`--agree-with PATH` (repeatable) requires another derivation's closes to EQUAL these on every
(day, symbol) both price, and refuses on any difference or on no overlap. momentum_satellite
starts after spy_null, so no replay cross-check covers it; its SPY is checked by agreement with
quality's (the provenance says so). The repair script restates a PARKED (degraded) day after the
ex-date too: its held navs are the previous side's, so they are restated to that side after the
split, labelled `restated` with the recorded values kept, and the day stays degraded.

#### The second-source check on recovered marks (added 2026-11-17, T-401)
`scripts.check_marks_in_day_range` checks every recovered price against an INDEPENDENT daily
bar: it must sit inside [Low, High] of its own date. The bars are split-adjusted, so a price
dated before a `--split` ex-date is divided by the ratio first. A (day, symbol) with no bar
FAILS (never skipped); nothing compared fails. Exit 0 = all inside; 1 = any outside or
unverifiable (each named); 2 = unreadable input. `--fetch` downloads yfinance daily bars
(`auto_adjust=False`) for the closes' symbols into `--ohlc-dir`, which must not exist (public
market data over the network; no keys). `--since` limits the check to new days.

```bash
python -m scripts.check_marks_in_day_range --closes /path/to/closes_momentum.json \
  --ohlc-dir /path/to/new_yf_dir --fetch --split MTUM:2026-11-05:4
python -m pytest tests/test_check_marks_in_day_range_t401.py -q
```

It proves the prices are the ones the RECORD implies, not that the record is right: check them
against a second source (each should sit inside that day's traded range) before restating.

#### Acknowledging a corporate-action freeze (added 2026-11-10)
The gate persists every freeze in `data/state/price_basis_marks.json` (per account) and never
releases one because the price drifted. A freeze releases by (a) a feed-confirmed split whose
ratio matches the move, (b) the feed answering "no split" on 3 consecutive sessions — ONLY when
the move matched a ratio class below 2:1 (1.25, 1.5 and their reciprocals, where a real
one-session move is plausible); a move of 2:1 or more NEVER releases on feed silence — or (c) an
operator acknowledgement — this tool, on a LOCAL copy of the marks file. A live BOOK parked on a
2:1-or-more unconfirmed move has no ack tool: if the feed never confirms, its state file must be
repaired by an operator (the park reason says so).

```bash
python -m scripts.corporate_action_ack --marks /path/to/price_basis_marks.json --list
python -m scripts.corporate_action_ack --marks /path/to/price_basis_marks.json \
  --account <the account's S3 prefix name, e.g. paper_state_offense_sso> \
  --ticker MTUM --who <name> --reason "why this freeze may be lifted (12+ characters)" \
  --i-have-checked-the-feed
```

`--account` is required and must equal the `account` the daily run stamped into the file (the
run's S3 prefix name); a file for another account, or one carrying no account, is refused. The
tool prints the freeze being acknowledged (kind, reason, reference mark, matched ratio) before it
stamps anything. `--i-have-checked-the-feed` is required for the kinds whose release lets orders
trade in the ticker on the next run (`unconfirmed`, `basis_lag`, `blind`, `blind_split`). A
second ack is appended to the journal; the first signer stays on the entry. `--reset-unreadable`
takes `--account` too and stamps the fresh file with it.

**A live BOOK parked on a ≥2:1 unconfirmed move** (no ack tool). Preferred route: the repair
script above (`scripts.repair_live_book_split_2026_11_05`) on a local copy with the corroborating
feed payload. If that is not possible, the exact manual edit of the book's state file, all four
fields together, for a split of ratio R (new shares per old) on symbol S:
1. `side.book.shares[S]` and `side.twin.shares[S]` — multiply each by R (where S is held);
2. `last_px[S]` — divide by R (it is the pre-split mark the park was measured from);
3. `splits_applied` — append `"S:<ex-date YYYY-MM-DD>"`, so the feed can never apply it again;
4. `frozen` — delete the `S` entry.
Deleting `frozen` alone does nothing: the next session re-parks against the unchanged `last_px`.
If the move was real and NOT a split, change nothing but `last_px[S]` (set it to the current
price) and delete the `frozen` entry — the book then records the move as a return.

It stamps `ack: {who, why, at}` on the freeze and appends to the file's journal; the next daily
run reads it, releases, journals the release and lays a fresh mark. It refuses without a reason
or a name, on a ticker that is not frozen, and on any `s3:` path (exit 2, nothing written). An ack
cannot make an unprovable share basis provable: a `ledger`-kind freeze (mixed pre/post-split
fills) is re-frozen by the same run if the position is still mixed. Getting the file from and
back to the account's S3 prefix is a separate, manual, propose-first step.

An account's FIRST run after this deploys has no marks: it is a SEEDING day (marks recorded,
nothing staged, exit 70, reason "seeding price-basis marks (first run)"). One per account. The
seeding day and the run after it carry `corporate_actions.marks_age_sessions` 0 then 1 in the
heartbeat: the price guard has no, or only a one-day-old, reference on those two sessions.

A marks file that EXISTS but cannot be parsed is not a first run — it may have held freezes. The
book stands down on every run (exit 70, "price-basis marks unreadable — operator must restore or
acknowledge"), the file is left untouched and no marks are laid, until an operator either
restores a valid file or resets it:

```bash
python -m scripts.corporate_action_ack --marks /path/to/price_basis_marks.json \
  --reset-unreadable --who <name> --reason "why it is safe to start over (12+ characters)"
```

The reset moves the bad file aside (`…json.unreadable-<UTC stamp>`, kept), leaves an empty valid
file whose journal records who and why, and the next run is an ordinary seeding day. It refuses a
readable file, a missing name or reason, and any `s3:` path (exit 2, nothing moved).

## B-6 Lazy Prices — the repaired 10-K + 10-Q text panel (T-383 Phase 1, added 2026-11-11)

Prereg: `docs/Sources/prereg_b6_lazy_prices_2026-11-11.md`. TEXT ONLY — no price, no return. Every
output lands in the worktree-LOCAL real directory `data/b6_local/` (never through the shared
`data/edgar` / `data/research` symlinks, which are read-only inputs). SEC requests use the
user-approved User-Agent read from `scripts/lazy_prices/ingest_filings_t237.py:UA`, SEC hosts only;
`--min-interval 0.45` per process keeps two concurrent streams under 4.5 req/s together. Every
network step checks free disk before each company and halts cleanly under 15 GB (exit 3); an SEC
403 halts (exit 4).

```bash
python -m scripts.lazy_prices.b6_cik_map                    # offline: Form 3/4/5 symbol chains -> data/b6_local/cik_map/
python -m scripts.lazy_prices.b6_build_panel universe        # member CIK per (S&P interval, month) + the fetch list
python -m scripts.lazy_prices.b6_smoke                       # 30+ real filings parsed and printed for a human read
python -m scripts.lazy_prices.b6_build_panel fetch --min-interval 0.45   # S&P sections (zstd shards), resumable
python -m scripts.lazy_prices.b6_build_panel fetch --retry-failed --ciks 858877 --disk-floor 10   # re-attempt recorded fetch failures only (appended; readers prefer the success)
python -m scripts.lazy_prices.b6_stream_t265 --min-interval 0.45         # T-265 signals only, no stored text
python -m scripts.lazy_prices.b6_signals sp                  # similarity + LM tone change per S&P filing
python -m scripts.lazy_prices.b6_census                      # before (T-237) / after (B-6) coverage + price-file coverage
python -m pytest tests/test_b6_lazy_prices_parse.py tests/test_b6_lazy_prices_signals.py -q
```

S&P-arm harness (Phase 2; standalone, never `BacktestController`). It builds the panel and runs the
FROZEN census first; exit 2 = a fail-closed condition fired and no return was computed.

```bash
python -m scripts.lazy_prices.b6_harness_sp --census-only --spec d_similarity --out data/b6_local/harness_sp/census_d_repro   # window (d): exit 2 (NOT EVALUABLE, AMENDMENT 2)
python -m scripts.lazy_prices.b6_harness_sp --smoke --out data/b6_local/harness_sp/smoke_c   # the gate window (c)'s first 12 months, sanity only
python -m scripts.lazy_prices.b6_harness_sp --all --out data/b6_local/harness_sp/run1   # gate (c) + diagnostics; run twice, compare results.md5
# AMENDMENTS 3/4 (review F1-F5): parser b6_parse/2 over the S&P panel, v2 signals, shared-ticker holders
python -m scripts.lazy_prices.b6_build_panel reparse --min-interval 0.22 --disk-floor 10   # sp_sections_v2/ (re-fetch fallback/failed MD&A rows; re-check the rest)
python -m scripts.lazy_prices.b6_signals sp --shards data/b6_local/sp_sections_v2 --out data/b6_local/signals_sp_v2.parquet
python -m scripts.lazy_prices.b6_cik_map --t265-shared   # who held each shared T-265 ticker when (AMENDMENT 4)
python -m scripts.lazy_prices.b6_harness_sp --census-only --spec d_similarity --signals data/b6_local/signals_sp.parquet --out data/b6_local/harness_sp/census_d   # the (d) record on b6_parse/1 signals
python -m pytest tests/test_b6_harness_sp.py -q
```

T-265 arm (AMENDMENTS 5–8): the text stream's re-tries and gap fill, the text census, and the
standalone T-265 harness (B-2's segment/death/ADV machinery by reference,
`scripts/smallcap_t265_b2_common.py`). The harness verifies the freeze manifest, re-measures B-2's
price census and HALTS (exit 2) on any mismatch or on a §7.7 floor (< 300 ranked / < 40 per tercile,
after the ADV band) before any return.

```bash
python -m scripts.lazy_prices.b6_stream_t265 --retry-errors --min-interval 0.45 --disk-floor 10   # re-attempt CIKs whose only record is a transient failure
python -m scripts.lazy_prices.b6_stream_t265 --overlap-fill --min-interval 0.45 --disk-floor 10   # AMENDMENT 7: the 252 S&P-overlap firms with unfetched 2015+ filings, full history
python -m scripts.lazy_prices.b6_stream_t265 --overlap-fill --shard 0/2 --min-interval 0.45 --disk-floor 10   # two workers (0/2 and 1/2) together <= 4.5 req/s; SIGTERM flushes, resumable by CIK
python -m scripts.lazy_prices.b6_census --t265                # text-only census: coverage, rates vs S&P, the fill check, eligibility on the S&P harness's grid
python -m scripts.lazy_prices.b6_census --t265-fill-pop       # AMENDMENT 8's ONE population-controlled fill check (exit 0 PASS / 2 FAIL)
python -m scripts.lazy_prices.b6_harness_t265 --write-manifest   # once, at the freeze: every T-265 signal file + rows + md5, LM md5
python -m scripts.lazy_prices.b6_harness_t265 --census-only --all --out data/b6_local/harness_t265/census
python -m scripts.lazy_prices.b6_harness_t265 --smoke --out data/b6_local/harness_t265/smoke   # first 12 months, sanity only, never quoted
python -m scripts.lazy_prices.b6_harness_t265 --all --out data/b6_local/harness_t265/run1   # gate + H_OOS + diagnostics; run twice, compare results.md5
python -m pytest tests/test_b6_t265_fill.py tests/test_b6_harness_t265.py -q
```

## B-5 levered diversified book vs 1× SPY under Roth financing (T-382, added 2026-11-11)
A standalone harness (the T-311 pattern; never `BacktestController`). Pre-registration:
`docs/Sources/prereg_b5_levered_diversified_2026-11-11.md`, frozen at `535a3fc`, amendment 1 at
`3dcf399`.
- Substrate: T-306, read through T-311's `load_substrate` (imported, never edited); the substrate
  md5s are verified on every run.
- Financing: the 3-month T-bill (= FRED DTB3, converted to a money-market yield) through 2018-04-02,
  then SOFR, plus the spread s. Both come from their publishers (amendment 2): the Fed Board's H.15
  DDP full-release SDMX/ZIP, keeping `OBS_STATUS="A"` only (no-data days are `-9999`), and the NY Fed
  Markets API. FRED's keyless `fredgraph.csv` was blocked for this client on 2026-11-11.
- Network: `fetch` runs ONCE. It refuses if `data/research/b5/inputs/MANIFEST.json` exists. Every
  later step reads only the md5-verified snapshot.
- Fail-closed: every halt exits 2 with `B5 HALT [NN-FAIL-CLOSED]`.
- Order: fetch → validate → smoke → run A and B, then compare their md5s.

```bash
python scripts/b5_levered_diversified.py fetch       # one time: H.15 SDMX/ZIP (3m bill) + NY Fed SOFR + yfinance fetch_yf_tr + AQR copy
python scripts/b5_levered_diversified.py er-check    # informational: UGL/UST ERs (alters nothing)
python scripts/b5_levered_diversified.py validate    # synthetic vs live ETF -> data/research/b5/validation.json
python scripts/b5_levered_diversified.py smoke       # first 12 months of each window -> smoke.json (never quoted)
python scripts/b5_levered_diversified.py run --tag A # -> data/research/b5/run_A/
python scripts/b5_levered_diversified.py run --tag B # determinism twin -> run_B/
diff <(cd data/research/b5/run_A && md5 -r * | sort) <(cd data/research/b5/run_B && md5 -r * | sort)
python -m pytest tests/test_b5_levered_simulator.py -q
```

## T-315 static leverage — the defect-corrected re-run (T-399, added 2026-11-14)
The July 2026 run charged the static arms' annual rebalance cost every day (a `PeriodIndex.shift`
mask true on every row). `scripts/offense_campaign_t312_t315.py` now charges it once per year-change.
Spec: amendment 1 of `docs/Audit/static_leverage_t315_2026_07_27.md`. N_trials 0.
- `offense_campaign_t312_t315.py` prints the T-312 + T-315 campaign (corrected) to stdout; it writes
  no file.
- `t315_static_cost_rerun_t399.py` reports ORIGINAL (the defect reproduced on purpose, labelled)
  beside CORRECTED for every arm, window and haircut, then the two labelled sensitivities (S1 blended
  fee; S2 B-5 H.15/SOFR financing). It halts unless the reproduced ORIGINAL equals the published
  tables. It reads `data/research/substrate_multidecade/` and `data/research/b5/inputs/` (md5-verified)
  and writes only under `--out` (default `data/t399_local/`; it refuses `data/research`).

```bash
python scripts/offense_campaign_t312_t315.py                 # the corrected campaign, stdout only (~1 min)
python scripts/t315_static_cost_rerun_t399.py --tag A        # -> data/t399_local/run_A/{results.json,tables.md} (~4 min)
python scripts/t315_static_cost_rerun_t399.py --tag B        # determinism twin
md5 -q data/t399_local/run_A/results.json data/t399_local/run_B/results.json
python -m pytest tests/test_offense_campaign_static_cost_t399.py -q
```

## B-2 (T-381) — small-cap momentum + insider clusters on the T-265 panel (added 2026-11-11)
These are standalone harnesses for the frozen prereg `docs/Sources/prereg_b2_smallcap_t265_2026-11-11.md`
(+ AMENDMENT 1). They read the T-265 stages (`data/research/t265/`), the SEC Form 345 zips
(`data/edgar/insider_zips/`) and the `tr_reconciled` SPY/IWM/BIL twins. They make no network call
and never load `.env`. Without the env pins they REFUSE (exit 3). A fail-closed HALT exits 2 on any
of the following:
- any prereg census count (§3.3 price artefacts, §3.5 Form 4 + join, §3.6 windows) differs from its
  recomputation; the record is written to `<stem>_census_check.json`, beside and never inside the
  canonical results;
- a zip TSV line whose field count differs from its header (never skipped);
- an unparseable date or number (never coerced to NaN);
- a P/A row without an owner, issuer or date;
- the CIK-join coverage is below 63%;
- a decile or event set is empty;
- the gate's NW t is NOT-EVALUABLE (descriptive cells record the literal "NOT-EVALUABLE");
- a twin has a gap.

```bash
export PYTHONHASHSEED=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_DYNAMIC=FALSE
# smoke — each window's FIRST 12 months, no bootstrap (writes data/research/b2/smoke/)
python -m scripts.smallcap_momentum_t265_b2 --smoke     # ~20 s, ~1.3 GB RSS
python -m scripts.smallcap_insider_t265_b2 --smoke      # ~60 s, ~1.8 GB RSS (81 zips, one quarter at a time)
# full run + determinism (the two canonical md5s printed must match)
python -m scripts.smallcap_momentum_t265_b2 --out data/research/b2/run1
python -m scripts.smallcap_momentum_t265_b2 --out data/research/b2/run2
python -m scripts.smallcap_insider_t265_b2 --out data/research/b2/run1
python -m scripts.smallcap_insider_t265_b2 --out data/research/b2/run2
python -m pytest tests/test_smallcap_t265_b2.py -q
# the pre-run input census (prereg §3; each script takes the worktree root first)
python scripts/b2_census_t381/census_prices.py "$(pwd)" /tmp/price_census.parquet
```

## B-10 (T-385) — a permanent 10% gold leg vs 1× SPY (added 2026-11-11)
A standalone harness (the T-311 pattern; never `BacktestController`) for the frozen prereg
`docs/Sources/prereg_b10_gold_leg_2026-11-11.md`, frozen at `0cc3f56`, amendment 1 at `f702523`.
- Substrate: T-306 equity + gold, read through T-311's `load_substrate` (imported, never edited).
  The T-306 cash leg is NOT used.
- Inputs: the md5s of the equity, gold, `data/processed/GLD_1d.csv` and T-311 script are pinned.
- Guards: the native-calendar guards (G2–G6) run BEFORE any reindex/ffill. Any window end after a
  leg's last native print is refused.
- No network, no `.env`.
- Outputs are worktree-LOCAL under `data/b10_local/`, a real directory, never via the
  `data/research` symlink.
- Fail-closed: every guard (G1–G11) exits 2 with `B10 HALT`.

```bash
python -m scripts.b10_gold_leg --smoke                                      # first 12 months of each window -> data/b10_local/b10_smoke_W71.json, _W00.json (never quoted)
python -m scripts.b10_gold_leg --out data/b10_local/b10_results.json        # the frozen measurement (~3 s)
python -m scripts.b10_gold_leg --out data/b10_local/b10_results_run2.json   # determinism twin
md5 -q data/b10_local/b10_results.json data/b10_local/b10_results_run2.json # must match
python -m pytest tests/test_b10_gold_leg_guards.py -q                       # planted-hole / flat-tail / parity locks (synthetic)
```

## T-398 — a stacked trend overlay on investable fund returns (added 2026-11-14)
A standalone harness (the T-311 / B-5 pattern; never `BacktestController`) for the frozen prereg
`docs/Sources/prereg_t398_stacked_trend_overlay_2026-11-14.md` (frozen at `ac01413`; amendment 1 =
the director's rulings, amendment 2 = the membership-and-ER table, amendment 3 = the integrity rulings).
- B-5's simulator pieces are imported from `scripts/b5_levered_diversified.py`, never edited.
- Network: yfinance only (metadata, then prices), plus at most four GETs to `barclayhedge.com`.
- `meta` and `fetch` each run ONCE and refuse a second time. `fetch` refuses until the membership
  table is frozen in the script.
- Outputs are worktree-LOCAL under `data/t398_local/`, a real directory, never via the
  `data/research` symlink. No window contains a 2026 date; fetched price files with a 2026 row are
  refused, pinned files (T-306, H.15, AQR) are cut at 2025-12-31.
- **The durable snapshot is outside the repo:** `/Users/jacksonmurphy/Dev/_research_snapshots/
  t398_stacked_trend_overlay_2026-11-14/` (`inputs/MANIFEST.json` md5 `ba344f04…`). Restore it into
  `data/t398_local/` before re-running; the verdict's Reproduce block has the commands.
- Fail-closed: `integrity` exits 2 while any flag on a candidate fund has no recorded ruling; `run`
  refuses unless `gates.json` and `integrity.json` were computed against the manifest in front of it;
  `determinism` exits 2 unless runs A and B match file for file. Nothing is auto-fixed.

```bash
python scripts/t398_stacked_trend_overlay.py meta          # one time: yfinance Ticker.info + actions per ticker -> data/t398_local/meta/
python scripts/t398_stacked_trend_overlay.py meta-table    # read-only: the mechanical reading of the metadata (category, ER, dates)
python scripts/t398_stacked_trend_overlay.py fetch         # one time: fetch_yf_tr prices + md5-checked copies of H.15, SOFR, AQR -> data/t398_local/inputs/
python scripts/t398_stacked_trend_overlay.py integrity     # D1-D4 on fund prices -> data/t398_local/integrity.json (exit 2 on an unruled flag)
python scripts/t398_stacked_trend_overlay.py btop50-get --url <barclayhedge.com URL> --name <label>   # one logged GET, raw response kept; four at most
python scripts/t398_stacked_trend_overlay.py record-rulings # one time: writes the director's "accepted as-is" ruling per flag (amendment 3) -> integrity_rulings.json
python scripts/t398_stacked_trend_overlay.py screen        # one time: ONE yfinance fund-screen call on the category (S3) -> data/t398_local/screen/
python scripts/t398_stacked_trend_overlay.py fetch-s3      # one time: prices for the extra fund families the screen returned -> data/t398_local/inputs_s3/
python scripts/t398_stacked_trend_overlay.py gates         # E1-E4 + the reported validations -> data/t398_local/gates.json (exit 2 if NOT EVALUABLE)
python scripts/t398_stacked_trend_overlay.py smoke         # first 12 months of each window -> smoke.json (mechanics only; never quoted)
python scripts/t398_stacked_trend_overlay.py run --tag A   # the measurement -> data/t398_local/run_A/ (refuses without a passed gate)
python scripts/t398_stacked_trend_overlay.py run --tag B   # determinism twin
python scripts/t398_stacked_trend_overlay.py determinism   # prereg §18: compares run_A/ and run_B/ file for file -> determinism.json (exit 2 on a mismatch)
python scripts/t398_stacked_trend_overlay.py probes        # POST-HOC descriptions from review round 1 (since-start frame, by-year, leave-one-out, AQR by era, seed spread) -> probes.json; decide nothing
python scripts/t398_independent_recompute.py               # separate code recomputes the decision cell from the raw snapshot; exit 2 unless it matches run_A to 1e-9
python -m pytest tests/test_t398_stacked_trend_overlay.py -q   # Panel on a synthetic snapshot, simulator identities, integrity checks, refusals, bindings, determinism (synthetic)
```
Verdict: `docs/Audit/t398_stacked_trend_overlay_verdict_2026-11-14.md` (H1 NOT MET; the interval
straddles zero).

## T-415 (E-2) — survivorship and announcement-date census (added 2026-11-20)
A read-only, COUNTS-ONLY census for candidate E-2 (the earnings-announcement premium as a weekly
basket of PIT S&P 500 members). No return, price-level statistic or portfolio is computed: price
files are read for the dates of usable bars only, 8-Ks for dates, times and items only.
- Inputs (md5-pinned in the output): the PIT membership, the SPY calendar, `data/processed` and
  T-265 bars (dates), the T-137 8-K panel, the live SEC ticker map, the Form 345 SUBMISSION tables
  (symbol → CIK), the Wikipedia changes snapshot, the 2026-10-23 wanted-names and FirstRate tables.
- Two coverage modes: `any` (every free store) and `clean` (the B-6 ruling R1 rule: T-265 bars at
  any date, `data/processed` only on/after 2020-04-09). The declared ticker exclusions count as
  NOT covered.
- No network, no `.env`. Refuses to write under any data tree. A worktree without `data/` passes the
  main checkout's tree with `--data-root` (read-only).
- Fail-closed: a missing input or a failed positive control exits 2 with `[T415-census] HALT`.

```bash
python -m scripts.t415_e2_coverage_census --data-root /Users/jacksonmurphy/Dev/trading_machine-2/data --out <scratch>/t415_census.json   # ~25 s
python -m scripts.t415_e2_coverage_census --data-root /Users/jacksonmurphy/Dev/trading_machine-2/data --controls-only   # the seven positive controls only
python -m pytest tests/test_t415_e2_coverage_census.py -q   # synthetic: date rules, identity, modes, fail-closed paths

## T-409 — where the owner's real money sits: the after-tax household decision study (added 2026-11-20)
A standalone harness for the DRAFT prereg `docs/Sources/prereg_real_money_home_t409_DRAFT_2026-11-19.md`
(revision 5, the freeze candidate). The full run is authorised only after the director freezes it; until
then, run `--smoke` and the tests.
- Arms are ordinary manual choices at Schwab: keep the robo; leave the program without selling; VOO; a 2×
  ETF in the Roth. Nothing uses the trading machine, the paper fleet or a repo strategy.
- `fetch` writes ONLY into `--inputs`: French daily factors; FRED CPIAUCNS through the API (FRED_API_KEY from
  the environment or `--env-file`, never printed); a copy of the repo's Shiller CSV; JST R6 with `--jst`; a
  `manifest.json` of md5s. Re-fetched files will NOT match `INPUT_MD5`: use the frozen archive,
  `/Users/jacksonmurphy/Dev/_research_snapshots/t409_real_money_home_2026-11-20/inputs/`.
- `run` checks the flags first (the full run needs `--jst` and `--decision-row`; the row is checked against the
  rows this configuration computes), then the manifest and `INPUT_MD5`, then the FIVE positive controls, and
  HALTS on a failure:
  - T-399 bar and corrected static 2× on T-306 ($1 tolerance);
  - T-287 buy-hold and `schwab_like` as published ($1);
  - the study path: REF through `simulate` against an independent recurrence ($0.01).
- `--decision-row pair` (the rule for an owner with no stated view) reads the choice in both
  `param:h=+0.00` and `param:h=-0.02`; agreement is the choice, disagreement is K1 (flagged). A row name is the
  owner's override.
- `--progress` prints arm-path progress on stderr. The full run is 668,400 arm-paths: plan 55–100 minutes a run,
  twice. The output is `results.json` plus `results.md5` (deterministic, seed 409).
- `run` REFUSES an `--out` under any `data/` tree: the control root's, this checkout's, and the main tree's
  behind a worktree (literal and symlink-resolved).

```bash
python -m scripts.t409_real_money_home fetch --inputs <scratch>/t409/inputs \
    --shiller-csv <repo>/data/macro/shiller_ie_data.csv --env-file <repo>/.env --jst
python -m scripts.t409_real_money_home run --inputs <frozen-inputs-dir> --out <scratch>/t409/smoke \
    --control-root <repo> --smoke --jst --decision-row pair   # plumbing only: 10-year cohorts on 1985+, 16 paths
python -m scripts.t409_real_money_home run --inputs <frozen-inputs-dir> --out <scratch>/t409/run_A \
    --control-root <repo> --jst --decision-row pair --progress  # THE FULL RUN — only after the freeze; run twice, md5 must match
python -m pytest tests/test_t409_real_money_home.py -q   # T409_CONTROL_ROOT=<repo> adds the data-backed control test
```

## PM desk — the AI stock-picker on paper (added 2026-12-07, NOT deployed)

```bash
python -m scripts.run_pm_desk                          # DRY RUN (default): no model call, no spend
python -m scripts.run_pm_desk --call                   # make today's call and file it (spends money)
python -m scripts.run_pm_desk --call --mode weekly_review   # force the full review (default: auto)
python -m scripts.run_pm_desk --report                 # the record so far, against SPY and without its stops
python -m scripts.run_pm_desk --plan --equity 100000   # the orders the latest call implies — printed, NOT sent
python -m scripts.run_pm_desk --ask AAPL               # what every tool tells the model about one stock: no model, no spend
python -m pytest tests/test_pm_desk.py tests/test_pm_sources_t454.py -q   # its tests (offline: fake model, synthetic prices)
```

What it is: a frontier model (`tiers.pm` in `config/llm_settings.json`) that manages a
concentrated long-only stock book — 0–15 names from the S&P 500 plus liquid ETFs, cash allowed —
using read-only tools (price screen and statistics, SEC XBRL fundamentals, filings, news, rates,
its own record, and the four switched sources below). Code `intelligence/pm_desk/`; config
`config/pm_desk.json`; prompt `config/prompts/pm/pm_v2.md`; scorecard
`docs/Sources/prereg_pm_desk_scorecard_2026-12-07.md`.

No command here places an order. Account 1's daily run has a slot for the desk
(`paper_trader/pm_desk_step.py`, T-450), switched OFF by `enabled` in `config/pm_desk.json`;
see "The desk in the daily run" below. `--call` needs
`ANTHROPIC_API_KEY`, the paper data keys (prices), and the S&P 500 membership file
(`data/universe/sp500_membership_pit.parquet`; without it the run refuses rather than fall back
to the ETF list). It files `data/intel/pm_desk/calls/call_<as_of>.json` (one per date, never
overwritten — a second `--call` for the same date prints `skipped:already_filed` and spends
nothing), the raw reply under `data/intel/pm_desk/raw/`, and the spend on the desk's own ledger
`data/intel/pm_desk/spend.jsonl` (its own $30/month budget; the shared `llm.kill_switch` stops it
too). Read the `PM-DESK` lines: `status=ok` filed a call; `invalid:*` and `skipped:*` filed
nothing and say why; `rejections=` lists names the firewall dropped, with the reason.
Turning a filed call into paper orders is `paper_trader/pm_constructor.PMConstructor`, which
the daily run (`scripts/run_paper_cloud_day.py`) does not build — wiring it to an account is a
deploy and needs the owner's word.

```bash
python -m scripts.run_pm_desk --as-of 2026-11-25       # DRY RUN of an earlier session (news cut at that date)
```

Refusals added after the 2026-12-07 review, each printed on a `PM-DESK` line and returned with
exit code 1 for the `error:*` ones:
- `error:as_of_not_a_session` — `--as-of` is a future date, a weekend or a holiday.
- `error:backdated_call` — `--call` with an `--as-of` that is not the last completed session.
  A paid call is always for the last completed session; an earlier date can only be dry-run.
- `error:record_unbuildable` — a name a filed call holds has no prices, or the price panel
  starts after the first call. No call is made on a record that would be wrong.
- `skipped:attempts_exhausted(n)` — the date already has `limits.max_attempts_per_as_of` (2)
  paid attempts that filed nothing. Each attempt keeps its own raw reply
  (`pm_raw_<as_of>.json`, then `pm_raw_<as_of>.2.json`).
- `skipped:too_late_for_todays_close` — `--call` on a weekday after 12:30 New York time. The
  record buys at that day's close, so a later call could know it.
One call's own spend is bounded by `budget.max_cost_usd` in `config/pm_desk.json` ($6 a weekly
review, $2 a daily check): past it the model is told to answer with what it has, and past 1.5
times it nothing more is sent. That 1.5 times ($9, $3) is booked on the ledger before the call
and checked against the month; what was not spent is given back on a second line.

### The four switched sources and the book without stops (T-454)

Under `sources` in `config/pm_desk.json`, code `intelligence/pm_desk/pm_sources.py`:

| Switch | Shipped | Reads | Needs |
|---|---|---|---|
| `short_interest` | on | FINRA's twice-a-month file, `data/positioning/finra_short_interest.parquet` | the daily archive step (T-432) |
| `insider_trades` | on | the insiders' Form 4 filings at the SEC, 90 days back | the same SEC access as `filings` |
| `options` | off | Alpaca's free option quotes for two expiries | the paper keys, **and the owner's ruling on Alpaca's data terms (T-423)** |
| `analyst_estimates` | off | Alpha Vantage, 20 of its 25 free requests a day at most | a free key as `ALPHAVANTAGE_API_KEY`: `.env` on the laptop, a job secret in the cloud |

- **Settle the two that are off before `enabled` is turned on.** Switching a source after the first
  filed call is a change of tools: it starts a new cohort, and the one-year read starts again.
  The ruling on Alpaca's terms covers the desk's own prices too (about 530 names' closes a day).
- Off = the model is not offered it. On with nothing to read = named in `unavailable=`, to the model
  and in the daily report. A misspelt switch, or `"false"` in quotes, is `error:config`: no call.
- Before switching on, run `--ask` for two or three companies and for `BRK.B`, and compare each
  answer by hand with the filing or the file. None of the four has answered live yet.
- `--report` also prints, for each source, the weekly reviews it was used in (`— UNUSED`) and the
  calls in which it held data on a named stock (`NO DATA YET`); `NEW COHORT from <date>` where the
  model, prompt or sources changed; and the same calls replayed as if no stop had sold. The daily
  row keeps that value as `no_stops`; it decides nothing.

### The desk in the daily run (T-450, switched off)

The step prints one `13. PM-DESK` line and reports into the source register. Its files are its
own (`PM_DESK_STATE` in `paper_trader/cloud_state.py`): loaded and saved by the step, only when
the desk is on, so no other account and no trading verdict depends on them. The record is
`data/state/pm_desk_record.json`, one row a session; the census clock is `pm_desk_rolled`.
What a person does, all in `config/pm_desk.json` under `forward_run` (a deploy each time):
- `stops.drawdown_reviews` — add the date of the written review to end a pause. Written in late, it
  counts from the day the desk first sees it.
- `settled` — `{"XYZ": {"date": "2027-03-01", "price": 41.5}}` when a holding stops trading. Until
  then the step says `error:held_name_unpriced` every day and the desk stands still.
- `reads[].done` — the path of the write-up, which silences that read's daily reminder.
Other lines: `error:state_not_loaded` / `error:state_incomplete` (files missing or not fitting
together: look in S3 before anything else), `error:prices`, `error:split_suspected` (waits one day).
`error:run_died` as a row's call: that run was killed while the model was answering; the row's cost
is filled in by the next run. `data/intel/pm_desk/closes.json` holds the closes of every name the
desk ever called, for the day its price source drops one. Keep it: the record cannot be rebuilt
without it.


## Rule book — the PM desk's no-model control (added 2026-12-07, NOT deployed)

```bash
python -m scripts.run_rule_book                        # DRY RUN (default): print this month's 15 picks, file nothing
python -m scripts.run_rule_book --file                 # file the call if none is filed this calendar month
python -m scripts.run_rule_book --report               # the record so far, against SPY
python -m scripts.run_rule_book --plan --equity 100000 # the orders the call in force implies — printed, NOT sent
python -m scripts.run_rule_book --compare              # PM desk vs rule book vs SPY over the same window
python -m pytest tests/test_rule_book.py -q            # its tests (offline, synthetic prices)
```

What it is: the 15 S&P 500 stocks with the highest 12-1 price momentum, equal weight, re-ranked
once a calendar month, with no model and no spend. It exists so the PM desk's result can be read
against a simple fixed rule as well as against SPY. Code `intelligence/rule_book/`; config
`config/rule_book.json`; pre-registration `docs/Sources/prereg_rule_book_control_2026-12-07.md`.
It files `data/intel/rule_book/calls/call_<as_of>.json` in the desk's own call format, so the
desk's record and order builder read it unchanged. It needs the paper data keys (prices) and the
S&P 500 membership file; with fewer than 200 rankable names it files nothing
(`error:no_call`). No scheduled job runs it and no account trades it.

## T-453 — five published rule sets as one portfolio stacked on SPY (added 2026-12-22)

Standalone study; touches no engine. The 101 formulas are not in this repo (WorldQuant keeps the rights), so
`--alphas-dir` names a folder holding `alphas.py` and `_formulas.py` from `Carm1ne6/quant-strategies`.

```bash
python scripts/published_rules_basket_t453.py fetch    --out DIR                      # Yahoo daily prices -> DIR/prices.pkl
python scripts/published_rules_basket_t453.py run      --out DIR --alphas-dir DIR2    # the frozen test -> DIR/results.json
python scripts/published_rules_basket_t453.py followup --out DIR --alphas-dir DIR2    # exploratory F1/F2 -> DIR/followup.json
```

Verdict: `docs/Audit/published_rules_basket_t453_verdict_2026-12-22.md` (H1 NOT MET).
