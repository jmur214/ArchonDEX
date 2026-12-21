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

T-452 (2026-12-21, the last section below). From 2026-12-18 FRED's CDN answers 403 to every
scripted fredgraph.csv request, this name included. With FRED_API_KEY set, both FRED pulls
read FRED's official API (`FakeEdge` models it too); without it they keep the CSV route. The
key is a made-up one of the real shape; the tests assert it never leaves api.stlouisfed.org
and never reaches a report line, an exception message or the archive.
"""
from __future__ import annotations

import ast
import email.message
import io
import json
import logging
import socket
import urllib.request
import urllib.response
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlparse

import pandas as pd
import pytest

import scripts.archive_altdata_t136 as m

SERIES = ("DFEDTARL", "DFEDTARU", "EFFR")
URLLIB_DEFAULT = f"Python-urllib/{urllib.request.__version__}"
API_HOST = "api.stlouisfed.org"
KEY = "0123456789abcdef0123456789abcdef"          # made up; the real key's shape (32 hex)
KEY2 = "3f9a1c7e5b2d4086a1f3c9e7d5b20468"         # made up too; for the pieces-of-a-key tests
TEST_KEYS = (KEY, KEY2)
ROWS = [("2026-11-24", "3.88"), ("2026-11-25", "3.88"), ("2026-11-26", ""),
        ("2026-11-27", "3.89")]
API_ROWS = [(d, v or ".") for d, v in ROWS]        # the API marks a no-print day with "."
CSV_ROUTE_FAILED = "fred_rate_path: FAILED (keyless CSV route, no FRED_API_KEY: "
CDN_BLOCK = b"<HTML><HEAD><TITLE>Access Denied</TITLE></HEAD><BODY>Reference #18</BODY></HTML>"


def _csv(sid: str) -> bytes:
    """A fredgraph.csv body: a header, dated values, and one blank (a no-print day)."""
    return ("observation_date," + sid + "\n"
            + "".join(f"{d},{v}\n" for d, v in ROWS)).encode()


def _api(rows: list[tuple[str, str]], offset: int = 0, limit: int = 100_000,
         count: int | None = None) -> bytes:
    """One page of an API observations body, with the realtime fields the API sends."""
    page = rows[offset:offset + limit]
    return json.dumps({
        "realtime_start": "2026-12-21", "realtime_end": "2026-12-21",
        "observation_start": "1600-01-01", "observation_end": "9999-12-31", "units": "lin",
        "output_type": 1, "file_type": "json", "order_by": "observation_date",
        "sort_order": "asc", "count": len(rows) if count is None else count,
        "offset": offset, "limit": limit,
        "observations": [{"realtime_start": "2026-12-21", "realtime_end": "2026-12-21",
                          "date": d, "value": v} for d, v in page]}).encode()


def _http_error(url: str, code: int, msg: str, body: bytes) -> HTTPError:
    return HTTPError(url, code, msg, email.message.Message(), io.BytesIO(body))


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
    a value that is an Exception is raised instead (a pull that dies part-way).
    ``refuse_csv`` models FRED's CDN from 2026-12-18: a 403 for every fredgraph.csv request.
    ``api`` overrides what the API serves for a series id: rows (paged by the request's
    offset and limit, as the API does — API_ROWS by default), bytes (served as they are),
    an Exception (raised) or a callable of the parsed query that returns bytes."""

    def __init__(self, bodies: dict | None = None, serves=lambda ua: ua.lower().startswith(
            "python-urllib"), api: dict | None = None, refuse_csv: bool = False) -> None:
        self.bodies = bodies or {}
        self.serves = serves
        self.api = api or {}
        self.refuse_csv = refuse_csv
        self.seen: list[tuple[str, str]] = []

    def open(self, fullurl, data=None, timeout=None):  # noqa: ANN001 — OpenerDirector.open
        req = fullurl if not isinstance(fullurl, str) else urllib.request.Request(fullurl)
        url, ua = req.full_url, req.get_header("User-agent") or ""
        self.seen.append((url, ua))
        host = (urlparse(url).hostname or "").lower()
        if host == API_HOST:
            return self._api(url)
        if host == "fred.stlouisfed.org":
            if self.refuse_csv:
                raise _http_error(url, 403, "Forbidden", CDN_BLOCK)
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

    def _api(self, url: str) -> "_Resp":
        q = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
        served = self.api.get(q["series_id"], API_ROWS)
        if isinstance(served, Exception):
            raise served
        if callable(served):
            return _Resp(served(q))
        if isinstance(served, bytes):
            return _Resp(served)
        return _Resp(_api(served, int(q["offset"]), int(q["limit"])))

    def fred_requests(self) -> list[tuple[str, str]]:
        return [(u, ua) for u, ua in self.seen
                if (urlparse(u).hostname or "") == "fred.stlouisfed.org"]

    def api_requests(self) -> list[dict[str, str]]:
        """The parsed query of every API request, in order."""
        return [{k: v[0] for k, v in parse_qs(urlparse(u).query).items()}
                for u, _ in self.seen if (urlparse(u).hostname or "") == API_HOST]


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
    # The CSV route unless a test sets the key (T-452): an exported key must not switch it.
    monkeypatch.delenv(m.FRED_API_KEY_ENV, raising=False)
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
    ("https://api.stlouisfed.org/fred/series/observations?series_id=EFFR", "fred"),   # T-452
    ("https://api.stlouisfed.org.evil.example/fred/series/observations", "generic"),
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
    assert line == CSV_ROUTE_FAILED + "TimeoutError: The read operation timed out)"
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
    assert line == CSV_ROUTE_FAILED + "TimeoutError: The read operation timed out)"
    assert (tmp_path / "fred_rate_path.parquet").read_bytes() == before


