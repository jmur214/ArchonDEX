# tests/test_t433_feed_watch.py
"""T-433: the owner hears, once, about a feed that went dark or has a gap.

A fake S3 (a dict of key -> bytes) stands in for the bucket; nothing here reaches a network, and
no test writes outside tmp_path. The heartbeats are written by the real producers
(PaperHeartbeat, SourceRegister, assess_feed_health), so the words the rules look for are the
words the cloud really writes. The last section drives scripts/run_director_pass.sh itself with
stubbed aws, osascript and git.
"""
from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Optional

import pandas as pd
import pytest

from paper_trader import altdata_archive as ad
from paper_trader import source_register as sr
from paper_trader.heartbeat import PaperHeartbeat
from scripts import feed_watch as fw
from scripts import feed_watch_rules as rules

ROOT = Path(__file__).resolve().parents[1]
MORNING = datetime(2026, 12, 16, 13, 0, tzinfo=timezone.utc)          # 07:00 in Chicago
LAST = date(2026, 12, 15)
ACCT1, ACCT2, ACCT3 = "paper_state", "paper_state_offense_sso", "paper_state_ai_trader"


def D(text: str) -> date:
    return date.fromisoformat(text)


def Ds(*texts: str) -> set[date]:
    return {D(t) for t in texts}


@pytest.fixture(autouse=True)
def _no_real_state(monkeypatch, tmp_path):
    """A test that forgets --state-root must not find the real state file, nor a real alert."""
    from scripts import janitor_nightly
    monkeypatch.setattr(janitor_nightly, "CANON", tmp_path / "canon")
    monkeypatch.delenv("PAPER_NOTIFY_WEBHOOK", raising=False)         # PaperHeartbeat posts to it


# --------------------------------------------------------------------------------------
# a healthy world, and ways to break it
# --------------------------------------------------------------------------------------
def a_clock(last_due: date = LAST, skipped: Iterable[date] = ()) -> rules.Clock:
    runs = [d for d in rules.sessions(D("2026-08-06"), last_due) if d not in set(skipped)]
    return rules.Clock(runs=tuple(runs), last_due=last_due)


def heartbeat(day: date, tmp: Path, *, full: bool, run: Optional[dict[str, Any]] = None,
              altdata: Optional[str] = None, problems: Iterable[str] = (),
              missed: Iterable[str] = ()) -> dict[str, Any]:
    """A status file, written by the class that writes the real one."""
    hb = PaperHeartbeat(status_path=str(tmp / "hb.json"), alert_log=str(tmp / "alerts.log"))
    args: dict[str, Any] = dict(reconcile_clean_cycles=3, reconcile_total_cycles=3, halted=False,
                                submitted=0, fills=1, account_explained=True)
    hb.record_run(str(day), **{**args, **(run or {})})
    hb.record_altdata(degraded=altdata is not None, reason=altdata or "3/3 fresh")
    hb.record_news({"degraded": False, "n_new": 1, "n_total": 2, "reason": None})
    if full:
        hb.record_clock_census({"degraded": bool(missed), "clocks_advanced": "18/18",
                                "missed": [{"clock": m, "detail": "stopped"} for m in missed]})
        hb.record_channel_liveness({"degraded": False, "findings": []})
    hb.record_source_register({"degraded": bool(problems), "n_sources": 9 if full else 0,
                               "problems": list(problems), "n_problems": len(list(problems))})
    doc = json.loads((tmp / "hb.json").read_text())
    doc["econ_health"] = {"degraded": False, "findings": []}
    return doc


def parquet(column: str, days: Iterable[date], by: Any = None) -> bytes:
    days = sorted(days)
    if by:
        frame = pd.DataFrame([(str(d), v) for d in days for v in by[1]], columns=[column, by[0]])
    else:
        frame = pd.DataFrame({column: [str(d) for d in days]})
    buf = io.BytesIO()
    frame.to_parquet(buf)
    return buf.getvalue()


class World:
    """The bucket on one morning. ``miss`` holds back days; ``hb`` changes a heartbeat."""

    def __init__(self, tmp: Path, now: datetime = MORNING) -> None:
        self.tmp, self.now = tmp, now
        self.miss: dict[str, set[date]] = {}
        self.hb: dict[str, dict[str, Any]] = {}
        self.down: dict[str, int] = {}                # key -> how many more times it fails
        self.all_down = False
        self.gone: set[str] = set()
        self.raw: dict[str, bytes] = {}
        self.calls: list[str] = []

    def key(self, feed: str) -> str:
        return f"altdata/{rules.HEALTH[feed][0]}"

    def objects(self) -> dict[str, bytes]:
        last = rules.last_due_session(self.now)
        clock = a_clock(last, self.miss.get("archive_run", ()))
        out = {}
        for feed, chk in rules.CHECKS.items():
            days = set(chk.calendar(chk.first, clock)) - self.miss.get(feed, set())
            out[self.key(feed)] = parquet(rules.HEALTH[feed][1], days, chk.by)
        for acct in fw.accounts():
            spec = dict(self.hb.get(acct.prefix, {}))
            day = spec.pop("day", last)
            doc = heartbeat(day, self.tmp, full=acct.full, **spec)
            out[f"{acct.prefix}/data/state/paper_heartbeat.json"] = json.dumps(doc).encode()
        return {k: v for k, v in {**out, **self.raw}.items() if k not in self.gone}

    def reader(self) -> Callable[[str], tuple[Optional[bytes], str]]:
        objects = self.objects()

        def read(key: str) -> tuple[Optional[bytes], str]:
            self.calls.append(key)
            if self.all_down:
                return None, "unreachable: Could not connect to the endpoint URL"
            if self.down.get(key, 0) > 0:
                self.down[key] -= 1
                return None, "unreachable: Connection was closed"
            return (objects[key], "ok") if key in objects else (None, "absent")
        return read


class Watch:
    """The script, morning after morning, as the wrapper calls it."""

    def __init__(self, tmp: Path, known: Optional[dict[str, Any]] = None) -> None:
        self.out, self.root, self.known = tmp / "out", tmp / "root", tmp / "known.json"
        self.known.write_text(json.dumps(known or {"known_states": [], "acknowledged_holes": []}))
        self.state = self.root / fw.STATE_REL
        self.slept: list[float] = []

    def look(self, world: World, *flags: str) -> int:
        return fw.main(["--out-dir", str(self.out), "--state-root", str(self.root), "--known",
                        str(self.known), *flags], reader=world.reader(), now=world.now,
                       sleep=self.slept.append)

    def commit(self, world: World) -> None:
        assert fw.main(["--out-dir", str(self.out), "--state-root", str(self.root), "--commit"],
                       now=world.now) == 0

    def told(self, world: World) -> Optional[tuple[str, str]]:
        """Run, publish, commit. (subject, message), or None when nothing was sent."""
        rc = self.look(world)
        if rc == 0:
            return None
        assert rc == fw.MESSAGE_READY
        self.commit(world)
        return ((self.out / "subject.txt").read_text().strip(),
                (self.out / "message.txt").read_text())


def ids(world: World, known: Optional[rules.Mapping[str, Any]] = None) -> set[str]:
    seen = fw.look(fw.Remote(world.reader(), lambda s: None), world.now, known or {}, {})
    return {f.id for f in seen.faults}


