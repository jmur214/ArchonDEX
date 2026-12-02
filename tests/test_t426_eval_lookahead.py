"""T-426 — the analyst eval's G1 block: point-in-time recalibration and a note-date bound.

Two defects, both in the analyst's favour (docs/State/health_check.md, the [MEDIUM] row on
the eval's "walk-forward" recalibration):

  1. ``_order`` sorted the pool by resolve date and ``_recalibrate_inplace`` fitted each
     row's isotonic map on every row before it. A note's 30-day prediction was therefore
     mapped with outcomes that resolved AFTER the note was written. Now the history of a
     prediction whose note is dated D is every other row resolved STRICTLY before D.
  2. ``_brier_skill`` bootstrapped the differential one prediction at a time. One note's
     several claims are scored on the same days' prices and move together, so the bound
     came out too narrow. Now the unit resampled is the note date.

Round 2 (t426/v2), after a review by execution:

  3. No bound unless the record holds enough independent windows: K note dates >= 8 x L,
     L = max(longest horizon in business days, K^(1/3)) — the director's pre-registered
     rule. Below it ``diff_ci_low`` is None with a ``ci_none_reason``. The real record
     (K = 87, H = 65) is below it.
  4. A G1 block that left rows out for their dates is ``degraded`` and clears nothing.
  5. Fleet scoring builds its A/B pairs from the G1 pool, makes any dropped row
     INCONCLUSIVE, and bounds its paired differential with the same gated function.

The locks: a constructed look-ahead case with the value worked by hand (helper and the real
``run`` entrypoint); a duplicated-date case where the per-prediction bound clears and the
cluster bound does not; the boundary rules (resolving ON the note date, a row's own
outcome, the fit cache); the block length; the window threshold on both sides; rows whose
dates cannot be read are left out, counted and clear nothing; the fleet A/B; and the
summary says which method wrote it.
"""
from __future__ import annotations

import json
import random
from datetime import date

import numpy as np
import pandas as pd
import pytest

from intelligence.analyst import eval_harness as eh
from intelligence.analyst import fleet_scoring as fs

AS_OF = "2026-03-10"


# ── 1. the look-ahead case ──────────────────────────────────────────────────────────────
def _row(pid: str, note: str, resolve: str, p: float, o: int) -> dict:
    return {"prediction_id": pid, "note_date": note, "resolve_date": resolve,
            "probability": p, "outcome": o, "resolvable": True, "category": "price_above"}


def _lookahead_rows() -> list[dict]:
    """42 rows. D = 2026-01-31 is the target's note date.
      H  30 rows, row i written AND resolved on 2026-01-(i+1) (Jan 1 .. Jan 30):
           15 at p 0.3, three of them true  (0.2)
           15 at p 0.7, twelve of them true (0.8)
      S  written Jan 1, resolves ON D (Jan 31); p 0.7, false
      Z  10 rows written Jan 2 .. Jan 11, resolving Feb 1 .. Feb 10 — after D, before the
           target resolves; p 0.7, all false
      T  the target: written D, resolves Mar 2; p 0.7, true

    The target's history under each rule:
      point-in-time (resolved strictly before D):  H           -> 0.7 maps to 12/15 = 0.8
      resolved on or before D (`<=`):              H + S       -> 12/16 = 0.75
      the old rule (rows before it by resolve date): H + S + Z -> 12/26 = 0.4615…
    Every other row has fewer than 30 rows resolved before its note date, so it keeps its
    raw probability: H row i has i, S has 0, Z row j (written Jan j+2) has j+1."""
    h = [(0.3, 1)] * 3 + [(0.3, 0)] * 12 + [(0.7, 1)] * 12 + [(0.7, 0)] * 3
    rows = [_row(f"h{i:02d}", f"2026-01-{i + 1:02d}", f"2026-01-{i + 1:02d}", p, o)
            for i, (p, o) in enumerate(h)]
    rows.append(_row("s", "2026-01-01", "2026-01-31", 0.7, 0))
    rows += [_row(f"z{j}", f"2026-01-{j + 2:02d}", f"2026-02-{j + 1:02d}", 0.7, 0)
             for j in range(10)]
    rows.append(_row("t", "2026-01-31", "2026-03-02", 0.7, 1))
    return rows


def test_the_case_is_a_real_look_ahead_case():
    """The control: the old history really is different and really moves the value. Without
    it, the lock below could pass on a case where the two rules agree."""
    rows = _lookahead_rows()
    by_resolve = sorted(rows, key=lambda r: (r["resolve_date"], r["prediction_id"]))
    old_hist = by_resolve[:by_resolve.index(next(r for r in rows if r["prediction_id"] == "t"))]
    assert len(old_hist) == 41
    assert any(r["resolve_date"] >= "2026-01-31" for r in old_hist)   # known only after D
    old = float(eh._isotonic_fit_predict([r["probability"] for r in old_hist],
                                         [r["outcome"] for r in old_hist], [0.7])[0])
    assert old == pytest.approx(12 / 26, abs=1e-12)


def test_the_target_is_recalibrated_only_from_outcomes_resolved_before_its_note_date():
    """THE LOCK. 0.8 = 12/15 from the thirty rows resolved before D. The old ordering gives
    12/26; reading the row that resolves ON D gives 12/16."""
    ordered = eh._order(_lookahead_rows())
    eh._recalibrate_inplace(ordered)
    by_id = {r["prediction_id"]: r for r in ordered}
    assert by_id["t"]["_recal_prob"] == pytest.approx(0.8, abs=1e-12)
    for pid, r in by_id.items():
        if pid != "t":                                   # fewer than 30 known: raw stands
            assert r["_recal_prob"] == r["probability"], pid


