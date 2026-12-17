---
task_id: T-437
title: The user's "Trading_machine" reel collection (187 reels with trading content, 1,386 idea entries) checked against the project's own record — what is new, what is already answered, what the facts drop, and four items worth doing
date: 2026-12-17
type: SOURCE REVIEW (no measurement; nothing run; no model call; no backtest)
status: AWAITING INDEPENDENT REVIEW. Every claim below is numbered (§7) so a second agent can agree or disagree with each one. N_trials 0.
source: docs/Sources/reel_ideas_t437_source_2026-12-17.md (the user's pasted review, verbatim except the user's own account name)
follow-ups: T-438 (name-blind check of the event desk), T-439 (the semiannual-reporting defect in the fundamentals lag, propose-first), T-440 (option-implied move as the event desk's yardstick, design only), T-441 (pension-rebalancing pressure, pre-data power check)
---

# T-437: the reel ideas, checked against the record

## 0. The answer

The user collected 235 Instagram reels about trading and AI trading machines and had them summarised (187 with trading content, 1,386 idea entries; 48 with none). On 2026-12-17 the director read the summary and checked each idea against this project's ledger, state docs and code, and checked four outside facts on the web.

**Most of the ideas have already been tested here and failed, or cannot be held in the Roth (no shorts, no futures, options at Level 2 only).** Nothing in the pile is a large new source of return. The chat reply named four items worth doing. Writing this record closed the first one on the project's own evidence (§2 X7), so **three remain**, and none spends a trial before its own power check:

| # | Item | What it is | Cost | Ledger row |
|---|---|---|---|---|
| 1 | ~~Name-blind check of the event desk~~ **CLOSED UNRUN** | The reel's claim (hide the names and the model's "skill" changes, because it memorised famous companies) is what T-339/b already found: even a full entity scrub left the model naming 32.4% of texts (bar ≤ 10%), and that is why every desk here is scored forward only. What is left, "does the forward desk react to the name?", has no decision it could change: a prompt change could not be judged in under years (T-434). | $0 | T-438 |
| 2 | **The SEC's semiannual-reporting proposal exposes a defect** | The fundamentals code computes "year-over-year" asset growth as four rows back (`shift(4)`). A twice-a-year filer, or any company with a missing quarter, silently gets a different horizon. Fix: look up the row about one year earlier by date, and fail when there is none. Propose-first: it can move canonical numbers. | code only | T-439 |
| 3 | **The options market's implied move as the event desk's yardstick** | Does the desk's materiality score rank realised moves better than the free straddle-implied move from the T-416 archive? An evaluation, not a trade. Overlap between the archive (45 mega-caps) and the desk's mostly small and mid-cap filings is thin, so this needs its own power count first. | design only | T-440 |
| 4 | **Pension rebalancing pressure** | Harvey, Mazzoleni & Melone (NBER WP 33554) report that equities fall the day after balanced funds are overweight stocks. Roth-legal in form (move part of the equity sleeve to a bond ETF for a day). Expected to close on power, like B-8 (T-386) and T-408. | arithmetic only | T-441 |

**Writing this record found seven errors in the director's own chat reply of 2026-12-17** (§2). The three that matter:

- The reply said "nothing in the code masks names". That is false: `intelligence/analyst/anonymizer.py` exists, and T-339/b already ran the test the reel describes. This closes item 1.
- The analyst desk's past inputs cannot be replayed (T-434).
- The reply's "the analyst scores worse than a constant guess" was already corrected by T-434.

## 1. The source and how it was checked

- **Source.** The user pasted a review titled "Trading_machine — every strategy, concept, and aspect". It covers 235 reels from the user's saved collection (256 listed, 243 retrievable: 235 reels, 5 carousels, 3 ads). It is stored verbatim at `docs/Sources/reel_ideas_t437_source_2026-12-17.md`, except that the user's own Instagram account name is replaced by `[the user's account]`. The public creators' handles and reel links are kept so every idea can be traced to its reel.
  - 1,386 entries across 187 reels with trading content; 48 reels with none (mostly AI-coding reels), listed at its end.
  - By category: concept 426, tool-platform 269, strategy 232, indicator 134, market-structure 132, risk-management 114, other 62, psychology 17.
  - Reels are numbered `### 1.` to `### 187.` in the source; "reel #n" below means that heading.
