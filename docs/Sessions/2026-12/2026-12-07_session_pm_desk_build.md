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
- This container lacks `pyarrow` and `scipy` by default; with them installed the AI-track suites
  run clean. The 24–25 "failures" seen without them are environmental.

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
4. Still open from the audit: the "bet track" rule change (a referee change, the owner's), the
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
docs/Sources/prereg_pm_desk_scorecard_2026-12-07.md
docs/Core/execution_manual.md                  (PM desk section)
```

## Subagents invoked

- One general-purpose reviewer, read-only, on the new PM-desk code (no conclusions handed to
  it). Its confirmed findings were fixed before the push; see the commit message.

## Verification

- `tests/test_pm_desk.py`: all pass, offline (fake model session, synthetic prices, SEC as a dict).
- AI-track neighbours (agentic, analyst, t429, t430, thesis, provider-refusal, news, t412,
  account-3 integration) with `pyarrow` installed: 446 passed.
- `scripts/doc_lint.py`: exit 0.
- NOT verified: anything live. No model call was made and no order placed.
