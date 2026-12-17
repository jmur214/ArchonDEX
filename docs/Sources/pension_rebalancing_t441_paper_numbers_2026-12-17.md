---
task_id: T-441
title: Pension rebalancing pressure — the published numbers the pre-data power check needs (Harvey, Mazzoleni & Melone, NBER WP 33554; Kent Daniel's discussion; L&G's rebuttal)
date: 2026-12-17
type: SOURCE EXTRACT (numbers and quotes only; nothing computed from project data; no verdict)
status: INPUT for the laptop session's power check (docs/Coordination/t437_laptop_brief_2026-12-17.md §3). N_trials 0.
---

# T-441 inputs: what the paper and its critics actually report

Extracted on 2026-12-17 by an agent of the cloud session, from the documents below. Page numbers are the paper's printed pages, ±1. Anything marked **NOT FOUND** was looked for and is not reported; do not fill it with a guess.

## Sources

- **HMM:** Harvey, Mazzoleni & Melone, "The Unintended Consequences of Rebalancing", NBER WP 33554, revised January 2026.
  - https://www.nber.org/papers/w33554
  - PDF: https://www.nber.org/system/files/working_papers/w33554/w33554.pdf
- **Slides:** Harvey's LBS seminar deck. https://people.duke.edu/~charvey/Teaching/656_2026/Public_Presentations_656/Harvey_LBS_seminar.pdf
- **Daniel:** Kent Daniel's discussion (10 Sep 2025). https://kentdaniel.net/discuss/2025/HMM.pdf
- **L&G:** Legal & General's rebuttal (7 Oct 2025). https://am.landg.us.com/insights/insights-blog/a-rebuttal-of-rebalancing-downsides

All the paper's regressions are daily, with heteroskedasticity-robust standard errors.

## 0. Corrections to the T-437 review (§3 item 4 and claims C-14, C-15)

The laptop session should apply these to `docs/Sources/reel_ideas_review_t437_2026-12-17.md` and record them in its §2. They are written here because the cloud session adds only new files to this branch.

| Review said | What the sources say |
|---|---|
| "A theoretical front-running portfolio returned 9.9% a year" | 9.92% (vol 9.20%, Sharpe 1.08) is the **March 2025** version. The **January 2026** revision reports **10.20% a year, vol 9.17%, Sharpe 1.11, gross** (Table 6), 1997-09-10 → 2023-03-17. |
| "equities fall about 17 bps the next day" when stocks are overweight | The abstract's 17 bps is the **Calendar** (month-end) signal: 16.9 bps. The **Threshold** signal's is 15.9 bps. Both are **per one standard deviation of a continuous daily signal**, not per discrete event. |
| "bonds gain about 3–4 bps" | 10-year: 4.1 bps (Threshold) and 2.3 bps (Calendar), per 1 SD. |
| "the discussant (Kent Daniel) flagged that the rebalancing threshold δ was calibrated in-sample" | **Partly wrong.** Daniel's multiple-comparisons remark is about the **Calendar 5-day window**. An explicit critique of in-sample δ calibration was NOT FOUND in his discussion. The concern about δ is the paper's own footnote 10 (§6 below). |
| Coefficients −0.0157 (1961–1997, n.s.) and −0.3685*** (1997–2023); adj R² ≈ 0.024 daily | **Confirmed** (Table 4; Table 1 col 1). But the 0.0239 is the **multivariate** regression (both signals, momentum, Ret_t). Threshold without Calendar×week4 gives 0.0130 (Table 2A). |

## 1. The signals

- **Threshold.**
  - A simulated 60/40 portfolio of E-mini S&P 500 and 10-year T-note futures. The equity weight drifts with returns: w_{t+1} = w_t(1+R_SP) / (w_t(1+R_SP) + (1−w_t)(1+R_10Y)).
  - Signal = drifted equity weight − 60% at the day-t close. It resets to 60% when the deviation reaches δ (App. B, eq. B.1; slide 34 uses |deviation|).
  - The headline Threshold **averages over δ = 0% to 2.5% in 0.1% steps** (eq. 2). It is a **continuous daily regressor, not an event dummy**.
- **Calendar.** The same drift, reset on the last business day of each month (B.2). It enters as Calendar × week4 (the last 5 trading days of the month).
- **Both signals enter one regression** (eq. 4).

## 2. How often rebalancing happens

- §1.2: "When δ = 0, the 60/40 portfolio rebalances 252 times per year … When δ = 1.1%, rebalancing occurs about once per month, and at δ = 2.5% it happens about once per quarter."
- §1.3: "median rebalancing frequency of the Threshold signal is about 16 times per year, higher than the 12 times per year of the Calendar approach."
- Event totals per sample or subperiod: NOT FOUND.

## 3. Effect size

**Next day, per 1 SD fall in the signal** (§3.2 / Table 3; 1997-09-10 → 2023-03-17):

| | Threshold | Calendar |
|---|---|---|
| Equity | +15.9 bps | +16.9 bps |
| 10y bond | −4.1 bps | −2.3 bps |

- Equity minus bond: "about 20 bps (19.2 bps)" (§2.1.1).
- Standard errors on these bps figures: NOT FOUND.

**Regression coefficients:**

| Table | Dependent variable | Threshold | Calendar × week4 | N |
|---|---|---|---|---|
| 1, col 1 | futures | −0.4144*** (0.1148) | −0.3029*** (0.0808) | 6,226 |
| 3 | S&P | −0.3302*** (0.1062) | −0.2667*** (0.0758) | 6,223 |
| 3 | 10y | +0.0842*** (0.0269) | +0.0362*** (0.0128) | 6,223 |

