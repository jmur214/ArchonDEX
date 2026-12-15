"""T-419 fault 2 — the eval step crashed once more than 30 predictions had resolved.

`eval_harness._recalibrate_inplace` imported scikit-learn lazily once the resolved history
reached MIN_RECAL_HISTORY. The lean paper image has no scikit-learn, so from 2026-09-04
(the first run with resolved predictions: 61 that day) every run of `eval_harness.run`
that reached the summary raised ModuleNotFoundError after appending its log rows and
before writing it: the cloud summary still read "as_of 2026-09-03, 0 of 59 resolvable"
on 2026-11-30, when the log held 289 resolved predictions. (Replayed day by day on a copy
of the cloud log with the old code and scikit-learn blocked: the summary writes through
09-03 and raises from 09-04 on.)

The fit is now `_isotonic_fit_predict` (NumPy). Three kinds of test:

  * hand-worked cases that need no scikit-learn, so the numbers are checked in the lean
    environment too, not merely skipped there;
  * equivalence with scikit-learn to 1e-9 over many random cases (heavy ties, short
    histories, all-zero / all-one outcomes, out-of-range queries). Skips where scikit-learn
    is absent;
  * the production entry point (`eval_harness.run`) with scikit-learn made unimportable.
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd
import pytest

from intelligence.analyst import eval_harness as eh

TOL = 1e-9


# ── hand-worked cases (no scikit-learn needed) ─────────────────────────────────────────
def test_tied_x_are_averaged_before_pooling():
    """Two predictions at 0.5, one right and one wrong: the fitted value at 0.5 is 0.5.
    Pooling without the tie step keeps them as 0 then 1 and has no single answer."""
    got = eh._isotonic_fit_predict([0.5, 0.5], [0, 1], [0.1, 0.5, 0.9])
    assert got.tolist() == [0.5, 0.5, 0.5]


def test_a_violator_is_pooled_and_queries_interpolate_then_clip():
    # y = 1, 0, 1 at x = .2, .4, .6: the first two pool to 0.5; the third stays 1.
    x, y = [0.2, 0.4, 0.6], [1, 0, 1]
    thresholds, fitted = eh._isotonic_fit(x, y)
    assert thresholds.tolist() == [0.2, 0.4, 0.6] and fitted.tolist() == [0.5, 0.5, 1.0]
    got = eh._isotonic_fit_predict(x, y, [0.0, 0.3, 0.5, 0.6, 2.0])
    #   below the range -> first value; flat segment; halfway up the rise; top; above -> last
    assert got == pytest.approx([0.5, 0.5, 0.75, 1.0, 1.0], abs=1e-12)


def test_a_fully_decreasing_history_pools_to_its_mean():
    got = eh._isotonic_fit_predict([0.1, 0.2, 0.3], [1, 1, 0], [0.0, 0.15, 0.9])
    assert got == pytest.approx([2 / 3] * 3, abs=1e-12)


def test_weights_follow_the_number_of_tied_observations():
    # x=.3 holds three outcomes (1,1,1), x=.6 holds one (0): the pool is 3/4, not 1/2.
    got = eh._isotonic_fit_predict([0.3, 0.3, 0.3, 0.6], [1, 1, 1, 0], [0.3, 0.45, 0.6])
    assert got == pytest.approx([0.75, 0.75, 0.75], abs=1e-12)


@pytest.mark.parametrize("outcome", [0, 1])
def test_all_zero_and_all_one_outcomes(outcome):
    x = [0.05 * k for k in range(1, 20)] * 2
    got = eh._isotonic_fit_predict(x, [outcome] * len(x), [-1.0, 0.33, 0.5, 7.0])
    assert got.tolist() == [float(outcome)] * 4


def test_one_observation_is_a_constant():
    assert eh._isotonic_fit_predict([0.7], [1], [0.0, 0.7, 1.0]).tolist() == [1.0, 1.0, 1.0]


def test_fitted_values_never_decrease_and_stay_inside_the_bounds():
    rng = np.random.default_rng(7)
    x = np.round(rng.random(400) / 0.05) * 0.05
    y = rng.uniform(-0.5, 1.5, 400)                      # outside [0, 1]: the clip applies
    thresholds, fitted = eh._isotonic_fit(x, y)
    assert (np.diff(thresholds) > 0).all()
    assert (np.diff(fitted) >= 0).all()
    assert fitted.min() >= 0.0 and fitted.max() <= 1.0


@pytest.mark.parametrize("x,y,t", [
    ([0.5, float("nan")], [0, 1], [0.5]),       # a probability that is not a number
    ([0.5, 0.6], [0, float("inf")], [0.5]),
    ([0.5, 0.6], [0, 1], [float("nan")]),       # ... or a query that is not
    ([], [], [0.5]),                            # no history
    ([0.5, 0.6], [1], [0.5]),                   # mismatched lengths
    ([0.5, None], [0, 1], [0.5]),               # a missing probability
])
def test_bad_input_raises_instead_of_returning_a_number(x, y, t):
    """Fail closed: scikit-learn raised on these too. A recalibrated probability computed
    from a missing input would read like a real one."""
    with pytest.raises((ValueError, TypeError)):
        eh._isotonic_fit_predict(x, y, t)


# ── equivalence with scikit-learn (skips cleanly where it is absent) ───────────────────
def _sklearn_predict(x, y, t):
    iso_mod = pytest.importorskip("sklearn.isotonic")
    iso = iso_mod.IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
    return iso.fit(list(x), list(y)).predict(list(t))


def _random_case(rng: np.random.Generator, case: int):
    n = int(rng.integers(1, 121))                        # histories from 1 point up
    kind = case % 6
    if kind == 0:      # the 0.05 grid built two ways, so values differing in the last bit occur
        k = rng.integers(0, 21, n)
        x = np.where(rng.random(n) < 0.5, k * 0.05, k / 20.0)
    elif kind == 1:
        x = np.round(rng.random(n) / 0.05) * 0.05        # probabilities rounded to 0.05
    elif kind == 2:
        x = np.round(rng.random(n), 2)
    elif kind == 3:
        x = rng.choice([0.5, 0.55, 0.6], n)              # nearly everything tied
    elif kind == 4:
        x = rng.choice([0.1 + 0.2, 0.3, 0.7, 0.1 * 7, 0.35 + 0.35], n)   # 0.1+0.2 vs 0.3
    else:
        x = rng.random(n)                                # no ties at all
    ykind = (case // 6) % 5
    if ykind == 0:
        y = np.zeros(n)
    elif ykind == 1:
        y = np.ones(n)
    elif ykind == 2:
        y = (rng.random(n) < x).astype(float)            # calibrated
    elif ykind == 3:
        y = (rng.random(n) < 0.5).astype(float)          # unrelated to x
    else:
        y = rng.uniform(-0.5, 1.5, n)                    # non-binary, beyond the clip
    t = np.concatenate([rng.uniform(-0.5, 1.5, 20),      # includes out-of-range queries
                        x[:10], [x.min(), x.max(), 0.0, 1.0]])
    return x, y, t


def test_matches_scikit_learn_over_many_random_cases():
    pytest.importorskip("sklearn.isotonic")
    rng = np.random.default_rng(419)
    worst = 0.0
    for case in range(3000):
        x, y, t = _random_case(rng, case)
        got = eh._isotonic_fit_predict(x.tolist(), y.tolist(), t.tolist())
        want = _sklearn_predict(x.tolist(), y.tolist(), t.tolist())
        err = float(np.max(np.abs(got - want)))
        assert err <= TOL, (case, err, x.tolist(), y.tolist())
        worst = max(worst, err)
    assert worst <= TOL


@pytest.mark.parametrize("x", [
    [0.0, 0.6e-15, 1.2e-15, 0.5],            # a chain: each within 1e-15 of the one before
    [0.3, 0.1 + 0.2, 0.30000000000000016, 0.9],
    [0.5, 0.5 + 1e-15, 0.5 + 2e-15, 0.5 + 3e-15],
    [1e-16, 2e-16, 3e-16, 4e-16],
])
def test_near_tied_x_group_the_way_scikit_learn_groups_them(x):
    """scikit-learn joins a point to the group whose FIRST x is within float resolution —
    not to its nearest neighbour. A chain of near-ties is where the two rules differ."""
    y = [1.0, 0.0, 1.0, 0.0]
    t = [-1.0, 0.0, 1e-15, 0.25, 0.3, 0.5, 0.7, 2.0]
    got = eh._isotonic_fit_predict(x, y, t)
    assert np.max(np.abs(got - _sklearn_predict(x, y, t))) <= TOL


def _records(n: int, seed: int = 0) -> list[dict]:
    """A resolved-prediction history, probabilities rounded to 0.05. Row i resolves on
    day i (28-day months) and was written 0–41 days before (T-426: the note date decides
    which outcomes were known, so it varies here, and the look-ahead would show)."""
    rng = np.random.default_rng(seed)
    p = np.clip(np.round(rng.random(n) / 0.05) * 0.05, 0.05, 0.95)
    o = (rng.random(n) < 0.3 + 0.4 * p).astype(int)
    lag = rng.integers(0, 42, n)
    resolve = [pd.Timestamp(f"2026-{1 + i // 28:02d}-{1 + i % 28:02d}") for i in range(n)]
    return [{"prediction_id": f"p{i:04d}", "probability": float(p[i]), "outcome": int(o[i]),
             "resolvable": True, "resolve_date": resolve[i].date().isoformat(),
             "note_date": (resolve[i] - pd.Timedelta(days=int(lag[i]))).date().isoformat()}
            for i in range(n)]


def test_the_walk_forward_recalibration_matches_the_scikit_learn_version():
    """The production function against scikit-learn, row for row, with each row's history
    built the naive way: every OTHER row resolved strictly before its note date (T-426)."""
    iso_mod = pytest.importorskip("sklearn.isotonic")
    ordered = eh._order(_records(220, seed=3))
    want = []
    for r in ordered:
        hist = [h for h in ordered if h is not r and h["resolve_date"] < r["note_date"]]
        if len(hist) >= eh.MIN_RECAL_HISTORY:
            iso = iso_mod.IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
            iso.fit([h["probability"] for h in hist], [h["outcome"] for h in hist])
            want.append(float(iso.predict([r["probability"]])[0]))
        else:
            want.append(r["probability"])
    eh._recalibrate_inplace(ordered)
    got = [r["_recal_prob"] for r in ordered]
    assert np.max(np.abs(np.array(got) - np.array(want))) <= TOL
    # the first MIN_RECAL_HISTORY rows are untouched; some later row really is recalibrated
    assert got[:eh.MIN_RECAL_HISTORY] == [r["probability"] for r in ordered[:eh.MIN_RECAL_HISTORY]]
    assert any(abs(g - r["probability"]) > 1e-6 for g, r in zip(got, ordered))


# ── the production path with scikit-learn unimportable (the lean paper image) ──────────
def _block_sklearn(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make `import sklearn` and every `sklearn.*` import fail, as in the paper image.
    Every already-imported submodule is blocked too: a cached `sklearn.isotonic` would
    otherwise satisfy `from sklearn.isotonic import ...` and hide the defect."""
    names = {"sklearn", "sklearn.isotonic"} | {m for m in sys.modules
                                               if m == "sklearn" or m.startswith("sklearn.")}
    for name in names:
        monkeypatch.setitem(sys.modules, name, None)


