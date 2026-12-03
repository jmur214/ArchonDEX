# What are we missing — owner-commissioned audit (2026-12-03)

**Provenance.** The owner asked on 2026-12-03 why the machine cannot beat the S&P 500 when human traders (and the owner, last year) can, and asked for (a) what is wrong, overstated, ruled out too quickly or gated too strictly, (b) what is untested, (c) what to add, (d) anything else. Read-only audit: nothing was run (the `data/` tree is not in the cloud checkout) and no code or config was changed. Five independent reviewers each took one slice (gates, kill record, coverage, portfolio construction, AI track); the session author did the power arithmetic and spot-checked the load-bearing code claims. Point-in-time per `[NN-AUDITS-NOT-CURRENT]`; current truth is `docs/State/CURRENT_STATE.md`.

**Evidence grades used below.** *Checked* = the session author read the code or config line. *Record* = a reviewer quoted it from a repo document; not recomputed. *Estimate* = reasoning, no measurement.

## 1. The one-paragraph answer

The machine is not failing to beat the S&P; it is not attempting to. What trades today is three ETFs on a trend rule, a halted VOO/MTUM book, and an AI restricted to SPY/AGG/GLD. None of engines A–F places an order (`docs/Audit/trade_desk_gap_analysis_t411_2026-11-20.md`). The stock-selection machine has no valid verdict in either direction, and the acceptance gate in front of every idea passes a genuinely real, realistically sized edge about as often as it passes noise. The record therefore says "nothing has been certified", which the documents shorten to "nothing works".

## 2. Findings, in order of weight

### F1. The gate cannot say yes (checked: arithmetic; record: application)

The bar is t ≥ 2.96 (the expected best of N_eff ≈ 372 null trials), applied to the difference in log wealth versus 1× SPY. Probability that a strategy with a TRUE edge clears it:

| True information ratio vs SPY | 10 yr | 26 yr | 64 yr | Years for 50 % power |
|---|---|---|---|---|
| 0.2 | 1.0 % | 2.6 % | 8.7 % | 219 |
| 0.3 | 2.2 % | 7.6 % | 28.8 % | 97 |
| 0.5 | 8.4 % | 34.1 % | 85.1 % | 35 |
| 1.0 | 58.0 % | 98.4 % | 100 % | 9 |

With the plain 95 % rule (`ci_low > 0`) the 26-year figures are 17 %, 33 %, 72 % and 100 %. An information ratio of 0.5 is an excellent professional. The owner's own one-year outperformance would have t ≈ 0.5–1 and be filed as refuted.

How it is applied (record):
- One global pool: the 2.96 critical value is used for every new pre-registered test, including single tests of published effects and unrelated venues (Kalshi markets, an AI forecast scorecard). Best-of-N is the right threshold for the winner of a search, not for one pre-specified hypothesis.
- A one-way ratchet: every run adds to N; nothing removes; `docs/State/conditional_shelf.md` states "Gates never loosen".
- No route for priors or decision-theoretic adoption inside the gate; an informal "class-(2) belief" route appeared in November but is not codified.
- Passes are discounted and fails stand: the 5 % BTC leg cleared both paired CIs and stayed "exploratory"; damped offense (T-298) passed both gates, its forward book was never fed and was retired (T-425); B-5 arm (iv) (+5.11 %/yr [+3.25, +6.95]) was "refute-only by design".
- About ten families with a positive point estimate are filed as "refuted" (B-9 60/20/20 +0.279 Δ log wealth, ci_low −0.241; static 2× +1.66 %/yr [−2.76, +5.83]; small-value wins 100 % of 40-year windows, CI [−0.066, +0.735]; T-259; T-271; T-379 CEF alpha t 2.97; others). "Not proven" and "refuted" are different findings.
- Since the 2026-11-14 audit named this, the response was to stop running tests rather than change the rule: T-395, T-407, T-408, T-413, T-414, T-420, T-421, T-424 and B-8 were closed unrun on pass-probability arithmetic.
- Goal drift: `docs/State/GOAL.md` sets "beat the robo after tax"; tests since September gate on CI-significance against 1× SPY, a stricter bar than the owner set. Discovery gates are on Sharpe contribution and DSR, not wealth.