- **The project's record.** Each idea was checked against `docs/State/TASK_LEDGER.md`, `docs/State/CURRENT_STATE.md`, and the code where a claim is about code.
- **Outside facts.** Four claims were checked by web search on 2026-12-17 (§4 and §3 item 2/4 list the URLs).
- **Not checked.** The `data/` tree is not in the cloud container this was written in. No number here was computed from project data. The "Blindfolded" paper cited by reel #63 was not read; only the reel's description of it is reported.

## 2. Corrections to the 2026-12-17 chat reply

The reply is quoted in full in §8 so a reviewer can see what was said. Writing this record found seven things wrong or loose in it. X7 is the one that changes a recommendation.

| # | The reply said | Correction | Evidence |
|---|---|---|---|
| X7 | "Nothing in the code masks names today", so item 1 was new. | **False, and item 1 is already answered for the reel's claim.** `intelligence/analyst/anonymizer.py` (T-339b) scrubs names with an entity recogniser, checks its own output, and drops any text it cannot clean. T-339/b ran an anonymized historical evaluation twice and voided it twice. Run 1 (ticker only): the model identified 25 of 40. Run 2 (full scrub): 32.4% identified against a ≤ 10% bar, because "identity lives in what a company DOES", and about 30% of texts could not be scrubbed at all. Its verdict, "anonymized history CANNOT shortcut the forward record", is the reel's point, reached here first. The reply's grep searched `paper_trader/`, `core/` and `engines/` but not `intelligence/`, where every LLM desk lives. | T-339/b ledger row; `intelligence/analyst/anonymizer.py` lines 1–17. |
| X1 | Item 1 would "re-run about 200–400 filings the desk already read" for "your analyst and event desk". | **The analyst desk cannot be replayed.** Only a hash of each analyst input is kept. Item 1 covers the 8-K event desk only. Its inputs are public SEC filings, which can be fetched again by accession number, and each ledger row keeps the SHA-256 of the exact text the model read, so a re-fetch can be checked byte for byte. | T-434 outcome: "A replay on past days is impossible (only a hash of each input is kept)". `intelligence/event_call/event_service.py`: `build_document_bundle` (the model sees `symbol`, `document_ref`, `file_date`, `item_code`, `event_class_hint`, `document_text`, exhibits); the raw archive keeps only `input_bundle_sha256`; the ledger keeps `event_call.input_document_sha256`. |
| X2 | "the analyst's first official score was worse than a constant guess (−0.093 on 335)". | **Superseded.** That line is from the 2026-12-02 entry in CURRENT_STATE's history. T-434 (2026-12-15) corrected it: the eval compared against the scored rows' own mean, known only in hindsight; against rates known beforehand the analyst and the base rate are about level, and neither sign is evidence yet. It is not a reason for item 1. | T-434 outcome; `[NN-SUPERSEDED]`. |
| X3 | Pension flows were in "reels #114 and #9". | **#9 is wrong**; it is about cap-weight concentration. Only reel #114 has the pension idea, and in a different form: *quarter-end* forced rebalancing, citing a Goldman flow estimate ($19B). The Harvey–Mazzoleni–Melone paper is the director's addition, the academic test of the mechanism; no reel cites it. | Source, reel #9 and reel #114. A text search of the source for "pension" or "Mazzoleni" finds reels 27, 37, 90, 112 and 114; only #114 is about rebalancing flows (the others mention pensions in passing, about VWAP or moving averages). |
| X4 | "Insider buying, copying 13F filings, Pelosi tracker (#21, #32, #161)". | The Pelosi tracker is in reels **#14 and #15**. #21 (copying a fund manager's filings) and #32 and #161 (13F) are correct for the other two ideas. | Source. |
| X5 | Item 1 would cost "about $2–4". | **Understated** once the design includes a run-to-run noise arm (without it, a flip rate cannot be read: the same model on the same filing may not repeat its call). About 200 filings × (a re-run as filed + a masked run + a short recognition question) is ≈ 600 calls, about $3–8 at the observed $0.006–0.019 per event call. The script has a hard spend cap and refuses to start if its own estimate is above it. | Per-call cost: T-304/T-412 records; the cap in T-438's script. |
| X6 | (Process) The reply proposed ledger rows marked "in-flight". | The ledger lint accepts only done, refuted, superseded, dispatched, blocked. Open rows are `dispatched`. | `scripts/doc_lint.py` `TASK_LEDGER_VALID_STATUSES`. |

