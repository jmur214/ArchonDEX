"""T-419 round 2, item C — `pull_credit_spread_oas` reported success while its live fetch failed.

The live FRED fetch sat inside `except Exception: pass`. On nine nights from 2026-11-18 to
11-27 FRED was not serving the archiver's client name, the fetch raised, and the nightly
line read

    credit_oas: BAMLH0A0HYM2: 7802 obs 1996-12-31..2026-11-16 | BAMLC0A4CBBB: 936 obs …

with exit code 0 — a success by every word in it; the only tell was a last date that had
stopped moving. The cloud's feed gate exempts this feed (the laptop collects it) and the
local verifier does not look at it, so no gate saw it either.

Now a live tail that was not fetched is a FAILED series: the line says so, with the reason
and what the archive still holds, and the run exits non-zero. The archive is only ever added
to — a failed night changes nothing in it.

The wire is captured at `OpenerDirector.open` and sockets are refused; nothing here
touches the network.
"""
from __future__ import annotations

import gzip
import socket
import urllib.request
from urllib.parse import urlparse

import pandas as pd
import pytest

import scripts.archive_altdata_t136 as m

HY, BBB = m.OAS_SERIES
TAIL = "  [deep history from archived snapshots; FRED live serves ~3yr only]"


def _csv(sid: str, rows: list[tuple[str, str]]) -> bytes:
    return (f"observation_date,{sid}\n" + "".join(f"{d},{v}\n" for d, v in rows)).encode()


DEEP = [("1996-12-31", "3.13"), ("1997-01-02", "3.06"), ("2026-11-13", "2.90")]
LIVE = [("2026-11-13", "2.91"), ("2026-11-16", "2.95"), ("2026-11-27", "3.01"),
        ("2026-11-26", "")]                                   # a blank: no print that day


class _Resp:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def read(self, n: int = -1) -> bytes:
        body, self._body = self._body, b""
        return body

    def __enter__(self) -> "_Resp":
        return self

    def __exit__(self, *exc: object) -> bool:
        return False


class Wire:
    """``live`` / ``deep``: series id -> bytes to serve, or an Exception to raise."""

    def __init__(self, live: dict | None = None, deep: dict | None = None) -> None:
        self.live = {s: _csv(s, LIVE) for s in m.OAS_SERIES} | (live or {})
        self.deep = {s: gzip.compress(_csv(s, DEEP)) for s in m.OAS_SERIES} | (deep or {})
        self.asked: list[str] = []

    def open(self, fullurl, data=None, timeout=None):  # noqa: ANN001 — OpenerDirector.open
        req = fullurl if not isinstance(fullurl, str) else urllib.request.Request(fullurl)
        url = req.full_url
        host = (urlparse(url).hostname or "").lower()
        sid = url.rsplit("id=", 1)[-1]
        self.asked.append(f"{host}:{sid}")
        body = {"fred.stlouisfed.org": self.live, "web.archive.org": self.deep}[host][sid]
        if isinstance(body, Exception):
            raise body
        return _Resp(body)


def _refuse(*_a: object, **_k: object) -> None:
    raise OSError("network refused by the test")


@pytest.fixture
def wire(monkeypatch: pytest.MonkeyPatch, tmp_path):
    def install(**kw) -> Wire:
        w = Wire(**kw)
        monkeypatch.setattr(urllib.request.OpenerDirector, "open",
                            lambda self, fullurl, data=None, timeout=None:
                            w.open(fullurl, data, timeout))
        return w
    monkeypatch.setattr(socket.socket, "connect", _refuse)
    monkeypatch.setattr(socket, "create_connection", _refuse)
    monkeypatch.setattr(socket, "getaddrinfo", _refuse)
    monkeypatch.setattr(m, "OUT_DIR", tmp_path)
    monkeypatch.setattr(m.time, "sleep", lambda s: None)
    return install


REFUSED = TimeoutError("The read operation timed out")