@pytest.fixture
def world(tmp_path) -> World:
    return World(tmp_path)


@pytest.fixture
def watch(tmp_path) -> Watch:
    return Watch(tmp_path)


def test_a_healthy_world_sends_nothing_and_remembers_nothing(world, watch):
    assert ids(world) == set()
    assert watch.told(world) is None
    assert json.loads(watch.state.read_text())["faults"] == {}


# --------------------------------------------------------------------------------------
# every feed is accounted for
# --------------------------------------------------------------------------------------
def test_every_feed_the_cloud_collects_has_a_calendar_or_a_reason():
    assert rules.unclassified() == []
    assert set(rules.CHECKS) <= set(rules.HEALTH), "a calendar for a feed that does not exist"
    assert not set(rules.CHECKS) & set(rules.NOT_CHECKABLE)
    assert all(len(why) > 20 for why in rules.not_checked().values()), rules.not_checked()
    assert set(rules.CHECKS) | set(rules.not_checked()) == {row[0] for row in ad._FEED_HEALTH}


def test_a_feed_added_to_the_cloud_and_forgotten_here_is_reported(world, monkeypatch):
    monkeypatch.setitem(rules.HEALTH, "new_feed", ("data/x.parquet", "day", None))
    assert rules.unclassified() == ["new_feed"]
    assert "unclassified:new_feed" in ids(world)


def test_a_feed_given_up_with_an_exemption_is_listed_with_its_reason(monkeypatch):
    monkeypatch.setitem(rules.HEALTH, "old", ("data/x.parquet", "day", "its source closed"))
    assert rules.unclassified() == [] and rules.not_checked()["old"] == "its source closed"


def test_every_live_source_the_daily_run_reads_has_a_plain_name():
    for s in sr.SOURCES:
        if not s.retired:
            assert rules.plain_name(rules.topic_of_source(s.id, s.rel)) != f"source:{s.id}", s.id
    assert {r for s in sr.SOURCES if not s.retired for r in s.readers} <= set(rules.READERS)


def test_the_receipts_it_reads_are_the_ones_the_collectors_write():
    import importlib
    collector = importlib.import_module("scripts.archive_altdata_t136")
    assert rules.CHECKS["edgar_8k"].receipt == ad.EDGAR_8K_RECEIPT_REL
    assert rules.CHECKS["form4"].receipt == f"{ad.ALT_REL}/{collector.EDGAR_FORM4_RECEIPT}"


# --------------------------------------------------------------------------------------
# the calendars, against days that are facts
# --------------------------------------------------------------------------------------
def missing(feed: str, held: set[date], clock: rules.Clock, excused: Iterable[date] = ()
            ) -> dict[str, set[date]]:
    return {f.id: set(f.days) for f in rules.judge_feed(feed, held, clock, excused)}


def all_days(first: str, last: str) -> set[date]:
    return {d.date() for d in pd.date_range(first, last)}


def test_a_run_day_feed_owes_a_row_for_every_day_the_cloud_ran_and_no_other():
    clock = a_clock(skipped=Ds("2026-10-06"))
    held = set(clock.runs)
    assert D("2026-11-26") not in held                                # Thanksgiving
    assert missing("kalshi", held, clock) == {}
    assert missing("kalshi", held - Ds("2026-10-07"), clock) == {
        "hole:kalshi:2026-10-07": Ds("2026-10-07")}
    assert missing("kalshi", held - Ds("2026-12-14", "2026-12-15"), clock) == {
        "dark:kalshi": Ds("2026-12-14", "2026-12-15")}


def test_short_volume_is_owed_for_every_nyse_session_after_two_chances():
    held = set(rules.sessions(D("2026-07-28"), D("2026-12-14")))
    assert D("2026-11-26") not in held and D("2026-10-12") in held
    assert missing("regsho", held, a_clock()) == {}
    # Columbus Day: the bond market and the banks are shut, the stock exchange is open
    assert missing("regsho", held - Ds("2026-10-12"), a_clock()) == {
        "hole:regsho:2026-10-12": Ds("2026-10-12")}
    # 12-14 was collected on the 15th at the latest; only one run has had the chance
    assert missing("regsho", held - Ds("2026-12-14"), a_clock()) == {}
    assert missing("regsho", held - Ds("2026-12-11", "2026-12-14"), a_clock()) == {
        "dark:regsho": Ds("2026-12-11")}


@pytest.mark.parametrize("feed", ["form4", "edgar_8k", "fred_rate_path"])
def test_sec_and_the_fed_keep_federal_holidays_not_the_exchanges(feed):
    held = all_days("2026-07-01", "2026-12-14")
    first = rules.CHECKS[feed].first
    for closed in ("2026-11-26", "2026-10-12", "2026-11-11", "2026-09-07"):
        assert missing(feed, held - Ds(closed), a_clock()) == {}, closed
    # the day after Thanksgiving is a working day in Washington
    assert missing(feed, held - Ds("2026-11-27"), a_clock()) == {
        f"hole:{feed}:2026-11-27": Ds("2026-11-27")}
    assert missing(feed, held - {first}, a_clock()) == {f"hole:{feed}:{first}": {first}}


def test_the_newest_day_is_not_owed_until_two_runs_have_had_the_chance():
    """SEC posted 2026-12-11's index days late. One morning without a day is not a fault."""
    held = all_days("2026-07-01", "2026-12-11")
    assert missing("form4", held, a_clock()) == {}, "12-14: only the run of the 15th so far"
    assert missing("form4", held, a_clock(D("2026-12-16"))) == {"dark:form4": Ds("2026-12-14")}


def test_good_friday_is_owed_by_sec_but_not_by_the_stock_exchange():
    clock = rules.Clock(runs=tuple(rules.sessions(D("2027-03-01"), D("2027-04-09"))),
                        last_due=D("2027-04-09"))
    friday = D("2027-03-26")
    assert friday in rules.on_federal_days(D("2027-03-01"), clock)
    assert friday not in rules.on_nyse_sessions(D("2027-03-01"), clock)


def test_short_interest_is_owed_for_each_settlement_date_once_finra_was_due_to_post_it():
    held = Ds("2026-07-15", "2026-07-31", "2026-08-14", "2026-08-31", "2026-09-15", "2026-09-30",
              "2026-10-15", "2026-10-30", "2026-11-13", "2026-11-30")
    assert missing("finra_short_interest", held - Ds("2026-11-30"), a_clock()) == {}, "not yet due"
    late = a_clock(D("2026-12-18"))
    assert missing("finra_short_interest", held, late) == {}
    assert missing("finra_short_interest", held - Ds("2026-11-30"), late) == {
        "dark:finra_short_interest": Ds("2026-11-30")}
    # what the archive really held on 2026-12-15: the two dates the old puller never asked for
    assert missing("finra_short_interest", held - Ds("2026-08-14", "2026-11-13"), a_clock()) == {
        "hole:finra_short_interest:2026-08-14": Ds("2026-08-14"),
        "hole:finra_short_interest:2026-11-13": Ds("2026-11-13")}


