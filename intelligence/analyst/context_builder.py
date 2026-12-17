"""T-292 — build the analyst's daily input bundle (deterministic + PIT-honest).

Assembles what the model reads for one trade date:
  * per-account portfolio state (symbols + weights only — see the redaction rule);
  * the day's news for holdings + a watchlist (PIT: created_at < as_of);
  * special-situation deltas (EDGAR events parquet, detected_at <= as_of);
  * the regime event-state axis (T-291, context-only);
  * yesterday's still-open predictions (so the model can revisit them).

Three invariants, all enforced here rather than trusted downstream:
  1. DETERMINISTIC — the same inputs serialize to the same canonical JSON, whose
     SHA-256 is stamped into the note provenance (reproducibility + eval keying).
  2. PIT-HONEST — news uses created_at only; nothing dated >= as_of leaks in.
  3. NO SECRETS — a hard allowlist redaction pass: NO api keys, NO account
     numbers, NO credentials ever reach the bundle. The model sees symbols and
     weights, never identifiers. Verified by test + a final scrub.

Fail-OPEN per source: a missing/broken source contributes an empty section with
a `degraded` note; the bundle is always producible so the pulse never breaks.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]
EVENTS_PARQUET = ROOT / "data" / "research" / "special_situations" / "events.parquet"
PRED_LOG = ROOT / "data" / "intel" / "analyst_predictions.jsonl"
NEWS_MAX_AGE_DAYS = 14   # an older item is history, not "the day's news" (T-442)

# Keys that must NEVER appear in the bundle (redaction allowlist-by-denial).
_SECRET_KEY_RE = re.compile(
    r"(api[_-]?key|secret|token|password|account[_-]?number|acct[_-]?(num|no)|"
    r"cred|alpaca|apca|bearer|authorization)", re.I)
# Value shapes that look like live secrets (Alpaca key/broker acct), belt+braces.
_SECRET_VAL_RE = re.compile(r"^(PK|AK|SK)[A-Z0-9]{16,}$")


def _scrub(obj: Any) -> Any:
    """Recursively drop any key that smells like a credential/identifier and any
    value that matches a live-secret shape. Defense in depth: the builder never
    puts secrets in, and this guarantees it even if a source dict carries one."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if _SECRET_KEY_RE.search(str(k)):
                continue
            out[k] = _scrub(v)
        return out
    if isinstance(obj, list):
        return [_scrub(x) for x in obj]
    if isinstance(obj, str) and _SECRET_VAL_RE.match(obj):
        return "[REDACTED]"
    return obj


def _portfolio_section(portfolios: Dict[str, Dict[str, float]]) -> Dict[str, Any]:
    """Per-account state = {account_label: {symbol: weight}}. Labels are the
    human names (offense-sso, sleeve, …), NEVER account numbers or creds."""
    clean = {}
    for label, holdings in sorted((portfolios or {}).items()):
        clean[str(label)] = {str(s): round(float(w), 6)
                             for s, w in sorted((holdings or {}).items())}
    return clean


def _newest_per_symbol(items: List[Dict[str, Any]], cap: int) -> List[Dict[str, Any]]:
    """The newest ``cap`` items for EACH symbol, returned oldest-first. ``items`` is sorted
    ascending. Per symbol, so one heavily covered ticker cannot crowd out the others."""
    seen: Dict[str, int] = {}
    kept: List[Dict[str, Any]] = []
    for it in reversed(items):
        if any(seen.get(s, 0) < cap for s in it["symbols"]):
            kept.append(it)
            for s in it["symbols"]:
                seen[s] = seen.get(s, 0) + 1
    return kept[::-1]