# ── T-452: FRED's official API, when the key is set ────────────────────────────────────
def _key_pieces(text: str, key: str = KEY, n: int = 8) -> list[str]:
    """Every run of ``n`` consecutive characters of ``key`` that ``text`` holds (a longer run
    holds them too)."""
    return sorted({key[i:i + n] for i in range(len(key) - n + 1) if key[i:i + n] in text})


@pytest.fixture
def key_watch(capsys: pytest.CaptureFixture, caplog: pytest.LogCaptureFixture):
    """After the test: no test key — nor any 8-character run of one — in anything printed to
    stdout or stderr, or in any log record of any logger at any level (review, 2026-12-21:
    a planted print(url) or logging.warning(url) passed every test before this)."""
    caplog.set_level(logging.DEBUG)
    yield
    out, err = capsys.readouterr()
    # Not caplog.text: pytest gives the handler fresh records each phase, so in teardown it
    # holds the teardown's records only — a planted logging.warning(url) passed unseen.
    logged = "\n".join(r.getMessage() for when in ("setup", "call", "teardown")
                       for r in caplog.get_records(when))
    for where, text in (("stdout", out), ("stderr", err), ("the logs", logged)):
        for k in TEST_KEYS:
            assert not _key_pieces(text, k), f"a test key reached {where}"


@pytest.fixture
def keyed(monkeypatch: pytest.MonkeyPatch, key_watch: None) -> None:
    """The key in the environment, as load_local_env leaves it on the laptop; watched."""
    monkeypatch.setenv(m.FRED_API_KEY_ENV, KEY)


def _raiser(make):
    """An `api` entry for FakeEdge that raises ``make(<the requested URL, key and all>)``."""
    def serve(q: dict[str, str]) -> bytes:
        raise make(m._fred_api_url(q["series_id"], q["api_key"], int(q["offset"])))
    return serve


def test_with_the_key_the_rate_path_reads_the_api_and_writes_what_the_csv_route_wrote(
        wire, tmp_path, monkeypatch, key_watch):
    """THE FIX. The CSV route (as served before 2026-12-18) and the API route (as served
    since) write the same archive: columns, dtypes, dates and values; the no-print day ("" in
    the CSV, "." in the API) is a row in neither. The API's realtime fields are not kept."""
    wire()
    csv_line = m.pull_fred_rate_path()
    assert csv_line.endswith("; via the keyless CSV route, no FRED_API_KEY"), csv_line
    by_csv = pd.read_parquet(tmp_path / "fred_rate_path.parquet")

    monkeypatch.setattr(m, "OUT_DIR", tmp_path / "api")
    monkeypatch.setenv(m.FRED_API_KEY_ENV, KEY)
    edge = wire(refuse_csv=True)                       # FRED's CDN as it stands since 12-18
    line = m.pull_fred_rate_path()
    assert line.startswith("fred_rate_path: archived 9 rows"), line
    assert line.endswith("; via the FRED API route"), line
    assert KEY not in line
    by_api = pd.read_parquet(tmp_path / "api" / "fred_rate_path.parquet")
    pd.testing.assert_frame_equal(by_api, by_csv, check_dtype=True)
    assert list(by_api.columns) == ["series", "observation_date", "value"]
    assert not edge.fred_requests()                    # no request for the CSV at all
    asked = edge.api_requests()
    assert [q["series_id"] for q in asked] == list(SERIES)
    assert all(q["api_key"] == KEY and q["file_type"] == "json" and q["offset"] == "0"
               and q["limit"] == "100000" for q in asked)          # the API's maximum page
    assert {ua for _, ua in edge.seen} == {URLLIB_DEFAULT}
    assert {urlparse(u).scheme for u, _ in edge.seen} == {"https"}