def test_the_result_does_not_depend_on_the_order_rows_arrive_in():
    rows = _lookahead_rows()
    random.Random(4).shuffle(rows)
    eh._recalibrate_inplace(rows)                        # not through _order: any order
    assert {r["prediction_id"]: r["_recal_prob"] for r in rows}["t"] == pytest.approx(0.8)


def test_a_row_is_never_its_own_history_even_when_it_resolves_before_its_note():
    """A row dated after its own resolution (inconsistent, but possible in a log) would fall
    inside its own history under the date rule alone. 0.8 without it; 12/16 = 0.75 with."""
    h = [(0.3, 1)] * 3 + [(0.3, 0)] * 12 + [(0.7, 1)] * 12 + [(0.7, 0)] * 3
    rows = [_row(f"h{i:02d}", f"2026-01-{i + 1:02d}", f"2026-01-{i + 1:02d}", p, o)
            for i, (p, o) in enumerate(h)]
    rows.append(_row("x", "2026-02-10", "2026-02-05", 0.7, 0))
    ordered = eh._order(rows)
    eh._recalibrate_inplace(ordered)
    assert ordered[-1]["prediction_id"] == "x"
    assert ordered[-1]["_recal_prob"] == pytest.approx(0.8, abs=1e-12)


# ── the same case through the real entrypoint ──────────────────────────────────────────
def _notes_and_prices(rows: list[dict]) -> tuple[list[dict], dict[str, pd.Series]]:
    """Each row as a price_above claim on its own symbol: 100 on the note date and 101
    (true) or 99 (false) on the resolve date, judged ≥ 100 at the resolve date's close."""
    notes: dict[str, dict] = {}
    prices: dict[str, pd.Series] = {}
    for r in rows:
        sym = f"X{r['prediction_id'].upper()}"
        close = 101.0 if r["outcome"] else 99.0
        if r["note_date"] == r["resolve_date"]:
            prices[sym] = pd.Series([close], index=pd.to_datetime([r["resolve_date"]]))
        else:
            prices[sym] = pd.Series([100.0, close],
                                    index=pd.to_datetime([r["note_date"], r["resolve_date"]]))
        note = notes.setdefault(r["note_date"], {
            "note_id": f"n:{r['note_date']}", "note_date": r["note_date"], "model_id": "m",
            "prompt_version": "v1", "source": "analyst_constrained", "predictions": []})
        note["predictions"].append({
            "prediction_id": r["prediction_id"], "statement": r["prediction_id"],
            "probability": r["probability"],
            "resolver": {"type": "price_above", "symbol": sym, "level": 100.0,
                         "direction": "above", "by_date": r["resolve_date"],
                         "mode": "terminal"}})
    return list(notes.values()), prices


def _run(tmp_path, notes, prices, as_of: str = AS_OF) -> dict:
    return eh.run(as_of, notes=notes, price_fn=prices.get,
                  event_fn=lambda source, event_id: None, root=tmp_path)


def test_the_daily_run_scores_the_target_point_in_time(tmp_path):
    """Through ``run``, the summary's own path, by hand. Raw squared errors:
      H 2.55 + 2.55,  S 0.49,  Z 10 x 0.49 = 4.90,  T (0.7-1)^2 = 0.09   -> 10.58 / 42
    Recalibrated: only T moves, 0.7 -> 0.8: (0.8-1)^2 = 0.04             -> 10.53 / 42
    vs base rate (16 of 42 true, a constant 16/42): baseline Brier = (16/42)(26/42).
    (The old rule recalibrated S and every Z row as well, and T to 12/26.)"""
    notes, prices = _notes_and_prices(_lookahead_rows())
    summ = _run(tmp_path, notes, prices)
    log = eh._load_log(tmp_path / eh.PRED_LOG_REL)
    assert len(log) == 42 and all(r["resolvable"] for r in log)
    assert sorted((r["prediction_id"], r["outcome"]) for r in log) == sorted(
        (r["prediction_id"], r["outcome"]) for r in _lookahead_rows())
    on_disk = json.loads((tmp_path / eh.SUMMARY_REL).read_text())
    assert on_disk == summ
    assert on_disk["eval_method_version"] == eh.EVAL_METHOD_VERSION == "t426/v2"
    g1 = on_disk["g1_skill"]
    assert g1["brier_raw"] == pytest.approx(10.58 / 42, abs=1e-6)
    assert g1["brier_recalibrated"] == pytest.approx(10.53 / 42, abs=1e-5)
    assert g1["n_excluded_bad_date"] == 0 and g1["excluded_bad_date_reasons"] == {}
    assert g1["degraded"] is False and g1["degraded_reason"] is None
    rb = g1["recalibrated"]["vs_base_rate"]
    assert rb["n"] == 42 and rb["n_clusters"] == 31                  # Jan 1 .. Jan 31
    # S spans Thu 1 Jan -> Sat 31 Jan: 22 weekdays. 31 note dates < 8 x 22: no bound.
    assert rb["max_horizon_bdays"] == 22 and rb["ci_block_len"] == 22
    assert rb["diff_ci_low"] is None and rb["clears"] is False
    assert rb["ci_none_reason"].startswith("insufficient independent windows: K=31 < 8×22=176")
    assert rb["brier_model"] == pytest.approx(10.53 / 42, abs=1e-5)
    assert rb["brier_baseline"] == pytest.approx(16 * 26 / 42 ** 2, abs=1e-5)
    assert rb["mean_brier_diff"] == pytest.approx(16 * 26 / 42 ** 2 - 10.53 / 42, abs=1e-5)
    raw = g1["vs_base_rate"]
    assert raw["mean_brier_diff"] == pytest.approx(16 * 26 / 42 ** 2 - 10.58 / 42, abs=1e-5)
    assert g1["vs_market_implied"] is None and g1["vs_persistence"] is None   # no baselines


