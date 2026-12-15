"""T-419 round 3 (N-3) — locks for the mutants an independent review found alive.

Each test below fails under one small, wrong edit that the suite used to pass with:
  * the touch window including the call date itself (`>` -> `>=`);
  * the ledger's rendered claim losing the call date it is counted from;
  * the archiver's SEC host rule loosened to `endswith("sec.gov")` (a look-alike host);
  * the isotonic near-tie tolerance widened;
  * the walk-forward recalibration reading the row it is recalibrating (an in-sample leak),
    or starting one row late — until now caught only where scikit-learn is installed, and
    the lean image has none. The case here is worked by hand and imports no scikit-learn.

(The two others on the review's list are locked where they belong: the 2000-character cap
as a number in test_t419_no_action_reason_limit.py, and "or more" in the drawdown sentence
by the equality rule in test_t419_statement_is_the_canonical_sentence.py.)
"""
from __future__ import annotations

import json
import pathlib
import socket
import sys
import urllib.request

import numpy as np
import pandas as pd
import pytest

import scripts.archive_altdata_t136 as arch
from intelligence.analyst import eval_harness as eh
from intelligence.analyst.cost_governor import CostGovernor, GovernorConfig
from intelligence.event_call.eightk_feed import EventDocument
from intelligence.event_call.event_schema import canonical_statement
from intelligence.event_call.event_service import run_event_call

CHECKOUT = pathlib.Path(__file__).resolve().parents[1]
PROMPT_V2 = CHECKOUT / "config" / "prompts" / "event_interpreter" / "v2.txt"


# ── the touch window is AFTER the call date ────────────────────────────────────────────
def _touch(direction: str = "above") -> dict:
    return {"type": "price_above", "symbol": "ZZZZ", "level": 35, "direction": direction,
            "by_date": "2026-12-01", "mode": "touch"}


def _closes(values: dict) -> dict:
    return {"ZZZZ": pd.Series(list(values.values()), index=pd.to_datetime(list(values)))}


def test_a_touch_on_the_call_date_itself_does_not_count():
    """The call is made on 2026-11-25. That day's close (40) is at the level; no later close
    is. "On at least one session AFTER the call date" is FALSE."""
    only_call_day = _closes({"2026-11-24": 30.0, "2026-11-25": 40.0, "2026-11-27": 30.0,
                             "2026-12-01": 31.0})
    res = eh.resolve(_touch(), "2026-11-25", "2026-12-02", only_call_day.get, lambda s, e: None)
    assert res.resolvable and res.outcome == 0
    day_after = _closes({"2026-11-24": 30.0, "2026-11-25": 30.0, "2026-11-27": 40.0,
                         "2026-12-01": 31.0})
    res = eh.resolve(_touch(), "2026-11-25", "2026-12-02", day_after.get, lambda s, e: None)
    assert res.resolvable and res.outcome == 1
    # the same boundary for a level touched from above
    below = _closes({"2026-11-25": 30.0, "2026-11-27": 40.0, "2026-12-01": 41.0})
    res = eh.resolve(_touch("below"), "2026-11-25", "2026-12-02", below.get, lambda s, e: None)
    assert res.resolvable and res.outcome == 0


def test_a_touch_falsifier_is_not_fired_by_the_filing_days_own_close():
    only_filing_day = _closes({"2026-11-24": 30.0, "2026-11-25": 40.0, "2026-11-27": 30.0})
    assert eh._determined_early(_touch(), "2026-11-25", "2026-11-28",
                                only_filing_day.get) is None
    later = _closes({"2026-11-25": 30.0, "2026-11-27": 40.0})
    hit = eh._determined_early(_touch(), "2026-11-25", "2026-11-28", later.get)
    assert hit is not None and hit.outcome == 1


# ── the ledger's claim names the call date it counts from ──────────────────────────────
def test_the_ledger_claim_of_a_touch_prediction_names_the_call_date(tmp_path):
    """A touch level is judged on sessions after the CALL date, and the rendered claim must
    say which date that is — not "the call date"."""
    resolver = {"type": "price_above", "symbol": "ZZZZ", "level": 35, "direction": "above",
                "by_date": "2026-12-31", "mode": "touch"}
    payload = {"event_type": "acquisition_target", "materiality": 0.8, "direction": "bullish",
               "rationale": "Synthetic.",
               "predictions": [{"statement": canonical_statement(resolver), "probability": 0.7,
                                "horizon": "by year end", "resolver": resolver}]}
    doc = EventDocument(document_ref="0000000000-26-000001#1.01", source="8k", symbol="ZZZZ",
                        file_date="2026-11-24", item_code="1.01",
                        text="Synthetic paraphrase: a tender offer at $35.00 per share.")
    res = run_event_call(
        doc, as_of="2026-11-25", prompt_path=str(PROMPT_V2),
        model_call=lambda p, b, m: {"text": json.dumps(payload), "model_id_served": "m",
                                    "usage": {}},
        governor=CostGovernor(GovernorConfig(), str(tmp_path / "spend.jsonl")),
        model_id_requested="m", prompt_version="event_interpreter/v2",
        projected_cost_usd=0.01, raw_dir=str(tmp_path / "raw"),
        ledger_path=tmp_path / "event_calls.jsonl", now_iso="2026-11-25T21:00:00")
    assert res.status == "ok", res.status
    row = json.loads((tmp_path / "event_calls.jsonl").read_text().splitlines()[0])
    assert row["predictions"][0]["claim"] == (
        "ZZZZ closes at or above 35 on at least one session after 2026-11-25 and on or "
        "before 2026-12-31")
    assert "the call date" not in row["predictions"][0]["claim"]


