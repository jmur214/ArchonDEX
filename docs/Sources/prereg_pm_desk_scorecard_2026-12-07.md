# PM desk — scorecard, written before the first call (2026-12-07)

**Status: PRE-REGISTERED, desk NOT deployed.** No call has been filed and no order placed. This file fixes what will be read and what would stop the desk, before there is any result to be tempted by. Code: `intelligence/pm_desk/`, `paper_trader/pm_constructor.py`, `scripts/run_pm_desk.py`. Origin: the owner's 2026-12-03 question and audit finding F3 (`docs/Audit/what_are_we_missing_audit_2026-12-03.md`).

## What is being tested

**Hypothesis.** A current frontier model, given what a trader looks at (prices on several timeframes, reported fundamentals, filings, news, rates, its own record), running a concentrated long-only stock book under fixed rules, earns more than SPY over twelve months, net of cost.

**Frozen configuration (cohort 1).** Model `claude-opus-5-5` at high effort; prompt `pm/v2` (`pm/v1` until the 2026-12-26 amendment); universe = S&P 500 members on the call date plus 21 liquid ETFs; 0–15 positions, at most 20 % a name, long-only, no leverage, cash allowed; a weekly review on Friday's close and a daily check on other sessions; every position carries a rule-based stop, a review date and a stated invalidation; daily-check turnover capped at 30 %; a stopped name cannot be bought back for 5 sessions.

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
3. **What the model cannot see.** No earnings-call transcripts and no analyst price targets. Short interest, insider trades, options and analyst estimates only where the 2026-12-26 amendment says they are on. Fundamentals are as reported to the SEC; fourth quarters are not broken out; valuation uses the last fiscal year.
4. **Whole shares.** On a small account a high-priced stock can round to zero shares; the plan reports the weight lost.
5. **The replay is not the account.** It marks at closes and assumes a flat 5 bps.
6. **A holding whose prices stop arriving halts the desk.** If the data source stops returning a held name (a delisting it drops, a failed fetch), no call is made and the paper account holds until a person resolves it. After ten days without a call only the stops trade.
7. **The model's training knowledge** ends before this record starts, so it cannot have seen these prices; its background knowledge of companies is dated and the prompt tells it so.

## Cohort log

| Cohort | From | Model / prompt | Why |
|---|---|---|---|
| 1 | first filed call (not yet) | `claude-opus-5-5` high effort / `pm/v2` | initial (`pm/v1` was replaced on 2026-12-26, before any call) |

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

### Result (2026-12-16, 22:09 to 22:11 CT): all six marks pass; three faults found by reading it

One attempt, status `ok`, 25 tool calls, $0.53 (the projection was $2.50, the limit $6). As declared, its portfolio is not a record of anything and is not repeated here.

| Mark | Observed |
|---|---|
| 1. Filed and loads again | one call file, valid, none bad; a second `--call` for the same date was refused without spending |
| 2. Real tool use | 8 of 9 tools used, 25 calls, no tool error; `fundamentals` and `filings` returned data for named stocks |
| 3. News is current | newest headline 2026-12-16 14:35 UTC, under 14 hours before the call |
| 4. Spend agrees | $0.529454 in both the ledger and the raw archive |
| 5. Positions inside the rules | 7 names, all priced on the date, largest 15 %, each with a stop, a review date and an invalidation; 22 % cash |
| 6. Order plan | 7 whole-share orders on $100,000, each rounded down from its weight by less than one share; nothing sent |

The same tools were then asked again and the figures in the theses were compared by hand: the prices, returns, growth rates, margins, valuations, analyst targets and the 2026-12-10 rate rise that were checked all match.

**Faults, fixed before cohort 1:**

1. **It bought names it had not read up on.** The prompt requires `price_stats`, `fundamentals`, `filings` and `news` before a name goes in. It read the filings of 2 of its 7 names and the news of 4, and nothing noticed. Now a book with unread new names is sent back once, naming what is missing, and any gap that is left is written on the filed call and printed. An answer given under the tool or cost limit is not sent back.
2. **What the tools answered was not kept.** Only the questions were, so a claim could not be checked months later. The raw archive now holds every answer and the full input.
3. **Berkshire had no news.** The tape writes `BRK/B`, the desk asked for `BRK.B`. Any spelling now finds it.

**Noted, not changed** (the prompt is not tuned to this call): for one holding the thesis quoted last year's operating growth of 27 % and left out the latest quarter's 1 %, which it had been shown. The owner's reading of five theses at three months should look for this: not false figures, but the flattering one chosen.

