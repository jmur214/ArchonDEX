# T-447 — can the damped leverage rule or the 5 % bitcoin leg be opened as a bet? (2026-12-16)

Plan, frozen before the run: `docs/Sources/prereg_bet_candidates_t447_2026-12-16.md`
(sha256 `186e877e50bfb6073f3018585cac54123fe86bdde333e789a89594ec9262c15a`). Two runs gave identical files
(`results.json` md5 `bee4203794cc602456cb25a20c7233ec`); all 38 controls passed in both. Trials: 1 (idea A), 0 (idea B).

## Answer

**No. Neither idea may be opened as a bet.** Both trail a plain S&P 500 fund in the years when someone could have
traded them.

| idea | deciding number, % a year against 1× S&P 500 | rule | result |
|---|---|---|---|
| A. Damped leverage (T-298) | 1968–2026: **+1.32** [−1.58, +4.57] | ≥ 0 | pass |
| | the same, harsher borrowing cost: +1.27 [−2.09, +4.41] | ≥ 0 | pass |
| | 1993–2026, the SPY years: **−0.67** [−5.01, +3.93] | ≥ 0 | **fail** |
| B. Trend sleeve with 5 % bitcoin (T-272) | 2015–2025: **−2.96** [−11.39, +6.41] | ≥ 0 | **fail** |

Every number is a difference in log growth with the project's block-bootstrap 95 % interval.

Idea A is filed `not_proven`: its main estimate is positive and its interval includes zero. That is a label, not a
way in.

## What idea A shows

**The lead is old, and it needs a trade nobody makes here.**

| reading | % a year against 1× |
|---|---|
| 1927–2026 | +3.85 [+1.17, +6.42] |
| the same without 1929-09 to 1932-07 | +2.56 [+0.06, +5.21] |
| 1968 to 2000-08, before the years the rule was chosen on | +1.46 [−1.87, +5.55] |
| 2000-08 to 2026, the years the rule was chosen on | +1.14 [−4.76, +6.95] |
| 1993–2026 | −0.67 [−5.01, +3.93] |
| **1968–2026, filled one close later** | **−0.10** [−2.79, +3.13] |
| 1993–2026, filled one close later | −0.63 [−4.69, +3.92] |

- **One day of delay removes all of it.** Filled at the signal's own close the rule leads by 1.32; filled a close later it
  trails by 0.10. Old index closes carry stale prices, and a rule that trades at the close collects that. The plan showed
  beforehand that a rule with no skill passes the long window 59 % of the time on such prices.
- **The two intervals above zero (1927 on) rest on those same old closes.** They decide nothing under the plan and must
  not be quoted as evidence.
- **Taxes reverse it.** In a taxable account at working-year rates it ends 0.57 % a year behind; in a Roth, 1.34 % ahead.
- **Damping did not help over the long run.** The damped rule trails the undamped one by 1.53 % a year [−3.02, +0.11] from
  1968, and leads it by 0.53 [−1.38, +2.68] from 1993. T-298 chose damping on 2000–2026 alone.
- **It does not reliably shrink the worst fall.** It did in 1987 (−14.5 % against −33.1 %, August to December) and in 2008
  (−22.4 % against −55.2 %). But from July 1999 to March 2003 it was whipsawed into −54.6 %, as deep as the market's
  worst, and took until April 2011 to recover. T-298's window opens in August 2000, after the first year of that, and so
  reports −30.1 %. (These dates were read off the same series after the run; they decide nothing.)

## What idea B shows

The 5 % bitcoin leg adds +3.06 % a year [+1.53, +4.74] to the trend sleeve, as T-272 found. The sleeve itself trails the
S&P 500 by 6.03 % a year over the same years, so the pair still trails. The bitcoin gain comes from one period in which
bitcoin rose enormously. This run adds no evidence for it.

## A correction to T-312

T-312 reported this rule as level with the index from 1968 (−0.04 % a year). **It traded one day later than T-298's rule
says**: the signal was already lagged a day, and the harness lagged it again. From T-312's number to this one:

| step | % a year against 1×, 1968–2026 |
|---|---|
| T-312 as published | −0.04 |
| the extra day removed | +1.38 |
| fund fee counted once on each side of 1993 | +1.32 |
| both sides of a fund switch pay their cost | +1.32 |

T-312's conclusion stands: no interval on its main window excludes zero. Its point estimate does not describe the rule it
names. It is, in effect, the "filled one close later" reading.

## What follows

1. **No bet is opened.** The bet track has no candidate now.
2. **Plain 2× leverage is not put forward.** T-399 has it at +1.34 % a year [−2.83, +5.81] from 1968 with the harsher
   borrowing cost, with a worst fall of −88 %, beyond what the owner has said they accept. A year on paper would mostly
   show whether the market rose.
3. **Not tried, on purpose:** the undamped rule, other speeds, other start dates. Choosing one now, after seeing this
   table, would be picking a winner from the results.
4. Two defects go to the health file: T-312's extra day, and sixteen trend-sleeve scripts that charge a switch only a
   fraction of its cost (about 0.1 % a year in the sleeve's favour).
