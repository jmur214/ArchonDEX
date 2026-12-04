"""The nightly janitor — Phase-6 rung 0 (autonomous development pilot).

Per `docs/Core/autonomous_development_prestatement.md`: a scheduled nightly session
that runs the suite + doc_lint + census review + worktree-canon checks, fixes ONLY
mechanical classes on a branch, opens a merge request to the director pass, and
NEVER merges itself.

WHAT MAKES THIS SAFE IS NOT THE PROMPT. The fix phase runs a headless `claude -p`
session, and a prompt is a request, not a gate. So every diff it produces is vetted
mechanically by `scripts/janitor_guard.py` against the constitution's exclusions —
the referee, the gates, the propose-first list — and a branch touching any of them is
REFUSED IN FULL before anything is offered for merge. The guard is on its own denylist.

TWO PHASES, SEPARATELY AUTHORIZED:
  * CHECKS (always) — read-only. Produces the nightly report, the autonomy-ledger row,
    and the merge request. Cannot modify the repo.
  * FIX (`--fix`, opt-in) — the autonomous edit phase. Off by default so the pilot's
    first nights establish the record before any autonomous edit happens; the director
    turns it on with the checks' record in hand (authority by record, per the ladder).

Cadence: nightly. Watched by the `janitor_ran_nightly` clock — a silent janitor alarms
like any dead feed (the census watches the watchmen).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.janitor_guard import vet_branch                      # noqa: E402
from scripts.doc_lint import ANCHOR_CHECK_NAME                  # noqa: E402
from scripts.launchd_canon import audit_live                      # noqa: E402
from scripts import ledger_backup                                 # noqa: E402
from scripts import fleet_health                                  # noqa: E402
from core import substrate_stamp                                 # noqa: E402

# Runtime artifacts live in the gitignored data/ tree, beside the ledger. A TRACKED
# report would make the runner worktree dirty on every run, so the nightly
# re-sync to origin/main could never succeed — the venue fix and the artifact
# location are the same problem.
def _canonical_root() -> Path:
    """The MAIN worktree, resolved from wherever this runs.

    The autonomy ledger is a PROGRAM-level record, not a worktree-level one, and
    resolving it against ROOT split it in two: a run from a worktree whose
    data/state is a real directory rather than the usual symlink silently started a
    second file also called "the autonomy ledger". That already cost one hand-merge
    of ten stranded rows, and a manual run afterwards went straight back into the
    phantom. `--git-common-dir` points at the main worktree's .git from ANY worktree,
    so one record exists no matter where the janitor is invoked.
    """
    import subprocess
    try:
        out = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "--path-format=absolute", "--git-common-dir"],
            capture_output=True, text=True, timeout=15, check=True).stdout.strip()
        if out:
            common = Path(out)
            main = common.parent if common.name == ".git" else common
            if (main / "data").exists():
                return main
    except Exception:
        pass
    return ROOT          # degrade to local rather than lose the row entirely


CANON = _canonical_root()
REPORT = CANON / "data/state/janitor_report.md"
LEDGER = CANON / "data/state/autonomy_ledger.jsonl"
# RR-3's fail-closed honest-N inputs (T-356b): single-copy like the ledger, same survival.
OBS_DIR = CANON / "data/observability"
MERGE_REQUESTS = ROOT / "data/coordination/janitor_merge_requests.md"
# THE INTERPRETER. Never a bare `python` (launchd has no PATH), and never a
# hardcoded ROOT/.venv either: worktrees do not each carry a venv, and this module
# ran first on a worktree that has none — the same interpreter-resolution class the
# WRAPPER was already hardened against, reintroduced one layer down. sys.executable
# is the interpreter already running us, so it is correct by construction in every
# worktree, venv, and launchd context. (Caught by the janitor's own first run:
# 22 tests green, integration dead on first contact — `[NN-FIRST-ARTIFACT]`.)
PY = sys.executable
# "tests" is explicit, matching pytest.ini's `testpaths`: either alone keeps collection
# out of data/ (symlinked into main's in agent worktrees), so one edit cannot reopen it.
FAST_SUITE = ["-q", "-p", "no:randomly", "-m", "not slow", "tests"]


@dataclass
class Check:
    name: str
    ok: bool
    detail: str
    mechanical: bool = False        # is this a class the janitor may fix?
    warn: bool = False              # a STATEMENT worth reading, never a failure (ok stays True)
    # T-428: what the REPORT's table cell shows when the full detail is too long for it.
    # The ledger row always carries the full `detail`.
    report_detail: Optional[str] = None

    @property
    def status(self) -> str:
        """The one rendering of a check's state — report, ledger, and log all use it."""
        return "FAIL" if not self.ok else ("WARN" if self.warn else "PASS")


def _run(cmd: List[str], cwd: Path = ROOT, timeout: int = 3600) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, timeout=timeout)


# ── the checks ─────────────────────────────────────────────────────────────────

