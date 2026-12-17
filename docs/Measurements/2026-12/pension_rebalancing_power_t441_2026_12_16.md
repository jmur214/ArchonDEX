# T-441 — pension rebalancing pressure: could a Roth version ever be shown to work? (2026-12-16)

Arithmetic on the paper's published numbers. No project data was read for any return, N_trials 0.
Source numbers: `docs/Sources/pension_rebalancing_t441_paper_numbers_2026-12-17.md`.

## Answer

**No. Closed on power, not run.** After the usual decay of published effects, a Roth-legal version would need about
**130 years** of new data to pass this project's bar. Even at the paper's full, undecayed strength it would need 24.

## What is being tested

Harvey, Mazzoleni & Melone (NBER WP 33554) report that when stocks are overweight in balanced funds, US stocks fall
about 17 bps the next day (per one standard deviation of the signal) and bonds rise about 3. Their strategy earned 10.20 %
a year at 9.17 % volatility, Sharpe 1.11, 1997–2023, before costs.

## The arithmetic

Bar: z = 2.96 with 80 % power, so years needed = (3.80 / IR)².

| Version | Information ratio | years of new data | chance of passing after 10 years |
|---|---|---|---|
| As published: long-short, gross | 1.11 | 12 | 71 % |
| **Roth form: one side only** | 0.78 | 24 | 32 % |
| Roth form, less 26 % (out-of-sample decay) | 0.58 | 43 | 13 % |
| **Roth form, less 58 % (post-publication decay)** | **0.33** | **133** | **3 %** |

- **Why one side.** An all-stock Roth can move from stocks to bonds when funds must sell stocks. It cannot go above
  100 % stocks when they must buy. Half the positions gives 1.11 / √2.
- **Why new data.** The first version of the paper is from March 2025, so about 1.8 years exist. Re-running 1997–2023
  repeats the paper's own sample and can license nothing (the T-408 rule). Even if all 29 years counted, the decayed
  Roth form would pass 12 % of the time.
- **Costs are left out,** which favours the idea.

**The reel's version (#114, quarter-end only)** has four events a year. At twice the paper's typical effect (34 bps
against 126 bps of daily noise) it needs 50 years undecayed and 286 decayed. Window dressing at quarter end is the same
four events and closes with it.

## Against it as well

- 1961–1997 is empty on the same signal: −0.0157 (SE 0.0576), t = −0.27.
- The discussant, Kent Daniel, says the t-statistic should be corrected for multiple comparisons. The note sits under the
  month-end signal's five-day window.
- The paper's extension to 2025 contains the original sample, so it is not a holdout. L&G found no month-end relation
  from January 2020 to June 2025.
- Results lean on crises: skew 5.23, and 16–18 % a year in high-friction periods against about 4–5 % otherwise.

## A neighbour, closed in the same line

**Copying a concentrated manager's 13F (reels #21, #32, #161).** Free SEC data covers 53 quarters (13.25 years). A pass
needs an information ratio of 0.81 to be a coin flip, 1.04 for 80 % power. T-145 tested *crowding* in 13F data, not copying, so
this was untested; it is not worth a trial at that bar.

## What was checked, and what was not

- Checked on 2026-12-16 against the authors' public EDHEC slides: 10.20 / 9.17 / 1.11 / 5.23, and all the Table 4
  coefficients, standard errors and sample sizes. Daniel's note was read in his slides.
- NBER's site refused an automated read, so figures found only in the paper (footnote 10, the 16-rebalances-a-year median)
  rest on the cloud session's extract. None of them enters the arithmetic.

## What would reopen it

A vehicle that can hold both sides inside the Roth, or evidence from data after March 2025 several times stronger
than the paper's own.
