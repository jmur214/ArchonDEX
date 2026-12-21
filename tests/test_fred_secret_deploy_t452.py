# tests/test_fred_secret_deploy_t452.py
"""T-452's deploy half — the FRED API key reaches every paper account, in every
rendering path, without a stranded fix.

Three tools, one invariant: a live change that is never written back to the template
is silently reverted by the next template deploy (the 2026-07-28 stranded-fix class).

* `redeploy_one_account.py --add-secret ENV=SECRET_ID` appends ONE binding to the
  clone of the LIVE revision, after checking (a) the secret exists, (b) the live exec
  role grants it, (c) the name is not already bound. The guard allows the image plus
  exactly the declared entries appended — nothing else.
* `provision_paper_fleet.py` renders the same binding for every account, and its exec
  -role union now includes the FRED secret. It never revokes, and an unreadable live
  policy now FAILS CLOSED instead of reading as "grants nothing".
* `diff_live_paper_infra.py` requires the FRED grant and compares every firing
  revision's `secrets` to its template both ways.

Nothing here touches AWS: `subprocess.run` is replaced for every test (autouse), and a
`FakeAWS` models the few calls these tools make. A real call raises.
"""
from __future__ import annotations

import copy
import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest

import scripts.diff_live_paper_infra as gate
import scripts.provision_paper_fleet as prov
import scripts.redeploy_one_account as r

ROOT = Path(__file__).resolve().parents[1]
REGION, ACCT = "us-east-1", "407539788432"


def sarn(name: str, sfx: str) -> str:
    return f"arn:aws:secretsmanager:{REGION}:{ACCT}:secret:{name}-{sfx}"


ALPACA_1 = sarn("archondex/alpaca-paper", "hzAAAA")
ALPACA_OFF = sarn("archondex/alpaca-paper-offense-sso", "CKBBBB")
ALPACA_BTC = sarn("archondex/alpaca-paper-btc-sleeve", "aQCCCC")
ANTHROPIC = sarn("archondex/anthropic-api", "tYDDDD")
FRED = sarn("archondex/fred-api", "FrEEEE")
SECRETS = {"archondex/alpaca-paper": ALPACA_1,
           "archondex/alpaca-paper-offense-sso": ALPACA_OFF,
           "archondex/alpaca-paper-btc-sleeve": ALPACA_BTC,
           "archondex/anthropic-api": ANTHROPIC, "archondex/fred-api": FRED}
LIVE_GRANTS = [ALPACA_BTC, ALPACA_1, ALPACA_OFF, ANTHROPIC]   # live today: no FRED
EXEC_ROLE = "archondex-paper-exec-role"
EXEC_POLICY = "read-alpaca-paper-secret"
NEW = f"{ACCT}.dkr.ecr.{REGION}.amazonaws.com/archondex-backtest:paper-sha-newsha"
OLD = f"{ACCT}.dkr.ecr.{REGION}.amazonaws.com/archondex-backtest:paper-sha-oldsha"
FRED_ENTRY = {"name": "FRED_API_KEY", "valueFrom": f"{FRED}:FRED_API_KEY::"}
A_KEY = "0123456789abcdef0123456789abcdef"      # made up; the FRED key's real shape


def policy(arns: List[str]) -> Dict[str, Any]:
    return {"Version": "2012-10-17", "Statement": [{
        "Sid": "ReadPaperSecrets", "Effect": "Allow",
        "Action": "secretsmanager:GetSecretValue", "Resource": list(arns)}]}


def alpaca(arn: str) -> List[Dict[str, str]]:
    return [{"name": "ALPACA_API_KEY", "valueFrom": f"{arn}:ALPACA_API_KEY::"},
            {"name": "ALPACA_SECRET_KEY", "valueFrom": f"{arn}:ALPACA_SECRET_KEY::"}]


def jobdef(key: str = "offense-sso", rev: int = 31, secrets: Optional[list] = None,
           image: str = OLD) -> Dict[str, Any]:
    """A revision shaped like the live ones (describe-job-definitions output)."""
    name = f"archondex-paper-{key}"
    return {
        "jobDefinitionName": name,
        "jobDefinitionArn": f"arn:aws:batch:{REGION}:{ACCT}:job-definition/{name}:{rev}",
        "revision": rev, "status": "ACTIVE", "type": "container", "parameters": {},
        "containerProperties": {
            "image": image, "command": ["scripts/paper_cloud_entrypoint.sh"],
            "jobRoleArn": f"arn:aws:iam::{ACCT}:role/archondex-paper-job-role",
            "executionRoleArn": f"arn:aws:iam::{ACCT}:role/{EXEC_ROLE}",
            "volumes": [], "mountPoints": [], "ulimits": [],
            "environment": [{"name": "ARCHONDEX_SLEEVE_NOTIONAL_CAP", "value": "10000"},
                            {"name": "ARCHONDEX_PAPER_ACCOUNT", "value": key}],
            "resourceRequirements": [{"type": "VCPU", "value": "1"},
                                     {"type": "MEMORY", "value": "2048"}],
            "secrets": alpaca(ALPACA_OFF) if secrets is None else secrets,
            "networkConfiguration": {"assignPublicIp": "ENABLED"},
            "fargatePlatformConfiguration": {"platformVersion": "LATEST"},
            "runtimePlatform": {"operatingSystemFamily": "LINUX", "cpuArchitecture": "ARM64"}},
        "retryStrategy": {"attempts": 2, "evaluateOnExit": [
            {"onStatusReason": "CannotPullContainerError*", "action": "retry"},
            {"onExitCode": "*", "action": "exit"}]},
        "timeout": {"attemptDurationSeconds": 1800}, "tags": {},
        "platformCapabilities": ["FARGATE"], "containerOrchestrationType": "ECS"}


