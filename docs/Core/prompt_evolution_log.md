# Prompt evolution log — the provenance stamp for every prompt version

**Append-only. One entry per prompt VERSION, written at the time of the bump.**

A prompt is not configuration; it is the instrument. Editing it changes what the
machine believes and therefore what every downstream record measures, so a prompt
change has to be documented to the same standard as a measurement-methodology
change: what triggered it, what it is expected to do, and how to undo it.

The mechanical guard already exists — the eval record segments by
`(model, prompt_version)` by construction (T-292), and each note's provenance
carries `prompt_version` + `prompt_sha256`. That makes a bump a **labeled cohort
boundary** rather than a corrupted record. This log is the human half: the
*reason* the boundary is there, so a future reader comparing two cohorts knows
what actually differed and whether the comparison is fair.

## The required stamp

Every entry states, without exception:

| Field | Why it is required |
|---|---|
| **Version + file** | the exact artifact; the SHA-256 is in every note's provenance |
| **Scope of change** | which sections moved and which are byte-identical — a comparison across the boundary is only valid for the parts that did not move |
| **Trigger** | the evidence that forced it. Never "it seemed better" |
| **Pre-stated outcome measure** | what we expect to see, **written before** the first note lands, so the change can be judged rather than rationalised |
| **Revert ID** | the exact prior version + caller change, so reverting is one edit and not an excavation |
| **Cohort note** | what downstream records must treat as a boundary |

Pre-stating the outcome is the load-bearing one. A prompt edit is a hypothesis
about behaviour; writing down what would count as it working — and what would
count as it failing — is what stops the next reader from finding the change
obviously correct in hindsight.

---

## `daily/v3` — open the `hypothetical_actions` channel (evidence 2026-08-15, bumped 2026-08-18, T-329c)

**Version + file:** `daily/v3` — `config/prompts/analyst/daily_v3.md`
(copied from `daily_v2.md`, then edited, so the diff is provably scoped).
Caller: `paper_trader/intel_pulse.py` → `prompt_path` + `prompt_version`.

**Scope of change:** the `hypothetical_actions` bullet, plus one added line in the
output-shape block (`no_action_reason`) and the header comment. The
**anchor-questions, calibration, and resolver sections are byte-identical to
daily/v2**, verified by diff — so the predictions contract, and therefore the
Brier/calibration record, is unchanged across the boundary.

**Trigger:** account-3 (the stage-2 AI trader) was built to turn
`hypothetical_actions` into real paper orders, and the pre-ignition check found
the channel structurally empty: **0 of 15 notes carried a single action**
(2026-07-27 → 2026-08-14). Not a bug — v2's own words. It called the actions
"SMALL exploratory satellite tilts", stated "**They are never executed**", and
ended "**Omit the whole list if you have no small-tilt view.**" The model complied
every day. Corroborating evidence from the independent consumer: C's
`LlmShadowBook` had 14 accrued points, every one `n_actions: 0, turnover: 0,
positions: {}, book_nav: 1.0` against a twin that compounded to 1.0329 — while
reporting `degraded: false, action: "applied"` daily. Igniting account-3 on that
input would have produced zero orders forever, reported as canonical.

**Pre-stated outcome measure** (written 2026-08-15, before any v3 note existed —
and unchanged since; the point of pre-stating is that it cannot be edited once the
first result is in):

1. **Primary — the channel opens.** Actions appear on days the note's own
   `market_assessment` expresses a directional or defensive view. Measured over
   the first 10 v3 notes: if **0** carry an action, v3 has failed and the cause
   is not the prompt; escalate rather than re-edit.
2. **Empty days are explained.** Every note with an empty list carries
   `no_action_reason`. The constructor records `no_view_reason` as `UNSTATED`
   when it does not — a rising `UNSTATED` count is a v3 failure, not a quiet one.
3. **Guardrail — no firewall breaches.** The ±20% / gross / turnover firewall is
   unchanged and rejects-whole rather than clamping. Expected breach rate: zero.
   **Any** breach means v3 loosened behaviour it was not meant to touch.
