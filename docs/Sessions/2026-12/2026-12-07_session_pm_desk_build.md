# Session Summary: 2026-12-07 — news fix and the PM desk (AI stock-picker), built, NOT deployed

Cloud session on branch `claude/laughing-mendel-0imj5d`, continuing the 2026-12-03 audit
(`docs/Audit/what_are_we_missing_audit_2026-12-03.md`). The owner asked "where should we
start?", accepted the recommendation (a real AI trader on paper), and said "yes, start working".

## What was worked on

- **News bug fixed** (`intelligence/analyst/context_builder.py`, commit `2c1ab0b`). The
  analysts' ticker-news slice kept the OLDEST items on file, and never moved. It now keeps the
  newest per symbol. Not deployed.
- **The PM desk built** (`intelligence/pm_desk/`, `paper_trader/pm_constructor.py`,
  `scripts/run_pm_desk.py`): a frontier model (`claude-opus-5-5`, high effort) that runs a
  concentrated long-only stock book — 0–15 names from the S&P 500 plus 21 ETFs, cash allowed —
  using read-only tools: a universe screen, multi-timeframe price statistics, SEC XBRL
  fundamentals, the filing list with an earnings-date estimate, news, rates, and its own record.
  Every position carries a rule-based stop, a review date and a stated invalidation.
- **Its scorecard written before any call** (`docs/Sources/prereg_pm_desk_scorecard_2026-12-07.md`):
  reads at 4 weeks / 3 / 6 / 12 months, stop conditions, and an explicit statement of how
  little one year can prove.

- **The rule book built** (`intelligence/rule_book/`, `scripts/run_rule_book.py`), on the
  owner's "yes" the same afternoon: the PM desk's no-model control — the 15 highest 12-1
  momentum S&P 500 stocks, equal weight, monthly. It files the desk's own call format, so the
  desk's record and order builder read it unchanged. Pre-registered
  (`docs/Sources/prereg_rule_book_control_2026-12-07.md`). Not deployed; no account trades it.

- **A one-page "bet track" proposal** for the owner's ruling
  (`docs/Audit/bet_track_proposal_2026-12-07.md`): the audit's top finding (the gate cannot say
  yes) turned into exact wording, with what stays unchanged, the settings the owner picks and
  what could go wrong. A proposal only; nothing is in force.

## What was decided

- **The desk is `[NN-AI-GATE]` exploration**: forward-only, paper-only, no engine or real-money
  wiring. The scorecard authorises nothing beyond paper.
- **Not wired into the daily job.** `scripts/run_paper_cloud_day.py` is untouched. That script
  cannot be exercised from this container (no broker keys, no `data/`), and connecting the desk
  to an account is a deploy that needs the owner's word and a first-artifact check.
- **Its own budget line.** `config/pm_desk.json` gives the desk $30/month on its own ledger; the
  shared $30 (`llm.monthly_budget_usd`) is unchanged, and the shared `llm.kill_switch` stops the
  desk too. Projected costs are set high ($2.50 a weekly review, $0.75 a daily check); the real
  cost is unmeasured until the first live call.
- **A new transport, not an edit of the A/B's.** `pm_adapter.make_pm_call` is a separate
  function so the running analyst A/B is not touched. `AgenticTools` gained two fields with
  defaults (`catalogue`, `max_result_chars`) so the desk reuses the one scrub / size-bound /
  fail-closed dispatcher; the analyst arms' behaviour is unchanged (446 tests pass).
- **Server-side model fallbacks are OFF.** The API guidance suggests opting in; it is a beta
  header that cannot be tested here, and a refusal is already a named no-call (`skipped:refusal`).
  Revisit after the first live calls.
- **Cash is derived, never stated**, and entry prices are stamped by the desk, never by the
  model — two ways a good call could be voided or gamed, removed by construction.
- **Stops are rule-based and sticky**, read from the current (split-adjusted) price panel; a
  stale or rejected call trades stops only; a halt never liquidates.

## What was learned

- `anthropic_adapter.make_agentic_call`'s tool-cap branch answers pending tool calls with a plain
  text turn and drops the tools. That is likely a malformed conversation for the API. It has
  rarely or never fired in production (the cap is 8 and the arm uses fewer). NOT changed here —
  it is the A/B's transport. Flagged for the director.
- The membership file spells share classes `BRK-B`; the broker spells them `BRK.B`, and one
  unrecognised symbol fails a whole price batch. The desk's universe is spelled the broker's way
  at the source.
- **A rehearsal found what unit tests had not.** Running three weeks end to end (runner →
  ledger → constructor → a toy account, against the replayed record) showed the post-stop
  cool-off was dead: the desk's own firewall drops a stopped name from the next call, and the
  record then closed it as an ordinary sale, so the model could buy it straight back. Fixed
  (`466a855`): a held name keeps the exit rule it was last filed with. The rehearsal is now a
  test. Its first failure was also instructive — the budget governor refused calls once the
  fake usage had "spent" the month, and the book correctly went to stops-only.