def test_fails_to_deliver_are_owed_for_days_when_banks_and_exchange_are_both_open():
    held = all_days("2026-07-01", "2026-11-30") - Ds("2026-10-12", "2026-11-11")
    assert missing("sec_ftd", held, a_clock()) == {}, "December's first half is not due yet"
    assert missing("sec_ftd", held - Ds("2026-10-13"), a_clock()) == {
        "hole:sec_ftd:2026-10-13": Ds("2026-10-13")}
    assert rules.ftd_due(D("2026-12-15")) == D("2027-01-12")
    assert rules.ftd_due(D("2026-12-16")) == D("2027-01-22")
    # the second half of November is owed a week after the 15th of December, not before
    half = held - {d for d in held if d > D("2026-11-15")}
    assert missing("sec_ftd", half, a_clock()) == {}
    later = missing("sec_ftd", half, a_clock(D("2026-12-23")))
    assert set(later) == {"dark:sec_ftd"} and min(later["dark:sec_ftd"]) == D("2026-11-16")


def test_the_rate_path_counts_a_day_only_when_every_series_has_it(world):
    col, by = rules.HEALTH["fred_rate_path"][1], rules.CHECKS["fred_rate_path"].by
    frame = pd.read_parquet(io.BytesIO(world.objects()[world.key("fred_rate_path")]))
    frame = frame[~((frame[col] == "2026-10-14") & (frame[by[0]] == "EFFR"))]
    buf = io.BytesIO()
    frame.to_parquet(buf)
    world.raw[world.key("fred_rate_path")] = buf.getvalue()
    assert ids(world) == {"hole:fred_rate_path:2026-10-14"}


def test_the_days_sec_did_not_publish_are_not_our_holes_and_are_remembered(world, watch):
    world.miss["form4"] = Ds("2026-12-08", "2026-12-09")
    receipt = f"altdata/{rules.CHECKS['form4'].receipt}"
    world.raw[receipt] = json.dumps({"index_not_published": ["2026-12-08", "2026-12-09"]}).encode()
    assert watch.told(world) is None
    # the receipt describes one pull; the next one no longer mentions those days
    world.raw[receipt] = json.dumps({"index_not_published": []}).encode()
    assert watch.told(world) is None
    watch.state.unlink()
    assert "gap" in watch.told(world)[0]


def test_missing_the_receipt_excuses_nothing(world):
    world.miss["form4"] = Ds("2026-12-08")
    world.raw[f"altdata/{rules.CHECKS['form4'].receipt}"] = b"{not json"
    assert ids(world) == {"hole:form4:2026-12-08"}


def test_the_days_are_judged_by_new_york_noon():
    at = lambda h, m: datetime(2026, 12, 15, h, m, tzinfo=rules.NEW_YORK)
    assert rules.last_due_session(at(11, 59)) == D("2026-12-14")
    assert rules.last_due_session(at(12, 0)) == D("2026-12-15")
    assert rules.last_due_session(datetime(2026, 11, 27, 13, tzinfo=timezone.utc)) == D("2026-11-25")
    assert rules.last_due_session(datetime(2026, 12, 13, 13, tzinfo=timezone.utc)) == D("2026-12-11")


def test_the_dates_of_every_shape_the_archive_uses():
    good, bad = rules.parse_dates(["20261214", "2026-12-14", "2026-12-15T09:30:00", None,
                                   "Trailer record count 41", "2026-13-01"])
    assert good == Ds("2026-12-14", "2026-12-15") and bad == 3


# --------------------------------------------------------------------------------------
# an archive that cannot be judged is a fault, never a pass
# --------------------------------------------------------------------------------------
@pytest.mark.parametrize("blob, why", [
    (b"not a parquet", "cannot be read"),
    (parquet("other", Ds("2026-12-15")), "no"),
    (parquet(rules.HEALTH["kalshi"][1], ()), "empty"),
], ids=["not-a-parquet", "no-date-column", "no-rows"])
def test_an_archive_file_without_readable_dates_is_a_fault(world, blob, why):
    world.raw[world.key("kalshi")] = blob
    seen = fw.look(fw.Remote(world.reader(), lambda s: None), world.now, {}, {})
    assert [f.id for f in seen.faults] == ["unreadable:kalshi"] and why in seen.faults[0].what


def test_dates_turned_to_rubbish_are_a_fault(world):
    col = rules.HEALTH["regsho"][1]
    good = [str(d) for d in rules.sessions(D("2026-07-28"), D("2026-12-14"))]
    buf = io.BytesIO()
    pd.DataFrame({col: good + ["?"] * 5}).to_parquet(buf)
    world.raw[world.key("regsho")] = buf.getvalue()
    assert ids(world) == {"unreadable:regsho"}


def test_an_archive_file_that_is_gone_is_a_fault(world):
    world.gone.add(world.key("regsho"))
    assert ids(world) == {"unreadable:regsho"}


def test_an_archive_step_that_left_nothing_is_one_fault_not_one_per_feed(world):
    world.miss["archive_run"] = Ds("2026-11-03")
    assert ids(world) == {"hole:archive_run:2026-11-03"}
    assert ids(world, {"archive_run": Ds("2026-11-03")}) == set(), "acknowledged"
    assert ids(world, {"archive_run": Ds("2026-11-04")}) == {"hole:archive_run:2026-11-03"}


def test_when_no_account_ran_the_missing_rows_are_not_a_fourth_fault(world):
    world.miss["archive_run"] = Ds("2026-12-15")
    assert ids(world) == {"dark:archive_run"}
    for prefix in (ACCT1, ACCT2, ACCT3):
        world.hb[prefix] = {"day": D("2026-12-14")}
    assert ids(world) == {"norun:account-1", "norun:account-2", "norun:account-3"}


# --------------------------------------------------------------------------------------
# what the cloud says about itself
# --------------------------------------------------------------------------------------
def test_a_stale_feed_in_the_gates_own_words_is_dark_under_the_feeds_name(world, tmp_path):
    """Through assess_feed_health and record_altdata, so a change of wording there fails here."""
    root = tmp_path / "container"
    for name, (rel, col, exempt) in rules.HEALTH.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        day = {"form4": "2020-01-02", "sec_ftd": "junk"}.get(name, str(date.today()))
        fmt = next(r[4] for r in ad._FEED_HEALTH if r[0] == name)
        text = day.replace("-", "") if fmt == "%Y%m%d" else day
        pd.DataFrame({col: [text]}).to_parquet(path)
    _detail, stale = ad.assess_feed_health(root)
    assert len(stale) == 2, stale
    world.hb[ACCT3] = {"altdata": f"3/3 fresh | STALE/UNMONITORABLE BEYOND BUDGET: {stale}"}
    assert ids(world) == {"dark:form4", "dark:sec_ftd"}
    assert "BEYOND BUDGET: {stale_feeds}" in Path(ad.__file__).read_text()


def test_the_words_for_no_snapshot_and_not_saved_are_the_producers_words(world):
    producers = Path(ad.__file__).read_text() + (ROOT / "scripts/run_paper_cloud_day.py").read_text()
    world.hb[ACCT1] = {"altdata": "ZERO market-snapshot rows landed for 2026-12-15 across [] "}
    assert ids(world) == {"dark:archive_run"} and "ZERO market-snapshot rows" in producers
    for words in ("NOT pushed", "s3_push_failed"):
        world.hb[ACCT1] = {"altdata": f"3/3 fresh | {words}: RuntimeError"}
        assert ids(world) == {"dark:archive_run"}
    assert re.search(r"NOT pushed|s3_push_failed", producers)
    world.hb[ACCT1] = {"altdata": "something nobody has seen before 17"}
    assert ids(world) == {"altdata:something-nobody-has-seen-before"}


