# tests/test_t432_short_interest.py
"""T-432 — FINRA short interest by settlement date.

THE DEFECT. The archive held 8 settlement dates from 2026-07-15 to 2026-11-30 while FINRA had
published 10: 2026-08-14 and 2026-11-13 (the 15th on a Saturday and on a Sunday) were missed,
and the freshness gate, which reads only the newest date, called the feed healthy.

The calendar is proven against tests/fixtures/t432_finra/published_files.json: the answer
FINRA's file host gave for EVERY calendar day from 2020-12-01 to 2026-12-15, and FINRA's own
published schedule to 2027-12-31. The reader is proven over a faked transport; nothing here
opens a socket.
"""
from __future__ import annotations

import io
import json
import socket
import urllib.error
import urllib.request
from datetime import date, timedelta
from email.message import Message
from pathlib import Path
from typing import Callable, Iterable, Optional

import pandas as pd
import pytest

import scripts.archive_short_interest as si
from core import finra_calendar as fc
from paper_trader import altdata_archive as aa

REPO = Path(__file__).resolve().parents[1]
PUBLISHED = json.loads((REPO / "tests/fixtures/t432_finra/published_files.json").read_text())
FILES = [date.fromisoformat(r[0]) for r in PUBLISHED["published"]]
TODAY = date(2026, 12, 15)
HELD = [date(2026, 7, 15), date(2026, 7, 31), date(2026, 8, 31), date(2026, 9, 15),
        date(2026, 9, 30), date(2026, 10, 15), date(2026, 10, 30), date(2026, 11, 30)]