# ── the archiver's SEC rule: a host, not a suffix of one ───────────────────────────────
SEC_HOSTS = ["https://www.sec.gov/files/company_tickers.json",
             "https://data.sec.gov/submissions/CIK0000320193.json",
             "https://sec.gov/x", "https://WWW.SEC.GOV/Archives/x", "https://www.sec.gov:443/x"]
LOOK_ALIKES = ["https://evilsec.gov/x", "https://notsec.gov/files/company_tickers.json",
               "http://xsec.gov", "https://www-sec.gov/x",
               "https://sec.gov.evil.example/x", "https://www.sec.gov.evil.example/x",
               "https://example.com/www.sec.gov/x", "https://example.com/?u=https://www.sec.gov/",
               "https://sec.gov@evil.example/x", "https://secxgov/x", "https://sec.gov.uk/x",
               "https://web.archive.org/web/2025id_/https://www.sec.gov/x"]


@pytest.mark.parametrize("url", SEC_HOSTS)
def test_an_sec_host_gets_the_declared_contact_client_name(url):
    assert arch._is_sec_host(url) is True
    assert (arch._headers_for(url) is arch.SEC_UA) is True


@pytest.mark.parametrize("url", LOOK_ALIKES)
def test_a_look_alike_host_is_not_an_sec_host(url):
    assert arch._is_sec_host(url) is False
    assert (arch._headers_for(url) is arch.SEC_UA) is False


@pytest.mark.parametrize("url", LOOK_ALIKES[:6])
def test_the_contact_client_name_does_not_leave_for_a_look_alike_host(monkeypatch, url):
    """Through `_get`, captured at the wire. The comparisons are made to booleans first so
    that a failure prints no address."""
    sent: list[tuple[bool, bool]] = []

    class _Resp:
        def read(self, n: int = -1) -> bytes:
            return b""

        def __enter__(self):
            return self

        def __exit__(self, *exc: object) -> bool:
            return False

    def fake_open(self, fullurl, data=None, timeout=None):  # noqa: ANN001
        req = fullurl if not isinstance(fullurl, str) else urllib.request.Request(fullurl)
        ua = req.get_header("User-agent")
        sent.append((ua == arch.SEC_UA["User-Agent"], ua == arch.UA["User-Agent"]))
        return _Resp()

    def refuse(*_a: object, **_k: object) -> None:
        raise OSError("network refused by the test")

    monkeypatch.setattr(urllib.request.OpenerDirector, "open", fake_open)
    for name in ("create_connection", "getaddrinfo"):
        monkeypatch.setattr(socket, name, refuse)
    arch._get(url, timeout=1)
    assert len(sent) == 1
    carried_the_contact, carried_the_generic_name = sent[0]
    assert carried_the_contact is False
    assert carried_the_generic_name is True


# ── the isotonic near-tie tolerance ────────────────────────────────────────────────────
def test_x_values_two_resolutions_apart_are_two_points_and_closer_ones_are_one():
    """Hand-worked. x: 0.3 and 0.1 + 0.2 differ in the last bit (5.6e-17) — ONE point;
    0.5 and 0.5 + 2e-15 are two float64 resolutions apart — TWO points.
    y:   0, 1 -> the first point is the mean 0.5 with weight 2;   0 -> 0;   1 -> 1.
    Pooling: 0.5 (w 2) then 0 (w 1) violate -> (1 + 0) / 3 = 1/3 with weight 3; then 1.
    Fitted: 1/3 at 0.3, 1/3 at 0.5, 1 at 0.5 + 2e-15."""
    eps = eh._ISOTONIC_TIE_EPS
    assert eps == 1e-15
    a, b = 0.5, 0.5 + 2e-15
    assert (0.1 + 0.2) - 0.3 < eps <= b - a < 4 * eps
    x, y = [0.3, 0.1 + 0.2, a, b], [0, 1, 0, 1]
    thresholds, fitted = eh._isotonic_fit(x, y)
    assert thresholds.tolist() == [0.3, a, b]
    assert fitted.tolist() == pytest.approx([1 / 3, 1 / 3, 1.0], abs=1e-12)
    got = eh._isotonic_fit_predict(x, y, [0.3, a, b])
    assert got.tolist() == pytest.approx([1 / 3, 1 / 3, 1.0], abs=1e-12)


