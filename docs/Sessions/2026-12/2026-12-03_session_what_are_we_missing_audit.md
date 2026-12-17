# Session Summary: 2026-12-03 — owner-commissioned "what are we missing" audit

## What was worked on

- A read-only audit answering the owner's question: why can the machine not beat the S&P 500 when human traders can? Five independent reviewers (gates, kill record, coverage, portfolio construction, AI track) plus power arithmetic and code spot-checks by the session author.
- Output: `docs/Audit/what_are_we_missing_audit_2026-12-03.md`.

## What was decided

- Nothing. Every proposal in the audit is propose-first (referee, paper path, `[NN-AI-GATE]`); the owner rules.

## What was learned

- The gate (t ≥ 2.96 on Δ log wealth vs SPY) passes a true information ratio of 0.3 on 26 years 7.6 % of the time, and 0.5 only 34 %. The record means "nothing certified", not "nothing works".
- None of engines A–F reaches an order; the stock book has no valid verdict (RR-1) and several built-in handicaps (about half invested, 10 positions, fixed 2.5×ATR take-profit, largest weight on a negative edge).
- The daily AI analyst runs on the small model tier with no prices, three ETFs and a 20 % cap; `_news_section` appears to feed it the OLDEST 24 ticker news items (`intelligence/analyst/context_builder.py:96-97`), not the newest.
- B-1/T-365 (0 of 13 raw signals) is the strongest evidence against "structure is the only problem".

## Pick up next time

- Get the owner's ruling on the six proposals in §3 of the audit. If the news-slice defect is confirmed against a live bundle, open a health row and a fix task (paper path, propose-first).
- The cloud checkout has no `data/`; nothing here was recomputed.

## Files touched

```
docs/Audit/what_are_we_missing_audit_2026-12-03.md
docs/Sessions/2026-12/2026-12-03_session_what_are_we_missing_audit.md
```

## Subagents invoked

- Five general-purpose reviewers, one slice each (gates and power; kill-record test forms; coverage; portfolio construction vs SPY; AI track). All read-only; all returned usable reports with file and line citations.
