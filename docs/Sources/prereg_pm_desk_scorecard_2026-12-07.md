# PM desk — scorecard, written before the first call (2026-12-07)

**Status: PRE-REGISTERED, desk NOT deployed.** No call has been filed and no order placed. This file fixes what will be read and what would stop the desk, before there is any result to be tempted by. Code: `intelligence/pm_desk/`, `paper_trader/pm_constructor.py`, `scripts/run_pm_desk.py`. Origin: the owner's 2026-12-03 question and audit finding F3 (`docs/Audit/what_are_we_missing_audit_2026-12-03.md`).

## What is being tested

**Hypothesis.** A current frontier model, given what a trader looks at (prices on several timeframes, reported fundamentals, filings, news, rates, its own record), running a concentrated long-only stock book under fixed rules, earns more than SPY over twelve months, net of cost.

**Frozen configuration (cohort 1).** Model `claude-opus-5-5` at high effort; prompt `pm/v1`; universe = S&P 500 members on the call date plus 21 liquid ETFs; 0–15 positions, at most 20 % a name, long-only, no leverage, cash allowed; a weekly review on Friday's close and a daily check on other sessions; every position carries a rule-based stop, a review date and a stated invalidation; daily-check turnover capped at 30 %; a stopped name cannot be bought back for 5 sessions.

**A change to the model, the prompt, the tools or the universe starts a new cohort.** Cohorts are reported separately and never pooled. The date and reason of each change are recorded here.

**Trials consumed.** One forward trial. Nothing is fitted to history, so no backtest trial on the historical substrate is consumed; each new cohort is one more forward trial. Whether forward trials enter `config/honest_n_trials.json` is the owner's ruling and is not assumed here.

## The record

**Primary:** the replayed book (`pm_book.replay`) against SPY, both on split- and dividend-adjusted closes, from the first filed call. A call dated *d* is marked at the close of the next session; turnover is charged 5 bps. Metric: cumulative log return of the book minus SPY's.

The record is forward-only and fails closed. A paid call is always for the last completed session; none is ever filed for an earlier date. The replay refuses to produce a number when a called name has no prices or the price panel starts after the first call. The weights traded to never sum above 1: when leaving drifted holdings alone would not leave room to top another up, the book is traded to its targets.

**Beside it, once a paper account trades the calls:** that account's equity against SPY. A gap of more than 1 percentage point a quarter between the account and the replay is itself a finding to explain (whole-share rounding, fills, a missed day) before either number is quoted.

Any Sharpe, Sortino or other risk-adjusted figure is quoted only with its block-bootstrap confidence interval (`[NN-SHARPE-CI]`). Before the six-month read, only plain returns are reported.

## What one year can and cannot show

Stated now so the result is not over-read later. With a book this concentrated, the chance that a year of data shows a real edge at the usual 95 % level (`ci_low > 0`) is:

| True skill (information ratio vs SPY) | Chance of a clear pass at 12 months |
|---|---|
| 0 (none) | 2.5 % |
| 0.5 (an excellent professional) | 7 % |
| 1.0 | 17 % |
| 2.0 | 52 % |

So the twelve-month read is a **review of a bet, not a proof**. The most likely outcome under almost any truth is "not proven, not refuted", and it will be reported in those words.

## The reads

**First four weeks — does it work at all.** Each is a first artifact to observe, not assume (`[NN-FIRST-ARTIFACT]`): a filed call whose trace shows real tool use; `fundamentals` and `filings` returning data for a named stock; the newest headline in a `news` result dated within two days; the constructor's orders equal to the call's weights; the month's spend on the desk's own ledger.

**3 months (about 63 sessions) — behaviour, not performance.** Calls filed on at least 90 % of sessions; fewer than 15 % voided; average number of positions, average cash, share of the book in single stocks, monthly turnover, stops fired; five theses read by the owner for whether they are specific and checkable. No performance decision is taken at three months except the stop conditions below.

**6 months (about 126 sessions) — first performance read.** Book minus SPY log return with its block-bootstrap interval; closed positions beating SPY over their holding period, with a binomial interval; maximum drawdown beside SPY's; spend.

**12 months (about 252 sessions) — the decision.**