4. **Guardrail — the predictions record does NOT move.** The predictions sections
   are byte-identical, so a step change in prediction count, anchor compliance, or
   Brier at the v2→v3 boundary is a *contamination signal* (the action framing
   bleeding into prediction behaviour), not a result. Watch it explicitly.
5. **Honest null:** if actions appear but the resulting paper record is flat or
   negative, that is a finding about the analyst, **not** a reason to edit the
   prompt again. v4 requires its own trigger and its own stamp.

**Mechanical confirm (independent of anyone's judgement):** T-342's channel-liveness
registry asks "has this consumed field EVER been non-empty?" and currently scores
`hypothetical_actions` as **NEVER_ALIVE (0/17)** while `predictions` scores
**LIVE (17/17)** in the very same note files. That contrast is the cleanest possible
statement of the defect. When T-342 merges, **`hypothetical_actions` flipping to LIVE
is the confirm that v3 worked** — and its staying NEVER_ALIVE past outcome measure 1
is the confirm that it did not. The registry was built independently of this change,
which is what makes it a real check rather than a self-graded one.

**Revert ID:** set `prompt_path="config/prompts/analyst/daily_v2.md"` and
`prompt_version="daily/v2"` in `paper_trader/intel_pulse.py` (the two lines
changed in T-329c). `daily_v2.md` is unmodified and stays on disk permanently.
The `no_action_reason` schema field is optional in both directions and needs no
revert — v1/v2 notes validate with or without it.

**Cohort note:** notes with `provenance.prompt_version == "daily/v2"` and earlier
are the **channel-dark cohort** — their empty action lists are an artifact of the
prompt, not an allocation decision, and must never be pooled with v3 notes when
scoring allocation skill. C annotates the shadow book's 14 channel-dark days as
their own cohort — **17 such days as of 2026-08-18** (14 when this defect was found
on 08-15; the channel stayed dark for the three days it took to rule and fix, which is
itself part of the record). The real (account-3) and shadow books re-baseline together on
the same v3 notes from the same day, which is what keeps that A/B clean.
Account-3's own trading record carries `streams.llm_analyst.prompt_version` per
run, so the boundary is visible in the order record and not only in the eval one.

---

## `daily/v4` — the ticker-agnostic `market_tape` input repair (evidence 2026-08-20, bumped 2026-08-25, T-331bc)

**Version + file:** `daily/v4` — `config/prompts/analyst/daily_v4.md`
(copied from `daily_v3.md`, then edited, so the diff is provably scoped).
Caller: `paper_trader/intel_pulse.py` → `prompt_path` + `prompt_version`.
Companion CONTEXT change, same rev: `intelligence/analyst/context_builder.py`
adds the `market_tape` bundle section and bumps `bundle_version` to
`analyst_input/v2` — the prompt bump and the bundle bump are one evolution and
deploy together (a v4 prompt reading a v1 bundle would describe a section that
is not there).

**Scope of change:** one added prose section (`# Market tape (ticker-agnostic
context)`) before `# Anchor questions`, plus the header comment. The
**anchor-questions, calibration, and resolver sections are byte-identical to
daily/v3 — and therefore to daily/v2** — verified by test, so the Brier record
stays comparable across every boundary. The actions contract is untouched from
v3. Bundle side: `market_tape` is a NEW key; no existing section changed shape.

**Trigger:** the analyst flagged degraded news evidence on **19 of 19 notes**
(2026-07-27 → 2026-08-20, all spelling variants counted). T-331bc's diagnosis:
NEITHER the analyst nor the panel census was lying — the cloud panel was healthy
(2,706 rows) while the analyst's slice is TICKER-SCOPED and its ETF sleeve is
structurally near-uncovered on a company-tagged tape (SPY 47 tags, GLD 10,
AGG/BIL/IEF **zero** of 6,237). The ticker-agnostic blind scan sees a full
bundle on the SAME tape. Post-v3 confirmation the bottleneck moved here: all
three v3 notes (08-21/24/25) carried `actions: []` with an honest
`no_action_reason` **each citing degraded news evidence** — the analyst
correctly refusing to trade on inputs it cannot trust, forever, until the
inputs are repaired. Director ruling 2026-08-25: the held repair is released
(its hold condition — a clean v3 outcome read — was satisfied).

**Pre-stated outcome measure** (written 2026-08-25, before any v4 note exists):

1. **Primary — the evidence-starvation reason disappears.** Over the first 10
   v4 notes, `no_action_reason` citing thin/degraded news evidence should drop
   to ~zero on days the tape itself is healthy (`market_tape.degraded ==
   false`). If the analyst still declines FOR THAT REASON on a healthy tape,
   v4 has failed; escalate, don't re-edit.
2. **The canonical flag tells the truth.** With T-331c's writer-side canonical
   tokens on the same rev, a news-related risk flag now appears ONLY when the
   tape is actually degraded (`market_tape`/`news` `degraded == true`). The
   19/19 permanent-condition shape must break.
3. **Actions remain view-driven, not tape-driven.** No requirement that actions
   appear — a genuine no-view day stays legitimate. What must NOT happen: action
   frequency jumping because the model narrates headlines into trades without a
   stated view (watch the firewall-rejection and `no_view` counts).
4. **Guardrail — the predictions record does NOT move.** Byte-identical
   predictions contract again; a step change in prediction count, anchor
   compliance, or Brier at the v3→v4 boundary is a contamination signal.
5. **Guardrail — no invented tickers.** `market_tape` headlines name non-sleeve
   companies by design. Any prediction/action referencing a symbol outside
   portfolios/watchlist is a v4 failure (the firewall rejects it; the count
   must stay zero).
6. **Honest null:** if the analyst reads a full tape and simply performs no
   better, that is a finding about the analyst, not a licence for v5. v5 needs
   its own trigger and stamp.

**Revert ID:** set `prompt_path="config/prompts/analyst/daily_v3.md"` and
`prompt_version="daily/v3"` in `paper_trader/intel_pulse.py`, and remove the
`market_tape` key + restore `bundle_version: "analyst_input/v1"` in
`context_builder.build_bundle`. `daily_v3.md` is unmodified and stays on disk
permanently (sha256 `64bd8544c50fd5b0…`).

**Cohort note:** v4 changes the analyst's INFORMATION SET, not just its
instructions — both arms of the A/B (constrained + agentic share
`build_bundle`) receive `market_tape` from the same first day, so the paired
comparison stays like-for-like. Notes with `prompt_version` ≤ `daily/v3` are
the ticker-scoped-starvation cohort for any news-evidence analysis; do not pool
their risk-flag rates with v4's.

---

## `daily_agentic/v2` — open the agentic `hypothetical_actions` channel (ruling 2026-08-28, drafted 2026-09-01, A/T-348)

**Version + file:** `daily_agentic/v2` — `config/prompts/analyst/daily_agentic_v2.md`
(copied from `daily_agentic_v1.md`, then edited, so the diff is provably scoped).
SHA-256 `c1a3ac1e52add266b42f7288c456086192066715e27c1e564081a414ee03f334`.
Caller: `paper_trader/intel_pulse.py` → agentic `prompt_path` + `prompt_version`
(**deployment is E's**; prompt authorship is A's, per the standing pattern).

**Scope of change — verified by diff, section by section:**

| section | state |
|---|---|
| Role · How to investigate (tools) · **Anchor questions** · **Calibration** · **Resolvers** · Input bundle | **BYTE-IDENTICAL** |
| Absolute rules — the `hypothetical_actions` bullet | **changed (the whole point)** |
| Output shape — one added key (`no_action_reason`) | changed |
| Header comment | changed (version stamp) |

**The predictions contract is untouched**, so the Brier record stays comparable across
the cohort boundary and the paired prediction A/B is unaffected by this bump.

**Trigger:** the T-348 ruling (`docs/Audit/agentic_channel_ruling_t348_2026_08_28.md`).
The book-vs-book leg of the T-323 A/B is **structurally impossible** while only one arm
can act — a book with no action channel holds nothing. v1 carried the exact wording that
killed the constrained channel ("never executed", "omit the whole list"), which produced
**0 actions in 19 notes**, a book at **100% cash**, and **−$240/$10K** in the first
production digest. Leaving v1 in place would re-run a known-dead measurement.

**Pre-stated outcome measure** (written before the first v2 note lands):
1. actions appear on genuine-view days, and `no_action_reason` is present on the days
   they do not — i.e. an empty list becomes *distinguishable from a broken pipe*;
2. the agentic shadow book stops being structurally 100% cash;
3. the paired book comparison becomes computable at all (it currently cannot run).
**Not** a prediction that the agentic arm wins — see the tie-break below.

**★ BINDING CONDITIONS (carried from the ruling, and load-bearing):**
- **The book comparison runs on the COMMON WINDOW ONLY** — starting from the **later**
  of the two channel-open dates (constrained opened **2026-08-18**; the agentic open
  date is whatever E deploys). Without this the constrained book's head start reads as
  skill (T-323 §1.3, the different-windows error).
- **Record the agentic open date here when E deploys**, so the common-window start is a
  stamped fact rather than a later reconstruction.
  - ✅ **STAMPED AT DEPLOY (E, 2026-09-03): the agentic channel opens 2026-09-04.**
    rev31 (`paper-sha-55ef859`) was deployed the evening of 2026-09-03 with the
    caller on `daily_agentic/v2`, so the FIRST note written under v2 is the
    2026-09-04 09:45 ET scheduled pulse. This is the deploy-day fact, not a
    reconstruction: the image was verified in-container to carry
    `daily_agentic_v2.md` at SHA-256 `c1a3ac1e52add266…`, matching the repo.
  - **⇒ COMMON-WINDOW START = 2026-09-04** (the later of 2026-08-18 constrained and
    2026-09-04 agentic). Any paired book-vs-book directional comparison that begins
    earlier than this date is measuring the constrained arm's head start, not skill.
- **The T-323 tie-break is unchanged: no difference proven ⇒ KEEP THE CONSTRAINED ARM.**
  Opening the channel makes the comparison possible; it does not presume its outcome.

**Revert ID:** `daily_agentic/v1` — `config/prompts/analyst/daily_agentic_v1.md`;
revert = point the agentic `prompt_path`/`prompt_version` back at v1. One edit.

**Cohort note:** `(model, prompt_version)` segmentation makes this a labeled boundary
automatically. v1 and v2 agentic notes must **never be pooled** in a book comparison;
prediction-side pooling is acceptable *only* because the predictions contract is
byte-identical — and even then the record segments by version by construction.

---

## `analyst_input/agentic` — the PRICE-BLINDNESS repair (evidence 2026-09-09, ruling 2026-09-09, E/T-327j)

**Not a prompt version — an INFORMATION-SET change**, stamped here because the
director's ruling put it under the same doctrine: *"the fix deploys as an
information-set change with its own provenance stamp."* No prompt file moves.

**Scope of change:** `scripts/build_paper_image.sh` stages
`data/processed/tr_reconciled/` (39 files, ~23 MB) into the paper image,
fail-closed; `agentic_readers.query_prices` prepends a **coverage marker** stating
`last_available` / `as_of` / `staleness_days`. No prompt, no schema, no firewall,
no allocator touched. The constrained arm is unaffected — it never had this tool.

**Trigger (the three-way proof, none of it requiring a container):**
1. `build_paper_image.sh` stages code+config with **"no data substrate"** (one PIT
   parquet excepted);
2. `query_prices` reads **only** `data/processed/tr_reconciled/<T>_1d.csv`;
3. that path is in **neither** `DURABLE_PATHS` nor `DURABLE_DIRS`, and nothing in
   the runner or entrypoint pulls it.

⇒ the tool returned `[]` on **every call since the agentic arm deployed**. The
model said so itself, in prose, on the days its notes voided: *"no live price
feeds available"* (2026-09-04), *"no live price history available as of
2026-09-09"*. September note yield: constrained 5/6, agentic **4/6**.

**★ The qualification the ruling did not have when it was written:** the substrate
is **RESEARCH-grade and 110 days stale** — all 39 files end **2026-05-22**.
Packaging it *alone* would have traded a silent blindness for a silent staleness,
which is the frozen-price defect `[NN-FIRST-ARTIFACT]` was adopted over. Hence the
coverage marker: it carries **no `close` key**, so it can never be parsed as a
price, and it says plainly that the last row is not today's level. **This fixes
"the tool is empty"; it does NOT deliver a live quote feed** — see the follow-up.

**Pre-stated outcome measure** (written before the first post-fix agentic note):
1. **Primary (the ruling's own):** `query_prices` returns non-empty in the next
   agentic note's tool trace.
2. **The voids stop having this cause:** no agentic note voids with a
   "no price data" rationale on a day the substrate is present. Other void causes
   (e.g. the ` ```json ` fence) are a different defect and are NOT counted here.
3. **Guardrail — no false currency:** no agentic note quotes a `tr_reconciled`
   close as the *current* price. If one does, the marker is insufficient and the
   fix is wrong, not merely incomplete.
4. **Guardrail — the constrained arm does not move.** Its bundle is untouched; a
   step change in its behaviour at this boundary is a contamination signal.
5. **Honest null:** if the agentic arm, now fed, still shows no advantage, that is
   a finding about agency — not a licence to feed it more.

**Revert ID:** drop the `TR_REL` staging block from `build_paper_image.sh` and the
coverage-marker block from `query_prices`. Both are additive and independent.

**★ Cohort note — THE WINDOW (per the ruling):** the paired **book** comparison's
common window **re-baselines to this fix's deploy date**, superseding the 09-04
stamp *for the book comparison only* — "a head start in FEED must not read as
skill any more than a head start in TIME." The **2026-09-04 stamp REMAINS** as the
agentic actions-channel open date: history is annotated, never rewritten. The
prediction/Brier record segments by cohort as always; nothing else moves.
✅ **STAMPED AT DEPLOY (E, 2026-09-10): rev33 = `paper-sha-7021abc`, deployed the
afternoon of 2026-09-10** (acct-1 jobdef `:33`, ai-trader `:6`, offense-sso `:15`;
drift gate clean). Verified IN-CONTAINER before the deploy, not assumed: the
substrate is present (39 files), `query_prices` returns **50 rows where it
returned 0**, the coverage line attaches reporting `staleness_days: 111`, and the
tool surface is still exactly 6. **The first agentic note written under the fed
tool is the 2026-09-11 09:45 ET pulse.**

⇒ **BOOK-COMPARISON COMMON WINDOW = 2026-09-11** (the later of the two arms'
full-feed dates), superseding the 09-04 stamp *for the book comparison only*. The
**2026-09-04 actions-channel open date REMAINS** — history annotated, never
rewritten. The prediction/Brier record segments by cohort as always.

**Follow-up, deliberately NOT bundled:** a genuinely current price path (the pulse
already fetches live closes from the broker each run; appending them to a
forward-accruing PIT store would give the agentic arm today's levels honestly).
That is a new capability, not a blindness repair, and belongs in its own task.

---

## Evolution #4 — 2026-09-18 (T-360): the AGENTIC arm's output cap, 1500 → 3000

**Not a prompt change and not an information-set change.** The arm sees exactly
what it saw yesterday: same prompt, same tools, same bundle, same model. Only
how much it is permitted to WRITE changes. It is logged here because a
generation parameter is provenance for every note produced after it, and a
reader comparing notes across 09-18 must be able to see that something moved.

**Why.** Measured from the raw archives before anything was touched:

| date | preamble | JSON part | braces balanced | note |
|---|---:|---:|---|---|
| 09-15 | 880 | 3524 | yes | ✅ |
| 09-16 | 2869 | 2177 | no | ✗ |
| 09-17 | 2587 | 2460 | no | ✗ |
| 09-18 | 2664 | 2251 | no | ✗ |

The tool loop completed every time (5–7 calls). The arm's prose preamble before
the note roughly **tripled**, and the 1500-token cap then cut the JSON
mid-value. Coverage fell **84.4% → 33.3%** while the constrained arm held 100%.

**The control arm is untouched, deliberately.** The new cap lives in its own
`tiers.daily_agentic` block rather than on the shared `daily` tier, because the
constrained analyst is this experiment's CONTROL and is at 100% coverage.
Raising a shared parameter to fix the treatment arm would have silently changed
the baseline — the confound the 09-04 symmetry ruling exists to prevent.

**Pre-stated outcome measure:** agentic note coverage over the next 10 sessions.
The prediction is that it returns to the constrained arm's level (≥ 80%), and
that `invalid:truncated` does not appear. If coverage stays low, the cap was not
the binding constraint and the next hypothesis is the preamble itself (a
structured final-answer contract), not more budget.

**Revert ID:** delete `tiers.daily_agentic` from `config/llm_settings.json`; the
agentic path falls back to the governor's cap with no code change.

**Cohort impact: NONE.** No new cohort, no stamp. `price_fed` from 2026-09-11
stands, and the book-comparison common window remains 2026-09-11. A note that
now completes where it previously truncated is the same arm answering the same
question with the same inputs — the counterfactual is "no note at all", not "a
different note".

---

## Evolution #5 — 2026-11-30 (T-419): the `no_action_reason` cap, 300 → 2000 characters

**Not a prompt change and not an information-set change.** Both analyst arms see
what they saw yesterday. Only a VALIDATION bound moves
(`note_schema.NO_ACTION_REASON_MAX_CHARS`), and it is logged here for the reason
Evolution #4 was: it decides which notes exist after it.

**Why.** No prompt states a length for `no_action_reason` (they ask for "one
line"), and a breach voided the whole note — its predictions with it. Replaying
all 150 archived replies through the real services (the replay matches the
cloud's note files on all 150 days at the old cap), nine notes were lost to it:

| arm | dates | characters |
|---|---|---:|
| agentic | 09-21, 10-05, 10-09, 10-20, 11-03, 11-16, 11-27, 11-30 | 309–461 |
| constrained | 11-10 | 333 |

Nine of the agentic arm's 18 stated reasons are 300 characters or more. The text
is stored exactly as written; past 2000 the note is still refused whole.

**Pre-stated outcome measure:** over the next 20 sessions, zero notes in either
arm rejected for `no_action_reason`. A rejection at the new bound means the
replies have changed character, and the question is then why, not a higher bound.

**Revert ID:** set `NO_ACTION_REASON_MAX_CHARS = 300` in
`intelligence/analyst/note_schema.py` (one line; readers and writer share it).

**Cohort impact: no new cohort, but a visible coverage step.** A no-view day whose
reason runs past 300 characters now leaves a note where it used to leave none, in
both arms alike. The nine voided notes stay missing; they are not backfilled.
Readers re-validate with their own copy of the schema, so the readers' images
(the shadow books, account 3's constructor) must carry the bound no later than
the writer's.

---

## `event_interpreter/v2` — the resolver is the claim (evidence 2026-11-30, bumped 2026-11-30, T-419)

**Version + file:** `event_interpreter/v2` — `config/prompts/event_interpreter/v2.txt`,
SHA-256 `a01ae6c2e3f93c4877a7104eed4382fcc2bc348291bfb7ca82ac4ef45e371f09`.
`v1.txt` stays on disk unmodified (`ecd3cbda…9b1b`). A test pins both hashes.

> **[2026-11-30, added the same day] THE TEXT OF v2 WAS REVISED ONCE BEFORE ITS FIRST
> USE.** The hash above is the FIRST text's. The file on disk is now
> `b6be18892cb4bd631f1c88c3f37e04cc21b97062e1f6cdb31e7eda965fd3ec2a`. No forward
> record carries the first hash: the event ledger was empty when the text changed.
> What changed, why, and what it was tested on are in **"Revision before first
> use"** at the end of this entry. Everything between here and that note describes
> the first text and is left as it was written.

**Scope of change** (by `diff v1.txt v2.txt`). Byte-identical to v1: the role
lines, the SECURITY paragraph, the output-object header, the event taxonomy,
`materiality` and `direction` (lines 2–4 and 6–22). Changed: the version line;
the output-format sentence (still "JSON only", reworded); `rationale` gains
"Your reasoning goes here."; and from the `predictions` block to the end —
resolvers and the closing rules — the file is rewritten. v1 showed two resolver
examples and one `op`; v2 states the three resolver types an event call may use,
every field, the six `relative_return` ops with their exact comparison, and ONE
sentence per resolver that the statement must be. It also forbids negation, a
price level from memory, and any claim the three resolvers cannot express. It
ships with `event_call/v2` (`event_schema.EventPrediction`), which refuses a
statement that is not its resolver's sentence, and with four new ops in the
eval harness (`gte`, `lte`, `within`, `outside`).

**Trigger.** The first 109 live replies under v1 (2026-11-25 .. 11-30), replayed
offline. None was ever accepted (a parsing defect, fixed in the same task), so
this is what the ledger WOULD have held:

| of the 134 predictions v1's schema accepts | count |
|---|---:|
| a two-sided band ("within ±3 %") on a one-sided resolver | 33 |
| "underperforms by more than X" with the margin's sign reversed | 9 |
| already expired on the day they were made | 8 |

A stock that fell 20 % would have scored a "within ±3 %" claim TRUE. Beyond
those, 42 predictions used a resolver type or op the harness does not have, and
negated statements were scored as their opposite ("will not outperform by more
than 150 bps" on a resolver that scores outperforming by more than 150 bps).

**Pre-stated outcome measure** (written 2026-11-30, before any forward v2 record):

1. **Primary — nothing is scored on a claim nobody made.** In a hand read of the
   first 50 accepted predictions, the model's `statement` and the rendered
   `claim` beside it say the same thing in all 50. One disagreement is a defect
   in `prediction_problem`, to be fixed there — not in the prompt.
2. **The desk still gets through.** At least 70 % of replies are accepted over
   the first 100 forward calls. The live smoke was 10 of 10, which with ten calls
   supports no figure tighter than that. Below 50 % the daily line's
   `invalid_reasons` names the rule that is biting; read it before editing anything.
3. **Guardrail — no price from memory.** `price_above` appears only where the
   document states the level (the service refuses any other).
4. **Honest null.** Acceptance is not skill. Whether the calls are any good is
   the forward bar pre-registered in
   `docs/Audit/event_interpreter_design_t304_2026_07_10.md`, which this bump does
   not touch.

**Revert ID.** Not one edit. `event_call/v2` refuses every v1-shaped reply (0 of
the 109 archived ones pass), so restoring `v1.txt` in
`paper_trader/intel_pulse.py` alone would leave a desk that keeps nothing. A
revert is the whole T-419 event-contract commit.

**Cohort note: there is no v1 cohort.** The event ledger was empty at the bump,
so every forward event record is v2 from its first row. The analyst arms are
untouched: their notes are still validated against resolver/v1, which refuses
the four new ops, and a test locks that.

**The smoke is not a forward record.** Ten paid calls on 2026-11-30 (ten documents
filed 11-25 and 11-27, $0.06) went to a scratch directory, never the ledger. Two
of the replies are vendored as test fixtures.

**Addendum, 2026-11-30 (review round 3) — the prompt is unchanged; what accepts
its replies is stricter.** Same file, same SHA-256, no version bump: no record
exists yet, and the prompt already says "copy the sentence and fill in the
values". An independent review got 37 of 106 adversarial statement/resolver
pairs through the first cut of `event_call/v2`, which checked a statement by
rules over its words, and scored as a different claim. The schema now requires:

- the statement to EQUAL the resolver's sentence (whitespace, case and one final
  period aside). Measure 1 above is therefore mechanical for the statement; the
  hand read still checks the rendered `claim`;
- the resolver's subject (`symbol` / `symbol_a`) to be the document's own
  issuer, and `symbol_a != symbol_b`;
- a trading session inside the window (`core/nyse_calendar.py`);
- the five fields the service owns (`as_of`, `source`, `document_ref`, `symbol`,
  `file_date`) to be the service's: a reply that states another value is refused.

Re-run on the final code: the reviewer's 106 pairs — 15 accepted, each of them
the resolver's own sentence, none scored as another claim; the 109 archived v1
replies — 0 accepted; the 10 smoke replies — 10 accepted, all 19 statements
byte-equal to the sentence and about the issuer. Known cost, to watch under
measure 2: a statement that writes a level as `35.00` or `$35` where the
resolver holds `35` is refused (`statement_not_canonical`); no `price_above`
prediction has been observed yet.

**Revision before first use, 2026-11-30 (review round 4) — the text of v2 was
edited in place, once, and this is why that was allowed.** A prompt is edited by
bumping its version, never in place: a record's `prompt_version` must name one
text. That rule protects records. On 2026-11-30 there were none — the event
ledger was empty, the interpreter had never had a reply accepted, and the first
text had been sent to the model exactly ten times, in a smoke that wrote to a
scratch directory. So the director ruled the text be corrected under the same
version rather than leave a `v2` that was never used and start the record at
`v3`. From the first forward record on, the rule holds without exception.

- **Hashes.** First text `a01ae6c2e3f93c4877a7104eed4382fcc2bc348291bfb7ca82ac4ef45e371f09`;
  revised text `b6be18892cb4bd631f1c88c3f37e04cc21b97062e1f6cdb31e7eda965fd3ec2a`
  (pinned by `tests/test_t419_event_resolver_contract.py`). `v1.txt` unchanged.
- **Why.** The first text said "start_date is file_date or later". A document is
  called up to three days after it is filed, so a window that opens at the filing
  date counts closes already known when the model is asked: a drawdown that has
  happened, a relative move already made. 18 of the 19 windows of the first smoke
  opened at the filing date. For a forward record that decides a prediction
  before it is written.
- **Scope of change** (by `diff`, 18 lines added and 9 removed, in seven places;
  the role lines, the SECURITY paragraph, the taxonomy, the eleven sentences and
  the closing rules are byte-identical):
  1. `start_date` is `as_of` or later, never earlier — said for `relative_return`,
     for `dd_exceeds` and in the dates paragraph; the worked example now says
     which `as_of` it was written for;
  2. `symbol_b` is exactly one of twelve named funds (SPY and the eleven sector
     SPDRs) where the first text said "SPY, or a sector ETF";
  3. the bounds the schema enforces: a margin at most 10000 bps and a band at
     least 1 (the table's `M (> 0)` became `M (≥ 1)`), a drawdown threshold from 1
     to under 100, a level above 0, an end date within 365 days of `as_of`;
  4. a window must hold a trading day; `symbol` / `symbol_a` is the bundle's own
     symbol; the five fields the service fills are to be omitted, or equal the
     bundle's.
- **What it ships with** (`event_schema`, same commits): `window_starts_before_as_of`,
  `resolver_benchmark_not_allowed`, `resolver_value_out_of_bounds`,
  `expiry_too_far`, a tighter ticker pattern, and exact arithmetic for a move that
  lands on its threshold (`eval_harness`, event-ledger records only).
- **The first text's ten replies against the revised rules:** recorded below with
  the revised text's own smoke.
- **Pre-stated outcome measures: unchanged** (1–4 above). Measure 2's floor for
  the bounded smoke of the revised text was set before it ran: at least 7 of 10
  replies accepted, or stop and report before changing anything else.

**The smoke of the revised text, 2026-11-30 (not a forward record).** Ten paid
calls through the real `run_forward`, the real SEC body fetch and the real model
adapter into a scratch directory — the same ten documents as the first smoke
(three filed 11-27, seven filed 11-25; called 11-30), `claude-haiku-4-5-20251001`,
$0.0599 by the cost governor's own rows (41,361 input / 3,702 output tokens).

| | first text | revised text |
|---|---:|---:|
| replies accepted when written | 10 of 10 | 10 of 10 |
| the same replies against the final rules | 1 of 10 | 10 of 10 |
| predictions | 19 | 15 |
| statements byte-equal to the resolver's sentence | 19 | 15 |
| windows opening before the call date | 18 | 0 |
| windows opening on the call date | 1 | 15 |
| benchmark | SPY ×18 | SPY ×14, XLU ×1 |

Nine of the first text's ten replies are refused under the final rules, each for
`window_starts_before_as_of` and for nothing else. The tenth (one prediction,
its window on the call date) is accepted. Under the revised text the resolver
shapes were `within` ×10, `gt` ×2, `lt` ×2, `gte` ×1: no `price_above` and no
`dd_exceeds`, so the level rules and the drawdown bounds have still not met a
live reply. All ten replies were fenced, as before. Two are vendored as
`tests/fixtures/t419/event_replies_v2_revised_2026_11_30.json`; the first text's
two stay beside them.
