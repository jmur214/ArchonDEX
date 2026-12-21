"""T-419 round 3 (N-4) — a FRED body is archived only if it is the series asked for, whole.

Round 1's guard on a fredgraph.csv body checked two columns, one numeric value and dates
that parse. It did not read the header, so a body whose header names ANOTHER series, or a
two-column notice page, was relabelled to (observation_date, value) and archived under the
id that was requested; and a body cut mid-line had its last row archived with part of its
value ("9." reads as 9.0) or silently dropped.

Now the header must be exactly ``observation_date,<series id>`` for the id requested, the
body must end with a newline, every row's date must be a real YYYY-MM-DD date and every
value a finite number or blank. Anything else FAILS the pull and nothing is written. All
seven real bodies (three rate series and two OAS series live, two OAS Wayback captures)
were read on 2026-11-30 and have exactly this shape.

`_get` is stubbed: nothing here touches the network.
"""
from __future__ import annotations

import gzip

import pandas as pd
import pytest

import scripts.archive_altdata_t136 as m

RATE = tuple(m.FRED_RATE_SERIES)
HY, BBB = m.OAS_SERIES
GOOD_ROWS = [("2026-11-24", "3.50"), ("2026-11-25", "3.50")]
NEWER_ROWS = GOOD_ROWS + [("2026-11-27", "9.99")]


def _csv(sid: str, rows: list[tuple[str, str]]) -> bytes:
    return (f"observation_date,{sid}\n" + "".join(f"{d},{v}\n" for d, v in rows)).encode()


def _sid(url: str) -> str:
    return url.rsplit("id=", 1)[-1]


@pytest.fixture
def out(monkeypatch: pytest.MonkeyPatch, tmp_path):
    monkeypatch.setattr(m, "OUT_DIR", tmp_path)
    monkeypatch.setattr(m.time, "sleep", lambda s: None)
    monkeypatch.delenv(m.FRED_API_KEY_ENV, raising=False)    # the CSV route (T-452)
    return tmp_path


def _serve(monkeypatch: pytest.MonkeyPatch, body_for) -> None:
    monkeypatch.setattr(m, "_get", lambda url, timeout=90: body_for(_sid(url)))


def _seeded_rate_path(monkeypatch, out) -> bytes:
    """A good pull on disk first, so "nothing written" is a byte comparison."""
    _serve(monkeypatch, lambda sid: _csv(sid, GOOD_ROWS))
    assert m.pull_fred_rate_path().startswith("fred_rate_path: archived 6 rows")
    return (out / "fred_rate_path.parquet").read_bytes()


# ── the frame itself ───────────────────────────────────────────────────────────────────
def test_a_whole_body_of_the_series_asked_for_is_read():
    df = m._fred_series_frame("EFFR", _csv("EFFR", NEWER_ROWS + [("2026-11-26", ""),
                                                                ("2026-11-28", ".")]))
    assert list(df.columns) == ["series", "observation_date", "value"]
    assert df["series"].unique().tolist() == ["EFFR"]
    assert df["observation_date"].tolist() == ["2026-11-24", "2026-11-25", "2026-11-27"]
    assert df["value"].tolist() == [3.5, 3.5, 9.99] and str(df["value"].dtype) == "float64"


def test_a_byte_order_mark_and_windows_line_ends_are_still_the_series():
    body = b"\xef\xbb\xbf" + _csv("EFFR", NEWER_ROWS).replace(b"\n", b"\r\n")
    assert m._fred_series_frame("EFFR", body)["value"].tolist() == [3.5, 3.5, 9.99]