# ── 2. the bound: the note date is the unit ────────────────────────────────────────────
def _duplicated_dates(spread: bool = False) -> list[dict]:
    """24 note dates, 20 claims each (480 rows). Every claim in a note shares its
    probability and outcome, as claims scored on the same days' prices tend to. Outcome
    alternates by note (base rate 0.5). 21 notes are right (p 0.7 / 0.3: differential
    0.25 - 0.09 = 0.16 each); notes 3, 11 and 17 are wrong the confident way (p 0.9 / 0.1:
    0.25 - 0.81 = -0.56). Mean (21 x 0.16 - 3 x 0.56) / 24 = 0.07.

    By default every claim resolves on its note's day (H = 0). With ``spread`` claim j
    resolves j business days later (H = 19), so in resolve-date order one note's claims are
    scattered among the others' — and the windows overlap."""
    days = pd.bdate_range("2026-03-02", periods=60)
    rows = []
    for k in range(24):
        o = k % 2
        p = (0.1 if o else 0.9) if k in (3, 11, 17) else (0.7 if o else 0.3)
        for j in range(20):
            rows.append(_row(f"k{k:02d}j{j:02d}", days[k].date().isoformat(),
                             days[k + (j if spread else 0)].date().isoformat(), p, o))
    return rows


def _diffs(rows: list[dict]) -> list[float]:
    base = sum(r["outcome"] for r in rows) / len(rows)
    return [(base - r["outcome"]) ** 2 - (r["probability"] - r["outcome"]) ** 2 for r in rows]


def test_the_bound_resamples_note_dates_and_is_wider_than_the_per_prediction_one():
    """THE LOCK. Same-day claims (H = 0), K = 24 >= 8 x 3, so a bound is computed. The
    per-prediction bound sits above zero and would have CLEARED; the note-date bound does
    not."""
    rows = _duplicated_dates()
    s = eh._brier_skill(rows, "base_rate")
    assert (s["n"], s["n_clusters"], s["max_horizon_bdays"], s["ci_block_len"]) == (480, 24, 0, 3)
    assert s["mean_brier_diff"] == pytest.approx(0.07, abs=1e-9)
    in_note_order = eh._order(rows)
    per_note = eh._block_boot_ci_low(_diffs(in_note_order))
    assert per_note > 0                                    # one claim at a time: "clears"
    assert s["diff_ci_low"] is not None and s["diff_ci_low"] < 0 < per_note
    assert s["clears"] is False and s["ci_none_reason"] is None
    cluster = eh._cluster_block_boot_ci_low(_diffs(in_note_order),
                                            [r["note_date"] for r in in_note_order], block=3)
    assert s["diff_ci_low"] == pytest.approx(cluster, abs=1e-5)


def test_overlapping_windows_give_no_bound_where_one_claim_at_a_time_would_clear():
    """The same claims with horizons up to 19 business days: 24 note dates cannot hold 8
    non-overlapping 19-day windows. The old per-prediction bound (resolve order) clears."""
    rows = _duplicated_dates(spread=True)
    s = eh._brier_skill(rows, "base_rate")
    in_resolve_order = sorted(rows, key=lambda r: (r["resolve_date"], r["prediction_id"]))
    assert eh._block_boot_ci_low(_diffs(in_resolve_order)) > 0
    assert (s["n_clusters"], s["max_horizon_bdays"]) == (24, 19)
    assert s["diff_ci_low"] is None and s["clears"] is False
    assert s["ci_none_reason"].startswith("insufficient independent windows: K=24 < 8×19=152")


def test_the_bound_by_hand_on_two_note_dates():
    """Two clusters: A one claim at -0.1, B nine at +0.1. L = 1, two draws of one cluster
    each: (A,A) mean -0.1 a quarter of the time, so the 2.5 % draw is -0.1 exactly. A mixed
    draw's mean is the SUM over its claims / their COUNT: (-0.1 + 0.9) / 10 = 0.08 (the mean
    of the two cluster means would be 0.0)."""
    d = [-0.1] + [0.1] * 9
    c = [date(2026, 3, 2)] + [date(2026, 3, 3)] * 9
    assert eh._cluster_block_boot_ci_low(d, c) == pytest.approx(-0.1, abs=1e-15)
    seed = next(s for s in range(100)
                if len({(rng := random.Random(s)).randrange(0, 2), rng.randrange(0, 2)}) == 2)
    one = eh._cluster_block_boot_ci_low(d, c, seed=seed, n_iter=1)
    assert one == pytest.approx(0.08, abs=1e-15)


def test_the_bound_is_deterministic_and_ignores_input_order():
    rows = _duplicated_dates()
    d, c = _diffs(rows), [r["note_date"] for r in rows]
    a = eh._cluster_block_boot_ci_low(d, c)
    assert eh._cluster_block_boot_ci_low(d, c) == a
    pairs = list(zip(d, c))
    random.Random(9).shuffle(pairs)
    assert eh._cluster_block_boot_ci_low([x for x, _ in pairs], [k for _, k in pairs]) == a


