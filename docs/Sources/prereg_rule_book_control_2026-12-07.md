# Pre-registration: the rule book, the PM desk's no-model control (2026-12-07)

Written before any call is filed. Built on the owner's word (2026-12-07), audit proposal 2 (`docs/Audit/what_are_we_missing_audit_2026-12-03.md`). Nothing here is deployed, and nothing here authorises anything beyond paper.

## Why it exists

The PM desk (`docs/Sources/prereg_pm_desk_scorecard_2026-12-07.md`) asks whether a strong model with a trader's inputs can pick stocks. Its record is measured against SPY. SPY alone cannot answer one question: did the model add anything over a simple fixed rule holding the same kind of book? This is that rule. It is a control, not a claim.

## The rule, frozen (`mom_12_1_top15/v1`)

- Universe: the S&P 500 members on the call date (the same point-in-time file the desk uses). Stocks only.
- Score: the close 21 sessions ago divided by the close 252 sessions ago, minus 1 (12-month return, skipping the last month). A name without the full window, or whose last bar is more than 5 sessions old, is not ranked.
- Book: the 15 highest scores, equal weight (6.66 % each, 99.9 % invested), ties broken by symbol.
- Rebalance: one call a calendar month, filed by the first run whose last completed session falls in that month (in practice the call is dated the month's first session and traded on its second). Between calls nothing is re-sized.
- Exit: a name leaves when it drops out of the top 15 at the next ranking. The call format requires a stop; it is set at the widest the format allows (50 % below the entry close).
- Fail-closed: fewer than 200 rankable names files nothing.

The numbers are constants in `intelligence/rule_book/rule_book.py` and are part of the rule's version. Changing any of them is a new version and a new cohort.

## Hypothesis and prior

H0: the rule book's return equals SPY's. The prior that it beats SPY is low: the project's own decile sorts found no selection skill in price signals on large caps (B-1 / T-365, 0 of 13). The rule was chosen for being simple and fixed in advance, with no parameter tuned on this data. No backtest of it was run for this document, so it consumes no backtest trial; it is one forward configuration (N_trials_consumed: 1, forward-only).

## The record

`pm_book.replay` on the filed calls, the same replay as the desk, with this book's own two settings (a call stays in force 45 days; no re-sizing between calls), 5 bps per unit of turnover, against SPY on adjusted closes.

## What is read, and when

The desk's own dates: 4 weeks (does it file and reconcile), 3, 6 and 12 months. At each read three numbers are put side by side: the desk, the rule book, SPY. Plain returns only before the 6-month read; any risk-adjusted figure carries its block-bootstrap interval (`[NN-SHARPE-CI]`).

| At 12 months | Reading |
|---|---|
| Desk above rule book and SPY | the model added something a simple rule did not; still one path (see the desk's power table) |
| Desk above SPY, not above the rule book | the result is explained by holding concentrated momentum; no evidence for the model |
| Desk below both | no evidence for the model |
| Rule book above SPY by itself | not evidence of a momentum edge: one year, one path |

No threshold here promotes anything. The desk's own stop conditions are unchanged, and none applies to the rule book except its budget, which is zero: it calls no model.

## Known limits

1. One year of one concentrated book cannot separate skill from luck, for the rule or the model.
2. Fifteen equal weights on a small account lose some weight to whole-share rounding.
3. The 50 % stop is effectively no stop; a name is held through a large fall until the next ranking.
4. It needs a paper account of its own to have fills. Until one trades it, its record is the replay only.

## Cohort log

| Cohort | From | Rule | Why |
|---|---|---|---|
| 1 | first filed call (not yet) | `mom_12_1_top15/v1` | initial |
