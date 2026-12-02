"""intelligence/analyst/fleet_scoring.py
=========================================
A/T-323 — the FLEET scoreboard: constrained vs agentic A/B, the P2.6 disagreement
channel, and the one-table fleet summary.

Implements EXACTLY the gates pre-stated in
`docs/Audit/fleet_scoring_gates_t323_2026_07_28.md` — written BEFORE the first
agentic note and BEFORE any disagreement data existed. Thresholds here are frozen
copies of that doc; changing one is a NEW pre-registration, not an edit.

Every source is scored by the SAME machinery (eval_harness) — no source gets a
bespoke metric. Scoring is NOT authorization: the G0/G1 ladder remains the
real-money gate (this module never promotes anything).
"""
from __future__ import annotations

from typing import Any, Optional

from intelligence.analyst.eval_harness import (
    EVAL_METHOD_VERSION, _block_boot_ci_low, _date_problem, _days, _g1_pool,
    _note_date_bound, _recalibrate_inplace, _require_recalibrated, summarize,
)

# T-426: verdicts that never declare a winner. A tie, an unplaceable row, or too few
# independent windows all keep the constrained source.
INCONCLUSIVE_UNPLACEABLE = "INCONCLUSIVE_UNPLACEABLE_ROWS"
INCONCLUSIVE_WINDOWS = "INCONCLUSIVE_INSUFFICIENT_WINDOWS"

# ── frozen thresholds (copies of the pre-stated doc; do NOT tune) ──────────────
MIN_PAIRS_AB = 50            # §1.2 minimum eligible pairs for an A/B verdict
MIN_PAIRS_DISAGREE = 30      # §2.2 Q1 minimum HIGH-divergence pairs
MIN_OBS_VOL = 60             # §2.2 Q2 minimum observations
DIVERGENCE_MID = 0.15        # §2.1 bucket edges
DIVERGENCE_HIGH = 0.35
DRIFT_FLOOR = 0.50           # §1.4 eligible pairs must be >=50% of the smaller pool
MDD_TOLERANCE_PP = 5.0       # §1.3 book clears iff MaxDD <= twin + 5pp


def source_of(rec: dict) -> str:
    """Fleet source id for a resolution record. Explicit `source` wins; else inferred
    from the record's shape (event ledger records carry `event:` categories)."""
    s = rec.get("source") or rec.get("fleet_source")
    if s:
        return str(s)
    if str(rec.get("category", "")).startswith("event:"):
        return "event_interpreter"
    return "analyst_constrained"


def _key(rec: dict) -> Optional[tuple]:
    """§1.1 matched-question key: same resolver type + TARGET + resolution date.
    None when the record can't form a comparable key."""
    r = rec.get("resolver") or {}
    t = r.get("type")
    if not t:
        return None
    target = (r.get("symbol") or r.get("event_id")
              or (f"{r.get('symbol_a')}|{r.get('symbol_b')}" if r.get("symbol_a") else None))
    when = r.get("by_date") or r.get("end_date")
    if not target or not when:
        return None
    return (t, target, when)


def matched_pairs(recs_a: list[dict], recs_b: list[dict]) -> list[tuple[dict, dict]]:
    """§1.1 eligible pairs: same question, BOTH resolvable (fail-closed symmetric)."""
    def index(rs):
        out = {}
        for r in rs:
            if not r.get("resolvable") or r.get("probability") is None or r.get("outcome") is None:
                continue
            k = _key(r)
            if k and k not in out:          # first commitment per question
                out[k] = r
        return out
    ia, ib = index(recs_a), index(recs_b)
    return [(ia[k], ib[k]) for k in sorted(set(ia) & set(ib), key=str)]


def _pair_days(a: dict, b: dict) -> tuple:
    """A pair's window: from the EARLIER of its two note days to the LATER of its two
    resolve days (the conservative span; matched questions share a resolve date)."""
    (na, ra), (nb, rb) = _days(a), _days(b)
    return min(na, nb), max(ra, rb)


