---
name: t401-live-book-marks-and-mirror
description: What price a live book is marked at (intraday ~09:47 ET bar, never persisted), how to recover it exactly from the book file (end-state pin), and the fleet-mirror traps (pre-trade positions, in-place OrderRecord mutation, swallowed NameError) — T-401, 2026-11-17
metadata:
  type: project
---

**Live-book marks (account 1, `paper_trader/live_books.py` via `run_paper_cloud_day.py`):** the books
are marked at `fetch_daily_closes(...).iloc[-1]` UNTRIMMED, i.e. the vendor's forming bar when the 09:45 ET
run reaches them (~09:47; 48/48 sat inside Yahoo's day range, usually within ±1% of the open). The family
trackers' `closes` are the PRIOR-day close (trimmed `< today`) — the two never match. No book price is
persisted except `last_px` (from 2026-11-16). No on-disk price file covers November 2026 (newest MTUM on
disk: data/research/b9/inputs/yf, ends 2026-06-30).

**Exact recovery from the record (`scripts/derive_live_book_closes.py`):** replay from inception with the
real `LiveBook._step`, solve one 4-dp price per day so each recorded nav reproduces (4-dp navs: tolerance
5.5e-5). Day 1 bounds shares×price only to ±$0.34 → 40–50k (k, price) starts; a k=1 family reproduces
EVERY nav, and same-k paths are SHIFT-INVARIANT (all prices +δ, cash −kδ). Only the recorded END STATE
(side shares + cash to 4 dp, and `last_px`) pins the level — tick-roundness alone cannot. Cost 13–30 s per
book → tests in the `slow` tier. It proves prices = what the record implies, never that the record is
true: always run a second-source range check.

**Fleet-mirror traps (`scripts/run_paper_cloud_day.py` block 11):** `broker_positions` is captured once
BEFORE trading; `OrderRecord`s are MUTATED in place by later polls, so snapshot `filled_qty` at the
capture (`filled_at_capture`) and add only fills since. The `json` NameError lived inside
`except Exception` for the mirror's whole life — a `symtable` walk (implicit globals not on the imported
module or builtins) found exactly that one name in the 1,800-line driver: zero false positives, cheap lock.

**Review round 1 (2026-11-17) — what I missed, so I don't again:** (a) a new formula needs a
REVISION MARKER on what it writes: the first post-deploy day compared my slice with an old-arithmetic
one (−1,656.02, no reason) → `mirror_rev`; (b) "positions = capture + journal fills since" double
counts a fill that lands INSIDE the capture (between the poll and `list_positions()`) → re-read the
broker after trading and withhold on disagreement; (c) 5 of 16 reviewer mutations survived because I
locked happy paths only — every sign, every copy-vs-alias, every refusal branch needs its own lock
(drive a SELL, a partial, a mutated live record; monkeypatch `_starts` to the true start so a
refusal test is fast). The scheduler's `sleep_fn` is injectable — wrap `drv.PaperScheduler` in tests
or a resting-order world costs 16 s.

**Refresh round (2026-12-15) — what three reviews and 28 mutants still missed:** run the new code over
EVERY account's whole real journal, not the account the defect was found on. Account 3 (shorts, daily
round trips) has a net basis at or below zero on 23 sessions; the driver's `basis if basis > 0 else None`
turned a closed winner into exactly the cap (a plausible number) and a short into a false null. Gate on
"does the journal hold a priced fill", never on the sign. Validate a reconstruction of the OLD arithmetic
against the few real slices kept (fixtures 11-17, 12-03) before quoting it for other days: the slice is
ONE overwritten S3 object, and the CLI user cannot read CloudWatch logs. The broker tier reference is
equity minus each account's OWN starting offset (90,000 for account 1; 90,021.55 for account 3).
Positions are marked at the PRIOR close, so a same-day buy carries that day's move as error for one day.

**Why:** T-401 (2026-11-17). **How to apply:** before reusing a "close" from any paper artifact, check
which bar it is; before restating a book, re-derive from a FRESH copy if its md5 changed (a run appended a day).
Related: [[feedback_reversion_harness_and_worktree_bash_2026_11_12]].
