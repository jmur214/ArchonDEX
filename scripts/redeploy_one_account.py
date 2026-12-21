#!/usr/bin/env python3
"""Redeploy ONE paper account to a new image, touching nothing else.

`provision_paper_fleet.py --image REF` moves the WHOLE fleet. That is right when
the fleet should move together and wrong when a fix is account-specific, or when
another account is mid-observation and must not gain a variable it did not need.

Two failures this script exists to make impossible, both of which have already
cost this program real days:

* **The stranded fix** (2026-07-28). Re-rendering a jobdef from a template
  silently reverts hand-fixes that were never written back. So the new revision
  is CLONED from the LIVE one and the script refuses to register if anything but
  the image differs.
* **The revisionless ARN** (the 2026-07-13→24 two-week silent outage). A bare
  jobdef ARN fails the scheduler role's ``:*`` IAM pattern; every scheduled
  submit AccessDenies and the retries drain with nothing surfaced. So the
  schedule is always repointed at a revision-PINNED ARN, asserted here.

The schedule's ``State`` is never written: a redeploy must not arm a disabled
account or disarm a live one as a side effect.

The schedule is read FIRST. The revision cloned must be the one the schedule
fires: if the newest ACTIVE revision is a different one (an orphan — registered
and never repointed, by hand or after a refused readback), the tool refuses and
names both, rather than carrying the orphan's contents onto the schedule.

**Adding one secret** (T-452's deploy half, 2026-12-21: the FRED API key).
``--add-secret ENV=SECRET_ID`` appends ONE ``secrets`` binding
``{"name": ENV, "valueFrom": "<ARN>:ENV::"}`` to the clone. The guard widens to
exactly that — the image, plus the declared entries APPENDED, nothing else. Before
anything is registered, each declared secret must pass three checks:

  (a) it EXISTS — ``describe-secret`` resolves it to an ARN. The value is never
      read: no secret-value API call appears in this file (a test locks that);
  (b) the LIVE execution role this jobdef runs under GRANTS GetSecretValue on that
      ARN. Without it every firing dies at task start fetching the secret. If the
      grant is missing the tool refuses; granting is a separate, readback-verified
      step (``provision_paper_fleet.py --exec-grants-only``);
  (c) the name is NOT already bound. An identical binding already on LIVE is the
      clean "already present" path — nothing is appended, so a re-run is an
      image-only deploy. A different binding under the same name is refused.

The secret's VALUE never appears in a jobdef — only its ARN — and the right-hand
side of a malformed ``--add-secret`` is never echoed, in case a value was pasted.

Verification belongs to the NEXT SCHEDULED FIRING, not to a manual submit — a
manual run proves the image, never the wiring that invokes it ([NN-FIRST-ARTIFACT]).
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import subprocess
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

PROFILE = "archondex"
REGION = "us-east-1"
# Everything the register call cannot echo back, plus the fields AWS adds.
_VOLATILE = ("revision", "status", "jobDefinitionArn", "revisionNumber",
             "containerOrchestrationType")
# Top-level jobdef keys that must survive the clone (retryStrategy above all:
# losing it silently re-exposes the account to the single-ECR-hiccup class).
_CARRY = ("retryStrategy", "timeout", "propagateTags", "platformCapabilities",
          "parameters", "tags")
# A container env-var name. The JSON key read inside the secret is the SAME name —
# the convention every binding in this fleet follows (`<ARN>:ALPACA_API_KEY::`).
_ENV_NAME = re.compile(r"[A-Z_][A-Z0-9_]*")
# Every fleet secret lives under this path. Requiring it means a pasted VALUE can
# never be mistaken for a secret id (and so never reaches a describe call or a message).
_FLEET_SECRET_PREFIX = "archondex/"
_SECRET_ARN_PREFIX = "arn:aws:secretsmanager:"
_GET_SECRET = "secretsmanager:GetSecretValue"

Secret = Dict[str, str]       # one jobdef `secrets` entry: {"name", "valueFrom"}


def aws_call(*args: str) -> Tuple[int, str, str]:
    """One aws CLI call → (returncode, stdout, stderr). Never exits: the caller
    decides what a failure means (a missing secret is not a network error)."""
    r = subprocess.run(["aws", *args, "--profile", PROFILE, "--region", REGION],
                       capture_output=True, text=True)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def aws(*args: str) -> Any:
    rc, out, err = aws_call(*args)
    if rc:
        sys.exit(f"FATAL: aws {' '.join(args[:3])} failed — {err[:500]}")
    return json.loads(out) if out.startswith(("{", "[", '"')) else out


def live_jobdef(name: str) -> Dict[str, Any]:
    defs: List[dict] = aws("batch", "describe-job-definitions",
                           "--job-definition-name", name, "--status", "ACTIVE",
                           "--output", "json")["jobDefinitions"]
    if not defs:
        sys.exit(f"FATAL: no ACTIVE revision of {name} — refusing to guess one")
    return sorted(defs, key=lambda d: d["revision"])[-1]


def fired_revision(schedule: str, jd_name: str) -> Optional[int]:
    """The revision ``schedule`` FIRES — its pinned target — read BEFORE anything is
    cloned. None when the target is not revision-pinned (this run then pins it).
    A schedule that targets a different jobdef is refused here, up front."""
    s = aws("scheduler", "get-schedule", "--name", schedule, "--output", "json")
    target = json.loads(s["Target"]["Input"])["JobDefinition"].rsplit("/", 1)[-1]
    name, _, rev = target.partition(":")
    if name != jd_name:
        sys.exit(f"FATAL: schedule {schedule} currently targets {target}, not a revision "
                 f"of {jd_name}. Refusing to repoint a schedule at a DIFFERENT account's "
                 f"jobdef — check --account and --schedule.")
    return int(rev) if rev.isdigit() else None


def assert_clones_the_fired_revision(live: Dict[str, Any], schedule: str,
                                     fired: Optional[int]) -> None:
    """Clone only what the schedule actually fires. The newest ACTIVE revision can be
    an ORPHAN (registered and never repointed, e.g. after a refused readback, or by
    hand); cloning it would carry its contents onto the schedule unreviewed."""
    n, newest = live["jobDefinitionName"], live["revision"]
    if fired is None:
        print(f"  schedule {schedule}: target NOT revision-pinned — this run pins it")
        return
    if newest != fired:
        sys.exit(f"FATAL: the newest ACTIVE revision {n}:{newest} is NOT the one schedule "
                 f"{schedule} fires ({n}:{fired}). Cloning the newest would put whatever "
                 f"{n}:{newest} carries onto the schedule. Refusing. Compare them: aws batch "
                 f"describe-job-definitions --job-definitions {n}:{newest} {n}:{fired} "
                 f"--profile archondex --region us-east-1. If :{newest} is meant to fire, "
                 f"repoint {schedule} to it first (the get-schedule / update-schedule "
                 f"procedure in the execution manual), then re-run. If it is an orphan, "
                 f"retiring it is a deliberate decision, not this tool's.")
    print(f"  schedule {schedule} fires {n}:{fired} = the newest ACTIVE ✓")


def jobdef_revision(name: str, rev: Any) -> Dict[str, Any]:
    """Exactly the revision ``name:rev`` — the one this run registered."""
    defs: List[dict] = aws("batch", "describe-job-definitions", "--job-definitions",
                           f"{name}:{rev}", "--output", "json")["jobDefinitions"]
    if len(defs) != 1:
        sys.exit(f"FATAL: {name}:{rev} read back as {len(defs)} revisions, not 1")
    return defs[0]


# --------------------------------------------------------------------------- #
# --add-secret: parse, then the three checks (a) exists, (b) granted, (c) unbound
# --------------------------------------------------------------------------- #

def _secret_label(value_from: str) -> str:
    """`archondex/fred-api-AbCdEf:FRED_API_KEY::` — the part after `:secret:`."""
    return value_from.split(":secret:", 1)[-1]


def parse_add_secret(spec: str) -> Tuple[str, str]:
    """``ENV=SECRET_ID`` → (ENV, SECRET_ID). The right-hand side is never echoed in
    an error: if someone pasted the key itself, it must not reach the terminal."""
    name, sep, secret_id = spec.partition("=")
    name, secret_id = name.strip(), secret_id.strip()
    if not sep or not _ENV_NAME.fullmatch(name):
        sys.exit("FATAL: --add-secret wants ENV_NAME=SECRET_ID, e.g. "
                 "FRED_API_KEY=archondex/fred-api (the argument is not echoed)")
    bare = secret_id.split(":secret:", 1)[-1] if secret_id.startswith(
        _SECRET_ARN_PREFIX) else secret_id
    if not bare.startswith(_FLEET_SECRET_PREFIX):
        sys.exit(f"FATAL: --add-secret {name}=… must name a fleet secret "
                 f"({_FLEET_SECRET_PREFIX}<name>, or its ARN). The right-hand side "
                 f"is not echoed, in case it is a secret VALUE.")
    return name, secret_id


def secret_arn(secret_id: str) -> str:
    """(a) The secret EXISTS: describe-secret → its ARN. Never reads the value."""
    rc, out, err = aws_call("secretsmanager", "describe-secret", "--secret-id",
                            secret_id, "--query", "ARN", "--output", "text")
    if rc or not out.startswith(_SECRET_ARN_PREFIX):
        why = ("it does not exist" if "ResourceNotFoundException" in err
               else f"describe-secret failed: {err[:300] or out[:300]}")
        sys.exit(f"FATAL: secret {secret_id!r} cannot be resolved — {why}. Create it "
                 f"first; refusing to bind a secret that is not there.")
    return out


def _as_list(v: Any) -> List[Any]:
    if v is None:
        return []
    return [v] if isinstance(v, (str, dict)) else list(v)


def _iam_match(pattern: str, value: str, *, ignore_case: bool = False) -> bool:
    """IAM wildcard match: ``*`` = any run of characters, ``?`` = one character."""
    rx = "".join(".*" if c == "*" else "." if c == "?" else re.escape(c) for c in pattern)
    return re.fullmatch(rx, value, re.IGNORECASE if ignore_case else 0) is not None


def policy_grants_secret(doc: Dict[str, Any], arn: str) -> Optional[bool]:
    """True = an unconditional Allow of GetSecretValue on ``arn``; False = a Deny of
    it; None = this document says nothing about it. A CONDITIONAL Allow is not
    counted: this tool cannot evaluate the condition, so it fails closed."""
    verdict: Optional[bool] = None
    for st in _as_list(doc.get("Statement")):
        if not any(_iam_match(a, _GET_SECRET, ignore_case=True)
                   for a in _as_list(st.get("Action"))):
            continue
        if not any(_iam_match(r, arn) for r in _as_list(st.get("Resource"))):
            continue
        if st.get("Effect") == "Deny":
            return False
        if st.get("Effect") == "Allow" and "Condition" not in st:
            verdict = True
    return verdict


def exec_role_name(live: Dict[str, Any]) -> str:
    arn = live["containerProperties"].get("executionRoleArn", "")
    if ":role/" not in arn:
        sys.exit(f"FATAL: LIVE {live['jobDefinitionName']} has no executionRoleArn — "
                 f"nothing could fetch a secret for it")
    return arn.rsplit("/", 1)[-1]


def granting_policy(role: str, arn: str) -> Optional[str]:
    """(b) Which LIVE inline policy on ``role`` grants GetSecretValue on ``arn``
    (None if none does, or any inline policy denies it)."""
    names = aws("iam", "list-role-policies", "--role-name", role,
                "--output", "json")["PolicyNames"]
    granted: Optional[str] = None
    for pol in names:
        doc = aws("iam", "get-role-policy", "--role-name", role, "--policy-name", pol,
                  "--query", "PolicyDocument", "--output", "json")
        v = policy_grants_secret(doc, arn)
        if v is False:
            return None
        if v and granted is None:
            granted = pol
    return granted


def plan_secret(live: Dict[str, Any], name: str, arn: str) -> Optional[Secret]:
    """(c) The binding to APPEND, or None when the identical binding is already on
    LIVE (the clean "already present" path). Anything else under the same name —
    a different source, a second copy, a plain env var — is refused."""
    cp = live["containerProperties"]
    want: Secret = {"name": name, "valueFrom": f"{arn}:{name}::"}
    if any(e.get("name") == name for e in cp.get("environment") or []):
        sys.exit(f"FATAL: {name} is a plain ENVIRONMENT variable on LIVE "
                 f"{live['jobDefinitionName']}:{live['revision']} — refusing to bind "
                 f"a secret under the same name")
    have = [s for s in cp.get("secrets") or [] if s.get("name") == name]
    if len(have) > 1:
        sys.exit(f"FATAL: LIVE {live['jobDefinitionName']}:{live['revision']} already "
                 f"binds {name} {len(have)} times — a double entry; fix live first")
    if have and have[0] == want:
        return None
    if have:
        sys.exit(f"FATAL: {name} is already bound on LIVE "
                 f"{live['jobDefinitionName']}:{live['revision']} to "
                 f"{_secret_label(have[0].get('valueFrom', ''))}, not "
                 f"{_secret_label(want['valueFrom'])} — refusing a duplicate or a rebind")
    return want


def resolve_declared_secrets(live: Dict[str, Any],
                             declared: Sequence[Tuple[str, str]]) -> List[Secret]:
    """Run (a)(b)(c) for every declared secret; return the entries to APPEND."""
    names = [n for n, _ in declared]
    if len(names) != len(set(names)):
        sys.exit(f"FATAL: --add-secret names repeat: {names}")
    role = exec_role_name(live) if declared else ""
    added: List[Secret] = []
    for name, secret_id in declared:
        arn = secret_arn(secret_id)                                       # (a)
        pol = granting_policy(role, arn)                                  # (b)
        if pol is None:
            sys.exit(f"FATAL: the LIVE exec role {role} does not grant "
                     f"{_GET_SECRET} on {_secret_label(arn)} — every firing would die "
                     f"at task start fetching {name}. Grant it first (a separate, "
                     f"readback-verified step: python scripts/provision_paper_fleet.py "
                     f"--exec-grants-only --execute), then re-run this.")
        entry = plan_secret(live, name, arn)                              # (c)
        if entry is None:
            print(f"  secret {name}: ALREADY PRESENT on LIVE "
                  f"({_secret_label(arn)}:{name}::) — nothing appended")
            continue
        print(f"  secret {name}: exists ✓  granted to {role} by inline policy "
              f"{pol} ✓  not yet bound ✓")
        added.append(entry)
    return added


# --------------------------------------------------------------------------- #
# the clone and its guard
# --------------------------------------------------------------------------- #

def clone_with_image(live: Dict[str, Any], image: str,
                     add_secrets: Sequence[Secret] = ()) -> Dict[str, Any]:
    # DEEP copy, and the depth is load-bearing: a shallow dict() leaves the
    # clone sharing `environment`, `retryStrategy.evaluateOnExit` etc. with
    # LIVE, so a drift in any nested value would be present in BOTH sides of
    # assert_image_only() and compare equal. The guard would then pass on
    # exactly the mutation it exists to catch.
    cp = copy.deepcopy(live["containerProperties"])
    cp["image"] = image
    if add_secrets:
        cp["secrets"] = list(cp.get("secrets") or []) + [dict(s) for s in add_secrets]
    reg = {"jobDefinitionName": live["jobDefinitionName"], "type": live["type"],
           "containerProperties": cp}
    for k in _CARRY:
        if k in live:
            reg[k] = copy.deepcopy(live[k])
    return reg


def assert_declared_delta(live: Dict[str, Any], reg: Dict[str, Any], image: str,
                          added: Sequence[Secret] = ()) -> None:
    """The clone must differ from LIVE in the image and in the declared secret
    entries APPENDED to `secrets` — and in NOTHING else. No name may be bound twice."""
    a, b = copy.deepcopy(live), copy.deepcopy(reg)
    for d in (a, b):
        for k in _VOLATILE:
            d.pop(k, None)
    a["containerProperties"]["image"] = image      # neutralise the intended delta
    sec = b["containerProperties"].get("secrets") or []
    bound = [s.get("name") for s in sec]
    if len(bound) != len(set(bound)):
        sys.exit(f"FATAL: the clone binds a secret name twice ({bound}) — refusing to "
                 f"register a double entry.")
    if added:
        n = len(added)
        if len(sec) < n or sec[-n:] != [dict(s) for s in added]:
            sys.exit("FATAL: the declared secret entries are not exactly the tail of the "
                     "clone's `secrets` — refusing to register.")
        del sec[-n:]
        if not sec and "secrets" not in a["containerProperties"]:
            b["containerProperties"].pop("secrets", None)
    if json.dumps(a, sort_keys=True) != json.dumps(b, sort_keys=True):
        sys.exit("FATAL: the clone differs from LIVE beyond the image"
                 + (" and the declared secret(s)" if added else "")
                 + " — refusing to register. Something in the live revision is not "
                 "being carried forward; fix the carry-list, do not deploy past this.")
    if added:
        print(f"  diff-vs-LIVE: image + {len(added)} declared secret(s) appended "
              f"({', '.join(s['name'] for s in added)}) ONLY  ✓")
    else:
        print("  diff-vs-LIVE: image ONLY  ✓")


def assert_image_only(live: Dict[str, Any], reg: Dict[str, Any], image: str) -> None:
    """The clone must differ from LIVE in the image and in NOTHING else."""
    assert_declared_delta(live, reg, image, ())


def print_changes(live: Dict[str, Any], reg: Dict[str, Any],
                  added: Sequence[Secret]) -> None:
    """Exactly what registering ``reg`` changes against LIVE. ARNs only — a jobdef
    holds no secret value, and this tool never reads one."""
    old = live["containerProperties"]["image"].rsplit(":", 1)[-1]
    new = reg["containerProperties"]["image"].rsplit(":", 1)[-1]
    print(f"  CHANGE image   {old} -> {new}" if old != new
          else f"  CHANGE image   none (already {new})")
    n_live = len(live["containerProperties"].get("secrets") or [])
    for s in added:
        print(f"  CHANGE secrets + {s['name']}  valueFrom …:secret:"
              f"{_secret_label(s['valueFrom'])}")
    print(f"  secrets        {n_live} -> {n_live + len(added)} entries "
          f"({', '.join(x['name'] for x in reg['containerProperties'].get('secrets') or [])})")


def verify_registered(jd: Dict[str, Any], image: str, added: Sequence[Secret]) -> None:
    """Read the REGISTERED revision back: the image, each declared binding exactly
    once, no double entry. Runs before the schedule is touched."""
    cp = jd["containerProperties"]
    tag = f"{jd['jobDefinitionName']}:{jd['revision']}"
    # The schedule still fires the previous revision, so the one just registered is
    # now an ORPHAN; this tool refuses to run again until that is resolved.
    orphan = (f" — schedule NOT repointed (it still fires the previous revision); "
              f"{tag} is now an orphan and this tool will refuse until it is resolved")
    if cp.get("image") != image:
        sys.exit(f"FATAL: {tag} read back with image {cp.get('image')}{orphan}")
    sec = cp.get("secrets") or []
    names = [s.get("name") for s in sec]
    if len(names) != len(set(names)):
        sys.exit(f"FATAL: {tag} read back with a double secret entry {names}{orphan}")
    for s in added:
        if s not in sec:
            sys.exit(f"FATAL: {tag} read back WITHOUT {s['name']}{orphan}")
    print(f"  readback {tag}: image ✓  secrets {names} ✓")


def repoint(schedule: str, jd_arn: str, execute: bool) -> None:
    if ":" not in jd_arn.rsplit("/", 1)[-1]:
        sys.exit(f"FATAL: jobdef ARN is not revision-pinned: {jd_arn}")
    s = aws("scheduler", "get-schedule", "--name", schedule, "--output", "json")
    inp = json.loads(s["Target"]["Input"])
    prev = inp["JobDefinition"].rsplit("/", 1)[-1]
    # THE PAIRING GUARD. The schedule we are about to rewrite must ALREADY point
    # at the same jobdef NAME we just registered a revision of. Without this, a
    # wrong --account/--schedule pair silently repoints one account's schedule at
    # another account's jobdef — an account would start running the wrong
    # strategy on the right cron, which is the worst possible shape of this
    # mistake: plausible, scheduled, and completely wrong.
    if prev.rsplit(":", 1)[0] != jd_arn.rsplit("/", 1)[-1].rsplit(":", 1)[0]:
        sys.exit(f"FATAL: schedule {schedule} currently targets {prev}, but this "
                 f"run registered {jd_arn.rsplit('/', 1)[-1]}. Refusing to repoint "
                 f"a schedule at a DIFFERENT account's jobdef — check --account "
                 f"and --schedule.")
    inp["JobDefinition"] = jd_arn
    s["Target"]["Input"] = json.dumps(inp)
    print(f"  schedule {schedule}: {prev} -> {jd_arn.rsplit('/', 1)[-1]}")
    print(f"  State PRESERVED as {s['State']} (never written by this script)")
    for k in ("Arn", "CreationDate", "LastModificationDate", "Version"):
        s.pop(k, None)
    if not execute:
        print("  (dry run — schedule NOT updated; pass --execute)")
        return
    with open("/tmp/_redeploy_sched.json", "w") as fh:
        json.dump(s, fh)
    aws("scheduler", "update-schedule", "--cli-input-json",
        "file:///tmp/_redeploy_sched.json")
    print("  schedule updated")


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--account", required=True,
                    help="fleet key, e.g. offense-sso (jobdef archondex-paper-<key>)")
    ap.add_argument("--image", required=True, help="full ECR image ref")
    ap.add_argument("--schedule", default=None,
                    help="schedule name, when it does not follow the "
                         "archondex-paper-<key>-daily convention. Account 1 is the "
                         "exception: jobdef archondex-paper-cloud-day is driven by "
                         "schedule archondex-paper-daily (it predates the convention). "
                         "The pairing guard verifies whatever you pass.")
    ap.add_argument("--add-secret", action="append", default=[], metavar="ENV=SECRET_ID",
                    help="append ONE secrets binding {name: ENV, valueFrom: "
                         "<ARN of SECRET_ID>:ENV::} to the clone, e.g. "
                         "FRED_API_KEY=archondex/fred-api. Refused unless the secret "
                         "exists and the LIVE exec role grants it; a binding already "
                         "on LIVE is a clean no-op. Repeatable, one secret per flag.")
    ap.add_argument("--execute", action="store_true",
                    help="without this, nothing is registered or repointed")
    a = ap.parse_args(argv)

    jd_name = f"archondex-paper-{a.account}"
    sched = a.schedule or f"archondex-paper-{a.account}-daily"
    declared = [parse_add_secret(s) for s in a.add_secret]
    live = live_jobdef(jd_name)
    print(f"  LIVE {jd_name}:{live['revision']} "
          f"image={live['containerProperties']['image'].rsplit(':', 1)[-1]}")
    assert_clones_the_fired_revision(live, sched, fired_revision(sched, jd_name))
    added = resolve_declared_secrets(live, declared)
    reg = clone_with_image(live, a.image, added)
    print_changes(live, reg, added)
    assert_declared_delta(live, reg, a.image, added)

    if not a.execute:
        print("  (dry run — jobdef NOT registered; pass --execute)")
        repoint(sched, live["jobDefinitionArn"], execute=False)
        return 0

    with open("/tmp/_redeploy_jd.json", "w") as fh:
        json.dump(reg, fh)
    rev = aws("batch", "register-job-definition", "--cli-input-json",
              "file:///tmp/_redeploy_jd.json", "--query", "revision",
              "--output", "json")
    print(f"  registered {jd_name}:{rev}")
    new = jobdef_revision(jd_name, rev)
    verify_registered(new, a.image, added)
    repoint(sched, new["jobDefinitionArn"], execute=True)
    print("  NOW: python scripts/diff_live_paper_infra.py  (must print 'No drift.')")
    print("  Verification is the next SCHEDULED firing, not a manual submit.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