@pytest.mark.parametrize("csv_blank", ["", "."], ids=["csv_blank_empty", "csv_blank_dot"])
def test_the_api_frame_is_the_csv_frame_row_for_row(wire, csv_blank, key_watch):
    rows = [(d, v or csv_blank) for d, v in ROWS]
    wire(bodies={"EFFR": ("observation_date,EFFR\n"
                          + "".join(f"{d},{v}\n" for d, v in rows)).encode()})
    by_csv = m._fred_live_frame("EFFR", None)
    by_api = m._fred_live_frame("EFFR", KEY)
    pd.testing.assert_frame_equal(by_api, by_csv, check_dtype=True)
    assert by_api["observation_date"].tolist() == ["2026-11-24", "2026-11-25", "2026-11-27"]
    assert by_api["value"].tolist() == [3.88, 3.88, 3.89]


@pytest.mark.parametrize("unset", [None, "", "   "], ids=["unset", "empty", "blank"])
def test_without_the_key_the_csv_route_runs_as_before_and_fails_out_loud(
        wire, tmp_path, monkeypatch, unset):
    """No key (the cloud today): the CSV route, unchanged — and against the CDN's 403 a
    FAILED line that names the route. The API is never asked."""
    if unset is not None:
        monkeypatch.setenv(m.FRED_API_KEY_ENV, unset)
    edge = wire(refuse_csv=True)
    line = m.pull_fred_rate_path()
    assert line == CSV_ROUTE_FAILED + "HTTPError: HTTP Error 403: Forbidden)"
    assert not edge.api_requests()
    assert [parse_qs(urlparse(u).query)["id"][0] for u, _ in edge.fred_requests()] == [SERIES[0]]
    assert not (tmp_path / "fred_rate_path.parquet").exists()
    oas = m.pull_credit_spread_oas()
    assert oas.startswith("credit_oas: FAILED — ") and m._daily_rc([oas]) == 1
    assert ("the live FRED tail was not fetched (keyless CSV route, no FRED_API_KEY: "
            "HTTPError: HTTP Error 403: Forbidden)") in oas
    assert oas.endswith("live tail via the keyless CSV route, no FRED_API_KEY]")
    assert not edge.api_requests()


def test_with_the_key_an_api_failure_is_a_failure_never_a_fall_back_to_the_csv(
        wire, tmp_path, keyed):
    edge = wire(api={"EFFR": _raiser(lambda url: _http_error(url, 500, "Server Error", b""))})
    line = m.pull_fred_rate_path()
    assert line == "fred_rate_path: FAILED (FRED API route: HTTP 500)"
    assert not edge.fred_requests()                    # the CSV is served here, never asked
    assert not (tmp_path / "fred_rate_path.parquet").exists()


ECHOED = json.dumps({"error_code": 400, "error_message": (
    f"Bad Request.  The value for variable api_key ({KEY}) is not registered.")}).encode()


@pytest.mark.parametrize("make,said", [
    (lambda url: _http_error(url, 400, "Bad Request", ECHOED),
     "HTTP 400: Bad Request. The value for variable api_key (<redacted>) is not registered."),
    (lambda url: _http_error(url, 403, "Forbidden", CDN_BLOCK + url.encode()),
     "HTTP 403: a body that is not FRED's JSON error"),
    (lambda url: OSError(f"URL can't contain control characters. {url!r}"),   # InvalidURL's shape
     "OSError: URL can't contain control characters."),
    (lambda url: TimeoutError("The read operation timed out"),
     "TimeoutError: The read operation timed out"),
], ids=["http_400_echoing_the_key", "http_403_page_echoing_the_url", "error_holding_the_url",
        "timeout"])