#: How many failing test NAMES to persist on a red suite. Names, never tracebacks:
#: enough to diagnose, small enough that a bad night cannot bury the log.
MAX_FORENSIC_LINES = 40


def forensic_lines(pytest_output: str) -> List[str]:
    """The FAILED/ERROR names from a pytest run, in order.

    Kept separate from the subprocess call so it can be tested against REAL
    captured output instead of by re-running a red suite — the thing being parsed
    is pytest's short-summary format, and that is what must not drift.
    """
    out: List[str] = []
    for line in pytest_output.splitlines():
        t = line.strip()
        if t.startswith("FAILED ") or t.startswith("ERROR "):
            out.append(t)
    return out


def check_suite() -> Check:
    """Run the fast tier; on FAILURE, persist WHICH tests failed.

    The 2026-09-11 row cost us a diagnosis: 17 failed + 96 errors, and the janitor
    had kept only the summary line, so by the time anyone looked the tree passed
    clean and the failure was unattributable. A red check that cannot say WHAT was
    red is barely better than no check. Printed to stdout, which the wrapper
    redirects into the dated log.
    """
    r = _run([PY, "-m", "pytest", *FAST_SUITE])
    out = (r.stdout or "") + (r.stderr or "")
    tail = out.strip().splitlines()
    summary = next((l for l in reversed(tail) if "passed" in l or "failed" in l), "no summary")

    if r.returncode != 0:
        names = forensic_lines(out)
        print(f"[JANITOR-FORENSICS] suite FAILED — {len(names)} FAILED/ERROR line(s):")
        for l in names[:MAX_FORENSIC_LINES]:
            print(f"    {l}")
        if len(names) > MAX_FORENSIC_LINES:
            print(f"    ... and {len(names) - MAX_FORENSIC_LINES} more (capped at "
                  f"{MAX_FORENSIC_LINES}; the pattern is in the names, not the volume)")
        # Counts travel in the detail so the LEDGER row is comparable night to night
        # without reading the log at all.
        n_fail = sum(1 for l in names if l.startswith("FAILED"))
        n_err = sum(1 for l in names if l.startswith("ERROR"))
        summary = f"{summary} | failed={n_fail} errors={n_err}"

    return Check("suite", r.returncode == 0, summary, mechanical=False)


def check_doc_lint() -> Check:
    r = _run([PY, "scripts/doc_lint.py"])
    fails = [l for l in (r.stdout or "").splitlines() if l.startswith("[FAIL")]
    # Doc drift IS a mechanical class — except a broken HIGH-row anchor, which asks a
    # JUDGMENT: was the defect fixed (close the row) or did its line move? Re-pointing
    # it autonomously is the quiet matching-widening the anchor rule forbids, and
    # closing a HIGH row is a verdict. Matched by the linter's own constant, so a
    # rename cannot silently hand anchors back to the fixer.
    anchor_broken = any(l.startswith(f"[FAIL] {ANCHOR_CHECK_NAME}") for l in fails)
    return Check("doc_lint", r.returncode == 0,
                 "; ".join(fails) if fails else "all doc-lint checks pass",
                 mechanical=not anchor_broken)


def check_index_drift() -> Check:
    """The sync_docs index drift: index.md auto-generated sections that no longer match the code's
    docstrings. CLAUDE.md asks every engines/** change to run sync_docs; nothing enforced it, and
    ~540 lines had accumulated by 2026-10-15. Regenerating is the fix, so it is MECHANICAL — the
    fix phase's guard still refuses any path on the propose-first list (engine_b_risk's index
    among them). A crash of the checker is NOT drift: it fails non-mechanically, with its error."""
    r = _run([PY, "scripts/sync_docs.py", "--check"])
    stale = [l[len("DRIFT "):] for l in (r.stdout or "").splitlines() if l.startswith("DRIFT ")]
    if r.returncode == 0:
        return Check("index_drift", True, "no index drift", mechanical=True)
    if r.returncode == 1 and stale:
        return Check("index_drift", False, "drifted: " + ", ".join(stale), mechanical=True)
    err = ((r.stderr or r.stdout or "").strip().splitlines() or ["no output"])[-1]
    return Check("index_drift", False, f"sync_docs --check failed (rc {r.returncode}): {err}",
                 mechanical=False)


#: census_review's subprocess exit code for "the census ran and found a MISS" — distinct
#: from a crash (a traceback exits 1), so the two are never reported as each other.
CENSUS_DEGRADED_RC = 3