def test_one_note_date_has_no_bound_and_does_not_clear():
    """Every claim from one note: no between-date variation to resample. The one-cluster
    'bound' would be the mean itself (0.16 here, a pass); it is None, and clears is False."""
    rows = [_row(f"r{i}", "2026-03-02", f"2026-03-{3 + i:02d}", 0.7 if i % 2 else 0.3, i % 2)
            for i in range(10)]
    s = eh._brier_skill(rows, "base_rate")
    assert s["n"] == 10 and s["n_clusters"] == 1
    assert s["mean_brier_diff"] == pytest.approx(0.16, abs=1e-9)
    assert s["diff_ci_low"] is None and s["clears"] is False
    assert s["ci_none_reason"].startswith("one note date (K=1)")
    assert eh._cluster_block_boot_ci_low([0.1, 0.2], ["a", "a"]) is None


def test_the_bound_refuses_a_non_finite_value_or_a_length_mismatch():
    with pytest.raises(ValueError, match="non-finite"):
        eh._cluster_block_boot_ci_low([0.1, float("nan")], ["a", "b"])
    with pytest.raises(ValueError, match="cluster key"):
        eh._cluster_block_boot_ci_low([0.1, 0.2], ["a"])


# ── 3. a row whose dates cannot be read ────────────────────────────────────────────────
@pytest.mark.parametrize("field,value,reason", [
    ("note_date", None, "note_date_missing"),
    ("note_date", "", "note_date_missing"),
    ("note_date", "  ", "note_date_missing"),
    ("note_date", "2026-02-30", "note_date_unparseable"),
    ("note_date", "2026", "note_date_unparseable"),           # pd.Timestamp reads 1 January
    ("note_date", "20260302", "note_date_unparseable"),
    ("note_date", 20260302, "note_date_unparseable"),
    ("note_date", "soon", "note_date_unparseable"),
    ("resolve_date", None, "resolve_date_missing"),
    ("resolve_date", "2026-13-01", "resolve_date_unparseable"),
])
def test_a_row_with_a_bad_date_is_left_out_and_counted(field, value, reason):
    good = _duplicated_dates()[:40]
    bad = _row("bad", "2026-03-02", "2026-03-03", 0.9, 0)
    if value is None:
        del bad[field]
    else:
        bad[field] = value
    pool, excluded = eh._g1_pool(good + [bad])
    assert excluded == {reason: 1}
    assert [r["prediction_id"] for r in pool] == [r["prediction_id"] for r in eh._order(good)]
    block = eh._g1_block(good + [bad])
    assert block["n_excluded_bad_date"] == 1 and block["excluded_bad_date_reasons"] == {reason: 1}
    assert block["degraded"] is True and reason in block["degraded_reason"]
    clean = eh._g1_block(good)["vs_base_rate"]
    got = block["vs_base_rate"]
    assert {k: got[k] for k in clean} == {**clean, "clears": False}   # not scored; no clears
    with pytest.raises(ValueError, match=reason):
        eh._recalibrate_inplace([bad])                   # the helper never guesses a history


def test_a_date_with_a_time_reads_as_its_day():
    assert eh._iso_day("2026-03-02T09:45:00") == date(2026, 3, 2)
    assert eh._iso_day("2026-03-02 09:45") == date(2026, 3, 2)
    assert eh._iso_day("2026-03-02T09:45:00.5-05:00") == date(2026, 3, 2)
    assert eh._iso_day("2026-03-02") == date(2026, 3, 2)
    for junk in ("2026-03-02x", "2026-03-02 soon", "2026-03-02T", " 2026-03-02", "2026-3-2"):
        assert eh._iso_day(junk) is None, junk


def test_the_daily_run_counts_a_note_without_a_date(tmp_path):
    """A note with no note_date is logged with note_date "" (``_run``'s own default). The
    row resolves and counts in the top-level totals; the G1 block leaves it out and says so."""
    notes, prices = _notes_and_prices(_lookahead_rows())
    prices["XNODATE"] = pd.Series([101.0], index=pd.to_datetime(["2026-03-02"]))
    notes.append({"note_id": "n:nodate", "model_id": "m", "prompt_version": "v1",
                  "source": "analyst_constrained", "predictions": [{
                      "prediction_id": "nodate", "statement": "nodate", "probability": 0.9,
                      "resolver": {"type": "price_above", "symbol": "XNODATE", "level": 100.0,
                                   "direction": "above", "by_date": "2026-03-02",
                                   "mode": "terminal"}}]})
    summ = _run(tmp_path, notes, prices)
    assert summ["n_resolvable"] == 43
    g1 = summ["g1_skill"]
    assert g1["n_excluded_bad_date"] == 1
    assert g1["excluded_bad_date_reasons"] == {"note_date_missing": 1}
    assert g1["degraded"] is True and "1 scoreable row(s)" in g1["degraded_reason"]
    assert g1["recalibrated"]["vs_base_rate"]["n"] == 42
    assert g1["brier_recalibrated"] == pytest.approx(10.53 / 42, abs=1e-5)


# ── 4. the version stamp ───────────────────────────────────────────────────────────────
def test_a_failed_summary_says_which_method_failed(tmp_path, monkeypatch):
    notes, prices = _notes_and_prices(_lookahead_rows())

    def boom(recs):
        raise RuntimeError("summarize broke")
    monkeypatch.setattr(eh, "summarize", boom)
    with pytest.raises(RuntimeError):
        _run(tmp_path, notes, prices)
    on_disk = json.loads((tmp_path / eh.SUMMARY_REL).read_text())
    assert on_disk["status"] == "failed"
    assert on_disk["eval_method_version"] == "t426/v2"


