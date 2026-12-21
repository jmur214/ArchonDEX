#!/usr/bin/env python
"""T-288 — provision the paper FLEET accounts 2 & 3 (offense_sso, sleeve_btc).

IDEMPOTENT: every step create-or-updates. Reuses the shared IAM roles, SNS topic,
Batch queue, and results bucket from the account-1 deploy (scripts/
deploy_paper_cloud_trigger.sh) — this ONLY adds the per-account jobdef +
schedule (DISABLED) + dead-man's-switch alarms, and extends the exec role's
secret-read policy to the two new secrets.

Per-account isolation:
  * own Secrets-Manager secret        (creds injected by the jobdef `secrets`)
  * own S3 state prefix               (ARCHONDEX_PAPER_STATE_PREFIX)
  * own strategy                      (ARCHONDEX_PAPER_STRATEGY)
  * own CloudWatch metric DIMENSION   (ARCHONDEX_PAPER_ACCOUNT — explicit, never
                                       a default, so the 3 alarms can't collide)
  * own schedule (staggered, DISABLED) + own alarms

Schedules are created DISABLED — each is enabled only AFTER a clean armed run,
by the user's word (same gate as account 1). PAPER only.

Every account also binds the SHARED FRED API key (T-452, 2026-12-21: FRED refuses
scripted CSV downloads since 12-18; every account runs the alt-data step, whose FRED
pulls read the official API when FRED_API_KEY is set). The secret
`archondex/fred-api` must exist before this script runs — it refuses otherwise,
rather than rendering a jobdef that silently drops the key.

Usage:  python scripts/provision_paper_fleet.py --image <ecr-ref>
        python scripts/provision_paper_fleet.py --exec-grants-only [--execute]
            ONLY the exec role's secret-read union (live ∪ fleet ∪ FRED; never
            revokes; readback-verified). Dry run unless --execute. No jobdef,
            schedule or alarm is touched.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from typing import Any, Dict, Iterable, List, Optional, Sequence

PROFILE, REGION = "archondex", "us-east-1"
ACCOUNT = "407539788432"
BUCKET = f"archondex-results-{ACCOUNT}"
QUEUE = "archondex-backtest-queue"
EXEC_ROLE = "archondex-paper-exec-role"
JOB_ROLE = "archondex-paper-job-role"
SCHED_ROLE = "archondex-paper-scheduler-role"
TOPIC = f"arn:aws:sns:{REGION}:{ACCOUNT}:archondex-paper-alerts"
SECRET_BASE = "archondex/alpaca-paper"
# T-452: ONE shared secret, bound on EVERY account (all of them run the alt-data
# step). The env name is also the JSON key inside the secret.
FRED_SECRET = "archondex/fred-api"
FRED_ENV = "FRED_API_KEY"

# (account key, strategy, schedule minute, metric-dimension value = key)
# `secret` defaults to the key; set it explicitly when an account INHERITS another
# slot's secret (see ai-trader below).
FLEET = [
    # (HISTORY: this slot ran the T-298 damped-offense spec until 2026-09-10. Its
    # science is NOT lost — the question lives on in the damped_offense_t298 virtual
    # book, which keeps accruing untouched.)
    # T-350 ACT 2 — REPURPOSED IN PLACE to the DEPLOY CANDIDATE. The account key,
    # its secret, its S3 prefix and its alarm names are all UNCHANGED on purpose: a
    # cosmetic rename touches IAM ARNs and the jobdef binding, which is the
    # deploy-drift class that produced the July outage. Only the STRATEGY changes.
    # The offense question is not lost — it lives on in the damped_offense_t298
    # virtual book, which keeps accruing untouched.
    # CORRECTION (T-425, 2026-12-01): the two notes above were never true. The
    # damped_offense_t298 book never accrued a clean day — its stance feed was
    # unreachable from the account-1 run from its first session — and it is now
    # RETIRED. Its record is the frozen S3 object plus
    # Archive/paper_trader_damped_offense_t425/. Comment-only: nothing here renders.
    dict(key="offense-sso", strategy="deploy_candidate", minute=50,
         # T-327 ruling (2026-08-28): a dormant account's dead-man alarm sat in
         # standing ALARM for six weeks — noise that blunts the channel. While
         # `dormant` is set, the alarms are provisioned with ACTIONS DISABLED and
         # the reason stamped in the description (the drift gate asserts the
         # marker). REMOVE this key at Act-2 arming, re-provision, then prove one
         # ALARM→OK→ALARM transition (the drill-3 arming protocol) before
         # trusting the alarm.
         # ARMED 2026-09-11 at the Act-2 transition: the legacy position is closed,
         # the account is flat, and it now carries the deploy candidate. `dormant`
         # is removed so the alarms come up with ACTIONS ENABLED — and per the
         # arming protocol that is not enough on its own: a fresh
         # ALARM→OK→ALARM transition must be PROVEN before the alarm is trusted.
         ),
    # --- T-329 ACCOUNT 3 = the stage-2 AI trader (the constrained analyst's
    # validated note → real paper orders). It INHERITS the dormant btc-sleeve slot:
    #
    #   * the SECRET keeps its historical name `archondex/alpaca-paper-btc-sleeve`.
    #     It is ALIASED here, never renamed — a rename touches IAM ARNs and the
    #     jobdef binding, which is the deploy-drift class that produced the July
    #     outage. Cosmetics are not worth a live-resource edit.
    #   * the physical Alpaca sub-account was verified FLAT from the broker before
    #     ignition (positions=0, open_orders=0), never from dashboard memory.
    #   * the STATE PREFIX is NEW (`paper_state_ai_trader`), not inherited. The
    #     btc-sleeve prefix holds the 2026-07-08 armed-run journal/ledger/tracker;
    #     reusing it would open the AI trader's book with somebody else's page,
    #     which is the opposite of what a forward record certifies. The old prefix
    #     is left intact in S3 as the archive ([NN-ARCHIVE]).
    #   * 9:55 ET — after account-1's 9:45 pulse, whose push completes the notes
    #     prefix this account cross-reads. (Correctness does not depend on it: the
    #     constructor consumes YESTERDAY's note by construction.)
    dict(key="ai-trader", strategy="llm_analyst", minute=55,
         secret="btc-sleeve", state_prefix="paper_state_ai_trader"),
    # RETIRED — btc-sleeve. Its science moved to the VIRTUAL btc_shadow book (which
    # keeps accruing, unaffected) and the user's 3-account cap reserved this slot for
    # stage 2. The jobdef + its DISABLED schedule are left inert rather than deleted
    # ([NN-ARCHIVE]); they are deliberately absent from this list so a re-run of this
    # provisioner can never resurrect a second strategy pointed at the SAME Alpaca
    # account the AI trader now trades.
    #   dict(key="btc-sleeve", strategy="sleeve_btc", minute=55),
]

# The live schedule shape, matching account-1's `archondex-paper-daily`. These were
# added to the LIVE schedules by hand and never written back here — so the checked-in
# provisioner used to render a schedule with NO DLQ and AWS's 185-retry default, and
# re-running it would have silently reverted both. Written back now; every deploy
# still diffs rendered-vs-live first.
DLQ_ARN = f"arn:aws:sqs:{REGION}:{ACCOUNT}:archondex-scheduler-dlq"
RETRY_POLICY = {"MaximumEventAgeInSeconds": 3600, "MaximumRetryAttempts": 3}


def aws(*args, capture=True):
    cmd = ["aws", *args, "--profile", PROFILE, "--region", REGION]
    r = subprocess.run(cmd, capture_output=capture, text=True)
    if r.returncode != 0 and capture:
        raise RuntimeError(f"aws {' '.join(args[:2])} failed: {r.stderr.strip()[:300]}")
    return r.stdout.strip() if capture else ""


def secret_arn(suffix: str) -> str:
    return aws("secretsmanager", "describe-secret", "--secret-id",
               f"{SECRET_BASE}-{suffix}", "--query", "ARN", "--output", "text")


def fred_secret_arn() -> str:
    """The shared FRED secret's ARN (describe-secret; the value is never read).
    Missing → a loud failure: rendering without it would silently drop the key."""
    try:
        return aws("secretsmanager", "describe-secret", "--secret-id", FRED_SECRET,
                   "--query", "ARN", "--output", "text")
    except RuntimeError as e:
        raise RuntimeError(f"{FRED_SECRET} cannot be resolved ({e}) — create it first "
                           f"(execution manual: the FRED key deploy runbook). Refusing "
                           f"to render jobdefs without {FRED_ENV}.") from e


def role_arn(name: str) -> str:
    return aws("iam", "get-role", "--role-name", name, "--query", "Role.Arn", "--output", "text")


def _live_secret_arns() -> list:
    """Every ARN the LIVE exec-role policy already grants. Absent policy → [].

    FAILS CLOSED on any other read error. Treating "could not read" (expired creds,
    a denied GetRolePolicy, a throttle) as "grants nothing" would make the union
    below PUT a document without the live-only grants — the exact revocation the
    union exists to prevent, with nothing in `dropped` to catch it."""
    r = subprocess.run(
        ["aws", "iam", "get-role-policy", "--role-name", EXEC_ROLE,
         "--policy-name", "read-alpaca-paper-secret", "--query", "PolicyDocument",
         "--output", "json", "--profile", PROFILE, "--region", REGION],
        capture_output=True, text=True)
    if r.returncode != 0:
        if "NoSuchEntity" in r.stderr:
            return []
        raise RuntimeError(f"cannot read the LIVE exec-role policy — refusing to "
                           f"write one blind: {r.stderr.strip()[:300]}")
    stmts = json.loads(r.stdout).get("Statement", [])
    stmts = [stmts] if isinstance(stmts, dict) else list(stmts)
    unsafe = _union_unsafe_statements(stmts)
    if unsafe:
        raise RuntimeError(
            "REFUSING to rewrite the exec-role policy: the union re-renders EVERY "
            "statement as one unconditional Allow secretsmanager:GetSecretValue, so "
            "these live statements would be widened or lost — " + "; ".join(unsafe)
            + ". Reconcile the policy deliberately; nothing was written.")
    out = []
    for st in stmts:
        res = st.get("Resource", [])
        out += [res] if isinstance(res, str) else list(res)
    return out


def _union_unsafe_statements(stmts: List[Dict[str, Any]]) -> List[str]:
    """Every live statement the union could NOT reproduce faithfully. The union is only
    a union when each statement already IS what it writes: Effect Allow, Action exactly
    secretsmanager:GetSecretValue (a string or a one-item list), a Resource, and no
    Condition / NotAction / NotResource. Anything else — a Deny, a DescribeSecret-only
    Allow, a conditional Allow — would be widened to an unconditional read grant."""
    bad = []
    for i, st in enumerate(stmts):
        act = st.get("Action")
        act = act[0] if isinstance(act, list) and len(act) == 1 else act
        why = [w for w, hit in (
            (f"Effect {st.get('Effect')!r}", st.get("Effect") != "Allow"),
            (f"Action {st.get('Action')!r}", act != "secretsmanager:GetSecretValue"),
            ("no Resource", not st.get("Resource")),
            *((f"has {k}", k in st) for k in ("Condition", "NotAction", "NotResource")),
        ) if hit]
        if why:
            bad.append(f"statement {i} ({st.get('Sid', 'no Sid')}): {', '.join(why)}")
    return bad


def extend_exec_secret_policy(new_arns: Iterable[str], execute: bool = True) -> None:
    """Grant the exec role GetSecretValue on the account-1 secret + the new ones —
    as a UNION with whatever the live policy already grants, never a blind overwrite.

    This is the fix for a real near-miss. The live policy carries grants this script
    does not know about (notably `archondex/anthropic-api`, added out-of-band when the
    analyst was wired). Rendering the document from FLEET alone and PUT-ing it would
    have silently REVOKED them — a fleet-wide LLM blackout while every run still
    reported canonical. Read-modify-write plus a readback is the only safe shape for
    an IAM document whose live contents can legitimately exceed the template's.

    Nothing to add → no write at all. ``execute=False`` prints the plan only."""
    base = aws("secretsmanager", "describe-secret", "--secret-id", SECRET_BASE,
               "--query", "ARN", "--output", "text")
    live = _live_secret_arns()
    want = sorted(set(live) | {base} | set(new_arns))
    dropped = sorted(set(live) - set(want))
    assert not dropped, f"REFUSING to revoke live grants: {dropped}"
    added = sorted(set(want) - set(live))
    for a in added:
        print(f"  + grant {a.split(':secret:')[-1]}")
    if not added:
        print(f"  exec-role policy already grants all {len(want)} secret ARNs — no write")
        return
    if not execute:
        print(f"  (dry run — {len(added)} grant(s) NOT written; pass --execute)")
        return
    doc = {"Version": "2012-10-17", "Statement": [{
        "Sid": "ReadPaperSecrets", "Effect": "Allow",
        "Action": "secretsmanager:GetSecretValue",
        "Resource": want}]}
    aws("iam", "put-role-policy", "--role-name", EXEC_ROLE,
        "--policy-name", "read-alpaca-paper-secret",
        "--policy-document", json.dumps(doc))
    readback = sorted(_live_secret_arns())          # verify the WRITE, not the intent
    assert readback == want, f"readback mismatch: {readback} != {want}"
    print(f"  exec-role policy → {len(want)} secret ARNs "
          f"({len(want) - len(live)} added, 0 revoked, readback verified)")


def extend_scheduler_submit_policy(jobdef_names):
    """Grant the SCHEDULER role batch:SubmitJob on every fleet jobdef — as a UNION
    with whatever the live policy already grants, never a blind overwrite.

    This closes the T-329d ignition miss (2026-08-25): this script registered the
    ai-trader jobdef and created its schedule, but the scheduler role's submit
    policy still listed only the three older jobdefs — so every scheduled submit
    AccessDenied'd straight to the DLQ, with zero FAILED Batch jobs to notice.
    Same class as the July outage, one IAM layer over: IAM patterns and their
    consumers change together, so the script that adds a consumer must extend the
    pattern in the same run. Read-modify-write + readback, per the exec-role fix."""
    role, pol = SCHED_ROLE, "submit-paper-job"

    def _live():
        r = subprocess.run(
            ["aws", "iam", "get-role-policy", "--role-name", role,
             "--policy-name", pol, "--query", "PolicyDocument", "--output", "json",
             "--profile", PROFILE, "--region", REGION], capture_output=True, text=True)
        if r.returncode != 0:
            return []
        out = []
        for st in json.loads(r.stdout).get("Statement", []):
            res = st.get("Resource", [])
            out += [res] if isinstance(res, str) else list(res)
        return out

    live = _live()
    want = sorted(set(live) | {
        f"arn:aws:batch:{REGION}:{ACCOUNT}:job-definition/{n}:*" for n in jobdef_names})
    dropped = sorted(set(live) - set(want))
    assert not dropped, f"REFUSING to revoke live grants: {dropped}"
    if want == sorted(live):
        print(f"  scheduler-role submit policy already covers all {len(jobdef_names)} jobdefs")
        return
    doc = {"Version": "2012-10-17", "Statement": [{
        "Sid": "SubmitPaperJob", "Effect": "Allow",
        "Action": "batch:SubmitJob", "Resource": want}]}
    aws("iam", "put-role-policy", "--role-name", role, "--policy-name", pol,
        "--policy-document", json.dumps(doc))
    readback = sorted(_live())
    assert readback == want, f"readback mismatch: {readback} != {want}"
    print(f"  scheduler-role submit policy → {len(want)} resources "
          f"({len(want) - len(live)} added, 0 revoked, readback verified)")


def render_jobdef(acct: Dict[str, Any], image: str, exec_arn: str, job_arn: str,
                  sec_arn: str, fred_arn: str) -> Dict[str, Any]:
    """The jobdef this provisioner registers for ``acct`` — pure, no AWS call, so the
    drift gate and the tests read the SAME rendering the provisioner writes."""
    name = f"archondex-paper-{acct['key']}"
    return {
        "jobDefinitionName": name, "type": "container",
        "platformCapabilities": ["FARGATE"],
        "containerProperties": {
            "image": image, "command": ["scripts/paper_cloud_entrypoint.sh"],
            "executionRoleArn": exec_arn, "jobRoleArn": job_arn,
            "runtimePlatform": {"cpuArchitecture": "ARM64", "operatingSystemFamily": "LINUX"},
            "resourceRequirements": [{"type": "VCPU", "value": "1"},
                                     {"type": "MEMORY", "value": "2048"}],
            "networkConfiguration": {"assignPublicIp": "ENABLED"},
            "environment": [
                {"name": "AWS_DEFAULT_REGION", "value": REGION},
                {"name": "ARCHONDEX_PAPER_STATE_BUCKET", "value": BUCKET},
                {"name": "ARCHONDEX_PAPER_STATE_PREFIX",
                 "value": acct.get("state_prefix")
                 or f"paper_state_{acct['key'].replace('-', '_')}"},
                {"name": "ARCHONDEX_PAPER_ALLOCATOR", "value": "mean_variance"},
                {"name": "ARCHONDEX_PAPER_STRATEGY", "value": acct["strategy"]},
                {"name": "ARCHONDEX_SLEEVE_NOTIONAL_CAP", "value": "10000"},
                {"name": "ARCHONDEX_SLEEVE_TIF", "value": "day"},
                {"name": "ARCHONDEX_PAPER_ACCOUNT", "value": acct["key"]},
            ] + ([{"name": "ARCHONDEX_OFFENSE_DAMPING", "value": acct["damping"]}]
                 if acct.get("damping") else [])
              + ([  # T-329 account-3: where to cross-read the analyst notes from
                  # (intel_pulse runs on the account-1 branch only), and the
                  # trading kill switch's no-image-rebuild surface. Present and
                  # EXPLICITLY "0" so the control is visible in the jobdef rather
                  # than being an undocumented env name someone has to know.
                  {"name": "ARCHONDEX_NOTES_SOURCE_PREFIX", "value": "paper_state"},
                  {"name": "ARCHONDEX_TRADING_KILL_SWITCH", "value": "0"},
              ] if acct["strategy"] == "llm_analyst" else []),
            "secrets": [
                {"name": "ALPACA_API_KEY", "valueFrom": f"{sec_arn}:ALPACA_API_KEY::"},
                {"name": "ALPACA_SECRET_KEY", "valueFrom": f"{sec_arn}:ALPACA_SECRET_KEY::"},
                # T-452: LAST, matching where `redeploy_one_account.py --add-secret`
                # appends it on the live revisions — so this `secrets` block equals
                # the live one after that redeploy, entry for entry (secrets only; the
                # rest of a live jobdef carries AWS-added defaults this render omits).
                {"name": FRED_ENV, "valueFrom": f"{fred_arn}:{FRED_ENV}::"}],
            "logConfiguration": {"logDriver": "awslogs", "options": {
                "awslogs-group": "/aws/batch/job", "awslogs-region": REGION,
                "awslogs-stream-prefix": f"paper-{acct['key']}"}},
        },
        # T-350e (2026-09-11): account-1 lost a whole trading day — and with it the
        # first price_fed note — to a single `CannotPullContainerError` (an i/o
        # timeout dialling ECR). One attempt, no retry, day gone; the silent-stop
        # alarm never crossed its threshold, so nothing surfaced it.
        #
        # The fix is NOT a blanket attempts=2. A retry must fire on INFRASTRUCTURE
        # failure and NEVER on the application's own non-zero exit: exit 70 is the
        # deliberate NON-CANONICAL verdict and exit 69 the fail-closed refusal, and
        # re-running either would re-execute the trading path on a day the machine
        # already judged unfit — turning a loud, correct refusal into a silent
        # second attempt. So `evaluateOnExit` retries the pull/host class only and
        # EXITS on every exit code.
        #
        # Safe to retry a pull failure specifically because nothing ran: the
        # container never started. And even in the racier case, order client-ids
        # are idempotent by construction (T-163 crit-2 — a duplicate coid means the
        # order is already live at the broker and we adopt broker truth).
        "retryStrategy": {
            "attempts": 2,
            "evaluateOnExit": [
                {"onStatusReason": "CannotPullContainerError*", "action": "RETRY"},
                {"onStatusReason": "Task failed to start*", "action": "RETRY"},
                {"onExitCode": "*", "action": "EXIT"},
            ]},
        "timeout": {"attemptDurationSeconds": 1800},
    }


def register_jobdef(acct: Dict[str, Any], image: str, exec_arn: str, job_arn: str,
                    sec_arn: str, fred_arn: str) -> str:
    jd = render_jobdef(acct, image, exec_arn, job_arn, sec_arn, fred_arn)
    name = jd["jobDefinitionName"]
    rev = aws("batch", "register-job-definition", "--cli-input-json", json.dumps(jd),
              "--query", "revision", "--output", "text")
    print(f"  jobdef {name} rev {rev}")
    return name


def create_schedule(acct, jobdef_name, sched_role_arn):
    name = f"archondex-paper-{acct['key']}-daily"
    jd_arn = aws("batch", "describe-job-definitions", "--job-definition-name", jobdef_name,
                 "--status", "ACTIVE", "--query",
                 "reverse(sort_by(jobDefinitions,&revision))[0].jobDefinitionArn",
                 "--output", "text")
    q_arn = aws("batch", "describe-job-queues", "--job-queues", QUEUE,
                "--query", "jobQueues[0].jobQueueArn", "--output", "text")
    # jd_arn is the REVISION-PINNED ARN (…/name:N). A bare, revisionless ARN is what
    # caused the 2026-07-13→24 silent outage: it failed the scheduler role's `:*` IAM
    # pattern, every scheduled submit AccessDenied'd, and the retries drained with no
    # DLQ. Both halves of that lesson are pinned here — the revision and the DLQ.
    assert ":" in jd_arn.rsplit("/", 1)[-1], f"jobdef ARN is not revision-pinned: {jd_arn}"
    target = {"Arn": "arn:aws:scheduler:::aws-sdk:batch:submitJob",
              "RoleArn": sched_role_arn,
              "Input": json.dumps({"JobName": f"paper-{acct['key']}-day",
                                   "JobQueue": q_arn, "JobDefinition": jd_arn}),
              "DeadLetterConfig": {"Arn": DLQ_ARN},
              # FAST-FAIL. AWS's default is 185 attempts over 24h, which turns a
              # broken submit into a day-long silent retry storm instead of a prompt,
              # visible failure in the DLQ.
              "RetryPolicy": dict(RETRY_POLICY)}
    cron = f"cron({acct['minute']} 9 ? * MON-FRI *)"
    probe = subprocess.run(["aws", "scheduler", "get-schedule", "--name", name,
                            "--output", "json",
                            "--profile", PROFILE, "--region", REGION],
                           capture_output=True, text=True)
    exists = probe.returncode == 0
    # T-329d lesson: a re-run must never revert a live enable. A NEW schedule is
    # born DISABLED (enable is its own deliberate act, possibly StartDate-armed —
    # see the execution manual); an EXISTING schedule keeps its LIVE state and this
    # update only repoints the jobdef pin + re-asserts DLQ/fast-fail. (StartDate is
    # deliberately not carried: it is an arming-time control, and a past StartDate
    # is rejected by the API anyway.)
    state = json.loads(probe.stdout).get("State", "DISABLED") if exists else "DISABLED"
    verb = "update-schedule" if exists else "create-schedule"
    aws("scheduler", verb, "--name", name, "--state", state,
        "--schedule-expression", cron,
        "--schedule-expression-timezone", "America/New_York",
        "--flexible-time-window", '{"Mode":"OFF"}', "--target", json.dumps(target))
    print(f"  schedule {name} @ {cron} America/New_York — {state}"
          f"{' (live state preserved)' if exists else ''}")


def create_alarms(acct):
    dim = [{"Name": "Account", "Value": acct["key"]}]
    # T-327 ruling (2026-08-28): dormant accounts get their alarms provisioned
    # with ACTIONS DISABLED + the reason stamped in the description — never a
    # reasonless disabled alarm (the drift gate treats that as drift). The alarm
    # still EVALUATES (state visible in the console); it just cannot page anyone
    # while the account is deliberately dark.
    dormant = acct.get("dormant")
    marker = f" [DORMANT-SUPPRESSED: {dormant}]" if dormant else ""
    actions = ["--no-actions-enabled"] if dormant else []
    aws("cloudwatch", "put-metric-alarm",
        "--alarm-name", f"archondex-paper-{acct['key']}-silent-stop",
        "--alarm-description",
        f"Paper account {acct['key']} did not run today (dead-man's-switch).{marker}",
        "--namespace", "ArchonDEX/PaperLoop", "--metric-name", "PaperRunHappened",
        "--dimensions", json.dumps(dim), "--statistic", "Maximum", "--period", "86400",
        "--evaluation-periods", "1", "--threshold", "1", "--comparison-operator",
        "LessThanThreshold", "--treat-missing-data", "breaching",
        "--alarm-actions", TOPIC, "--ok-actions", TOPIC, *actions)
    aws("cloudwatch", "put-metric-alarm",
        "--alarm-name", f"archondex-paper-{acct['key']}-non-canonical",
        "--alarm-description",
        f"Paper account {acct['key']} ran but was NON-CANONICAL.{marker}",
        "--namespace", "ArchonDEX/PaperLoop", "--metric-name", "PaperRunCanonical",
        "--dimensions", json.dumps(dim), "--statistic", "Minimum", "--period", "86400",
        "--evaluation-periods", "1", "--threshold", "1", "--comparison-operator",
        "LessThanThreshold", "--treat-missing-data", "notBreaching",
        "--alarm-actions", TOPIC, "--ok-actions", TOPIC, *actions)
    state = "SUPPRESSED (dormant)" if dormant else "armed"
    print(f"  alarms archondex-paper-{acct['key']}-{{silent-stop,non-canonical}} "
          f"(dim Account={acct['key']}) — {state}")


def exec_grant_arns() -> Dict[str, str]:
    """Every secret the exec role must be able to read for this FLEET, by account key,
    plus the shared FRED key. (`secret` defaults to the account key; ai-trader INHERITS
    btc-sleeve's secret — aliased, never renamed: a rename touches IAM ARNs and the
    jobdef binding.)"""
    sec = {a["key"]: secret_arn(a.get("secret", a["key"])) for a in FLEET}
    sec[FRED_ENV] = fred_secret_arn()
    return sec


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", help="the ECR image ref (required unless --exec-grants-only)")
    ap.add_argument("--exec-grants-only", action="store_true",
                    help="ONLY extend the exec role's secret-read policy (union with "
                         "live, never revokes, readback-verified); no jobdef, schedule "
                         "or alarm is touched. Dry run unless --execute.")
    ap.add_argument("--execute", action="store_true",
                    help="with --exec-grants-only: write the policy (the full "
                         "provision has no dry run and does not take this flag)")
    args = ap.parse_args(argv)
    if args.execute and not args.exec_grants_only:
        ap.error("--execute applies to --exec-grants-only only")
    if not args.exec_grants_only and not args.image:
        ap.error("--image is required (unless --exec-grants-only)")
    grants = exec_grant_arns()
    print("== extend exec-role secret policy ==")
    extend_exec_secret_policy(grants.values(),
                              execute=args.execute or not args.exec_grants_only)
    if args.exec_grants_only:
        return 0
    exec_arn, job_arn, sched_arn = role_arn(EXEC_ROLE), role_arn(JOB_ROLE), role_arn(SCHED_ROLE)
    sec, fred = {a["key"]: grants[a["key"]] for a in FLEET}, grants[FRED_ENV]
    print("== extend scheduler-role submit policy ==")
    extend_scheduler_submit_policy([f"archondex-paper-{a['key']}" for a in FLEET])
    sched_gap = []
    for acct in FLEET:
        print(f"== provision {acct['key']} (strategy={acct['strategy']}) ==")
        jn = register_jobdef(acct, args.image, exec_arn, job_arn, sec[acct["key"]], fred)
        try:
            create_schedule(acct, jn, sched_arn)
        except RuntimeError as e:
            if "AccessDenied" in str(e):
                sched_gap.append(acct["key"])
                print(f"  ⚠ schedule SKIPPED — scheduler:CreateSchedule denied for "
                      f"this IAM user (not needed for the manual armed run).")
            else:
                raise
        create_alarms(acct)
    print("\nDONE. Jobdefs + alarms provisioned; secret policy extended.")
    if sched_gap:
        print(f"⚠ SCHEDULES NOT CREATED for {sched_gap} — the IAM user lacks "
              f"scheduler:CreateSchedule. They are NOT needed for the manual armed "
              f"runs; create them (DISABLED) before per-account enable. Armed run: "
              f"aws batch submit-job --job-definition archondex-paper-<acct> ...")
    return 0


if __name__ == "__main__":
    sys.exit(main())
