# Session Summary: 2026-12-26 (cloud session, begun 2026-12-22)

## What was worked on

- Answered the user's questions on whether the project's own rules hold it back, and why a year of work has not beaten the Schwab robo. Read four outside sources they sent: quant-strategies, OpenBB, *Machine Learning for Trading* and a trading-bot guide.
- T-453: the five published strategies in quant-strategies that had never been run here, as one portfolio on top of SPY. Pushed 2026-12-22.
- T-454: the PM desk (the AI stock picker) connected to four more sources, and its picks also tracked without their stops. **The desk stays switched off.**

## What was decided

- The user: skip Grok; use the good parts of *Machine Learning for Trading* and OpenBB; try the untested quant-strategies ideas; look at the whole system and not one part; then "why don't you just start working".
- OpenBB itself is not installed. Its only free source of US analyst price targets reads Nasdaq's website, whose terms (updated 2026-05-11) bar automated collection for AI use. Alpha Vantage's official free API gives earnings and sales estimates and their revisions instead. It has no free price targets.
- Options are built and off: T-423 stops any new use of Alpaca's data until the user has ruled.
- The sources that are on when the first call is filed are part of the one-year test, so the two that are off should be settled before the desk is switched on.
- The comparison without stops decides nothing. Changing the stop rule would be a new cohort and the user's decision.

## What was learned

- Published strategies did not add up to an edge: −1.47 %/yr on top of SPY at 5 bp a side [−3.78, +0.65] (T-453).
- Insiders' "sales" with no price are often transfers between related owners: in one real filing 101 of 110 million shares. The tool shows them apart from priced sales.
- Alpha Vantage answers a refused request with HTTP 200 and quotes the caller's key in the message, so no service's own words are passed on: only our name for what went wrong.
- When several past values of the desk's record were corrected in one day, the daily report named only the largest change. Now it names each.
- This container cannot reach the SEC, Alpaca or Alpha Vantage. Nothing in T-454 has met a live answer yet.
- The independent review found seven defects that 51 passing tests had missed. Four were one habit: what the code could not understand, or had set aside, went unmentioned (trades in options, unclear rows, shares without a price, estimates in another shape). Each is now counted or refused by name.
- Writing the rule a second time, from the text alone, and replaying random books through both versions found the one case where the code broke its own rule.

## Pick up next time

- On the laptop, no spend: `python -m scripts.run_pm_desk --ask AAPL` for two or three companies and `BRK.B`, each answer compared by hand with the filing or the file (`[NN-FIRST-ARTIFACT]`).
- The user's: a free Alpha Vantage key; the ruling on Alpaca's data terms (T-423), which the desk's own prices wait for as well as the options (about 530 names' closes a day); the merge of `claude/awesome-pascal-1ra6tp`; the word to switch the desk on, with the card's proposed amendment of 2026-12-17.
- T-453 has had no independent review.

## Files touched

- `intelligence/pm_desk/` (`pm_sources.py` is new), `scripts/run_pm_desk.py`, `scripts/run_rule_book.py`, `paper_trader/pm_desk_step.py`
- `config/pm_desk.json`, `config/prompts/pm/pm_v2.md` (new), `docs/Sources/prereg_pm_desk_scorecard_2026-12-07.md`
- `tests/test_pm_sources_t454.py` (new) and the desk's three other test files
- `scripts/published_rules_basket_t453.py`, `docs/Audit/published_rules_basket_t453_verdict_2026-12-22.md` (T-453)

## Subagents invoked

- One independent review of T-454 by execution (seven defects, all fixed).
