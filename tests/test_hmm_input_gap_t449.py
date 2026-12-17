"""The HMM says when its answer does not rest on the bar it was asked about (T-449).

`predict_proba_at` replaces a missing input in two silent ways: with no usable history it returns a
UNIFORM posterior, and when earlier bars are complete it returns the posterior of the LAST COMPLETE
bar as if it were today's. Neither said so, and the number moves the book: the advisory damps
`risk_scalar` by the posterior's confidence, so "no information" reads as "be 40 % more careful".
These locks drive the real model, the real detector and the real per-bar census tally.
"""
from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from engines.engine_e_regime.hmm_classifier import HMMRegimeClassifier
from engines.engine_e_regime.regime_config import RegimeConfig
from engines.engine_e_regime.regime_detector import RegimeDetector

MODEL = Path(__file__).resolve().parents[1] / "engines/engine_e_regime/models/hmm_3state_crisis_v1.pkl"


@pytest.fixture(scope="module")
def clf():
    return HMMRegimeClassifier.load(MODEL)


def _panel(clf, dark_from=None, n=120):
    idx = pd.bdate_range("2008-01-02", periods=n)
    rng = np.random.default_rng(0)
    p = pd.DataFrame(rng.normal(size=(n, len(clf.feature_names))) * clf._feature_stds
                     + clf._feature_means, index=idx, columns=list(clf.feature_names))
    if dark_from is not None:
        p.iloc[dark_from:, 2] = np.nan
    return p


def _detector(clf, panel):
    det = RegimeDetector(RegimeConfig())                     # HMM off in the dataclass defaults
    det._hmm_clf, det._hmm_feature_panel = clf, panel
    return det


def _bench(end, n=300):
    idx = pd.bdate_range(end=end, periods=n)
    c = pd.Series(np.linspace(100, 120, n), index=idx)
    return pd.DataFrame({"Open": c, "High": c, "Low": c, "Close": c, "Volume": 1e6})


def test_a_complete_bar_has_no_gap(clf):
    p = _panel(clf)
    assert clf.input_gap(p.iloc[-1], history_panel=p) is None
    assert clf.input_gap(p.iloc[-1]) is None


def test_no_usable_history_is_named_as_a_uniform_answer(clf):
    p = _panel(clf, dark_from=0)
    proba = clf.predict_proba_at(p.iloc[-1], history_panel=p)
    assert len({round(v, 12) for v in proba.values()}) == 1
    gap = clf.input_gap(p.iloc[-1], history_panel=p)
    assert clf.feature_names[2] in gap and "uniform" in gap


def test_a_feature_that_goes_dark_returns_an_OLD_bars_posterior__and_says_which(clf):
    p = _panel(clf, dark_from=80)
    old, asked = p.iloc[79], p.iloc[-1]
    assert clf.predict_proba_at(asked, history_panel=p) == clf.predict_proba_at(old, history_panel=p)
    assert str(p.index[79].date()) in clf.input_gap(asked, history_panel=p)


def test_the_detector_publishes_the_gap_and_warns_once(clf, caplog):
    p = _panel(clf, dark_from=80)
    det = _detector(clf, p)
    good, bad = p.index[60], p.index[-1]
    out = det.detect_regime(_bench(good), now=str(good.date()))["hmm_regime"]
    assert out["degraded"] is False and out["degraded_reason"] is None
    with caplog.at_level(logging.WARNING):
        for d in p.index[-3:]:
            out = det.detect_regime(_bench(d), now=str(d.date()))["hmm_regime"]
    assert out["degraded"] is True and str(p.index[79].date()) in out["degraded_reason"]
    assert sum("HMM" in r.getMessage() for r in caplog.records) == 1


def test_a_panel_that_ENDED_before_the_bar_is_degraded(clf):
    p = _panel(clf)
    det = _detector(clf, p)
    nxt = p.index[-1] + pd.Timedelta(days=3)                 # a weekend is not a gap
    assert det.detect_regime(_bench(nxt), now=str(nxt.date()))["hmm_regime"]["degraded"] is False
    late = p.index[-1] + pd.Timedelta(days=240)
    out = det.detect_regime(_bench(late), now=str(late.date()))["hmm_regime"]
    assert out["degraded"] is True and str(p.index[-1].date()) in out["degraded_reason"]


def test_the_backtest_census_counts_the_degraded_bars(clf, tmp_path):
    from backtester.backtest_controller import BacktestController
    from tests.test_census_fail_closed import _Alpha, _controller, _trades
    p = _panel(clf, dark_from=80)
    ctrl = _controller(_Alpha(), regime_detector=_detector(clf, p))
    ctrl._census_regime_total_bars = ctrl._census_regime_unknown_bars = None
    for d in (p.index[60], p.index[70], p.index[-1]):
        BacktestController._detect_regime(ctrl, d, {"SPY": _bench(d)})
    census = ctrl._build_census(_trades(tmp_path))
    assert (census["hmm_bars"], census["hmm_degraded_bars"]) == (3, 1)


def test_a_run_with_the_hmm_off_carries_no_hmm_count(tmp_path):
    from tests.test_census_fail_closed import _Alpha, _controller, _trades
    census = _controller(_Alpha())._build_census(_trades(tmp_path))
    assert "hmm_bars" not in census and "hmm_degraded_bars" not in census