The send-back is proven offline only (a scripted model); its first real use is an artifact to check on cohort 1's first call.


## PROPOSED amendment: cohort 1 starts on the replay alone (2026-12-17, waiting for the owner)

Not in force until the owner says yes. Written before any call of cohort 1 exists.

**The change.** "Cohort 1 starts with the first call filed once a paper account and a daily clock are in place" becomes "once a daily clock is in place". The primary record was always the replay of the filed calls; a paper account only adds a second record beside it. No paper account is free today.

**What is built for it (T-450, switched off).** `paper_trader/pm_desk_step.py` runs at the end of account 1's daily run, after the trading day is saved. It values the book, checks the stops, makes the desk's call, files the rule book's monthly call, and keeps one row a session. It places no order. One switch, `enabled` in `config/pm_desk.json`, turns both books on.

**The stop conditions above are now evaluated by code** (`paper_trader/forward_limits.py`), from the record's own rows. The limits are unchanged. Where the card left room, this is how it is read:

| Rule on this card | What the code does |
|---|---|
| More than 25 % below its own peak: no new buys until the owner reviews | No new calls, and the call in force buys nothing either; stops still sell. It ends the session after the review date the owner writes into the config. A review that reaches the desk late counts from the day it arrives, never from its own date: the desk cannot buy on days already past. The peak is then counted afresh, so one review does not license a second fall of 25 %. The control book goes on filing its monthly call during a pause. |
| After month 3, more than 15 points behind SPY at any month-end: stop | "After month 3" is three calendar months from the first row. A month is judged once it is over. Equal to 15 is not more than 15. |
| A stop, once reached | Nothing more is spent from that day. It becomes final when a later day's prices show the same stop, and not when they show the price was wrong. A second run on the same morning cannot confirm it. After that: no calls, no rows. |
| Monthly budget used up | Before a call, the most it can cost is booked and checked against the month ($9 for a review, $3 for a daily check, plus at most one turn). What was not spent is given back. A run that dies half-way leaves the full amount booked, and its row says that it died; the next run works out from the saved files what it cost and whether its call was filed. |
| A filed call outside the universe or above the weight cap | Stopped, the same day. |
| More than 20 % of 30 sessions voided | Reported every day. A failed or refused paid attempt counts; a day the desk was not asked does not. |
| The 4-week, 3-, 6- and 12-month reads | Reported every day from the due date until the config names the write-up. |
| Day 365 | Ended: no more paid calls; what follows is the owner's decision. |

**Four rules the card did not have**, each added because one of two independent reviews showed how the record could be wrong without it:

1. **No call after 12:30 New York time.** The book buys at that day's close, so a later call could use news the price already holds.
2. **No row and no call on incomplete inputs:** the desk's own files missing or not fitting together, under 95 % of the stock list priced for the last session, or a name without a price on a day it was carried into, also when it was sold that day.
3. **The record is corrected, not frozen.** Price sources revise splits and dividends. A past value that computes differently is replaced, the first value is kept beside it, and it is reported. A one-day jump in a held name that looks like an unadjusted split holds the row for one day. If the source still has not adjusted it by then, the jump is believed, and corrected once the source does.
4. **A holding that stops trading is settled by a person** writing its last worth into the config; the next call must sell it. This replaces "until a person resolves it" in known limit 6. A name the price source stops answering for, or whose ticker goes to another company, keeps the closes the desk last saw, so past sessions keep their result.

A session on which the desk did not run still gets its row, filled from the same replay and marked as filled.


## Amended 2026-12-26 (T-454), before any call was filed, so no cohort boundary

First written before the code (`65a3344`), on the owner's word ("well why don't you just start working"). What changed while it was built is listed at the end of this section. The desk stays switched off. Nothing in the reads, the decision table or the stop conditions changes.

### Four more sources, each behind its own switch

The desk could not see what short sellers, insiders, the option market or analysts are doing (known limit 3). Each source below is one read-only tool with its own switch under `sources` in `config/pm_desk.json`.