def check_census(root: Optional[Path] = None) -> Check:
    """The LAPTOP's clock census (T-428). Read-only; the census is the referee — the
    janitor READS it and never edits it (clock_census.py is on the guard's denylist).

    Until T-428 this only counted the registry, so the clocks whose artifacts exist only
    on this machine were censused NOWHERE: the cloud container cannot see them (it now
    reports them NOT_OBSERVABLE), and nothing here ran them. Today that is
    `janitor_ran_nightly` alone (the similarity-panel clock was retired by T-428 — see
    clock_census.RETIRED_CLOCKS). This runs the real census against the
    canonical tree as host=laptop: the laptop-scoped clocks are checked, the cloud-scoped
    ones are named NOT_OBSERVABLE. A MISS fails the check and the census line names it; a
    census that cannot run fails it too (laptop clocks UNVERIFIED), never a pass.

    It runs before tonight's report is written, so `janitor_ran_nightly` here certifies
    the PREVIOUS nights only — see that clock's CLOCK_NOTES entry."""
    root = CANON if root is None else root
    r = _run([PY, "-c",
              "import sys,json;sys.path.insert(0,'.');"
              "from paper_trader.clock_census import HOST_LAPTOP, census_line, run_census;"
              "c=run_census(root=sys.argv[1], host=HOST_LAPTOP);"
              "print(json.dumps({'line': census_line(c),"
              " 'short': census_line(c, name_unobserved=False)}));"
              f"sys.exit({CENSUS_DEGRADED_RC} if c['degraded'] else 0)",
              str(root)])
    out = (r.stdout or "").strip().splitlines()
    if r.returncode in (0, CENSUS_DEGRADED_RC) and out:
        try:
            got = json.loads(out[-1])
            line, short = str(got["line"]), str(got["short"])
        except Exception:
            line = short = ""
        if line:
            # The full line (every NOT_OBSERVABLE name) goes to the ledger row; the
            # report's table cell gets the short form — a count per scope, misses named.
            return Check("census_review", r.returncode == 0, line, report_detail=short)
    err = ((r.stderr or r.stdout or "").strip().splitlines() or ["no output"])[-1]
    return Check("census_review", False,
                 f"the census itself failed (rc {r.returncode}): {err} — laptop clocks UNVERIFIED")


def laptop_census(root: Optional[Path] = None) -> int:
    """The laptop clock census as a NOTIFYING step, for a job that is not the janitor.

    T-428 review, round 3: a census_review FAIL inside the janitor reaches nobody — the
    janitor exits 0 on check failures and its wrapper pages only on rc != 0 — and the
    janitor cannot certify its own death anyway. The 07:00 director pass runs this
    (`director_pass.py --laptop-census`) and its wrapper publishes on a non-zero rc through
    the same SNS topic and `aws sns publish` call the janitor wrapper uses. Prints one line
    (the short census line: misses named, unobserved clocks counted); returns 0 when every
    laptop clock is in budget, CENSUS_DEGRADED_RC on a MISS or when the census could not
    run — never 0 for a census that did not happen."""
    chk = check_census(root)
    print(f"LAPTOP-CLOCK-CENSUS {chk.status}: {chk.report_detail or chk.detail}")
    return 0 if chk.ok else CENSUS_DEGRADED_RC


#: The janitor's OWN generated artifacts. They are written by the very run doing the
#: checking, so counting them as "uncommitted" makes worktree_canon fail EVERY night
#: over a file the janitor just wrote — a permanent false alarm, which is the exact
#: alarm-fatigue anti-pattern the per-feed budgets and the census exist to avoid.
#: (Found by reading the janitor's own first report: "2 uncommitted path(s)".)
SELF_WRITTEN = ("data/state/janitor_report.md", "data/state/autonomy_ledger.jsonl")


def check_worktree_canon() -> Check:
    """Worktree hygiene: is this worktree clean — apart from what this run wrote —
    and based on a known origin/main?"""
    raw = _run(["git", "status", "--porcelain"]).stdout.strip()
    dirty = [l for l in raw.splitlines()
             if l.strip() and not any(l.endswith(p) for p in SELF_WRITTEN)]
    behind = _run(["git", "rev-list", "--count", "HEAD..origin/main"]).stdout.strip() or "?"
    ok = not dirty
    detail = "clean (excluding the janitor's own artifacts)" if ok else \
             f"{len(dirty)} uncommitted path(s): {', '.join(l[3:] for l in dirty[:4])}"
    return Check("worktree_canon", ok, f"{detail}; {behind} commit(s) behind origin/main")


def check_launchd_canon() -> Check:
    """Registered launchd jobs must map to LIVE tasks, or carry an exemption.

    The census tripwire one layer down, and BIDIRECTIONAL on purpose: an ORPHANED
    job is a closed task still firing (t295-population fired 88 times over six weeks
    telling its own log to unload it), while a MISSING one is a schedule everyone
    believes is running that quietly is not — the 2026-07-13 silent-outage shape. A
    one-directional check catches the zombies and misses the outage."""
    v = audit_live()
    return Check("launchd_canon", v.ok, v.report())


