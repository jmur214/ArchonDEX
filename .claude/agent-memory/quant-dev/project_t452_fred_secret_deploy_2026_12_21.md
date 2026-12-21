---
name: project-t452-fred-secret-deploy
description: T-452 deploy half (FRED_API_KEY as a jobdef secret on all 3 paper accounts) — branch t452-fred-secret-deploy bbb02450, unmerged; the drift-gate rule; account-1 template and deploy-script hazards found and NOT fixed
metadata:
  type: project
---

Built 2026-12-21 on branch `t452-fred-secret-deploy` (commit bbb02450, base a3c914a9). NOT merged, nothing deployed, no AWS writes.

What it does: `redeploy_one_account.py --add-secret ENV=SECRET_ID` (checks (a) exists, (b) the LIVE exec role grants it, (c) not already bound; an identical binding = "ALREADY PRESENT", image-only), `provision_paper_fleet.py --exec-grants-only [--execute]` (union only), FRED last in every template, and the drift gate comparing each SCHEDULE-FIRED revision's `secrets` to its template, both ways.

**Drift-gate rule (decided here):** a template AHEAD of live is a finding, "NOT YET DEPLOYED", that names the clearing redeploy. On 2026-12-21 live read exactly 4 findings (1 missing grant + 3 jobdefs). After the runbook it prints "No drift.". I proved this offline on the real live revisions 49/31/19: after = [].

**Why:** the user approved the key as a job secret plus the deploy. The director runs the runbook in docs/Core/execution_manual.md ("RUNBOOK — the FRED API key on all three paper accounts").

**Review round (same day, APPROVE WITH REQUIRED FIXES → commit 9c67f91d):**
- The redeploy tool now reads the schedule FIRST and refuses when the newest ACTIVE revision is not the fired one. Its own readback refusal leaves such an orphan.
- The gate treats only ResourceNotFoundException as "absent". A throttled read is a finding.
- The exec union refuses to rewrite any statement it would widen.
- Runbook: the USER creates the secret in the console, because the director's CLI user cannot CreateSecret outside `archondex/alpaca-paper*`. The rollout is STAGED with offense-sso as the canary. Account 2 exits 70 every day (halted by design) but still reaches `7. ALTDATA`. FAILED with NO exit code is the start-failure signature.

**How to apply:** if asked about FRED in the cloud, check whether `archondex/fred-api` exists (it did NOT on 12-21) and whether the branch is merged. Found and NOT fixed (propose): job_definition.json's retryStrategy is attempts=1, but live account 1 has attempts=2 plus evaluateOnExit. deploy_paper_cloud_trigger.sh blind-PUTs a ONE-ARN exec policy, which revokes every other grant. Its documented `--schedule-disabled` disarms the live account-1 schedule. I added a caution in the manual only. Related: [[reference-aws-batch-jobdef-and-cli-quirks]], [[project-t452-fred-api-route]].