def _archive(tmp_path) -> pd.DataFrame:
    return pd.read_parquet(tmp_path / "credit_spread_oas.parquet")


def _rows(df: pd.DataFrame, sid: str) -> dict:
    d = df[df["series"] == sid]
    return dict(zip(d["observation_date"], d["value"]))


# ── a healthy night ────────────────────────────────────────────────────────────────────
def test_a_healthy_night_appends_the_live_tail_onto_the_deep_history(wire, tmp_path):
    wire()
    line = m.pull_credit_spread_oas()
    assert line == (f"credit_oas: {HY}: 5 obs 1996-12-31..2026-11-27 | "
                    f"{BBB}: 5 obs 1996-12-31..2026-11-27" + TAIL)
    assert "FAILED" not in line and m._daily_rc([line]) == 0
    got = _rows(_archive(tmp_path), HY)
    assert sorted(got) == ["1996-12-31", "1997-01-02", "2026-11-13", "2026-11-16", "2026-11-27"]
    assert got["2026-11-13"] == 2.91                           # the live value wins an overlap
    before = _archive(tmp_path)
    assert m.pull_credit_spread_oas() == line                  # idempotent
    assert _rows(_archive(tmp_path), HY) == _rows(before, HY)
    assert _rows(_archive(tmp_path), BBB) == _rows(before, BBB)


# ── THE REGRESSION: a live fetch that fails is not a success ───────────────────────────
def test_a_refused_live_fetch_is_a_FAILED_line_and_a_nonzero_exit(wire, tmp_path):
    """The nine nights. Before: 'credit_oas: BAMLH0A0HYM2: … obs …..2026-11-16 | …', rc 0."""
    wire()
    m.pull_credit_spread_oas()                                 # the last good night
    before = (tmp_path / "credit_spread_oas.parquet").read_bytes()
    wire(live={HY: REFUSED, BBB: REFUSED})
    line = m.pull_credit_spread_oas()
    assert line.startswith("credit_oas: FAILED — "), line
    assert line.endswith(" — LOUD" + TAIL)
    for sid in m.OAS_SERIES:
        assert (f"{sid}: FAILED — the live FRED tail was not fetched (TimeoutError: The read "
                f"operation timed out); archive kept: 5 obs 1996-12-31..2026-11-27") in line
    assert m._daily_rc([line]) == 1                            # the wrapper's alarm fires
    # the archive is untouched, byte for byte — the Wayback copy of 2026-11-13 (2.90) did
    # not overwrite the newer archived value (2.91)
    assert (tmp_path / "credit_spread_oas.parquet").read_bytes() == before
    assert _rows(_archive(tmp_path), HY)["2026-11-13"] == 2.91


def test_the_nightly_run_exits_nonzero_when_the_live_tail_is_refused(wire, tmp_path,
                                                                     monkeypatch, capsys):
    """Through `main()`: every other pull healthy, the credit-spread tail refused."""
    for name in ("pull_gpr", "pull_epu", "snapshot_polymarket", "snapshot_kalshi",
                 "resolve_polymarket_snapshots", "resolve_kalshi_snapshots", "snapshot_kxfed",
                 "pull_fred_rate_path", "snapshot_cef", "pull_form4_index", "pull_usaspending"):
        monkeypatch.setattr(m, name, lambda n=name: f"{n}: ok")
    wire()
    assert m.main(["--out-dir", str(tmp_path)]) == 0
    assert "[T136-D] credit_oas: BAMLH0A0HYM2: 5 obs" in capsys.readouterr().out
    wire(live={HY: REFUSED, BBB: REFUSED})
    assert m.main(["--out-dir", str(tmp_path)]) == 1
    assert "[T136-D] credit_oas: FAILED — " in capsys.readouterr().out