def schedule(name: str, target_arn: str, state: str = "ENABLED") -> Dict[str, Any]:
    return {"Name": name, "State": state, "Arn": f"arn:aws:scheduler:::schedule/{name}",
            "ScheduleExpression": "cron(50 9 ? * MON-FRI *)",
            "Target": {"Arn": "arn:aws:scheduler:::aws-sdk:batch:submitJob",
                       "Input": json.dumps({"JobName": "paper-x-day",
                                            "JobDefinition": target_arn})}}


def _opt(a: Tuple[str, ...], flag: str) -> str:
    return a[a.index(flag) + 1]


def _read_input(v: str) -> Dict[str, Any]:
    if v.startswith("file://"):
        return json.loads(Path(v[len("file://"):]).read_text())
    return json.loads(v)


NOT_FOUND = (254, "", "An error occurred (ResourceNotFoundException) when calling the "
                      "DescribeSecret operation: Secrets Manager can't find the "
                      "specified secret.")


class FakeAWS:
    """The aws CLI as these three tools call it. Unknown calls fail the test."""

    def __init__(self, jobdefs: List[Dict[str, Any]], *,
                 secrets: Optional[Dict[str, str]] = None,
                 grants: Optional[List[str]] = None,
                 inline: Optional[Dict[str, Dict[str, Any]]] = None,
                 schedules: Optional[List[Dict[str, Any]]] = None) -> None:
        self.jobdefs: Dict[str, List[Dict[str, Any]]] = {}
        for d in jobdefs:
            self.jobdefs.setdefault(d["jobDefinitionName"], []).append(copy.deepcopy(d))
        self.secrets = dict(SECRETS if secrets is None else secrets)
        self.inline: Dict[str, Dict[str, Any]] = {EXEC_ROLE: (
            inline if inline is not None
            else {EXEC_POLICY: policy(LIVE_GRANTS + [FRED] if grants is None else grants)})}
        self.schedules = {s["Name"]: copy.deepcopy(s) for s in schedules or []}
        self.calls: List[Tuple[str, ...]] = []
        self.registered: List[Dict[str, Any]] = []
        self.puts: List[Dict[str, Any]] = []
        self.sched_updates: List[Dict[str, Any]] = []
        self.fail: Dict[Tuple[str, str], Tuple[int, str, str]] = {}
        self.on_register = lambda body: body           # a hook: how AWS stores it

    def __call__(self, cmd, capture_output=True, text=True, **kw):
        assert cmd[0] == "aws" and cmd[-4:] == ["--profile", "archondex",
                                                 "--region", REGION], cmd
        a = tuple(cmd[1:-4])
        self.calls.append(a)
        rc, out, err = self.dispatch(a)
        return subprocess.CompletedProcess(cmd, rc, out, err)

    def dispatch(self, a: Tuple[str, ...]) -> Tuple[int, str, str]:
        op = (a[0], a[1])
        if op in self.fail:
            return self.fail[op]
        if op == ("secretsmanager", "describe-secret"):
            sid = _opt(a, "--secret-id")
            arn = self.secrets.get(sid) or (sid if sid in self.secrets.values() else None)
            return (0, arn + "\n", "") if arn else NOT_FOUND
        if op == ("iam", "list-role-policies"):
            return 0, json.dumps({"PolicyNames": sorted(
                self.inline.get(_opt(a, "--role-name"), {}))}), ""
        if op == ("iam", "get-role-policy"):
            doc = self.inline.get(_opt(a, "--role-name"), {}).get(_opt(a, "--policy-name"))
            if doc is None:
                return 254, "", ("An error occurred (NoSuchEntity) when calling the "
                                 "GetRolePolicy operation: no such policy")
            return 0, json.dumps(doc), ""
        if op == ("iam", "put-role-policy"):
            doc = json.loads(_opt(a, "--policy-document"))
            self.inline.setdefault(_opt(a, "--role-name"), {})[_opt(a, "--policy-name")] = doc
            self.puts.append(doc)
            return 0, "", ""
        if op == ("batch", "describe-job-definitions"):
            if "--job-definition-name" in a:
                defs = self.jobdefs.get(_opt(a, "--job-definition-name"), [])
            else:
                name, _, rev = _opt(a, "--job-definitions").rsplit("/", 1)[-1].partition(":")
                defs = [d for d in self.jobdefs.get(name, []) if str(d["revision"]) == rev]
            return 0, json.dumps({"jobDefinitions": copy.deepcopy(defs)}), ""
        if op == ("batch", "register-job-definition"):
            body = self.on_register(copy.deepcopy(_read_input(_opt(a, "--cli-input-json"))))
            name = body["jobDefinitionName"]
            revs = self.jobdefs.setdefault(name, [])
            rev = max((d["revision"] for d in revs), default=0) + 1
            body.update(revision=rev, status="ACTIVE", containerOrchestrationType="ECS",
                        jobDefinitionArn=f"arn:aws:batch:{REGION}:{ACCT}:job-definition/"
                                         f"{name}:{rev}")
            revs.append(body)
            self.registered.append(copy.deepcopy(body))
            return 0, str(rev), ""
        if op == ("scheduler", "get-schedule"):
            doc = self.schedules.get(_opt(a, "--name"))
            if doc is None:
                return 254, "", "An error occurred (ResourceNotFoundException)"
            return 0, json.dumps(doc), ""
        if op == ("scheduler", "update-schedule"):
            doc = _read_input(_opt(a, "--cli-input-json"))
            self.schedules[doc["Name"]].update(doc)
            self.sched_updates.append(doc)
            return 0, "", ""
        raise AssertionError(f"unexpected aws call: {a}")

    def ops(self) -> List[Tuple[str, str]]:
        return [(c[0], c[1]) for c in self.calls]

    def writes(self) -> List[Tuple[str, str]]:
        return [o for o in self.ops() if o[1].startswith(("register", "put", "update",
                                                          "create", "delete"))]