# ── 5. round 2: the shared fit cache never serves a row its own outcome ────────────────
def _cache_rows() -> tuple[list[dict], dict, dict]:
    """H (the thirty rows of `_lookahead_rows`, Jan 1 .. Jan 30), plus two rows noted on
    Feb 10, so both have the same count of rows resolved before their note date:
      x  resolves Feb 5, BEFORE its note (p 0.7, false): its history is H only -> 12/15 = 0.8
      y  resolves Mar 2 (p 0.7, true): its history is H + x                    -> 12/16 = 0.75"""
    h = [(0.3, 1)] * 3 + [(0.3, 0)] * 12 + [(0.7, 1)] * 12 + [(0.7, 0)] * 3
    rows = [_row(f"h{i:02d}", f"2026-01-{i + 1:02d}", f"2026-01-{i + 1:02d}", p, o)
            for i, (p, o) in enumerate(h)]
    return rows, _row("x", "2026-02-10", "2026-02-05", 0.7, 0), _row("y", "2026-02-10",
                                                                     "2026-03-02", 0.7, 1)


@pytest.mark.parametrize("y_first", [True, False])
def test_a_row_resolving_before_its_note_neither_reads_nor_writes_the_fit_cache(y_first):
    """y first: y caches the fit that holds x; x must not read it (0.75 instead of 0.8).
    x first: x's own fit (without x) must not be cached for y (0.8 instead of 0.75)."""
    rows, x, y = _cache_rows()
    eh._recalibrate_inplace(rows + ([y, x] if y_first else [x, y]))
    assert x["_recal_prob"] == pytest.approx(0.8, abs=1e-12)
    assert y["_recal_prob"] == pytest.approx(0.75, abs=1e-12)


# ── 6. round 2: the window threshold and the block length ──────────────────────────────
def _windows_log(k: int, h: int) -> list[dict]:
    """``k`` note dates (consecutive business days from 2026-01-05), two claims each (one
    true, one false), every claim resolving ``h`` business days after its note. Every
    seventh note is confidently wrong, the rest right, so the differential varies."""
    out = []
    for i, d in enumerate(pd.bdate_range("2026-01-05", periods=k)):
        note = d.date()
        resolve = np.busday_offset(np.datetime64(note, "D"), h).astype(object).isoformat()
        for o in (0, 1):
            p = (0.9 if o == 0 else 0.1) if i % 7 == 3 else (0.7 if o else 0.3)
            out.append(_row(f"w{i:03d}o{o}", note.isoformat(), resolve, p, o))
    return out


def test_the_real_records_shape_has_no_bound():
    """THE LOCK (R1). 87 note dates, 65-business-day horizons — the live record's shape on
    2026-12-01. 87 < 8 x 65: no bound, raw or recalibrated, and the reason says so."""
    block = eh._g1_block(_windows_log(87, 65))
    for skill in (block["vs_base_rate"], block["recalibrated"]["vs_base_rate"]):
        assert (skill["n_clusters"], skill["max_horizon_bdays"], skill["ci_block_len"]) == (87, 65, 65)
        assert skill["diff_ci_low"] is None and skill["clears"] is False
        assert skill["ci_none_reason"].startswith(
            "insufficient independent windows: K=87 < 8×65=520")


def test_on_each_side_of_the_threshold():
    """H = 5: L = max(round(K^(1/3)), 5) = 5, so the line is K = 40. At 40 a bound is
    computed; at 39 it is not."""
    above = eh._brier_skill(_windows_log(40, 5), "base_rate")
    assert (above["n_clusters"], above["ci_block_len"]) == (40, 5)
    assert isinstance(above["diff_ci_low"], float) and above["ci_none_reason"] is None
    below = eh._brier_skill(_windows_log(39, 5), "base_rate")
    assert below["diff_ci_low"] is None and below["clears"] is False
    assert below["ci_none_reason"].startswith("insufficient independent windows: K=39 < 8×5=40")


def test_a_small_record_is_refused_when_the_cube_root_block_is_the_longer():
    """H = 0 and K = 10: L = round(10^(1/3)) = 2, and 10 < 16. The director's K < 8 x H
    alone would let it through with K / L = 5; the rule as coded keeps K / L >= 8."""
    s = eh._brier_skill(_windows_log(10, 0), "base_rate")
    assert s["diff_ci_low"] is None
    assert s["ci_none_reason"].startswith("insufficient independent windows: K=10 < 8×2=16")


def test_the_block_spans_the_longest_horizon():
    """M1 (b). 72 note dates, a period-3 differential (+2, -1, -1), horizons of 6 business
    days: L = max(round(72^(1/3)) = 4, 6) = 6. Every block of 6 consecutive clusters holds
    two whole periods and sums to 0, so every draw's mean is 0 and the bound is exactly 0.
    With L = 4 (the horizon ignored) or L = 1 (iid over clusters) it is below 0."""
    notes = [d.date() for d in pd.bdate_range("2026-01-05", periods=72)]
    resolves = [np.busday_offset(np.datetime64(n, "D"), 6).astype(object) for n in notes]
    d = [2.0, -1.0, -1.0] * 24
    b = eh._note_date_bound(d, notes, resolves)
    assert (b.n_clusters, b.max_horizon_bdays, b.block_len, b.none_reason) == (72, 6, 6, None)
    assert b.ci_low == 0.0
    assert eh._cluster_block_boot_ci_low(d, notes, block=4) < 0      # the control: L matters
    assert eh._cluster_block_boot_ci_low(d, notes, block=1) < 0