def test_x_values_exactly_one_resolution_apart_are_two_points():
    """The boundary: 0.0 and 1e-15 are exactly the tolerance apart, which is NOT a tie
    (scikit-learn's rule is `>=`). y: 0 at 0.0, 1 at 1e-15, and 1, 1 on the near-tied pair.
    Two points: fitted 0 at 0.0 and 1 above. One pooled point would read 0.5 at 0.0."""
    x, y = [0.0, 1e-15, 0.3, 0.1 + 0.2], [0, 1, 1, 1]
    assert x[1] - x[0] == eh._ISOTONIC_TIE_EPS
    thresholds, fitted = eh._isotonic_fit(x, y)
    assert thresholds.tolist() == [0.0, 1e-15, 0.3]
    assert fitted.tolist() == [0.0, 1.0, 1.0]


# ── walk-forward recalibration, worked by hand, with no scikit-learn ───────────────────
def _history() -> list[dict]:
    """32 resolved predictions, one per day, each written and resolved on the same day.
      rows  0..14: p = 0.3, three of fifteen came true   (0.2)
      rows 15..29: p = 0.7, twelve of fifteen came true  (0.8)
      row      30: p = 0.7, did not come true
      row      31: p = 0.3, came true

    T-426: the history of a row is every row RESOLVED STRICTLY BEFORE its note date. With
    note day = resolve day and one row per day, that is exactly the rows before it, so the
    hand-worked numbers below are the same under the point-in-time rule."""
    rows = ([(0.3, 1)] * 3 + [(0.3, 0)] * 12 + [(0.7, 1)] * 12 + [(0.7, 0)] * 3
            + [(0.7, 0), (0.3, 1)])
    days = [f"2026-{1 + i // 28:02d}-{1 + i % 28:02d}" for i in range(len(rows))]
    return [{"prediction_id": f"p{i:02d}", "note_date": days[i], "resolve_date": days[i],
             "probability": p, "outcome": o, "resolvable": True, "category": "price_above"}
            for i, (p, o) in enumerate(rows)]


def test_each_row_is_recalibrated_from_the_rows_before_it_only(monkeypatch):
    """MIN_RECAL_HISTORY is 30, so:
      rows 0..29  keep their own probability (fewer than 30 rows precede them);
      row 30      is the first with 30 rows before it. Their map: 0.3 -> 3/15 = 0.2 and
                  0.7 -> 12/15 = 0.8, so its 0.7 becomes 0.8. (Had the fit read row 30
                  itself — p 0.7, false — it would be 12/16 = 0.75.)
      row 31      has rows 0..30 before it: 0.3 -> 3/15 = 0.2, 0.7 -> 12/16 = 0.75; its 0.3
                  becomes 0.2. (Reading itself — p 0.3, true — would give 4/16 = 0.25.)"""
    for name in [n for n in sys.modules if n == "sklearn" or n.startswith("sklearn.")]:
        monkeypatch.setitem(sys.modules, name, None)
    monkeypatch.setitem(sys.modules, "sklearn", None)        # as in the lean image
    monkeypatch.setitem(sys.modules, "sklearn.isotonic", None)
    assert eh.MIN_RECAL_HISTORY == 30
    ordered = eh._order(_history())
    assert [r["prediction_id"] for r in ordered] == [f"p{i:02d}" for i in range(32)]
    eh._recalibrate_inplace(ordered)
    assert [r["_recal_prob"] for r in ordered[:30]] == [r["probability"] for r in ordered[:30]]
    assert ordered[29]["_recal_prob"] == 0.7                 # 29 rows before it: untouched
    assert ordered[30]["_recal_prob"] == pytest.approx(0.8, abs=1e-12)
    assert ordered[31]["_recal_prob"] == pytest.approx(0.2, abs=1e-12)


def test_the_recalibrated_brier_of_the_same_history_by_hand(monkeypatch):
    """Through `_g1_block`, the summary's own path.
      raw:  rows 0..14  3 x (0.3-1)^2 + 12 x 0.3^2 = 1.47 + 1.08 = 2.55
            rows 15..29 12 x 0.3^2 + 3 x 0.7^2     = 1.08 + 1.47 = 2.55
            row 30 0.7^2 = 0.49;  row 31 (0.3-1)^2 = 0.49          -> 6.08 / 32 = 0.19
      recalibrated: the same 5.10 for rows 0..29, then row 30 0.8^2 = 0.64 and
            row 31 (0.2-1)^2 = 0.64                                -> 6.38 / 32 = 0.199375"""
    monkeypatch.setitem(sys.modules, "sklearn", None)
    monkeypatch.setitem(sys.modules, "sklearn.isotonic", None)
    block = eh._g1_block(_history())
    assert block["brier_raw"] == pytest.approx(6.08 / 32, abs=1e-5)
    assert block["brier_recalibrated"] == pytest.approx(6.38 / 32, abs=1e-5)
    assert np.isfinite(block["brier_recalibrated"])
