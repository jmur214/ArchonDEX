---
task_id: T-437
title: The user's "Trading_machine" reel collection (187 reels with trading content, 1,386 idea entries) checked against the project's own record — what is new, what is already answered, what the facts drop, and four items worth doing
date: 2026-12-17
type: SOURCE REVIEW (no measurement; nothing run; no model call; no backtest)
status: REVIEWED AND SETTLED 2026-12-16. An independent agent checked the 27 claims (docs/Sources/reel_ideas_t437_independent_review_2026-12-17.md); the laptop session checked its disagreements against the data and corrected this document in place (§2.2). Verdicts are in §7. N_trials 0.
source: docs/Sources/reel_ideas_t437_source_2026-12-17.md (the user's pasted review, verbatim except the user's own account name)
follow-ups: T-438 (name-blind check of the event desk: closed unrun), T-439 (the fundamentals lag: census done, fix proposed and waiting for the user), T-440 (option-implied move as the event desk's yardstick: open, accruing, one look about mid-2028), T-441 (pension-rebalancing pressure: closed on power)
---

# T-437: the reel ideas, checked against the record

## 0. The answer

The user collected 235 Instagram reels about trading and AI trading machines and had them summarised (187 with trading content, 1,386 idea entries; 48 with none). On 2026-12-17 the director read the summary and checked each idea against this project's ledger, state docs and code, and checked the outside facts in §3 and §4 on the web.

**Most of the ideas have already been tested here and failed, or cannot be held in the Roth (no shorts, no futures, options at Level 2 only).** Nothing in the pile is a large new source of return. The chat reply named four items worth doing. Writing this record closed the first one (§3 item 1), so **three remained**. All three were worked on 2026-12-16 and none spent a trial:

| # | Item | What it is | Cost | Ledger row |
|---|---|---|---|---|
| 1 | ~~Name-blind check of the event desk~~ **CLOSED UNRUN** | The reel misreports its paper, which found the signal *survives* hiding the names. Whether our own desk reacts to names changes no action today: the desk is report-only, AI stays out of live trading (`[NN-AI-GATE]`), and it is scored forward as configured. **Reopen before any forward pass of the desk is trusted.** | $0 | T-438 |
| 2 | **The SEC's semiannual-reporting proposal exposed a defect** | Asset growth is computed as four rows back (`shift(4)`). **Census: wrong, missing or unfounded for 156 company-quarters out of about 37,400.** The cause is one quarter split into two rows, not a missing quarter. Fix proposed: match on the fiscal quarter, not on a date. Waiting for the user: it moves canonical numbers slightly. | code only | T-439 |
| 3 | **The options market's implied move as the event desk's yardstick** | Does the desk's materiality score add anything to the free straddle-implied move from the T-416 archive? An evaluation, not a trade. **The desk reads S&P 500 members only, so the 45 archived names are all in its range: about 453 usable company-days a year, enough to see a partial rank correlation of 0.15 in about 1.5 years.** Test fixed in advance; one look. | $0, accruing | T-440 |
| 4 | **Pension rebalancing pressure** | Harvey, Mazzoleni & Melone (NBER WP 33554) report that equities fall the day after balanced funds are overweight stocks. Roth-legal in form (move part of the equity sleeve to a bond ETF for a day). **Closed on power:** about 133 years of new data after the usual decay, 24 even without it. | arithmetic only | T-441 |

**Writing this record found seven errors in the director's own chat reply of 2026-12-17** (§2). An independent review then found more in this document itself (§2.2). The three in the reply that matter:

- The reply said "nothing in the code masks names". That is false: `intelligence/analyst/anonymizer.py` exists, and T-339/b already tried to blind a model to company identity. Item 1 is closed, for the reasons in §3.
- The analyst desk's past inputs cannot be replayed (T-434).
- The reply's "the analyst scores worse than a constant guess" was already corrected by T-434.

## 1. The source and how it was checked

- **Source.** The user pasted a review titled "Trading_machine — every strategy, concept, and aspect". It covers 235 reels from the user's saved collection (256 listed, 243 retrievable: 235 reels, 5 carousels, 3 ads). It is stored verbatim at `docs/Sources/reel_ideas_t437_source_2026-12-17.md`, except that the user's own Instagram account name is replaced by `[the user's account]`. The public creators' handles and reel links are kept so every idea can be traced to its reel.
  - 1,386 entries across 187 reels with trading content; 48 reels with none (mostly AI-coding reels), listed at its end.
  - By category: concept 426, tool-platform 269, strategy 232, indicator 134, market-structure 132, risk-management 114, other 62, psychology 17.
  - Reels are numbered `### 1.` to `### 187.` in the source; "reel #n" below means that heading.
- **The project's record.** Each idea was checked against `docs/State/TASK_LEDGER.md`, `docs/State/CURRENT_STATE.md`, and the code where a claim is about code.
- **Outside facts.** Seven claims (C-10, C-11, C-14 to C-16, C-19, C-20) were checked by web search on 2026-12-17, from about 15 URLs (§3 and §4 list them).
- **Not checked.** The `data/` tree is not in the cloud container this was written in. No number here was computed from project data. The "Blindfolded" paper cited by reel #63 was not read when this was first written; it has been since, and the reel misreports it (§3 item 1).

## 2. Corrections

### 2.1 To the 2026-12-17 chat reply

The reply is quoted in full in §8 so a reviewer can see what was said. Writing this record found seven things wrong or loose in it. X7 is the one that changes a recommendation.

| # | The reply said | Correction | Evidence |
|---|---|---|---|
| X7 | "Nothing in the code masks names today", so item 1 was new. | **False.** `intelligence/analyst/anonymizer.py` (T-339b) scrubs names with an entity recogniser, checks its own output, and drops any text it cannot clean. T-339/b ran an anonymized historical evaluation twice and voided it twice. Run 1 (ticker only): the model identified 25 of 40. Run 2 (full scrub): 32.4% identified against a ≤ 10% bar, because "identity lives in what a company DOES", and about 30% of texts could not be scrubbed at all. Its verdict was "anonymized history CANNOT shortcut the forward record". That is evidence against that blindfold method, not a confirmation of the reel (§2.2 Y2). The reply's grep searched `paper_trader/`, `core/` and `engines/` but not `intelligence/`, where every LLM desk lives. | T-339/b ledger row; `intelligence/analyst/anonymizer.py` lines 1–17. |
| X1 | Item 1 would "re-run about 200–400 filings the desk already read" for "your analyst and event desk". | **The analyst desk cannot be replayed.** Only a hash of each analyst input is kept. Item 1 covers the 8-K event desk only. Its inputs are public SEC filings, which can be fetched again by accession number, and each ledger row keeps the SHA-256 of the exact text the model read, so a re-fetch can be checked byte for byte. | T-434 outcome: "A replay on past days is impossible (only a hash of each input is kept)". `intelligence/event_call/event_service.py`: `build_document_bundle` (the model sees `symbol`, `document_ref`, `file_date`, `item_code`, `event_class_hint`, `document_text`, exhibits); the raw archive keeps only `input_bundle_sha256`; the ledger keeps `event_call.input_document_sha256`. |
| X2 | "the analyst's first official score was worse than a constant guess (−0.093 on 335)". | **Superseded.** That line is from the 2026-12-02 entry in CURRENT_STATE's history. T-434 (2026-12-15) corrected it: the eval compared against the scored rows' own mean, known only in hindsight; against rates known beforehand the analyst and the base rate are about level, and neither sign is evidence yet. It is not a reason for item 1. | T-434 outcome; `[NN-SUPERSEDED]`. |
| X3 | Pension flows were in "reels #114 and #9". | **#9 is wrong**; it is about cap-weight concentration. Only reel #114 has the pension idea, and in a different form: *quarter-end* forced rebalancing, citing a Goldman flow estimate ($19B). The Harvey–Mazzoleni–Melone paper is the director's addition, the academic test of the mechanism; no reel cites it. | Source, reel #9 and reel #114. A text search of the source for "pension" or "Mazzoleni" finds reels 27, 37, 90, 112 and 114; only #114 is about rebalancing flows (the others mention pensions in passing, about VWAP or moving averages). |
| X4 | "Insider buying, copying 13F filings, Pelosi tracker (#21, #32, #161)". | The Pelosi tracker is in reels **#14 and #15**. #21 (copying a fund manager's filings) and #32 and #161 (13F) are correct for the other two ideas. | Source. |
| X5 | Item 1 would cost "about $2–4". | **Understated** once the design includes a run-to-run noise arm (without it, a flip rate cannot be read: the same model on the same filing may not repeat its call). About 200 filings × (a re-run as filed + a masked run + a short recognition question) is ≈ 600 calls, about $3–8 at the observed $0.006–0.019 per event call. The script has a hard spend cap and refuses to start if its own estimate is above it. | Per-call cost: T-304/T-412 records; the cap in T-438's script. |
| X6 | (Process) The reply proposed ledger rows marked "in-flight". | The ledger lint accepts only done, refuted, superseded, dispatched, blocked. Open rows are `dispatched`. | `scripts/doc_lint.py` `TASK_LEDGER_VALID_STATUSES`. |

### 2.2 To this document, after the independent review (2026-12-16)

The text below already carries these corrections.

| # | This document said | Correction | Evidence |
|---|---|---|---|
| Y1 | The event desk reads every 8-K filer, mostly small and mid caps (C-27), so T-440 will close on power. | **False.** The feed is limited to point-in-time S&P 500 members. All 102 companies the desk has called are members, and so are all 45 archived names. T-440 does not close. | `paper_trader/altdata_archive.py` `tracked_universe`; the desk's ledger and the membership file, checked on the laptop. |
| Y2 | T-339/b "already answered the reel's claim", and a prompt change "could not be judged in under 6–22 years". | **Both reasons are wrong; the closure stands.** The paper (arXiv 2603.17692) found the signal survives anonymization. T-434's 6–22 years is for the analyst's few repeating daily questions and does not carry over to a desk that makes many separate calls. | The paper's abstract; T-434. |
| Y3 | Asset growth goes wrong when a company has a missing quarter. | **There are no missing quarters in the panel.** One quarter splits into two rows because SimFin dates the balance sheet and income statement differently. | T-439 census. |
| Y4 | Fix: match the prior row by a date about 365 days earlier. | **Match the fiscal quarter.** A 365 ± 15 day rule leaves 4 wrong and 70 missing, dropping correct values such as Johnson & Johnson's June 2021. | T-439 census. |
| Y5 | `quality_roic` and `quality_gross_profitability` read the per-row ratios. | They read `ttm_sum`, as do `value_earnings_yield` and the defensive-tilt screen. Only `accruals_inv_sloan` and Discovery's features read the per-row ratios. | The edge files. |
| Y6 | FASB "discussed" frequency-agnostic standards on 2026-12-16. | The cited article (2026-12-07) is only a preview of that meeting. The reviewer cites a CFO Dive report of a unanimous vote to add the project; the laptop session searched for it and **did not find it**. Treat the outcome as unconfirmed. | Bloomberg Tax, 2026-12-07. |
| Y7 | The pension strategy earned 9.9% a year; bonds gain 3–4 bps. | **10.20%** in the January 2026 revision; 17 and 3 bps per one standard deviation of the signal. | The authors' EDHEC slides. |
| Y8 | Kent Daniel flagged that the threshold δ was calibrated in-sample. | His multiple-comparisons note sits under the month-end (Calendar) signal. The point about δ is in the paper's own footnote 10. | His slide 8. |
| Y9 | Amazon reviews (#22): no point-in-time archive. | **One exists:** Amazon Reviews 2023, 571.5M reviews, May 1996 to September 2023. Still dropped, for other reasons (§4). | amazon-reviews-2023.github.io |
| Y10 | FDA clearances (#3) drop because the database updates weekly. | That refutes "instantly" only. The drop rests on microcap costs and few events (§4). | Reasoning. |
| Y11 | §5: 13F copying was answered by T-145; T-265's panel is survivorship-complete; T-410 skipped COT as null and late. | T-145 tested crowding, not copying. T-381 found only about 20% of firms that stopped filing are priced in that panel. T-410 skipped COT as "regimes, not events"; "null and late" is from the 2026-07-02 gap audit, and "needs futures and shorts" was this document's own addition. | Those rows and documents. |
| Y12 | Several reel numbers in §5. | Keyword-match errors, fixed: overnight trading is #33 only; #38, #97, #142, #154 and #173 are not about insider buying; #187 is social arbitrage; holding cash to buy dips is #92 and #153. | Source. |
| Y13 | The desk's forward gate is "≥ 30 closed positions per event type with `diff_ci_low` > 0". | Five conditions: at least 30 resolved calls per type, calibration, a per-type Brier score beating the base rate with a block-bootstrap lower bound above zero, horizon-honest N, and net of costs. | T-304. |

## 3. The four items (one closed on writing; three worked on 2026-12-16)

### Item 1 (T-438): does the event desk react to the company's name rather than the filing? — CLOSED UNRUN

- **The reel.** #63 cites "Can Blindfolded LLMs Still Trade?" and says hiding company names destroyed the models' skill ("hide the names, the genius dies").
- **The paper says the opposite.** arXiv 2603.17692 (Jeon & Lee) hid tickers and company names and reports that the signal *persists*: Sharpe 1.40 ± 0.22 across 20 seeds, 2025 to 1 August. That would not pass here: about 145 trading days gives t ≈ 1.1, and ± 0.22 is the spread across seeds, not a sampling interval.
- **What T-339/b adds.** Its full scrub (`intelligence/analyst/anonymizer.py`) still left 32.4% of texts identifiable, against a bar of 10%. That shows how hard blinding is. It does not settle whether our desk leans on names.
- **Why it stays closed.** No answer changes an action today:
  - the event desk is report-only (T-304);
  - `[NN-AI-GATE]` keeps AI out of live trading until the system beats the robo without it;
  - the forward gate (five conditions, T-304) scores the desk exactly as it is configured.
- **Why it can come back.** If `materiality` favours famous names, the desk's paper book is a large-cap tilt and a forward pass could be mistaken for skill. The paper cites work finding that language models prefer technology and large-cap stocks.
- **The free check, run 2026-12-16.** Within each kind of event, `materiality` against market value: rank correlation **0.007 (p = 0.96)**, on the 64 of 165 calls with a known size. No large lean; a moderate one (up to about ± 0.25) cannot be ruled out.
- **Verdict.** Closed unrun; N_trials 0; no script built. **Reopen before any forward pass of the event desk is trusted, or to explain a forward failure.** Estimated cost: about 200 filings × 3 calls ≈ $3–8.

### Item 2 (T-439): the semiannual-reporting proposal, and the `shift(4)` defect

- **The reel side.** Several reels discuss earnings and filings. The proposal itself was checked on the web, not taken from a reel.
- **The proposal (web-checked 2026-12-17).**
  - SEC file S7-2026-15, proposed 2026-05-05 (release 33-11414; Federal Register 2026-05-07). It would allow an optional semiannual report (a new Form 10-S) in place of the Q1/Q3 10-Qs.
  - Comments closed 2026-07-06, with a record of about 280,000 letters. There has been no SEC action as of mid-December 2026.
  - FASB scheduled a discussion of "frequency-agnostic" standards for 2026-12-16; its outcome is unconfirmed here (§2.2 Y6).
  - Sources:
    - https://www.sec.gov/newsroom/press-releases/2026-42-sec-proposes-amendments-permit-optional-semiannual-reporting-public-companies
    - https://www.sec.gov/files/rules/proposed/2026/33-11414.pdf
    - https://www.federalregister.gov/documents/2026/05/07/2026-09095/semiannual-reporting
    - https://www.sec.gov/rules-regulations/public-comments/s7-2026-15
    - https://bettermarkets.org/newsroom/280000-investors-told-the-sec-no/
    - https://tax.thomsonreuters.com/news/sec-faces-delays-on-semiannual-reporting-proposal-amid-record-number-of-comment-letters/
    - https://news.bloombergtax.com/financial-accounting/accounting-rulemakers-to-discuss-approach-to-sec-semiannual-plan
- **The defect it exposes.**
  - `engines/data_manager/fundamentals/simfin_adapter.py:52` loads SimFin's *quarterly* bulk files, and lines 132–134 do the same.
  - The panel is indexed by (Ticker, Report Date) and sorted (lines 199–206).
  - Lines 251–256 compute "year-over-year" asset growth as `df.groupby(level="Ticker")["total_assets"].shift(4)`, i.e. four rows back.
  - That is one year only if every company has exactly one row per quarter:
    - today the failure is a quarter **split into two rows**, which makes four rows back 7 to 11 months (the census found no missing quarters);
    - a twice-a-year filer would get a two-year change.
  - The per-row ratios on lines 238–249 (`roe`, `roa`, `gross_profitability`, `sloan_accruals`) divide a period's flow by a balance. A six-month row would roughly double them against a quarterly peer.
  - A second place: `_fundamentals_helpers.py` `ttm_sum` adds up the last four *published* rows.
  - Who reads what: `accruals_inv_asset_growth` reads asset growth; `value_earnings_yield`, `quality_roic`, `quality_gross_profitability` and `screens/defensive_tilt.py` read `ttm_sum`; `accruals_inv_sloan` and Discovery's features read the per-row ratios; `scripts/path_c_synthetic_compounder.py` has its own copy of `ttm_sum`.
  - This is the "plausible wrong number" that `[NN-FAIL-CLOSED]` forbids.
- **Census (2026-12-16, the laptop's panel, 51,133 rows).** Full numbers: `docs/Measurements/2026-12/fundamentals_lag_census_t439_2026_12_16.md`.
  - Four rows back is not a year in 212 of 37,436 rows (0.57%), always too short.
  - Asset growth is right for 37,215 company-quarters, wrong for 67, missing for 62 and given without basis for 27.
  - 54 of 40,449 trailing-year windows (0.13%) are not four consecutive quarters, because of late filings.
  - No company in the panel reports half-yearly, so the doubling has never happened.
  - The fix would replace 0.2% (S&P 500) to 0.4% (production book) of the asset-growth edge's picks.
- **Proposed fix (waiting for the user; it moves canonical numbers slightly):** join the three statements on the fiscal quarter; take asset growth from the same fiscal quarter a year earlier; sum four consecutive fiscal quarters; refuse anything that is not Q1–Q4; return nothing, and count it, when there is no match.
- **Optional, free and clean:** pre-register now the hypothesis "companies that elect semiannual reporting underperform", before any such data exists.

### Item 3 (T-440): the option-implied move as the event desk's yardstick

- **The idea.** The T-416 archive stores daily option snapshots (implied volatility, greeks, bid/ask) for 49 symbols. From it, the market's expected move around a filing can be read for free. The question: does the desk's materiality score rank the realised |move| better than the straddle-implied move does? If not, the desk may add nothing the options market does not already price. The test as fixed asks the milder and more useful question: does the score add anything once the implied move is known?
- **Related but different.** T-413 (E-1) used the implied move to *trade* earnings straddles and was closed unrun on power. T-424 tested forecasts with and without a data source and was closed unrun on power. T-410's census lists implied moves as a display-only "screen" input. None evaluates the event desk against the implied move.
- **The overlap is good.** The desk reads point-in-time S&P 500 members only (§2.2 Y1), and all 45 archived single names are members. Since 2026-12-02 it made 165 calls over 6 run days: 11 on archived names, 10 of them with usable option prices captured *before* the filing.
- **Rate and power.** The 2023–2025 filing record gives about 453 separate company-days a year on these names. At the project's bar, an added partial rank correlation of 0.15 needs about 1.5 years, 0.10 about 3.4, and 0.05 about 13.5.
- **Limits.** The archive starts 2026-11-24 and depends on the user's ruling on Alpaca's data terms. Widening it (T-423) is blocked on the same ruling.
- **Verdict.** Not closed. The test is fixed in advance, with one look at 676 usable company-days (about mid-2028), and nothing needs building. Design and numbers: `docs/Measurements/2026-12/event_desk_vs_implied_move_t440_2026_12_16.md`.

### Item 4 (T-441): pension rebalancing pressure

- **The reel.** #114: pensions, sovereign funds and target-date funds rebalance to target weights on the last trading day of each quarter; Goldman estimated $19B of forced pension buying.
- **The paper** (added by the director; no reel cites it): Harvey, Mazzoleni & Melone, "The Unintended Consequences of Rebalancing", NBER WP 33554 (revised January 2026).
  - When stocks are overweight against balanced-fund targets, US equities fall about 17 bps the next day and bonds gain about 3 bps, per one standard deviation of the signal.
  - The effect is significant only after 1997: 1961–1997 Threshold coefficient −0.0157, not significant; 1997–2023 −0.3685***.
  - A theoretical front-running portfolio returned 10.20% a year (volatility 9.17%, Sharpe 1.11, long-short, before costs).
- **Against it.**
  - The discussant (Kent Daniel) asks for a multiple-comparisons correction, next to the month-end signal. The paper's own footnote 10 raises the choice of the threshold δ.
  - L&G (Legal & General's US asset-management arm) found no relationship from 2020 to June 2025 using Goldman's flow estimates.
  - McLean–Pontiff: published anomalies lose about 26% out of sample and 58% after publication.
- **Sources:**
  - https://www.nber.org/papers/w33554
  - https://www.nber.org/system/files/working_papers/w33554/w33554.pdf
  - https://kentdaniel.net/discuss/2025/HMM.pdf
  - https://am.landg.us.com/insights/insights-blog/a-rebuttal-of-rebalancing-downsides
  - https://blogs.cfainstitute.org/investor/2025/04/10/rebalancings-hidden-cost-how-predictable-trades-cost-pension-funds-billions
- **Why it is on the list.** It is free, it is Roth-legal in form (a day or two in a bond ETF such as IEF instead of equity), and it is not in the ledger.
- **Verdict: closed on power, not run.** A Roth can use only one side (stocks to bonds), so the paper's 1.11 becomes about 0.78, and about 0.33 after the usual post-publication decay. That needs about **133 years** of new data at the project's bar; 24 without any decay. The reel's quarter-end form has four events a year and needs 50 years undecayed. Window dressing (#114) closes with it, and so does copying a concentrated manager's 13F (#21, #32, #161), which would need an information ratio near 1.04. Arithmetic: `docs/Measurements/2026-12/pension_rebalancing_power_t441_2026_12_16.md`.

## 4. Dropped on the facts (no trial needed)

| Reel | Idea | Why it drops | Source |
|---|---|---|---|
| #3 | FDA 510(k) clearances are posted to a public database "instantly", 12–24 h before small companies' press releases: buy in the gap. | The premise is wrong. FDA's page says the 510(k) database is **updated weekly**; the downloadable files are replaced about the 5th of each month; openFDA updates monthly. The company receives the clearance letter first. A weekly posting could still precede a slow company's press release, so the drop rests on microcap trading costs, names outside the universe this system trades, and few events a year. | https://www.fda.gov/medical-devices/510k-clearances/downloadable-510k-files ; https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpmn/pmn.cfm ; https://open.fda.gov/apis/device/510k/ |
| #61 | Index-inclusion flows (mega-IPO sympathy trade; forced index buying of an added name, pro-rata selling of the rest) | The S&P 500 addition effect fell from about 7.4% in the 1990s to statistically zero in the 2010s; deletions about −0.6% (Greenwood & Sammon, Journal of Finance 2025). The pro-rata selling of existing members is tiny per name, and the sympathy legs are short-horizon discretionary trades. | https://doi.org/10.1111/jofi.13410 ; https://www.nber.org/papers/w30748 |
| #4 | Shannon's 50/50 stock-and-cash rebalancing ("volatility harvesting") | For this book's 85/15 SPY/MTUM the rebalancing bonus is about ½·w₁·w₂·Var(spread) ≈ ½·0.85·0.15·0.0055 ≈ **0.03–0.04%/yr**. This is an *estimate*, from assumed vols (MTUM 17%, SPY 16%) and correlation (0.9) giving spread variance ≈ 0.0055; it is not measured. A 50/50 stock/cash version gives up far more equity premium than it harvests. | Arithmetic above. |
| #28 | A free 87.7 GB minute-level US stock dataset on Hugging Face (1992–2026) | Unknown provenance, survivorship handling and licence. It fails the project's data rules (point-in-time, survivorship-aware, licensed). | Source, reel #28. |
| #22 | Amazon review tone predicts sales and returns (Jin, "More than words") | A research archive exists (Amazon Reviews 2023: 571.5M reviews, 1996–2023), but it states no licence, omits deleted reviews and stops in September 2023; live scraping likely breaks Amazon's terms; and single-name signals have a poor record here. | Source, reel #22; https://amazon-reviews-2023.github.io/ |

## 5. Already answered by the project

| Reel idea (reels) | The project's test and result |
|---|---|
| Overnight / night trading (#33) | T-135: overnight α +13.9%/yr, t 5.69, but the tradeable close-to-close α is −1.05%, t −0.41: real but not capturable after costs. |
| Covered calls, cash-secured puts, selling premium (#44, #123) | T-122 and T-174: VRP refuted (zero α; the Sharpe is market beta). T-261: put-write sells exactly the crash convexity the sleeve needs. |
| Insider buying, Pelosi tracker (#14, #15; insider also #131–133) | T-144: Form 4 insider clusters, a dual-universe miss; the structured-event lane closed as a class (T-145). T-381 (B-2): small-cap insider clusters refuted. |
| Copying a manager's 13F filings (#21, #32, #161) | **Not tested here.** T-145 tested 13F *crowding*, which missed. Copying closes on power (T-441's note). |
| Post-earnings drift (#44) | T-265: robust null on a small-cap panel. The panel is survivor-biased (T-381: only about 20% of firms that stopped filing are priced); a failure still stands. |
| Indicator tier lists (MACD, RSI, Donchian, volume, Bollinger) | T-196: H0 for the single-gene Foundry vocabulary. T-365 (B-1): 0 of 13 cross-sectional price signals pass. |
| Opening-range breakout, intraday momentum, VWAP (#44 and others) | T-270: intraday closed with evidence (Gao momentum absent even gross; ORB-1x negative). |
| Pairs trading (#1, #20, #23, #52, #116) | Needs a short leg, which the Roth does not allow. The long-only half falls inside T-365. |
| Momentum (#36, #141 and others) | Deployed as MTUM 15% (T-320, the only CI-significant tilt). The small-cap (T-381) and sector-ETF (T-213) versions were refuted or null. |
| Hidden Markov regimes, VIX / credit / put-call timing (#6, #105 and others); holding cash to buy dips (#92, #153) | In the regime engine already (`hmm_p_crisis`, AUC 0.887). The crash-timing lane closed (T-178); the de-gross overlay was refuted (T-118 line). Contribution timing and holding cash back: T-421 (which cites T-250; that id has no row of its own). |
| Kelly sizing, Calmar, leverage (#64, #164, #181) | T-396: half-Kelly ≈ 1× with real vehicles; hold 1×. T-315/T-399: no static leverage arm beats 1×. |
| Futures positioning, COT (#40, #62; also 50, 56, 68, 77) | The T-410 ideas census skipped it as "regimes, not events; T-333". The 2026-07-02 gap audit had already called it null on the S&P and three days late. |
| Dealer gamma / GEX (9 reels) | T-410: vol-timing class; at most a later conditioner, never a first trial. |
| Kronos / TimesFM foundation models on prices (#30, #47, #79, #95, #104, #109, #110) | `[NN-AI-GATE]`: a foundation model on OHLCV is the same exhausted source. T-434: a stronger model can't be told apart from the current one in under about 6 years. |
| Multi-agent and self-rewriting AI traders (#24, #25, #26, #72, #99, #119, #174) | The project already runs two analyst arms (constrained and agentic). Every self-rewrite would be a new trial against honest N. |
| Satellite images, prediction markets, news tone (#11, #79, #91, #103; #25, #31, #51, #118, #125, #142) | T-335: satellite parked. T-403/T-407/T-420: prediction markets closed. T-289: news-interaction tests null. |
| Equal-weight vs cap-weight rotation (#9) | **Not in the ledger as a test.** It is a style tilt; B-9 (T-380) refuted multi-factor tilts at deployable weights, and T-318 found small-value straddles zero. The reviewer judged it needs no row: from 2003 it would need an information ratio near 0.62, far above the equal-weight record. |

## 6. What the reply did not address

The reply did not discuss every recurring theme in the source. These are named here so the reviewer can judge whether any deserves its own row:

- **ICT / "smart money" concepts (15 reels) and support/resistance (15 reels).** Discretionary chart reading. Outside the system's daily, rule-based scope, and inside T-365's refutation where it can be made into a rule.
- **CTA positioning and quarter-end window dressing (#114).** Flow commentary. Window dressing closed on power with item 4 (T-441).
- **Equal-weight vs cap-weight (#9).** See §5. No dedicated test exists, and none is worth opening (§5).
- **The many tool and platform reels** (Alpaca bridges, MCP servers, cron bots; 269 tool-platform entries). The project's paper fleet already does this, with fail-closed gates the reels do not have.

## 7. Claims register (for the independent review)

The claims keep their first wording; the last column is the settled verdict (the reviewer's, accepted or overruled on evidence; Y-numbers point to §2.2). Each claim has a check a reviewer can run. "Repo" means the repository at the commit that adds this file.

| ID | Claim as first written | How to check | Settled 2026-12-16 |
|---|---|---|---|
| C-01 | The source has 187 reels with trading content, 1,386 entries, 48 with none. | Read the source's header. | Holds. |
| C-02 | Reel #63 cites "Can Blindfolded LLMs Still Trade?" | Source, reel #63. | Holds; the reel misreports the paper (Y2). |
| C-03 | **(The reply's claim, now marked FALSE.)** "Nothing in the code masks names." An anonymizer exists (T-339b), and T-339/b already tested the reel's claim and voided it twice. The live event desk's bundle is not masked. | `intelligence/analyst/anonymizer.py`; T-339/b row; `intelligence/event_call/event_service.py` `build_document_bundle`. | Holds (the reply's claim is false). |
| C-04 | The analyst desk's past inputs cannot be replayed; only a hash is kept. | T-434 row in the ledger. | Holds. |
| C-05 | The event desk's inputs can be re-fetched and verified: the ledger keeps `document_ref` (accession#item) and `input_document_sha256`. | `event_service.py` `_to_ledger_record` and `interpreted_text`. | Holds. All 165 recorded calls carry the hash. It covers extracted text capped at 60,000 characters, so a match needs the same extraction code. |
| C-06 | "Worse than a constant guess (−0.093 on 335)" is superseded by T-434. | T-434 row; CURRENT_STATE line 3 history (2026-12-02 entry). | Holds. |
| C-07 | `simfin_adapter.py` lags asset growth by four rows, not by date. | `engines/data_manager/fundamentals/simfin_adapter.py:251–256`. | Holds. |
| C-08 | The panel is indexed by (Ticker, Report Date) from SimFin's quarterly files. | Same file, lines 52, 132–134, 199–206. | Holds. |
| C-09 | The per-row flow ratios would roughly double for a six-month row. | Same file, lines 238–249 (flow ÷ balance, no annualisation). | Holds as arithmetic; no such row exists today (T-439). |
| C-10 | SEC S7-2026-15: proposed 2026-05-05, comments closed 2026-07-06, ~280,000 letters, no final action by mid-December 2026. | URLs in §3 item 2. | Holds. |
| C-11 | FASB discussed "frequency-agnostic" standards on 2026-12-16. | The Bloomberg Tax URL in §3 item 2. | **Unconfirmed** (Y6). |
| C-12 | The T-416 archive covers 49 symbols (4 index/ETF + 45 single names) since 2026-11-24; T-423 is blocked. | `config/options_archive_universe.json`; T-416 and T-423 rows. | Holds. |
| C-13 | Item 3 is not a duplicate of T-413, T-424 or T-410. | Those rows and `docs/Sources/ideas_census_desk_t410_2026-11-20.md`. | Holds. |
| C-14 | Harvey–Mazzoleni–Melone: about −17 bps next-day equity return when stocks are overweight; bonds +3–4 bps; significant only from 1997 (−0.0157 n.s. before; −0.3685*** after); 9.9%/yr theoretical front-running. | NBER w33554 PDF. | **Corrected** (Y7). |
| C-15 | Kent Daniel's discussion flags in-sample calibration of the threshold. | kentdaniel.net discussion PDF. | **Corrected** (Y8). |
| C-16 | L&G found no relationship 2020 – June 2025 using Goldman's flow estimates. | The L&G blog URL. | Holds (month-end flows only). |
| C-17 | Only reel #114 has the pension-rebalancing idea; #9 does not. | Source. | Holds. |
| C-18 | Pension rebalancing is not already in the ledger. | Grep the ledger for pension, rebalancing pressure, Harvey. | Holds. |
| C-19 | FDA's 510(k) database updates weekly; download files monthly; openFDA monthly. | FDA URLs in §4. | Holds. The monthly download was re-checked; FDA's weekly page refused an automated re-read and rests on the reviewer. |
| C-20 | Greenwood & Sammon: S&P addition effect 7.4% in the 1990s → statistically zero in the 2010s. | JF 2025 / NBER w30748. | Holds. |
| C-21 | The Shannon bonus for 85/15 SPY/MTUM is about 0.03–0.04%/yr under the stated assumptions. | Recompute ½·0.85·0.15·σ²(spread) with σ_MTUM 17%, σ_SPY 16%, ρ 0.9. | Holds (0.035%). |
| C-22 | Each "already answered" row in §5 matches the cited T-row's outcome. | The ledger rows named. | **Corrected** (Y11). |
| C-23 | Reel numbers in §5 are correct. | Source. | **Corrected** (Y12). |
| C-24 | Ledger statuses allowed: done, refuted, superseded, dispatched, blocked. | `scripts/doc_lint.py`. | Holds. |
| C-25 | The overall verdict: nothing in the pile is a large new source of return; three items are worth doing (items 2–4), none spends a trial before its power check. | Judgement; the reviewer should say whether any dropped or "already answered" idea deserves a row. | Holds: nothing large. T-439 and T-440 stay open; T-441 closed. |
| C-26 | Item 1 is closed correctly: T-339/b answers the reel's claim, and the residual forward question has no decision attached (T-434's 6–22 years). | T-339/b and T-434 rows; §3 item 1. | **Right closure, wrong reasons** (Y2). |
| C-27 | The event desk reads every 8-K filer (no universe filter). | `paper_trader/intel_pulse.py` around line 447 (`pulse_step(` call); `intelligence/event_call/eightk_feed.py` `new_8k_documents`. | **FALSE** (Y1). |

## 8. The 2026-12-17 chat reply, verbatim

Kept so the review can check what was said, not a cleaned-up version. §2 lists its errors.

> I checked each idea from the reels against the project's own record. Most of them the system has already tested and refuted, or the Roth rules block them (no shorts, no futures). Four are worth doing, and none of them is a big new source of profit. Nothing was changed or committed.
>
> **Worth doing**
>
> **1. Check whether the AI desks react to the company name instead of the filing.** Reel #63 cites a paper ("Can Blindfolded LLMs Still Trade?") showing AI models trade differently when company names are hidden. Because your analyst and event desk are scored on outcomes after the AI model's training cutoff, they can't already know the answer. But nothing stops them from reacting to a famous name rather than to what the filing says. Nothing in the code masks names today.
> - The test: re-run about 200–400 filings the desk already read, with the name, ticker and product names hidden. Count how often the call changes, and ask the model whether it can still tell which company it is.
> - Cost: about $2–4 at $0.006–0.019 per call. Nothing is scored for performance, so it spends no trial.
> - This matters because the analyst's first official score was worse than a constant guess (−0.093 on 335).
>
> **2. The SEC semiannual rule, and a code defect it exposes.** The SEC proposed optional twice-a-year reports (a new Form 10-S replacing 10-Qs) on 2026-05-05. Comments closed 2026-07-06 with a record ~280,000 letters, and the SEC hasn't acted since. It isn't adopted, but the fundamentals code isn't ready for it:
> - `engines/data_manager/fundamentals/simfin_adapter.py:252` computes "year-over-year" asset growth as `shift(4)`, meaning four rows back. That assumes one row per quarter.
> - A twice-a-year filer would silently get two-year growth, and so would any company with a missing quarter today. A six-month row would also roughly double return on equity, return on assets, gross profitability and the accruals figure.
> - That is exactly the "plausible wrong number" that `[NN-FAIL-CLOSED]` forbids. I couldn't check how often SimFin has gaps, because the data isn't in this container.
> - Fix: look up the row about 365 days earlier by its period end, and fail when there isn't one. This needs your approval first, since it can change the recorded benchmark numbers.
> - Optional: write down the hypothesis "companies that choose semiannual reporting underperform" now, before any such data exists. That is as clean as a pre-registration gets.
>
> **3. Use the options market's expected move as the yardstick for the event desk.** The options archive (T-416) prices the size of move the market expects around each event. Test whether the desk's materiality score ranks moves any better than that free number. It's an evaluation, so it spends no trial. The catch: the archive only covers 45 mega-caps plus 4 index/ETF symbols, starting 2026-11-24, and widening it (T-423) is blocked on Alpaca's terms. Overlap with the desk's mostly small and mid-cap filings will build up slowly.
>
> **4. Pension rebalancing flows (Harvey, Mazzoleni & Melone; NBER working paper 33554, reels #114 and #9).** When stocks are overweight in balanced funds, equities fall about 17 bps the next day. It's the only idea in the pile that is free, works in a Roth (shift part of the equity sleeve into a bond ETF such as IEF for a day or two) and isn't already in the ledger.
> - Problems: the effect only appears after 1997 (the 1961–1997 coefficient is about zero). A discussant flagged that the rebalancing threshold was tuned on the same data. L&G (Legal & General's asset-management arm) found no relationship from 2020 to mid-2025 using Goldman's flow estimates.
> - Next step: run your power check first, which spends no trial, with the post-publication haircut applied. My guess is it closes on power like B-8 and T-408 did, but it's cheap to find out.
>
> **Dropped on the facts, no trial needed**
>
> - FDA 510(k) "public before the press release" (#3): the premise is wrong. FDA's own page says that database updates weekly, and its download files and API update monthly. The company receives the clearance letter first.
> - Index-inclusion flows (#61): the S&P 500 addition effect fell from 7.4% in the 1990s to statistically zero in the 2010s (Greenwood & Sammon, Journal of Finance 2025).
> - Shannon rebalancing (#4): for 85/15 SPY/MTUM the gain is roughly 0.03–0.04%/yr. That's my estimate from assumed volatilities (17% and 16%) and correlation (0.9), not measured. A 50/50 stock/cash version gives up far more equity return than it harvests.
> - Free 88 GB minute dataset on Hugging Face (#28): unknown source, survivorship and licence, so it fails your data rules.
> - Amazon review scraping (#22): likely breaks Amazon's terms, and has no point-in-time archive.
>
> **Already answered by the project**
>
> | Reel idea | Your test and result |
> |---|---|
> | Night trading (#33) | T-135: a real return (t 5.69) that can't be captured after costs |
> | Covered calls, cash-secured puts, selling premium (#44, #123) | T-122, T-174, T-261: zero return beyond market exposure; put-writing sells the crash protection the book needs |
> | Insider buying, copying 13F filings, Pelosi tracker (#21, #32, #161) | T-144, T-145, T-381: refuted |
> | Post-earnings drift (#44) | T-265: robust null |
> | Indicator tier lists (MACD, RSI, Donchian, volume) | T-196 and T-365: 0 of 13 price signals pass |
> | Pairs trading (#1, #20, #52) | Needs shorts; the long-only half falls inside T-365 |
> | Momentum (#36, #141) | Deployed as MTUM (T-320); the small-cap (T-381) and sector (T-213) versions are refuted |
> | Hidden Markov regimes, VIX/credit/put-call timing, buy-the-dip with cash reserves | Already in the regime engine; the crash-timing line of research was closed (T-178); contribution timing closed (T-250, T-421) |
> | Kelly sizing, Calmar ratio, leverage | T-396 and T-399 |
> | Futures-positioning (COT) data (#40, #62) | Your census skipped it: null on the S&P and reported 3 days late; the documented premium needs futures and shorts |
> | Kronos / TimesFM forecasting models | `[NN-AI-GATE]` (price data is exhausted) and T-434 |
> | Multi-agent and self-rewriting AI traders (#24, #25, #72) | Your two analyst arms already run; every self-rewrite would count as a new trial |
> | Satellite images, prediction markets, news tone | T-335 parked; T-407 closed; T-289 null |
>
> The reels' better advice (paper trade first, walk-forward testing, expect published edges to decay, keep the AI out of order execution) is already standing practice here.