# ── 7. round 2: a block that left rows out clears nothing (through `run`) ──────────────
def _r2_notes(readable: bool) -> tuple[list[dict], dict[str, pd.Series]]:
    """60 notes on consecutive business days, four claims each (two true, two false),
    every claim resolved on its note's day. Fifteen notes (k % 4 == 1) are confidently
    wrong (p 0.9 / 0.1: differential 0.25 - 0.81 = -0.56); of the other 45, nine are
    mildly wrong (0.3 / 0.7: -0.24) and 36 right (0.8 / 0.2: +0.21). The 45 alone: mean
    +0.12; all 60: -0.05. Unless ``readable``, the fifteen wrong notes carry their date as
    MM/DD/YYYY."""
    notes, prices = [], {}
    good = 0
    for k, day in enumerate(pd.bdate_range("2026-03-02", periods=60)):
        iso = day.date().isoformat()
        bad = k % 4 == 1
        if not bad:
            good += 1
        mild = not bad and good % 5 == 0
        preds = []
        for j in range(4):
            o = j % 2
            p = (0.1 if o else 0.9) if bad else ((0.3 if o else 0.7) if mild else (0.8 if o else 0.2))
            sym = f"R{k:02d}{j}"
            prices[sym] = pd.Series([101.0 if o else 99.0], index=pd.to_datetime([iso]))
            preds.append({"prediction_id": f"k{k:02d}j{j}", "statement": sym, "probability": p,
                          "resolver": {"type": "price_above", "symbol": sym, "level": 100.0,
                                       "direction": "above", "by_date": iso, "mode": "terminal"}})
        nd = iso if (readable or not bad) else day.strftime("%m/%d/%Y")
        notes.append({"note_id": f"n:{iso}", "note_date": nd, "model_id": "m",
                      "prompt_version": "v1", "source": "analyst_constrained",
                      "predictions": preds})
    return notes, prices


def test_a_block_with_rows_left_out_is_degraded_and_clears_nothing(tmp_path):
    """THE LOCK (R2). Fifteen notes with MM/DD/YYYY dates are left out; the other 180 rows
    read mean +0.12 with a bound above zero — and clear nothing, because the block is
    degraded. The same rows with readable dates read -0.05."""
    notes, prices = _r2_notes(readable=False)
    g1 = _run(tmp_path / "bad", notes, prices, as_of="2026-06-30")["g1_skill"]
    assert g1["n_excluded_bad_date"] == 60
    assert g1["excluded_bad_date_reasons"] == {"note_date_unparseable": 60}
    assert g1["degraded"] is True and "60 scoreable row(s)" in g1["degraded_reason"]
    raw = g1["vs_base_rate"]
    assert raw["n"] == 180 and raw["mean_brier_diff"] == pytest.approx(0.12, abs=1e-9)
    assert raw["diff_ci_low"] > 0                          # it would have cleared ...
    assert raw["clears"] is False and raw["degraded"] is True   # ... and does not
    for skill in [g1["vs_market_implied"], g1["vs_persistence"], *g1["recalibrated"].values()]:
        assert skill is None or skill["clears"] is False
    notes, prices = _r2_notes(readable=True)
    full = _run(tmp_path / "good", notes, prices, as_of="2026-06-30")["g1_skill"]
    assert full["degraded"] is False and full["n_excluded_bad_date"] == 0
    assert full["vs_base_rate"]["n"] == 240
    assert full["vs_base_rate"]["mean_brier_diff"] == pytest.approx(-0.05, abs=1e-9)
    assert full["vs_base_rate"]["clears"] is False


# ── 8. round 2: fleet scoring ──────────────────────────────────────────────────────────
def _ab_arm(src: str, n: int, prob_fn, horizon: int = 0) -> list[dict]:
    """``n`` questions, one per business day from 2026-03-02, each resolving ``horizon``
    business days after its note; outcome alternates."""
    out = []
    for i, day in enumerate(pd.bdate_range("2026-03-02", periods=n)):
        o = i % 2
        note = day.date()
        by = np.busday_offset(np.datetime64(note, "D"), horizon).astype(object).isoformat()
        out.append({"prediction_id": f"{src}#{i}", "source": src, "probability": prob_fn(i, o),
                    "outcome": o, "resolvable": True, "note_date": note.isoformat(),
                    "resolve_date": by, "category": "px",
                    "resolver": {"type": "price_above", "symbol": f"S{i:03d}", "level": 100.0,
                                 "direction": "above", "by_date": by}})
    return out


def _sharp(i, o):
    return 0.9 if o else 0.1


def _flat(i, o):
    return 0.5


def test_the_fleet_ab_reads_a_clean_record():
    """The control for the two locks below: 60 same-day questions, the agentic arm sharp
    and right. K = 60 >= 8 x 4: a bound, and B wins."""
    r = fs.ab_constrained_vs_agentic(_ab_arm("analyst_constrained", 60, _flat),
                                     _ab_arm("analyst_agentic", 60, _sharp))
    assert r["verdict"] == "B_WINS" and r["raw"]["diff_ci_low"] > 0
    assert r["n_excluded_bad_date"] == {"constrained": 0, "agentic": 0}
    assert r["unplaceable_reason"] is None and r["pairs_lost_bad_date"] == 0


@pytest.mark.parametrize("arm", ["constrained", "agentic"])
def test_a_dropped_row_makes_the_fleet_ab_inconclusive(arm):
    """THE LOCK (R3). One row without a note date, in either arm: it is dropped with its
    question, counted, and the A/B is INCONCLUSIVE — never a verdict over a silently thinned
    set, and never its raw probability standing in for a recalibrated one."""
    con = _ab_arm("analyst_constrained", 60, _flat)
    agt = _ab_arm("analyst_agentic", 60, _sharp)
    del (con if arm == "constrained" else agt)[7]["note_date"]
    r = fs.ab_constrained_vs_agentic(con, agt)
    assert r["verdict"] == "INCONCLUSIVE_UNPLACEABLE_ROWS"
    assert r["n_excluded_bad_date"] == {"constrained": int(arm == "constrained"),
                                        "agentic": int(arm == "agentic")}
    assert r["pairs_lost_bad_date"] == 1 and r["eligible_pairs"] == 59
    assert f"{arm} 1" in r["unplaceable_reason"]
    assert "keep_constrained" in r["tie_break"]
    assert r["raw"]["n_pairs"] == r["recalibrated"]["n_pairs"] == 59


