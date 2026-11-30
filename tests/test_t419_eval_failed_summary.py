"""T-419 round 2, item B — a failed eval step must not leave a summary that looks current.

`eval_harness.run` appends its log rows and then writes its summary. When it raised in
between, the PREVIOUS summary stayed on disk and the durable push re-uploaded it every day
with a fresh timestamp: the cloud's read "as_of 2026-09-03, 0 of 59 resolvable" for twelve
weeks while the step raised on every run that reached it. Nothing read the file's date —
the census clock that "covers" it has never been able to fire on a real log.

Now: a run that raises first replaces the summary with a FAILED one (the date, the error
class, the last date a real one was written — no metric) and then raises as before; and
the census clock reads the summary, so a failed or stale one is a MISS, never a pass.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

from intelligence.analyst import eval_harness as eh
from paper_trader.clock_census import ADVANCED, MISS, NOT_DUE, census_line, run_census

METRIC_KEYS = {"brier", "base_rate", "n_records", "n_resolvable", "n_unresolvable",
               "calibration_deciles", "by_category", "g1_skill", "by_prompt_version"}
SEPTEMBER = {"as_of": "2026-09-03", "n_records": 59, "n_resolvable": 0, "n_unresolvable": 59,
             "brier": None, "base_rate": None, "g1_skill": {"brier_raw": None}}


def _note(n: int = 3) -> tuple[list[dict], dict]:
    """``n`` price predictions that resolve on 2026-03-02."""
    idx = pd.to_datetime(["2026-01-02", "2026-03-02"])
    prices = {"SPY": pd.Series([600.0, 610.0], index=idx)}
    preds = [{"prediction_id": f"q{i}", "statement": f"q{i}", "probability": 0.6,
              "resolver": {"type": "price_above", "symbol": "SPY", "level": 590.0 + 30 * (i % 2),
                           "direction": "above", "by_date": "2026-03-02", "mode": "terminal"}}
             for i in range(n)]
    return ([{"note_id": "n1", "note_date": "2026-01-02", "model_id": "m",
              "prompt_version": "v1", "predictions": preds}], prices)


def _seed_september(root: Path) -> Path:
    p = root / eh.SUMMARY_REL
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(SEPTEMBER))
    return p


def _run(root: Path, as_of: str = "2026-03-10") -> dict:
    notes, prices = _note()
    return eh.run(as_of, notes=notes, price_fn=prices.get,
                  event_fn=lambda source, event_id: None, root=root)


def _break_summarize(monkeypatch: pytest.MonkeyPatch) -> None:
    """The historical failure: the step raises after appending its rows."""
    def boom(recs):
        raise ModuleNotFoundError("No module named 'sklearn'")
    monkeypatch.setattr(eh, "summarize", boom)


# ── the harness ────────────────────────────────────────────────────────────────────────
def test_a_run_that_raises_replaces_the_old_summary_with_a_failed_one(tmp_path, monkeypatch):
    """THE REGRESSION. The old summary used to survive the failure untouched."""
    summary = _seed_september(tmp_path)
    _break_summarize(monkeypatch)
    with pytest.raises(ModuleNotFoundError):                    # the caller still sees it
        _run(tmp_path)
    on_disk = json.loads(summary.read_text())
    assert on_disk["as_of"] == "2026-03-10"                     # the run date, not September
    assert on_disk["status"] == "failed" and on_disk["degraded"] is True
    assert on_disk["error"] == "ModuleNotFoundError" and "sklearn" in on_disk["error_detail"]
    assert on_disk["last_ok_as_of"] == "2026-09-03"
    assert not (set(on_disk) & METRIC_KEYS), sorted(set(on_disk) & METRIC_KEYS)   # no metrics
    assert eh.summary_failure(on_disk) and "FAILED on 2026-03-10" in eh.summary_failure(on_disk)
    # the rows resolved before the failure are in the log, as before
    assert len(eh._load_log(tmp_path / eh.PRED_LOG_REL)) == 3


def test_a_failure_before_any_row_is_resolved_is_reported_too(tmp_path, monkeypatch):
    summary = _seed_september(tmp_path)
    monkeypatch.setattr(eh, "_load_log",
                        lambda path: (_ for _ in ()).throw(OSError("disk")))
    with pytest.raises(OSError):
        _run(tmp_path)
    on_disk = json.loads(summary.read_text())
    assert (on_disk["status"], on_disk["error"], on_disk["as_of"]) == (
        "failed", "OSError", "2026-03-10")


def test_a_second_failure_keeps_pointing_at_the_last_real_summary(tmp_path, monkeypatch):
    summary = _seed_september(tmp_path)
    _break_summarize(monkeypatch)
    for day in ("2026-03-10", "2026-03-11"):
        with pytest.raises(ModuleNotFoundError):
            _run(tmp_path, day)
    on_disk = json.loads(summary.read_text())
    assert on_disk["as_of"] == "2026-03-11" and on_disk["last_ok_as_of"] == "2026-09-03"


def test_the_next_good_run_writes_a_real_summary_again(tmp_path, monkeypatch):
    summary = _seed_september(tmp_path)
    with monkeypatch.context() as mp:
        _break_summarize(mp)
        with pytest.raises(ModuleNotFoundError):
            _run(tmp_path, "2026-03-10")
    summ = _run(tmp_path, "2026-03-11")
    on_disk = json.loads(summary.read_text())
    assert on_disk == summ and on_disk["status"] == "ok" and on_disk["as_of"] == "2026-03-11"
    assert on_disk["n_resolvable"] == 3 and "degraded" not in on_disk
    assert eh.summary_failure(on_disk) is None


def test_a_failed_summary_that_cannot_be_written_does_not_hide_the_real_error(tmp_path,
                                                                             monkeypatch):
    (tmp_path / eh.SUMMARY_REL).mkdir(parents=True)             # a directory where the file goes
    _break_summarize(monkeypatch)
    with pytest.raises(ModuleNotFoundError):                    # not IsADirectoryError
        _run(tmp_path)


@pytest.mark.parametrize("summ,failed", [
    ({"as_of": "2026-03-10", "status": "ok", "n_records": 3}, False),
    (SEPTEMBER, False),                                         # written before `status` existed
    ({"as_of": "2026-03-10", "status": "failed", "error": "TypeError"}, True),
    ({"as_of": "2026-03-10", "degraded": True}, True),
    ([], True), (None, True), ("ok", True),
])
def test_summary_failure_is_the_one_question_a_reader_asks(summ, failed):
    assert bool(eh.summary_failure(summ)) is failed


# ── the census: a failed or stale summary is a MISS, never a pass ──────────────────────
def _census_root(tmp_path: Path, summary: dict | None) -> Path:
    """A log in the harness's REAL row shape, and (optionally) a summary."""
    intel = tmp_path / "data" / "intel"
    intel.mkdir(parents=True, exist_ok=True)
    (intel / "analyst_predictions.jsonl").write_text(json.dumps({
        "prediction_id": "p1", "note_date": "2026-02-01", "resolve_date": "2026-03-02",
        "resolved_at": "2026-03-10", "resolvable": True, "outcome": 1,
        "probability": 0.6}) + "\n")
    if summary is not None:
        (intel / "analyst_eval_summary.json").write_text(json.dumps(summary))
    return tmp_path


