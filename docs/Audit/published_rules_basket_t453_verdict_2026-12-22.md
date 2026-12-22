---
task_id: T-453
title: Verdict — five published rule sets as one portfolio stacked on SPY, and the 101-alphas signal traded slower
date: 2026-12-22
prereg: docs/Sources/prereg_published_rules_basket_t453_2026-12-22.md
outcome: H1 NOT MET. The basket costs 1.5 %/yr at 5 bp a side. Before costs it looks strong, but the only strong part, the 101-alphas signal, has earned about nothing since 2021 even before costs.
---

# T-453 — do several weak published strategies help the whole portfolio when added together?

**No.** Stacked on SPY from 2008 to 2026-12-21, the five-strategy basket changed annual log growth by **−1.47 %**
[−3.78, +0.65] (95 % block bootstrap, 63-day blocks) at 5 bp a side. H1 needed the low end above zero. The drawdown did
not improve either (−51.6 % against SPY's −51.9 %).

| Sleeve, scaled to about 10 % volatility | Excess %/yr at 5 bp | At 2 bp | At 0 bp | Sharpe at 5 bp | Correlation with SPY | Filed |
|---|---|---|---|---|---|---|
| S1 Turtle | +1.55 [−3.32, +5.84] | +2.40 | +3.31 | 0.19 [−0.24, 0.52] | −0.25 | not_proven |
| S2 All Weather | +1.80 [−4.11, +7.10] | +1.82 | +1.83 | 0.22 [−0.27, 0.73] | 0.32 | not_proven |
| S3 101 alphas (86 of 101 computable) | −9.64 [−14.64, −4.87] | +3.27 | +11.89 | −0.83 [−1.34, −0.38] | 0.20 | refuted |
| S4 stat arb | −1.79 [−4.96, +1.70] | +1.59 | +3.84 | −0.19 [−0.62, 0.25] | 0.19 | refuted |
| S5 pairs | −0.34 [−5.09, +4.13] | +0.32 | +0.76 | 0.02 [−0.43, 0.44] | 0.15 | refuted |
| **Basket stacked on SPY** | **−1.47 [−3.78, +0.65]** | +2.09 [−0.18, +4.20] | +4.54 [+2.25, +6.66] | — | — | **refuted** |

- **Selling SPY to make room is worse:** 80 % SPY + 20 % basket trails SPY by 2.35 %/yr [−4.11, −0.82].
- **The two halves:** +0.44 %/yr in 2008–2016, −3.20 in 2017–2026. Turtle and All Weather earned about nothing after 2016
  (−1.1 and 0.0 %/yr).
- **Bad months:** in SPY's 12 worst months (−10.3 % on average) Turtle made +1.7 % and All Weather lost 6.0 %.

## Follow-up (exploratory: written after the first run was read)

The 101-alphas signal traded through a 5-day average target. It turns over about 59 times a year instead of 212.

| Average per calendar year | 2008–2015 | 2016–2020 | 2021–2026 |
|---|---|---|---|
| F1 long/short, 2 bp | +12.7 % | +14.6 % | **−1.8 %** |
| F1 long/short, 0 bp | +16.3 % | +18.3 % | **+0.3 %** |
| F2 long-only top fifth minus equal weight, 2 bp | +8.6 % | +10.5 % | **−0.2 %** |

Over the whole window F1 at 2 bp reads +8.61 %/yr [+3.90, +13.10], Sharpe 0.84 [0.43, 1.22]. **Do not quote that
number alone.** All of it was earned before 2021. The stock list is also today's winners: simply holding that list
equally weighted "beat" SPY by 5.6 %/yr, which is the size of the bias in the data, not a strategy. Both forms are filed
`not_proven`; no bet is proposed.

## What it means for the system

1. The combination form T-410 §3.3 left open (independent sources stacked on the core) fails here because the sources are
   empty after costs, not because stacking is wrong. Correlations between sleeves were low (−0.19 to 0.38).
2. Trading cost decides fast signals. The basket's sign flips between 5 and 2 bp. Any future fast idea should state its
   break-even cost first.
3. A six-year flat stretch after a strong record is what a crowded public signal looks like. The formulas were published
   at the turn of 2015–2016.

## Checks

- **Random prices, no costs:** Turtle (24 seeds, realistic intraday paths, no drift) Sharpe −0.06, t −1.5; pairs (16
  seeds) +0.04, t 0.8; stat arb (16 seeds) +0.11, t 1.9.
- **No look-ahead:** S2–S5 signals are unchanged when the last 400 sessions are removed (the run halts otherwise).
- **Repeatable:** two runs, same results md5 `5c9de6892f9bf2c7b878e88ec68c1c94`; follow-up md5
  `4bb8cc53a60d817fe70fbda097fae5ba` (one run).
- **Not done:** no independent review; no list that includes failed companies (none is free); before tax; the start of
  2008 flatters S1 and S2. S3–S5 failing is conservative, since the bias helps them.

**Trials: 8** (five sleeves, one basket, two follow-ups). Prices: Yahoo, fetched 2026-12-22, not committed.
