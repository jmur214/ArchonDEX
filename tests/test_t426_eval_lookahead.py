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

The locks: a constructed look-ahead case with the value worked by hand (helper and the real
``run`` entrypoint); a duplicated-date case where the per-prediction bound clears and the
cluster bound does not; the boundary rules (resolving ON the note date, a row's own
outcome); rows whose dates cannot be read are left out and counted, never scored; and the
summary says which method wrote it.
"""
from __future__ import annotations

import json
import random
from datetime import date

import pandas as pd
import pytest

from intelligence.analyst import eval_harness as eh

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
    assert on_disk["eval_method_version"] == eh.EVAL_METHOD_VERSION == "t426/v1"
    g1 = on_disk["g1_skill"]
    assert g1["brier_raw"] == pytest.approx(10.58 / 42, abs=1e-6)
    assert g1["brier_recalibrated"] == pytest.approx(10.53 / 42, abs=1e-5)
    assert g1["n_excluded_bad_date"] == 0 and g1["excluded_bad_date_reasons"] == {}
    rb = g1["recalibrated"]["vs_base_rate"]
    assert rb["n"] == 42 and rb["n_clusters"] == 31                  # Jan 1 .. Jan 31
    assert rb["brier_model"] == pytest.approx(10.53 / 42, abs=1e-5)
    assert rb["brier_baseline"] == pytest.approx(16 * 26 / 42 ** 2, abs=1e-5)
    assert rb["mean_brier_diff"] == pytest.approx(16 * 26 / 42 ** 2 - 10.53 / 42, abs=1e-5)
    raw = g1["vs_base_rate"]
    assert raw["mean_brier_diff"] == pytest.approx(16 * 26 / 42 ** 2 - 10.58 / 42, abs=1e-5)
    assert g1["vs_market_implied"] is None and g1["vs_persistence"] is None   # no baselines


# ── 2. the bound: the note date is the unit ────────────────────────────────────────────
def _duplicated_dates() -> list[dict]:
    """24 note dates, 20 claims each (480 rows), claim j resolving j business days after its
    note, so in resolve-date order one note's claims are spread among other notes'. Every
    claim in a note shares its probability and outcome, as claims scored on the same days'
    prices tend to. Outcome alternates by note (base rate 0.5). 21 notes are right
    (p 0.7 / 0.3: differential 0.25 - 0.09 = 0.16 each); notes 3, 11 and 17 are wrong the
    confident way (p 0.9 / 0.1: 0.25 - 0.81 = -0.56). Mean (21 x 0.16 - 3 x 0.56) / 24 = 0.07."""
    days = pd.bdate_range("2026-03-02", periods=60)
    rows = []
    for k in range(24):
        o = k % 2
        p = (0.1 if o else 0.9) if k in (3, 11, 17) else (0.7 if o else 0.3)
        for j in range(20):
            rows.append(_row(f"k{k:02d}j{j:02d}", days[k].date().isoformat(),
                             days[k + j].date().isoformat(), p, o))
    return rows


def _diffs(rows: list[dict]) -> list[float]:
    base = sum(r["outcome"] for r in rows) / len(rows)
    return [(base - r["outcome"]) ** 2 - (r["probability"] - r["outcome"]) ** 2 for r in rows]


def test_the_bound_resamples_note_dates_and_is_wider_than_the_per_prediction_one():
    """THE LOCK. The per-prediction bound — in note order or in the old resolve order —
    sits above zero and would have CLEARED; the note-date bound does not."""
    rows = _duplicated_dates()
    s = eh._brier_skill(rows, "base_rate")
    assert (s["n"], s["n_clusters"]) == (480, 24)
    assert s["mean_brier_diff"] == pytest.approx(0.07, abs=1e-9)
    in_note_order = eh._order(rows)
    in_resolve_order = sorted(rows, key=lambda r: (r["resolve_date"], r["prediction_id"]))
    per_note = eh._block_boot_ci_low(_diffs(in_note_order))
    per_resolve = eh._block_boot_ci_low(_diffs(in_resolve_order))
    assert per_note > 0 and per_resolve > 0                # one claim at a time: "clears"
    assert s["diff_ci_low"] < 0 and s["clears"] is False
    assert s["diff_ci_low"] < min(per_note, per_resolve)
    cluster = eh._cluster_block_boot_ci_low(_diffs(in_note_order),
                                            [r["note_date"] for r in in_note_order])
    assert s["diff_ci_low"] == pytest.approx(cluster, abs=1e-5)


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
    assert block["vs_base_rate"] == eh._g1_block(good)["vs_base_rate"]   # not scored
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
    assert on_disk["eval_method_version"] == "t426/v1"
