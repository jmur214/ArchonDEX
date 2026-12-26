# scripts/feed_watch_rules.py
"""What the feed watch (scripts/feed_watch.py, T-433) counts as a fault. Pure: no I/O, no clock.

Two independent readings, merged into one list of ``Fault``:

  THE ARCHIVE. For every feed the cloud collects, the dates it HOLDS are compared with the
  dates it SHOULD hold on that feed's own calendar. The freshness gate in
  paper_trader/altdata_archive.py reads only the newest date, so a hole in the middle reads
  healthy for ever; FINRA's 2026-08-14 file was missing from August to December that way.

  THE CLOUD'S OWN WORD. Each account's heartbeat already states stale feeds, a failed or
  partial 8-K pull, information paths that did not work, clocks that did not advance and
  channels that never carried anything. Until T-433 none of it reached a person.

ONE FAULT PER FEED. A feed that has stopped is ``dark:<feed>``, whoever says so and whatever
day it is: the archive's missing tail, three heartbeats calling it stale and a reader
complaining about it are one fault, and the id does not change while it lasts. A gap with
newer data after it is ``hole:<feed>:<first missing day>``.

FAIL CLOSED. Something that should be there and is not (a heartbeat block, a column, a
parseable date, a declared calendar) is a fault with its own id, never a pass.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta
from typing import Any, Callable, Iterable, Mapping, Optional, Sequence
from zoneinfo import ZoneInfo

from core.finra_calendar import file_overdue_after, settlement_dates
from core.nyse_calendar import is_session
from paper_trader.altdata_archive import _FEED_HEALTH
from paper_trader.source_register import SOURCES

NEW_YORK = ZoneInfo("America/New_York")
#: The cloud's three runs end about 10:00 New York time. From noon on, today's should exist.
RUN_DONE_BY = time(12, 0)
#: Of a date column's rows, the share that must be dates. SEC's fails-to-deliver files end in
#: a text trailer, so "every row" would be a false alarm every day.
MIN_DATED_SHARE = 0.99


@dataclass
class Fault:
    """One thing that is wrong. ``what`` is the sentence a person reads first."""
    id: str
    topic: str                                  # the feed or part it is about
    what: str
    affects: str
    where: str
    since: Optional[date] = None
    days: frozenset[date] = frozenset()         # the missing days, when it is about days
    sources: frozenset[str] = frozenset()       # which readings can see it ("archive:form4")
    also: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------------------
# calendars
# --------------------------------------------------------------------------------------
def last_due_session(now: datetime) -> date:
    """The newest NYSE session whose cloud runs should be finished at ``now`` (aware)."""
    local = now.astimezone(NEW_YORK)
    d = local.date() if local.time() >= RUN_DONE_BY else local.date() - timedelta(days=1)
    while not is_session(d):
        d -= timedelta(days=1)
    return d


def sessions(first: date, last: date) -> list[date]:
    return [d for d in _days(first, last) if is_session(d)]


def _days(first: date, last: date) -> list[date]:
    return [first + timedelta(days=i) for i in range((last - first).days + 1)]


def _federal_holidays(first: date, last: date) -> set[date]:
    from pandas.tseries.holiday import USFederalHolidayCalendar
    return {d.date() for d in USFederalHolidayCalendar().holidays(first, last)}


def federal_business_days(first: date, last: date) -> list[date]:
    """Weekdays less US federal holidays: the days SEC's EDGAR and the Fed's markets keep.
    A closure by executive order (2024-12-24) is not in any calendar; SEC's are taken from
    the reader's own record instead (``index_not_published``)."""
    closed = _federal_holidays(first, last)
    return [d for d in _days(first, last) if d.weekday() < 5 and d not in closed]


@dataclass(frozen=True)
class Clock:
    """What the calendars are judged against. ``runs``: the days the cloud's archive step
    really ran, read from the rows it stamped, so a day with no run is one fault ("the run
    did not happen") and not one per feed."""
    runs: tuple[date, ...]
    last_due: date

    def had_chances(self, d: date, n: int) -> bool:
        """Have at least ``n`` archive runs happened since day ``d``?"""
        return sum(r > d for r in self.runs) >= n