def test_an_error_on_the_api_route_never_carries_the_key(wire, tmp_path, keyed, make, said):
    """REQUIRED (T-452). The request URL holds the key, urllib's errors hold the URL, and an
    error body may echo either. None of it reaches a report line or an exception message,
    and the original error is not chained to the one raised."""
    wire(api={sid: _raiser(make) for sid in (*SERIES, *m.OAS_SERIES)})
    rate = m.pull_fred_rate_path()
    oas = m.pull_credit_spread_oas()
    assert KEY not in rate and KEY not in oas
    assert rate.startswith(f"fred_rate_path: FAILED (FRED API route: {said}")
    assert f"the live FRED tail was not fetched (FRED API route: {said}" in oas
    assert m._daily_rc([oas]) == 1
    assert not (tmp_path / "fred_rate_path.parquet").exists()
    with pytest.raises(m.FredApiError) as caught:
        m._fred_api_frame("EFFR", KEY)
    err = caught.value
    assert KEY not in str(err) and KEY not in repr(err.args)
    assert err.__cause__ is None and err.__context__ is None
    import traceback
    assert KEY not in "".join(traceback.format_exception(err))


def _served(url: str, code: int, body: bytes, hdrs: email.message.Message | None = None):
    resp = urllib.response.addinfourl(io.BytesIO(body), hdrs or email.message.Message(), url,
                                      code)
    resp.msg = "Found" if code == 302 else "OK"
    return resp


def test_a_redirect_on_the_api_route_is_refused_so_the_key_goes_nowhere_else(
        monkeypatch, tmp_path, keyed):
    """Through urllib's REAL opener chain — only the HTTPS send is faked. urllib copies a
    request's URL (query string, key and all) onto the redirect it follows, so the API route
    follows none: one request, to api.stlouisfed.org, and a FAILED line."""
    asked: list[str] = []

    def https_open(self, req):  # noqa: ANN001 — HTTPSHandler.https_open
        asked.append(req.full_url)
        if (urlparse(req.full_url).hostname or "") != API_HOST:
            return _served(req.full_url, 200, _api(API_ROWS))   # what following would get
        hdrs = email.message.Message()
        hdrs["Location"] = "https://elsewhere.example/fred?" + urlparse(req.full_url).query
        return _served(req.full_url, 302, b"", hdrs)

    monkeypatch.setattr(urllib.request.HTTPSHandler, "https_open", https_open)
    monkeypatch.setattr(socket.socket, "connect", _refuse)
    monkeypatch.setattr(socket, "create_connection", _refuse)
    monkeypatch.setattr(socket, "getaddrinfo", _refuse)
    monkeypatch.setattr(m, "OUT_DIR", tmp_path)
    line = m.pull_fred_rate_path()
    assert len(asked) == 1 and urlparse(asked[0]).hostname == API_HOST
    assert line == ("fred_rate_path: FAILED (FRED API route: HTTP 302: refused a redirect "
                    "(to host 'elsewhere.example'); the key goes to api.stlouisfed.org only)")
    assert not (tmp_path / "fred_rate_path.parquet").exists()


@pytest.mark.parametrize("url", [
    "https://evil.example/fred/series/observations?api_key=" + KEY,
    "http://api.stlouisfed.org/fred/series/observations?api_key=" + KEY,
    "https://api.stlouisfed.org.evil.example/fred/series/observations?api_key=" + KEY,
], ids=["other_host", "plain_http", "lookalike_host"])
def test_the_api_fetch_sends_nothing_but_https_to_the_api_host(wire, url, key_watch):
    edge = wire()
    with pytest.raises(m.FredApiError) as caught:
        m._fred_api_get(url, KEY, 5)
    assert not [u for u, _ in edge.seen]               # URLs only: never print a User-Agent
    assert KEY not in str(caught.value)