def test_one_series_failing_fails_the_line_and_the_other_is_still_archived(wire, tmp_path):
    wire(live={BBB: REFUSED})
    line = m.pull_credit_spread_oas()
    assert line.startswith("credit_oas: FAILED — ") and m._daily_rc([line]) == 1
    assert f"{HY}: 5 obs 1996-12-31..2026-11-27" in line
    assert f"{BBB}: FAILED — the live FRED tail was not fetched" in line
    assert "archive kept: 3 obs 1996-12-31..2026-11-13" in line   # BBB: the deep rows only
    got = _archive(tmp_path)
    assert len(_rows(got, HY)) == 5 and len(_rows(got, BBB)) == 3


@pytest.mark.parametrize("bad", [
    b"<html><body>Access Denied</body></html>",
    b"observation_date,X\n",                                   # a 200 with a bare header
    b"observation_date,X\n2026-11-27,.\n",                     # no numeric value
    b"",
], ids=["block_page", "header_only", "all_blank", "empty_body"])
def test_a_live_200_that_carries_no_series_is_a_failure_too(wire, tmp_path, bad):
    wire()
    m.pull_credit_spread_oas()
    before = (tmp_path / "credit_spread_oas.parquet").read_bytes()
    wire(live={HY: bad, BBB: bad})
    line = m.pull_credit_spread_oas()
    assert line.startswith("credit_oas: FAILED — ") and "live FRED tail was not fetched" in line
    assert (tmp_path / "credit_spread_oas.parquet").read_bytes() == before


# ── the deep history ───────────────────────────────────────────────────────────────────
def test_wayback_down_with_the_history_already_archived_is_not_a_failure(wire, tmp_path):
    """The deep rows are recovered once and kept; a Wayback miss then loses nothing, and
    alarming on it nightly would be crying wolf."""
    wire()
    m.pull_credit_spread_oas()
    newer = {s: _csv(s, LIVE + [("2026-11-30", "3.05")]) for s in m.OAS_SERIES}
    wire(live=newer, deep={HY: OSError("wayback down"), BBB: OSError("wayback down")})
    line = m.pull_credit_spread_oas()
    assert "FAILED" not in line and m._daily_rc([line]) == 0
    assert f"{HY}: 6 obs 1996-12-31..2026-11-30 (wayback unreachable; archived history kept)" in line
    assert "1996-12-31" in _rows(_archive(tmp_path), HY)        # still there


def test_wayback_down_with_no_archive_is_a_failure_and_the_live_rows_are_kept(wire, tmp_path):
    wire(deep={HY: OSError("wayback down"), BBB: OSError("wayback down")})
    line = m.pull_credit_spread_oas()
    assert line.startswith("credit_oas: FAILED — ") and m._daily_rc([line]) == 1
    assert (f"{HY}: FAILED — the deep history was not recovered (OSError: wayback down); "
            f"live rows written: 3 obs 2026-11-13..2026-11-27") in line
    assert sorted(_rows(_archive(tmp_path), HY)) == ["2026-11-13", "2026-11-16", "2026-11-27"]


def test_nothing_reachable_and_no_archive_writes_no_file(wire, tmp_path):
    down = {HY: OSError("offline"), BBB: OSError("offline")}
    wire(live=down, deep=down)
    line = m.pull_credit_spread_oas()
    assert line.startswith("credit_oas: FAILED — ") and "no archive on disk" in line
    assert m._daily_rc([line]) == 1
    assert not (tmp_path / "credit_spread_oas.parquet").exists()   # no empty file


def test_an_unreadable_archive_is_a_failed_line_not_a_crash(wire, tmp_path):
    (tmp_path / "credit_spread_oas.parquet").write_bytes(b"not a parquet file")
    wire()
    line = m.pull_credit_spread_oas()                          # never raises
    assert line.startswith("credit_oas: FAILED — ") and m._daily_rc([line]) == 1
    assert (tmp_path / "credit_spread_oas.parquet").read_bytes() == b"not a parquet file"