Calendar = Callable[[date, Clock], list[date]]


def on_run_days(first: date, clock: Clock) -> list[date]:
    """A snapshot per cloud run: stamped with the run's own day."""
    return [r for r in clock.runs if r >= first]


def on_nyse_sessions(first: date, clock: Clock) -> list[date]:
    """Published that evening, collected the next morning; one more run of grace."""
    return [d for d in sessions(first, clock.last_due) if clock.had_chances(d, 2)]


def on_federal_days(first: date, clock: Clock) -> list[date]:
    """As above, on the federal calendar."""
    return [d for d in federal_business_days(first, clock.last_due) if clock.had_chances(d, 2)]


def on_finra_settlements(first: date, clock: Clock) -> list[date]:
    """FINRA short interest: a run has happened after the file was overdue."""
    return [d for d in settlement_dates(first, clock.last_due)
            if clock.had_chances(file_overdue_after(d), 1)]


def ftd_due(d: date) -> date:
    """When SEC's fails-to-deliver file holding settlement day ``d`` should have been
    collected. SEC posts the first half of a month around its end and the second half around
    the 15th of the next (seen 2026-07 to 2026-12: 07-30, 08-17, 08-31, 09-15, 09-29, 10-15,
    11-09 at the latest, 11-16, 11-30, 12-15). One slow landing in ten, so a week of grace."""
    nxt = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return nxt + timedelta(days=11 if d.day <= 15 else 21)


def on_ftd_settlements(first: date, clock: Clock) -> list[date]:
    """NYSE sessions that are also bank business days: the archive holds neither 2026-10-12
    (Columbus Day) nor 2026-11-11 (Veterans Day) though it holds every day around them, and
    trades do not settle when the banks are shut."""
    banks = set(federal_business_days(first, clock.last_due))
    return [d for d in sessions(first, clock.last_due)
            if d in banks and clock.had_chances(ftd_due(d), 1)]


# --------------------------------------------------------------------------------------
# the feeds
# --------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Check:
    """How one feed's days are judged. ``first`` is the first day its archive holds, stated
    here so that a history that loses its beginning is a hole and not a shorter history."""
    plain: str
    affects: str
    first: date
    calendar: Calendar
    heals: str                                          # what happens to a missing day next
    by: Optional[tuple[str, tuple[str, ...]]] = None    # a day counts when EVERY value has it
    receipt: Optional[str] = None                       # records days SEC did not publish


_NOBODY = "Nothing in the daily run reads it; it is kept for research."
_PRICES = ("Nothing in the daily run reads it; it is our own record of market prices, and a "
           "missed day cannot be bought back.")
_LOST = "A missed day cannot be fetched again."
_SEC_AGAIN = ("The daily run asks SEC for a missing day again for 15 business days, then gives "
              "up and says so.")
_ALT = "data/macro_data/alt"

CHECKS: dict[str, Check] = {
    "kalshi": Check("Kalshi market prices", _PRICES, date(2026, 8, 6), on_run_days, _LOST),
    "kxfed": Check("Kalshi Fed-rate prices",
                   "The forecast scorer and the thesis book settle Fed-rate forecasts on it.",
                   date(2026, 8, 6), on_run_days, _LOST),
    "polymarket": Check("Polymarket prices", _PRICES, date(2026, 8, 6), on_run_days, _LOST),
    "epu_daily": Check("The daily policy-uncertainty index (as it stood each day)", _NOBODY,
                       date(2026, 8, 6), on_run_days, _LOST),
    "usaspending": Check("Federal contract awards", _NOBODY, date(2026, 8, 6), on_run_days,
                         _LOST),
    "fred_rate_path": Check("Fed policy rates (FRED)",
                            "The forecast scorer, the thesis book and the analysts' rate "
                            "context read it every morning.", date(2026, 7, 1),
                            on_federal_days,
                            "The next pull that works brings every missing day back.",
                            by=("series", ("DFEDTARL", "DFEDTARU", "EFFR"))),
    "form4": Check("Insider trades (SEC Form 4)", _NOBODY, date(2026, 8, 3), on_federal_days,
                   _SEC_AGAIN, receipt=f"{_ALT}/edgar_form4_fetch_receipt.json"),
    "edgar_8k": Check("Company event filings (SEC 8-K)",
                      "The event desk reads it every morning; without it the desk is silent.",
                      date(2026, 11, 23), on_federal_days, _SEC_AGAIN,
                      receipt=f"{_ALT}/edgar_8k_fetch_receipt.json"),
    "regsho": Check("Daily short-sale volume (FINRA Reg SHO)", _NOBODY, date(2026, 7, 28),
                    on_nyse_sessions,
                    "The daily run looks back about ten days; an older day needs a pull by hand."),
    "finra_short_interest": Check("Short interest (FINRA, twice a month)",
                                  "Only the PM desk reads it, once that is switched on.",
                                  date(2026, 7, 15), on_finra_settlements,
                                  "The daily run asks FINRA for a missing date again for about "
                                  "a year."),
    "sec_ftd": Check("Fails to deliver (SEC)", _NOBODY, date(2026, 7, 1), on_ftd_settlements,
                     "The daily run re-reads SEC's most recent half-month files."),
}
#: A feed the cloud collects whose missing days cannot be judged here, and why. Empty today.
NOT_CHECKABLE: dict[str, str] = {}