def test_a_failed_8k_pull_is_the_8k_feed_going_dark_whoever_complains(world, tmp_path):
    """Through the real SourceRegister: the arrival failed, the reader found nothing."""
    reg = sr.SourceRegister(tmp_path, sr.ACCOUNT_1, str(LAST))
    for step in {s for src in sr.SOURCES for s in src.arrives_by}:
        ok = step != sr.EDGAR_8K_FETCH
        reg.arrived(step, ok=ok, detail="fine" if ok else
                    "edgar_8k: FAILED (no usable EDGAR daily index in 5d)")
    reg.read(sr.INTEL_PULSE)
    reg.outcome(sr.INTEL_PULSE, {}, problem="event interpreter degraded: 8k_panel_stale")
    world.hb[ACCT1] = {"problems": [p for p in reg.block()["problems"]
                                    if "edgar_8k" in p or p.startswith("intel_pulse")]}
    seen = fw.look(fw.Remote(world.reader(), lambda s: None), world.now, {}, {})
    assert [f.id for f in seen.faults] == ["dark:edgar_8k"]
    fault = seen.faults[0]
    # the feed has several readers: what failed comes first, however many "found it" missing
    assert "FAILED (no usable EDGAR daily index in 5d)" in fault.what, fault.what
    assert "event interpreter degraded" in fault.also[0], fault.also
    assert len(fault.also) == 3 and all(" found it " in a for a in fault.also[1:])
    assert "event desk" in fault.affects


def test_a_partial_8k_pull_counts(world):
    world.hb[ACCT1] = {"problems": ["edgar_8k_items: its arrival step edgar_8k_fetch FAILED "
                                    "(edgar_8k: PARTIAL (2 of 5 days))"]}
    assert ids(world) == {"dark:edgar_8k"}


def test_a_reader_that_failed_on_its_own_is_its_own_fault(world):
    world.hb[ACCT1] = {"problems": ["eval_harness: 15 prediction(s) unresolvable for over 3 runs; "
                                    "reasons {'x': 20}"]}
    first = ids(world)
    world.hb[ACCT1] = {"problems": ["eval_harness: 17 prediction(s) unresolvable for over 4 runs; "
                                    "reasons {'y': 31}"]}
    assert first == ids(world) and len(first) == 1, "tomorrow's count is not a new fault"


def test_clocks_channels_and_health_checks_are_reported(world):
    world.hb[ACCT1] = {"missed": ["fleet_mirror_slice_rolled", "archive_feeds_in_budget"]}
    key = f"{ACCT1}/data/state/paper_heartbeat.json"
    doc = json.loads(world.objects()[key])
    doc["econ_health"]["findings"] = [{"channel": "stale_data", "status": "tripped", "detail": "x"},
                                      {"channel": "no_trade", "status": "ok"}]
    doc["channel_liveness"]["findings"] = [{"channel": "f", "consumer": "c",
                                            "status": "NEVER_ALIVE", "detail": "0 of 9"}]
    world.raw[key] = json.dumps(doc).encode()
    assert ids(world) == {"clock:fleet_mirror_slice_rolled", "econ:account-1:stale_data",
                          "channel:c:f"}


@pytest.mark.parametrize("block, value, expected", [
    ("last_run", {"halted": True}, "run:account-1:halted"),
    ("last_run", {"reconcile_clean_cycles": 1}, "run:account-1:reconcile"),
    ("last_run", {"account_explained": False}, "run:account-1:unexplained-position"),
    ("last_run", {"census_failures": ["n_trades"]}, "run:account-1:census"),
    ("last_run", {"canonical": False, "reason": "odd"}, "run:account-1:other"),
    ("corporate_actions", {"frozen": {"SPY": "split 2:1"}}, "run:account-1:frozen:SPY"),
    ("corporate_actions", {"noncanonical_reasons": ["seeding marks for AGG"]},
     "run:account-1:corporate-action:seeding-marks-for-agg"),
    ("corporate_actions", {"feed": {"available": False, "reason": "HTTP 500"}},
     "dark:stock_splits"),
    ("news", {"degraded": True, "reason": "401"}, "dark:news"),
    ("source_register", {"failed": True, "n_sources": None}, "register:account-1"),
    ("source_register", {"degraded": True}, "register:account-1"),
    ("clock_census", {"degraded": True}, "clocks:unstated"),
])
def test_each_thing_a_heartbeat_can_say_is_one_fault(world, block, value, expected):
    key = f"{ACCT1}/data/state/paper_heartbeat.json"
    doc = json.loads(world.objects()[key])
    doc[block] = {**doc.get(block, {}), **value}
    world.raw[key] = json.dumps(doc).encode()
    assert ids(world) == {expected}


def test_an_account_that_did_not_run_is_one_fault_and_its_old_blocks_are_ignored(world):
    world.hb[ACCT3] = {"day": D("2026-12-11"), "altdata": "ZERO market-snapshot rows landed"}
    seen = fw.look(fw.Remote(world.reader(), lambda s: None), world.now, {}, {})
    assert [f.id for f in seen.faults] == ["norun:account-3"]
    assert seen.faults[0].days == frozenset(Ds("2026-12-14", "2026-12-15"))
    assert "heartbeat:account-3" in seen.blind


def test_a_holiday_is_not_a_missed_run(tmp_path):
    world = World(tmp_path, datetime(2026, 11, 27, 13, tzinfo=timezone.utc))
    assert ids(world) == set()
    assert a_clock(D("2026-11-25")).last_due == rules.last_due_session(world.now)


def test_a_run_that_died_before_its_information_steps_is_reported(world, tmp_path):
    key = f"{ACCT1}/data/state/paper_heartbeat.json"
    hb = PaperHeartbeat(status_path=str(tmp_path / "x.json"), alert_log=str(tmp_path / "n"))
    hb.record_run(str(LAST), reconcile_clean_cycles=3, reconcile_total_cycles=3, halted=False,
                  submitted=0, fills=0, account_explained=True)
    world.raw[key] = (tmp_path / "x.json").read_bytes()
    assert ids(world) == {"tail:account-1"}


def test_a_heartbeat_that_is_not_json_is_a_thing_it_could_not_see(world):
    world.raw[f"{ACCT3}/data/state/paper_heartbeat.json"] = b"{"
    assert ids(world) == {"blind:heartbeat:account-3"}


# --------------------------------------------------------------------------------------
# when it writes to the owner
# --------------------------------------------------------------------------------------
def later(world: World, days: int) -> World:
    world.now += timedelta(days=days)
    return world