**Table 4.** The dependent variable is the French equity total return minus the 10-year total return from GSW yields. Controls: Calendar, week4, Momentum, Ret_t.

| Sample | Threshold | Calendar × week4 | N | adj R² |
|---|---|---|---|---|
| 1961–2023 | −0.1809*** (0.0620) | −0.1536*** (0.0471) | 15,291 | 0.0053 |
| 1961–1997 | −0.0157 (0.0576) | −0.0284 (0.0596) | 8,870 | 0.0204 |
| 1997–2023 | −0.3685*** (0.1103) | −0.2569*** (0.0670) | 6,421 | 0.0170 |

- **Units are not stated.** The extracting agent infers decimal fractions on both sides. On that reading, a 1-percentage-point equity overweight implies about −37 bps next-day equity-minus-bond return. Treat this as an inference.
- Subperiod equity-only and bond-only results: NOT FOUND.
- **Multi-day (Fig. 4).** "trough in Day 4 and Day 2 for Threshold and Calendar … nearly reverting within 15 days". The effect is insignificant by Day 9 (Threshold) and Day 6 (Calendar).
- Tabulated multi-day bps: NOT FOUND.

## 4. Noise

- Standard deviation of the dependent variable and residual SD: NOT FOUND.
- **Nearest annualized figures** (Table 6A): S&P futures 20.05%; 10y 6.13%; the 60/40 portfolio about 12% (§5).
- **Signals** (Table C.1, annualized):

  | Signal | Mean | SD | AR1 |
  |---|---|---|---|
  | Threshold | 0.49 | 0.08 | 0.61 |
  | Calendar | 0.18 | 0.16 | 0.91 |

- **Correlations** (Table C.2): Threshold–Calendar 0.605; Threshold–Momentum 0.676.
- **R²** for Threshold alone: NOT FOUND.

## 5. The front-running strategy (§4, Table 6)

- **Return:** R_{t+1} = (R_SP − R_10y)_{t+1} · w_t.
- **Weight:** w averages two parts:
  - −Threshold / 1.5%;
  - sign(−Calendar) in the month's last week, and a lagged Calendar sign on the next month's first business day (the extraction garbled the lag's subscript), else zero.
- **This is a long-short equity-minus-bond position set daily, with weights not bounded to [0, 1].** It is not Roth-holdable as written. A Roth form can only tilt a long-only stock/bond book, which scales the effect down.
- **Results, gross:**
  - 10.20% a year, vol 9.17%, Sharpe 1.11, skew 5.23; alphas 9.43–9.64% (SE ≈ 1.75).
  - Excluding the GFC and March 2020, Sharpe is 0.90.
- **Net of costs:** "Sharpe ratio net of transaction costs remains close to 1". No net table is given.
- **Turnover:** NOT FOUND.

## 6. How δ and the Calendar window were chosen

- **δ.** Fig. 2 grids δ over 0–4% on the full sample and plots it against "the 1% critical value assuming a single test". The pre-stated hypothesis was that δ should "cluster around 2 percentage points".
- **Footnote 10:** "one might be concerned that our calibration exploits information from the full sample … re-estimated the signal using only the first half of the sample and found qualitatively similar results". It gives no numbers.
- **Table D.6:** δ 0–2%: −0.3938*** (0.1237); δ 0.1–2.5%: −0.3980*** (0.1104).
- **Calendar window:** chosen from a 1–10-day grid (Fig. 3; peak at 4 days).
- **Slide 35 vs the paper:** the slide says "δ = 0 to 2%", which conflicts with the paper's 0–2.5%.
- **Total number of specifications tried:** NOT FOUND.

## 7. Kent Daniel's discussion (10 Sep 2025)

- On the Calendar 5-day window: "Note that there is potentially a bias here as a result of multiple comparison, and the t-statistic should be corrected to account for this."
- "The authors argue that it isn't a 'reversal' strategy. I disagree".
- "The $16 Billion annual cost effectively assumes that all $20 Trillion rebalances in just about the worst way possible."
- "Without direct evidence on institutional investor trades, we can't even say whether this number is positive or negative."

## 8. L&G's rebuttal (7 Oct 2025)

- **Data:** Goldman Sachs month-end estimates of institutional equity rebalancing, normalised "by the total equity market turnover on those month-end dates".
- **Test:** compared against S&P 500 returns over the "three-day periods just prior and just following month-end".
- **Result:** "Observations from January 2020 through June 2025 reveal no such relationships."
- **Correlations, N, t-statistics:** NOT FOUND (scatter plots only).

## 9. Out of sample

- **Footnote 32:** "We have extended the sample through 2025 and find that the results become even stronger."
  - Slide 25 (1997–2025): Threshold −0.3808*** (0.1112); Calendar × week4 −0.2849*** (0.0779); N 6,839; adj R² 0.0220.
  - **This contains the original sample, so it is not a holdout.**
- A true holdout or post-publication test: NOT FOUND.

## 10. What matters for the power check

These are pointers for the laptop session, not a verdict.

- **The only honest evidence for a trade today is data after publication** (the first version is March 2025). Re-running 1997–2023 replicates the paper; it cannot license a trade, as T-408 §5.3 argued.
- **1961–1997 is null** on the same signal (−0.0157, t ≈ −0.3). Use it as a placebo.
- **The headline is a long-short strategy, Sharpe 1.11 gross.** Size the Roth form, an equity↔bond tilt inside a long-only book, before any power arithmetic. Then apply the McLean–Pontiff haircut and costs.
- **The number of δ and window choices tried is not reported.** Count the grids the paper shows (δ 0–4%, Calendar 1–10 days) towards its own multiplicity when judging its t-statistics.
