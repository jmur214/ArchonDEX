# Session Summary: 2026-12-16 (night, into 12-17) — a list of six, worked through on "just keep going"

## What was worked on

The user was shown a ranked list of six and said to keep going. All six were worked; nothing was deployed and no paid call was made.

- T-448: what the live paper run could not see (stale prices, undated built-in files, an alarm that could not fire).
- T-447: two ideas measured for the bet track, from a frozen plan.
- T-450: the PM desk's slot in the daily run, built and switched off, then rebuilt after an independent review.
- T-451: the event desk's scoring.
- T-439: the approved fundamentals fix, built on a branch for the next re-pin.
- T-449: every open HIGH entry in the health file re-checked.

## What was decided

- **No bet is opened.** Both candidates trail a plain S&P fund in the years they could have been traded.
- **T-439 matches quarters by date, not by fiscal label.** This departs from the wording the user approved, because the labels are wrong in one statement for at least seven companies. Not merged until the re-pin.
- **The PM desk keeps its own files** instead of riding in the lists every account syncs, so its faults cannot touch another account or a trading verdict.

## What was learned

- **The AI analyst asked for prices in all 45 notes and got an empty answer 90 of 94 times.** The files built into the image end 2026-05-22. Count what a tool answered, not that it ran.
- **Vendor fiscal labels can be wrong in one statement only.** A join on them would have read future numbers. A uniqueness check that halts found it.
- **A harness lagged a signal that was already lagged (T-312).** Reproduce the published number first, then remove one thing at a time.
- **One filing counted as five trades.** Count independent events before counting results.
- **A fix needs the same attack as the fault.** The second review's seven fixes passed every test, and one of them locked the desk for good after a killed run. Random histories against an independent replay found it in two of 32.
- **An independent check that shares the judged code is not independent.** The replay called the same limits module; the month-end stop had to be worked out a second way.
- **Look at the free disk before a run that writes copies.** The random histories wrote 2.1 GB and filled the laptop; the 03:00 nightly suite failed for it.
- **A test of "nothing was lost" has to lose something.** The first build of the desk passed its own 37 tests; the review found twelve ways its record could be wrong, most of them a file that fails to load and reads as "never happened".

## Pick up next time

- **User decisions, asked as one batch:** whether T-448 and T-451 (and the PM desk code, still off) ride in the next image; whether to switch the PM desk on; the T-439 departures; the smaller rulings in the batch.
- **2026-12-17, 10:27 CT:** read the first run of `paper-sha-8de0febe`. If clean: switch on T-433 with one DRILL email, then the approved T-442 + T-445 deploy that afternoon.
- If the user has not answered, build that image from `cafc0009`, not from main: main holds T-448, T-450 and T-451.
- Before the PM desk gets a paper account, `pm_constructor` must read the record: it would go on trading a paused or stopped desk.
- `t439-fiscal-quarter` (`e3716e00`) waits for the re-pin.

## Subagents invoked

- Builders for T-447, T-449; one independent reviewer for T-448 and two rounds on T-450, which changed the design of T-450.

## Files touched

```
paper_trader/{pm_desk_step,forward_limits,cloud_state,clock_census,event_shadow_book}.py
intelligence/pm_desk/{pm_adapter,pm_book,pm_service}.py, scripts/{run_pm_desk,run_rule_book,run_paper_cloud_day}.py
scripts/t447_bet_candidates.py, config/{pm_desk,honest_n_trials}.json
docs/Sources/prereg_{bet_candidates_t447_2026-12-16,pm_desk_scorecard_2026-12-07}.md
docs/Measurements/2026-12/{bet_candidates_t447,fundamentals_lag_census_t439}_2026_12_16.md
docs/State/{TASK_LEDGER,CURRENT_STATE,health_check,forward_plan}.md, docs/Core/execution_manual.md
```