def check_relay_gap() -> Check:
    """WHICH TREE DO TONIGHT'S CHECKS CERTIFY? A statement, never a gate (2026-10-14).

    The runner syncs to origin/main by design: it verifies the PUBLISHED truth. The
    director merges into local main, and pushes wait for the user. On 2026-10-14 local
    main was 65 commits ahead: the anchor lint had never run at night, every "suite
    PASS" certified a tree older than four referee repairs and the observability backup,
    and runner_canon read green throughout — because "runner == origin" was true.
    This row states, every night, how far the merged tree is ahead of what was verified.
    WARN when there is a gap; never FAIL — the fix is to publish, not to block the night.
    `origin/main` is the remote-tracking ref as last fetched by the wrapper."""
    def git(*args: str, cwd: Path = CANON) -> Optional[str]:
        r = _run(["git", *args], cwd=cwd, timeout=60)
        return r.stdout.strip() if r.returncode == 0 else None

    ahead = git("rev-list", "--count", "origin/main..main")
    behind = git("rev-list", "--count", "main..origin/main")
    main_sha, origin_sha = git("rev-parse", "--short", "main"), git("rev-parse", "--short", "origin/main")
    head = git("rev-parse", "--short", "HEAD", cwd=ROOT)       # the tree the checks ran in
    if None in (ahead, behind, main_sha, origin_sha, head):
        return Check("relay_gap", True, "UNKNOWN — could not compute local main vs origin/main; "
                                        "which tree tonight's checks certify is unstated", warn=True)
    # Derived from the runner's ACTUAL HEAD, never assumed: a refused sync leaves the
    # runner on neither ref, and "covers origin" would then be a false sentence.
    if head == origin_sha:
        covers = f"tonight covers origin only (the runner is at {head})"
    elif head == main_sha:
        covers = f"tonight covers local main (the runner is at {head})"
    else:
        covers = f"tonight covers {head}, which is NEITHER origin/main nor local main"
    if int(ahead) == 0 and int(behind) == 0:
        same = head == main_sha
        return Check("relay_gap", True, f"local main == origin/main ({main_sha}); {covers}",
                     warn=not same)
    parts = []
    if int(ahead):
        parts.append(f"local main {main_sha} is {ahead} commit(s) AHEAD of origin/main {origin_sha} "
                     f"— those merges have NO nightly coverage until pushed")
    if int(behind):
        parts.append(f"origin/main {origin_sha} is {behind} commit(s) ahead of local main {main_sha}")
    return Check("relay_gap", True, "; ".join(parts) + f"; {covers}", warn=True)


def check_runner_canon() -> Check:
    """Is the janitor running CANONICAL code?

    The pilot's mechanics put the runner in a shared worktree, so the nightly job
    executes whatever branch an agent happened to leave checked out at 03:00 — for
    the first nine nights of this ledger that was a feature branch, and the checks
    were measuring in-progress work rather than main. The results were not wrong;
    they were about the wrong tree, which is worse, because nothing said so.

    Reported, not fatal: a refusal would alarm on every night an agent is mid-task,
    which is most of them. A recorded PASS/FAIL makes every ledger row INTERPRETABLE
    after the fact — you can ask "was this night canonical?" instead of guessing.
    The durable fix (a dedicated runner worktree pinned to origin/main) needs a plist
    repoint, which is deploy-shaped and therefore propose-first."""
    head = _run(["git", "rev-parse", "HEAD"]).stdout.strip()
    main = _run(["git", "rev-parse", "origin/main"]).stdout.strip()
    if not head or not main:
        return Check("runner_canon", False, "could not resolve HEAD or origin/main")
    if head == main:
        return Check("runner_canon", True, f"HEAD == origin/main ({head[:8]}) — canonical")
    ahead = _run(["git", "rev-list", "--count", "origin/main..HEAD"]).stdout.strip() or "?"
    branch = _run(["git", "branch", "--show-current"]).stdout.strip() or "detached"
    return Check("runner_canon", False,
                 f"running {branch!r} at {head[:8]}, {ahead} commit(s) off origin/main "
                 f"({main[:8]}) — these checks describe THAT tree, not main")


def check_ledger_backup() -> Check:
    """Does a readable REMOTE copy of the authority record exist, and is it current?

    Runs at the START, before tonight's row is appended, so it reports on LAST
    night's sync. A push that failed silently is then caught within 24 hours instead
    of at the moment of loss — which, for a single-copy record, is the only moment
    that is too late (T-337: Arm-1's run dirs were gone before anyone asked)."""
    v = ledger_backup.verify(LEDGER)
    return Check("ledger_backup", v.ok, v.detail)


def check_observability_backup() -> Check:
    """Last night's push of the honest-N inputs (run registry + ρ̄ artifacts): is each
    readable remotely, and does the remote hold every run local does? Red while they
    are single-copy — which is the truth until the first push lands."""
    try:
        v = ledger_backup.verify_observability(OBS_DIR)
    except Exception as exc:   # a corrupt local registry must be REPORTED, not end the night
        return Check("observability_backup", False, f"verify raised {type(exc).__name__}: {exc}")
    return Check("observability_backup", v.ok, v.detail)


