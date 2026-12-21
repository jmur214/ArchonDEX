#!/usr/bin/env python
"""Diff the CHECKED-IN paper-fleet templates against the LIVE AWS resources.

READ-ONLY. Run this BEFORE any provisioning/redeploy touch.

Why it exists (the rule it mechanises — `feedback_deploy_template_vs_live_drift_2026_07_28`):
a fix applied by hand to a live resource and never written back is invisible to the
template, so the next "just re-run the provisioner" SILENTLY REVERTS it while every
log line still reads success. This has now bitten three separate resources:

  * the exec-role secret policy   — a live `archondex/anthropic-api` grant the
    template did not render (a blind PUT = a fleet-wide LLM blackout)
  * the fleet schedules           — live DeadLetterConfig + fast-fail RetryPolicy
    the template did not render (a blind write = no DLQ, and AWS's 185-retry
    default restored, which is the shape of the July silent outage)
  * the job-role S3 policy        — each new state prefix must be granted
    EXPLICITLY or every push is silently AccessDenied
  * the jobdef `secrets` blocks   — the ANTHROPIC key once lived only on a live
    revision (a template deploy = a silent LLM blackout); since T-452 the FRED key
    is bound on every account. Compared BOTH ways against the templates: a binding
    the template renders and live lacks is "not yet deployed"; a binding live
    carries and the template does not is a hand-fix never written back.

Memory is not a control. This is.

Usage:  python scripts/diff_live_paper_infra.py
Exit:   0 = no drift, 1 = drift found (each difference printed).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROFILE, REGION = "archondex", "us-east-1"
ACCOUNT = "407539788432"
BUCKET = f"archondex-results-{ACCOUNT}"
EXEC_ROLE, JOB_ROLE = "archondex-paper-exec-role", "archondex-paper-job-role"
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts import provision_paper_fleet as fleet  # noqa: E402  (the SAME render it writes)

# Every secret the exec role must be able to read (substring of the granted ARN).
REQUIRED_EXEC_GRANTS = ["archondex/alpaca-paper-", "archondex/anthropic-api",
                        "archondex/fred-api"]
# Account 1 predates the fleet naming: jobdef cloud-day, schedule archondex-paper-daily,
# rendered from infra/paper_cloud/job_definition.json by deploy_paper_cloud_trigger.sh.
ACCOUNT_1, ACCOUNT_1_SCHEDULE = "cloud-day", "archondex-paper-daily"
# job_definition.json's secret placeholders → the Secrets Manager NAME each resolves
# to (mirrors deploy_paper_cloud_trigger.sh). An unmapped placeholder is a finding.
ACCOUNT_1_PLACEHOLDERS = {"__SECRET_ARN__": "archondex/alpaca-paper",
                          "__ANTHROPIC_SECRET_ARN__": "archondex/anthropic-api",
                          "__FRED_SECRET_ARN__": fleet.FRED_SECRET}

# Every schedule that must carry the July lessons: revision-PINNED jobdef ARN,
# a DLQ, and a fast-fail retry policy.
SCHEDULES = ["archondex-paper-daily", "archondex-paper-offense-sso-daily",
             "archondex-paper-btc-sleeve-daily", "archondex-paper-ai-trader-daily"]
FAST_FAIL = {"MaximumEventAgeInSeconds": 3600, "MaximumRetryAttempts": 3}


def aws(*args):
    r = subprocess.run(["aws", *args, "--profile", PROFILE, "--region", REGION],
                       capture_output=True, text=True)
    return (r.returncode, r.stdout.strip(), r.stderr.strip())


def _report(findings, what, detail):
    findings.append(f"{what}: {detail}")
    print(f"  DRIFT  {what}\n         {detail}")


def check_job_role(findings) -> None:
    print("== job-role S3 policy (template vs live) ==")
    tmpl = json.loads(
        (ROOT / "infra/paper_cloud/iam_job_role_policy.json").read_text()
        .replace("__RESULTS_BUCKET__", BUCKET))
    names = aws("iam", "list-role-policies", "--role-name", JOB_ROLE,
                "--query", "PolicyNames[0]", "--output", "text")[1]
    rc, out, err = aws("iam", "get-role-policy", "--role-name", JOB_ROLE,
                       "--policy-name", names, "--query", "PolicyDocument",
                       "--output", "json")
    if rc != 0:
        return _report(findings, "job-role policy", f"unreadable: {err[:160]}")
    live = json.loads(out)
    t = {s["Sid"]: s for s in tmpl["Statement"] if "Sid" in s}
    lv = {s["Sid"]: s for s in live.get("Statement", []) if "Sid" in s}
    for sid in sorted(set(t) | set(lv)):
        if sid not in lv:
            _report(findings, f"job-role/{sid}", "in template, ABSENT live")
        elif sid not in t:
            _report(findings, f"job-role/{sid}", "LIVE ONLY — a hand-fix never written back")
        elif json.dumps(t[sid], sort_keys=True) != json.dumps(lv[sid], sort_keys=True):
            _report(findings, f"job-role/{sid}",
                    f"differs\n           template={json.dumps(t[sid], sort_keys=True)[:400]}"
                    f"\n           live    ={json.dumps(lv[sid], sort_keys=True)[:400]}")
    if not findings:
        print("  ok — template matches live")


def check_exec_role(findings) -> None:
    """The exec-role policy is legitimately a SUPERSET of what any one script
    renders, so the check is one-directional: nothing may be MISSING, and the
    provisioner must never PUT a document that drops a live grant."""
    print("== exec-role secret grants (live inventory) ==")
    rc, out, _ = aws("iam", "get-role-policy", "--role-name", EXEC_ROLE,
                     "--policy-name", "read-alpaca-paper-secret",
                     "--query", "PolicyDocument", "--output", "json")
    if rc != 0:
        return _report(findings, "exec-role policy", "unreadable")
    arns = []
    for st in json.loads(out).get("Statement", []):
        res = st.get("Resource", [])
        arns += [res] if isinstance(res, str) else list(res)
    for a in sorted(arns):
        print(f"  grant  {a.split(':secret:')[-1]}")
    for need in REQUIRED_EXEC_GRANTS:
        if not any(need in a for a in arns):
            _report(findings, "exec-role policy", f"MISSING a grant matching {need!r}")


# --------------------------------------------------------------------------- #
# jobdef secrets: template vs the LIVE revision each schedule fires
# --------------------------------------------------------------------------- #

def _synthetic_arn(secret_name: str) -> str:
    """A stand-in ARN for a template render: the real shape, a fixed suffix."""
    return f"arn:aws:secretsmanager:{REGION}:{ACCOUNT}:secret:{secret_name}-XXXXXX"


def binding(value_from: str) -> str:
    """`<secret NAME>:<json key>:<stage>:<version>` — the valueFrom with the ARN prefix
    and the secret's random 6-character suffix dropped, so a template render and a
    live revision compare on WHAT they bind, not on which ARN string spells it."""
    if ":secret:" not in value_from:
        return value_from
    name_sfx, _, rest = value_from.split(":secret:", 1)[1].partition(":")
    if len(name_sfx) > 7 and name_sfx[-7] == "-":
        name_sfx = name_sfx[:-7]
    return f"{name_sfx}:{rest}"


def template_secrets(key: str) -> Tuple[List[Dict[str, str]], List[str]]:
    """The `secrets` block the checked-in template renders for account ``key``, and any
    problem rendering it (an unmapped placeholder)."""
    if key == ACCOUNT_1:
        raw = (ROOT / "infra/paper_cloud/job_definition.json").read_text()
        for ph, name in ACCOUNT_1_PLACEHOLDERS.items():
            raw = raw.replace(ph, _synthetic_arn(name))
        secs = json.loads(raw)["containerProperties"].get("secrets", [])
        bad = [s["valueFrom"] for s in secs if "__" in s.get("valueFrom", "")]
        return secs, [f"job_definition.json has an unmapped placeholder in {b!r}"
                      for b in bad]
    acct = next(a for a in fleet.FLEET if a["key"] == key)
    jd = fleet.render_jobdef(
        acct, "<image>", "<exec-role>", "<job-role>",
        _synthetic_arn(f"{fleet.SECRET_BASE}-{acct.get('secret', key)}"),
        _synthetic_arn(fleet.FRED_SECRET))
    return jd["containerProperties"]["secrets"], []


def _absent(err: str) -> bool:
    """AWS said the resource does not exist — the ONLY error that may read as absence.
    Throttling, AccessDenied or an expired token is an unread resource, not a missing one."""
    return "ResourceNotFoundException" in err


def live_scheduled_jobdef(key: str) -> Tuple[Optional[Dict[str, Any]], str]:
    """The LIVE revision that actually FIRES for ``key`` — the schedule's pinned target
    (not merely the newest ACTIVE revision: a registered-but-never-repointed revision
    proves nothing). Falls back to the newest ACTIVE ONLY when AWS says the schedule
    does not exist; any other get-schedule error is returned as unreadable (a finding)."""
    jd_name = f"archondex-paper-{key}"
    sched = ACCOUNT_1_SCHEDULE if key == ACCOUNT_1 else f"{jd_name}-daily"
    rc, out, err = aws("scheduler", "get-schedule", "--name", sched, "--output", "json")
    if rc != 0 and not _absent(err):
        return None, f"get-schedule {sched} failed — {err[:160]}"
    if rc == 0:
        target = json.loads(json.loads(out).get("Target", {}).get("Input", "{}")) \
            .get("JobDefinition", "")
        rc, out, err = aws("batch", "describe-job-definitions", "--job-definitions",
                           target, "--output", "json")
        defs = json.loads(out).get("jobDefinitions", []) if rc == 0 else []
        if len(defs) != 1:
            return None, f"{sched} targets {target!r}, which reads back as {len(defs)} " \
                         f"revisions ({err[:120]})"
        return defs[0], f"fired by {sched}"
    rc, out, err = aws("batch", "describe-job-definitions", "--job-definition-name",
                       jd_name, "--status", "ACTIVE", "--output", "json")
    defs = json.loads(out).get("jobDefinitions", []) if rc == 0 else []
    if not defs:
        return None, f"no schedule {sched} and no ACTIVE revision of {jd_name} ({err[:120]})"
    return max(defs, key=lambda d: d["revision"]), f"newest ACTIVE; schedule {sched} absent"


def _redeploy_cmd(key: str, name: str, secret_name: str) -> str:
    sched = f" --schedule {ACCOUNT_1_SCHEDULE}" if key == ACCOUNT_1 else ""
    return (f"python scripts/redeploy_one_account.py --account {key}{sched} "
            f"--image <ref> --add-secret {name}={secret_name}")


def compare_secrets(key: str, where: str, tmpl: List[Dict[str, str]],
                    live: List[Dict[str, str]]) -> List[Tuple[str, str]]:
    """(what, detail) findings for one account. Both directions, plus double entries."""
    out: List[Tuple[str, str]] = []
    t = {s["name"]: binding(s["valueFrom"]) for s in tmpl}
    names = [s.get("name") for s in live]
    for n in sorted({x for x in names if names.count(x) > 1}):
        out.append((where, f"binds {n} {names.count(n)} times — a double entry"))
    lv = {s["name"]: binding(s.get("valueFrom", "")) for s in live}
    for n in sorted(set(t) | set(lv)):
        if n not in lv:
            out.append((where, f"{n} NOT YET DEPLOYED — the template binds {t[n]}, the "
                               f"firing revision lacks it. Clear: "
                               f"{_redeploy_cmd(key, n, t[n].split(':', 1)[0])}"))
        elif n not in t:
            out.append((where, f"{n} ({lv[n]}) is LIVE ONLY — a hand-fix never written "
                               f"back; a template deploy would DROP it"))
        elif t[n] != lv[n]:
            out.append((where, f"{n} binds {lv[n]} live, template renders {t[n]}"))
    return out


def check_jobdef_secrets(findings) -> None:
    """Every ACTIVE account's firing revision binds exactly the secrets its template
    renders. A template AHEAD of live (the FRED key between merge and redeploy) is
    drift the deploy clears; live AHEAD of the template is the stranded-fix class."""
    print("== jobdef secrets (template vs the revision each schedule fires) ==")
    for key in [ACCOUNT_1] + [a["key"] for a in fleet.FLEET]:
        tmpl, problems = template_secrets(key)
        for p in problems:
            _report(findings, f"archondex-paper-{key} template", p)
        jd, src = live_scheduled_jobdef(key)
        if jd is None:
            _report(findings, f"archondex-paper-{key}", f"live revision unreadable: {src}")
            continue
        where = f"archondex-paper-{key}:{jd['revision']}"
        live = jd["containerProperties"].get("secrets") or []
        drift = compare_secrets(key, where, tmpl, live)
        for what, detail in drift:
            _report(findings, what, detail)
        if not drift:
            print(f"  ok     {where} ({src}) = template: "
                  f"{', '.join(s['name'] for s in live)}")


def check_schedules(findings) -> None:
    print("== schedules (July lessons: pinned revision + DLQ + fast-fail) ==")
    for name in SCHEDULES:
        rc, out, err = aws("scheduler", "get-schedule", "--name", name, "--output", "json")
        if rc != 0 and _absent(err):
            print(f"  --     {name}: does not exist yet")
            continue
        if rc != 0:
            _report(findings, name, f"get-schedule failed, NOT a 'does not exist' — the "
                                    f"schedule is unread, not absent: {err[:160]}")
            continue
        s = json.loads(out)
        tgt = s.get("Target", {})
        jd = json.loads(tgt.get("Input", "{}")).get("JobDefinition", "")
        pinned = ":" in jd.rsplit("/", 1)[-1]
        dlq = (tgt.get("DeadLetterConfig") or {}).get("Arn")
        retry = tgt.get("RetryPolicy") or {}
        print(f"  {s.get('State'):8s} {name} @ {s.get('ScheduleExpression')} "
              f"pinned={pinned} dlq={bool(dlq)} retry={retry.get('MaximumRetryAttempts')}")
        if not pinned:
            _report(findings, name, f"jobdef ARN NOT revision-pinned ({jd}) — the "
                                    f"2026-07-13 silent-outage shape")
        if not dlq:
            _report(findings, name, "no DeadLetterConfig — a failed submit vanishes")
        if retry != FAST_FAIL:
            _report(findings, name, f"retry policy {retry} != fast-fail {FAST_FAIL}")


def check_scheduler_submit_policy(findings) -> None:
    """Every EXISTING schedule's target jobdef must be covered by the scheduler
    role's batch:SubmitJob resource list. The gap this catches is the T-329d
    ignition miss (found 2026-08-25): a NEW jobdef + schedule provisioned without
    the scheduler role ever learning the new ARN → every scheduled submit
    AccessDenied → straight to the DLQ, with zero FAILED Batch jobs to see.
    Same class as July 2026, one IAM layer over. IAM patterns and their
    consumers change together — this check makes that rule mechanical."""
    print("== scheduler-role submit policy covers every scheduled jobdef ==")
    rc, out, _ = aws("iam", "get-role-policy", "--role-name",
                     "archondex-paper-scheduler-role",
                     "--policy-name", "submit-paper-job",
                     "--query", "PolicyDocument", "--output", "json")
    if rc != 0:
        return _report(findings, "scheduler-role policy", "unreadable")
    resources: list = []
    for st in json.loads(out).get("Statement", []):
        res = st.get("Resource", [])
        resources += [res] if isinstance(res, str) else list(res)
    covered = {r.rsplit("/", 1)[-1].split(":")[0]
               for r in resources if ":job-definition/" in r}
    for name in SCHEDULES:
        rc, out, err = aws("scheduler", "get-schedule", "--name", name, "--output", "json")
        if rc != 0 and _absent(err):
            continue
        if rc != 0:
            _report(findings, name, f"get-schedule failed — its target's submit grant is "
                                    f"unverified: {err[:160]}")
            continue
        jd_arn = json.loads(json.loads(out).get("Target", {}).get("Input", "{}")) \
            .get("JobDefinition", "")
        jd_name = jd_arn.rsplit("/", 1)[-1].split(":")[0]
        if jd_name and jd_name not in covered:
            _report(findings, name,
                    f"target jobdef {jd_name!r} NOT in the scheduler role's "
                    f"batch:SubmitJob resources — every scheduled submit will "
                    f"AccessDenied straight to the DLQ (the T-329d ignition miss)")
        else:
            print(f"  ok     {name} → {jd_name}")


def check_alarm_suppression(findings) -> None:
    """T-327 ruling (2026-08-28): a disabled alarm must SAY WHY. Dormant accounts'
    alarms are legitimately actions-disabled (six weeks of standing ALARM on a
    dark account was channel-blunting noise) — but a disabled alarm with NO
    [DORMANT-SUPPRESSED …] marker in its description is indistinguishable from
    someone quietly silencing a real alarm, so it is a drift finding. Re-arming
    is the Act-2 arming protocol (prove one ALARM→OK→ALARM transition, drill 3)."""
    print("== alarms: actions-disabled requires a stated reason ==")
    names = []
    for key in ("cloud-day", "offense-sso", "btc-sleeve", "ai-trader"):
        names += [f"archondex-paper-{key}-silent-stop",
                  f"archondex-paper-{key}-non-canonical"]
    # account-1's alarms predate the fleet naming; look them up by prefix instead
    rc, out, _ = aws("cloudwatch", "describe-alarms", "--alarm-name-prefix",
                     "archondex-paper", "--query",
                     "MetricAlarms[].{n:AlarmName,e:ActionsEnabled,d:AlarmDescription,s:StateValue}",
                     "--output", "json")
    if rc != 0:
        return _report(findings, "alarms", "describe-alarms unreadable")
    for a in json.loads(out):
        if a.get("e"):
            print(f"  armed      {a['n']} ({a.get('s')})")
        elif "[DORMANT-SUPPRESSED" in (a.get("d") or ""):
            print(f"  suppressed {a['n']} — reason stamped")
        else:
            _report(findings, a["n"],
                    "actions DISABLED with NO [DORMANT-SUPPRESSED …] reason — "
                    "indistinguishable from a quietly-silenced real alarm")


def main() -> int:
    findings: list = []
    check_job_role(findings)
    check_exec_role(findings)
    check_jobdef_secrets(findings)
    check_schedules(findings)
    check_scheduler_submit_policy(findings)
    check_alarm_suppression(findings)
    print()
    if findings:
        print(f"DRIFT: {len(findings)} finding(s). Reconcile the TEMPLATE to live "
              f"(or fix live deliberately) BEFORE provisioning — never let a "
              f"re-run silently revert a live hand-fix.")
        if any("NOT YET DEPLOYED" in f for f in findings):
            print("A 'NOT YET DEPLOYED' finding is the template AHEAD of live: the "
                  "redeploy it names clears it (grant the exec role first).")
        return 1
    print("No drift. Safe to provision.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
