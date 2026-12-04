"""T-428 — three structural MISSes on every cloud clock census, and what replaced them.

The 2026-12-03 cloud census: `clocks_advanced=18/21 MISSED: similarity_panel_refreshed,
janitor_ran_nightly, fleet_mirror_slice_rolled`. None was a real stall:

  * `fleet_mirror_slice_rolled` read a SNAPSHOT through the dated-series reader and could
    never advance ("no dated rows" on every run of its life);
  * `janitor_ran_nightly` watches a file that exists only on the laptop, which the
    container's state root never holds — so it MISSED forever in the cloud and was
    censused nowhere else. It is now host-scoped and censused by the laptop janitor;
  * `similarity_panel_refreshed` watched a feed nothing schedules and nothing consumes —
    so it was RETIRED (round 2), not scoped: on the laptop it would only have swapped one
    nightly false alarm for another.

These tests drive `run_census` on temp roots shaped like the cloud's and the laptop's, and
the janitor's real `check_census` subprocess. Every scoping rule is checked in its
fail-closed direction: scoping may say "not here, there", and can never turn a miss into a
pass.
"""
from __future__ import annotations

import datetime as dt
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import paper_trader.clock_census as cc  # noqa: E402
from paper_trader.clock_census import (  # noqa: E402
    ADVANCED, CLOCK_NOTES, CLOUD_SIGNAL_ENV, HOST_CLOUD, HOST_LAPTOP, KNOWN_HOSTS, MISS,
    NOT_DUE, NOT_OBSERVABLE, REGISTRY, RETIRED_CLOCKS, SIGNAL_DECLARED, census_line,
    detect_host, run_census)
from paper_trader.cloud_state import DURABLE_DIRS, DURABLE_PATHS  # noqa: E402
from paper_trader.fleet_mirror import SLICE_REL, MirrorSlice, build_slice  # noqa: E402

AS_OF = "2026-12-03"
REAL_SLICE = ROOT / "tests/fixtures/t428_cloud_2026_12_03/fleet_mirror_slice.json"
LAPTOP_CLOCKS = {"janitor_ran_nightly"}
JANITOR_REPORT = "data/state/janitor_report.md"
SIMILARITY_RECEIPT = "data/edgar/similarity_panel_refresh.json"
# The laptop's real receipt as of 2026-12-03 (data/edgar/similarity_panel_refresh.json).
BOOTSTRAP_RECEIPT = {
    "refreshed_at": "2026-08-15T08:17:48.981037+00:00", "ran": False, "returncode": None,
    "error": None, "rows_before": 10860, "rows_after": 10860, "rows_added": 0,
    "newest_decision_date": "2026-06-23", "parse_ok_frac": 0.8486, "budget_days": 45,
    "note": "receipt-only bootstrap: panel NOT rebuilt; clock starts from here",
    "_schema": "similarity_panel_refresh/v1"}


@pytest.fixture(autouse=True)
def _no_platform_signal(monkeypatch):
    """Each test states its host explicitly; the developer's shell never leaks one in."""
    monkeypatch.delenv(CLOUD_SIGNAL_ENV, raising=False)