- Correction to a commit message: `466a855` lists three hardening items (moving-average
  windows, pre-call checks, broker spelling). They are in the code with their locks, but they
  landed one commit earlier, in `4b6fbfd`.
- **An independent review found seven defects the tests and the rehearsal had passed.** All
  seven were reproduced by the reviewer on the pushed code and are fixed, each with a lock that
  fails on the old file:
  1. an account value of zero (or negative, or not a number) made the constructor sell the
     whole account, on a stale call too — now a HOLD with `bad_equity`;
  2. the no-trade band could ask for 105 % of the book (winners left alone, a loser topped up),
     so the record's cash went negative and the constructor bought with money the account did
     not have — now the book is traded to its targets whenever the banded weights do not fit;
  3. a tool loop that failed part-way (five paid turns, then an overloaded response) recorded
     no spend and kept no reply — the spend is now recorded first, the failure carries what was
     billed, transient failures are retried twice, and each call has its own cost ceiling;
  4. the record silently left out any called name missing from the price panel, and the runner
     did not fetch a holding that had left the index — the replay now refuses, and the runner
     fetches every name a filed call ever held;
  5. once the first call was older than the 400-day panel the record came back empty — the
     panel now reaches back to the first call, and the replay refuses a panel that does not;
  6. `--as-of` accepted a future date or a weekend, and a call filed that way outranked every
     real call after it — a call date must be a completed session, and a paid call must be for
     the last one;
  7. a reply that filed nothing was paid for again on every re-run and its raw reply was
     overwritten — two paid attempts a date, each with its own archive.
  Three smaller ones went with them: weekly bars dated with a Friday still to come, a flat 0.0
  return for a symbol that had stopped trading, and an empty paused turn sent back to the API.
