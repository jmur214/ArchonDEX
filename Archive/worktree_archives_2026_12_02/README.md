# Worktree archives — 2026-12-02

**Why:** the laptop froze and restarted twice (kernel watchdog panics, 2026-12-01 afternoon and 2026-12-02 03:07). Both times the disk was nearly full during heavy test-suite runs. The user approved housekeeping on 2026-12-01. Leftover worktrees whose files exist nowhere else are archived first ([NN-ARCHIVE]), then removed.

**Where:** `s3://archondex-results-407539788432/archive/worktrees_2026-12-02/<worktree>.tar.gz`. Next to each sits `<worktree>.census.json`: the list of its unique files, its uncommitted edits, branch and head.

**What "unique" means:** an untracked or ignored file that is not byte-identical (md5) to the file at the same path in the main checkout. Regenerable caches (`.hypothesis`, `__pycache__`, `.pytest_cache`, `*.pyc`) and symlinks are not archived; each worktree's `data` entry is a symlink to main's `data/`. Census script logic: `wt_census.py` (director scratch). The rules are as stated here.

**How each copy was verified:** the tar.gz was streamed to S3 while recording the md5 of the bytes sent. The object was then downloaded again, its md5 compared, and `tar -tzf` checked to list exactly the census file count. Every row below passed both checks.

**Branches are never deleted.** Removing a worktree keeps its branch. The commits of the three detached heads (`1d52829e`, `042d5ef5`, `edca72b8`) are each on at least one branch.

**Restore:** `aws s3 cp --profile archondex s3://archondex-results-407539788432/archive/worktrees_2026-12-02/<worktree>.tar.gz - | tar -xzf - -C <a checkout of the branch>`

## Archived (21)

| worktree | branch @ head | files | unique bytes | md5 of the .tar.gz | uncommitted edits |
|---|---|---|---|---|---|
| `agent-a08b9946cbd415bd7` | `worktree-agent-a08b9946cbd415bd7` @ `0ffbd4c1` | 1 | 0.0 MB | `f9223c33cf8b506ab68599e5ea8c1be3` | 0 |
| `agent-a18f7db7c35d30253` | `fix/t315-static-leverage-cost-t399` @ `042d5ef5` | 17 | 0.2 MB | `b1546b4b37ef56222222d13e868494a5` | 0 |
| `agent-a47e8c7870f99f4f9` | `research/odd-lot-tenders-t395` @ `310adfe8` | 3058 | 15.2 MB | `a7a0126c7b89322347ed4bff64deb1c3` | 0 |
| `agent-a49f109a360887aff` | `worktree-agent-a49f109a360887aff` @ `464b9569` | 1 | 0.0 MB | `bb39cac9703cd9017bce6c5dfd692efe` | 0 |
| `agent-a4f4830cb5fb16aad` | `feat/cutover-guard-switch-on-t388` @ `ed225e47` | 1236 | 89.5 MB | `570ce862d8a395f9cb5be1adbeccb165` | 0 |
| `agent-a54e66fe284ca7e7d` | `research/stacked-trend-overlay-t398` @ `cb02bb26` | 93 | 10.0 MB | `6a3c8d9a15ef7b64ae179ca423ec0a0a` | 0 |
| `agent-a5e8ffc7fc694fd5c` | `worktree-agent-a5e8ffc7fc694fd5c` @ `dd647935` | 1 | 0.0 MB | `ac2fb9d8b0a45e649413c0130fc6639f` | 5 |
| `agent-a6141fd74f545cc35` | `worktree-agent-a6141fd74f545cc35` @ `b5a6a5d8` | 1 | 0.0 MB | `eccb99bddfa24ff610e45096b8fb11fb` | 0 |
| `agent-a62bf3ef7547c4b13` | `review-l4` @ `2c586c49` | 3 | 0.0 MB | `93ecfc05929e6775567492d43573b2bb` | 0 |
| `agent-a6d5e4942e16b1bb2` | `research/lazy-prices-repair-b6` @ `e23b6c49` | 1964 | 1103.5 MB | `c897bece11d64d4c0cc0a05b5e1c61b4` | 0 |
| `agent-a75b2661740803404` | `HEAD` @ `042d5ef5` | 42 | 0.5 MB | `fde586802e8e9ad3a83726ec25c23825` | 0 |
| `agent-a80983122458425f1` | `worktree-agent-a80983122458425f1` @ `3c12f85c` | 1 | 0.0 MB | `152e07cb41bc782322c8a94558320c96` | 0 |
| `agent-aa4ddacbaef3725c9` | `fix/corporate-action-feed-2026-11-10` @ `0def35dd` | 1 | 0.0 MB | `1fb285cdc19c0b589903f1f4bc4f35ba` | 1 |
| `agent-ab72adea878977ec6` | `worktree-agent-ab72adea878977ec6` @ `41f1af12` | 1 | 0.0 MB | `f050ffad0c75f69381abc76b8e3fcd9c` | 0 |
| `agent-af7c67b1dd11f03f0` | `HEAD` @ `edca72b8` | 1031 | 108.9 MB | `dc5a7cd8ca17f9bd6bdbfe62ddf607d2` | 0 |
| `trading_machine-agent-a` | `research/b1-stale-files-note` @ `74bbec5b` | 1867 | 1545.0 MB | `cadeb73c833e7dda3a9d0b667d7cbfbe` | 0 |
| `trading_machine-agent-b` | `docs/wash-guard-docstring-record` @ `affd4aa1` | 77 | 8.2 MB | `c9f38849a255690024fc2a26c675889f` | 1 |
| `trading_machine-agent-c` | `fix/t195-harness-fail-closed` @ `2db0ed0d` | 67 | 2.0 MB | `07eeda47b5f63ea80a0b8dc06c588d7f` | 0 |
| `trading_machine-agent-d` | `fix/referee-census-fail-closed` @ `4ac947f8` | 21109 | 334.3 MB | `e9e5f02e6d3c633b5d297f0bcd3933dc` | 0 |
| `trading_machine-agent-e` | `fix/te-vacuous-zero-and-loc-status-t364` @ `10ad0b5f` | 42 | 6.5 MB | `9de866ffbca1ff5e7db161d0b112e936` | 0 |
| `agent-a3e76174a745f452c` | `HEAD` @ `1d52829e` | 1 | 0.0 MB | `9f37d4c0651d53daaf23a24f0c366e48` | 0 |