@pytest.mark.parametrize("body,says", [
    (_csv("DFEDTARL", NEWER_ROWS), "header is 'observation_date,DFEDTARL'"),      # another series
    (b"notice,code\n1970-01-01,403\n", "header is 'notice,code'"),               # a notice page
    (b"DATE,EFFR\n2026-11-27,3.88\n", "header is 'DATE,EFFR'"),                  # FRED's old header
    (b"observation_date,effr\n2026-11-27,3.88\n", "header is 'observation_date,effr'"),
    (b"observation_date,EFFR,x\n2026-11-27,3.88,1\n", "header is 'observation_date,EFFR,x'"),
    (b" observation_date,EFFR\n2026-11-27,3.88\n", "header is ' observation_date,EFFR'"),
    (b"<!DOCTYPE html><html><head><title>Access Denied</title></head></html>\n", "header is"),
    (b'{"error_code":429,"error_message":"Too Many Requests"}\n', "header is"),
    (b"", "header is ''"),
    (_csv("EFFR", NEWER_ROWS)[:-9], "does not end with a newline"),              # cut mid-date
    (_csv("EFFR", NEWER_ROWS)[:-5], "does not end with a newline"),              # cut after the comma
    (_csv("EFFR", NEWER_ROWS)[:-3], "does not end with a newline"),              # cut mid-value: "9."
    (_csv("EFFR", NEWER_ROWS)[:-1], "does not end with a newline"),              # only the newline lost
    (_csv("EFFR", [("2026-11-2", "3.88")]), "not a YYYY-MM-DD date"),
    (_csv("EFFR", [("2026-11-31", "3.88")]), "not a YYYY-MM-DD date"),           # no such day
    (_csv("EFFR", [("11/27/2026", "3.88")]), "not a YYYY-MM-DD date"),
    (_csv("EFFR", [("2026-11-27", "3.88"), ("", "")]), "not a YYYY-MM-DD date"),  # even with a blank value
    (_csv("EFFR", [("2026-11-27", "abc")]), "not a finite number"),
    (_csv("EFFR", [("2026-11-27", "3.8.8")]), "not a finite number"),
    (_csv("EFFR", [("2026-11-27", "inf")]), "not a finite number"),
    (_csv("EFFR", [("2026-11-27", "nan")]), "not a finite number"),
    (_csv("EFFR", [("2026-11-27", ""), ("2026-11-28", ".")]), "no numeric observation"),
    (_csv("EFFR", []), "no numeric observation"),                                # a bare header
    (b"observation_date,EFFR\n2026-11-27,3.88,7\n", "not one date and one value"),
    (b"observation_date,EFFR\n2026-11-27\n", "not one date and one value"),
    (b"observation_date,EFFR\n2026-11-26,3.88\n\n2026-11-27,3.88\n", "not one date and one value"),
    (gzip.compress(_csv("EFFR", NEWER_ROWS)), "codec"),                          # not text
], ids=["another_series", "notice_page", "old_header", "lower_case_id", "third_header_column",
        "leading_space", "html", "json_error", "empty", "cut_mid_date", "cut_after_comma",
        "cut_mid_value", "cut_at_newline", "one_digit_day", "no_such_day", "us_date",
        "blank_date", "word_value", "two_dots", "inf", "nan", "all_blank", "bare_header",
        "third_value_column", "no_value_column", "blank_line", "gzip"])
def test_any_other_body_raises_and_says_why(body, says):
    with pytest.raises(Exception) as exc:                    # noqa: PT011 — the text is checked
        m._fred_series_frame("EFFR", body)
    assert says in str(exc.value), str(exc.value)


def test_the_value_cut_mid_number_would_have_been_archived():
    """Why the newline matters: the cut row parses. "9." is 9.0, not 9.99."""
    cut = _csv("EFFR", NEWER_ROWS)[:-3]
    assert cut.endswith(b"2026-11-27,9.")
    assert float("9.") == 9.0
    with pytest.raises(ValueError, match="cut short"):
        m._fred_series_frame("EFFR", cut)


# ── the rate-path pull: all or nothing ─────────────────────────────────────────────────
@pytest.mark.parametrize("bad", [
    lambda sid: _csv("EFFR", NEWER_ROWS),                         # every id answered with EFFR
    lambda sid: b"notice,code\n1970-01-01,403\n",
    lambda sid: _csv(sid, NEWER_ROWS)[:-3] if sid == "EFFR" else _csv(sid, NEWER_ROWS),
    lambda sid: _csv(sid, NEWER_ROWS)[:-9] if sid == "EFFR" else _csv(sid, NEWER_ROWS),
    lambda sid: _csv(sid, NEWER_ROWS)[:-5] if sid == "DFEDTARU" else _csv(sid, NEWER_ROWS),
    lambda sid: _csv("DFEDTARL", NEWER_ROWS) if sid == "DFEDTARU" else _csv(sid, NEWER_ROWS),
], ids=["wrong_series_for_all", "notice_page", "cut_mid_value", "cut_mid_date",
        "cut_after_comma", "two_ids_swapped"])