## 3. The four items (one closed on writing; three worth doing)

### Item 1 (T-438): does the event desk react to the company's name rather than the filing? — CLOSED UNRUN

- **The reel.** #63 cites an arXiv paper, "Can Blindfolded LLMs Still Trade?", described as: hiding company names made models trade completely differently, because they traded on famous names memorised in training ("hide the names, the genius dies"). The paper itself was **not read** for this record.
- **Already answered here, in the reel's own terms.** T-339/b asked whether an anonymized history could stand in for the forward record. With a full entity scrub (`intelligence/analyst/anonymizer.py`), the model still named 32.4% of texts (bar ≤ 10%), and about 30% of texts could not be scrubbed at all. The project concluded that anonymized history cannot replace forward scoring, which is why every desk is scored only on outcomes after the model's training cutoff (`[NN-AI-GATE]`; T-304: "Zero historical LLM calls EVER"). The memorisation literature is already cited ("The Memorization Problem", arXiv:2504.14765).
- **What is left, and why it is closed anyway.** Forward scoring removes outcome look-ahead. It does not stop a model reacting to a famous name rather than to what the filing says. A name-blind re-read of the event desk's past filings could measure that:
  - those filings can be re-fetched from EDGAR and checked against the recorded `input_document_sha256`;
  - the analyst desk's inputs cannot be replayed (T-434).

  But no decision depends on the answer:
  - **If calls move with the name,** the only lever is a masked prompt version. Whether that version forecasts better could only be judged forward, and T-434 found that telling a better forecaster from the current one takes roughly 6–22 years.
  - **If calls do not move,** nothing changes.
  - **Either way, the desk's forward gate judges it regardless:** ≥ 30 closed positions per event type with a block-bootstrap `diff_ci_low` > 0 (T-304/T-322).
  - **T-339/b also predicts the masking would leak:** 8-K cover pages carry the registrant's name, address and CIK, and the text describes what the company does.
- **Verdict.** Closed unrun; N_trials 0; no script built. It reopens only if a forward failure of the event desk needs explaining, and then as a diagnostic of that failure. Estimated cost if ever run: about 200 filings × 3 calls (as filed, masked, "which company is this?") ≈ $3–8.

### Item 2 (T-439): the semiannual-reporting proposal, and the `shift(4)` defect

- **The reel side.** Several reels discuss earnings and filings. The proposal itself was checked on the web, not taken from a reel.
- **The proposal (web-checked 2026-12-17).**
  - SEC file S7-2026-15, proposed 2026-05-05 (release 33-11414; Federal Register 2026-05-07). It would allow an optional semiannual report (a new Form 10-S) in place of the Q1/Q3 10-Qs.
  - Comments closed 2026-07-06, with a record of about 280,000 letters. There has been no SEC action as of mid-December 2026.
  - FASB discussed on 2026-12-16 making its standards "frequency-agnostic".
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
    - a company with a missing quarter today gets a 15-month change;
    - a twice-a-year filer would get a two-year change.
  - The per-row ratios on lines 238–249 (`roe`, `roa`, `gross_profitability`, `sloan_accruals`) divide a period's flow by a balance. A six-month row would roughly double them against a quarterly peer.
  - Edges that read these fields include `accruals_inv_asset_growth_edge.py`, `accruals_inv_sloan_edge.py`, `quality_roic_edge.py` and `quality_gross_profitability_edge.py`.
  - This is the "plausible wrong number" that `[NN-FAIL-CLOSED]` forbids.