def _eval_clock(root: Path, as_of: str = "2026-03-10") -> dict:
    return run_census(root=str(root), as_of=as_of)["detail"]["eval_scored_when_due"]


def test_the_census_calls_a_failed_summary_a_MISS_and_names_the_error(tmp_path):
    d = _eval_clock(_census_root(tmp_path, {"as_of": "2026-03-10", "status": "failed",
                                            "degraded": True, "error": "ModuleNotFoundError"}))
    assert d["status"] == MISS, d
    assert "FAILED on 2026-03-10" in d["detail"] and "ModuleNotFoundError" in d["detail"]


def test_the_census_calls_a_stale_summary_a_MISS(tmp_path):
    """The twelve weeks: a healthy-looking summary whose date is not today's."""
    d = _eval_clock(_census_root(tmp_path, SEPTEMBER), as_of="2026-11-30")
    assert d["status"] == MISS, d
    assert "as of 2026-09-03, not 2026-11-30" in d["detail"]


def test_the_census_calls_todays_good_summary_ADVANCED(tmp_path):
    d = _eval_clock(_census_root(tmp_path, {"as_of": "2026-03-10", "status": "ok",
                                            "n_records": 1, "n_resolvable": 1}))
    assert d["status"] == ADVANCED and "1 of 1" in d["detail"]


@pytest.mark.parametrize("text", ["{ not json", "[]", "null"])
def test_the_census_calls_an_unreadable_summary_a_MISS(tmp_path, text):
    root = _census_root(tmp_path, None)
    (root / "data/intel/analyst_eval_summary.json").write_text(text)
    assert _eval_clock(root)["status"] == MISS


