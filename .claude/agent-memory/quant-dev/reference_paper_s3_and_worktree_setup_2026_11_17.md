---
name: paper-s3-and-worktree-setup
description: Paper-fleet S3 facts for read-only work (prefixes, no versioning, ETag=md5, what writes the book keys) and two worktree setup steps (branch from main; the data layout script) — 2026-11-17
metadata:
  type: reference
---

- Bucket `archondex-results-407539788432`, profile `archondex`. Account prefixes: `paper_state` (account 1,
  trend_sleeve — ALSO holds every `book_*.json` live book), `paper_state_offense_sso` (account 2),
  `paper_state_ai_trader` (account 3). Only account 1's own run (`CloudState.push`) writes the book keys.
- The CLI user CANNOT read versioning (`s3:GetBucketVersioning` / `ListBucketVersions` denied) and
  head-object shows `VersionId None` → treat the bucket as UNVERSIONED: an archive copy is the only rollback.
  Single-part objects: ETag == md5, so `head-object` verifies an upload/archive without downloading.
- Account 1 runs `cron(45 9 ? * MON-FRI *)` America/New_York (schedule `archondex-paper-daily`, job
  `paper-cloud-day`, per `scripts/deploy_paper_cloud_trigger.sh`); objects land ~09:48 ET. A write to a
  book key while a run is between its pull and push is overwritten by the run.
- AWS CLI 2.34 here: `s3api put-object --if-match <ETag>` (412 on mismatch), `copy-object
  --copy-source-if-match` + `--if-none-match '*'`, `get-object --if-match` all exist — use them for
  any propose-first S3 apply. `batch list-jobs --filters name=JOB_DEFINITION,values=<name>` returns
  jobs of EVERY status and every revision — filter the statuses client-side and refuse on anything
  not SUCCEEDED/FAILED. Do NOT add `--job-status` to it: Batch REJECTS the pair ("job status are
  not applicable when ListJobs filters are specified"; the reviewer, by execution, 2026-11-17).
  CORRECTION: I first wrote that the status is "ignored", reading `aws batch list-jobs help`, which
  says so — the API's actual behaviour is a rejection. Trust an execution over the help text.
- **NEVER run the daily `main()` (or any sim) in a worktree whose `data/` links into main**:
  `eval_harness.py:35`, `event_service.py:30`, `thesis_desk.py:25`, `thesis_scan.py:36` write
  `ROOT/data/intel/...` ignoring `root=` — a reviewer overwrote main's `analyst_eval_summary.json`
  that way (2026-11-17) and failed the merge gate. Drivers/sims/mutation runs go on a `git archive`
  copy with no `data/`; for the full suite make the worktree's `data/intel` a REAL dir (move the
  link out, link only history/news_panel/probe).
- Worktree setup: the harness may hand you a worktree at an OLDER commit than the brief names — check
  `git merge-base --is-ancestor <named> HEAD` and `git checkout -b <branch> main` if needed. Before the
  full suite, `bash /Users/jacksonmurphy/Dev/_director_tools/wt_data_layout.sh <worktree>` (no data/ at
  all otherwise; edge-registry tests fail on a missing `_merge_meta.json`).