## Removed on 2026-12-02 (finished tasks; the only unique file was an empty `evolution.log`, now archived)

`agent-a08b9946cbd415bd7` (T-424, branch kept unmerged), `agent-a3e76174a745f452c`, `agent-a49f109a360887aff` (T-426 reviewer), `agent-a6141fd74f545cc35` (its `data` symlink was moved aside first, so the link was never followed; main's `data/` held 29 entries before and after), `agent-a80983122458425f1` (T-426, merged `b9e56059`), `agent-ab72adea878977ec6` (T-422, merged `709628d0`), `agent-ade4883c0babbc176`. Each was removed with a plain `git worktree remove`, without force.

## Kept, waiting on the user's word

The other 15 (`agent-a18f7db7c35d30253`, `agent-a47e8c7870f99f4f9`, `agent-a4f4830cb5fb16aad`, `agent-a54e66fe284ca7e7d`, `agent-a5e8ffc7fc694fd5c`, `agent-a62bf3ef7547c4b13`, `agent-a6d5e4942e16b1bb2`, `agent-a75b2661740803404`, `agent-aa4ddacbaef3725c9`, `agent-af7c67b1dd11f03f0`, `trading_machine-agent-a` … `-e`) hold real unique files or uncommitted edits. Removing them needs `--force`, which deletes those local files (archived above). That is a deletion, so it is propose-first.

## Removed on 2026-12-03, on the user's word

The user said yes on 2026-12-03 ("yes you can clear AS LONG AS you think it is completely safe"). The 15 kept above were removed, plus `agent-ae2050e7a9e0c6bdc`, the T-427 reviewer's detached checkout at `6a7afaf5`, which is on main and holds no unique file. Each check below was run first; every one passed.

- **Nothing points into them.** No launchd plist, no crontab entry, no process with its working directory inside. The only plist paths into a worktree are the janitor's and director-pass's, into `trading_machine-janitor`, which stays.
- **Nothing in them is only there.** Each walk listed every untracked and ignored file, skipping caches and symlinks. Each file was in the S3 archive's census and unchanged since the upload, or it was byte-identical (md5) to main's file at the same path. Zero files were new or changed after the archive, in all 16.
- **The edits are kept as commits.** Uncommitted edits matched each census exactly, and were saved as WIP commits on their own branches:
  - `worktree-agent-a5e8ffc7fc694fd5c` @ `b64a3127`, 5 code files;
  - `fix/corporate-action-feed-2026-11-10` @ `c347ce73`, performance_digest.md;
  - `docs/wash-guard-docstring-record` @ `7953ae23`, janitor_report.md.
  They were scanned for secrets first, and none were found.
- **No commit is lost.** Every head, including the three detached ones, is on at least one branch. All 716 branches are byte-identical before and after.
- **No symlink was followed.** Each worktree's `data/` holds about 800 symlinks into main's `data/`. A drill on a throwaway repo proved this: removing a LOCKED worktree with symlinked directories, symlinked files and an untracked file leaves every link target intact and keeps the branch. Main's `data/` was 32,317 files and 10,286,388 KB before and after.

Free disk went from 8.5 GiB to 14 GiB.

**Still present:**
- `agent-ac16388efe0dcfd43`, the T-427 builder, merged. It is locked by a live Claude Code process (the harness), so the harness owns its cleanup.
- `trading_machine-janitor`, the janitor's checkout, which launchd runs nightly.
