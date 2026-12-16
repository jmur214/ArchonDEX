# scripts/archive_short_interest.py
"""FINRA's twice-monthly short-interest files, asked for by SETTLEMENT DATE (T-432).

WHY. The short-interest archive missed 2026-08-14 and 2026-11-13, the two settlement dates
since it began whose mid-month 15th fell on a weekend. The file's date is in its name, so a
wrong guess looks exactly like "no new file", and the freshness gate reads only the newest
date: both holes read healthy for months. This reader knows the calendar
(core/finra_calendar.py), so it asks for every settlement date that should exist and is not
held, and says what each one answered.

WHAT ONE RUN DOES. Reads the archive, lists the settlement dates from ``ARCHIVE_START`` on
(and no older than ``REACH_DAYS``) whose publication date has come and which the archive does
not hold, asks FINRA's file host for each, checks each body, and appends the good ones in ONE
atomic write. A date already held is never asked for again. Old rows are never rewritten.

THE ARCHIVE keeps its path and its 14 FINRA columns. Two are added:
  archive_vintage  the UTC date this row entered the archive ("YYYY-MM-DD");
  recovered        True when that was after the file's ordinary window
                   (finra_calendar.file_overdue_after), i.e. it could not have been used on
                   time; False when it arrived on time.
Both are NULL on every row written before this reader existed: when those rows arrived was
not recorded, and it is not guessed here. A backtest that uses this archive must key a row's
availability on ``archive_vintage``, never on ``settlementDate``.

A KNOWN DIFFERENCE IN THE OLD ROWS: the ticker "NA" (Nano Labs) was read as a missing value
by the old puller, so it is null there. New rows carry the text "NA".

WHAT EACH ANSWER MEANS (one per date asked; ``Answer.kind``):
  ok           a body arrived (it must still pass ``parse``);
  absent       the host has no such object: 404, or 403 with S3's <Code>AccessDenied</Code>.
               Ordinary until the file is overdue; a fault after that;
  refused      any other 4xx: the host refused THIS CLIENT. The run stops asking;
  transient    5xx, a timeout, a dropped connection, a short body; retried, then reported;
  unusable     a body too large to be this file.

THE LINE it returns starts with one of:
  short_interest: ok        nothing is wrong (nothing due, or the new file is not up yet)
  short_interest: archived  new dates landed and nothing is wrong
  short_interest: PARTIAL   the feed is current, and some date has a problem
  short_interest: FAILED    the feed is behind (nothing held as new as the newest overdue
                            date), or the archive cannot be read
It raises for nothing it can name; the daily run catches the rest.

Usage:
  .venv/bin/python scripts/archive_short_interest.py --out-dir /tmp/si_smoke   # smoke
  .venv/bin/python scripts/archive_short_interest.py --out-dir DIR --plan      # ask nothing
Exit codes: 0 = ok or archived; 1 = PARTIAL or FAILED.
"""
from __future__ import annotations

import argparse
import io
import os
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional, Sequence

import numpy as np
import pandas as pd

_REPO = Path(__file__).resolve().parents[1]
if str(_REPO) not in sys.path:                 # run as a script: make `core` importable
    sys.path.insert(0, str(_REPO))

from core.finra_calendar import (  # noqa: E402
    file_due, file_overdue_after, publication_date, settlement_dates,
)

URL = "https://cdn.finra.org/equity/otcmarket/biweekly/shrt{:%Y%m%d}.csv"
UA = {"User-Agent": "Mozilla/5.0"}             # nameless on purpose: no contact, no project
PARQUET_NAME = "finra_short_interest.parquet"

ARCHIVE_START = date(2026, 7, 15)              # the first settlement date of the forward record
# How far back an unheld date is still asked for. The host keeps files for at least six years
# (2020-12 answered on 2026-12-15), so this bounds the WORK, not what is possible: at most 27
# files of ~2.7 MB if the archive were lost. It covers 2026-08-14 until 2027-09.
REACH_DAYS = 400

REQUEST_TIMEOUT_S = 60.0                       # one request, in total
RUN_BUDGET_S = 240.0                           # all requests of one run, in total
RETRY_WAITS_S = (2.0, 5.0)                     # after a transient failure
MAX_BYTES = 64 * 1024 * 1024                   # files are ~2.7 MB
MIN_ROWS = 10_000                              # 2020-12 to 2026-11 files: 18,000 to 22,600 rows