@pytest.fixture(autouse=True)
def no_real_aws(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test in this file may reach AWS: a call that escapes the fake raises."""
    def refuse(cmd, *a, **k):
        raise AssertionError(f"a REAL subprocess call escaped the fake: {cmd[:4]}")
    monkeypatch.setattr(subprocess, "run", refuse)


def install(monkeypatch: pytest.MonkeyPatch, fake: FakeAWS) -> FakeAWS:
    monkeypatch.setattr(subprocess, "run", fake)
    return fake


def acct2(fake_jobdefs: Optional[List[Dict[str, Any]]] = None, **kw) -> FakeAWS:
    live = jobdef()
    return FakeAWS(fake_jobdefs or [live], schedules=[
        schedule("archondex-paper-offense-sso-daily", live["jobDefinitionArn"])], **kw)


ADD = ["--account", "offense-sso", "--image", NEW,
       "--add-secret", "FRED_API_KEY=archondex/fred-api"]


# =========================================================================== #
# redeploy_one_account.py --add-secret
# =========================================================================== #

def test_add_secret_dry_run_prints_the_change_and_writes_nothing(monkeypatch, capsys):
    fake = install(monkeypatch, acct2())
    assert r.main(ADD) == 0
    out = capsys.readouterr().out
    assert "secret FRED_API_KEY: exists ✓  granted to archondex-paper-exec-role by " \
           "inline policy read-alpaca-paper-secret ✓  not yet bound ✓" in out
    assert "CHANGE image   paper-sha-oldsha -> paper-sha-newsha" in out
    assert "CHANGE secrets + FRED_API_KEY  valueFrom …:secret:archondex/fred-api-FrEEEE:" \
           "FRED_API_KEY::" in out
    assert "secrets        2 -> 3 entries (ALPACA_API_KEY, ALPACA_SECRET_KEY, " \
           "FRED_API_KEY)" in out
    assert "diff-vs-LIVE: image + 1 declared secret(s) appended (FRED_API_KEY) ONLY" in out
    assert fake.writes() == []


def test_add_secret_execute_appends_it_exactly_once_and_repoints(monkeypatch, capsys):
    fake = install(monkeypatch, acct2())
    live = copy.deepcopy(fake.jobdefs["archondex-paper-offense-sso"][0])
    assert r.main(ADD + ["--execute"]) == 0
    assert fake.writes() == [("batch", "register-job-definition"),
                             ("scheduler", "update-schedule")]
    (reg,) = fake.registered
    sec = reg["containerProperties"]["secrets"]
    assert sec == live["containerProperties"]["secrets"] + [FRED_ENTRY]
    assert [s["name"] for s in sec].count("FRED_API_KEY") == 1
    # everything else is LIVE's, byte for byte
    a, b = copy.deepcopy(live), copy.deepcopy(reg)
    for d in (a, b):
        for k in r._VOLATILE:
            d.pop(k, None)
        d["containerProperties"].pop("image")
        d["containerProperties"].pop("secrets")
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    # the schedule fires the revision just registered, State untouched
    (upd,) = fake.sched_updates
    assert json.loads(upd["Target"]["Input"])["JobDefinition"] == reg["jobDefinitionArn"]
    assert upd["State"] == "ENABLED"
    assert "readback archondex-paper-offense-sso:32: image ✓" in capsys.readouterr().out


def test_a_rerun_with_the_secret_already_present_is_an_image_only_deploy(monkeypatch, capsys):
    """Re-running the same command (or after a partial deploy) must never double-bind."""
    fake = install(monkeypatch, acct2())
    r.main(ADD + ["--execute"])
    capsys.readouterr()
    newer = NEW.replace("newsha", "newersha")
    assert r.main(["--account", "offense-sso", "--image", newer, "--add-secret",
                   "FRED_API_KEY=archondex/fred-api", "--execute"]) == 0
    out = capsys.readouterr().out
    assert "secret FRED_API_KEY: ALREADY PRESENT on LIVE" in out
    assert "diff-vs-LIVE: image ONLY  ✓" in out
    first, second = fake.registered
    assert second["containerProperties"]["secrets"] == first["containerProperties"]["secrets"]
    assert [s["name"] for s in second["containerProperties"]["secrets"]].count(
        "FRED_API_KEY") == 1
    assert second["containerProperties"]["image"] == newer


def test_refuses_when_the_exec_role_lacks_the_grant(monkeypatch):
    fake = install(monkeypatch, acct2(grants=LIVE_GRANTS))          # live today
    with pytest.raises(SystemExit) as e:
        r.main(ADD + ["--execute"])
    assert "does not grant secretsmanager:GetSecretValue on archondex/fred-api-FrEEEE" \
        in str(e.value)
    assert "--exec-grants-only --execute" in str(e.value)
    assert fake.writes() == []


@pytest.mark.parametrize("stmt, granted", [
    ({"Effect": "Allow", "Action": "secretsmanager:GetSecretValue",
      "Resource": "arn:aws:secretsmanager:us-east-1:407539788432:secret:archondex/fred-api-*"},
     True),
    ({"Effect": "Allow", "Action": ["secretsmanager:*"], "Resource": "*"}, True),
    ({"Effect": "Allow", "Action": "secretsmanager:GetSecretValue", "Resource": FRED,
      "Condition": {"StringEquals": {"aws:SourceVpc": "vpc-1"}}}, None),
    ({"Effect": "Allow", "Action": "secretsmanager:DescribeSecret", "Resource": FRED}, None),
    ({"Effect": "Allow", "Action": "secretsmanager:GetSecretValue",
      "Resource": sarn("archondex/fred-api-old", "ZZZZZZ")}, None),
], ids=["wildcard-arn", "service-wildcard", "conditional", "wrong-action", "other-secret"])
def test_what_counts_as_a_grant(stmt, granted):
    assert r.policy_grants_secret({"Statement": [stmt]}, FRED) is granted


def test_a_deny_anywhere_on_the_role_defeats_the_grant(monkeypatch):
    deny = {"Statement": [{"Effect": "Deny", "Action": "secretsmanager:GetSecretValue",
                           "Resource": "*"}]}
    fake = install(monkeypatch, acct2(inline={EXEC_POLICY: policy(LIVE_GRANTS + [FRED]),
                                              "zz-deny": deny}))
    with pytest.raises(SystemExit) as e:
        r.main(ADD)
    assert "does not grant" in str(e.value)
    assert fake.writes() == []


def test_refuses_when_the_secret_does_not_exist(monkeypatch):
    fake = install(monkeypatch, acct2(secrets={k: v for k, v in SECRETS.items()
                                               if "fred" not in k}))
    with pytest.raises(SystemExit) as e:
        r.main(ADD + ["--execute"])
    assert "secret 'archondex/fred-api' cannot be resolved — it does not exist" in str(e.value)
    assert ("iam", "get-role-policy") not in fake.ops()
    assert fake.writes() == []


def test_an_unreadable_secret_is_not_reported_as_missing(monkeypatch):
    """Report the absence only when AWS says so; an AccessDenied is not 'does not exist'."""
    fake = acct2()
    fake.fail[("secretsmanager", "describe-secret")] = (
        254, "", "An error occurred (AccessDeniedException) when calling DescribeSecret")
    install(monkeypatch, fake)
    with pytest.raises(SystemExit) as e:
        r.main(ADD)
    assert "AccessDeniedException" in str(e.value) and "does not exist" not in str(e.value)


@pytest.mark.parametrize("live_secrets, argv_extra, needle", [
    (alpaca(ALPACA_OFF) + [{"name": "FRED_API_KEY",
                            "valueFrom": f"{sarn('archondex/fred-api-old', 'ZZZZZZ')}"
                                         f":FRED_API_KEY::"}],
     [], "refusing a duplicate or a rebind"),
    (alpaca(ALPACA_OFF) + [FRED_ENTRY, FRED_ENTRY], [], "a double entry"),
    (None, ["--add-secret", "FRED_API_KEY=archondex/fred-api"], "names repeat"),
], ids=["bound-elsewhere", "live-double-entry", "declared-twice"])
def test_refuses_a_duplicate(monkeypatch, live_secrets, argv_extra, needle):
    live = jobdef(secrets=live_secrets)
    fake = install(monkeypatch, acct2([live]))
    with pytest.raises(SystemExit) as e:
        r.main(ADD + argv_extra + ["--execute"])
    assert needle in str(e.value)
    assert fake.writes() == []


def test_refuses_a_secret_shadowing_a_plain_env_var(monkeypatch):
    live = jobdef()
    live["containerProperties"]["environment"].append({"name": "FRED_API_KEY", "value": "x"})
    fake = install(monkeypatch, acct2([live]))
    with pytest.raises(SystemExit) as e:
        r.main(ADD)
    assert "plain ENVIRONMENT variable" in str(e.value)
    assert fake.writes() == []


def test_refuses_when_anything_else_differs(monkeypatch):
    """The widened guard is the image PLUS the declared entries, never a free pass."""
    fake = install(monkeypatch, acct2())
    real_clone = r.clone_with_image

    def drifting_clone(live, image, add_secrets=()):
        reg = real_clone(live, image, add_secrets)
        reg["containerProperties"]["environment"][0]["value"] = "100000"   # cap bypass
        return reg

    monkeypatch.setattr(r, "clone_with_image", drifting_clone)
    with pytest.raises(SystemExit) as e:
        r.main(ADD + ["--execute"])
    assert "differs from LIVE beyond the image and the declared secret(s)" in str(e.value)
    assert fake.writes() == []


@pytest.mark.parametrize("mutate, needle", [
    (lambda s: s.insert(0, s.pop()), "not exactly the tail"),            # inserted, not appended
    (lambda s: s.append(dict(FRED_ENTRY)), "binds a secret name twice"),  # appended twice
    (lambda s: s[-1].update(valueFrom=f"{ANTHROPIC}:FRED_API_KEY::"), "not exactly the tail"),
    (lambda s: s.pop(0), "differs from LIVE beyond the image"),           # a live entry dropped
], ids=["inserted-first", "appended-twice", "wrong-source", "live-entry-dropped"])
def test_the_guard_accepts_only_the_declared_entries_appended(mutate, needle):
    live = jobdef()
    reg = r.clone_with_image(live, NEW, [FRED_ENTRY])
    r.assert_declared_delta(live, reg, NEW, [FRED_ENTRY])                # honest: passes
    mutate(reg["containerProperties"]["secrets"])
    with pytest.raises(SystemExit) as e:
        r.assert_declared_delta(live, reg, NEW, [FRED_ENTRY])
    assert needle in str(e.value)


def test_an_undeclared_secret_is_refused_by_the_image_only_guard():
    live = jobdef()
    with pytest.raises(SystemExit):
        r.assert_image_only(live, r.clone_with_image(live, NEW, [FRED_ENTRY]), NEW)


def test_the_image_only_path_is_unchanged(monkeypatch, capsys):
    """No --add-secret: no Secrets Manager or IAM call at all, and the registered body
    is exactly the pre-T-452 clone (image swapped, everything else LIVE's)."""
    fake = install(monkeypatch, acct2())
    live = copy.deepcopy(fake.jobdefs["archondex-paper-offense-sso"][0])
    assert r.main(["--account", "offense-sso", "--image", NEW, "--execute"]) == 0
    assert not [o for o in fake.ops() if o[0] in ("secretsmanager", "iam")]
    (reg,) = fake.registered
    for k in ("revision", "status", "jobDefinitionArn", "containerOrchestrationType"):
        reg.pop(k)
    assert json.dumps(reg, sort_keys=True) == json.dumps(
        r.clone_with_image(live, NEW), sort_keys=True)
    assert "diff-vs-LIVE: image ONLY  ✓" in capsys.readouterr().out


def test_a_readback_without_the_secret_never_repoints_the_schedule(monkeypatch):
    fake = acct2()

    def aws_drops_it(body):
        body["containerProperties"]["secrets"] = body["containerProperties"]["secrets"][:2]
        return body

    fake.on_register = aws_drops_it
    install(monkeypatch, fake)
    with pytest.raises(SystemExit) as e:
        r.main(ADD + ["--execute"])
    assert "read back WITHOUT FRED_API_KEY — schedule NOT repointed" in str(e.value)
    assert fake.sched_updates == []


def test_a_pasted_key_is_never_echoed_or_sent(monkeypatch, capsys):
    fake = install(monkeypatch, acct2())
    for spec in (f"FRED_API_KEY={A_KEY}", A_KEY, f"{A_KEY}=archondex/fred-api"):
        with pytest.raises(SystemExit) as e:
            r.main(["--account", "offense-sso", "--image", NEW, "--add-secret", spec])
        assert A_KEY not in str(e.value)
    out, err = capsys.readouterr()
    assert A_KEY not in out + err
    assert not any(A_KEY in " ".join(c) for c in fake.calls)


def test_no_secret_value_is_ever_requested():
    """Every call these tools make, in every test above, is describe/list/get-policy —
    and the source cannot make the call at all."""
    for f in ("scripts/redeploy_one_account.py", "scripts/provision_paper_fleet.py",
              "scripts/diff_live_paper_infra.py"):
        assert "get-secret-value" not in (ROOT / f).read_text(), f


# =========================================================================== #
# provision_paper_fleet.py — every account renders it; the union includes it
# =========================================================================== #

def _render(acct: Dict[str, Any]) -> Dict[str, Any]:
    sec = sarn(f"{prov.SECRET_BASE}-{acct.get('secret', acct['key'])}", "XXXXXX")
    return prov.render_jobdef(acct, NEW, "exec", "job", sec, FRED)


def test_the_provisioner_renders_fred_once_and_last_for_every_account():
    assert [a["key"] for a in prov.FLEET] == ["offense-sso", "ai-trader"]
    for acct in prov.FLEET:
        sec = _render(acct)["containerProperties"]["secrets"]
        assert sec[-1] == FRED_ENTRY, acct["key"]
        assert [s["name"] for s in sec].count("FRED_API_KEY") == 1


def test_account_1_template_binds_fred_last_and_every_placeholder_is_substituted():
    """Account 1 is rendered by deploy_paper_cloud_trigger.sh from job_definition.json:
    a placeholder the script does not substitute registers a literal `__X__` ARN."""
    tmpl = (ROOT / "infra/paper_cloud/job_definition.json").read_text()
    sec = json.loads(tmpl)["containerProperties"]["secrets"]
    assert sec[-1] == {"name": "FRED_API_KEY",
                       "valueFrom": "__FRED_SECRET_ARN__:FRED_API_KEY::"}
    script = (ROOT / "scripts/deploy_paper_cloud_trigger.sh").read_text()
    for ph in sorted(set(re.findall(r"__[A-Z_]+__", tmpl))):
        assert f"s|{ph}|" in script, f"{ph} is never substituted"
    assert 'FRED_SECRET_NAME="${FRED_SECRET_NAME:-archondex/fred-api}"' in script
    assert "refusing to register a jobdef without FRED_API_KEY" in script


def test_the_exec_grant_union_adds_fred_and_never_revokes(monkeypatch, capsys):
    """--exec-grants-only --execute: live (incl. the anthropic grant the provisioner
    does not know about) ∪ fleet ∪ FRED, read back — and nothing else is touched."""
    fake = install(monkeypatch, FakeAWS([], grants=LIVE_GRANTS))
    assert prov.main(["--exec-grants-only", "--execute"]) == 0
    (doc,) = fake.puts
    assert sorted(doc["Statement"][0]["Resource"]) == sorted(LIVE_GRANTS + [FRED])
    assert fake.writes() == [("iam", "put-role-policy")]
    assert "+ grant archondex/fred-api-FrEEEE" in capsys.readouterr().out


def test_exec_grants_only_without_execute_writes_nothing(monkeypatch, capsys):
    fake = install(monkeypatch, FakeAWS([], grants=LIVE_GRANTS))
    assert prov.main(["--exec-grants-only"]) == 0
    assert fake.puts == []
    out = capsys.readouterr().out
    assert "+ grant archondex/fred-api-FrEEEE" in out and "NOT written" in out


def test_nothing_to_add_means_no_write(monkeypatch, capsys):
    fake = install(monkeypatch, FakeAWS([]))                     # already grants FRED
    prov.main(["--exec-grants-only", "--execute"])
    assert fake.puts == []
    assert "already grants all 5 secret ARNs — no write" in capsys.readouterr().out


def test_an_unreadable_live_policy_fails_closed(monkeypatch):
    """'Could not read' must never read as 'grants nothing': the union would then PUT a
    document without the live-only anthropic grant, with nothing in `dropped`."""
    fake = FakeAWS([], grants=LIVE_GRANTS)
    fake.fail[("iam", "get-role-policy")] = (
        254, "", "An error occurred (AccessDenied) when calling GetRolePolicy")
    install(monkeypatch, fake)
    with pytest.raises(RuntimeError, match="refusing to write one blind"):
        prov.main(["--exec-grants-only", "--execute"])
    assert fake.puts == []


def test_a_fresh_role_with_no_policy_yet_still_provisions(monkeypatch):
    fake = install(monkeypatch, FakeAWS([], inline={}))
    prov.main(["--exec-grants-only", "--execute"])
    (doc,) = fake.puts
    assert FRED in doc["Statement"][0]["Resource"]


def test_the_provisioner_refuses_to_render_without_the_fred_secret(monkeypatch):
    fake = install(monkeypatch, FakeAWS([], secrets={k: v for k, v in SECRETS.items()
                                                    if "fred" not in k}))
    with pytest.raises(RuntimeError, match="Refusing to render jobdefs without FRED_API_KEY"):
        prov.main(["--image", NEW])
    assert fake.writes() == []


def test_a_fresh_render_equals_live_after_the_redeploy():
    """The stranded-fix invariant across the two tools: the binding the redeploy
    appends to LIVE is the binding every template renders, so the next template
    deploy reverts nothing."""
    cases = [("offense-sso", alpaca(ALPACA_OFF)), ("ai-trader", alpaca(ALPACA_BTC)),
             ("cloud-day", alpaca(ALPACA_1) + [{"name": "ANTHROPIC_API_KEY",
                                                "valueFrom": f"{ANTHROPIC}:ANTHROPIC_API_KEY::"}])]
    for key, live_secrets in cases:
        live = jobdef(key, secrets=live_secrets)
        after = r.clone_with_image(live, NEW, [r.plan_secret(live, "FRED_API_KEY", FRED)])
        tmpl, problems = gate.template_secrets(key)
        assert problems == []
        assert gate.compare_secrets(key, key, tmpl, after["containerProperties"]["secrets"]) \
            == [], key
        assert [s["name"] for s in tmpl] == \
            [s["name"] for s in after["containerProperties"]["secrets"]], key


# =========================================================================== #
# diff_live_paper_infra.py — the grant, and the secrets of the firing revision
# =========================================================================== #

def _fleet_live(with_fred: bool, *, stale_schedule: bool = False) -> FakeAWS:
    plus = [FRED_ENTRY] if with_fred else []
    acc1 = alpaca(ALPACA_1) + [{"name": "ANTHROPIC_API_KEY",
                                "valueFrom": f"{ANTHROPIC}:ANTHROPIC_API_KEY::"}]
    defs = [jobdef("cloud-day", 49, acc1 + plus), jobdef("offense-sso", 31,
            alpaca(ALPACA_OFF) + plus), jobdef("ai-trader", 19, alpaca(ALPACA_BTC) + plus)]
    scheds = [schedule("archondex-paper-daily", defs[0]["jobDefinitionArn"]),
              schedule("archondex-paper-offense-sso-daily", defs[1]["jobDefinitionArn"]),
              schedule("archondex-paper-ai-trader-daily", defs[2]["jobDefinitionArn"])]
    if stale_schedule:                       # a newer revision HAS it; the schedule fires 31
        defs.append(jobdef("offense-sso", 32, alpaca(ALPACA_OFF) + [FRED_ENTRY]))
    return FakeAWS(defs, schedules=scheds)


def test_the_drift_gate_flags_a_missing_fred_grant(monkeypatch):
    install(monkeypatch, FakeAWS([], grants=LIVE_GRANTS))
    findings: list = []
    gate.check_exec_role(findings)
    assert findings == ["exec-role policy: MISSING a grant matching 'archondex/fred-api'"]
    install(monkeypatch, FakeAWS([]))
    findings = []
    gate.check_exec_role(findings)
    assert findings == []


def test_the_drift_gate_reads_a_jobdef_without_fred_as_not_yet_deployed(monkeypatch):
    install(monkeypatch, _fleet_live(with_fred=False))
    findings: list = []
    gate.check_jobdef_secrets(findings)
    assert len(findings) == 3 and all("FRED_API_KEY NOT YET DEPLOYED" in f for f in findings)
    assert ("--account cloud-day --schedule archondex-paper-daily --image <ref> "
            "--add-secret FRED_API_KEY=archondex/fred-api") in findings[0]
    install(monkeypatch, _fleet_live(with_fred=True))
    findings = []
    gate.check_jobdef_secrets(findings)
    assert findings == []


def test_the_drift_gate_reads_the_revision_the_schedule_fires(monkeypatch):
    """offense-sso:32 binds FRED but was never repointed; the schedule fires :31, which
    does not. Reading the newest ACTIVE revision would print a false 'No drift'."""
    install(monkeypatch, _fleet_live(with_fred=False, stale_schedule=True))
    findings: list = []
    gate.check_jobdef_secrets(findings)
    off = [f for f in findings if f.startswith("archondex-paper-offense-sso")]
    assert off and off[0].startswith("archondex-paper-offense-sso:31:"), findings


def test_the_drift_gate_flags_a_live_only_secret_and_a_double_entry():
    tmpl = alpaca(ALPACA_OFF) + [FRED_ENTRY]
    extra = {"name": "SOME_KEY", "valueFrom": f"{ANTHROPIC}:SOME_KEY::"}
    out = gate.compare_secrets("offense-sso", "w", tmpl, tmpl + [extra, FRED_ENTRY])
    text = " | ".join(d for _, d in out)
    assert "binds FRED_API_KEY 2 times — a double entry" in text
    assert "SOME_KEY (archondex/anthropic-api:SOME_KEY::) is LIVE ONLY" in text


def test_binding_compares_what_is_bound_not_the_arn_spelling():
    assert gate.binding(FRED_ENTRY["valueFrom"]) == "archondex/fred-api:FRED_API_KEY::"
    assert gate.binding(gate._synthetic_arn("archondex/fred-api") + ":FRED_API_KEY::") \
        == "archondex/fred-api:FRED_API_KEY::"
    assert gate.binding(f"{ALPACA_1}:ALPACA_API_KEY::") == \
        "archondex/alpaca-paper:ALPACA_API_KEY::"


# =========================================================================== #
# Review fixes (2026-12-21)
# =========================================================================== #

THROTTLED = (254, "", "An error occurred (ThrottlingException) when calling the "
                      "GetSchedule operation: Rate exceeded")


# --- fix 5: clone only the revision the schedule FIRES ---------------------- #

def _ai_trader_with_orphan() -> FakeAWS:
    """ai-trader fires :19; an orphan :20 (registered, never repointed) carries the
    trading kill switch ON. Cloning the newest would carry it onto the schedule."""
    fired = jobdef("ai-trader", 19, alpaca(ALPACA_BTC))
    orphan = jobdef("ai-trader", 20, alpaca(ALPACA_BTC))
    orphan["containerProperties"]["environment"].append(
        {"name": "ARCHONDEX_TRADING_KILL_SWITCH", "value": "1"})
    return FakeAWS([fired, orphan], schedules=[
        schedule("archondex-paper-ai-trader-daily", fired["jobDefinitionArn"])])


@pytest.mark.parametrize("extra", [[], ["--add-secret", "FRED_API_KEY=archondex/fred-api"]],
                         ids=["image-only", "add-secret"])
def test_refuses_to_clone_an_orphan_newer_than_the_fired_revision(monkeypatch, extra):
    fake = install(monkeypatch, _ai_trader_with_orphan())
    with pytest.raises(SystemExit) as e:
        r.main(["--account", "ai-trader", "--image", NEW, *extra, "--execute"])
    msg = str(e.value)
    assert ("the newest ACTIVE revision archondex-paper-ai-trader:20 is NOT the one "
            "schedule archondex-paper-ai-trader-daily fires (archondex-paper-ai-trader:19)"
            ) in msg
    assert "--job-definitions archondex-paper-ai-trader:20 archondex-paper-ai-trader:19" in msg
    assert fake.writes() == []
    assert not [o for o in fake.ops() if o[0] in ("secretsmanager", "iam")]


def test_a_refused_readback_leaves_an_orphan_the_next_run_refuses(monkeypatch):
    """The readback refusal registers a revision it never repoints; the next run must
    not quietly clone that orphan."""
    fake = acct2()
    fake.on_register = lambda b: {**b, "containerProperties": {
        **b["containerProperties"], "secrets": b["containerProperties"]["secrets"][:2]}}
    install(monkeypatch, fake)
    with pytest.raises(SystemExit) as e:
        r.main(ADD + ["--execute"])
    assert "archondex-paper-offense-sso:32 is now an orphan" in str(e.value)
    fake.on_register = lambda b: b
    with pytest.raises(SystemExit) as e:
        r.main(ADD + ["--execute"])
    assert "newest ACTIVE revision archondex-paper-offense-sso:32 is NOT the one" in str(e.value)
    assert len(fake.registered) == 1 and fake.sched_updates == []


def test_when_they_agree_the_image_only_run_is_unchanged(monkeypatch, capsys):
    fake = install(monkeypatch, acct2())
    live = copy.deepcopy(fake.jobdefs["archondex-paper-offense-sso"][0])
    assert r.main(["--account", "offense-sso", "--image", NEW, "--execute"]) == 0
    assert ("schedule archondex-paper-offense-sso-daily fires archondex-paper-offense-sso:31 "
            "= the newest ACTIVE ✓") in capsys.readouterr().out
    (reg,) = fake.registered
    for k in ("revision", "status", "jobDefinitionArn", "containerOrchestrationType"):
        reg.pop(k)
    assert json.dumps(reg, sort_keys=True) == json.dumps(r.clone_with_image(live, NEW),
                                                         sort_keys=True)


def test_an_unpinned_schedule_target_is_pinned_by_this_run(monkeypatch, capsys):
    live = jobdef()
    bare = live["jobDefinitionArn"].rsplit(":", 1)[0]
    fake = install(monkeypatch, FakeAWS([live], schedules=[
        schedule("archondex-paper-offense-sso-daily", bare)]))
    assert r.main(["--account", "offense-sso", "--image", NEW, "--execute"]) == 0
    assert "target NOT revision-pinned — this run pins it" in capsys.readouterr().out
    (upd,) = fake.sched_updates
    assert json.loads(upd["Target"]["Input"])["JobDefinition"].endswith(
        "archondex-paper-offense-sso:32")


def test_a_schedule_for_another_jobdef_is_refused_before_anything_is_cloned(monkeypatch):
    other = jobdef("cloud-day", 49)
    fake = install(monkeypatch, FakeAWS([jobdef(), other], schedules=[
        schedule("archondex-paper-daily", other["jobDefinitionArn"])]))
    with pytest.raises(SystemExit) as e:
        r.main(["--account", "offense-sso", "--schedule", "archondex-paper-daily",
                "--image", NEW, "--execute"])
    assert "DIFFERENT account's jobdef" in str(e.value)
    assert fake.writes() == []


# --- fix 3: three locks the first round did not exercise ------------------- #

def test_a_readback_with_the_wrong_image_never_repoints(monkeypatch):
    fake = acct2()
    fake.on_register = lambda b: {**b, "containerProperties": {
        **b["containerProperties"], "image": OLD}}
    install(monkeypatch, fake)
    with pytest.raises(SystemExit) as e:
        r.main(ADD + ["--execute"])
    assert f"archondex-paper-offense-sso:32 read back with image {OLD}" in str(e.value)
    assert fake.sched_updates == []


def test_a_readback_with_a_double_entry_never_repoints(monkeypatch):
    fake = acct2()
    fake.on_register = lambda b: {**b, "containerProperties": {
        **b["containerProperties"],
        "secrets": b["containerProperties"]["secrets"] + [dict(FRED_ENTRY)]}}
    install(monkeypatch, fake)
    with pytest.raises(SystemExit) as e:
        r.main(ADD + ["--execute"])
    assert "read back with a double secret entry" in str(e.value)
    assert fake.sched_updates == []


def test_the_gate_flags_a_binding_to_a_different_secret():
    tmpl = alpaca(ALPACA_OFF) + [FRED_ENTRY]
    old = {"name": "FRED_API_KEY",
           "valueFrom": f"{sarn('archondex/fred-api-old', 'ZZZZZZ')}:FRED_API_KEY::"}
    out = gate.compare_secrets("offense-sso", "w", tmpl, alpaca(ALPACA_OFF) + [old])
    assert out == [("w", "FRED_API_KEY binds archondex/fred-api-old:FRED_API_KEY:: live, "
                         "template renders archondex/fred-api:FRED_API_KEY::")]


# --- fix 2: an unread schedule is a finding, never "absent" ---------------- #

SCHED_ROLE_POLICY = {"Statement": [{"Effect": "Allow", "Action": "batch:SubmitJob",
                                    "Resource": [f"arn:aws:batch:{REGION}:{ACCT}:job-definition/"
                                                 f"archondex-paper-{k}:*" for k in
                                                 ("cloud-day", "offense-sso", "ai-trader")]}]}


def test_a_throttled_schedule_read_is_a_finding_not_a_fallback(monkeypatch):
    """The reviewer's case: get-schedule throttled, so the gate fell back to the newest
    ACTIVE revision (which had FRED) and printed "No drift" while :19 still fired."""
    fake = _fleet_live(with_fred=False, stale_schedule=False)
    fake.jobdefs["archondex-paper-ai-trader"].append(
        jobdef("ai-trader", 20, alpaca(ALPACA_BTC) + [FRED_ENTRY]))
    fake.fail[("scheduler", "get-schedule")] = THROTTLED
    fake.inline["archondex-paper-scheduler-role"] = {"submit-paper-job": SCHED_ROLE_POLICY}
    install(monkeypatch, fake)
    findings: list = []
    gate.check_jobdef_secrets(findings)
    assert len(findings) == 3
    assert all("live revision unreadable: get-schedule" in f and "ThrottlingException" in f
               for f in findings), findings
    findings = []
    gate.check_schedules(findings)
    assert len(findings) == len(gate.SCHEDULES)
    assert all("unread, not absent" in f for f in findings)
    findings = []
    gate.check_scheduler_submit_policy(findings)
    assert len(findings) == len(gate.SCHEDULES)
    assert all("submit grant is unverified" in f for f in findings)


def test_a_schedule_aws_says_does_not_exist_falls_back_quietly(monkeypatch, capsys):
    fake = _fleet_live(with_fred=True)
    fake.schedules.clear()                                  # ResourceNotFoundException
    install(monkeypatch, fake)
    findings: list = []
    gate.check_jobdef_secrets(findings)
    gate.check_schedules(findings)
    assert findings == []
    out = capsys.readouterr().out
    assert "newest ACTIVE; schedule archondex-paper-ai-trader-daily absent" in out
    assert "archondex-paper-ai-trader-daily: does not exist yet" in out


# --- fix 4: the union refuses to rewrite a policy it would widen ---------- #

GOOD = {"Sid": "ReadPaperSecrets", "Effect": "Allow",
        "Action": "secretsmanager:GetSecretValue", "Resource": LIVE_GRANTS}


@pytest.mark.parametrize("extra, why", [
    ({"Effect": "Deny", "Action": "secretsmanager:GetSecretValue", "Resource": ANTHROPIC},
     "Effect 'Deny'"),
    ({"Effect": "Allow", "Action": "secretsmanager:DescribeSecret", "Resource": FRED},
     "Action 'secretsmanager:DescribeSecret'"),
    ({"Effect": "Allow", "Action": "secretsmanager:GetSecretValue", "Resource": FRED,
      "Condition": {"StringEquals": {"aws:SourceVpc": "vpc-1"}}}, "has Condition"),
    ({"Effect": "Allow", "Action": "secretsmanager:GetSecretValue",
      "NotResource": ANTHROPIC}, "has NotResource"),
    ({"Effect": "Allow", "NotAction": "secretsmanager:PutSecretValue", "Resource": FRED},
     "has NotAction"),
    ({"Effect": "Allow", "Action": "secretsmanager:*", "Resource": FRED},
     "Action 'secretsmanager:*'"),
    ({"Effect": "Allow", "Action": ["secretsmanager:GetSecretValue",
                                    "secretsmanager:DescribeSecret"], "Resource": FRED},
     "Action ["),
], ids=["deny", "describe-only", "conditional", "not-resource", "not-action",
        "action-wildcard", "two-actions"])
@pytest.mark.parametrize("argv", [["--exec-grants-only"], ["--exec-grants-only", "--execute"]],
                         ids=["dry-run", "execute"])
def test_the_union_refuses_to_rewrite_a_statement_it_would_widen(monkeypatch, extra, why, argv):
    fake = install(monkeypatch, FakeAWS([], inline={EXEC_POLICY: {
        "Version": "2012-10-17", "Statement": [GOOD, extra]}}))
    with pytest.raises(RuntimeError) as e:
        prov.main(argv)
    assert "REFUSING to rewrite the exec-role policy" in str(e.value)
    assert why in str(e.value) and "statement 1" in str(e.value)
    assert fake.puts == []


def test_a_one_item_action_list_is_still_the_plain_shape(monkeypatch):
    st = {**GOOD, "Action": ["secretsmanager:GetSecretValue"]}
    fake = install(monkeypatch, FakeAWS([], inline={EXEC_POLICY: {"Statement": [st]}}))
    assert prov.main(["--exec-grants-only", "--execute"]) == 0
    (doc,) = fake.puts
    assert sorted(doc["Statement"][0]["Resource"]) == sorted(LIVE_GRANTS + [FRED])