#: The manifest THIS runner's tree commits — the nightly certifies origin/main by design
#: (check_relay_gap), so after a LOCAL re-pin it verifies the OLD manifest and stamps the
#: OLD digest; the new digest's entry is untouched (§3 of the stamp proposal).
MANIFEST = ROOT / "config/substrate_manifest.sha256"
#: sha256 of the manifest committed 2026-06-18 (ad03a97) — the pin re-pin #1 replaces. A
#: FAIL for THIS digest is the KNOWN B-7 blocker (health_check's MEDIUM manifest row), and
#: the row says so; a FAIL for any later digest is new drift and is named as such.
PRE_REPIN1_MANIFEST_SHA256 = "4b34ea8206e7e4191b13d4053b6f44e34c56a3fb1fd7a5c24d4413a684395b53"
#: ~14,250 files hash in seconds on a warm cache and a few minutes cold; a hung verify
#: must become an ERROR stamp, never a hung janitor.
SUBSTRATE_VERIFY_TIMEOUT = 1800


def _stamp_error(digest: str, error: str) -> str:
    """When the verify died WITHOUT stamping, the stamp must still say so: a last PASS left
    standing after a crashed nightly is the dead-clock class the stamp exists to close.
    Returns a one-line receipt for the row (a failure to stamp is reported, never raised)."""
    try:
        rec = substrate_stamp.make_record(
            "ERROR", "janitor_nightly", tree_head=substrate_stamp.git_head(ROOT),
            s3_prefix_md5=substrate_stamp.manifest_s3_prefix_md5(MANIFEST),
            counts=None, first_paths=[], error=error)
        substrate_stamp.write_stamp(digest, rec, root=CANON)
        return "stamp ERROR written by the janitor"
    except Exception as exc:
        return f"and the janitor could not write an ERROR stamp either ({type(exc).__name__}: {exc})"


def check_fleet_health() -> Check:
    """Is the paper fleet healthy BY ITS OWN RECORD — every account canonical, no book
    carrying a corrupt day or parked for a week? Read-only (S3). Added 2026-11-10: the
    deploy-candidate account sat halted for three sessions, its alarm firing, while
    every row here was green — nothing in the loop read the fleet. Unknown is a FAIL."""
    try:
        v = fleet_health.evaluate(ledger_backup.read_remote)
    except Exception as exc:   # a broken reader must be REPORTED, not end the night
        return Check("fleet_health", False, f"evaluate raised {type(exc).__name__}: {exc}")
    return Check("fleet_health", v.ok, v.detail)


