#!/usr/bin/env bash
# scripts/build_paper_image.sh <git-ref> <full-ecr-ref> (T-186-exec)
#
# Sanctioned build for the LEAN paper-loop image (Dockerfile.paper). Same
# provenance discipline as build_backtest_image.sh — code+config come from
# `git archive <commit>`, NOT the live worktree, so uncommitted/stale files
# and host __pycache__ cannot leak in. Difference: NO data substrate is
# staged or baked (the paper loop reads none of it), so the image is small
# and builds on a tight disk where the full backtest image cannot.
#
# Registry-direct push only (streams layers to ECR without a local unpack).
# Requires a prior `aws ecr get-login-password | docker login`.
#
# Usage:
#   scripts/build_paper_image.sh HEAD \
#     407539788432.dkr.ecr.us-east-1.amazonaws.com/archondex-backtest:paper-sha-<short>
set -euo pipefail

REF="${1:?usage: build_paper_image.sh <git-ref> <full-ecr-ref>}"
TAG="${2:?usage: build_paper_image.sh <git-ref> <full-ecr-ref>}"
SHA="$(git rev-parse --verify "${REF}^{commit}")"
SHORT="$(git rev-parse --short "$SHA")"
case "$TAG" in */*) : ;; *) echo "[paper-build] ERROR: TAG must be a full registry ref" >&2; exit 70;; esac

STAGE="$(mktemp -d "${TMPDIR:-/tmp}/archondex_paper_build.XXXXXX")"
trap 'rm -rf "$STAGE"' EXIT

echo "[paper-build] staging code+config from git archive @ $SHORT ($SHA) — no data substrate"
git archive "$SHA" | tar -x -C "$STAGE"
[ -f "$STAGE/Dockerfile.paper" ] || { echo "[paper-build] ERROR: commit $SHORT has no Dockerfile.paper" >&2; exit 65; }

# T-290c: the ONE data file the paper image needs — the PIT S&P-500 membership
# panel that build_news_panel_t289.full_universe() reads. git-archive cannot
# carry it (data/ is gitignored + symlinked), so stage it explicitly.
# FAIL-CLOSED: without it full_universe() silently collapses to the ~10
# (mostly delisted) special-sits and the news step reports n_new=0 FOREVER while
# `degraded` reads False. Never build an image that would lie that way.
PIT_REL="data/universe/sp500_membership_pit.parquet"
PIT_SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/$PIT_REL"
[ -f "$PIT_SRC" ] || {
    echo "[paper-build] ERROR: missing $PIT_REL — the news universe would collapse" \
         "to the special-sits fallback (n_new=0 forever). Refusing to build." >&2
    exit 66
}
mkdir -p "$STAGE/$(dirname "$PIT_REL")"
cp "$PIT_SRC" "$STAGE/$PIT_REL"
echo "[paper-build] staged $PIT_REL ($(wc -c < "$PIT_SRC" | tr -d ' ') bytes, sha256 $(shasum -a 256 "$PIT_SRC" | cut -c1-16)…)"

# T-327j: the PRICE SUBSTRATE for the agentic analyst's `query_prices` tool.
# Without it the tool returns [] on EVERY call — which is exactly what happened
# from the agentic arm's deploy until 2026-09-09: the image ships no data
# substrate, `data/processed/` is in neither DURABLE_PATHS nor DURABLE_DIRS, and
# nothing pulls it, so the A/B's *treatment* arm — whose whole thesis is "a trader
# INVESTIGATES" — investigated with an empty price store and said so in prose
# ("no live price feeds available"), voiding notes. Same class as the PIT parquet
# above: a data file git-archive cannot carry, so stage it explicitly.
# FAIL-CLOSED: refuse to build rather than ship the blindness again.
TR_REL="data/processed/tr_reconciled"
TR_SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/$TR_REL"
[ -d "$TR_SRC" ] && [ -n "$(ls -A "$TR_SRC" 2>/dev/null)" ] || {
    echo "[paper-build] ERROR: missing $TR_REL — the agentic analyst's query_prices" \
         "would return [] on every call (the T-327j blindness). Refusing to build." >&2
    exit 67
}
mkdir -p "$STAGE/$TR_REL"
cp "$TR_SRC"/*.csv "$STAGE/$TR_REL"/
echo "[paper-build] staged $TR_REL ($(ls "$TR_SRC"/*.csv | wc -l | tr -d ' ') files, \
$(du -sh "$TR_SRC" | cut -f1 | tr -d ' ')); NOTE: this substrate is RESEARCH-grade and \
its own last row is the coverage bound query_prices reports — it is not a live quote feed."

# T-448: how old are the files just staged? Judged on the STAGED copy, by the committed
# rules (paper_trader/baked_data.py). Both had stood still for half a year, through many
# rebuilds, because nothing here looked past "the file exists".
"${PYTHON:-python3}" "$STAGE/paper_trader/baked_data.py" --root "$STAGE" || {
    echo "[paper-build] ERROR: a data file built into the image is too old, unreadable or" \
         "missing (named above). Refresh it, or waive it in paper_trader/baked_data.py with" \
         "a reason and an end date. Refusing to build." >&2
    exit 68
}

echo "[paper-build] docker build (registry-direct, linux/arm64)"
# --platform arm64: the Fargate fleet is ARM64 (same as the backtest infra).
# --provenance/--sbom=false: attestation manifests confuse Fargate's pull.
docker build -f "$STAGE/Dockerfile.paper" \
    --platform "${ARCHONDEX_PLATFORM:-linux/arm64}" \
    --provenance=false --sbom=false \
    --label "org.archondex.commit=$SHA" \
    --label "org.archondex.image-variant=paper-loop" \
    -t "$TAG" \
    --push \
    "$STAGE"

echo "[paper-build] DONE"
echo "  image:  $TAG"
echo "  commit: $SHA"