def _paired_brier_diff(pairs: list[tuple[dict, dict]], use_recal: bool = False,
                       min_pairs: int = MIN_PAIRS_AB) -> Optional[dict]:
    """Paired Brier differential (A − B). Positive diff = B better (B's Brier lower). Gimme
    exclusion applies via the baselines when present.

    T-426 (R4): the two-sided bound is ``eval_harness._note_date_bound`` — the same gate and
    resampler as the G1 block, not a copy. Clusters are the pairs' note days (the earlier of
    the two), H the longest pair window in business days. Below the pre-registered
    K >= 8 x L threshold there is no bound: ``diff_ci_low`` / ``diff_ci_high`` are None,
    ``ci_none_reason`` says why, and the verdict is INCONCLUSIVE_INSUFFICIENT_WINDOWS. A
    bound that is computed has UNMEASURED coverage. (It was a per-pair bootstrap in
    resolve-date order, which treats same-window pairs as independent.)

    A pair with a row whose dates cannot be read has no cluster: the result is
    INCONCLUSIVE_UNPLACEABLE_ROWS with the count, never a bound over the rest. With
    ``use_recal`` a row that was never recalibrated RAISES (it used to be scored on its
    raw probability without a word)."""
    def p(r):
        return r["_recal_prob"] if use_recal else r["probability"]
    usable = []
    for a, b in pairs:
        ba, bb_ = a.get("baseline_implied"), b.get("baseline_implied")
        for base in (ba, bb_):                      # §1.2 gimme exclusion
            if base is not None and not (0.1 <= float(base) <= 0.9):
                break
        else:
            usable.append((a, b))
    usable.sort(key=lambda ab: (ab[0].get("resolve_date") or "", str(ab[0].get("prediction_id"))))
    if len(usable) < min_pairs:
        return {"n_pairs": len(usable), "verdict": "INSUFFICIENT",
                "min_required": min_pairs, "clears": False}
    n_unplaceable = sum(1 for a, b in usable if _date_problem(a) or _date_problem(b))
    if n_unplaceable:
        return {"n_pairs": len(usable), "n_unplaceable_pairs": n_unplaceable,
                "verdict": INCONCLUSIVE_UNPLACEABLE,
                "reason": f"{n_unplaceable} pair(s) hold a row with an unreadable note or "
                          f"resolve date; no bound over the rest", "clears": False}
    if use_recal:
        _require_recalibrated([r for ab in usable for r in ab], "fleet A/B")
    d = [((p(a) - a["outcome"]) ** 2) - ((p(b) - b["outcome"]) ** 2) for a, b in usable]
    mean = sum(d) / len(d)
    windows = [_pair_days(a, b) for a, b in usable]
    notes, resolves = [n for n, _ in windows], [r for _, r in windows]
    lo = _note_date_bound(d, notes, resolves)
    meta = {"n_clusters": lo.n_clusters, "max_horizon_bdays": lo.max_horizon_bdays,
            "ci_block_len": lo.block_len}
    if lo.ci_low is None:
        return {"n_pairs": len(usable), "mean_diff_a_minus_b": round(mean, 5),
                "diff_ci_low": None, "diff_ci_high": None, "ci_none_reason": lo.none_reason,
                **meta, "verdict": INCONCLUSIVE_WINDOWS, "clears": False}
    ci_low = lo.ci_low
    ci_high = -_note_date_bound([-x for x in d], notes, resolves).ci_low   # two-sided
    if ci_low > 0:
        verdict = "B_WINS"          # B's Brier lower by a margin excluding zero
    elif ci_high < 0:
        verdict = "A_WINS"
    else:
        verdict = "NO_DIFFERENCE_PROVEN"
    return {"n_pairs": len(usable), "mean_diff_a_minus_b": round(mean, 5),
            "diff_ci_low": round(ci_low, 5), "diff_ci_high": round(ci_high, 5),
            "ci_none_reason": None, **meta,
            "verdict": verdict, "clears": verdict in ("A_WINS", "B_WINS")}


def _spans_boundary(rows: list[dict]) -> bool:
    try:
        from intelligence.analyst.information_cohorts import spans_a_boundary
        return spans_a_boundary(rows)
    except Exception:            # noqa: BLE001
        return False


def _cohort_caveat(source: str, era: str):
    try:
        from intelligence.analyst.information_cohorts import cohort_caveat
        return cohort_caveat(source, era)
    except Exception:            # noqa: BLE001
        return None


def _cohort_counts(rows: list[dict]) -> dict:
    try:
        from intelligence.analyst.information_cohorts import cohort_counts
        return cohort_counts(rows)
    except Exception:            # noqa: BLE001
        return {}