def test_a_new_fault_is_told_once_with_the_first_line_saying_what_and_since_when(world, watch):
    world.miss["regsho"] = Ds("2026-12-09", "2026-12-10", "2026-12-11", "2026-12-14")
    subject, message = watch.told(world)
    first = message.splitlines()[0]
    assert "Daily short-sale volume" in first and "2026-12-08" in first and "2026-12-09" in first
    assert "dark since 2026-12-09" in subject
    assert "What it affects:" in message and "Where to look:" in message
    world.miss["regsho"] |= Ds("2026-12-15")
    assert watch.told(later(world, 1)) is None                  # longer, but the same fault


def test_several_faults_are_one_message(world, watch):
    world.miss.update(regsho=Ds("2026-10-20"), form4=Ds("2026-10-20", "2026-10-28"),
                      kalshi=Ds("2026-12-15"))
    subject, message = watch.told(world)
    assert subject.startswith("ArchonDEX feeds: Kalshi market prices: dark since 2026-12-15")
    assert subject.endswith("(+3 more)")
    assert message.count("What it affects:") == 3, "two gaps of one feed share the explanation"
    assert message.count("2026-10-20") == 2 and "2026-10-28" in message


def test_the_weekly_reminder_lists_everything_open_and_comes_once(world, watch):
    world.miss["regsho"] = Ds("2026-10-20")
    assert watch.told(world)
    assert all(watch.told(later(world, 1)) is None for _ in range(6))
    subject, message = watch.told(later(world, 1))
    assert subject.startswith("ArchonDEX feeds, still open: Daily short-sale volume")
    assert "2026-10-20" in message.splitlines()[0]
    assert watch.told(later(world, 1)) is None


def test_a_second_fault_is_new_and_carries_the_first_with_it(world, watch):
    world.miss["regsho"] = Ds("2026-10-20")
    watch.told(world)
    world.miss["form4"] = Ds("2026-10-20")
    subject, message = watch.told(later(world, 2))
    assert "Insider trades" in subject and "more)" not in subject
    assert "Still open, told before:\n- Daily short-sale volume" in message
    assert "first reported 2026-12-16" in message
    # the second email told both again: the weekly clock starts over for both
    assert all(watch.told(later(world, 1)) is None for _ in range(6))


def test_a_recovery_is_noted_once_and_never_sends_by_itself(world, watch):
    world.miss["regsho"] = Ds("2026-10-20")
    watch.told(world)
    world.miss.clear()
    assert watch.told(later(world, 1)) is None
    assert len(json.loads(watch.state.read_text())["back"]) == 1
    world.miss["form4"] = Ds("2026-10-20")
    _, message = watch.told(later(world, 1))
    assert "No longer open:\n- 2026-12-17: cleared: Daily short-sale volume" in message
    world.miss["kalshi"] = Ds("2026-10-20")
    assert "No longer open" not in watch.told(later(world, 1))[1]


def test_a_fault_that_comes_and_goes_within_a_week_is_one_fault(world, watch):
    bad = {"problems": ["news_panel: its arrival step news_recent_pull FAILED (timeout)"]}
    world.hb[ACCT1] = bad
    assert watch.told(world)
    for state in ({}, bad, {}, bad):
        world.hb[ACCT1] = state
        assert watch.told(later(world, 1)) is None
    world.hb[ACCT1] = {}
    for _ in range(9):
        assert watch.told(later(world, 1)) is None
    world.hb[ACCT1] = bad
    assert "The news feed" in watch.told(later(world, 1))[0]


def test_a_fault_that_returns_after_the_laptop_was_off_for_weeks_is_new(world, watch):
    bad = {"problems": ["news_panel: its arrival step news_recent_pull FAILED (timeout)"]}
    world.hb[ACCT1] = bad
    watch.told(world)
    world.hb.clear()
    watch.told(later(world, 1))
    world.hb[ACCT1] = bad
    subject, message = watch.told(later(world, 20))
    assert "still open" not in subject and "2027-01-05" in message.splitlines()[0]


def test_a_second_outage_of_the_same_feed_within_a_week_is_new(world, watch):
    world.now = datetime(2026, 12, 10, 13, tzinfo=timezone.utc)
    world.miss["regsho"] = Ds("2026-12-07")
    assert ids(world) == {"dark:regsho"}
    watch.told(world)
    world.miss.clear()
    assert watch.told(later(world, 1)) is None
    world.miss["regsho"] = Ds("2026-12-11")
    later(world, 5)
    assert ids(world) == {"dark:regsho"}
    assert "dark since 2026-12-11" in watch.told(world)[0]


def test_a_dark_feed_that_comes_back_with_a_gap_is_still_the_same_fault(world, watch):
    gone = Ds("2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10")
    world.now = datetime(2026, 12, 11, 13, tzinfo=timezone.utc)
    world.miss["form4"] = gone
    assert "dark since 2026-12-07" in watch.told(world)[0]
    later(world, 5)
    assert ids(world) == {"hole:form4:2026-12-07"}
    assert watch.told(world) is None
    world.miss["form4"] = Ds("2026-12-09")                      # two thirds were recovered
    assert watch.told(world) is None
    world.miss["form4"] = Ds("2026-12-09") | Ds("2026-10-20")   # this one is new
    assert "2026-10-20" in watch.told(later(world, 1))[0]


def test_a_gap_left_by_a_pull_the_cloud_called_partial_is_the_same_fault(world, watch):
    """The heartbeat speaks a day before the calendar can: no missing days are known yet."""
    world.now = datetime(2026, 12, 9, 13, tzinfo=timezone.utc)
    world.hb[ACCT1] = {"problems": ["edgar_8k_items: its arrival step edgar_8k_fetch FAILED "
                                    "(edgar_8k: PARTIAL (1 day))"]}
    assert watch.told(world)
    world.hb.clear()
    world.miss["edgar_8k"] = Ds("2026-12-07")
    later(world, 3)
    assert ids(world) == {"hole:edgar_8k:2026-12-07"} and watch.told(world) is None


def test_an_old_gap_is_not_explained_by_a_pull_that_failed_today(world, watch):
    world.hb[ACCT1] = {"problems": ["edgar_8k_items: its arrival step edgar_8k_fetch FAILED (x)"]}
    watch.told(world)
    world.hb.clear()
    world.miss["edgar_8k"] = Ds("2026-11-24")
    assert "a gap, 2026-11-24" in watch.told(later(world, 1))[0]


def test_days_that_were_held_and_are_lost_again_are_new(world, watch):
    world.miss["regsho"] = Ds("2026-10-20")
    watch.told(world)
    world.miss["regsho"] = Ds("2026-10-20", "2026-10-21", "2026-10-22")
    assert "2026-10-20 to 2026-10-22" in watch.told(later(world, 1))[0]


def test_since_is_the_first_day_it_was_seen_even_in_the_reminder(world, watch):
    world.hb[ACCT1] = {"problems": ["news_panel: its arrival step news_recent_pull FAILED (x)"]}
    assert "First seen on 2026-12-15." in watch.told(world)[1].splitlines()[0]
    subject, message = watch.told(later(world, 7))
    assert "dark since 2026-12-15" in subject
    assert "First seen on 2026-12-15." in message.splitlines()[0]


def test_a_failed_publish_is_tried_again_the_next_morning(world, watch):
    world.miss["regsho"] = Ds("2026-10-20")
    assert watch.look(world) == fw.MESSAGE_READY                # the wrapper did not commit
    assert not watch.state.exists()
    assert "2026-10-20" in watch.told(later(world, 1))[0]
    assert watch.told(later(world, 1)) is None