def test_the_fleet_recalibrated_diff_refuses_a_row_never_recalibrated():
    pairs = fs.matched_pairs(_ab_arm("analyst_constrained", 60, _flat),
                             _ab_arm("analyst_agentic", 60, _sharp))
    with pytest.raises(ValueError, match=r"fleet A/B: 120 of 120 row\(s\) were never recalibrated"):
        fs._paired_brier_diff(pairs, use_recal=True)


def test_the_fleet_bound_is_the_shared_gated_one():
    """THE LOCK (R4). 20-business-day questions: 60 note dates < 8 x 20, so no bound and
    the A/B is INCONCLUSIVE — where the old one-pair-at-a-time bound reads B_WINS. On
    same-day questions the bound is the one eval_harness computes, not a copy."""
    assert fs._note_date_bound is eh._note_date_bound
    con = _ab_arm("analyst_constrained", 60, _flat, horizon=20)
    agt = _ab_arm("analyst_agentic", 60, _sharp, horizon=20)
    pairs = fs.matched_pairs(con, agt)
    d = [(a["probability"] - a["outcome"]) ** 2 - (b["probability"] - b["outcome"]) ** 2
         for a, b in pairs]
    assert eh._block_boot_ci_low(d) > 0                     # the old bound: "B_WINS"
    r = fs.ab_constrained_vs_agentic(con, agt)
    assert r["verdict"] == "INCONCLUSIVE_INSUFFICIENT_WINDOWS"
    assert r["raw"]["diff_ci_low"] is None and r["raw"]["clears"] is False
    assert r["raw"]["ci_none_reason"].startswith("insufficient independent windows: K=60 < 8×20=160")
    assert "keep_constrained" in r["tie_break"]
    con0, agt0 = _ab_arm("analyst_constrained", 60, _flat), _ab_arm("analyst_agentic", 60, _sharp)
    raw = fs._paired_brier_diff(fs.matched_pairs(con0, agt0))
    d0 = [(a["probability"] - a["outcome"]) ** 2 - (b["probability"] - b["outcome"]) ** 2
          for a, b in fs.matched_pairs(con0, agt0)]
    days0 = [eh._iso_day(a["note_date"]) for a, _ in fs.matched_pairs(con0, agt0)]
    want = eh._note_date_bound(d0, days0, days0).ci_low
    assert raw["diff_ci_low"] == round(want, 5) and raw["ci_block_len"] == 4


def test_the_fleet_table_says_which_method_scored_it():
    """M3: where the fleet table shows the eval, it shows the method and any exclusion."""
    recs = _ab_arm("analyst_constrained", 40, _sharp)
    del recs[3]["note_date"]
    row = fs.fleet_table(recs)["sources"]["analyst_constrained"]
    assert row["eval_method_version"] == "t426/v2"
    assert row["n_excluded_bad_date"] == 1 and row["degraded"] is True
    assert "1 scoreable row(s)" in row["degraded_reason"]


# ── 9. round 3 ─────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("case", ["unplaceable", "drifted"])
def test_an_inconclusive_ab_leaves_no_sub_result_clearing(case):
    """Item 1, the reviewer's case: one agentic row dated "soon". The top verdict is
    INCONCLUSIVE, and the raw and recalibrated sub-results — B_WINS on their own numbers —
    keep those numbers but clear nothing and name the override. The same for drift (120
    questions an arm, 55 shared: at least 50 pairs, but under half the smaller pool)."""
    n = 60 if case == "unplaceable" else 120
    con = _ab_arm("analyst_constrained", n, _flat)
    agt = _ab_arm("analyst_agentic", n, _sharp)
    if case == "unplaceable":
        agt[7]["note_date"] = "soon"
        want = "INCONCLUSIVE_UNPLACEABLE_ROWS"
    else:
        for r in agt[55:]:
            r["resolver"] = {**r["resolver"], "symbol": "X" + r["resolver"]["symbol"]}
        want = "INCONCLUSIVE_DRIFTED_SETS"
    r = fs.ab_constrained_vs_agentic(con, agt)
    assert r["verdict"] == want
    for sub in (r["raw"], r["recalibrated"]):
        assert sub["verdict"] == "B_WINS" and sub["diff_ci_low"] > 0    # the numbers stay
        assert sub["clears"] is False and sub["overridden_by"] == want


def test_a_clean_ab_names_no_override():
    r = fs.ab_constrained_vs_agentic(_ab_arm("analyst_constrained", 60, _flat),
                                     _ab_arm("analyst_agentic", 60, _sharp))
    assert r["raw"]["clears"] is True and "overridden_by" not in r["raw"]


def test_a_window_counts_backwards_too():
    """G7. Thu 5 Feb -> Tue 10 Feb 2026 is 3 weekdays (5, 6, 9) whichever way round. Among
    40 same-day notes, one row dated 20 business days AFTER its own resolution sets H = 20:
    40 < 8 x 20, so no bound. Counted signed, H would be 0 and a bound computed."""
    assert eh._horizon_bdays(date(2026, 2, 5), date(2026, 2, 10)) == 3
    assert eh._horizon_bdays(date(2026, 2, 10), date(2026, 2, 5)) == 3
    notes = [d.date() for d in pd.bdate_range("2026-03-02", periods=40)]
    resolves = list(notes)
    resolves[-1] = np.busday_offset(np.datetime64(notes[-1], "D"), -20).astype(object)
    b = eh._note_date_bound([0.1, -0.05] * 20, notes, resolves)
    assert b.max_horizon_bdays == 20 and b.ci_low is None
    assert b.none_reason.startswith("insufficient independent windows: K=40 < 8×20=160")