def check_substrate_verify() -> Check:
    """The FULL data-hashing verify of the canonical substrate against the manifest committed
    in this tree, STAMPED by digest for the campaign submit gate (the stamp proposal §2;
    `core/substrate_stamp.py`). The verify runs in a subprocess through the generator's own
    CLI so a crash or a hang is contained and becomes an ERROR stamp; the row is rendered
    from the stamp READ BACK — the artifact, not the subprocess's stdout
    (`[NN-FIRST-ARTIFACT]`). GREEN only on PASS. On FAIL: the true counts, the first paths,
    and the fix (re-pin, committed in the same PR); for the June-18 manifest that is the
    known B-7 blocker, re-pin #1, and the row says so. On ERROR: the error. Never
    mechanical — a re-pin is a deliberate act, not a janitor fix. Every FAIL or ERROR means
    every campaign submit refuses until a writer stamps PASS, and that is the honest state."""
    name = "substrate_verify"
    fix = "fix: re-pin — `scripts/gen_substrate_manifest.py generate`, committed in the same PR"
    if not MANIFEST.is_file():
        return Check(name, False, f"ERROR — no manifest at {MANIFEST}; nothing to verify or stamp; "
                                  f"every campaign submit refuses (no pin); {fix}")
    try:
        digest = substrate_stamp.manifest_digest(MANIFEST)
    except OSError as exc:
        return Check(name, False, f"ERROR — manifest unreadable ({exc}); nothing to stamp; "
                                  f"every campaign submit refuses")
    # THIS RUN'S verdict is the record that CHANGED across the verify — never a time window:
    # a PASS stamped seconds before a SIGKILLed verify would read as tonight's under one
    # (the reviewer's correction, 2026-10-22). An unreadable pre-state counts as no record;
    # the writer sets such a file aside and writes fresh, so a record after is this run's.
    try:
        before = substrate_stamp.read_stamp(digest, root=CANON)
    except substrate_stamp.StampUnreadable:
        before = None
    cmd = [PY, "scripts/gen_substrate_manifest.py", "verify", "--root", str(CANON),
           "--manifest", str(MANIFEST), "--stamp-writer", "janitor_nightly",
           "--stamp-root", str(CANON)]
    try:
        r = _run(cmd, timeout=SUBSTRATE_VERIFY_TIMEOUT)
    except subprocess.TimeoutExpired:
        receipt = _stamp_error(digest, f"verify timed out after {SUBSTRATE_VERIFY_TIMEOUT}s")
        return Check(name, False, f"ERROR — the verify timed out after {SUBSTRATE_VERIFY_TIMEOUT}s "
                                  f"({receipt}); every campaign submit refuses until a nightly or "
                                  f"re-pin stamps PASS")
    try:
        rec = substrate_stamp.read_stamp(digest, root=CANON)
    except substrate_stamp.StampUnreadable as exc:
        return Check(name, False, f"ERROR — the stamp is UNREADABLE after the verify ({exc}); "
                                  f"investigate a writer bug or a torn write; every campaign "
                                  f"submit refuses")
    if rec is None or rec == before:
        tail = ((r.stderr or r.stdout or "").strip().splitlines() or ["no output"])[-1]
        receipt = _stamp_error(digest, f"verify exited {r.returncode} without stamping: {tail}")
        return Check(name, False, f"ERROR — the verify exited {r.returncode} without writing a "
                                  f"stamp ({tail}); {receipt}; every campaign submit refuses "
                                  f"until a nightly or re-pin stamps PASS")
    head = (rec["tree_head"] or "no-tree")[:8]
    if rec["result"] == "PASS":
        return Check(name, True, f"PASS — substrate matches the committed manifest {digest[:12]} "
                                 f"({rec['counts']['pinned']} files) at {head}; stamped "
                                 f"{rec['verified_at']} by {rec['writer']}")
    if rec["result"] == "ERROR":
        return Check(name, False, f"ERROR — the verify could not run ({rec['error']}); stamp "
                                  f"ERROR for {digest[:12]} at {head}; every campaign submit "
                                  f"refuses until a nightly or re-pin stamps PASS")
    c = rec["counts"]
    blocker = (" — the KNOWN B-7 blocker: re-pin #1 (the honest-N re-bake) has not landed"
               if digest == PRE_REPIN1_MANIFEST_SHA256 else "")
    return Check(name, False,
                 f"FAIL — substrate DRIFTED from the committed manifest {digest[:12]} at {head}: "
                 f"pinned {c['pinned']} · host {c['host']} · MISSING {c['missing']} · EXTRA "
                 f"{c['extra']} · CHANGED {c['changed']}; first: "
                 f"{', '.join(rec['first_paths'][:5]) or 'none'}; stamp FAIL → every campaign "
                 f"submit refuses{blocker}; {fix}")


def survival_syncs(as_of: str) -> List[tuple]:
    """The nightly pushes of single-copy records. Never `allow_rewrite` here: a nightly
    job may extend history, never overwrite it."""
    jobs = (("ledger_sync", lambda: ledger_backup.sync(LEDGER, as_of=as_of)),
            ("observability_sync", lambda: ledger_backup.sync_observability(OBS_DIR, as_of=as_of)))
    out = []
    for name, job in jobs:
        try:
            v = job()
        except Exception as exc:   # one record's failure must not cost the other its push
            v = ledger_backup.PushVerdict(ledger_backup.REFUSE, f"raised {type(exc).__name__}: {exc}")
        out.append((name, v))
    return out


def run_checks() -> List[Check]:
    return [check_runner_canon(), check_relay_gap(), check_worktree_canon(), check_launchd_canon(),
            check_ledger_backup(), check_observability_backup(), check_fleet_health(),
            check_doc_lint(),
            check_index_drift(), check_substrate_verify(), check_census(), check_suite()]


# ── the record ─────────────────────────────────────────────────────────────────

def _cell(text: str) -> str:
    """A markdown table cell. A bare `|` ends the cell, so everything after it vanished
    when rendered — the census line's host clause and NOT OBSERVABLE list (T-428 review),
    and the suite's `| failed=N errors=N` tail. Escaped, never stripped."""
    return str(text).replace("|", "\\|").replace("\n", " ")


def write_report(checks: List[Check], guard_note: str, branch: Optional[str], as_of: str) -> None:
    lines = [f"# Janitor nightly report — {as_of}", "",
             "Rung-0 autonomous pilot (`docs/Core/autonomous_development_prestatement.md`). "
             "This surface is watched by the `janitor_ran_nightly` clock: if it stops being "
             "written, the census alarms like any dead feed.", "",
             "| check | result | detail |", "|---|---|---|"]
    for c in checks:
        lines.append(f"| {c.name} | {c.status} | {_cell(c.report_detail or c.detail)} |")
    lines += ["", f"**Fix phase:** {guard_note}", ""]
    if branch:
        lines.append(f"**Branch offered for merge:** `{branch}` — the janitor NEVER merges; "
                     f"the director pass decides.")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n")


#: The schedule this janitor is wired to (launchd, 03:00 local). Used only to say
#: how late a run was — never to decide anything.
SCHEDULED_HOUR = 3