def _news_section(as_of: dt.date, symbols: List[str],
                  load_panel=None, max_per_symbol: int = 8) -> Dict[str, Any]:
    """PIT news for the symbols: the newest ``max_per_symbol`` each, created_at < as_of and at
    most NEWS_MAX_AGE_DAYS old. Fail-open.

    T-442: a panel read back from parquet holds ``symbols`` as a numpy ARRAY. `row.get("symbols")
    or ...` raises on an array of two or more, so this section was `news_error:ValueError` on every
    cloud run from the first; behind that, the cap kept the OLDEST matches on file."""
    try:
        from intelligence.analyst.agentic_readers import _symbols_of   # one reader of the cell
        if load_panel is None:
            from intelligence.news_panel import load_panel as _lp
            load_panel = _lp
        df = load_panel(as_of=as_of)
        if df is None or len(df) == 0:
            return {"items": [], "degraded": True, "reason": "empty_panel"}
        want = {s.upper() for s in symbols}
        oldest = (as_of - dt.timedelta(days=NEWS_MAX_AGE_DAYS)).isoformat()
        n_older, newest_match = 0, None
        items: List[Dict[str, Any]] = []
        for _, row in df.iterrows():
            hit = want & (_symbols_of(row.get("symbols")) or _symbols_of(row.get("tickers")))
            if not hit:
                continue
            created = str(row.get("created_at"))[:19]
            newest_match = max(newest_match or created, created)
            if created[:10] < oldest:
                n_older += 1
                continue
            items.append({
                "created_at": created,
                "symbols": sorted(hit),
                "headline": str(row.get("headline", ""))[:300],
                "summary": str(row.get("content") or row.get("summary") or "")[:1200],
            })
        # deterministic order, then the NEWEST under the cap (`load_panel` returns months)
        items.sort(key=lambda x: (x["created_at"], x["headline"]))
        capped = _newest_per_symbol(items, max_per_symbol)
        # T-331b — SEPARATE "the tape is broken" from "your universe isn't covered".
        # The panel can be perfectly healthy while THIS analyst's slice is near-empty:
        # its universe is a 3-ETF sleeve and the news tape is company-tagged (AGG has
        # ZERO coverage by construction). Without this the model guessed, and wrote a
        # free-text `news_degraded` risk flag every day — indistinguishable from a real
        # outage. `degraded` now means a genuine FAULT only; thin coverage is stated as
        # the structural fact it is, with the panel's own freshness so a REAL freeze is
        # visible as a stale max_created_at rather than inferred from silence.
        covered = sorted({s for it in items for s in it["symbols"]})
        try:
            newest = str(df["created_at"].max())[:19]
        except Exception:
            newest = None
        return {"items": capped, "degraded": False,
                "coverage": {
                    "panel_rows": int(len(df)),
                    "panel_newest_created_at": newest,
                    "symbols_requested": sorted(want),
                    "symbols_with_news": covered,
                    "symbols_with_zero_coverage": sorted(want - set(covered)),
                    "matched_items": len(items),
                    "max_age_days": NEWS_MAX_AGE_DAYS,
                    "matched_items_too_old": n_older,
                    "newest_match_created_at": newest_match,
                    "thin_coverage": len(items) == 0,
                    "note": ("the PANEL is healthy; a short/empty item list here means the "
                             "news tape does not cover THESE symbols (ETFs are barely "
                             "company-tagged) — it does NOT mean the feed is broken. A real "
                             "feed fault sets degraded=true with a reason."),
                }}
    except Exception as e:   # noqa: BLE001
        return {"items": [], "degraded": True, "reason": f"news_error:{type(e).__name__}"}


def _market_tape_section(as_of: dt.date, load_panel=None, cap: int = 40) -> Dict[str, Any]:
    """T-331bc input repair — a BROAD, ticker-AGNOSTIC recent-headline slice of the
    SAME news panel the ticker-scoped `news` section reads. The analyst's sleeve is
    ETF-heavy and the tape is company-tagged (AGG/BIL/IEF carry ZERO tags by
    construction), so the scoped slice is structurally thin on a perfectly healthy
    tape — the exact starvation behind the 19/19 news-degraded record. The blind
    scan already reads the whole tape this way (`_broad_news_digest`, cap 40) and
    sees a full bundle on the SAME panel; this gives the daily analysts the same
    view. PIT-guarded (created_at strictly < as_of), deterministic (dedupe on
    headline, stable sort, tail(cap)); fail-open to a degraded empty section."""
    try:
        import pandas as pd
        if load_panel is None:
            from intelligence.news_panel import load_panel as _lp
            load_panel = _lp
        df = load_panel(as_of=as_of)
        if df is None or len(df) == 0:
            return {"items": [], "degraded": True, "reason": "empty_panel"}
        created = pd.to_datetime(df["created_at"], utc=True, errors="coerce")
        cutoff = pd.Timestamp(as_of.isoformat(), tz="UTC")
        df = df.assign(_ca=created)[created.notna() & (created < cutoff)]
        df = df.dropna(subset=["headline"]).drop_duplicates("headline")
        df = df.sort_values(["_ca", "headline"]).tail(int(cap))
        items = [{"created_at": str(r["_ca"])[:19],
                  "headline": str(r["headline"])[:300]}
                 for _, r in df.iterrows()]
        return {"items": items, "degraded": False, "cap": int(cap),
                "note": ("ticker-AGNOSTIC: the most recent headlines from the whole "
                         "tape, unfiltered by portfolio symbols — market context, "
                         "not coverage of your holdings.")}
    except Exception as e:   # noqa: BLE001 — fail-open like every other section
        return {"items": [], "degraded": True, "reason": f"tape_error:{type(e).__name__}"}


