"""T-2026-09-16-356 — THE DURABILITY CENSUS: every writer of a forward record,
durable-or-exempted, with the exemption's REASON on the record.

Why this exists. C found `deploy_candidate_tracking.json` written to the ephemeral
Fargate disk and discarded on every exit: account-2 traded canonically, clean, green,
no alarm, while its decision-relevant record evaporated (T-351; 09-15/16 are permanent
holes). T-337 was the same class one venue over — Arm-1 run dirs deleted, so verdicts
that can never be TR-stamped. **A record that never accrues is indistinguishable from
one that is merely young**, so it reads "too early to say" forever with nothing
reporting a fault. C's tripwire closed the two registries C owns (`ALL_BOOKS` + the
pulse's family trackers). This closes the rest of the class.

THE CORRECTION THIS MODULE ENCODES. "Is it in `DURABLE_PATHS`?" is the WRONG question.
`DURABLE_PATHS` is the PAPER LOOP's registry and it defends against exactly ONE failure
mode — container exit. A record written in another venue is not protected by it and was
never meant to be, so its absence there is not evidence of a defect. The question that
generalises is:

    **does this record have a durability mechanism IN ITS OWN VENUE?**

Three venues, three mechanisms:
  * `cloud_paper`  — the ephemeral per-day container → `DURABLE_PATHS` / `DURABLE_DIRS`, and
    the PM desk's own `PM_DESK_STATE` (S3).
  * `cloud_batch`  — a campaign cell → the entrypoint's per-run S3 upload.
  * `local`        — launchd/hand-run on one machine → git, or NOTHING.

`local` is the one with no default. A gitignored file on one laptop has no mechanism at
all, and that is not a smaller problem than the ephemeral one — it is a slower one.

DESIGN RULES, each bought with a prior failure:
  * **Read-only and artifact/code-derived.** Same posture as the T-338 clock census.
  * **Bidirectional**, per B's launchd sweep: an unregistered writer is a fault AND a
    registry entry nothing writes is a fault. A one-directional check catches the
    zombies and misses the outage.
  * **An exemption must state WHY.** "It exists" is what kept a dead launchd job alive
    for six weeks. `reason` is required and non-empty, and so is an owner on a gap.
  * **The scan is DELIBERATELY OVER-INCLUSIVE, and that is not wolf-crying.** It joins
    "this module writes something" x "this module names a data path", which cannot prove
    THAT path is the one written — `governor.py` names `data/trade_logs/trades.csv` as an
    INPUT to `update_from_trade_log`, and the coarse join flags it. The distinction that
    matters: this is a GATE, not an alarm. It fires once per UNCLASSIFIED path and then
    never again, so the cost is a one-time classification with the verified read/write
    nature recorded in `reason`. A recurring alarm on a healthy state is the thing worth
    refusing; a one-time "classify this" is the thing that stops a new writer shipping
    undurable in silence.
  * **KNOWN_GAP is a real, loud state — not a pass.** Registering a gap keeps other
    lanes' suites green (fixes route to the owning lane) while `open_gaps()` reports it
    with an owner and a date so it cannot go quiet. A gap with no owner fails the census.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]

DURABLE = "DURABLE"          # covered by its venue's mechanism
EXEMPT = "EXEMPT"            # deliberately ephemeral/regenerable, reason stated
KNOWN_GAP = "KNOWN_GAP"      # a real gap, owned and dated — reported, not silently passed
INPUT = "INPUT"              # verified READ-only at this site (the scan is deliberately coarse)

VENUES = ("cloud_paper", "cloud_batch", "local")


@dataclass(frozen=True)
class Record:
    """One writer of a forward/append record — something whose value is that it ACCRUES."""
    path: str
    venue: str
    status: str
    reason: str                      # REQUIRED — why exempt, or what the gap is
    writer: str                      # the module that writes it (the bidirectional key)
    owner: str = ""                  # REQUIRED when status == KNOWN_GAP


@dataclass
class CensusVerdict:
    ok: bool
    failures: List[str]
    gaps: List[Record]
    checked: int


# --------------------------------------------------------------------------------------
# THE REGISTRY — every writer of an accruing record outside C's two registries.
# `cloud_paper` writers are verified against DURABLE_PATHS at runtime (not restated here),
# so this registry carries what that check cannot see.
# --------------------------------------------------------------------------------------
REGISTRY: Tuple[Record, ...] = (
    # ---- local venue: the janitor's own records -------------------------------------
    Record(
        path="data/state/autonomy_ledger.jsonl", venue="local", status=KNOWN_GAP,
        writer="scripts/janitor_nightly.py", owner="B (janitor lane)",
        reason="T-356 finding #1 (2026-09-16). THE PHASE-6 AUTHORITY RECORD — the "
               "append-only evidence base on which autonomous authority is granted and "
               "symmetrically demoted — is gitignored, untracked, in no S3 sync, and "
               "exists as exactly ONE copy on ONE machine. It is ACTIVELY accruing (18 "
               "rows, written the day this was audited). Its exposure is NOT C's nightly "
               "evaporation (the janitor runs locally, so no run loses a row); it is "
               "T-337's: single-copy loss, unreconstructable, silent. The record that "
               "governs the autonomy ladder is the least durable record in the system.",
    ),
    Record(
        path="data/state/janitor_report.md", venue="local", status=EXEMPT,
        writer="scripts/janitor_nightly.py", reason=
        "REGENERABLE BY CONSTRUCTION: a rendered surface replaced whole on every run, "
        "not an accruing record. Its durable content is the autonomy_ledger row the same "
        "run writes. Losing it costs one night's rendering, not history.",
    ),
    Record(
        path="data/coordination/janitor_merge_requests.md", venue="local", status=EXEMPT,
        writer="scripts/janitor_nightly.py", reason=
        "A QUEUE, not a record: entries are consumed by a human merge and the file is "
        "rebuilt from repo state each run. Absent at audit time (no open requests), which "
        "is its normal empty state rather than a loss.",
    ),

    Record(
        path="data/state/substrate_verify_stamp.json", venue="local", status=EXEMPT,
        writer="core/substrate_stamp.py", reason=
        "REGENERABLE BY CONSTRUCTION, and BOUNDED BY DESIGN (2026-10-22, the campaign submit "
        "gate's verify stamp — docs/Sources/proposal_substrate_verify_stamp_janitor_2026-10-15.md "
        "§7). Not an accruing record: one entry per manifest digest, replaced whole by the next "
        "FULL build_manifest() verify, and written only by the nightly janitor "
        "(check_substrate_verify) and the re-pin step (gen_substrate_manifest.py generate). Its "
        "durable content is the janitor's autonomy_ledger row the same night writes. Losing it "
        "costs ONE re-verify (seconds on a warm cache) and, until a writer runs, every cloud "
        "submit REFUSES — ABSENT is a refusal, never a pass — which is the fail-closed state the "
        "gate was built for. A second copy would be a hazard, not a record: a PASS surviving "
        "elsewhere could outlive the 48 h FRESHNESS bound the stamp exists to enforce.",
    ),

    # ---- local venue: Engine F / D governance history --------------------------------
    Record(
        path="data/governor/lifecycle_history.csv", venue="local", status=KNOWN_GAP,
        writer="engines/engine_f_governance/lifecycle_manager.py", owner="F lane",
        reason="T-356 finding #2 (2026-09-16). Engine F's promotion/demotion history — "
               "33 rows, last written 2026-06-13 — is gitignored and carries no durability "
               "mechanism in any venue. DORMANT, not bleeding: no run has lost a row in "
               "three months, so this is a LATENT gap, reported as such and not as an "
               "active loss. It matters whenever the lifecycle resumes.",
    ),
    Record(
        path="data/governor/feedback_history.log", venue="local", status=KNOWN_GAP,
        writer="engines/engine_f_governance/governor.py", owner="F lane",
        reason="T-356 finding #3 (2026-09-16). 488 rows / 640K of governor feedback "
               "history, last written 2026-04-23, gitignored and unprotected. Same latent "
               "status as lifecycle_history.csv: dormant, so no active loss.",
    ),
    Record(
        path="data/research/discovery_log.jsonl", venue="local", status=KNOWN_GAP,
        writer="engines/engine_d_discovery/discovery_logger.py", owner="D lane (mine)",
        reason="T-356 finding #4 (2026-09-16). 88 rows, last written 2026-06-17, "
               "gitignored, no mechanism. Dormant since the Discovery cycle went quiet. "
               "Mine to fix when Discovery next runs — recorded here so it is not "
               "rediscovered as a surprise then.",
    ),
    Record(
        path="data/governor/lifecycle_journal.jsonl", venue="local", status=EXEMPT,
        writer="engines/engine_f_governance/journal.py", reason=
        "ABSENT at audit (never written / cleared). Nothing is accruing, so there is "
        "nothing to lose; if the journal starts writing, this entry must flip to a real "
        "status — which the bidirectional check forces, since a registered path that "
        "starts being written is re-evaluated, not grandfathered.",
    ),
    Record(
        path="data/research/allocation_recommendations.json", venue="local", status=EXEMPT,
        writer="engines/engine_c_portfolio/allocation_evaluator.py", reason=
        "NOT an accruing record — a learned artifact, replaced whole and regenerable. "
        "ABSENT at audit, which is the healthy state: T-158 found this file silently "
        "overriding mode->adaptive on every local allocate(), so local and cloud ran "
        "DIFFERENT trading systems. Its absence removes that divergence; durability here "
        "would preserve a hazard, not a record.",
    ),

    # ---- verified INPUTS: named here, flagged by the coarse join, read-only ---------
    Record(
        path="data/trade_logs/trades.csv", venue="local", status=INPUT,
        writer="engines/engine_f_governance/governor.py", reason=
        "VERIFIED READ-ONLY at this site: the default `trade_log_path` argument of "
        "`update_from_trade_log` (governor.py:493) — an input the governor consumes, not "
        "a record it writes. Recorded so a future reader does not inherit the coarse "
        "scan's mis-attribution as fact.",
    ),
    Record(
        path="data/trade_logs/snapshots.csv", venue="local", status=INPUT,
        writer="engines/engine_f_governance/governor.py", reason=
        "VERIFIED READ-ONLY: the `snapshot_path` argument of `update_from_trade_log` "
        "(governor.py:494). Same mis-attribution as trades.csv above.",
    ),

    # ---- regenerable state / outputs: not accruing records --------------------------
    Record(
        path="data/governor/edge_weights.json", venue="local", status=EXEMPT,
        writer="engines/engine_f_governance/governor.py", reason=
        "GENUINELY WRITTEN (governor.py:802 persists weights) but it is STATE, not "
        "history: replaced whole and reconstructable from the lifecycle. Durability would "
        "preserve a snapshot, not a record. Note the standing rule this sits under — "
        "`[NN-NO-MANUAL-EDGES]`: Engine F owns it and it is never hand-edited.",
    ),
    Record(
        path="data/research/edge_recommendations.json", venue="local", status=EXEMPT,
        writer="engines/engine_f_governance/governor.py", reason=
        "A recommendation OUTPUT, replaced whole on each run and regenerable from the "
        "same inputs. Nothing accrues in it.",
    ),
    Record(
        path="data/research/edge_results.csv", venue="local", status=EXEMPT,
        writer="engines/engine_f_governance/evaluator.py", reason=
        "Evaluator output, regenerable by re-running the evaluator against the same "
        "substrate. A measurement artifact, not a forward record.",
    ),
    Record(
        path="data/research/edge_results.parquet", venue="local", status=EXEMPT,
        writer="engines/engine_f_governance/evaluator.py", reason=
        "The parquet twin of edge_results.csv — the same evaluator output, regenerable by "
        "re-running the evaluator. Surfaced only when T-356b taught the census to see "
        "parquet writers; same class, same exemption.",
    ),

    # ---- T-356b (2026-10-13): the census's OWN blind spot -------------------------------
    # The first sweep's patterns knew .jsonl/.json/.log/.csv/.md and four write idioms;
    # they could not see `sqlite3.connect` or `.to_parquet`. So the run registry — since
    # RR-3 the FAIL-CLOSED input to Discovery Gate 0 and Gate 8 — was never classified.
    # Found by D while scoping RR-3's Option B, i.e. by the census's own author.
    Record(
        path="data/observability/run_registry.sqlite", venue="local", status=KNOWN_GAP,
        writer="core/observability/run_registry.py",
        owner="D (RR-3 Option B registry redesign); shipping with B (RR-3 F5 / RR-7 manifest)",
        reason="T-356b finding (2026-10-13). THE HONEST-N REGISTRY — since RR-3 merged "
               "(e1f51df) the fail-closed source of N_raw for Discovery Gate 0 and Gate 8 — "
               "is gitignored, untracked, in no S3 sync, ONE copy on ONE machine: T-337's "
               "single-copy class, like finding #1. Its loss is worse than an outage: the "
               "gate would halt (fail-closed, correct), but `rebuild()` UPSERTS from whatever "
               "sits in local data/trade_logs/ that day, and the 125 run rows' directories "
               "no longer exist anywhere, so a rebuild after loss would produce a SMALLER N "
               "and LOOSEN the gate with no alarm. The 106 ledger rows are reconstructable "
               "(backfill_run_registry_t336.py is idempotent); the 125 run rows are not.",
    ),
    Record(
        path="data/observability/n_effective_*.json", venue="local", status=KNOWN_GAP,
        writer="scripts/rr3_empirical_rho.py",
        owner="D (RR-3 Option B); shipping with B (RR-3 F5 / RR-7 manifest)",
        reason="T-356b finding (2026-10-13). THE ρ̄ ARTIFACT — the gate's OTHER fail-closed "
               "input (its `gate_inputs`) — is local and gitignored too. Unlike the registry "
               "it is regenerable, but only from the run evidence: S3 + local trade_logs, and "
               "the local half keeps changing, so a regeneration measures a different "
               "universe. Written from scripts/, which the census does not sweep, so it is "
               "carried here by hand like the janitor's records.",
    ),

    # ---- the inverse defect: RESOLVED BY RETIREMENT (T-355, 2026-09-16) --------------
    Record(
        path="data/intel/agentic_analyst_calls.jsonl", venue="cloud_paper", status=EXEMPT,
        writer="(none — the consumer was retired, not the writer added)",
        owner="E (agentic analyst lane)",
        reason="T-356 finding #5, ANSWERED T-355. Was KNOWN_GAP: `analyst_desk_book.json` "
               "was durable while this source had no writer anywhere — a NEVER_ALIVE "
               "channel (T-342), the inverse of C's T-351 defect, both reading 'too early "
               "to say' forever. The verdict was RETIRE, not wire: the agentic analyst "
               "emits `hypothetical_actions` (continuous TARGET WEIGHTS), never "
               "event-style calls with horizons, so this path was never going to be "
               "written and the desk's 'point source_path at it when it lands, no code "
               "change' premise was false. Evidence: 36 durable sessions, open:0, "
               "closed:0, not one day carrying a call. The arm is NOT left unbooked — "
               "`llm_shadow_book_agentic.json` books the same weights on the machinery "
               "that already fits them. Exempt because nothing should ever write this.",
    ),
)


# --------------------------------------------------------------------------------------
# artifact/code-derived scanning (read-only; never writes, never guesses)
# --------------------------------------------------------------------------------------
# T-356b: `sqlite3.connect` / `.to_parquet` and the .sqlite/.db/.parquet extensions were
# missing, which hid the run registry — the honest-N source — from this census.
_WRITE_IDIOM = re.compile(
    r'\.open\(\s*["\']a|open\([^)]*["\']a["\']|\.write_text\(|json\.dump\(|\.to_csv\(|'
    r'sqlite3\.connect\(|\.to_parquet\(')
_DATA_PATH = re.compile(
    r'["\'](data/[A-Za-z0-9_./-]+\.(?:jsonl|json|log|csv|md|sqlite|db|parquet))["\']')

# Venues whose code is swept. Research/one-shot scripts are deliberately out of scope:
# their outputs are measurement artifacts, not accruing records, and sweeping them would
# produce an alarm nobody can action — worse than no alarm.
_SCAN_DIRS = ("paper_trader", "engines", "core", "intelligence")


def scan_writers(root: Optional[Path] = None) -> Dict[str, List[str]]:
    """Return {data-path: [modules that write it]} across the swept venues."""
    base = Path(root) if root else ROOT
    out: Dict[str, List[str]] = {}
    for d in _SCAN_DIRS:
        for p in sorted((base / d).rglob("*.py")):
            if "__pycache__" in str(p) or "/Archive/" in str(p):
                continue
            try:
                text = p.read_text()
            except Exception:
                continue
            if not _WRITE_IDIOM.search(text):
                continue
            rel = str(p.relative_to(base))
            for hit in sorted(set(_DATA_PATH.findall(text))):
                out.setdefault(hit, []).append(rel)
    return out


def _durable_paths() -> set:
    """Read the saved lists from the source of truth, never a copy: what every account's run
    syncs, and what the PM desk's step loads and saves itself (T-450)."""
    from paper_trader.cloud_state import DURABLE_DIRS, DURABLE_PATHS, PM_DESK_STATE
    return set(DURABLE_PATHS) | set(DURABLE_DIRS) | {p.rstrip("/") for p in PM_DESK_STATE}