def test_a_commit_without_a_message_fails(watch, world):
    with pytest.raises(FileNotFoundError):
        fw.main(["--out-dir", str(watch.out), "--state-root", str(watch.root), "--commit"])


# --------------------------------------------------------------------------------------
# when it cannot see
# --------------------------------------------------------------------------------------
@pytest.mark.parametrize("text", ["{", "[]", '{"_schema": "other", "faults": {}}',
                                  '{"_schema": "feed_watch/v1", "faults": {"x": {}}, "back": [],'
                                  ' "not_published": {}}'])
def test_an_unreadable_state_is_told_kept_and_everything_listed_again(world, watch, text):
    world.miss["regsho"] = Ds("2026-10-20")
    watch.told(world)
    watch.state.write_text(text)
    _, message = watch.told(later(world, 1))
    assert "lost its memory" in message and "2026-10-20" in message
    kept = list(watch.state.parent.glob("*.unreadable-*"))
    assert [k.read_text() for k in kept] == [text]
    assert watch.told(later(world, 1)) is None


def test_one_flaky_read_is_retried_and_does_not_page(world, watch):
    world.down[world.key("regsho")] = 2
    assert watch.told(world) is None
    assert watch.slept == [fw.WAIT_S] * 2


def test_a_gap_is_not_called_closed_because_its_file_became_unreadable(world, watch):
    world.miss["regsho"] = Ds("2026-10-20")
    watch.told(world)
    world.raw[world.key("regsho")] = b"junk"
    _, message = watch.told(later(world, 1))
    assert "cannot be read" in message.splitlines()[0]
    assert "2026-10-20" in message and "could not be checked today" in message


def test_a_fault_two_accounts_reported_waits_for_both_to_say_it_is_over(world, watch):
    bad = {"altdata": "3/3 fresh | STALE/UNMONITORABLE BEYOND BUDGET: ['cef(9d>4d)']"}
    world.hb.update({ACCT1: bad, ACCT3: bad})
    assert "dark:cef" in ids(world)
    watch.told(world)
    world.hb = {ACCT3: {"day": D("2026-12-15")}}
    _, message = watch.told(later(world, 1))                     # account 3 did not run
    assert "could not be checked today" in message and "No longer open" not in message


def test_a_feed_the_archive_shows_whole_is_closed_whoever_did_not_run(world, watch):
    world.miss["regsho"] = Ds("2026-12-10", "2026-12-11", "2026-12-14")
    world.hb[ACCT3] = {"altdata": "3/3 fresh | STALE/UNMONITORABLE BEYOND BUDGET: "
                                  "['regsho(9d>5d)']"}
    assert ids(world) == {"dark:regsho"}
    watch.told(world)
    world.miss.clear()
    world.hb = {ACCT3: {"day": D("2026-12-15")}}
    _, message = watch.told(later(world, 1))
    assert "No longer open:\n- 2026-12-17: cleared: Daily short-sale volume" in message


def test_an_object_that_stays_unreadable_is_told_and_its_faults_stay_open(world, watch):
    world.miss["regsho"] = Ds("2026-10-20")
    watch.told(world)
    world.down[world.key("regsho")] = 99
    subject, message = watch.told(later(world, 1))
    assert "could not read the archive of Daily short-sale volume" in message.splitlines()[0]
    assert "2026-10-20" in message and "could not be checked today" in message
    world.down.clear()
    assert watch.told(later(world, 1)) is None                   # seen again: still the same gap
    assert list(json.loads(watch.state.read_text())["faults"])[-1] == "hole:regsho:2026-10-20"


def test_s3_unreachable_is_one_fault_and_clears_nothing(world, watch):
    world.miss["regsho"] = Ds("2026-10-20")
    watch.told(world)
    world.all_down = True
    subject, message = watch.told(later(world, 1))
    assert "could not read anything from S3" in subject + message
    assert message.count("What it affects:") == 1
    assert "2026-10-20" in message and "could not be checked today" in message
    assert len(watch.slept) == fw.ATTEMPTS - 1, "only the first object is retried"
    assert watch.told(later(world, 1)) is None
    world.all_down = False
    assert watch.told(later(world, 1)) is None


def test_a_hung_network_ends_in_a_message_not_in_a_killed_process():
    ticks = iter(range(0, 100_000, 400))
    asked: list[str] = []

    def hung(key: str) -> tuple[None, str]:
        asked.append(key)
        raise subprocess.TimeoutExpired("aws", 120)
    remote = fw.Remote(hung, lambda s: None, clock=lambda: float(next(ticks)))
    answers = [remote.get(f"k{i}") for i in range(16)]
    assert len(asked) == 2 and all(a[0] is None for a in answers) and remote.nothing_answered
    assert "TimeoutExpired" in answers[0][1] and "ran out of time" in answers[-1][1]


def test_through_the_real_reader_a_dead_login_and_a_missing_file_stay_different(monkeypatch):
    from scripts import ledger_backup

    def answer(err: bytes) -> tuple[Optional[bytes], str]:
        monkeypatch.setattr(ledger_backup, "_aws",
                            lambda args, **kw: subprocess.CompletedProcess(args, 1, b"", err))
        return fw.Remote(ledger_backup.read_remote, lambda s: None).get("k")
    assert answer(b"An error occurred (404) when calling HeadObject: Not Found")[1] == "absent"
    assert answer(b"Unable to locate credentials")[1].startswith("unreachable")


def test_no_evidence_of_any_run_is_said_and_no_calendar_is_guessed(world):
    for feed in fw.RUN_STAMPED:
        world.gone.add(world.key(feed))
    found = ids(world)
    assert "blind:archive:runs" in found and not any(f.startswith("hole:") for f in found)


# --------------------------------------------------------------------------------------
# declared exceptions
# --------------------------------------------------------------------------------------
HALTED = {"run": dict(halted=True, reconcile_clean_cycles=0, account_explained=False)}
REAL_KNOWN = json.loads(fw.KNOWN.read_text())


def known(expires: str = "2027-01-29", **over: Any) -> dict[str, Any]:
    entry = {"ids": ["run:account-2:halted", "run:account-2:reconcile",
                     "run:account-2:unexplained-position"],
             "reason": "halted on purpose since the split", "declared": "2026-12-15",
             "expires": expires}
    return {"known_states": [{**entry, **over}], "acknowledged_holes": []}


def test_the_tracked_list_is_valid_and_covers_account_2_as_it_stands_today(world, tmp_path):
    listed = fw.load_known(fw.KNOWN, D("2026-12-16"))
    assert listed.faults == [] and listed.holes == {}
    key = f"{ACCT2}/data/state/paper_heartbeat.json"
    doc = heartbeat(LAST, tmp_path, full=False, **HALTED)
    doc["corporate_actions"] = {"frozen": {"MTUM": "split never applied"},
                                "noncanonical_reasons": ["FROZEN MTUM"]}
    world.raw[key] = json.dumps(doc).encode()
    watch = Watch(tmp_path, REAL_KNOWN)
    assert watch.told(world) is None
    doc["corporate_actions"]["frozen"]["VOO"] = "split 2:1"
    world.raw[key] = json.dumps(doc).encode()
    subject, message = watch.told(world)
    assert "VOO is frozen" in message and "halted" not in message


