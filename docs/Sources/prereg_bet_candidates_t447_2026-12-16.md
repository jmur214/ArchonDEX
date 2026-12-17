---
task_id: T-447
title: Pre-registration — may the damped offense (T-298) or the 5 % bitcoin leg (T-272) be opened as a labelled paper BET?
date: 2026-12-16
status: FROZEN 2026-12-16 by the director, before any new real-data result was computed. Not edited after this; results go to a separate document.
code: scripts/t447_bet_candidates.py, tests/test_t447_bet_candidates.py
---

# T-447 — two bet candidates, one re-measurement

`[NN-BET-TRACK]` asks for a point estimate that is not negative on the honest substrate, quoted with its interval.
This plan fixes how that number is measured, once, and what follows from it. It proves nothing about either idea.

## 1. What is already known — this is not a blind test

**Idea A was already measured on the current substrate.** The request says T-298 was measured on 2000–2026 only and that
T-312 re-verified its *undamped parent*. T-312 ran the *damped* arm itself (`gated_t298` in
`scripts/offense_campaign_t312_t315.py`). Its published results against 1× buy-and-hold:

| window | damped arm | 1× | gap in log growth, %/yr (T-399 R.2) |
|---|---|---|---|
| 1968–2026, T-312's primary | $3,294,909 | $3,363,893 | **−0.04** [−2.94, +3.22] |
| 1962–2026 | $7,988,176 | $5,647,734 | +0.53 [−2.14, +3.78] |
| 1926–2026 | $1,960.9M | $145.8M | +2.61 [+0.01, +5.41]; T-312 traced this to 1929–32 alone |

By era T-312 printed 12.81 % against 9.97 % for 1962–1989, and 9.45 % against 10.64 % for 1990–2026.

**But T-312 did not run T-298's rule. It traded one day later.** `ensemble_pos()` (T-311) already returns yesterday's
signal, and `gated_t298()` shifts it again. T-298's frozen rule earns today's return on yesterday's close; T-312
earned it on the close before that. Proof: this study's engine reproduces T-298's own code at a lag of one bar and
T-312's own code at a lag of two, each to 1e-17 a day, and T-312's dollars come out only at two (§8). T-399 reused the
function, so its gated rows carry the same lag.

Three consequences.

1. The frozen T-298 rule has never been measured before 2000 (its own run covers 2000-08-30 on). That is the one
   unknown here.
2. "Fill one day later" is known: −0.04 %/yr on the primary window, before the fee correction in §3, which can only
   lower it.
3. T-312's freeze promised the comparison with the undamped parent. Its results never printed one.

**Idea B's inputs did not change.** T-272's three base-sleeve price files and today's substrate are the same series on its
window: the largest daily difference is 4e-16 for equity, bond and gold. Only the cash leg differs (the one-month bill
averages 2.06 %/yr there, the three-month bill T-272 used 2.11 %/yr).

## 2. The two ideas, as frozen by their own studies

- **A, the damped offense.** Target exposure = 2 × the share of three averages (42, 105, 210 days) the close is
  above: 0, ⅔, 4/3 or 2. Cut at once when the target falls; add only when the target is more than ⅔ above what is held.
  Below 1× the rest is cash; above 1× a mix of a 1× and a 2× fund. Nothing is tuned here.
- **B, the 5 % bitcoin leg.** 95 % of the stock/bond/gold trend sleeve plus 5 % in bitcoin under the same three
  averages, long or flat.

## 3. Frozen conventions