MISSED = [date(2026, 8, 14), date(2026, 11, 13)]


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_a: object, **_k: object) -> None:
        raise OSError("network refused by the T-432 lock")
    for name in ("connect", "connect_ex"):
        monkeypatch.setattr(socket.socket, name, refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    monkeypatch.setattr(si.time, "sleep", lambda _s: None)
    monkeypatch.setattr(si, "MIN_ROWS", 3)


# --------------------------------------------------------------------------------------
# the calendar, both ways
# --------------------------------------------------------------------------------------
def test_the_rules_name_exactly_the_files_finra_published():
    start, end = map(date.fromisoformat, PUBLISHED["probed_span"])
    assert PUBLISHED["days_asked"] == (end - start).days + 1 > 2000, "not every day was asked"
    due = [d for d in fc.settlement_dates(start, end) if fc.file_due(d) <= end]
    assert set(due) - set(FILES) == set(), "the rules name a file FINRA never published"
    assert set(FILES) - set(due) == set(), "FINRA published a file the rules do not name"
    assert len(FILES) == 144                       # six years, two a month


def test_the_rules_match_finras_own_forward_schedule():
    rows = [tuple(map(date.fromisoformat, r)) for r in PUBLISHED["schedule"]]
    assert len(rows) == 28 and rows[-1][0] == date(2027, 12, 31)
    assert [r[0] for r in rows] == fc.settlement_dates(rows[0][0], rows[-1][0])
    for settlement, firms_report_by, published in rows:
        assert fc.add_sessions(settlement, 2) == firms_report_by
        assert fc.publication_date(settlement) == published, settlement


@pytest.mark.parametrize("year, month, mid, end", [
    (2026, 8, date(2026, 8, 14), date(2026, 8, 31)),      # the 15th is a Saturday
    (2026, 11, date(2026, 11, 13), date(2026, 11, 30)),   # ... a Sunday
    (2026, 10, date(2026, 10, 15), date(2026, 10, 30)),   # month end on a Saturday
    (2024, 3, date(2024, 3, 15), date(2024, 3, 28)),      # month end is Good Friday
    (2022, 4, date(2022, 4, 14), date(2022, 4, 29)),      # the 15th is Good Friday
    (2021, 2, date(2021, 2, 12), date(2021, 2, 26)),      # the 15th is Presidents Day
    (2024, 1, date(2024, 1, 12), date(2024, 1, 31)),      # the 15th is MLK Day
    (2021, 5, date(2021, 5, 14), date(2021, 5, 28)),      # month end is Memorial Day
    (2027, 12, date(2027, 12, 15), date(2027, 12, 31)),
])
def test_weekend_and_holiday_months(year, month, mid, end):
    assert fc.month_settlements(year, month) == (mid, end)
    if year < 2027:
        assert {mid, end} <= set(FILES)


def test_the_due_monday_is_what_the_file_host_did():
    """The count the module docstring states. A file later than its Monday may be a
    correction, so this locks the evidence, not a promise by FINRA."""
    kinds = {"same": 0, "early": 0, "late": []}
    for settled, stamp, _size in PUBLISHED["published"]:
        if stamp < "2023-07-28":                   # one bulk re-upload: no evidence
            continue
        day, due = date.fromisoformat(stamp[:10]), fc.file_due(date.fromisoformat(settled))
        if day > due:
            kinds["late"].append(settled)
        else:
            kinds["same" if day == due else "early"] += 1
    assert (kinds["same"], kinds["early"]) == (74, 3)
    assert kinds["late"] == ["2025-03-14", "2025-03-31", "2025-09-30", "2026-10-30"]


def test_due_and_overdue_across_holidays():
    assert fc.file_due(date(2026, 12, 15)) == date(2026, 12, 28)
    assert fc.file_overdue_after(date(2026, 12, 15)) == date(2026, 12, 30)
    assert fc.publication_date(date(2026, 12, 31)) == date(2027, 1, 12)
    with pytest.raises(ValueError):
        fc.add_sessions(TODAY, 0)


def test_the_freshness_budget_covers_the_longest_ordinary_gap():
    """The 40-day budget in _FEED_HEALTH is judged on the newest date held."""
    budget = next(b for n, _r, _c, b, _f, _e in aa._FEED_HEALTH if n == "finra_short_interest")
    ds = fc.settlement_dates(date(2021, 1, 1), date(2031, 1, 1))
    assert max((fc.file_overdue_after(b) - a).days for a, b in zip(ds, ds[1:])) <= budget


# --------------------------------------------------------------------------------------
# a faked FINRA
# --------------------------------------------------------------------------------------
def body_of(d: date, *, quoted: bool = True, rows: int = 5, stated: Optional[date] = None,
            columns: Iterable[str] = si.COLUMNS) -> bytes:
    """A file in one of the two spellings FINRA has used; ticker "NA" is a real one."""
    said = stated or d
    syms = ["A", "AA", "NA", "NAN", "ZZ"] + [f"T{i}" for i in range(max(0, rows - 5))]
    lines = [list(columns)] + [
        [f"{said:%Y%m%d}", s, f"{s} Inc.", "A", "NYSE", "100", "90", "", "50", "2.0", "",
         "11.11", "10", said.isoformat()] for s in syms[:rows]]
    show = (lambda v: f'"{v}"' if v else "") if quoted else str
    return ("\n".join("|".join(show(v) for v in ln) for ln in lines) + "\n").encode()


MISSING_BODY = (b'<?xml version="1.0" encoding="UTF-8"?>\n'
                b"<Error><Code>AccessDenied</Code><Message>Access Denied</Message></Error>")


def http_error(code: int, body: bytes = b"") -> urllib.error.HTTPError:
    return urllib.error.HTTPError("https://cdn.finra.org/x", code, "no", Message(),
                                  io.BytesIO(body))


class FakeFinra:
    """Stands in for ``urlopen``: one answer per settlement date, every request recorded."""

    def __init__(self, answers: dict[date, object], default: object = None) -> None:
        self.answers, self.default, self.asked = answers, default, []

    def __call__(self, req: urllib.request.Request, timeout: float = 0) -> object:
        raw = req.full_url.rsplit("shrt", 1)[1][:8]
        d = date(int(raw[:4]), int(raw[4:6]), int(raw[6:]))
        self.asked.append(d)
        got = self.answers.get(d, self.default)
        if isinstance(got, list):                       # a sequence of answers, one per ask
            got = got.pop(0)
        if got is None:
            got = http_error(403, MISSING_BODY)
        if isinstance(got, BaseException):
            raise got
        return _Resp(got)


class _Resp(io.BytesIO):
    def __init__(self, body: bytes, stated_length: Optional[int] = None) -> None:
        super().__init__(body)
        self.headers = {"Content-Length": str(len(body) if stated_length is None
                                              else stated_length)}


@pytest.fixture
def finra(monkeypatch: pytest.MonkeyPatch) -> Callable[..., FakeFinra]:
    def install(answers: dict[date, object], default: object = None) -> FakeFinra:
        fake = FakeFinra(answers, default)
        monkeypatch.setattr(urllib.request, "urlopen", fake)
        return fake
    return install


def old_archive(out_dir: Path, dates: Iterable[date] = HELD) -> Path:
    """An archive as the old puller left it: 14 columns, the ticker "NA" read as missing."""
    frames = [si.parse(body_of(d), d) for d in dates]
    df = pd.concat(frames, ignore_index=True)
    df["symbolCode"] = df["symbolCode"].mask(df["symbolCode"] == "NA")
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / si.PARQUET_NAME
    df.to_parquet(p, index=False)
    return p


# --------------------------------------------------------------------------------------
# the hole, recovered and marked
# --------------------------------------------------------------------------------------
def test_both_missed_dates_are_recovered_and_marked_late(tmp_path, finra):
    p = old_archive(tmp_path)
    before = pd.read_parquet(p)
    fake = finra({d: body_of(d, quoted=d > date(2026, 9, 1)) for d in MISSED})
    line = si.pull_short_interest(tmp_path, TODAY)
    assert line == ("short_interest: archived 2026-08-14 (5 rows, RECOVERED late), "
                    "2026-11-13 (5 rows, RECOVERED late) | newest held 2026-11-30")
    assert fake.asked == MISSED[::-1], "a held date was asked for, or the order is wrong"
    after = pd.read_parquet(p)
    assert list(after.columns) == [*si.COLUMNS, "archive_vintage", "recovered"]
    old, new = after.iloc[:len(before)], after.iloc[len(before):]
    pd.testing.assert_frame_equal(old[list(si.COLUMNS)], before)       # values AND dtypes
    assert old["archive_vintage"].isna().all() and old["recovered"].isna().all()
    assert set(new["archive_vintage"]) == {"2026-12-15"} and new["recovered"].all()
    assert set(new["settlementDate"]) == {d.isoformat() for d in MISSED}
    assert (new["symbolCode"] == "NA").sum() == 2, "the ticker NA was read as missing"
    assert [f.name for f in tmp_path.iterdir()] == [si.PARQUET_NAME], "a temp file was left"


def test_a_second_run_asks_for_nothing_and_writes_nothing(tmp_path, finra):
    p = old_archive(tmp_path)
    finra({d: body_of(d) for d in MISSED})
    si.pull_short_interest(tmp_path, TODAY)
    stamp, raw = p.stat().st_mtime_ns, p.read_bytes()
    fake = finra({})
    assert si.pull_short_interest(tmp_path, TODAY) == \
        "short_interest: ok — nothing new is due | newest held 2026-11-30"
    assert fake.asked == [] and p.stat().st_mtime_ns == stamp and p.read_bytes() == raw


def test_a_file_that_arrives_on_time_is_not_called_recovered(tmp_path, finra):
    old_archive(tmp_path, HELD + MISSED)
    d = date(2026, 12, 15)
    finra({d: body_of(d)})
    assert si.pull_short_interest(tmp_path, date(2026, 12, 28)) == \
        "short_interest: archived 2026-12-15 (5 rows) | newest held 2026-12-15"
    df = pd.read_parquet(tmp_path / si.PARQUET_NAME)
    got = df[df["settlementDate"] == "2026-12-15"]
    assert list(got["recovered"].unique()) == [False]
    assert set(got["archive_vintage"]) == {"2026-12-28"}
    assert df["recovered"].isna().sum() == len(df) - len(got), "an old row was marked"


def test_the_marks_of_an_earlier_run_survive_a_later_one(tmp_path, finra):
    old_archive(tmp_path)
    finra({d: body_of(d) for d in MISSED})
    si.pull_short_interest(tmp_path, TODAY)
    d = date(2026, 12, 15)
    finra({d: body_of(d)})
    si.pull_short_interest(tmp_path, date(2026, 12, 28))
    df = pd.read_parquet(tmp_path / si.PARQUET_NAME)
    marks = {k: (g["archive_vintage"].iloc[0], bool(g["recovered"].iloc[0]))
             for k, g in df[df["archive_vintage"].notna()].groupby("settlementDate")}
    assert marks == {"2026-08-14": ("2026-12-15", True), "2026-11-13": ("2026-12-15", True),
                     "2026-12-15": ("2026-12-28", False)}


def test_an_empty_archive_is_rebuilt_from_the_records_first_date(tmp_path, finra):
    want = sorted(HELD + MISSED)
    fake = finra({d: body_of(d) for d in want})
    line = si.pull_short_interest(tmp_path / "new", TODAY)
    assert line.startswith("short_interest: archived 2026-07-15") and fake.asked == want[::-1]
    df = pd.read_parquet(tmp_path / "new" / si.PARQUET_NAME)
    assert list(dict.fromkeys(df["settlementDate"])) == [d.isoformat() for d in want]


# --------------------------------------------------------------------------------------
# which dates are asked for
# --------------------------------------------------------------------------------------
def test_a_date_is_asked_for_only_once_finra_has_published_it():
    held = set(HELD + MISSED)
    d = date(2026, 12, 15)
    assert si.wanted(held, fc.publication_date(d) - timedelta(days=1)) == []
    assert si.wanted(held, fc.publication_date(d)) == [d]


def test_the_reach_is_bounded_and_covers_the_august_hole_for_months():
    held = set(HELD)
    assert date(2026, 8, 14) in si.wanted(held, date(2027, 9, 1))
    gone = date(2027, 12, 15)
    assert date(2026, 8, 14) not in si.wanted(held, gone)
    assert date(2026, 8, 14) in si.beyond_reach(held, gone), "given up without saying so"
    assert len(si.wanted(set(), date(2030, 1, 1))) <= 27
    assert si.beyond_reach(set(), TODAY) == []


def test_a_hole_past_the_reach_is_still_named(tmp_path, finra):
    later = date(2027, 12, 15)
    held = [d for d in fc.settlement_dates(si.ARCHIVE_START, later)
            if d != date(2026, 8, 14) and fc.file_due(d) <= later]
    old_archive(tmp_path, held)
    finra({})
    line = si.pull_short_interest(tmp_path, later)
    assert line.startswith("short_interest: PARTIAL — 2026-08-14: never archived")


# --------------------------------------------------------------------------------------
# what each answer means
# --------------------------------------------------------------------------------------
@pytest.mark.parametrize("err", [http_error(403, MISSING_BODY), http_error(404)])
def test_absent_before_the_due_date_is_ordinary(tmp_path, finra, err):
    old_archive(tmp_path, HELD + MISSED)
    finra({}, default=err)
    assert si.pull_short_interest(tmp_path, date(2026, 12, 24)) == (
        "short_interest: ok — 2026-12-15 not published yet (due 2026-12-28) "
        "| newest held 2026-11-30")


def test_absent_past_the_due_date_is_a_fault(tmp_path, finra):
    old_archive(tmp_path, HELD + MISSED)
    finra({})
    last_ordinary = fc.file_overdue_after(date(2026, 12, 15))
    assert si.pull_short_interest(tmp_path, last_ordinary).startswith("short_interest: ok")
    line = si.pull_short_interest(tmp_path, last_ordinary + timedelta(days=1))
    assert line.startswith("short_interest: FAILED — 2026-12-15: not on FINRA's file host")
    assert "due since 2026-12-28" in line


def test_an_old_hole_is_partial_while_the_newest_file_is_held(tmp_path, finra):
    old_archive(tmp_path)
    finra({MISSED[1]: body_of(MISSED[1])})
    line = si.pull_short_interest(tmp_path, TODAY)
    assert line.startswith("short_interest: PARTIAL — 2026-08-14: not on FINRA's file host")
    assert "archived 2026-11-13 (5 rows, RECOVERED late)" in line


@pytest.mark.parametrize("err", [
    http_error(403, b"<html>Access Denied. You are blocked.</html>"), http_error(429),
    http_error(401)])
def test_a_refusal_is_called_a_refusal_and_stops_the_run(tmp_path, finra, err):
    p = old_archive(tmp_path)
    raw = p.read_bytes()
    fake = finra({}, default=err)
    line = si.pull_short_interest(tmp_path, TODAY)
    assert fake.asked == [date(2026, 11, 13)], "kept asking a host that refused"
    assert "2026-11-13: FINRA refused the request (HTTP" in line
    assert "2026-08-14: not asked, after that refusal" in line
    assert line.startswith("short_interest: PARTIAL") and "not published" not in line
    assert p.read_bytes() == raw


def test_a_passing_fault_is_retried_then_reported(tmp_path, finra):
    old_archive(tmp_path)
    aug, nov = MISSED
    fake = finra({nov: [http_error(503), TimeoutError(), body_of(nov)],
                  aug: [http_error(503), ConnectionResetError(), http_error(500)]})
    line = si.pull_short_interest(tmp_path, TODAY)
    assert fake.asked == [nov] * 3 + [aug] * 3
    assert line.startswith("short_interest: PARTIAL — 2026-08-14: could not be fetched (HTTP 500)")
    assert "archived 2026-11-13" in line


def test_a_short_body_is_not_a_file(monkeypatch):
    full = body_of(MISSED[0])
    monkeypatch.setattr(urllib.request, "urlopen",
                        lambda *_a, **_k: _Resp(full[:-40], stated_length=len(full)))
    got = si.ask_once("https://cdn.finra.org/x")
    assert got.kind == "transient" and got.detail.startswith("short body")


def test_a_trickling_host_cannot_hold_the_run(monkeypatch):
    """A socket timeout bounds one read; the whole request has its own deadline."""
    now = [0.0]

    class Drip(_Resp):
        def read1(self, _n: int = -1) -> bytes:
            now[0] += 5.0
            return b"x"
    monkeypatch.setattr(si.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(urllib.request, "urlopen", lambda *_a, **_k: Drip(b""))
    assert si.ask_once("https://cdn.finra.org/x", 60.0).kind == "transient"
    assert now[0] <= 65.0


def test_the_runs_time_budget_ends_the_asking_and_says_so(tmp_path, monkeypatch):
    old_archive(tmp_path)
    now = [0.0]
    asked: list[str] = []

    def slow(url: str, timeout_s: float = 0) -> si.Answer:
        asked.append(url)
        now[0] += si.RUN_BUDGET_S
        return si.Answer("transient", "TimeoutError")
    monkeypatch.setattr(si.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(si, "ask_once", slow)
    line = si.pull_short_interest(tmp_path, TODAY)
    assert len(asked) == 1 and "2026-08-14: could not be fetched (no time left to ask)" in line


def test_an_oversized_body_is_dropped_without_blaming_finra(tmp_path, finra, monkeypatch):
    old_archive(tmp_path)
    monkeypatch.setattr(si, "MAX_BYTES", 10)
    fake = finra({d: body_of(d) for d in MISSED})
    line = si.pull_short_interest(tmp_path, TODAY)
    assert fake.asked == MISSED[::-1] and "refused here: body larger" in line


# --------------------------------------------------------------------------------------
# a body that is not the file asked for
# --------------------------------------------------------------------------------------
AUG = MISSED[0]


@pytest.mark.parametrize("body, why", [
    (body_of(AUG, stated=date(2026, 7, 31)), "settlementDate"),
    (body_of(AUG) + body_of(date(2026, 8, 31)).split(b"\n", 1)[1], "settlementDate"),
    (body_of(AUG).replace(b"20260814", b"20260731"), "accountingYearMonthNumber"),
    (body_of(AUG, rows=2), "only 2 rows"),
    (body_of(AUG, columns=[*si.COLUMNS[:-1], "settled"]), "unexpected columns"),
    (b"<html><body>Just a moment...</body></html>", "unexpected columns"),
    (b"", "not a pipe-delimited table"),
    (body_of(AUG).replace(b'"AA"|', b'""|'), "no symbol"),
    (body_of(AUG).replace(b'"100"', b'"n/a"'), "not numeric"),
    (body_of(AUG).replace(b'"2.0"', b'"nan"'), "not a finite number"),
    (body_of(AUG) + body_of(AUG).split(b"\n")[1].replace(b'"100"', b'"101"') + b"\n",
     "appears twice"),
], ids=["another-date", "two-dates", "month-number", "too-few-rows", "renamed-column", "web-page",
        "empty", "no-symbol", "not-numeric", "not-finite", "duplicate-symbol"])
def test_a_wrong_body_is_refused_and_the_archive_is_untouched(tmp_path, finra, body, why):
    p = old_archive(tmp_path, HELD + MISSED[1:])
    raw = p.read_bytes()
    finra({AUG: body})
    line = si.pull_short_interest(tmp_path, TODAY)
    assert line.startswith("short_interest: PARTIAL — 2026-08-14: the file was refused here: ")
    assert why in line and p.read_bytes() == raw


def test_the_two_spellings_finra_has_used_read_the_same():
    """Bare fields to 2026-08-31, quoted fields from 2026-09-15."""
    pd.testing.assert_frame_equal(si.parse(body_of(AUG, quoted=False), AUG),
                                  si.parse(body_of(AUG, quoted=True), AUG))


def test_the_row_floor_is_below_every_real_file():
    """A row of the smallest file on record is ~95 bytes; undo the fixture's small floor."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("si_fresh", si.__file__)
    fresh = importlib.util.module_from_spec(spec)
    import sys
    sys.modules["si_fresh"] = fresh
    try:
        spec.loader.exec_module(fresh)
    finally:
        del sys.modules["si_fresh"]
    assert 1_000 < fresh.MIN_ROWS < min(size for *_x, size in PUBLISHED["published"]) / 110


# --------------------------------------------------------------------------------------
# the archive file itself
# --------------------------------------------------------------------------------------
def test_an_unreadable_archive_is_never_taken_for_an_empty_one(tmp_path, finra):
    p = tmp_path / si.PARQUET_NAME
    p.write_bytes(b"not a parquet")
    fake = finra({}, default=body_of(AUG))
    line = si.pull_short_interest(tmp_path, TODAY)
    assert line.startswith("short_interest: FAILED — the archive exists and cannot be used")
    assert fake.asked == [] and p.read_bytes() == b"not a parquet"


@pytest.mark.parametrize("spoil", [
    lambda df: df.drop(columns="symbolCode"),
    lambda df: df.assign(settlementDate="sometime"),
])
def test_an_archive_of_another_shape_is_left_alone(tmp_path, finra, spoil):
    p = old_archive(tmp_path)
    spoil(pd.read_parquet(p)).to_parquet(p, index=False)
    raw = p.read_bytes()
    fake = finra({d: body_of(d) for d in MISSED})
    assert si.pull_short_interest(tmp_path, TODAY).startswith("short_interest: FAILED")
    assert fake.asked == [] and p.read_bytes() == raw


def test_a_failed_write_keeps_the_old_file_and_leaves_no_fragment(tmp_path, finra, monkeypatch):
    p = old_archive(tmp_path)
    raw = p.read_bytes()
    finra({d: body_of(d) for d in MISSED})

    def full_disk(self: pd.DataFrame, path: Path, **_k: object) -> None:
        Path(path).write_bytes(b"half a file")
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(pd.DataFrame, "to_parquet", full_disk)
    with pytest.raises(OSError):
        si.pull_short_interest(tmp_path, TODAY)
    assert p.read_bytes() == raw
    assert [f.name for f in tmp_path.iterdir()] == [si.PARQUET_NAME]


# --------------------------------------------------------------------------------------
# the command line
# --------------------------------------------------------------------------------------
def test_the_command_line_codes_and_the_plan(tmp_path, finra, capsys):
    old_archive(tmp_path)
    fake = finra({})
    assert si.main(["--out-dir", str(tmp_path), "--plan"]) == 0 and fake.asked == []
    assert "would ask: 2026-08-14 (due 2026-08-31)" in capsys.readouterr().out
    assert si.main(["--out-dir", str(tmp_path)]) == 1           # both holes, both absent
    with pytest.raises(SystemExit):
        si.main([])                                             # no default directory


# --------------------------------------------------------------------------------------
# in the daily run
# --------------------------------------------------------------------------------------
def _quiet_archivers(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Every other pull answers "ok"; the OLD short-interest puller records any call."""
    import scripts.archive_altdata_t136 as ad
    import scripts.archive_positioning_t136 as ap
    called: list[str] = []
    for mod, names in (
        (ad, ("pull_gpr", "pull_epu", "snapshot_polymarket", "snapshot_kalshi",
              "snapshot_kxfed", "pull_fred_rate_path", "pull_form4_index", "pull_usaspending")),
        (ap, ("pull_regsho_short_volume", "pull_sec_ftd", "pull_naaim", "pull_finra_margin"))):
        for name in names:
            monkeypatch.setattr(mod, name, lambda *_a, **_k: "ok")
    monkeypatch.setattr(ap, "pull_finra_short_interest",
                        lambda *_a, **_k: called.append("old") or "old")
    return called


def _short_lines(res: aa.AltdataArchiveResult) -> list[str]:
    return [r for r in res.reports if "short_interest" in r]


def test_the_daily_run_uses_the_new_reader_under_its_root(tmp_path, monkeypatch, finra):
    called = _quiet_archivers(monkeypatch)
    finra({}, default=None)
    res = aa.run_altdata_archive(str(tmp_path))
    assert called == [], "the daily run still calls the old puller"
    (line,) = _short_lines(res)
    assert line.startswith("[C] short_interest: short_interest: ")
    seen: list[Path] = []
    monkeypatch.setattr(si, "pull_short_interest", lambda d: seen.append(d) or "x")
    aa.run_altdata_archive(str(tmp_path))
    assert seen == [tmp_path / "data/positioning"]


def test_a_raise_in_the_reader_is_one_failed_line(tmp_path, monkeypatch):
    _quiet_archivers(monkeypatch)

    def boom(_d: Path) -> str:
        raise MemoryError("boom")
    monkeypatch.setattr(si, "pull_short_interest", boom)
    res = aa.run_altdata_archive(str(tmp_path))
    assert _short_lines(res) == ["[C] short_interest: FAILED (MemoryError: boom)"]
    assert res.ran


def _block_import(monkeypatch: pytest.MonkeyPatch, blocked: str) -> None:
    import builtins
    import sys
    real = builtins.__import__
    monkeypatch.delitem(sys.modules, blocked, raising=False)

    def fake(name: str, *a: object, **k: object) -> object:
        if name == blocked:
            raise ImportError(f"{blocked} is broken")
        return real(name, *a, **k)
    monkeypatch.setattr(builtins, "__import__", fake)


def test_each_reader_survives_the_others_broken_import(tmp_path, monkeypatch):
    _quiet_archivers(monkeypatch)
    monkeypatch.setattr(si, "pull_short_interest", lambda _d: "short_interest: ok")
    with monkeypatch.context() as mp:
        _block_import(mp, "scripts.archive_positioning_t136")
        res = aa.run_altdata_archive(str(tmp_path))
        assert any("archive_positioning import FAILED" in r for r in res.reports)
        assert _short_lines(res) == ["[C] short_interest: short_interest: ok"]
    with monkeypatch.context() as mp:
        _block_import(mp, "scripts.archive_short_interest")
        res = aa.run_altdata_archive(str(tmp_path))
        assert any("archive_short_interest import FAILED" in r for r in res.reports)
        assert "[C] regsho: ok" in res.reports


def test_the_reader_needs_nothing_the_paper_image_lacks():
    """The lean image installs pandas, alpaca-py, pytz, scipy and pyarrow. The reader and its
    two calendars may import only the standard library, numpy and pandas."""
    import ast
    import sys
    allowed = set(sys.stdlib_module_names) | {"numpy", "pandas", "core"}
    for rel in ("scripts/archive_short_interest.py", "core/finra_calendar.py",
                "core/nyse_calendar.py"):
        for node in ast.walk(ast.parse((REPO / rel).read_text())):
            names = ([a.name for a in node.names] if isinstance(node, ast.Import)
                     else [node.module or ""] if isinstance(node, ast.ImportFrom) else [])
            assert {n.split(".")[0] for n in names} <= allowed, (rel, names)


# --------------------------------------------------------------------------------------
# why the laptop's wrapper is left alone
# --------------------------------------------------------------------------------------
def test_the_laptops_old_writer_would_erase_the_marks(tmp_path, monkeypatch):
    """scripts/run_altdata_archivers.sh is NOT given the new reader, for this reason. The
    laptop's job still runs the old puller on its own copy of this parquet, every evening.
    Driven here through its public function over a faked host, on an archive this reader has
    marked: it fetches the newest file again, replaces the marked rows with unmarked ones,
    and keeps two rows for the ticker "NA". Two writers on one file would undo the marks every
    day. If the old puller ever leaves the laptop's job, this test can go with it."""
    import scripts.archive_positioning_t136 as ap
    old_archive(tmp_path)
    d = date(2026, 11, 30)
    df = pd.read_parquet(tmp_path / si.PARQUET_NAME)
    keep = df[df["settlementDate"] != d.isoformat()]
    marked = si._with_marks(si.parse(body_of(d), d), "2026-12-14", False)
    si.append(tmp_path / si.PARQUET_NAME, keep, [marked])

    def host(url: str, timeout: int = 60) -> bytes:
        if f"shrt{d:%Y%m%d}" in url:
            return body_of(d)
        raise http_error(404)
    monkeypatch.setattr(ap, "OUT_DIR", tmp_path)
    monkeypatch.setattr(ap, "_get_bytes", host)
    monkeypatch.setattr(ap.time, "sleep", lambda _s: None)
    before = pd.read_parquet(tmp_path / si.PARQUET_NAME)
    assert (before["archive_vintage"] == "2026-12-14").sum() == 5
    assert "20261130" in ap.pull_finra_short_interest()
    after = pd.read_parquet(tmp_path / si.PARQUET_NAME)
    newest = after[after["settlementDate"] == d.isoformat()]
    assert newest["archive_vintage"].isna().sum() == 5, "the marks survived: revisit the wrapper"
    assert len(newest) == 6