def _special_sits_section(as_of: dt.date, events_path: Path = EVENTS_PARQUET) -> Dict[str, Any]:
    try:
        import pandas as pd
        if not events_path.exists():
            return {"events": [], "degraded": True, "reason": "no_events_file"}
        df = pd.read_parquet(events_path)
        if "detected_at" in df.columns:
            df = df[pd.to_datetime(df["detected_at"], errors="coerce").dt.date <= as_of]
        ev = []
        for _, r in df.iterrows():
            ev.append({"event_id": str(r.get("event_id")),
                       "event_class": str(r.get("event_class")),
                       "ticker": str(r.get("primary_ticker")),
                       "file_date": str(r.get("file_date"))[:10],
                       "issuer": str(r.get("issuer", ""))[:120]})
        ev.sort(key=lambda x: (x["file_date"], x["event_id"]))
        return {"events": ev[:50], "degraded": False}
    except Exception as e:   # noqa: BLE001
        return {"events": [], "degraded": True, "reason": f"events_error:{type(e).__name__}"}


def _open_predictions_section(as_of: dt.date, pred_log: Path = PRED_LOG) -> Dict[str, Any]:
    """The analysts' own logged predictions, so the model can revisit them. Read-only;
    fail-open.

    T-412 (reviewer B1): this is part of the bundle behind the note account 3 TRADES on,
    so its contents may not change as a side effect of another desk coming alive. The log
    it reads also receives the event interpreter's predictions; once that desk has a feed
    (~25 calls a day) they filled all 50 places and pushed every one of the analyst's own
    out. Only analyst rows are admitted, which is exactly what the log held before.

    (Known and deliberately unchanged: no row carries ``resolved``, so every logged row
    counts as open, settled or not. Correcting that would change account 3's input — a
    prompt-track decision, not a plumbing one.)"""
    try:
        if not pred_log.exists():
            return {"open": [], "degraded": False}
        from intelligence.analyst.eval_harness import is_analyst_row
        seen: Dict[str, Dict[str, Any]] = {}
        for line in pred_log.read_text().splitlines():
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if not is_analyst_row(r):
                continue           # another desk's prediction (see the docstring)
            pid = r.get("prediction_id") or r.get("statement")
            seen[pid] = r          # last write wins (resolution overwrites)
        openp = [{"statement": r.get("statement"), "probability": r.get("probability"),
                  "horizon": r.get("horizon")}
                 for r in seen.values() if not r.get("resolved")]
        openp.sort(key=lambda x: str(x.get("statement")))
        return {"open": openp[:50], "degraded": False}
    except Exception as e:   # noqa: BLE001
        return {"open": [], "degraded": True, "reason": f"pred_error:{type(e).__name__}"}


def build_bundle(as_of, *, portfolios: Optional[Dict[str, Dict[str, float]]] = None,
                 watchlist: Optional[List[str]] = None, event_state: Optional[str] = None,
                 load_panel=None) -> Dict[str, Any]:
    """Assemble the full, deterministic, secret-free input bundle for ``as_of``.
    ``portfolios`` = {account_label: {symbol: weight}}; ``watchlist`` extra
    symbols to pull news for; ``event_state`` the T-291 axis string (context)."""
    as_of = dt.date.fromisoformat(str(as_of)) if not isinstance(as_of, dt.date) else as_of
    portfolios = portfolios or {}
    held = sorted({s for h in portfolios.values() for s in (h or {})})
    symbols = sorted(set(held) | {s.upper() for s in (watchlist or [])})

    bundle = {
        # v2 = T-331bc input repair: + market_tape (ticker-agnostic broad slice).
        # v3 = T-442: the `news` section works (v2's raised on every cloud run) and is
        # the newest items, at most NEWS_MAX_AGE_DAYS old. No other section changed; the
        # version exists so a bundle either side of the boundary is identifiable from its
        # own bytes.
        "bundle_version": "analyst_input/v3",
        "as_of": as_of.isoformat(),
        "event_state": event_state,               # context only (T-291/T-233)
        "portfolios": _portfolio_section(portfolios),
        "watchlist": sorted({s.upper() for s in (watchlist or [])}),
        "news": _news_section(as_of, symbols, load_panel=load_panel),
        "market_tape": _market_tape_section(as_of, load_panel=load_panel),
        "special_situations": _special_sits_section(as_of),
        "open_predictions": _open_predictions_section(as_of),
    }
    return _scrub(bundle)          # final belt-and-braces secret scrub


def degraded_sections(bundle: Dict[str, Any]) -> Dict[str, str]:
    """{section: reason} for every bundle section that says it is broken. Archived with the raw
    reply and printed by the daily run: the news section said so for four months, only to the
    model (T-442)."""
    return {k: str(v.get("reason") or "unspecified") for k, v in sorted(bundle.items())
            if isinstance(v, dict) and v.get("degraded")}


def canonical_json(bundle: Dict[str, Any]) -> str:
    """Stable serialization: sorted keys, no whitespace drift → identical bytes
    for identical inputs (the SHA-256 basis)."""
    return json.dumps(bundle, sort_keys=True, separators=(",", ":"), default=str)


def bundle_sha256(bundle: Dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json(bundle).encode("utf-8")).hexdigest()