- **Not checked.**
  - How often SimFin rows have gaps today; the data is not in this container.
  - How SimFin would represent a semiannual filer in its quarterly file.
  - Whether other fundamentals paths share the pattern.
- **Proposed fix (propose-first; it can move canonical numbers):**
  - Find the prior row by its period end, within a tolerance of about 365 days.
  - Return NaN, counted in the census, when there is no match.
  - Flag any row whose period is not about 3 months long.
  - A census count of rows affected on the current substrate comes first, so the size of the change is known before anything is approved.
- **Optional, free and clean:** pre-register now the hypothesis "companies that elect semiannual reporting underperform", before any such data exists.

### Item 3 (T-440): the option-implied move as the event desk's yardstick

- **The idea.** The T-416 archive stores daily option snapshots (implied volatility, greeks, bid/ask) for 49 symbols. From it, the market's expected move around a filing can be read for free. The question: does the desk's materiality score rank the realised |move| better than the straddle-implied move does? If not, the desk adds nothing the options market does not already price.
- **Related but different.** T-413 (E-1) used the implied move to *trade* earnings straddles and was closed unrun on power. T-424 tested forecasts with and without a data source and was closed unrun on power. T-410's census lists implied moves as a display-only "screen" input. None evaluates the event desk against the implied move.
- **Limits.**
  - The archive covers SPY, QQQ, IWM, XSP and 45 mega-caps (`config/options_archive_universe.json`), and only since 2026-11-24.
  - Widening it to the S&P 500 (T-423) is blocked on Alpaca's terms.
  - The desk reads every 8-K filer in its forward panel (no universe filter is passed in `intel_pulse.py`). Most filers are small and mid-caps, so overlap with the 45 single names is probably small. This is **not verified**: counting the overlap is the first step of T-440.
  - T-434 showed how few independent answers a year such questions yield.
- **Next step.** Design only, then a power count: how many qualifying (filing, implied move) pairs per year, and what difference in rank correlation they could detect. Expected to close on power until T-423 unblocks.

### Item 4 (T-441): pension rebalancing pressure

- **The reel.** #114: pensions, sovereign funds and target-date funds rebalance to target weights on the last trading day of each quarter; Goldman estimated $19B of forced pension buying.
- **The paper** (added by the director; no reel cites it): Harvey, Mazzoleni & Melone, "The Unintended Consequences of Rebalancing", NBER WP 33554 (revised January 2026).
  - When stocks are overweight against balanced-fund targets, US equities fall about 17 bps the next day and bonds gain about 3–4 bps.
  - The effect is significant only after 1997: 1961–1997 Threshold coefficient −0.0157, not significant; 1997–2023 −0.3685***.
  - A theoretical front-running portfolio returned 9.9% a year.