def test_a_pair_window_runs_from_the_earlier_note_to_the_later_resolve():
    """F4 / F5, by hand: whichever row is first, the window is the earlier note day to the
    later resolve day — not row a's own days, not later note to earlier resolve."""
    a = _row("a", "2026-03-10", "2026-03-20", 0.5, 1)
    b = _row("b", "2026-03-02", "2026-03-31", 0.5, 1)
    assert fs._pair_days(a, b) == fs._pair_days(b, a) == (date(2026, 3, 2), date(2026, 3, 31))


def test_the_pair_window_sets_the_fleet_horizon():
    """F4 / F5, through the bound: the constrained rows are same-day, the agentic rows were
    written 20 business days before the same resolve date. H is 20, not 0."""
    con = _ab_arm("analyst_constrained", 60, _flat)
    agt = _ab_arm("analyst_agentic", 60, _sharp)
    for r in agt:
        r["note_date"] = np.busday_offset(np.datetime64(r["note_date"], "D"), -20).astype(
            object).isoformat()
    got = fs._paired_brier_diff(fs.matched_pairs(con, agt))
    assert got["max_horizon_bdays"] == 20
    assert got["verdict"] == "INCONCLUSIVE_INSUFFICIENT_WINDOWS" and got["diff_ci_low"] is None


def test_a_direct_caller_with_an_unplaceable_pair_gets_inconclusive():
    """F1: the disagreement channel and any direct caller build pairs from raw rows. One row
    with no note date: INCONCLUSIVE_UNPLACEABLE_ROWS with the count — not a ValueError from
    deep inside, and not a bound over the rest."""
    con = _ab_arm("analyst_constrained", 60, _flat)
    agt = _ab_arm("analyst_agentic", 60, _sharp)
    del agt[7]["note_date"]
    got = fs._paired_brier_diff(fs.matched_pairs(con, agt))
    assert (got["verdict"], got["n_unplaceable_pairs"], got["clears"]) == (
        "INCONCLUSIVE_UNPLACEABLE_ROWS", 1, False)
    q3 = fs.disagreement_channel(con, agt)["q3_ensemble"]
    assert q3["vs_b"]["verdict"] == "INCONCLUSIVE_UNPLACEABLE_ROWS"


def test_a_skill_read_refuses_rows_never_recalibrated():
    """Item 3 / E1, directly: one ValueError with the count, before any number."""
    rows = _windows_log(40, 0)
    eh._recalibrate_inplace(rows)
    del rows[3]["_recal_prob"], rows[8]["_recal_prob"]
    with pytest.raises(ValueError, match=r"G1 skill: 2 of 80 row\(s\) were never recalibrated"):
        eh._brier_skill(rows, "base_rate", use_recal=True)
    assert eh._brier_skill(rows, "base_rate")["n"] == 80          # the raw read needs none


def test_a_block_refuses_rows_its_recalibration_skipped(monkeypatch):
    """Item 3 / E1, through `_g1_block`: if the recalibration ever skipped a row, the block
    raises the named ValueError before brier_recalibrated reads it — not a bare KeyError."""
    real = eh._recalibrate_inplace

    def skip_last(ordered):
        real(ordered)
        del ordered[-1]["_recal_prob"]
    monkeypatch.setattr(eh, "_recalibrate_inplace", skip_last)
    with pytest.raises(ValueError, match=r"G1 block: 1 of 80 row\(s\) were never recalibrated"):
        eh._g1_block(_windows_log(40, 0))


def test_the_log_flags_say_nothing_on_a_clean_summary():
    assert eh.g1_log_flags({"g1_skill": {"degraded": False, "vs_base_rate": {
        "ci_none_reason": None, "clears": False}}}) == ""
    for junk in (None, [], {"g1_skill": None}, {"g1_skill": {"vs_base_rate": 3}}):
        assert eh.g1_log_flags(junk) == ""


def test_the_daily_eval_line_shows_a_degraded_and_bound_less_summary(tmp_path):
    """Item 4, through `run_paper_cloud_day.main` (the T-412 review harness): the summary
    the eval writes is degraded and has no bound, and the EVAL line in the daily log says
    both — not only the JSON."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import test_t412_review_locks_2026_11_24 as locks

    reason = "insufficient independent windows: K=87 < 8×65=520 (pre-registered 8× rule)"
    constructed = {"n_records": 3, "n_resolvable": 3, "n_unresolvable": 0, "brier": 0.25,
                   "g1_skill": {"degraded": True, "n_excluded_bad_date": 60,
                                "degraded_reason": "60 scoreable row(s) left out",
                                "vs_base_rate": {"n": 270, "diff_ci_low": None,
                                                 "ci_none_reason": reason, "clears": False},
                                "vs_market_implied": None, "vs_persistence": None}}

    def patch(mp: pytest.MonkeyPatch) -> None:
        mp.setattr(eh, "summarize", lambda recs: json.loads(json.dumps(constructed)))
    got = locks._main(tmp_path, patch=patch, armed=False)
    assert got["raised"] is None
    line = next(ln for ln in got["out"].splitlines() if "EVAL resolved=" in ln)
    assert "DEGRADED(n_excluded=60)" in line, line
    assert f"no-bound: {reason} [vs_base_rate]" in line, line