def test_a_series_longer_than_one_page_is_read_whole(wire, tmp_path, keyed, monkeypatch):
    monkeypatch.setattr(m, "FRED_API_PAGE_LIMIT", 2)
    edge = wire()
    line = m.pull_fred_rate_path()
    assert line.startswith("fred_rate_path: archived 9 rows"), line
    assert [(q["series_id"], q["offset"], q["limit"]) for q in edge.api_requests()] == [
        (sid, off, "2") for sid in SERIES for off in ("0", "2")]
    df = _rate_path(tmp_path)
    assert df.groupby("series")["observation_date"].apply(list).to_dict() == dict.fromkeys(
        SERIES, ["2026-11-24", "2026-11-25", "2026-11-27"])


@pytest.mark.parametrize("page_limit,max_pages,count,why", [
    (100_000, 5, lambda off: 6, "the API served 4 of the 6 observations it counts"),
    (2, 5, lambda off: 4 if off == "0" else 5, "the API's observation count changed"),
    (1, 2, lambda off: 4, "the API served 2 of the 4 observations it counts"),
], ids=["short_of_its_count", "count_changes_between_pages", "more_pages_than_the_cap"])
def test_a_series_not_served_whole_fails_and_writes_nothing(wire, tmp_path, keyed, monkeypatch,
                                                           page_limit, max_pages, count, why):
    monkeypatch.setattr(m, "FRED_API_PAGE_LIMIT", page_limit)
    monkeypatch.setattr(m, "FRED_API_MAX_PAGES", max_pages)
    wire(api={"EFFR": lambda q: _api(API_ROWS, int(q["offset"]), int(q["limit"]),
                                     count=count(q["offset"]))})
    line = m.pull_fred_rate_path()
    # the page cap binds every series, so the first one asked (DFEDTARL) is the one that fails
    sid = "DFEDTARL" if max_pages * page_limit < len(API_ROWS) else "EFFR"
    assert line.startswith(f"fred_rate_path: FAILED (FRED API route: ValueError: {sid}: {why}")
    assert not (tmp_path / "fred_rate_path.parquet").exists()


@pytest.mark.parametrize("bad", [
    CDN_BLOCK,                                                          # a 200 that is no JSON
    b"[]",                                                              # JSON, not an object
    json.dumps({"observations": []}).encode(),                          # no count
    json.dumps({"count": "1", "observations": [
        {"date": "2026-11-27", "value": "3.89"}]}).encode(),            # a count that is text
    json.dumps({"count": 1, "observations": [
        {"date": "2026-11-27", "value": 3.89}]}).encode(),              # a value that is no text
    json.dumps({"count": 1, "observations": [{"value": "3.89"}]}).encode(),     # no date
    _api([("2026-11-26", "."), ("2026-11-27", ".")]),                   # every value "."
    _api([("27/11/2026", "3.89")]),                                     # a date that is not one
    _api([("2026-11-27", "inf")]),                                      # not a finite number
    _api([]),                                                           # no observation at all
], ids=["block_page", "json_list", "no_count", "text_count", "numeric_value", "no_date",
        "all_dots", "junk_date", "infinite", "empty"])
@pytest.mark.parametrize("existing", [False, True], ids=["no_file_yet", "file_exists"])
def test_an_unusable_api_body_fails_the_whole_pull_and_writes_nothing(wire, tmp_path, keyed,
                                                                      bad, existing):
    path = tmp_path / "fred_rate_path.parquet"
    if existing:
        wire()
        assert "FAILED" not in m.pull_fred_rate_path()
    before = path.read_bytes() if existing else None
    wire(api={"EFFR": bad})                                    # the third series of three
    line = m.pull_fred_rate_path()
    assert line.startswith("fred_rate_path: FAILED (FRED API route: "), line
    if existing:
        assert path.read_bytes() == before                     # not one byte changed
    else:
        assert not path.exists()


def test_with_the_key_the_credit_spread_live_tail_reads_the_api(wire, tmp_path, keyed):
    """The Wayback deep history is unchanged (it is not FRED, and carries no key)."""
    edge = wire(refuse_csv=True)
    line = m.pull_credit_spread_oas()
    assert KEY not in line and not _key_pieces(line)           # a success line too (review)
    assert "FAILED" not in line, line
    assert line.endswith("live tail via the FRED API route]"), line
    assert not edge.fred_requests()
    assert [q["series_id"] for q in edge.api_requests()] == list(m.OAS_SERIES)
    wayback = [u for u, _ in edge.seen if "web.archive.org" in u]
    assert len(wayback) == len(m.OAS_SERIES) and not any("api_key" in u for u in wayback)
    got = pd.read_parquet(tmp_path / "credit_spread_oas.parquet")
    assert got["observation_date"].max() == "2026-11-27"       # the live tail landed
    assert list(got.columns) == ["series", "observation_date", "value"]


