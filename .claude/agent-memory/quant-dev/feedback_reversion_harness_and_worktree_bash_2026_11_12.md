---
name: reversion-harness-and-worktree-bash
description: How to prove locks by reversion without touching git (mutate-run-restore harness printing the first E-line, run bytecode-free: a stale .pyc made one mode bite on another lock's tests), and the worktree-isolation bash refusals
metadata:
  type: feedback
---

Prove every lock by REVERSION with a scratch harness: for each mode, replace one exact source string
(assert count == 1), run only the locking tests via `python -m pytest -q -p no:cacheprovider <ids>`,
require a non-zero exit, restore the original bytes and assert the md5 matches. Print the FIRST `E ` line,
not the summary: it shows whether the test caught it or an unrelated crash/rail did (on T-387 one mode was
caught by the test, not the rail I meant to prove — the summary line alone hid that).

**Why:** a lock that passes under its own reversion is vacuous; and "it failed" is not "it failed for the
intended reason" (the user's standard: reversion-proven locks, honest about which rail fired).
**How to apply:** keep the harness in the scratchpad (no git stash/reset needed); report each mode with
its failure line.

Worktree-isolated bash: commands chaining `git` with `;`/`&&`, `ls` of main-tree paths inside a git
compound, or Python heredocs naming main-tree paths alongside git were REFUSED as "too complex to verify".
Use separate plain `git` calls run from the worktree, and write Python to the scratchpad and run it by path.
Also refused (T-391): `cd <wt> && cat >> doc.md <<'EOF'` (append a doc via heredoc) and `mkdir -p … && cat > … <<EOF`
— use the Edit/Write tools for doc appends. A scratch script named `numbers.py` shadows the stdlib `numbers` and
breaks `import numpy` (circular-import error) — never name scratch files after stdlib modules.
A table-driven harness (MODES = [(name, file, old, new, [test ids])], `-x`) scaled to 20 modes cleanly; one mode was
caught by a DEEPER rail (the write path's own validation) than the one targeted — report it as such.

**When the reverted code WRITES INTO THE CHECKOUT, revert in a `git archive` copy (2026-11-19):** a
reverted writer writes `data/` and tracked docs (docs/State/performance_digest.md) into whatever tree runs
it, and `rm` is denied — so commit first, `git archive <sha>` into the scratchpad, run the table-driven
harness THERE (control run before and after). Same trick for a "production shape" check: drive the
baseline and the fix with root = the copy itself and byte-compare what each wrote. The privacy plugin also
refuses Bash naming `scripts/archive_positioning_t136.py` and `intelligence/event_call/eightk_{feed,body}.py`;
a scratch pytest file that imports the module and prints `inspect.getsource` lines matching a regex is
the sanctioned way to survey their write sites.

T-412 (2026-11-20): `cd <wt> && python3 - <<EOF` that WRITES a file outside the worktree (a scratch
harness) was refused; a plain `cp <wt file> <scratch file>` and the Edit tool on scratch files were fine.
A harness mode can be VACUOUS when two independent guards protect the same property (removing one
`continue` changed nothing because the verdict was already in the OK set) — re-aim it at the other guard.

**Run the harness bytecode-FREE: `python -B` + `PYTHONDONTWRITEBYTECODE=1`, in a fresh copy (T-452
review, 2026-12-21).** CPython validates a `.pyc` by the source's mtime in WHOLE SECONDS plus its size.
Two mutations of the same file that change its length equally (dropping `"Condition", ` vs
`"NotAction", `, 13 chars each), written within one second, make the second run reuse the FIRST
mutation's bytecode. Mode F4f "bit", but on F4d's tests. Same-length swaps (`> 1` → `> 2`) are at
risk too. The tell: a mode fails tests that belong to a DIFFERENT lock. List which tests failed per
mode, never only the count.

**A CLI-level lock must ISOLATE its class (T-392b, 2026-11-12):** a reversion of the new `--check` gate
(exit on `changes_file` only) was NOT CAUGHT at first — the planted anchor held only the pairs row, so the
CLI (which imports all 27 modules) exited 1 on 26 unrelated additions whatever the gate did. Fix: build
the fixture so every OTHER class is clean (a full CLI sync first, plus a positive-control `--check` exit 0),
then assert the exact class line and `"WOULD CHANGE" not in stdout`. An exit code is evidence only when
nothing else can produce it.