| Result | What happens |
|---|---|
| Interval entirely below zero, or the book trails SPY by 10 points or more | Retire the desk. |
| Point estimate below zero, interval includes zero | Stop by default. The owner may extend once, for a stated reason. |
| Point estimate at or above zero, interval includes zero | "Not proven, not refuted." Continue on paper to 24 months if spend is inside budget. |
| Interval entirely above zero | Evidence of skill on one path. Continue on paper; open the question of size and of a second, independent run. |

No outcome on this card authorises real money. That is a separate decision of the owner's, under `[NN-AI-GATE]` and the rules already in force.

## Stop conditions, at any time

- The replayed book falls more than 25 % from its own peak: no new buys (stops still fire) until the owner reviews.
- After month 3, the book trails SPY by more than 15 points since its start at any month-end: stop.
- The desk's monthly budget is exhausted: the governor refuses further calls that month (enforced in code).
- A filed call ever contains a name outside the universe or a weight above the cap: stop and fix; this should be impossible.
- More than 20 % of calls voided over any 30 sessions: fix the cause before continuing. Those sessions still count.

## Known limits, stated up front

1. **Large caps only.** The S&P 500 is the most closely followed part of the market. A null here says little about smaller companies.
2. **One path.** A model's choices vary run to run; a single year cannot separate skill from luck (see the table).
3. **What the model cannot see.** No analyst estimates, earnings-call transcripts, options or short interest. Fundamentals are as reported to the SEC; fourth quarters are not broken out; valuation uses the last fiscal year.
4. **Whole shares.** On a small account a high-priced stock can round to zero shares; the plan reports the weight lost.
5. **The replay is not the account.** It marks at closes and assumes a flat 5 bps.
6. **A holding whose prices stop arriving halts the desk.** If the data source stops returning a held name (a delisting it drops, a failed fetch), no call is made and the paper account holds until a person resolves it. After ten days without a call only the stops trade.
7. **The model's training knowledge** ends before this record starts, so it cannot have seen these prices; its background knowledge of companies is dated and the prompt tells it so.

## Cohort log

| Cohort | From | Model / prompt | Why |
|---|---|---|---|
| 1 | first filed call (not yet) | `claude-opus-5-5` high effort / `pm/v1` | initial |

Amended 2026-12-07, before any call was filed (so no cohort boundary): the three sentences on forward-only filing, the fail-closed replay and the funded rebalance in "The record", and known limit 6, were added after an independent review of the code. Nothing in the reads, the decision table or the stop conditions changed.

Amended 2026-12-16, before any call was filed (so no cohort boundary; cohort 1 starts on the corrected tools): the free dry run on real filings showed the `fundamentals` tool presenting abandoned figures as current and mixing years in its ratios. It now shows current figures only, names what is missing, and adds trailing twelve months; so in known limit 3, fourth quarters ARE broken out (except earnings per share) and valuation uses the trailing year where the filings allow it. A company without a close on the call's own date is no longer offered and cannot be bought. Nothing in the reads, the decision table or the stop conditions changed.

## The mechanics test, declared before it is made (2026-12-16, 22:08 CT)

The owner approved one paid call by hand on 2026-12-16, with a $6 limit. It is a test of the machinery and is **outside the record**. Written down before the call, so that its result cannot decide how it is counted:

- **It is not cohort 1, and it is not a filed call of this scorecard.** It runs in a stand-alone folder, not in the repository's `data/`, and its portfolio is never replayed, never traded and never quoted as performance, whether it later looks good or bad. Cohort 1 starts with the first call filed once a paper account and a daily clock are in place.
- **Configuration:** the frozen one above, unchanged, as a weekly review for the last completed session (2026-12-16), on the stock list the paper image carries today. The refreshed list (T-446) waits for the owner.
- **One paid attempt.** If it files nothing, the cause is reported and any second attempt is a new question to the owner.
- **It passes when all of these hold:** (1) the status is `ok` and one call file is written that loads again without an error; (2) the trace shows at least 5 different tools used, `fundamentals` and `filings` among them, each returning data for a named stock; (3) the newest headline in a `news` result is dated within two days of the call; (4) the spend ledger and the raw archive show the same cost, and it is under $6; (5) every position is inside the universe, priced on the call's date, at or under 20 %, with a stop, a review date and an invalidation; (6) the order plan for a $100,000 account matches the call's weights to within one share a name, and nothing is sent.
- **What it can change:** faults in the machinery are fixed before cohort 1, with a note here. The prompt is not tuned to the portfolio this call happens to pick.
- **Trials consumed: 0.** No performance number is computed from it.
