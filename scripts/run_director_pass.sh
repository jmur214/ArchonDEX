#!/bin/bash
# Director-pass wrapper — Phase-6 rung 0, second half.
# Scheduled via launchd (com.archondex.director-pass, 07:00 local daily).
#
# Shares the janitor's DEDICATED RUNNER WORKTREE deliberately — that venue is already
# proven (runner_canon, nightly re-sync, never an agent's workspace) and the two jobs
# do not overlap (03:00 vs 07:00). What makes sharing safe is that this pass writes
# NOTHING tracked into the runner: the approvals queue, the report and the ledger all
# resolve to the CANONICAL worktree, so the runner's `git checkout --detach` re-sync
# still finds a clean tree.
#
# Carries the janitor wrapper's hard-won lessons verbatim, because they are the same
# lessons: self-locating REPO (a hardcoded worktree IS the venue bug), absolute
# interpreter and aws (launchd's PATH is /usr/bin:/bin:/usr/sbin:/sbin), re-exec when
# the sync changes this file (a self-updating wrapper otherwise runs one generation
# behind ITSELF), and a log that names the venue it ran in.
set -u
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="$REPO/.venv/bin/python"
[ -x "$PY" ] || PY="/Users/jacksonmurphy/Dev/trading_machine-2/.venv/bin/python"
AWS="$(command -v aws 2>/dev/null || true)"
if [ ! -x "${AWS:-}" ]; then
  for c in /opt/homebrew/bin/aws /usr/local/bin/aws /usr/bin/aws; do
    [ -x "$c" ] && AWS="$c" && break
  done
fi
AWS="${AWS:-aws}"
LOG_DIR="$REPO/data/logs/director_pass"
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/director_$(date +%Y-%m-%d).log"
SNS_TOPIC="arn:aws:sns:us-east-1:407539788432:archondex-paper-alerts"

# T-433: THE FEED WATCH — the owner hears about an information feed that went dark or has a
# gap. The cloud's own checks say so in a heartbeat nobody reads; SEC's outage silenced the
# event desk for four days in 2026-12 and nothing paged.
#   rc 10 = subject.txt and message.txt are ready: publish them and, ONLY if the publish
#           succeeded, --commit, so a failed publish is tried again tomorrow.
#   rc 0  = nothing new to say.     anything else = the watch itself broke: say that.
# $1 is empty, or --drill: the same path with a labelled message; the state is not touched.
# perl's alarm survives exec and is the hard bound (the script's own budget is 900 s).
feed_watch() {
  local out="$LOG_DIR/feed_watch" rc subject message
  /usr/bin/perl -e 'alarm shift; exec @ARGV; exit 127' 1500 \
    "$PY" scripts/feed_watch.py --out-dir "$out" $1 2>&1
  rc=$?
  echo "=== feed watch rc=$rc ${1:-} ==="
  [ "$rc" -eq 0 ] && return 0
  if [ "$rc" -eq 10 ]; then
    subject="$(cat "$out/subject.txt")"
    message="$(cat "$out/message.txt")"
  else
    echo "FEED_WATCH_BROKEN rc=$rc"
    subject="ArchonDEX feed watch BROKEN (launchd)"
    message="run_director_pass.sh $(date '+%Y-%m-%d %H:%M %Z'): scripts/feed_watch.py ended with rc=$rc, so no information feed was checked today. See data/logs/director_pass/$(basename "$LOG") in the worktree that ran it."
  fi
  if ! "$AWS" sns publish --profile archondex --region us-east-1 \
      --topic-arn "$SNS_TOPIC" --subject "$subject" --message "$message" 2>&1; then
    echo "FEED_WATCH_SNS_PUBLISH_FAILED (nothing saved; tried again tomorrow; falling back to local notification)"
    osascript -e "display notification \"feed watch could not send its email — see log\" with title \"ArchonDEX ALERT\" sound name \"Basso\"" \
      2>&1 || echo "FEED_WATCH_LOCAL_NOTIFY_FAILED"
    return 1
  fi
  [ "$rc" -eq 10 ] || return 1
  "$PY" scripts/feed_watch.py --out-dir "$out" --commit $1 2>&1 \
    || { echo "FEED_WATCH_COMMIT_FAILED (the same email will be sent again tomorrow)"; return 1; }
}