Disconfirming: the gate does detect large effects (overnight α t 5.69) and it caught real bugs and overfits (T-314, T-312's single-episode 1929 result). Roughly a third of kills are fair, true nulls.

### F2. The stock-picking book was never a fair attempt, and has no honest number (checked: config; record: measurements)

- Universe: a hand-typed 109-ticker list containing COIN, PLTR and other hindsight picks (`config/backtest_settings.json`, `use_historical_universe: false`). This flatters the backtest; the point-in-time alternative is itself survivor-skewed (501 of 1,202 tickers have no cached file).
- Under-invested: average gross 0.52× on the anchor; Engine E caps exposure at `max(0.3, 1 − 0.7·risk_score)` (`engines/engine_e_regime/advisory.py:179`); idle cash earns 0 %.
- `max_positions: 10`, every entry bracketed by a 1.8×ATR stop and a 2.5×ATR take-profit (`config/risk_settings.prod.json`). A fixed take-profit truncates winners by construction; no ablation of the risk layer exists.
- Combination: a weighted mean of 25 edges, shrunk ×0.65, long on anything ≥ 0.01; no ranking, no concentration (`engines/engine_a_alpha/signal_processor.py:695-698`). The largest static weight (2.5) is on `atr_breakout_v1`, documented at global Sharpe −0.04 (no CI recorded). The project measured the dilution: the bottom three edges took 83 % of fills.
- RR-1: every controller verdict ran with sizing equity up to 2.5× true equity; 29 + 4 verdicts were demoted to UNTESTED; 8 cells were re-run and none restored a verdict. The re-run was deprioritised because of F1, not because of the ideas.
- Disconfirming, and important: B-1/T-365 stripped the machinery and tested 13 raw signals as decile sorts; 0 of 13 cleared. The price-signal vocabulary on large caps probably has no selection skill. Fixing structure will not create alpha; it only removes the handicaps that would hide any.

### F3. The AI track is not a test of AI (checked: model, caps, news slice; record: the rest)

- Daily model is `claude-haiku-4-5` at 1,500 output tokens, no reasoning budget, no web search (`config/llm_settings.json`).
- The constrained analyst is given no prices, no macro beyond a rate row, no filings and no calendar; it answers three fixed index questions a day and may tilt SPY/AGG/GLD by at most 20 % each (`paper_trader/sleeve_constructor.py:39`).
- Plain bug (checked in code): `_news_section` sorts the whole news panel ascending and keeps the first 24 matches (`intelligence/analyst/context_builder.py:96-97`), while `load_panel(as_of=…)` loads every month since inception (`intelligence/news_panel.py:146-162`). The analyst's ticker news is the oldest 24 items on file, not the latest. The tape section uses `tail` and is correct. Not confirmed against a live bundle.
- Input reliability (record): by the project's own cohort stamp the first run with all reads fresh was 2026-12-03; the 335 scored predictions (skill −0.093, no bound) all predate it.
- Spend is $1.7–2.6 a month against a $30 cap.
- `[NN-AI-GATE]` bars integration until the non-AI system beats the robo; with F1 that precondition is close to unreachable, and the analyst's own forward bound is about two years out.
- Disconfirming: the agentic arm with tools did no better, and Lazy Prices (text) was refuted in both arms. None of that tested a strong model with a trader's inputs choosing stocks.

### F4. Coverage: the cheap, fast-evidence class is nearly empty (record)

Never run or only run in a non-tradable form: RSI-2/IBS dip-buying on index ETFs; a large-cap PEAD event study (2,698 cached events, edge implemented, never judged); a long-only overnight hold with measured costs (T-157's verdict flips at 0.5 bp/side, and the fleet's own fills measure that cost); short interest as a negative screen; long-only low-volatility (killed on factor alpha; long-only decile Sharpe 0.92 [0.56, 1.34] vs SPY 0.60 [0.17, 1.06] on a survivor-biased panel); concentrated momentum with a trend filter; a small/micro-cap composite on the T-265 panel; long-only sector and dual momentum (rejected on literature without a run); a broad-universe LLM portfolio manager; index additions; 13F cloning; options in any form. Categories were routinely closed after one narrow form ("structured-event lane closes as a class", "intraday closed" after one probe).

`CURRENT_STATE.md` says "price each constraint rather than assume it"; long-only, the universe and the AI gate have never been priced.

### F5. Effort has moved from finding to recording (checked: counts)

779 markdown files, about 1.5 million words; 275k lines of Python outside `Archive/`. Of the 156 commits in this (shallow) checkout, covering November and early December, one is a research commit; the rest are documents, merges and repairs to plumbing whose output reaches three ETFs. The measurement discipline is real and worth keeping; it has become the product.

### F6. Smaller defects worth a ticket (record unless noted)

- `risk_settings.prod.json` keys `max_position_value`, `position_sizing`, `atr_lookback`, `slippage_bps` are silently ignored; `vol_target_enabled` is inert in mean-variance mode.
- No exit is sent when all edges abstain; held names are never re-sized.
- Stale price files cut winners (NVDA ends 2024-05-10).
- Book cash earns 0 % while the robo proxy's cash is credited the bill rate.
- News is fetched once at about 09:50 ET; later articles appear never to be collected (inferred).
- Ledger rows for T-174, T-122, T-129, T-144, T-145 still read "refuted" after RR-1 demoted them; T-129/T-144/T-145 may have been demoted wrongly (their scripts do not import the controller).
- `docs/State/GOAL.md` and `docs/State/performance_digest.md` (last generated 2026-09-16) are stale.

## 3. Proposals (all propose-first; none actioned)

1. **Two tracks instead of one gate.** Keep the strict gate for anything called "proven alpha". Add a "bet" track: an idea with a rationale, a non-negative point estimate and a pre-stated loss budget may run at small size, forward, judged by expected log wealth under the owner's stated beliefs. Count N within a family, not across the project. File "not proven" separately from "refuted". This is a referee change and the owner's to rule.
2. **Trade one honest stock book on the idle paper account.** Point-in-time universe, fully invested, rank-and-hold 15–25 names or an index core plus an active sleeve, monthly, no fixed take-profit. Its purpose is a forward per-trade record, not a backtest verdict.
3. **A fair AI test.** A frontier model with reasoning, current multi-timeframe prices, fundamentals, filings, an earnings calendar and its own past outcomes; a broad liquid universe; 5–15 positions with a thesis and falsifier each; cash allowed; benchmarked to SPY. Fix the news slice first. Forward-only on a paper account, which `[NN-AI-GATE]` already permits as exploration.
4. **Run the per-event shortlist in F4**, where evidence accrues per trade rather than per decade, and re-run vol-target once on the fixed controller.
5. **Decide risk appetite explicitly.** The levers with positive point estimates in the record (modest leverage, the BTC leg, damped offense, the momentum satellite) are bets, not proofs. Taking or declining them is a belief decision either way.
6. **Cap process.** One state file, one ledger; stop new instrumentation of the three-ETF fleet.

## 4. What this audit does not show

No backtest was run. Every measured number is quoted from a repo document. The expected size of any free-data, long-only, daily-bar edge remains small (the project's own prior is 0–2 %/yr); removing the gate reveals nothing by itself. The realistic sources of outperformance are deliberate risk, small per-event niches, an honestly tested AI, and not leaking to cost, tax and idle cash.