| item | value |
|---|---|
| Primary quantity, both ideas | (ln wealth of the arm − ln wealth of 1× S&P 500 buy-and-hold, total return) ÷ years, net of costs |
| **Primary window, A** | **1968-01-02 → 2026-04-17**, T-312's frozen primary. The other windows' results are already known for the two-bar lag, so picking one now would be picking a result |
| Reported windows, A | 1962–2026; 1927–2026 (from the first bar with all three averages); 1933–2026; 1968–2000-08-29 (before the rule was chosen); 2000-08-30 → 2026 (where it was chosen); 1993-02-01 → 2026 (the SPY era) |
| Window, B | 2015-04-28 → 2025-12-31, the only one there is |
| Data | T-306 `equity_tr_daily.csv` and `cash_daily.csv`, md5-pinned. Before 1993-02-01 this is the Fama-French broad market, not the S&P 500 |
| Lag | one bar (T-298's rule): the return of day t is earned on the close of day t−1 |
| **Fund fee** | taken once on each side of the splice. Before 1993-02-01 the index is gross: the 1× fund earns it less 9 bp/yr, and the 2× fund levers it as it is. After, SPY's price is net: the 1× fund earns it as it is, and the 2× fund levers it plus 9 bp/yr |
| **The bar** | is the arm's own 1× fund, the same series, so the two cannot be charged differently |
| 2× fund | 2 × the gross index − (cash + 60 bp/yr) − 89 bp/yr (T-312) |
| Trading cost | 0.51 bp per dollar in the 1× fund and 2.2 bp in the 2× fund, on both sides of a switch. An audit halts the run if a cost falls on a day without a trade (T-315's defect) or if the total differs from the trades made |
| Interval | `MetricsEngine.bootstrap_distribution` on the daily difference in log growth: moving blocks, 1,000 draws, seed 0, 95 %. Quoted block: the engine's automatic length, n^(1/3), 24 bars here. Also reported: 21 (T-312's), 63 and 252 bars |
| Exposure history | computed once from 1926, then cut into windows |

The published fee convention overstates the arm in every state: by 2 × 9 bp on the share in the 2× fund before the
splice, and by 9 bp on the share *not* in the 1× fund after it. So the correction can only lower the arm, by at most
0.18 %/yr before and 0.09 %/yr after.

## 4. Eligibility, Idea A

Applied by `eligibility_a()`. Zero counts as not negative. Intervals are quoted and never decide.

- **E1.** The primary quantity is ≥ 0 on the primary window.
- **E2.** It stays ≥ 0 when the borrowed half pays B-5's financing (three-month bill, then SOFR, on calendar days),
  1968 → 2025-12-31. T-399 found the substrate's cash leg about 0.29 %/yr too cheap for 2× leverage. A sign that flips on
  that is "not established", T-399's words for its 1.25× arm.
- **E3.** It is ≥ 0 in the SPY era, 1993-02-01 → 2026-04-17.

**Why E3.** A broad index before the 1990s carries stale closes, so one day's move leaks into the next. A rule
that trades at the signal's own close collects that leak; an investor could not. On made-up markets with no trend at all
(300 histories of 58 years):

| | average gap, %/yr | E1 passes | E1 and E3 pass |
|---|---|---|---|
| no day-to-day correlation | −1.40 | 20 % | 13 % |
| correlation 0.2 before 1993, none after | +0.40 | **59 %** | 20 % |

E1 alone would pass an idea with nothing in it more often than not. Only the SPY era has closes someone could trade.

| outcome | class | what may follow |
|---|---|---|
| any of E1–E3 negative | **INELIGIBLE** | no bet. No other window, block, cost or start date can rescue it |
| all three pass, one-day-later fill negative | **ELIGIBLE ONLY IF FILLED AT THE CLOSE** | a bet only if its paper account trades at the signal's own close. The fleet today fills at 09:45–09:50 ET the next morning, so this means new plumbing first |
| all three pass, one-day-later fill ≥ 0 | ELIGIBLE | a bet on the fleet as it runs. §1 makes this class all but impossible |

**The undamped parent** (reported on every window, not a gate). In made-up markets that do trend, damping trailed its
parent by 2.6 %/yr while beating 1× by 6.5 %/yr, so a gate here would reject the idea where it works best. If the gap is
negative, the card must say the damping itself is unsupported.

**After the result:** a positive point with an interval that includes zero is filed `not_proven`; a negative point is
filed `refuted` in the rule's sense. Either way T-312's row needs the note that it ran a two-bar lag.

## 5. After tax, Idea A

The owner's money is in a taxable account, so the same rule is run through an account with tax lots, beside the same
account without tax (Roth). Buy-and-hold is run through the identical account.

- Rates, today's law on the whole history. **Working years (the deciding row):** 29 % on short-term gains, interest and the
  2× fund's payouts (24 % federal + 5 % state); 20 % on long-term gains and dividends (15 % + 5 %). **Low-income years:**
  17 % and 5 %.
- Lots: T-409's `LotBook`, highest cost sold first, one lot a month, long-term from 12 months. A loss is a wash sale if
  the same fund is bought back within 30 days; it then moves into the new cost.
- Dividends: Shiller's yield by month (averages 2.7 % from 1968), reinvested. 2× fund payouts: 0.6 %/yr.
- Tax is paid each year end; unused losses carry forward; the $3,000 yearly offset is ignored.
- Both accounts are sold at the end and taxed. Never-sold values stand beside them, with an interval on 252-bar blocks.
- The account trades only when the exposure changes and drifts in between; the daily engine rebalances every day. On
  made-up markets the two agree within 0.1 %/yr.

**Reading:** if the working-years gap is negative, any bet on A carries the label **ROTH ONLY: behind buy-and-hold in the
owner's taxable account**. It does not change the class in §4, because a bet is paper only.

## 6. Reported whatever the outcome

Wealth, yearly growth and maximum drawdown of the arm, its parent and 1×; the worst 10-year stretch of the arm and
its worst 10 years against 1×; the share of 20-year windows (monthly starts) behind 1×; turnover, trade days and mean
exposure; the one-day-later fill; 1927–2026 without 1929-09 → 1932-07; a stock premium 2 points lower (the price path is
rebuilt, so the rule sees it); 2× fund slippage of 0, 5 and 10 bp; and a bridge from T-312's −0.04 to this study's number,
one correction at a time. The primary window holds about three separate 20-year periods, so a share of windows is a
description, not a probability.

## 7. Idea B — the honest answer is that a re-run adds nothing

1. **Same inputs, same answer.** §1: the price series are identical, and the cash gap (0.05 %/yr) touches both sides
   of the comparison. T-272's own paths end at $28,059 and $20,248, which is **+3.06 %/yr** for the bitcoin
   leg against the sleeve without it.
2. **One asset, one era.** 10.7 years. The leg has to earn about 61 %/yr more than the sleeve to produce that. Nothing on
   disk adds a year: the gold series stops 2025-12-31.
3. **No bitcoin price is on disk.** T-272 downloaded them while running and kept none. Its two daily paths survive, and
   the leg is recovered from them exactly (B = 0.95 A + 0.05 leg). An independent check would need a download, which
   needs its own decision.
4. **Against the benchmark this plan uses, it is behind.** The sleeve trails 1× stocks: 6.04 % against 10.64 % a year over
   1990–2026 (T-311, two assets). From public calendar-year returns (from memory, not computed on our data) the S&P 500
   earned about 3 %/yr more than sleeve plus bitcoin over this window.

**Rule.** Eligible if the primary quantity against 1× is ≥ 0, ineligible otherwise. The run restates it on today's
substrate, with +3.06 %/yr against the sleeve beside it.

**A choice for the director before the freeze.** If the bet is meant against *the sleeve without bitcoin*, the estimate is
T-272's, it carries over unchanged, and no run is needed. T-276's shadow already tracks that comparison with frozen gates.
Ninety-five percent *index fund* plus 5 % bitcoin is a third idea, never tested, and would need its own plan.

## 8. Controls (`controls`, 38 checks, all pass on 2026-12-16; `run` repeats them first and halts on a miss)

| control | target | got |
|---|---|---|
| T-298's script, only its dead path changed: bar / damped at 5 bp / undamped at 1.55 bp | $74,104 / $89,672 / $74,093 | the same |
| T-298 intervals against 1× and against the parent | [−15.98, +22.29], [−7.51, +9.11] | the same |
| T-312's code: 1968 bar / damped; 1962 bar / damped | $3,363,893 / $3,294,909; $5,647,734 / $7,988,176 | the same |
| T-312's intervals; T-399's gap on the damped arm | [−1486, +1438], [−2635, +6285]; −0.04 [−2.94, +3.22] | the same |
| T-311's code: sleeve / buy-and-hold | $1,957,667 / $5,726,097 | the same |
| This engine at lag one against T-298's code, at lag two against T-312's | 0 | at most 1.4e-17 a day |
| T-272's paths, and the second rebuilt from the recovered leg | $20,248, $28,059 | the same |

Known answers on made-up data: a planted trend is found, no trend is not, stale closes are exposed by the later fill, and
a daily cost charge or an uncharged leg halts. Each test was proven by planting the breakage it exists for.

## 9. Trials

**A: 1**, in the gated-leverage family (T-284, T-294, T-294b, T-297, T-298, T-312). The fee convention is a new
configuration by the health file's own words. The sensitivities cannot be chosen from, so they add none. **B: 0**, a
second reading of T-272's stored paths (the T-399 precedent). `[NN-MBL]`: at N_eff ≈ 372 a 58-year window needs a Sharpe
of 0.39 on the *gap*. A true edge of 1 %/yr with this arm's 12 %/yr tracking error has 0.08. No outcome here can prove
anything, which is why this is a bet question.

## 10. What I expect

- **A, primary:** positive, about +0.5 %/yr, with an interval of about ±3 that includes zero. P(E1) about 70 %. Much of any
  gain over −0.04 would be the stale-close leak of 1968–1993.
- **A, SPY era:** near zero, sign a coin toss. T-312's later fill trailed by 1.1 %/yr over 1990–2026, while T-298 led by
  0.7 %/yr from its 2000 start, which is the top of the dot-com bubble.
- **A, class:** INELIGIBLE about 60 %, ELIGIBLE ONLY IF FILLED AT THE CLOSE about 38 %, ELIGIBLE about 2 %.
- **A, after tax:** behind buy-and-hold in the taxable account, about 95 % sure. On made-up markets tax cost the rule about
  1.9 %/yr more than it cost buy-and-hold.
- **B:** about −3 %/yr against 1×, INELIGIBLE, about 99 % sure.

## 11. Choices the original specs left open

1. **Primary window 1968.** An equity-only rule has no natural reason for it (gold set that date). Kept because the
   others' results are known.
2. **Lag one, not T-312's two.** T-298 is the frozen rule. T-312's timing is reported as the later fill.
3. **The fee, as in §3.** The health file prescribes it and reserves it for a new plan.
4. **Both funds pay on a switch.** T-298 and T-312 left the 1× side free. Worth under 0.01 %/yr.
5. **2.2 bp on the 2× fund** (T-312's, measured), not T-298's 5 bp grid point plus 1.5 bp on everything.
6. **Exposure carried from 1926** rather than restarted at each window, and undefined until all three averages exist.
7. **E2 and E3 as gates, the parent as a report.** My additions; the reasons are in §4.
8. **The lower premium rebuilds the prices**, so the trend rule reacts. T-315 only lowered returns.
9. **1929–32 is cut out of the returns, not the signals.** T-312's 1933 start is reported too.
10. **Tax settings** (§5). Flat rates rather than T-409's brackets, because the account grows a few hundred fold.
11. **B's base sleeve** pays the equity fee once and the full flip cost (§12). The recovered leg still carries T-272's
    light flip cost; on a turnover of about 12 a year that flatters B by about 0.04 %/yr.

## 12. Defects found on the way (for the health file; nothing was changed)

1. **T-312 traded one day late** (§1). Its ledger row, T-399's gated rows and the CURRENT_STATE line quote that arm.
2. **The trend-sleeve studies charge a flip 1/n of its cost.** The cost is multiplied by the leg's weight inside the leg and
   again when the legs are added up, for example `deep_reverify_sleeve_t311.py:91-92`. Sixteen scripts do it: those of
   T-255, T-260 (both), T-263, T-266, T-268, T-269, T-270, T-272, T-273, T-274, T-279, T-282, T-283, T-311 and T-314. It
   flatters the sleeve by about 0.1 %/yr if bonds and gold flip about as often as stocks do (about 12 times a year). I
   know of no verdict that turns on it, but I did not re-read them all.
3. **T-312's promised comparison with its parent was never reported.**

## 13. If a class other than INELIGIBLE comes back

The card still needs rule items 1, 3, 4 and 5. One number to weigh first: at 12 %/yr tracking error, an arm with **no** edge
falls 10 points behind at some time in its first year with a probability of 35 to 40 %, and a true edge of 1 %/yr lowers
that by only about 2 points. The stop will mostly measure noise, and so will a 12-month review.

## 14. How to freeze and run

1. The director settles §7's choice, amends what he wants, changes `status: DRAFT` to `status: FROZEN <date>`, commits, and
   records `shasum -a 256` of this file in the ledger row.
2. Run twice into two new folders outside `data/`, then compare:

```
python -m scripts.t447_bet_candidates run --data-root /Users/jacksonmurphy/Dev/trading_machine-2 \
    --out <scratch>/t447_A --frozen-prereg-sha256 <hash>
python -m scripts.t447_bet_candidates run --data-root /Users/jacksonmurphy/Dev/trading_machine-2 \
    --out <scratch>/t447_B --frozen-prereg-sha256 <hash>
cmp <scratch>/t447_A/results.json <scratch>/t447_B/results.json
```

3. Nothing is quoted unless the two files are identical. The results are appended to a separate document; this one is not
   edited after the freeze.

## 15. The director's freeze (2026-12-16, before the run)

1. **§7's choice: the benchmark is 1× S&P 500 buy-and-hold, for both ideas.** It is what the owner would otherwise hold.
   The comparison with the sleeve without bitcoin is restated beside it and decides nothing; T-276's shadow already
   tracks it. Ninety-five percent index fund plus 5 % bitcoin is not tested here.
2. **E2 and E3 stand.** They are this plan's reading of the words "honest substrate" in `[NN-BET-TRACK]` (2) for a rule
   that trades at the close. They can only make eligibility harder, and were set before any result.
3. **The lag finding was checked by the director in the code:** `ensemble_pos()` (`deep_reverify_sleeve_t311.py:80`) ends
   in `.shift(1)` and `gated_t298()` (`offense_campaign_t312_t315.py:70`) shifts its output by one more.
4. **Trials: 1 for Idea A, 0 for Idea B,** recorded with the run.
5. Two runs, quoted only if their result files are identical.