def ab_constrained_vs_agentic(constrained: list[dict], agentic: list[dict]) -> dict:
    """§1 the A/B. Two-sided; a TIE keeps the constrained source (less surface, less
    cost) — absence of evidence never promotes the more complex system.

    T-426 (R3): the pairs are built from each arm's G1 pool (``eval_harness._g1_pool``), so
    every paired row has readable dates and a point-in-time ``_recal_prob``. A row whose
    note or resolve date cannot be read is dropped from its arm — and with it the question,
    from both arms — and counted (``n_excluded_bad_date`` per arm, ``pairs_lost_bad_date``).
    ANY such drop makes the verdict INCONCLUSIVE_UNPLACEABLE_ROWS with an
    ``unplaceable_reason``: before this, the dropped row silently fell back to its raw
    probability in the recalibrated A/B and moved the result with no flag.

    Under any INCONCLUSIVE verdict, ``raw`` and ``recalibrated`` keep their numbers and
    their own verdicts but carry ``clears: False`` and ``overridden_by`` (round 3)."""
    pool_c, ex_c = _g1_pool(constrained)
    pool_a, ex_a = _g1_pool(agentic)
    n_excluded = {"constrained": sum(ex_c.values()), "agentic": sum(ex_a.values())}
    pairs = matched_pairs(pool_c, pool_a)
    pairs_lost = len(matched_pairs(constrained, agentic)) - len(pairs)
    smaller = min(len([r for r in constrained if r.get("resolvable")]),
                  len([r for r in agentic if r.get("resolvable")]))
    drifted = bool(smaller and len(pairs) < DRIFT_FLOOR * smaller)
    # point-in-time recalibration is fit per SOURCE on its own history (never pooled)
    _recalibrate_inplace(pool_c)
    _recalibrate_inplace(pool_a)
    raw = _paired_brier_diff(pairs)
    recal = _paired_brier_diff(pairs, use_recal=True)
    verdict = raw.get("verdict")
    if drifted:
        verdict = "INCONCLUSIVE_DRIFTED_SETS"           # §1.4 hard override
    # T-350 — INFORMATION-SET boundary override. The agentic arm was PRICE-BLIND from
    # deploy (query_prices returned []) while its prompt_version never changed, so a
    # pooled aggregate would average a blinded era with a fed one and call it "the
    # agentic arm". A comparison that straddles such a boundary is not a weak result,
    # it is an INVALID one — the arms did not see the same world. Same rule as the
    # later-of-two-dates condition, applied to information instead of time.
    spanned = _spans_boundary(constrained) or _spans_boundary(agentic)
    if spanned:
        verdict = "INCONCLUSIVE_SPANS_INFORMATION_BOUNDARY"
    unplaceable_reason = None
    if n_excluded["constrained"] or n_excluded["agentic"]:
        # T-426 (R3): last, so nothing below can read as a result over a silently thinned set
        verdict = INCONCLUSIVE_UNPLACEABLE
        unplaceable_reason = (f"rows with an unreadable note or resolve date dropped: "
                              f"constrained {n_excluded['constrained']} {ex_c}, agentic "
                              f"{n_excluded['agentic']} {ex_a}; {pairs_lost} pair(s) lost")
    if str(verdict).startswith("INCONCLUSIVE"):
        # T-426 round 3: an INCONCLUSIVE verdict (drift, an information boundary, a dropped
        # row, too few windows) is not undone by a sub-result that "wins" — the sub-results
        # keep their numbers and their own verdict, but clear nothing and name the override.
        for sub in (raw, recal):
            sub["clears"] = False
            sub["overridden_by"] = verdict
    tie_break = ("keep_constrained (tie → less attack surface + cost)"
                 if verdict in ("NO_DIFFERENCE_PROVEN", "INSUFFICIENT",
                                "INCONCLUSIVE_DRIFTED_SETS",
                                "INCONCLUSIVE_SPANS_INFORMATION_BOUNDARY",
                                INCONCLUSIVE_UNPLACEABLE, INCONCLUSIVE_WINDOWS)
                 else None)
    return {"eligible_pairs": len(pairs), "smaller_pool": smaller,
            "question_set_drifted": drifted, "raw": raw, "recalibrated": recal,
            "n_excluded_bad_date": n_excluded,
            "excluded_bad_date_reasons": {"constrained": ex_c, "agentic": ex_a},
            "pairs_lost_bad_date": pairs_lost, "unplaceable_reason": unplaceable_reason,
            "spans_information_boundary": spanned,
            "information_cohorts": _cohort_counts(constrained + agentic),
            "verdict": verdict, "tie_break": tie_break,
            "note": "A=constrained, B=agentic; positive mean_diff ⇒ agentic better"}


