"""T-419 fault 4 — the FRED rate-path pull "timed out" every night; it was being refused.

`pull_fred_rate_path` failed with `TimeoutError: The read operation timed out` on the laptop
from 2026-11-18 and in the cloud from 11-19, so three readers went stale. It is not a slow
endpoint. FRED's edge serves or refuses a request by its User-Agent, measured 2026-11-30:

    served in 0.3-0.7 s   "python-urllib" (curl, urllib), "Python-urllib/3.14" (urllib)
    refused               "Example-research/1.0", "research-client/1.0",
                          "Example-client/1.0", "Example Research", "Mozilla/5.0"

A refusal is a stream reset over HTTP/2 and, over HTTP/1.1 (urllib), a connection held open
with no byte — still nothing after 75 s. The archiver's generic client name first went to
FRED with the 2026-11-17 privacy fix; each machine's pull has failed since its first run
under that name. A longer timeout or a retry cannot help.

`FakeEdge` below is a MODEL of that edge, built to agree with every measurement above: it
serves a client name that starts with "python-urllib" and holds every other request until
the read times out. The archiver's own generic name was not itself sent in the diagnosis
(it names the project); names of its shape were, and were refused.

Nothing here touches the network: the wire is captured at `OpenerDirector.open` and
sockets are refused, as in tests/test_archive_altdata_ua_privacy.py.
"""
from __future__ import annotations

import socket
import urllib.request
from urllib.parse import parse_qs, urlparse

import pandas as pd
import pytest

import scripts.archive_altdata_t136 as m

SERIES = ("DFEDTARL", "DFEDTARU", "EFFR")
URLLIB_DEFAULT = f"Python-urllib/{urllib.request.__version__}"


def _csv(sid: str) -> bytes:
    """A fredgraph.csv body: a header, dated values, and one blank (a no-print day)."""
    rows = [("2026-11-24", "3.88"), ("2026-11-25", "3.88"), ("2026-11-26", ""),
            ("2026-11-27", "3.89")]
    return ("observation_date," + sid + "\n"
            + "".join(f"{d},{v}\n" for d, v in rows)).encode()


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


class FakeEdge:
    """See the module docstring. ``bodies`` overrides what FRED returns for a series id;
    a value that is an Exception is raised instead (a pull that dies part-way)."""

    def __init__(self, bodies: dict | None = None, serves=lambda ua: ua.lower().startswith(
            "python-urllib")) -> None:
        self.bodies = bodies or {}
        self.serves = serves
        self.seen: list[tuple[str, str]] = []

    def open(self, fullurl, data=None, timeout=None):  # noqa: ANN001 — OpenerDirector.open
        req = fullurl if not isinstance(fullurl, str) else urllib.request.Request(fullurl)
        url, ua = req.full_url, req.get_header("User-agent") or ""
        self.seen.append((url, ua))
        host = (urlparse(url).hostname or "").lower()
        if host == "fred.stlouisfed.org":
            if not self.serves(ua):
                raise TimeoutError("The read operation timed out")
            sid = parse_qs(urlparse(url).query)["id"][0]
            body = self.bodies.get(sid, _csv(sid))
            if isinstance(body, Exception):
                raise body
            return _Resp(body)
        if host == "web.archive.org":                  # the credit-spread deep history
            sid = url.rsplit("id=", 1)[-1]
            return _Resp(f"observation_date,{sid}\n1996-12-31,3.10\n1997-01-02,3.12\n".encode())
        raise OSError(f"unexpected host in this test: {host}")

    def fred_requests(self) -> list[tuple[str, str]]:
        return [(u, ua) for u, ua in self.seen
                if (urlparse(u).hostname or "") == "fred.stlouisfed.org"]


def _refuse(*_a: object, **_k: object) -> None:
    raise OSError("network refused by the test")


@pytest.fixture
def wire(monkeypatch: pytest.MonkeyPatch, tmp_path):
    """Install a FakeEdge on the wire and point the archiver at a temp directory."""
    def install(**kw) -> FakeEdge:
        edge = FakeEdge(**kw)
        monkeypatch.setattr(urllib.request.OpenerDirector, "open",
                            lambda self, fullurl, data=None, timeout=None:
                            edge.open(fullurl, data, timeout))
        return edge
    monkeypatch.setattr(socket.socket, "connect", _refuse)
    monkeypatch.setattr(socket, "create_connection", _refuse)
    monkeypatch.setattr(socket, "getaddrinfo", _refuse)
    monkeypatch.setattr(m, "OUT_DIR", tmp_path)
    monkeypatch.setattr(m.time, "sleep", lambda s: None)
    return install


def _rate_path(tmp_path) -> pd.DataFrame:
    return pd.read_parquet(tmp_path / "fred_rate_path.parquet")


# ── the fix: FRED is asked under a client name its edge serves ─────────────────────────
def test_the_rate_path_pull_gets_through_an_edge_that_refuses_other_client_names(wire, tmp_path):
    """THE REGRESSION. Under the archiver's generic client name this returned
    'fred_rate_path: FAILED (TimeoutError: The read operation timed out)' and wrote nothing."""
    edge = wire()
    line = m.pull_fred_rate_path()
    assert line.startswith("fred_rate_path: archived 9 rows"), line
    assert "FAILED" not in line
    df = _rate_path(tmp_path)
    assert sorted(df["series"].unique()) == sorted(SERIES)
    assert df.groupby("series")["observation_date"].max().to_dict() == dict.fromkeys(
        SERIES, "2026-11-27")
    assert df["value"].notna().all() and len(df) == 9          # the blank day is not a row
    asked = edge.fred_requests()
    assert [parse_qs(urlparse(u).query)["id"][0] for u, _ in asked] == list(SERIES)
    assert {ua for _, ua in asked} == {URLLIB_DEFAULT}