# T-419 round 3 (N-8): the clock advances on `status == "ok"` and `as_of == the run date`,
# and on nothing else. Round 2 passed anything that was not marked failed.
@pytest.mark.parametrize("summary,names", [
    ({"as_of": "2026-03-10", "status": "FAILED"}, "has status 'FAILED', not 'ok'"),
    ({"as_of": "2026-03-10", "status": "error"}, "has status 'error', not 'ok'"),
    ({"as_of": "2026-03-10", "status": "OK"}, "has status 'OK', not 'ok'"),
    ({"as_of": "2026-03-10", "status": True}, "has status True, not 'ok'"),
    ({"as_of": "2026-03-10", "n_records": 1, "n_resolvable": 1},      # no status: not ours
     "has status None, not 'ok'"),
    ({"as_of": "2026-03-10", "status": "ok", "degraded": True}, "FAILED on 2026-03-10"),
    ({"as_of": "2026-03-10T09:45:00", "status": "ok"},
     "is as of 2026-03-10T09:45:00, not 2026-03-10"),
    ({"as_of": "2026-03-11", "status": "ok"}, "is as of 2026-03-11, not 2026-03-10"),
    ({"as_of": "2026-03-09", "status": "ok"}, "is as of 2026-03-09, not 2026-03-10"),
    ({"status": "ok"}, "is as of None, not 2026-03-10"),
    ({"as_of": "", "status": "ok"}, "is as of '', not 2026-03-10"),
    ({"as_of": 20260310, "status": "ok"}, "is as of 20260310, not 2026-03-10"),
    ({"as_of": ["2026-03-10"], "status": "ok"}, "is as of ['2026-03-10'], not 2026-03-10"),
    ({}, "has status None, not 'ok' and is as of None, not 2026-03-10"),
])
def test_the_census_advances_only_on_status_ok_and_todays_date(tmp_path, summary, names):
    d = _eval_clock(_census_root(tmp_path, summary))
    assert d["status"] == MISS, d
    assert names in d["detail"], d["detail"]


def test_the_census_reads_what_the_harness_really_writes(tmp_path):
    """Writer and reader held together: a real `run` leaves a summary the clock advances
    on — for that day, and for no other."""
    _run(tmp_path, "2026-03-10")                      # writes the log and the summary
    assert _eval_clock(tmp_path, "2026-03-10")["status"] == ADVANCED
    assert _eval_clock(tmp_path, "2026-03-11")["status"] == MISS


def test_a_run_that_raises_is_a_named_MISS_in_the_same_days_census(tmp_path, monkeypatch):
    """End to end: the harness raises, and the census — which runs at the tail of the same
    daily run — reports the eval clock missed, by name, with the error."""
    _seed_september(tmp_path)
    _break_summarize(monkeypatch)
    with pytest.raises(ModuleNotFoundError):
        _run(tmp_path)
    census = run_census(root=str(tmp_path), as_of="2026-03-10")
    assert census["degraded"] is True
    missed = {m["clock"]: m["detail"] for m in census["missed"]}
    assert "ModuleNotFoundError" in missed["eval_scored_when_due"]
    assert "eval_scored_when_due" in census_line(census)


def test_with_no_summary_on_disk_the_old_due_check_still_decides(tmp_path):
    """REPORTED, NOT FIXED (T-419): that due-check reads `resolve_by` / `brier` /
    `scored_at`, which the harness has never written, so on a real-shaped log it can only
    say NOT_DUE — here with a matured prediction that was never resolved. The summary check
    above is what fires on a real run; this test pins the remaining gap so it is visible."""
    intel = tmp_path / "data" / "intel"
    intel.mkdir(parents=True)
    (intel / "analyst_predictions.jsonl").write_text(json.dumps({
        "prediction_id": "p1", "resolve_date": "2026-02-20", "resolved_at": "2026-02-21",
        "resolvable": False, "outcome": None}) + "\n")
    assert _eval_clock(tmp_path)["status"] == NOT_DUE


# ── through the daily driver ───────────────────────────────────────────────────────────
def test_the_daily_run_leaves_a_failed_summary_and_a_missed_clock(tmp_path):
    """`run_paper_cloud_day.main` end to end (the T-412 review harness): the eval step
    raises inside the run; the run still finishes, the heartbeat's register names the raise,
    the census names the missed clock, and the summary on disk says FAILED for that day."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import test_t412_review_locks_2026_11_24 as locks

    def patch(mp: pytest.MonkeyPatch) -> None:
        mp.setattr(eh, "summarize",
                   lambda recs: (_ for _ in ()).throw(ModuleNotFoundError("no sklearn")))
    got = locks._main(tmp_path, patch=patch, armed=False)
    assert got["raised"] is None                                # report-only: never fatal
    assert "EVAL warn: ModuleNotFoundError" in got["out"]
    summ = json.loads((got["root"] / eh.SUMMARY_REL).read_text())
    assert summ["status"] == "failed" and summ["error"] == "ModuleNotFoundError"
    assert summ["as_of"] == str(locks.DAY) and not (set(summ) & METRIC_KEYS)
    reg = got["hb"]["source_register"]
    assert "eval_harness: raised ModuleNotFoundError" in " ".join(reg["problems"])
    missed = {m["clock"]: m["detail"] for m in got["hb"]["clock_census"]["missed"]}
    assert "FAILED" in missed["eval_scored_when_due"]