| Tool | Where it comes from | Switch | What it can and cannot say |
|---|---|---|---|
| `short_interest` | The FINRA file the daily run already archives (T-432) | **on** | Shares sold short, twice a month, two to five weeks old. A row counts from the day it reached our archive, never from its settlement date. |
| `insider_trades` | The insiders' own Form 4 filings at the SEC, up to 90 days back | **on** | Purchases and sales of shares the insider chose to make in those 90 days. Older ones reported late, ones the filing leaves unclear, and trades in options are counted apart, not listed. Two studies here found no edge in following insider purchases (T-144, T-381), and the tool says so: it is context. |
| `options` | Alpaca's free option quotes, derived and about 15 minutes behind | **off** | What the market charges for movement, not a direction. Off until the owner rules on Alpaca's data terms (T-423). |
| `analyst_estimates` | Alpha Vantage's free API, 25 requests a day | **off** | Earnings and sales estimates and how they were revised. No price targets: those are paid there. Off until the owner has made a free key. |

Rules that hold for all four:

1. **The set that is on when the first call is filed belongs to cohort 1.** Switching one on or off later is a change of tools and starts a new cohort. So the two that are off should be settled before the desk is switched on.
2. **Off means absent.** The model is not offered the tool and no alarm names it. **On with nothing to read from** is named to the model, in the log and in the daily report, like any other tool without data.
3. **No look-ahead.** Rows and filings dated after the call's date are not shown. `options` and `analyst_estimates` can only show today, so they are absent when an earlier date is looked at.
4. **A new stock must also be looked up in `short_interest`** before it goes into the book (one request covers twelve names), under the same check as the four readings already required. The other three are left to the model's judgement.
5. **Context, not signals.** No source changes a weight by rule, and no improvement is claimed for any of them.

Prompt `pm/v2` describes the new tools and is otherwise `pm/v1`. The tool-call limits go from 36 to 48 (weekly review) and from 10 to 14 (daily check). Every money limit is unchanged.

**What will show whether this was worth doing,** read at the 4-week read: each source that is on has returned data for a named stock, and has been used in at least one weekly review in two. Used means asked and answered; "nothing found" is an answer but not data, and the report counts the two apart. One that has not been used is reported as unused. It is not made compulsory to rescue it.

### The same picks without the stops

**Why.** Every position carries a stop that sells it by rule, and nothing here shows whether the stops help. In the case studies of *Machine Learning for Trading* a stop-loss raised the Sharpe ratio in 13 % of the 92 settings tried (in-sample, on other strategies than this one). So the daily row gains one more value, `no_stops`.

**What it is.** The desk's own filed calls, replayed by the same code with the same costs, band, timing and pauses, except that a stop never sells. The desk refuses to list a stopped name again for five sessions, so a stopped name leaves the next call without the model having chosen to sell it. That name is therefore kept, at whatever weight it has drifted to, until a later call lists it again or its own `review_by` date passes. Whether its stop is why it left is judged on the closes the first call without it could see. A name left out for any other reason is sold as usual. If the call's weights and the kept names come to more than the whole book, the kept names stay as they are and the call's weights are scaled down in proportion to fit what they leave.

**What it is not.** It is not what the desk would have done without stops: the desk sees its real book, and goes on choosing with the cash its stops raised. It decides nothing, and the model is not shown it. It is reported beside the book as a plain return with the number of stops that have fired, and at the 6- and 12-month reads in the same way. Changing the stop rule is a new cohort and the owner's decision.

**Trials consumed: 0.** Nothing here is fitted to history and no backtest is run.

### Changed while it was built (the same day, still before any call)

1. **Kept names are left alone.** The first text scaled them down together with the call's weights whenever the two came to more than the book, which would have sold a little of every kept name each day.
2. **Whether a stop is why a name left** is judged when a call first leaves it out. The first code judged it again every day, which differs in one rare case: a name the desk had dropped falls through its stop during a pause. An independent review found it by replaying 1,377 random books with its own version of the rule; after the fix the two agree on all of 1,000.
3. **Short interest is two to five weeks old** (12 to 36 days on FINRA's calendar), not one to five.
4. **A request for more than twelve names counts as reading the twelve that are answered**, for every tool.
5. **Insider trades are told apart** as in the table, and a total says how many shares it leaves out for want of a price. The first code counted an old purchase reported late as a recent one.
6. **Used and data are two counts** at the 4-week read. The first code had one.

### Owed before any of this counts as working

Built and tested offline only: the build environment cannot reach the SEC, Alpaca or Alpha Vantage. Each source's first real answer is an artifact to read by content (`[NN-FIRST-ARTIFACT]`): one dry run on the laptop asking each tool that is on about a named stock (`python -m scripts.run_pm_desk --ask TICKER`, no model, no spend), checked by hand against the filing or the file. Ask about one company with share classes too (`BRK.B`).