HEALTH: dict[str, tuple[str, str, Optional[str]]] = {      # name -> (rel path, column, exempt)
    name: (rel, col, exempt) for name, rel, col, _budget, _fmt, exempt in _FEED_HEALTH}
_FEED_BY_REL = {rel: name for name, (rel, _c, _e) in HEALTH.items()}

#: The other information sources the daily run reads, by source_register id:
#: (topic, plain name, what it affects). A test holds every live source to be in one table.
OTHER_SOURCES: dict[str, tuple[str, str, str]] = {
    "news_panel": ("news", "The news feed", "The analysts read it every morning."),
    "analyst_notes": ("analyst_notes", "The daily analyst note",
                      "The forecast scorer and one paper book read it."),
    "analyst_notes_agentic": ("analyst_notes_agentic", "The second analyst's daily note",
                              "The forecast scorer and one paper book read it."),
    "event_calls": ("event_calls", "The event desk's readings of company filings",
                    "The event desk and the forecast scorer read them."),
    "thesis_calls": ("thesis_calls", "The thesis desk's ideas", "The thesis book reads them."),
    "analyst_notes_from_account_1": ("analyst_notes_account_3",
                                     "The analyst note as account 3 receives it",
                                     "Account 3 trades on it."),
}
#: The daily run's readers, in words.
READERS = {
    "eval_harness": "The forecast scorer", "event_desk": "The event desk",
    "thesis_book": "The thesis book", "llm_shadow_book": "The analyst's paper book",
    "llm_shadow_book_agentic": "The second analyst's paper book",
    "intel_pulse": "The morning analyst run", "llm_analyst_constructor": "Account 3's book",
}
_OTHER = {topic: (plain, affects) for topic, plain, affects in OTHER_SOURCES.values()}


def topic_of_source(source_id: str, rel: str) -> str:
    """The feed a register source is, or its own topic."""
    return _FEED_BY_REL.get(rel) or OTHER_SOURCES.get(source_id, (f"source:{source_id}",))[0]


def unclassified() -> list[str]:
    """Feeds the cloud's health table lists that nobody has given a calendar, an exemption or
    a reason. A test holds this empty; a run that finds one says so."""
    return sorted(n for n, (_r, _c, exempt) in HEALTH.items()
                  if n not in CHECKS and not exempt and not NOT_CHECKABLE.get(n))


def not_checked() -> dict[str, str]:
    """Every feed whose days are NOT judged here, with the reason."""
    return {n: (NOT_CHECKABLE.get(n) or exempt or "")
            for n, (_r, _c, exempt) in HEALTH.items() if n not in CHECKS}


def plain_name(topic: str) -> str:
    if topic in CHECKS:
        return CHECKS[topic].plain
    return _OTHER[topic][0] if topic in _OTHER else topic


def affects_of(topic: str) -> str:
    if topic in CHECKS:
        return CHECKS[topic].affects
    return _OTHER[topic][1] if topic in _OTHER else _NOBODY