def test_a_bad_body_fails_the_rate_path_pull_and_nothing_is_written(monkeypatch, out, bad):
    before = _seeded_rate_path(monkeypatch, out)
    _serve(monkeypatch, bad)
    line = m.pull_fred_rate_path()
    assert line.startswith("fred_rate_path: FAILED ("), line
    assert (out / "fred_rate_path.parquet").read_bytes() == before        # byte for byte


def test_a_bad_body_with_no_archive_writes_no_file(monkeypatch, out):
    _serve(monkeypatch, lambda sid: _csv("EFFR", NEWER_ROWS))
    assert m.pull_fred_rate_path().startswith("fred_rate_path: FAILED (")
    assert not (out / "fred_rate_path.parquet").exists()


def test_the_wrong_series_would_have_been_archived_under_the_id_asked_for(monkeypatch, out):
    """What the header check prevents, shown on the frame the old guard built: EFFR's
    values filed as the target range's lower bound."""
    line = None
    _serve(monkeypatch, lambda sid: _csv("EFFR", [("2026-11-27", "1.23")]))
    line = m.pull_fred_rate_path()
    assert "header is 'observation_date,EFFR', not 'observation_date,DFEDTARL'" in line


def test_a_good_pull_after_a_bad_one_archives_normally(monkeypatch, out):
    _seeded_rate_path(monkeypatch, out)
    _serve(monkeypatch, lambda sid: b"notice,code\n1970-01-01,403\n")
    assert "FAILED" in m.pull_fred_rate_path()
    _serve(monkeypatch, lambda sid: _csv(sid, NEWER_ROWS))
    line = m.pull_fred_rate_path()
    assert line.startswith("fred_rate_path: archived 9 rows"), line
    df = pd.read_parquet(out / "fred_rate_path.parquet")
    assert len(df) == 9 and set(df["series"]) == set(RATE)
    assert df[df["observation_date"] == "2026-11-27"]["value"].tolist() == [9.99] * 3


# ── the credit-spread pull uses the same guard, for both of its sources ────────────────
DEEP = [("1996-12-31", "3.13"), ("2020-03-23", "10.87"), ("2025-11-03", "3.01")]
LIVE = [("2025-11-03", "3.02"), ("2026-11-25", "2.95"), ("2026-11-27", "2.97")]


def test_a_live_body_of_another_series_is_not_archived_as_this_one(monkeypatch, out):
    def body(url: str) -> bytes:
        sid = _sid(url)
        return _csv(sid, DEEP) if "web.archive.org" in url else _csv(HY, LIVE)   # HY for both ids
    monkeypatch.setattr(m, "_get", lambda url, timeout=90: body(url))
    line = m.pull_credit_spread_oas()
    assert line.startswith("credit_oas: FAILED — "), line
    assert f"{BBB}: FAILED — the live FRED tail was not fetched" in line
    assert f"header is 'observation_date,{HY}'" in line
    df = pd.read_parquet(out / "credit_spread_oas.parquet")
    assert sorted(df[df["series"] == BBB]["observation_date"]) == [d for d, _ in DEEP]


def test_a_cut_live_body_is_not_archived(monkeypatch, out):
    def body(url: str) -> bytes:
        sid = _sid(url)
        return _csv(sid, DEEP) if "web.archive.org" in url else _csv(sid, LIVE)[:-3]
    monkeypatch.setattr(m, "_get", lambda url, timeout=90: body(url))
    line = m.pull_credit_spread_oas()
    assert line.startswith("credit_oas: FAILED — ") and "cut short" in line
    df = pd.read_parquet(out / "credit_spread_oas.parquet")
    assert "2026-11-27" not in set(df["observation_date"])