def _write(root: Path, rel: str, text: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return p


def _slice_clock(root: Path, as_of: str = AS_OF):
    return run_census(root=str(root), as_of=as_of)["detail"]["fleet_mirror_slice_rolled"]


# ---------- (a) the fleet-mirror slice is a SNAPSHOT ----------
def test_the_real_12_03_cloud_slice_ADVANCES_on_its_run_date(tmp_path):
    """The exact bytes S3 held on 2026-12-03, which the old reader called 'no dated rows'."""
    _write(tmp_path, SLICE_REL, REAL_SLICE.read_text())
    got = _slice_clock(tmp_path)
    assert got["status"] == ADVANCED, got
    assert "run_date=2026-12-03" in got["detail"]


def test_the_same_slice_the_NEXT_day_is_a_MISS_that_says_it_did_not_roll(tmp_path):
    _write(tmp_path, SLICE_REL, REAL_SLICE.read_text())
    got = _slice_clock(tmp_path, as_of="2026-12-04")
    assert got["status"] == MISS and "did not roll" in got["detail"], got


def test_a_slice_written_by_the_WRITER_advances(tmp_path):
    """Drive fleet_mirror's own build_slice + MirrorSlice.write, not a hand-made dict."""
    payload = build_slice(account_id="trend_sleeve", strategy="trend_sleeve",
                          run_date=AS_OF, as_of="2026-12-03T14:50:36+00:00", canonical=True,
                          positions={"SPY": 1}, closes={"SPY": 738.86}, tier_cap=10000.0,
                          tier_cash=9261.14)
    MirrorSlice(payload).write(str(tmp_path))
    assert _slice_clock(tmp_path)["status"] == ADVANCED


@pytest.mark.parametrize("body,why", [
    (None, "artifact missing"),
    ("{not json", "unparseable"),
    ("[1, 2]", "unparseable"),
    (json.dumps({"schema": "fleet_mirror/v1", "as_of": AS_OF}), "no run_date"),
    (json.dumps({"schema": "fleet_mirror/v1", "run_date": ""}), "no run_date"),
    (json.dumps({"schema": "fleet_mirror/v1", "run_date": 20261203}), "no run_date"),
    (json.dumps({"schema": "fleet_mirror/v1", "run_date": AS_OF + "T14:50:36"}),
     "did not roll"),
    (json.dumps({"schema": "fleet_mirror/v2", "run_date": AS_OF}), "not the writer's"),
    (json.dumps({"run_date": AS_OF}), "not the writer's"),
    # the OLD reader's shape is not this writer's artifact and must not pass either
    (json.dumps({"days": [{"date": AS_OF}]}), "not the writer's"),
])
def test_every_unreadable_slice_is_a_MISS_that_names_why(tmp_path, body, why):
    if body is not None:
        _write(tmp_path, SLICE_REL, body)
    got = _slice_clock(tmp_path)
    assert got["status"] == MISS and why in got["detail"], got


def test_the_slice_clock_still_covers_its_durable_path():
    clock = next(c for c in REGISTRY if c.name == "fleet_mirror_slice_rolled")
    assert clock.covers == (SLICE_REL,) and SLICE_REL in DURABLE_PATHS


# ---------- (b) host detection, and the record of it ----------
@pytest.mark.parametrize("declared,env,want,signal", [
    (None, {}, None, None),                                   # no signal: undetermined
    (None, {CLOUD_SIGNAL_ENV: "abc"}, HOST_CLOUD, CLOUD_SIGNAL_ENV),   # the Batch platform
    (None, {CLOUD_SIGNAL_ENV: ""}, None, None),               # empty is not a signal
    (HOST_LAPTOP, {}, HOST_LAPTOP, SIGNAL_DECLARED),          # the janitor's declaration
    (HOST_CLOUD, {}, HOST_CLOUD, SIGNAL_DECLARED),
    (HOST_CLOUD, {CLOUD_SIGNAL_ENV: "abc"}, HOST_CLOUD, f"{SIGNAL_DECLARED}+{CLOUD_SIGNAL_ENV}"),
    (HOST_LAPTOP, {CLOUD_SIGNAL_ENV: "abc"}, None, None),     # contradiction: undetermined
    ("mars", {}, None, None),                                 # unknown host: undetermined
    ("mars", {CLOUD_SIGNAL_ENV: "abc"}, None, None),
    # the state bucket is set on the laptop for local runs: it is NOT a cloud signal
    (None, {"ARCHONDEX_PAPER_STATE_BUCKET": "b", "ARCHONDEX_PAPER_STRATEGY": "x"}, None, None),
])
def test_detect_host(declared, env, want, signal):
    host, sig, basis = detect_host(declared, env=env)
    assert (host, sig) == (want, signal), basis
    assert basis


def _cloud_shaped_root(tmp_path: Path) -> Path:
    """What the container's state root holds: the S3 mirror, no laptop-only files."""
    _write(tmp_path, SLICE_REL, REAL_SLICE.read_text())
    _write(tmp_path, "data/state/book_spy_null.json",
           json.dumps({"days": [{"date": AS_OF}]}))
    return tmp_path


def test_IN_THE_CLOUD_the_laptop_clock_is_named_NOT_OBSERVABLE_never_missed(tmp_path,
                                                                            monkeypatch):
    monkeypatch.setenv(CLOUD_SIGNAL_ENV, "job-1")
    c = run_census(root=str(_cloud_shaped_root(tmp_path)), as_of=AS_OF)
    assert c["host"] == HOST_CLOUD and c["host_signal"] == CLOUD_SIGNAL_ENV
    assert CLOUD_SIGNAL_ENV in c["host_basis"]
    unseen = {u["clock"]: u for u in c["not_observable"]}
    assert set(unseen) == LAPTOP_CLOCKS
    assert all(u["observable_on"] == [HOST_LAPTOP] for u in unseen.values())
    assert c["n_not_observable"] == 1
    missed = {m["clock"] for m in c["missed"]}
    assert not (missed & LAPTOP_CLOCKS), "a clock this host cannot see is not a MISS"
    assert c["detail"]["fleet_mirror_slice_rolled"]["status"] == ADVANCED
    # counted separately, and the four counts partition the registry
    assert (c["n_advanced"] + c["n_missed"] + c["n_not_due"] + c["n_not_observable"]
            == len(REGISTRY))
    assert c["n_expected"] == c["n_advanced"] + c["n_missed"]
    line = census_line(c)
    assert "NOT OBSERVABLE on host=cloud (1): laptop-only: janitor_ran_nightly" in line
    assert line.endswith(f"host=cloud via {CLOUD_SIGNAL_ENV}"), line


def test_a_laptop_clock_is_NEVER_counted_ADVANCED_off_its_host_even_with_a_fresh_file(
        tmp_path, monkeypatch):
    """A fresh laptop artifact copied into a cloud root still does not count here: the
    clock is censused where its writer runs, and only there."""
    monkeypatch.setenv(CLOUD_SIGNAL_ENV, "job-1")
    root = _cloud_shaped_root(tmp_path)
    _write(root, JANITOR_REPORT, f"# Janitor nightly report — {AS_OF}\n")
    c = run_census(root=str(root), as_of=AS_OF)
    assert c["detail"]["janitor_ran_nightly"]["status"] == NOT_OBSERVABLE
    assert "janitor_ran_nightly" in {u["clock"] for u in c["not_observable"]}


def test_UNDETERMINED_host_censuses_every_clock_exactly_as_before(tmp_path):
    """No platform signal and no declaration: the laptop clock MISSES on a cloud-shaped
    root, as it did before T-428 — fail-closed, nothing scoped away — and the line says so."""
    c = run_census(root=str(_cloud_shaped_root(tmp_path)), as_of=AS_OF)
    assert c["host"] is None and c["host_signal"] is None
    assert c["n_not_observable"] == 0 and c["not_observable"] == []
    assert LAPTOP_CLOCKS <= {m["clock"] for m in c["missed"]}
    line = census_line(c)
    assert "NOT OBSERVABLE" not in line and "host=undetermined (no signal)" in line


@pytest.mark.parametrize("host", ["mars", "Laptop", ""])
def test_an_UNKNOWN_declared_host_censuses_every_clock(tmp_path, host):
    c = run_census(root=str(_cloud_shaped_root(tmp_path)), as_of=AS_OF, host=host)
    assert c["host"] is None and c["n_not_observable"] == 0
    assert LAPTOP_CLOCKS <= {m["clock"] for m in c["missed"]}


def test_a_declaration_the_platform_contradicts_censuses_every_clock(tmp_path, monkeypatch):
    monkeypatch.setenv(CLOUD_SIGNAL_ENV, "job-1")
    c = run_census(root=str(_cloud_shaped_root(tmp_path)), as_of=AS_OF, host=HOST_LAPTOP)
    assert c["host"] is None and c["n_not_observable"] == 0


@pytest.mark.parametrize("hosts", [(), ("mars",), (HOST_LAPTOP, "mars")])
def test_a_clock_with_no_or_an_UNKNOWN_scope_is_censused_on_every_host(tmp_path,
                                                                      monkeypatch, hosts):
    probe = cc.Clock("t428_probe", lambda root, as_of: cc.ClockResult("t428_probe", MISS,
                                                                      "probe ran"),
                     (), hosts)
    monkeypatch.setattr(cc, "REGISTRY", list(REGISTRY) + [probe])
    for h in (HOST_CLOUD, HOST_LAPTOP):
        c = run_census(root=str(tmp_path), as_of=AS_OF, host=h)
        assert c["detail"]["t428_probe"] == {"status": MISS, "detail": "probe ran"}, (h, c)


def test_a_pre_T428_census_dict_keeps_todays_clean_line():
    line = census_line({"degraded": False, "clocks_advanced": "3/3", "n_not_due": 1,
                        "missed": [], "not_observable": []})
    assert line.endswith("all clocks running")


def test_the_clean_line_never_claims_ALL_clocks_when_some_were_not_observed():
    line = census_line({"degraded": False, "clocks_advanced": "18/18", "n_not_due": 4,
                        "missed": [], "host": HOST_CLOUD, "host_signal": CLOUD_SIGNAL_ENV,
                        "not_observable": [{"clock": "janitor_ran_nightly",
                                            "observable_on": [HOST_LAPTOP]}]})
    assert "all observable clocks running" in line and "all clocks running" not in line
    assert "laptop-only: janitor_ran_nightly" in line


def test_the_HEARTBEAT_records_the_host_and_the_signal_and_NOT_OBSERVABLE_does_not_page(
        tmp_path, monkeypatch):
    """The first in-cloud artifact must prove which host was detected and from what
    signal. And the notify fires on a MISS; a clock this host cannot see is not one —
    that is the cry-wolf this task removes. The block still carries it, by name."""
    from paper_trader.heartbeat import PaperHeartbeat
    monkeypatch.setenv(CLOUD_SIGNAL_ENV, "job-1")
    c = run_census(root=str(_cloud_shaped_root(tmp_path)), as_of=AS_OF)
    c = {**c, "missed": [], "n_missed": 0, "degraded": False}   # isolate the scoping
    fired = []
    hb = PaperHeartbeat(status_path=str(tmp_path / "hb.json"), root=str(tmp_path))
    hb._notify = lambda m: fired.append(m)
    hb.record_clock_census(c)
    st = json.loads((tmp_path / "hb.json").read_text())["clock_census"]
    assert fired == []
    assert (st["host"], st["host_signal"]) == (HOST_CLOUD, CLOUD_SIGNAL_ENV)
    assert CLOUD_SIGNAL_ENV in st["host_basis"]
    assert {u["clock"] for u in st["not_observable"]} == LAPTOP_CLOCKS


# ---------- (b) the scope declarations themselves ----------
def test_every_clock_declares_known_hosts():
    bad = {c.name: c.hosts for c in REGISTRY
           if not c.hosts or any(h not in KNOWN_HOSTS for h in c.hosts)}
    assert not bad, f"declare each clock's hosts from {KNOWN_HOSTS}: {bad}"


def test_a_clock_over_a_DURABLE_artifact_is_observable_in_the_cloud():
    """Durable paths ARE the cloud state. Scoping one of their clocks away from the cloud
    would silence a real clock where it lives — the hiding this design must never allow."""
    durable = set(DURABLE_PATHS) | set(DURABLE_DIRS)
    bad = [c.name for c in REGISTRY if set(c.covers) & durable and HOST_CLOUD not in c.hosts]
    assert not bad, bad


def test_the_only_laptop_only_clock_is_the_janitors_never_synced_report():
    laptop_only = {c.name for c in REGISTRY if HOST_CLOUD not in c.hosts}
    assert laptop_only == LAPTOP_CLOCKS
    for c in REGISTRY:
        if c.name in LAPTOP_CLOCKS:
            assert not set(c.covers) & (set(DURABLE_PATHS) | set(DURABLE_DIRS)), c.name


def test_every_clock_the_cloud_cannot_see_says_where_it_IS_censused():
    for c in REGISTRY:
        if HOST_CLOUD not in c.hosts:
            note = CLOCK_NOTES.get(c.name, "")
            assert "census_review" in note and "NOT_OBSERVABLE" in note, c.name


# ---------- round 2: the similarity clock is RETIRED, and stays retired ----------
def test_a_RETIRED_clock_stays_retired_until_its_condition_is_met():
    """Re-registering a retired clock without meeting its condition (a scheduled refresh
    with a real receipt, then a consumer) must fail here. Meeting it means removing the
    RETIRED_CLOCKS record in the same change — a decision, never a drift."""
    live = {c.name for c in REGISTRY}
    for name, rec in RETIRED_CLOCKS.items():
        assert name not in live, (f"{name} is RETIRED ({rec['retired']}): re-register only "
                                  f"when — {rec['reregister_when']}")
        assert name not in CLOCK_NOTES, f"{name} is retired; its note lives in the record"
        for key in ("retired", "reason", "reregister_when", "artifact"):
            assert rec.get(key), f"{name}: retirement record missing {key!r}"
    assert "similarity_panel_refreshed" in RETIRED_CLOCKS


def test_the_retired_clock_watched_nothing_durable():
    """Retiring it drops no durable path from the covered-or-exempt tripwire."""
    rec = RETIRED_CLOCKS["similarity_panel_refreshed"]
    assert rec["artifact"] == SIMILARITY_RECEIPT
    assert SIMILARITY_RECEIPT not in DURABLE_PATHS


def test_the_110_day_receipt_no_longer_raises_an_alarm_anywhere(tmp_path, monkeypatch):
    """The laptop holds the 2026-08-15 bootstrap receipt; nothing censuses it now, on
    either host — the false alarm is gone rather than moved."""
    _write(tmp_path, SIMILARITY_RECEIPT, json.dumps(BOOTSTRAP_RECEIPT))
    _write(tmp_path, JANITOR_REPORT, f"# Janitor nightly report — {AS_OF}\n")
    for host in (HOST_LAPTOP, None):
        c = run_census(root=str(tmp_path), as_of=AS_OF, host=host)
        assert "similarity_panel_refreshed" not in c["detail"]
        assert "similarity_panel_refreshed" not in census_line(c)


# ---------- (b)/(d) the laptop census: the janitor clock, current and stale ----------
def _report(root: Path, date: str) -> Path:
    _write(root, JANITOR_REPORT, f"# Janitor nightly report — {date}\n")
    return root


def test_on_the_laptop_exactly_the_laptop_clocks_are_censused():
    assert {c.name for c in REGISTRY if cc._observable_on(c, HOST_LAPTOP)} == LAPTOP_CLOCKS


def _janitor():
    import scripts.janitor_nightly as jn
    return jn


def test_the_JANITORS_census_review_PASSES_when_the_report_is_current(tmp_path):
    today = dt.date.today().isoformat()          # the subprocess censuses as of today
    chk = _janitor().check_census(root=_report(tmp_path, today))
    assert chk.name == "census_review" and chk.ok is True, chk.detail
    assert chk.detail.startswith("CLOCK-CENSUS clocks_advanced=1/1 not_due=0 — all "
                                 "observable clocks running"), chk.detail
    assert "NOT OBSERVABLE on host=laptop" in chk.detail
    assert chk.detail.endswith(f"host=laptop via {SIGNAL_DECLARED}"), chk.detail


def test_the_JANITORS_census_review_FAILS_when_the_report_is_3_days_stale(tmp_path):
    stale = (dt.date.today() - dt.timedelta(days=3)).isoformat()
    chk = _janitor().check_census(root=_report(tmp_path, stale))
    assert chk.ok is False, chk.detail
    assert chk.detail.startswith("[CLOCK-CENSUS][ALERT] clocks_advanced=0/1 MISSED: "
                                 "janitor_ran_nightly"), chk.detail
    tail = chk.detail.split("NOT OBSERVABLE", 1)[1]
    assert "janitor_ran_nightly" not in tail, "censused on the laptop, not scoped out of it"


def test_a_census_that_cannot_run_is_a_FAIL_never_a_pass(tmp_path, monkeypatch):
    jn = _janitor()
    false = shutil.which("false") or "/usr/bin/false"
    monkeypatch.setattr(jn, "PY", false)
    chk = jn.check_census(root=tmp_path)
    assert chk.ok is False and "UNVERIFIED" in chk.detail


def test_the_janitor_watch_note_says_it_certifies_only_PREVIOUS_nights():
    note = CLOCK_NOTES["janitor_ran_nightly"]
    assert "PREVIOUS nights" in note and "never tonight's" in note
    # the laptop-asleep ambiguity stays (tests/test_sleep_honest_2026_09_29.py)
    assert "asleep or off" in note and "NO row and NO log" in note


@pytest.mark.parametrize("report_date,status", [
    ("2026-12-03", ADVANCED), ("2026-12-02", NOT_DUE), ("2026-12-01", NOT_DUE),
    ("2026-11-30", MISS)])
def test_the_janitor_clock_on_the_laptop_by_report_age(tmp_path, report_date, status):
    got = run_census(root=str(_report(tmp_path, report_date)), as_of=AS_OF,
                     host=HOST_LAPTOP)["detail"]["janitor_ran_nightly"]
    assert got["status"] == status, got