# --------------------------------------------------------------------------------------
# the archive
# --------------------------------------------------------------------------------------
_ISO = re.compile(r"(\d{4})-?(\d{2})-?(\d{2})(?:[T ].*)?")


def parse_dates(values: Iterable[Any]) -> tuple[set[date], int]:
    """(dates, how many values are not dates). Two shapes occur: 2026-12-14 and 20261214."""
    out: set[date] = set()
    bad = 0
    for v in values:
        m = _ISO.fullmatch(str(v).strip())
        try:
            out.add(date(int(m[1]), int(m[2]), int(m[3])))          # type: ignore[index]
        except (TypeError, ValueError):
            bad += 1
    return out, bad


def _span(days: Sequence[date]) -> str:
    ds = sorted(days)
    if len(ds) == 1:
        return f"{ds[0]}"
    if len(ds) <= 3:
        return ", ".join(map(str, ds))
    return f"{len(ds)} days from {ds[0]} to {ds[-1]}"


def _runs_of(missing: set[date], expected: Sequence[date]) -> list[list[date]]:
    """The missing days, grouped into stretches with no held day in between."""
    out: list[list[date]] = []
    open_run = False
    for d in expected:
        if d in missing:
            if not open_run:
                out.append([])
            out[-1].append(d)
        open_run = d in missing
    return out


def _where(feed: str) -> str:
    if feed not in HEALTH:
        return "The cloud run's log."
    lines = "EDGAR-8K" if feed == "edgar_8k" else "7. ALTDATA"
    return f"S3 altdata/{HEALTH[feed][0]}, and '{lines}' in account 1's cloud log."


def judge_feed(feed: str, held: set[date], clock: Clock, excused: Iterable[date] = ()
               ) -> list[Fault]:
    """The missing days of one feed: at most one ``dark`` fault, and one per hole.
    ``excused``: acknowledged holes, and days SEC itself did not publish."""
    chk = CHECKS[feed]
    expected = [d for d in chk.calendar(chk.first, clock) if d not in set(excused)]
    missing = {d for d in expected if d not in held}
    out: list[Fault] = []
    for run in _runs_of(missing, expected):
        tail = run[-1] == expected[-1]
        dark = tail and not any(d > run[-1] for d in held)
        last_held = max((d for d in held if d < run[0]), default=None)
        if dark:
            what = (f"{chk.plain}: nothing new since {last_held or 'the start'}; missing "
                    f"{_span(run)}.")
        else:
            what = f"{chk.plain}: a gap. Missing {_span(run)}; newer data did arrive."
        out.append(Fault(
            id=f"dark:{feed}" if dark else f"hole:{feed}:{run[0]}", topic=feed, what=what,
            affects=f"{chk.affects} {chk.heals}", where=_where(feed), since=run[0],
            days=frozenset(run),
            sources=frozenset({f"archive:{feed}"})))
    return out


def judge_archive_runs(clock: Clock, first: date = date(2026, 8, 6)) -> list[Fault]:
    """Sessions on which NO feed got a row from the cloud's archive step."""
    expected = sessions(first, clock.last_due)
    out: list[Fault] = []
    for run in _runs_of(set(expected) - set(clock.runs), expected):
        dark = run[-1] == expected[-1]
        out.append(Fault(
            id="dark:archive_run" if dark else f"hole:archive_run:{run[0]}",
            topic="archive_run",
            what=f"The cloud's daily archive step left no rows at all for {_span(run)}.",
            affects="Every archived feed. Price snapshots for those days are lost for good.",
            where="'7. ALTDATA' in account 1's cloud log.",
            since=run[0], days=frozenset(run), sources=frozenset({"archive:runs"})))
    return out


def unreadable(topic: str, why: str) -> Fault:
    """A feed whose file is there but whose dates cannot be read, or whose file is gone."""
    return Fault(id=f"unreadable:{topic}", topic=topic,
                 what=f"{plain_name(topic)}: {why}.",
                 affects=affects_of(topic),
                 where=_where(topic), sources=frozenset({f"archive:{topic}"}))


# --------------------------------------------------------------------------------------
# the heartbeats
# --------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Account:
    key: str            # "account-1"
    plain: str          # "Account 1 (trend sleeve)"
    prefix: str         # S3 prefix of its state
    full: bool          # runs the clock census and the channel check (account 1 only)


