# Session Summary: 2026-12-01 → 2026-12-03 (director)

## What was worked on

- **The information path, deployed and verified.**
  - T-419: the FRED rate path is current and the event desk accepts replies. It was deployed 12-01 to `paper-sha-4350439e`.
  - First cloud read on 12-02: PARTIAL. The readers still saw the 11-18 rate path, because the fresh fetch lands after them.
  - Second read on 12-03: PASS. T-419 is done, and cohort `rates_and_events_working` is stamped from 2026-12-03.
- **T-422 + T-425 + T-426 deployed on the user's word** (2026-12-03, about 13:30 CT) to `paper-sha-1e9be9c1`:
  - T-422: the event interpreter reads the press-release exhibit (prompt v3).
  - T-425: the never-fed damped-offense book is retired.
  - T-426: the analyst eval's recalibration is point-in-time.

  New revisions: cloud-day :44, offense-sso :26, ai-trader :14. Rollback: :43 / :25 / :13. The image was verified from inside, and the drift check read "No drift." The deploy waited about 2.5 hours on Docker Desktop's admin-password prompt after a restart.
- **Merged:** T-426 (`b9e56059`) and T-427 (`e69e19c2`; a reply cut off at the cap is labelled `invalid:truncated` and stop_reason is recorded).
- **Fixed:** a Kalshi test time bomb (`1e9be9c1`).
- **Housekeeping:**
  - 21 worktrees' unique files archived to S3.
  - 16 held worktrees removed on the user's yes ("AS LONG AS you think it is completely safe") after every check passed. Free disk went from 8.5 to 14 GiB.
- **Dispatched:**
  - T-428: three cry-wolf cloud-census MISSes, and a plist test that fails outside main.
  - T-429: T-427's label applied to the other model callers. Built as `b2950900`; a review by execution is running.

## What was decided

- **Deploy timing.** The T-422 + T-425 deploy was HELD from 12-02 to 12-03, under the user's own condition: the check must read clean first. Deploying on 12-02 would have made 12-03 the first day of two cohorts at once.
- **Deploy image pinned before T-427.** The deploy image was built from `1e9be9c1`, which comes before the T-427 merge, so the user-approved deploy carried only what was approved. T-427 rides a later image.
- **Exhibit cohort boundary.** It is the first run whose arm can query a v3 call, not the first run on the new image. The pulse runs the agentic arm (step 1) before the event interpreter (step 3).
  - Announced as 12-05, then corrected the same day to **Monday 12-07**, because 12-05 is a Saturday (`81dae2ee`). No row's label changes either way.
- **Worktree removal criteria** (all required):
  - nothing references the folder (launchd, cron, processes);
  - every file is in git or the verified S3 archive and unchanged since;
  - uncommitted edits are saved as WIP commits on their branch;
  - every head is on a branch;
  - symlinks are proven not to be followed, by a drill on a throwaway repo and by main's `data/` being identical before and after.
  - The locked T-427 builder worktree is the harness's to clean; the janitor checkout stays.
- **Next user decision prepped:** raise the constrained analyst's output cap from 1,500 to 3,000 tokens. Default YES, with a stamped control-arm boundary.
  - 5 of 78 replies since 08-14 were cut off and voided.
  - The cost is under $0.15 a month.
  - It removes the 1,500 vs 3,000 output-budget confound between the arms.

## What was learned

- **A weekday check belongs on every cohort date.** Paper schedules run MON-FRI, so "the next run" after a Friday is Monday. I announced a Saturday boundary and caught it only when scheduling the read.
- **`cmd | tail -1` hides a failing exit code.** I committed ledger rows while the trials check printed FAILED (`5e93feaf`), then fixed it in a follow-up (`3e88e40e`). Gate on the command's own exit code, never on a piped tail.
- **A fixed calendar date in a fixture is a time bomb.** The Kalshi resolver's 30-day stale hold silently changed what a two-run lock tested once the fixed close aged past it. Use dates relative to now.
- **The cloud census has reported three structural MISSes on every run.**
  - `fleet_mirror_slice_rolled` reads a snapshot through the dated-rows shape.
  - `janitor_ran_nightly` and `similarity_panel_refreshed` watch laptop-only files.
  - A daily false alarm trains readers to ignore the line (T-428). One of the three is a TRUE miss on the laptop: the similarity panel has not been refreshed since 2026-08-15 (no consumer).