def test_the_key_is_never_written_to_the_archive(wire, tmp_path, keyed):
    wire()
    assert "FAILED" not in m.pull_fred_rate_path()
    assert "FAILED" not in m.pull_credit_spread_oas()
    written = sorted(p for p in tmp_path.iterdir() if p.is_file())
    assert written and all(KEY.encode() not in p.read_bytes() for p in written)


def test_redaction_covers_the_key_in_every_spelling():
    from urllib.parse import quote, quote_plus
    url = m._fred_api_url("EFFR", KEY, 0)
    assert KEY in url                                          # the request itself carries it
    for text in (url, f"x {KEY} y", repr(url)):
        assert KEY not in m._fred_redact(text, KEY)
    assert m._fred_redact("?api_key=anything&x=1", None) == "?api_key=<redacted>&x=1"
    odd = "a b/c+d&e"
    for form in (odd, quote(odd, safe=""), quote_plus(odd)):
        assert form not in m._fred_redact(f"[{form}]", odd)


def test_only_the_script_entry_loads_the_env_file():
    """On the laptop the key lives in the repo's .env, which the launchd wrapper does not
    source: the `__main__` block loads it (core/env.py). Nothing else in the module does, so
    a test or the cloud pulse that imports the module and calls main() or a pull never loads
    a .env."""
    tree = ast.parse(Path(m.__file__).read_text())

    def calls(node: ast.AST) -> set[str]:
        return {getattr(n.func, "id", getattr(n.func, "attr", "")) for n in ast.walk(node)
                if isinstance(n, ast.Call)}
    guards = [n for n in tree.body if isinstance(n, ast.If) and isinstance(n.test, ast.Compare)
              and getattr(n.test.left, "id", "") == "__name__"]
    assert len(guards) == 1 and "load_local_env" in calls(guards[0])
    assert not any("load_local_env" in calls(n) for n in tree.body if n is not guards[0])


# ── T-452 review (2026-12-21): pieces of the key, the printed output, a repeated page ────────
@pytest.fixture
def keyed2(monkeypatch: pytest.MonkeyPatch, key_watch: None) -> str:
    """A second made-up key, of no regular pattern, for the pieces-of-a-key tests."""
    monkeypatch.setenv(m.FRED_API_KEY_ENV, KEY2)
    return KEY2


def _all_lines_and_error(key: str) -> list[str]:
    """Both pulls' lines and the API frame's own exception message, under ``key``."""
    texts = [m.pull_fred_rate_path(), m.pull_credit_spread_oas()]
    with pytest.raises(Exception) as caught:
        m._fred_api_frame("EFFR", key)
    return texts + [str(caught.value), repr(caught.value.args)]


@pytest.mark.parametrize("left", [4, 7, 8, 12, 31])
def test_an_api_error_message_cut_to_length_keeps_no_piece_of_the_key(wire, tmp_path, keyed2,
                                                                      left):
    """THE REVIEW'S FINDING. The API's error_message is cut to 160 characters for the line.
    Cut first and redacted after, a key that straddles the cut lost its tail and the whole-key
    redaction no longer saw it: '... api key 3f9a1c7e' reached both lines and the exception.
    Here the cut falls ``left`` characters into the key; no 4-character run of it survives."""
    lead = "x" * (m.FRED_API_ERROR_CHARS - len(" the api key ") - left)
    said = f"{lead} the api key {KEY2} is not registered"
    assert said.index(KEY2) == m.FRED_API_ERROR_CHARS - left          # the cut is where meant
    body = json.dumps({"error_code": 400, "error_message": said}).encode()
    wire(api={sid: _raiser(lambda url: _http_error(url, 400, "Bad Request", body))
              for sid in (*SERIES, *m.OAS_SERIES)})
    texts = _all_lines_and_error(KEY2)
    assert texts[0].startswith("fred_rate_path: FAILED (FRED API route: HTTP 400: xxxx")
    for text in texts:
        assert not _key_pieces(text, KEY2, 4)


