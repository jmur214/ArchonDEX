# Apply procedure — T-401, the restated `momentum_satellite` and `quality_satellite` books

> **APPLIED 2026-11-17 21:39 ET on the user's word. DO NOT RUN IT AGAIN.** Both live books carry
> `restatement` + `splits_applied`, checked again 2026-12-15; the originals are archived under
> `ops/t401_book_restatement/original/` with the step-1 md5s. Only step 6 (rollback) is still live, and it
> now discards every day since 2026-11-17. The record is the T-401 row of `docs/State/TASK_LEDGER.md`.
> The text below is as reviewed before the apply.

**Status (as written 2026-11-17):** PROPOSED. Not applied. Applying it is the user's word (paper path, propose-first).
Reviewed by execution (T-401 rounds 1–3, 2026-11-17). Written by the T-401 builder; the
operator who runs it is a human with write credentials.

> **STOP RULE — read first.** Run every block below with `set -euo pipefail`. **Stop on ANY
> non-zero exit, any refusal message, any md5 that differs from the one stated, and any
> HTTP 409/412.** Nothing here retries automatically and nothing continues past a failure.
> A stop is always safe: before step 4 nothing live has changed; after it, each book stands
> or falls alone (step 4).

## What it changes
Two objects in account 1's state prefix, nothing else:

| book | key | built from (md5 = S3 ETag) | restated file md5 |
|---|---|---|---|
| momentum_satellite | `paper_state/data/state/book_momentum_satellite.json` | `1b671e7742329077e9bd4d1e5e06d2dc` | `b0ab8794d9ae04d3d9bfe22170a5b8b7` |
| quality_satellite | `paper_state/data/state/book_quality_satellite.json` | `baf35797e3663c2edba5ee7152a969e0` | `6db4b3fe15532be04fee56d1477bb66c` |

Read-only build input: `paper_state/data/state/book_spy_null.json`, md5
`7119a0d64ec7ada570b344c6db0873fd` (the replay cross-check for quality's SPY).
Feed payload: `tests/fixtures/corporate_actions/alpaca_corporate_actions_2026_11_05.json`, md5
`fadd7beaeb0509cbcabf3e752a0f4ee9`. Derived closes on those inputs: momentum
`3c55627bd281150576ca74fdeef228aa`, quality `46c7656733506967f327d0b9bafd4dc8`.

Restated numbers (book_growth, recorded → restated): momentum 11-05 0.220097 → 0.875341,
11-17 0.220299 → 0.876143; quality 11-05 0.870198 → 1.024452, 11-17 0.848852 → 0.999372; the
parked 11-16 row's held nav restated too (momentum 23,028.1278 → 91,589.4978, quality
86,907.3162 → 102,333.9366), still degraded, recorded values kept. Days before 11-05 are
byte-identical; the twin (SPY) side is unchanged; `cash_adj_*` is not restated (labelled).

## Facts the procedure rests on
- **The bucket is treated as UNVERSIONED** (`head-object` shows `VersionId None`; the CLI user
  cannot read the versioning setting). The archive copy in step 3 is the only rollback.
- **A run overwrites an upload it straddles.** `CloudState.push` copies every durable path
  unconditionally (`paper_trader/cloud_state.py:330-340`): a job that pulled before the upload
  and pushes after it silently replaces the restated file with the old one plus a new day.
- **Account 1's schedule** (per `scripts/deploy_paper_cloud_trigger.sh`; the live schedule is
  UNVERIFIED): `archondex-paper-daily`, `cron(45 9 ? * MON-FRI *)` America/New_York, job
  `paper-cloud-day` on `archondex-backtest-queue`, job definition `archondex-paper-cloud-day`;
  2 container attempts × 1,800 s; scheduler retries up to 3,600 s.
- **UNVERIFIED:** that the operator's credentials can write to `ops/` and to `paper_state/`;
  that this bucket enforces S3 conditional writes (CLI 2.34.45 exposes `--if-match` /
  `--if-none-match` / `--copy-source-if-match`; enforcement cannot be shown without a write).
- **The originals are durable only once the T-401 branch merges** — they are committed as
  `tests/fixtures/corporate_actions/book_{momentum_satellite,quality_satellite,spy_null}_real_2026_11_17.json`.
  Until then the S3 objects and the step-3 archive are the only copies.