_AFFECTS_ACCOUNT = "What that account collects, scores and trades."
_FOUND_IT = " found it "             # a reader's routine finding, not what went wrong
_TAIL_BLOCKS = ("altdata", "news", "econ_health", "source_register")
_FULL_BLOCKS = ("clock_census", "channel_liveness")


def _slug(text: str, words: int = 8) -> str:
    """The part of a message that does not change from day to day: no numbers, no bracketed
    detail, nothing after the first semicolon."""
    t = str(text).split(";")[0].lower()
    t = re.sub(r"\([^)]*\)|\[[^\]]*\]|\{[^}]*\}", " ", t)
    t = re.sub(r"[^a-z_ ]+", " ", t)
    return "-".join(t.split()[:words]) or "unstated"


def clean(text: Any, limit: int = 220) -> str:
    """One line of provider or program text, safe to email: no addresses, no user paths, no
    credentials, bounded."""
    t = " ".join(str(text).split())
    t = re.sub(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", "<address>", t)
    t = re.sub(r"/(?:Users|home)/[^/\s'\"]+", "~", t)
    t = re.sub(r"(?i)((?:api[_-]?key|token|secret|password)\s*[=:]\s*)\S+", r"\1<hidden>", t)
    return t if len(t) <= limit else t[:limit - 3].rstrip() + "..."


def _as_date(v: Any) -> Optional[date]:
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


class _Account:
    """Collects one account's faults; every fault it makes names its source."""

    def __init__(self, acct: Account, hb: Mapping[str, Any]) -> None:
        self.a, self.hb = acct, hb
        self.src = frozenset({f"heartbeat:{acct.key}"})
        self.day = _as_date((hb.get("last_run") or {}).get("run_date"))
        self.out: list[Fault] = []

    def add(self, fid: str, topic: str, what: str, affects: str = _AFFECTS_ACCOUNT,
            where: Optional[str] = None) -> None:
        self.out.append(Fault(
            id=fid, topic=topic, what=what, affects=affects, since=self.day, sources=self.src,
            where=where or f"S3 {self.a.prefix}/data/state/paper_heartbeat.json and that "
                           f"account's cloud log for {self.day}."))

    def dark(self, feed: str, says: str) -> None:
        """The cloud says this feed has a problem."""
        self.add(f"dark:{feed}", feed, f"{plain_name(feed)}: {clean(says)}", affects_of(feed),
                 _where(feed) if feed in HEALTH else None)

    # -- the run itself ---------------------------------------------------------------
    def run(self) -> None:
        last = self.hb.get("last_run") or {}
        rid, name = f"run:{self.a.key}", self.a.plain
        corp = self.hb.get("corporate_actions") or {}
        before = len(self.out)
        if last.get("halted"):
            self.add(f"{rid}:halted", rid, f"{name}: trading is halted.")
        if last.get("reconcile_clean_cycles") != last.get("reconcile_total_cycles"):
            self.add(f"{rid}:reconcile", rid, f"{name}: its books do not match the broker "
                     f"({last.get('reconcile_clean_cycles')} of "
                     f"{last.get('reconcile_total_cycles')} checks agreed).")
        if last.get("account_explained") is False:
            self.add(f"{rid}:unexplained-position", rid,
                     f"{name}: it holds a position its records do not explain.")
        for ticker, why in (corp.get("frozen") or {}).items():
            self.add(f"{rid}:frozen:{ticker}", rid, f"{name}: {ticker} is frozen. {clean(why)}")
        if not corp.get("frozen"):
            for why in corp.get("noncanonical_reasons") or []:
                self.add(f"{rid}:corporate-action:{_slug(why)}", rid, f"{name}: {clean(why)}")
        if last.get("census_failures"):
            self.add(f"{rid}:census", rid, f"{name}: its run failed its own checks: "
                     f"{clean(last['census_failures'])}")
        if last.get("canonical") is not True and len(self.out) == before:
            self.add(f"{rid}:other", rid, f"{name}: its run was not clean: "
                     f"{clean(last.get('reason') or 'no reason recorded')}")
        feed = corp.get("feed") or {}
        if feed.get("available") is False:
            self.add("dark:stock_splits", "stock_splits",
                     f"The stock-split feed did not answer ({clean(feed.get('reason'))}).",
                     "Every account stops trading when splits cannot be checked.")

    # -- the information blocks -------------------------------------------------------
    def blocks(self) -> None:
        need = _TAIL_BLOCKS + (_FULL_BLOCKS if self.a.full else ())
        missing = [b for b in need if not isinstance(self.hb.get(b), Mapping)]
        if missing:
            self.add(f"tail:{self.a.key}", f"tail:{self.a.key}",
                     f"{self.a.plain}: its run on {self.day} did not finish its information "
                     f"steps (no {', '.join(missing)} record).")
        for name in need:
            blk = self.hb.get(name)
            if isinstance(blk, Mapping):
                getattr(self, f"_{name}")(blk)

    def _altdata(self, blk: Mapping[str, Any]) -> None:
        if not blk.get("degraded"):
            return
        reason, named = str(blk.get("reason") or ""), False
        stale = reason.split("BEYOND BUDGET:", 1)[1] if "BEYOND BUDGET:" in reason else ""
        for feed, detail in re.findall(r"'(\w+)\(([^)]*)\)'", stale):
            self.dark(feed, "its dates cannot be read" if detail == "no-date" else
                      f"the newest date is {detail.split('d')[0]} days old")
            named = True
        if "ZERO market-snapshot rows" in reason:
            named = True
            self.add("dark:archive_run", "archive_run",
                     f"No price snapshot landed on {self.day}: Kalshi and Polymarket all gave "
                     f"nothing.", _PRICES, _where("kalshi"))
        if re.search(r"NOT pushed|s3_push_failed", reason):
            named = True
            self.add("dark:archive_run", "archive_run",
                     f"The archive of {self.day} was not saved to S3: "
                     f"{clean(reason.rsplit('|', 1)[-1])}",
                     "Every archived feed; that day's rows exist only in a container that is gone.")
        if not named:
            self.add(f"altdata:{_slug(reason)}", "archive_run",
                     f"The archive step reported a problem: {clean(reason)}", _NOBODY)

    def _news(self, blk: Mapping[str, Any]) -> None:
        if blk.get("degraded"):
            self.dark("news", f"the pull reported a problem ({blk.get('reason')})")

    def _econ_health(self, blk: Mapping[str, Any]) -> None:
        for f in blk.get("findings") or []:
            if f.get("status") == "tripped":
                self.add(f"econ:{self.a.key}:{f.get('channel')}", f"econ:{self.a.key}",
                         f"{self.a.plain}: a health check tripped ({f.get('channel')}): "
                         f"{clean(f.get('detail'))}")

    def _clock_census(self, blk: Mapping[str, Any]) -> None:
        if blk.get("degraded") and not blk.get("missed"):
            self.add("clocks:unstated", "clocks", "The daily clock check failed and named no "
                     "clock.")
        for m in blk.get("missed") or []:
            clock = str(m.get("clock"))
            if clock == "archive_feeds_in_budget":
                continue                          # the altdata block names the feeds themselves
            self.add(f"clock:{clock}", f"clock:{clock}",
                     f"A daily record did not advance on {self.day}: {clock} "
                     f"({clean(m.get('detail'), 120)}).",
                     "A record that only grows forward; a missed day stays missed.")

    def _channel_liveness(self, blk: Mapping[str, Any]) -> None:
        for f in blk.get("findings") or []:
            self.add(f"channel:{f.get('consumer')}:{f.get('channel')}", "channels",
                     f"{f.get('consumer')} reads '{f.get('channel')}', which "
                     + ("has never carried anything" if f.get("status") == "NEVER_ALIVE"
                        else "cannot be checked") + f": {clean(f.get('detail'), 140)}.",
                     f"{f.get('consumer')} may be working from nothing.")

    def _source_register(self, blk: Mapping[str, Any]) -> None:
        if blk.get("failed") or blk.get("n_sources") is None:
            self.add(f"register:{self.a.key}", f"register:{self.a.key}",
                     f"{self.a.plain}: the check of its information sources itself failed.")
            return
        for p in blk.get("problems") or []:
            self._problem(str(p))
        if blk.get("degraded") and not blk.get("problems"):
            self.add(f"register:{self.a.key}", f"register:{self.a.key}",
                     f"{self.a.plain}: an information path failed and was not named.")

    def _problem(self, text: str) -> None:
        """One line of the register: "source -> reader: verdict", "source: its arrival step
        ... FAILED (...)", or "reader: what went wrong"."""
        head, _, rest = text.partition(": ")
        source = head.split(" -> ")[0]
        src = next((s for s in SOURCES if s.id == source), None)
        if src is not None:
            feed = topic_of_source(src.id, src.rel)
            m = re.search(r"\(\w+: ((?:FAILED|PARTIAL).*)\)$", rest)
            reader = head.split(" -> ")[-1]
            self.dark(feed, f"the cloud's pull reported {m[1]}" if m else
                      (f"{READERS.get(reader, reader)}{_FOUND_IT}{rest}" if " -> " in head
                       else rest))
            return
        main, _, detail = rest.partition("; ")
        self.add(f"reader:{head}:{_slug(rest)}", f"reader:{head}",
                 f"{READERS.get(head, head)} did not get or use its input: {clean(main)}.",
                 "What it produces that day.")
        if detail:
            self.out[-1].also.append(clean(detail))


def judge_heartbeat(acct: Account, hb: Mapping[str, Any], clock: Clock) -> tuple[list[Fault], bool]:
    """(faults, current). ``current`` is False when the account did not run on the last due
    session: its other blocks are then old news and say nothing about today."""
    j = _Account(acct, hb)
    if j.day is None or j.day < clock.last_due:
        missed = (sessions(j.day + timedelta(days=1), clock.last_due) if j.day
                  else [clock.last_due])
        return [Fault(
            id=f"norun:{acct.key}", topic=f"run:{acct.key}",
            what=f"{acct.plain}: no cloud run is recorded for {_span(missed)}; the last one "
                 f"is {j.day or 'unknown'}.",
            affects=_AFFECTS_ACCOUNT, since=missed[0], days=frozenset(missed),
            where="The AWS Batch job list and that account's cloud log.",
            sources=j.src)], False
    j.run()
    j.blocks()
    return j.out, True


# --------------------------------------------------------------------------------------
# one list
# --------------------------------------------------------------------------------------
def merge(faults: Iterable[Fault]) -> list[Fault]:
    """One fault per id. A later reading adds its own words only when they differ, and its
    source."""
    out: dict[str, Fault] = {}
    for f in faults:
        have = out.get(f.id)
        if have is None:
            out[f.id] = replace(f, also=list(f.also))
            continue
        have.sources |= f.sources
        have.days |= f.days
        have.since = min((d for d in (have.since, f.since) if d), default=None)
        if f.what != have.what and f.what not in have.also:
            have.also.append(f.what)
    return list(out.values())


def fold_consequences(faults: list[Fault], n_accounts: int) -> list[Fault]:
    """A reader that failed while a source it reads is dark is part of that source's fault.
    An archive step that left no rows because NO account ran is part of the missing runs."""
    dark = {f.topic: f for f in faults if f.id.startswith("dark:")}
    cause: dict[str, Fault] = {}
    for s in SOURCES:
        feed = topic_of_source(s.id, s.rel)
        for reader in s.readers if feed in dark else ():
            cause.setdefault(reader, dark[feed])
    nobody_ran = sum(f.id.startswith("norun:") for f in faults) == n_accounts
    out: list[Fault] = []
    for f in faults:
        why = cause.get(f.topic.removeprefix("reader:")) if f.topic.startswith("reader:") else None
        if why is not None:
            why.sources |= f.sources
            why.also.append(f.what)
        elif not (f.id == "dark:archive_run" and nobody_ran):
            out.append(f)
    for f in out:
        _cause_first(f)
    return out


def _cause_first(f: Fault, keep: int = 3) -> None:
    """A feed with several readers has a line from each that merely "found it" old or missing.
    What failed is said first, and the rest is cut, never the other way round."""
    said = sorted([f.what, *f.also], key=lambda line: _FOUND_IT in line)
    f.what, f.also = said[0], said[1:keep + 1]