def test_a_run_of_the_key_inside_a_message_is_redacted(wire, tmp_path, keyed2):
    """The backstop: a message holding only PART of the key (12 of its characters) — which a
    whole-key redaction cannot see — is redacted too."""
    body = json.dumps({"error_code": 400,
                       "error_message": f"Bad Request. Key {KEY2[5:17]}… is not valid."}).encode()
    wire(api={sid: _raiser(lambda url: _http_error(url, 400, "Bad Request", body))
              for sid in (*SERIES, *m.OAS_SERIES)})
    texts = _all_lines_and_error(KEY2)
    assert "Bad Request. Key <redacted>" in texts[0], texts[0]
    for text in texts:
        assert not _key_pieces(text, KEY2, 8)


@pytest.mark.parametrize("lead", ["", "n=", "x" * 16], ids=["key", "key_after_2", "key_after_16"])
def test_a_key_inside_count_never_reaches_a_line(wire, tmp_path, keyed2, lead):
    """The count is quoted, cut to 20 characters, when it is not an integer: it was cut
    first and 20 characters of a key in it reached both lines."""
    body = json.dumps({"count": lead + KEY2, "observations": []}).encode()
    wire(api={sid: body for sid in (*SERIES, *m.OAS_SERIES)})
    texts = _all_lines_and_error(KEY2)
    assert "the API body carries no observation count and list" in texts[0], texts[0]
    for text in texts:
        assert not _key_pieces(text, KEY2, 4)


@pytest.mark.parametrize("where", ["date", "value"])
@pytest.mark.parametrize("lead", ["", "x" * 16], ids=["key", "key_after_16"])
def test_a_key_inside_an_observation_never_reaches_a_line(wire, tmp_path, keyed2, where, lead):
    """An observation's date or value is quoted, cut to 20 characters, when it is not a date
    or a finite number (_fred_observations_frame)."""
    row = (lead + KEY2, "3.89") if where == "date" else ("2026-11-27", lead + KEY2)
    wire(api={sid: _api([row]) for sid in (*SERIES, *m.OAS_SERIES)})
    texts = _all_lines_and_error(KEY2)
    assert ("is not a YYYY-MM-DD date" if where == "date" else "not a finite number") in texts[0]
    for text in texts:
        assert not _key_pieces(text, KEY2, 4)


def test_the_daily_run_never_prints_or_logs_the_key(wire, tmp_path, keyed, capsys, caplog):
    """main() — what the launchd entry runs — with the key set and every host faked: FRED's
    API and the Wayback capture served, every other host refused, no socket. The FRED lines
    report the API route, and the key is in no printed line, no stderr and no log record (the
    review planted print(url) and logging.warning(url) in the API fetch: nothing caught them)."""
    edge = wire(refuse_csv=True)
    m.main(["--out-dir", str(tmp_path / "run")])
    out, err = capsys.readouterr()
    assert "[T136-D] fred_rate_path: archived 9 rows" in out
    assert "live tail via the FRED API route]" in out
    assert len(edge.api_requests()) == len(SERIES) + len(m.OAS_SERIES)
    for text in (out, err, caplog.text):
        assert KEY not in text and not _key_pieces(text, KEY, 8)


@pytest.mark.parametrize("served", [
    lambda q: _api(API_ROWS, 0, int(q["limit"])),                      # ignores `offset`
    lambda q: _api([("2026-11-25", "3.88"), ("2026-11-24", "3.88")]),  # out of order
    lambda q: _api([("2026-11-24", "3.88"), ("2026-11-24", "3.89")]),  # one date twice
], ids=["page_served_twice", "out_of_order", "duplicate_date"])
def test_dates_that_do_not_ascend_fail_the_series_and_write_nothing(wire, tmp_path, keyed,
                                                                   monkeypatch, served):
    """THE REVIEW'S PAGING FINDING. With two rows a page, a server that ignores `offset`
    served page 1 twice: 2 + 2 matched the count of 4, the pull said 'archived', one row was
    lost and _append de-duplicated the rest away. The request sorts ascending, so the dates
    must ascend strictly within a page and from one page to the next."""
    monkeypatch.setattr(m, "FRED_API_PAGE_LIMIT", 2)
    wire(api={"EFFR": served})
    line = m.pull_fred_rate_path()
    assert line.startswith("fred_rate_path: FAILED (FRED API route: ValueError: EFFR: the API's "
                           "dates do not ascend ('2026-11-2"), line
    assert not (tmp_path / "fred_rate_path.parquet").exists()