- The same zero-equity arithmetic is in the LIVE analyst constructor
  (`paper_trader/llm_analyst_constructor.py`), and the daily job reads the account value with a
  default of 0.0. Not changed (account 3's paper path); logged in `health_check.md`.
- **The rule book's own three-month rehearsal found a second-order effect of fix 2.** A fully
  invested book bought at a close slightly above the price it was sized at leaves the account a
  fraction of a percent overdrawn; the new "stay funded" rule then re-traded all fifteen names
  the next day. The rule now acts only when a PURCHASE would be unfunded; a book a hair over
  100 % with nothing to buy is left alone. Locked in both suites.
- This container lacks `pyarrow` and `scipy` by default; with them installed the AI-track suites
  run clean. The 24–25 "failures" seen without them are environmental.

## Recommended order from here (this session's view; the owner decides)

Ranked by how much each moves the goal — a book that beats SPY — per hour of work:

1. **Get the two forward books running.** They are the only things on this branch that produce
   evidence, and every week they are not running is a week of record lost. Director reviews and
   merges the branch; one dry run and one paid call of the PM desk by hand, first artifacts
   checked; the owner picks the accounts and a notional of at least $50k each (at $10k, whole
   shares distort both books); then the wiring in item 3 below, and the rule book's in item 6.
2. **The owner rules on the bet track** (`docs/Audit/bet_track_proposal_2026-12-07.md`). Five
   minutes of the owner's time. Until it is ruled on, every further test is run against a gate
   that a real edge clears a third of the time in 26 years, so most other work is wasted.
3. **If accepted: up to three paper bets** from ideas the record already holds with a positive
   point estimate (the 5 % BTC leg, damped offense, modest leverage), each re-run on the current
   substrate first (`[NN-SUBSTRATE-REVERIFY]`).
4. **The per-trade tests never run** (audit F4): dip-buying on index ETFs, the post-earnings
   drift study on the 2,698 cached events, the overnight hold at the fleet's measured cost.
   Evidence accrues per trade, in months. Needs the price cache (the Mac or the cloud queue).
5. **Fix what is wrong in the running paper path:** the zero-equity guard, the analyst's
   tool-limit branch, and the news fix (a cohort boundary — the owner's word).
6. **Stop adding instrumentation to the three-ETF fleet** (audit F5) and put the hours above.

## Pick up next time

1. **The owner's decisions:** deploy the news fix (both analyst arms read it, so the first run
   on that image is a cohort boundary for the A/B)? Run the desk? On which account, and at what
   notional (at $10k, whole-share rounding loses weight on high-priced stocks)?
2. **First live call, by hand, before any wiring:** `python -m scripts.run_pm_desk` (dry run),
   then `--call`, on a machine with the keys. Observe the first artifacts listed in the
   scorecard. Unverified until then: the request shape against the live API under
   `anthropic-version: 2023-06-01`, SEC `companyfacts` parsing on real documents, real cost.
3. **Wiring, for the director** (`scripts/run_paper_cloud_day.py`, propose-first):
   - the desk's `calls/`, `raw/` and `spend.jsonl` must be in the account's durable state, or
     the calls vanish and the budget resets every run (an unenforced budget);
   - the news panel and the SEC ticker map live under account 1's prefix — the desk's account
     needs the same read-only pull the analyst notes use, or those tools are simply absent;
   - a strategy branch that builds `PMConstructor(...)`, with
     `fetch_universe = constructor.fetch_universe(broker_positions)`; the family pipeline halts
     the account when any held or target name has no bar for 5 days;
   - on its first day the constructor sells whatever the account held before (SPY/AGG/GLD on
     account 3).
4. **The zero-equity sell-all in the live constructors** (`health_check.md`, MEDIUM, OPEN):
   the pattern is in five constructors; one guard where the daily job reads the account value
   covers them. The director's to apply and deploy — this session's attempt to add it to the
   analyst constructor was stopped by the permission layer, and no live-path file was changed.
5. A held name whose prices stop arriving halts the desk until a person resolves it (scorecard,
   known limit 6). Fine for a first year; a delisting rule is the eventual fix.
6. **Wiring the rule book** (after the desk, same propose-first path): an idle paper account;
   each morning `run_rule_book.run(file=True)` then
   `pm_constructor.rule_book_constructor(trade_date=..., root=...)` (the order builder
   with the rule book's settings, kept in one place); its calls directory in that account's durable state. At a $10k cap
   fifteen equal weights are $666 each and several S&P names round to zero shares — it wants a
   larger notional than account 3's.
7. **The owner's ruling on the bet track** (`docs/Audit/bet_track_proposal_2026-12-07.md`).
8. Still open from the audit: the "bet track" rule change (a referee change, the owner's), the
   honest rule-based stock book for the idle account, the per-event shortlist.

## Files touched

```
intelligence/analyst/context_builder.py        (news fix, 2c1ab0b)
tests/test_news_section_newest_first.py
intelligence/analyst/agentic_tools.py          (catalogue + max_result_chars fields)
intelligence/pm_desk/{__init__,pm_schema,pm_book,pm_tools,pm_adapter,pm_service}.py
paper_trader/pm_constructor.py
scripts/run_pm_desk.py
config/pm_desk.json
config/prompts/pm/pm_v1.md
config/llm_settings.json                       (new `pm` tier only)
tests/test_pm_desk.py
intelligence/rule_book/{__init__,rule_book}.py
scripts/run_rule_book.py
config/rule_book.json
tests/test_rule_book.py
docs/Sources/prereg_rule_book_control_2026-12-07.md
docs/Sources/prereg_pm_desk_scorecard_2026-12-07.md
docs/Core/execution_manual.md                  (PM desk section)
```

## Subagents invoked

- One general-purpose reviewer, read-only, on the new PM-desk code (no conclusions handed to
  it). It returned AFTER the first push (`9106ec7`) with seven confirmed findings and three
  minor ones, listed above; all are fixed in the commit that follows. It checked and found
  nothing in: look-ahead in the replay and the constructor, the stop surviving a dividend
  re-adjustment, the firewall order, the adapter's conversation history, the request shape
  against the API reference, the filing-date filter, and the `agentic_tools.py` diff.

## Verification

- `tests/test_rule_book.py`: 14 pass, offline, including a three-month end-to-end rehearsal
  (runner → ledger → order builder → toy account, against the replay).
- `tests/test_pm_desk.py`: 87 pass, offline (fake model session, synthetic prices, SEC as a
  dict). Each lock added for a review finding was run against the old version of the file it
  guards and failed there.
- The desk's tests together with the AI-track neighbours (agentic, analyst, t429, t430, thesis,
  provider-refusal, news, t412, account-3 integration), `pyarrow` installed: 531 passed.
- Every test file that names a file this session changed (34 files): 755 passed, 5 skipped,
  4 failed. The 4 are in `tests/test_rule_based_edge_features.py` (Engine A feature
  enrichment); this session changed nothing under `engines/` or `core/`, and the same four
  fail on a clean export of the commit before this session's work (`81328c3`) in this
  container. Their cause was not chased; whether they fail on the Mac is for the director to
  check. (This container also lacks `sklearn`, which stops one other test module importing.)
- The whole suite in this container (no `data/`, no `sklearn`): 278 failing or erroring
  test lines, all in files this session did not change. Seven of the largest paper and
  contract files were run on both trees: 47 failed, 139 passed on this branch and the same
  47 failed, 139 passed on a clean export of `81328c3`. The rest of the 278 were NOT compared
  one by one; the full suite on the Mac is the director's check before any merge.
- `scripts/doc_lint.py`: exit 0.
- NOT verified: anything live. No model call was made and no order placed.