- **After a restart, Docker Desktop can sit on a privileged-port-mapping password prompt.** Only the user can clear it. Check `pgrep -fl osascript` for the prompt before assuming the daemon is merely slow.

## Pick up next time

- **2026-12-04 10:23 CT: first-artifact check of the deploy.**
  - EVENT-FEED `exhibits=read:N` with N > 0.
  - A v3 row with `input_version` and chars_read > 0.
  - Event spend inside the $20 line.
  - No `book_damped_offense_rolled`, four LIVE-BOOK lines.
  - `eval_method_version` t426/v2.
  - Accounts 1 and 3 trading unchanged.
- **2026-12-07 10:27 CT: stamp read for `rates_and_events_exhibit`.** The arm must have read at least one v3 row dated before the run.
- **T-429:** act on the reviewer's verdict, then merge via `_director_tools/merge_one.sh`, outside the launchd windows. The builder's open question (stop_reason on kept event_calls rows) is answered NO: the scored ledger stays unchanged.
- **T-428:** the builder is running; it needs a review by execution, then a merge.
- **User decisions open:**
  - the analyst cap (default yes);
  - account 2 (unsure);
  - Alpaca's terms (the user is reading them; existing collection continues; T-423 is blocked);
  - Kalshi's terms (reading; no new collection).
- No pre-registered test is in flight. The free research lines are closed (11-19), and the next ones wait on the terms decisions.

## Files touched

```
config/information_cohorts.json, config/honest_n_trials.json
docs/State/{CURRENT_STATE,TASK_LEDGER,health_check}.md
Archive/worktree_archives_2026_12_02/README.md
tests/test_archive_kalshi_series.py, tests/test_archive_altdata_prediction_markets.py
(merged) intelligence/analyst/*, intelligence/event_call/*, paper_trader/{intel_pulse,live_books,clock_census,cloud_state,source_register}.py
```

## Subagents invoked

- **Builders and reviewers for T-426 and T-427.** Each review was by execution and found real defects:
  - T-426: look-ahead remained in two paths.
  - T-427: a whole reply at max_tokens must stay a note.
  - Both were fixed in follow-up commits before merge.
- **T-429 builder** (`b2950900`): one shared rule across six callers; 36 new tests; 16 of 16 reversions caught. Reviewer running.
- **T-428 builder:** running.

## Evening addendum (2026-12-03, 22:15 CT)

- **T-428 MERGED `3edf70ba`** (6,919 passed, 0 failed) and **T-429 MERGED `58fa0e8d`** (6,844 passed, 0 failed), each after a review by execution. The "pick up" items above for both are done.
- **The user said YES to both batched questions.**
  - The next image (T-427 + T-428 + T-429) deploys on 2026-12-04 afternoon, after the 10:23 check reads clean.
  - The constrained analyst's cap goes up: "especially 2. we could raise it even more".
- **T-430: both analyst arms to 4,000 tokens, matched. MERGED `0ae4cb95`** (6,969 passed, 0 failed).
  - The director's reading of "more" came from 78 cloud days per arm:
    - above ~3,000 the constrained arm gains nothing (its longest complete reply is ≈ 1,450 tokens);
    - the agentic arm's longest is ≈ 2,200 of its 3,000;
    - so both arms go to 4,000, and the watchdog and event interpreter keep 1,500.
  - Review by execution: APPROVE WITH REQUIRED FIXES (a malformed cap failed silently; the agentic arm's refusal under its own cap was unlocked), then the round-2 fixes, then a delta APPROVE.
  - It rides the same image.
- **Learned:** a lock on two values that are equal by design cannot see a swapped wiring between them. Drive the test with deliberately different values (my swapped-key mutant survived round 1 for exactly this reason).
- **Pick up next:**
  - 2026-12-04 07:17: T-428 on the laptop.
  - 10:23: the first artifact of `paper-sha-1e9be9c1`.
  - 13:07: the next-image deploy, if 10:23 reads clean.
  - 2026-12-07 10:27 / 10:33: the exhibit stamp and the new image's first artifact (`max_output_tokens` 4000 in both raw files, `stop_reason` in the raw files, the cloud census `host: cloud`).
