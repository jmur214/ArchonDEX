---
name: t436-void-forecasts
description: T-436 (2026-12-15) — how the eval harness closes a forecast that can never settle (void rows), why prices are tried before the 8-K delisting evidence, why the event desk matches on CIK, and the rehearsal/lock lessons
metadata:
  type: project
---

A void row is the second terminal row kind in `analyst_predictions.jsonl` (`resolve_detail` starts with `void:`;
`eval_harness.is_closed`). Anything that asks "is this prediction finished?" must use `is_closed`, never `resolvable`.

**Why the rule looks the way it does:**
- One 8-K with 3.01 AND (2.01 or 5.01). A holding-company reorganisation files exactly the same items while the
  ticker trades on under a new CIK. So the scorer looks at the evidence only after the prices failed, refuses it
  when the symbol printed a close > 5 days after the filing, and waits until the claim's own last bar should exist;
  the desk has no prices, so it matches the filing's CIK instead.
- The closing is irreversible, so a missing benchmark leg (source down) keeps the claim open.
- `report_prices.broker_symbol` is the price source's own "could this be a US symbol" rule (1-5 letters). It catches
  NVIDIA, not APPLE. Refusing at note validation would void the WHOLE note, which account 3 trades on.

**How to apply / lessons:**
- `n_skipped` in the event desk's outcome is an ALARM ("refused or failed"). A rightful skip needs its own count,
  and must leave the denominator of "read N documents, interpreted none".
- Cross-check the director's "no cohort boundary" reason against every reader: the desk's scores are unaffected, but
  the agentic arm's `query_events` lists all calls, so its list does get shorter.
- Rehearse the next cloud run: real `main()` on a `git archive` copy with the cloud's own log, ledger and panel,
  notes rebuilt from log rows, fakes from `test_information_reaches_desks_t412`; both trees, then diff the summaries.
- The first reversion pass missed 3 of 31 (a guard shadowed by another guard in the fixture). Aim each at a case only
  that guard can decide (a single-leg claim, a stale series, a void whose source is "price").

Related: [[judge-against-expected-and-read-my-own-table]], [[t412-information-reaches-desks]], [[prove-no-model-input-changed]].