def test_the_block_really_makes_scikit_learn_unimportable(monkeypatch):
    """The control for the two tests below: without it they could pass for the wrong reason."""
    _block_sklearn(monkeypatch)
    with pytest.raises(ImportError):
        import sklearn  # noqa: F401
    with pytest.raises(ImportError):
        from sklearn.isotonic import IsotonicRegression  # noqa: F401


def test_recalibration_runs_with_scikit_learn_unimportable(monkeypatch):
    _block_sklearn(monkeypatch)
    ordered = eh._order(_records(80, seed=5))
    eh._recalibrate_inplace(ordered)                     # ModuleNotFoundError before T-419
    assert all(0.0 <= r["_recal_prob"] <= 1.0 for r in ordered)
    assert any(abs(r["_recal_prob"] - r["probability"]) > 1e-6
               for r in ordered[eh.MIN_RECAL_HISTORY:])


def _notes_with_resolved_predictions(n: int) -> tuple[list[dict], dict]:
    """``n`` price predictions that all resolve on 2026-03-02, about half of them true."""
    idx = pd.to_datetime(["2026-01-02", "2026-03-02"])
    prices = {"SPY": pd.Series([600.0, 610.0], index=idx)}
    preds = []
    for i in range(n):
        level = 590.0 if i % 2 else 640.0                # close 610: above 590, below 640
        preds.append({"prediction_id": f"q{i:03d}", "statement": f"q{i}",
                      "probability": round(0.05 + 0.05 * (i % 18), 2),
                      "resolver": {"type": "price_above", "symbol": "SPY", "level": level,
                                   "direction": "above", "by_date": "2026-03-02",
                                   "mode": "terminal"}})
    note = {"note_id": "n1", "note_date": "2026-01-02", "model_id": "m",
            "prompt_version": "v1", "predictions": preds}
    return [note], prices