- **Against it.**
  - The discussant (Kent Daniel) flagged that the rebalancing threshold δ was calibrated in-sample, a multiple-comparisons problem.
  - L&G (Legal & General's US asset-management arm) found no relationship from 2020 to June 2025 using Goldman's flow estimates.
  - McLean–Pontiff: published anomalies lose about 26% out of sample and 58% after publication.
- **Sources:**
  - https://www.nber.org/papers/w33554
  - https://www.nber.org/system/files/working_papers/w33554/w33554.pdf
  - https://kentdaniel.net/discuss/2025/HMM.pdf
  - https://am.landg.us.com/insights/insights-blog/a-rebuttal-of-rebalancing-downsides
  - https://blogs.cfainstitute.org/investor/2025/04/10/rebalancings-hidden-cost-how-predictable-trades-cost-pension-funds-billions
- **Why it is on the list.** It is free, it is Roth-legal in form (a day or two in a bond ETF such as IEF instead of equity), and it is not in the ledger.
- **Next step.** A pre-data power check from the paper's own published numbers, with the post-publication haircut. It consumes N_trials 0. The 1961–1997 history is a placebo, not extra power.
  - The reel's quarter-end form sits next to the turn-of-month timing that B-8 (T-386) closed on power (MDE ~0.9 vs a plausible ≤ 0.3).
  - It also sits next to T-421's contribution-day question.
  - **Expected verdict: close on power.**
- **What the power check must not do.** Read any return outcome from project data. Its inputs are the paper's published effect sizes and frequencies, and the frozen bar (N_eff ≈ 372, z ≈ 2.96).

## 4. Dropped on the facts (no trial needed)

| Reel | Idea | Why it drops | Source |
|---|---|---|---|
| #3 | FDA 510(k) clearances are posted to a public database "instantly", 12–24 h before small companies' press releases: buy in the gap. | The premise is wrong. FDA's page says the 510(k) database is **updated weekly**; the downloadable files are replaced about the 5th of each month; openFDA updates monthly. The company receives the clearance letter first. | https://www.fda.gov/medical-devices/510k-clearances/downloadable-510k-files ; https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpmn/pmn.cfm ; https://open.fda.gov/apis/device/510k/ |
| #61 | Index-inclusion flows (mega-IPO sympathy trade; forced index buying of an added name, pro-rata selling of the rest) | The S&P 500 addition effect fell from about 7.4% in the 1990s to statistically zero in the 2010s; deletions about −0.6% (Greenwood & Sammon, Journal of Finance 2025). The pro-rata selling of existing members is tiny per name, and the sympathy legs are short-horizon discretionary trades. | https://doi.org/10.1111/jofi.13410 ; https://www.nber.org/papers/w30748 |
| #4 | Shannon's 50/50 stock-and-cash rebalancing ("volatility harvesting") | For this book's 85/15 SPY/MTUM the rebalancing bonus is about ½·w₁·w₂·Var(spread) ≈ ½·0.85·0.15·0.0055 ≈ **0.03–0.04%/yr**. This is an *estimate*, from assumed vols (MTUM 17%, SPY 16%) and correlation (0.9) giving spread variance ≈ 0.0055; it is not measured. A 50/50 stock/cash version gives up far more equity premium than it harvests. | Arithmetic above. |
| #28 | A free 87.7 GB minute-level US stock dataset on Hugging Face (1992–2026) | Unknown provenance, survivorship handling and licence. It fails the project's data rules (point-in-time, survivorship-aware, licensed). | Source, reel #28. |
| #22 | Amazon review tone predicts sales and returns (Jin, "More than words") | Scraping Amazon reviews likely breaks Amazon's terms, and there is no point-in-time archive to test on honestly. | Source, reel #22. |

## 5. Already answered by the project

| Reel idea (reels) | The project's test and result |
|---|---|
| Overnight / night trading (#33; also 14, 15, 57, 63, 93, 121, 167, 186) | T-135: overnight α +13.9%/yr, t 5.69, but the tradeable close-to-close α is −1.05%, t −0.41: real but not capturable after costs. |
| Covered calls, cash-secured puts, selling premium (#44, #123) | T-122 and T-174: VRP refuted (zero α; the Sharpe is market beta). T-261: put-write sells exactly the crash convexity the sleeve needs. |
| Insider buying, copying filings, Pelosi tracker (#14, #15, #21, #32, #161; insider also #38, #97, #131–133, #142, #154, #173) | T-144: Form 4 insider clusters, a dual-universe miss. T-145: 13F crowding missed, and the structured-event lane closed as a class. T-381 (B-2): small-cap insider clusters refuted. |
| Post-earnings drift (#44) | T-265: robust null on a survivorship-complete small-cap panel. |
| Indicator tier lists (MACD, RSI, Donchian, volume, Bollinger) | T-196: H0 for the single-gene Foundry vocabulary. T-365 (B-1): 0 of 13 cross-sectional price signals pass. |
| Opening-range breakout, intraday momentum, VWAP (#44 and others) | T-270: intraday closed with evidence (Gao momentum absent even gross; ORB-1x negative). |
| Pairs trading (#1, #20, #23, #52, #116) | Needs a short leg, which the Roth does not allow. The long-only half falls inside T-365. |
| Momentum (#36, #141 and others) | Deployed as MTUM 15% (T-320, the only CI-significant tilt). The small-cap (T-381) and sector-ETF (T-213) versions were refuted or null. |
| Hidden Markov regimes, VIX / credit / put-call timing, buy-the-dip with a cash reserve (#6, #105 and others) | In the regime engine already (`hmm_p_crisis`, AUC 0.887). The crash-timing lane closed (T-178); the de-gross overlay was refuted (T-118 line). Contribution timing: T-250, T-421. |
| Kelly sizing, Calmar, leverage (#64, #164, #181) | T-396: half-Kelly ≈ 1× with real vehicles; hold 1×. T-315/T-399: no static leverage arm beats 1×. |
| Futures positioning, COT (#40, #62; also 50, 56, 68, 77) | The T-410 ideas census skipped it: null on the S&P and published three days late; the documented premium needs futures and shorts. |
| Dealer gamma / GEX (9 reels) | T-410: vol-timing class; at most a later conditioner, never a first trial. |
| Kronos / TimesFM foundation models on prices (#30, #47, #79, #95, #104, #109, #110, #187) | `[NN-AI-GATE]`: a foundation model on OHLCV is the same exhausted source. T-434: a stronger model can't be told apart from the current one in under about 6 years. |
| Multi-agent and self-rewriting AI traders (#24, #25, #26, #72, #99, #119, #174, #187) | The project already runs two analyst arms (constrained and agentic). Every self-rewrite would be a new trial against honest N. |
| Satellite images, prediction markets, news tone (#11, #79, #91, #103; #25, #31, #51, #118, #125, #142) | T-335: satellite parked. T-403/T-407/T-420: prediction markets closed. T-289: news-interaction tests null. |
| Equal-weight vs cap-weight rotation (#9) | **Not in the ledger as a test.** It is a style tilt; B-9 (T-380) refuted multi-factor tilts at deployable weights, and T-318 found small-value straddles zero. A reviewer may judge whether it deserves its own row (§6). |

## 6. What the reply did not address

The reply did not discuss every recurring theme in the source. These are named here so the reviewer can judge whether any deserves its own row:

- **ICT / "smart money" concepts (15 reels) and support/resistance (15 reels).** Discretionary chart reading. Outside the system's daily, rule-based scope, and inside T-365's refutation where it can be made into a rule.
- **CTA positioning and quarter-end window dressing (#114).** Flow commentary. The rule-based form overlaps T-386 (turn-of-month timing) and item 4.
- **Equal-weight vs cap-weight (#9).** See §5. No dedicated test exists. The nearest are T-380 and T-318.
- **The many tool and platform reels** (Alpaca bridges, MCP servers, cron bots; 269 tool-platform entries). The project's paper fleet already does this, with fail-closed gates the reels do not have.

## 7. Claims register (for the independent review)

Each claim has a check a reviewer can run. "Repo" means the repository at the commit that adds this file.

| ID | Claim | How to check |
|---|---|---|
| C-01 | The source has 187 reels with trading content, 1,386 entries, 48 with none. | Read the source's header. |
| C-02 | Reel #63 cites "Can Blindfolded LLMs Still Trade?" | Source, reel #63. |
| C-03 | **(The reply's claim, now marked FALSE.)** "Nothing in the code masks names." An anonymizer exists (T-339b), and T-339/b already tested the reel's claim and voided it twice. The live event desk's bundle is not masked. | `intelligence/analyst/anonymizer.py`; T-339/b row; `intelligence/event_call/event_service.py` `build_document_bundle`. |
| C-04 | The analyst desk's past inputs cannot be replayed; only a hash is kept. | T-434 row in the ledger. |
| C-05 | The event desk's inputs can be re-fetched and verified: the ledger keeps `document_ref` (accession#item) and `input_document_sha256`. | `event_service.py` `_to_ledger_record` and `interpreted_text`. |
| C-06 | "Worse than a constant guess (−0.093 on 335)" is superseded by T-434. | T-434 row; CURRENT_STATE line 3 history (2026-12-02 entry). |
| C-07 | `simfin_adapter.py` lags asset growth by four rows, not by date. | `engines/data_manager/fundamentals/simfin_adapter.py:251–256`. |
| C-08 | The panel is indexed by (Ticker, Report Date) from SimFin's quarterly files. | Same file, lines 52, 132–134, 199–206. |
| C-09 | The per-row flow ratios would roughly double for a six-month row. | Same file, lines 238–249 (flow ÷ balance, no annualisation). |
| C-10 | SEC S7-2026-15: proposed 2026-05-05, comments closed 2026-07-06, ~280,000 letters, no final action by mid-December 2026. | URLs in §3 item 2. |
| C-11 | FASB discussed "frequency-agnostic" standards on 2026-12-16. | The Bloomberg Tax URL in §3 item 2. |
| C-12 | The T-416 archive covers 49 symbols (4 index/ETF + 45 single names) since 2026-11-24; T-423 is blocked. | `config/options_archive_universe.json`; T-416 and T-423 rows. |
| C-13 | Item 3 is not a duplicate of T-413, T-424 or T-410. | Those rows and `docs/Sources/ideas_census_desk_t410_2026-11-20.md`. |
| C-14 | Harvey–Mazzoleni–Melone: about −17 bps next-day equity return when stocks are overweight; bonds +3–4 bps; significant only from 1997 (−0.0157 n.s. before; −0.3685*** after); 9.9%/yr theoretical front-running. | NBER w33554 PDF. |
| C-15 | Kent Daniel's discussion flags in-sample calibration of the threshold. | kentdaniel.net discussion PDF. |
| C-16 | L&G found no relationship 2020 – June 2025 using Goldman's flow estimates. | The L&G blog URL. |
| C-17 | Only reel #114 has the pension-rebalancing idea; #9 does not. | Source. |
| C-18 | Pension rebalancing is not already in the ledger. | Grep the ledger for pension, rebalancing pressure, Harvey. |
| C-19 | FDA's 510(k) database updates weekly; download files monthly; openFDA monthly. | FDA URLs in §4. |
| C-20 | Greenwood & Sammon: S&P addition effect 7.4% in the 1990s → statistically zero in the 2010s. | JF 2025 / NBER w30748. |
| C-21 | The Shannon bonus for 85/15 SPY/MTUM is about 0.03–0.04%/yr under the stated assumptions. | Recompute ½·0.85·0.15·σ²(spread) with σ_MTUM 17%, σ_SPY 16%, ρ 0.9. |
| C-22 | Each "already answered" row in §5 matches the cited T-row's outcome. | The ledger rows named. |
| C-23 | Reel numbers in §5 are correct. | Source. |
| C-24 | Ledger statuses allowed: done, refuted, superseded, dispatched, blocked. | `scripts/doc_lint.py`. |
| C-25 | The overall verdict: nothing in the pile is a large new source of return; three items are worth doing (items 2–4), none spends a trial before its power check. | Judgement; the reviewer should say whether any dropped or "already answered" idea deserves a row. |
| C-26 | Item 1 is closed correctly: T-339/b answers the reel's claim, and the residual forward question has no decision attached (T-434's 6–22 years). | T-339/b and T-434 rows; §3 item 1. |
| C-27 | The event desk reads every 8-K filer (no universe filter). | `paper_trader/intel_pulse.py` around line 447 (`pulse_step(` call); `intelligence/event_call/eightk_feed.py` `new_8k_documents`. |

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