_INT = ("accountingYearMonthNumber", "currentShortPositionQuantity",
        "previousShortPositionQuantity", "averageDailyVolumeQuantity", "changePreviousNumber")
_FLOAT = ("daysToCoverQuantity", "changePercent")
COLUMNS = ("accountingYearMonthNumber", "symbolCode", "issueName",
           "issuerServicesGroupExchangeCode", "marketClassCode",
           "currentShortPositionQuantity", "previousShortPositionQuantity", "stockSplitFlag",
           "averageDailyVolumeQuantity", "daysToCoverQuantity", "revisionFlag",
           "changePercent", "changePreviousNumber", "settlementDate")
VINTAGE, RECOVERED = "archive_vintage", "recovered"


class BadFile(ValueError):
    """The body is not the short-interest file of the date asked for."""


@dataclass(frozen=True)
class Answer:
    kind: str                                  # ok | absent | refused | transient | unusable
    detail: str = ""
    body: bytes = b""


@dataclass
class Outcome:
    """What one run came to. ``line`` is the sentence the daily report prints."""
    archived: dict[date, int] = field(default_factory=dict)      # date -> rows
    recovered: set[date] = field(default_factory=set)
    waiting: dict[date, str] = field(default_factory=dict)       # ordinary absences
    problems: dict[date, str] = field(default_factory=dict)
    held: set[date] = field(default_factory=set)                 # after this run


# --------------------------------------------------------------------------------------
# which dates
# --------------------------------------------------------------------------------------
def wanted(held: set[date], today: date) -> list[date]:
    """The unheld settlement dates to ask for on ``today``, NEWEST FIRST: the current file
    matters most if the run's time budget ends early."""
    start = max(ARCHIVE_START, today - timedelta(days=REACH_DAYS))
    return [d for d in reversed(settlement_dates(start, today))
            if d not in held and publication_date(d) <= today]


def beyond_reach(held: set[date], today: date) -> list[date]:
    """Holes older than the reach: no longer asked for, so they are said out loud."""
    last = today - timedelta(days=REACH_DAYS + 1)
    return [d for d in settlement_dates(ARCHIVE_START, last) if d not in held] \
        if last >= ARCHIVE_START else []


# --------------------------------------------------------------------------------------
# asking
# --------------------------------------------------------------------------------------
def _read_body(resp: object, deadline: float) -> bytes:
    """The whole body within ``deadline`` (monotonic). A socket timeout bounds one read, not
    the request, so the clock is checked between reads."""
    buf = io.BytesIO()
    read = getattr(resp, "read1", None) or getattr(resp, "read")
    while chunk := read(64 * 1024):
        buf.write(chunk)
        if buf.tell() > MAX_BYTES:
            raise BadFile(f"body larger than {MAX_BYTES} bytes")
        if time.monotonic() > deadline:
            raise TimeoutError("the whole-request deadline passed")
    return buf.getvalue()


def _classify_http_error(exc: urllib.error.HTTPError) -> Answer:
    if exc.code >= 500:
        return Answer("transient", f"HTTP {exc.code}")
    if exc.code == 404:
        return Answer("absent", "HTTP 404")
    if exc.code == 403:
        try:                                   # the storage answer is ~110 bytes
            head = exc.read(2048) or b""
        except Exception:
            head = b""
        if b"<Code>AccessDenied</Code>" in head:
            return Answer("absent", "HTTP 403, no such file")
    return Answer("refused", f"HTTP {exc.code}")


def ask_once(url: str, timeout_s: float = REQUEST_TIMEOUT_S) -> Answer:
    """One GET, classified. Never raises."""
    deadline = time.monotonic() + timeout_s
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=max(timeout_s / 2, 0.1)) as resp:
            body = _read_body(resp, deadline)
            said = resp.headers.get("Content-Length")
        if said and said.isdigit() and int(said) != len(body):
            return Answer("transient", f"short body ({len(body)} of {said} bytes)")
        return Answer("ok", body=body)
    except urllib.error.HTTPError as exc:
        return _classify_http_error(exc)
    except BadFile as exc:
        return Answer("unusable", str(exc))
    except Exception as exc:                   # URLError, timeouts, resets, protocol errors
        return Answer("transient", f"{type(exc).__name__}")


def ask(settlement: date, time_left_s: Callable[[], float]) -> Answer:
    """``ask_once`` with retries for a transient failure, inside the run's time budget."""
    answer = Answer("transient", "no time left to ask")
    for wait in (0.0, *RETRY_WAITS_S):
        if time_left_s() <= wait:
            break
        if wait:
            time.sleep(wait)
        answer = ask_once(URL.format(settlement), min(REQUEST_TIMEOUT_S, time_left_s()))
        if answer.kind != "transient":
            break
    return answer


