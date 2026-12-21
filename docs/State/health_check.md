# Code Health Tracker

Living document tracking the current quality state of the codebase. 
Maintained by the `engine-auditor` and `code-health` subagents — they 
append findings as they discover them. Resolved items move to the 
"Resolved" section with a date.

This is the source of truth for SESSION_PROCEDURES.md Path 2 
("Critical findings"). When the user asks what's next, this file is 
checked before the roadmap.

If this file appears empty or stale, run the engine-auditor against 
recently-touched engines or the code-health subagent across the 
codebase to populate it.

---

## Active Issues

Findings are listed in priority order: HIGH first, then MEDIUM, 
then LOW. Within each severity, list newest at the top.

### HIGH

### [HIGH] The canonical price cache's pre-seam "drip" is ERA-WRONG, not an approximation: it OVER-counts dividends by ~0.58× yield from 2011-Q2 to each name's seam and UNDER-counts them 2003–2010 — and cutover option (a) as ruled KEEPS it (director, 2026-11-11; found by the B-2 worker, measured by a read-only investigation)
- Engine: data substrate — `scripts/merge_stooq_alpaca_substrate.py` (T-082b merge), `engines/data_manager/tr_writer.py` (the option-(a) writer), `data/processed/*_1d.csv`, `data/processed/_merge_meta.json`
- First flagged: 2026-11-11. The B-2 (T-381) census saw MO/T/VZ/O/XOM/KO beat both T-265 and raw Stooq by about their yield each year 2016–2019 and match from 2021; the director spot-checked it (cache MO 2016 +26.1%, VZ +25.2%, T +34.1%; SPY exact) and dispatched a read-only investigation.
- Anchor: `scripts/merge_stooq_alpaca_substrate.py:229` contains `ratio = np.exp(fit["a"] + fit["b"] * t)` — applied to every pre-seam bar; the two-end log-linear fit is at lines 186-198 and rests on the wrong premise at lines 13-15 ("Stooq's data is total-return adjusted"); engines/data_manager/tr_writer.py lines 45-55 keep the pre-seam bars scaled by a constant under option (a), so the returns are carried forward unchanged
- Description: raw Stooq is dividend-adjusted by ERA: the share of each dividend it misses is ≈ 0% for ex-dates 2011-Q2 → 2022-Q4, ≈ 100% for 2003-Q2 → 2011-Q1 and from 2023-Q1, ≈ 0% for 2000 → 2003-Q1. The merge's fitted slope b is therefore Stooq's missed 2023–26 dividends smeared over the whole overlap, then applied backward on top of bars that were ALREADY total return. Measured against a yfinance Adj Close reference proven both ways (it reproduces SPY's published TR every checked year and matches T-265 to a median 0.003 pp/yr): excess = −0.05 + 0.56 × trailing yield over 285 name-years 2012→seam (R² 0.47; 0.58 per name vs the 2023–25 yield, R² 0.87); 2003–10 is an UNDER-count (intercept −0.77 pp/yr); post-seam 0.00; seven non-payers 0.00. Examples (log pp/yr, 2012→seam): MO +4.6, PFE +4.0, VZ +3.6, O +2.7, XOM +1.9, KO +1.6. Across the 730 files: b > 0.5 %/yr in 334 (45.8 %), > 1 %/yr in 200, > 2 %/yr in 49; an independent T-265 check matches b within 0.5 pp on 519 of 531 names (the other 12 are spin-offs/reused tickers). Seams: 2018-01-02 (474 names), **2020-04-09 (100 names, MO/VZ/XOM/KO/PFE/JNJ/PG among them — so "post-2018 exact" is FALSE for them under option (a))**, 6 others. Before 2000: not established. The cutover proposal §1 recorded the drip's error as "not systematic" (median −0.10 %/yr per file, start→seam) — that median is two eras of opposite sign cancelling. Also: `_merge_meta.json`'s `implied_annual_div_yield_pct` understates the applied drift (a per-calendar-day slope × 252).
- Blast radius: every measurement reading `data/processed/` over a pre-seam window. **B-1 (T-365, the decisive price-vocabulary test) → "re-verify required on a corrected substrate"**: its forward returns tilt toward high-yield names 2011–2019 and away from them 2003–10; value, low-vol and momentum deciles hardest hit; its null is not a clean refutation of those signals until re-run. The 29 RR-1 equity-book verdicts and any Discovery/Gate-7 window reaching before a seam carry it too. Price-LEVEL consumers (market cap = close × shares in the value signals; dollar-ADV) read levels deflated by a further exp(−b·years-to-seam) — direction from construction, not measured. UNAFFECTED: SPY and the T-306 family, `tr_reconciled/`, the T-265 panel, windows starting after 2020-04-09 — so B-9 (yfinance snapshot), B-2 (T-265) and B-5 (T-306) in flight today are clean. B-4 (built on B-1's panel) must NOT run until the substrate is fixed; B-6 must read a clean price source.
- Status: OPEN — the fix is a SUBSTRATE change ⇒ the USER's ruling (`[NN-SUBSTRATE-REVERIFY]`); it reopens the 2026-10-22 cutover ruling, whose premise (cutover §1, "not systematic") this measurement refutes. Recommended fix ("option (a′)"): for Stooq bars from 2011-Q2 on (already total return) apply b = 0 and only a constant rescale at the seam; for 2003-Q2 → 2011-Q1 add the missing dividends from a dividend source (yfinance for live names; a labelled per-era approximation for delisted ones). Acceptance: excess vs T-265 = 0.00 ± 0.05 pp in every pre-seam year for all 531 overlapping names. Record corrections owed: cutover §1's "not systematic", the `drip` label in `tr_writer.py:122-124`, the merge docstring. Evidence (scratch, not committed): the investigation's scripts and outputs under the director session's scratchpad `divcheck/` (`yearly.csv`, `period_table.csv`, `universe_t265_check.csv`).
- Addendum 2026-11-11 (T-384, the option-(a′) candidate built on a COPY, `research/drip-fix-candidate-t384`; proposal `docs/Sources/proposal_drip_fix_a_prime_2026-11-11.md` on that branch): the candidate FAILS its own pre-declared acceptance test — (i) vs T-265 1,771/1,830 name-years pass (the cache: 747), per-year medians 0.006–0.008 pp (cache 0.65–0.90); (ii) vs yfinance 2000–2015 medians 0.003–0.013 pp, only 2013 p95 0.350 > 0.30; (iii) six non-payers fail via (i); (iv) post-seam 575/575 byte-identical — and every failure traces to NON-dividend Stooq defects the cache carries too (the cache fails 55 of the same 59 name-years). Three further defects it surfaced: **(1) Stooq transient price blocks** — 4,517 runs since 1995 of bars ≈ one dividend off that revert within days (2013 month-end closes on ~85 names); **(2) unapplied 2012–19 spin-offs** in raw Stooq (APD, CAG, HPE, HLT, HON, GE, BIIB, VNO …), carried by the cache; **(3) the PRE-2003 dividend gaps are PER NAME, not global** — KO and XOM miss EVERY dividend since 1970, BA misses 1980–99, 16 % of measured pre-2000 ex-dates are missed — correcting the investigation's "≈ 0 % missed 2000→2003-Q1" for those names; plus POM's −90.8 % seam-day return. 54 files' pre-reference spans are labelled UNVERIFIED, 11 reference-less names take a declared cross-sectional approximation. Candidate: `~/Dev/_substrate_candidates/drip_fix_a_prime_2026_11_11/` (0.93 GB; processed/ md5 5646d03d…). Recommendation to the USER: do not cut over on option (a) as ruled; adopt (a′) labelled as failing its test; repair the spin-offs and transient blocks as a separate unit under the same unchanged test. Independent review: round 1 SOUND with two MAJORs (the no-reference approximation added dividends to known non-payers; test (ii) is circular in the missed eras) → **v4** (`~/Dev/_substrate_candidates/drip_fix_a_prime_v4_2026_11_11/`, processed/ md5 2cee41ef…): no-reference spans stay raw Stooq, labelled UNVERIFIED (12 files, 15,487 bars); the evidence split into INDEPENDENT (drip removal — (i) vs T-265, the 2011–15 captured era: name-years > 0.30 pp 1,725 → 92 of 2,568; the step audit) and CIRCULAR BY CONSTRUCTION (the missed-era dividend restoration vs yfinance). Acceptance identical to v3 (still FAILS on non-dividend Stooq defects). Round 2: SOUND. Correction to this row's commit subject (`62ec0cf`, immutable): "15× closer to the reference" overstated the evidence — the independent improvement is the drip REMOVAL; the missed-era restoration is checked only for self-consistency, SPY and the era edges. **USER RULING 2026-11-12: ADOPT (a′) v4 now** for the cutover, labelled as failing its own test — amending the 2026-10-22 option (a); the Stooq spin-off/transient-block repair is a separate unit under the same unchanged test. Row stays OPEN until the cutover writes it into canon (the tr_writer change is owed).
- Addendum 2026-11-12 (T-387, the cutover WRITER for (a′), USER RULING 2026-11-12 — branch `feat/cutover-a-prime-writer-t387`, NOT merged; nothing canonical written): the (a′) logic moved to ONE module, `engines/data_manager/era_tr.py` (the T-384 script imports it); `tr_writer.era_tr_rewrite` rewrites a merged file's pre-seam span drip → `era_tr` offline, with write-time step and splice audits; new label `era_tr` (the census reads it with each file's UNVERIFIED spans; the `pre_seam_drip_gap` guard class covers it; `full_refetch` keeps a kept span's recorded label, never relabelling era_tr as drip); cutover-day CLI `cutover_step1_pass era-tr` / `fresh-copy --from`. ACCEPTANCE: on a copy of the canonical inputs the writer's output equals v4's processed/ file for file — 1,150/1,150, aggregate md5 `2cee41ef7d2e0bd8fa858d500f99dda2`; a read-only dry run on the real step-1 copy writes 575/575 with 0 refusals, pre-seam = v4 × one constant per file to 8.9e-16. Runbook amendment: `docs/Sources/runbook_cutover_day_2026-11-05.md` §6. Status stays OPEN until the branch merges and the cutover lands. Review follow-up (2026-11-12, NOT READY on one MAJOR → fixed in follow-up commits): the census merge-record drip fallback now FAILS CLOSED — drip only when the file equals the FROZEN drip-cache witness (config/drip_cache_witness_repin1.json, from re-pin #1) AND the cache holds no era_tr record (PODD/POM are byte-identical under (a′)); an era_tr block must carry both unverified keys; a declared era_tr seam with no record is refused; the yf reference cache is pinned per file (config/era_tr_reference_yf_manifest.sha256) and era-tr refuses a mismatch; the post-seam wording corrected (ATR on the first 14 post-seam rows and PrevClose on the seam row change by construction).
- Addendum 2026-11-14 (T-394, the Tier-1 WIRING — branch `feat/era-tr-tier1-corrections-t394`, NOT merged; nothing canonical written; proposal `docs/Sources/proposal_era_tr_tier1_wiring_t394_2026-11-14.md`, §1 committed alone first): the cutover writer now applies EXACTLY the 11 Tier-1 Stooq corrections T-390 found and T-265 confirms (7 spin-off steps: APD, CAG, DOC 2016, HLT 2017, HPE ×2 2017, HON 2018-10-29; 4 one-bar blocks: IBM/MRK/TJX 2019-08-12, KG 2018-02-12), read from `config/stooq_corrections_tier1.json`, pinned by a sha256 constant in `engines/data_manager/stooq_tier1.py`, through `era_tr.build_file(changes=…)`; the writer refuses a tampered table, a row naming a file or date the data lacks, a row on or after the seam, and a row at an ex-date the distribution guard touched. Tier 2 (1,579 yfinance-derived rows on 374 files) is NOT applied: it rides as `unverified_stooq_corrections` in each write record and the convention census, with three known omissions (GE 2019-02-26, HON 2018-10-01, APD 2016-09-29). ACCEPTANCE: in memory 10/10 files byte-identical to T-390's own v5 + Tier 1 render and 565/565 to v5; the REAL driver on a fresh copy of the canonical inputs wrote 575 files, 575 equal to the same bytes, 11 applied rows in the records, 0 refused; T-384's unchanged test (i) 57 → 54, all else as v5, verdict still FAIL. Runbook §7 (appended) states S1b as it now stands. Status stays OPEN until the branch merges and the cutover lands.
- Re-check 2026-12-16 (T-449): still real. The 730 cached `*_1d.csv` files date from 2026-05-23; 2016 reads MO +26.1 %, VZ +25.2 %, T +34.1 %. The corrected writer is on main and has not been run (canon data, user-gated).

### [MEDIUM] FRED refuses its CSV download: the Fed rate path stops at 2026-12-18 on the laptop and in the cloud (director, 2026-12-21; found reading the first run of paper-sha-8e86121e)
- Engine: information path — the rate-path and credit-spread pulls in the alt-data archive script (laptop 17:30 job and the cloud run's step 7); readers: the analysts' `query_rate_path`, the forecast scorer, the thesis book.
- Description: `fred.stlouisfed.org/graph/fredgraph.csv` answers 403 Access Denied (Akamai) to scripted requests from both networks since the laptop run of 2026-12-18 17:30 CT (the cloud runs of 2026-12-18 still archived). The series pages still load. The fetch code is unchanged by the 2026-12-18 deploy. The official API (`api.stlouisfed.org`) answers with the existing key.
- Blast radius: no trade and no account value. The rate path read each morning stops at DFEDTARU 2026-12-18 / EFFR 2026-12-17, so rate forecasts wait to settle and the analysts read an older path; the laptop's credit-spread archive stops at 2026-12-16. Recoverable: the next working pull brings the days back.
- Status: OPEN (T-452). The API path is the fix; the cloud half needs the key in the three paper job definitions (the user's yes). No attempt to get round FRED's block. Code half MERGED `9c6a37c2` (2026-12-21): the laptop reads the API from its 17:30 run; the cloud keeps failing until the key is a job secret.

### [HIGH] `scripts/deploy_paper_cloud_trigger.sh` would black out the live paper fleet if run as documented (director, 2026-12-21; found by the T-452 builder, confirmed by its reviewer by execution)
- Engine: paper deploy tooling — `scripts/deploy_paper_cloud_trigger.sh` (about lines 57-77, 125-127, 160-180, 209).
- Description: it PUTs a one-ARN exec-role secret policy (revoking the offense-sso, btc-sleeve, AI-model and FRED grants, so every account fails at task start), PUTs the scheduler submit policy blind (revoking three accounts' jobdefs), overwrites the Alpaca paper secret from `.env` by default (`DO_SECRET`), rewrites account 1's alarms and writes State onto its live schedule. The execution manual listed it as PAPER CLOUD LOOP step 3.
- Blast radius: none so far (not run against the live fleet since the fleet grew). One run = all three accounts down until repaired.
- Status: OPEN. A CAUTION now stands in the manual (T-452). Fix: make it refuse when live grants exceed what it renders (the provisioner's union pattern), default `DO_SECRET` off, never write State. Paper-path tooling: propose-first.

### [MEDIUM] The paper drift gate cannot see every lost grant or every template gap (director, 2026-12-21; T-452 review)
- Engine: `scripts/diff_live_paper_infra.py` (the grant check about line 120; `binding()`), `infra/paper_cloud/job_definition.json`.
- Description: the exec-role grant check is a substring match, so losing the offense-sso or btc-sleeve Alpaca grant is invisible while account 1's matches `archondex/alpaca-paper-`; `binding()` strips a secret ARN's suffix heuristically; the jobdef check compares `secrets` only, and account 1's template still carries `retryStrategy` attempts 1 where live has 2 plus `evaluateOnExit` (T-350e), so a template deploy would revert it unseen.
- Status: OPEN. Fix: check each fired revision's bound ARNs against the exec role with the redeploy tool's `policy_grants_secret`; write the retry strategy back to the template.

### [LOW] Two smaller paper-tooling hazards (director, 2026-12-21; T-452 review)
- `provision_paper_fleet.py::extend_scheduler_submit_policy` reads the live policy as `[]` on ANY error, then PUTs a document that drops cloud-day, btc-sleeve and the queue (only the full provisioner reaches it; the runbook forbids that for redeploys). Fix: the NoSuchEntity-only fallback the exec-role union now has.
- `redeploy_one_account.py` writes fixed `/tmp/_redeploy_jd.json` and `/tmp/_redeploy_sched.json`; two concurrent runs collide. Fix: a temp dir per run.

### [MEDIUM] The macro loader can print the FRED key: a failed request's text carries the full URL, and the fallback serves the old cache with only a printed note (director, 2026-12-21; found by the T-452 builder, the code read by the director)
- Engine: data — `engines/data_manager/macro_data.py::MacroDataManager.fetch_series` (the `except` at about line 265, `_log(f"FRED fetch failed for {series_id} ({exc!s}); ...")`).
- Description: on a connection failure the `requests` error text holds the request URL, query string and `api_key=` included; the builder reproduced it with a fake key against a closed local port. The same branch then returns the stale cache, announced only by that printed line.
- Blast radius: the key in any stdout that captures a failed macro fetch (a local or cloud backtest log). Stale macro data in a run that reads it without a census field saying so (`[NN-FAIL-CLOSED]`).
- Status: OPEN (as first written). Fix: redact the exception text before logging or raising; in canonical runs refuse the stale fallback or record it as degraded.
- Status 2026-12-21 (director, branch `macro-key-redact`): **the key half FIXED.** Every failure reason is redacted before it is printed or raised (each `api_key=` value, the whole key, any 8+ character run of it), the error body is redacted before its 200-character cut, the chained cause is dropped (`from None`) so a traceback cannot print the URL, and redirects are refused. `tests/test_macro_data_key_redaction.py` drives a real failed request against a closed local port; on the unfixed module 11 of its 12 tests fail (the 12th witnesses that the library text holds the key). **The stale half PARTLY fixed:** the stale-cache fallback now prints a `SERVING STALE CACHE` warning to stderr whatever the debug setting. It is not refused, because no measured run calls the network fetch: the engines read `load_cached` only, and the one non-test caller, `scripts/backfill_t052_macro_data.py`, imports a module-level `fetch_series` that does not exist, so it cannot run (dead; left as found). Not fixable here: urllib3 at DEBUG logging prints request paths, the key included; FRED takes the key only in the query string.

### [LOW] `scripts/t409_real_money_home.py` sends the FRED key through plain `urlopen`, which follows redirects to any host (director, 2026-12-21; found by the T-452 builder)
- Engine: research script, `scripts/t409_real_money_home.py:1768` (the CPIAUCNS request through `_get`, `urlopen` at about line 1749).
- Description: the key rides in the query string; a redirect would carry it to wherever FRED points.
- Blast radius: one research script run by hand. Status: OPEN; fix by refusing redirects as the archive's API route does.

### [LOW] `load_registry` caches the first cohorts file it loads and ignores any later path (director, 2026-12-21)
- Engine: `intelligence/analyst/information_cohorts.py::load_registry` (module `_CACHE`).
- Description: a second call with a different path returns the first file's registry. Found while checking a cohort stamp against main: the stamped copy's labels read as main's.
- Blast radius: none in the daily run (one path per process). A check that compares two cohorts files in one process reads the same file twice and passes vacuously.
- Status: OPEN. Workaround used in every stamp check: `json.load(f)["sources"]` per file and `cohort_for`. Fix: key the cache by resolved path.

### [LOW] The delisting rule also matches a holding-company change, and a spin-off leaves forecasts that never settle (T-436's first run, 2026-12-17)
- Engine: event desk — `intelligence/event_call/eightk_feed.py::load_delistings` / `delisted_by`; scorer — `intelligence/analyst/eval_harness.py::resolve` (`insufficient_window_data`).
- Description: (a) Sysco's 8-K of 2026-12-16 (items 2.01, 3.01, 3.03, 5.02, 5.03) reports the Jetro Restaurant Depot purchase through a new holding company; the stock trades on as SYY. The rule read it as "shares gone" and five items were not sent to the model. TECH and AES, the real cases, also carry 5.01 (change in control); Sysco does not. (b) International Paper's 12-11 spin-off sits inside four forecast windows, which the price source rightly refuses; they are retried every day for ever.
- Blast radius: five unread items on one company. No score and no position is wrong: the scorer looks at prices first, and a position filled on a same-day price is never set aside.
- Status: OPEN. Options: require 5.01 (three filings are too few to settle it), or keep the rule and look at the symbol's next-day price; close a forecast whose window holds a spin-off with its own `void:` reason. Also check that SYY maps to the new company's CIK after the ticker map's next weekly refresh (last 2026-12-11).

### [MEDIUM] T-312's gated offense traded one day later than the rule it names (T-447, 2026-12-16)
- Engine: research scripts — `scripts/offense_campaign_t312_t315.py:70` and `scripts/deep_reverify_sleeve_t311.py:80`.
- Description: the signal function already lags its output one day, and the harness shifts the exposure again. T-298's frozen rule has one day of lag; T-312 measured two. On 1968–2026 the point estimate is −0.04 %/yr as published and +1.38 %/yr with the extra day removed. No interval on that window excludes zero in either form, so T-312's verdict stands.
- Status: RECORDED, not changed. T-447's own code has the right lag and holds the old number as a control. Any later use of the T-312 harness must remove one shift first. The T-312 and T-399 ledger rows and the CURRENT_STATE line carry the note.

### [LOW] Sixteen trend-sleeve studies charge a switch only a fraction of its cost (T-447, 2026-12-16)
- Engine: research scripts — T-255, T-260 (both), T-263, T-266, T-268, T-269, T-270, T-272, T-273, T-274, T-279, T-282, T-283, T-311, T-314.
- Description: the cost of a flip is multiplied by the leg's weight inside the leg and again when the legs are added up (for example `deep_reverify_sleeve_t311.py:91-92`), so a flip pays 1/n of its cost. It flatters the sleeve by about 0.1 %/yr if bonds and gold flip about as often as stocks do (about 12 times a year).
- Status: RECORDED. No verdict is known to turn on it; the sixteen were not all re-read. A new study must charge the full cost, as T-447 does.

### [MEDIUM] T-315/T-312 offense campaign — the levered arms add the fund fee back before levering while the 1× bar subtracts it; arm-minus-bar overstated by about L × 9 bp/yr pre-1993 and 9 bp/yr after (T-399 review, 2026-11-14)
- Engine: research harness — `scripts/offense_campaign_t312_t315.py` (`lev_daily`, `glide_arm`, the bar in `main`), and T-311's `buyhold_equity` convention it follows (`scripts/deep_reverify_sleeve_t311.py:121`)
- First flagged: 2026-11-14 (the T-399 independent reviewer; the arithmetic re-derived from bar counts in the T-399 results, R.8)
- Anchor: `scripts/offense_campaign_t312_t315.py:28` contains `gross = eq_ret + ER["equity"] / TD`
- Anchor: `scripts/offense_campaign_t312_t315.py:143` contains `bar = (er - ER["equity"] / TD).dropna()`
- Description: the T-306 equity leg is a GROSS index before the 1993-02-01 splice (Fama-French broad market) and SPY's adjusted close, already NET of SPY's fee, after it (`data/research/substrate_multidecade/provenance.json`). `lev_daily` adds 9 bp/yr back to the equity return before multiplying by L, which is right only after the splice; the bar subtracts 9 bp/yr, which is right only before it. So arm minus bar is overstated by L × 9 bp/yr before the splice and by 9 bp/yr after: 0.100 %/yr at 1.25× and 0.129 at 2× on D-B (6,310 bars before the splice, 8,360 after), 0.101 / 0.133 on D-A, 0.110 / 0.158 on ~99yr, 0.135 / 0.180 at 1.5× / 2× in 1962–1989. Together with the quantized cash leg (the MEDIUM below; T-399's S2 sizes it at 0.07 %/yr at 1.25× to 0.29 at 2×) it exceeds the corrected 1.25× lead on D-B (+0.15 %/yr) and D-A (+0.16): the SIGN of the 1.25× point estimate is not established. At 1.35× and above the point lead survives both. No interval changes in kind — every static-arm CI straddles zero either way. The gated T-312 arm mixes the two conventions by its exposure; its exposure-weighted error is not sized.
- Status: OPEN. A pre-existing property of the FROZEN T-312/T-315 model, deliberately NOT changed by T-399: correcting it changes every levered arm and is a new configuration, so it needs its own pre-registration (a splice-aware fee: no add-back before 1993-02-01, no second subtraction from the bar after it). Until then, quote T-315's Δ-vs-bar point estimates with this caveat. B-5 (`scripts/b5_levered_diversified.py:652`) uses the same `buyhold_equity` benchmark; whether its arms carry a matching add-back was not read here.

### [HIGH → RESOLVED 2026-11-13, T-393 merged] The MERGED cutover writer (`era_tr`, T-387) added yfinance's double-counted or mis-sized spin-off distributions — DHR 2016 would read +75 % against a true +13 % (director, 2026-11-13; found by T-390, confirmed by its independent reviewer by execution)
- Engine: data substrate — `engines/data_manager/era_tr.py` (merged `4354d1e`), the reviewed (a′) v4 candidate
- First flagged: 2026-11-13.
- Anchor: `engines/data_manager/era_tr.py:303` contains `lab = np.where(conf, (out["m"].to_numpy() >= MISSED_M).astype(float), np.nan)` — any m at or above 0.5 is called missed, with no upper bound and no check that the reference close fell; the probe (lines 177-203) measures against adj_close only; build_file (lines 507-510) then adds the dividend (T-393 branch: the line MOVED 225 → 303 and is unchanged; the distribution guard now runs after it. The row stays OPEN until the user rules on v5 and the branch merges — closing it is the director's act.)
- Description: yfinance applies some spin-offs as a split in `close` AND as a dividend in `adj_close`. DHR 2016 (Fortive): raw Stooq +12.75 %, T-265 +12.71 %, v4 +75.38 % (today's cache +15.32 % — the cutover would make it WORSE). Pure double counts: DHR 2016, AN 1995, ETN 2001. Mis-sized (Stooq missed the spin-off; m ≫ 1): XRX 2017 (v4 −0.87 % vs T-265 +30.99 %), CNP 2002. Further suspect adds: SRE 2006-09-06 (+5.17 % on a zero-move day), BAX 2000-04-03 (+4.4 %), PEP 1997-10-07 (+8.3 %), HPQ 1972-10-04 (unverifiable). Scope: 13 of the 11,096 added dividends have D/P ≥ 8 %; 5 are wrong. T-384's review filed DHR and XRX as "T-265 is the outlier" — wrong; its reference carried the same double count.
- Status: RESOLVED in code 2026-11-13 (T-393 merged; review NOT READY → APPROVE). The guard refuses a distribution only when the reference close shows no drop over bars e−1..e+1 with z* > 6; it never refuses on m alone. v5 = v4 with three files changed, one bar each: DHR 2016 (+75.38 → +12.75; T-265 +12.71), XRX 2017 (−0.87 → +30.99; T-265 +30.99), ETN 2001 (+40.49 → +17.95; no third source). KNOWN DEFECTS LEFT AS v4 AND LABELLED: SRE 2006 (~+34.9 % vs ~+28 %) and HPQ 1972 (~+100.7 % vs ~+80.6 %) as `marginal_no_drop`; ABT 2004, CNP 2002, PEP 1997, AN 1995 unresolved. The rule is in-sample. Owed: the user's adoption of v5 for the cutover (it corrects the v4 they adopted 2026-11-12); T-390's corrections table rebuilt on v5 before any use.
- Addendum 2026-11-13 (T-393 BUILT on branch `fix/era-tr-distribution-guard-t393`, NOT merged; proposal `docs/Sources/proposal_era_tr_distribution_guard_t393_2026-11-13.md`, §1 committed alone in `e18a823`): `era_tr.distribution_guard` adds a missed dividend only if (a) measured m ≤ 1.5 and (b) the reference close does not contradict the drop (testable where q ≥ 4σ of the close's own daily return; refused iff the close is nearer "no drop" and the drop is rejected at 4σ — no size threshold). Measured against v4 in memory: 561 of 575 files byte-identical, 14 changed, exactly the 15 pre-declared ex-dates refused (DHR 2016, ETN 2001, SRE 2006, HPQ 1972, MMM 1996 by the close; XRX 2017, ABT 2004 by both; CNP 2002 and seven ordinary dividends with m ≈ 1.8–4.8 by the band), each recorded as `refused_distributions`. T-384's unchanged test on v5: still FAIL — (i) 59 → 58 (DHR 2016 +44.21 → +0.03 pp), (ii) and (iii) verdicts unchanged, (iv) 575/575. **Not refused, against the dispatch: PEP 1997, AN 1995 and BAX 2000** — their closes fell 44 %, 61 % and 18 % of D/P on the ex-day, the same band as real cash specials (SPGI 2012, VRSN 2011) or inside the name's own noise; 12 such adds are labelled `unresolved_distributions`. XRX/CNP/ABT are now raw Stooq with the spin-off unapplied (T-390's table, which must be rebuilt on v5). Status stays OPEN until the user rules on v5 and the branch merges.
- Addendum 2026-11-13, later (T-393 review: NOT READY → amendment A1, proposal §7–§8; the addendum above describes the SUPERSEDED rule): only 4 of the 15 changes moved toward the truth, so the rule was corrected — (a) m above the band is ADDED and labelled, never refused (ADM 2006 and TGT 2007 were one real dividend each); (b) tests the best-aligned bar of e−1, e, e+1 and refuses only at z* > 6, with 4 < z* ≤ 6 added and labelled (MMM 1996's drop is on the bar before its ex-date; it is no longer refused); a refused distribution whose Stooq spin-off is unapplied (measured m > 1.5) is repaired in the same step from the reference CLOSE. Re-measured: **572 of 575 files byte-identical to v4; 3 change — DHR 2016-07-05 and ETN 2001-01-02 refused, XRX 2017-01-03 refused and repaired** (XRX 2017: v4 −0.87 %, v5 +30.99 %, T-265 +30.99 %). T-384's unchanged test on v5: still FAIL — (i) 59 → 57 (DHR and XRX now pass; the unit's only out-of-sample evidence), (ii)/(iii) verdicts unchanged, (iv) 575/575. The rule is IN-SAMPLE (run on all 34,575 labels before it was declared). Still carried, labelled `unresolved_distributions` (21): ABT 2004 and CNP 2002 (spurious dividend + unapplied spin-off, below the refusal margin — left as v4), SRE 2006 and HPQ 1972 (marginal), PEP 1997, AN 1995 and eight other partial drops. T-390's corrections table is INVALID on v5 and must be rebuilt before any use.

### [HIGH → RESOLVED 2026-11-12] `scripts/audit_data_gaps.py` REWROTE every canonical `*_1d.csv` in place, with no flag and no refusal — archived (director; found by the T-388 independent review, F1)
- Engine: data substrate — `scripts/audit_data_gaps.py` (now `Archive/scripts/audit_data_gaps_ARCHIVED_2026_11_12.py`)
- First flagged: 2026-11-12. Executed on a scratch copy of NVDA under BOTH `ARCHONDEX_MEASURED=1` and `ARCHONDEX_REFUSE_YFINANCE_FALLBACK=1`: no refusal; md5 `baaf8a06…` → `1a34844b…`; Close 0.031–89.8 became 0.210–0.631. The script lowercases columns, adds a `timestamp` column, and CLIPS open/close to 50–150 % of the whole-history median, leaving the parquet untouched (csv/parquet diverge). Through a worktree's per-file symlinks (`wt_data_layout.sh`) it would have written into MAIN's canonical cache. Missed by the guard proposal §4, by T-388's code re-derivation, and by the repo-wide lock (`direct_per_ticker_cache_writes` returns [] because the target reaches the write via `all_files.extend(files)`).
- Resolution: moved to `Archive/` with a DO-NOT-RUN header (nothing imported it); full suite on main 4,879 passed / 0 failed after the move. Owed in T-388: extend the lock's positive controls to that write shape so a re-introduction fails a test. Not established: whether this script ever ran against the canonical cache in the past — its median-band clip is a candidate contributor to the write-time-band HIGH (33 live files ending early); worth checking against that row's evidence.

### [HIGH] The live paper path has NO corporate-action handling — a split is read as a price crash and TRADED ON; the designed feed was never fed (director, 2026-11-10, found by reading the fleet's first artifacts)
- Engine: paper fleet — `paper_trader/reconciliation.py`, `paper_trader/live_books.py`, `scripts/run_paper_cloud_day.py`
- First flagged: 2026-11-10. MTUM and QUAL split 4-for-1, ex-date 2026-11-05 (confirmed from a second source).
- Anchor: none — the defect is an absence: no production caller sets `ReconcileInput.corporate_action_tickers` (only `tests/test_paper_pr3_criteria_t163.py` does).
- Description: (1) **Account 2, the deploy candidate** (ledger 12 VOO / 5 MTUM / 9 SGOV): on 2026-11-05 the run saw MTUM at the post-split price with 5 shares, read a 75% weight collapse and BOUGHT 18 @ 65.26; the paper broker then scaled all 23 to 92 (a windfall of about $3,500 on a $10,000 tier). From 2026-11-06 every run is NON-CANONICAL — "reconcile 0/3; halted; UNEXPLAINED position … MTUM ledger 23 vs broker 92" — the halt is correct fail-closed behaviour; the buy on split day is the defect. Its CloudWatch alarm has been in ALARM since 2026-11-06 08:52. (2) **Two virtual books** mark share counts at closes with no split awareness: `momentum_satellite` 0.9226 → 0.2201 and `quality_satellite` 1.0366 → 0.8702 on 2026-11-05, every day since `degraded: False`; the weekly digest printed "−$7,568 per $10K". (3) **The deploy-candidate RECORD is contaminated from 2026-11-05**: `sleeve_equity` 99,160 → 103,473 on a day SPY fell 4.4%; its summary reads CAGR 24%, Sharpe 1.87 — the windfall, not the strategy. The "first evaluable read ~mid-Nov" is VOID after 2026-11-04 (36 clean sessions stand). (4) Seven other books compare a price stored on one run with a split-adjusted price on a later run (`thesis_book.py:303`, `event_shadow_book.py:194`, `llm_shadow_book.py:140`, `dbmf_shadow.py:84`, `btc_shadow.py:223`, `sleeve_tracker.py:60`, `fleet_mirror.py:86`) — the same exposure, owed.
- Status: BUILT on branch `fix/corporate-action-feed-2026-11-10` (`cf7ae05`; a typed split feed that distinguishes "no splits" from "could not ask", a journaled idempotent ledger event, a whole-book stand-down when a ticker is frozen, a price-ratio guard on persisted marks for a dead feed, split-aware live books that park on an unconfirmed move, a local-only repair script; 25 locks, 18 reversion runs; the builder's replay of the real 2026-11-05 state submits no spurious order). **Independent review by execution (2026-11-10): NOT READY — 1 blocker, 8 major.** The blocker: the freeze was not persisted and released itself when the price drifted out of the ratio band, after which the spurious order was submitted and the corrupt book day recorded clean. Also: a query window blind to a split seven days after its ex-date (account 2's own from 2026-11-12), a first run with no price witness, a heartbeat reading canonical on an exit-70 day, a dead feed that never alarms, a repair script that 'verified' wrong parameters, and no recovery path for account 2 (the user's decision: reset the account or build a journaled basis adjustment). What held: the real 2026-11-05 replay, idempotence, fail-closed feed parsing, every stage/submit site screened, zero differences on no-split days. **Four rounds later (2026-11-10): APPROVED for a PAPER deploy at `0def35d`** (commits `cf7ae05` + `727f6d2` + `428b2d1` + `abb7719` + `0def35d`; 89 locks in the new file, 68 reversion runs across the rounds; the reviewer's sweep of 2,901 prices found one release interval only, 0.852–1.174 of the expected basis; base-vs-head on ordinary days 455 fields, 0 differences). Two of the director's own rulings were corrected on the builder's evidence (an auto-release on feed silence would have reopened the defect for a ≥ 2:1 move; an unreadable marks file would have dropped its freezes). OWED, not blocking a paper deploy: account 2's recovery (reset or a journaled basis adjustment — the user's); repaired momentum and quality book files; R3-1 (an acked superseding freeze takes the superseded split freeze with it — do NOT ack a freeze whose reason contains "supersedes the earlier"); R3-2 (no tool to re-stamp `account` after a prefix rename); a book's day-two residual after a seed; adjacent ratios from 9:1 up overlap; the ack tool's S3 round trip needs a runbook; seven other books' stored-price exposure. BEFORE ANY REAL-MONEY PATH: the whole-book stand-down blocks de-risking sells, and a −14.9…−24.5% or −29.1…−37.1% session freezes the book for two sessions. Deploy-day artifacts: each account's first `corporate_actions` heartbeat block (the live endpoint was never called in review), one exit-70 seeding page from accounts 1 and 2. Pre-existing, found on the way: `performance_digest.py:30,244` and `eval_harness.py:35` write into the code tree ignoring `root=` (a test run dirtied the builder's worktree); `run_paper_cloud_day.py` uses `json` unimported in the fleet-mirror block, the NameError swallowed, `day_change` always null. **NOT merged, NOT deployed — live path, propose-first: the merge, the deploy, account 2's recovery (the ledger's 23 is a mixed basis the gate refuses to scale by design) and the restatement of the two books are the user's word.** **UPDATE 2026-11-14 (director, on the USER's word "deploy the fix"): MERGED `716ca04` (full suite on the staged merge green) and DEPLOYED to the three live paper accounts as image `paper-sha-716ca04` (digest sha256:5625ba7f…), each by a clone of its LIVE jobdef with the image the only diff — cloud-day :38 → :39, offense-sso :20 → :21, ai-trader :8 → :9; schedules repointed at revision-pinned ARNs, State preserved ENABLED; `diff_live_paper_infra.py`: No drift. btc-sleeve (DISABLED) untouched. Riding along from main (all merged and reviewed earlier): the recorder-only lot ledger now also runs on ai-trader, and the T-352/360/361/364 tracker fixes reach accounts 2 and 3. NOT YET VERIFIED — `[NN-FIRST-ARTIFACT]`: the first scheduled firings are Monday 2026-11-16 (09:45 / 09:50 / 09:55 ET); owed then: each account's first `corporate_actions` heartbeat block, the exit-70 seeding page from accounts 1 and 2, and `python -m scripts.fleet_health`. STILL OWED and the user's: account 2's recovery (reset, or a journaled basis adjustment) — until then it stays halted by design; the two repaired book files.**
- Addendum 2026-11-17 (T-401, the fleet follow-ups — BUILT on branch `t401-fleet-followups`, NOT merged, NOT deployed, nothing written to S3; propose-first): (a) the fleet mirror's swallowed `json` NameError above is FIXED — the previous-slice read moved to `fleet_mirror.read_prev_slice`, which catches only a missing/damaged file and says why (`day_change_unknown_reason`); a code error now reaches the block's WARN instead of a null; a symbol-table lock fails on any name the driver reads that nothing defines (it found exactly one: `json`). (b) The mirror now reads the cap SIZING used (the deploy candidate's contribution-grown cap, $11,166 on 2026-11-17) instead of the base cap (the reset runbook's F9/R8), and `day_change` excludes a cap step. (c) Found by the runbook's independent review by execution: on a rebalance day the mirror paired the PRE-trade broker positions with the post-fill basis (a reset account's arrival day read tier_equity 0.0, positions [], total_change −10,000); positions now come from the same journal pass as the basis, and tier cash is no longer clipped at zero (a basis above the cap shows negative with `tier_cash_overdrawn_reason`). (d) The two books' restated files are BUILT from read-only copies of the 2026-11-17 objects (md5 1b671e77… / baf35797…) — `scripts/derive_live_book_closes.py` recovers the run-time marks from each file's own record (pinned by its recorded end state; 48/48 inside Yahoo's day range; spy_null reproduced on all 78 days), then the repair script restates: momentum_satellite 11-05 0.220097 → 0.875341, 11-17 0.220299 → 0.876143; quality_satellite 11-05 0.870198 → 1.024452, 11-17 0.848852 → 0.999372. NOT APPLIED — the apply (archive first, md5-verified; between account-1 runs) is the user's word. Still owed, unchanged: the seven other books' stored-price exposure.
- Addendum 2026-11-17, later (T-401 independent review of `b17967a`: APPROVE WITH REQUIRED FIXES; fixes on the same branch, NOT merged, nothing written to S3): (1) every slice now carries `mirror_rev: 2` and a previous slice without it reads as absent-with-a-reason — the first post-deploy day otherwise compared against the old arithmetic (account 2's real 11-17 slice gave −1,656.02 with no reason); (2) locks added for a SELL filled in-run, a partial fill completed after the capture, the capture being a copy, and the derive tool's ambiguity, grid and MAX_PATHS refusals; (3) a double count the review found by execution — a resting order filling between the capture-time poll and the capture was counted twice (MTUM 50 vs 25) — is now caught by re-reading the broker after trading and withholding tier_equity on disagreement; (4) `day_change_since`; (5) the parked 11-16 row's held nav is restated too (momentum 23,028.1278 → 91,589.4978); (6) momentum's SPY, which no replay covers, is checked by `--agree-with` against quality's (equal on all 46 common days). New: `scripts/check_marks_in_day_range.py`, the second-source range check (all 248 recovered prices inside Yahoo's day range). Found by the review, logged separately, NOT fixed here: `eval_harness.py:35` writes under the code tree's `data/intel`, so a worktree with a symlinked `data/` writes into the main repo. Round 3 (delta review APPROVED merge + paper deploy + apply procedure; four minor findings closed): the rev gate needs an EXACT `mirror_rev` match (a newer revision is refused with a reason); on a positions disagreement tier cash is withheld with tier_equity; the range check's failed fetch exits 2 and never blocks a retry. The apply procedure, stop-on-any-non-zero-exit first: `docs/Sources/apply_t401_book_restatement_2026-11-17.md`.
- Addendum 2026-12-15 (T-401 refresh, branch `t401-refresh`; NOT merged, NOT deployed): the two addenda above say "nothing written to S3 / NOT APPLIED" — the two restated BOOKS were applied 2026-11-17 21:39 ET (ledger T-401); the mirror code was not. Main `b28b7cf` merged in. Round-3 minors A–D re-verified by reversion; two of their locks were vacuous and now bind. NEW defect found and fixed on account 3's real journal: the driver passed the basis only when POSITIVE, so a closed book that had made money read exactly its cap with `total_change` 0.00 (19 sessions) and a short read null with a false reason (4 sessions); on all 23 the corrected slice is within $0.81 of the broker. Measured on real data since 11-18: account 1's slice is wrong by $421–$1,425 on each of its 8 trade days (mean $1,008; the size of the net trade, not a fixed $1,060), account 3's by up to $1,650 on 13 of 19 days; corrected, account 1 is within $10 on trade days ($17 on any day) and account 3 within $6 except one day ($62.53, 2026-11-23). What remains is by design: positions are marked at the PRIOR close, so a position bought today carries today's move as an error for one day. No prompt, forecast or score reads the slice. The reset runbook's "EXPECTED-WRONG" mirror values are superseded (its addendum).
- Re-check 2026-12-16 (T-449): the order path is FIXED and in service (`0def35d`, merged `716ca04`, first artifacts checked in T-397; `scripts/run_paper_cloud_day.py:835-907`). What remains is the SHADOW books: none of the thesis, event, LLM, DBMF, BTC and sleeve-tracker books has split code. Executed on planted data with a true return of 0: a 4-for-1 split of a 20 % position books −15 % in the LLM shadow book and −75 % in the DBMF shadow, both with `degraded` False. A record, not an order, and silent. Propose-first (paper path). Account 2 is still halted; its reset is on hold.


### [HIGH] A test-suite run with the data symlinks WRITES into the canonical cache: a non-canonical fundamentals cache miss is fetched from the network and written into the pinned scope (`parquet/AAPL_fundamentals.parquet`, twice, 2026-10-22)
- Category: measurement integrity / an unpinned input written into the pinned substrate by a test
- Files: `engines/data_manager/data_manager.py:353` (the miss branch: outside a canonical run — `ARCHONDEX_REFUSE_YFINANCE_FALLBACK` unset — and outside hermetic mode a miss is FETCHED and written to `data/processed/parquet/<T>_fundamentals.parquet`); `orchestration/mode_controller.py:876` (`prefetch_fundamentals(tickers)` on every `run_backtest`); the suite tests that run real backtests over AAPL with the shared `data/processed` (`tests/test_evolution_controller.py`, `tests/test_run_backtest_pure.py`, `tests/test_golden_master.py`, `tests/test_universe_resolver.py` — the AAPL-naming backtest-path tests found by grep; which one wrote is not pinned)
- First flagged: 2026-10-22 (B, cutover step 1 — `docs/Audit/cutover_step1_record_2026_10_22.md` §6)
- Description: the canonical cache's aggregate md5 (2,172 files) was taken BEFORE the unit; a fresh copy taken 35 minutes later carried one EXTRA file, `parquet/AAPL_fundamentals.parquet` (mtime 22:33), and a second one appeared at 22:40 (different bytes — two network fetches). Both coincided with suite runs; B's own test files, run alone and in the same combination with a spy on `DataManager.fetch_historical_fundamentals`, reach NO AAPL fetch, while two sibling worktrees were active in that window (one with a fresh `.hypothesis/`): a sibling's full-suite run with the same symlinks is the most likely writer. The class is re-pin #1's "+4 EXTRA" (the B-1 run's CVNA/KG/SII/S files): the fix built there (`a4c6f89`) covers CANONICAL runs only; the suite is not one. Both files were quarantined by rename under `Dev/_substrate_candidates/_quarantine_canonical_writes_2026_10_22/`, and the canonical digest returned to its BEFORE value. Every full-suite run on a tree with the data symlinks will do this again until the fetch is refused outside a deliberate refresh.
- Status: OPEN, propose-first (it changes a data-manager default). Recommended: `prefetch_fundamentals` / the miss branch refuse the network unless an explicit refresh switch is set (the same shape as the canonical refusal), so a test or an ad-hoc backtest can never write into the pinned scope; the suite's conftest sets the refusal. Until then: quarantine by rename after every suite run on a symlinked tree, and `gen_substrate_manifest.py verify` is the detector (EXTRA).
- Anchor: `engines/data_manager/data_manager.py:420` contains `_FUNDAMENTALS_LOG[ticker] = "empty"   # a network attempt; "fetched" once data enters` — the non-canonical miss reaches the network and writes
- Re-check 2026-12-16 (T-449): the test side is closed on branch `t449-health-sweep`: `tests/conftest.py` `_no_real_fundamentals_fetch` refuses the fundamentals fetch for any test that does not bring its own provider; lock `tests/test_suite_never_fetches_fundamentals_t449.py`. It does not reach a subprocess, and it does not cover prices (`_fetch_yfinance`). The engine default named above is unchanged, so an ad-hoc backtest can still write into the pinned scope: OPEN, propose-first.

### [HIGH] Dollar-ADV on total-return closes: a yield-correlated bias in every existing equity-book measurement (XOM's 2000 dollar volume at 43% of true) (2026-10-15)
- Category: measurement integrity / adjustment basis
- Files: `engines/engine_a_alpha/edge_base.py:58-65` (ADV floor, five edges); `engines/execution/slippage_model.py:279`; `backtester/borrow_rate_model.py:127`
- First flagged: 2026-10-15 (B, item (d) scan — `docs/Sources/scan_price_level_consumers_item_d_2026_10_15.md`)
- Status: OPEN, propose-first, referee-adjacent (it changes gates and costs). RULED 2026-10-15 (director): every dollar-ADV, slippage bucket and borrow bucket is computed on SPLIT-ONLY price × volume (the price that traded); the split-only series lands in the cache as a second column (`close_unadj`) written by the total-return writer's unadjusted mode, so the fix ships WITH the cutover writer (no second writer is invented for it); the three readers switch in the same unit. Until then: recorded, not re-run. Integer-share truncation (L4, Engine B) is ruled separately — size on split-only price, value at adjusted — with the cutover, after the user's approval. (This row merged the director's 89a20b3 row, which carried `Anchor: none`, into B's three-anchor row.)
- Description: the cache's closes are dividend back-adjusted, so every Close × Volume is deflated by the cumulative dividend factor still to come — measured (Adj Close ÷ split-only Close): XOM 0.432 (2000) / 0.537 (2010), KO 0.474 / 0.600, SPY 0.625 / 0.744, AAPL 0.837 / 0.837. The ADV floor (atr_breakout, gap_edge, herding_edge, momentum_edge, volume_anomaly_edge) excluded high-yielders more often in early years, and the ADV-bucketed slippage and borrow models charged them more: a value/defensive-tilted bias in universe membership and costs inside every equity-book number, independent of the cutover (exact total return deflates the same way). Recorded, not re-run.
- Anchor: `engines/engine_a_alpha/edge_base.py:64` contains `close = df["Close"].astype(float)` — the ADV floor reads the TR close
- Anchor: `engines/execution/slippage_model.py:279` contains `dollar_vol = (recent["Close"] * recent["Volume"]).astype(float)` — slippage bucket
- Anchor: `backtester/borrow_rate_model.py:127` contains `dollar_vol = (recent["Close"].astype(float) * recent["Volume"].astype(float))` — borrow bucket
- Recommended next step: the cutover writer adds `close_unadj` (its unadjusted mode); these three readers switch to split-only price × volume in the same unit, with the lock that on an ex-date dollar-ADV equals split-only price × volume to the cent; the cutover's per-verdict plan names this as the second reason pre-seam numbers are re-qualified.
- **L4 BUILT (D, 2026-10-22; user-approved; branch `worktree-agent-ac8cc62048d036de9`, the L4 commits `3761ac7`→`ba44dbd`; R-reviewed, full suite before merge):** integer shares come from ONE helper, `core/share_sizing.py` — real shares `= trunc(notional / close_unadj)` where the bar carries the column, carried as ledger units (`shares × close_unadj / Close`) so the dollars deployed equal the dollars that traded and the ledger's adjusted-unit marking stays consistent; `int(notional / Close)` byte for byte where the column is absent (today's cache), the basis RECORDED per sizing and in the census (`share_price_basis`, written by BOTH producers; `total_return` is a fact until the cutover, an errored record fails, a hole in a present column halts a measured run). The ledger-unit carry is a deliberate reading of "size on split-only, value at adjusted": carrying the real count AS the ledger qty would deploy 62 % of a 2000 SPY ticket and leave the rest in cash (a yield-correlated under-investment larger than the defect). The dynamic optimizer (OFF in prod) reads the helper for its parity baseline and REFUSES the real-share lattice (measured: halt; otherwise pass-through with `skip_reason`) until its walk is rebuilt on it. L1–L3 (dollar-ADV, slippage, borrow) remain OPEN for the cutover writer's unit. Locks: `tests/test_share_sizing_l4_2026_10_22.py`, 14 reversion-proven (the ADV check and clip in REAL shares locked after the reviewer's R5 reversion survived). **No writer lands `close_unadj` yet** — every sizing today records `total_return`; the cutover unit must write that EXACT column name (`core.share_sizing.CLOSE_UNADJ_COLUMN`), split-adjusted and dividend-unadjusted. Reviewer APPROVED by execution at `949a585` (69 real shares carried as 110 units on a planted ex-date file, 98.3 % deployed vs 61.7 % under the literal form; byte-identical trade logs vs main without the column).
- Re-check 2026-12-16 (T-449): still real. The three call sites are unchanged and 0 of the 730 cached files carry `close_unadj`. Closes with the cutover.

### [HIGH] AZO, MTD and NVR sit at exactly ONE TENTH of their true price across their whole history in the canonical cache — the old ÷10 fired on the Alpaca leg BEFORE the T-082b merge and the log-linear fit carried it back (R, cutover read, 2026-10-15)
- Category: measurement integrity / scale defect baked at WRITE time (item (d)'s class, invisible to its load-path count)
- Files: `data/processed/AZO_1d.csv`, `MTD_1d.csv`, `NVR_1d.csv` (byte-dated 2026-05-23, unchanged since the June pin); `scripts/merge_stooq_alpaca_substrate.py:152` (`fit_ratio_loglinear`), `:265` (the call); `engines/data_manager/data_manager.py:559-563` (the load-path comment — true of the load path, silent on what the same rule baked in at write time)
- First flagged: 2026-10-15 (R, `docs/Audit/cutover_proposal_read_agent_r_2026_10_15.md`; the director re-read the three files: AZO 141.08 on 2021-06-01 vs ≈1,410 real, MTD 129.63 vs ≈1,296, NVR 484.10 vs ≈4,841)
- Description: all three are merge_case `both` with a log-linear fit; their 2020-07+ Alpaca legs have true medians above 1,000 (2,504 / 1,297 / 5,866), so the loader's ÷10 (retired by item (d), `e733a94`) scaled the Alpaca leg at MERGE time and `fit_ratio_loglinear` carried the 0.1 back through the Stooq years — a uniform file with no seam jump and a median under 1,000, which is exactly why item (d)'s "fired on exactly ONE cached series — DAL" could not see them. All three are in the PIT universe with no end date (AZO 1997, MTD 2016, NVR 2019); L1/L2/L3 read a dollar-ADV ten times too small. Returns are unaffected (a uniform factor); every price-LEVEL consumer is wrong by 10×. The copy's write pass labels them written:RESCALED at ratio 10.000000000000002 — an exact decimal factor, a code-applied scale, not a corporate action (KLAC's 0.09976 is a real post-cache split, for contrast) — among 14 level changes of 2×–18× (KLAC 0.0998, CTVA 0.149, CVNA 0.20, CRWD 0.25, APH 0.4985, MNST 0.50, AIV 0.696, FDX 0.80, DD 2.975, AZO/MTD/NVR/SLE 10, POM 18) that the guard adopts SILENTLY under a clean record: post-cache corporate actions, distributions, two reused tickers whose cached file IS the reused entity (SLE from 2019, POM from 2025-10), and the three ÷10 files. No other written file carries the signature; the 98 unwritten files cannot be checked this way.
- Status: OPEN, owner B. RULED 2026-10-15 (director): (1) NOW — the three names are WITHHELD, but NOT by DAL's shape (AMENDED 2026-10-15 on R's point, verified: `exclusions.py` is bars-only — `truncate_declared` drops dates before a cutoff inside a ticker that stays resolved and built; a whole-ticker withholding through it serves an EMPTY frame, the panel runs three short of the resolved universe, and `core/census.py` invariant 2 (`n_in_panel < n_resolved − allowlist`, allow-list default 0) fails on EVERY canonical run; raising `CENSUS_PANEL_ALLOWLIST` to 3 is a hand-set number that would also mask a genuine shrink of up to three names — the T-167 class the invariant exists for). The ruled form is a second exclusion KIND — `ticker`, beside `bars` — applied at universe RESOLUTION (`engines/data_manager/universe_resolver.py:resolve_universe`), so `n_resolved` and `n_in_panel` BOTH exclude the three and the allow-list stays untouched; recorded under its own census key (the names, the reason "scale defect ÷10 baked at the T-082b merge", the declared ratio 10.0) written by BOTH producers with the two-producer lock. Re-pin #1 does NOT wait on this unit and pins the cache as is. (2) The cutover's exact-TR write restores the true level (the pass already writes all three at ratio 10); the exclusion lifts at re-pin #2 under an exact lock: the ticker-kind census key goes to zero names only when each of the three files' written level verifies against the declared ratio (provider agreement at ≈1). (3) BEFORE cutover day the guard gets a DECLARED level-ratio band: a constant overlap ratio outside the dividend band is a corporate action, a reused ticker or a scale defect, never a dividend rescale — the write must match a per-name declaration (kind, source, date) or REFUSE; the 14 files above are the first declaration set; the declaration is census-recorded by BOTH producers with the lock (the two-producer rule). Why not a ×10 edit of the three canonical files now: a substrate change would invalidate every anchor's digest under the gate and force the anchor re-run twice; the exclusion is the announced form at zero re-run cost (`[NN-FAIL-CLOSED]`). B-1 exposure, MEASURED (A, 2026-10-15, read-only from the run's artifacts — panel `signal_panel_d9d449d17f8f.parquet`, membership `data/universe/sp500_membership_pit.parquet`): month-ends in the PIT universe / in the formed panel / excluded by a dollar-ADV or price-level filter — AZO 312/312/0, MTD 112/112/0 (member from 2016-09), NVR 76/76/0 (member from 2019-09). B-1's builder and harness carry NO dollar-ADV or price-level filter (eligibility is PIT member ∩ price file ∩ finite signal ∩ finite forward return), so the dollar-ADV exposure of the verdict is ZERO; the only ADV floor on the path is inside `volume_anomaly_v1` (`volume_anomaly_edge.py:19`, $300M/day via `EdgeBase._below_adv_floor`), a signal auto-excluded before the panel was written, its per-ticker skips in no artifact. **The real exposure is a price-LEVEL consumer: `value_earnings_yield_v1` takes `market_cap = latest_close × shares_diluted` (`value_earnings_yield_edge.py:82-90`), so the three names carried a tenfold-inflated earnings yield and sat in its top basket in 54 of 54 short-window months** (A's "`value_book_to_market_v1` has no price input" was WRONG — B's repo-wide sweep and the director's read of the line: `value_book_to_market_edge.py:81` computes the SAME `market_cap = px * shares`, so BOTH active value signals carry the exposure; the re-score covers both). Ruled: A re-scores BOTH value signals (earnings yield AND book-to-market) on the existing panel with the three REMOVED (the matching treatment), same method and the run's OWN correction family for those two signals — the short-window SIX (prereg §5.2), not the 13-signal main family, which never contained them (the director's first wording said 13; A corrected it before running; a BH over the 13 would be a new configuration, not the same method) — recorded and re-scored side by side; book-to-market's top-basket exposure is NVR alone (54/54; AZO 0/54 with equity ≤ 0 in all 18 filings so price never enters; MTD 0/54); the decision rule was stated BEFORE the numbers — still fails after BH → a dated note "no change to the verdict"; clears → that signal's verdict becomes "CONTAMINATED — UNTESTED", never "clear" (a post-hoc re-score cannot produce a clear; only a fresh pre-registered run on the corrected substrate can); the other twelve and H1 NOT MET stand either way; +1 per re-scored signal on B-1's n_trials_consumed (4 → 6); R reads the note. **RESULT (A, 2026-10-15, branch `research/b1-ey-exposure` @ `ca62fa6`, with R): both still FAIL after BH with the three removed — earnings yield IC −0.0113 [−0.0338, +0.0112], BH p 0.9776 (recorded 0.9987); the wealth leg clears neither benchmark; book-to-market likewise; NO CHANGE to the verdict; the re-score ran ×2 to the same md5 (05828515…); the earnings-yield-only execution recorded as the same configuration, superseded; stated limitation: removing rows does not recompute the quintile baskets. The verdict doc's §13 is the dated note; merge by hash after R's read (two code files: the re-score script and its test).** Every market-cap, dollar-ADV and $-floor consumer of these three names in any earlier measurement (T-196's value edges, Discovery candidates) read the same wrong level — the band rail's declaration set is also the list of names whose price-LEVEL verdicts need the dated caveat.
- Anchor: `scripts/merge_stooq_alpaca_substrate.py:265` contains `fit = fit_ratio_loglinear(stooq, alpaca)` — the fit that carried the scaled Alpaca leg back through the Stooq years
- Recommended next step: B's exclusion unit (small, code, with R), then the band rail (propose-first, with R); both ahead of the real-cache write pass. Under cutover option (a) the three stay wrong, labelled drip; under (b)/(c) the cutover fixes them SILENTLY — either way a DECLARED path with its own census key.
- Re-check 2026-12-16 (T-449): still real in the data, contained: the three are withheld from canonical runs (`0435de7`, `exclusions.py:41-60`). Closes with the cutover.

### [HIGH] The processed price cache is DIVIDEND BACK-ADJUSTED while its fetch code, comment and merge design all say split-only (2026-10-15)
- Category: data-convention drift / contradictory record
- Files: `data/processed/*_1d.csv`; `engines/data_manager/data_manager.py:84-105` (comment), `:765` (`adjustment="split"`); `scripts/merge_stooq_alpaca_substrate.py:1-40`
- First flagged: 2026-10-15 (R's B-1 read R-5; re-derived by B, read-only)
- Status: OPEN — needs a CONVENTION RULING before anything changes; either direction is a substrate change ([NN-SUBSTRATE-REVERIFY]).
- Description: against the split-only Alpaca bars in `data/raw/`, XOM 2023-01-03 reads 95.43 processed vs 106.51 raw; processed/raw drifts at each name's yield (XOM +3.51, KO +3.06, SPY +1.33 %/yr, 2023-01-03..2025-12-30). The pre-merge backup `data/processed_alpaca_backup_2026_05_23` is identical on 100% of 1,513 overlap days, so the cache was total-return BEFORE T-082b and the merge's premise ("Alpaca is split-only") was false when it ran; since the merge maps Stooq onto the Alpaca convention by a fitted ratio, the deep history plausibly inherited it (by construction — not measured). Two records also contradict each other about Stooq itself (T-082b: total-return; T-256: split-only). Consequences: (1) every equity-book measurement on this substrate (RR-1's RE-SCORE and B-1 included) priced holdings at total return while the design says price-only — not necessarily wrong (total return is the honest wealth basis and T-256's standard) but undocumented; (2) the refresh paths are split-only (Alpaca `:765`, yfinance fallback `auto_adjust=False`), so the next refresh appends price-only rows onto a total-return history — a mixed-convention cache (it currently ends 2026-04-17); (3) price-LEVEL logic (min-price filters, dollar volume) reads deflated early-history levels. The writer of the total-return bars is not in current code (nothing writes `adjustment="all"` into `data/processed/`) — forensic open.
- Anchor: none — the defect lives in the data files, not on a code line; its witness is the data-derived lock `tests/test_processed_cache_adjustment_class_2026_10_15.py`, which fails by design when the cache changes class
- Recommended next step: director/user/referee ruling on the convention. Recommended: total return (the honest basis for wealth vs SPY total return), then make the refresh paths match (`adjustment="all"`, yfinance `auto_adjust=True`) as a propose-first unit; the alternative is a split-only rebuild plus re-verification of every equity-book verdict. The lock and this row change together.
- Re-check 2026-12-16 (T-449): still real. XOM 2023-01-03 reads 95.434; the fetch code still asks for split-only prices (`data_manager.py:942`, `:261`) and the merge docstring still says split-only.

### [HIGH] Alpha-frontier review 2026-09-30 — two referee defects that invalidate every equity-book verdict, one that made Discovery unable to promote, and 11 more (propose-only; nothing fixed)
- Engine: backtester / Engine D / Engine F / core.measurement / core.combined_candidate_scorecard
- First flagged: 2026-09-30, `docs/Sources/alpha_frontier_review_2026_09_30/01_gap_report.md` (16 `xfail(strict=True)` tests in `tests/test_referee_repairs_proposed.py`; probes in `scripts/probe_*.py`)
- Description: (1) **FIXED by RR-1, merged 2026-10-08** (`get_portfolio_capital` returns cash + MV; probe 0/251 divergent; golden master regenerated BRANCH-ONLY and attributable to sizing alone; R's review `docs/Audit/rr1_review_agent_r_2026_10_08.md` APPROVE) — was: `backtester/backtest_controller.py:158, 325, 647` sized every position from a frozen `portfolio.capital` (initial capital + MV ≈ 2× true equity once deployed) — the mechanism behind the 1.7–2.3× gross attributed to held-position accumulation; (2) **FIXED by RR-2** (R's review APPROVE 2026-10-08, `review/agent-r-rr2`): `validate_candidate` raises on a `None` threshold and every caller passes the configured one; the gauntlet's `passed_all_gates` is authoritative and BH-FDR only demotes — in BOTH promotion paths (`mode_controller` and a second copy in `scripts/run_evolution_cycle.py` the brief had not named); locked by execution tests proven by reversion — was: `orchestration/mode_controller.py:1338, 1397-1403` passed `significance_threshold=None` (Gate 4 forced FAIL) then overwrote `passed_all_gates` so Gates 1/5/6/7/8 never bound on promotion; (3) **FIXED by RR-2**: stationary-block sign-flip null (+ block signal-permutation when a signal/return pair exists), probe null_std 1e-15 → 0.57–0.88, SR-5.2 p 0.973 → 0.001 — was: `engines/engine_d_discovery/significance.py:84` permuted the strategy's own returns — the null was a point mass (p=0.97 for a Sharpe-5.2 series); the May-2026 gates audit called this "mathematically correct"; (4) `core/measurement/mbl_gate.py:79-80` fails OPEN to N=1 without the registry and uses the 2·ln N bound (39% overstatement at N=260); (5) `lifecycle_manager.py:742-745` retires unless `ci_low` clears SPY−0.3 — a true-SR-0.6 daily edge is retired 33–53% of the time and needs ≈96,000 trades to survive; `:267-275` √252 on per-trade PnL regardless of frequency; `:958-960` paused→retired on the point estimate; (6) idle cash 0% and free negative cash in `portfolio_engine.py:90, 216-220, 353` vs DGS3MO on the sleeve harness and the scorecard robo (`combined_candidate_scorecard.py:244`); (7) Gate 6 subtracts RF from an attribution spread (`factor_decomposition.py:233`); (8) Gate 5/7 with-arms reuse the Universe-A signal cache (`discovery.py:1275, 1535, 1672`); (9) no held-out window in Discovery; `oos_lock` never consulted; (10) bare `std == 0` guards in `attribution.py:114` and `lifecycle_manager.py:272`; (11) `alpha_settings.prod.json` keys `news_sentiment_edge` vs EDGE_ID `news_sentiment_v2`; (12) `substrate_manifest.sha256` lacks `tr_reconciled`/VVIX/SKEW/Shiller/DFII10; (13) CLAUDE.md `[NN-SHARPE-CI]` says Politis-White; code is fixed moving-block n^(1/3) (`metrics_engine.py:923`); (14) Alpaca IRAs cannot hold crypto and are options Level 2 — the BTC leg's Roth vehicle is IBIT only.
- Status: OPEN, propose-first. **RR-6a MERGED 2026-10-14 — items (7) Gate 6 RF, (8) Gate 5/7 cache contamination, (16) Gate 7 free pass and (17) Gate 3 phantom FIXED:** gate verdicts are TRI-STATE (PASSED / FAILED / NOT_EVALUATED(reason)) with NO defaults anywhere; a REQUIRED gate's NOT_EVALUATED refuses promotion (required_gates = 0,1,2,4,5,7,8 in config); Gate 7 runs for the first time ever (substrate B = 469 tickers; the cloud image's cache UNVERIFIED — B); the per-candidate handler catches ONLY the diagnostic TimeoutError, the outer handler re-raises with the stage named and a `cycle_failure` row (best-effort row, the exit code is the signal), the regime-context step refuses instead of hunting context-free, run_evolution_cycle validates on the full-extent window; 18/18 reversion locks; R's review `docs/Audit/rr6a_review_agent_r_2026_10_14.md` APPROVE (the real entrypoint driven with the real validate_candidate; the real RegimeDetector on real SPY bars). F4 measured: Gate 4's sign-flip null over-rejects 1.5–2.3× on left-skewed zero-mean streams — the replacement null is its own pre-registered unit. **Engine D's edges.yml-wipe fix MERGED 2026-10-14 (`a3ac70c`, R-approved with three one-line fixups): the standing 'no Discovery promotion cycle' constraint from RR-2 is LIFTED for the LOCAL path (RR-6a + this fix both on main); cloud `--discover` stays halted until the honest-N registry ships; Engine A's import-time writer (next row) is open.** **RR-2 MERGED 2026-10-14 — items (2)+(3) FIXED** (R's review APPROVE; A's full suite on the branch 4012 passed / 0 RR-2 failures). **NEW sub-items (16)+(17), owner RR-6 (found by RR-2, ruled 2026-10-01):** (16) Gate 7 silently PASSES every production candidate — `_run_discovery_cycle` passes `timeframe=timeframe` with `timeframe` never bound, the `NameError` is caught as "gate skipped", and a skipped Gate 7 defaults to `gate_7_passed=True`; (17) Gate 3 (WFO) is a phantom — `gate3_consistency_threshold` is declared and never compared. **Merge-order constraint in force:** once RR-2 merges the gauntlet's verdict BINDS, so NO Discovery promotion cycle runs until RR-6a lands (RR-6 split 2026-10-14: 6a the defects, 6b the design). **RR-7 MERGED 2026-10-13** as RECORD TEXT (D2–D6: substrate-manifest drift 130 unpinned / 5 changed, the verifier's '… and N more' footer undercount (prints total−60), the IRA-cannot-hold-crypto note, the $0 short-borrow fail-open, the ~20-implementation 'one bootstrap' census; R's review `docs/Audit/rr7_review_agent_r_2026_10_08.md`); **D1 RETURNED and reverted** — sub-item (11) is NOT fixed: the news edge is always-active at weight 0.5 under the dict key `news_sentiment_edge` (not dormant), renaming the config key would run it at the 1.0 default wherever it fires; the real defect is registry invisibility (dict key ≠ EDGE_ID ≠ edges.yml) → ONE propose-first Engine-A unit (key by EDGE_ID + rename + register `news_sentiment_v2` together, neutral by construction) AFTER C's RE-SCORE cells finish; anchor (11) stays. **RR-1 MERGED 2026-10-08** (sizing from cash + MV; the 15-of-17 negative-cash bars explained by the fix, the 2 residual bars are an Engine B gross-guard defect for its own propose-first brief; §4 RE-SCORE in flight, lands as a docs amendment). **NEW sub-item (18), owner C after the RE-SCORE campaign (propose-first, measurement stack): `scripts/run_foundry_eval_t195.py` FAILS OPEN on unknown feature ids** — an id absent from the registry yields a 0-feature sweep, prints `VERDICT: H0 — explored, nothing cleared (honest null)` and exits 0 (a manufactured null, the T-177 class, `[NN-FAIL-CLOSED]`); only the RR-1 driver's rows>0 check caught it (2026-10-08 and 10-13). Fix: an unknown id exits 2 naming it; a zero-feature sweep exits 3; one function + a test, AFTER the campaign so it keeps one code state. **NEW sub-item (15), owner RR-5:** `backtest_controller.py:1176,1180` overrides the bootstrap to `n_iterations=500` where `[NN-SHARPE-CI]` names 1,000 — every controller `ci_low` ever recorded (0.751/0.382 included) ran at half the standard. **RR-3 (honest N fails closed; Gate 0 at the exact MinBTL form; N_eff correlation-aware) MERGED 2026-10-08** (R's independent review APPROVE, `docs/Audit/rr3_review_agent_r_2026_10_08.md`; Option A now, Option B queued as its own propose-only unit; on the next image build cloud `--discover` HALTS until `data/observability/` ships into the image or S3). Repair briefs RR-1…RR-7 in `docs/Sources/alpha_frontier_program_2026_09_30.md` §3.1, ranked by verdicts touched. Verdicts that revert to UNTESTED under (1)+(6): every equity-book Sharpe/CAGR through `BacktestController` (26-yr 0.751/0.382 baseline, T-196, T-215, T-239, T-241, the T-255→T-272 equity-book rows, T-248). Verdicts that survive: the T-306-substrate sleeve/tilt/leverage family (T-311/312/315/314/318/320/333), T-296, T-279, T-172/178/220/221.
- Recommended next step: USER/DIRECTOR-GATED. Dispatch RR-1, RR-2, RR-3, RR-7 in parallel (P0); do not quote any new equity-book number until RR-1 and RR-5 merge; run B-1 (raw-signal decile re-evaluation) as the first research brief — it does not touch the referee.
- Anchor: `config/alpha_settings.prod.json:37` contains `"news_sentiment_edge"` — (11) RR-7
- Re-check 2026-12-16 (T-449): item by item. Fixed: (1), (2), (3), (4), (7), (8), (16), (17), (18); (12) for `tr_reconciled`, the other series not confirmed; (10) on branch `t449-health-sweep` (two Sharpe helpers read 7e16 on a constant series; their two `xfail` markers are removed). Still real: (5) the lifecycle's burden of proof, (6) idle cash earns 0 %, (9) Discovery does not read the OOS lock, (11) RR-7, (13) the Politis-White wording, (15) `n_iterations=500` in the controller where the rule says 1000. Fixing (15) moves every quoted `ci_low`, so it needs a ruling.

### [MEDIUM → FOLDED INTO T-442 2026-12-16] The analysts' ticker-news slice was the OLDEST items on file, and never moved (cloud session, 2026-12-07; found by the 2026-12-03 owner audit, read in the code)
- `context_builder._news_section` sorted the whole panel ascending and kept the HEAD of the slice, while `news_panel.load_panel(as_of=…)` returns every month on file. Both analyst arms read this section; the tape section beside it always used `tail` and was right. Not confirmed against a live bundle.
- Status: fixed on branch `claude/laughing-mendel-0imj5d` (`2c1ab0b`): the newest `max_per_symbol` items for EACH symbol, oldest-first, so one busy ticker cannot crowd out another. Lock: `tests/test_news_section_newest_first.py`. NOT merged, NOT deployed. The first run on an image that carries it is an information-cohort boundary for the analyst A/B — the deploy is the owner's call.
- Anchor: `intelligence/analyst/context_builder.py` contains `capped = _newest_per_symbol(items, max_per_symbol)`

### [MEDIUM] The agentic analyst's tool-cap branch sends a conversation the API should reject: pending tool calls are answered with plain text, and the tools are dropped (cloud session, 2026-12-07; read in the code while building the PM desk — reasoned, NOT reproduced against the live API)
- `anthropic_adapter.make_agentic_call`, when `n_tool_calls >= max_calls` and the model asks for more tools: it appends the assistant turn (which holds `tool_use` blocks) and then a user turn of plain text with no `tool_result` for them, and re-posts without `tools` while the history still holds tool blocks. The Messages API requires a `tool_result` for every `tool_use` in the next user turn. If the branch fires, the expected outcome is a 400 → `skipped:model_call_error` → no note that day.
- How often: unknown. The cap is 8 and the recorded traces use fewer, so it may never have fired. The count of `agentic_stopped == "max_calls"` in the cloud notes would say.
- Status: OPEN, not changed — it is the running A/B's transport. The PM desk's own loop (`intelligence/pm_desk/pm_adapter.py`) does it the well-formed way (every `tool_use` answered with an error `tool_result`, tools kept) and is the pattern for a fix.
- Anchor: `intelligence/analyst/anthropic_adapter.py:219` contains `if n_tool_calls >= max_calls:`

### [MEDIUM] A paper account whose equity reads as zero would have its whole book sold by the analyst constructor (cloud session, 2026-12-07; found by the PM desk's independent reviewer in the desk's own constructor, the same arithmetic then read in the live one — reasoned, NOT reproduced on the live path)
- `scripts/run_paper_cloud_day.py` `_run_family_strategy` reads the account value with a default of 0.0, so an account reply that carries no `equity` key becomes zero equity. `LLMAnalystConstructor.construct` then sizes every target as `int(0 × w / price) = 0` and returns a SELL for every held name, with `degraded=False` and no reject reason. Whether a gate further down the pipeline would stop those orders was not checked.
- Status: OPEN, not changed — it is account 3's live paper path (propose-first). The PM desk's constructor had the same defect and now HOLDS with `bad_equity` on a zero, negative or non-finite account value (lock: `tests/test_pm_desk.py::test_constructor_holds_on_an_account_value_it_cannot_size`). The same guard, at the top of `construct`, is the fix here. **Wider than first logged (same session, read not run):** the `... / equity if equity > 0 else 0.0` pattern is also in `sleeve_constructor.py`, `sleeve_btc_constructor.py`, `offense_sso_constructor.py` and `deploy_candidate_constructor.py`; whether each of those then sells was NOT checked. One guard where the daily job reads the account value (refuse to construct on an equity that is not a positive number) would cover all five. An attempt to add the guard to the analyst constructor on the review branch was stopped by the session's permission layer, so no live-path file was changed.
- Anchor: `scripts/run_paper_cloud_day.py:242` contains `equity = float(client.get_account().get("equity", 0.0))`

### [MEDIUM] The project bootstrap returns a clean all-zero result for a series shorter than 4, and its block length is a fixed n^(1/3) rule, not the Politis–White selection the rulebook names (director, 2026-11-30; found by the T-421 builder, the size measured again by its independent reviewer)
- Engine: measurement path — `core/metrics_engine.py` `MetricsEngine.bootstrap_distribution`, the function `[NN-SHARPE-CI]` names as the project standard.
- Description:
  - For `len(returns) < 4` it returns `point_estimate 0.0`, `ci_low 0.0`, `ci_high 0.0`, `n_iterations 0`. That reads like a real (bad) measurement. `[NN-FAIL-CLOSED]` requires a halt or an explicit degraded flag. The T-421 study wraps it with its own halt; other callers were not audited.
  - The automatic block length is `max(5, round(n ** (1/3)))` on a moving-block scheme. The docstring's first line says "Stationary", and `CLAUDE.md` says "auto block length per Politis-White". Politis–White (2004) is a data-driven selection; this is a fixed rule of thumb. The code and the two descriptions disagree.
  - Measured size at n ≈ 249 (block 6), by the reviewer on 400,000 synthetic no-effect panels: the 95 % bound excludes zero 2.9–3.2 % of the time (nominal 2.5 %), and t has a standard deviation of about 1.03. Clearing t 2.99 happens 0.11–0.21 % of the time against a nominal 0.14 %, depending on the noise model. Slightly liberal at the bound; near nominal at the bar.
- Status: OPEN. Nothing changed. Proposed, as its own task with locks: (1) the short-series branch raises, or returns `degraded=True` that every gate treats as a FAIL, after an audit of callers; (2) correct the docstring; (3) either implement the Politis–White selection or change `CLAUDE.md`'s wording to say what the code does. Item (3) touches the rulebook's text, so it is propose-first. No past verdict is known to turn on this: the effect at the bar is within simulation noise of nominal.
- Anchor: `core/metrics_engine.py:908` contains `if returns is None or len(returns) < 4:`

### [MEDIUM] The constrained analyst's replies are cut off at its 1,500-token cap on about 1 day in 15, and the log calls it "not_json" (director, 2026-12-02)
- Engine: the information path — `intelligence/analyst/analyst_service.py` (the constrained arm, the A/B's control) and `config/llm_settings.json` `tiers.daily.max_output_tokens: 1500`.
- Description:
  - On 2026-12-02 the note was voided as `analyst=invalid:not_json`. The archived raw reply (`paper_state/data/intel/llm_raw/raw_2026-12-02.json`) is valid JSON cut off mid-object at 4,882 characters, inside `hypothetical_actions`. Read across all 44 raw replies since 2026-10-14: 3 are cut off (10-15 at 4,841, 11-03 at 4,728, 12-02 at 4,882); the longest complete reply is 4,612.
  - The same failure the agentic arm had at T-360, which gave that arm its own 3,000-token cap and left this one alone because it is the control arm.
  - Two effects. The voided days are the LONGEST notes, so the control arm's record is filtered by length, and the A/B compares a filtered control with an unfiltered treatment. The label hides the cause: the agentic path records the provider's `stop_reason` and reports `invalid:truncated`; this path records neither (the raw file keeps `response`, `model_id_served`, `input_bundle_sha256` only).
- Status: OPEN. Not caused by T-419 (the cap and the parse are unchanged since T-292/T-331). Proposed: (1) record `stop_reason` in the raw file and label a `max_tokens` stop `invalid:truncated` (a diagnostic fix); (2) raising the control arm's cap is the user's call — it changes the control mid-experiment and opens a cohort boundary. UPDATE 2026-12-03 (director): part (1) RESOLVED IN CODE by T-427 (`e69e19c2`) — the raw file records `stop_reason` and a cut-off reply reads `invalid:truncated`; NOT YET DEPLOYED (the 12-03 image is pinned before it). Part (2), the cap, stays OPEN and is the user's call; the note is still voided on a truncated day.
- Anchor: `intelligence/analyst/analyst_service.py:104` contains `return "invalid:truncated" if truncated else "invalid:not_json"` (moved by T-427; was :153)

### [MEDIUM] The analyst eval's "walk-forward" recalibration uses outcomes that were not known when the prediction was made, and its bootstrap treats same-date forecasts as independent (director, 2026-12-01; found by the T-424 builder, the first read by the director in the code)
- Engine: measurement path — `intelligence/analyst/eval_harness.py` `_order` / `_recalibrate_inplace` / `_brier_skill`, the code that writes `analyst_eval_summary.json`.
- Description:
  - `_order` sorts resolvable predictions by `resolve_date`, and `_recalibrate_inplace` fits each prediction's isotonic map on every prediction ordered before it. A prediction made on day 1 that resolves on day 31 is recalibrated with outcomes that resolved on days 2–30, which were unknown on day 1. The docstring calls it "never in-sample"; it is look-ahead. So the `recalibrated` block (the "honest discrimination read") reads optimistic. The raw `vs_base_rate` read does not use the map and is unaffected. Size not measured.
  - The block bootstrap runs on the resolve-date series with block ~ n^(1/3). When many predictions share a date (one note, several claims), they are correlated, and the builder measured that the bound recovers about 57 % of the true standard error (UNVERIFIED by the director). A too-narrow bound flatters a positive mean; today's raw mean is negative.
  - Both biases favour the analyst. A "no skill" reading only gets stronger; a "skill" reading from this code would not be trustworthy.
- Status: RESOLVED IN CODE 2026-12-02 by T-426 (merged `b9e56059`, approved by the user 2026-12-01); NOT YET DEPLOYED — the cloud summary keeps the old method until the next image (it carries `eval_method_version` once deployed). On the live log the look-ahead was real (the old recalibrated read's gain was all look-ahead) and the bootstrap claim of 57 % did not reproduce (about 82 %); the deeper problem was dependence ACROSS note dates, answered by a pre-registered fail-closed rule (no bound until K ≥ 8 × L). Original text follows. Proposed fix (referee code, so propose-first): order the recalibration history by what was RESOLVED BEFORE each prediction's note date; cluster the bootstrap by note date; locks that fail on a constructed look-ahead case. Until fixed, quote the raw `vs_base_rate` read only, and never a `recalibrated` "clears".
- Anchor: `intelligence/analyst/eval_harness.py:944` contains `return sorted(good, key=lambda r: (r.get("resolve_date") or "", str(r.get("prediction_id") or "")))`

### [MEDIUM] A forecast on a company whose shares are gone was retried for ever, and the event desk kept making them (T-436, 2026-12-15; found by the director in the 12-15 register)
- Engine: measurement path — `intelligence/analyst/eval_harness.py` (`_run`, `resolved_today`), `intelligence/event_call/run_forward.py`.
- Description: Bio-Techne and AES each filed an 8-K on 2026-12-02 with items 3.01, 2.01 and 5.01. On 12-03 and 12-04 the event desk made 14 calls on them, with 26 price forecasts. Nothing can settle those, the scorer retried each due one on every run, and at five "chronic" ones the daily register carries a standing line that would hide a real failure. One analyst forecast on "NVIDIA" (not a ticker) had been tried 14 times.
- Status: RESOLVED IN CODE on branch `t436-delisted-forecasts` (NOT merged, NOT deployed). One closing row (`void:delisted` on the filing's evidence, `void:not_a_symbol` on the price source's own symbol rule), counted as `n_void`; the desk does not call a document whose issuer's shares are gone, and the register names the filing. No settled number moves.
- LEFT OPEN, found beside it:
  - The event desk's scorecard, by artifact (director, 2026-12-15): 7 of its first 8 closed positions were TECH and AES, opened on 12-04 at the last prices of shares delisted on 12-02, because the price lookup pads "10 days" to 47 and the desk took the newest close however old. Its "mean excess -4.2 %" was those rows. RESOLVED on the same branch: only a price from the last completed session or later opens a position (`report_prices.fresh_prices`), a takeover during a hold exits at the last real trade, and the seven rows move to `void` with the filing.
  - STILL OPEN: the thesis book prices its legs with the same "newest however old" helper (`run_paper_cloud_day.py`, `last_prices`); a basket leg that is taken over would be marked at its last price for ever.
  - STILL OPEN: `EventShadowBook.promotion_gates` resamples positions one by one, while its own text and the project rule require a BLOCK bootstrap, and it counts several calls on one filing as separate positions (five of the seven void rows were one TECH filing). No event type is near the 30-position bar, so nothing has been decided on it. Fix before any type reaches it; the construction was frozen at t=0, so this needs a pre-registered note. **[2026-12-16: FIXED by T-451 (merged, not deployed): one company in one session is one trade, old duplicates count once, and the bar uses the forecast record's bound over entry dates. No type had 30 trades, so no verdict moved.]**
  - A well-formed wrong ticker ("APPLE"), and an FOMC forecast whose event id is not a date (`fomc_2026_09_18`, 2026-09-14 note), still retry for ever. Refusing them when the note is written would void the whole note, which account 3 trades on.

### [LOW] The clock census counts a book's "parked" row as an advance (director, 2026-12-01; found by the T-425 builder, read by the director in the code)
- Engine: observability — `paper_trader/clock_census.py` `_rolled`, used by every entry in `_ROLLED` (the live books, the shadow trackers, the event desk, the fleet mirror, the thesis books).
- Description: `_rolled` returns ADVANCED when the state file's newest date equals the run date. A row that records "strategy stance unavailable → parked" carries that date, so a book that never holds a share reads ADVANCED every day. `damped_offense_t298` read ADVANCED for 88 sessions while it never recorded a real day. The same check would pass any tracker that writes a dated empty row. Present is not priced (the 2026-11-19 lesson): a dated row is not a rolled book.
- Mitigation: `scripts/fleet_health.py` reads the rows and names a parked book ("parked 88 consecutive sessions"), so the nightly verdict was not blind; only the census clock lied.
- Status: OPEN. Proposed fix (paper path, so it deploys on the user's word): a rolled clock advances only on a row with real content (a non-null position or a stated, allowed no-trade reason), with a lock built on a parked fixture. Retiring the book (T-425) removes the one known instance.
- Anchor: `paper_trader/clock_census.py:114` contains `if d == as_of:`

### [MEDIUM] The general Kalshi archive has held ONLY sports parlays since its first day (June 2026), and my 2026-11-17 "fix" made them look priced — the fail-closed check counted a zero quote as a price (director, 2026-11-19; found on T-404's first artifact)
- Engine: data layer — `scripts/archive_altdata_t136.py` (`snapshot_kalshi`, `_pending`, `resolve_kalshi_snapshots`); file `data/macro_data/alt/kalshi_snapshots.parquet`. Also runs in the cloud paper runs' step 7 via `paper_trader/altdata_archive.py`.
- Description: the snapshot reads the first 10 pages × 200 open markets, then keeps those whose title contains a macro keyword.
  - Kalshi's open list is flooded with multivariate sports parlays: 194 + 6 of the first 200 on 2026-11-19. More than 60,000 non-parlay markets are open, so 2,000 is a small, shifting slice. The three cloud runs five minutes apart captured disjoint sets (284 + 273 + 300 = 857). Day-to-day overlap is zero on every day 11-11 → 11-18.
  - The keywords match names inside parlay legs: "powell" → Norman Powell, "gold" → Golden State.
  - Result: 21,294 of 21,294 rows ever written are series KXMVE*; not one is a macro market.
  - The 11-17 fix read the right price fields but counted a row as priced when a field was not null. On 11-18, all 364 rows had a $0 bid, $0 last price and zero volume; 36 had an ask, mostly a $1.00 placeholder. The log said "364 priced". The local verifier and the cloud heartbeat have counted these rows as fresh since June.
  - From 11-21 the outcome resolver would have spent its 300-lookup budget on these parlays.
  - The Fed-meeting ladder (`snapshot_kxfed` → `kalshi_kxfed_snapshots.parquet`, 258 levels across 12 meetings, real quotes) and the Polymarket panel (470 of 472 markets carried over day to day, 383 with a live bid, 221 outcomes recorded) are NOT affected.
- Status: OPEN, rebuild dispatched (T-405): pull named macro series, exclude multivariate markets, and adopt a "real quote" rule in the snapshot, its fail-closed check and the resolver. **UPDATE 2026-11-19: code FIXED on main `49331c7`** (two reviews by execution; 401 series, 0 parlays live). The local job runs it from 2026-11-19 17:30 (first artifact owed). One REQUIRED follow-up is open: markets Kalshi has moved to its historical API are recorded "not_found". **That follow-up was FIXED the same day (`6cf044c`), and the cloud copy was REDEPLOYED with T-406 (`paper-sha-d56ffa6`).** The local first artifact is the 2026-11-19 17:30 run; the cloud's is the 2026-11-20 runs. Old rows stay in the file (`[NN-ARCHIVE]`) and are identifiable by the KXMVE prefix. The cloud copy runs the old code until a redeploy, which is the user's word.
- Lesson: a fail-closed check on "not null" passes a field that is present but empty. Every quote check must ask whether the value is a usable price, not whether it exists.

### [MEDIUM] Information the system collects never reaches its decision paths — the cloud eval resolves 0 of 59 predictions, the event desk has opened 0 positions in 83 sessions, and the thesis book's falsifiers are never checked (director, 2026-11-20; found by T-411, two items confirmed by artifact)
- Engine: paper fleet / intelligence — `scripts/run_paper_cloud_day.py` (step order), `intelligence/analyst/eval_harness.py`, `intelligence/event_call/eightk_feed.py`, the thesis book; the full trace is `docs/Audit/trade_desk_gap_analysis_t411_2026-11-20.md` Parts 3 and 7.
- Description:
  - (1) **CONFIRMED by artifact.** The intel pulse and the eval harness (`run_paper_cloud_day.py:1388-1410`) read `data/macro_data/alt/` BEFORE the first alt-data sync (`:1658`). Each cloud container starts empty, so they read nothing. The cloud eval summary of 2026-11-20 shows `n_records 59, n_resolvable 0, unresolvable_reasons {source_absent_or_stale: 59}`, and every skill field is null. The AI analyst's forecasts have never been scored in the cloud; the [NN-AI-GATE] track cannot earn or lose its place.
  - (2) **CONFIRMED by artifact.** The event desk's input never existed in the cloud. The 8-K panel and the special-situations file are in no image and no sync; `eightk_feed` returns `[]` for a missing panel (`:82-83`); the local panel is frozen at 2026-06-10. `event_shadow_book.json` on 2026-11-20 holds 83 days, 0 opened, 0 closed. It does report itself degraded ("no source yet … dormant-but-armed") rather than "ok".
  - (3) The thesis book's falsifiers are never resolved: `falsifiers_fired` has no production caller (only `tests/test_thesis_book_t326.py`), so its positions close only on deadlines.
  - (4) Twelve archived sources are still collected with zero code consumers (T-411 Part 3, rows 10–21). Each is a daily network and alarm surface; the project's rule is "retire or name a consumer".
- Status: OPEN. Fix = T-411 Phase 1: move the alt-data sync ahead of the intel and eval steps; a source register with a daily "the reader ran after its data arrived" check; a forward EDGAR 8-K feed, with a missing panel reported as degraded; and wire the falsifier resolution. No order changes, but it is the daily paper run, so it is propose-first (the user's word). **UPDATE 2026-11-24 (the user approved the build 2026-11-20; T-412 built on `feat/t412-information-reaches-desks-2026-11-20`, under review, NOT merged).** Its builder's corrections to this row: (a) the cloud's 59 `source_absent_or_stale` are the PRICE resolvers (price_above / relative_return / dd_exceeds), and an unsettled event_occurs row logs `source_absent_or_unsettled`; for any symbol outside SPY / AGG / GLD the eval fell back to `data/processed/<SYM>_1d.csv`, which is not in the paper image, so the step order alone does NOT explain the 0 of 59 (the first cloud artifact after the deploy names the symbols); (b) the event desk had three dead links, not one (the absent 8-K panel, a loader reading a flat record the ledger does not store, and prices fetched for today's calls instead of the previous session's); (c) the census clock `eval_scored_when_due` can never fire (it reads fields no log row carries), which is likely why 0 of 59 never alarmed. The `:1658` anchor below is stale once T-412 merges.
- Anchor: `scripts/run_paper_cloud_day.py:1658` contains `cloud.pull_altdata()`

### [MEDIUM] Account 3's AI trader decides from a note that misdescribes its own situation (director, 2026-11-20; found by T-411)
- Engine: intelligence / account 3 (the [NN-AI-GATE] exploration track) — `scripts/run_paper_cloud_day.py:1331`, `config/prompts/analyst/daily_v4.md:23-26, 55-57`.
- Description: the bundle's portfolio is account 1's sleeve, not account 3's own. The prompt says it places no orders and cites a 99 % SSO position no account holds. The model also sets final weights, which collapses the forecast, the sizing and the composition into one output.
- Status: OPEN, the AI track. Fix: a prompt revision built from the account's own state, and the T-411 Part 5 boundary ruling (an AI stream emits forecasts; Engine B sizes them). Propose-first.
- Anchor: `config/prompts/analyst/daily_v4.md:23` — none if the line moves; the witness is the prompt text quoted above

### [MEDIUM] T-287's published buy-hold vs robo-proxy wealth drops 64 SPY trading days (bond-market holidays) — every "$929k vs $495k" quote understates both (director, 2026-11-20; found by T-409's positive control)
- Engine: measurement / research record — `docs/Audit/dividend_reconcile_verdict_t287_2026_07_07.md`; quoted in `docs/State/real_money_decision_package_2026_09.md` and the 11-14 audits.
- Description: T-287's series sit on the bond synthetic's calendar, which lacks the 64 SPY trading days that fall on bond-market holidays. This is the same class of defect T-297 found. The T-409 study code reproduces the published $929,498 / $494,701 to the dollar on that calendar. On the full calendar the figures are **$1,009,638 vs $515,736** (ratio 1.96, not 1.88). **CORRECTION 2026-11-20 (T-409's reviewer, independently):** the $1,009,638 also subtracts a 9 bp fund fee that the published buy-hold curve never had (`bh_spy` equals SPY's gross daily change to 4e-16). Like for like, the calendar-complete buy-hold is **$1,025,316**, against the robo proxy's $515,736: a ratio of **1.99**. The direction of every conclusion is unchanged; the levels are understated.
- Status: OPEN, a documentation correction. Append the corrected figures to the T-287 verdict and the decision package (append, never rewrite). The T-409 code reports it as a non-gating diagnostic.
- Anchor: none — the defect is in a published result, not a code line; its witness is the T-409 positive-control diagnostic (`scripts/t409_real_money_home.py`, on its branch until merged)

### [LOW] T-411 small findings: `PaperOrderConstructor` has only test callers; `main()` is 1,403 lines; a bare `sigma <= 0` guard in the eval harness (director, 2026-11-20)
- `paper_trader/order_construction.py:1-16,48` claims to wire "the PRODUCTION order-construction path", but only tests call it: archive it, or adopt it as the seam in T-411's architecture.
- `scripts/run_paper_cloud_day.py` `main()` is 1,403 lines, up from 1,156 at the 09-17 audit: the already-proposed step-registry extraction.
- `intelligence/analyst/eval_harness.py:319` reads `if sigma <= 0:` (the persistence baseline): the `[NN-FP-GUARDS]` pattern requires `sigma < 1e-12 or not np.isfinite(sigma)`.
- Anchor: `intelligence/analyst/eval_harness.py:319` contains `if sigma <= 0:`

### [MEDIUM] The news panel loads the MAIN repo's real `.env` into the process from ANY checkout (director, 2026-11-19; found by the code-tree-writer builder)
- Engine: intelligence / paper fleet — `intelligence/news_panel.py:36-45` (`_creds`), reached from the daily run's news step in every account.
- Description:
  - `_creds()` first tries a hard-coded absolute path to the main repo's `.env`, then `ROOT/.env`.
  - It copies EVERY key in that file into `os.environ` (`setdefault`), not just the two it needs.
  - So any test, simulation or worktree run that reaches `append_today` without stubbing `_client` loads the real broker keys and calls the live news API from a checkout that never asked for them.
  - Every later piece of code in the same process, including the rest of a pytest session, then sees the real keys. A test that relies on "no keys means offline" behaves differently depending on test order.
  - This is the same family as the memory note ".env loads at import (can bill)".
  - The cloud container is unaffected: the absolute path does not exist there, and its credentials come from the environment.
- Status: OPEN. Proposed fix (small): drop the hard-coded path; read only the two keys it needs, from the environment or `ROOT/.env`, without exporting the rest; and add a lock that a run under a tmp root with no keys stays offline. It touches the daily run's news step, so it is propose-first with the next paper-path batch.
- Anchor: `intelligence/news_panel.py:37` contains `/Users/jacksonmurphy/Dev/trading_machine-2/.env`

### [MEDIUM] The analyst eval harness and the performance digest WRITE INTO THE CODE TREE, ignoring the run's state root — any simulation of the daily run rooted at a checkout overwrites that checkout's `data/` (director, 2026-11-17; it bit: a merge gate went red)
- Engine: paper fleet / intelligence — `intelligence/analyst/eval_harness.py:35` (`SUMMARY = ROOT / "data" / "intel" / "analyst_eval_summary.json"`), `paper_trader/performance_digest.py:30,244` (first noted in passing in the split-fix HIGH row's review, 2026-11-10).
- Description: both paths resolve from the module's own location, not from the state root the run was given.
  - On 2026-11-17 at 17:12:55 a reviewer's driver run (`run_paper_cloud_day.main()` against a fake broker) overwrote a file in the MAIN tree. The reviewer CONFIRMED the attribution: the run used a git worktree into which the builder's `data/` symlink layout had been copied, so `ROOT/data/intel` resolved through the symlink to the main repo's `data/intel`; the creation time of the run's output directory matches the overwrite to the second. Every worktree laid out by `_director_tools/wt_data_layout.sh` therefore inherits the hazard. It replaced the MAIN tree's `data/intel/analyst_eval_summary.json` with an empty summary (`n_records: 0`). The B-6 merge gate's data-write guard then failed the full suite: 5,175 passed, 0 failed, exit 1, attributed by ctime to an unrelated test.
  - The fleet is unaffected (the cloud runs sync this key to and from S3, per `paper_trader/cloud_state.py:151`), but the local copy's prior content is lost.
  - A test or simulation that drives the real daily run is unsafe in any checkout someone else is using.
- Status: OPEN. Fix: thread the state root into both writers, with a lock that runs the daily `main()` under a tmp root and asserts nothing under the checkout's `data/` changed. Paper path, so propose-first for the deploy; the code change is small. Until then, simulations must run against a `git archive` copy. **UPDATE 2026-11-19: FIX BUILT AND REVIEWED, NOT MERGED** (branch `fix/daily-run-writes-under-root-2026-11-19`, `c753a3a`). Details:
  - It covers five writers, not two: the eval harness; the digest (the correct path is `intelligence/analyst/performance_digest.py`, not `paper_trader/…`); the news panel (written on EVERY account's run); the alt-data archivers' `OUT_DIR` (they wrote into the checkout while the freshness check read the run's root); and the intel pulse's event-call ledger.
  - The lock drives the real `main()` under a tmp root.
  - The independent review by execution is APPROVE. It made 27 drives across six strategies and two weekdays, with 0 writes outside the root. The container shape is byte-identical apart from wall-clock timestamps.
  - The merge needs a mechanical hand resolution against `5c5c936` (both edit `paper_trader/altdata_archive.py`).
  - Known remaining readers of the checkout (reads only, no production effect): `eval_harness` `KALSHI_SNAP` / `FRED_PATH`, and `context_builder` `PRED_LOG` / `EVENTS_PARQUET`.
  - Merge and deploy are the user's word.
  - **RESOLVED 2026-11-19 on the user's word:** merged `231e5c0` (suite 5,300 passed, 0 failed) and deployed with T-406 (`paper-sha-d56ffa6`). The first artifact is the 2026-11-20 runs. Simulations no longer need a `git archive` copy for these writers. The remaining readers (above) are reads only.

### [MEDIUM] The `damped_offense_t298` live book has been PARKED for 77 sessions — a durable consumer that is never fed (director, 2026-11-14; found by fleet_health after the split-fix deploy)
- Engine: paper fleet — `paper_trader/live_books.py` (`_offense_weights`, `DAMPED_OFFENSE`), `scripts/run_paper_cloud_day.py` (the live-books block)
- Description: the book's weights need `_offense_expo_SSO`, which the daily run supplies only when `args.strategy == "offense_sso"`; no account has run that strategy since account 2 was repurposed to `deploy_candidate`, so every day records "strategy stance unavailable → parked". The parking is correct fail-closed behaviour; the defect is a clock that looks alive and accrues nothing. The config it tracks (T-298 damped offense) straddled in backtest and the gated-offense family is refuted (T-312).
- Status: OPEN, propose-first (paper path). Recommendation: RETIRE the book (archive its spec; exempt its clock with the reason in `clock_census`), per the "retire a never-fed consumer, don't feed it" rule — the user's word.
- **FIX BUILT 2026-12-01 (T-425, owner-approved retirement; branch `worktree-agent-a6141fd74f545cc35`; OPEN until merged and deployed):** RETIRED, not fed, following the T-355 analyst-desk precedent. The spec, its weight function and the driver's feed are removed and kept verbatim in `Archive/paper_trader_damped_offense_t425/README.md`. The book is out of `DURABLE_PATHS`, so the S3 object is frozen as the record and left for the director to archive. Its rolled clock is REMOVED rather than exempted, because the container never holds the file now. It is out of `fleet_health.BOOKS`. **Correction to the description above:** the feed was unreachable from the book's FIRST session, not only since account 2 changed strategy. The live-books block runs inside the driver's `trend_sleeve` branch, and the `offense_sso` check that set the stance is nested inside it (already so at T-328, `0ba2836f`). The S3 object on 2026-12-01 had 88 rows, 0 clean, both sides null. The clock census reported the book's clock ADVANCED every day, because a parked row carries a date. Locks are in `tests/test_damped_offense_retired_t425.py`: the registries, the census with the file absent and with it frozen, the durability scan, and one real `main()` day asserting the four remaining LIVE-BOOK lines. The driver lock is proven by reversion. Measured on two real `main()` days, before against after: the four remaining books' state files are byte-identical. First artifact owed after deploy: account 1's heartbeat `clock_census` has no `book_damped_offense_rolled` key and one fewer expected clock; the run log has four LIVE-BOOK lines; the nightly `fleet_health` reads 7 objects and no longer names the book; the S3 object's LastModified stops at the last pre-deploy run.

### [MEDIUM] `data/fundamentals_static.csv` is a 7-row TOY FIXTURE (AAPL PE 12.0, a flat market cap, SYNTH-A rows) served as real fundamentals on the local static path — invisible to the census (director, 2026-11-12; found by the T-388 independent review, #5)
- Engine: data_manager — `engines/data_manager/data_manager.py` static-fundamentals path (`fetch_historical_fundamentals`), `data/fundamentals_static.csv` (mtime 2026-01-23; no producer anywhere in the code)
- First flagged: 2026-11-12. On main, `fetch_historical_fundamentals("AAPL")` (yf stubbed) returns 1,412 rows built from the static file, served BEFORE the canonical refusal and counted by nothing (`fundamentals_blind` counts only refused/blocked misses). Consumers: `fundamental_value`, `fundamental_ratio`, `composite_edge`, `research/edge_generator` — all paused/failed/candidate; two `fundamental_ratio` candidates exist. The ACTIVE value edges (`value_earnings_yield_v1`, `value_book_to_market_v1`) read SimFin; the B-1 panel builder does not touch this path; the cloud image does not COPY the file. No recorded canonical measurement is known affected — but any LOCAL run of those fundamental edges or local Discovery on AAPL scored fabricated fundamentals.
- Correction recorded: T-388's claim that the missing `import numpy` "silently lost" static rows on main is FALSE (the `np.nan` branch is never reached by the on-disk file); the import is hygiene.
- Status: OPEN. Fix: refuse the static path in every run (or archive the fixture and its read), and add the static source to the census so a served-from-fixture row is visible.
- **FIX BUILT 2026-11-12 (T-392a, branch `fix/fundamentals-static-fixture-t392a`; OPEN until merged):** option 1 — nothing is read from a default static file any more; the static path opens ONLY when a test names its own fixture in `ARCHONDEX_FUNDAMENTALS_FIXTURE`, and that flag is itself REFUSED (`FundamentalsFixtureRefused`, raised before any read, not swallowed by `prefetch_fundamentals`, the name logged `refused`) under `ARCHONDEX_REFUSE_YFINANCE_FALLBACK` or `ARCHONDEX_HERMETIC`; a flag naming a missing file is refused. Where the flag is honoured every served row carries `fundamentals_source == "fixture"`, the name is logged `fixture`, `fundamentals_miss_summary()` always carries a `fixture` list, and `assert_census` FAILS a run with a non-empty one (invariant 7c). Option 2 (keep, label, census-fail) was rejected as the PRIMARY rail: a canonical run must not be able to read the toy at all, not merely be failed after it did — 7c is kept as the second rail for the non-canonical flag path. No existing test depended on the toy (a probe plugin over the whole fast suite: the only hits were the new tests). 13 tests (`tests/test_fundamentals_fixture_refusal_t392a.py`), 10 reversion modes all caught. Behaviour change to know: in a LOCAL non-canonical run AAPL (which has no fundamentals parquet) now takes the ordinary miss path like every other uncached name — a yfinance fetch written into the cache, failed by census 7b — instead of the toy. `data/fundamentals_static.csv` is now read by nothing and can be ARCHIVED (gitignored data; not deleted). `reproduce_fundamentals.py` (repo root, a manual debug script) still describes the toy as success; it is not imported by anything. **Review follow-ups (2026-11-13, reviewer APPROVE):** (1) `scripts/rebake_fundamentals.py` REFUSES when the flag is set, before any read or write — it had recorded fixture rows as `source: yfinance`; (2) the refusal is no longer only lazy: `ModeController.run_backtest` calls `refuse_fixture_flag_in_measured_run()` first, so a canonical/hermetic run whose names are all cached still refuses; (3) a name refused at the static path is logged `fixture_refused` (not `refused`) and census 7c FAILS on that list — chosen over rewording the comment because the census then fails unconditionally, without depending on a consumer being loaded or on the collector's `edges_errored`. 4 more reversion modes caught (the run-start one by the run proceeding past the missing check into an AttributeError, not by a refusal assertion).

### [MEDIUM] The image's registry check (`sync_edge_registry.py --check`) passes a CORRUPTED or file-less pairs row with exit 0 — a tradeable edge whose module "registered nothing" is not a failure (director, 2026-11-12; found by the T-389 / P6 worker by execution)
- Engine: image build gate / Engine A loading — `scripts/sync_edge_registry.py` (`--check`), `engines/engine_a_alpha/edges/pairs_trading_v1.py` (`MANIFEST_PATH` :95), `Dockerfile.backtest`
- First flagged: 2026-11-12. In a scratch tree shaped like the image (anchor registry present, no live `edges.yml`, no pairs JSON — the JSON is in no manifest, no S3 prefix, gitignored, never copied into the image), `--check` exits 0 on four registries: the correct row, `beta` 0.5, `z_entry` 9.0, and the row removed; with the file present the same four give 0/1/1/1. Without the file the pairs edge logs a warning and registers nothing — it does not refuse — yet loads from the registry row's parameters (on a dislocated fixture it signalled {MA: −1, V: +1}). After the cutover's re-anchor (S5) the anchor carries the paused MA_V pairs row, so the canon campaign (S9) would run it on parameters nothing in the image verifies.
- Status: OPEN. P6 Option A (T-389, branch `feat/cutover-p6-pairs-pin-t389`) pins the JSON by name, bakes it, and verifies it in the image before the registry check — that closes the pairs case for the cutover. The general fix — `--check` FAILS when a tradeable row's module registered nothing — is propose-first (an image-build gate).

### [MEDIUM] FRED's keyless `fredgraph.csv` download is blocked for this machine, and the Fed's custom H.15 package route is retired — every project fetch through `fredgraph.csv` is exposed; the full-release SDMX hides no-data days as `-9999` (director, 2026-11-11; found by the B-5 / T-382 worker)
- Engine: data fetch paths — the T-306 builder, T-295, and any script calling `fredgraph.csv` (grep before relying on one)
- First flagged: 2026-11-11. `fredgraph.csv?id=DTB3` / `?id=SOFR` timed out or reset for ~20 minutes over IPv4 and IPv6 with a generic User-Agent (curl exit 56; the `.xlsx` form fails in 0.36 s) while FRED's HTML series pages, Google and yfinance answered — so it is FRED's download endpoint, likely bot protection or rate limiting. The Federal Reserve Board's Data Download Program retired its "Build your package" option the same week; the T-bill series now ships only in the full H.15 release SDMX/ZIP, where no-data days carry `OBS_STATUS="ND"` with value `-9999`. B-5's first validation run parsed those as rates (809 holidays at −99.99 %), caught them as false gate failures, and voided the run (amendment A2.2): keep status "A" only, plus a halt-only rate-range check.
- Description: any refresh of the T-306 cash/rates legs or other FRED-sourced macro series will fail or, worse, a hand-rolled SDMX replacement will silently ingest sentinels. A guard that joins against FRED cannot see a sentinel; a range check can.
- Status: OPEN. Before the next rates refresh: route through the publisher (H.15 SDMX, NY Fed Markets API — both keyless, both proven by B-5 at `research/levered-diversified-b5`), filter `OBS_STATUS`, range-check every rate, and fail closed on any unexpected status.

### [MEDIUM] The T-237 Lazy Prices section panel is INVALID as built — 40 % of its "OK" Item 1A sections are runaway spans into the signature page/auditor's report; T-237's "leaning H0" is evidence of nothing (director, 2026-11-11; measured read-only by the B-6 / T-383 worker)
- Engine: research data — `data/edgar/sections.parquet` (T-237 ingest, `scripts/lazy_prices/ingest_sections_t237.py`), `data/edgar/pit_universe_t237.txt`
- First flagged: 2026-11-11 (B-6 phase 1, offline, read-only).
- Description: 3,942 of 9,841 "OK" Item 1A sections (40.1 %) contain signature-page boilerplate or the auditor's report — a cross-reference to "Item 1A. Risk Factors" inside MD&A's forward-looking-statements paragraph is taken as the heading, nothing terminates it, and "longest span wins" then picks the runaway (ATI 2023, AAL 2025; median length 54K chars without the markers vs 273K with). Stub sections pass the 400-char minimum (ETR Item 7 = 408 chars of "incorporated by reference"). At most 5,786 of 11,464 10-Ks (50.5 %) are both OK and marker-free (an upper bound). Universe: the PIT file lists 970 S&P tickers since 2005, sections exist for 604, and 13 of those point at a LATER company reusing the ticker (S → SentinelOne, not Sprint; STI, NE, ADT, MMI, BEAM, DYN). The real Item 1A precedes the stored chunk, so the stored text cannot be repaired — every 10-K must be re-fetched and re-parsed. T-341b read only the FAILURE reasons, never what the OK rows contained.
- Status: OPEN; folded into B-6 (T-383), which is blocked on three user decisions (the SEC User-Agent contact, the Loughran-McDonald dictionary source, disk headroom). Until B-6 lands, quote T-237 as "no verdict — invalid panel", never "leaning H0". A date-aware ticker→CIK map can be built offline from `data/edgar/insider_zips`.

### [MEDIUM] The T-306 multi-decade CASH leg is quantized to 1 bp/day (seven distinct values, 0–6 bp) — ±1 pp/yr year-level error in every cash-financed or cash-credited T-306 harness (director, 2026-11-11; found by the B-5 worker's census, value count verified by the director)
- Engine: research substrate — `data/research/substrate_multidecade/cash_daily.csv` (column `cash_ret`, 26,253 rows 1926-07-01 → 2026-05-29), its builder (provenance in `provenance.json`), consumers `scripts/deep_reverify_sleeve_t311.py` `load_substrate` and every T-306-family harness that credits or finances at cash
- First flagged: 2026-11-11 (B-5 / T-382 prereg census). Director check: `cash_ret` takes exactly 7 distinct values {0.0000, 0.0001, …, 0.0006}.
- Description: one quantum is ≈ 2.52 %/yr annualized, so a single year's cash return is off by up to ±1.03 pp against DGS3MO (2003, 2017, 2025 per the worker); over 2000–2025 the errors net to ≈ −0.01 pp/yr. Long-window aggregates (T-311/T-315 wealth verdicts) are probably fine; YEAR-LEVEL reads (crisis-window cash credit, the leveraged arms' financing cost in a given year — T-315's SSO synthetic used cash + 60 bp) are suspect. B-5 uses FRED DTB3/SOFR instead and never this file.
- Status: OPEN (research substrate; owner: whoever next rebuilds T-306). Fix: rebuild the cash leg from FF daily RF at full precision (or DTB3/SOFR) and re-check the year-level T-306 reads; until then any per-year cash-sensitive number from a T-306 harness carries this caveat.

### [LOW] T-311's `load_substrate` calendar-hole guard can never fail — it compares the aligned frame's index with itself (director, 2026-11-11; found by the B-5 worker)
- Engine: research harness — `scripts/deep_reverify_sleeve_t311.py:72` (`assert_no_calendar_holes(frame.index, frame.index, …)`), imported by later T-306-family harnesses
- Description: the legs are reindexed onto the equity calendar and forward-filled BEFORE the check, and the check's two arguments are the same index — so a data outage masked by `ffill()` passes silently. A lock that cannot fail certifies nothing ([[a lock is proven only where it runs]]). B-5 adds its own guard against forward-fills masking outages.
- Status: OPEN, low. Fix: check each leg's NATIVE index against the expected calendar before the reindex/ffill, and prove the guard by planting a hole; T-311's own verdict numbers are not known to be affected.
- Addendum 2026-11-11 (B-10 / T-385 worker, verified by level comparison): the same reindex-then-`ffill()` path also carries `gold_tr` FLAT for 73 rows past its last real price (2025-12-31 → 2026-04-17, the equity leg's end), so T-311's 3-asset secondary arm ran its last ~3.5 months on a frozen gold leg (small, non-zero). Its alignment also lags gold by 1–2 days on 9 Christmas dates inside 1971–2025. The fix is the same: check each leg's NATIVE index and end, and refuse a window end past the earliest leg's last real bar.

### [MEDIUM] The honest-N gate's registry never sees a standalone-harness trial — every frontier test since August is missing from `compute_n_effective_correlated`'s count (director, 2026-11-11, found by the B-9 prereg)
- Engine: referee / measurement — `core/measurement/mbl_gate.py` (`compute_n_effective_correlated`), `core/observability/run_registry.py`, `data/observability/run_registry.sqlite`
- First flagged: 2026-11-11, by the B-9 (T-380) worker's read-only honest-N step: N_raw 231, N_eff 36.92; the registry file last modified 2026-08-05.
- Anchor: `core/observability/run_registry.py` ingests only `data/trade_logs/<uuid>/performance_summary.json` (BacktestController runs); the standalone harnesses that `docs/Sources/alpha_frontier_program_2026_09_30.md` §3.2 REQUIRES (no controller until RR-1/RR-5) write nothing there, and the B-1 verdict says so ("recording it in the run registry is the director's call: the harness writes nothing there").
- Description: `[NN-MBL]` counts every distinct configuration run on the substrate; the gate reads the registry; the registry structurally cannot contain the trials the program now runs (B-1's 6, T-379's, B-9's 1, B-2's 2, and the T-306-substrate series before them). CURRENT_STATE's hand count ("~260+") and the gate's 231 disagree, and the gap only grows. Impact on today's numbers is small (N_eff is correlation-compressed: 37 → roughly 38–40 for ~25 more trials) — the defect is that the count is maintained by hand in prose and nothing enforces it.
- Status: OPEN, propose-first (referee — never autonomously modified). Proposal sketch: a `trials` table (task_id, date, n_trials, prereg path, verdict path, substrate) written by ONE recorder the director runs at each verdict merge, backfilled from the verdict docs' `n_trials_consumed` lines; `compute_n_effective_correlated` sums both sources and fails closed if a merged verdict in the ledger has no trials row. Until then every verdict quotes the registry N AND the hand count, side by side.
- **2026-11-12 (T-391, BUILT on branch `referee/honest-n-trials-recorder-t391`, UNMERGED, awaiting the user):** see `docs/Sources/proposal_honest_n_trials_recorder_t391_2026-11-13.md`.
  - **The record:** the committed `config/honest_n_trials.json`, written by ONE recorder (`scripts/honest_n_trials.py record`) and linted by `check`.
  - **The gate rule:** the gate adds the standalone trials at raw (R2) and fails closed on an absent, edited or registry-inconsistent record.
  - **The inventory found the hand count short:** the 267 covers standalone trials only through the registry's 106 ledger rows. The July T-306 series is INSIDE. 37 earlier trials (June to August) are in neither the 231 nor the 267, on top of the 16 since the 267. S = 53.
  - **The numbers:** gated N_eff 36.92 → 89.92. R3 (ruling 9.2 for every curve-less row) is reported at 324.28.
  - **2026-11-13, after review round 1 (the three lines above are superseded; proposal §4):** the first inventory was itself short. A wider re-sweep added 7 trials (T-236, T-247, T-249, T-252 ×3, T-263), and 36 more are counted pending the user's ruling (T-193's 35 VOID, T-237's 1). S = 96. Gated N_eff 36.92 → 132.92 (97.92 without T-193); R3 reported at 367.28. The forward lint was widened, and the activation date is now under the record's digest.
  - **2026-11-13, after review round 2 (supersedes the line above; proposal §5):** the gated rule counted NONE of the controller/cloud runs (the registry and the artifact's 252 executed trials are disjoint). The gated rule is now R2′ = N_eff(registry) 36.92 + N_eff(executed 252) 40.28 + S. S = 100 (60 firm + 40 counted pending the user's ruling). Gated N_eff 36.92 → 177.20 (137.20 without the pending rows); R3 reported at 371.28.
  - **2026-11-13, the director's correction (supersedes the gated figure above; proposal §6):** ruling 9.2 already decided the rule. The gate is R3: N_eff(executed 252, measured correlation) 40.28 + the registry's 231 curve-less rows at raw + S 100 = **371.28** (331.28 without the rows pending a ruling). MinBTL at SR 1 is 8.77 y. R2′ (177.20) and R0 (36.92) are reported only. This realises ruling 9.2 for the gate's input; the rest of Option B's build is listed in §6.2.
  - **2026-11-14, at hand-off (proposal §7):** T-398 is recorded at +1 on the director's ruling (counted when committed). S = 101; the gated N_eff is **372.28** (332.28 without the rows pending a ruling). `check` on the merged ledger has 0 findings.

### [MEDIUM] PIT-membership IDENTITY defect: `included_until = NaT` ("currently in the index") on symbols a later entity reused — CCR (Countrywide Credit), DLPH (Delphi Automotive), FSR (Firstar) — and no interval at all for them in the PIT table; the guard reads the three reused-entity files STALE on the canonical cache and the copy alike, correctly (B, cutover follow-ups, 2026-11-04)
- Category: data integrity / universe membership identity (two membership tables disagree, both wrong for the three)
- Files: `data/universe/sp500_membership.parquet` (universe.py's Wikipedia-derived table: CCR from 1997-06-17, DLPH from 2012-12-21, FSR from 1998-12-11, each with `included_until = NaT`); `data/universe/sp500_membership_pit.parquet` (the T-136 PIT intervals the guard and the resolver read: NO row for any of the three); `engines/data_manager/universe.py:522` (reads `included_until`; NaT = still a member); `engines/data_manager/membership.py:45` (reads the interval `end`; NaT = current member); `engines/data_manager/coverage.py` `_required_spans` (a name with no interval is outside the membership → required to the window end)
- First flagged: 2026-10-22 as the record's §11.5 ("a declaration-regeneration gap" — corrected 2026-11-04, `docs/Audit/cutover_step1_record_2026_10_22.md` §11.5 note)
- Description: the three symbols were reused by later entities — CONSOL Coal Resources (the cached CCR file: 2020-07-28 → 2020-12-29), Delphi Technologies (DLPH: 2020-07-27 → 2020-10-01), Fisker (FSR: 2020-07-27 → 2024-03-25) — while the PIT names left the index in 2008, 2017 and 2001. `sp500_membership.parquet` still carries the PIT names as current (`included_until = NaT`); the PIT intervals omit them entirely, so the guard requires each file to the window end and reads it stale (the canonical over 2000 → 2025 on 2026-11-04: 30 stale, the three among them; the cutover copy: 3 stale, exactly the three). None of the three has an `ends_at_delisting` declaration (CCR and FSR carry `holed_inside` only; DLPH nothing), so no declaration ever excused them — the proposal's 0 on 10-15 is not re-derived. The same class as SLE/POM/ABS…TIE (a later entity on a reused symbol), surfaced here by the membership table rather than the file.
- Status: OPEN. The fix is a membership-table correction — the PIT names' delisting dates from the exchange status written as their `included_until` / interval `end`, and the three files classified as later entities (withheld, as the class (i) names are, or kept under their own identity) — a DECLARED act, later, with its own lock; never a hand edit. Until then the guard reads the three stale, correctly, and a cache-wide reading carries them as its 3 stale.
- Anchor: `engines/data_manager/universe.py:522` contains `inc_until = df["included_until"]` — NaT reads as a current member
- Anchor: `engines/data_manager/membership.py:45` contains `df["end"] = pd.to_datetime(df["end"])` — the interval end the guard and the resolver read; the three have no interval

### [MEDIUM] The foundry's calendar tables start in 2018 — three calendar features are BLIND for 2000–2017, and every earlier test of them on pre-2018 data was blind (A, B-1 pre-data census, 2026-10-14)
- Engine: Engine A / foundry (`FOMC_DATES`, `US_MARKET_HOLIDAYS`)
- First flagged: 2026-10-14, B-1's pre-data calendar census (A); first artifact: the harness smoke's `halt.json`
- Description: both tables begin in 2018. Measured by execution on every trading day 2000–2025: `fomc_drift` and `pre_fomc_reduce` are a constant 0.0 on every day of 2000–2017; `pre_holiday` has 2 non-zero days in those 18 years — the third spelling of "missing" (zeros, not NaN, not absent) across 18 of 26 years. The other seven calendar features are defined throughout (`january_effect` counts Jan 1 as a trading day before 2018, so it flags 4 days instead of 5 — it still varies). Consequence for the record: the T-196 foundry records of these three features (2012–2024, six of thirteen years blind) belong to the blind/absorbed class in `docs/Measurements/2026-10/t196_foundry_per_gate_kill_table.md`, not to the Gate-1 verdicts.
- Status: OPEN. B-1 ruling 2026-10-14: the three are EXCLUDED from B-1's calendar family as structurally ineligible over the frozen window (10 → 7, one window; §8 compared as written; UNTESTED by B-1). Extending the tables to 2000 is its own propose-first foundry unit, queued in the program.
- Recommended next step: the foundry's census should treat a constant-zero feature over a year as BLIND, not as a measured zero (the T-346 class); the table extension unit when scheduled.

### [HIGH → RESOLVED 2026-11-05] The campaign submit gate checks only that the anchor KEYS exist — a STALE anchor passes silently, at submit OR post-run (B, 2026-10-15, cutover proposal §3.2; R's cutover read (d))
- Engine: referee / cloud submission — `scripts/submit_arms_campaign.py:266-271`
- First flagged: 2026-10-15, the cutover proposal's re-pin scan (B)
- Description: the gate asserts the presence of the anchor keys (158fe678 the 26-yr anchor; 16-yr 3e9ea427; 2022 eb48742e; GFC 67784c1b) and never compares an anchor's content hash to the substrate manifest, so a run against a changed substrate (the cutover, or any refresh) submits under the old anchors with no refusal. The same class as the census's silent-zero defaults: a presence check standing in for a verification. R's cutover read (d), 2026-10-15: the gate reads keys only at `:268-271` — and nothing automated compares post-run either (`:367` writes the summary CSV; a manual check), so the gap is at submit OR post-run.
- Status: OPEN, propose-first (referee). Ruled 2026-10-15, owner D: the gate verifies each anchor's sha256 against the pinned manifest and REFUSES on mismatch or absence, naming the anchor; a lock that plants a stale anchor and asserts the refusal, reversion-proven; R reviews. **Design ruled the same evening (D's read-only facts):** there is NO machine-readable anchor registry — the four anchors exist only in docs/Audit prose and a spec's anchor block records nothing about WHICH substrate the anchor was measured on — so the unit's first commit is `config/anchors.json` (canon_md5, image, window, substrate_manifest_digest per anchor; written by an explicit step, never by a submit; initial entries transcribed from the audit prose with the source cited and each canon_md5 reproduced by R before the file is trusted); the gate's order: the manifest's own verify FIRST (refuse if it does not verify itself) → the anchor looked up (refuse if absent, naming it) → refuse on any canon/image mismatch or a substrate digest ≠ the current pinned manifest's, naming the anchor and both digests; on cutover day the anchors are re-run and NEW entries added, the old kept as history. The verify at submit is a STAMP checked by digest (the manifest's digest + the re-pin step's full-hash verify result); the FULL data-hashing verify runs at the re-pin step and NIGHTLY in the janitor (B's unit), which turns the stamp stale on failure so every submit refuses until the re-pin. **2026-11-05 (D's half BUILT on branch `gate-d-half`, builder; pending R's review and the merge — the row closes then):** `config/anchors.json` (`anchors/v1`, four entries transcribed with sources; each anchor's `substrate_manifest_digest` PROVEN from its image's own commit — the three T-167 anchors ran under the T-167 manifest `a4767e20…` (md5 `be219d7f`), the T-215 GFC anchor under the T-219 manifest `4b34ea82…` (md5 `9fe5c27e`) — so NONE is current for re-pin #1's `48da855e…`); `scripts/anchors_registry.py verify|add` (the explicit step, exit 3 defect / 4 refused); `enforce_substrate_gate` in `scripts/submit_arms_campaign.py` runs in `load_spec` BEFORE the T-140 rule and any AWS call, under `--dry-run` too, in the order (a) manifest committed → (b) stamp present → (c) PASS → (d) fresh ("stamp expired; is the re-pin pushed? (the relay_gap row)") → (e) the anchor by canon/image/digest, naming the anchor and BOTH digests; the record lands in the campaign JSON summary as `substrate_gate`. Locks: `tests/test_submit_gate_d_half_2026_11_05.py` (each reversion-proven). The anchor line below re-pointed 268 → 310 → 317 → 319 (the line moved as the gate's docstring grew; F11 added the symlink refusal; the presence check still exists, now BEHIND the substrate gate). Review hardenings F1–F4 built the same day: (e: anchor registry committed) — the registry itself must be committed; an ambiguous match refuses naming every id; a digest mismatch names every same-image candidate; `add` never creates a registry.
- Recommended next step: D's unit after the registry build; required BEFORE any cloud campaign runs on the cutover substrate.
- Anchor: `scripts/submit_arms_campaign.py:319` contains `has_external_anchor` — the presence check that never reads the anchor's sha256
- Resolution, 2026-11-05 (director): **RESOLVED at `0b38ab6`** (4,704 / 0; ledger T-377) — `config/anchors.json` (the four historical anchors with the PROVEN digest each was measured under: the T-167 trio under bd68438's manifest a4767e20…, the T-215 GFC under ad03a97's 4b34ea82… — the builder refuted the director's single-June-manifest brief from git), `scripts/anchors_registry.py verify|add` (the explicit step; never a submit), and `enforce_substrate_gate` in `submit_arms_campaign.py` refusing in order — manifest uncommitted → stamp absent / unreadable → not PASS → stale or future-dated → the registry uncommitted / a symlink / outside the tree → anchor absent / ambiguous / image mismatch / substrate digest ≠ the committed manifest's — each naming its step and fix, under `--dry-run`, before any AWS call; the record written into the campaign summary. Reviewed by execution three times (27 → 38 locks; every step reverted; the reviewer's own forgeries — an on-disk digest flip, a symlink swap to a committed decoy, a hard link — each refused). The honest state now: every multi-arm submit citing a June anchor REFUSES at the digest until cutover day's canon campaign adds new entries. OWED, unreachable from any submit (reviewer F12): an `anchors_path` with `..` after a symlinked directory loads a different file than the one verified — the test hook only; one line + a lock.

### [HIGH] The pre-T-167 GLOBAL-median×3 band, applied at WRITE time, removed the run-ups of the biggest movers from the canonical cache — 33 LIVE files END early (28 within 5 % of their all-time high) and 114 files have HOLES inside their span (SHOWN 2026-10-15: the replayed band reproduces NVDA's, PLTR's and GE's saved date sets exactly) (B, 2026-10-15)
- Engine: data substrate — `data/processed/<T>_1d.*`; universe admission `engines/data_manager/universe_resolver.py` `discover_cached_tickers`
- First flagged: 2026-10-15 (KLAC and APH surfaced in the last-bar level identity; the count measured across all 730 files)
- Status: OPEN, owner B. **RULED HIGH by the director 2026-10-15 (verified: NVDA ends 2024-05-10 AT its all-time high, +211% trailing 12m; PLTR 2025-01-15 at 0.999 of its ATH, +307%; GE at its ATH; MU 0.970; AVGO 0.968; AAPL/MSFT end 2026-04-17 well off theirs). A file that stops exactly at its all-time high is the fingerprint of a rolling-median tick filter at write time. Next: (1) SHOW the hypothesis by replaying the band as the WRITER applied it over NVDA's provider bars from 2024-05-13 — the band's threshold and the first rejected bar reported; refuted if it does not stop there; (2) the admission rule reads each file's END date and a canonical run REFUSES a live name whose file ends before the window end unless declared ([NN-FAIL-CLOSED]), with a stale_files census key by both producers (propose-first, after the identity rail, ahead of the miss-refusal unit); (3) A writes B-1's dated note from this list: the momentum rows are measured on a cache missing the late bars of 33 names, 28 at all-time highs — the post-cutover re-run is the test under any treatment, so B-1 and every verdict on a 2024–2025 window re-run regardless of the user's (a)/(b) choice.** **GUARD BUILT AND MERGED (69506bc; B's docs 8d511fe): stale_files + data_gaps by both producers; the per-name end-vs-exit test; MeasurementHalt at admission; the calendar proven both ways; the declaration set is 46 (tolerance 0 over each file's full span), superseding the 33 above; formation_coverage over every member (0.38 / 0.70 / 208 of 312 on both substrates). The real cache reads 27 stale / 245 holed — RED until cutover day; the post-write copy is GREEN over 2018–2025 and one user span ruling from green over 2000–2025. The row stays OPEN until the cutover lands and the first green canonical run on the new substrate is observed ([NN-FIRST-ARTIFACT]).**
  *B's addition (2026-10-15):* the missing bars sit inside every canonical window and fall on exactly
  the names a momentum signal ranks highest, so the bias is directional, not noise. The 2020–21
  holes (SE, ETSY, PENN, ENPH, MTCH, XYZ) reach windows further back than 2024–2025, and A is
  extending B-1's counts from early ends to holes across the whole panel.
  *T-392c addition (2026-11-12, read-only forensic):* the archived `audit_data_gaps.py` (a csv-only
  open/close CLIP to 0.5–1.5× median, rows kept) is EXCLUDED as an alternative cause — 0 of 730 canonical
  and 0 of 730 pre-merge leg files carry its signature (no lowercase/`timestamp` header, no series at
  exactly 1.5×/0.5× its median where 668/598 would be, csv = parquet everywhere); a clip cannot remove a
  bar. This row's attribution to the band stands. `docs/Audit/forensic_audit_data_gaps_t392c_2026-11-13.md`.
- Description: of the 730 cache files, 652 are LIVE (the provider serves them through 2026-10-14).
  **33 of those 652 have a canonical file that ENDS before 2025-12-31**, by end date:
  SMCI 2023-05-02, FIX 2024-02-22, VST 2024-04-22, NVDA 2024-05-10, HWM 2024-11-04, APP 2024-11-06,
  PLTR 2025-01-15, VRT 2025-04-04, EME 2025-04-08, AVGO 2025-04-23, NRG 2025-04-23, ANET 2025-04-30,
  CVNA 2025-05-07, HOOD 2025-05-09, GE 2025-05-14, PWR 2025-06-10, JBL 2025-06-13, IBKR 2025-06-24,
  APH 2025-08-01, STX 2025-09-04, CIEN 2025-09-30, KLAC 2025-10-10, ATI 2025-10-22, CAH 2025-10-23,
  WDC 2025-10-28, LITE 2025-11-04, TRGP 2025-11-05, PH 2025-11-24, COHR 2025-11-25, TPR 2025-12-02,
  MCK 2025-12-09, MU 2025-12-17; and NFX 2019-02-13, a reused ticker whose file is the old Newfield,
  ending at its acquisition, so not this class. A further 23 live files end between 2025-12-31 and
  the common April end (LRCX, SII, SNDK, FTI, CASY, GLW, DELL, MPC, CAT, RL, TER, TMC, …); they affect
  to-date runs only.
  **The signature, measured:** 28 of the 33 end within 5 % of the file's all-time high. The median
  last close is 1.12× its trailing 60-day median, and the median trailing-12-month return at the end
  is +90 %. The exceptions are NFX (reused), CIEN and ATI (their all-time highs are decades old), SMCI
  (0.90) and LITE (0.94). None has a provider split near its end date (NVDA's 10:1 is a month later).
  All 12 examined are `merge_case: both`.
  **SHOWN (2026-10-15, read-only):** the write path was the pre-T-167 DataManager (bd68438^; the fix
  landed 2026-06-13). In `ensure_data`, an uncached ticker went fetch → `self._normalize_df(df)`
  (bd68438^:745) → `self.save_cache(t, df)` (:802), so the band ran BEFORE the save. The band was a
  **GLOBAL median × 3 over the whole fetched frame** (bd68438^:527-529: `df[(Close > 0) & (Close <
  median_close * 3)]`), not a rolling median (the rolling median is T-167's FIX). Every bar at or above
  the threshold was dropped and never re-admitted. NVDA's file was written 2026-04-18 under that band
  (the pre-merge backup `data/processed_alpaca_backup_2026_05_23`). The T-082b merge (2026-05-23)
  copied that leg VERBATIM, so it carried the damage; it did not make it.
  Replayed over the provider's split-adjusted closes on the same span, up to the write date:
  - **NVDA:** median 30.04 → threshold 90.11. Last kept 2024-05-10. EVERY bar from 2024-05-13 on is
    rejected. The first rejected bar is 2024-03-07. Kept 1,014 = the saved file's 1,014, and the kept
    DATE SET EQUALS the saved file's dates exactly.
  - **PLTR** (threshold 68.85; ends 2025-01-15; 1,055) and **GE** (228.51; ends 2025-05-14; 1,281):
    date sets equal.
  - **The AAPL control:** 0 rejected; 1,513 equal; it ends at the write date.
  **HOLES, not only early ends:** the band dropped above-threshold bars even where the price later
  fell back. NVDA is missing 15 days (2024-03-07 → 05-08), PLTR 24 (2024-12-03 → 2025-01-07). Across
  the canonical cache, **114 files have three or more missing trading days inside their own post-seam
  span**, many with hundreds: SEDG 613, ANF 443, FICO 392, AXON 330, VRT 287, and the 2020–21 peaks
  (MTCH, SE, XYZ, ETSY, ENPH, PENN)… Some of the 114 have other causes (BBBY, CPWR, reused tickers).
  **The interior holes are the band too (replayed 2026-10-15, R's cases):** FICO (threshold 1,434.06;
  392 holes), AXON (454.41; 330) and SEDG (245.16; 613): the replayed date sets EQUAL the saved
  files' exactly, as NVDA's, PLTR's and GE's do. ANF (447) and VRT (287): every saved bar is in the
  replay, plus 18 and 1 boundary bars within 0.02–1.89 % below the threshold (the writer filtered
  Alpaca's closes; the replay used yfinance's). So the write-time band accounts for interior holes and
  terminal ends alike. R's measure of runs of five or more missing business days (78 of 724 files
  since 2018, 7,865 days, concentrated in 2021/2024/2025) finds the whole-week holes; single-day misses
  need the per-day count.
  **Three scope facts (R, 2026-10-15):**
  - (1) The EXACT damaged population needs the provider series. The threshold was 3 × the FETCHED
    series' median, which the saved file no longer holds, because dropping the high bars lowered its
    median. The provider-free proxies are the end date and the missing-day count, which the guard's
    `stale_files` key carries.
  - (2) The per-day count is the general measure; the end date and the bar-every-week rule are its
    special cases.
  - (3) **Every Alpaca-era measurement carries the defect, one way or the other.** Before T-167
    (bd68438, 2026-06-13) every file was LOADED through the same global-median × 3 band. After it, the
    files themselves are the ones written through that band on 2026-04-25. So no verdict from that era
    is cited as free of it.
    **By name, a reader the resolution never covered (B, 2026-10-15; the direct-globbers contract,
    `a38db0b`, with R):** until that commit, the dashboard-launched `scripts/run_evolution_cycle.py`
    built its universe from a glob of EVERY cached file. Discovery's candidate validation therefore
    read AZO, MTD, NVR and SLE at one tenth of their price, and the band-damaged files (the early
    ends and the holes) along with them, in every evolution cycle ever launched from the dashboard.
    It now reads through `withhold_declared_tickers`, with the site recorded under
    `ticker_exclusions`. The band damage itself is the cutover's to repair.
  **What the cutover fixes, from the copy:** the 32 stale live names (NFX aside) are written through
  2026-10-14, each last bar EQUAL to the provider's close (identity 1.000000). Of the 114 holed
  files, the pass WROTE 81, and ALL 81 have every hole filled. The other 33 stay holed: BBBY, PSKY
  (span), CPWR (convention), and 30 unfetchable delisted names (CCE, NCC, CFC, MHS, …), with no
  provider series to fill them or to run the band test against. Under the user's option (a), the
  post-seam damage still needs a re-fetch (the cutover proposal's option (a) row says so).
  **The 33 unfillable holed files** become a DECLARED `data_gaps` entry the census carries, under the
  same key as the stale files: the names, their hole counts, and the reason "no provider series"
  (director, 2026-10-15). They are the standing argument for a survivorship-complete source (option
  (c)) when the user weighs it: BBBY 301, CPWR 237, CCE 158, NCC 132, CFC 111, MHS 77, CCR 64, TIE 54,
  HAR 24, GR 15, COL 13, PSKY 12, WBD 10, TEG 8, SATS 5, BMC 4, CDAY 3, CMA 3, CTLT 3, DFS 3, …
  **Consequence:** inside every canonical window ending 2025-12-31, these names drop out or skip
  their run-ups, read as "stopped trading" or as a jump across a gap. That biases against momentum,
  B-1's momentum deciles included; the magnitude is unmeasured. It lives in every verdict measured
  on TODAY's canonical cache.
- Recommended next step: (1) the admission guard (propose-first, after the identity rail, ahead of
  the miss-refusal unit): `stale_files` carries, per live name, its END date AND its count of missing
  trading days inside the window. A canonical run REFUSES a live name that ends before the window end,
  or has gaps over a declared tolerance, unless declared (`[NN-FAIL-CLOSED]`), and never reads a holed
  file silently. Both producers write the key, under the two-producer lock. (2) The 33 unfixable holed files need a declared
  treatment at cutover. (3) Sizing the bias on the momentum verdicts is a measurement for their
  owners.
- Anchor: `engines/data_manager/universe_resolver.py:333` contains `if n_lines - 1 < min_rows:` — the admission rule reads a file's ROW COUNT and never its END date (moved from :302 when the ticker-exclusion unit 4c57d4c merged at 0435de7; re-pointed deliberately under the lint's exit (b): :333 is the same code, not a comment, and still the witness)
- Re-check 2026-12-16 (T-449): still real, declared by a guard (`69506bc`). NVDA ends 2024-05-10 and GE 2025-05-14 at their all-time highs, PLTR 2025-01-15 within 0.1 % of its own. Closes with the cutover.

### [MEDIUM] Path A's forced 1-share probe turns a sub-share TRIM into a one-share BUY and OSCILLATES the position bar to bar on the production path (D, 2026-10-22; re-rated LOW → MEDIUM on the reviewer's evidence the same night; pre-existing, unchanged by L4; not fixed)
- Category: sizing / Engine B
- Files: `engines/engine_b_risk/risk_engine.py`, Path A, the `force_min_qty_on_signal` branch after the integer step (`chosen_side = "long" if add_qty > 0 else "short"` follows it); the probe sets NO meta marker (Path B's sets `forced_min_qty`)
- First flagged: 2026-10-22
- Status: OPEN, propose-first (Engine B)
- Description: when `delta_notional` is NEGATIVE, clears `rebalance_tolerance` (≥ 5 % of the target) and `min_notional`, but is smaller than one share, the integer step gives 0, the probe sets `add_qty = 1`, and the side resolves LONG: the trim becomes a buy. Default `force_min_qty_on_signal=True`. **Reviewer's evidence (by execution):** Close 630, holding 2, target 1 % of $100k → delta −$260 → an order `{side: long, qty: 1}` with no meta marker; walked across bars the position OSCILLATES 2 → 3 → 2 → 3 — a one-share round trip every two bars, paying spread and slippage each way, on the production Path A (the fleet's sleeves pass target weights on every call, `paper_trader/order_construction.py:94-108`).
- Recommended next step: carry the sign of `delta_notional` into the probe (sell one share) or skip the probe on trims — a one-line Engine B change, user-ruled; measure how often it fires on a canonical window and on the fleet's order journals before ruling.

### [MEDIUM] The canonical AGG file is SPLIT-ONLY (the backfill_t052 trio; EFA and VNQ likewise) — T-247/T-257/T-262/T-278 measured AGG without its dividends, ~3 %/yr understated; T-257/T-278 carry a trigger via the advisor tier table (B, 2026-10-15, cutover proposal §5.1)
- Engine: data substrate / research verdicts — `data/processed/{AGG,EFA,VNQ}_1d.*`, written by `scripts/backfill_t052_macro_data.py`
- First flagged: 2026-10-15 (B's write pass: the three files read DIFFERENT_CONVENTION; the cutover proposal's §5.1 glob found the readers)
- Status: OPEN, owner B. Independent of the cutover, and ACCEPTED as such (director, 2026-10-15). The
  cutover's declared split-only path (§2b) re-fetches the trio as total return, which closes the DATA
  defect. The four verdicts stay RE-LABELLED "measured on split-only AGG; not re-run". A re-run is
  owed only through the trigger.
- Description: `backfill_t052_macro_data.py` writes EFA, AGG and VNQ with `yf.download(...,
  auto_adjust=False)` and keeps `Close`, the dividend-UNadjusted series. Every reader of the processed
  file therefore gets AGG, EFA and VNQ without their dividends. Measured against a yfinance
  total-return re-fetch: post-seam return deltas of **+3.19 %/yr (AGG), +2.66 (EFA), +4.30 (VNQ)**.
  The readers that measured verdicts on processed AGG are T-247 (carry sleeve, from 2003; no ledger
  row), T-257 (integer-share reality check, from 2020; done), T-262 (compose vol-target: AGG/GLD in
  its integer tracking-error check; refuted) and T-278 (capital-tier gauntlet, from 2020; no ledger
  row). Each understated AGG's return by about 3 %/yr. §5's ETF verdicts on `tr_reconciled/` are
  unaffected.
- Recommended next step: none today. The TRIGGER: wiring `config/advisor_tier_table.json` (a SPEC
  ARTIFACT, "NOT yet wired to runtime", its schema at :5) requires T-257's and T-278's re-run on the
  then-current substrate first. The data defect closes at the cutover's declared trio path.
- Anchor: `scripts/backfill_t052_macro_data.py:67` contains `auto_adjust=False` — the writer of the split-only trio (it stays while the canonical files are split-only; close the row by hand when the declared trio path has re-fetched them)

### [MEDIUM → RESOLVED 2026-11-10] Nothing in the autonomous loop READ the paper fleet — an account sat halted three sessions with its alarm firing while every janitor row and director pass was green, and the director's 2026-11-06 report called the fleet fine without reading it (director, 2026-11-10)
- Engine: rung-0 infrastructure — `scripts/janitor_nightly.py`, `scripts/director_pass.py`
- First flagged: 2026-11-10 (zero references to a heartbeat, a halt or a fleet prefix in either script).
- Resolution, 2026-11-10: `scripts/fleet_health.py` + the janitor's `fleet_health` check (`eed99d8`, pushed `b15aaea`): every account's heartbeat (NON-CANONICAL / HALTED / SILENT > 4 days) and every live book (a one-day gap vs twin beyond 10 pp recorded as clean; parked 5+ sessions); an unreadable object FAILS. Locked on the REAL 2026-11-10 objects (it names all four live defects); five reversion runs. First artifact owed: tonight's janitor row must show `fleet_health=FAIL` naming account 2 — a PASS tonight would be the defect. Still owed: the director pass reads the same verdict; the standing rule "run `python -m scripts.fleet_health` before saying anything about the fleet".

### [MEDIUM] Two forward clocks reported as accruing were dead: the damped-offense live book has NEVER recorded a day (74 sessions), and the CEF discount panel stopped on 2026-10-19 (director, 2026-11-10)
- Engine: paper fleet — `paper_trader/live_books.py`, `scripts/run_paper_cloud_day.py`, `scripts/archive_altdata_t136.py`
- First flagged: 2026-11-10
- Description: (1) `_offense_weights` reads `closes["_offense_expo_SSO"]` (`paper_trader/live_books.py:193`); the driver supplies only `_sleeve_expo_*` (`scripts/run_paper_cloud_day.py:1138`) — no production code has ever set the offense stance, so `book_damped_offense.json` holds 74 rows of "strategy stance unavailable → parked" since 2026-07-29. The digest has printed "no data this period (investigate)" every week; nobody did. The book was created because "its live record is the only path to revival or burial" (2026-07-28). (2) CEFConnect answers the T-334 snapshot with a block page ("Your request was blocked") — a refusal of automated requests, not an outage; `cef_daily.parquet` ends 2026-10-19 with 52 days; the daily alert "cef(Nd>4d)" has fired since. The source's block was not worked around.
- Status: OPEN, owner director. (1) feed the stance from the offense constructor or RETIRE the book with its reason — the user's word (a live-path wiring). (2) RETIRE the CEF clock: T-379 closed the thread it served (`cef_wide_lagged_verdict_t379_2026-11-10.md`); stop the daily alert with the retirement. **(2) DONE 2026-11-19 on the user's word:** the CEF panel is out of the same-day freshness list and EXEMPT with its reason in the cadence gate, and the cloud pulse no longer pulls it (merged `d56ffa6`, deployed T-406). The banked rows to 10-19 are kept. Credit OAS (never pulled in the cloud, read "no-date" on every run) is exempted as local-only in the same change. The laptop job's own `main()` still calls the CEF pull: one FAILED log line, no longer gated or alarmed. (1) stays OPEN. **(1) FIX BUILT 2026-12-01 (T-425): RETIRED, not fed.** See the 2026-11-14 entry above for the change and the first artifact owed. It stays OPEN until merged and deployed.

### [MEDIUM] The weekly digest labels noise as a verdict and dropped the deploy-candidate row without saying so (director, 2026-11-10)
- Engine: `intelligence/analyst/performance_digest.py`
- First flagged: 2026-11-10
- Description: (1) After 60 days ANY gap over a fixed $50 per $10K reads "beating" / "trailing" (`MATERIAL_DOLLARS = 50.0`). Measured on the live records: one-sigma noise over 60 sessions is $22 for the sleeve tier book, $55 for the quality satellite, about $72 for the deploy candidate and about $480 for the momentum book — the same $50 is 2.3 sigma for one stream and 0.1 sigma for another. "account-1 trend sleeve … beating its benchmark (76 days)" at +$149 is not a finding. (2) What the forward record CAN evidence: the deploy candidate (85% VOO / 15% MTUM vs SPY) has tracking error ≈ 1.5%/yr (MTUM−SPY 9.9%/yr since 2013); at T-320's decayed premium its edge is ≈ 0.45%/yr → t = 2 needs about 44 years (80% power: 84); at the pre-publication premium, 10 and 20 years. A paper record validates MECHANICS (does the machine track its own spec through splits, outages, costs) — it cannot evidence PERFORMANCE for any deployed configuration inside a decade. (3) The 2026-11-06 digest lists 9 streams; the deploy-candidate row is absent with no line saying so (its Law 5: "a missing stream is reported as missing, never silently dropped"). (4) It printed −$7,568 per $10K as a record.
- Status: OPEN, propose-first (the digest is the user's surface and its verdict allowlist is a design law). Proposed: the read is the gap in units of the stream's own noise ("inside its normal noise (z 0.4, n days)" unless |z| > 2), one line per stream stating what its record can and cannot evidence and by when, a row for every expected stream, and a refusal to print a stream that `fleet_health` marks corrupt.

### [MEDIUM] The `Contract tests` CI job has FAILED on 100 of its last 100 runs (every run back to at least 2026-07-01; log retention hides the first) — a red job nobody reads, and the T-138 agent-code safety gate step behind it has not executed on CI in that whole span (director, 2026-11-06)
- Engine: CI — `.github/workflows/contract_tests.yml` (installs `requirements.txt`, runs `tests/test_contracts.py` + `tests/test_census.py`, THEN the T-138 safety-gate step)
- First flagged: 2026-11-06 (director, reading the overnight runs on `847ed37`): 3 failed / 41 passed / 1 xfailed; the 2026-10-22 run (`f9c5e9d`) had the same two causes with 2 failed; the third failure is the cutover-step-1 lock merged 2026-11-04 hitting the same missing module.
- Description: two causes, both environmental to the runner and neither a code regression. (1) **`requirements.txt` omits `ta`** — `requirements.lock.txt:83` pins `ta==0.11.0`, the backtest image installs the LOCK (`Dockerfile.backtest:56`) and has it, the local venv has it, but the CI job installs `requirements.txt`, so `engines/engine_d_discovery/feature_engineering.py:6` (`from ta.trend import …`) raises `ModuleNotFoundError` under every test that imports the census builder: `test_layer2d_provenance_fields_are_written_by_BOTH_producers` and `test_the_pre_seam_drip_gap_count_is_PRODUCED_by_both_producers_and_the_admission`. (2) **`test_layer3a_capability_ledger_source_files_exist` needs the governor files** that are gitignored by design (T-131/T-133 `LIVE_MUTABLE_GOVERNOR`), so it fails on every runner and every worktree with an empty `data/governor` (the same expected failure the merge gate sees in scratch worktrees). The cry-wolf rule applies: a job that is always red certifies nothing, and the safety-gate step it shields has silently never run on CI.
- Status: OPEN, owner director; propose-first for (2) because it is a contract test. (1) is a one-line declaration fix — `ta==0.11.0` into `requirements.txt` is NOT a new dependency (already locked, baked and imported), it is the list catching up with the code. (2) needs a declared skip with its reason on a runner without the governor set (a `skip_reason` the job prints, never a silent pass), or the job must provision the set. Until both land, the job's red is NOT evidence about any commit; read `Doc lint` and the image build for CI signal, and run the suite locally as the gate does.

### [MEDIUM → RESOLVED 2026-11-06] The substrate manifest is UNPINNED since 2026-06-18 — `verify` exits 1 (the KNOWN B-7 blocker from RR-7 D3, 2026-09-30; not new): the 5 changed macro files are a legitimate July refresh, the extras are T-256 additions plus a runtime cache; `tr_reconciled/` is baked into the paper image unpinned (B's read, 2026-10-15)
- Engine: referee substrate pin — `scripts/gen_substrate_manifest.py`, `config/substrate_manifest.sha256` (ad03a97, 2026-06-18)
- First flagged: 2026-09-30, RR-7 Deliverable 3 (B): pinned 14,120 / host 14,250 / missing 0 / extra 130 / changed 5 — the B-7 blocker on the backtest image rebuild; re-quoted as a discovery on 2026-10-15 after a context reset (B's own correction); the read-only read of 2026-10-15 settled WHAT changed
- Description (B's read, recomputed with the generator's own `build_manifest()`): pinned 14,120 · host 14,254 · MISSING 0 · EXTRA 134 · CHANGED 5. The 5 CHANGED (VIX, VIX3M, VIX6M, VIX9D, `_meta.json`) were all written 2026-07-02 03:09 by `scripts/fetch_vix_term_structure.py` (the T-256 / T-274 day) as a PURE EXTENSION — every June row present and bit-identical (1,339 common rows, max |Δ| 0.0), history extended back (VIX from 2002) and forward to 2026-06/07, `_meta.json` gained a VVIX key; the June versions fetched read-only from the content-addressed S3 snapshot match the manifest's sha256s, so the snapshot IS the pin. VERDICT: a legitimate refresh — no new HIGH. The EXTRA 134: tr_reconciled 40 and stooq_us_daily 79 (T-256), data/raw/cboe 7, SKEW/VVIX/Shiller, and +4 `*_fundamentals.parquet` written 2026-10-14 by DataManager's runtime fundamentals cache (data_manager.py:167) during the B-1 run. Two facts for the re-pin, not defects: DataManager writes a runtime cache INTO the manifest's scope (the re-pin must exclude that pattern or pin it); the VIX-term series end 2026-06/07, unrefreshed since 07-02 — a staleness fact for their consumers. The paper image bakes `tr_reconciled/*.csv` with no pin covering it. A verify that fails means no canonical run since June has been checked against a true pin.
- Status: OPEN, owner B. The read-only unit is DONE (above). **Ruling corrected 2026-10-15 evening — TWO re-pins, each with its reason, replacing 'one re-pin since June':** RE-PIN #1 NOW, with the honest-N re-bake (B-7; RR-3's cloud `--discover` halt lifts on it when the registry ships) — pins the CURRENT substrate (the drip world), makes `verify` green, decides the runtime-cache pattern (exclude via JUNK rules or pin) and pins the T-256 additions including `tr_reconciled/`; RE-PIN #2 on CUTOVER DAY — the exact-TR substrate. The cutover must not hold the cloud halt hostage, and the cutover's pin cannot be made before its substrate exists. `tr_reconciled/` joins the image re-bake checklist beside the Gate-7 cache and `data/observability`. **VERIFIED BY ARTIFACT 2026-10-22 (the paper-fleet image audit, `docs/Audit/paper_image_audit_2026_10_22.md`): both live paper images bake 39 `tr_reconciled` files beside the June manifest and the PIT membership parquet, NO `.env`, NO equity cache, no state, no build-info file; `Dockerfile.paper`'s "exactly one data file" comment is false. The `tr_reconciled` scope question stays with re-pin #1.**
- Status, 2026-11-05 (director): **RE-PIN #1 LANDED LOCALLY — `verify` exits 0 on main at `1bb6764`** (14,259 files; manifest md5 44d3be53b1f59377abfae9ed66840116; the stamp PASS by writer `repin`). The code half merged at `4bf0ec1` (execution-reviewed; 4,651 / 0): scope += `data/external/base_curve`, the T-219 shares snapshot + its meta, the honest-N gate's two inputs BY NAME; the drift footer counts what it hides; `generate` refuses a foreign manifest without `--stamp-root`; the image COPYs the two honest-N files under `honest_n_pin --verify` (before this `/app/data/observability` was EMPTY and Gate 0 raised `HonestNUnavailableError` on every cloud run — the re-pin alone would not have lifted the halt). The runtime-cache pattern: PINNED (B's 10-15 decision); `tr_reconciled/` pinned (40). Record `docs/Sources/proposal_repin_1_drip_substrate_2026-11-05.md`; D1 artifact `docs/Measurements/2026-11/repin1_d1_shares_snapshot_recompute_diff_2026-11-05.md`. **The gate's artifact is tonight's janitor row: `substrate_verify PASS` by writer `janitor_nightly`** — the row flips this item to RESOLVED; until then it is green by the director's own stamp only. Still owed from this row: the paper image re-bake with the pinned `tr_reconciled/` (the fleet checklist, the user's gate); re-pin #2 on cutover day.
- Resolution, 2026-11-06 (director): **RESOLVED — the gate's artifact landed.** The janitor's row of 2026-11-06 (03:00 CST run) wrote `substrate_verify PASS` by writer `janitor_nightly` at 10:36:30Z on tree_head `847ed37` = origin/main (ls-remote the same morning); `suite PASS`, `relay_gap PASS`. Read honestly: the runner's `git fetch` FAILED (network unreachable at that hour, GitHub and S3 both) and the runner synced to the push-time `origin/main` ref — which origin confirms — so the certification stands; `ledger_backup` and `observability_backup` were DEFERRED by the same outage and carry to tonight. Still owed from this row, unchanged: the paper image re-bake with the pinned `tr_reconciled/` (the user's gate); re-pin #2 on cutover day.
- Recommended next step: read tonight's janitor row (11-06 03:00); publish the prefix + push (in flight 11-05); the submit gate (previous row) verifying against the stamp.
- Anchor: none — the defect is the state of a pin file against the data, not a code line; the witness is `verify`'s exit code

### [MEDIUM] The isolated harness executes from the MAY anchor registry, which the code has outgrown by 9 edges — the backtest image cannot be built until the anchor is re-saved (found 2026-11-05 by the first CI run to reach the registry check)
- Engine: F governance seed state / the measurement harness — `data/governor/_isolated_anchor/edges.yml` (May 12, 209 rows, pinned), `scripts/run_isolated.py` (restores the whole governor set from the anchor ON ENTRY), `Dockerfile.backtest` (the build-time registry check), `scripts/build_backtest_image.sh` (T-133 excludes the live registry from the stage)
- First flagged: 2026-11-05 (director, re-pin #1 D5): the push `2e65544` fired the CI image build; with the new prefix synced and `honest_n_pin --verify` PIN OK in-image, `sync_edge_registry.py --check` read `data/governor/edges.yml (0 rows)` — the live file is not baked by design, so the check certified an absent file. Re-targeted to the anchor's registry (merge pending) — and against the anchor a sync WOULD CHANGE it: 9 code-registered edges absent (calendar_anomaly_v1, cot_positioning_v1, dividend_initiation_drift_v1, leaps_catalyst_v1, momentum_12_1_v1, momentum_6_1_v1, pairs_trading_MA_V_v1, short_term_reversal_v1, spinoff_reversion_v1), 0 field drift, 0 type changes.
- Description: since the edges.yml single-writer unit (merged 2026-11-04; imports never write), every isolated run — local `run_isolated` and every cloud cell — executes from the anchor's 209-row registry; before it, importing the edge modules re-registered the missing edges in-container at import time. Impact on measurements: all NINE are `paused` in the live registry (read 2026-11-05, every entry's status line), so the active set of an isolated run is the same with or without them — no quoted verdict's active set changes; what differs is the registry's row set and the statuses a cycle would start from. The image build fails for the real reason until the anchor is re-saved.
- Status: OPEN, owner director. The fix is the anchor update of record (`run_isolated --save-anchor` → `gen_substrate_manifest.py generate` → commit, the manual's 3-step block) — a CANON change (new arm-0 md5s per window; `run_isolated` N=5 bitwise per window on the new image), scheduled WITH cutover day's re-anchor so the canons change once, not twice. Never loosen the build check.
- Recommended next step: the cutover-day runbook carries the re-anchor as a named step with its N=5 bitwise campaign; until then the CI image build is red by design and no new cloud campaign is submitted.
- Anchor: `Dockerfile.backtest` — the line `RUN python scripts/sync_edge_registry.py --check --registry data/governor/_isolated_anchor/edges.yml`

### [HIGH → RESOLVED 2026-10-22] Engine A's EdgeRegistry is a third edges.yml writer with the wipe shape — live at IMPORT in 29 edge modules (R, 2026-10-14, proven on planted files)
- **Resolution (2026-10-22, the edges.yml single-writer unit, brief v4 user-approved, R: BUILD IT):** imports are PURE (`EdgeRegistry.ensure()` records a registration in memory and never writes; the 30 import-time wrappers stay, six narrow ones now also swallow a refused READ); ONE fail-closed reader and ONE atomic writer with ONE row canonicaliser in `core/edge_registry_io.py` (Engine A, D and F all write through it; the real 218-row registry is a byte-identical null diff, locked against a frozen fixture); the ONE explicit writer `scripts/sync_edge_registry.py` (key-wise params merge, four report classes, `--check`, `--registry`, network dead-ended by construction; `Dockerfile.backtest` runs `--check`); consumers REFUSE — `_load_edges_via_registry` (default mode empty/absent → `EdgeLoadRefusal` naming the sync, never the default-edge fallback; isolation mode a missing id), `_build_production_edges` (unreadable → hard refusal; a readable empty book renders Gate 1 NOT_EVALUATED(empty baseline), the labelled `bootstrap_book` mode seeds on purpose and the census carries it by BOTH producers); Engine F's save RAISES (`RegistryWriteError`, bytes untouched, no history row after a failed save) and `run_backtest` HOLDS it across the summary write (`post_run_failure`, census NON-CANONICAL) then re-raises — the same shape for a failed Discovery cycle (R §4.3). The three never-registered REFUTED edges are ARCHIVED (`Archive/engines/engine_a_alpha/edges_refuted_2026_10/`). 27 locks in `tests/test_edge_registry_single_writer.py` + `tests/test_edge_classes_registered_or_archived.py`; reversion proof `scripts/registry_single_writer_reversion_proof.py`.
- Engine: Engine A (`engines/engine_a_alpha/edge_registry.py`) — with Engine D's `save_candidates` (fixed, `6e20790` with R) and Engine F's `lifecycle_manager._save_registry` / `evolution_controller.save_edges` (non-atomic `open("w")` inside a swallowing except; own unit)
- First flagged: 2026-10-14, `docs/Audit/registry_fail_closed_review_agent_r_2026_10_14.md` §F1 (R's review of D's registry unit)
- Description: `_load` ends `except Exception: self._specs = {}`; `_save` is a non-atomic `write_text` of whatever `_specs` holds; `ensure()` → register → `_save`, and the existing-spec branch saves unconditionally; 29 edge modules call `EdgeRegistry().ensure(...)` at import inside a swallowing try. Proven: `_save()` on a conflict-marker registry → `edges: []`; importing ONE edge module alone rewrote a planted registry to ONE edge (the planted `keep_me_v1` gone); importing the package on an unreadable registry leaves exactly the auto-registered subset with import-time statuses — a healthy-looking registry that has lost every lifecycle decision. MEASURED by R (2026-10-14, on a copy of the real 218-edge registry, the 29 auto-registering modules imported one by one, network dead-ended): one import of an already-registered module → sha256 IDENTICAL, mtime +1 s; all 29 → the file CHANGED, not by churn but by two real mutations — `momentum_factor_v1` lost `params.validation_note` (edge_registry.py:306 `s.params = spec.params or s.params` REPLACES the row's params with the module's defaults: any registry-written params key not in DEFAULT_PARAMS is dropped on the next import — silent data loss), and three rows were APPENDED as status `candidate` because their modules carry edge ids absent from the registry (`betting_against_beta_v1`, `overnight_intraday_v1`, `volatility_risk_premium_v1`); every other row byte-identical, key order identical. The mtime moves on EVERY import regardless of bytes — it records the last import, not the last change. Acceptance tests for the three-writer unit: a healthy registry comes out byte-identical AND mtime-untouched when nothing changed; `ensure()` MERGES params, never replaces. Mechanism (stated, not observed): every edge import rewrites the file non-atomically ~29× per process start — the likeliest origin of a half-written registry, which the next import then "repairs" into a one-edge file. The tier hook is dormant; the import-time path is LIVE in every backtest, test session and dashboard command. `edges.yml` is the SOLE edge-status authority (`[NN-NO-MANUAL-EDGES]`). F3 rides with it: `_build_production_edges` reads the Gate-1 baseline through that swallowing `_load`, so a direct `validate_candidate` caller (foundry / T-193 / falsifiable-spec harnesses) would measure contribution against an EMPTY book without saying so.
- Status: OPEN, propose-first (Engine A + F + D). Ruled 2026-10-14: ONE shared `core/` registry I/O used by all three writers — fail-closed read (refuse on unparseable / empty / conflict markers / wrong shape, bytes untouched), atomic write (serialise, temp sibling, fsync, `os.replace`, mode preserved), `ensure()` writes only on CHANGE; Engine F appends `lifecycle_history.csv` only after a successful save; a failed post-run save writes `post_run_failure` into `performance_summary.json`, marks the run NON-CANONICAL, then raises. Owner: D (brief v3 in D's outbox), R reviews.
- Recommended next step: build after D's registry unit merges; no Discovery promotion cycle until Engine D's fix is on main (constraint in force); every backtest meanwhile rewrites its worktree's `edges.yml` at import — per-worktree copies, so no cross-agent damage, but a crash mid-write truncates that copy.
- Anchor: `engines/engine_a_alpha/edge_registry.py:129` contains `self._specs = {}` — the swallowing load that turns an unreadable registry into an empty one (R F1; D verified the three defect lines on main 2026-10-14)

### [HIGH] Fresh-eyes program audit 2026-09-17 — the "cross-account" wash guard has no cross-account feed; main() god-function; governance surface points at the legacy layer; current-truth surface 52 days stale
- Category: fail-closed drift / god-class / doc-currency (consolidated entry — one pointer, not eight trackers)
- Files: `scripts/run_paper_cloud_day.py:74,304-1460,418-452,493-509,1315`; `paper_trader/cloud_state.py:158`; `paper_trader/order_manager.py:539-546`; `paper_trader/paper_client.py:206-217`; `paper_trader/held_reconcile.py:99-101`; `paper_trader/market_calendar.py:35-40,65`; `paper_trader/intel_pulse.py:120,142,189`; `paper_trader/sleeve_tracker.py:102`; `core/combined_candidate_scorecard.py:327`; `docs/State/CURRENT_STATE.md`; `docs/State/TASK_LEDGER.md`; `cockpit/dashboard_v2/**` (uncommitted)
- First flagged: 2026-09-17 (independent reviewer; four read-only sub-audits)
- Status: not started — findings only; every live-path item is Engine B / paper_trader propose-first
- Detail + ranked list + proposal: `docs/Audit/fresh_eyes_program_audit_2026_09_17.md`
- Headline, verified by hand: `tax_lots.jsonl` is per-account S3 prefix, the only writer runs only when a guard is attached, account-1 runs with `wash_guard=None`, and account-2 never pulls another prefix's lots — so the digest's "⚠ Coupled" banner and the driver comment "reads every account's lots" describe a coupling that has never existed (T-342 channel-liveness class).
- Recommended next step: director/user ruling on (1) feed-or-relabel the wash guard, (2) marketable-limit collar + pre-trade gate in OrderManager, (3) journal checkpoint to S3 after submit/fill; then extract `main()` into an ordered step registry with ONE strategy pipeline and convert the five text-assertion wiring tests to execution tests; commit the dashboard work to a branch; reconcile CURRENT_STATE/TASK_LEDGER.
- **A documentation surface certifying the false claim (B, 2026-10-15; the director's routing):** `engines/engine_b_risk/cross_account_wash_guard.py`'s own docstring describes the guard as "The order-path authority. One instance per fleet (shared ledger across…)", and the sync_docs regeneration (the index-drift unit, `a852060`) now MIRRORS it in `engines/engine_b_risk/index.md`. Per this row's headline, the guard is single-account in practice. The fix is to the DOCSTRING: Engine B, propose-first, at the user's gate with the phase-2 wash-guard work. Never fix the index by hand, because the index must mirror the code, and the nightly `index_drift` check would revert a hand edit as drift. The 2026-09-17 class: a documentation surface that certifies that we said it, not that it is true.
- Re-check 2026-12-16 (T-449): still real, and `main()` is worse: 1,653 lines (`run_paper_cloud_day.py:559-2211`), 1,157 when this row was written. Orders are still market orders only. The wash guard's docstring and the digest banner (`intelligence/analyst/performance_digest.py:189`) still claim a cross-account coupling; the driver's comments (`:696-787`) no longer do. The stale CURRENT_STATE is fixed. Not confirmed either way: the journal checkpoint after submit.

### [HIGH] The HMM is structurally BLIND before 2020-05-08, and says nothing (2026-08-26)
- Engine: E (Regime) — `engines/engine_e_regime/macro_features.py`, `hmm_classifier.py`
- Found during the T-2026-08-26 HMM production repoint, while verifying its consumers.
- **`tlt_ret_20d` is NaN for 82.1% of the feature panel** (everything before 2020-05-08):
  the panel loads `data/processed/TLT_1d.csv`, which **starts 2020-04-09**. Only
  **1,493 / 8,361 rows (17.9%)** carry all 7 features.
- On every other bar `HMMRegimeClassifier.predict_proba_at` hits
  `if not np.all(np.isfinite(vals)): return self._uniform_proba()` and returns a **uniform
  posterior — indistinguishable from genuine maximum uncertainty**. No `degraded` flag is
  set. **The census does not catch it**: `regime_unknown_bars` counts `macro_regime`, not the
  HMM. Textbook `[NN-FAIL-CLOSED]` ("missing required input → abstain/fallback").
- **Impact:** any backtest conditioning on HMM output over a deep window silently gets a
  meaningless uniform posterior on 82% of bars — including the whole of the 2008 GFC and
  COVID (0 complete bars in each). This blocks honest arming of the `hmm_p_crisis`-gated
  shelf entries, which is what the repoint was meant to enable.
- **FIX IS A REPOINT, NOT A REBUILD** — TR-reconciled TLT back to 2005-02-22 already sits in
  `data/processed/tr_reconciled/`. Measured: complete rows **1,493 → 5,041 (60.3%)**, span
  back to **2006-04-04** (= exactly the crisis model's `train_start`), GFC **0 → 378** bars,
  COVID **0 → 62** bars. One-line change.
- Status: **OPEN — proposed, not applied.** It alters Engine E's feature inputs across all
  history (every measurement reading regime output shifts), so it deserves its own review
  rather than a ride-along in a config repoint. Diagnosis + numbers:
  `docs/Sources/prereg_hmm_repoint_2026_08_26.md`. Pinned by
  `tests/test_hmm_repoint_t_2026_08_26.py` (the uniform-posterior test documents CURRENT
  behavior and SHOULD fail when the fail-closed fix lands).
- Second-order: consider making a NaN-driven abstention set `degraded=True` and counting it
  in the census, so this class cannot recur silently on a different feature.
- **ROOT CAUSE FOUND 2026-08-26 (generalizes well beyond the HMM): the deep-history backfill
  of `data/processed/` was PARTIAL, and nothing detects which tickers were left behind.**
  Comparing `data/processed/` against `data/processed_alpaca_backup_2026_05_23` (the
  pre-backfill Alpaca-only snapshot, every file exactly 1,513 rows from 2020-04-09):
  **12 of 730 tickers still match the shallow backup** — i.e. were never backfilled — and
  they are disproportionately the ETFs:
  `DBC, DKNG, EEM, GLD, IEF, IWM, MARA, QQQ, RIOT, TLT, USO, UUP`.
  **Six are load-bearing: `DBC, GLD, IEF, IWM, QQQ, TLT`** — the sleeve and regime assets.
  SPY (1993+) and AAPL (1984+) WERE backfilled, which is why the truncation is invisible in
  casual inspection: the headline tickers look deep.
  **Any consumer reading `data/processed/<T>_1d.csv` for a deep window silently gets a
  2020-04 truncation on those 12.** The HMM's `tlt_ret_20d` blindness above is one instance,
  not the whole defect.
  **Deep, dividend-reconciled versions of all six critical tickers already exist** in
  `data/processed/tr_reconciled/` (GLD/TLT back to 2005-02-22) — so the fix is a REPOINT of
  the consumers, or a completion of the backfill, not a data acquisition.
  Suggested guard: a check that fails when a ticker's span is materially shorter than its
  `tr_reconciled` counterpart, so a partial backfill announces itself.
- Re-check 2026-12-16 (T-449): the cause is fixed (`068afba3`): 5,041 of 8,361 panel bars are complete, from 2006-04-04. "Says nothing" was still real and worse than written: when a feature went dark after good history the classifier returned an OLD bar's answer as today's (planted: asked for 2008-10-15, it gave 2008-05-30's), and a blind answer lowers the advisory `risk_scalar` (0.277 against 0.462 on the same axes), which Engine A multiplies scores by in stressed and crisis regimes. On branch `t449-health-sweep` the output now says `degraded` with a reason and the census counts those bars (lock `tests/test_hmm_input_gap_t449.py`). Counted, not gated: 1,571 of the 6,612 bars from 2000 are degraded, so refusing such runs is a ruling.

### [RESOLVED] `brokers/alpaca_broker.py` reads a non-existent env var name → can never authenticate (dead stub)
- Engine: execution / live_trader (broker layer)
- First flagged: 2026-06-13 (Agent E, during T-160)
- Status: **RESOLVED 2026-06-15 (T-169 PR-4)** — `brokers/alpaca_broker.py`, `live_trader/`, and `storage/state_manager.py` archived to `Archive/pr4_dead_live_stub_t169/`; its only consumer (the never-constructed, fill-fabricating `AlpacaExecutionAdapter` in `mode_controller`) is deprecated (raises). The real order path is `paper_trader/`.
- Description: `brokers/alpaca_broker.py` reads the env var **`ALPACA_API_SECRET`**, a name that does not exist in `.env` (which defines `ALPACA_SECRET_KEY`). So this broker stub could never have authenticated — it is dead on its own terms, independently of also being superseded by the T-160 `paper_trader/` package. Sibling of the silent-mismatch family (config/env key name ≠ the consuming reader's expected name). Doubly-dead: wrong env name AND superseded.
- Resolution path: **PR-4 (hard-gated)** of the paper-trading build archives `brokers/alpaca_broker.py` + the `live_trader/` stub + `storage/state_manager.py` to `Archive/` and moves the deployment boundary. Until then leave it (don't repair a stub slated for archival) — flagged here so nobody mistakes it for a working broker path.
- Cross-ref: `docs/Core/paper_trading_readiness_design_t159.md` §1 (stub-archival decision, user-ratified 2026-06-12); T-160 audit.

### [HIGH] Engine F learned-affinity producer is DEAD on production path (regime_conditional_enabled=false)
- Engine: F
- First flagged: 2026-06-04
- Status: not started
- Description: `RegimePerformanceTracker.get_learned_affinity()` (regime_tracker.py:180) produces the `advisory["learned_edge_affinity"]` key that `engine_a_alpha/signal_processor.py:563` consumes (0.3-1.5x per-category multiplier on edge norms). The ONLY caller in the repo is `backtester/backtest_controller.py:346-348`, gated behind `regime_conditional_enabled`. In `config/governor_settings.json:13` that flag is `false`. So in production the multiplier is never injected, the consumer always sees `{}`, and the whole regime-conditional-weight chain (`_rebuild_regime_weights_from_tracker`, `get_edge_weights(regime_meta=...)` blending) is also disabled (same flag). Capability is shipped + wired end-to-end but switched OFF; NONE of CURRENT_STATE.md/MEMORY.md/index reflect the default-OFF state.
- Charter reference: engine_charters.md §F Design Notes "Learned edge affinity | F computes per-category affinity via `get_learned_affinity(regime_label)` ... Injected into `regime_meta["advisory"]["learned_edge_affinity"]`". Charter presents as active; code default is inert.
- Recommended next step: Document default-OFF in CURRENT_STATE/charters. For Path B this is the existing lever for regime-conditional crisis de-weighting (kills edges whose per-regime Sharpe <= 0 via `get_regime_weight`). Re-verify lift on canonical substrate before flag-flip (CLAUDE.md `[NN-SUBSTRATE-REVERIFY]`).
- Re-check 2026-12-16 (T-449): still real, off by design and documented (`docs/State/capability_ledger.md:109`). The flags disagree: the injector's own `learned_affinity_enabled` is true, while the tracker records only under `regime_conditional_enabled`, which is false. Dormant.

### [HIGH] Engine F factor-α retirement gate (T-043) is inert on every live/backtest lifecycle call
- Engine: F
- First flagged: 2026-06-04
- Status: not started
- Description: `LifecycleConfig.factor_alpha_enabled` defaults `True` (lifecycle_manager.py:224); a full FF5+Mom HAC bootstrap retirement gate exists (factor_alpha_gate.py). But the gate body requires `factors is not None` (lifecycle_manager.py:614), and the production entry `StrategyGovernor.evaluate_lifecycle` (governor.py:607-610) calls `lcm.evaluate(...)` WITHOUT `factors=`. The only caller supplying factors is `scripts/lifecycle_factor_alpha_reeval_t043.py`. So in the autonomous loop the gate is a permanent no-op despite its enable-flag reading True. Flag-vs-path hazard, same family as T-088.
- Charter reference: engine_charters.md §F Invariant 4 ("Edge demotions require statistically significant underperformance"). Not discoverable as inert from any living doc.
- Recommended next step: USER-GATED, not autonomous (re-scoped 2026-06-11 fresh-view review). Wiring `factors=` is mechanically one argument (`load_factor_data(auto_download=False)` fail-soft → `lcm.evaluate(..., factors=factors)`), BUT with prod `lifecycle_enabled=true` + `lifecycle_readonly=false` + `journal=None` on the `update_from_trades` path (governor.py:554), transitions DIRECT-MUTATE edges.yml, and T-043 measured 6 of 7 active edges firing. That would shift arm0 canon mid-T-140-re-baseline and under the held T-118 campaign. Sequence: after T-140 lands and the T-118 wave closes, surface "retire the factor-negative book" as the user decision it is (fresh-view review P1 #3), then wire with journal routing on every call path.
- Re-check 2026-12-16 (T-449): still real. `governor.py:653` calls `lcm.evaluate` without `factors=`, which `lifecycle_manager.py:615` needs. Dormant, user-gated as above.

### [MEDIUM] Yahoo Finance is unusable from ANY cloud/AWS context (policy 429 on first request)
- Engine: data lanes (cross-cutting)
- First flagged: 2026-07-08 (Agent B, T-295 cloud population attempt — measured, not assumed: a Fargate task's FIRST-EVER request got 429'd while Alpaca/Minneapolis egress was healthy)
- Status: open — a standing constraint, not a bug to fix.
- Description: Yahoo throttles AWS IP ranges by policy. Affects anything yfinance-based if ever run in
  Batch/Fargate: `earnings_data`'s `yf.Ticker`, the CEF NAV path (`X<TKR>X`), and T-295-style ZQ pulls.
  Rule: yfinance work runs from residential contexts (the dev Mac) only; cloud jobs must not assume it.
  Dev-box note: aggressive retries reset the per-IP ban — after a ban, wait a genuine quiet window before
  ONE polite run. (T-295's script is proven correct — 10yr ZQ=F pulled pre-ban, corr 0.9989 vs FRED — and
  fail-closed exactly as designed when the fetch came back empty.)

### [MEDIUM] Stooq is now bot-walled — future refreshes of every Stooq-sourced dataset will fail
- Engine: data lanes (cross-cutting)
- First flagged: 2026-07-08 (Agent B, during T-295 recon)
- Status: open — no immediate breakage, but the refresh path is dead.
- Description: the Stooq CSV endpoint now returns a JavaScript proof-of-work challenge instead of data.
  Everything Stooq-sourced ON DISK is unaffected (the T-256 tr_reconciled bundle, the deep-ETF history),
  but any future refresh via `scripts/ingest_stooq_us_daily.py` — or any new lane assuming Stooq as a free
  source — will fail. B's T-295 already substituted Yahoo `ZQ=F` for its ZQ needs (director-approved,
  method validated live: 100−96.3675 = 3.63% = actual EFFR). Next lane that needs a Stooq-class refresh
  should plan a substitute source up front; if the wall persists, mark the Stooq ingest script deprecated
  in the execution manual.

### [MEDIUM] Engine F: `regime_analytics.RegimePerfAnalytics` referenced by charter + index.md but file does not exist
- Engine: F
- First flagged: 2026-06-04
- Status: not started
- Description: engine_charters.md §F Modules and `engines/engine_f_governance/index.md:15`/:99-101 document `regime_analytics.py`, but a whole-repo search (excl. Archive) finds no such file. The auto-generated index block is built by `scripts/sync_docs.py` from real code → file archived/deleted without regenerating, or sync_docs read a stale source. Role overlaps the existing `regime_tracker.RegimePerformanceTracker`.
- Charter reference: engine_charters.md §F Modules table, row `regime_analytics.py`.
- Recommended next step: Run `scripts/sync_docs.py`; confirm consolidation into RegimePerformanceTracker; update charter + index or restore from Archive.

### [MEDIUM 2026-06-22 by engine-auditor] Engine F — behavior-altering governance capabilities are UNTRACKED in `capability_ledger.md` (the buried-capability blind spot, F edition)
- Engine: F
- First flagged: 2026-06-22 (capability-registry audit after the T-204/211/216/217/220-227 + T-212/T-218 merge wave)
- Status: not started
- Description: The `capability_ledger.md` Engine F section (4 rows) tracks only the three OFF/inert/missing items (learned_edge_affinity, factor-α gate, regime-conditional weighting) + RegimePerfAnalytics. It has NO row for the F capabilities that are actually behavior-altering and reachable — the exact blind spot the ledger exists to close. Verified against code 2026-06-22:
  1. **Autonomous lifecycle transitions — ACTIVE in prod, UNTRACKED.** `lifecycle_enabled=true` AND `lifecycle_readonly=false` in `config/governor_settings.json:19,23`; `governor.evaluate_lifecycle` (governor.py:602) → `LifecycleManager.evaluate` (lifecycle_manager.py:352) is reached on the prod backtest post-run path (`orchestration/mode_controller.py:1045`) and the paper/live `update_from_trade_log` path (governor.py:600). It DIRECT-MUTATES `edges.yml` status (active→paused→retired→revive) and `lifecycle_history.csv` — the single most consequential F behavior, and it is ON. Tracked at the system-level in DESIGN_FIDELITY (row "Autonomous discovery + lifecycle + self-learning loop = ACTIVE") but with no capability_ledger row, no flag-state, no wired-to-live-path verification.
  2. **MDD-25% kill-switch / pause gate — UNTRACKED.** Charter §F Design Notes ("Kill-switch: Edges exceeding MDD threshold (-25%) immediately paused") + lifecycle pause gates (lifecycle_manager.py:35 "MDD spike", config `disable_mdd_threshold=-0.25` governor.py:36 and lifecycle pause thresholds). Same `lifecycle_enabled` gate (True) → reachable. No ledger row.
  3. **Allocation evaluation orchestration — ACTIVE, UNTRACKED.** `allocation_evaluation_enabled=true` (config:17); `update_from_trade_log` (governor.py:558-576) constructs `AllocationEvaluator`, evaluates 384 param combos, and writes `data/research/allocation_recommendations.json` every cycle. `auto_apply_allocation=false` (config:18) so it does NOT write portfolio_policy.json, but the recommendations file IS the de-facto producer that Engine C `policy.py:62` falls back to (cross-referenced in the ledger's Engine C `allocation_recommendation` row). The producer side is untracked in F.
  4. **Tier reclassification hook — DORMANT, UNTRACKED.** `tier_reclassification_enabled=false` (config absent → default False, governor.py:78); `governor.evaluate_tiers` (governor.py:665) re-runs FF5+Mom decomp and mutates `tier`/`combination_role` in edges.yml when ON. Reached from mode_controller.py:1056. Default-OFF (correctly noted), but a behavior-altering capability with zero registry presence.
  5. **T-227 runtime dead-gate assert — UNTRACKED (borderline).** `governor._assert_regime_weight_keys_reachable` (governor.py:189) HALTs in measured mode if `_regime_weights` carries a key no `macro_regime` label emits. Defensive/observability, but it CAN abort a measured run → arguably behavior-altering on the measurement path. No-op in prod (gate empty when `regime_conditional_enabled=false`). Not in capability_ledger or DESIGN_FIDELITY.
- Charter reference: engine_charters.md §F Design Notes ("Autonomous reweighing", "Kill-switch", "Allocation evaluation"); Invariants 1 (versioned audit trail) and 7 (fully autonomous). The capability_ledger "How to add a row" rule (line 95) requires a row for every behavior-altering capability — lifecycle/MDD-kill/allocation-eval qualify and are missing.
- Recommended next step: Add capability_ledger.md Engine F rows for (1) autonomous lifecycle transitions [wired: yes, flag: lifecycle_enabled=true, HIGH], (2) MDD-25% kill-switch [wired: yes via lifecycle, HIGH], (3) allocation-evaluation producer [wired: yes, flag: allocation_evaluation_enabled=true; auto-apply OFF, MEDIUM], (4) tier reclassification [wired: yes-when-flagged, flag: tier_reclassification_enabled=false default, LOW]. Decide whether the T-227 measured-mode HALT warrants a row. This is autonomous doc-authority (updating a state doc to reflect what the code does) — no user gate needed for the ledger additions themselves.

### [LOW] The paper fleet's order journals carry NO sizing metadata, so a sizing defect's history cannot be measured after the fact (director, 2026-11-04)
- Category: observability / a journal that records the order but not how it was sized
- Files: `paper_trader/order_manager.py` (`self.journal = JsonlStore(journal_path)` at :238; the record appended at the anchor below) — NOT clock_census.py, which only READS the journal (the row's first anchor pointed at that reader by a grep mistake, corrected the same hour); the three accounts' `data/paper_state/orders.jsonl` in S3 (fields: broker_order_id, client_order_id, event, filled_at, filled_avg_price, filled_qty, history, last_broker_status, qty, reject_reason, side, state, ticker, tif, trade_date)
- First flagged: 2026-11-04, while closing the Engine B zero-budget fail-open (`a52a695`): the question "did the fleet ever emit a forced 1-share order from a zero risk budget?" could not be answered from the journals — they carry no `sizing_mode`, no `forced_min_qty`, no `risk_budget`, no `share_price_basis`; qty-1 orders exist (8 / 144 / 42 of 166 / 312 / 60 on the three accounts) and are indistinguishable from deliberate ones.
- Status: OPEN, propose-first, at the USER's gate (paper_trader/ is a real-money-adjacent path). The proposal: the journal row gains the sizing record the risk engine already produces (sizing_mode, forced_min_qty, risk_budget, share_price_basis, shares_traded vs qty), written at order construction, never computed later; a lock that a journal row for a Path-B order carries the fields; the first artifact is a real journal row on the next fleet firing after deploy. Until then every sizing question about the live record is unmeasurable, which is the silent-wrongness class (`[NN-FIRST-ARTIFACT]`).
- Anchor: `paper_trader/order_manager.py:358` contains `self.journal.append(order.to_journal(event))` — the journal append that records the order without its sizing
- Recommended next step: the user's word, then a surgical per-account redeploy with the first journal row observed.

### [LOW] `RiskEngine.prepare_order` is defined TWICE — a dead placeholder stub precedes the live method (D, 2026-10-22, found by the L4 AST lock; not fixed)
- Category: dead code / Engine B
- Files: `engines/engine_b_risk/risk_engine.py:363` (the stub: `return None # Placeholder for this specific tool call approach`) vs `:673` (the live method)
- First flagged: 2026-10-22
- Status: OPEN, propose-first (Engine B). Harmless at runtime — Python binds the LAST definition — but any AST tool that takes the FIRST `prepare_order` reads the stub (the L4 lock had to select the last). Archive the stub, no behaviour change.

### [LOW 2026-06-22 by engine-auditor] Engine F — `capability_ledger.md` learned_edge_affinity row states the WRONG gate (injector is gated by `learned_affinity_enabled`, not `regime_conditional_enabled`)
- Engine: F
- First flagged: 2026-06-22 (capability-registry audit)
- Status: not started
- Description: `capability_ledger.md` Engine F row 1 says the `learned_edge_affinity` injector is "gated by `regime_conditional_enabled=false`" and wired-to-live-path "no". The NET verdict (inert in prod) is correct, but the stated GATE is imprecise: the injector at `backtester/backtest_controller.py:368` is gated by `learned_affinity_enabled` (default True, `config/governor_settings.json:16` = true) — NOT `regime_conditional_enabled`. The reason it is still inert is one level deeper: `RegimePerformanceTracker.get_learned_affinity` (regime_tracker.py:180) returns `{}` because the tracker is never FED — `record_trade` only fires inside `update_from_trades` when `regime_conditional_enabled=true` (governor.py:421-422, config:13 = false), so `if learned:` (backtest_controller.py:379) is False and nothing is injected. This is the "empty-plumbing trap" from DESIGN_FIDELITY (line 36): the consumer path is ON but fed empty data. The existing health_check HIGH entry describes the empty-`{}` mechanism correctly; only the ledger's one-line gate attribution is wrong.
- Charter reference: engine_charters.md §F Design Notes "Learned edge affinity".
- Recommended next step: Correct the capability_ledger F row 1 Prod-flag-state to "`learned_affinity_enabled=true` (injector ON) but `regime_conditional_enabled=false` starves the producer → tracker empty → `get_learned_affinity` returns `{}` → no injection." Add a "Fed-real-data? = no" note (the DESIGN_FIDELITY-proposed canary column). Autonomous doc-authority.

### [MEDIUM 2026-06-04 by engine-auditor] Engine C — shipped crisis/defensive capabilities are NOT discoverable from living docs (Path-B-relevant doc gap)
- Engine: C
- First flagged: 2026-06-04
- Status: not started
- Description: An Engine-C audit for Path B (crisis-regime robustness) found multiple SHIPPED capabilities that are absent from `docs/State/CURRENT_STATE.md` and only thinly described (or wrong) in `docs/Core/engine_charters.md` + `engines/engine_c_portfolio/index.md`. The most Path-B-relevant:
  1. **Regime-aware vol-target upside ceiling (crisis de-gross)** — `policy.py:334-352` `_apply_vol_target` caps leverage to 1.0× in `market_turmoil`/`cautious_decline`/`stressed`/`crisis` (1.4× transitional, legacy 2.0× benign). This is an Engine-C SIBLING to the already-surfaced Engine B/E `portfolio_vol_target_crisis_multiplier=0.40` path. No living doc mentions Engine C has its own regime-conditional de-gross. Charter (line 256) only says "scale weights to match target_volatility (clamp 0.3-2.0x)" — the asymmetric/regime-aware ceiling is invisible, and the 0.3 downside FLOOR (keeps ≥30% gross in vol spikes — a de-gross LIMITER) is undocumented.
  2. **Advisory exposure-cap enforcement in Engine C** — `policy.py:370-391` `_apply_exposure_cap` consumes Engine E's `suggested_exposure_cap`. This is DOUBLE-CONSUMED: Engine B (`risk_engine.py:736`) also applies the same `suggested_exposure_cap` to `effective_max_gross`. Potential compounding de-gross; the boundary (who owns exposure-cap enforcement, C or B?) is not stated in any doc.
  3. **Reachability nuance the docs hide:** prod `config/portfolio_settings.json` sets `mode: "mean_variance"`, and both overlays above live ONLY in the adaptive-mode branch (after the mean_variance early-return at `policy.py:200`). BUT `data/research/allocation_recommendations.json` recommends `mode:"adaptive"` for EVERY regime, and `_apply_regime_overrides` (`policy.py:86`) applies "mode" as a known-safe override key — so the crisis overlays can be silently activated at allocation time. No doc captures this mean_variance→adaptive flip.
  4. **Multi-sleeve infrastructure already exists** — `sleeves/` ships `MultiSleeveAggregator`, `TrendFollowingSleeve` (CTA momentum + inverse-vol), `MoonshotSleeve` (asymmetric-upside). CURRENT_STATE.md line 36 names "LAYER 2 — trend/managed-futures positive-skew sleeve (the STRUCTURAL skew fix)" as future near-term work WITHOUT noting a TrendFollowingSleeve + aggregator already exist (default-OFF, never wired into `BacktestController`). Path B Layer 2 may be partly pre-built.
- Charter reference: `engine_charters.md` §Engine C C.2 Allocation (lines 249-277) lists "Portfolio-level vol targeting (scale weights to match target_volatility via w@cov@w)" and "Advisory exposure cap enforcement" but omits the regime-conditional ceiling, the double-consumption with B, the mean_variance/adaptive reachability flip, and all sleeve infrastructure.
- Recommended next step: (a) Add the regime-aware vol-target ceiling + downside floor and the C-vs-B exposure-cap double-consumption to CURRENT_STATE.md as a Path-B-relevant existing defensive primitive (it answers "what de-gross does C already do?"). (b) Resolve the exposure-cap ownership boundary B-vs-C in the charter. (c) Document sleeve infra status (built, default-OFF, unwired) before Path-B Layer 2 work re-builds it. (d) Regenerate `index.md` auto-ref via `scripts/sync_docs.py` — it currently lists a non-existent `allocator.py` (`EngineCAllocator`).

### [MEDIUM 2026-06-04 by engine-auditor] Engine D charter + index.md claim "4-Gate Validation" but code runs an 8-gate pipeline (Gates 0,5,6,7,8 undocumented; Gates 1,3 descriptions stale)
- Engine: D
- First flagged: 2026-06-04
- Status: not started
- Description: `docs/Core/engine_charters.md` (Engine D output contract + Invariant #4) and `engines/engine_d_discovery/index.md` (line 10, 18) both describe a 4-gate validation pipeline: "backtest → PBO → WFO → significance." The actual `DiscoveryEngine.validate_candidate` (discovery.py:869-1673) runs **Gate 0 (MBL pre-flight, default ON, mbl_sr_target=1.0)**, Gate 1 (now a *contribution-lift* gate `with−baseline > 0.10`, NOT the documented standalone "Sharpe > 0"), Gate 2 (PBO), Gate 3 (rolling-window consistency on the attribution stream — NOT the documented OOS/IS hyperparameter WFO degradation), Gate 4 (permutation), **Gate 5 (Universe-B production-equivalent transfer)**, **Gate 6 (FF5+Mom factor-alpha, t>2 AND α>2%)**, **Gate 7 (substrate-transfer drift, historical-S&P 500)**, **Gate 8 (DSR multiple-testing correction)**. Gates 7 and 8 are wired LIVE in the production `--discover` path (`orchestration/mode_controller.py:1209-1318`), so they are not dead code. A reader of the living docs would not know the gauntlet enforces factor-adjusted alpha, substrate transfer, or multiple-testing deflation.
- Charter reference: engine_charters.md Engine D Invariant #4: "Every candidate must pass 4-gate validation (backtest → PBO → WFO → significance) before promotion"; output contract comments label only Gates 2/3/4.
- Recommended next step: Update the Engine D charter output contract + Invariant #4 and index.md design-notes to describe the 8-gate (Gate 0-8) pipeline as implemented, including which gates are default-ON vs gated, and correct the Gate 1 (contribution-lift) and Gate 3 (consistency) semantics.

### [MEDIUM 2026-06-04 by engine-auditor] Engine D GA can emit crisis/defensive gene types (macro VIX/yield-curve, regime=bear, short/market_neutral direction) that no living doc surfaces — Path-B relevant
- Engine: D
- First flagged: 2026-06-04
- Status: not started
- Description: `DiscoveryEngine._create_random_gene` (discovery.py:496-538) emits a **macro (10%)** bucket — `vix_level` (thresholds 15/20/25/30, "panic" at >30), `yield_curve` (T10Y2Y inversion-as-stress), `unemployment_delta` — plus a **behavioral (5%)** bucket (`panic_score`, `herding_breadth`) and a **regime (5%)** bucket (`is bear`). The GA also emits `direction: short` (10%) and `market_neutral` (10%) genomes (discovery.py:353-357, genetic_algorithm.py:157-163, 288-289). These resolve to real signal behavior in `engines/engine_a_alpha/edges/composite_edge.py` (macro handler line 181/496-531; regime handler line 160; short/market_neutral sign at line 150). This means Engine D is *already capable* of discovering crisis-aware, VIX-gated, and short/hedge edges — directly relevant to the T-092 Path B crisis-robustness pivot — yet MEMORY records Engine D only as "GA emits only rsi_bounce_v1 mutations" (the pre-T-022 state, now superseded by the foundry/macro vocabulary). No living doc tells a Path-B planner that the edge-discovery vocabulary already spans crisis/defensive primitives.
- Charter reference: engine_charters.md Engine D Design Notes: "GA gene vocabulary spans 7 types (technical, fundamental, regime, calendar, microstructure, intermarket, behavioral)" — omits the macro (FRED VIX/yield-curve/unemployment) and foundry_feature buckets, and does not mention short/market_neutral direction emission.
- Recommended next step: Document the full gene vocabulary (incl. macro + foundry_feature buckets and short/market_neutral directions) in the Engine D charter Design Notes, and flag for the Path-B work that crisis/VIX/short edge discovery is an existing capability lever (not new infrastructure).

### [MEDIUM → ELEVATED 2026-05-12] Worth a broader codebase audit for other dead-letter / unreachable-code patterns (post-T-054 discovery)
- Category: code hygiene / structural plumbing
- Status: needs-verification (triaged 2026-06-11; partially addressed by the T-090/T-102/T-104/T-111 contract-test + wiring sweeps, but no TASK_LEDGER row closes out the codebase-wide dead-letter audit as such)
- The T-054 production-hunt() ticker= wiring bug is the second "registered but unreachable" bug class discovered (after the cockpit metrics-pipeline bug which was schema-mismatch, not unreachable code per se). Per the user 2026-05-12 directive "bones must be PERFECT before LLM," a deliberate dead-letter audit is overdue.
- Candidates to search for:
  - Functions defined but never invoked in production code paths (especially in engines/)
  - Class methods that exist on a class but are only called from tests
  - Config flags that gate code paths nothing else references
  - Feature classes registered in a factory but never instantiated downstream
  - CLI scripts that import functionality not actually exercised by `__main__`
- Recommended dispatch: `code-health` subagent against engines/engine_d_discovery/ + engines/engine_a_alpha/edges/ as Phase 1 (where T-022/T-024 worked and the gap was). Then engines/engine_b_risk/ + engines/engine_c_portfolio/ as Phase 2.
- Director-side analysis of `engines/engine_d_discovery/` already started (separate audit forthcoming).

### [HIGH] Gate 1 (Sharpe-contribution-to-ensemble) wall-time makes Discovery cycles intractable at cap=30
- Category: Engine D performance / Discovery-cycle feasibility
- First flagged: 2026-05-11 by T-2026-05-10-021. Per-candidate wall-time 3,240-6,689 sec (Gate 1 runs full ModeController backtest). Cap=30 candidates → 37+ hr. **Cap=30 is infeasible without Gate 1 caching.**
- Status: needs-verification (triaged 2026-06-11; `gate1_signal_cache.py` shipped on the T-023 lane, but no ledger/audit row confirms cap=30 Discovery-cycle wall-time is now tractable)
- Forward action: cached signal-collector replay (compute active-ensemble signal stream ONCE per (universe, window), then replay candidate contributions layered on top) — B's estimate: 10-50× speedup. Makes cap=30+ Discovery runs tractable in 6-8 hr.
- T-013's vectorization doesn't help here — different code path (Discovery Gate 1 vs Foundry feature loop).
- Re-check 2026-12-16 (T-449): still real for a serial run on the last evidence there is (T-196, 2026-06-18: 3 to 4 hours per 13-year backtest, so the work went to 35 parallel cloud cells). The signal cache exists (`discovery.py:234-241`) and the production cap is 10 (`mode_controller.py:1384`). Nobody has timed it since RR-6a.

### [HIGH → RESOLVED 2026-05-08] Missing-CSV upper-bound caveat — 36 delisted S&P 500 names absent from `data/processed/` (substrate-honest measurements were upper-bounds only)
- Category: data substrate completeness
- First flagged: 2026-05-09 in `universe_aware_verdict_2026_05_09.md` ("0.507 is an upper bound — 26-54 names per year were silently dropped because their CSV files don't exist locally") and the 36-name target list at `missing_csvs_substrate_completion_2026_05_09.md`.
- Status: RESOLVED. `scripts/fetch_missing_delisted.py` ships a 3-source pipeline (Alpaca v2 historical bars → yfinance → Stooq) with provenance tracking. 48/48 = 100% of legitimately-missing 2021-2025 S&P 500 names sourced (all 36 from the original target list, plus 12 edge cases including BF.B/BRK.B share-class variants and AMD). 7 still-"missing" tickers per the membership union (HRS, JEC, JOYG, KORS, LUK, TSO, WLP) are confirmed parser false-positives — pre-2021 ticker renames whose successor symbols (LHX, J, CPRI, JEF, MPC, ELV) are already on disk. Validation: no zero/negative closes, no spurious >50% jumps, no calendar gaps; spot-checks confirm FRC truncates at 2023-04-28, SIVB at 2023-03-09, ATVI at 2023-10-13, TWTR at 2022-10-27, PXD at 2024-05-02 — all match public record. Provenance per ticker in `data/processed/_data_provenance_delisted.json`. Runbook in `docs/Core/execution_manual.md` §"Sourcing delisted / share-class names". Full report at `docs/Measurements/2026-05/missing_csv_closure_2026_05_08.md`.
- Note: the substrate-honest **re-measurement** that quantifies the post-closure Sharpe delta is BLOCKED on the new HIGH item above (zero-trade regression since 2026-05-07 evening). The data side is closed; running the measurement through it is the unblock.

### [HIGH → RESOLVED 2026-05-07] F11 backtest-vs-live divergence — backtests mutated edges.yml mid-run while live can't snapshot/restore
- Category: architectural drift / measurement fidelity
- Files: `engines/engine_f_governance/journal.py` (NEW), `scripts/journal_apply.py` (NEW), `engines/engine_f_governance/lifecycle_manager.py:298`, `engines/engine_f_governance/governor.py:557+620`, `orchestration/mode_controller.py:1007`
- First flagged: 2026-05-06 (R1 audit). Phase 1 shipped 2026-05-07 morning; Phase 2 shipped 2026-05-07 evening.
- Status: RESOLVED.
  - Phase 1: `LifecycleJournal` append-only writer + `journal_apply` CLI + 36 tests + architecture doc.
  - Phase 2: `LifecycleManager.evaluate`, `governor.evaluate_lifecycle`, `governor.evaluate_tiers` all gain `journal: Optional[Any] = None` kwargs. When supplied, decisions append as `make_status_change` / `make_tier_change` entries instead of mutating `edges.yml`. Default `None` preserves legacy bit-for-bit. `mode_controller.run_backtest` gains `apply_journal_at_end: bool = False` kwarg. 8 wire tests verify the journal-mode-doesn't-mutate AND the legacy-mode-does-mutate invariants.
- Backtest-vs-live fidelity: when `apply_journal_at_end=True`, no edges.yml mutation happens during the run, mirroring the future live-trading shape (decisions journal, apply at configured cadence).

### [HIGH → RESOLVED 2026-05-07] WFO geometry was gapless — every Sharpe in the falsification record was measured under no-embargo conditions
- Category: validation geometry / leakage
- Files: `engines/engine_d_discovery/wfo.py:98`
- First flagged: 2026-05-07 (R1 audit-week-of)
- Status: RESOLVED — `run_optimization` now takes `embargo_days: int = 21`
  and gaps test_start from train_end_idx by that many trading days. The
  default ≈1 trading month clears the lookback of every active edge except
  multi-month windows (mom_252d, realized_vol_60d are still partial-leak;
  edge-aware embargo is future work). Setting embargo_days=0 reverts to
  legacy behavior for backwards-compat sanity only. Commit `c449179`.

### [HIGH → RESOLVED 2026-05-07] Discovery Gates 7 (substrate-transfer) and 8 (DSR) were dead code in production
- Category: missing call-site wire
- Files: `orchestration/mode_controller.py::_run_discovery_cycle:1149`
- First flagged: 2026-05-07 (R1 audit-week-of)
- Status: RESOLVED — Gate 7 receives a per-cycle `data_map_substrate_b`
  built once via `universe_resolver` (the *complement* of the static
  universe so Gate 7 measures genuine transfer rather than near-identity
  overlap; falls back to skipped when the membership parquet is missing).
  Gate 8 receives `n_trials_for_dsr = max(1, len(batch))` so every
  candidate competes against the expected-max-of-N null. Commit `b46dd30`.

### [HIGH → RESOLVED 2026-05-07] Symmetric vol-target clamp leveraged into calm regimes (Minsky setup)
- Category: risk geometry
- Files: `engines/engine_c_portfolio/policy.py:321`
- First flagged: 2026-05-07 (R1 audit-week-of)
- Status: RESOLVED — vol-target ceiling is now regime-aware. Adverse
  regimes (`market_turmoil`, `cautious_decline`, `stressed`, `crisis`)
  cap the upside scalar at 1.0 (no leverage). Transitional regime caps
  at 1.4. Benign or unknown regime keeps the legacy 2.0 ceiling. Downside
  floor 0.3 unchanged. When `regime_meta is None`, behavior is identical
  to legacy. 6 unit tests cover all 4 regime classes. Commit `c4fb913`.

### [HIGH → RESOLVED 2026-05-02] Gauntlet geometry-mismatch — gates 1–6 consumed a standalone single-edge equity curve incompatible with ensemble-deployed strategies
- Engine: D (Discovery — `engines/engine_d_discovery/discovery.py::validate_candidate`, gates 1–6) + orchestration (the production-equivalent backtest invocation that didn't exist)
- First flagged: cumulatively across 2026-04-29 → 2026-05-01 — Q3 gauntlet revalidation (`docs/Audit/gauntlet_revalidation_2026_04.md`), Phase 2.10c per-edge attribution (`oos_2025_decomposition_2026_04.md`), discovery diagnostic (`docs/Audit/discovery_diagnostic_2026_05.md`), gates-2-through-6 audit (`docs/Audit/gates_2_to_6_audit_2026_05.md`). Memory: `project_gauntlet_consolidated_fix_2026_05_01.md`.
- **Status: RESOLVED 2026-05-02.** Consolidated architectural fix shipped on `gauntlet-architectural-fix` branch, merged to main as commits `2451076` (gauntlet fix) and `36d9072` (merge). Agent 1's audit `docs/Audit/gauntlet_architectural_fix_2026_05.md` documents the design rationale, threshold calibration, and falsifiable-spec verification. Path A's foundation work landed alongside the Feature Foundry merge `9ea6c17`.
- Description: `validate_candidate` ran a single-edge **standalone** backtest (one edge at full risk-per-trade, no ensemble context) and used its equity curve as the input to all six downstream gates. Two structural problems followed: (a) Gate 1's standalone Sharpe is incommensurable with ensemble-deployed Sharpe — full risk-per-trade per fill crossed the Almgren-Chriss impact knee on `volume_anomaly_v1` and `herding_v1` (Q3 produced 0.32 / -0.26 standalone vs +ensemble contribution; the very edges that contribute positively in production were architecturally falsified by the gate); (b) gates 2–6 inherited the standalone artifact and tested the wrong object (a strawman strategy, not the candidate's actual ensemble effect). All 6 gates were not 6 independent bugs — they were one architectural mismatch between measurement geometry and deployment geometry, which violates the foundation rule "Geometry of measurement matches deployment. No standalone tests for ensemble-deployed strategies." (`docs/Sessions/Other-dev-opinion/05-1-26_1-percent.md`).
- Fix: `validate_candidate` rewritten to run two production-equivalent backtests per candidate via the new `orchestration/run_backtest_pure.py::run_backtest_pure` (pure callable, no governor/CSV/perf-summary side effects, with `PureBacktestCache` so a Discovery cycle of N candidates costs N+1 backtests instead of 2N). Baseline = (active ∪ paused) **minus** the candidate at production weights (active at config weight, paused at `min(config_weight × 0.25, 0.5)` matching `ModeController`'s soft-pause logic). With-candidate = baseline ∪ {candidate at default weight}. Treatment-effect attribution stream = `with_candidate_returns − baseline_returns`. Gate 1 = contribution Sharpe > θ (default 0.10). Gates 2–6 consume the attribution stream rather than the standalone equity curve. Gate 5 (Universe-B) and Gate 6 (FF5) operate on the same attribution-stream geometry. WFO stitching at `wfo.py:112` switched to RETURNS-based concatenation (eliminates phantom −4.76% returns at every window boundary). Robustness module gains `generate_cross_section_bootstrap` (synchronized block-pick preserves cross-sectional correlation) and `bootstrap_returns_stream` for 1-D attribution streams.
- Verification — falsifiable spec (`docs/Audit/falsifiable_spec_results.json`, captured by `scripts/run_falsifiable_spec.py`, 30-ticker × 2024H1):
  - `volume_anomaly_v1`: contribution +0.113 Sharpe → Gate 1 PASS, Gate 2 PASS (76.5% PBO survival), Gate 5 PASS. **The architectural fix correctly admits a real ensemble contributor that the standalone-geometry gate had architecturally falsified.**
  - `herding_v1`: contribution -0.422 Sharpe in 2024H1 → Gate 1 FAIL (window-specific result for a contrarian edge in a strong bull window; consistent with prior per-edge attribution audits, NOT an infrastructure bug — see memory `project_ensemble_alpha_paradox_2026_04_30.md`).
- Tests: 32 new unit tests pass (`tests/test_run_backtest_pure.py`, `tests/test_attribution.py`, `tests/test_validate_candidate_v2.py`, `tests/test_pbo_cross_section.py`, `tests/test_wfo_oos_stitching.py`). 24 existing discovery tests still pass.
- Honest scope: this resolution closes the **measurement-geometry** bug class. It does not retroactively re-validate prior Q3-era findings (which are already closed under their own resolved entries); it does mean future Discovery cycles measure ensemble contribution honestly. The narrow gate-3 (WFO interface) and gate-5 (datetime index) findings further down in this file were partial precursors that the consolidated fix supersedes architecturally even though they were already closed under their own entries.

### [HIGH → RESOLVED 2026-05-01] Backtest non-determinism regression — same config produced ±1.4 Sharpe variance across runs
- Engine: F (lifecycle / governor state mutation) + orchestration (run_oos_validation harness)
- First flagged: 2026-05-01 (Phase 2.10d/Path 1 ship-validation block)
- **Status: RESOLVED 2026-05-01.** Agent A's investigation (branch `determinism-floor-restore`, audit `docs/Audit/determinism_floor_restore_2026_05.md`) bisected the drift source to a single file: **`data/governor/edges.yml`**. End-of-run lifecycle (`evaluate_lifecycle`) and tier reclassification (`evaluate_tiers`) writes mutate active-edge status; subsequent `--reset-governor` runs read the mutated file and produce different Sharpes. The other three mutable governor files (edge_weights.json, regime_edge_performance.json, lifecycle_history.csv) mutate too but their content is write-only audit; restoring just edges.yml from clean closes the entire 0.227 Sharpe gap exactly. New harness `scripts/run_isolated.py` snapshots+restores edges.yml + 3 audit files around each run. **3-run verify under harness: Sharpe 0.984 / 0.984 / 0.984, 1 unique canon md5 across 3 runs (bitwise-identical, matching the 04-23 floor).** Use `python -m scripts.run_isolated --runs N --task q1` for any measurement campaign. See memory `project_determinism_floor_2026_05_01.md`.
- Description: Backtest reproducibility has regressed materially since the 2026-04-23 determinism floor (memory `project_determinism_floor_2026_04_23.md` documented bitwise-identical canon md5s under `scripts/run_deterministic.py`). Recent same-config runs produce wildly different Sharpe:
  - cap=0.25 + ML-off: Phase 2.10d task C = 0.315; round-1 Agent A A0 hours later = 0.562 (Δ +0.247)
  - cap=0.20 + ML-off: round-1 A3 = 0.920; round-2 B3 v2 = 1.102 (Δ +0.182)
  - **cap=0.20 + ML-on: Agent C round-1 (cap=0.25 default + ML) = 1.064; Agent A round-3 A3 = -0.378 (Δ -1.442 — opposite-sign Sharpe under nominally compatible config)**
- The ±1.4 variance band makes every Sharpe number from the project from 2026-04-29 onward unreliable as a deployment input. Including Agent D's Path 2 result (Universe-B 0.916 with floors+ML) — could be real or could be favorable governor-state coincidence.
- Leading hypothesis: the autonomous lifecycle (`engines/engine_f_governance/lifecycle_manager.py`) and governor (`engines/engine_f_governance/governor.py`) mutate `data/governor/edges.yml`, `lifecycle_history.csv`, `regime_edge_performance.json`, and `edge_weights.json` at end-of-run. `--reset-governor` resets weights at start but does not isolate end-of-run mutations or roll back lifecycle state. Cross-worktree governor-COPY isolation (per `MULTI_SESSION_ORCHESTRATION.md`) prevents inter-agent races but does NOT fix intra-agent run-to-run drift.
- Why this is HIGH (not MEDIUM): the project cannot proceed past Path 1 ship without reproducible measurement. Every A/B claim is provisional. The 2026-04-23 fix already exists at `scripts/run_deterministic.py`; presumably either (a) the OOS validation harness `scripts/run_oos_validation.py` doesn't use it, (b) it broke since 04-23, or (c) it doesn't cover the lifecycle state mutations introduced in Phase 2.10d.
- Recommended next step: dispatch a focused agent for non-determinism investigation. Reproduce the variance with a controlled experiment (run same config 3-5× under tight isolation), find the source of drift (likely candidates: lifecycle_history.csv accumulation, regime_edge_performance.json mutation, edge_weights.json saves), implement a determinism harness that fully isolates a run from prior governor state. Re-establish the bitwise-identical canon md5 floor from the 04-23 baseline. Until this resolves, every Sharpe number is ±1.4 noise.
- See: `docs/Audit/path1_ship_validation_2026_05.md` (Agent A's blocked ship + ±1.4 evidence), `docs/Audit/path2_adv_floors_2026_05.md` (Agent D's caveat), memory `project_determinism_floor_2026_04_23.md` (the prior fix).

### [HIGH → RESOLVED 2026-05-01] System alpha is real but architecturally wasted — capital rivalry + noise edges drag the ensemble (updated 2026-04-30, resolved 2026-05-01)
- Engine: A (signal_processor capital allocation) + C (portfolio engine slot management) + F (lifecycle — partial; pause decisions vindicated, soft-pause weight policy in question)
- First flagged: 2026-04-29 (as "no validated alpha"); **revised 2026-04-30** after Phase 2.10c per-edge attribution diagnostics resolved the apparent paradox.
- **Status: RESOLVED 2026-05-01** — Phase 2.10d task B shipped the three structural primitives; round-2 cap recalibration found cap=0.20 as the optimum (Sharpe 1.102 OOS / 1.113 IS, full-pass gate cleared). `fill_share_cap: 0.20` is the production cap value. Path 1 deployment-ship state captures cap=0.20 as the validated baseline.
- **Residual:** the ML-stacking variant of Path 1 (cap=0.20 + ML-on) did NOT reproduce in agentA's path1-deployment-ship validation (Sharpe -0.378 vs the expected 1.1+ from stacking on Agent C's 1.064 ML-on baseline). Same nominal config; different governor state at run start. Tracked as a separate ship blocker — see `docs/Audit/path1_ship_validation_2026_05.md`. Resolution path is non-deterministic-state diagnosis, NOT re-investigating the rivalry pathology (which is structurally fixed).
- See `docs/Audit/capital_allocation_fixes_2026_04.md`, `docs/Audit/cap_recalibration_sweep_2026_04.md`, `docs/Audit/cap_bracket_sweep_2026_04.md`, `docs/State/deployment_boundary.md`.

### [HIGH NEW → RESOLVED 2026-05-01 evening] Same-config Sharpe non-determinism across worktrees — lifecycle_history.csv likely culprit (2026-05-01)
- Engine: F (lifecycle history not snapshotted by sweep harness) + orchestration (anchor restore semantics)
- First flagged: 2026-04-30 in `cap_bracket_sweep_2026_04.md`; **escalated to ship-blocker 2026-05-01** by `path1_ship_validation_2026_05.md`.
- **Status: RESOLVED 2026-05-01 evening.** Agent A's `determinism-floor-restore` branch isolated the actual drift source to a different file: **`data/governor/edges.yml`** (not lifecycle_history.csv as initially hypothesized — that file does mutate but its content is write-only audit). End-of-run lifecycle + tier-reclassification writes to edges.yml; subsequent runs read mutated state. The new `scripts/run_isolated.py` harness snapshots+restores 4 governor files (edges.yml + 3 audit files) around each backtest. **3-run verify produces bitwise-identical canon md5 across runs.** Subsequent re-validation under harness confirmed: cap=0.20 + ML-off = 0.984 Sharpe deterministic on 2025 OOS prod-109; ML-on degrades by ~0.58 (the +0.749 lift was governor-drift coincidence). See memory `project_determinism_floor_2026_05_01.md` and `project_metalearner_drift_falsified_2026_05_01.md`. The `path1-revalidation-under-harness` audit table is the canonical post-harness measurement set.

### [HISTORICAL — superseded by entries above 2026-05-01]
- Status: closed.
- Description: per Phase 2.10c attribution work (audit docs `oos_2025_decomposition_2026_04.md` and `per_edge_per_year_attribution_2026_04.md`), the system *does* have real alpha — but it lives in the ensemble's risk-sizing dampening + edge-timing diversification, not in standalone signals. Specifically:
  - **Stable contributors (positive every year 2021-2025):** `volume_anomaly_v1` (+1.93% to +4.94%/yr), `herding_v1` (+0.55% to +2.43%/yr).
  - **Weak-positive diversifiers:** `gap_fill_v1`, `macro_credit_spread_v1`, and 4 others (~+0.5%/yr each).
  - **Noise / sparse / zero-fill dead weight:** ~9-11 edges contributing nothing or near-zero across 5 years.
  - **Lifecycle-paused edges (vindicated):** `atr_breakout_v1` (-5.78% in 2022 alone), `momentum_edge_v1` (-9.17% in 2022), `low_vol_factor_v1`. All 3 pause decisions were correct in retrospect.
- The Q3 standalone-gauntlet failure of `volume_anomaly_v1` and `herding_v1` was a **measurement-vs-test mismatch**, not a falsification: standalone Gate 1 gives full `risk_per_trade_pct` per fill, which crosses the Almgren-Chriss impact knee. In production, risk-per-trade is split across 17 firing signals → sub-knee fills → cost tax stays small → signal survives. See memory `project_ensemble_alpha_paradox_2026_04_30.md`.
- Three concrete defects identified in Phase 2.10c (Agent A audit doc):
  1. **Capital rivalry — no per-edge participation floor.** Bottom-3 edges in 2025 (`low_vol_factor_v1`, `atr_breakout_v1`, `momentum_edge_v1`) consumed 83% of fill share for -$5,645 of realized losses; top-2 best-PnL edges got 4.3% of fill share. Un-pausing momentum edges flipped `volume_anomaly_v1` per-fill from +$10.12 to -$1.17.
  2. **Soft-pause weight leak — `low_vol_factor_v1` fired 1,613 times in 2025** despite being effectively paused (weight 0.5 × regime_gate `{benign:0.15, stressed:1.0, crisis:1.0}`). It contributed -2.53% in 2025 alone, mostly via the regime_gate amplifying it in `market_turmoil`/`crisis` regimes — exactly when it should NOT trade.
  3. **No regime-aware slot reduction.** April-2025 `market_turmoil` triggered -$3,551 of simultaneous correlated loss across 5 edges in one month (122% of full-year loss). The portfolio engine has no primitive to reduce concurrent slot count in stressed regimes.
- Why this is HIGH (not MEDIUM): the system's headline performance (1.063 in-sample, -0.049 OOS, 0.225 universe-B) is gated entirely on these three structural issues. Pruning + fixing them is the path to unblocking Phase 2.11/2.12/2.5; not fixing them means the gauntlet never runs out of failure modes to surface.
- Recommended next step: **Phase 2.10d** (see ROADMAP). Two parallel diagnostics — (A) attribution-based pruning proposal cutting 9-11 noise edges to ~6-7 actives, (B) capital allocation defect investigation with code-change proposals. Then sequential C: re-run 2025 OOS with pruned + structurally-fixed system.
- Original entry kept below for context, dated 2026-04-29:

### [HIGH] (HISTORICAL — superseded by entry above 2026-04-30) In-sample Sharpe 1.063 was a double artifact — system has no validated alpha under honest costs on a representative universe
- Engine: A (signal_processor / edge stack) + D (discovery / lifecycle decisions made on artifact data)
- First flagged: 2026-04-29 (Phase 2.10b OOS Validation Gate result)
- Status: historical/superseded (Status line corrected 2026-06-11 — was stale "active — blocking" contradicting the entry's own HISTORICAL title; superseded by the 2026-04-30 entry above)
- Description: Phase 2.10b ran the three OOS gates for the realistic-cost in-sample Sharpe 1.063 result. **All three failed by wide margins:**
  - **Q1 (2025 OOS, prod 109 universe):** Sharpe **-0.049** vs criterion > 0.5. SPY 2025 was 0.955 — system trailed every benchmark by **>1.0 Sharpe** in a strong bull year. Run UUID `72ec531d-7a82-4c2a-97c0-ffb2bf6ddb34`. Audit: `docs/Audit/oos_validation_2026_04.md`.
  - **Q2 (universe-B held-out 50, in-sample window):** Sharpe **0.225** vs in-sample 1.063 — a **79% Sharpe collapse** on the same window with held-out tickers. Vol nearly doubled (5.7% → 9.95%), MDD nearly doubled (-10.07% → -18.17%). Run UUID `ee21c681-f8de-4cdb-9adb-a102b4063ca1`.
  - **Q3 (`volume_anomaly_v1` + `herding_v1` standalone gauntlet under realistic costs):** Both failed Gate 1. Sharpe 0.32 and **-0.26** respectively (`herding_v1` standalone is capital-destroying under honest costs) vs benchmark threshold ~0.68. The prior factor-decomp t-stats of +4.36 and +4.49 were a cost-model confound — `validate_candidate` hardcoded slippage at 5bps while the integration backtest used realistic Almgren-Chriss. Audit: `docs/Audit/gauntlet_revalidation_2026_04.md`.
- Diagnosis: the 1.063 in-sample headline is a **double artifact** — favorable universe (curated 109 mega/mid caps) AND favorable window (2021-2024). Universe-B at 0.225 is in the same ZIP code as the prior 0.4 baseline noted in `project_lifecycle_vindicated_universe_expansion_2026_04_25.md`. The "two real alphas" claim is falsified.
- What this kills: Phase 2.11 (per-ticker meta-learner), Phase 2.12 (growth-profile config), Phase 2.5 (Moonshot Sleeve) all blocked until Phase 2.10c diagnostic triage determines whether ANY real alpha exists in the active edge stack.
- Adjacent bug fix shipped on `gauntlet-revalidation` branch: `engines/engine_d_discovery/discovery.py::validate_candidate` previously hardcoded `slippage_bps=5.0`; agent added `exec_params` override so candidates can be validated under the same cost model the integration backtest uses. **This is a real bug fix independent of the edge result and should land on main.**
- Recommended next step: Phase 2.10c — full standalone gauntlet on all 13 active edges + TierClassifier rerun with realistic costs + universe-fit decomposition. Single audit doc per diagnostic. **No new features until results are in.**
- See: `docs/State/ROADMAP.md` Phase 2.10b/2.10c sections, `docs/Archive/forward_plans/forward_plan_2026_04_29.md` "Result" section.

### [HIGH → PARTIALLY RESOLVED 2026-05-09] Sharpe-only fitness limits portfolio profile flexibility — multi-metric measurement + config-driven fitness profile needed
- Engine: A (signal_processor / meta-learner) + D (discovery gates) + F (lifecycle)
- First flagged: 2026-04-28
- Status: PARTIAL — measurement layer upgraded 2026-05-09 (commits `82b904d` + `418828c`): `core/metrics_engine.py` now exports PSR, DSR, Information Ratio, Tail Ratio, Skewness, Excess Kurtosis, Ulcer Index alongside Sharpe / Sortino / Calmar. `scripts/run_multi_year.py` reports surface PSR / IR / Calmar / Sortino / Skew / Kurt / Tail / Ulcer / MDD per year + cross-year aggregates with PSR median as headline. Engine D's gauntlet gained Gate 7 (substrate-transfer) + Gate 8 (DSR — multiple-testing correction) at commit `fcd048d`. **Remaining open:** profile-aware optimization (fitness-profile-conditional metric weighting in Discovery + lifecycle), wiring DSR into the Discovery promotion path beyond gauntlet acceptance, MetaLearner training against profile-conditional objectives (Calmar/PSR for core sleeve, Sortino/tail-ratio for Moonshot Sleeve when activated). Design doc still applies for the profile-aware optimization layer.
- Description: The realistic-cost backtest produced Sharpe 1.063 (vs SPY 0.875) with under HALF the volatility and HALF the drawdown — but only **6.06% CAGR vs SPY 13.94%**. The system's apparent excellence on Sharpe is partly because Sharpe is volatility-normalized: a 5.7%-vol system beats a 16.5%-vol system on Sharpe even when its absolute return is half. **What's optimal for a low-vol/retiree profile (low drawdown, high Sharpe) is NOT optimal for a growth profile (high CAGR even at higher vol).** Currently every gate, fitness function, and lifecycle decision in the codebase uses Sharpe as the dominant metric. This hardcodes one profile preference into infrastructure that should support multiple.
- Architectural fix (three-layer separation, per design doc):
  - **Layer 1 (Existence — alive vs retired):** OBJECTIVE / profile-independent. Lifecycle gates use factor-decomp t-stat, BH-FDR, PBO survival, raw Sharpe vs benchmark. An edge gets retired only for objective reasons (consistently destroying value, no real signal, charter-broken). Profile changes do NOT retire edges.
  - **Layer 2 (Tier — alpha/feature/context):** OBJECTIVE / profile-independent. Machine-classified from factor-decomp t-stats by the planned `TierClassifier` module. Self-updating, not hand-set.
  - **Layer 3 (Allocation — how much capital):** SUBJECTIVE / config-driven. The active `FitnessConfig` profile weights Sharpe + Calmar + Sortino + CAGR + MDD into a single fitness score. Profiles in `config/fitness_profiles.yml`: retiree (`0.6 calmar + 0.3 sortino + 0.1 sharpe`), balanced (`0.5 sharpe + 0.3 calmar + 0.2 cagr`), growth (`0.5 cagr + 0.3 sharpe + 0.2 calmar`).
  - The meta-learner trains against the active profile's fitness target, not raw forward returns.
- Why this is HIGH (not MEDIUM): every downstream optimization in the system is currently anchored to Sharpe. Without this fix, the v2 plan's "build edges, autonomously combine" architecture is implicitly committing to one risk profile forever. Switching to a different profile later would require code edits across discovery, lifecycle, and signal_processor.
- Recommended next step: implement during Session N of the meta-learner build (foundation phase). `MetricsEngine.calculate_all` already returns Calmar (commit fb1ba13 era); just add Sortino and Sortino-coverage tests, then add the `FitnessConfig` config layer. The `TierClassifier` rule and Lifecycle objective gates are already designed in the meta-learner design doc.
- See: `docs/Core/phase1_metalearner_design.md` ("Three-layer architecture" section), `docs/Audit/realistic_cost_backtest_result.md` (the empirical observation that triggered this finding).
- Re-check 2026-12-16 (T-449): still true in the code and dormant: the `FitnessConfig` layer exists (`core/fitness.py`), but only `scripts/train_metalearner.py` reads it. T-203 has since set the goal the profiles were meant to choose, so MEDIUM would describe it better; severity left for the director.

### [MEDIUM → RESOLVED 2026-05-07] validate_candidate uses full data_map extent instead of configured backtest window — Gate 1 takes ~35 min/candidate
- Engine: D
- First flagged: 2026-04-28
- Status: RESOLVED via two-step fix:
  1. **API-side (commit `2451076`, gauntlet architectural rewrite 2026-05-02):** `discovery.py::validate_candidate` accepts `start_date` / `end_date` kwargs. When provided, the gauntlet runs Gate 1 over the specified window instead of the full data_map extent.
  2. **Call-site (this commit, 2026-05-07):** `orchestration/mode_controller.py::_run_discovery_cycle:1169` now computes a 24-month rolling validation window (`end = data_map.index[-1]`, `start = end - 24 months`) and passes it explicitly to `validate_candidate`. Override via `DISCOVERY_VALIDATION_MONTHS` env var for campaigns that need longer history. Gate 3 (WFO) still does proper multi-window OOS via `train_months` / `test_months` params, so a short Gate 1 window is the correct cheap pass/fail filter.
- Description: `discovery.py::validate_candidate` lines 631-632 derive `start_date` and `end_date` from `data_map[first_ticker].index[0]` and `[-1]`. The data_map fed by `mode_controller._run_discovery_cycle` is the full price-history parquet (2020-04 → 2026-04, ~6 years for current cache) including the 1-year warmup window. So Gate 1's "quick backtest" runs 6 years of data on 109 tickers per candidate — observed empirically at ~30-35 min per Gate 1. Combined with Gates 2-5, each candidate takes ~2 hours. With the cycle cap of 10 candidates this is ~20 hours per discovery run, making the autonomous loop impractical.
- Recommended next step: Have validate_candidate accept (or look up) a "validation window" — e.g. last 12-24 months — for Gate 1's quick filter. Gate 3 (WFO) already does proper multi-window OOS via train_months/test_months params, so a short Gate 1 window is fine for the cheap pass/fail filter. Either honor `cfg_bt["start_date"]`/`end_date` from backtest_settings, or expose `validation_start_date`/`validation_end_date` parameters to the mode_controller call site.

### [HIGH → RESOLVED 2026-05-07] RuleBasedEdge requires FeatureEngineer-computed columns that are absent from validation data_map
- Engine: D (with A as the affected receiver — `RuleBasedEdge.check_signal`)
- First flagged: 2026-04-28
- Status: RESOLVED via option (a) per the audit's recommended next-step. `RuleBasedEdge.compute_signals` now runs `FeatureEngineer.compute_all_features()` on each ticker's OHLCV inline, with a `(ticker, last_bar_index)` cache to amortize the ~100ms-per-call cost across the bar (without caching: 250 × 100 × 6-edges = ~minutes of feature recomputation per backtest). 10 new tests in `tests/test_rule_based_edge_features.py` cover trivial-rule firing on OHLCV-only input, short direction, Vol_ZScore-referencing rule (the original failing case), unsatisfied-condition correctness, cache hit + invalidation behavior, empty-DataFrame edge case, unknown-feature fall-through, and compound AND-rules. The fix unblocks the autonomous Discovery loop's TreeScanner promotion path.
- Description: After commit dda474c added `RuleBasedEdge.compute_signals()`, hunter candidates run through Gate 1 — but they still produce Sharpe=0.00 with zero trades. Root cause: `check_signal()` reads `row[feat]` for features like `RSI_14`, `Vol_ZScore`, `Regime_CorrSpike` etc. These columns are only populated by `FeatureEngineer.compute_*` methods during the hunt phase (assembled into `big_data` at `discovery.py::hunt:106`), and are NOT preserved into the validation `data_map` that `validate_candidate` passes to AlphaEngine. The data_map there has only OHLCV columns. `if feat not in row: return None` triggers on every bar, every ticker. Result: hunter Gate 1 Sharpe = 0.00 → fails benchmark threshold → marked failed. The autonomous discovery loop cannot promote any rule discovered by TreeScanner regardless of how good the rule is.
- Files: `engines/engine_a_alpha/edges/rule_based_edge.py::check_signal`, `engines/engine_d_discovery/discovery.py::validate_candidate` (data_map passed to AlphaEngine without feature engineering), `engines/engine_d_discovery/feature_engineering.py` (where features are computed but only for hunt).
- Recommended next step: Either (a) `RuleBasedEdge.compute_signals` calls `FeatureEngineer` on the per-ticker DataFrame at signal-time to add the columns its conditions reference, OR (b) `validate_candidate` runs `FeatureEngineer.compute_basic_features()` over `data_map` before instantiating the AlphaEngine. Option (a) is cleaner — keeps the edge self-sufficient and matches how rsi_bounce/atr_breakout compute their features inline. Add a unit test asserting hunter validation produces non-zero Sharpe given a contrived dataset where the rule trivially matches.

### [HIGH → RESOLVED 2026-04-28] Engine A alpha_engine references deleted `rsi_mean_reversion` module — bare-except masks 6-month-old broken import
- Engine: A
- First flagged: 2026-04-28
- Status: **resolved 2026-04-28** — dead imports removed, default edge swapped to `rsi_bounce`
- Description: `alpha_engine.py:251` listed `"rsi_mean_reversion"` in `default_edges`, and `alpha_engine.py:422` did `importlib.import_module("engines.engine_a_alpha.edges.rsi_mean_reversion")`. Module was deleted 2025-11-12. Both call sites were wrapped in `except Exception` blocks that only printed under `is_info_enabled()` — failure was invisible under standard logging. AlphaEngine ran with one fewer default edge for ~6 months.
- Fix: Replaced both import sites with `rsi_bounce` (the only existing RSI edge); removed orphan `"rsi_mean_reversion": "mean_reversion"` from `signal_processor.EDGE_AFFINITY_MAP`; updated `config/alpha_settings.dev.json` orphan entry; replaced silent `except Exception` with `except ImportError` that raises with diagnostic context. Future default-edge rename will now fail loudly at startup.

### [HIGH → CLOSED 2026-04-28] (misdiagnosed) Engine D WFO `_quick_backtest` keys edges dict by edge_id, but AlphaEngine looks up weights by edge_name — WFO runs all edges at default weight 1.0
- Engine: D (with A as the receiver of the contract drift)
- First flagged: 2026-04-28
- Status: **misdiagnosed — closed 2026-04-28**
- Description: code-health agent claimed `AlphaEngine.edges` is keyed by edge_name (`"momentum_edge"`) in production, but WFO keys by edge_id (`"momentum_edge_v1"`). Verification on 2026-04-28: `mode_controller._load_edges_via_registry` lines 674-679 actually populate `loaded_edges[edge_id] = ...`, and `config/alpha_settings.prod.json::edge_weights` is keyed by edge_id (`"atr_breakout_v1": 2.5`). Both sides of the lookup use edge_id consistently. WFO's `AlphaEngine(edges={spec["edge_id"]: edge})` matches production convention.
- Real (smaller) issue: WFO does not pass `edge_weights` or `regime_gates` to AlphaEngine, so a single-edge WFO test runs at weight=1.0 with regime_gates bypassed. For a solo WFO test this is the **desired** behavior — there is no other edge to compete with for capital, and you typically want to measure the unconditioned edge. If we ever need to WFO-test a regime-gated edge with its gate active, surface it as a separate finding.

### [HIGH → RESOLVED 2026-04-28] Engine D Gate 3 (WFO) is silently disabled — interface mismatch with WalkForwardOptimizer
- Engine: D
- First flagged: 2026-04-28
- Status: **resolved 2026-04-28** — rewired with correct interface
- Description: `discovery.py::validate_candidate` line 736 called `WalkForwardOptimizer()` with no args, but ctor requires `data_map`. Line 750 called `run_optimization(_WFOWrapper(edge), data_map, n_configs=1)` — wrong signature. Bare `except` swallowed everything; Gate 3 trivially passed for every candidate. No candidate was actually WFO-validated since this code was written.
- Fix: Rewrote Gate 3 block to use the correct interface — `WalkForwardOptimizer(data_map=data_map)`, then `run_optimization(candidate_spec, start_date=..., train_months=12, test_months=3)`. Removed the `_WFOWrapper` shim (candidate_spec already has `module`/`class`/`edge_id` keys, doubles as `strategy_spec`). The bare-except now re-raises `TypeError` and `AttributeError` so future interface drift surfaces immediately. Also fixed `wfo.py::run_optimization` deprecated `get_loc(method='nearest')` → `get_indexer(..., method='nearest')` (separate but related bug masked by another bare-except).

### [HIGH → RESOLVED 2026-04-28] Engine D Gate 5 (Universe-B) crashes silently — same datetime-index bug just fixed at Gate 1
- Engine: D
- First flagged: 2026-04-28
- Status: **resolved 2026-04-28** — datetime index added at line 806
- Description: `discovery.py:806` built the universe-B equity curve as `pd.Series([h["equity"] for h in b_history])` with no datetime index. `MetricsEngine.cagr()` then crashed on `.days` of the integer RangeIndex. Bare-except set `universe_b_sharpe = float("nan")` and reported `Gate 5 skipped`. The Gate-5 logic `universe_b_passed = math.isnan(...) or > 0` gave every candidate a free pass.
- Fix: Same pattern as Gate 1 — `pd.Series([h["equity"] for h in b_history], index=pd.to_datetime([h["timestamp"] for h in b_history]))`. Exception logging now includes `type(e).__name__` so future schema drift is identifiable instead of being swallowed as "Gate 5 skipped".

### [HIGH → RESOLVED 2026-04-28] Engine D feature_engineering reads regime keys that don't exist on RegimeDetector output
- Engine: D
- First flagged: 2026-04-28
- Status: **resolved 2026-04-28** — read from structured `*_regime["state"]` keys
- Description: `feature_engineering.py:347-358` did `regime_meta.get("correlation")`, but RegimeDetector's output only has `"correlation"` nested under `correlation_regime["state"]`. `Regime_CorrSpike` was hardcoded 0 for every bar of every TreeScanner hunt.
- Fix: Read all three regime states from the structured form (`trend_regime["state"]`, `volatility_regime["state"]`, `correlation_regime["state"]`) with fallback to the top-level backward-compat keys (`trend`, `volatility`). 6 new tests in `tests/test_discovery_regime_features.py` cover the fix path AND the legacy fallback path.

### [MEDIUM → DECISION KEPT 2026-05-07] Engine D has duplicate, drifting WFO orchestrators (evolution_controller and validate_candidate)
- Engine: D + F (charter boundary issue — `evolution_controller.py` lives in `engine_f_governance/` but does Engine D work)
- First flagged: 2026-04-28
- Status: **DECISION 2026-05-07: kept active.** During Phase A task A1
  the agent verified `evolution_controller.py` is NOT dead — it has 10+
  tests in `tests/test_evolution_controller.py` and is "Critical-path
  autonomy code rewired in Phase γ" per memory
  `project_lifecycle_phase_abg_shipped_2026_04_24.md`. Excluded from the
  A1 archive. The "duplicate orchestrator" framing in this finding was
  audit-side error — the two paths solve different problems. Charter-
  boundary concern remains valid (E-engine work in F's package); revisit
  if Engine F refactor is on the roadmap.
- Description: `engines/engine_f_governance/evolution_controller.py` implements a complete validate-from-registry-with-WFO pipeline (`run_cycle`, `run_wfo_for_candidate`). Until commit 8ee8289 it was the only WFO orchestrator with a correct interface — `discovery.py::validate_candidate` was broken. After 8ee8289, validate_candidate is canonical and works; evolution_controller.py is unused. Its module location violates the charter (Engine D work in F's package).
- Charter reference: engine_charters.md Engine F Forbidden Inputs: "Edge discovery, parameter optimization, or walk-forward testing (that's D's job)."
- Recommended next step: User decision required — moving the file is a charter-boundary change which CLAUDE.md classifies as propose-first. Recommend archiving to `Archive/engine_f_governance/evolution_controller.py` since validate_candidate is now the canonical path. Alternative: keep evolution_controller as a future migration target if you want a more structured WFO orchestrator separate from validate_candidate.

### [MEDIUM → RESOLVED 2026-05-07] Engine D bare `except Exception` blocks routinely mask interface-drift bugs
- Engine: D
- First flagged: 2026-04-28
- Status: RESOLVED via two-step fix:
  1. **discovery.py gates (Phase A task A3, commit `2513676`):** Gates 2/4/5/outer narrowed to re-raise `(TypeError, AttributeError, NameError, AssertionError, ImportError)`. NaN-passes-Gate-5 fail-closed. Gate 6 default-True-on-exception flipped to False. Gate 4 None-threshold-bypass eliminated.
  2. **tree_scanner.py + wfo.py (this commit, 2026-05-07):** All four `except Exception` blocks in tree_scanner.py (lines 178, 233, 249, 257) and the one in wfo.py:51 narrowed using the same pattern. tree_scanner now propagates programmer errors (TypeError/AttributeError/NameError/AssertionError/ImportError) from sklearn fit/score calls; runtime data errors (ValueError on single-class folds, etc.) still caught + logged. wfo.py:51 narrowed to `(ValueError, KeyError, IndexError)` — the legitimate runtime conditions where `start_idx = 0` is a sensible fallback.
- Description: `discovery.py::validate_candidate` contains 6 bare `except Exception as e: print(...)` blocks at lines 680, 727, 758, 769, 812, 871 — one for each gate plus the outer wrapper. Each catches programmer errors (TypeError, AttributeError, missing-method) on equal footing with legitimate runtime issues (data unavailability, file IO). This pattern is what hid all three bugs the user just fixed in commit dda474c, AND it is hiding the two HIGH findings above (Gate 3 and Gate 5). The print messages do not include exception type or traceback, so the user cannot distinguish "Gate 3 had no data this run" from "Gate 3 has been broken for weeks." `tree_scanner.py:178, 233, 257` and `wfo.py:48-53` (also `try: get_loc(method='nearest') except: start_idx = 0`) follow the same pattern — bare except, default value, silent continuation.
- Charter reference: Charter Invariant 5 (Engine D): "D's research is fully reproducible given the same data and random seeds." Silent gate-skip violates reproducibility — outcome depends on whether the masked exception fires.
- Recommended next step: Replace each bare `except Exception` with `except (RuntimeError, KeyError, FileNotFoundError) as e:` (or a similar narrow set), and add a final `except Exception:` at the top level that logs the traceback. Programmer errors should propagate; data errors should fail the gate explicitly with `result["gate_X_passed"] = False` not silently default to a passing value. Also, `wfo.py:49` uses the deprecated `get_loc(method='nearest')` API which has been removed in pandas ≥1.4 — the bare except masks an `InvalidIndexError` and falls back to `start_idx = 0`, meaning every WFO run starts from bar 0 regardless of `start_date`.

### [MEDIUM → RESOLVED 2026-04-28] Engine D wfo.py uses deprecated `get_loc(method='nearest')` API
- Engine: D
- First flagged: 2026-04-28
- Status: **resolved 2026-04-28** — switched to `get_indexer` (commit 8ee8289 item 4)
- Description: `wfo.py:49` calls `full_timeline.get_loc(start_dt, method='nearest')`. The `method` parameter was deprecated in pandas 1.4 and removed in pandas 2.0+. On any recent pandas, this raises `TypeError: get_loc() got an unexpected keyword argument 'method'`. The bare `except: start_idx = 0` at line 52 catches it, so every WFO call starts at bar 0 of the timeline — `start_date` is silently ignored. Combined with the Gate 3 interface mismatch above, the production discovery path never reaches this line, so the bug has been latent. But `evolution_controller.run_wfo_for_candidate` (the working orchestrator) DOES reach it — meaning when that path is exercised, all WFO runs use full-history training despite the caller specifying a recent start date.
- Charter reference: "Walk-forward optimization, OOS/IS degradation ratio" (engine_charters.md, Engine D Modules table). Walk-forward by definition requires honoring the rolling window start.
- Recommended next step: Replace with `full_timeline.get_indexer([start_dt], method='nearest')[0]` (or `np.argmin(np.abs(full_timeline - start_dt))` for clarity). Remove the bare except — if the date is unparseable, the run should fail loudly.

### [LOW 2026-05-23 by code-health] Unused defs / constants sweep — 6 functions + 13 module constants/dataclass fields with zero non-def references
- Category: dead-code / hygiene
- Files: 6 unused functions/methods (verified: zero same-file refs AND zero outside-file refs, string-grep aware):
  - `core/feature_foundry/ablation.py:114` `load_ablation` — superseded by `latest_ablation` / `latest_ablation_for_feature` (the consumed APIs)
  - `engines/data_manager/data_manager.py:752` `async_prefetch` — async helper, no callers; class is otherwise used
  - `engines/data_manager/fundamentals/loader.py:38` `ingest_fmp_ratios` — only `FundamentalLoader()` instantiated in scripts/run_shadow_paper.py; this method never invoked. Path-C docs reference the LOADER (not this method) as the SimFin-rewire target
  - `engines/data_manager/fundamentals/simfin_adapter.py:211` `load_fundamentals` — consumers (`_fundamentals_helpers.py`) use `load_panel` instead
  - `engines/engine_d_discovery/gate1_signal_cache.py:251` `invalidate_on_universe_change` — wrapper for `clear()`, never invoked
  - `engines/engine_d_discovery/gate1_signal_cache.py:254` `invalidate_on_window_change` — wrapper for `clear()`, never invoked
- Files: 13 module-level constants / dataclass fields with zero reads anywhere:
  - `engines/engine_d_discovery/bayesian_optimizer.py:107` `EARNINGS_INDICATORS`
  - `engines/engine_f_governance/lifecycle_manager.py:93-94` `LifecycleConfig.retirement_recent_window`, `retirement_decay_std` (dataclass fields)
  - `engines/engine_f_governance/governor.py:48` `GovernorConfig.max_turnover_per_month` (comment says "informational, not enforced by default")
  - `engines/engine_c_portfolio/sleeves/moonshot_sleeve.py:37` `DEFAULT_MAX_POSITION_WEIGHT`
  - `engines/engine_a_alpha/edges/leaps_catalyst_edge.py:60` `_Catalyst.expected_move_pct`
  - `core/feature_foundry/feature.py:60` `Feature.registered_at` (auto-timestamp dataclass field never serialized — `asdict` only used on AblationResult)
  - `scripts/factor_decomp_substrate_honest.py:82` `ALPHA_ANNUAL_FLOOR`
  - `scripts/reset_base_edges.py:49` `SKIP_STATUSES`
  - `scripts/path_c_synthetic_compounder.py:251-253` `ST_CAP_GAINS_RATE`, `ANNUAL_REBALANCE_MONTH`, `ANNUAL_REBALANCE_DAY_NOMINAL`
  - `tests/test_anchor_no_stale_composites.py:30` `STALE_STATUSES`
- Files: 1 obsolete one-shot script: `scripts/run_substrate_arm1_t035.py` — only ref is in a frozen measurement doc (`docs/Measurements/2026-05/substrate_honest_arm1_cockpit_fixed_2026_05_12.md`); no active code or script references
- First flagged: 2026-05-23
- Status: **PARTIAL 2026-05-23** — T-079 removed 5 functions (`invalidate_on_universe_change`, `invalidate_on_window_change`, `load_fundamentals`, `load_ablation`, `async_prefetch`), 3 dataclass fields (`Feature.registered_at`, `LifecycleConfig.retirement_{recent_window,decay_std}`, `GovernorConfig.max_turnover_per_month`), and archived `scripts/run_substrate_arm1_t035.py` to `Archive/scripts/`. 69 relevant tests pass. **REMAINING:** `ingest_fmp_ratios` (Medium-risk per agent — Path-C SimFin-rewire template, kept), 13 module-level constants in 8 files (deferred to next sweep).
- Recommended next step: a future sweep can pick up the 13 deferred unused constants in atomic per-file commits. Excludes: pytest fixtures (auto-injected by name) and in-file helper functions (used only inside their own script's main). Out of scope per agent instructions: Engine B, Engine E, signal_processor.py.

### [LOW] 21 research scripts hard-code ANOTHER agent's worktree as ROOT (16 agent-d, 5 agent-a) — a worktree path baked into research code is a reproduction hazard once that worktree is retired (B, 2026-10-15, cutover proposal §5.1 scan)
- Category: other (reproduction hazard)
- Files: `scripts/*.py` matching `ROOT = '/Users/jacksonmurphy/Dev/trading_machine-agent-{a,d}'`. agent-d (16): t236, t239, t249, t250, t254, t255, t260, t268, t273, t282, t284, t285, t294, t294b, t297, t298. agent-a (5): t259, t263, t266, t270, t339b (`anon_historical_score_t339b.py`)
- First flagged: 2026-10-15
- Status: OPEN, owner B. Not a wrong number today: both trees' `data/processed` link to the same
  canonical cache, and the scripts' imports resolve through that tree's checkout. But the verdict
  depends on a worktree that is not the repo. Retire or re-point agent-d or agent-a, and these scripts
  either fail or silently read a different checkout's code.
- Recommended next step: re-point each `ROOT` to the script's own repo root
  (`Path(__file__).resolve().parents[1]`), one mechanical commit with a smoke run per script. LOW
  because nothing reproduces these verdicts on a schedule.
- Anchor: `scripts/breadth_tilt_t273.py:7` contains `ROOT = '/Users/jacksonmurphy/Dev/trading_machine-agent-d'`

### [LOW → RESOLVED] `prefetch_fundamentals` promises a 7-day re-fetch of stale fundamentals that never happens — the docstring says what the code does not do (B, 2026-10-15, re-pin #1 brief)
- Category: other (a false docstring on a measurement-input path)
- Files: `engines/data_manager/data_manager.py:169-186` (`prefetch_fundamentals`), `:188-201` (`fetch_historical_fundamentals`); called on every backtest at `orchestration/mode_controller.py:868`
- First flagged: 2026-10-15
- Status: OPEN, owner B. The fix is a later call (director, 2026-10-15): either make the docstring **RESOLVED by the fundamentals miss-refusal unit (a4c6f89, B's 55e1325, R-approved): the docstring now says what the code does; the 7-day refresh is not resurrected (a behaviour change on a pinned input stays a brief with the re-pin cost). Recorded with it, not changed: DataManager.fetch_fundamentals (a bare yfinance call) has zero production callers.**
  true (docs-only), or make the refresh real. Making it real is a BEHAVIOUR change on a pinned
  measurement input and needs a brief: every re-fetch would rewrite a pinned file, turn `verify`
  red, and turn the submit stamp stale.
- Description: the docstring (`:171`) says "Re-fetches if cache is older than max_age_days (default
  7 for quarterly data)". The age check (`:177-180`) does decide to call
  `fetch_historical_fundamentals`, but that function returns the cached parquet whenever one exists
  (`:201`), so nothing is ever re-fetched. Only a cache MISS writes. The artifact agrees: of 589
  `*_fundamentals.parquet` files, 521 were last written in 2026-05 and 64 in 2026-06, and none since
  2026-06-11 except four cache misses on 2026-10-14 (CVNA, KG, SII, S; the B-1 run). A reader who
  trusts the docstring believes the fundamentals are at most a week old; most are about five months
  old.
- Recommended next step: the docs-only fix, unless the owner of the value edges wants fresh
  fundamentals, which needs a brief that names the re-pin cost. The canonical-run miss refusal
  (approved 2026-10-15, B's unit) is separate and unaffected.
- Anchor: `engines/data_manager/data_manager.py:171` contains `Re-fetches if cache is older than max_age_days` — the false promise. It disappears with the docs-only fix; if the refresh is made real instead, close the row by hand.

### [LOW] Engine D save_candidates uses print() instead of structured logger; conflicts with DiscoveryLogger
- Engine: D
- First flagged: 2026-04-28
- Status: not started
- Description: `discovery.py:475, 492, 513` and the gate-result lines at 678, 685, 728, 759, 770, 813, 852, 854 use `print()` for diagnostic output, while the module already has `DiscoveryLogger` (jsonl audit trail) and a module-level `logger = logging.getLogger("DISCOVERY")`. Inconsistent emission means the gate failures we just diagnosed are visible only as stdout in the discovery cycle log file, not in the structured `discovery_log.jsonl` that downstream tools (and the cockpit) consume. The user's diagnosis of the three bugs in commit dda474c required reading the raw stdout — DiscoveryLogger only sees the final pass/fail, not the gate-skip reason.
- Charter reference: Engine D index.md: "JSONL audit logging of all discovery activity" (`discovery_logger.py` purpose).
- Recommended next step: Route gate-result diagnostics through `DiscoveryLogger.log_validation` (extend the schema with `gate_skipped_reason: Optional[str]`), or at minimum through `logger.warning(...)` so it lands in `evolution.log`. Stop printing.

### [HIGH → SUPERSEDED 2026-05-09] System Sharpe 0.4 on 109-ticker universe vs SPY 0.88 in-sample
- Engine: System-level (Alpha + Risk + Portfolio composition)
- First flagged: 2026-04-25
- Status: **superseded 2026-05-09 by the universe-aware verdict above** — the 109-ticker universe was itself a substrate artifact, so this entry's "SPY benchmark gap" framing is no longer the right lens. The universe-aware substrate produces mean Sharpe 0.507 across 2021-2025 with worst year −0.321; SPY benchmarks shift on the broader universe and the head-to-head needs to be recomputed. Earlier 0.855 / 0.161 / 0.264 figures were all conditioned on the static substrate.
- Description: Universe expansion from 39 to 109 tickers exposed that the system underperforms SPY by ~0.5 Sharpe on a broader equity universe. The previously-reported Sharpe 0.979 was a curated-mega-cap-tech artifact. Existing edges don't generalize beyond the original 39 names; lifecycle correctly paused 2 of 14 (`atr_breakout_v1`, `momentum_edge_v1`) but no replacement alpha was queued.
- 2026-04-27 Phase 2.10 full backtest result: **Sharpe 0.855** (run d134e488) — but this was the run that GENERATED the lifecycle pause decisions. `atr_breakout_v1` (weight 2.5) and `momentum_edge_v1` (weight 1.5) were still at full weight during this run and contributed +$2,694 and +$1,569 respectively. Post-pause, subsequent in-sample runs show Sharpe 0.161–0.677 depending on governor learned-affinity state.
- 2026-04-28 in-sample re-run with paused edges at 0.25x soft-pause: **Sharpe 0.161** (run daf4ad4d). Per-edge breakdown shows `momentum_edge_v1` went from +$1,569 to -$888 at reduced weight; `gap_fill_v1` went from +$151 to -$1,080; "Unknown" exit losses went from -$3,681 to -$11,241. Governor learned-affinity state is a significant contributor to variance between runs.
- **2026-04-28 operational baseline established**: `--no-governor` (0.264) and neutral-governor + weight-cap (0.256) both confirm post-lifecycle Sharpe of **~0.26**. SPY 2021-2024 Sharpe is 0.875 — gap is **-0.619**. This is larger than the pre-Phase-2.10 gap (0.875 - 0.403 = 0.472), because the Phase 2.10 macro edges barely fire in-sample (macro_credit_spread: 0 trades, most others 0-3 trades) and some lose (macro_yield_curve: -$784 from 157 trades). The alpha is concentrated in atr_breakout (soft-paused) and volume_anomaly/herding (unchanged from before Phase 2.10).
- Per-edge breakdown of neutral-governor run (e5055f4e): atr_breakout +$7,988 (2188 trades at 0.5 cap), volume_anomaly +$5,176 (77 trades), herding +$2,119 (49 trades). "Unknown" exit losses: -$14,832 (885 exits, likely atr_breakout stops). All Phase 2.10 macro edges either silent or losing.
- **2026-04-28 (session 3) walk-forward year-by-year results** (`walk_forward_phase210.py`): 0/4 years beat SPY. 2021: sys 0.455 vs SPY 2.133 (delta -1.678); 2022: sys -0.844 vs SPY -0.735 (delta -0.109, worse in bear); 2023: sys 1.167 vs SPY 1.896 (delta -0.729); 2024: sys 1.048 vs SPY 1.882 (delta -0.834). Mean delta: **-0.837**. No year-specific anomaly — uniform structural underperformance. 2022 result is particularly damning: system loses MORE than SPY in the bear year (no defensive value). Paused edges (atr_breakout, momentum_edge) dominate portfolio even at soft-pause weight, with active macro/PEAD edges contributing near-zero.
- **2026-04-28 (session 3) attribution bug fixed**: "Unknown" exit losses (-$14,832) were attribution failures from soft-paused edges where `norm*weight < min_edge_contribution=0.05`. Fixed `_prepare_orders` in `backtest_controller.py` to fall back to signal's top-level `edge` field when `edges_triggered` is empty. Also fixed double version suffix bug in `alpha_engine.py::_edge_meta_from_detail`. Loss is real (momentum_edge_v1 at soft-pause weight); fix only corrects governance metrics reporting, not Sharpe.
- **2026-04-28 (session 3) autonomous discovery cycle launched**: `PYTHONHASHSEED=0 PYTHONPATH=. python -m scripts.run_backtest --discover` running. Discovery phase begins after in-sample backtest completes. Expected: hunt + generate candidates + 5-gate validation with BH-FDR. Prior cycle had 132/133 failures — GA fitness was optimizing for in-sample Sharpe which the gauntlet kills. This run uses same GA fitness (ROADMAP plan item 6B — OOS fitness — not yet implemented). Not expecting promotions.
- Remaining gap: **-0.837 mean Sharpe delta vs SPY (year-by-year)**. The edge pool has no alpha that fires reliably at deployment weights across multiple years. Gap is uniform, not year-specific. Closing it requires new alpha sources, not weight tuning. Autonomous discovery cycle is the next mechanism.
- Recommended next step: (1) Wait for discovery cycle results; (2) implement ROADMAP item 6B (GA fitness = 0.5*OOS_Sharpe + 0.3*(1-PBO) + 0.2*(OOS/IS)) so the next cycle optimizes for what the gauntlet rewards; (3) discovery is generating candidates but the fitness function needs to align with the validation gauntlet.
- See: `docs/Sessions/2026-04-27_session.md`, commits dfb0627, f06afb2-b1928c9, aa1cb65, da196b1, 1600e45, 53d5c07, 7db6625, 45abf0e, efbdf8d. Also `scripts/walk_forward_phase210.py`.

### MEDIUM

### [MEDIUM] Leftovers of the 2026-06-19 documentation audit (split out when its HIGH row was closed, T-449)
- Category: doc-drift
- Files: `.agent/rules.md:7,48`; `.aider.conf.yml`; `docs/State/CURRENT_STATE.md:3`; `.claude/hooks/sessionstart_context.sh:31`; `scripts/doc_lint.py:523`
- First flagged: 2026-06-19 (re-checked 2026-12-16)
- Status: not started, propose-first (the documentation system)
- Description: (1) a second instruction system sits at the root, and its charter path does not exist; (2) `CURRENT_STATE.md` is 162 KB and its one "last reconciled" line is 18,317 characters, exempt from the file's own caps; (3) the session-start search `^### \[(HIGH|MEDIUM)\]` misses every finding whose tag carries a date or an arrow; (4) `doc_lint` check 10 reads only `## Active Issues` and tags starting with HIGH, so before this sweep it saw 21 of 26 open HIGH rows: four sat in the scan sections below, one was tagged `[MEDIUM→HIGH]`.
- Recommended next step: widen both searches to any tag that contains HIGH, anywhere in the file; archive `.agent/` and `.aider.conf.yml`; cap the header line.

### [MEDIUM] The AI analyst's ticker news crashed on every cloud run, and only the model was told (T-442, 2026-12-16; found by the director while checking an unmerged cloud branch)
- Engine: paper path and intelligence — `intelligence/analyst/context_builder.py` (`_news_section`).
- Description: `row.get("symbols") or ...` raises on the numpy array a parquet panel returns when an article names two or more companies. The section has read `news_error:ValueError` since the cloud first loaded a news month; 95 of 95 constrained notes complain of it. The run's log never said so. Behind the crash, the cap kept the oldest items on file. The analyst's broad headline tape was not affected.
- Status: FIXED on branch `t442-analyst-news`; not merged, not deployed. Account 3 trades on these notes, so the deploy is the user's.
- LEFT OPEN: Alpaca's news supplier changed from Benzinga to Fiscal.ai (complete on 2026-11-16). No article since names SPY, AGG or GLD, so the repaired section is empty today. Any study of news counts or novelty must treat that date as a break.
- LESSON: the August repair had a pre-stated pass mark for exactly this and nobody read it. A pre-stated check needs a date and an owner.

### [MEDIUM] One fiscal quarter can split into two rows in the SimFin panel, so "four rows back" is not a year and some balance sheets are never read (T-439, 2026-12-16; the lag raised by the T-437 review, the cause found by the census)
- Engine: data manager and Engine A — `engines/data_manager/fundamentals/simfin_adapter.py` (`build_panel`, `compute_factors`), `engines/engine_a_alpha/edges/_fundamentals_helpers.py` (`ttm_sum`).
- Description: `build_panel` joins the three statements on the report date, and SimFin rounds that date differently per statement. 64 quarters (43 companies) split into two rows. `asset_growth` uses `shift(4)`, so those companies' growth is taken over 7 to 11 months: 67 published values wrong, 62 missing, 27 without basis, against 37,215 right. 62 balance sheets have no publish date and no edge can see them (ADBE, COST, DIS in the production book). `ttm_sum` takes the last four PUBLISHED quarters, so a late filing breaks it (54 of 40,449 windows). A twice-a-year filer would double its trailing earnings; none exists in the panel today.
- Reach: four active edges (`accruals_inv_asset_growth_v1`, `accruals_inv_sloan_v1`, `value_earnings_yield_v1`, `value_book_to_market_v1`). It replaces 0.2 % of the asset-growth edge's S&P 500 picks and 0.4 % on the production book.
- Status: PROPOSED, not applied; the user decides. Fix: join on the fiscal quarter, lag and sum by fiscal quarter, refuse any period that is not Q1–Q4, count every blank. It changes a pinned file, so it belongs in the next planned re-pin. `docs/Measurements/2026-12/fundamentals_lag_census_t439_2026_12_16.md`.
- Also seen: 17 rows in 6 companies (AY, JUPW, LAND, SNCE, TELL, TRKA) carry a publish date more than 60 days before their own quarter ended, so a backtest could read them early. None is in the production book.

### [MEDIUM 2026-06-04 by engine-auditor] Engine B defensive-capability surface is doc-buried — living docs omit ≥4 crisis/de-gross paths that Path B needs to find
- Engine: B
- First flagged: 2026-06-04
- Status: not started
- Description: A targeted audit of `engines/engine_b_risk/` for Path-B (crisis-regime robustness) cross-checked the code surface against the living docs (`CURRENT_STATE.md`, `engine_charters.md`, Engine B `index.md`, `high_level_engine_function.md`). Multiple shipped defensive capabilities are NOT discoverable from those docs:
  - **Crisis-floor on `suggested_max_positions`** (`engine_e_regime/advisory.py:228-235`, fields `AdvisoryConfig.crisis_max_positions=5` / `stressed_max_positions=7` at `regime_config.py:105-106`) → consumed ACTIVE by Engine B (`risk_engine.py:729-731`, `risk_advisory_enabled` defaults True, present in prod). This is the de-gross path that motivated the audit and appears in NO living doc.
  - **Regime-conditional vol-target multiplier incl. `portfolio_vol_target_crisis_multiplier=0.40`** (`risk_engine.py:112-116`; `vol_target.py:90-94,251-275`) → GATED-OFF (needs both `portfolio_vol_target_enabled` + `portfolio_vol_target_regime_aware`) AND refuted on 12-yr (T-055h). The shipped CAPABILITY is invisible because MEMORY recorded only the negative VERDICT.
  - **Drawdown-gated kill switch** (`risk_engine.py:83-87,940-979`, thresholds 5/10/15%) → INERT (default OFF). Only mention is one RESOLVED line in `health_check.md:524`; absent from CURRENT_STATE and charter.
  - **`FactorRiskModel`** (`factor_analysis.py`) → ORPHANED: zero importers anywhere in the repo. Charter never mentions a factor-neutrality capability for B.
- Charter reference: engine_charters.md § Engine B Design Notes lists only "Regime-based stop widening — Keep" and the Double-Counting Matrix rows for exposure cap / max positions / risk scalar. The charter does NOT enumerate the drawdown kill switch, the crisis vol-target multiplier, the advisory crisis-positions floor, or factor analysis — so a Path-B planner reading the charter cannot see the de-gross tools already shipped.
- Recommended next step: add a "Defensive / crisis-regime tools (current state + flag)" subsection to the Engine B `index.md` and to `CURRENT_STATE.md`, listing each capability with its file:line, default state (active / inert / gated / refuted-but-present), and the config flag that engages it. Archive `factor_analysis.py` to `Archive/` if it stays unwired, or document the intended consumer.

### [MEDIUM] Variant C HMM wire shipped (OFF-by-default) — flip `feature_set="minimal_c"` + `model_path=hmm_minimal_C_v1.pkl` to engage
- Category: regime / risk-advisory wire-up
- Files: `engines/engine_e_regime/regime_config.py`, `engines/engine_e_regime/regime_detector.py`, `tests/test_hmm_variant_c_wire.py`
- First flagged: 2026-05-08
- Status: SHIPPED. `HMMConfig.feature_set` enum (`legacy` / `minimal_a` / `minimal_b` / `minimal_c`) selects which feature panel `_init_hmm` builds; `minimal_c` matches the trained Variant C model's 7-feature contract (4 long-history FRED + hyg_ig_oas + copper_gold_ratio + xlp_xly_ratio). The downstream advisory→risk_engine wire was already in place (per the inline comment at `advisory.py:200-201`); this commit just makes the right model loadable. 10 tests cover config defaults, model artifact existence, feature-panel logic, end-to-end load, and the confidence-modulates-risk_scalar contract. INERT until user flips `hmm_enabled=True` + selects minimal_c.

### [MEDIUM] Lifecycle gauntlet hasn't fired on V/Q/A edges because the harness wipes its audit trail
- Category: F11 architectural problem manifesting in edge attribution
- Files: `docs/Measurements/2026-05/lifecycle_gauntlet_investigation_2026_05_08.md`
- First flagged: 2026-05-08
- Status: DIAGNOSED, not acted on. The retirement gate WOULD fire on `value_earnings_yield_v1` in 3 of 5 yearly windows (per-year edge Sharpe −3.99 / −3.65 / +2.16 / −1.89 / +0.50). But `lifecycle_history.csv` has zero 2026 entries — the V/Q/A edges shipped 2026-05-06 and every run since has been through `run_isolated`, which snapshots+restores `lifecycle_history.csv`. F11 Phase 2's `apply_journal_at_end=True` path or a real autonomous-cycle run (outside the harness) is needed to actually persist a decision. Per CLAUDE.md not flipping by hand.

### [MEDIUM] Trend on wider universe (722 tickers) is dramatically WORSE than mega-caps — hypothesis refuted
- Category: design verification result
- Files: `docs/Measurements/2026-05/trend_wider_universe_verdict_2026_05_08.md`, `scripts/run_trend_wider_universe.py`
- First flagged: 2026-05-08
- Status: SHIPPED + VERDICT. The mega-cap diagnosis ("trend needs more dispersion") is empirically refuted. Wider-universe trend gives Sortino +0.456 vs mega-cap +1.467 (Δ −1.01); MDD −43.14% vs −23.30% (kill threshold tripped); skewness still negative (−0.133); Sharpe +0.340 vs +1.013. Trend on the long tail has higher idiosyncratic vol that becomes drawdown-amplified, not skew-amplified. The asymmetric-upside property requires structural convexity (LEAPS / event-driven binary catalysts / disciplined stop-losses), not just more universe. Three documented paths forward: reframe as Sharpe vehicle / add stop-losses / drop sleeve.

### [MEDIUM] `value_earnings_yield_v1` is a net-$1,192 drag on the 6-active ensemble (2021-2025)
- Category: per-edge contribution analysis
- Files: `scripts/per_edge_contribution.py`, `docs/Measurements/2026-05/per_edge_contribution_2026_05_08.md`
- First flagged: 2026-05-08 (per-edge attribution)
- Status: FINDING SHIPPED, not yet acted on. Across 2021-2025: `volume_anomaly_v1` carries 93.8% of ensemble PnL (+$3,002); `gap_fill_v1` adds 33.3%; `accruals_inv_sloan_v1` 11.8%; `value_book_to_market_v1` 1.9%. **Two net-drags: `accruals_inv_asset_growth_v1` (−$111, −3.5%) and `value_earnings_yield_v1` (−$1,192, −37.2%).** value_earnings_yield is doubly bad: substantial $-drag AND highly correlated with the value/accrual cluster (+0.507 unconditional, +0.642 adverse) — pure cost, no diversification. Per CLAUDE.md autonomous-improvement rules I am NOT flipping its status manually; the lifecycle gauntlet should catch this on its next run.

### [MEDIUM] Inter-edge correlation roughly DOUBLES under adverse regimes (mean off-diag ρ +0.154 benign → +0.315 adverse)
- Category: regime-conditional diversification
- Files: `Archive/scripts/inter_edge_correlation_regime.py`, `docs/Measurements/2026-05/inter_edge_correlation_regime_2026_05_08.md`
- First flagged: 2026-05-08
- Status: FINDING SHIPPED. 11 of 15 edge pairs become more correlated under stress; 1 pair decorrelates further; 3 flat. Biggest jumpers: gap_fill × volume_anomaly (−0.092 → +0.273, Δ +0.365), value_b2m × value_earnings_yield (+0.337 → +0.642). The 6-active set's effective independent-edge count drops in stress — exactly when diversification would matter most. **Validates the drawdown-gated kill switch design (commit `3acec41`)**: de-grossing in adverse regimes is doing the right thing because effective diversification halves.

### [MEDIUM → RESOLVED 2026-05-08] F11 Phase 2 acceptance gate — 3-rep determinism passes under journal-mode
- Category: F11 verification gate
- Files: `scripts/run_isolated.py` (--journal-mode flag added 2026-05-08)
- First flagged: 2026-05-07 (F11 Phase 2 ship)
- Status: RESOLVED. Verified empirically: in journal-mode, `edges.yml` POST-RUN hash equals anchor hash (`818330dc05e5e58804fa5cace7973640`) — i.e. edges.yml is NOT mutated during the run. Three reps produce 1 unique canon md5 (PASS). Caveat: zero-trade environment; the full no-mutation property holds for non-trivial workloads only by construction (decisions append to journal instead of edges.yml; nothing else mutates the file). Phase 3 (reduce snapshot scope to remove the redundant edges.yml/edge_weights.json files) is now unblocked.

### [MEDIUM] Trend-following Phase 0 sleeve gauntlet → FAIL (positive Sortino, but symmetric tails on S&P mega-caps)
- Category: design verification result
- Files: `engines/engine_c_portfolio/sleeves/trend_following_sleeve.py`, `docs/Measurements/2026-05/trend_phase0_verdict_2026-05-07.md`
- First flagged: 2026-05-07 (Phase 0 verdict run)
- Status: SHIPPED + VERDICT — sleeve scaffolding works; gauntlet bucket is FAIL (2/4 success criteria). Sortino +1.467, Skew −0.153, Tail-ratio 0.997, Upside-capture 1.082, Sharpe +1.013, MDD −23.30%. Bootstrap Sortino 95% CI [0.189, 2.913] with P(>0)=0.98 — the strategy IS positive-Sortino, just not asymmetric upside. **Diagnosis: trend-following on S&P mega-cap universe is beta-amplified; symmetric tail ratio + weakly negative skew is exactly what one expects.** To get the upside-skew property the sleeve gauntlet rewards, trend needs a more dispersion-rich universe (small-caps, futures, alt-asset classes). Not a defect — verdict is honest.

### [MEDIUM] Moonshot Phase 0 sleeve gauntlet → FAIL (kill-triggered) — synthetic-options stand-in confounds the verdict
- Category: design verification result with explicit Phase 0 caveat
- Files: `engines/engine_c_portfolio/sleeves/moonshot_sleeve.py`, `engines/engine_a_alpha/edges/leaps_catalyst_edge.py`, `docs/Measurements/2026-05/moonshot_phase0_verdict_2026-05-07.md`
- First flagged: 2026-05-07
- Status: SHIPPED + VERDICT — sleeve scaffolding works; gauntlet bucket is FAIL kill-triggered (2/4 success, skew −0.028 ≤ kill-floor 0.0). Sortino +1.599, Tail-ratio 0.996, Upside-capture 0.904, Sharpe +1.158, MDD −21.28%. **Phase 0 caveat is load-bearing: leaps_catalyst_edge_v1 uses synthetic Black-Scholes pricing on the underlying close + IV proxy, NOT real OPRA options PnL. The placeholder catalyst stub flags +90d earnings on every name uniformly — so the moonshot sleeve essentially equal-weights the universe. Real OPRA + real catalyst sources (FDA / federal contracts / M&A) are Phase 1 work that fundamentally changes the signal shape.** Treat this verdict as a SLEEVE-PLUMBING signal, not a real strategy verdict.

### [MEDIUM → RESOLVED 2026-05-07] AlphaEngine auto-registered NewsSentimentEdge as the *class*, not an instance — TypeError on every backtest startup since 2026-01-27
- Category: latent integration bug
- Files: `engines/engine_a_alpha/alpha_engine.py:315`
- First flagged: 2026-05-07 (manifested in test_alpha_pipeline TypeError)
- Status: RESOLVED 2026-05-07 — `setdefault("news_sentiment_edge", ns.NewsSentimentEdge)` → `setdefault("news_sentiment_edge", ns.NewsSentimentEdge())`. SignalCollector calls `compute_signals(data_map, now)` as a bound method; passing the class made the call unbound, `data_map` consumed `self`, and `now` was reported missing. Latent for ~4 months. Commit `bb155f5`.

### [MEDIUM → RESOLVED 2026-05-07] No drawdown-aware sizing brake — peak_equity wasn't tracked
- Category: missing risk control
- Files: `engines/engine_c_portfolio/portfolio_engine.py`, `engines/engine_b_risk/risk_engine.py`
- First flagged: 2026-05-07 (R1 audit-week-of)
- Status: RESOLVED — Engine C now tracks `peak_equity` monotonically and emits `current_drawdown_pct` on every snapshot. Engine B reads it under an OFF-by-default `drawdown_kill_switch_enabled` flag with thresholds at 5% (warn), 10% (de-gross via `risk_scaler ×= 0.5`), 15% (block new entries). Default OFF preserves legacy behavior; flipping the flag is the user's call (Engine B charter requires user approval per CLAUDE.md). Commit `3acec41`.

### [MEDIUM → RESOLVED 2026-05-07] Performance summary lacked distributional CIs around point Sharpe
- Category: measurement quality
- Files: `core/metrics_engine.py`, `backtester/backtest_controller.py`
- First flagged: 2026-05-07 (R1 audit-week-of)
- Status: RESOLVED — `MetricsEngine.bootstrap_distribution(returns, metric_fn, ...)` provides moving-block bootstrap (Künsch 1989) with auto block length per Politis-White n^(1/3). Wired into backtest_controller so every new run's `performance_summary.json` carries `bootstrap_distribution: { sharpe: {...}, sortino: {...}, n_returns }` with point estimate, mean/std/median, 95% CI, p>0, n_iterations, block_length. 8 metrics tests + smoke. Commits `ce4cd2c`, `dab74e4`.

### [MEDIUM → RESOLVED 2026-05-07] No queryable index of historical backtests — cross-run forensics required walking 134 directories by hand
- Category: observability
- Files: `core/observability/run_registry.py`, `data/observability/run_registry.sqlite`
- First flagged: 2026-05-07 (forward-plan item)
- Status: RESOLVED — SQLite registry ingests `data/trade_logs/<uuid>/performance_summary.json` + `engine_versions.json` into a single queryable table. CLI: `python -m core.observability.run_registry --rebuild` and `--query "<SQL>"`. Idempotent (UPSERT). Schema covers run_id, snapshot_at, key metrics, per-engine versions, n_trades, source paths. Indices on snapshot_at, sharpe, engine versions. Smoke-tested: 119/134 runs ingested cleanly (15 skipped — unfinished or pre-engine-versions). 8 tests. Commit `b4b9fd3`.

### [MEDIUM] Inter-edge correlation matrix on 6 active edges — no collapsed pairs, two value-family pairs at moderate ρ ≈ 0.51
- Category: ensemble diagnostic
- Files: `scripts/inter_edge_correlation.py`, `docs/Measurements/2026-05/inter_edge_correlation_2026_05_07.md`
- First flagged: 2026-05-07 (R1 audit-week-of)
- Status: SHIPPED 2026-05-07 — daily realized PnL aggregated across 2021-2025 from 5 deterministic-harness multi-year runs (942 trading days). 6/6 active edges show realized PnL. Zero pairs above |ρ|≥0.7 (no collapse). Two moderate pairs (~0.507) involving `value_earnings_yield_v1`: vs `value_book_to_market_v1` and vs `accruals_inv_asset_growth_v1` — expected for value-family factors. The 2 technical edges (gap_fill, volume_anomaly) are well-decorrelated from the 4 fundamentals. Active set is NOT one-strategy-with-extra-trades. Commit `9a79e67`.

### [MEDIUM → RESOLVED 2026-05-07] Engine F duplicate orchestrator `system_governor.py` (653 lines) archived
- Engine: F
- First flagged: 2026-04-28
- Status: RESOLVED 2026-05-07 — file moved to `Archive/engine_f_governance/system_governor.py`
- Description: `engines/engine_f_governance/system_governor.py` defined a 653-line `SystemGovernor` class that orchestrated the same loop as `StrategyGovernor.update_from_trade_log` — read trades, compute edge metrics, update weights, persist to `data/governor/edge_weights.json`, append history. It had its own CLI entry (`python -m engines.engine_f_governance.system_governor --once / --watch`) and its own dataclass-based config. Grep across the entire repo confirmed: every production caller (`mode_controller`, `alpha_engine`, `analytics.edge_feedback`, `scripts.system_validity_check`) imports `StrategyGovernor` from `governor.py`. Nothing imported `SystemGovernor` — only the file's own `__main__` ran it. Lineage check: `governor.py` and `system_governor.py` were both created in commit a651446 on 2026-04-21 (parallel design competition); `governor.py` was picked as canonical and accumulated 5 subsequent commits of lifecycle work, `system_governor.py` was never touched again. Zero tests, zero CLI invocations in `scripts/` or `execution_manual`, zero production importers.
- Files: `Archive/engine_f_governance/system_governor.py` (archived), `engines/engine_f_governance/governor.py` (the canonical one)
- Resolution note: The `--watch` mode + `system_state.json` dashboard cache features in the archived file are NOT implemented in `governor.py` but aren't currently needed. If a future live-deployment workstream needs continuous file watching, mine the archived file rather than re-deriving it.

### [MEDIUM → RESOLVED 2026-05-07] Engine A signal_collector silently returns `{}` when an edge defines a typo'd method — same failure class as the just-fixed `check_signal` vs `compute_signals` bug
- Engine: A
- First flagged: 2026-04-28
- Status: RESOLVED via commits `30251a0` + `a04f215`. `SignalCollector._call_edge` now raises `AttributeError` with a typo-hint message when no recognized signal method is found (was: silent `return {}`). Outer per-edge wrapper + class-instantiation inner block both narrowed-catch `(TypeError, AttributeError, NameError, AssertionError, ImportError)` and re-raise programmer errors (mirrors the gauntlet remediation pattern). 8 new tests in `tests/test_signal_collector_silent_failure.py` lock in the propagate set + the typo-hint behavior. Note: the `xsec_momentum.py` triple-define is a separate concern not addressed by this fix.
- Description: `SignalCollector._call_edge` (signal_collector.py:23-103) tries four method-name dispatches in order: module-level `compute_signals`, module-level `generate_signals`, class instance with `compute_signals`, class instance with `generate_signals`. Each layer is wrapped in `except Exception as inst_err: …` that only emits a print under `is_debug_enabled("COLLECTOR")` (off in production). If an edge author defines `_compute_signals` (private), or `compute_signal` (singular), or any other typo, the collector falls all the way through and returns `{}` — the edge produces zero signals every bar with no warning. This is exactly the symptom of the `check_signal` vs `compute_signals` bug from the user's recent diagnosis: `RuleBasedEdge` only survives because it explicitly wraps `check_signal()` inside a `compute_signals()` method (rule_based_edge.py:72-89). Any edge that ships with the wrong method name today is invisible. Worse, the dispatch order means a class with both `compute_signals` and `generate_signals` will always use `compute_signals` regardless of what the author intended (edges like `xsec_momentum.py` define both, with subtly different return shapes — class.compute_signals returns a `dict[str, float]`; the module-level `compute_signals` at line 181 returns a `list[dict]`, so the dispatcher's choice silently determines the contract).
- Files: `engines/engine_a_alpha/signal_collector.py:23-103`, `engines/engine_a_alpha/edges/xsec_momentum.py:31, 139, 181` (triple-defined `compute_signals` — module-level convenience function shadows the class method).
- Recommended next step: At AlphaEngine startup, validate every registered edge has exactly one of `compute_signals` or `generate_signals` callable, and log a `WARNING` for any edge that has neither. Make the bare-excepts in `_call_edge` re-raise `AttributeError` and `TypeError` so a typo manifests as a startup failure, not a silent zero-signal day. Separately, resolve the `xsec_momentum.py` triple-define: either delete the module-level `compute_signals` (lines 173-187) or document why it exists.

### [MEDIUM → RESOLVED 2026-05-07] Charter inversion: Engine A signal_processor imports EDGE_CATEGORY_MAP from Engine F's regime_tracker
- Engine: A (with import dependency on F)
- First flagged: 2026-04-28
- Status: resolved (Status line corrected 2026-06-11 — was stale "not started" contradicting the RESOLVED title; code-verified: `engines/engine_a_alpha/edge_taxonomy.py` exists and `signal_processor.py:28` imports from it)
- Description: `engines/engine_a_alpha/signal_processor.py:27` does `from engines.engine_f_governance.regime_tracker import EDGE_CATEGORY_MAP`. EDGE_CATEGORY_MAP is a taxonomy mapping edge name patterns to category labels (`"momentum"`, `"mean_reversion"`, etc.) used by SignalProcessor for the learned-affinity multiplier. Per `engine_charters.md`, Engine A produces signals; Engine F governs lifecycle. A should not depend on F's internal data structures at module-import time — that creates a cycle of intent: SignalProcessor's behaviour now depends on whether F has loaded its tracker module, which means refactoring F's tracker can break A's signal aggregation. The proper layering is for the taxonomy to live in `engines/engine_a_alpha/` (where the edges live) or in `core/` as a shared resource, with F consuming it. Today it lives in F because F was the first to need it for affinity tracking, and A grew an after-the-fact dependency. This is a smaller version of the same charter-inversion that flagged `evolution_controller.py` in F (existing finding above): a piece of the system is in the wrong package, and the dependency direction is reversed from what the charter intends.
- Charter reference: engine_charters.md Engine A: "Generates buy/sell signals." Engine F: "Lifecycle, governance, weight learning." Authority Boundaries imply A precedes F in the data flow — A should not import F.
- Files: `engines/engine_a_alpha/signal_processor.py:27`, `engines/engine_f_governance/regime_tracker.py` (where EDGE_CATEGORY_MAP is defined)
- Recommended next step: Move `EDGE_CATEGORY_MAP` to `engines/engine_a_alpha/edge_taxonomy.py` (new small module), import it from there in both `signal_processor.py` and `regime_tracker.py`. Same content, correct dependency direction. While there, check whether `EDGE_CATEGORY_MAP` is the right shape — it currently has the orphan `"rsi_mean_reversion"` entry referenced in the HIGH finding above.

### [MEDIUM → RESOLVED 2026-04-28] Soft-paused edges with high alpha_settings weights still dominate signal ensemble
- Engine: A (AlphaEngine / SignalProcessor) + F (lifecycle soft-pause design)
- First flagged: 2026-04-28
- Status: **resolved 2026-04-28** — `PAUSED_MAX_WEIGHT = 0.5` cap added (commit 93411be)
- Description: The soft-pause 0.25x multiplier is applied to the edge's pre-pause alpha_settings weight. `atr_breakout_v1` at weight 2.5 → 0.625 after soft-pause, still above most active edges at 0.5-1.0. Caused atr_breakout to generate 2371 trades in the 2026-04-28 in-sample run (vs 51 for volume_anomaly at weight 1.0) and drive "Unknown" exit losses to -$11K. Fix: added `PAUSED_MAX_WEIGHT = 0.5` cap in `mode_controller.py` after the multiplier — paused edges can now be at most `min(weight × 0.25, 0.5)`. For atr_breakout: min(0.625, 0.5) = 0.5, below active edges at 1.0. Does not affect edges whose pre-pause weight was ≤ 2.0 (they stay below 0.5 after multiplier).

### [MEDIUM → RESOLVED 2026-04-28] Governor learned-affinity from OOS runs contaminates subsequent in-sample backtests
- Engine: F (Governor — `data/governor/edge_weights.json` persistence)
- First flagged: 2026-04-28
- Status: **resolved 2026-04-28** — `--reset-governor` flag shipped
- Description: `edge_weights.json` (the governor's learned SR-based affinity per edge) persists across runs. When OOS backtests run first (especially on adversarial windows like 2025 data), the governor downgrades edge weights that underperform in OOS. Loading those downgraded weights into a subsequent in-sample run injects forward-looking signal: the governor "knows" which edges struggled in 2025 and suppresses them in the 2021-2024 window where they were profitable. Observed 2026-04-28: governor-enabled in-sample run got Sharpe 0.161 vs 0.264 with `--no-governor` — the difference is -0.103 Sharpe from stale/wrong affinity. Resetting to neutral (all weights = 1.0) before in-sample runs restores correct behavior.
- Fix: `StrategyGovernor.reset_weights()` clears `_weights` and `_regime_weights` to empty (→ all edges default to 1.0 in `get_edge_weights()`). Does NOT write to disk — persisted production state is unchanged. Exposed as `--reset-governor` flag in `scripts/run_backtest.py` and `reset_governor=True` parameter in `run_backtest_logic()`. 4 tests in `tests/test_governor_reset.py` cover: clears in-memory weights, does not touch disk, clears regime weights, idempotent. Use: `PYTHONHASHSEED=0 python -m scripts.run_backtest --reset-governor` for clean in-sample measurement.

### [MEDIUM → PARTIALLY RESOLVED 2026-04-28] Soft-paused edges at 0.25x are primary driver of 2025 OOS underperformance
- Engine: F (Governance — lifecycle soft-pause weight policy)
- First flagged: 2026-04-28
- Status: **partially resolved 2026-04-28** — paused→retired path added (commit 1dca4a5)
- Description: 2025 OOS backtest (2025-01-01 → 2026-04-17) shows Sharpe 0.173 vs SPY 0.975. Root cause: `atr_breakout_v1` and `momentum_edge_v1` are soft-paused at 0.25x weight, but still generate 3082 + 1642 = 4724 fills and lose -$3,357 + -$1,208 = -$4,565 combined. The positive Phase 2.10 edges generate only +$3,556 total. The paused edges had no lifecycle exit path — they could only revive or stay paused forever.
- 2026-04-28 partial fix: `LifecycleManager` now has a `paused → retired` transition gate. After `paused_retirement_min_days` (default 90 days), if an edge remains benchmark-negative and is not currently reviving, it gets retired rather than accumulating 0.25x losses indefinitely. 4 new tests, 19/19 lifecycle tests pass.
- Remaining gap: The 2025 OOS backtest result won't change until the in-sample run fires the retirement (next run with lifecycle=True against 2021-2024 data). After that run, both edges will retire at the 2024-12-31 evaluation point and won't be loaded in the 2025 OOS at all.

### [MEDIUM] Earnings backend swapped Finnhub → yfinance — PEAD now has training data
- Engine: A (data_manager — `engines/data_manager/earnings_data.py`)
- First flagged: 2026-04-25
- Status: resolved-but-noted — swap done, cache re-bootstrapped
- Description: Finnhub's free tier was confirmed (2026-04-25) to return 0 historical earnings — per-symbol queries return empty regardless of window, and the unfiltered calendar exposes only the last ~30 days. With Finnhub as the backend, `pead_edge.py` had no historical training data and was functionally inert. Swapped backend to yfinance which exposes ~25 quarters per ticker with `EPS Estimate`, `Reported EPS`, and computed surprise %. Re-bootstrapped on 115-ticker universe → 109 with events, 6 empty (ETFs / BRK.B), 0 failed, 2698 total events. PEAD edge confirmed live (NVDA 2024-02-21 +13% surprise → signal 0.127 day +1, decays linearly to 0 at day 90). `FINNHUB_API_KEY` retained in `.env` for possible real-time use during paper trading; no longer consumed by `EarningsDataManager`. Old Finnhub cache archived at `data/Archive_earnings_finnhub_2026_04_25/`.
- Recommended next step: monitor — yfinance scraping has known reliability issues; if it degrades, the manager already falls back to cache so backtests stay reproducible. No further action unless cache rebuilds start failing.
- See: `memory/project_finnhub_free_tier_no_historical_2026_04_25.md`, `tests/test_earnings_data.py`.

### [MEDIUM → RESOLVED 2026-04-27] signal_processor lacks conditional-weight composition for regime-conditional edges
- Engine: A (signal_processor)
- First flagged: 2026-04-25
- Status: **resolved 2026-04-27** — regime_gate primitive shipped (commit aa1cb65)
- Description: Resolved. `SignalProcessor` now accepts `regime_gates: Dict[str, Dict[str, float]]` in its constructor. Per-edge gate maps Engine E `regime_summary` labels ("benign", "stressed", "crisis") to weight multipliers [0,1]. Gate multiplies `w` in the weighted-mean aggregation; missing labels default to 1.0; `regime_meta=None` defaults to "benign". `low_vol_factor_v1` re-enabled at weight 0.5 with gate `{benign:0.15, stressed:1.0, crisis:1.0}`. 8 new tests in `tests/test_signal_processor_regime_gate.py` covering all edge cases.
- See: commit aa1cb65, `tests/test_signal_processor_regime_gate.py`, `data/governor/edges.yml` (low_vol_factor_v1 entry).

### LOW

### [LOW → RESOLVED 2026-04-28] Lifecycle must not modify edge statuses during OOS backtesting
- Engine: F (Governance) + backtesting methodology
- First flagged: 2026-04-28
- Status: **resolved 2026-04-28** — `lifecycle_readonly` mode shipped
- Description: Running lifecycle on the same OOS window multiple times caused a cascade: each run retired more edges that underperformed in that window, making the result non-reproducible. Fixed by adding `LifecycleConfig.readonly: bool = False`. When `True`, all gate evaluations run and events are returned, but `_save_registry()` and `_append_history()` are skipped — the same OOS window always produces the same result regardless of how many times it's run.
- Wire-up: `GovernorConfig.lifecycle_readonly: bool = False` added; `governor_settings.json` carries the key. Set `lifecycle_readonly: true` in governor_settings to enter OOS measurement mode. 2 new tests in `tests/test_lifecycle_manager.py` (21/21 pass): `test_readonly_mode_does_not_write_registry`, `test_readonly_mode_does_not_append_history`.

---

## Resolved (last 90 days)

### [HIGH → RESOLVED 2026-12-16] PRIVACY — the owner's contact address was sent in the User-Agent to every host the alt-data and positioning archivers call, from the laptop daily AND from all three cloud paper accounts every weekday; the cloud copy is still live until a redeploy (director, 2026-11-17; found by the T-403 worker)
- Engine: data layer / paper fleet — `scripts/archive_altdata_t136.py`, `scripts/archive_positioning_t136.py`. These are imported by `paper_trader/altdata_archive.py`, which `scripts/run_paper_cloud_day.py:1653` runs in every account's daily job (step 7). Also two one-off builders: `scripts/build_multidecade_substrate_t306.py` and `scripts/build_membership_panel_t136.py`.
- Description: the 2026-11-11 ruling approves the address for SEC EDGAR hosts ONLY. The archivers instead used one contact UA for every request.
  - `archive_altdata_t136.py` sent it to Polymarket, Kalshi, FRED, the Wayback Machine, USASpending, policyuncertainty.com and matteoiacoviello.com.
  - `archive_positioning_t136.py` sent it to FINRA and NAAIM.
  - The two one-offs sent it to FRED, Dartmouth and LBMA, and to GitHub raw and Wikipedia.
  - It ran from the local launchd job (`com.archondex.altdata-archive`, 17:30 CST daily) since the scripts were written (T-136, 2026-06-10), and from the cloud paper runs since the alt-data pulse joined them (T-290).
  - A read-only audit of the other nine files holding the address found SEC-only use. One of them, `intelligence/event_call/eightk_body.py`, is reachable from account 1's cloud path but dormant.
- Status: **code FIXED on main `3391da7`.** The archivers route by host (`SEC_UA` only for sec.gov / *.sec.gov, a generic name elsewhere), and the one-offs carry no address. 16 locks in `tests/test_archive_altdata_ua_privacy.py` drive every pull with the network stubbed and inspect every request's UA, with positive controls. **The local job is fixed from its next run (2026-11-18 17:30). The CLOUD leak continues until the paper image is rebuilt from main and redeployed — the user's word** (the deployed `paper-sha-716ca04` predates the fix). **UPDATE 2026-11-18: REDEPLOYED on the user's word** — all three accounts run `paper-sha-38d4917` (cloud-day :40, offense-sso :22, ai-trader :10; image-only diff; No drift); the fixed scripts were verified inside the image. First artifact owed 2026-11-19 after the 09:45–09:55 ET runs (T-404). Also: `docs/Audit/trend_sleeve_paper_validation_proposal_t238_2026_06_26.md` holds the address in committed text, and removing it from history would need a rewrite, which the rules forbid. **RESOLVED 2026-11-19 for the live paths:** all three cloud jobs ran on the fixed image (`paper-sha-38d4917`, jobdefs :40 / :22 / :10), and the local job ran main's fixed code on 11-18 (T-404). The committed-text copy above stays open by rule. **OPEN 2026-11-24 (LOW): the 'generic' client string is `ArchonDEX-research/1.0`, which names the project** (the director's own choice; the standing rule says no project name in a header). Nothing personal is in it. Fix = T-417 (a nameless string), after T-412, with the next cloud redeploy.
- Anchor: none — the code defect is fixed (`3391da7`); its witness is the lock `tests/test_archive_altdata_ua_privacy.py`, which fails if a non-SEC request carries the address
- Resolved: 2026-12-16 (T-449 re-check; code fixed by `3391da7`, 2026-11-17; the cloud copy ended with the T-404 redeploy of all three accounts, 2026-11-18) The 18 locks in `tests/test_archive_altdata_ua_privacy.py` pass. Left over, LOW: the User-Agent still carries the project's name (T-417), and one committed document still contains the address.

### [MEDIUM→HIGH → RESOLVED 2026-12-16] Importing the data manager loads `.env` with override at IMPORT — in the main tree a test session goes LIVE and the agentic pulse test makes a REAL model call (the "#156 hang", root cause found by B 2026-10-14)
- Engine: `engines/data_manager/data_manager.py:34` (`load_dotenv(<repo>/.env, override=True)` at module import); consumer `intelligence/analyst/intel_pulse.py:101,111` (goes live when `ANTHROPIC_API_KEY` is present)
- First flagged: 2026-10-08 as a deterministic in-suite hang at test #156 (state U, CLOSE_WAIT sockets, main tree only); root cause 2026-10-14 (B, while building the testpaths guard)
- Description: pytest collection imports every test module before test #1; in the main tree — the only tree with a `.env` — `tests/test_composite_edge_macro_earnings.py` is the first module whose import chain reaches `data_manager`, which loads `.env` with override, so a collect-only of `tests/` ends with all five keys set, `ANTHROPIC_API_KEY` included. The pulse test then runs the agentic arm against the REAL provider: the hang is a live model call. Explains every observation: main tree only; full suite only; the file passes standalone; D's and the janitor's trees have no `.env`. The 10-08 hung runs (two, ~10 min each) likely attempted real Anthropic calls — whether they were billed is UNVERIFIED (the user's console). `testpaths = tests` does NOT fix this. Also scope: of six tracked test-pattern files outside `tests/`, `debug/test_yf.py` (a yfinance network probe) was being collected by the bare runs; it no longer is.
- Status: OPEN. Ruled 2026-10-15: (1) test-only, B, now — `tests/conftest.py` autouse fixture that removes the `.env` key NAMES (read via `dotenv_values`, never printed) from `os.environ` for every test, so the suite is hermetic; reversion-proven against the pulse path; (2) propose-first, engine code — `load_dotenv` becomes an explicit call at process entry WITHOUT override (importing an engine must never override the real environment); R reviews; the cloud image carries no `.env`, so the fleet is unaffected, verify by listing the container.
- Recommended next step: (1) MERGED (`9b1be4a`, `tests/conftest.py` strips the `.env` key names before every test; stated limit: a test that spawns repo code in a subprocess re-reads `.env` in the child — two B-1 tests do); (2)+(3) MERGED 2026-10-15 (`feature/dotenv-explicit-entry-load` @ 4b9c764, R-approved twice by hash): the four import-time loads removed; one `core/env.load_local_env()` (override=False, idempotent) at the 64 true process entries (62 with the helper, 2 OFFLINE_BY_DESIGN; an importlib-aware AST lock keeps the list complete; library engine modules may carry no `__main__` — alpha_engine's AAPL-downloading block removed); the provider call sites refuse under `PYTEST_CURRENT_TEST` without an injected session (children inherit it); REFEREE: canonical runs REFUSE the yfinance fallback (`ARCHONDEX_REFUSE_YFINANCE_FALLBACK`, set by `run_isolated` after its re-exec), the census records `data_feed` (contract-guarded; invariant 7: yfinance tickers or an errored record → NON-CANONICAL), Discovery's separate Gate-1 candidate census carries it too, `reset_feed_log()` opens each `run_backtest` before its first fetch. Phase B ships in the fleet image — first artifact: each account's next pulse booking after deploy; the pulse code should additionally refuse a live provider call under pytest (a fail-closed guard at the call site, not only in the fixture).
- Resolved: 2026-12-16 (T-449 re-check; fixed by `9b1be4a` and `c2154083`, 2026-10-15) Executed: importing `data_manager` and `earnings_data` makes 0 `load_dotenv` calls and adds 0 environment names. Both paid call sites also refuse under pytest (`intelligence/analyst/anthropic_adapter.py:79`, `intelligence/pm_desk/pm_adapter.py:96`).

### [HIGH → RESOLVED 2026-12-16] Info-Layer fresh-eyes audit findings (external read-only review, 2026-07-08)
- Engine: cross-cutting (ingest layer / paper_trader / info-layer program)
- First flagged: 2026-07-08 (fresh-eyes agent, zero-prior-context repo review). Full report: `data/coordination/fresh_eyes_report_2026_07.md` (gitignored relay copy — findings itemized here so they persist in git).
- Status: **#1 and #3 RESOLVED same-day**; #2 folded into T-288/program-doc amendments; #4 partially resolved by the T-289/290/291/293 merge wave; #5 is by-design (Lane 3 not yet built).
  - **[HIGH → RESOLVED 2026-07-08] Archivers cannot fail loudly on the launchd path.** `archive_altdata_t136.py` and `archive_positioning_t136.py` return 0 unconditionally (failures are strings) → the wrapper's failure token was structurally unreachable; silent capture loss possible. FIX: `scripts/verify_altdata_snapshot.py` (reuses the pulse orchestrator's `_SNAPSHOT_FRESHNESS`/`_fresh_rows` so the two paths can't drift) now runs after every launchd capture; any failure alarms via SNS + local macOS notification fallback. RESIDUAL: `sns:Publish` IAM grant for `claude-code-cli` on `archondex-paper-alerts` pending user action — until then the alarm is local-notification-only.
  - **[HIGH — OPEN, owned by E/T-288] No per-account pulse pattern exists.** `run_paper_cloud_day.py` is hardwired single-account; the fleet (accounts 2/3) and the Stage-2 LLM account require a NET-NEW multi-account generalization, not a clone. Program doc amended. Also `CloudState` is a small-file sync, not an archive layer — growing stores (news panel, analyst notes) need a sizing check before routing through it (D asked for panel GB estimate).
  - **[MEDIUM → RESOLVED 2026-07-08 by amendment] Phase A (18:30 ET) vs Phase B (09:45 ET) capture-time discontinuity.** Resolution: launchd is PERMANENT (canonical local EOD series); the pulse capture is a separate pre-open series on S3. Neither retires into the other.
  - **[MEDIUM — LARGELY RESOLVED by the merge wave] Zero tests on the new senses at review time.** Now: `test_altdata_archive_t290.py` (9), `test_macro_calendar_t290.py` (5), `test_event_state_detector_t291.py` (7), `test_analyst_eval_t293.py` + panel tests. RESIDUAL: the T-136 archiver scripts themselves remain untested (string-status legacy design) — acceptable while the verifier gates their output; revisit if they grow.
  - **[NOTE — by design] Lane 3 safety is unbuilt** (`intelligence/analyst/` firewall/governor/injection suite are greenfield until E/T-292). The authority ladder is doc-policy until then; `btc_shadow.py`'s signal-t/fill-t+1 template is the confirmed-good containment pattern to generalize.
- Resolved: 2026-12-16 (T-449 re-check; the one open HIGH item, "no per-account pulse pattern", was fixed by the fleet build and is in service since T-397 and T-404) one driver serves all three accounts, each in its own container and S3 prefix (`paper_trader/cloud_state.py:263-265` and `:668` read the bucket, the prefix and the account label from the environment), redeployed one at a time by `scripts/redeploy_one_account.py`.

### [HIGH → RESOLVED 2026-12-16] Documentation-system integrity findings (external fresh-eyes audit 2026-06-19)
- Engine: docs/knowledge-system (cross-cutting)
- First flagged: 2026-06-19 (external reviewer, read-only audit; commissioned via commit `3717210`)
- Status: not started — itemized below. Full write-up: `docs/Sessions/Other-dev-opinion/06-19-26_doc-system-audit.md`.
- Description: cold-onboarding + verification audit of the doc system found the self-correction layer is partly dead and the always-loaded constitution carries stale headline numbers. Items (severity in brackets; **PROPOSE-FIRST** = touches the doc system itself per CLAUDE.md "Changes to the documentation system itself", so user-gated, NOT autonomous):
  - **[HIGH] `doc_lint.py` runs, prints `[FAIL]`, and exits `0`.** Live `python scripts/doc_lint.py --pre-commit`: `[FAIL] TASK_LEDGER rows complete: 11 issue(s)` + 3× `[WARN]` because `MEMORY_DIR` is hardcoded to `/root/.claude/projects/-Users-jacksonmurphy-Dev-trading-machine-2/memory/` (macOS/old-repo path, absent) → `EXIT: 0`. `--no-verify`-skippable; no CI backstop (`feature_ablation.yml` only backs the Foundry gate). The one automated guard for memory/supersession hygiene protects nothing here. **[PROPOSE-FIRST]**
  - **[HIGH] "MEMORY.md" is a phantom file.** CLAUDE.md (supersession non-negotiable) + CURRENT_STATE.md reference a single "MEMORY.md" that does not exist; only 6 per-agent `.claude/agent-memory/<agent>/MEMORY.md` exist. `SESSION_PROCEDURES.md:463` adds a third dead path. "Follow the supersession pointer" is unresolvable. **[PROPOSE-FIRST]**
  - **[HIGH] Constitution carries stale numbers that "win".** `CLAUDE.md:131`/`NON_NEGOTIABLES.md:116` baseline `0.598` (+ `~75` N_trials, `CLAUDE.md:129`) vs live `0.751`/`~0.81` and `125`/`~260+` (`CURRENT_STATE.md:13,73,74`). `health_check.md` (this file, ~L689) already says "Do not quote 0.598 as current," yet CLAUDE.md (auto-loaded, precedence) still does → wrong DSR/MBL bar seeded every session. **[PROPOSE-FIRST]**
  - **[HIGH] "Archive, never delete" data-loss path.** `.gitignore:44` bare `Archive/` also matches `docs/Archive/` (`git check-ignore` confirmed) → any *newly*-archived doc is silently un-committable and lost on ephemeral-container reclaim. **[PROPOSE-FIRST]**
  - **[MEDIUM] Generated `index.md` systemically stale.** `sync_docs.py` output staged/committed in only ~2/22 engine-code commits; e.g. `engine_b_risk/index.md` missing the T-209 `decompose()` backbone. Fix = doc_lint check that `index.md` matches a fresh regen. **[PROPOSE-FIRST]**
  - **[MEDIUM] Second, contradictory instruction system at root.** `.agent/` + `.aider.conf.yml` (GPT-4.1-mini): broken charter path (`.agent/rules.md:7` → `docs/Audit/engine_charters.md`, absent), looser approval rules than CLAUDE.md (`.agent/rules/terminal-commands.md`), stale governor filenames. Archive or reconcile. **[PROPOSE-FIRST]**
  - **[MEDIUM] CURRENT_STATE.md internal contradiction + uncapped header.** 26yr ci_low printed as both `0.371` (`:13` table) and `0.382` (`:17,37`); ~1,100-word header exempt from the §`:27` hard caps. **[PROPOSE-FIRST]**
  - **[MEDIUM] SessionStart surfacing grep is brittle.** `grep -E "^### \[(HIGH|MEDIUM)\]"` misses live findings titled `### [MEDIUM 2026-06-04 by engine-auditor] …`; 4 are never surfaced. **[PROPOSE-FIRST]**
  - **[LOW → RESOLVED 2026-06-18 (doc-overhaul sweep)] Content drift.** Product-name sweep done (`GOAL.md` title+`:4`, `PROJECT_CONTEXT.md` headings/prose → ArchonDEX; absolute-path and meta uses of `trading_machine-2` left intact). `docs/Core/README.md` "Beyond docs/Core/" table fixed (`health_check.md`/`lessons_learned.md`/`high_level_engine_function.md` mislocations, `forward_plan_<DATE>` → `State/forward_plan.md`, `docs/Archive/` no-longer-gitignored, root `DOCUMENTATION_SYSTEM.md` → `docs/Archive/DOCUMENTATION_SYSTEM_legacy.md`). `PROJECT_CONTEXT.md:18,101-102` re-tagged `[INTENDED — NEVER-BUILT … see DESIGN_FIDELITY/T-208/T-216]` (the conjunctive selector); `:86` Live-Trading status corrected to paper-only-on-cloud + stub-archived. `:79` (Engine C "allocation wall not yet enforced") left as-is — consistent with the "Planned" sleeves note at `:27`, no DESIGN_FIDELITY contradiction. `deployment_boundary.md:85` ("A3 in trading_machine-2") left as borderline path/name. Frozen Sessions/Measurements relative-path breaks left for review (see doc-overhaul report).
- Recommended next step: triage the [PROPOSE-FIRST] items with the user (they touch CLAUDE.md/hooks/linter/gitignore). The [LOW] content-drift sweep is within autonomous doc-authority and can be done without a gate. AI-memory rot + the director-invisible "is the autonomous vehicle even right?" objection (`architect/strategic_frame_..._2026_06_15.md:41`) are captured in the full note §3-I.
- Resolved: 2026-12-16 (T-449 re-check; the four HIGH items were fixed by `33c54941`, 2026-06-18, `93b50113`, 2026-09-30, and later sweeps) Each was looked at again: `doc_lint.py` exits non-zero on a FAIL and runs in CI, the janitor and the pre-commit hook; `MEMORY.md` exists at the path `doc_lint` reads; `CLAUDE.md` and `NON_NEGOTIABLES.md` no longer carry 0.598 or ~75; `git check-ignore` no longer matches `docs/Archive/`. Of the MEDIUM items, `sync_docs.py --check` reports no index drift; the others are carried by the MEDIUM row "Leftovers of the 2026-06-19 documentation audit".

### [HIGH → RESOLVED 2026-12-16] Engine E: production loads the legacy HMM, not the validated crisis model
- Engine: E
- First flagged: 2026-06-11 (fresh-view review; previously discoverable only inside the T-118 audit doc)
- Status: not started (repoint is propose-first; sequenced behind T-118 verdict)
- Description: `config/regime_settings.json:101` points at `engines/engine_e_regime/models/hmm_3state_v1.pkl` — the original model that scored OOS AUC 0.49 (false-negative) before T-087 reversed the verdict via the crisis retrain. The validated artifact `hmm_3state_crisis_v1.pkl` (T-103/T-105: OOS AUC@5d 0.914–0.919 on the combined posterior, 7/7 per-event TPR at the live 60-bar window) is referenced ONLY by T-103/T-105 scripts and the T-118 campaign-spec generator. CURRENT_STATE leans on "hmm_p_crisis is VALIDATED-predictive" as load-bearing for the Path-B kill-switch decision, but the production system never computes that signal.
- Charter reference: engine_charters.md §E (regime detection is E's job; the model artifact choice is config, not code).
- Recommended next step: T-118 drives its overlay with the crisis model; if the overlay wins its pre-registered gate, the production repoint rides along as a separate propose-first gate. Until then this row exists so the mismatch is discoverable from a living doc. capability_ledger.md Engine E section updated 2026-06-11 with the same facts.
- Resolved: 2026-12-16 (T-449 re-check; fixed by `20f6fc63`, 2026-08-26) `config/regime_settings.json:101` and the default in `engines/engine_e_regime/regime_config.py:154` both name `hmm_3state_crisis_v1.pkl`. Left over: `docs/State/capability_ledger.md:100-101` still describes the legacy model as the production one.

### [HIGH 2026-06-22 by engine-auditor → RESOLVED 2026-12-16] capability_ledger.md + DESIGN_FIDELITY.md are STALE for Engine B after the T-204/211/212/216/218 merge wave — 5 real wired capabilities are UNTRACKED, 1 row is STALE-as-dead, line numbers drifted across the whole B section
- Engine: B
- First flagged: 2026-06-22
- Status: not started
- Description: A registry-vs-code audit of Engine B (`engines/engine_b_risk/`) against `docs/State/capability_ledger.md` (Engine B section) + `docs/State/DESIGN_FIDELITY.md` found the registry has not been reconciled since the recent merge wave. The exact "buried-capability" blind spot the registry exists to prevent. Findings:
  1. **UNTRACKED — `regime_transition_overlay` (T-118), a real wired Path-A crisis de-gross.** `RiskConfig.regime_transition_overlay_enabled` (`risk_engine.py:188`, default False) gates `RegimeTransitionOverlay` (`engines/engine_b_risk/regime_transition_overlay.py`), constructed in `__init__` (`risk_engine.py:286`), advanced per-bar in `manage_positions` (`risk_engine.py:392`) and in `prepare_order` (`risk_engine.py:1041-1048`), and applied to Path A `target_notional` (`risk_engine.py:1080` via `_regime_overlay_mult`). Default-OFF but fully wired and reachable on the LIVE Path A. Has tests (`tests/test_regime_transition_overlay_t118.py`). It is the TRANSITION-trigger form of the de-gross lever (consumes the validated combined HMM posterior). NOT in capability_ledger or DESIGN_FIDELITY at all.
  2. **UNTRACKED — Path-A advisory `risk_scalar` de-gross lift (T-116 PoC).** `advisory_risk_scalar_apply_on_path_a` (`risk_engine.py:119`, default False) lifts the dead-Path-B HMM-modulated `advisory.risk_scalar` onto Path A `target_notional` (`risk_engine.py:1023-1031, 1080` via `_advisory_risk_scalar_mult`). Sibling of the tracked T-111 drawdown Path-A lift, but the T-116 lift has no ledger row.
  3. **UNTRACKED — tax-aware order gates `WashSaleAvoidance` + `LTHoldPreference`.** Both wired in `prepare_order`: wash-sale block (`risk_engine.py:836-842`, `should_block_buy`), LT-hold exit-defer (`risk_engine.py:724-748`, `should_defer_exit`), configured via `config/portfolio_settings.json:38,43` (both `enabled:false`). Behavior-altering Engine B capabilities (they BLOCK/DEFER orders) with zero registry rows.
  4. **UNTRACKED (branch-only, but TASK_LEDGER-tracked) — T-218 factor-neutrality SIZING + T-212 vol-target re-enablement.** `factor_neutrality.py` + `factor_neutrality_enabled` (+ 6 per-factor caps) is BUILT on `feature/factor-neutrality-sizing-t218` (NOT on main; `engines/engine_b_risk/factor_neutrality.py` does not exist on main; zero factor-neutrality wiring in main's `risk_engine.py`). T-212 vol-target build is on `feature/voltarget-build-t212` (part-1 sigma-floor fail-loud hardening branch-only; T-153's non-fail-loud floor IS on main). Both are in `TASK_LEDGER.md` as `dispatched`/branch-held, but neither capability_ledger nor DESIGN_FIDELITY has a row — so a planner reading those two registries would not know factor-neutrality sizing was ever built. (Per the registry's own "Fed-real-data?/branch-status" proposal, these should be DORMANT/branch-held rows, not absent.)
  5. **STALE — `correlation_regime` sector-cap branch listed as "DEAD CONSUMER (no producer)".** The ledger (line 33) says the consumer (`risk_engine.py:876`) is dead because "writer puts correlation_regime as nested dict on output, NOT into advisory." That is now outdated: T-107 added a GATED producer (`engines/engine_e_regime/advisory.py:259-260`, flag `correlation_regime_in_advisory_enabled`, default False, `regime_config.py:125`). The consumer is reachable the moment that flag flips; the row should read "gated-off producer (T-107)", not "no producer / dead".
  6. **STALE — `FactorRiskModel` row says "zero importers in the repo / orphaned".** T-209 added a `decompose()` measurement diagnostic to `factor_analysis.py` (`:98-149`) imported by `tests/test_factor_risk_model.py`. The SIZING relevance is still correctly "no — not wired into risk path" (the sizing-integration hook at `factor_analysis.py:151-163` is explicitly propose-first/not-implemented), but "zero importers" is now wrong and the diagnostic capability is untracked.
  7. **STALE (mechanical) — line numbers across the entire Engine B section have drifted** after the merge wave. Spot-checks: crisis-floor consumer ledger`:729`→actual `risk_engine.py:861`; `suggested_exposure_cap` `:736`→`:866`; `risk_scalar` Path-B `:739`→`:1163`; correlation `:744`→`:876`; vol-target consumer `:251`→`_compute_portfolio_vol_scalar` at `:525` + applied at `:940/1079`; drawdown Path-B `:940`→`:1188`; ATR stop-widening `:875`→`:1129`. The capabilities themselves are intact and correctly classified (Path-A-live vs dead-Path-B); only the `Source (file:line)` anchors are stale (Layer 3a WARN-class, not a phantom).
- Charter reference: capability_ledger.md header — "flat index of every BEHAVIOR-ALTERING capability the code currently ships, on which path, behind which flag, with honest reachability"; DESIGN_FIDELITY.md — "code-grounded so a NEVER-BUILT row can't be silently asserted-as-built" and proposes a "Fed-real-data?" + branch-status column. The wash-sale/LT-hold/overlay/risk-scalar-lift/factor-neutrality capabilities are exactly the behavior-altering shipped surface both registries claim to index.
- Recommended next step: (a) Add ledger rows for the 5 untracked B capabilities (regime_transition_overlay T-118, advisory risk_scalar Path-A lift T-116, WashSaleAvoidance, LTHoldPreference, and branch-held T-218 factor-neutrality / T-212 vol-target as DORMANT/branch-held). (b) Re-tag the `correlation_regime` row to "gated-off producer (T-107)". (c) Re-tag the `FactorRiskModel` row: diagnostic `decompose()` is test-imported (T-209), sizing hook still unwired/propose-first. (d) Re-run the Layer 3a source-anchor reconciliation to refresh the drifted line numbers. (e) Add a DESIGN_FIDELITY row for factor-neutrality sizing (intended risk-control, BUILT-on-branch, not merged) so it cannot fall through the net like the conjunctive selector did.
- Resolved: 2026-12-16 (T-449 re-check; fixed by `c4314104`, T-228, 2026-06-22) the untracked capabilities have rows (`docs/State/capability_ledger.md:40,44,46-50`), and `correlation_regime` reads "gated-off producer (T-107)". Item 7 has drifted again since: the correlation reader is at `risk_engine.py:904`, the ledger says `:876`.

### [HIGH → SUPERSEDED 2026-12-16] 0/11 edges clear FF5+Mom t > 2 gate on substrate-honest — universal pattern, not edge-specific
- Category: alpha mechanism / threshold calibration question
- First flagged: 2026-05-09 by T-004 (0/6 active edges). Confirmed 2026-05-10 by T-020 (0/5 new paused edges either, despite 5/5 generating trades at full isolation). Max α t-stat across all 11 edges: 1.76 on short_term_reversal_v1.
- Status: not started (triaged 2026-06-11)
- Implication: raw Sharpe in this system is Mkt + Mom factor exposure, not idiosyncratic alpha. EITHER (a) the t > 2 threshold is inherently incompatible with retail-scale substrate-honest universes, OR (b) the project genuinely has no factor-adjusted alpha. Per the discipline framework, we don't relax thresholds after data lands — but the threshold-calibration question is worth ~2-3 hr director analysis (comparison against SPY's own factor-adjusted alpha on the same window; original calibration context).
- Closest-miss watchlist: short_term_reversal_v1 (t=1.76, 2022 zero-Sharpe cell suspicious), pairs_trading_MA_V_v1 (α point +18%, t=1.41 limited by n=167 trades).
- Forward action: keep all 5 new paused edges at paused/feature (no manual promotion). Optional follow-ups: STR re-measurement (~2 hr) + pairs inventory expansion (~4 hr) to tighten the t-stats on the closest-miss edges.
- Superseded by: T-203, which answered this row's question: Gate 6 is report-only (`factor_gate_mode: "report"`, `config/discovery_settings.json:6`) and the bar is the Schwab robo. The t-statistics were measured before RR-1 fixed the order sizing (2026-10-08) and on the cache whose pre-seam dividends are wrong: re-verify-required, not current evidence. Closed 2026-12-16 (T-449).

### [HIGH → 2026-05-12 EVENING UPDATE BY T-036 → SUPERSEDED 2026-12-16] All 6 active edges are UNIFORMLY NEGATIVE on factor-adjusted α (re-confirmed at stronger level)
- Category: alpha integrity / factor-vs-idiosyncratic decomposition
- Status: not started (triaged 2026-06-11)
- 2026-05-12 evening update post-T-036 Part B (per-regime factor decomp on cockpit-fixed trade logs): the cockpit-bug-correction strengthened, not weakened, the T-004/T-029 "no idiosyncratic alpha" finding. **`volume_anomaly_v1` and `gap_fill_v1` — labeled as "5-year dollar PnL winners" in the morning 2024 attribution audit (commit d1ed01f) — are UNIFORMLY NEGATIVE on factor-adjusted α** (volume_anomaly emerging_expansion t = -2.06, robust_expansion t = -2.27; gap_fill robust_expansion t = -2.77). Their positive dollar PnL is Mkt+Mom factor beta exposure, NOT idiosyncratic alpha.
- Implication: the 0.598 corrected Sharpe baseline IS REAL (the strategy makes money) but it's **beta-driven, not alpha-driven**. After factor exposure subtraction, the residual α is uniformly negative or noisy across all 11 edges in the T-029/T-036 panel.
- Bucket counts (11 edges, post-T-036): UNIFORMLY NEGATIVE 7 (+2 from T-029) | UNIFORMLY NOISY 1 (STR — equity-level Sharpe 0.999 but factor-explained) | UNIFORMLY POSITIVE 1 (dividend_initiation_drift_v1 — currently inert/paused per T-019) | INSUFFICIENT DATA 1 (pairs_MA_V).
- Forward action: T-043 spec needs to incorporate factor-adjusted α inputs alongside raw Sharpe for the Engine F lifecycle re-evaluation. T-041 (spin-offs, structurally non-factor) becomes more important. Discovery's Gate 6 (FF5+Mom t > 2) becomes the highest-leverage filter for finding idiosyncratic α.
- Superseded by: T-203 (factor-orthogonal alpha is a diagnostic; the bar is the Schwab robo, net of cost and after tax) and T-043 (the forward action shipped, though inert: see the Engine F factor-α row). The figures themselves were measured before RR-1 fixed the order sizing (2026-10-08) and on the cache whose pre-seam dividends are wrong, so they are re-verify-required and not current evidence for or against any edge. A finding, not a code defect. Closed 2026-12-16 (T-449).

### [HIGH → RESOLVED 2026-12-15] The nightly test suite froze the laptop it runs on (12-02 and 12-14, 03:07), and every scheduled job was then missed until somebody signed in (director, 2026-12-15, T-435)
- Engine: test apparatus — `tests/conftest.py`; foundry features `core/feature_foundry/features/{dispersion_60d,correlation_average_60d}.py`
- First flagged: 2026-12-15 (the panic report: `watchdogd` silent for 92 s, one Python process at 5,896 MB on an 8 GB machine).
- Resolved: 2026-12-15 (T-435)
- Anchor: `tests/conftest.py` contains `def _no_real_news_archive():`
- Description: two causes, each reaching about 6 GB. (1) The daily-run locks added from T-412 on (2026-11-24) give the driver a throwaway root, but the analyst reads its news through `news_panel.load_panel`, whose directory is the checkout's: 11 years of articles, 540 MB on disk, loaded whole and walked row by row twice per drive, about ten drives. The nightly went from 5 to 36 minutes. (2) Two market-wide foundry features copied their whole price panel (16,206 × 730) for every date.
- Blast radius: two crashes; the options close of 2026-12-14 lost for good (recorded under `acknowledged_gaps`); the 12-14 nightly checks and 07:00 pass did not run. The cloud fleet was not affected: its container holds only the month the run pulls.
- Status: **RESOLVED.** The suite reads an empty archive unless a test supplies its own; the features cut the panel by position (identical bits on 197 dates of the real cache, plus 197 on a 25-name subset); past half of physical memory the suite stops itself and names the test. Nine reversions, nine caught. The affected files went from most of an hour to 38 s, peak 1.7 GB. NOT fixed: a laptop that restarts and is not signed in still runs no scheduled job.
- Observed, not changed: on the real 730-name panel `correlation_average_60d` returned None on 197 of 197 dates sampled. One missing name drops the whole day (documented in its docstring as out of scope in May). The feature is inert in production.

### [HIGH → RESOLVED 2026-11-14] T-315's static-leverage arms paid a PHANTOM cost of ~1.29 %/yr — the "annual rebalance" slippage was charged EVERY DAY; "1.25× significantly LOSES" does not survive (director, 2026-11-14; found by the T-396 design note, verified by execution)
- Engine: research harness — `scripts/offense_campaign_t312_t315.py` (`static_arm`), the T-315 verdict `docs/Audit/static_leverage_t315_2026_07_27.md`
- First flagged: 2026-11-14.
- Resolved: 2026-11-14 (1b45f57; corrected verdict b35516b)
- Anchor: `scripts/offense_campaign_t312_t315.py:49` contains `cost[year_change_mask(r.index)] = SLIP_EQ * rebal_per_yr    # once per year-change` — the FIXED line; the July line (`cost[yr != yr.shift(1)] = …`, formerly `:38`) is gone
- Description: `yr = r.index.to_period("Y")` and `yr.shift(1)` shifts each PERIOD forward a year rather than shifting positions, so the mask is true on every row: every static arm above 1× paid 0.51 bp per day instead of once a year (director's check on pandas 3.0.1: true on 12 of 12 rows across a year-end). The published table fits a fixed cost of 2.00 %/yr against the specified 0.71 %/yr; the gap equals 0.51 bp × 252. NOT affected: the 1× bar, the glide arm, the gated T-312 arm. By arithmetic on the published numbers (a re-run is owed): "1.25× significantly LOSES" does NOT survive (≈ +0.16 %/yr, s.e. ~0.55); "no static arm CI-beats" almost certainly survives (2× ≈ +1.7 %/yr, t ≈ 0.76); the −2 % and −3 % forward-ERP haircut conclusions stand in direction; the glide's win in the accumulation race ($86.5M vs $70.1M static) is probably the defect (the glide escaped a cost the static arms paid for 58 years). Two smaller errors lean the same way: SSO's 0.89 % ER charged on the whole balance at every L (a 1.25× holder blends SPY and SSO — an overcharge of ~0.60 %/yr at 1.25×), and Kelly computed from the CAGR gap (2.20) instead of the arithmetic excess mean (2.54).
- Blast radius: `docs/State/CURRENT_STATE.md` ("Static leverage (T-315): … 1.25× significantly LOSES"), `docs/State/TASK_LEDGER.md` T-315 row, every later doc quoting it (B-5's base-rate sentence, the frontier program's prior). The DECISION is unchanged in kind: untimed leverage cannot reach the program's bar by construction (best possible t 2.04 on 1968–2025, 2.63 on 1926–2025, against 2.96 at N_eff 371) — it is a risk-preference decision on a known premium, and half-Kelly is ≈ 1× under realistic vehicles and a forward-ERP haircut.
- Status: **RESOLVED 2026-11-14 (T-399, branch `fix/t315-static-leverage-cost-t399`).** `year_change_mask` is positional; `tests/test_offense_campaign_static_cost_t399.py` (24 tests) proves it by reversion (with the July line restored 8 fail: 520 bars charged where 2 are due). The corrected re-run on the frozen spec (N_trials 0; acceptance PASS — the reproduced July column equals the published tables; determinism ×2, `results.json` md5 `5238dff1…`) is appended to `docs/Audit/static_leverage_t315_2026_07_27.md` with a sentence-by-sentence corrected verdict: no static arm CI-beats or CI-loses in any window; "1.25× significantly LOSES", the non-monotone frontier, the Japan-path loss, the glide's win in the race and Kelly 2.20 → 1.13 are withdrawn; the −2 % / −3 % haircut reading survives on point only; the 1929 test stands. At 1.35× and above the arms are ahead on point inside the frozen model; at 1.25× the sign is not established (see the MEDIUM on the fee convention in Active Issues). Same-idiom search over 1,084 tracked files: no other `PeriodIndex` self-shift; one look-alike, `scripts/premium_tier_t279.py:75`, is a Series shift (positional) and is correct.

### [HIGH → RESOLVED 2026-11-04] Engine B Path B FAILED OPEN on a zero risk budget — `_fail("non_positive_risk_budget")` has no `return`, so a killed edge (governor_weight 0.0) or `risk_per_trade_pct 0` EMITS a one-share LONG while the skip channel says "rejected" (reviewer, by execution, 2026-10-22; was NOT fixed in the L4 unit — Engine B, outside its approval; the user ruled 2026-10-23 "1. yes", built 2026-11-04)
- Category: fail-open / Engine B sizing
- Files: `engines/engine_b_risk/risk_engine.py:1287` (the `_fail` without `return`); the Path A/B fork at `:980-981` and `:1097`
- First flagged: 2026-10-22 (the independent reviewer's execution of the L4 unit; D recorded it as a LOW note first, re-rated HIGH on the proof)
- Resolved: 2026-11-04 (4433360)
- Status: **RESOLVED 2026-11-04** — the one `return None` after the `_fail` (commit `4433360` on `engine-b-fail-open-fix`, on top of the L4 share-sizing unit `d9770c5`; nothing else in `prepare_order` changed). Locks `tests/test_engine_b_path_b_zero_budget_2026_11_04.py` (16 cases) drive the REAL `prepare_order` on all three Path B entries (no weight dict; the policy's `{}`; the name absent from the dict): `risk_per_trade_pct 0` → `None` with `last_skip_by_ticker` = `non_positive_risk_budget`; `governor_weight 0.0` (a killed edge) → `None`; a positive control that still sizes on Path B (`sizing_mode atr_risk`, no `forced_min_qty`); an AST lock that the `_fail` is IMMEDIATELY followed by `return None` in the live `prepare_order`. Reversion-proven: the return deleted → 7 failed / 9 passed (the 9 are the control; the reverted engine emitted `{side: long, qty: 1, forced_min_qty: True, risk_budget: 0.0}` exactly as the reviewer found); the committed file written back → 16 passed. The share-sizing lock file still 15/15 on the fixed engine. Was: OPEN, propose-first (Engine B). The one-line fix is `return None` after the `_fail` at `:1287`; the user rules before it is built.
- Description: on Path B (ATR sizing) `risk_budget = equity × risk_per_trade_pct × risk_scaler`; with `risk_per_trade_pct = 0`, or `governor_weight = 0.0` (a KILLED edge's weight multiplies into `risk_scaler`), `risk_budget` is 0, `_fail(ticker, "non_positive_risk_budget")` records the rejection — and execution CONTINUES: `raw_qty = 0`, `add_qty = 0`, the forced 1-share probe (`force_min_qty_on_signal=True` by default) sets `add_qty = 1`, and the method returns `{side: long, qty: 1, meta.forced_min_qty: True}` while `last_skip_by_ticker` reads "rejected". A killed edge still trades one share per signal, and the skip channel lies about it. Proven by the reviewer with `risk_per_trade_pct 0` and with `governor_weight 0.0`.
- **When Path B is reached.** Path A needs a finite `target_weights[ticker]` (`:980-981`, `:1097`); otherwise the order falls to Path B. The backtest controller (`backtester/backtest_controller.py:715`) and the paper fleet (`paper_trader/order_construction.py:94-108`) BOTH pass the policy's `target_weights` on every call, so neither reaches Path B by design — only through gaps in the weight dict: the prod policy mode is `mean_variance` (`config/portfolio_settings.json`), whose allocator returns `{}` when no signalled ticker has a Close series (`engines/engine_c_portfolio/policy.py:259`) and omits a name absent from `price_data`; its `<5 bars` fall-through to the adaptive allocator drops a name whose vol estimate is missing, ≤ 0 or non-finite (`policy.py:361-368`) and returns `{}` when none remains (`:373`); `enforce_target_allocations` is True in every config (the prod risk file omits the key; the dataclass default is True). So the fleet CAN reach Path B — for a name the policy could not weight that bar — and on that bar a killed edge's signal becomes a one-share buy. Frequency on the fleet's order journals: unmeasured.
- Anchor: `engines/engine_b_risk/risk_engine.py:1287` contains `self._fail(ticker, "non_positive_risk_budget")` — the _fail; line 1288 is now the return None (fixed 2026-11-04)
- Anchor: `engines/engine_b_risk/risk_engine.py:980` contains `if self.cfg.enforce_target_allocations and target_weights:` — the Path A precondition
- Anchor: `engines/engine_b_risk/risk_engine.py:1097` contains `if target_weight is not None and np.isfinite(target_weight):` — the fork; everything else is Path B
- Recommended next step: user ruling on the one-line `return None`; a lock that drives `prepare_order` with `risk_per_trade_pct 0` and with `governor_weight 0.0` and asserts `None` with the skip reason; count the fleet's Path-B orders from the order journals (meta `sizing_mode == "atr_risk"`) before and after. **2026-11-04: the ruling, the fix and the locks are DONE; the fleet's Path-B order count from the journals is NOT measured (for the director).**

### [HIGH → RESOLVED 2026-11-04] A cached SimFin read can RE-DOWNLOAD the pinned raw statements and rebuild the pinned panel — six pinned raw files in the main tree were REPLACED by a test suite on 2026-10-22 23:21 (director, by execution)
- Category: measurement integrity / a pinned input mutated by a read path (the baked-at-write-time class, on the raw side)
- Files: `engines/data_manager/fundamentals/simfin_adapter.py:197-224` (`build_and_cache`: returns early only if the processed panel exists; otherwise `sf.set_data_dir(data/raw/simfin)` and `sf.load_income/load_balance/load_cashflow(...)` at `:57-65`, which the simfin library serves by RE-DOWNLOADING any raw dataset older than its refresh window — the June files qualified — then `panel.to_parquet(PROCESSED_PATH)` at `:224`); `tests/test_path_c_real_fundamentals.py:39-45` (the `panel` fixture calls `load_panel()`; its skip catches an exception, not a rebuild)
- First flagged: 2026-10-22 (the in-session Engine B reviewer witnessed the panel rebuild in a worktree; the director traced the raw replacement in the main tree)
- Description: the manifest's CHANGED count moved from 5 (the known July macro refresh) to 11: `data/raw/simfin/download/us-{balance,cashflow,income}-quarterly.zip` and the three extracted CSVs, all written 2026-10-22 23:21. Cause: a subagent worktree carried an EMPTY `data/processed/parquet/` (the director's own layout prescription) so the panel looked absent to the test fixture, the rebuild fired, and a `data/raw` SYMLINK to the main tree carried the library's refresh download into the pinned scope. The pinned PANEL `data/processed/fundamentals_simfin.parquet` is intact (sha equal to its pin, Jun 17) because the rebuilt panel landed in the worktree's real directory; no measurement reads the raw files directly, so no verdict moved — but six pinned inputs now differ from their pin, the June raw bytes are not recoverable from the repo, and the mechanism is live: ANY tree in which the panel is absent and the raw files are older than the library's window will re-download on a plain read.
- Status: OPEN, owner: the test-hygiene unit (in flight, 2026-10-22). **ESCALATION the same night: at 23:49 the pinned PANEL itself was replaced in the main tree** — the adapter's own condition (`:205-220`: return the cached panel only if `PROCESSED_PATH.st_mtime >= raw_income.st_mtime` or no `SIMFIN_API_KEY`) turned the raw replacement into a rebuild trigger, and the director's own merge-gate suite in the main tree was the writer. **RESTORED at 23:5x from the S3 substrate snapshot keyed by the committed manifest's md5** (`s3://archondex-results-407539788432/substrate/9fe5c27e09b0c6aec045262926010df7/data/…`, the prefix the image build syncs from): all seven files hash-equal to their pins, the raw files given their June mtimes and the panel copied LAST so the cached path is taken; the replaced files quarantined by rename outside the repo; the manifest reads its known 5 CHANGED again. RULED: (1) a CACHED read never touches the network — the adapter loads only what exists locally and never lets the library refresh on a read; (2) `build_and_cache` REFUSES to rebuild or download under the canonical / measured / hermetic switches — a rebuild of a pinned input is a DECLARED re-bake act (the fundamentals re-bake script's class), never a side effect of a read (`[NN-FAIL-CLOSED]`); (3) the `panel` fixture and every test reaching `load_panel()` read the real panel read-only if present, else a DECLARED skip; (4) the session guard that fails the suite on any file created under `data/` covers `data/raw`; (5) re-pin #1's record names the six replaced files with this cause and pins the host state (the panel stays the June build until a declared rebuild). Lesson for the director's own practice: a worktree layout for tests must make every pinned directory unreachable for WRITES (per-file symlinks for reads; real empty directories for anything a loader might create) — a plain directory symlink is a write path.
- Anchor: `engines/data_manager/fundamentals/simfin_adapter.py:224` contains `panel.to_parquet(PROCESSED_PATH)` — the rebuild's write, reached from a plain read when the panel is absent
- Recommended next step: the test-hygiene unit (in flight) carries (1)–(4); re-pin #1 carries (5).
- Resolved: 2026-11-04 (91bcfef, the test-hygiene unit, merged with this row's closure) — the adapter's CACHED READ never rebuilds and never downloads (staleness logged; a missing panel raises; a refresh that cannot fire); a rebuild is a DECLARED act (`rebuild_panel()`, `scripts/rebake_simfin_panel.py`) refused under MEASURED / HERMETIC / the canonical switch; a session guard fails the suite on any file created under data/; verified by an independent reviewer on the real module constants with raw files newer than the panel, a dummy key and every socket raising (byte- and mtime-identical, zero network calls). The anchor's line moved to simfin_adapter.py:291 with the defect fixed, so the row closes (lint exit (a)).

### [HIGH → RESOLVED 2026-10-15] The census's own edges block FAILS OPEN — on any exception `_build_census` writes PASSING values (`edges_blind = []`, `edges_errored = {}`) plus an `edges_blind_error` that `assert_census` never reads (R, 2026-10-15)
- Engine: referee — `backtester/backtest_controller.py` (`_build_census`'s edges block, the except branch at :1335), `core/census.py` (`assert_census` reads `census_error`, `edges_errored`, `config_provenance`'s error and `data_feed`'s error — nothing else)
- First flagged: 2026-10-15, R's review of item (d) (`docs/Audit/item_d_price_levels_review_agent_r_2026_10_15.md`), as the RUNTIME form of the Layer 2d regex blind spot B found by reversion
- Description: a crash inside the edges census yields a census that PASSES invariants 1 and 1b with a clean-looking `edges_blind` — the measurement path's own census degrading to a plausible pass (`[NN-FAIL-CLOSED]`, `[NN-CENSUS]`). The pattern is tolerable only where an except branch writes an ERROR RECORD the gate fails on (`data_feed` → an error dict → invariant 7; `config_provenance` → an error value); here the except branch writes a passing value.
- Status: **RESOLVED 2026-10-15** — D's census fail-closed unit on `fix/referee-census-fail-closed` (`73fdcfa` the fix, `4b90735` the no-silent-zero ruling, then R's review fixup; merge hash recorded at merge), R reviews. The gate fails any `<block>_error` record and an errored `data_feed` / `data_exclusions` record; the edges and fundamentals except branches write only their error record (no passing values); invariant 3 reads `n_trades <= 0`; a never-set `n_resolved` / regime counter is ABSENT and fails, a measured 0 fails, a regime layer OFF is declared and canonical only with its pre-registration label; the Layer-2d contract is in AST form and EXECUTES every except branch. Proof `scripts/census_fail_closed_reversion_proof.py` 12/12; 0 verdict flips over 955 recorded summaries. Was: OPEN, propose-first (referee). Ruled 2026-10-15, owner D (R reviews): (i) `assert_census` FAILS on the presence of `edges_blind_error` — one line; (ii) the contract's gating check moves to the AST form (each key assigned FROM its source-of-truth producer where one exists; for keys computed inline, a check that every `except` branch in `_build_census` writes a record the gate fails on, never a passing value); a lock that plants an exception inside the edges census and asserts the run is NON-CANONICAL; an audit of every other inline-computed census key for the same shape.
- Recommended next step: D's unit, before any canonical run is quoted from a census built after an edges-block exception.
- Anchor: `backtester/backtest_controller.py:1335` contains `edges_blind_error` — the except branch that records the error the gate never reads

### [HIGH → RESOLVED 2026-10-15] `DataManager.load_cached` DELETED a cache file it failed to parse — a reader silently destroying substrate (B, 2026-10-15)
- Engine: data manager (`engines/data_manager/data_manager.py`, `load_cached`)
- First flagged: 2026-10-15, while building the total-return writer (`feature/price-cache-tr-writer`)
- Description: a read that failed to parse a parquet/csv cache file removed it from disk — the edges.yml wipe class on the price substrate. Worse (found by the lock): the handler also wrapped normalization, so a normalization BUG removed a perfectly GOOD parquet. `[NN-FAIL-CLOSED]`, `[NN-ARCHIVE]`.
- Resolved: 2026-10-15 (`cef7278`, `feature/price-cache-tr-writer`, merged with item (d)'s loader) — only the READ is guarded: an unreadable file is quarantined by rename to a sibling `.unreadable-<UTC ts>` and CacheUnreadableError names the path, the error and the destination; a normalization error propagates as itself and never touches the file. Item (d)'s order is kept: declared exclusions truncated on the RAW frame before normalization, and the fail-closed exclusion check on the served frame OUTSIDE the read's handler. Locks: a planted corrupt parquet and csv survive byte-identical at the quarantine path; a normalization bug leaves a good file untouched; the old reader fails 3 of them.
- Closed by the anchor lint's exit (a): the witness (the reader's delete call, last at `:656`) no longer exists.

### [HIGH → RESOLVED 2026-10-15] `_normalize_df` AUTO-SCALED prices ÷10 whenever the median close exceeded 1000 — on every load (B, 2026-10-15; item (d)'s core)
- Engine: data manager (`engines/data_manager/data_manager.py`, `_normalize_df`)
- First flagged: 2026-10-15, while building the total-return writer
- Description: any series whose median close exceeded 1000 was divided by 10 at load time. MEASURED: it fired on exactly ONE of 730 series, DAL — two securities stitched under one ticker (old Delta, equity cancelled in the 2005–07 bankruptcy; new Delta listed 2007-05; 6,034 pre-2005 bars above 1,000, max 9,930.9). The ÷10 was half-masking bad data, not protecting good data. B-1 was UNAFFECTED (DAL is in the PIT membership only from 2013-09-11; the panel masks per month-end).
- Resolved: 2026-10-15 (`1de85c4`, `feature/item-d-price-levels`) — the ÷10 loop removed (lock: a series priced above 1000 loads at its true level); DAL's stitched pre-2007 bars are withheld by a DECLARED, census-recorded exclusion (`dal_pre2007_excluded`) applied on the raw read before normalization and checked on the served frame outside the read's error handler (fail-closed: a sustained > 1000 close after the cutoff raises); membership clipped by the same declared rule; nothing deleted. Reversion showed restoring the auto-scale also DEFEATS the fail-closed check — the masking mechanism. At cutover: (ii) DAL_OLD + DAL if a delisted-capable source exists, else the exclusion stands permanently.
- Closed by the anchor lint's own exit (a): the witness `while median_price > 1000:` no longer exists on this branch.

### [HIGH → RESOLVED 2026-06-11] Engine F: governor.py docstrings mislabel the engine as "Engine D"
- Engine: F
- First flagged: 2026-06-04; Resolved: 2026-06-11
- Description: governor.py:21 and governor.py:89 both attributed the Governor to "Engine D" (stale label from before the D/F split). Both updated to "Engine F". Doc-only change, autonomous-allowed.
- See: `engines/engine_f_governance/governor.py:21,89`; fresh-view review `docs/Audit/fresh_view_full_system_review_2026_06_11.md`.

### [HIGH → RESOLVED 2026-06-10] Worktree anchor divergence — director/A/B have different `_isolated_anchor/edges.yml`, inflating apparent canon-md5 drift
- Category: harness state / cross-worktree measurement comparability
- First flagged: 2026-05-11 by A's T-024 outbox (Q1 canon shifted 182af6a1 → 28cfa38f, Sharpe 0.127 → 0.281). Director-side investigation found root cause: each worktree's `data/governor/_isolated_anchor/edges.yml` has diverged. Director + B have md5 `818330dc...` (size 86,674, mtimes May 7-8); A has md5 `8da9ce85...` (size 88,278, mtime May 10). A's anchor is 1,604 bytes larger — almost certainly the auto-registered T-014/T-016/T-017/T-018 paused edges appended to A's anchor's edges.yml during a recent backtest run (which suggests one or more measurement runs had end-of-run edges.yml mutations NOT gated by journal-mode).
- Implication: T-019's "paused-tier inert" conclusion needs reframing. T-019 measured ~Δ Sharpe 0.0000 vs T-002 on the OLD anchor (without the new paused edges). The new paused edges weren't being loaded at all, NOT producing 0 trades through soft-pause. T-020's per-edge isolation used `exact_edge_ids` so it bypassed this and correctly showed 5/5 generate trades at full weight.
- A's current canon (28cfa38f) IS the production state on the NEW anchor: 5 paused edges loaded, soft-pause applies 0.25× weight, they contribute trades, lifting Q1 Sharpe by +0.154. This is the real measurement going forward.
- Forward action: standardize on A's anchor as the canonical one (it reflects post-T-014/T-016/T-017/T-018 production reality). Re-save anchor in director + B worktrees via `python -m scripts.run_isolated --save-anchor`. Per CLAUDE.md, --save-anchor is propose-first-equivalent since it changes governor state — director executes after explicit user nod.
- Open question: HOW did A's edges.yml get those 1,604 bytes? Auto-register-on-import shouldn't write to edges.yml. Possibly an end-of-run lifecycle mutation in a non-journal-mode run. Worth a brief code audit (~30 min) to find the mutation path.
- Resolved by: T-131 governor hygiene (anchor-vs-live proven canon-irrelevant bitwise; anchors write-protected; manifest policy) + T-133 follow-ups (all worktrees symlinked to the director's write-protected anchors; divergence class closed end-to-end). TASK_LEDGER: both `done` 2026-06-10. (triaged 2026-06-11)

### [HIGH → SUPERSEDED 2026-05-29] T-055e regime-conditional vol-target — CLEARS CLAUDE.md `[NN-SHARPE-CI]` gate; T-055b flag-flip now DEFENSIBLE (user-decision gate)
- Category: engine-completion / first T-055-series result to clear strict ci_low > 0
- 15 fresh arm1 backtests (EWMA + regime_aware) reusing T-055d arm0. 10/10 cells canon-stable.
- **Δ Sharpe = +0.549 with ci_low +0.047 (>0)** — first regime-conditional layer to clear the gate. ALL THREE headline metrics (Sharpe, CAGR, MDD) have ci_low > 0.
- **Progressive improvement T-055c → T-055d → T-055e**:
  - T-055c rolling: Δ +0.256, ci_low -0.140
  - T-055d EWMA: Δ +0.289, ci_low -0.046
  - T-055e regime+EWMA: **Δ +0.549, ci_low +0.047**
- **MDD improves in every single year** (+0.38 to +2.74pp range, +1.11pp mean, ci_low +0.68pp). Harvey-et-al-2018 defensive value finally showing up consistently.
- **2022 outlier (-0.997 Sharpe)** is the only per-year loss — regime-conditional over-degrosses in sustained bear, missing partial recoveries. Worst per-year loss in entire T-055 series. Cost of the policy's 2021/2024 wins.
- **2024 rescue preserved** (+1.564 vs T-055d +1.622) AND **2025 trap-elimination preserved** (-0.198 vs T-055d -0.128) — both T-055d wins survive the regime-conditional layer.
- **T-055b flag-flip is now defensible** per strict CLAUDE.md `[NN-SHARPE-CI]`. NOT autonomously recommended (Engine B propose-first). Director surfaces to user-decision gate with full per-year evidence (2022 -0.997 cost included).
- Branch `feature/engine-b-vol-target-regime-conditional-t055e` pushed.
- Audit: `docs/Audit/engine_b_vol_target_regime_conditional_t055e_2026_05_23.md`.
- Superseded by: T-055g multiplier sweep (refuted on canonical substrate; no arm clears ci_low>0; 2022 sign-flipped) and T-055h 12-yr verify (Δ Sharpe -0.214; vol-target chapter CLOSED, `docs/Audit/vol_target_12yr_verify_t055h_2026_05_29.md`). TASK_LEDGER marks T-055e `superseded`; CURRENT_STATE.md lists the +0.549 "DEFENSIBLE" verdict as retired. Not current truth per the CLAUDE.md supersession rule. (triaged 2026-06-11)

### [MEDIUM → SUPERSEDED 2026-05-29] T-055d EWMA estimator A/B — EWMA strictly dominates rolling but ci_low still touches zero
- Category: engine-completion measurement / Moreira-Muir lift verification — EWMA alternative
- 15 fresh EWMA-arm backtests (arm0 OFF reused from T-055c); 10/10 cells canon-stable.
- **EWMA wins on every metric**: Δ Sharpe point +0.289 (vs rolling +0.256), ci_low -0.046 (vs -0.140; 67 % tighter), Δ MDD -0.03pp (vs rolling -0.62pp).
- **Key wins**: 2024 fragility rescue AMPLIFIED (+1.622 vs rolling +1.303) and **2025 vol-shock trap FIXED** (-0.128 vs rolling -0.942). The catastrophic outlier that drove T-055c's wide CI is gone under EWMA.
- **Trade-offs**: EWMA loses some 2021 bull lever-up (+0.289 vs +0.915) and gets 2022 bear WORSE (-0.594 vs -0.129) because the faster estimator misses partial recoveries.
- Verdict **MARGINAL** per strict CLAUDE.md `[NN-SHARPE-CI]`: ci_low(-0.046) still < 0; T-055b autonomous-recommend NOT cleared. **Director's call**: hold for T-055e (regime-conditional target) layered on EWMA, or surface to user with the +0.094 ci_low improvement evidence.
- Branch `feature/engine-b-vol-target-ewma-t055d` pushed.
- Audit: `docs/Audit/engine_b_vol_target_ewma_t055d_2026_05_22.md`.
- Superseded by: T-055h 12-yr verify closed the vol-target chapter (Δ Sharpe -0.214; `docs/Audit/vol_target_12yr_verify_t055h_2026_05_29.md`); the held T-055e follow-up ran and was itself refuted (T-055g/T-055h). TASK_LEDGER: T-055d `done`, chapter closed. (triaged 2026-06-11)

### [MEDIUM → SUPERSEDED 2026-05-29] T-055c A/B lift verification — MARGINAL verdict, T-055b flag-flip NOT YET recommended
- Category: engine-completion measurement / Moreira-Muir 2017 verification
- 30-backtest grid (3-rep × 5-yr × 2-arm) — 10/10 cells canon-stable.
- **Mean Sharpe lift: +0.256 point estimate (ABOVE Moreira-Muir +0.10-0.20 band) but ci_low = -0.140 (CROSSES ZERO)**. Per CLAUDE.md `[NN-SHARPE-CI]`: gate on ci_low, not point.
- Per-year variance huge: 2024 fragility-year RESCUED (+1.303), 2025 vol-shock TRAP (-0.942). Net MDD slightly worse (-0.62pp) driven by 2025 outlier.
- **Harness bug found mid-campaign**: `run_vol_target_arms_full.py` was patching `config/risk_settings.json` but mode_controller loads `config/risk_settings.{env}.json` → silent vol-target-disabled for first 4 arm1 runs. Diagnosed via offline scalar simulator, fixed, re-ran. Lesson: env-suffixed config files require env-suffixed patches.
- **Recommended follow-up before T-055b**: T-055d (EWMA λ=0.94 estimator) addresses the 2025 vol-shock failure mode. T-055e (regime-conditional target) addresses the late-cycle trap.
- Branch `feature/engine-b-vol-targeting-ab-t055c` pushed; director merges audit doc to main.
- Audit: `docs/Audit/engine_b_vol_targeting_ab_t055c_2026_05_22.md`.
- Superseded by: T-055d/T-055e follow-ups ran; chapter closed by T-055h 12-yr verify (vol-target CLOSED). TASK_LEDGER: T-055c `refuted`. (triaged 2026-06-11)

### [MEDIUM → RESOLVED 2026-05-29] Engine B portfolio-level vol-targeting LANDED (T-055; defense-first OFF, flag-flip gated on T-055b post full A/B)
- Category: engine completion / Moreira-Muir 2017 infrastructure
- `engines/engine_b_risk/vol_target.py` ships VolTargetConfig + compute_vol_scale + composer. Wired into `risk_engine.py` Path A (target_weight) AND Path B (ATR-risk) via the new `_compute_portfolio_vol_scalar()` helper. Reads from existing `self.portfolio.history` (same source as drawdown kill switch — no new state plumbing).
- **Defense-first default**: `portfolio_vol_target_enabled=False` in `config/risk_settings.json`. Determinism gate verified: single-rep Q1 canon md5 = `182af6a1240da35055f716ef9dfcd333` — bitwise identical to T-019 clean-main reference.
- **Hard constraints met**: does NOT override kill-switch / drawdown-halt (those short-circuit before scalar is applied); no look-ahead (realized vol uses snapshots already in history); 12 new tests pass + 25 existing Engine B tests still pass.
- **A/B Q1 smoke (T-055)**: ARM_OFF and ARM_ON both produced canon-identical trades.csv. This is BY DESIGN — Q1 (~62 trading days) is below the 60-day warmup gate; the scalar barely fires. The smoke validates wiring/determinism, NOT Sharpe lift.
- **Sharpe lift validation deferred to T-055c** (full 3-rep × 5-yr × 2-arm = 30-run grid, ~6 hr wall). Expected lift per Moreira-Muir 2017 + dive 2: +0.10-0.20 Sharpe. Bootstrap CI per CLAUDE.md 6th non-negotiable will be required there.
- Branch `feature/engine-b-vol-targeting` pushed; director merges after review per CLAUDE.md Engine B propose-first rule.
- Resolved by: infrastructure shipped (TASK_LEDGER T-055 `done`); the gated T-055b flag-flip question closed NEGATIVE via T-055g/T-055h (vol-target chapter CLOSED on 12-yr; flag stays OFF). (triaged 2026-06-11)

### [HIGH → RESOLVED 2026-05-25] T-057b verification — confidence-gate lift COLLAPSES on extended substrate; flag-flip NOT recommended
- Category: engine-completion verification / substrate-conditional lift falsified
- Cloud campaign: 50/50 cells succeeded (2 arms × 5 yrs × 5 reps). T-057's +0.793 Sharpe lift on Alpaca-only substrate REVERSES to **Δ -0.075** on the extended Stooq+Alpaca substrate.
- ci_low(Δ Sharpe): iid -0.532, block-bootstrap (5-yr) -1.154. **Both fail CLAUDE.md `[NN-SHARPE-CI]` strict gate.**
- **Per-year pattern reveals regime dependency**: gate helps when OFF is weak (2021 +0.72, 2024 +1.43) but HURTS when OFF is strong (2022 -1.79, 2023 -1.13). 3 of 5 years remain consistent-sign vs original T-057; 2 of 5 reverse sign (2022, 2023 — both years where extended substrate's stronger OFF baseline left less room for the gate).
- **MBL Gate-0 also FAILS**: 5-yr window insufficient for SR=1.0 lift claim at N=230 trials (needs 10.88 yr). Maximum clearable SR on this design: 1.475.
- **3 of 10 cells show 1-rep determinism drift** (arm0_off/2021, arm2_n3/2022, arm2_n3/2024). The 5-rep design eliminated T-057's original 2021 arm2_n3 drift but surfaced 3 new cells — within-container module-global drift, worth a T-057c-determinism-investigation follow-up.
- **Recommendation: DO NOT flip `confidence_gate.enabled=True`.** Stays False on main pending: (a) regime-conditional confidence gate (mirror T-055e pattern), (b) 11+ yr backtest window to clear MBL.
- Lessons-learned pattern: SECOND time a positive lift has reversed sign on substrate change (vol-targeting series + confidence-gate series). ANY positive lift must be substrate-verified BEFORE production-recommend.
- Audit: `docs/Audit/confidence_gated_flag_flip_t057b_2026_05_24.md`.
- Resolved by: recommendation adopted — flag stays False; T-053b 12-yr re-verify REFUTED T-057 definitively (TASK_LEDGER T-057b `refuted`, T-053b `done`, `docs/Audit/multi_year_window_harness_t053b_2026_05_25.md`); determinism follow-up closed by T-057c-det + T-057c-fp-followup. CURRENT_STATE.md lists T-057 as refuted. (triaged 2026-06-11)

### [LOW → RESOLVED 2026-05-23] Dead-branches scan came back clean
- Category: dead-code (sentinel)
- Files: engines/ (in-scope), core/, scripts/, tests/
- AST scan for `if False:` / `if 0:` / unreachable-after-return found zero violations across 436 .py files. Good sign; previous cleanup work has held up. No action needed.
- Resolved by: clean-scan sentinel — the entry's own text states "No action needed". (triaged 2026-06-11)

### [HIGH → RESOLVED 2026-05-12] Engine D production `hunt()` does NOT pass `ticker=` to `compute_all_features` — foundry_feature gene type has been a dead-letter office for the entire project arc
- Category: structural plumbing failure / engine integration
- Surfaced 2026-05-12 evening by Agent B during T-038-CONT vectorization investigation. Empirical: production hunt() on 53 tickers × 1yr completes in 20.5 sec emitting 3 candidates; the smoke's 65min silent CPU was in a DIFFERENT, still-unprofiled code path.
- **Cascade impact**: T-022 (gene encoding extension), T-023 (Gate 1 caching), T-024 (seed enrichment), T-038-CONT (vectorization), T-052 (4 regime features) all share this dead-letter destiny until the wiring fix lands. The "Foundry features invisible to GA gene encoding" diagnosis from 2026-05-11 was correct but located in the wrong layer — gene encoding was fine; the FEATURE COMPUTE in production was the gap.
- **Reframes Engine D history**: T-021's "all 3 candidates were rsi_bounce_v1 mutations" was structural plumbing failure, not signal weakness. T-025's 30/30 Gate 1 kill rate was the same dead-letter pattern. T-026 BLOCKED on stale composites masked the wiring issue.
- Forward action: T-054 dispatch in flight (Agent A as of 2026-05-12 LATE). Single likely-1-line fix in `engines/engine_d_discovery/discovery.py` unblocks ~30+ hr of prior agent investment.
- Discipline implication: parallels the cockpit metrics-pipeline bug pattern — silent structural gap masked as functional weakness. **Worth a broader dead-letter audit across the codebase** (any registered-but-never-invoked feature/method/config flag). See newly-flagged MEDIUM entry below.
- Resolved by: T-054 production hunt() ticker= wiring fix (TASK_LEDGER `done` 2026-05-12; audit `production_hunt_ticker_wiring_postfix_2026_05_12.json`), unblocking the T-022/23/24/38/52 cascade. (triaged 2026-06-11)

### [HIGH → RESOLVED 2026-05-12 by T-043 ship + flag-flip] Lifecycle gauntlet was asymmetric — strict on entry (Gate 6 FF5+Mom α t > 2), loose on retirement (raw Sharpe only)
- Category: governance / lifecycle policy
- T-043 (merged 219648b 2026-05-12) added `engines/engine_f_governance/factor_alpha_gate.py` — symmetric retirement gate matching Discovery Gate 6.
- Re-evaluation on T-035/T-036 cockpit-fixed trade logs: **6 of 7 evaluated edges fire** (gap_fill, volume_anomaly, value_book_to_market, accruals_inv_sloan, value_earnings_yield, accruals_inv_asset_growth retire; STR keeps as UNIFORMLY NOISY).
- `factor_alpha_enabled` flag flipped True in commit b45f829 per user explicit approval. Next live discovery cycle writes retirement decisions to lifecycle journal; user applies via journal_apply.
- gap_fill_v1 + volume_anomaly_v1 fire on **ci_low alone** (point -0.93 above -2.0 threshold; ci_low -3.9/-4.0). Textbook CLAUDE.md 6th non-negotiable working as designed.
- Resolved by: T-043 ship (commit 219648b) + `factor_alpha_enabled` flag-flip (commit b45f829), as recorded in-entry. NOTE: a 2026-06-04 engine-auditor finding (active HIGH in this file) later found the gate INERT on the production lifecycle call path (`factors=` never supplied) — that residual is tracked there, not here. (triaged 2026-06-11)

### [MEDIUM → RESOLVED 2026-05-12] Lifecycle gauntlet doesn't check factor-adjusted α — edges with positive raw PnL but significantly negative factor-adjusted α stay active
- Category: Engine F autonomous-decision gap / lifecycle retirement scope
- First flagged: 2026-05-11 by director-side threshold-calibration audit (`docs/Audit/factor_decomp_threshold_calibration_2026_05_11.md`).
- The `lifecycle_manager.py:_check_retirement` gate (line 655+) uses raw Sharpe-vs-benchmark with CI-aware reading (T-010's update). It catches edges with negative raw PnL/Sharpe. But it does NOT check factor-adjusted α.
- Concrete miss: `value_book_to_market_v1` has +$2,082 raw PnL over 5 years but FF5+Mom α = -2.20% / t = -2.60 (significantly negative idiosyncratic α). It's winning ONLY by buying Mkt+Mom factor exposure that factor ETFs sell cheaper. Lifecycle keeps it active despite the structural-evidence retirement case.
- Future T-026-or-similar dispatch: extend the lifecycle gauntlet's retirement gate to ALSO check factor-adjusted α (HAC t < -2 OR α ci_low < some-negative-threshold). Would catch the value/accruals cluster cleanly. Engine F change — propose-first per CLAUDE.md interpretation since it changes autonomous decision logic; spec needed before dispatch.
- Note: lifecycle hasn't fired on substrate-honest data yet (`data/governor/decision_diary.jsonl` only shows measurement_run entries through 2026-05-10, no lifecycle decisions). So the 3 raw-PnL-negative edges (value_earnings_yield, accruals_inv_sloan, accruals_inv_asset_growth) would auto-retire on the next lifecycle cycle that runs on substrate-honest. Value_book_to_market would stay alive without the factor-adjusted gate.
- Resolved by: T-043 shipped `engines/engine_f_governance/factor_alpha_gate.py` (symmetric FF5+Mom retirement gate, commit 219648b; flag flipped b45f829) — exactly the extension this entry requested; value_book_to_market_v1 is among the 6/7 firing edges. NOTE: the gate is currently inert on the production call path (`factors=` never supplied) — tracked as an active HIGH entry (2026-06-04) in this file. (triaged 2026-06-11)

### [HIGH → RESOLVED 2026-05-12] Engine D gene encoding is single-archetype — Discovery cannot emit candidates from expanded Foundry vocabulary
- Category: Engine D structural / autonomous-discovery gap
- First flagged: 2026-05-11 by T-2026-05-10-021 (first-ever Discovery cycle on substrate-honest). All 3 candidates were `rsi_bounce_v1` mutations. The post-T-006 Foundry features + post-T-014 calendar features (mom_12_1, mom_6_1, vol_regime, ma_cross, dist_52w_high, drawdown, hyg_lqd_spread, FOMC drift, sell-in-May, etc.) are NOT REACHABLE by the GA's gene encoding.
- Implication: vocabulary expansion (T-006, T-013, T-014) delivered zero benefit to Discovery's autonomous candidate-search until gene encoding is extended. **This is the primary structural blocker for the engines-first lift path.** Highest-leverage Engine D work going forward.
- Forward action: dispatch Engine D gene-encoding extension (next dispatch, ~6-10 hr Engine D autonomy lane).
- Resolved by: T-022 gene-encoding extension + T-054 production hunt() `ticker=` wiring fix (TASK_LEDGER T-054 `done` — the actual blocking layer). The 2026-06-04 engine-auditor entry in this file documents the now-expanded GA vocabulary (macro/behavioral/regime + short/market_neutral directions). (triaged 2026-06-11)

### [HIGH → SUPERSEDED 2026-05-11] Paused-tier edge expansion is INERT against the active-edge-dominated ensemble — Discovery cycle is the only lift mechanism for new edges
- Category: alpha mechanism / forward-path-bottleneck
- First flagged: 2026-05-10 by T-019 substrate-honest post-edge-expansion measurement. Δ Sharpe = 0.0000 in BOTH arms vs T-002. Bit-identical canon md5s in 15/15 cells per arm. The 5 new paused edges from 2026-05-09 (T-014 calendar features, T-016 momentum × 3, T-017 pairs MA/V, T-018 dividend init) contributed **zero trades** over 5-year substrate-honest — while pre-existing `news_sentiment_edge_v1` at the same 0.25× soft-pause weight produced 451 trades. Infrastructure isn't the filter; signal density at the substrate-honest scale is.
- Implication: today's edge-expansion track delivered zero substrate-honest alpha. Paused parking provides "post-pause revival evidence" capability — NOT a path to alpha contribution while still paused. **The mechanism for converting today's inventory into headline lift is Discovery's substrate-honest gauntlet (Phase 2.10 + Gates 7/8) promoting edges to `status='active'`.**
- Forward action: dispatch a Discovery cycle on substrate-honest data; let the gauntlet validate which (if any) of the new paused edges deserve promotion. Adding MORE paused edges is wasted effort until the existing inventory's gauntlet outcome is known.
- Superseded by: the 2026-05-11 worktree-anchor investigation — T-019 ran against a stale anchor that never loaded the 5 new paused edges (NOT soft-pause producing 0 trades); on the canonical anchor they contribute trades (+0.154 Q1 Sharpe). Anchor-divergence class later closed by T-131/T-133. (triaged 2026-06-11)

### [HIGH → RESOLVED 2026-05-12 (RE-CORRECTED BY T-035)] The substrate-honest baseline is 0.598, not 0.270
- Category: measurement integrity / canonical baseline
- 2026-05-12 update: T-2026-05-12-035 re-measured T-002 Arm 1 with the cockpit metrics-pipeline fix (T-034) applied. **Corrected mean Arm 1 Sharpe = 0.598** (vs T-002 reported 0.270, Δ +0.328). The shift is from bug-correction, not substrate change.
- The cockpit bug was bi-directional: winning years inflated (peak_equity is monotone non-decreasing, lower variance than real equity; the metric reader was reading peak-as-equity, inflating Sharpe) and losing years zeroed (peak stays at starting capital while real equity falls → flat equity read → Sharpe ≈ 0). Director's prediction "barely fires in small-MDD cells" was REFUTED.
- Per-year corrected | T-002 → T-035: 2021 0.413 → **1.791** | 2022 0.116 → **0.294** | 2023 0.261 → **1.221** | 2024 0.236 → **-0.613** | 2025 0.325 → **0.297** | mean 0.270 → **0.598**.
- **No single year clears `ci_low > 0`** even at corrected level. Per CLAUDE.md 6th non-negotiable: 0.598 mean Sharpe is better than 0.270 but the strategy is **bull-conditional with material 2024-style downside** that was previously hidden.
- All prior bear-year Sharpe-bearing audits remain SUSPECT until re-measured: T-002 Arm 2, T-019 paused-tier-inert, T-029 per-regime decomp, T-020 per-edge isolation, F6 multi-year, T-030 STR. T-036 (in flight) takes highest-priority subset (STR + per-regime adverse cells).
- The "0.9154 surviving-6 contaminated" finding (below, retained for history) is still correct: that was the zero-trade-regression bug, NOT the cockpit bug. They are two distinct measurement-integrity issues; both retract their respective headlines.
- Resolved by: T-035 metrics-pipeline fix + re-measurement (TASK_LEDGER `done` 2026-05-12). The 0.598 figure is itself now historical — current baselines per CURRENT_STATE.md: ~0.81 (12-yr, not formally validated) and 0.237 (26-yr clean arm0, canon 529e5520). Do not quote 0.598 as current. (triaged 2026-06-11)

### [HIGH → RESOLVED-AS-CONTAMINATED 2026-05-09 (historical, see entry above for the corrected 0.598 baseline as of 2026-05-12)] The 0.9154 surviving-6 result was contaminated by the zero-trade regression
- Category: measurement integrity / superseded headlines
- First flagged: 2026-05-09 evening by dev review at `docs/Sessions/Other-dev-opinion/05-09-26.md`. The C-collapses-1 surviving-6 mean Sharpe 0.9154 (PARTIAL bucket, basis for the "6-edge surviving set" narrative) was almost certainly measured during the 2026-05-07 zero-trade-regression window before the bug was caught. **It is RETRACTED.**
- The honest baseline going forward is the substrate-honest two-arm result T-002 (May 9): **Arm 1 mean Sharpe 0.2702 with bootstrap 95% CI [-0.383, +0.771] — `ci_low` includes zero.** Arm 2 (HMM ON) at 0.294, Δ +0.024, NEUTRAL bucket per pre-commit. **(SUPERSEDED 2026-05-12 by T-035 corrected 0.598 — see entry above.)**
- Compounding evidence: T-004 factor-decomp on the same trade logs found 0/6 edges have positive factor-adjusted α at t > 2; 4/6 have *significantly negative* factor-adjusted α (t between -2.6 and -5.7). The load-bearing alpha (`volume_anomaly_v1`) is GENUINELY NOISY at t = 0.83, R² = 0.04. (Factor decomp uses real equity returns, not the buggy metric — so this finding is INDEPENDENT of the cockpit bug and remains valid.)
- Implication: the project now operates against the **0.598** baseline (corrected 2026-05-12) as the comparison point for whether engine completion delivers projected lift.
- Forward path: engines-first directive anchored. Three parallel tracks (engine completion, edge expansion, defensive layer), all gated on engine completion before Moonshot/AI evaluation.
- Resolved by: retraction recorded in-entry; superseded chain continues in the T-035 entry above. (triaged 2026-06-11)

### [HIGH → SUPERSEDED 2026-05-12] Foundation Gate baseline (mean Sharpe 1.296) was a substrate artifact — universe-aware rerun lands 0.507 (−0.789, −61%)
- Engine: data_manager (pre-2026-05-09 the survivorship-bias-aware loader was unwired) + orchestration (ModeController defaulted to the static 109-ticker config) + Engine A (edges were tuned and validated against the static-substrate Sharpes)
- First flagged: 2026-05-09 — F6 finding from the dev-opinion consolidated audit (the 115-name static config was identified as a load-bearing assumption hiding under every prior Sharpe headline). The universe loader (`engines/data_manager/universe.py`) was built 2026-04-24 but never wired into ModeController, so every measurement campaign through 2026-05-08 ran on the static substrate.
- Wiring shipped: `f6-universe-loader-wire` branch, commit `69006fb`. New `engines/data_manager/universe_resolver.py::resolve_universe` is opt-in via `use_historical_universe` config flag (default false to preserve prior measurement reproducibility) or `--use-historical-universe` CLI flag on `scripts/run_multi_year`. 15 resolver unit tests pass; 40 existing universe.py tests pass.
- Verdict: COLLAPSES. See full report `docs/Measurements/2026-05/universe_aware_verdict_2026_05_09.md`. Per-year deltas: 2021 1.666→0.862 (−0.804), 2022 0.583→−0.321 (−0.904), 2023 1.387→1.292 (−0.095), 2024 1.890→0.268 (−1.622), 2025 0.954→0.436 (−0.518). 4 of 5 years collapse far outside the noise band; 2023 alone holds together. Mean clears 0.5 by 0.0074 — cosmetic rather than meaningful.
- Implication: Path 1 ship is not viable as previously framed. The kill thesis suspended by the 2026-04-30 Foundation Gate pass is re-engaged on the universe-aware substrate. Engine A edges tuned against the static substrate need re-validation under universe-aware geometry before any per-edge Sharpe number is treated as honest. ~~The 26-54 missing-CSV delisted names per year (FRC, DISCA, ATVI, etc.) remain unincluded — adding them would push deeper into COLLAPSES, so the measured 0.507 is an upper bound.~~ **Update 2026-05-08:** the missing-CSV gap is now closed (48/48 = 100% of legitimate names sourced via Alpaca; see `missing_csv_closure_2026_05_08.md`). The 0.507 figure becomes a re-measurable number, not an upper bound, as soon as the zero-trade regression (new HIGH item above) is fixed.
- Honest scope: the wiring is a clean fix and lands as a Pareto improvement to the substrate (default behavior preserved, opt-in path validated, deterministic). The COLLAPSES verdict is an information win, not a project-breaking finding — it tells us where to focus next: edge-level re-validation, regime-conditional analysis of why 2023 held, and the remaining missing-CSV names.
- Next: (1) default `use_historical_universe: true` for measurement campaigns going forward, (2) re-run the Discovery gauntlet on universe-aware substrate, ~~(3) populate the missing CSVs via `scripts/fetch_universe.py`,~~ **(3) DONE 2026-05-08** — `scripts/fetch_missing_delisted.py` closed the 48-name gap, (4) re-evaluate which alpha generators survive in 2023 vs. the others.
- Superseded by: the zero-trade-regression fix + T-035 cockpit-metrics correction re-based the number (0.507 → 0.598), and the substrate was later canonicalized (T-081/T-082) with deeper-window baselines (12-yr ~0.81, 26-yr 0.237 per CURRENT_STATE.md). The COLLAPSES verdict stands historically; none of this entry's numbers are current truth. (triaged 2026-06-11)

### [HIGH → RESOLVED 2026-05-08] Backtests produce zero trades since 2026-05-07 evening — every isolated run lands trades_canon_md5 = `d41d8cd9...` (empty file)
- **RESOLVED 2026-05-08:** root cause was `EarningsVolEdge` raising `TypeError: Cannot compare tz-naive and tz-aware timestamps` — silently swallowed by `backtest_controller.py:389` bare-except. Fix: tz-strip in yfinance cache (commit `4b7a14e`). The bug class is closed by T-005 narrow-except in `backtest_controller.py:389-405` (commit `129c7ba`, merged `4aa634e`); programmer errors now propagate so the next regression of this shape surfaces immediately. Also swept in T-011 (Engine A, 7 sites) and T-012 (Engine B drawdown-halt). Bonus audit at `docs/Audit/bare_except_audit_2026_05_08.md` flagged 188 broader sites; 7 highest-impact closed today.
- Resolved by: commits 4b7a14e (tz-strip fix) + 129c7ba/4aa634e (T-005 narrow-except), as recorded in-entry. (triaged 2026-06-11)

### [HIGH — historical context only] Original symptom report from 2026-05-08 (pre-fix):
- Category: governor-state regression / measurement gating
- First flagged: 2026-05-08 during the missing-CSV closure work. The closure was complete (48/48 sourced, 100% of legitimate names) but the post-closure substrate-honest re-measurement returned Sharpe 0.0 with zero trades. A static-substrate repro yielded the same result. A code-only rollback to commit `7d54de3` (last commit before the 2026-05-07 evening regression window) also yielded zero trades, ruling out the engine/orchestration trees as the cause.
- Last trade-producing run in `data/trade_logs/`: `35e2f3dd-49e9-45bd-b72f-828efba624a7` at 2026-05-07 01:39 (Sharpe −0.107, 10,581 trade rows). Every subsequent isolated run is empty.
- Bisect: at code-state `7d54de3` (post-F4-merge, pre-F11-phase-2) — 0 trades. At code-state `1085069` (parent of the F4-merge `cae2002`, with composer.py moved aside) — also 0 trades. So the cause is not in any commit since the last good run; it's purely in state restored by `isolated()` from `data/governor/_isolated_anchor/`. Cross-reference: a note in `project_engine_c_f4_closed_2026_05_07.md` at the time of the F4 merge flagged "incomplete worktree governor state" producing zero trades — that state propagated into the parent repo at 2026-05-07 01:49 (the timestamp on `_isolated_anchor/edges.yml`).
- The anchor's `edge_weights.json` (last modified 2026-05-06) lacks weight entries for the 4 active V/Q/A edges (`value_earnings_yield_v1`, `value_book_to_market_v1`, `accruals_inv_sloan_v1`, `accruals_inv_asset_growth_v1`); if any recent governor change started reading missing entries as 0.0 instead of defaulting to 1.0, the V/Q/A edges would silently abstain. This is the most likely root cause and the first thing to check.
- Implication: ALL measurement work done after 2026-05-07 01:39 needs verification — anything claiming a Sharpe number without a trades.csv with >1 line is reading stale results, not measuring current code. The substrate-honest re-measurement closing the 0.5074 upper bound is blocked on this fix.
- Next: (1) check `_isolated_anchor/edge_weights.json` first — restore weights for the 4 V/Q/A active edges. (2) If that doesn't unblock, bisect among the 4 anchor files (`edges.yml`, `edge_weights.json`, `lifecycle_history.csv`, `regime_edge_performance.json`) by restoring each from a pre-2026-05-07 trade_log's `engine_versions.json` snapshot. (3) Verify with a 1-year static-substrate smoke producing ~0.27 Sharpe / ~13k trades. (4) Then re-anchor and re-run the 5-year substrate-honest measurement against the now-closed missing-CSV gap. See `docs/Measurements/2026-05/missing_csv_closure_2026_05_08.md` for the full debug trail (3 forward repros + 2 code-bisect rollbacks all confirming state-side cause).
- Resolved by: the same fix as the entry above; kept as historical context only per its own header. (triaged 2026-06-11)

### [MEDIUM → RESOLVED 2026-04-27] Lifecycle audit-trail / registry-state divergence detection missing (2026-04-25)
- Engine: F (Governance)
- Resolved: 2026-04-27
- Description: `LifecycleManager._audit_registry_divergence_check()` was shipped as part of "Phase α v3" (committed before 2026-04-27 session). At the top of `evaluate()`, it reads `lifecycle_history.csv`, extracts the most recent `new_status` per edge via `groupby("edge_id").last()`, then compares against the current registry status in `edges.yml`. Any disagreement logs a `WARNING` with edge_id, audit_trail value, registry value, and a bug-class label (`status_reverted` or `missing_from_registry`). The check is wrapped in `try/except` so it cannot break the lifecycle loop — observability only, not gating. 6 unit tests in `tests/test_lifecycle_manager.py` cover: no-op on empty history, no-op when audit and registry agree, flags status_reverted, flags missing_from_registry, uses most-recent-event correctly, runs silently when evaluate() is called with divergence present.
- See: `engines/engine_f_governance/lifecycle_manager.py::_audit_registry_divergence_check` (lines 357-449), `tests/test_lifecycle_manager.py` lines 292-420.

### [MEDIUM → RESOLVED 2026-04-27] Engine D's GA gene vocabulary searches a strip-mined space (2026-04-24)
- Engine: D (Discovery)
- Resolved: 2026-04-27
- Description: `CompositeEdge` now evaluates `"macro"` (10% probability — T10Y2Y yield curve, VIX level, UNRATE unemployment delta) and `"earnings"` (5% — EPS surprise % look-back) gene types. Both use lazy instance-level caching. Gene vocabulary weights: technical 40%→35%, regime 10%→5%, fundamental 15%→10%. GA now discovers macro-conditional and earnings-event combinations.
- See: commit 45abf0e, `tests/test_composite_edge_macro_earnings.py`.

### [HIGH → RESOLVED 2026-04-25] EdgeRegistry.ensure() silently overrode lifecycle status (2026-04-25)
- Engine: A (EdgeRegistry, used by F's lifecycle)
- Status: **resolved 2026-04-25** — `ensure()` write-protects `status` per edges.yml Write Contract; `tests/test_edge_registry.py` is the regression check
- Resolved: 2026-04-25
- Description: Auto-register-on-import code (`momentum_edge.py:64`, `momentum_factor_edge.py:113`) called `EdgeRegistry().ensure(EdgeSpec(..., status="active"))`. Pre-fix `ensure()` had `if spec.status: s.status = spec.status` — the comment claimed "keep status as-is unless provided" but `EdgeSpec.status` defaults to `"active"` so callers always provided it. Effect: every backtest startup imported `momentum_edge.py` → reverted any lifecycle-applied pause/retire on `momentum_edge_v1` back to `active`. Visible only as repeated identical pause events in `lifecycle_history.csv` across runs. `atr_breakout_v1` escaped because `atr_breakout.py` has no auto-register block, which is why the "first autonomous pause" finding from 2026-04-24 felt real (it was — for atr_breakout). Discovered today via the methodology rule "bitwise-identical canon md5 when expecting change is diagnostic evidence."
- Fix: `EdgeRegistry.ensure()` now write-protects `status` for existing specs, per the `edges.yml` Write Contract documented in `PROJECT_CONTEXT.md` ("F writes: status field changes — neither engine deletes the other's fields"). Added `tests/test_edge_registry.py` with 12 tests including `test_repro_momentum_edge_import_does_not_revive_paused` as a permanent regression check.
- See: `memory/project_registry_status_stomp_bug_2026_04_25.md`, `docs/State/lessons_learned.md` 2026-04-25 entry, `tests/test_edge_registry.py`.

---

## Archived (older than 90 days)

When resolved items pass 90 days, move them here. Keep this section 
trimmed — if it grows beyond ~50 items, archive the oldest to 
`docs/Archive/audits/health_check_resolved_<year>.md`.

*No archived findings yet.*

---

## Severity guide

- **HIGH**: Actively breaks things or causes silent harm. Examples: 
  broken imports still being called, deprecated paths in active use, 
  bugs that produce wrong outputs, code that bypasses charter 
  boundaries in ways that affect runtime behavior.
- **MEDIUM**: Structural debt that doesn't break the system today 
  but compounds. Examples: god classes (>500 lines), duplicate 
  implementations, oversized functions (>200 lines), missing test 
  coverage on critical paths, charter drift that hasn't yet caused 
  visible problems.
- **LOW**: Hygiene issues. Examples: stale TODOs (>90 days), unused 
  imports, empty test stubs, formatting inconsistencies, outdated 
  comments.

## Format

Findings appended by subagents follow one of two formats:

**From engine-auditor:**
```
### [SEVERITY] <one-line summary>
- Engine: <A/B/C/D/E/F>
- First flagged: <YYYY-MM-DD>
- Status: not started
- Description: <what's wrong>
- Charter reference: <quote or section from engine_charters.md>
- Recommended next step: <specific action>
```

**From code-health:**
```
### [SEVERITY] <one-line summary>
- Category: <duplicate/god-class/dead-code/stale-todo/other>
- Files: <path(s)>
- First flagged: <YYYY-MM-DD>
- Status: not started
- Recommended next step: <specific action>
```

When a finding is resolved, move the entry to the Resolved section 
and add a `- Resolved: <YYYY-MM-DD>` line.

**Anchors (HIGH rows; `doc_lint` check 10, since 2026-10-01):** a HIGH row
quotes the line that WITNESSES its defect, one bullet per line:
```
- Anchor: `path/to/file.py:123` contains `text on that line while the defect exists` — optional note
```
Pick text that DISAPPEARS when the defect is fixed — distinctive, not
generic (`return 1` is a poor witness; a docstring can repeat it). When
no single line witnesses the defect, write `- Anchor: none — <why>`.
`doc_lint` fails while an open HIGH row's anchored line no longer
contains its text, and the failure names the fix: **close the row**
(the defect is fixed), or **deliberately update the anchor** (the line
only moved — the lint names where the same text now is, which is a
lead to confirm, not proof). Matching is an exact substring of the one
cited line and is never widened. HIGH rows first flagged on/after
2026-10-01 without an anchor line WARN; older rows are grandfathered.
---

## Code-health scan 2026-05-06 — post-V/Q/A merge (code-health subagent)

Scope: Engine A (6 new SimFin V/Q/A edges + signal_processor + fill_share_capper),
Engine E (HMM panel + cross_asset_confirm + transition_warning), Engine C
(HRP + sleeves), Engine D (gauntlet architectural fix), core/feature_foundry,
core/observability (net-new), engines/data_manager/fundamentals/simfin_adapter,
scripts/path_c_synthetic_compounder, scripts/run_multi_year, scripts/run_isolated.
Prior was tilted toward bare-except / silent-cache / dict-iteration patterns
because the past week surfaced 2 Path C bugs in those families.

Severity counts: HIGH 3 | MEDIUM 6 | LOW 4. Top-3 highest-impact below.

### [HIGH → RESOLVED 2026-05-06] Negative-equity ROIC silently zeros the denominator — distressed firms inflate to top-quintile rank
- Category: silent-correctness / signal-quality bug
- Files:
  - `engines/engine_a_alpha/edges/quality_roic_edge.py:87-88` (NEW edge, just shipped)
  - `scripts/path_c_synthetic_compounder.py:663-664` (Path C real-fundamentals composite)
- First flagged: 2026-05-06
- **Status: RESOLVED 2026-05-06.** Branch `vqa-edges-bugfixes` commit `6c9b4af`. Fix mirrors `value_book_to_market_edge`'s explicit `equity <= 0 → return None` in both `quality_roic_edge.compute_signals` and `path_c_synthetic_compounder.compute_composite_score_real`. Regression test `test_quality_roic_drops_negative_equity_ticker` synthesizes a negative-equity firm and asserts it is dropped from the cross-section before quintile selection. See audit `docs/Measurements/2026-05/vqa_edges_bugfix_2026_05_06.md`.
- Description: ROIC denominator is computed as
  `invested_capital = (equity if equity > 0 else 0.0) + (lt_debt if lt_debt > 0 else 0.0)`.
  A firm with negative equity (deeply distressed) thus has its equity component
  silently treated as 0, and ROIC = `NOPAT / lt_debt`. That denominator is small,
  so distressed firms can score a *very high* ROIC and end up in the top
  quintile of the long-only Quality factor — the opposite of what the academic
  factor (Asness-Frazzini-Pedersen "Quality Minus Junk") prescribes. Compare
  to `value_book_to_market_edge.py:76-78` four files away in the same package,
  which correctly drops negative-equity firms with an explicit `return None`
  and the comment "Negative-equity firms produce misleading signs for B/P".
  The same silent-zero pattern is duplicated in the Path C compounder's
  `compute_composite_score_real` at line 663, so any historical Path C
  result that scored a near-bankrupt firm into the top quintile is suspect.
  This was unflagged on the 2024 smoke test (canon `4ae83833f6d5a35a...`)
  because the prod 109-ticker universe is mostly mature mega-caps with
  positive equity — but the next universe expansion (Workstream H, growing
  past 109) increases the probability of a negative-equity name in the panel.
- Recommended next step: In both sites, return `None` (drop the ticker) when
  `equity is None or equity <= 0`. The contract should match
  `value_book_to_market_edge.py`'s explicit comment. Add a regression test in
  `tests/test_fundamentals_edges.py` with a synthetic negative-equity ticker
  asserting it is dropped from `quality_roic_v1`'s top-quintile.

### [HIGH → RESOLVED 2026-05-06] `top_quintile_long_signals` swallows ALL exceptions inside the score function — every new V/Q/A edge inherits the silent-bug pattern
- Category: bare-except / silent failure
- Files: `engines/engine_a_alpha/edges/_fundamentals_helpers.py:205-208`
- First flagged: 2026-05-06
- **Status: RESOLVED 2026-05-06.** Branch `vqa-edges-bugfixes` commit `6c9b4af`. The bare `except Exception` is replaced with two narrowed tuples — `_PROGRAMMER_ERRORS = (AttributeError, NameError, ImportError, SyntaxError, AssertionError)` re-raises so bugs surface, `_DATA_MISSING_ERRORS = (KeyError, IndexError, ValueError, ZeroDivisionError, TypeError)` is suppressed and DEBUG-logged with ticker + edge_id + exception type. Tests `test_helper_reraises_attribute_error_from_score_fn` and `test_helper_suppresses_value_error_from_score_fn` lock the contract. See audit `docs/Measurements/2026-05/vqa_edges_bugfix_2026_05_06.md`.
- Description: The shared helper that all 6 new SimFin V/Q/A edges use has a
  bare `except Exception: raw = None` around the per-ticker score callable.
  Programmer errors in any score function — `TypeError` from a bad pandas
  operation, `AttributeError` from a method-name typo, `KeyError` from a
  panel-column rename, `ImportError` from a moved helper — are caught
  identically to legitimate data-missing cases and quietly turn into "this
  ticker has no signal." All 6 edges (`value_earnings_yield_v1`,
  `value_book_to_market_v1`, `quality_roic_v1`, `quality_gross_profitability_v1`,
  `accruals_inv_sloan_v1`, `accruals_inv_asset_growth_v1`) share this code
  path. The 2024 smoke result showed all 6 firing — that result tells you
  the happy path works; it tells you nothing about whether the gauntlet of
  exception types are being silenced. This is the same failure mode the
  prior memory `project_gauntlet_consolidated_fix_2026_05_01` documents in
  Engine D (gates 1-6 hid 5 distinct bugs behind bare-excepts for weeks).
- Recommended next step: Narrow the catch to `except (KeyError,
  IndexError, ValueError, ZeroDivisionError) as exc:` (the legitimate
  data-shape exceptions a score_fn might raise on a sparse SimFin slice),
  log the exception class+message at DEBUG level when raw is None, and let
  `TypeError` / `AttributeError` / `ImportError` propagate. This is the
  single change that has the largest downside-prevention surface across
  the 6 new edges.

### [HIGH → RESOLVED 2026-05-06] All 6 new V/Q/A edge auto-register blocks swallow EdgeRegistry errors silently
- Category: bare-except / silent-state / status-stomp risk
- Files:
  - `engines/engine_a_alpha/edges/value_earnings_yield_edge.py:101-112`
  - `engines/engine_a_alpha/edges/value_book_to_market_edge.py:94-105`
  - `engines/engine_a_alpha/edges/quality_roic_edge.py:105-116`
  - `engines/engine_a_alpha/edges/quality_gross_profitability_edge.py:84-95`
  - `engines/engine_a_alpha/edges/accruals_inv_sloan_edge.py:100-111`
  - `engines/engine_a_alpha/edges/accruals_inv_asset_growth_edge.py:93-104`
- First flagged: 2026-05-06
- **Status: RESOLVED 2026-05-06.** Branch `vqa-edges-bugfixes` commit `6c9b4af`. All 6 auto-register blocks narrowed to `except (FileNotFoundError, PermissionError, OSError) as exc` with WARNING-level log. A future `EdgeSpec` schema-drift `TypeError` or registry-write `RuntimeError` now propagates so the AlphaEngine never loads an edge whose spec failed to install. Tests `test_auto_register_propagates_programmer_errors` (TypeError raised by mocked `ensure()` propagates on importlib.reload) and `test_auto_register_swallows_io_error` (FileNotFoundError degrades gracefully + WARNING log captured) lock the contract. See audit `docs/Measurements/2026-05/vqa_edges_bugfix_2026_05_06.md`.
- Description: Every new edge ends with the same pattern:
  ```python
  try:
      _reg = EdgeRegistry()
      _reg.ensure(EdgeSpec(... status="active"))
  except Exception:
      pass
  ```
  Memory entry `project_registry_status_stomp_bug_2026_04_25.md` documents that
  the EdgeRegistry's `ensure()` was previously stomping pause/retire decisions
  silently — exactly because callers (every edge module) auto-register at
  import. The 04-25 fix made `ensure()` write-protect status; OK. But the
  bare `except Exception: pass` in the call site means: if the registry file
  is locked (concurrent backtest in another worktree), corrupted, or a future
  schema change to `EdgeSpec` breaks the constructor, the 6 new edges will
  silently fail to register but the import will succeed. AlphaEngine will
  load them as classes, the lifecycle layer won't see the spec, and
  `EdgeRegistry.get_all_specs()` will return a registry that's missing 6
  edges. The lifecycle audit divergence check is the only thing that would
  catch this — and only if it runs on a corrupt-registry scenario.
- Recommended next step: Either narrow the catch to `except (FileNotFoundError,
  PermissionError, yaml.YAMLError) as exc: log.warning(f"... auto-register
  skipped: {type(exc).__name__}: {exc}")` so a missing data dir during test
  runs degrades gracefully but a programmer error fails loudly, OR move the
  auto-register to `EdgeRegistry`'s own scan-on-startup so the duplication
  goes away entirely. Latter is the structurally cleaner fix and aligns
  with the `EdgeRegistry` charter.

### [RESOLVED 2026-05-06] cross_asset_confirm.py archived — disabled-by-default, validation showed it as coincident-noise
- Category: dead-code / archive candidate
- Files (now archived): `Archive/engine_e_regime/cross_asset_confirm.py` (183 lines),
  `Archive/engine_e_regime/run_ws_c_smoke.py`
- First flagged: 2026-05-06
- Status: RESOLVED 2026-05-06 on branch `f1-lite-cac-archive`
- Resolution: Option (a) executed — `cross_asset_confirm.py` and
  `run_ws_c_smoke.py` moved via `git mv` to `Archive/engine_e_regime/`;
  `CrossAssetConfirmConfig` dataclass and call site removed from
  `regime_config.py` and `regime_detector.py`; `tests/test_ws_c_cross_asset.py`
  split — 17 feature tests retained, 12 confirmation-function tests dropped
  (~240 lines). The 3 Foundry features (hyg_lqd_spread, dxy_change_20d,
  vvix_or_proxy) STAY — VVIX-proxy was the lone salvageable signal (AUC 0.64).
  See `docs/Measurements/2026-05/cross_asset_confirm_archive_2026_05_06.md`.
- Verification: pytest passes (17 cross-asset feature tests + 80 broader
  regime tests); `RegimeConfig()` no longer has `cross_asset_confirm` attr;
  no production references remain outside `Archive/` and historical docs.

### [MEDIUM → RESOLVED 2026-05-07] `scripts/run_multi_year.py` per-year report assumes uniform rep counts — silent KeyError on heterogeneous failures
- Category: load-bearing harness fragility
- Files: `scripts/run_multi_year.py:77`, lines 84-106
- First flagged: 2026-05-06
- Status: RESOLVED via commit `7f30022`. `_format_markdown_report` now filters failed runs into a separate `failed` bucket before per-year iteration; uses defensive `.get()` for all rep-record fields; reports heterogeneous rep counts honestly (e.g. `reps=[1, 3] (heterogeneous)`); writes a dedicated `## Failed runs` section listing each failure's error trail; gracefully handles all-runs-failed case (was: `StopIteration` in `next(iter(by_year.values()))`). 6 new tests in `tests/test_run_multi_year_report.py` lock in the heterogeneous + all-failed + uniform paths.
- Description: At line 77 the formatter computes
  `len(next(iter(by_year.values())))` to print "N years × M reps". This
  assumes all years have identical rep counts. If a single (year, rep) pair
  errored out (handled at line 206-213 and skipped via `[r for r in results
  if r.get("ok")]` at line 222), the surviving by_year buckets can have
  different lengths and the printed total is misleading. Worse, if ALL reps
  for a year fail, that year is silently dropped from `by_year` entirely,
  meaning the markdown table would not show any FAIL row for that year —
  the report's per-year coverage decays without alerting the reader.
  Separately, line 96's determinism check `det_pass = (sharpe_range <= 0.02
  and canon_unique == 1)` computes `sharpe_range` over only non-None Sharpes
  but `canon_unique` over all reps — so if rep 2 errored out and produced
  `trades_canon_md5 = "(no run_id)"` while reps 1 and 3 produced identical
  canons, `canon_unique = 2` and the run is wrongly flagged FAIL. This is
  the file the user explicitly called out as "load-bearing" (multi-year
  measurement is currently running). The bug doesn't corrupt measurement,
  but it can silently misreport the determinism floor.
- Recommended next step: (a) include FAILED runs in `_format_markdown_report`
  with explicit "FAIL — error: ..." rows so cross-year coverage is visible;
  (b) compute total by `sum(len(reps) for reps in by_year.values())` instead
  of assuming uniformity; (c) compute canon_unique only over reps where
  `ok=True` and `run_id != "?"`. Add a small unit test with a synthetic
  results list mixing failed and successful runs to lock the expected
  report shape.

### [MEDIUM → RESOLVED 2026-05-07] Engine D Gates 2/4/5/6 still use bare `except Exception` — 5 of 6 gates can silently default to "skipped" or "passing"
- Category: bare-except / silent-failure persistence after a known-fix
- Files: `engines/engine_d_discovery/discovery.py:975-976` (Gate 2),
  `:1006-1009` (Gate 3 — has the partial fix that re-raises TypeError /
  AttributeError, this is the model), `:1026-1027` (Gate 4),
  `:1078-1079` (Gate 5), `:1114` (Gate 6 — same pattern), `:1183` (outer
  catch)
- First flagged: 2026-05-06
- Status: RESOLVED via Phase A task A3 (commit `2513676`). Gates 2, 4, 5,
  and the outer wrapper got the narrowed `(TypeError, AttributeError,
  NameError, AssertionError, ImportError)` re-raise pattern. Gate 5
  NaN-passes-the-gate bug specifically eliminated (NaN now FAILS Gate 5).
  Gate 4 None-threshold-bypass eliminated. Gate 6 default-True-on-
  exception flipped to default-False. 4 new tests in
  `tests/test_discovery_gate_remediation.py` cover the failure modes.
- Description: The gauntlet architectural fix landed 2026-05-02 fixed the
  measurement-geometry but kept the same bare-except shape around each
  gate's body. Gate 3 was retrofitted with `if isinstance(e, (TypeError,
  AttributeError)): raise` (lines 1007-1008) — which is exactly the right
  pattern. Gates 2, 4, 5, 6 did NOT receive the same patch. They still
  catch the broad `Exception`, print the type/name, and fall through to
  default values: Gate 2 leaves `survival_rate=0.0`; Gate 4 leaves
  `sig_p=1.0`; Gate 5 leaves `universe_b_sharpe=NaN`; Gate 6 leaves
  factor-alpha defaults. The downstream gate-pass logic varies — Gate 4
  treats `sig_p=1.0` as failing if a `significance_threshold` is set, but
  Gate 5's `universe_b_passed` logic treats NaN as passing. This means a
  silent crash in Gate 5 currently gives a free-pass to the universe-B
  transfer test — the same bug class that was already documented and
  resolved on 2026-04-28. The previous fix-pattern of "narrow the catch
  to `(KeyError, ValueError, RuntimeError)` and re-raise programmer
  errors" should be replicated to the other 4 gates.
- Recommended next step: Apply the same `if isinstance(e, (TypeError,
  AttributeError, ImportError)): raise` defensive promotion to gates 2,
  4, 5, 6 in discovery.py (plus the outer wrapper at line 1183). Or
  better: refactor each gate body into its own `_run_gate_N()` method
  with consistent error-handling — the 5 gate try-except blocks have
  drifted slightly which is its own reason to factor out the boilerplate.

### [RESOLVED 2026-05-07] Engine A imports Engine C optimizers — charter inversion (A→C)
- Category: charter inversion
- Files: `engines/engine_a_alpha/signal_processor.py` (was :229-231 — those imports no longer exist)
- First flagged: 2026-05-06
- Status: RESOLVED. The lazy `from engines.engine_c_portfolio.optimizers
  import HRPOptimizer, TurnoverPenalty` block in `signal_processor.__init__`
  was lifted as part of the C-engines-1 dispatch (commit `cae2002`). HRP
  composition now lives in `engines/engine_c_portfolio/composer.py` as
  `PortfolioComposer`, instantiated unconditionally in
  `engines/engine_a_alpha/alpha_engine.py:506`. SignalProcessor is pure
  edge-aggregation; the optimizer instantiation no longer crosses the A→C
  charter line.
- Remaining surface: `alpha_engine.py:61` imports `PortfolioComposer` and
  `PortfolioOptimizerSettings` from `engine_c_portfolio.composer`. This is
  the *correct* direction for a portfolio-composition service — A consumes
  a C-owned utility class via an explicit interface (compose / is_active),
  rather than instantiating raw optimizers and wiring them by hand. The
  charter language can be tightened to read "portfolio composers are
  C-owned services that A may consume via the composer.compose interface"
  rather than treating ANY A→C import as inversion.
- Verification (2026-05-07): `grep "engines.engine_c_portfolio" engines/engine_a_alpha/`
  returns only the alpha_engine.py:61 composer import; signal_processor
  has zero engine_c imports.

### [MEDIUM → PARTIALLY RESOLVED 2026-05-07] Engine A signal_processor approaching god-class threshold (715 LOC); fundamentals_helpers global cache adds another mutable singleton
- Category: god-class / mutable singleton
- Files: `engines/engine_a_alpha/signal_processor.py` (715 LOC),
  `engines/engine_a_alpha/edges/_fundamentals_helpers.py:43-44, 47-66`
- First flagged: 2026-05-06
- Status: not started
- Description: signal_processor.py grew from ~600 LOC pre-Phase-2.10d to
  715 LOC after fill_share_capper, HRP/turnover wiring, per-ticker
  metalearner, and tier-classifier integration. Still under the 1000-LOC
  hard threshold but worth flagging — the same accretion pattern documented
  in `pattern_debt_hotspots.md`. Adjacent finding: `_fundamentals_helpers.py`
  uses a module-global `_PANEL_CACHE` + `_PANEL_LOAD_FAILED` singleton with
  reset functions for tests. Per-process caching is reasonable for a
  10MB SimFin parquet, but the pattern is the same one that bit Path C's
  `fetch_prices` SPY-cache (a cache key that didn't include all required
  tickers). The current implementation caches the *whole panel* unconditionally,
  so the SPY-cache shape of bug isn't reproducible here — but the test-helper
  contract (`reset_panel_cache`, `set_panel`) means production code can
  observe a fixture-injected panel if a test forgets to reset, with no
  cache-key isolation. Same semantics as the Path C bug, different surface.
- Recommended next step: (a) For signal_processor.py: extract the HRP / turnover
  branch (lines 220-242) into a separate `_PortfolioCompositionLayer` class.
  Same pattern as the LifecycleManager extraction that "Held" per the
  hotspots memory. (b) For `_fundamentals_helpers.py`: replace the module-
  global with `functools.lru_cache(maxsize=1)` on a no-arg `_load_panel_cached()`
  function and a corresponding `_load_panel_cached.cache_clear()` for tests.
  Same effective behavior, no mutable globals, harder for tests to leak
  state into production.

### [MEDIUM → MITIGATED 2026-05-07] `_LAST_OVERLAY_DIAGS` module-global leaks between calls if `run_compounder_backtest` is invoked outside the wrapper
- Category: mutable global / leakage between runs
- Files: `scripts/path_c_synthetic_compounder.py:799, 967, 1295`
- First flagged: 2026-05-06
- Status: MITIGATED via Phase A task A2 (commit `86527f5` / fix
  `686dbfb`). The determinism harness's `isolated()` context now
  lazy-resets `_LAST_OVERLAY_DIAGS` (and 5 other module-level mutable
  globals) at session start. Measurement-determinism risk is closed.
  The architectural finding stands — the module-global itself remains;
  removing it via the recommended return-tuple refactor is still the
  proper fix.
- Description: `_LAST_OVERLAY_DIAGS` is a module-global list mutated inside
  `run_compounder_backtest` (line 967) whenever vol_overlay_enabled=True.
  The wrapper `_run_with_overlay_diagnostics` is the only function that
  CLEARS the global (lines 1277, 1291). Any caller that invokes
  `run_compounder_backtest(vol_overlay_enabled=True, ...)` directly — twice
  in the same process — will see the diagnostics from run-1 leaked into
  run-2's view of the global, since `.append()` is the only mutation. This
  is the same shape as the SPY-cache bug: a process-wide mutable state
  that an unsuspecting caller can be silently affected by. Currently only
  `main()` calls the wrapper, so it's latent; but path_c is in active
  iteration and a future ablation harness might hit this.
- Recommended next step: Pass diagnostics back through the return tuple
  (already a 3-tuple; making it a 4-tuple is straightforward) and remove
  `_LAST_OVERLAY_DIAGS` entirely. The wrapper exists only to hide the
  signature change — a deliberate workaround per its docstring. With the
  signature change, the wrapper goes away and the global goes away.

### [LOW → RESOLVED 2026-05-07] Stale TODO at robustness.py:303 — open since 2026-01-27 (~99 days)
- Category: stale-todo
- Files: `engines/engine_d_discovery/robustness.py:303`
- First flagged: 2026-05-06
- Status: RESOLVED via Phase A task A3 (commit `2513676`).
  `original_sharpe_percentile` now computes the percentile of actual
  Sharpe within the synthetic null distribution by calling
  `strategy_func({"SYTH": df})` once on historical data; falls back to
  50.0 if strategy_func chokes.
- Description: `# TODO: Compare real result to these distribution` set to
  `"original_sharpe_percentile": 0.0` for every PBO result. Git blame:
  cb61f4f8, 2026-01-27. Older than the 90-day stale threshold. The PBO
  output dict has the placeholder field but no consumer ever reads
  `original_sharpe_percentile` (grep across repo: 0 hits outside this
  line). The TODO is noting that the bootstrapped distribution is
  computed but the actual percentile of the live result against that
  distribution isn't returned. Either implement (1 line:
  `np.mean(self._sharpe_distribution < actual_sharpe)`) or delete the
  field from the dict.
- Recommended next step: One-line fix — either compute the percentile
  inline, or delete the field. Don't leave the TODO open another quarter.

### [LOW] `engines/engine_c_portfolio/sleeves/` is a documented design artifact with zero consumers
- Category: design artifact / disable-on-arrival
- Files: `engines/engine_c_portfolio/sleeves/sleeve_base.py` (151 LOC),
  `engines/engine_c_portfolio/sleeves/__init__.py` (26 LOC)
- First flagged: 2026-05-06
- Status: not started
- Description: Both files document themselves as DESIGN ARTIFACTS — the
  module docstrings explicitly say "DESIGN ARTIFACT, not production code"
  and reference Phases M0-M3 of the path_c_compounder_design_2026_05.md
  migration plan. There are zero non-test imports of the `Sleeve` ABC
  anywhere in the repo (grep across `engines/`, `orchestration/`,
  `scripts/`, `cockpit/`: 0 production consumers). The recent Path C
  decision (defer pending HMM in-production-decision-path + Engine B
  regime-driven de-grossing — see `project_compounder_synthetic_failed_2026_05_02`)
  pushes M1+ further out. This is borderline between "intentional
  forward-looking placeholder" and "dead code that will go stale before
  it ships." The honest framing per
  `pattern_duplicate_orchestrators.md`: a placeholder that ships before
  the migration does often grows two implementations.
- Recommended next step: Either (a) ship a minimal concrete sleeve (e.g.
  CoreSleeve wrapping the existing PortfolioPolicy.allocate() at zero
  semantic change) so the abstraction has at least one real consumer
  beyond tests, OR (b) move sleeves/ to `Archive/engine_c_portfolio/sleeves/`
  with a pointer in the migration plan saying "interface-first design,
  resurrect when M1 unblocks." Per CLAUDE.md, archive-not-delete.
  Path (a) is more useful if Path C unblock happens in next quarter; (b)
  if longer.

### [LOW] `accruals_inv_sloan_edge.py` and `accruals_inv_asset_growth_edge.py` directly negate adapter-precomputed factors — adapter-edge contract is implicit
- Category: implicit contract / future-fragility
- Files: `engines/engine_a_alpha/edges/accruals_inv_sloan_edge.py:88`,
  `engines/engine_a_alpha/edges/accruals_inv_asset_growth_edge.py:81`,
  `engines/data_manager/fundamentals/simfin_adapter.py:131-177`
  (`compute_factors` adds these as derived columns)
- First flagged: 2026-05-06
- Status: not started
- Description: The two accruals edges read `sloan_accruals` and `asset_growth`
  directly from the SimFin panel (precomputed by the adapter at panel-build
  time) and just negate them. The contract — "adapter populates these
  columns, edge consumes them" — is implicit; nothing pins the column
  names or sign convention. If a future adapter rewrite renames
  `sloan_accruals` to `accruals_sloan` (or flips the sign convention), the
  edges fail silently via the bare-except in `top_quintile_long_signals`
  (the previous HIGH finding) — score_fn returns None for every ticker,
  edge abstains, signals drop to zero. No alert fires. Compare to the
  `_INC_KEEP` / `_BAL_KEEP` / `_CF_KEEP` mapping dicts in simfin_adapter.py
  (lines 60-92) which are the canonical column-name registry — these two
  derived columns aren't listed there, just computed inline at line 156-174.
- Recommended next step: Add a `_DERIVED_COLUMNS = {"sloan_accruals", ...}`
  set in simfin_adapter.py and assert the columns exist after `compute_factors`.
  Have edges import that constant rather than the literal string, so a
  rename is enforced by the import. Or: add a `DerivedColumnsContract`
  test that builds a tiny synthetic panel, calls `compute_factors`, and
  asserts the expected columns + sign conventions.

### [LOW] `_LAST_OVERLAY_DIAGS` declared at line 1295 but used at line 799 — forward-reference works only because it's never read in the same module-scope
- Category: code-organization / readability
- Files: `scripts/path_c_synthetic_compounder.py:799, 1295`
- First flagged: 2026-05-06
- Status: not started
- Description: `global _LAST_OVERLAY_DIAGS` at line 799 references a name
  defined at module load time at line 1295 (~500 lines later). This works
  in Python because module loading is top-down and the global is read at
  call-time, not at function-definition-time — but it makes the file
  surprising to read, especially given the global is only mutated inside
  `run_compounder_backtest` and read inside `_run_with_overlay_diagnostics`.
  Same finding as the MEDIUM one above on the global itself, but the
  ordering is independently a readability issue.
- Recommended next step: When the MEDIUM finding above is fixed by
  threading diagnostics through the return tuple, this issue resolves
  automatically. Otherwise, move the `_LAST_OVERLAY_DIAGS: List = []`
  declaration to the top of the module (near other module-level state)
  and add a `# Module-global: see _run_with_overlay_diagnostics docstring`
  comment.

### [HIGH] Engine A independently consumes E's `risk_scalar`/`regime_summary` as a crisis de-gross brake — undocumented + double-count with B
- Engine: A
- First flagged: 2026-06-04
- Status: not started
- Description: `signal_processor.py:543-551` reads
  `regime_meta["advisory"]["regime_summary"]` and, when it is
  `"stressed"` or `"crisis"`, multiplies every edge's normalized score
  by `advisory["risk_scalar"]` — an active, default-ON crisis de-gross
  path that lives INSIDE Engine A's forecast layer. The living docs
  attribute `risk_scalar` consumption EXCLUSIVELY to Engine B:
  `high_level_engine_function.md:35` ("Applies Engine E advisory
  `risk_scalar` to ATR sizing budget") and the charter Double-Counting
  Matrix (`engine_charters.md:551`) gives A a dash for Risk-Off /
  risk_scalar. So the SAME crisis fact (risk_scalar < 1.0) is applied
  in BOTH A (shrinks forecast) AND B (shrinks size) — exactly the
  triple-count failure mode the matrix's WARNING block exists to
  prevent. This is the same buried-defensive-path class as the
  Engine B+E `portfolio_vol_target_crisis_multiplier=0.40` /
  `advisory.py` crisis path that no living doc surfaced. It is HIGHLY
  relevant to T-092 Path B (HMM crisis kill-switch) because the
  kill-switch design must account for A ALREADY de-grossing on the
  crisis posterior, or the de-gross gets double-applied.
- Charter reference: `engine_charters.md:88` ("A should be opinionated
  about direction but NOT protective about risk. ... It's B's job to
  say 'I'm only allowing 0.5% exposure right now.'") and the
  Double-Counting Matrix rule (line 557): "Each regime fact should
  affect at most 2 engines, and only through different mechanisms (A
  as a predictive feature, B as a risk constraint — never both as
  'reduce aggressiveness')." A multiplying its own score by risk_scalar
  is "reduce aggressiveness," not "predictive feature."
- Recommended next step: Decide (propose-first, spans A+B+E boundary)
  whether crisis de-gross belongs in A's score path at all. If kept,
  document it explicitly in `high_level_engine_function.md` Engine A
  section AND update the Double-Counting Matrix to show A consuming
  risk_scalar, with an explicit note on why double-application is
  intended. If not, move it entirely to B. Either way, the T-092 Path B
  kill-switch scoping MUST treat this as a pre-existing de-gross layer.
- Re-check 2026-12-16 (T-449): the brake is still active (`signal_processor.py:618-622`) and documented since (`docs/State/capability_ledger.md:23`). The double count is NOT real in production: Engine B applies the same scalar only on Path B (`risk_engine.py:1216`), and its Path-A lift is off (`:125`). What remains is a boundary and charter question (`docs/Core/engine_charters.md:589` shows nothing for A), user-gated.

### [HIGH → SUPERSEDED 2026-12-16] Engine B's `correlation_regime` consumer is DEAD — E emits a nested dict, B reads a flat string, so elevated/dispersed sector-limit branches never fire
- Engine: B (consumer) / E (producer) — cross-engine contract mismatch
- First flagged: 2026-06-04
- Status: not started
- Description: `risk_engine.py:744` reads `advisory.get("correlation_regime", "normal")` and branches on `== "dispersed"` / `in ("elevated","spike")` to widen/tighten the sector cap (lines 745-748). But Engine E never puts a flat top-level `correlation_regime` string into the advisory dict — `regime_detector.py:259` emits it as a NESTED object `{"state": ..., "confidence": ...}` on the detector output, and `advisory.py` does not surface a flat `correlation_regime` key at all (grep returns zero hits). So B's read always falls through to the `"normal"` default and the correlation-driven sector-limit adjustment (a charter-documented Engine B control — Double-Counting Matrix "Elevated Correlation" + "Dispersed Correlation" rows) NEVER fires in production. Same silent key-mismatch family as the T-088/T-090/T-091 contract-test work; not caught because the contract suite covers config-key⊆dataclass and perf-summary reader⊆producer, but NOT cross-engine advisory-dict reader⊆producer.
- Charter reference: `engine_charters.md` Double-Counting Matrix "Elevated Correlation" row ("B uses as... Lower gross exposure cap, tighter sector limits (20%)") and "Dispersed Correlation" row ("B uses as... Relaxed sector limits (40%)"). Both rows describe a control that is dead on the production path.
- Recommended next step: Decide whether E should publish a flat `correlation_regime` key into `advisory` (Engine E change) or B should read the nested `correlation_regime.state` (Engine B — PROPOSE-FIRST, risk engine). Add a Layer-3 cross-engine advisory contract test (reader keys ⊆ producer keys) so the next advisory-key drift is structurally unmergeable. Re-measure any sector-cap effect AFTER the fix, since historical backtests ran with this control dead.
- Superseded by: T-107 (`cec73dc5`, 2026-06-05), closed 2026-12-16 on re-check (T-449). `engines/engine_e_regime/advisory.py:259-260` now writes the flat key `risk_engine.py:904` reads, behind `correlation_regime_in_advisory_enabled`, default False (`regime_config.py:142`). The sector-limit branches are therefore off by choice, not by a broken contract; turning them on is a measured, user-gated flag flip.

### [MEDIUM] Engine A ships 4 active/inert macro de-gross "regime tilt" edges that no living doc surfaces (yield-curve ACTIVE; credit-spread/unemployment/real-rate retired-but-importable)
- Engine: A
- First flagged: 2026-06-04
- Status: not started
- Description: `macro_yield_curve_edge.py` auto-registers
  `status="active"` (line 199) and emits a UNIFORM -0.3 tilt across
  every ticker when the 10Y-2Y Treasury spread inverts (line 173-178)
  — a recession/crisis de-gross overlay baked into the alpha layer.
  Three sibling edges (`macro_credit_spread_edge.py`,
  `macro_unemployment_momentum_edge.py`, `macro_real_rate_edge.py`)
  implement the same uniform-defensive-tilt mechanism but auto-register
  `status="retired"` (reclassified 2026-05-02 as Engine E HMM regime
  inputs) — they are inert by default but remain fully importable and
  would re-activate any defensive tilt if a future caller loads them.
  NONE of these appear in CURRENT_STATE.md, the charter, or
  high_level_engine_function.md. They are directly Path-B relevant:
  the yield-curve edge is a SECOND crisis-de-gross path inside A
  (alongside the risk_scalar brake above), and the retired trio are
  ready-made defensive tilts. Note the yield-curve edge fires only when
  the FRED cache is populated (abstains to zeros on a fresh clone), so
  whether it is actually contributing on the canonical substrate needs
  verification, not assumption.
- Charter reference: `engine_charters.md:75` ("Macro-regime gating | A
  consumes E's regime as a predictive feature ... Safety-oriented
  gating belongs in B.") A uniform across-universe -0.3 tilt on curve
  inversion is safety-oriented gross-bias gating, which the charter
  rules belongs in B, not a per-ticker A edge.
- Recommended next step: Inventory which of these macro/defensive edges
  is actually in the loaded edge set on the canonical substrate (read
  the live `data/governor/edges.yml` status, not the auto-register
  default). Document the active ones in the Engine A section of
  high_level_engine_function.md. For T-092 Path B, treat
  `macro_yield_curve_v1` as a pre-existing crisis-defensive overlay
  when scoping the kill-switch.

### [MEDIUM] Engine E's `regime_gate.py` (T-217) — `hmm_regime_label` is BUILT + WIRED into A's conjunctive selector but is UNTRACKED in capability_ledger.md
- Engine: E
- First flagged: 2026-06-22
- Status: not started
- Description: `engines/engine_e_regime/regime_gate.py` (landed
  2026-06-18, T-217) ships a real, behavior-altering capability that
  has NO row in `docs/State/capability_ledger.md`. `hmm_regime_label()`
  (regime_gate.py:63) maps the validated causal HMM `p_crisis`
  (carried in `regime_meta["hmm_regime"]["probabilities"]["crisis"]`)
  to a 3-state label {calm/cautious/crisis}, and it IS imported and
  called on the live code path by Engine A's conjunctive selector at
  `engines/engine_a_alpha/signal_processor.py:546-548`
  (`g_regime = self._CONJ_REGIME_GATE.get(regime, 1.0)`,
  `{calm:1.0, cautious:0.5, crisis:0.0}`). This is exactly the
  buried-capability blind spot the ledger exists to prevent: a shipped,
  wired E→A defensive gate with no capability-state row. It is
  reachable only under `EnsembleSettings.mode="conjunctive"`
  (signal_processor.py:688), which is default-OFF
  (`mode="weighted_mean"`, signal_processor.py:76; no prod config sets
  `conjunctive`), so it is correctly DORMANT today — but dormancy is a
  Prod-flag-state, not a reason to omit the row. Note the prod HMM
  (`hmm_3state_v1.pkl`, `hmm_enabled=true`) DOES emit a `crisis` state
  key, so the label is functional, not a phantom — if the conjunctive
  mode were flipped on, g_regime would produce real {1.0/0.5/0.0}
  multipliers, not a permanent no-op.
- Charter reference: `engine_charters.md` Engine E "Validated regime
  findings" #5 ("Correct uses of the HMM regime: descriptive
  context/feature for A (`g_regime` per-edge SELECTION gate, T-217 —
  pending composition measure)"). The charter documents this as a
  deliverable; the capability_ledger (the file whose stated purpose is
  "flat index of every BEHAVIOR-ALTERING capability the code currently
  ships") omits it. `DESIGN_FIDELITY.md:19` tracks the conjunctive
  selector as "NEVER-BUILT → BUILDING NOW (A/T-216)" — STALE: it is now
  BUILT (signal_processor.py:510 `_conjunctive_aggregate`) and DORMANT
  (default-OFF), not never-built.
- Recommended next step: Add an Engine E row to capability_ledger.md:
  Capability = "`hmm_regime_label` g_regime label (causal-HMM 3-state)
  consumed by A's conjunctive selector"; Source =
  `engines/engine_e_regime/regime_gate.py:63`; Wired-to-live-path? =
  `mode-gated` (reachable only under `ensemble.mode=conjunctive`);
  Prod-flag-state = default-OFF (`mode=weighted_mean`). Separately
  update DESIGN_FIDELITY.md row 1 from NEVER-BUILT to DORMANT
  (built + wired, default-OFF, composition measure pending).

### [LOW] Engine E's `RegimeGate` class + `build_gates_from_stats`/`gate_from_sharpe`/`from_file` (T-217 per-edge overlay gate) are BUILT but have ZERO production consumers and are UNTRACKED
- Engine: E
- First flagged: 2026-06-22
- Status: not started
- Description: Beyond `hmm_regime_label` (tracked-gap above),
  `regime_gate.py` also ships a per-(edge, regime) overlay-gate
  subsystem: `RegimeGate` dataclass (line 108) with
  `gate(edge, regime_meta)` (line 117), the Sharpe→gate mapper
  `gate_from_sharpe` (line 77), the stats-to-gate builder
  `build_gates_from_stats` (line 87), and JSON persistence
  `to_file`/`from_file` (lines 132/137). Grep across
  engines/backtester/orchestration/core/live_trader finds ZERO
  importers of any of these symbols — only `hmm_regime_label` is
  consumed (by signal_processor.py). No `regime_gate*.json` artifact
  exists on disk, so even `from_file` would always fail-safe to OFF.
  This is a built-but-DORMANT scaffold (the per-edge SELECTION-gate half
  of the conjunctive vision, distinct from the portfolio-level
  g_regime label A actually uses) with no capability-ledger row. Not
  HIGH because it is genuinely inert (no caller, no artifact) and
  default-OFF by construction — but it is real code that alters
  behavior the moment a caller composes a populated gate, which is the
  ledger's inclusion criterion.
- Charter reference: same as above — `engine_charters.md` Engine E
  finding #5 references the g_regime gate as a deliverable; the
  capability_ledger does not carry it.
- Recommended next step: Add a single LOW/DORMANT Engine E ledger row
  for the `RegimeGate` per-edge overlay subsystem (Source
  `engines/engine_e_regime/regime_gate.py:108`; Wired-to-live-path? =
  `no — never wired` / zero importers; Prod-flag-state = N/A inert). If
  it stays unwired past the T-217 composition measure, flag for
  Archive per the orphaned-code policy (sibling of the
  `MultiSleeveAggregator`/`FactorRiskModel` orphan rows).

### [HIGH → RESOLVED 2026-12-16] Engine D's Gate 6 (FF5+Mom factor-alpha) is DEMOTED to report-only in prod config but `capability_ledger.md` still lists it as an enforcing promotion gate (STALE / REFUTED_LISTED_ACTIVE)
- Engine: D
- First flagged: 2026-06-22
- Status: not started
- Description: `config/discovery_settings.json` sets `factor_gate_mode: "report"` (T-203 re-aim to "beat-the-robo, not academic factor-orthogonality"). At `discovery.py:1552`, `factor_alpha_passed_for_gate = factor_alpha_passed if _fgm=="kill" else True` — so in prod Gate 6 computes the HAC-corrected FF5+Mom t-stat and records it as a diagnostic, but it can NO LONGER KILL a candidate (always passes). The capability_ledger Engine-D row says Gate 6 "already enforces factor-adjusted alpha at promotion (reality includes factor-α)" with Wired=`yes`/Default=ON — which now misrepresents production behavior. A gate the registry presents as load-bearing has been semantically neutered by a config flag the registry doesn't surface.
- Charter reference: `engine_charters.md` Engine D Invariant #4 ("Every candidate must pass 4-gate validation ... before promotion"); capability_ledger Engine-D Gate-6 row.
- Recommended next step: Update the Gate-6 ledger row to Prod-flag-state = `report-only (factor_gate_mode='report')`, note the config knob + `discovery.py:1552` gate-passthrough, tag REFUTED_LISTED_ACTIVE→re-described. Restoring KILL is director-gated.
- Resolved: 2026-12-16 (T-449 re-check; fixed by `c4314104`, T-228, 2026-06-22) `docs/State/capability_ledger.md:80` now reads DIAGNOSTIC-ONLY in prod (cannot kill), which is what `factor_gate_mode: "report"` does.

### [HIGH → RESOLVED 2026-12-16] `robo_deploy_gate_enabled=true` declares `evaluate_deploy_readiness` the "PRIMARY deploy-readiness gate" but it is NEVER wired into the discovery cycle (config-claims-but-not-wired; PHANTOM-as-described)
- Engine: D
- First flagged: 2026-06-22
- Status: not started
- Description: `config/discovery_settings.json` sets `robo_deploy_gate_enabled: true` and its comment names `core.combined_candidate_scorecard.evaluate_deploy_readiness` as the PRIMARY deploy-readiness gate. Repo-wide grep finds `evaluate_deploy_readiness` called ONLY from `scripts/run_combined_scorecard.py` and its own test; the config key `robo_deploy_gate_enabled` has ZERO python consumers anywhere. It is NOT invoked by `validate_candidate` (discovery.py) or the `--discover` cycle in `mode_controller.py`. The config asserts a primary promotion gate the autonomous discovery path does not run. Not capability_ledger-tracked.
- Charter reference: capability_ledger.md "Wired-to-live-path?" rule (config-flag × wiring-guard × path-reachability); fails leg 2 (wiring) despite leg 1 (flag=true) reading active.
- Recommended next step: Either (a) wire `evaluate_deploy_readiness` into `validate_candidate` behind the flag, or (b) correct the config comment to say it is an offline/manual scorecard — propose first (touches promotion path). Add a ledger row for whichever reality is chosen.
- Resolved: 2026-12-16 (T-449 re-check; fixed by `c4314104`, T-228, 2026-06-22, the row's option (b)) the comment in `config/discovery_settings.json` now says the gate is offline with no consumer, and `docs/State/capability_ledger.md:90` carries the row. The gate is still not wired; that is now stated rather than hidden.

### [MEDIUM] Engine D's Foundry-feature gene bucket (20% emit, T-022) + `foundry_seed_fraction=0.5` + `use_bayesian_opt` are real behavior-altering Discovery capabilities UNTRACKED in capability_ledger.md
- Engine: D
- First flagged: 2026-06-22
- Status: not started
- Description: The capability_ledger Engine-D section tracks the macro/behavioral/regime/short-direction gene buckets but omits the LARGEST one: the 20% Foundry-feature bucket (`discovery.py:657-675`, `_make_random_foundry_gene`), which draws a feature_id uniformly from the live tier-A/B Foundry registry. MEMORY historically called this bucket inert (the T-177 `set_params` bug); it is now resolved by `composite_edge.py:56-71` (set_params re-hydrates `self.genes`/`self.direction`) so it is live. Two untracked config knobs: `foundry_seed_fraction: 0.5` (prod; default 0.0 at `discovery.py:89`) makes half the fresh Gen-0 GA seed single-gene foundry genomes (T-183) — a real change to which candidates get tested first; and `use_bayesian_opt: false` (reachable at `discovery.py:285-293`) — a default-OFF GP+EI candidate search that replaces the GA when flipped.
- Charter reference: `index.md` / `high_level_engine_function.md` describe the Foundry bucket and GA seeding; capability_ledger.md — the anti-build-bias index — carries no rows for them.
- Recommended next step: Add ledger rows for (1) Foundry 20% gene bucket (Wired=yes on `--discover`; resolved by composite_edge), (2) `foundry_seed_fraction` (Wired=yes, prod 0.5), (3) `use_bayesian_opt` (mode-gated, default OFF).

### [LOW] Every Engine-D capability_ledger `file:line` is stale post-merge-wave; the Layer 3a contract only checks file-exists, not symbol-at-line, so the drift passes CI silently
- Engine: D
- First flagged: 2026-06-22
- Status: not started
- Description: `discovery.py` grew to 1784 lines; the ledger's D rows point at pre-growth lines — `validate_candidate` cited :869, actually :943; macro/behavioral/regime genes cited `_create_random_gene:496`, actually :592 (within a def at :499); short/market_neutral direction cited :353-357, actually :401-406. The Layer 3a contract (`tests/test_contracts.py:750`, `test_layer3a_capability_ledger_source_files_exist`) only asserts the FILE exists — it does NOT verify the cited line resolves to the claimed symbol, despite the ledger header claiming "Line-number drift WARNs; missing file/symbol FAILs." The header oversells the contract.
- Charter reference: capability_ledger.md header "CI-gated: tests/test_contracts.py::Layer 3a verifies that every Source (file:line) here still resolves (file exists, symbol matches)."
- Recommended next step: Refresh the D row line numbers, and either strengthen Layer 3a to assert the symbol appears at/near the cited line, or correct the ledger header to state the contract only checks file existence.

### [MEDIUM 2026-06-22 by engine-auditor] capability_ledger STALE-as-dead: `macro_yield_curve_v1` is RETIRED in the live registry, not ACTIVE — the "active -0.3 crisis tilt in A" claim is refuted by edges.yml
- Engine: A
- First flagged: 2026-06-22
- Status: not started
- Description: Direct correction of the open MEDIUM above (the
  "yield-curve ACTIVE" entry) and the capability_ledger row that cites
  `macro_yield_curve_edge.py:199 status="active"` as evidence of an
  active de-gross overlay. Tracing the LIVE registry (the
  recommended-next-step the prior entry deferred): `data/governor/
  edges.yml:1755` sets `macro_yield_curve_v1` `status: retired`. The
  in-code auto-register `status="active"` (macro_yield_curve_edge.py:199)
  is WRITE-PROTECTED by `EdgeRegistry.ensure()` (per the comment at
  macro_yield_curve_edge.py:184-187, ensure() does not revert persisted
  lifecycle status), so the code default never wins over the persisted
  `retired`. Net: the edge does NOT fire in prod — it is
  DORMANT/retired, not an active crisis-de-gross path. The
  capability_ledger's "ACTIVE — uniform -0.3 tilt" / "unknown — needs
  trace" framing is STALE-as-dead. (Same dynamic on `low_vol_factor_v1`:
  code auto-registers `status="active"`, low_vol_factor_edge.py:140;
  live `edges.yml:1778` = `paused` / `retire-eligible` — and it is not
  in the ledger at all.)
- Charter reference: capability_ledger.md header — "honest
  reachability"; the Path-B-relevance column tags macro_yield_curve as
  a "pre-existing crisis-defensive overlay … T-092 Path-B kill-switch
  must account for this." A T-092 scoper trusting that row would
  double-count a retired/inert edge as a live de-gross path.
- Recommended next step: Re-tag the macro_yield_curve_v1 ledger row to
  `Wired-to-live-path? = no (retired in data/governor/edges.yml:1755)`,
  Prod-flag-state = `retired`. Same correction for low_vol_factor
  (`paused`/`retire-eligible`). When the registry's proposed
  "Fed-real-data?" column lands, both are clear "no" cases a code scan
  of the auto-register line would mis-read as active.

### [MEDIUM 2026-06-22 by engine-auditor] UNTRACKED Engine A-alpha capabilities after the merge wave — defensive_tilt screens (T-205) + Phase-1 composition (T-211) + trend overlay, none in capability_ledger or DESIGN_FIDELITY; stale "not on prod path" docstrings
- Engine: A
- First flagged: 2026-06-22
- Status: not started
- Description: The T-204/205/211 merge wave added real, behavior-altering
  Engine A capabilities that neither registry tracks — the same
  buried-capability blind spot that hid the conjunctive selector.
  (1) `engines/engine_a_alpha/screens/defensive_tilt.py` — a cross-
  sectional QUALITY tilt (`quality_tilt_longs`, line 112) + a
  high-IVOL/lottery EXCLUSION screen (`high_ivol_exclusion`, line 163),
  both PIT-correct producers. The module's `__init__.py` docstring AND
  `defensive_tilt.py:18-23` assert "NOT imported by the production
  backtest path … prod canon unchanged" — that is now FALSE:
  `engines/engine_c_portfolio/phase1_composition.py:88-96` imports and
  calls both screens. (Correct boundary placement — A produces the
  screen scores, C applies them as a CONSTRUCTION tilt, not a B
  admission gate — but the capability is real and cross-engine-wired.)
  (2) Phase-1 composition (`apply_phase1_composition`,
  phase1_composition.py:114) applies the defensive tilt + a
  trend-overlay gross scalar (`core.trend_overlay.TrendOverlay`) to the
  book's target weights, reached from
  `engines/engine_c_portfolio/portfolio_engine.py:440` gated by
  `phase1_composition_enabled` (`config/portfolio_settings.json:21`,
  default False) — DORMANT but fully wired and reachable via one flag.
  Grep for trend_overlay / defensive_tilt / phase1 / quality_tilt /
  screens returns NOTHING in either capability_ledger.md or
  DESIGN_FIDELITY.md. (`screens/industry_momentum.py` is genuinely
  inert — called only by `scripts/industry_momentum_t213.py`, no
  engine/controller import — a true orphan, lower priority.)
- Charter reference: capability_ledger.md header — "flat index of EVERY
  behavior-altering capability the code currently ships"; DESIGN_FIDELITY
  exists so a built-but-undocumented capability "can't fall through the
  net like the conjunctive selector did." The defensive screens are the
  alpha-layer half of the Phase-1 crisis-defense lever (the bought-MF-
  sleeve alternative) and belong in both registries.
- Recommended next step: Add capability_ledger rows: (a) Engine A
  "defensive_tilt screens (quality tilt + high-IVOL exclusion)" Source
  `engines/engine_a_alpha/screens/defensive_tilt.py:112,163`,
  Wired-to-live-path? = `mode-gated` (consumed by C's phase1 only when
  `phase1_composition_enabled`), Prod-flag-state = default-OFF; (b)
  Engine C "phase1_composition post-processor (defensive tilt + trend
  overlay scalar)" Source `engines/engine_c_portfolio/phase1_composition.py:114`
  / `portfolio_engine.py:440`, default-OFF. Correct the two "NOT
  imported by production path" docstrings (`screens/__init__.py`,
  `defensive_tilt.py:18-23`) to "consumed by C's phase1 composition,
  default-OFF" — they now under-state the wiring (a sibling of the
  ledger-header-overstates / docstring-understates drift class).

### [MEDIUM] Engine C ships FOUR wired-but-untracked post-processor capabilities (phase1_composition, dynamic_optimizer, position_buffering, SpotETFTrendSleeve) — none in capability_ledger.md or DESIGN_FIDELITY.md
- Engine: C
- First flagged: 2026-06-22
- Status: not started
- Description: The capability_ledger Engine C section (rows 44-51) was written 2026-06-04 and never updated through the T-139/T-148/T-120/T-211 merge wave. Four real, behavior-altering, default-OFF-but-WIRED capabilities now exist with ZERO ledger/DESIGN_FIDELITY coverage: (1) Phase-1 composition (T-211) — `engines/engine_c_portfolio/phase1_composition.py:114` (`apply_phase1_composition`), wired at `portfolio_engine.py:440-441` behind `phase1_composition_enabled` (policy.py:91, default False); applies the A/T-205 defensive quality/IVOL tilt + the E/T-204 trend-overlay exposure scalar to the final book. (2) Carver dynamic optimization (T-139) — `dynamic_optimizer.py:optimize_integer_positions`, wired at `portfolio_engine.py:424-425` behind `dynamic_optimization_enabled` (default False). (3) Carver position buffering (T-148) — `position_buffering.py:apply_position_buffering`, wired at `portfolio_engine.py:433-434` behind `position_buffering_enabled` (default False). (4) SpotETFTrendSleeve (T-120) — `sleeves/spot_etf_trend_sleeve.py`, wired into PortfolioEngine init (`portfolio_engine.py:79-85`) AND snapshot equity (`portfolio_engine.py:322-331`) behind `spot_sleeve_enabled` (policy.py:44, default False). All four are default-OFF (canon bitwise-identical when off), so none is a production risk today — but the ledger's stated purpose is to be the flat index of EVERY shipped behavior-altering capability "behind which flag, with honest reachability," precisely so a default-OFF knob does not become nobody's documentation responsibility. These are exactly the buried-capability class the ledger exists to catch.
- Charter reference: `capability_ledger.md:3` ("flat index of every BEHAVIOR-ALTERING capability the code currently ships, on which path, behind which flag, with honest reachability"). The four above ship, are on the live path (gated), behind named flags — and are absent.
- Recommended next step: Add four Engine C rows (Wired-to-live-path? = mode-gated, reachable when each `*_enabled` flag flips; Prod-flag-state = default OFF). Cross-link verdict docs: T-211->T-215 (composition verdict pending the cloud cell), T-148 (buffering A/B pre-registered), T-128r (SpotETF sleeve crisis-MDD thesis REFUTED — see finding below), T-139 (dyn-opt A/B gated).

### [MEDIUM] Engine C `PortfolioComposer` (HRP + turnover gate) is reachable in prod but UNTRACKED in capability_ledger.md; it is C-owned code dispatched from inside Engine A (design-of-record, not drift)
- Engine: C
- First flagged: 2026-06-22
- Status: not started
- Description: `engines/engine_c_portfolio/composer.py` (`PortfolioComposer.compose`, line 102) is the F4-charter-inversion home for HRP + turnover gating. It is constructed at `engines/engine_a_alpha/alpha_engine.py:571` and called at `alpha_engine.py:799-800` (`if proc and self.composer.is_active: proc = self.composer.compose(...)`). Fully reachable on the live backtest path but a strict no-op under the prod config (`config/portfolio_settings.json` `portfolio_optimizer.method = "weighted_sum"` -> `is_active` False, composer.py:99-100). Gaps: (a) it is NOT in the capability_ledger Engine C section despite being behavior-altering behind the `method` flag (`hrp`/`hrp_composed` activate it); (b) it is C-owned but A-dispatched. (b) is the documented intentional F4-inversion fix (composer.py:8-12 records HRP/turnover moved OUT of Engine A's signal_processor INTO Engine C's composer.py) — the heavy logic lives in the right engine; only the dispatch is cross-engine. Flagging for ledger coverage, NOT as a boundary violation.
- Charter reference: `engine_charters.md:280-293` (Engine C.2 owns "Diversification and correlation-aware weighting"); `capability_ledger.md:3`.
- Recommended next step: Add an Engine C ledger row (Source `composer.py:102`; Wired-to-live-path? = mode-gated, active only when `method` in {hrp, hrp_composed}, prod weighted_sum no-op; Notes: HRP-replacement slice-1 FALSIFIED -0.63, hrp_composed retained).

### [MEDIUM] capability_ledger.md Engine C section is STALE post-merge: all 5 file:line refs drifted, the allocator.py "missing-file" claim no longer matches docs, and vol-target/exposure-cap reachability is overstated
- Engine: C
- First flagged: 2026-06-22
- Status: not started
- Description: Three accuracy defects in the existing Engine C ledger rows (44-51). (1) Line drift (Layer 3a WARN class): every Engine C `policy.py` reference is wrong — vol-target ceiling ledger says :334, actual :440; vol-target floor :340->:445; `_apply_exposure_cap` :380->:463; `_apply_regime_overrides` :86->:115; `allocation_recommendation` consumer :62->:129. Symbols still exist (not phantom) but no ref resolves. (2) The `EngineCAllocator`/`allocator.py` row (50) claims "Charter + index.md refer to `allocator.py` but no such file" — STALE: a grep of both `docs/Core/engine_charters.md` and `engines/engine_c_portfolio/index.md` finds NO `allocator.py`/`EngineCAllocator` reference anymore (only a role-table "Allocator" label and a "portfolio policy allocator" description). The dangling reference the row describes was removed; retire the row. (3) Vol-target/exposure-cap reachability OVERSTATED: rows 44-46 say these are reachable because `_apply_regime_overrides` flips mode to "adaptive" via `data/research/allocation_recommendations.json` "(which recommends adaptive for every regime)". That file is ABSENT on disk -> `_apply_regime_overrides` early-returns (policy.py:146-147) -> mode stays mean_variance -> the regime-aware vol-target ceiling/floor and exposure-cap (at the END of the adaptive branch, after the mean_variance branch already returns at policy.py:292) are NOT reached in prod. CURRENT_STATE confirms "mean_variance is production; the adaptive artifact was archived (T-167)." The file is gitignored/regenerable so it COULD exist live, but the ledger states it as present-fact.
- Charter reference: `capability_ledger.md:11` ("False precision is the bug this ledger exists to prevent"); `:13` (Layer 3a: line drift WARNs, missing symbol FAILs).
- Recommended next step: Refresh all five Engine C line numbers, retire the `allocator.py`-missing-file row, and change the vol-target/exposure-cap reachability to "no (mean_variance prod; adaptive-only, recommendations file absent)" rather than mode-gated.

### [LOW] SpotETFTrendSleeve is captured in DESIGN_FIDELITY only as part of the blanket "sleeve ... REFUTED" row but ships WIRED — the registry conflates "refuted thesis" with "removed capability"
- Engine: C
- First flagged: 2026-06-22
- Status: not started
- Description: `DESIGN_FIDELITY.md:27` marks "Regime vol-target / de-gross overlay / capital-partition sleeve" REFUTED (T-055h/T-118r/T-128r), and :65 says "Do NOT resurrect: ... sleeve (REFUTED)." T-128r (TASK_LEDGER row 116) did refute the spot-sleeve crisis-MDD thesis on the integrated path ("NOT RECOMMEND ... NOT a drawdown hedge"). HOWEVER `SpotETFTrendSleeve` remains BUILT + WIRED into PortfolioEngine (init + snapshot, behind `spot_sleeve_enabled` default OFF) — it was not removed/archived after refutation. That is correct (archive-never-delete; the knob stays default-OFF on the path), but it means a refuted default-OFF capability is again nobody's documentation responsibility: DESIGN_FIDELITY says "REFUTED, do not resurrect" while capability_ledger has no row saying "still wired, default-OFF, on the path." The nuance T-128r itself logged (spot @25% lifts base Sharpe 0.751->0.897 via calm-period return diversification, statistically soft, NOT a crisis hedge) makes it a refuted-as-hedge / marginal-as-diversifier capability still shipping — the refuted-verdict-buries-shipped-capability pattern.
- Charter reference: `DESIGN_FIDELITY.md:51-52` ("On REFUTATION, flip the row to REFUTED so the registry distinguishes wrongly-never-tried from correctly-abandoned"); `capability_ledger.md:5`.
- Recommended next step: Add a capability_ledger Engine C row for `SpotETFTrendSleeve` with Defensive/Path-B relevance = REFUTED-as-hedge (T-128r) and Wired-to-live-path? = mode-gated / still on the path default-OFF, cross-linking T-128r.