def ab_by_information_cohort(constrained: list[dict], agentic: list[dict],
                             boundary_source: str = "analyst_agentic") -> dict:
    """T-352 — the A/B run WITHIN each information cohort, separately.

    The pooled comparison correctly refuses once the record straddles a boundary
    (INCONCLUSIVE_SPANS_INFORMATION_BOUNDARY), but a guard that refuses without offering
    the VALID alternative is half a feature: left alone the A/B reads INCONCLUSIVE
    forever, and the natural wrong response months later is to weaken the guard. This is
    the supported path — one comparison per era, each with its own n and verdict.

    ★ The blinded era's result answers a DIFFERENT QUESTION and is labelled as such:
    "constrained vs PRICE-BLIND agentic" is not "the A/B", and must never be quoted as
    the arm comparison. An era whose agentic arm was blinded cannot tell you whether the
    agentic DESIGN is better — only what a blinded version of it did.
    """
    # The era is a property of the COMPARISON, not of a single row. Only the arm whose
    # information set changed carries labels (the agentic arm); the constrained arm has
    # no declared boundary, so bucketing each row by its OWN label would put the two arms
    # in different buckets and yield ZERO pairs in every era — a comparison that can never
    # run. Both arms are therefore bucketed by DATE against the boundary-carrying source.
    def era_of(r: dict) -> str:
        try:
            from intelligence.analyst.information_cohorts import cohort_for
            c = cohort_for(boundary_source, r.get("note_date", ""))
        except Exception:                     # noqa: BLE001
            c = None
        return c or r.get("information_cohort") or "unsegmented"

    eras: dict[str, dict] = {}
    for r in list(constrained) + list(agentic):
        eras.setdefault(era_of(r), {"constrained": [], "agentic": []})
    for r in constrained:
        eras[era_of(r)]["constrained"].append(r)
    for r in agentic:
        eras[era_of(r)]["agentic"].append(r)

    out: dict[str, Any] = {}
    for era, arms in sorted(eras.items()):
        res = ab_constrained_vs_agentic(arms["constrained"], arms["agentic"])
        res["information_cohort"] = era
        # the blinded era answers a different question — say so IN the result, so a
        # reader who sees only this block cannot mistake it for the arm comparison
        if "blind" in era.lower():
            res["question_answered"] = (
                "constrained vs PRICE-BLIND agentic — NOT a comparison of the agentic "
                "DESIGN. The agentic arm could not see prices in this era; this can only "
                "say what a blinded version did, never whether the design is better.")
            res["quotable_as_the_AB"] = False
        elif era == "unsegmented":
            res["question_answered"] = "rows with no declared information boundary"
            res["quotable_as_the_AB"] = True
        else:
            res["question_answered"] = f"constrained vs agentic, both in the {era} era"
            res["quotable_as_the_AB"] = True
        # T-355: a label says WHEN an era starts; a caveat says what it is WORTH. Carry
        # it with the numbers so a reader who gets only this block meets it too.
        cav = _cohort_caveat(boundary_source, era)
        if cav:
            res["treatment_caveat"] = cav
        out[era] = res
    return {"by_cohort": out,
            "note": ("Per-era comparisons. The POOLED A/B still refuses to straddle a "
                     "boundary — that refusal is correct; this is how you get a valid "
                     "read instead of weakening it.")}