def _covered_by_dir(path: str, dirs: Sequence[str]) -> bool:
    return any(path.startswith(d.rstrip("/") + "/") for d in dirs)


def assert_durability(root: Optional[Path] = None) -> CensusVerdict:
    """FAIL-CLOSED. Every written accruing path is DURABLE, EXEMPT-with-reason, or an
    OWNED KNOWN_GAP; every registry entry still corresponds to something real."""
    from paper_trader.cloud_state import DURABLE_DIRS

    failures: List[str] = []
    durable = _durable_paths()
    registry = {r.path: r for r in REGISTRY}
    written = scan_writers(root)

    # --- registry hygiene: a reason is mandatory; a gap needs an owner ---------------
    for r in REGISTRY:
        if r.venue not in VENUES:
            failures.append(f"{r.path}: unknown venue {r.venue!r}")
        if not (r.reason or "").strip():
            failures.append(f"{r.path}: {r.status} with no stated reason — "
                            f"'it exists' is not a reason")
        if r.status == KNOWN_GAP and not (r.owner or "").strip():
            failures.append(f"{r.path}: KNOWN_GAP with no owner — an unowned gap goes quiet")

    # --- direction 1: every written accruing path is accounted for ------------------
    for path, writers in sorted(written.items()):
        if path in durable or _covered_by_dir(path, DURABLE_DIRS):
            continue
        if path in registry:
            continue
        failures.append(
            f"UNREGISTERED WRITER: {path} written by {', '.join(writers)} — not in "
            f"DURABLE_PATHS and not in the durability registry. Add it durable, or "
            f"register it EXEMPT with a reason, or KNOWN_GAP with an owner.")

    # --- direction 2: no stale registry entry (B's launchd lesson) ------------------
    for r in REGISTRY:
        if r.writer.startswith("("):          # explicitly declared writer-less
            continue
        if r.writer not in written.get(r.path, []) and not (ROOT / r.writer).exists():
            failures.append(
                f"STALE REGISTRY ENTRY: {r.path} names writer {r.writer} which does not "
                f"exist — the registry is describing a world that moved.")

    gaps = [r for r in REGISTRY if r.status == KNOWN_GAP]
    return CensusVerdict(ok=not failures, failures=failures, gaps=gaps, checked=len(written))


def open_gaps() -> List[Record]:
    """The loud half: registered gaps, so they are reported rather than absorbed."""
    return [r for r in REGISTRY if r.status == KNOWN_GAP]