# --------------------------------------------------------------------------------------
# checking a body
# --------------------------------------------------------------------------------------
def parse(body: bytes, settlement: date) -> pd.DataFrame:
    """The 14 columns, typed as the archive types them. Raises ``BadFile`` unless the body is
    the file of ``settlement``. Both published spellings are read: bare fields (to 2026-08-31)
    and quoted fields (from 2026-09-15)."""
    try:
        raw = pd.read_csv(io.BytesIO(body), sep="|", dtype=str, keep_default_na=False,
                          encoding="utf-8")
    except Exception as exc:
        raise BadFile(f"not a pipe-delimited table ({type(exc).__name__})") from exc
    if tuple(raw.columns) != COLUMNS:
        raise BadFile(f"unexpected columns ({len(raw.columns)} of them, the first "
                      f"{str(raw.columns[0])[:40]!r})")
    if len(raw) < MIN_ROWS:
        raise BadFile(f"only {len(raw)} rows (a real file has at least {MIN_ROWS})")
    if set(raw["settlementDate"]) != {settlement.isoformat()}:
        found = sorted(set(raw["settlementDate"].astype(str)))[:3]
        raise BadFile(f"its settlementDate is {found}, not {settlement}")
    if set(raw["accountingYearMonthNumber"]) != {f"{settlement:%Y%m%d}"}:
        raise BadFile("its accountingYearMonthNumber is not the date asked for")
    if (raw["symbolCode"].str.strip() == "").any():
        raise BadFile("a row has no symbol")
    df = raw.drop_duplicates(ignore_index=True)
    if df["symbolCode"].duplicated().any():
        raise BadFile("a symbol appears twice with different figures")
    try:
        for col in _INT:
            df[col] = df[col].astype("int64")
        for col in _FLOAT:
            df[col] = df[col].astype("float64")
    except (ValueError, TypeError) as exc:
        raise BadFile(f"{col} is not numeric") from exc
    if not np.isfinite(df[list(_FLOAT)].to_numpy()).all():
        raise BadFile("a ratio is not a finite number")
    for col in (c for c in COLUMNS if c not in (*_INT, *_FLOAT)):
        df[col] = df[col].mask(df[col] == "")          # a blank flag is null, as it always was
    return df


# --------------------------------------------------------------------------------------
# the archive
# --------------------------------------------------------------------------------------
def load(path: Path) -> Optional[pd.DataFrame]:
    """The archive, or None when there is none yet. Raises when it exists and cannot be
    used: an unreadable archive must never be taken for an empty one and written over."""
    if not path.exists():
        return None
    df = pd.read_parquet(path)
    if missing := [c for c in COLUMNS if c not in df.columns]:
        raise ValueError(f"the archive lacks column(s) {missing}")
    return df


def held_dates(df: Optional[pd.DataFrame]) -> set[date]:
    """Raises ValueError when a date in the archive does not parse."""
    if df is None:
        return set()
    return {date.fromisoformat(str(v)) for v in df["settlementDate"].unique()}


def _with_marks(df: pd.DataFrame, vintage: Optional[str], recovered: Optional[bool]
                ) -> pd.DataFrame:
    """``df`` with the two added columns, filled only where they do not exist yet."""
    out = df.copy()
    if VINTAGE not in out:
        out[VINTAGE] = pd.Series([vintage] * len(out), index=out.index, dtype="str")
    if RECOVERED not in out:
        out[RECOVERED] = pd.array([recovered] * len(out), dtype="boolean")
    out[RECOVERED] = out[RECOVERED].astype("boolean")
    return out


