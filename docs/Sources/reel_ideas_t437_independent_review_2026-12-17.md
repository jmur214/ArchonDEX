---
task_id: T-437
title: Independent review of the T-437 reel-ideas review — verdicts on claims C-01…C-27, disagreements, missed ideas, and what changes for T-438…T-441
date: 2026-12-17
type: INDEPENDENT REVIEW (read-only agent, briefed with the review doc, the source and the ledger; no conclusions handed to it beyond the doc), followed by the cloud session's own checks of the two findings that change the plan
status: FOR THE LAPTOP SESSION — **read this before T-439 and T-440**; it reverses T-440's premise and corrects T-438's reasons. Apply the corrections to docs/Sources/reel_ideas_review_t437_2026-12-17.md (§2) and the ledger rows. N_trials 0.
reviews: docs/Sources/reel_ideas_review_t437_2026-12-17.md
---

# Independent review of T-437

## 0. What changes

The reviewer agrees with the headline: nothing in the reels is a large new source of return, and T-439 and T-441 deserve their rows. It found four real problems. **The cloud session re-checked the first two itself, and both hold.**

| | Finding | Checked by the cloud session? | Consequence |
|---|---|---|---|
| **D1** | **The event desk reads only point-in-time S&P 500 members**, not "every 8-K filer, mostly small and mid caps". | **Yes.** `paper_trader/altdata_archive.py` `tracked_universe` returns point-in-time S&P 500 members from `data/universe/sp500_membership_pit.parquet`; `run_8k_feed` passes that list to `pull_8k_items`; `scripts/run_paper_cloud_day.py` (around line 1378) calls it. | **T-440's premise is reversed.** All 45 archived single names are inside the desk's universe, about 9% of members. The reviewer *estimates* (not measured) 2–3 overlapping calls a day at the desk's ~25–30. T-440 may **not** close on power. The overlap count stays step 1, but expect a usable sample. |
| **D2** | **The paper reel #63 cites says the opposite of the reel.** | **Yes.** arXiv 2603.17692 (Jeon & Lee, ICLR 2026 FinAI workshop): tickers and company names anonymized, the signal "persists", Sharpe 1.40 ± 0.22 across 20 seeds on 2025 YTD (to 2025-08-01). The reel's "hide the names, the genius dies" misreports it. The paper also cites Lee et al. (2025): LLMs show pre-trained preferences for technology and large-cap stocks. | **T-438's closure stands, but its reasons change** (§2). |
| D3 | The row-count assumption is wider than the review stated. | Partly: `ttm_sum` was found on writing the brief. The reviewer adds a copy, `_ttm_sum`, in `scripts/path_c_synthetic_compounder.py:488`, and corrects which edge reads what. | T-439's census covers every path in §3 D3. |
| D4–D6 | Two drops kept for the wrong reasons; several §5 outcomes misattributed; several reel numbers are keyword-match errors. | No, the reviewer's findings. Spot-check them. | Fix in the review doc. |

**The cited paper's own result would not pass this project's bar.** 145 trading days at Sharpe 1.40 is t ≈ 1.1, and ± 0.22 is spread across seeds, not a sampling CI. Volatility was 42% against SPY's 23%. It is evidence about memorisation, not a strategy.

## 1. Verdicts on the claims