def test_account_2_is_silent_only_about_what_was_declared(world, tmp_path):
    watch = Watch(tmp_path, known())
    world.hb[ACCT2] = HALTED
    assert watch.told(world) is None
    world.hb[ACCT2] = {**HALTED, "day": D("2026-12-14")}
    assert "no cloud run is recorded for 2026-12-15" in watch.told(world)[1]


def test_a_declaration_expires_on_its_day_and_the_fault_says_so(world, tmp_path):
    watch = Watch(tmp_path, known("2026-12-17"))
    world.hb[ACCT2] = HALTED
    assert watch.told(world) is None
    assert watch.told(later(world, 1)) is None                   # the 17th itself is covered
    _, message = watch.told(later(world, 1))
    assert "trading is halted" in message
    assert "declared as known until 2026-12-17; that has expired" in message


@pytest.mark.parametrize("bad", [{"reason": ""}, {"expires": "2027-12-15"}, {"expires": "soon"},
                                 {"expires": "2026-12-01"}, {"ids": []}, {"ids": [""]},
                                 {"declared": None}])
def test_an_incomplete_declaration_hides_nothing_and_is_reported(world, tmp_path, bad):
    watch = Watch(tmp_path, known(**bad))
    world.hb[ACCT2] = HALTED
    _, message = watch.told(world)
    assert "bad entry" in message and "trading is halted" in message


def test_an_unreadable_list_hides_nothing_and_is_reported(world, tmp_path):
    watch = Watch(tmp_path)
    watch.known.write_text("{")
    world.hb[ACCT2] = HALTED
    _, message = watch.told(world)
    assert "list of declared exceptions" in message and "trading is halted" in message


def test_an_acknowledged_hole_is_exactly_its_days(world, tmp_path):
    entry = {"feed": "kalshi", "days": ["2026-10-20"], "acknowledged": "2026-12-15",
             "reason": "the provider was down all day and keeps no history"}
    watch = Watch(tmp_path, {"known_states": [], "acknowledged_holes": [entry]})
    world.miss["kalshi"] = Ds("2026-10-20")
    assert watch.told(world) is None
    world.miss["kalshi"] = Ds("2026-10-20", "2026-10-21")
    assert "2026-10-21" in watch.told(world)[0]
    watch.known.write_text(json.dumps({"known_states": [], "acknowledged_holes": [
        {**entry, "reason": "?"}]}))
    assert "2026-10-20" in watch.told(later(world, 1))[1]


def test_a_fault_declared_after_it_was_told_is_closed_as_declared(world, tmp_path):
    watch = Watch(tmp_path)
    world.hb[ACCT2] = HALTED
    watch.told(world)
    watch.known.write_text(json.dumps(known()))
    assert watch.told(later(world, 1)) is None
    assert all("now a declared exception" in b["what"]
               for b in json.loads(watch.state.read_text())["back"])


# --------------------------------------------------------------------------------------
# the message itself
# --------------------------------------------------------------------------------------
def test_nothing_private_gets_into_an_email(world, watch):
    secret = "owner.name+x@mail.example.com /Users/somebody/Dev/x api_key=abc123 token: zzz9"
    world.hb[ACCT1] = {"altdata": f"odd failure {secret}",
                       "problems": [f"news_panel: its arrival step news_recent_pull FAILED ({secret})",
                                    f"eval_harness: raised ValueError: bad; {secret}"]}
    subject, message = watch.told(world)
    for part in ("owner.name", "example.com", "somebody", "abc123", "zzz9"):
        assert part not in subject + message, part
    assert "<address>" in message


def test_the_subject_fits_what_sns_accepts(world, watch):
    reason = "é" * 30 + " " + "long words " * 30
    world.hb[ACCT1] = {"altdata": reason}
    subject, _ = watch.told(world)
    assert subject.isascii() and len(subject) < 100 and "\n" not in subject


def test_a_dry_run_prints_the_email_and_writes_nothing(world, watch, capsys):
    world.miss["regsho"] = Ds("2026-10-20")
    assert watch.look(world, "--dry-run") == 0
    shown = capsys.readouterr().out
    assert "would send" in shown and "Subject: ArchonDEX feeds" in shown
    assert not watch.out.exists() and not watch.root.exists()


def test_a_drill_is_labelled_everywhere_and_never_touches_the_state(world, watch):
    assert watch.look(world, "--drill") == fw.MESSAGE_READY, "a drill always has a message"
    assert "nothing is wrong" in (watch.out / "message.txt").read_text()
    world.miss["regsho"] = Ds("2026-10-20")
    watch.told(world)
    before = watch.state.read_bytes()
    assert watch.look(later(world, 8), "--drill") == fw.MESSAGE_READY
    subject, message = ((watch.out / n).read_text() for n in ("subject.txt", "message.txt"))
    assert subject.startswith("DRILL - ") and message.startswith("DRILL.")
    assert "2026-10-20" in message
    assert fw.main(["--out-dir", str(watch.out), "--state-root", str(watch.root), "--commit",
                    "--drill"]) == 0
    assert watch.state.read_bytes() == before
    assert not (watch.out / "pending_state.json").exists()


def test_the_state_lives_in_the_canonical_worktree_and_is_never_tracked(tmp_path):
    assert fw.state_path(None) == tmp_path / "canon" / fw.STATE_REL
    # The rule is read from the tracked .gitignore inside a scratch repo. In a worktree whose
    # data/ entries are symlinks (the janitor's), git refuses any path under them with exit
    # 128, so asking ROOT itself failed the 2026-12-18 nightly suite with nothing wrong.
    scratch = tmp_path / "ignore_check"
    scratch.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=scratch, check=True)
    (scratch / ".gitignore").write_bytes((ROOT / ".gitignore").read_bytes())
    for rel in (fw.STATE_REL, "data/logs/director_pass/feed_watch/message.txt"):
        (scratch / rel).parent.mkdir(parents=True, exist_ok=True)
        (scratch / rel).write_text("{}")
        done = subprocess.run(
            ["git", "-c", f"core.excludesFile={os.devnull}", "check-ignore", "-q", rel],
            cwd=scratch)
        assert done.returncode == 0, f"{rel} would be tracked"
        tracked = subprocess.run(["git", "ls-files", "--error-unmatch", rel],
                                 cwd=ROOT, capture_output=True)
        assert tracked.returncode != 0, f"{rel} is tracked"


# --------------------------------------------------------------------------------------
# the wrapper: scripts/run_director_pass.sh, run for real with stubs around it
# --------------------------------------------------------------------------------------
WRAPPER = ROOT / "scripts/run_director_pass.sh"
TOPIC = "arn:aws:sns:us-east-1:407539788432:archondex-paper-alerts"