def test_the_name_sent_to_fred_carries_no_project_owner_or_address(wire):
    edge = wire()
    m.pull_fred_rate_path()
    for _, ua in edge.fred_requests():
        assert ua == m.FRED_UA["User-Agent"] == URLLIB_DEFAULT
        assert "@" not in ua and "archondex" not in ua.lower()
        assert ua != m.UA["User-Agent"] and ua != m.SEC_UA["User-Agent"]


def test_the_credit_spread_live_tail_reaches_fred_under_the_same_name(wire, tmp_path):
    """One rule per HOST, not per pull: `pull_credit_spread_oas` asks the same host for its
    live tail. The Wayback requests embed a FRED URL in their path and are NOT FRED."""
    edge = wire(bodies={sid: _csv(sid) for sid in m.OAS_SERIES})
    line = m.pull_credit_spread_oas()
    assert "FAILED" not in line and "NO source reachable" not in line, line
    assert {ua for _, ua in edge.fred_requests()} == {URLLIB_DEFAULT}
    wayback = [(u, ua) for u, ua in edge.seen if "web.archive.org" in u]
    assert wayback and {ua for _, ua in wayback} == {m.UA["User-Agent"]}
    got = pd.read_parquet(tmp_path / "credit_spread_oas.parquet")
    assert got["observation_date"].max() == "2026-11-27"       # the live tail landed


@pytest.mark.parametrize("url,which", [
    ("https://fred.stlouisfed.org/graph/fredgraph.csv?id=EFFR", "fred"),
    ("https://FRED.StLouisFed.org/graph/fredgraph.csv?id=EFFR", "fred"),
    ("https://web.archive.org/web/1id_/https://fred.stlouisfed.org/graph/fredgraph.csv?id=X",
     "generic"),
    ("https://fred.stlouisfed.org.evil.example/graph/fredgraph.csv?id=EFFR", "generic"),
    ("https://notfred.stlouisfed.org/x", "generic"),
    ("https://example.com/?u=fred.stlouisfed.org", "generic"),
    ("https://gamma-api.polymarket.com/markets", "generic"),
    ("https://api.elections.kalshi.com/trade-api/v2/markets", "generic"),
    ("https://www.sec.gov/Archives/edgar/daily-index/2026/QTR4/form.20261117.idx", "sec"),
    ("https://data.sec.gov/submissions/CIK0000320193.json", "sec"),
])
def test_the_client_name_is_chosen_by_exact_host(url, which):
    want = {"fred": m.FRED_UA, "generic": m.UA, "sec": m.SEC_UA}[which]
    assert m._headers_for(url) is want
    assert m._is_fred_host(url) is (which == "fred")


# ── it still fails loudly, and writes nothing it could not stand behind ────────────────
def test_a_refused_request_is_still_a_loud_failure(wire, tmp_path):
    """If the edge's rule changes again there is no fallback to hide it."""
    wire(serves=lambda ua: False)
    line = m.pull_fred_rate_path()
    assert line == "fred_rate_path: FAILED (TimeoutError: The read operation timed out)"
    assert not (tmp_path / "fred_rate_path.parquet").exists()


BLOCK_PAGE = b"<html><head><title>Access Denied</title></head><body>Reference #18</body></html>"


@pytest.mark.parametrize("bad", [
    b"observation_date,EFFR\n",                               # a 200 with a bare header
    b"observation_date,EFFR\n2026-11-26,\n2026-11-27,.\n",    # every value blank / "."
    BLOCK_PAGE,                                               # a 200 that is not the series
    b"error,EFFR\nrate limited,429\n",                        # a number on a date that is not one
    b"observation_date,EFFR,extra\n2026-11-27,3.88,1\n",      # a changed shape
    b"",                                                      # an empty body
], ids=["header_only", "all_blank", "block_page", "junk_date", "three_columns", "empty_body"])
@pytest.mark.parametrize("existing", [False, True], ids=["no_file_yet", "file_exists"])
def test_an_unusable_series_fails_the_whole_pull_and_writes_nothing(wire, tmp_path, bad,
                                                                    existing):
    """A 200 that carries no usable series is a FAILED pull. It used to be 'archived N
    rows' — a partial file with two series, or an EMPTY file when all three came back
    bare — which reads as a success."""
    path = tmp_path / "fred_rate_path.parquet"
    if existing:
        wire()
        assert "FAILED" not in m.pull_fred_rate_path()
    before = path.read_bytes() if existing else None
    wire(bodies={"EFFR": bad})                                 # the third series of three
    line = m.pull_fred_rate_path()
    assert line.startswith("fred_rate_path: FAILED ("), line
    assert "archived" not in line
    if existing:
        assert path.read_bytes() == before                     # not one byte changed
    else:
        assert not path.exists()                               # no partial, no empty file


def test_all_three_series_bare_writes_no_empty_file(wire, tmp_path):
    wire(bodies={sid: f"observation_date,{sid}\n".encode() for sid in SERIES})
    line = m.pull_fred_rate_path()
    assert line.startswith("fred_rate_path: FAILED ("), line
    assert not (tmp_path / "fred_rate_path.parquet").exists()


def test_a_pull_that_dies_part_way_writes_nothing(wire, tmp_path):
    """All or nothing (already true before T-419; locked here): two good series and a
    third that times out leave the file exactly as it was."""
    wire()
    m.pull_fred_rate_path()
    before = (tmp_path / "fred_rate_path.parquet").read_bytes()
    wire(bodies={"EFFR": TimeoutError("The read operation timed out")})
    line = m.pull_fred_rate_path()
    assert line == "fred_rate_path: FAILED (TimeoutError: The read operation timed out)"
    assert (tmp_path / "fred_rate_path.parquet").read_bytes() == before
