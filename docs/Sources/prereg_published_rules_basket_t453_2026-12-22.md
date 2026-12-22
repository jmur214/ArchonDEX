---
task_id: T-453
title: Pre-registration — five published rule sets not run here before, judged as PARTS OF ONE PORTFOLIO stacked on SPY
date: 2026-12-22
branch: claude/awesome-pascal-1ra6tp
status: FROZEN before any price was fetched (one 5-day SPY connectivity probe excepted)
---

# T-453 — do several weak, unrelated published strategies help the WHOLE portfolio when added together?

**Why.** The user asked for the untested ideas in the `Carm1ne6/quant-strategies` repo to be tried, and for the
system to be judged as a whole instead of one signal at a time. T-410 §3.3 says which combinations can still add
value: independent sources stacked on the core, not blended signals. This runs that form once.

**Not a repeat.** T-398 stacked trend alone (fund returns). T-017 screened 12 hand-picked pairs, not the Gatev
formation rule. The Turtle rules, risk parity, the 101 formulaic alphas and the sector-residual s-score have no
run in the ledger.

## Sleeves (published rules, no tuning; each returns an EXCESS return over T-bills)

| Id | Rule | Markets |
|---|---|---|
| S1 | Turtle systems 1 and 2, half each (20/10 and 55/20 breakouts, 1 % risk per N, 2N stop, adds each ½N to 4 units, unit caps 4/6/12, 2× gross cap) | 15 ETFs, long and short |
| S2 | All Weather: inverse vol inside four growth/inflation boxes, equal risk across boxes, 252-day covariance, monthly | SPY DBC LQD EMB IEF TLT TIP (EMB before launch = PREMX) |
| S3 | 101 Formulaic Alphas: equal-weight average of the daily cross-sectional ranks of every formula computable without market cap or industry codes (vwap = (H+L+C)/3); long/short by rank, dollar neutral, gross 1 | `config/universe.json` stocks |
| S4 | Avellaneda–Lee s-score: 60-day regression on the sector ETF, enter ±1.25, exit −0.50 / +0.75, ETF-hedged | same stocks |
| S5 | Gatev pairs: 12-month formation, 20 closest pairs, 6-month trading, open at 2 sd, close at crossing | same stocks |

- **Timing.** S2–S5: signal from the close of day d, traded at the OPEN of d+1. S1: stop orders at the breakout
  price, or the open if it gapped through.
- **Cost.** 5 bp per side on all turnover; 0.30 %/yr on shorts; T-bill + 0.50 %/yr on net long notional.
  0 bp and 2 bp are reported beside it.
- **Risk.** Each sleeve is scaled monthly to 10 % volatility from its own trailing 252 days (63 minimum), lagged,
  scale capped at 4×. **Basket = the plain average of the five.**
- **Window.** 2008-01-02 to 2026-12-21; halves split at 2017-01-01.

## Decision

**H1:** SPY + 1 × basket (stacked, nothing sold) beats SPY on annual log growth with a 95 % moving-block bootstrap
(63-day blocks, 5,000 draws) `ci_low > 0`. Otherwise H1 is NOT MET.

- A sleeve or basket with a negative point estimate is filed `refuted`; positive with an interval through zero is
  `not_proven` (`[NN-BET-TRACK]`). `ci_low > 0` is still not "proven": that needs t ≥ 2.96.
- Also reported, deciding nothing: each sleeve alone and stacked, correlations, SPY's 12 worst months, halves, the
  displacing form (80 % SPY + 20 % T-bills-plus-basket at 10 % volatility).

**Known biases, before the result.** The stock list is today's large caps, so S3–S5 are flattered: a fail stands, a
pass is an upper bound. The start is just before the 2008 crash, which flatters S1 and S2. Shorts and stacking need
a margin account; a Roth cannot hold this. Before tax.

**My guess, written now:** H1 not met (about 85 %); S3–S5 lose after 5 bp costs; S2 is the best sleeve.

**Trials: 6** (five sleeves, one basket). **Halts:** a missing ETF, fewer than 80 stocks, or a sleeve whose signals
change when later data is removed.

## Amendment 1 (after the fetch, before any sleeve was computed)

- **Dropped for broken histories:** MARA and RIOT (shell companies with junk quotes before 2017: MARA alternates −49 %
  and +96 % days in 2012) and DHR (a false +61 % day at the 2016-07-05 Fortive spin-off). Found by listing every
  one-day move above 40 %; the other names on that list are real events or real volatility and stay.
- **Not served by the source:** FI, MMC, SQ. Stocks left: 104 or so, above the 80 minimum; the run prints the count.

## Follow-up F (written AFTER the first run, so exploratory by construction; +2 trials, 8 in all)

The first run read: H1 not met at 5 bp; before costs the 101-alphas sleeve and the basket are clearly positive, and the
alphas trade their whole book about every 2–3 days. One question follows: **does the same signal survive when it is
traded slower?** Fixed before running, one setting each, no search:

- **F1:** S3 with target weights = the plain average of its last 5 daily targets (the 101 paper gives holding periods
  of 0.6 to 6.4 days). Everything else as S3.
- **F2, the form a Roth or the current paper accounts could hold:** long only, equal weight in the top fifth of the
  5-day average composite, against an equal-weight hold of the same stock list, both with next-open trades.
- Read at 5, 2 and 0 bp, by half and by year. **Nothing here can pass a gate:** the data has been seen and the stock
  list is survivor-biased. A positive reading at 2 bp or more earns at most a labelled paper BET proposal.