{
  # FEED WATCH DRILL (ARCHONDEX_FEED_WATCH_DRILL=1): only that step, with a labelled message,
  # published for real. No sync, no director pass, no census, no state.
  if [ -n "${ARCHONDEX_FEED_WATCH_DRILL:-}" ]; then
    echo "=== feed watch DRILL $(date '+%Y-%m-%d %H:%M:%S %Z') repo=$REPO aws=$AWS ==="
    cd "$REPO" || exit 1
    feed_watch --drill
    exit $?
  fi
  echo "=== director pass $(date '+%Y-%m-%d %H:%M:%S %Z') repo=$REPO aws=$AWS ==="
  cd "$REPO" || exit 1
  git fetch origin --quiet 2>&1 || echo "DIRECTOR_FETCH_FAILED (continuing; base may be stale)"

  SELF="${BASH_SOURCE[0]}"
  BEFORE="$(shasum "$SELF" 2>/dev/null | cut -d' ' -f1)"
  if [ -z "$(git status --porcelain)" ]; then
    git checkout --detach origin/main --quiet 2>&1 \
      || echo "DIRECTOR_SYNC_FAILED (running previous checkout)"
  else
    echo "DIRECTOR_SYNC_SKIPPED: runner worktree is DIRTY — not a clean runner venue"
  fi
  echo "    post-sync HEAD=$(git rev-parse --short HEAD 2>/dev/null)"
  AFTER="$(shasum "$SELF" 2>/dev/null | cut -d' ' -f1)"
  if [ -n "$BEFORE" ] && [ "$BEFORE" != "$AFTER" ] && [ -z "${DIRECTOR_REEXECED:-}" ]; then
    echo "DIRECTOR_WRAPPER_UPDATED ${BEFORE:0:8}->${AFTER:0:8} — re-executing the new wrapper"
    export DIRECTOR_REEXECED=1
    exec /bin/bash "$SELF" "$@"
  fi

  # OBSERVE-ONLY by ruling until one real pass report has been reviewed (2026-09-18).
  # Only the SCHEDULED path may claim the scheduled trigger.
  "$PY" scripts/director_pass.py --mode observe --trigger scheduled_pass "$@" 2>&1
  RC=$?
  echo "=== director pass rc=$RC ==="
  if [ "$RC" -ne 0 ]; then
    echo "DIRECTOR_PASS_FAILED rc=$RC"
    "$AWS" sns publish --profile archondex --region us-east-1 \
      --topic-arn "$SNS_TOPIC" \
      --subject "ArchonDEX director pass FAILED (launchd)" \
      --message "run_director_pass.sh $(date '+%Y-%m-%d %H:%M %Z'): rc=$RC. See $LOG" \
      2>&1 || echo "DIRECTOR_SNS_PUBLISH_FAILED (falling back to local notification)"
    osascript -e "display notification \"director pass FAILED rc=$RC — see log\" with title \"ArchonDEX ALERT\" sound name \"Basso\"" \
      2>&1 || echo "DIRECTOR_LOCAL_NOTIFY_FAILED"
  fi

  # T-428: THE LAPTOP CLOCK CENSUS — from a job that is NOT the janitor. The janitor
  # cannot certify its own death: it exits 0 on a check failure and its wrapper pages
  # only on rc != 0, so a laptop MISS (a janitor that stopped firing) reached nobody.
  # Independent of the pass's own rc above. Exit non-zero = a MISS, or a census that
  # could not run; either one publishes through the SAME topic and the SAME call the
  # janitor wrapper uses (no new topic, service or subscription). The clock's 2-day
  # budget is the grace: one missed night (laptop asleep) does not page.
  CENSUS_OUT="$("$PY" scripts/director_pass.py --laptop-census 2>&1)"
  CRC=$?
  echo "$CENSUS_OUT"
  if [ "$CRC" -ne 0 ]; then
    echo "LAPTOP_CLOCK_CENSUS_ALERT rc=$CRC"
    "$AWS" sns publish --profile archondex --region us-east-1 \
      --topic-arn "$SNS_TOPIC" \
      --subject "ArchonDEX laptop clock census MISS (launchd)" \
      --message "run_director_pass.sh $(date '+%Y-%m-%d %H:%M %Z'): $(printf '%s\n' "$CENSUS_OUT" | tail -1). See $LOG" \
      2>&1 || echo "LAPTOP_CENSUS_SNS_PUBLISH_FAILED (falling back to local notification)"
    osascript -e "display notification \"laptop clock census MISS rc=$CRC — see log\" with title \"ArchonDEX ALERT\" sound name \"Basso\"" \
      2>&1 || echo "LAPTOP_CENSUS_LOCAL_NOTIFY_FAILED"
  fi

  feed_watch ""
} >> "$LOG" 2>&1