- Run every tool from a `git archive` copy of the merged tree with **no `data/`** (several
  modules write `ROOT/data/intel` regardless of their state root).

## Step 0 — the window and the job gate (before steps 3 and 4, and before any rollback)
**Window:** never between **09:30 and 11:00 ET** on a weekday. (Worst case a scheduler retry
submits at 10:45 and two 30-minute attempts end ~11:45 ET — prefer 09:30–12:00.) The job gate
is the hard check; the window only makes it unlikely to fire.

```bash
set -euo pipefail
OUT=$(aws batch list-jobs --profile archondex --job-queue archondex-backtest-queue \
        --filters name=JOB_DEFINITION,values=archondex-paper-cloud-day \
        --query 'jobSummaryList[].[jobId,status,createdAt]' --output text)
ACTIVE=$(printf '%s\n' "$OUT" | awk 'NF && $2!="SUCCEEDED" && $2!="FAILED"')
if [ -n "$ACTIVE" ]; then echo "REFUSE — active or unknown-status job(s):"; echo "$ACTIVE"; exit 1; fi
echo "gate: no active archondex-paper-cloud-day job"
```

The filter is by JOB DEFINITION (any revision), never by job name. With a filter, Batch
returns jobs of every status; do NOT add `--job-status` (Batch rejects the pair). SUBMITTED,
PENDING, RUNNABLE, STARTING, RUNNING or any status not SUCCEEDED/FAILED refuses; so does any
error from the call (`set -e`).

## Step 1 — fresh copies and the ETags to condition on
```bash
set -euo pipefail
B=archondex-results-407539788432; W=$(mktemp -d /tmp/t401_apply.XXXX); mkdir "$W/orig"
for K in book_momentum_satellite book_quality_satellite book_spy_null; do
  aws s3api get-object --profile archondex --bucket "$B" --key "paper_state/data/state/$K.json" \
      "$W/orig/$K.json" --query ETag --output text > "$W/orig/$K.etag"
done
md5 "$W/orig/"*.json; cat "$W/orig/"*.etag
```
Each md5 must equal the table above (spy_null `7119a0d6…`). **If a book's md5 differs, a run
has appended a day:** do not use the 11-17 outputs for that book — continue to step 2 with this
copy, expect new md5s, and review the printed before/after table before going on.

## Step 2 — build (in the `git archive` copy, no `data/`)
```bash
set -euo pipefail
F=tests/fixtures/corporate_actions/alpaca_corporate_actions_2026_11_05.json
md5 "$F"                                        # must be fadd7beaeb0509cbcabf3e752a0f4ee9
python -m scripts.derive_live_book_closes --state "$W/orig/book_quality_satellite.json" \
    --book quality_satellite --out "$W/closes_quality.json" \
    --cross-check spy_null="$W/orig/book_spy_null.json"
python -m scripts.derive_live_book_closes --state "$W/orig/book_momentum_satellite.json" \
    --book momentum_satellite --out "$W/closes_momentum.json" --agree-with "$W/closes_quality.json"
python -m scripts.check_marks_in_day_range --closes "$W/closes_quality.json" \
    --ohlc-dir "$W/yf_quality" --fetch --split QUAL:2026-11-05:4
python -m scripts.check_marks_in_day_range --closes "$W/closes_momentum.json" \
    --ohlc-dir "$W/yf_momentum" --fetch --split MTUM:2026-11-05:4
python -m scripts.repair_live_book_split_2026_11_05 --state "$W/orig/book_momentum_satellite.json" \
    --book momentum_satellite --split MTUM:2026-11-05:4 --closes "$W/closes_momentum.json" \
    --feed-json "$F" --out "$W/restated/book_momentum_satellite.json"
python -m scripts.repair_live_book_split_2026_11_05 --state "$W/orig/book_quality_satellite.json" \
    --book quality_satellite --split QUAL:2026-11-05:4 --closes "$W/closes_quality.json" \
    --feed-json "$F" --out "$W/restated/book_quality_satellite.json"
md5 "$W/closes_"*.json "$W/restated/"*.json
```
- Each derivation must report exactly **1** start landing on the end state per side; the
  quality cross-check must reproduce every spy_null day; momentum must agree with quality's SPY.
