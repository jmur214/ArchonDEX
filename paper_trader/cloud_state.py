# paper_trader/cloud_state.py
"""Durable cloud state for the paper loop (T-186).

The cloud failure mode T-185's heartbeat assumes away: a Fargate task's
disk is gone the moment the container exits. The order journal, ledger,
and heartbeat the persistence model relies on would be LOST every day —
so a fresh container each morning would have no memory of yesterday's
queued OPG order, no heartbeat history, and the dead-man's-switch could
never detect a silently-skipped day.

This module makes that state durable in S3:

  * ``pull()`` — on container start, sync the durable state prefix from
    S3 down to local disk (journal, ledger, heartbeat json, alert log).
    A first-ever run finds nothing and starts clean (not an error).
  * ``push()`` — on container exit (even on failure), sync local state
    back up to S3 so tomorrow's container resumes from it.
  * ``emit_metrics()`` — publish the two CloudWatch datapoints the
    dead-man's-switch alarms watch: ``PaperRunHappened`` (a heartbeat for
    "a run occurred at all" — its ABSENCE for >1 day is the silent-stop
    alarm) and ``PaperRunCanonical`` (1/0 — a 0 is the non-canonical
    alarm). Broker truth remains the reconciliation authority; this is
    only the loop's own memory + the schedule's pulse.

All operations DEGRADE GRACEFULLY off-cloud (no bucket configured / no
boto3): they no-op so the same driver runs identically on a laptop. boto3
is imported lazily so importing this module never requires it.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

# The durable files the loop must carry between days. Paths are relative
# to the repo/app root; the S3 mirror preserves this layout.
DURABLE_PATHS: List[str] = [
    "data/state/paper_heartbeat.json",
    "data/state/paper_alerts.log",
    "data/paper_state/orders.jsonl",
    "data/paper_state/ledger.jsonl",
    "data/paper_state/recon.jsonl",
    # T-238: the sleeve forward-tracker + execution-fidelity gates. Fargate
    # disk is ephemeral, so without this the tracker would reset to 1 point
    # every run and never accumulate the ≥60-day forward comparison / gates.
    "data/state/sleeve_tracking.json",
    # T-276: the report-only BTC-shadow forward tracker (same persistence need).
    "data/state/btc_shadow_tracking.json",
    # T-316: the report-only DBMF (managed-futures) shadow — the live 3rd-stream
    # clock. Same persistence need: without this the crisis-correlation gate could
    # never accrue across containers.
    "data/state/dbmf_shadow_tracking.json",
    # T-322: the report-only EVENT DESK books (D's event calls + E/T-321's agentic
    # analyst — two desks, one machinery). Open positions carry ACROSS sessions until
    # their horizon elapses, so an ephemeral disk would silently drop live positions
    # and the ≥30-closed-per-type bar could never accrue.
    "data/state/event_shadow_book.json",
    # T-355: ANALYST_DESK RETIRED. `analyst_desk_book.json` is deliberately NOT here
    # any more — 36 sessions of durable days with open:0 closed:0 and no call ever,
    # because its feed did not exist. Dropping it from the sync FREEZES the existing
    # S3 object as the historical record ([NN-ARCHIVE]: it is archived by being left
    # alone, not deleted) and stops the census counting a phantom.
    # Its replacement, the agentic arm's shadow book, IS durable — same reason the
    # constrained one is: positions carry across sessions.
    "data/state/llm_shadow_book_agentic.json",
    # T-357: each account's fleet-mirror slice. Durable because the app reads it
    # between runs and because day_change needs yesterday's tier_equity — an
    # ephemeral slice would show a null day_change forever, the quiet kind of
    # broken this program keeps finding.
    "data/state/fleet_mirror_slice.json",
    # 2026-11-10: the price-basis marks — the close each ticker was last seen at,
    # which the corporate-action gate's feed-INDEPENDENT guard compares today's
    # (vendor split-adjusted) close against. Durable because the comparison is
    # ACROSS runs: on an ephemeral disk every run would be the first run, the
    # guard would have no reference, and a dead split feed would again be the
    # only witness (the 2026-11-05 MTUM buy).
    "data/state/price_basis_marks.json",
    # T-326: the thesis books — TWO channel sub-books (machine / user_seeded) kept
    # separate so the records never blend (the bias firewall applies to scoring
    # attribution). Theses hold for MONTHS, so durability is load-bearing: an
    # ephemeral disk would drop live baskets long before their horizon.
    "data/state/thesis_book_machine.json",
    "data/state/thesis_book_user_seeded.json",
    # T-325 #4: the thesis desk's SOURCE-OF-TRUTH records (the books above are derived
    # views; these are the append-only ledger + the blind-scan control state). All three
    # MUST survive the ephemeral Fargate disk or the desk breaks fail-OPEN in dangerous
    # ways: (1) thesis_calls.jsonl is the forward ledger every thesis is filed to and A's
    # digest scores from — a reset loses the record; (2) thesis_scan_state.json is the
    # blind-scan HOLD + weekly cadence — a reset-to-empty makes EVERY cloud run believe
    # it is "the first blind scan" (re-running it, re-stamping is_first_blind_scan, and
    # leaving the user seed held forever); (3) thesis_scan_provenance.jsonl is the
    # auditable blindness log (what makes "the first scan was provably blind" checkable).
    "data/intel/thesis_calls.jsonl",
    "data/intel/thesis_scan_state.json",
    "data/intel/thesis_scan_provenance.jsonl",
    # T-325 (post-Wed fix): the user's thesis INBOX. It is NOT git-tracked (it lives
    # beyond a symlink locally) so it is NOT baked into the lean image — the Wed
    # 2026-07-29 scan saw `seeds_existed_at_scan_time: []` because the container had
    # no inbox, so the user's seed could never file after the scan. Durable-syncing it
    # (seeded to S3 from the canonical local copy) makes it PRESENT at scan time.
    # User-authored, machine-read: the container pulls it at start and pushes back the
    # same bytes (it never edits it); a NEW seed reaches the cloud by pushing the
    # updated inbox to S3 (or the next rebuild if it ever becomes git-tracked).
    "data/coordination/thesis_inbox.md",
    # T-328: the four live NAV-vs-twin performance books (SPY null, damped offense,
    # quality satellite, sleeve-at-tier). Each compounds a NAV across sessions, so an
    # ephemeral disk would reset every book to its notional daily and no record could
    # ever accrue.
    "data/state/book_spy_null.json",
    # T-425: the damped-offense book is RETIRED and deliberately NOT here any more — 88
    # durable sessions (2026-07-29 .. 2026-12-01), every one parked "strategy stance
    # unavailable", because its stance feed could never be reached from the account-1
    # run. Dropping it from the sync FREEZES `book_damped_offense.json` in S3 as the
    # historical record ([NN-ARCHIVE]: archived by being left alone, as T-355 did for
    # the analyst desk) and stops the census counting a phantom.
    "data/state/book_quality_satellite.json",
    "data/state/book_sleeve_tier50k.json",
    # T-288 fleet Accounts 2/3 forward trackers (per-strategy; each account runs
    # in its own container/S3-prefix, so only its own file is ever populated).
    "data/state/offense_tracking.json",
    "data/state/sleeve_btc_tracking.json",
    # T-329 account-3 (the stage-2 AI trader): its own forward tracker, same
    # per-container scoping as the two above.
    "data/state/llm_analyst_tracking.json",
    # T-351: the DEPLOY CANDIDATE's forward tracker. Every other family strategy's
    # tracker is here; this one was missed, so the account traded canonically from the
    # 09-15 arrival event while its forward record was written to the ephemeral disk
    # and discarded on every exit. Nothing alarmed — the runs were clean, the fills
    # real, the heartbeat green. A record that never accrues is indistinguishable from
    # one that is merely young, which is why this needed a tripwire and not a habit.
    "data/state/deploy_candidate_tracking.json",
    # T-329: the TRADING kill switch's fastest operator surface. Durable so that
    # writing ONE S3 object halts the next run — no image rebuild, no jobdef
    # revision, no deploy window. It round-trips harmlessly (push only uploads a
    # file that EXISTS; clearing the halt = deleting the S3 object, after which
    # the ephemeral container simply never receives it). Per-account by
    # construction: it lives under each account's own state prefix.
    "data/state/TRADING_HALT",
    # T-302: the report-only LLM analyst virtual shadow book (Phase 2; same need —
    # the forward directional record must survive the ephemeral Fargate disk).
    "data/state/llm_shadow_book.json",
    # T-301 / P2.1: the append-only per-fill execution-cost ledger. Same
    # ephemeral-disk persistence need as the trackers — without this the ledger
    # would reset every run and never accumulate the forward cost record that
    # D's T-301b consumes into the harness cost models.
    "data/state/exec_cost_ledger.jsonl",
    # T-308 / P2: A's prediction-resolution ledger + dashboard summary. The ledger is
    # APPEND-ONLY loop memory — without durability it resets every ephemeral Fargate run
    # and never reaches the ≥150-resolved G1 bar (same need as the trackers above). The
    # summary carries the g1_skill block + the shadow-book directional twin for the
    # dashboard.
    "data/intel/analyst_predictions.jsonl",
    "data/intel/analyst_eval_summary.json",
    # T-310: the intel pulse's own append-only loop memory. The earlier claim that
    # "analyst notes + event_calls persist via their own owners" was WRONG (A flagged
    # it; nothing wrote them to S3) — they are durable HERE now. event_calls.jsonl is
    # D's forward event-interpreter ledger (the eval harness resolves its predictions);
    # llm_spend.jsonl is the SHARED ≤$30/mo governor ledger across analyst+watchdog+event
    # (without durability the monthly budget would reset every run → uncapped spend).
    # The analyst NOTE *directory* is a whole-dir sync (DURABLE_DIRS), not a single file.
    "data/intel/event_calls.jsonl",
    "data/intel/llm_spend.jsonl",
    # T-325 #5: the stage-2 operational-proof clock — the READINESS record (N
    # consecutive clean days across BOTH analysts). Append-only loop memory; a
    # reset-to-empty would silently restart the streak, so it must survive the
    # ephemeral Fargate disk.
    "data/state/stage2_clock.jsonl",
    # T-319 / T-317 §1.2: the cross-account tax-lot ledger the wash-sale guard
    # reads. MUST survive the ephemeral Fargate disk — a reset would silently
    # empty the 61-day window and let a permanently-disallowed (Rev. Rul. 2008-5)
    # buy through (the T-308 durability lesson, applied to a fail-closed guard).
    "data/state/tax_lots.jsonl",
    # T-348: the two rendered DOC SURFACES. The T-344 Friday step writes the digest
    # INSIDE the container and no docs/ path was durable, so the artifact evaporated on
    # exit — leaving its census clock reading whatever copy happened to be baked into the
    # git image rather than what the step actually wrote. A clock that measures a proxy
    # for the event instead of the event is the same defect as T-331/T-346/T-348's
    # filename drift, one layer up. Persisting them makes the artifact the clock reads
    # the artifact the step produced.
    # T-350: the Act-2 momentum attribution book (same persistence need as the other
    # LiveBooks — without this it resets to one point every run and never accrues).
    "data/state/book_momentum_satellite.json",
    "docs/State/performance_digest.md",
    "docs/State/advisor_surface.md",
]

# T-310: whole-directory durable state (per-day files with dynamic names, so they
# can't be enumerated in DURABLE_PATHS). The analyst NOTES dir is loop-critical —
# C's shadow book reads yesterday's note and A's eval harness resolves predictions
# from notes days/weeks old — so it must survive the ephemeral Fargate disk. Small
# (KB-scale per-day JSON), so it rides the critical push (unlike the 264 MB news
# panel, which has its own date-partitioned prefix).
DURABLE_DIRS: List[str] = [
    "data/intel/analyst_notes",
    # T-325: the AGENTIC analyst's own notes — C's 2nd shadow book + the A/B
    # eval read these across containers, same durability need as the constrained
    # notes dir above.
    "data/intel/analyst_notes_agentic",
    # T-325 (2026-08-13): the LLM raw-response archive. Durable so a parse failure
    # is DIAGNOSABLE after the fact — the Aug 12 scan filed 0 on `not_json` and the
    # raw was ephemeral, leaving us blind to why (it was a token-truncated reply).
    # Small (a few KB per call/day); rides the whole-dir sync.
    "data/intel/llm_raw",
]

# T-450: what the PM desk must not lose. NOT in the lists above: only account 1 runs the desk,
# and only when it is switched on, so no other run should sync these or fail because of them.
# The desk's step loads and saves them itself (``pull_set`` / ``push_set``). In THIS order:
# the record goes last, so a saved record never claims a call that was not saved.
PM_DESK_STATE: List[str] = [
    "data/intel/pm_desk/raw/",         # one file per paid attempt: stops it paying twice
    "data/intel/pm_desk/calls/",       # the record is REPLAYED from these
    "data/intel/rule_book/calls/",     # its control, the same way
    "data/intel/pm_desk/spend.jsonl",  # without it the month's budget would start again
    "data/intel/pm_desk/closes.json",  # a called name's prices, if the source drops its ticker
    "data/state/pm_desk_record.json",
]

CW_NAMESPACE = "ArchonDEX/PaperLoop"

# T-290 d1: the alt-data hoard lives under a SEPARATE S3 prefix from the paper
# state (regenerable market data, not loop memory). Whole directories are
# synced (source filenames vary), so the dedup accumulation survives the
# ephemeral Fargate disk. A distinct prefix ⇒ a big parquet sync can never
# stall the small, critical heartbeat/journal push.
ALTDATA_PREFIX = "altdata"
ALTDATA_DIRS: List[str] = [
    "data/macro_data/alt",   # GPR/EPU/GDELT/Polymarket/Kalshi/KXFED/FRED
    "data/positioning",      # FINRA/SEC/NAAIM
]

# T-412 — the event desk's 8-K files. ONE account writes them (account 1, which runs the
# event interpreter); all three accounts share the ``altdata/`` prefix. Another account's
# copy is always older, so it neither pulls nor pushes them.
ALTDATA_8K_FILES: Tuple[str, ...] = (
    "data/macro_data/alt/edgar_8k_items.parquet",
    "data/macro_data/alt/edgar_8k_fetch_receipt.json",
    "data/macro_data/alt/edgar_company_tickers.json",
)
# T-412 — what account 1 needs BEFORE its first alt-data reader, and therefore before the
# main state push: about 1.5 MB, not the ~80 MB hoard. Step 7 still pulls the whole hoard
# immediately before the archive, exactly where it always did.
ALTDATA_EARLY_FILES: Tuple[str, ...] = (
    "data/macro_data/alt/kalshi_kxfed_snapshots.parquet",
    "data/macro_data/alt/fred_rate_path.parquet",
) + ALTDATA_8K_FILES
# A killed `aws s3 sync` can leave its partial download (`name.parquet.1a2B3c4D`) behind.
_PARTIAL_DOWNLOAD = re.compile(r"\.[0-9A-Za-z]{8}$")

# T-290b: D's news panel (T-289) is a LARGE, append-only, MONTH-partitioned
# store (~264 MB backfilled, ~2 MB/mo forward). The altdata whole-dir sync
# above would pull the entire history down every container start — pointless
# I/O the moment the panel routes through a prefix. So the panel gets its OWN
# date-partitioned prefix (``news_panel/YYYY/MM/news_YYYYMM.parquet``) and the
# daily pulse touches ONLY the current month's partition: pull it (so the
# within-month idempotent upsert accumulates), append today, push it. The
# history stays on S3 untouched; a one-time bulk upload seeds the backfill.
NEWS_PANEL_PREFIX = "news_panel"
NEWS_PANEL_DIR = "data/intel/news_panel"


@dataclass
class CloudStateConfig:
    bucket: Optional[str]        # e.g. archondex-results-407539788432
    prefix: str = "paper_state"  # s3://<bucket>/<prefix>/...
    region: str = "us-east-1"
    profile: Optional[str] = None  # None in-container (task role); set locally

    @classmethod
    def from_env(cls) -> "CloudStateConfig":
        return cls(
            bucket=os.getenv("ARCHONDEX_PAPER_STATE_BUCKET")
            or os.getenv("ARCHONDEX_RESULTS_BUCKET"),
            prefix=os.getenv("ARCHONDEX_PAPER_STATE_PREFIX", "paper_state"),
            region=os.getenv("AWS_DEFAULT_REGION", "us-east-1"),
            profile=os.getenv("AWS_PROFILE"),
        )

    @property
    def enabled(self) -> bool:
        return bool(self.bucket)

    @property
    def s3_root(self) -> str:
        return f"s3://{self.bucket}/{self.prefix}"


def _is_denial(stderr: str) -> bool:
    """AccessDenied / 403 — a LOCKOUT, not a first-run missing key (404 / NoSuchKey).
    Kept deliberately narrow: anything we cannot positively identify as a denial is
    treated as the benign missing-key case, so this can never invent an outage."""
    s = (stderr or "").lower()
    return ("accessdenied" in s or "access denied" in s
            or "forbidden" in s or "(403)" in s)


def _is_missing_key(stderr: Optional[str]) -> bool:
    """Positively a key that does not exist (a first run). Anything else that fails is a
    failure to load, never "there is nothing there"."""
    s = (stderr or "").lower()
    return "(404)" in s or "nosuchkey" in s or "not found" in s or "does not exist" in s


class CloudState:
    """Durable-state sync + metric emission. No-ops off-cloud."""

    def __init__(self, cfg: Optional[CloudStateConfig] = None,
                 root: Optional[str] = None):
        self.cfg = cfg or CloudStateConfig.from_env()
        self.root = Path(root) if root else Path(__file__).resolve().parents[1]
        # T-412 alt-data state for this process (None = not attempted).
        self.altdata_owner_8k = False                    # the driver sets it on account 1
        self.altdata_clean: Optional[bool] = None        # the last full hoard pull
        self.altdata_early_clean: Optional[bool] = None  # the early targeted pull
        self.altdata_push_notes: List[str] = []          # what a push held back, and why
        self._alt_manifest: Optional[Dict[str, Tuple[int, int]]] = None

    # ------------------------------------------------------------------ #
    def _aws(self, *args: str, timeout_s: Optional[float] = None) -> subprocess.CompletedProcess:
        """Run one aws CLI call. ``timeout_s`` (T-412) bounds it: a call that overruns is
        returned as a failed CompletedProcess (rc 124), never raised and never left
        hanging — used where a sync now runs BEFORE the durable push."""
        cmd = ["aws", *args, "--region", self.cfg.region]
        if self.cfg.profile:
            cmd += ["--profile", self.cfg.profile]
        if timeout_s is None:
            return subprocess.run(cmd, capture_output=True, text=True)
        try:
            return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s)
        except subprocess.TimeoutExpired:
            return subprocess.CompletedProcess(cmd, 124, "",
                                               f"timeout after {timeout_s:.0f}s")

    def pull(self) -> bool:
        """Sync durable state from S3 → local. Returns True if anything
        was synced; False (clean start / off-cloud) is NOT an error.

        T-327j: a missing key and an AccessDenied BOTH return non-zero, and this
        method used to treat every non-zero as the benign first-run case. That is
        the silent-denial shape the T-325 push fix closed on the write side, left
        open on the read side — and a denied READ is *worse* than a denied write:
        the run continues from empty/stale state and every held position reads as
        unexplained. Denials are now separated from missing keys and recorded in
        ``self.pull_denied`` for the caller to treat as the integrity failure it is.
        A missing key stays benign, because a first run genuinely has no state."""
        self.pull_denied: List[str] = []
        if not self.cfg.enabled:
            return False
        synced = False
        for rel in DURABLE_PATHS:
            local = self.root / rel
            local.parent.mkdir(parents=True, exist_ok=True)
            r = self._aws("s3", "cp", f"{self.cfg.s3_root}/{rel}", str(local),
                          "--no-progress")
            if r.returncode == 0:
                synced = True
            elif _is_denial(r.stderr):
                self.pull_denied.append(rel)
            # a missing key (first run) returns non-zero — that is FINE.
        for rel in DURABLE_DIRS:                       # T-310: whole-dir sync
            local = self.root / rel
            local.mkdir(parents=True, exist_ok=True)
            r = self._aws("s3", "sync", f"{self.cfg.s3_root}/{rel}", str(local),
                          "--no-progress")
            if r.returncode == 0:
                synced = True
        return synced

    def push(self) -> bool:
        """Sync local durable state → S3. Best-effort PER FILE (one stalled
        upload must not lose the others, so the heartbeat still lands), but the
        OVERALL result is RETURNED and must never be swallowed.

        T-288 lesson: the fleet's first armed runs lost their ledger + orders
        journal + tracker to an IAM prefix-scoping denial, while the driver
        happily printed ``pushed-to-s3=True`` (it was printing ``cfg.enabled``,
        not the push result) and ``_aws`` ignored the non-zero returncode. A
        durable-state push that fails means the NEXT run starts from stale state
        and a held position reads as unexplained — that is an integrity failure,
        not a warning. Returns True iff every existing durable file uploaded
        (vacuously True when S3 is disabled: there is nothing to lose)."""
        if not self.cfg.enabled:
            return True
        ok = True
        for rel in DURABLE_PATHS:
            local = self.root / rel
            if not local.exists():
                continue
            r = self._aws("s3", "cp", str(local), f"{self.cfg.s3_root}/{rel}",
                          "--no-progress")
            if getattr(r, "returncode", 0) != 0:
                ok = False
                err = (getattr(r, "stderr", "") or "").strip().splitlines()
                print(f"   PUSH-FAIL {rel}: {err[-1][:160] if err else 'unknown error'}",
                      file=sys.stderr)
        for rel in DURABLE_DIRS:                       # T-310: whole-dir sync
            local = self.root / rel
            if not local.exists():
                continue
            r = self._aws("s3", "sync", str(local), f"{self.cfg.s3_root}/{rel}",
                          "--no-progress")
            if getattr(r, "returncode", 0) != 0:
                ok = False
                err = (getattr(r, "stderr", "") or "").strip().splitlines()
                print(f"   PUSH-FAIL {rel}/: {err[-1][:160] if err else 'unknown error'}",
                      file=sys.stderr)
        return ok

    # --- T-450: one caller's own files, loaded and saved by itself --------- #
    def pull_set(self, rels: Iterable[str]) -> List[str]:
        """S3 → local for exactly these (a name ending in "/" is a directory). Returns what
        could NOT be loaded; a file that does not exist yet is not a failure. The caller must
        not go on from a partial copy: what is missing reads as "never happened"."""
        return self._sync_set(rels, down=True)

    def push_set(self, rels: Iterable[str]) -> List[str]:
        """Local → S3, in the order given, stopping at the first failure. Returns what was
        NOT saved: [] means everything was."""
        return self._sync_set(rels, down=False)

    def _sync_set(self, rels: Iterable[str], *, down: bool) -> List[str]:
        rels = list(rels)
        if not self.cfg.enabled:
            return []
        failed: List[str] = []
        for i, rel in enumerate(rels):
            local, is_dir = self.root / rel, rel.endswith("/")
            if not down and not local.exists():
                continue
            (local if is_dir else local.parent).mkdir(parents=True, exist_ok=True)
            here, there = str(local), f"{self.cfg.s3_root}/{rel.rstrip('/')}"
            r = self._aws("s3", "sync" if is_dir else "cp", *((there, here) if down else (here, there)),
                          "--no-progress", timeout_s=60.0)
            if r.returncode == 0 or (down and not is_dir and _is_missing_key(r.stderr)):
                continue
            err = (r.stderr or "").strip().splitlines()
            print(f"   {'PULL' if down else 'PUSH'}-FAIL {rel}: "
                  f"{err[-1][:160] if err else 'unknown error'}", file=sys.stderr)
            if not down:
                return rels[i:]
            failed.append(rel)
        return failed

    # --- T-329: the CROSS-ACCOUNT, READ-ONLY note pull -------------------- #
    def pull_readonly_from(self, source_prefix: str,
                           rels: Iterable[str]) -> Dict[str, Any]:
        """Sync directories from ANOTHER account's state prefix → local. STRICTLY
        READ-ONLY: this never writes to ``source_prefix``, and the puller must not
        list these paths in its own DURABLE_PATHS/DIRS (else ``push()`` would copy
        another account's memory into its prefix and the two records would drift).

        Why account-3 needs it: ``intel_pulse`` — and therefore the analyst note —
        runs ONLY on the account-1 branch, so the notes land in ``paper_state/``.
        Account-3's container syncs ``paper_state_ai_trader/`` and would otherwise
        see NO note, ever, and hold forever while reporting a plausible
        ``no_note:...`` reason. That is exactly the shape of failure this program
        keeps finding: a clock that reads empty and says so politely.

        Returns a per-rel outcome dict so the caller can report the OUTCOME rather
        than the config ([NN-FAIL-CLOSED] / the silent-wrongness doctrine): the
        constructor's fail-closed HOLD is only trustworthy if we can tell "no note
        was written" apart from "the pull failed". ``ok=False`` on any rel means
        the local copy is NOT proven current — treat a resulting HOLD as degraded,
        never as an honest no-trade day."""
        out: Dict[str, Any] = {"enabled": self.cfg.enabled, "source": source_prefix,
                               "ok": True, "rels": {}}
        if not self.cfg.enabled:
            out["ok"] = False
            out["reason"] = "s3 disabled (no bucket) — local files only"
            return out
        if source_prefix == self.cfg.prefix:
            # Not an error: account-1 reads its own notes. Say so explicitly
            # rather than issuing a pointless self-sync.
            out["reason"] = "source prefix == own prefix (no cross-account pull needed)"
            return out
        for rel in rels:
            local = self.root / rel
            local.mkdir(parents=True, exist_ok=True)
            r = self._aws("s3", "sync", f"s3://{self.cfg.bucket}/{source_prefix}/{rel}",
                          str(local), "--no-progress")
            rc = getattr(r, "returncode", 0)
            n_files = sum(1 for _ in local.rglob("*") if _.is_file())
            out["rels"][rel] = {"rc": rc, "n_files": n_files}
            if rc != 0:
                out["ok"] = False
                err = (getattr(r, "stderr", "") or "").strip().splitlines()
                out["rels"][rel]["error"] = err[-1][:160] if err else "unknown error"
                print(f"   CROSS-PULL FAIL {source_prefix}/{rel}: "
                      f"{out['rels'][rel]['error']}", file=sys.stderr)
        return out

    def _altdata_s3(self, rel: str) -> str:
        return f"s3://{self.cfg.bucket}/{ALTDATA_PREFIX}/{rel}"

    def _alt_files(self) -> Dict[str, Tuple[int, int]]:
        """Every file in the local alt-data directories → (size, mtime_ns)."""
        out: Dict[str, Tuple[int, int]] = {}
        for rel in ALTDATA_DIRS:
            for f in sorted((self.root / rel).rglob("*")):
                if f.is_file() and not _PARTIAL_DOWNLOAD.search(f.name):
                    st = f.stat()
                    out[f.relative_to(self.root).as_posix()] = (st.st_size, st.st_mtime_ns)
        return out

    def pull_altdata(self, timeout_s: Optional[float] = None,
                     only: Optional[Iterable[str]] = None) -> bool:
        """Sync alt-data S3 → local. Off-cloud no-op (False); a missing prefix (a first run)
        is not an error. Best-effort — the caller wraps it.

        True only when EVERY directory asked for synced. (T-412 review: it used to be True
        when ANY did, so a pull that timed out half-way read as complete; step 7 then
        archived into the partial directory and pushed it, replacing 117 rows of history
        in S3 with 1.)

        ``only`` — the early, targeted pull: just these run-relative files, each directory
        bounded by ``timeout_s`` because it runs before the main state push. Without it the
        whole hoard is synced, unbounded, as always — except the 8-K files, which account 1
        has already pulled (and then written to) and no other account uses."""
        if not self.cfg.enabled:
            return False
        wanted = None if only is None else [str(r) for r in only]
        kw = {"timeout_s": timeout_s} if timeout_s is not None else {}
        ok = True
        for rel in ALTDATA_DIRS:
            if wanted is None:
                names = [Path(r).name for r in ALTDATA_8K_FILES if Path(r).parent.as_posix() == rel]
                flt = [a for n in names for a in ("--exclude", n)]
            else:
                names = [Path(r).name for r in wanted if Path(r).parent.as_posix() == rel]
                if not names:
                    continue
                flt = ["--exclude", "*"] + [a for n in names for a in ("--include", n)]
            local = self.root / rel
            local.mkdir(parents=True, exist_ok=True)
            r = self._aws("s3", "sync", self._altdata_s3(rel), str(local),
                          "--no-progress", *flt, **kw)
            if getattr(r, "returncode", 1) != 0:
                ok = False
                err = (getattr(r, "stderr", "") or "").strip().splitlines()
                print(f"   ALTDATA-PULL-FAIL {rel}/: {err[-1][:160] if err else 'unknown error'}",
                      file=sys.stderr)
        if wanted is None:
            self.altdata_clean = ok
            self._alt_manifest = self._alt_files() if ok else None
        else:
            self.altdata_early_clean = ok
        return ok

    def _push_filter(self, rel: str) -> Optional[List[str]]:
        """The sync filter for one directory's push, or None when this run changed nothing
        in it. Only files THIS run changed since its own pull go up: ``aws s3 sync`` uploads
        whenever sizes differ, so an untouched, older copy would replace a newer object
        another account pushed in between."""
        eightk = [r for r in ALTDATA_8K_FILES if Path(r).parent.as_posix() == rel]
        if self._alt_manifest is None:               # no pull in this process: whole directory
            skip = [] if self.altdata_owner_8k else [Path(r).name for r in eightk]
            return [a for n in skip for a in ("--exclude", n)]
        now = self._alt_files()
        changed = [r for r, sig in now.items() if r.startswith(rel + "/")
                   and r not in eightk and self._alt_manifest.get(r) != sig]
        mine = [r for r in eightk if r in now] if self.altdata_owner_8k else []
        if mine and self.altdata_early_clean is False:
            # this run's 8-K panel was built WITHOUT the history in S3 — pushing it would
            # replace that history with a few days. Tomorrow's run re-fetches today's rows.
            self.altdata_push_notes.append("8-K files NOT pushed: their early pull was "
                                           "incomplete, so this panel lacks its history")
            mine = []
        names = [r[len(rel) + 1:] for r in changed + mine]
        return ["--exclude", "*"] + [a for n in names for a in ("--include", n)] if names else None

    def push_altdata(self) -> bool:
        """Sync the alt-data hoard local → S3 under the ``altdata/`` prefix.
        Best-effort per dir; kept OUT of the durable-state push so a large
        parquet transfer can't stall the heartbeat/journal upload.

        T-325 (2026-08-05): now RETURNS a bool and CHECKS each sync's return code —
        previously a failed sync (e.g. a missing altdata/* grant) was silently
        swallowed, so the hoard never landed in S3 and nothing said so (the same
        class as the news-panel silent-push failure). True iff every existing dir
        synced (vacuously True when disabled / nothing local).

        T-412: REFUSES (False) when this process's hoard pull was incomplete — the local
        directory is then a fragment of the history, and pushing it would overwrite the
        whole. And only what this run changed is uploaded (``_push_filter``)."""
        if not self.cfg.enabled:
            return True
        self.altdata_push_notes = []
        if self.altdata_clean is False:
            self.altdata_push_notes.append("hoard NOT pushed: this run's pull of it was "
                                           "incomplete (a partial copy would overwrite S3)")
            print(f"   ALTDATA-PUSH REFUSED — {self.altdata_push_notes[-1]}", file=sys.stderr)
            return False
        ok = True
        for rel in ALTDATA_DIRS:
            local = self.root / rel
            if not local.exists():
                continue
            flt = self._push_filter(rel)
            if flt is None:
                continue                             # this run changed nothing here
            r = self._aws("s3", "sync", str(local), self._altdata_s3(rel),
                          "--no-progress", *flt)
            if getattr(r, "returncode", 0) != 0:
                ok = False
                err = (getattr(r, "stderr", "") or "").strip().splitlines()
                print(f"   ALTDATA-PUSH-FAIL {rel}/: {err[-1][:160] if err else 'unknown error'}",
                      file=sys.stderr)
        return ok

    # --- T-290b: the news panel's date-partitioned prefix (current-month
    # only; NO full-history pull-down — that was the read-path cost the
    # reviewer flagged) ------------------------------------------------- #
    @staticmethod
    def _news_rel(year: int, month: int) -> str:
        """Local relative path for a month's parquet (D's flat layout)."""
        return f"{NEWS_PANEL_DIR}/news_{year}{month:02d}.parquet"

    def _news_s3(self, year: int, month: int) -> str:
        """S3 key for a month's parquet — date-partitioned YYYY/MM/."""
        return (f"s3://{self.cfg.bucket}/{NEWS_PANEL_PREFIX}/"
                f"{year}/{month:02d}/news_{year}{month:02d}.parquet")

    @staticmethod
    def _ym(as_of) -> tuple:
        d = as_of.date() if hasattr(as_of, "date") else as_of
        return int(d.year), int(d.month)

    def pull_news_month(self, as_of) -> bool:
        """Sync ONLY the current month's panel partition S3 → local, so
        ``append_today``'s within-month idempotent upsert accumulates across
        ephemeral containers WITHOUT downloading the whole 264 MB history.
        Missing key (first run of a new month) is a clean start, not error."""
        if not self.cfg.enabled:
            return False
        year, month = self._ym(as_of)
        local = self.root / self._news_rel(year, month)
        local.parent.mkdir(parents=True, exist_ok=True)
        r = self._aws("s3", "cp", self._news_s3(year, month), str(local),
                      "--no-progress")
        return r.returncode == 0

    def pull_news_recent(self, as_of, n_months: int = 4) -> int:
        """T-325 (post-Wed zero-thesis fix): pull the last ``n_months`` news
        partitions S3 → local — the recent TAPE the intel pulse reads (the daily
        analyst/agentic per-ticker queries AND the weekly thematic scan). The
        pulse runs BEFORE the current-month append/push, so without this the panel
        is EMPTY at read time and the scan sees nothing (the Wed 2026-07-29 defect:
        n_documents=0 → the strong-tier scan filed 0 on an empty bundle). Bounded
        by ``n_months`` (NOT the 264 MB history); a missing month is a clean skip.
        Returns the count of partitions actually pulled."""
        if not self.cfg.enabled:
            return 0
        year, month = self._ym(as_of)
        n = 0
        for _ in range(max(1, n_months)):
            local = self.root / self._news_rel(year, month)
            local.parent.mkdir(parents=True, exist_ok=True)
            r = self._aws("s3", "cp", self._news_s3(year, month), str(local),
                          "--no-progress")
            if r.returncode == 0:
                n += 1
            month -= 1
            if month < 1:
                month, year = 12, year - 1
        return n

    def push_news_month(self, as_of) -> bool:
        """Push ONLY the current month's partition local → S3.

        T-325 (2026-08-05): now RETURNS a bool and CHECKS the return code. The old
        version swallowed the cp result, so when the job role lacked a news_panel/*
        grant the daily push was AccessDenied EVERY run and the panel never accrued
        in-cloud — while the heartbeat recorded the (successful) local append and
        said nothing was wrong (the empty-tape root cause). True iff the push
        succeeded (or disabled / nothing local); False on a failed cp."""
        if not self.cfg.enabled:
            return True
        year, month = self._ym(as_of)
        local = self.root / self._news_rel(year, month)
        if not local.exists():
            return True                                  # nothing to push
        r = self._aws("s3", "cp", str(local), self._news_s3(year, month),
                      "--no-progress")
        if getattr(r, "returncode", 0) != 0:
            err = (getattr(r, "stderr", "") or "").strip().splitlines()
            print(f"   NEWS-PUSH-FAIL {self._news_s3(year, month)}: "
                  f"{err[-1][:160] if err else 'unknown error'}", file=sys.stderr)
            return False
        return True

    def push_news_backfill(self) -> int:
        """One-time seed: upload EVERY local ``news_YYYYMM.parquet`` to its
        YYYY/MM/ partition (run once when D's ~55-min backfill completes).
        Returns the number of month-partitions uploaded."""
        if not self.cfg.enabled:
            return 0
        panel_dir = self.root / NEWS_PANEL_DIR
        n = 0
        for p in sorted(panel_dir.glob("news_*.parquet")):
            stem = p.stem.replace("news_", "")          # YYYYMM
            if len(stem) != 6 or not stem.isdigit():
                continue
            year, month = int(stem[:4]), int(stem[4:])
            self._aws("s3", "cp", str(p), self._news_s3(year, month),
                      "--no-progress")
            n += 1
        return n

    def emit_metrics(self, *, happened: bool, canonical: bool) -> None:
        """Publish the dead-man's-switch datapoints. ``PaperRunHappened``
        absence (treatMissingData=breaching) is the silent-stop alarm;
        ``PaperRunCanonical``==0 is the non-canonical alarm."""
        if not self.cfg.enabled:
            return
        self._put_metric("PaperRunHappened", 1.0 if happened else 0.0)
        self._put_metric("PaperRunCanonical", 1.0 if canonical else 0.0)

    def _put_metric(self, name: str, value: float) -> None:
        # T-288 fleet: when ARCHONDEX_PAPER_ACCOUNT is set (each fleet jobdef sets
        # it EXPLICITLY — never a default), dimension the datapoint by Account so
        # the 3 per-account dead-man's-switch alarms watch distinct streams and
        # can't collide. Account 1 (unset) stays UN-dimensioned → its existing
        # alarm is untouched. A dimensioned stream is distinct from the
        # un-dimensioned one, so the two never cross-trigger.
        args = ["cloudwatch", "put-metric-data",
                "--namespace", CW_NAMESPACE, "--metric-name", name,
                "--value", str(value), "--unit", "Count"]
        acct = os.getenv("ARCHONDEX_PAPER_ACCOUNT")
        if acct:
            args += ["--dimensions", f"Account={acct}"]
        self._aws(*args)