def test_the_eval_run_writes_its_summary_with_scikit_learn_unimportable(monkeypatch, tmp_path):
    """THE REGRESSION, through the real entry point the daily run calls. With more than
    MIN_RECAL_HISTORY resolved predictions and no scikit-learn, `run` must still rewrite
    the summary — it used to raise after appending the log, leaving the old summary."""
    _block_sklearn(monkeypatch)
    notes, prices = _notes_with_resolved_predictions(eh.MIN_RECAL_HISTORY + 12)
    stale = tmp_path / eh.SUMMARY_REL
    stale.parent.mkdir(parents=True)
    stale.write_text(json.dumps({"as_of": "2026-09-03", "n_records": 59, "n_resolvable": 0}))

    summ = eh.run("2026-03-10", notes=notes, price_fn=prices.get,
                  event_fn=lambda source, event_id: None, root=tmp_path)

    on_disk = json.loads(stale.read_text())
    assert on_disk["as_of"] == "2026-03-10"              # rewritten, not the stale one
    assert on_disk["n_resolvable"] == summ["n_resolvable"] == eh.MIN_RECAL_HISTORY + 12
    g1 = on_disk["g1_skill"]
    assert isinstance(g1["brier_raw"], float) and isinstance(g1["brier_recalibrated"], float)
    assert 0.0 <= g1["brier_recalibrated"] <= 1.0
    assert len(eh._load_log(tmp_path / eh.PRED_LOG_REL)) == eh.MIN_RECAL_HISTORY + 12