- The second-source check re-runs over EVERY derived day, so any day appended since 11-17 is
  checked too; it must print `N/N prices inside their day's range` and exit 0. (Exit 2 = the
  fetch failed — retry later; a failed fetch leaves nothing that blocks the retry.)
- On unchanged inputs every md5 equals the values above.

## Step 3 — archive the live objects FIRST
```bash
set -euo pipefail
A=ops/t401_book_restatement/original
for K in book_momentum_satellite book_quality_satellite; do
  aws s3api copy-object --profile archondex --bucket "$B" --key "$A/$K.json" \
      --copy-source "$B/paper_state/data/state/$K.json" \
      --copy-source-if-match "$(cat "$W/orig/$K.etag")" --if-none-match '*'
  aws s3api get-object --profile archondex --bucket "$B" --key "$A/$K.json" "$W/archived_$K.json" >/dev/null
done
md5 "$W/archived_"*.json                         # each must equal its step-1 md5
```
The copy is conditional on the exact object step 1 read and never overwrites an archive. Stop
if either fails or an md5 differs. (Optional, the record: upload `$W/closes_*`, the
`*.provenance.json` files and `$W/restated/*` under `ops/t401_book_restatement/`.)

## Step 4 — the conditional upload, each book on its own
Run the step-0 gate again first. Then:
```bash
set -euo pipefail
for K in book_momentum_satellite book_quality_satellite; do
  aws s3api put-object --profile archondex --bucket "$B" --key "paper_state/data/state/$K.json" \
      --body "$W/restated/$K.json" --content-type application/json \
      --if-match "$(cat "$W/orig/$K.etag")"
  aws s3api get-object --profile archondex --bucket "$B" --key "paper_state/data/state/$K.json" \
      "$W/live_$K.json" >/dev/null
  cmp "$W/live_$K.json" "$W/restated/$K.json" && echo "$K applied"
done
```
- A **412** means that object changed after step 1 (a run landed): that book is NOT applied;
  take it back to step 1 in a later window. The other book is unaffected.
- **The books are independent.** If one upload fails, the other's restated object stands and is
  consistent on its own; never "complete" the failed one by hand.

## Step 5 — the first artifact (after the next scheduled account-1 run)
Download both objects again and check, for each:
1. The object still carries the `restatement` block and `splits_applied`
   (`["MTUM:2026-11-05"]` / `["QUAL:2026-11-05"]`). This proves the run PULLED the restated
   file — a run that pulled the old one would have pushed a file without them.
2. Exactly one new day, `degraded: false`, with no `splits_applied` field on it (a parked day
   names its reason — investigate it).
3. Momentum's new `book_growth` = (1334 × MTUM_t + 37.0778) / 100,000 ≈ 0.876143 × MTUM_t /
   65.6501, with MTUM_t the new `last_px["MTUM"]` (exact when the rule did not trade).
   Quality's ≈ (108 × SPY_t + 363 × QUAL_t + 226.3483) / 100,000 (a one-share rebalance moves
   it by cents).
4. `python -m scripts.fleet_health` no longer lists the two "implausible one-day gap … on
   2026-11-05" problems.
5. The run's log line `LIVE-BOOK[momentum_satellite] … nav=8xxxx` (not 22xxx).

## Step 6 — rollback (same window and job gate as step 0)
```bash
set -euo pipefail
for K in book_momentum_satellite book_quality_satellite; do
  E=$(aws s3api head-object --profile archondex --bucket "$B" \
        --key "paper_state/data/state/$K.json" --query ETag --output text)
  aws s3api copy-object --profile archondex --bucket "$B" --key "paper_state/data/state/$K.json" \
      --copy-source "$B/ops/t401_book_restatement/original/$K.json" --if-match "$E"
  aws s3api get-object --profile archondex --bucket "$B" --key "paper_state/data/state/$K.json" \
      "$W/rolled_back_$K.json" >/dev/null
done
md5 "$W/rolled_back_"*.json                      # each must equal its step-1 md5
```
**A rollback discards every day the live run appended after the restatement** — the archived
original ends at 2026-11-17. Roll back a single book by running the loop body for it alone.
