"""T-431 (2026-12-13): SEC stopped publishing the daily FORM index after 2026-12-04.

From 12-07 the EDGAR daily-index folder holds ``index.YYYYMMDD.json`` (and
``company.YYYYMMDD.idx``); a request for the missing ``form.YYYYMMDD.idx`` answers HTTP 403
with S3's AccessDenied body. The 8-K feed and the Form 4 archive read only the form file, so
both archived nothing from 12-07, and the 403 was discarded. These locks drive both
consumers through a fake SEC that serves TRIMMED REAL FILES (tests/fixtures/t431_edgar_index/,
see its README entry):

  * both ways — on 2026-12-04 (the one day SEC published both) the JSON path and the form
    path give identical frames, and identical archives, for each consumer;
  * the 12-07 JSON alone (the form file 403) yields the 8-K and Form 4 rows;
  * every day asked says what each source answered; a 403/404 is asked once, a transient
    failure twice; a 403 says whether SEC lacks the file ("missing") or REFUSED the client,
    from at most 4 KB of its body read within 2 s;
  * the Form 4 window is on the EDGAR business-day calendar: a holiday is never asked;
  * a body most of whose rows are dated another day is unusable for the day asked;
  * a day every source answered "missing" for while a later day was served is recorded as
    not published by SEC: no PARTIAL, no "given up"; it is asked again while inside the
    reach (SEC posts days late) whatever the archive holds and through an early-exit run,
    archived recovered when served, reported once if never;
  * the self-heal: days the archive does not hold within 15 business days are asked again,
    rows recovered that way say so (``recovered``), are never back-dated, and a gap older
    than the reach is reported as given up; days a truncated run left unfinished are
    carried in the receipt and asked again, and leave the carry when they pass the reach;
  * the Form 4 pull's wall-clock cap and its "window gave no row" LOUD.

No network: the transport (``_get``) is faked, or (for the 403 bodies) urllib's own HTTPS
handler is, and sockets are refused.
"""
from __future__ import annotations

import io
import json
import socket
import urllib.error
import urllib.request
from email.message import Message
from pathlib import Path
from types import SimpleNamespace
from typing import Optional

import pandas as pd
import pytest

import scripts.archive_altdata_t136 as ad
from paper_trader.altdata_archive import _out_dir_under_root

FIX = Path(__file__).parent / "fixtures" / "t431_edgar_index"
FORM_1204 = (FIX / "form.20261204.idx").read_bytes()
JSON_1204 = (FIX / "index.20261204.json").read_bytes()
JSON_1207 = (FIX / "index.20261207.json").read_bytes()


def _refuse(*_a: object, **_k: object) -> None:
    raise OSError("network refused by the T-431 locks")