class Wrapper:
    """A copy of the wrapper in a temp repo. aws, osascript and git only record what they were
    asked. The feed watch is the REAL script's main(), on a fake bucket; every other python
    call is a stub."""

    def __init__(self, tmp: Path, world: World) -> None:
        self.tmp, self.world = tmp, world
        self.repo, stubs = tmp / "repo", tmp / "stubs"
        for d in (self.repo / "scripts", self.repo / ".venv/bin", stubs, tmp / "said"):
            d.mkdir(parents=True)
        self.root, self.bucket = tmp / "wroot", tmp / "bucket.json"
        self.state = self.root / fw.STATE_REL
        (tmp / "aws_rc").write_text("0")
        (tmp / "known.json").write_text('{"known_states": [], "acknowledged_holes": []}')
        (stubs / "aws").write_text(
            f'#!/bin/bash\nn=$(ls "{tmp}/said" | wc -l | tr -d " ")\n'
            f'printf "%s\\n" "$@" > "{tmp}/said/$n"\nexit $(cat "{tmp}/aws_rc")\n')
        for name in ("osascript", "git"):
            (stubs / name).write_text(f'#!/bin/bash\necho "{name} $*" >> "{tmp}/other"\n')
        (tmp / "driver.py").write_text(
            "import base64, json, sys\nfrom datetime import datetime\n"
            f"sys.path.insert(0, {str(ROOT)!r})\n"
            "from scripts import feed_watch as fw\n"
            f"doc = json.load(open({str(self.bucket)!r}))\n"
            "if doc.get('crash'): raise RuntimeError('drill crash')\n"
            "blobs = {k: base64.b64decode(v) for k, v in doc['objects'].items()}\n"
            "read = lambda k: (blobs[k], 'ok') if k in blobs else (None, 'absent')\n"
            f"raise SystemExit(fw.main(sys.argv[1:] + ['--state-root', {str(self.root)!r}, "
            f"'--known', {str(tmp / 'known.json')!r}], reader=read, "
            "now=datetime.fromisoformat(doc['now']), sleep=lambda s: None))\n")
        (self.repo / ".venv/bin/python").write_text(
            f'#!/bin/bash\necho "py $*" >> "{tmp}/other"\n'
            'if [ "$1" = scripts/feed_watch.py ]; then shift; '
            f'exec "{sys.executable}" "{tmp}/driver.py" "$@"; fi\nexit 0\n')
        for f in (*stubs.iterdir(), self.repo / ".venv/bin/python"):
            f.chmod(0o755)
        src = WRAPPER.read_text()
        for real in ("/opt/homebrew/bin/aws", "/usr/local/bin/aws", "/usr/bin/aws"):
            src = src.replace(real, str(stubs / "aws"))
        (self.repo / "scripts/run_director_pass.sh").write_text(src)
        self.path = f"{stubs}:/usr/bin:/bin:/usr/sbin:/sbin"

    def morning(self, crash: bool = False, **env: str) -> list[list[str]]:
        """One 07:00 firing. Returns the arguments of each aws call it made."""
        import base64
        objects = {k: base64.b64encode(v).decode() for k, v in self.world.objects().items()}
        self.bucket.write_text(json.dumps({"objects": objects, "crash": crash,
                                           "now": self.world.now.isoformat()}))
        before = len(list((self.tmp / "said").iterdir()))
        (self.tmp / "other").write_text("")
        self.rc = subprocess.run(
            ["/bin/bash", str(self.repo / "scripts/run_director_pass.sh")], timeout=300,
            env={**os.environ, "PATH": self.path, "HOME": str(self.tmp), **env}).returncode
        said = sorted((self.tmp / "said").iterdir(), key=lambda p: int(p.name))[before:]
        return [p.read_text().splitlines() for p in said]

    @property
    def other(self) -> str:
        return (self.tmp / "other").read_text()

    @property
    def log(self) -> str:
        return "".join(p.read_text()
                       for p in (self.repo / "data/logs/director_pass").glob("director_*.log"))


@pytest.fixture
def wrapper(tmp_path, world) -> Wrapper:
    return Wrapper(tmp_path, world)


def test_the_wrapper_sends_one_email_and_then_keeps_quiet(wrapper):
    assert wrapper.morning() == [], "nothing wrong, nothing sent"
    assert "--mode observe" in wrapper.other and "--laptop-census" in wrapper.other
    wrapper.world.miss["regsho"] = Ds("2026-10-20")
    sent = wrapper.morning()
    assert len(sent) == 1, wrapper.log
    assert sent[0][:8] == ["sns", "publish", "--profile", "archondex", "--region", "us-east-1",
                           "--topic-arn", TOPIC]
    assert sent[0][8] == "--subject" and "a gap, 2026-10-20" in sent[0][9]
    assert sent[0][10] == "--message" and "Daily short-sale volume" in sent[0][11]
    assert any("Where to look" in line for line in sent[0]), "the whole message, not a line of it"
    assert "osascript" not in wrapper.other
    assert wrapper.morning() == [], wrapper.log


def test_the_wrapper_saves_nothing_when_the_publish_fails_and_tries_again(wrapper):
    wrapper.world.miss["regsho"] = Ds("2026-10-20")
    (wrapper.tmp / "aws_rc").write_text("254")
    assert len(wrapper.morning()) == 1
    assert "FEED_WATCH_SNS_PUBLISH_FAILED" in wrapper.log and "osascript" in wrapper.other
    assert "--commit" not in wrapper.other and not wrapper.state.exists()
    (wrapper.tmp / "aws_rc").write_text("0")
    assert len(wrapper.morning()) == 1 and wrapper.state.exists()
    assert wrapper.morning() == []


def test_the_wrapper_says_so_when_the_watch_itself_breaks(wrapper):
    sent = wrapper.morning(crash=True)
    assert len(sent) == 1 and "feed watch BROKEN" in sent[0][9]
    assert "rc=1" in sent[0][11] and "/Users/" not in "\n".join(sent[0])
    assert "--commit" not in wrapper.other


def test_the_wrapper_drill_sends_a_labelled_email_and_touches_nothing_else(wrapper):
    wrapper.world.miss["regsho"] = Ds("2026-10-20")
    sent = wrapper.morning(ARCHONDEX_FEED_WATCH_DRILL="1")
    assert len(sent) == 1 and sent[0][9].startswith("DRILL - ") and wrapper.rc == 0
    assert "git " not in wrapper.other and "director_pass.py" not in wrapper.other
    assert not wrapper.state.exists()
    (wrapper.tmp / "aws_rc").write_text("254")
    wrapper.morning(ARCHONDEX_FEED_WATCH_DRILL="1")
    assert wrapper.rc != 0, "a drill whose publish failed must say so"
    (wrapper.tmp / "aws_rc").write_text("0")
    assert len(wrapper.morning()) == 1, "the real email is still owed after a drill"


def test_the_scripts_hard_bound_is_longer_than_its_own_budget():
    bound = int(re.search(r"exit 127' (\d+)", WRAPPER.read_text())[1])
    worst_last_object = fw.ATTEMPTS * 120 + (fw.ATTEMPTS - 1) * fw.WAIT_S
    assert fw.BUDGET_S + worst_last_object < bound


def test_the_script_starts_from_any_directory(tmp_path):
    done = subprocess.run([sys.executable, str(ROOT / "scripts/feed_watch.py"), "--help"],
                          cwd=tmp_path, capture_output=True, text=True, timeout=120,
                          env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"})
    assert done.returncode == 0 and "--drill" in done.stdout, done.stderr[-400:]
