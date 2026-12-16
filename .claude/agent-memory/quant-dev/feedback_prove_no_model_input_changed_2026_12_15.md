---
name: prove-no-model-input-changed
description: How to prove a change to a reported artifact does not reach any model prompt or score (no cohort boundary needed) — drive main() on both trees and compare every prompt; plus vacuous exit-code locks and docs that pin a defect
metadata:
  type: feedback
---

To answer "does any prompt or score read this file?", a grep is a lead, not proof. Three layers, all cheap
(about 1 minute each): (1) an audit hook (`sys.addaudithook`, event `open`) loaded as a pytest plugin, naming
the caller of every open of the file across the consumer suites; (2) drive the real `main()` for several
sessions on a `git archive` of main AND of the branch with recording fake models (constrained, watchdog,
event, scan, and the agentic arm with every tool executed), then compare prompts, orders, exit codes and a
hash of every file written; (3) a canary slice with absurd values that must never appear in a prompt. Run main
twice as the control: the watchdog prompt and the news panel carry wall-clock stamps and differ against
themselves. Keep synthetic price moves under about 5 %, or the price-basis guard stands the book down (exit 70).

**Why:** a changed model input needs a recorded cohort boundary (config/information_cohorts.json) BEFORE a
deploy; T-401's refresh needed a yes or no that could be trusted.

**How to apply:** any change to a file under data/state. Two traps found beside it: an exit-code-only lock can
pass for another reason (the fake fetch was still failing when the "target exists" guard was tested — make
everything else healthy and assert the message); and operational docs can PIN a defect as "EXPECTED-WRONG"
(the reset runbook's check_sims.py), so grep docs/Sources for the old numbers when fixing one.
Related: [[t401-live-book-marks-and-mirror]], [[feedback_reversion_harness_and_worktree_bash_2026_11_12]].
