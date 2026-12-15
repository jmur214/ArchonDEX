---
name: t422-event-exhibits
description: T-422 (2026-12-01) — the 8-K event interpreter reads EX-99 exhibits; input version follows the prompt (v3 = 8k_main+ex99/v1); 30K cap; measured cost, PDF-twin trap, smoke result
metadata:
  type: project
---

Built on branch worktree-agent-ab72adea878977ec6 (NOT merged/deployed at hand-back).

- **Before T-422 the reader read only the 8-K primary document** (cover form, <=60K chars).
  For an earnings 8-K that is ~4K chars of boilerplate + "press release furnished as Exhibit
  99.1" — zero numbers (ADI 0000006281-26-000087 verified). The v2 model said so itself (MAA:
  "the 8-K itself contains no substantive ... information").
- **Versioning pattern that worked:** the INPUT is a function of the prompt version
  (`event_service.INPUT_VERSION_BY_PROMPT`), not a separate switch; every row carries
  `input_version` + `event_call.inputs`; a v3 call without exhibits attached (or exhibits under
  v2) is refused before spend. Output schema stays `event_call/v2` — the eval harness keys its
  v2-op scoring on that string, so bumping it would have silently un-scored the new ops.
- **Leakage-adjacent trap:** joining exhibit text with a label like "[EX-99.1 ...]" would put
  the number 99.1 into the text the `price_level_not_in_document` check searches. Join with
  blank lines, no labels.
- **PDF twin trap (found only by the real replay):** some filers attach a PDF of every EX-99
  under the SAME type as the HTML. Naive "not text = failure" made complete reads look partial
  (cry-wolf). Rule: a non-text EX-99 whose type a text doc also carries = unofficial copy.
- **Measured cost (replay 2026-10-20..11-25, 905 of 943 universe 8-Ks; a laptop restart killed
  it and wiped /private/tmp — copy measurement outputs somewhere durable):** 99.8% of 2.02
  filings carry EX-99; median exhibit text ~30K (all) / ~38K (2.02) chars; Haiku 4.5 ~3.4-3.7 chars/token on exhibit text; the
  financial statements start at median ~20.5K chars of long releases, so 30K keeps narrative +
  outlook + statement heads. +$0.006/doc ≈ +$5/mo at 12-month mean volume (802 docs/mo).
- Prompt caching never engaged: v2/v3 system prompts are below Haiku's cacheable minimum
  (cache_creation_input_tokens 0 on all five smoke calls).
- Open for the director: the agentic analyst's `query_events` now reads exhibit-informed calls
  — a possible information cohort (config/information_cohorts.json is analyst-owned; not edited).

Related: [[sec-edgar-access-quirks]], [[b6-pit-identity-and-price-sources]].