def append(path: Path, old: Optional[pd.DataFrame], new: Sequence[pd.DataFrame]) -> None:
    """Old rows, then new ones, in one atomic replace. The rows are read back and counted
    before the old file is replaced."""
    parts = ([] if old is None else [_with_marks(old, None, None)]) + list(new)
    merged = pd.concat(parts, ignore_index=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        merged.to_parquet(tmp, index=False)
        written = len(pd.read_parquet(tmp, columns=["settlementDate"]))
        if written != len(merged):
            raise OSError(f"wrote {written} of {len(merged)} rows")
        os.replace(tmp, path)
    finally:
        if tmp.exists():                       # the daily push syncs this whole directory
            tmp.unlink()


# --------------------------------------------------------------------------------------
# one run
# --------------------------------------------------------------------------------------
def _judge_absence(out: Outcome, d: date, today: date, detail: str) -> None:
    if today <= file_overdue_after(d):
        out.waiting[d] = f"not published yet (due {file_due(d)})"
    else:
        out.problems[d] = f"not on FINRA's file host ({detail}), due since {file_due(d)}"


def collect(dates: Sequence[date], today: date, out: Outcome) -> list[pd.DataFrame]:
    """Ask for each date; fill ``out``; return the marked frames to append."""
    stop_at = time.monotonic() + RUN_BUDGET_S
    frames: list[pd.DataFrame] = []
    for i, d in enumerate(dates):
        answer = ask(d, lambda: stop_at - time.monotonic())
        if answer.kind == "absent":
            _judge_absence(out, d, today, answer.detail)
        elif answer.kind == "refused":
            out.problems[d] = f"FINRA refused the request ({answer.detail})"
            for rest in dates[i + 1:]:
                out.problems[rest] = "not asked, after that refusal"
            break
        elif answer.kind == "transient":
            out.problems[d] = f"could not be fetched ({answer.detail})"
        elif answer.kind == "unusable":
            out.problems[d] = f"the file was refused here: {answer.detail}"
        else:
            try:
                df = parse(answer.body, d)
            except BadFile as exc:
                out.problems[d] = f"the file was refused here: {exc}"
                continue
            late = today > file_overdue_after(d)
            frames.append(_with_marks(df, today.isoformat(), late))
            out.archived[d] = len(df)
            if late:
                out.recovered.add(d)
    return frames


def describe(out: Outcome, today: date) -> str:
    """The report line; see the module docstring for what each opening word promises."""
    due = [d for d in settlement_dates(ARCHIVE_START, today) if file_overdue_after(d) < today]
    current = bool(out.held) and (not due or max(out.held) >= due[-1])
    said = [f"{d} ({n} rows{', RECOVERED late' if d in out.recovered else ''})"
            for d, n in sorted(out.archived.items())]
    wrong = [f"{d}: {why}" for d, why in sorted(out.problems.items())]
    newest = f"newest held {max(out.held)}" if out.held else "nothing held"
    if wrong:
        word = "PARTIAL" if current else "FAILED"
        return (f"short_interest: {word} — " + "; ".join(wrong)
                + (f" | archived {', '.join(said)}" if said else "") + f" | {newest}")
    if said:
        return f"short_interest: archived {', '.join(said)} | {newest}"
    waits = [f"{d} {why}" for d, why in sorted(out.waiting.items())]
    return f"short_interest: ok — {'; '.join(waits) or 'nothing new is due'} | {newest}"


def pull_short_interest(out_dir: Path, today: Optional[date] = None) -> str:
    """One run against ``out_dir``'s archive. Returns the report line."""
    day = today or datetime.now(timezone.utc).date()
    path = Path(out_dir) / PARQUET_NAME
    try:
        old = load(path)
        held = held_dates(old)
    except Exception as exc:
        return (f"short_interest: FAILED — the archive exists and cannot be used, nothing was "
                f"asked or written ({type(exc).__name__}: {str(exc)[:160]})")
    out = Outcome(held=set(held))
    frames = collect(wanted(held, day), day, out)
    if frames:
        append(path, old, frames[::-1])        # asked newest first, appended oldest first
        out.held |= set(out.archived)
    for d in beyond_reach(held, day):
        out.problems.setdefault(d, f"never archived, and older than the {REACH_DAYS}-day reach")
    return describe(out, day)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Archive FINRA short interest by settlement date.")
    ap.add_argument("--out-dir", required=True,
                    help=f"directory holding {PARQUET_NAME} (no default: a smoke must never "
                         "land in data/ by accident)")
    ap.add_argument("--plan", action="store_true",
                    help="print the dates that would be asked for; no request, no write")
    args = ap.parse_args(argv)
    if args.plan:
        today = datetime.now(timezone.utc).date()
        held = held_dates(load(Path(args.out_dir) / PARQUET_NAME))
        print(f"held: {', '.join(map(str, sorted(held))) or 'none'}")
        for d in wanted(held, today):
            print(f"would ask: {d} (due {file_due(d)})")
        return 0
    line = pull_short_interest(Path(args.out_dir))
    print(line)
    return 0 if line.startswith(("short_interest: ok", "short_interest: archived")) else 1


if __name__ == "__main__":
    raise SystemExit(main())
