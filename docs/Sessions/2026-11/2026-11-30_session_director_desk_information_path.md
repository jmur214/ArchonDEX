# Session Summary: 2026-11-20 → 2026-11-30 (director)

## What was worked on

- **The user's "work like a trade desk" direction (11-20).** T-410 (an untested-ideas census, options-forward) and T-411 (a trade-desk gap analysis) were delivered. The desk's week 1 became T-412: information the system collects reaches the decisions it was meant to inform, with a source register on every heartbeat. It was built, reviewed by execution, merged (`09ce8d3`) and deployed on the user's word to `paper-sha-ccfcbfc` (cloud-day :42, offense-sso :24, ai-trader :12; rollback :41 / :23 / :11).
- **The real-money home study (T-409)**, frozen, run twice to identical results, and reconciled with T-396.
  - Decision A: leave the robo program without selling (small, reliable).
  - Decision B: 2× in the Roth on a lifecycle glide is +0.21 to +0.36 log over 1×, with an 11–24 % chance of ending behind. The gate cannot certify it (t 1.50 against 2.96): a belief option, the user's call.
  - T-396's contribution-stream arithmetic was the error, and that note is superseded in part.
- **Free research and data:**
  - T-413 (earnings options) and T-414 (stacked index premium) closed unrun on review.
  - T-415 (the earnings-week basket) is blocked on paid data.
  - The options archive went live on the laptop (T-416, 49 names, about 1 MB a day), plus a midday capture (T-418) because XSP's closing quote is too wide to price.
  - T-420 (weather markets against free forecasts) and T-421 (contribution timing) closed unrun.
- **T-419, the information-path fixes.** T-412's first artifact (11-25) was partial, and the source register exposed four faults. Fixed on a branch through three build rounds and two reviews by execution; a delta review was in flight at the end of this summary. NOT merged.

## What was decided

- **Merged by the director:** T-412, T-416 and the T-420 note, through the gate with the full suite.
- **Pushes:** under the 10-22 delegation; the pre-push check was corrected to scan added lines only and to actually stop on a hit (an earlier form printed "STOP" and pushed anyway).
- **T-412 redeploy:** on the user's word.
- **No rollback after T-412's partial first artifact.** Trading was unchanged and every fault sat in a report-only path; a rollback would only have removed what worked.
- **The event interpreter's fence fix must not deploy alone.** On replay, 33 of 134 accepted predictions stated a band but would have been scored one-sided. Since the forward ledger was empty, the prompt and schema moved to v2 at no continuity cost: the statement must equal the sentence its resolver scores.
- **The eval step gets a NumPy isotonic regression, not scikit-learn in the lean image.** It is identical to scikit-learn to 2.2e-16 on 41,138 cases, and the analyst record's numbers did not move.
- **BBB credit spread (no recoverable deep history):** a nightly STATEMENT, not a nightly failure. The series is local-only and feeds no headline metric.
- **T-420 closed unrun.** On the best public measurement (7,590 city-days, Crosier 2026) Kalshi's price beats the National Blend of Models, so a rule betting on the forecast bets on the less accurate side.
- **T-421 closed unrun.** T-250 had already measured the same window on SPY 1994–2026, and no result would change the owner's action (invest when the money is there).
- **Kalshi's Developer Agreement is an OWNER decision.** It restricts storing API data to a member's own trading, and the project archives about 5,000 markets a day. No new Kalshi collection is added until the user rules.

## What was learned

- **A client-identity change hits every host.** My 11-17 privacy fix replaced the User-Agent everywhere, FRED's edge refuses that shape of name, and `fred_rate_path` died 11-18. I read "TimeoutError" as a slow site and called it a blip for twelve days. Measure with two requests that differ only in the suspected field before naming a cause. (Memory: `feedback_client_identity_change_verify_every_host_2026_11_30`.)
- **A new instrument makes old faults visible; it does not cause them.** The eval summary had been dead since 2026-09-04, and the field cap had voided notes since September. Both were first blamed on the newest deploy. Check the history before attributing.
- **"Untested" needs a concept search, not a one-phrase ledger grep.** T-421 was dispatched as new when T-250 had measured it in June; the reviewer caught it. Also ask first whether any result would change an action.
- **A file re-uploaded daily looks alive.** The cloud eval summary carried a fresh S3 timestamp every day over September's content. The consumer must read the content's own date and status; it now does.
- **On the 289 analyst predictions that resolve, the analyst scores slightly worse than its base rate** (the reviewer's run on a saved copy, `diff_ci_low` about −0.065). The official number comes from the first cloud run after T-419 deploys.

## Pick up next time

1. **Read the T-419 delta review.** On APPROVE, merge through `_director_tools/merge_one.sh` and put the deploy to the user (default yes). After deploy, read the first artifact on account 1:
   - the `EVAL resolved=` line with ≥ 289 resolved;
   - `analyst_eval_summary.json` with `status: ok` and `as_of` = the run date;
   - `EVENT-FEED ok>0` and the first `event_calls.jsonl` row (prompt `event_interpreter/v2`, schema `event_call/v2`, each prediction with a `claim`);
   - `fred_rate_path` off the stale list;
   - the census `eval_scored_when_due` ADVANCED.
   
   On the laptop: `credit_oas` with the BBB statement and exit 0.
2. **The user's batched decisions:**
   - the Kalshi terms;
   - widen the options archive;
   - the press-release exhibit for the filing reader;
   - the forecasting scorecard;
   - account 2's reset (on hold);
   - clearing the finished worktrees.
3. **A follow-up task for the analyst record's shapes** (7 zero-day windows, 4 stated magnitudes never scored), and the bootstrap health row (a short-series zero result; the block-length wording against `CLAUDE.md`, propose-first).
4. **Keep a pre-registered test in flight.** None is: the free avenues found on 11-30 were closed on evidence (T-420, T-421), and what remains needs the user's word.

## Files touched

```
docs/State/TASK_LEDGER.md, docs/State/CURRENT_STATE.md, docs/State/health_check.md,
config/honest_n_trials.json, README.md, docs/Core/execution_manual.md,
scripts/run_options_intraday.sh, scripts/launchd/com.archondex.options-intraday.plist,
scripts/launchd_canon.py, tests/test_options_intraday_wrapper_t418.py,
tests/test_alarm_channel_2026_09_16.py,
docs/Sources/design_note_weather_markets_t420_2026-11-30.md (merged from its branch),
the T-409 / T-410 / T-411 / T-412 / T-413 / T-414 / T-415 / T-416 documents (merged earlier in the span)
```

## Subagents invoked

- **T-419 builder:** three rounds; a worktree branch, not merged.
- **T-419 reviewer by execution:** APPROVE WITH REQUIRED FIXES. It also disclosed that it ran two shell searches over the protected archiver file through a filename pattern; no address was printed.
- **T-419 delta reviewer:** running.
- **T-420 researcher:** closed unrun, merged `2ed115f`. Two citations re-read by a second fetch agent and the Developer Agreement text by the director.
- **T-421 builder** (a DRAFT prereg and code on synthetic data) and **reviewer** (NOT READY; it found T-250). Closed unrun; the branch kept unmerged at `230d63a9`.
- **Earlier in the span:** the T-409 / T-410 / T-411 / T-412 / T-413 / T-414 / T-415 / T-416 builders and reviewers.