| ID | Verdict | Evidence (the reviewer's unless marked) |
|---|---|---|
| C-01 | AGREE | Source lines 11–14 |
| C-02 | AGREE | Reel #63 cites it, but the reel misstates the paper (D2) |
| C-03 | AGREE | `anonymizer.py:1–17`; the event bundle passes `symbol` and the raw text (`event_service.py:123–145`) |
| C-04 | AGREE | T-434 row |
| C-05 | AGREE, with a caveat | `document_ref` is `{accession}#{item}` (`eightk_feed.py:227`). A byte match also needs the same extraction code: the hash covers extracted text capped at 60,000 characters. |
| C-06 | AGREE | CURRENT_STATE line 3; T-434 |
| C-07 | AGREE | `simfin_adapter.py:252` |
| C-08 | AGREE | Lines 52, 132–134, 199–206 |
| C-09 | AGREE (arithmetic) | Only Discovery features (`engines/engine_d_discovery/feature_engineering.py:22–27`) and `accruals_inv_sloan` read the per-row ratios; see D3 |
| C-10 | AGREE | SEC rule page (issued May 5, Federal Register May 7, comments due July 6); Better Markets 2026-12-10: ">280,000… SEC has taken no action" |
| C-11 | PARTLY | The cited Bloomberg Tax piece (Dec 7) is a preview. CFO Dive, 2026-12-16: FASB "voted unanimously" to add the project. True and stronger than "discussed", but cite CFO Dive. |
| C-12 | AGREE | 49 underlyings (4 + 45); T-416 first artifact 2026-11-24; T-423 blocked |
| C-13 | AGREE | T-413, T-424, T-410 |
| C-14 | AGREE, with nuance | The effect is per one standard deviation of the signal. See `pension_rebalancing_t441_paper_numbers_2026-12-17.md` §0: 10.20% in the January 2026 revision, not 9.9%. |
| C-15 | PARTLY | Daniel's multiple-comparisons remark targets the Calendar window. He does not say "δ calibrated in-sample"; the paper's own footnote 10 raises that. |
| C-16 | AGREE | L&G: "January 2020 through June 2025 reveal no such relationships" (month-end calendar flows only) |
| C-17 | AGREE | "pension" appears in reels 27, 37, 90, 112, 114; only #114 is about flows |
| C-18 | AGREE | Only T-441 matches |
| C-19 | AGREE | FDA: "updated once a week"; download files monthly (~5th); openFDA monthly |
| C-20 | AGREE | JF 2025: 7.4% → "statistically insignificant 1.0%"; deletions −0.6% |
| C-21 | AGREE | 0.0289 + 0.0256 − 0.04896 = 0.00554; ½ · 0.1275 · 0.00554 = 0.035%/yr |
| C-22 | PARTLY | See D5 |
| C-23 | DISAGREE | See D6 |
| C-24 | AGREE | `doc_lint.py:88–90` |
| C-25 | AGREE / PARTLY | Nothing large, agreed; item 3's premise was wrong (D1) |
| C-26 | PARTLY | Right decision, two wrong reasons (D2) |
| C-27 | DISAGREE | No filter in `intel_pulse`, but the feed itself is S&P 500 only (D1; verified) |

## 2. The disagreements, with corrections

### D1. The event desk's universe (verified)

Above. Rewrite T-440's premise and its expected verdict in the review doc §3 item 3 and the ledger row. The power count must use the real overlap. If it shows enough pairs a year, T-440 becomes a forward evaluation with a pre-registered statistic, still N_trials 0 (it scores the desk; it licenses no trade).

### D2. T-438: right closure, wrong reasons (verified)

- **Wrong reason 1.** "T-339/b already answered the reel's claim." The cited paper found the signal *survives* anonymization. T-339/b (32.4% of texts still identifiable after a full scrub) is evidence *against* that method's blindfold, not a confirmation of the reel.
- **Wrong reason 2.** "A prompt change could not be judged in under 6–22 years (T-434)." T-434 computed that for the analyst desk's three repeating daily questions, about 35 independent answers a year. It does not transfer to the event desk, which makes many cross-sectional calls and could compare masked and unmasked runs on the same filings.
- **Valid reasons to close.** The event desk is report-only (T-304). `[NN-AI-GATE]` keeps AI out of live trading until the system beats the robo without it. The desk's forward gate scores it as configured. No name-sensitivity result changes an action today.
- **The case on the other side, accepted.**
  - If `materiality` is biased toward famous names, the shadow book is a mega-cap tilt, and a forward pass could be misread as skill. The paper's citation of Lee et al. (2025), that LLMs prefer large-cap tech, makes this concrete.
  - **A $0 check exists:** correlate the recorded `materiality` (and qualifying-call rate) with market cap across existing `event_calls.jsonl` rows, within event type. No model call.
  - **Change T-438's reopen trigger** to "before any forward pass of the event desk is trusted, or to explain a forward failure".
  - The $0 check is optional now. It is descriptive, not a gate, and fits naturally beside T-440's overlap count.
- **Also correct the gate description.** T-304's bar has five conditions: ≥ 30 resolved calls per type, calibration, per-type Brier beating the base rate (block-bootstrap `diff_ci_low` > 0), horizon-honest N, and net of costs. Not just "≥ 30 closed positions".

### D3. T-439: every path that assumes four rows equals a year

| Path | What assumes four rows = one year |
|---|---|
| `engines/data_manager/fundamentals/simfin_adapter.py:252` | `asset_growth` via `shift(4)` |
| `_fundamentals_helpers.py:169–195` (Engine A edge helpers) | `ttm_sum` sums the last four rows |
| `value_earnings_yield_edge.py:80` | reads `ttm_sum` (not named in the review) |
| `quality_gross_profitability_edge.py:70`, `quality_roic_edge.py:82` | read `ttm_sum`, **not** the per-row ratios on lines 238–249, as the review's map said |
| `engines/engine_a_alpha/screens/defensive_tilt.py:54, 65` | `ttm_sum` (Engine C phase-1 composition) |
| `scripts/path_c_synthetic_compounder.py:488` | its own copy, `_ttm_sum` |
| Discovery features (`feature_engineering.py:22–27`), `accruals_inv_sloan` | the per-row ratios |

### D4. Two drops, right verdict, wrong reason

- **#22, Amazon reviews.** "No point-in-time archive" is false: the McAuley Lab *Amazon Reviews 2023* dataset has 571M reviews, May 1996 to September 2023, with millisecond timestamps. The drop holds for other reasons: no licence is stated (research use), deleted reviews are missing, the signal is mostly negative tone, and the single-name record here is poor.
- **#3, FDA 510(k).** "Updates weekly" refutes "instantly". It does not rule out a weekly posting landing before a slow microcap's press release. The drop holds on microcap costs (outside the S&P universe the desk trades) and the small number of events a year.

### D5. §5 attributions

- **COT.** T-410 (line 374) skipped it as "regimes, not events; T-333". "Null on the S&P, three days late" is from `docs/Sources/whole_project_gap_audit_2026_07_02.md:45`. "Needs futures and shorts" is not in the record.
- **13F.** T-145 tested *crowding*, not *copying a manager* (#21, #32, #161). Copying is untested; see §3.
- **T-265.** "Survivorship-complete" is contradicted by T-381 (only about 20% of firms that stopped filing are priced). The null still stands.
- **T-250.** No ledger row of its own; it is cited only inside T-421 and T-268.

### D6. §5 reel numbers (keyword-match errors)

- **Overnight trading** is only #33. #14, #15, #57, #63, #93, #121, #167 and #186 matched "get rich overnight", "reads overnight news", repo lending and "overnight to seconds".
- **Insider buying:** drop #38 (float), #97 and #154 (only the creator's handle matched), #142 (prediction-market insiders) and #173 ("no insider trading").
- **#187** is social arbitrage. It belongs under neither Kronos/TimesFM nor multi-agent traders.
- **Buy-the-dip with a cash reserve** is #92 and #153, not #6 and #105.

### Consistency

- §0/§1 say "four outside facts" were checked. §7 has seven external claims and about 15 URLs.
- The T-440 row repeats D1's error. The T-438 row repeats D2's T-434 transfer.
- Otherwise rows T-437 to T-441 match the doc. Statuses are valid, and the newest-first order follows the convention after T-401.

## 3. Missed ideas

None of the ideas in the source passes all four tests: untested here, Roth-holdable long-only on daily data, free, and outside a class the project has already closed. The closest:

1. **Copying a concentrated manager's 13F (#21, #32, #161).**
   - Untested here (T-145 tested crowding). Free SEC data covers about 53 quarters, so a pass needs an information ratio of about 0.82.
   - Expected to close on power. Worth one power line, no trial; **the laptop session may add it to T-441's note or give it its own row**.
2. **Equal-weight vs cap-weight (#9, #16, #102).** RSP since 2003 would need an information ratio of about 0.62; the equal-weight record is nowhere near that. No row.
3. **Holding cash to buy dips (#92, #153).** Answered by T-421's carried-forward action (invest each contribution when the money is there). No row.
4. **Quarter-end window dressing (#114).** Fold into T-441.
5. **The $0 fame-bias check (D2).**

## 4. Support for T-441

- **Full-sample t-statistics, in-sample** (HMM Table 4, 1961–2023): Threshold 0.1809 / 0.0620 ≈ **2.92**; Calendar ≈ **3.26**.
- **None of the haircuts is applied yet.** These are before Daniel's multiple-comparisons correction, before decay, and before the long-short → Roth-tilt scaling. Both already sit at or below the 2.96 bar, which strengthens "close on power".

## 5. For the laptop session, in order

1. **T-440 first.** Its premise has changed, so start there. Count the overlap (desk calls on the 45 archived names with a same-day options snapshot). Then do the power count. Do not assume closure. Run the optional $0 fame-bias check (D2) beside it.
2. **T-439.** Run the census over every path in D3.
3. **T-441.** Use the paper-numbers file and §4 here; fold in window dressing (#114). Add a power line for copying a concentrated manager's 13F, or open a row for it.
4. **T-437.** Apply D1–D6, C-11, C-14 and C-15 to the review doc's §2 and §5. Rewrite T-438's reasons and reopen trigger and T-440's premise, in the doc and the ledger. Spot-check D4–D6, which the cloud session did not re-verify. Then close T-437.