def book_vs_twin(book: dict) -> Optional[dict]:
    """§1.3 directional: a book clears iff Δwealth ci_low > 0 vs its 60/40 twin AND
    MaxDD ≤ twin + 5pp. `book` carries daily paired returns when available."""
    if not book:
        return None
    d = book.get("daily_excess_vs_twin")              # list[float], book_ret − twin_ret
    ci_low = _block_boot_ci_low(list(d)) if d and len(d) >= 20 else None
    mdd, tmdd = book.get("maxdd_pct"), book.get("twin_maxdd_pct")
    mdd_ok = (mdd is not None and tmdd is not None and abs(mdd) <= abs(tmdd) + MDD_TOLERANCE_PP)
    return {"n_days": book.get("n_days"), "book_nav": book.get("book_nav"),
            "twin_nav": book.get("twin_nav"),
            "delta_vs_twin_ci_low": round(ci_low, 6) if ci_low is not None else None,
            "maxdd_pct": mdd, "twin_maxdd_pct": tmdd, "maxdd_within_tolerance": mdd_ok,
            "clears": bool(ci_low is not None and ci_low > 0 and mdd_ok)}


# ── §2 the disagreement channel (P2.6) ────────────────────────────────────────
def _bucket(div: float) -> str:
    return "LOW" if div < DIVERGENCE_MID else ("MID" if div < DIVERGENCE_HIGH else "HIGH")


def disagreement_channel(model_a: list[dict], model_b: list[dict],
                         realized_abs_move: Optional[dict[str, float]] = None) -> dict:
    """§2 Q1/Q2/Q3, pre-stated. Q1: does a side win systematically on HIGH divergence?
    Q2: is divergence informative of realized volatility? Q3: is the simple ensemble
    better than either? Honest priors (doc): Q1 NULL, Q2 LOW-MED, Q3 MED-HIGH."""
    pairs = matched_pairs(model_a, model_b)
    rows = [{"pair": (a, b), "div": abs(a["probability"] - b["probability"]),
             "bucket": _bucket(abs(a["probability"] - b["probability"]))} for a, b in pairs]
    high = [r["pair"] for r in rows if r["bucket"] == "HIGH"]

    q1 = _paired_brier_diff(high, min_pairs=MIN_PAIRS_DISAGREE)
    q1["prior"] = "NULL (two RLHF models on the same bundle are highly correlated)"

    # Q2 — divergence vs realized |move| (rank correlation, block-bootstrap ci_low)
    q2: dict[str, Any] = {"n": 0, "clears": False, "verdict": "INSUFFICIENT",
                          "prior": "LOW-MEDIUM"}
    if realized_abs_move:
        obs = [(r["div"], realized_abs_move.get(str((r["pair"][0].get("resolver") or {}).get("symbol"))))
               for r in rows]
        obs = [(d, m) for d, m in obs if m is not None]
        if len(obs) >= MIN_OBS_VOL:
            n = len(obs)
            rd = {v: i for i, v in enumerate(sorted(d for d, _ in obs))}
            rm = {v: i for i, v in enumerate(sorted(m for _, m in obs))}
            prod = [(rd[d] - (n - 1) / 2) * (rm[m] - (n - 1) / 2) for d, m in obs]
            ci_low = _block_boot_ci_low(prod)
            q2 = {"n": n, "mean_rank_product": round(sum(prod) / n, 4),
                  "ci_low": round(ci_low, 4), "clears": bool(ci_low > 0),
                  "verdict": "DIVERGENCE_PREDICTS_VOL" if ci_low > 0 else "NULL",
                  "prior": "LOW-MEDIUM"}

    # Q3 — the simple ensemble as a third virtual source
    ens = [{**a, "prediction_id": f"ens::{a.get('prediction_id')}",
            "probability": (a["probability"] + b["probability"]) / 2.0} for a, b in pairs]
    q3 = {"vs_a": _paired_brier_diff([(a, e) for (a, _), e in zip(pairs, ens)]),
          "vs_b": _paired_brier_diff([(b, e) for (_, b), e in zip(pairs, ens)]),
          "prior": "MEDIUM-HIGH (averaging correlated-but-imperfect forecasters usually wins)"}

    return {"n_matched": len(pairs),
            "buckets": {b: sum(1 for r in rows if r["bucket"] == b) for b in ("LOW", "MID", "HIGH")},
            "q1_side_wins_on_disagreement": q1, "q2_divergence_predicts_vol": q2,
            "q3_ensemble": q3}