@pytest.fixture(autouse=True)
def _hermetic(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(socket.socket, "connect", _refuse)
    monkeypatch.setattr(socket, "create_connection", _refuse)
    monkeypatch.setattr(socket, "getaddrinfo", _refuse)
    monkeypatch.setattr(ad, "EDGAR_8K_RATE_SLEEP_S", 0.0)
    monkeypatch.setattr(ad, "SNAP_DATE", "2026-12-14")


# What SEC's storage answers for an object it does not have: a 403 carrying S3's AccessDenied
# error document. Byte-identical through `<RequestId>` to SEC's real body, captured 2026-12-13
# from form.20261207.idx; the ids after it are placeholders.
S3_ACCESS_DENIED = (b'<?xml version="1.0" encoding="UTF-8"?>\n<Error><Code>AccessDenied</Code>'
                    b"<Message>Access Denied</Message><RequestId>0000000000000000</RequestId>"
                    b"<HostId>placeholder</HostId></Error>")
# SEC refusing the CLIENT. The phrase is the one the Archives host's refusal page carries
# (.claude/agent-memory/ml-architect/reference_sec_edgar_access_quirks.md); the page around
# it is built here, its phrase put past a long head, and it echoes a user agent — none of
# which may reach the record.
UNDECLARED_PAGE = (b"<!DOCTYPE html PUBLIC \"-//W3C//DTD XHTML 1.0 Transitional//EN\">\n<html>"
                   b"<head><title>SEC.gov | Request Rate Threshold Exceeded</title><style>"
                   + b"p { margin: 0 }\n" * 60 + b"</style></head><body><h1>Your Request "
                   b"Originates from an Undeclared Automated Tool</h1><p>user agent: "
                   b"x-client probe@example.com</p></body></html>")
AKAMAI_PAGE = (b"<HTML><HEAD>\n<TITLE>Access Denied</TITLE>\n</HEAD><BODY>\n<H1>Access Denied"
               b"</H1>\nYou don't have permission to access this on this server.</BODY></HTML>")


def _http_error(url: str, code: int, body: bytes) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(url, code, "Forbidden", Message(), io.BytesIO(body))


def _missing(url: str) -> urllib.error.HTTPError:
    """What SEC's storage answers for an object it does not have."""
    return _http_error(url, 403, S3_ACCESS_DENIED)


def _refused(url: str = "u") -> urllib.error.HTTPError:
    """SEC refusing the client."""
    return _http_error(url, 403, UNDECLARED_PAGE)


def _rows(raw: bytes, source: str) -> list[dict]:
    """(cik, accession, form, date) for every row of a fixture body (none for a body that
    is not an index: the fake serves those too)."""
    if source == "json":
        try:
            return [{"cik": int(r["cik"]), "acc": r["fileName"].rsplit("/", 1)[1][:-4],
                     "form": r["formType"], "date": r["dateFiled"]} for r in json.loads(raw)]
        except (ValueError, TypeError, KeyError, IndexError):
            return []
    out = []
    for line in raw.decode("latin-1").splitlines():
        p = line.split()
        if len(p) >= 5 and p[-3].isdigit() and p[-1].startswith("edgar/"):
            out.append({"cik": int(p[-3]), "acc": p[-1].rsplit("/", 1)[1][:-4],
                        "form": p[0], "date": p[-2]})
    return out


def _redate(raw: bytes, day: str, ciks: Optional[set[int]] = None) -> bytes:
    """The 12-07 JSON as if SEC had published it for ``day`` (YYYYMMDD): dates re-stamped
    and each accession re-numbered `<filer agent>-<MM>-<DD><nnnn>` (one number per original
    accession, so a filing listed under two CIKs keeps one), so every day holds its own
    filings. ``ciks`` keeps only those filers."""
    out: list[dict] = []
    renum: dict[str, str] = {}
    for r in json.loads(raw):
        if ciks is not None and int(r["cik"]) not in ciks:
            continue
        acc = r["fileName"].rsplit("/", 1)[1][:-4]
        new = renum.setdefault(acc, f"{acc[:10]}-{day[4:6]}-{day[6:8]}{len(renum):04d}")
        out.append({**r, "dateFiled": day,
                    "fileName": r["fileName"].replace(acc, new),
                    "url": r["url"].replace(acc, new)})
    return json.dumps(out).encode()


class FakeSec:
    """SEC as the archiver sees it: per-day JSON and form bodies (anything else is a 403),
    the ticker map, and one submissions document per CIK built from every row it serves.
    ``fail[url_suffix]`` raises its exceptions, in order, before the URL is served."""

    def __init__(self, json_days: Optional[dict[str, bytes]] = None,
                 form_days: Optional[dict[str, bytes]] = None,
                 fail: Optional[dict[str, list[BaseException]]] = None) -> None:
        self.json_days = dict(json_days or {})
        self.form_days = dict(form_days or {})
        self.fail = {k: list(v) for k, v in (fail or {}).items()}
        self.asked: list[str] = []
        rows = ([r for b in self.json_days.values() for r in _rows(b, "json")]
                + [r for b in self.form_days.values() for r in _rows(b, "form")])
        self.subs: dict[int, list[dict]] = {}
        for r in rows:
            if all(r["acc"] != x["acc"] for x in self.subs.get(r["cik"], [])):
                self.subs.setdefault(r["cik"], []).append(r)
        self.eightk_ciks = sorted({r["cik"] for r in rows if r["form"] == "8-K"})
        self.universe = [f"T{c}" for c in self.eightk_ciks]

    def get(self, url: str, timeout: float = 90) -> bytes:
        assert ad._is_sec_host(url), url
        self.asked.append(url)
        for suffix, errs in self.fail.items():
            if url.endswith(suffix) and errs:
                raise errs.pop(0)
        if url.endswith("/files/company_tickers.json"):
            return json.dumps({str(i): {"cik_str": c, "ticker": f"T{c}", "title": f"T{c}"}
                               for i, c in enumerate(self.eightk_ciks)}).encode()
        name = url.rsplit("/", 1)[1]
        if "/daily-index/" in url and name.startswith("index.") and name[6:14] in self.json_days:
            return self.json_days[name[6:14]]
        if "/daily-index/" in url and name.startswith("form.") and name[5:13] in self.form_days:
            return self.form_days[name[5:13]]
        if "/submissions/CIK" in url:
            got = self.subs.get(int(url.rsplit("CIK", 1)[1][:10]), [])
            return json.dumps({"filings": {"recent": {
                "accessionNumber": [r["acc"] for r in got],
                "filingDate": [f"{r['date'][:4]}-{r['date'][4:6]}-{r['date'][6:]}" for r in got],
                "acceptanceDateTime": ["2026-12-04T16:05:00.000Z"] * len(got),
                "form": [r["form"] for r in got], "items": ["8.01"] * len(got),
                "primaryDocument": ["d.htm"] * len(got)}}}).encode()
        raise _missing(url)

    def days_asked(self, source: str) -> list[str]:
        pre = "index." if source == "json" else "form."
        return sorted({u.rsplit("/", 1)[1][len(pre):len(pre) + 8] for u in self.asked
                       if "/daily-index/" in u and u.rsplit("/", 1)[1].startswith(pre)})


def _pull_8k(monkeypatch: pytest.MonkeyPatch, root: Path, sec: FakeSec, as_of: str,
             universe: Optional[list[str]] = None, **kw) -> str:
    monkeypatch.setattr(ad, "_get", sec.get)
    with _out_dir_under_root(ad, root):
        return ad.pull_8k_items(sec.universe if universe is None else universe,
                                as_of=as_of, **kw)


def _pull_4(monkeypatch: pytest.MonkeyPatch, root: Path, sec: FakeSec, as_of: str,
            days_back: int = 5) -> str:
    monkeypatch.setattr(ad, "_get", sec.get)
    with _out_dir_under_root(ad, root):
        return ad.pull_form4_index(days_back=days_back, as_of=as_of)


def _panel(root: Path) -> pd.DataFrame:
    return pd.read_parquet(root / ad.EDGAR_8K_PANEL)


def _form4(root: Path) -> pd.DataFrame:
    return pd.read_parquet(root / ad.EDGAR_FORM4_INDEX)


def _receipt(root: Path) -> dict:
    return json.loads((root / ad.EDGAR_8K_RECEIPT).read_text())


def _bdays(first: str, last: str) -> list[str]:
    """EDGAR business days (weekdays less US federal holidays) as YYYYMMDD."""
    from pandas.tseries.holiday import USFederalHolidayCalendar
    closed = set(USFederalHolidayCalendar().holidays(first, last))
    return [f"{d:%Y%m%d}" for d in pd.bdate_range(first, last) if d not in closed]


# --------------------------------------------------------------------------------------- #
# Both ways, on the real 2026-12-04 files
# --------------------------------------------------------------------------------------- #
def test_on_1204_the_json_and_the_form_file_give_the_same_8k_frame():
    by_json = ad._index_8k_frame(ad._json_index_rows(JSON_1204, ad._FORMS_8K))
    by_form = ad._parse_form_index_8k(FORM_1204.decode("latin-1"))
    pd.testing.assert_frame_equal(by_json, by_form)
    want = {r["acc"] for r in _rows(JSON_1204, "json") if r["form"] == "8-K"}
    assert len(by_json) == len(want) == 8 and set(by_json["accession"]) == want
    amended = {r["acc"] for r in _rows(JSON_1204, "json") if r["form"] == "8-K/A"}
    assert amended and not amended & set(by_json["accession"])        # 8-K/A excluded


def test_on_1204_the_json_and_the_form_file_give_the_same_form4_frame():
    by_json = ad._form4_frame(ad._json_index_rows(JSON_1204, ad._FORMS_4))
    by_form = ad._form4_frame(ad._form_index_rows(FORM_1204.decode("latin-1"), ad._FORMS_4))
    pd.testing.assert_frame_equal(by_json, by_form)
    assert len(by_json) == 16 and set(by_json["form_type"]) == {"4"}   # 4/A excluded
    # the one name longer than the form file's 60-character column reads the same both ways
    long = by_json[by_json["cik"] == "1558786"]["company"]
    assert list(long) == ["Trust dated 9/28/2000 between Alfred M. Rankin, Jr., as Trus"]
    full = [r["companyName"] for r in json.loads(JSON_1204) if r["cik"] == "1558786"]
    assert len(full[0]) > 60                                           # the JSON has it whole


def test_on_1204_each_archive_is_the_same_whichever_file_served_it(tmp_path, monkeypatch):
    by = {"json": FakeSec(json_days={"20261204": JSON_1204}),
          "form": FakeSec(form_days={"20261204": FORM_1204})}
    for src, sec in by.items():
        line = _pull_8k(monkeypatch, tmp_path / src, sec, as_of="2026-12-07", days_back=4)
        assert line.startswith("edgar_8k: +8 new"), line
        _pull_4(monkeypatch, tmp_path / src, sec, as_of="2026-12-07", days_back=4)
    p = {s: _panel(tmp_path / s).sort_values("accession").reset_index(drop=True) for s in by}
    f = {s: _form4(tmp_path / s).sort_values("file_name").reset_index(drop=True) for s in by}
    assert set(p["json"]["index_source"]) == {"json"} and set(p["form"]["index_source"]) == {"form"}
    assert set(f["json"]["index_source"]) == {"json"} and set(f["form"]["index_source"]) == {"form"}
    same = ["fetched_at", "index_source"]
    pd.testing.assert_frame_equal(p["json"].drop(columns=same), p["form"].drop(columns=same))
    pd.testing.assert_frame_equal(f["json"].drop(columns=["index_source"]),
                                  f["form"].drop(columns=["index_source"]))
    assert len(f["json"]) == 16 and not f["json"]["recovered"].any()


# --------------------------------------------------------------------------------------- #
# The 12-07 JSON alone (the form file 403s)
# --------------------------------------------------------------------------------------- #
def test_the_1207_json_alone_yields_the_8k_and_form4_rows(tmp_path, monkeypatch):
    sec = FakeSec(json_days={"20261207": JSON_1207})
    line = _pull_8k(monkeypatch, tmp_path, sec, as_of="2026-12-08", days_back=2)
    want = {r["acc"] for r in _rows(JSON_1207, "json") if r["form"] == "8-K"}
    assert len(want) == 10 and line.startswith("edgar_8k: +10 new"), line
    assert "2026-12-07: json ok" in line, line
    panel = _panel(tmp_path)
    assert set(panel["accession"]) == want and set(panel["index_source"]) == {"json"}
    assert _receipt(tmp_path)["index_sources"] == {"2026-12-07": "json"}
    line4 = _pull_4(monkeypatch, tmp_path, sec, as_of="2026-12-08", days_back=2)
    four = _form4(tmp_path)
    assert len(four) == 12 and set(four["date_filed"]) == {"20261207"}, line4
    assert set(four["index_source"]) == {"json"} and "2026-12-07: json ok" in line4
    # the form file was never needed for 12-07, and the run day itself is not posted yet
    assert "2026-12-08: json HTTP 403 missing, form HTTP 403 missing" in line4, line4


# --------------------------------------------------------------------------------------- #
# Every day asked says what each source answered
# --------------------------------------------------------------------------------------- #
def test_every_day_asked_says_what_each_source_answered(tmp_path, monkeypatch):
    """12-03: no JSON (before SEC published one), the form file serves. 12-04: both, the
    JSON serves. 12-07: a block page instead of JSON, no form file. 12-08: the JSON times
    out twice, no form file. 12-09: the JSON serves."""
    block = b"<html><body>Request Rate Threshold Exceeded</body></html>"
    sec = FakeSec(json_days={"20261204": JSON_1204, "20261207": block,
                             "20261208": JSON_1207,
                             "20261209": _redate(JSON_1207, "20261209")},
                  form_days={"20261203": FORM_1204.replace(b"20261204", b"20261203"),
                             "20261204": FORM_1204},
                  fail={"index.20261208.json": [TimeoutError("read"), TimeoutError("read")]})
    line = _pull_8k(monkeypatch, tmp_path, sec, as_of="2026-12-10", days_back=8)
    for said in ("2026-12-09: json ok",
                 "2026-12-08: json TimeoutError x2, form HTTP 403 missing",
                 "2026-12-07: json unusable (JSONDecodeError), form HTTP 403 missing",
                 "2026-12-04: json ok",
                 "2026-12-03: json HTTP 403 missing, form ok"):
        assert said in line, (said, line)
    answers = _receipt(tmp_path)["index_answers"]
    assert answers["2026-12-08"] == ["json TimeoutError x2", "form HTTP 403 missing"]
    assert answers["2026-12-03"][0] == "json HTTP 403 missing" and answers["2026-12-03"][
        1].startswith("form ok (")
    # neither a transient failure nor a block page is "not published", a later day served
    assert _receipt(tmp_path)["index_not_published"] == [] and "not published" not in line
    assert answers["2026-12-07"][0].startswith("json unusable (JSONDecodeError: ")
    assert _receipt(tmp_path)["index_sources"] == {
        "2026-12-09": "json", "2026-12-04": "json", "2026-12-03": "form"}
    # a day no source served is missing; a day whose body held no row (the block page) is
    # BLANK, the old feed's word for "a block page or a format change"
    assert _receipt(tmp_path)["index_missing"] == ["2026-12-08"]
    assert _receipt(tmp_path)["index_ok"]["2026-12-07"] == 0
    # a 403 is asked once (here SEC does not have the file); a timeout is asked twice
    asked = sec.asked
    assert sum(u.endswith("form.20261208.idx") for u in asked) == 1
    assert sum(u.endswith("index.20261203.json") for u in asked) == 1
    assert sum(u.endswith("index.20261208.json") for u in asked) == 2


def test_a_server_error_is_asked_twice_and_served_on_the_second_ask(tmp_path, monkeypatch):
    err = urllib.error.HTTPError("u", 503, "Unavailable", Message(), None)
    sec = FakeSec(json_days={"20261207": JSON_1207}, fail={"index.20261207.json": [err]})
    line = _pull_8k(monkeypatch, tmp_path, sec, as_of="2026-12-08", days_back=2)
    assert line.startswith("edgar_8k: +10 new") and "2026-12-07: json ok" in line, line
    assert sum(u.endswith("index.20261207.json") for u in sec.asked) == 2


@pytest.mark.parametrize("bad, why", [
    (b'{"cik": "1"}', "not a list"),
    (b"[1, 2]", "not an object"),
    (json.dumps([{"cik": "1", "companyName": "X", "formType": "8-K",
                  "dateFiled": "20261204"}]).encode(), "no field fileName"),
    (JSON_1204.replace(b'"dateFiled":"20261204"', b'"dateFiled":"2026-12-04"'), "dateFiled="),
    (JSON_1204.replace(b'"cik":"2969"', b'"cik":"CIK2969"'), "cik="),
    (JSON_1204.replace(b"edgar/data/2969/0001193125-26-487753.txt", b"2969/x.htm"), "fileName="),
], ids=["a_dict", "not_objects", "a_field_renamed", "iso_dates", "cik_text", "file_html"])
def test_a_json_of_another_shape_is_unusable_on_record_and_the_form_file_is_read(
        tmp_path, monkeypatch, bad, why):
    with pytest.raises(ValueError, match=why):
        ad._json_index_rows(bad, ad._FORMS_8K)
    sec = FakeSec(json_days={"20261204": bad}, form_days={"20261204": FORM_1204})
    line = _pull_8k(monkeypatch, tmp_path, sec, as_of="2026-12-07", days_back=4)
    assert line.startswith("edgar_8k: +8 new"), line
    assert "2026-12-04: json unusable (ValueError), form ok" in line, line
    assert set(_panel(tmp_path)["index_source"]) == {"form"}


def test_a_json_holding_no_row_of_the_form_is_followed_by_the_form_file(tmp_path, monkeypatch):
    no_8k = json.dumps([r for r in json.loads(JSON_1204) if r["formType"] != "8-K"]).encode()
    sec = FakeSec(json_days={"20261204": no_8k}, form_days={"20261204": FORM_1204})
    line = _pull_8k(monkeypatch, tmp_path, sec, as_of="2026-12-07", days_back=4)
    assert "2026-12-04: json no 8-K row, form ok" in line, line
    assert len(_panel(tmp_path)) == 8


def test_no_source_at_all_is_failed_with_every_answer(tmp_path, monkeypatch):
    line = _pull_8k(monkeypatch, tmp_path, FakeSec(json_days={"20261204": JSON_1204}),
                    as_of="2026-12-14", days_back=5)
    assert line.startswith("edgar_8k: FAILED (no usable EDGAR daily index in 5d: missing "
                           "['2026-12-11', '2026-12-10']"), line
    assert ("2026-12-11: json HTTP 403 missing, form HTTP 403 missing | "
            "2026-12-10: json HTTP 403 missing, form HTTP 403 missing") in line, line
    line4 = _pull_4(monkeypatch, tmp_path, FakeSec(), as_of="2026-12-14")
    assert line4.startswith("form4: 0 rows across 5d") and "LOUD" in line4, line4
    assert "2026-12-11: json HTTP 403 missing, form HTTP 403 missing" in line4, line4


# --------------------------------------------------------------------------------------- #
# The self-heal
# --------------------------------------------------------------------------------------- #
def _outage_sec() -> FakeSec:
    """SEC on 2026-12-14: the 12-04 files, then the JSON only for 12-07 .. 12-11."""
    return FakeSec(json_days={"20261204": JSON_1204, "20261207": JSON_1207,
                              **{d: _redate(JSON_1207, d) for d in _bdays("2026-12-08",
                                                                          "2026-12-11")}},
                   form_days={"20261204": FORM_1204})


def test_the_gap_since_1204_is_recovered_marked_and_never_back_dated(tmp_path, monkeypatch):
    """The 2026-12-14 case: the archives hold 12-04; 12-07 .. 12-11 were never archived.
    The normal window (days_back=5) reaches only 12-10 and 12-11."""
    root = tmp_path / "r"
    # day 1's window is 12-04 alone: the fake has no 12-03, which would otherwise be recorded
    # as not published (12-04 served) and asked again on 12-14
    day1 = FakeSec(json_days={"20261204": JSON_1204}, form_days={"20261204": FORM_1204})
    _pull_8k(monkeypatch, root, day1, as_of="2026-12-07", days_back=4,
             universe=_outage_sec().universe)
    _pull_4(monkeypatch, root, day1, as_of="2026-12-07", days_back=4)
    first_stamp = set(_panel(root)["fetched_at"])

    sec = _outage_sec()
    line = _pull_8k(monkeypatch, root, sec, as_of="2026-12-14", days_back=5)
    assert line.startswith("edgar_8k: +"), line
    assert sec.days_asked("json") == ["20261207", "20261208", "20261209", "20261210",
                                      "20261211"]
    assert ("reach-back (<= 15 business days) asked ['2026-12-09', '2026-12-08', "
            "'2026-12-07']") in line, line
    panel = _panel(root)
    new = panel[~panel["fetched_at"].isin(first_stamp)]
    late = new[new["index_date"] <= "2026-12-09"]
    assert set(late["index_date"]) == {"2026-12-07", "2026-12-08", "2026-12-09"}
    assert late["recovered"].astype(bool).all()
    assert not new[new["index_date"] >= "2026-12-10"]["recovered"].astype(bool).any()
    assert set(new["index_source"]) == {"json"}
    # never back-dated: one stamp for the run, after the filing; old rows untouched
    assert new["fetched_at"].nunique() == 1
    assert (pd.to_datetime(new["fetched_at"]).dt.tz_localize(None).dt.normalize()
            > pd.to_datetime(late["index_date"]).max()).all()
    old = panel[panel["fetched_at"].isin(first_stamp)]
    assert set(old["index_date"]) == {"2026-12-04"} and not old["recovered"].astype(bool).any()
    assert _receipt(root)["reach_back"]["recovered_days"] == ["2026-12-09", "2026-12-08",
                                                              "2026-12-07"]

    line4 = _pull_4(monkeypatch, root, sec, as_of="2026-12-14")
    four = _form4(root)
    late4 = four[four["date_filed"].isin(["20261207", "20261208", "20261209"])]
    assert len(late4) == 36 and late4["recovered"].astype(bool).all(), line4
    on_time = four[four["date_filed"].isin(["20261210", "20261211"])]
    assert len(on_time) == 24 and not on_time["recovered"].astype(bool).any()
    assert set(late4["archive_vintage"]) == {"2026-12-14"}             # the recovering run
    assert "reach-back asked ['2026-12-09', '2026-12-08', '2026-12-07']" in line4, line4
    assert "36 filing(s) recovered" in line4, line4

    # the next morning: the gap is closed, nothing old is asked again or re-stamped
    nxt = _outage_sec()
    _pull_8k(monkeypatch, root, nxt, as_of="2026-12-15", days_back=5)
    _pull_4(monkeypatch, root, nxt, as_of="2026-12-15")
    assert not {"20261207", "20261208", "20261209"} & set(nxt.days_asked("json"))
    assert _form4(root).set_index("file_name").loc[late4["file_name"], "recovered"].all()


def test_an_interior_hole_is_recovered_not_only_the_days_after_the_newest(tmp_path,
                                                                          monkeypatch):
    """The hole: 12-02's JSON timed out twice on the first run (a transient failure — a
    day SEC answered "missing" for while serving 12-03 would be NOT PUBLISHED instead)."""
    held = {d: _redate(JSON_1207, d) for d in ("20261201", "20261203")}
    first = FakeSec(json_days={**held, "20261202": _redate(JSON_1207, "20261202")},
                    fail={"index.20261202.json": [TimeoutError("read"), TimeoutError("read")]})
    _pull_4(monkeypatch, tmp_path, first, as_of="2026-12-04", days_back=4)
    assert set(_form4(tmp_path)["date_filed"]) == {"20261201", "20261203"}
    sec = FakeSec(json_days={**held, "20261202": _redate(JSON_1207, "20261202"),
                             **{d: _redate(JSON_1207, d) for d in _bdays("2026-12-04",
                                                                         "2026-12-11")}})
    line = _pull_4(monkeypatch, tmp_path, sec, as_of="2026-12-14")
    assert "20261202" in sec.days_asked("json"), line
    four = _form4(tmp_path)
    assert four.loc[four["date_filed"] == "20261202", "recovered"].astype(bool).all()


def test_an_empty_archive_does_not_reach_back(tmp_path, monkeypatch):
    sec = _outage_sec()
    _pull_8k(monkeypatch, tmp_path, sec, as_of="2026-12-14", days_back=5)
    _pull_4(monkeypatch, tmp_path, sec, as_of="2026-12-14")
    assert sec.days_asked("json") == ["20261210", "20261211", "20261214"]
    assert not _form4(tmp_path)["recovered"].astype(bool).any()


def test_a_gap_older_than_the_reach_is_given_up_out_loud(tmp_path, monkeypatch):
    every = {d: _redate(JSON_1207, d) for d in _bdays("2026-11-02", "2026-12-11")}
    first = FakeSec(json_days={"20261102": every["20261102"]})
    _pull_8k(monkeypatch, tmp_path, first, as_of="2026-11-03", days_back=2,
             universe=FakeSec(json_days=every).universe)
    _pull_4(monkeypatch, tmp_path, first, as_of="2026-11-03", days_back=2)
    sec = FakeSec(json_days=every)
    line = _pull_8k(monkeypatch, tmp_path, sec, as_of="2026-12-14", days_back=5)
    # 15 business days before 12-14 reach back to 11-20 (Thanksgiving 11-26 is closed)
    assert sec.days_asked("json")[0] == "20261120", sec.days_asked("json")
    assert line.startswith("edgar_8k: PARTIAL (the gap runs past the 15-business-day reach: "
                           "2026-11-19 (and any older day the panel does not hold) is given "
                           "up)"), line
    line4 = _pull_4(monkeypatch, tmp_path, FakeSec(json_days=every), as_of="2026-12-14")
    assert "GAVE UP on 2026-11-19" in line4 and line4.endswith("— LOUD"), line4


def test_a_truncated_run_carries_its_unfinished_days_and_the_next_run_finishes(
        tmp_path, monkeypatch):
    """Without the carry the truncated days are lost: the one company recorded on each day
    makes the panel 'hold' it, and the next window no longer reaches it."""
    root = tmp_path / "r"
    day1 = FakeSec(json_days={"20261204": JSON_1204})
    _pull_8k(monkeypatch, root, day1, as_of="2026-12-07", days_back=5,
             universe=_outage_sec().universe)
    line = _pull_8k(monkeypatch, root, _outage_sec(), as_of="2026-12-14", days_back=5,
                    max_submissions=1)
    assert line.startswith("edgar_8k: PARTIAL") and "TRUNCATED" in line, line
    carried = _receipt(root)["index_unfinished"]
    assert carried == ["2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11"]
    # a run that stops before reading any index keeps the carry as it stood
    assert _pull_8k(monkeypatch, root, _outage_sec(), as_of="2026-12-14",
                    universe=[]).startswith("edgar_8k: FAILED (empty universe")
    assert _receipt(root)["index_unfinished"] == carried
    sec = _outage_sec()
    line = _pull_8k(monkeypatch, root, sec, as_of="2026-12-15", days_back=5)
    assert {"20261207", "20261208", "20261209"} <= set(sec.days_asked("json")), line
    want = {r["acc"] for d in _bdays("2026-12-07", "2026-12-11")
            for r in _rows(sec.json_days[d], "json") if r["form"] == "8-K"}
    assert want <= set(_panel(root)["accession"])
    assert _receipt(root)["index_unfinished"] == []


def test_a_truncated_first_run_still_finishes_its_days(tmp_path, monkeypatch):
    """The panel held nothing before, so every day it holds now is an unfinished one."""
    line = _pull_8k(monkeypatch, tmp_path, _outage_sec(), as_of="2026-12-14", days_back=8,
                    max_submissions=1)
    assert "TRUNCATED" in line, line
    assert _receipt(tmp_path)["index_unfinished"] == [
        "2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11"]
    sec = _outage_sec()
    _pull_8k(monkeypatch, tmp_path, sec, as_of="2026-12-16", days_back=2)
    assert set(_bdays("2026-12-07", "2026-12-11")) <= set(sec.days_asked("json"))
    want = {r["acc"] for d in _bdays("2026-12-07", "2026-12-11")
            for r in _rows(sec.json_days[d], "json") if r["form"] == "8-K"}
    assert want <= set(_panel(tmp_path)["accession"])
    assert _receipt(tmp_path)["index_unfinished"] == []


def test_under_the_budget_the_newest_filing_goes_first(tmp_path, monkeypatch):
    ciks = sorted({r["cik"] for r in _rows(JSON_1207, "json") if r["form"] == "8-K"})
    small, large = ciks[0], ciks[-1]                     # CIK order would pick `small`
    sec = FakeSec(json_days={"20261207": _redate(JSON_1207, "20261207", {small}),
                             "20261211": _redate(JSON_1207, "20261211", {large})})
    line = _pull_8k(monkeypatch, tmp_path, sec, as_of="2026-12-14", days_back=8,
                    max_submissions=1)
    assert "TRUNCATED" in line, line
    assert set(_panel(tmp_path)["cik"]) == {large}
    assert _receipt(tmp_path)["index_unfinished"] == ["2026-12-07"]


def test_a_window_that_served_nothing_is_failed_even_when_the_gap_was_recovered(
        tmp_path, monkeypatch):
    day1 = FakeSec(json_days={"20261204": JSON_1204})
    _pull_8k(monkeypatch, tmp_path, day1, as_of="2026-12-07", days_back=5,
             universe=_outage_sec().universe)
    gap_only = FakeSec(json_days={d: _redate(JSON_1207, d) for d in ("20261207", "20261208")})
    line = _pull_8k(monkeypatch, tmp_path, gap_only, as_of="2026-12-14", days_back=5,
                    universe=_outage_sec().universe)
    assert line.startswith("edgar_8k: FAILED (no usable EDGAR daily index in 5d: missing "
                           "['2026-12-11', '2026-12-10']"), line
    panel = _panel(tmp_path)
    assert panel.loc[panel["index_date"].isin(["2026-12-07", "2026-12-08"]),
                     "recovered"].astype(bool).sum() == 20


def test_an_archive_written_before_t431_appends_and_keeps_its_rows(tmp_path, monkeypatch):
    legacy = ad._form4_frame(ad._form_index_rows(FORM_1204.decode("latin-1"), ad._FORMS_4))
    legacy.to_parquet(tmp_path / ad.EDGAR_FORM4_INDEX, index=False)   # the pre-T-431 columns
    _pull_4(monkeypatch, tmp_path, FakeSec(json_days={"20261207": JSON_1207}),
            as_of="2026-12-08", days_back=2)
    four = _form4(tmp_path)
    assert len(four) == 16 + 12
    old = four[four["date_filed"] == "20261204"]
    assert old["index_source"].isna().all() and old["recovered"].isna().all()
    assert set(four.loc[four["date_filed"] == "20261207", "index_source"]) == {"json"}


# --------------------------------------------------------------------------------------- #
# Review round 2 (2026-12-13)
# --------------------------------------------------------------------------------------- #
class _HttpResp(io.BytesIO):
    """A response as urllib's HTTPS handler returns it; urllib's own error processor turns
    a 403/404 into the HTTPError the archiver sees, carrying this body."""

    def __init__(self, url: str, code: int, body: bytes) -> None:
        super().__init__(body)
        self.url, self.code, self.status, self.msg = url, code, code, "Forbidden"
        self.headers = Message()

    def info(self) -> Message:
        return self.headers

    def geturl(self) -> str:
        return self.url


@pytest.mark.parametrize("code, body, said, kind", [
    (403, S3_ACCESS_DENIED, "HTTP 403 missing", "missing"),
    (404, b"<html>Not Found</html>", "HTTP 404 missing", "missing"),
    (403, UNDECLARED_PAGE, "HTTP 403 REFUSED (Undeclared Automated Tool)", "refused"),
    (403, AKAMAI_PAGE, "HTTP 403 REFUSED (Access Denied)", "refused"),
    (403, b"", "HTTP 403 REFUSED (an empty body)", "refused"),
    (403, b"<html>no</html>", "HTTP 403 REFUSED (an unrecognised body)", "refused"),
], ids=["s3_access_denied", "404", "undeclared_tool", "akamai", "empty", "unrecognised"])
def test_1_a_real_403_says_whether_sec_lacks_the_file_or_refused_the_client(
        monkeypatch, code, body, said, kind):
    """Through the REAL transport (_get -> core/sec_http.fetch -> urllib) with only the
    HTTPS handler's socket step faked: urllib raises the HTTPError itself."""
    asked: list[str] = []

    def https_open(self, req):  # noqa: ANN001
        asked.append(req.full_url)
        return _HttpResp(req.full_url, code, body)
    monkeypatch.setattr(urllib.request.HTTPSHandler, "https_open", https_open)
    day = ad._read_daily_index(pd.Timestamp("2026-12-24"), ad._FORMS_8K, timeout=5)
    assert day.answers == [f"json {said}", f"form {said}"], asked
    assert day.kinds == [kind, kind] and day.all_missing is (kind == "missing")
    assert len(asked) == 2                                    # a 403/404: asked once each
    assert "@" not in json.dumps([day.answers, day.details])  # nothing the page echoes


def test_1_a_refused_day_is_said_and_never_counts_as_not_published(tmp_path, monkeypatch):
    sec = FakeSec(json_days={d: _redate(JSON_1207, d) for d in ("20261208", "20261210")},
                  fail={"index.20261209.json": [_refused()]})
    line = _pull_8k(monkeypatch, tmp_path, sec, as_of="2026-12-11", days_back=4)
    said = ["json HTTP 403 REFUSED (Undeclared Automated Tool)", "form HTTP 403 missing"]
    assert "2026-12-09: " + ", ".join(said) in line, line
    rec = _receipt(tmp_path)
    assert rec["index_answers"]["2026-12-09"] == said
    # a later day (12-10) was served, but SEC refused one source: missing, never closed
    assert rec["index_missing"] == ["2026-12-09"] and rec["index_not_published"] == []
    assert line.startswith("edgar_8k: PARTIAL (recent index missing or blank: "
                           "['2026-12-09'])") and "not published" not in line, line
    assert "@" not in line and "@" not in json.dumps(rec)


class _Drip:
    """An HTTP error body that arrives ``chunk`` bytes per read, each read taking ``step``
    seconds on a fake clock. Counts the reads and the bytes it handed out."""

    def __init__(self, body: bytes, chunk: int, clock: dict, step: float = 0.0) -> None:
        self.body, self.chunk, self.clock, self.step = body, chunk, clock, step
        self.served = self.reads = 0
        self.closed = False

    def read1(self, n: int = -1) -> bytes:
        self.reads += 1
        self.clock["t"] += self.step
        out = self.body[self.served:self.served + min(self.chunk, n if n >= 0 else self.chunk)]
        self.served += len(out)
        return out

    def read(self, n: int = -1) -> bytes:
        return self.read1(n)

    def close(self) -> None:
        self.closed = True


def _drip_error(monkeypatch: pytest.MonkeyPatch, body: bytes, chunk: int,
                step: float) -> tuple[urllib.error.HTTPError, _Drip]:
    clock = {"t": 0.0}
    monkeypatch.setattr(ad, "time", SimpleNamespace(monotonic=lambda: clock["t"],
                                                    sleep=lambda s: None))
    drip = _Drip(body, chunk, clock, step)
    return urllib.error.HTTPError("u", 403, "Forbidden", Message(), drip), drip  # type: ignore[arg-type]


def test_1_an_error_body_is_read_to_4_kb_and_never_past_it(monkeypatch):
    """A 403 page longer than 4 KB is read to its 4,096th byte and no further, and a refusal
    phrase past that byte is not seen: the label says what was read, never more."""
    page = b"<html>" + b"x" * 5000 + b"Undeclared Automated Tool</html>"
    err, drip = _drip_error(monkeypatch, page, chunk=1000, step=0.0)
    body = ad._error_body(err)
    assert body == page[:4096] and drip.served == 4096 and drip.closed
    assert ad._http_answer(403, body) == ("refused", "HTTP 403 REFUSED (an unrecognised body)")
    err, drip = _drip_error(monkeypatch, page[:4000] + b"Undeclared Automated Tool", 1000, 0.0)
    assert ad._http_answer(403, ad._error_body(err))[1] == \
        "HTTP 403 REFUSED (Undeclared Automated Tool)"


def test_1_an_error_body_is_abandoned_after_2_seconds(monkeypatch):
    """A server trickling its error body cannot hold the run: reading stops when 2 s have
    passed (a fake clock; 100 bytes every 0.5 s), whatever has arrived by then is classified,
    and the connection is closed."""
    page = b"x" * 3000 + S3_ACCESS_DENIED
    err, drip = _drip_error(monkeypatch, page, chunk=100, step=0.5)
    body = ad._error_body(err)
    assert drip.reads == 4 and body == page[:400] and drip.closed      # t = 0, .5, 1, 1.5
    # what the deadline cut off is not read: the missing-object mark never arrived
    assert ad._http_answer(403, body)[0] == "refused"


def test_2_a_body_mostly_dated_another_day_is_unusable_for_the_day_asked(monkeypatch):
    """Another day's file (a stale copy, a misplaced one) is never read as the day asked —
    whichever source it is. The real 12-07 JSON's own off-date rows are a minority."""
    n_json = len(json.loads(JSON_1207))
    n_form = len(_rows(FORM_1204, "form"))
    sec = FakeSec(json_days={"20261208": JSON_1207, "20261207": JSON_1207},
                  form_days={"20261209": FORM_1204})
    monkeypatch.setattr(ad, "_get", sec.get)
    day = ad._read_daily_index(pd.Timestamp("2026-12-08"), ad._FORMS_8K, timeout=5)
    assert day.rows is None and day.answers == [
        f"json unusable (only 0 of {n_json} rows dated 2026-12-08)", "form HTTP 403 missing"]
    day = ad._read_daily_index(pd.Timestamp("2026-12-09"), ad._FORMS_4, timeout=5)
    assert day.rows is None and day.answers == [
        "json HTTP 403 missing", f"form unusable (only 0 of {n_form} rows dated 2026-12-09)"]
    off = sum(r["dateFiled"] != "20261207" for r in json.loads(JSON_1207))
    assert 0 < off < n_json / 2                                # the real file's own mix
    day = ad._read_daily_index(pd.Timestamp("2026-12-07"), ad._FORMS_8K, timeout=5)
    assert day.answers == ["json ok"] and day.source == "json"


@pytest.mark.parametrize("on_day, usable", [(20, True), (19, False)])
def test_2_the_on_day_share_is_half_of_all_rows(monkeypatch, on_day, usable):
    objs = json.loads(_redate(JSON_1207, "20261208"))
    assert len(objs) == 39                                     # half is 19.5
    body = json.dumps([{**o, "dateFiled": "20261208" if i < on_day else "20261207"}
                       for i, o in enumerate(objs)]).encode()
    monkeypatch.setattr(ad, "_get", FakeSec(json_days={"20261208": body}).get)
    day = ad._read_daily_index(pd.Timestamp("2026-12-08"), ad._FORMS_4, timeout=5)
    assert (f"json unusable (only {on_day} of 39 rows dated 2026-12-08)" in day.answers) \
        is not usable, day.answers


@pytest.mark.parametrize("today, days_back, want", [
    ("2026-12-29", 5, ["2026-12-29", "2026-12-28"]),                  # Christmas is out
    ("2026-11-27", 5, ["2026-11-27", "2026-11-25", "2026-11-24", "2026-11-23"]),  # Thanksgiving
    ("2026-12-14", 5, ["2026-12-14", "2026-12-11", "2026-12-10"]),    # today stays in
    ("2026-12-14", 1, ["2026-12-14"]),
    ("2026-12-13", 1, []),                                           # a Sunday
])
def test_1_the_form4_window_is_on_the_edgar_business_day_calendar(today, days_back, want):
    """The ``days_back`` calendar days ending today, today included (the Form 4 window's
    span before T-431), less weekends AND federal holidays: the calendar of the 8-K window
    and the reach-back. A holiday in the window used to be asked and recorded."""
    got = ad._edgar_business_days_through(pd.Timestamp(today), days_back)
    assert [str(d.date()) for d in got] == want


def _closure_sec(until: str, published_1224: bool = False,
                 bodies: Optional[dict[str, bytes]] = None) -> FakeSec:
    """SEC around Christmas 2026 with Christmas Eve NOT (yet) published: the JSON of every
    EDGAR business day from 12-21 to ``until`` but 12-24 (a 403 'missing' for both files),
    unless ``published_1224`` — SEC posting it late, as it posted index.20261204.json on
    12-10, after 12-07, 12-08 and 12-09. ``bodies`` replaces a published day's JSON."""
    days = {d: _redate(JSON_1207, d) for d in _bdays("2026-12-21", until)
            if published_1224 or d != "20261224"}
    return FakeSec(json_days={**days, **{d: b for d, b in (bodies or {}).items() if d in days}})


def _some_rows_dated(raw: bytes, day: str, n: int = 2) -> bytes:
    """``raw`` with its first ``n`` 8-K and ``n`` Form 4 rows dated ``day``: filings made
    that day and disseminated in this later day's index (a minority: the body stays usable)."""
    left = {"8-K": n, "4": n}
    out = []
    for r in json.loads(raw):
        if left.get(r["formType"], 0) > 0:
            left[r["formType"]] -= 1
            r = {**r, "dateFiled": day}
        out.append(r)
    assert not any(left.values())
    return json.dumps(out).encode()


def _asked(sec: FakeSec, ymd: str) -> bool:
    return any("/daily-index/" in u and ymd in u for u in sec.asked)


def _form4_receipt(root: Path) -> dict:
    return json.loads((root / ad.EDGAR_FORM4_RECEIPT).read_text())


@pytest.mark.parametrize("wide", [False, True], ids=["reached_back_for", "in_the_window"])
def test_3a_a_day_published_late_is_archived_recovered_and_the_closure_clears(
        tmp_path, monkeypatch, wide):
    """On 12-30 the recorded day is either reached back for or, with a 7-day window, inside
    the normal window: recovered=True either way (it was recorded, so it is late)."""
    uni = _closure_sec("2026-12-30").universe
    _pull_8k(monkeypatch, tmp_path, _closure_sec("2026-12-23"), as_of="2026-12-24",
             universe=uni)
    _pull_4(monkeypatch, tmp_path, _closure_sec("2026-12-23"), as_of="2026-12-24")
    # 12-29: 12-28 is served and 12-24 is missing at every source — recorded, not PARTIAL
    line = _pull_8k(monkeypatch, tmp_path, _closure_sec("2026-12-28"), as_of="2026-12-29",
                    universe=uni)
    sec4 = _closure_sec("2026-12-28")
    line4 = _pull_4(monkeypatch, tmp_path, sec4, as_of="2026-12-29")
    assert line.startswith("edgar_8k: +"), line
    assert f"{ad.EDGAR_NOT_PUBLISHED}: ['2026-12-24']" in line, line
    rec = _receipt(tmp_path)
    assert rec["index_not_published"] == ["2026-12-24"] and rec["index_missing"] == []
    assert rec["reach_back"]["still_missing"] == [] and rec["ok"] is True
    # Christmas Eve (reached back for). Christmas is inside the Form 4 window's five calendar
    # days but is no EDGAR business day: never asked, never recorded.
    assert f"{ad.EDGAR_NOT_PUBLISHED}: ['2026-12-24']" in line4, line4
    assert not _asked(sec4, "20261225") and "2026-12-25" not in line4, line4
    assert not line4.endswith("LOUD"), line4
    # 12-30: SEC has posted 12-24 late. Asked again, archived recovered, the record clears.
    sec = _closure_sec("2026-12-29", published_1224=True)
    line = _pull_8k(monkeypatch, tmp_path, sec, as_of="2026-12-30", universe=uni,
                    **({"days_back": 7} if wide else {}))
    assert _asked(sec, "20261224") and "2026-12-24: published late, served json" in line, line
    assert line.startswith("edgar_8k: +"), line
    panel = _panel(tmp_path)
    late = panel[panel["index_date"] == "2026-12-24"]
    assert len(late) == 10 and late["recovered"].astype(bool).all()
    rec = _receipt(tmp_path)
    assert rec["index_not_published"] == []
    assert ("2026-12-24" in rec["reach_back"]["asked"]) is not wide   # which path asked it
    sec4 = _closure_sec("2026-12-29", published_1224=True)
    line4 = _pull_4(monkeypatch, tmp_path, sec4, as_of="2026-12-30", days_back=7 if wide else 5)
    assert "2026-12-24: published late, served json" in line4, line4
    assert ("2026-12-24" in _form4_receipt(tmp_path)["reach_back"]["asked"]) is not wide
    four = _form4(tmp_path)
    late4 = four[four["date_filed"] == "20261224"]
    assert len(late4) == 12 and late4["recovered"].astype(bool).all()
    # the record clears whole: Christmas was never in it, and is not asked (a 7-day window
    # on 12-30 covers it)
    assert _form4_receipt(tmp_path)["index_not_published"] == []
    assert not _asked(sec4, "20261225") and "2026-12-25" not in line4, line4


@pytest.mark.parametrize("case", ["fresh_archive", "held_by_a_later_index"])
def test_3c_a_recorded_day_is_asked_again_even_when_the_archive_reads_it_as_held(
        tmp_path, monkeypatch, case):
    """The reach-back asks the days after the archive's OLDEST held day that it does not
    hold; a recorded day is asked WHATEVER the archive holds. Two ways a recorded day falls
    outside that rule: the archive began on the run that recorded it (its oldest held day is
    newer), or rows FILED that day reached the archive from a later day's index (it reads as
    held). Either way SEC's late copy must still be asked and archived "published late"."""
    bodies = ({"20261228": _some_rows_dated(_redate(JSON_1207, "20261228"), "20261224")}
              if case == "held_by_a_later_index" else {})
    uni = _closure_sec("2026-12-30").universe
    if case == "held_by_a_later_index":                  # the archives hold 12-23 already
        _pull_8k(monkeypatch, tmp_path, _closure_sec("2026-12-23"), as_of="2026-12-24",
                 universe=uni)
        _pull_4(monkeypatch, tmp_path, _closure_sec("2026-12-23"), as_of="2026-12-24")
    # 12-29: windows of six calendar days cover 12-24 (missing) and 12-28 (served): recorded
    _pull_8k(monkeypatch, tmp_path, _closure_sec("2026-12-28", bodies=bodies),
             as_of="2026-12-29", universe=uni, days_back=6)
    _pull_4(monkeypatch, tmp_path, _closure_sec("2026-12-28", bodies=bodies),
            as_of="2026-12-29", days_back=6)
    assert _receipt(tmp_path)["index_not_published"] == ["2026-12-24"]
    assert _form4_receipt(tmp_path)["index_not_published"] == ["2026-12-24"]
    panel, four = _panel(tmp_path), _form4(tmp_path)
    if case == "fresh_archive":                          # 12-24 is older than both archives
        assert panel["index_date"].min() == "2026-12-28" and four["date_filed"].min() == "20261228"
    else:                                                # 12-24 reads as held in both
        assert (panel["index_date"] == "2026-12-24").sum() == 2
        assert (four["date_filed"] == "20261224").sum() == 2
    # 12-30, the default windows (12-24 outside both): only the record can ask it
    sec = _closure_sec("2026-12-29", published_1224=True, bodies=bodies)
    sec4 = _closure_sec("2026-12-29", published_1224=True, bodies=bodies)
    line = _pull_8k(monkeypatch, tmp_path, sec, as_of="2026-12-30", universe=uni)
    line4 = _pull_4(monkeypatch, tmp_path, sec4, as_of="2026-12-30")
    for s, got in ((sec, line), (sec4, line4)):
        assert _asked(s, "20261224") and "2026-12-24: published late, served json" in got, got
    assert _receipt(tmp_path)["index_not_published"] == []
    assert _form4_receipt(tmp_path)["index_not_published"] == []
    panel, four = _panel(tmp_path), _form4(tmp_path)
    late = panel[panel["accession"].str.contains("-12-24", regex=False)]
    late4 = four[four["file_name"].str.contains("-12-24", regex=False)]
    assert len(late) == 10 and late["recovered"].astype(bool).all(), line
    assert len(late4) == 12 and late4["recovered"].astype(bool).all(), line4


@pytest.mark.parametrize("stop", ["empty_universe", "raised"])
def test_3d_an_early_exit_receipt_keeps_the_not_published_record(tmp_path, monkeypatch, stop):
    """A run that stops before reading any index writes a receipt too; the record it found
    must survive it, or the next run forgets that the day was recorded and cannot say it
    was published late."""
    uni = _closure_sec("2026-12-31").universe
    _pull_8k(monkeypatch, tmp_path, _closure_sec("2026-12-23"), as_of="2026-12-24",
             universe=uni)
    _pull_8k(monkeypatch, tmp_path, _closure_sec("2026-12-28"), as_of="2026-12-29",
             universe=uni)
    assert _receipt(tmp_path)["index_not_published"] == ["2026-12-24"]
    with monkeypatch.context() as m:
        if stop == "raised":
            m.setattr(ad, "_edgar_cik_map", lambda *a: (_ for _ in ()).throw(RuntimeError("x")))
        line = _pull_8k(m, tmp_path, _closure_sec("2026-12-29"), as_of="2026-12-30",
                        universe=[] if stop == "empty_universe" else uni)
    assert line.startswith("edgar_8k: FAILED ("), line
    rec = _receipt(tmp_path)
    assert rec["ok"] is False and rec["index_not_published"] == ["2026-12-24"], rec
    sec = _closure_sec("2026-12-30", published_1224=True)
    line = _pull_8k(monkeypatch, tmp_path, sec, as_of="2026-12-31", universe=uni)
    assert _asked(sec, "20261224") and "2026-12-24: published late, served json" in line, line
    assert _receipt(tmp_path)["index_not_published"] == []


def test_3b_a_day_never_published_is_asked_through_the_reach_and_reported_once(
        tmp_path, monkeypatch):
    runs = ["2026-12-24", "2026-12-28", "2026-12-29", "2026-12-30", "2027-01-19",
            "2027-01-20", "2027-01-21"]
    uni = _closure_sec("2027-01-20").universe
    lines, lines4, asked = {}, {}, {}
    for day in runs:
        prev = (pd.Timestamp(day) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
        sec, sec4 = _closure_sec(prev), _closure_sec(prev)
        lines[day] = _pull_8k(monkeypatch, tmp_path, sec, as_of=day, universe=uni)
        lines4[day] = _pull_4(monkeypatch, tmp_path, sec4, as_of=day)
        asked[day] = (_asked(sec, "20261224"), _asked(sec4, "20261224"))
        # Christmas is no EDGAR business day: no run asks it, whatever its window
        assert not _asked(sec, "20261225") and not _asked(sec4, "20261225"), day
    # 12-28: the 8-K window is 12-24 alone and no later day is served — FAILED, as before
    assert lines["2026-12-28"].startswith("edgar_8k: FAILED (no usable EDGAR daily index") \
        and "not published" not in lines["2026-12-28"], lines["2026-12-28"]
    # asked again on every run while inside the reach (12-24 is the oldest day of 01-19's
    # reach), not once it has left it (it is the day just past 01-20's)
    assert [asked[d] for d in runs[2:]] == [(True, True)] * 3 + [(False, False)] * 2
    assert ("still not published by SEC, asked again while inside the 15-business-day "
            "reach: ['2026-12-24']") in lines["2026-12-30"], lines["2026-12-30"]
    once = "not published by SEC within the 15-business-day reach"
    for got in (lines, lines4):
        assert [d for d in runs if once in got[d]] == ["2027-01-20"], got["2027-01-20"]
        for d in runs[2:]:
            assert not got[d].startswith(("edgar_8k: PARTIAL", "edgar_8k: FAILED")), got[d]
            assert "given up" not in got[d] and "GAVE UP" not in got[d], got[d]
            assert not got[d].endswith("LOUD"), got[d]
    assert f"{once}: ['2026-12-24']" in lines["2027-01-20"]
    assert f"{once}: ['2026-12-24']" in lines4["2027-01-20"]
    assert not any("2026-12-25" in x for x in lines4.values()), lines4
    assert _receipt(tmp_path)["index_not_published"] == []
    assert _form4_receipt(tmp_path)["index_not_published"] == []


def test_4_the_form4_pull_stops_at_its_wall_clock_cap(tmp_path, monkeypatch):
    """The only bound on a reach of 15 business days plus the window."""
    every = {d: _redate(JSON_1207, d) for d in _bdays("2026-11-02", "2026-12-11")}
    _pull_4(monkeypatch, tmp_path, FakeSec(json_days={"20261102": every["20261102"]}),
            as_of="2026-11-03", days_back=2)
    sec = FakeSec(json_days=every)
    clock = {"t": 0.0}

    def get(url: str, timeout: float = 90) -> bytes:
        clock["t"] += 50.0                               # each request: 50 s of the 240 s
        return sec.get(url, timeout)
    monkeypatch.setattr(ad, "time", SimpleNamespace(monotonic=lambda: clock["t"],
                                                    sleep=lambda s: None))
    monkeypatch.setattr(ad, "_get", get)
    with _out_dir_under_root(ad, tmp_path):
        line4 = ad.pull_form4_index(as_of="2026-12-14")
    asked = sum("/daily-index/" in u for u in sec.asked)
    # 12-14 (two 403s), 12-11, 12-10, 12-09: the clock reads 250 s before the next day. The
    # plan was 16 days (the window's 3 and 13 reached back for, 11-20 .. 12-09).
    assert asked == 5, (asked, line4)
    assert line4.count("not asked (time budget spent)") == 12, line4
    assert set(_form4(tmp_path)["date_filed"]) == {"20261102", "20261211", "20261210",
                                                   "20261209"}


def test_5_a_carried_day_older_than_the_reach_leaves_the_carry_and_is_given_up(
        tmp_path, monkeypatch):
    _pull_8k(monkeypatch, tmp_path, FakeSec(json_days={"20261204": JSON_1204}),
             as_of="2026-12-07", universe=_outage_sec().universe)
    rec = _receipt(tmp_path)
    # 11-19 is the day just past the reach of a 12-14 run; 11-02 is far past it
    rec["index_unfinished"] = ["2026-11-02", "2026-11-19", "2026-12-08"]
    (tmp_path / ad.EDGAR_8K_RECEIPT).write_text(json.dumps(rec))
    sec = _outage_sec()
    line = _pull_8k(monkeypatch, tmp_path, sec, as_of="2026-12-14")
    assert _receipt(tmp_path)["index_unfinished"] == [], line
    assert "asked again next run" not in line, line
    assert "2026-11-19 (and any older day the panel does not hold) is given up" in line, line
    assert "given up, never asked again: ['2026-11-02']" in line, line
    assert not {"20261102", "20261119"} & set(sec.days_asked("json"))


def test_6_a_form4_window_that_gave_no_row_is_loud(tmp_path, monkeypatch):
    _pull_4(monkeypatch, tmp_path, FakeSec(json_days={"20261204": JSON_1204}),
            as_of="2026-12-07")
    gap_only = FakeSec(json_days={d: _redate(JSON_1207, d) for d in _bdays("2026-12-07",
                                                                         "2026-12-09")})
    line4 = _pull_4(monkeypatch, tmp_path, gap_only, as_of="2026-12-14")
    assert line4.startswith("form4: archived 36 filings"), line4
    assert ("the 5d window gave no row (missing ['2026-12-14', '2026-12-11', '2026-12-10'])"
            in line4) and line4.endswith("— LOUD") and "GAVE UP" not in line4, line4


def test_6_an_unreadable_receipt_is_said_in_the_line(tmp_path, monkeypatch):
    sec = FakeSec(json_days={"20261207": JSON_1207})
    tmp_path.mkdir(exist_ok=True)
    (tmp_path / ad.EDGAR_8K_RECEIPT).write_text("{not json")
    (tmp_path / ad.EDGAR_FORM4_RECEIPT).write_text("{not json")
    line = _pull_8k(monkeypatch, tmp_path, sec, as_of="2026-12-08", days_back=2)
    assert "the last receipt is unreadable (JSONDecodeError)" in line, line
    line4 = _pull_4(monkeypatch, tmp_path, sec, as_of="2026-12-08", days_back=2)
    assert "the last receipt is unreadable (JSONDecodeError)" in line4, line4
    # and the next run reads the receipt this one wrote
    assert "unreadable" not in _pull_8k(monkeypatch, tmp_path, sec, as_of="2026-12-08",
                                        days_back=2)


@pytest.mark.parametrize("day, quarter", [("2026-12-07", 4), ("2026-10-01", 4),
                                          ("2026-09-30", 3), ("2027-01-04", 1)])
def test_the_index_urls(day, quarter):
    d = pd.Timestamp(day)
    ymd = d.strftime("%Y%m%d")
    base = f"https://www.sec.gov/Archives/edgar/daily-index/{d.year}/QTR{quarter}/"
    assert ad._daily_index_url(d, "json") == f"{base}index.{ymd}.json"
    assert ad._daily_index_url(d, "form") == f"{base}form.{ymd}.idx"
    assert ad.EDGAR_INDEX_SOURCES == ("json", "form")