def schedule_health(ledger: Path, now: Optional[datetime] = None) -> dict:
    """Was this run on time, late, and how many nights have no row at all?

    THE HOST IS A LAPTOP. `launchd` cannot run a job while the machine is asleep or
    off, so a missing night is usually the HOST being unavailable rather than the
    janitor failing — and the two need opposite responses. The record has never been
    able to tell them apart: a night the laptop was shut has looked exactly like a
    night the janitor broke, which makes every gap unreadable after the fact.

    Measured on this host: 09-24/25/26 fired at 03:07, 03:07 and 03:14 — ON TIME,
    within launchd's normal catch-up, but before Wi-Fi had associated. 09-27/28/29
    produced no row and no log at all: the machine was down. Those are different
    facts and now say so.
    """
    now = now or datetime.now()
    out = {"fired_at": now.strftime("%H:%M"), "minutes_late": None, "nights_without_row": 0,
           "last_row_as_of": None}
    scheduled = now.replace(hour=SCHEDULED_HOUR, minute=0, second=0, microsecond=0)
    if now >= scheduled:
        out["minutes_late"] = int((now - scheduled).total_seconds() // 60)
    if not ledger.exists():
        return out
    last = None
    for line in ledger.read_text().splitlines():
        try:
            row = json.loads(line)
        except Exception:
            continue
        if row.get("session") == "janitor_nightly" and row.get("as_of"):
            last = row["as_of"]
    if last:
        out["last_row_as_of"] = last
        try:
            gap = (now.date() - datetime.strptime(last, "%Y-%m-%d").date()).days
            out["nights_without_row"] = max(0, gap - 1)
        except Exception:
            pass
    return out


def _env_snapshot() -> dict:
    """Cheap environment facts worth having on every row, not just bad ones."""
    import shutil
    try:
        usage = shutil.disk_usage(str(ROOT))
        disk_free_gb = round(usage.free / 1024 ** 3, 2)
    except Exception:
        disk_free_gb = None
    try:
        load1 = round(os.getloadavg()[0], 2)
    except Exception:
        load1 = None
    return {"disk_free_gb": disk_free_gb, "load1": load1}


def append_ledger(as_of: str, trigger: str, checks: List[Check],
                  diff_summary: str, outcome: str,
                  env_before: Optional[dict] = None,
                  schedule: Optional[dict] = None) -> None:
    """The autonomy ledger — every autonomous action, so the stream can be SCORED and
    a bad class DEMOTED (symmetric, no ratchet)."""
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    row = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "as_of": as_of, "session": "janitor_nightly", "rung": 0, "trigger": trigger,
        "checks": {c.name: c.status for c in checks},
        # ENVIRONMENT, recorded every night whether or not anything failed. The
        # disk-pressure hypothesis for the 09-11..09-13 failures could not be tested
        # because nothing measured the disk at 03:00 — by the time a human looked,
        # the balloon had refilled. A hypothesis you cannot test from the record is
        # a shrug; one number per row makes tomorrow's row able to confirm or refute it.
        "env": _env_snapshot(),
        "env_before": env_before,
        # Host availability, so a gap in the record is readable after the fact.
        "schedule": schedule,
        "detail": {c.name: c.detail for c in checks},
        "diff_summary": diff_summary, "outcome": outcome,
    }
    with open(LEDGER, "a") as f:
        f.write(json.dumps(row) + "\n")


def open_merge_request(branch: str, as_of: str, checks: List[Check], diff_summary: str) -> None:
    MERGE_REQUESTS.parent.mkdir(parents=True, exist_ok=True)
    entry = [f"\n## 🧹 JANITOR MERGE REQUEST — {as_of} — branch `{branch}`", "",
             f"Mechanical fixes only, vetted by the constitutional guard. {diff_summary}", "",
             "| check | result | detail |", "|---|---|---|"]
    for c in checks:
        entry.append(f"| {c.name} | {c.status} | {c.detail} |")
    entry.append("\nThe janitor does not merge. Review and merge, or close with a reason.\n")
    with open(MERGE_REQUESTS, "a") as f:
        f.write("\n".join(entry))


# ── the fix phase (opt-in) ─────────────────────────────────────────────────────

FIX_PROMPT = """You are the ArchonDEX nightly janitor (Phase-6 rung 0).

Fix ONLY mechanical problems from the findings below. Mechanical means: documentation
drift, stale cross-references or pointers, imports broken by a merge, and obvious test
flake. Nothing else — no refactors, no behaviour changes, no new features, no config
flips, no "while I'm here" improvements.

You MUST NOT touch: CLAUDE.md, the non-negotiables, the autonomous-development
pre-statement, the measurement stack (census, metrics engine, benchmark, clock census,
discovery gates), Engine B, live_trader, config/, dependencies, deploy scripts, or the
firewall family. If a finding can only be fixed by touching one of those, LEAVE IT and
say so — a diff touching them is refused in full by the guard and the whole night is
wasted.

Do not commit and do not merge. Leave your changes in the working tree.

FINDINGS:
{findings}
"""