# ── T-323 RIDER: the thesis desk as the FOURTH fleet source (skew-aware) ──────
def thesis_block(outcomes: list, *, by_origin: bool = True) -> Optional[dict]:
    """Score D/T-324's thesis desk on ITS OWN honest metric, then place it in the
    fleet table. Brier alone is the WRONG metric for thematic returns (rare-large
    wins): a 1-in-5 hit rate with 6× winners is a GOOD record and Brier calls it a
    failure. REPOINT, don't rebuild — `intelligence/thesis_desk/thesis_scoring.py`
    already implements exactly the rider's requirement (hit-rate × payoff + the
    block-bootstrapped log-wealth ratio vs the matched-window twin, ci_low > 0,
    per-theme). We consume it UNCHANGED and add the ORIGIN SYMMETRY: the user's own
    seeded theses are scored by the SAME standard as the machine's — that symmetry
    is the product, so it must be visible, not implicit.

    `outcomes` is a list of thesis_scoring.ThesisOutcome (resolved theses).
    """
    try:
        from intelligence.thesis_desk import thesis_scoring as ts
    except Exception:                                   # desk absent → fail-closed, no fabricated score
        return None
    if not outcomes:
        return {"n": 0, "note": "no resolved theses yet"}

    def _score(subset) -> dict:
        return {"payoff_profile": ts.payoff_profile(subset),      # hit-rate, mean win/loss, ratio
                "log_wealth_vs_twin": ts.bootstrap_log_wealth_ci(subset),  # the skew-aware headline
                "brier": ts.brier(subset),                        # calibration, reported ALONGSIDE
                "by_theme": ts.by_theme(subset)}

    out = {"all": _score(outcomes),
           "metric_note": ("skew-aware: the log-wealth ratio vs twin is the HEADLINE "
                           "(a 1-in-5 hit rate with large winners reads correctly); Brier is "
                           "reported beside it as calibration, never as the verdict")}
    if by_origin:
        # the symmetry: user-seeded and machine theses on the SAME standard, shown side by side
        out["by_origin"] = {
            o: _score([x for x in outcomes if getattr(x, "origin", None) == o])
            for o in ("machine", "user_seeded")
            if any(getattr(x, "origin", None) == o for x in outcomes)
        }
    return out


# ── §3 the fleet table ────────────────────────────────────────────────────────
def fleet_table(records: list[dict], books: Optional[dict[str, dict]] = None,
                note_counts: Optional[dict[str, dict]] = None,
                thesis_outcomes: Optional[list] = None) -> dict:
    """§3 one table, source × metrics — every source scored by the SAME machinery
    (+ the thesis desk on its own skew-aware metric, per the T-323 rider)."""
    books = books or {}
    note_counts = note_counts or {}
    by_src: dict[str, list[dict]] = {}
    for r in records:
        by_src.setdefault(source_of(r), []).append(r)
    table = {}
    for src, recs in sorted(by_src.items()):
        s = summarize(recs)
        nc = note_counts.get(src, {})
        g1 = s.get("g1_skill", {}) or {}
        vs_impl = (g1.get("vs_market_implied") or {})
        table[src] = {
            "notes": nc.get("notes"), "valid_pct": nc.get("valid_pct"),
            "resolved": s.get("n_resolvable"), "unresolvable": s.get("n_unresolvable"),
            "brier_raw": g1.get("brier_raw", s.get("brier")),
            "brier_recalibrated": g1.get("brier_recalibrated"),     # a diagnostic (T-426)
            "vs_implied_ci_low": vs_impl.get("diff_ci_low"),
            # T-426 (M3): which scoring produced these numbers, and whether it left rows out
            "eval_method_version": EVAL_METHOD_VERSION,
            "n_excluded_bad_date": g1.get("n_excluded_bad_date"),
            "degraded": g1.get("degraded"),
            "book": book_vs_twin(books.get(src)),
        }
        if g1.get("degraded"):
            table[src]["degraded_reason"] = g1.get("degraded_reason")
    out = {"sources": table,
           "posture": "scoring != authorization; the G0/G1 ladder remains the real-money gate"}
    if thesis_outcomes is not None:
        # 4th source, scored on the skew-aware metric (Brier alone would mis-score it)
        out["sources"]["thesis_desk"] = {
            "notes": note_counts.get("thesis_desk", {}).get("notes"),
            "valid_pct": note_counts.get("thesis_desk", {}).get("valid_pct"),
            "resolved": len(thesis_outcomes),
            "brier_raw": None, "brier_recalibrated": None, "vs_implied_ci_low": None,
            "skew_aware": thesis_block(thesis_outcomes),
            "book": book_vs_twin(books.get("thesis_desk")),
        }
    return out