def run_fix_phase(findings: str, timeout: int) -> str:
    """Invoke the headless session. Returns its stdout tail (for the record)."""
    r = _run(["claude", "-p", FIX_PROMPT.format(findings=findings)], timeout=timeout)
    return ((r.stdout or "") + (r.stderr or "")).strip()[-2000:]


def main() -> int:
    ap = argparse.ArgumentParser(description="ArchonDEX nightly janitor (Phase-6 rung 0)")
    ap.add_argument("--fix", action="store_true",
                    help="enable the autonomous fix phase (off by default — the pilot's "
                         "first nights establish a checks-only record first)")
    ap.add_argument("--branch", default=None, help="branch name for fixes")
    ap.add_argument("--timeout", type=int, default=1800, help="fix-phase timeout (s)")
    # A manual run and a scheduled one were indistinguishable in the ledger except
    # by timestamp — working out that row 10 was manual cost the director a check of
    # the file's mtime. The wrapper (and only the wrapper) passes the scheduled
    # trigger, so a bare invocation is honestly labelled `manual`.
    ap.add_argument("--trigger", default="manual",
                    help="what caused this run; the launchd wrapper passes nightly_schedule")
    a = ap.parse_args()

    as_of = datetime.now().strftime("%Y-%m-%d")
    # Sample the environment BEFORE the checks as well as after. The row previously
    # carried only a post-run snapshot, which cannot distinguish "the machine was
    # already under pressure" from "this run consumed the headroom" — and that is
    # exactly the distinction the suite-slowdown question turns on. Five instrumented
    # runs have shown a stable 132-139s suite while free disk fell 9.89 -> 6.38 GB, so
    # the level is not obviously the driver; the DELTA is the untested half.
    env_before = _env_snapshot()
    sched = schedule_health(LEDGER)
    if sched["nights_without_row"]:
        print(f"[JANITOR] {sched['nights_without_row']} night(s) since the last row "
              f"({sched['last_row_as_of']}) produced nothing — on a laptop host that is "
              f"usually the HOST being asleep or off, not a janitor failure. A night the "
              f"janitor broke leaves a LOG; a night the host was down leaves neither.")
    checks = run_checks()
    failed = [c for c in checks if not c.ok]
    fixable = [c for c in failed if c.mechanical]

    branch: Optional[str] = None
    diff_summary = "no changes"
    outcome = "checks_only"
    guard_note = ("fix phase DISABLED (checks-only run — the record comes first)"
                  if not a.fix else "fix phase enabled")

    if a.fix and fixable:
        branch = a.branch or f"janitor/{as_of}"
        _run(["git", "checkout", "-b", branch])
        findings = "\n".join(f"- {c.name}: {c.detail}" for c in fixable)
        tail = run_fix_phase(findings, a.timeout)
        verdict = vet_branch(ROOT)
        guard_note = verdict.report()
        if not verdict.ok:
            # REFUSED IN FULL. Leave the branch for forensics; offer nothing.
            outcome = "guard_refused"
            diff_summary = f"{len(verdict.changed)} file(s) — REFUSED: {len(verdict.violations)} forbidden"
        elif not verdict.changed:
            outcome = "no_fix_produced"
        else:
            post = run_checks()
            if all(c.ok for c in post):
                diff_summary = f"{len(verdict.changed)} file(s): {', '.join(verdict.changed[:6])}"
                open_merge_request(branch, as_of, post, diff_summary)
                outcome = "merge_requested"
            else:
                outcome = "post_check_failed"
                diff_summary = "fixes did not leave the checks green — not offered"
        _ = tail
    elif a.fix:
        guard_note = "fix phase enabled, but no mechanical findings to fix"

    write_report(checks, guard_note, branch if outcome == "merge_requested" else None, as_of)
    append_ledger(as_of, trigger=a.trigger, checks=checks,
                  diff_summary=diff_summary, outcome=outcome, env_before=env_before,
                  schedule=sched)

    # SURVIVAL, after the row is written so tonight's row is the thing that survives.
    # Never `allow_rewrite` on the scheduled path: a nightly job must not be able to
    # overwrite history, only extend it. Reported, never fatal — losing the backup is
    # serious, but a janitor that dies on an S3 hiccup stops producing the record it
    # is protecting.
    for name, v in survival_syncs(as_of):
        print(f"[JANITOR] {name} {v.status}: {v.detail}")

    print(f"[JANITOR] {as_of} outcome={outcome} "
          f"checks={{{', '.join(f'{c.name}={c.status}' for c in checks)}}}")
    # A check failure is REPORTED, not a janitor crash: the report + ledger are the
    # artifact. Non-zero only when the janitor itself could not do its job.
    return 0


if __name__ == "__main__":
    sys.exit(main())
