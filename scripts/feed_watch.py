# scripts/feed_watch.py
"""Tell the owner when an information feed goes dark or has a hole in it (T-433).

WHY. SEC's outage silenced the event desk from 2026-12-08 to 12-11. The cloud knew: its
heartbeat said FAILED every morning, to a file nobody reads. FINRA's 2026-08-14 file was
missing for four months and nothing knew, because the freshness gate reads only the newest
date. This step reads what the cloud says and, separately, the archive itself
(scripts/feed_watch_rules.py holds the rules), and prepares ONE email when there is something
new to say.

WHERE IT RUNS. scripts/run_director_pass.sh, 07:00 daily on the laptop, beside the laptop
clock census. It only READS S3. The wrapper sends the email, through the same
``aws sns publish`` call and topic as the other steps.

WHEN IT WRITES TO YOU. When a fault with a new identity appears; then at most once every
``REMIND_DAYS`` days while anything is still open, in one email that lists everything open.
A fault that has cleared is named in the log and in the next email, never in one of its own.
A fault that clears and returns within a week is the same fault.

STATE. ``data/state/feed_watch_state.json`` in the CANONICAL worktree (gitignored). When
there is an email to send, the new state waits in ``--out-dir`` and replaces the old one only
when the wrapper calls ``--commit`` after a successful publish: a failed publish means the
same email is tried again the next morning. A state file that cannot be read is itself a
fault; it is renamed, never deleted, and everything open is listed again.

FAIL CLOSED. Anything that cannot be read after ``ATTEMPTS`` tries is a fault that says the
watch could not see it, and faults it could no longer see are kept open, never called cleared.

WHAT IT CANNOT SEE
  - Nothing at all while the laptop is asleep, off or offline at 07:00. launchd runs a missed
    job when the laptop wakes; until then nobody is told, and nobody is told that nobody is.
  - Rows that arrived but are junk. It compares DATES. The zero-quote Kalshi rows of July to
    November 2026 were dated perfectly. The collectors' own checks are the guard for that.
  - A day that is thin: one row stamped with the day counts as the day.
  - A correction published after we fetched a file.
  - An unscheduled market closure (a day of mourning): it reads as a missing run, once, and
    then needs an acknowledgement.
  - The laptop's own archives (its evening price snapshots, the options quotes). Their own
    wrapper checks and alarms on those.
  - The feeds ``feed_watch_rules.not_checked()`` lists, each with its reason.

DECLARED EXCEPTIONS live in config/feed_watch_known.json, tracked and reviewed:
  known_states         exact fault ids, a reason and an EXPIRY (at most ``MAX_KNOWN_DAYS``
                       days out); after it the fault is reported again;
  acknowledged_holes   a feed, exact days and a reason: days that can never be recovered.
An entry that is incomplete is ignored and reported.

Usage (the wrapper does the first three):
  python scripts/feed_watch.py --out-dir DIR            # rc 10: subject.txt, message.txt ready
  python scripts/feed_watch.py --out-dir DIR --commit   # after the publish succeeded
  python scripts/feed_watch.py --out-dir DIR --drill    # a labelled test message; no state
  python scripts/feed_watch.py --dry-run                # print everything; write nothing
Exit codes: 0 = nothing to send; 10 = a message is ready; anything else = the watch broke.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Optional, Sequence

_REPO = Path(__file__).resolve().parents[1]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from scripts import feed_watch_rules as rules  # noqa: E402
from scripts.feed_watch_rules import Account, Clock, Fault, clean  # noqa: E402
from scripts.fleet_health import ACCOUNTS, Reader  # noqa: E402

SCHEMA = "feed_watch/v1"
STATE_REL = "data/state/feed_watch_state.json"
KNOWN = _REPO / "config/feed_watch_known.json"
ALTDATA_PREFIX = "altdata"

REMIND_DAYS = 7
MAX_KNOWN_DAYS = 120
BACK_KEPT_DAYS = 14                  # how long a cleared fault waits for an email to ride in
ATTEMPTS, WAIT_S = 3, 20.0           # per object; Wi-Fi is often not up when the laptop wakes
BUDGET_S = 900.0                     # then nothing more is asked; the wrapper kills at 1500
MESSAGE_READY = 10
FULL_ITEMS = 8                       # faults written out in full in one email

#: The feeds whose rows are stamped with the cloud run's own day: the evidence that it ran.
RUN_STAMPED = tuple(n for n, c in rules.CHECKS.items() if c.calendar is rules.on_run_days)


def accounts() -> list[Account]:
    """The fleet, from scripts/fleet_health.ACCOUNTS ("account-1 trend sleeve" -> prefix)."""
    out = []
    for label, prefix in ACCOUNTS.items():
        key, _, name = label.partition(" ")
        out.append(Account(key=key, plain=f"Account {key.rsplit('-', 1)[-1]} ({name})",
                           prefix=prefix, full=key == "account-1"))
    return out


# --------------------------------------------------------------------------------------
# reading S3
# --------------------------------------------------------------------------------------
class Remote:
    """Reads objects with retries. ``absent`` is an answer and is not retried. Once one
    object has used every attempt, the rest get one each: the network is down, not the file.
    Past ``BUDGET_S`` the rest are not asked at all, so that a hung network ends in a message
    and not in a killed process."""

    def __init__(self, reader: Reader, sleep: Callable[[float], None] = time.sleep,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.reader, self.sleep, self.clock = reader, sleep, clock
        self.stop_at = clock() + BUDGET_S
        self.asked = self.failed = 0

    def get(self, key: str) -> tuple[Optional[bytes], str]:
        self.asked += 1
        why = ""
        for attempt in range(1 if self.failed else ATTEMPTS):
            if self.clock() > self.stop_at:
                why = why or "not asked: the watch ran out of time"
                break
            if attempt:
                self.sleep(WAIT_S)
            try:
                blob, why = self.reader(key)
            except Exception as exc:                       # a hung aws call raises a timeout
                blob, why = None, f"unreachable: {type(exc).__name__}"
            if blob is not None or why == "absent":
                return blob, why
        self.failed += 1
        return None, why or "unreachable"

    @property
    def nothing_answered(self) -> bool:
        return self.asked > 0 and self.failed == self.asked


def dates_in(blob: bytes, column: str, by: Optional[tuple[str, tuple[str, ...]]]
             ) -> tuple[Optional[set[date]], str]:
    """(the days a parquet holds, "") or (None, why). Reads the date column only. With ``by``
    a day counts when every named value has a row for it."""
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq
    cols = [column] + ([by[0]] if by else [])
    try:
        table = pq.read_table(pa.BufferReader(blob), columns=cols)
    except Exception as exc:
        return None, f"the archive file cannot be read ({type(exc).__name__})"
    if column not in table.column_names or (by and by[0] not in table.column_names):
        return None, f"the archive file has no {' or '.join(cols)} column"
    if not table.num_rows:
        return None, "the archive file is empty"
    held: Optional[set[date]] = None
    for part in ([table.filter(pc.equal(table[by[0]], v)) for v in by[1]] if by else [table]):
        counts = pc.value_counts(part[column].combine_chunks()).to_pylist()
        bad = sum(c["counts"] for c in counts if rules.parse_dates([c["values"]])[1])
        if bad > (1 - rules.MIN_DATED_SHARE) * part.num_rows:
            return None, f"{bad} of {part.num_rows} rows have no readable date"
        days = rules.parse_dates(c["values"] for c in counts)[0]
        held = days if held is None else held & days
    return held or set(), ""


@dataclass
class Seen:
    """Everything one look found."""
    faults: list[Fault] = field(default_factory=list)
    blind: set[str] = field(default_factory=set)            # sources that could not be read
    not_published: dict[str, set[date]] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


def _blind(seen: Seen, source: str, name: str, why: str) -> None:
    seen.blind.add(source)
    seen.faults.append(Fault(
        id=f"blind:{source}", topic="watch",
        what=f"The feed watch could not read {name} ({clean(why, 120)}). It may be healthy or "
             f"not.",
        affects="Faults there would go unseen until it can be read again.",
        where="The log of the laptop's 07:00 director pass.", sources=frozenset({source})))


def _json_object(blob: bytes) -> Optional[dict[str, Any]]:
    try:
        doc = json.loads(blob)
    except ValueError:
        return None
    return doc if isinstance(doc, dict) else None


def _read_heartbeats(remote: Remote, clock: Clock, seen: Seen) -> None:
    for acct in accounts():
        source = f"heartbeat:{acct.key}"
        blob, why = remote.get(f"{acct.prefix}/data/state/paper_heartbeat.json")
        doc = _json_object(blob) if blob is not None else None
        if doc is None:
            _blind(seen, source, f"{acct.plain}'s status file",
                   "the file is not valid JSON" if blob is not None else why)
            continue
        found, current = rules.judge_heartbeat(acct, doc, clock)
        seen.faults += found
        if not current:
            seen.blind.add(source)                          # its other blocks are old news


def _read_not_published(remote: Remote, seen: Seen) -> None:
    """The days SEC itself did not publish, as the collectors recorded them. A missing
    receipt excuses nothing: the days then count as missing."""
    for feed, chk in rules.CHECKS.items():
        if not chk.receipt:
            continue
        blob, why = remote.get(f"{ALTDATA_PREFIX}/{chk.receipt}")
        doc = _json_object(blob) if blob is not None else None
        days, bad = rules.parse_dates((doc or {}).get("index_not_published") or [])
        if days:
            seen.not_published.setdefault(feed, set()).update(days)
        if doc is None or bad:
            seen.notes.append(f"{feed}: no usable receipt ({why if blob is None else 'bad'}); "
                              f"no day is excused by it")


def _read_held(remote: Remote, seen: Seen) -> dict[str, set[date]]:
    held: dict[str, set[date]] = {}
    for feed, chk in rules.CHECKS.items():
        rel, column, _exempt = rules.HEALTH[feed]
        blob, why = remote.get(f"{ALTDATA_PREFIX}/{rel}")
        if blob is None and why != "absent":
            _blind(seen, f"archive:{feed}", f"the archive of {chk.plain}", why)
            continue
        days, why = (dates_in(blob, column, chk.by) if blob is not None
                     else (None, "its archive file is gone from S3"))
        if days is None:
            seen.faults.append(rules.unreadable(feed, why))
            seen.blind.add(f"archive:{feed}")
        else:
            held[feed] = days
    return held


def look(remote: Remote, now: datetime, acknowledged: dict[str, set[date]],
         remembered: dict[str, set[date]]) -> Seen:
    """Read everything once and judge it."""
    seen = Seen(not_published={k: set(v) for k, v in remembered.items()})
    last_due = rules.last_due_session(now)
    held = _read_held(remote, seen)
    runs = sorted({d for f in RUN_STAMPED for d in held.get(f, ()) if d <= last_due})
    clock = Clock(runs=tuple(runs), last_due=last_due)
    _read_not_published(remote, seen)
    if runs:
        for feed, days in held.items():
            seen.faults += rules.judge_feed(
                feed, days, clock,
                acknowledged.get(feed, set()) | seen.not_published.get(feed, set()))
        seen.faults += [f for f in rules.judge_archive_runs(clock)
                        if not (f.days and f.days <= acknowledged.get("archive_run", set()))]
    else:                                    # no evidence of any run: no calendar can be judged
        seen.blind |= {f"archive:{f}" for f in rules.CHECKS} | {"archive:runs"}
        if not remote.nothing_answered:
            _blind(seen, "archive:runs", "which days the cloud ran",
                   "no file stamped by its daily run could be read")
    _read_heartbeats(remote, clock, seen)
    for feed in rules.unclassified():
        seen.faults.append(Fault(
            id=f"unclassified:{feed}", topic="watch",
            what=f"The cloud collects a feed this watch knows nothing about: {feed}.",
            affects="A hole in it would go unseen.", where="scripts/feed_watch_rules.py"))
    if remote.nothing_answered:
        seen.faults = [Fault(
            id="blind:everything", topic="watch",
            what="The feed watch could not read anything from S3, so it cannot say whether "
                 "any feed is healthy.",
            affects="Every feed is unwatched until this clears.",
            where="The log of the laptop's 07:00 director pass; then the laptop's network and "
                  "its AWS login.", sources=frozenset({"s3"}))]
    seen.faults = rules.fold_consequences(rules.merge(seen.faults), len(accounts()))
    return seen


# --------------------------------------------------------------------------------------
# declared exceptions
# --------------------------------------------------------------------------------------
@dataclass
class Known:
    active: dict[str, dict[str, Any]] = field(default_factory=dict)     # fault id -> entry
    expired: dict[str, dict[str, Any]] = field(default_factory=dict)
    holes: dict[str, set[date]] = field(default_factory=dict)
    faults: list[Fault] = field(default_factory=list)


def _entry_dates(entry: dict[str, Any], *names: str) -> list[date]:
    return [date.fromisoformat(str(entry[n])) for n in names]


def _reasoned(entry: dict[str, Any]) -> None:
    if len(str(entry.get("reason") or "")) < 20:
        raise ValueError("no written reason")


def load_known(path: Path, today: date) -> Known:
    """The declared exceptions. A bad entry is ignored and becomes a fault of its own."""
    out = Known()

    def bad(what: str) -> None:
        out.faults.append(Fault(
            id=f"watch:known:{what[:60]}", topic="watch",
            what=f"The feed watch's list of declared exceptions has a bad entry: {clean(what)}. "
                 f"It is ignored.", affects="What it meant to silence is reported.",
            where="config/feed_watch_known.json"))
    try:
        doc = json.loads(path.read_text())
        states, holes = list(doc["known_states"]), list(doc["acknowledged_holes"])
    except Exception as exc:
        bad(f"the file cannot be read ({type(exc).__name__})")
        return out
    for i, e in enumerate(states):
        try:
            _reasoned(e)
            declared, expires = _entry_dates(e, "declared", "expires")
            if not 0 < (expires - declared).days <= MAX_KNOWN_DAYS:
                raise ValueError(f"must expire within {MAX_KNOWN_DAYS} days of being declared")
            if not e["ids"] or not all(isinstance(x, str) and x for x in e["ids"]):
                raise ValueError("no fault ids")
            (out.active if today <= expires else out.expired).update({x: e for x in e["ids"]})
        except Exception as exc:
            bad(f"known_states[{i}]: {exc}")
    for i, e in enumerate(holes):
        try:
            _reasoned(e)
            _entry_dates(e, "acknowledged")
            if e["feed"] not in (*rules.CHECKS, "archive_run") or not e["days"]:
                raise ValueError("unknown feed or no days")
            out.holes.setdefault(e["feed"], set()).update(
                date.fromisoformat(d) for d in e["days"])
        except Exception as exc:
            bad(f"acknowledged_holes[{i}]: {exc}")
    return out


def apply_known(faults: Iterable[Fault], known: Known) -> tuple[list[Fault], list[str]]:
    """(faults still to report, log notes). An expired entry hides nothing and says so."""
    out: list[Fault] = []
    notes: list[str] = []
    met: set[str] = set()
    for f in faults:
        if f.id in known.active:
            met.add(f.id)
            notes.append(f"declared until {known.active[f.id]['expires']}, not reported: "
                         f"{f.id}")
            continue
        if f.id in known.expired:
            f.also.append(f"This was declared as known until {known.expired[f.id]['expires']}; "
                          f"that has expired.")
        out.append(f)
    notes += [f"declared exception matches nothing today: {x}"
              for x in sorted(set(known.active) - met)]
    return out + known.faults, notes


# --------------------------------------------------------------------------------------
# state, and what is worth an email
# --------------------------------------------------------------------------------------
@dataclass
class Record:
    """What the watch remembers about one fault."""
    topic: str
    what: str
    first_seen: date
    last_told: date
    since: Optional[date] = None
    days: frozenset[date] = frozenset()
    sources: frozenset[str] = frozenset()
    gone_on: Optional[date] = None

    def to_json(self) -> dict[str, Any]:
        return {"topic": self.topic, "what": self.what,
                "first_seen": self.first_seen.isoformat(),
                "last_told": self.last_told.isoformat(),
                "since": self.since.isoformat() if self.since else None,
                "days": sorted(d.isoformat() for d in self.days),
                "sources": sorted(self.sources),
                "gone_on": self.gone_on.isoformat() if self.gone_on else None}

    @classmethod
    def from_json(cls, r: dict[str, Any]) -> "Record":
        def day(v: Optional[str]) -> Optional[date]:
            return date.fromisoformat(v) if v else None
        return cls(topic=str(r["topic"]), what=str(r["what"]),
                   first_seen=date.fromisoformat(r["first_seen"]),
                   last_told=date.fromisoformat(r["last_told"]), since=day(r.get("since")),
                   days=frozenset(date.fromisoformat(d) for d in r["days"]),
                   sources=frozenset(map(str, r["sources"])), gone_on=day(r.get("gone_on")))


@dataclass
class State:
    faults: dict[str, Record] = field(default_factory=dict)
    back: list[dict[str, str]] = field(default_factory=list)      # cleared, not yet told
    not_published: dict[str, set[date]] = field(default_factory=dict)

    def to_json(self, now: datetime) -> dict[str, Any]:
        return {"_schema": SCHEMA, "updated": now.isoformat(timespec="seconds"),
                "faults": {k: r.to_json() for k, r in sorted(self.faults.items())},
                "back": self.back,
                "not_published": {k: sorted(d.isoformat() for d in v)
                                  for k, v in sorted(self.not_published.items())}}

    @classmethod
    def from_json(cls, doc: dict[str, Any]) -> "State":
        if doc["_schema"] != SCHEMA:
            raise ValueError(f"schema {doc['_schema']!r}")
        return cls(faults={k: Record.from_json(r) for k, r in doc["faults"].items()},
                   back=[{"what": str(b["what"]), "on": str(b["on"])} for b in doc["back"]],
                   not_published={k: {date.fromisoformat(d) for d in v}
                                  for k, v in doc["not_published"].items()})


def load_state(path: Path) -> tuple[State, Optional[Fault]]:
    """(state, fault). No file is a first run. A file that cannot be used is a fault, and the
    watch starts again from nothing: everything open is told again, nothing is dropped."""
    if not path.exists():
        return State(), None
    try:
        return State.from_json(json.loads(path.read_text())), None
    except Exception as exc:
        return State(), Fault(
            id="watch:state", topic="watch",
            what=f"The feed watch lost its memory ({type(exc).__name__}): it no longer knows "
                 f"what it had already told you, so everything open is listed again below.",
            affects="Some items may be repeats.",
            where=f"{STATE_REL}; the unreadable file is kept beside it.")


@dataclass
class Decision:
    new: list[Fault]
    open: list[Fault]                        # known before and still there
    unseen: list[Fault]                      # known before; could not be checked today
    back: list[dict[str, str]]               # cleared since the last email
    remind: bool
    state: State                             # the state once (if) the email is out

    @property
    def send(self) -> bool:
        return bool(self.new) or self.remind


def _matching(f: Fault, records: dict[str, Record]) -> Optional[str]:
    """The record this fault continues: its own, or one about the same feed that shares a
    missing day (a dark feed that came back leaves a hole; a hole half filled is the same
    hole)."""
    if f.id in records:
        return f.id
    for rid, r in records.items():
        if r.topic != f.topic or not f.days:
            continue
        if r.days & f.days:
            return rid
        # the cloud said "dark" for a day before the archive could show which days went missing
        if (rid == f"dark:{f.topic}" and not r.days
                and abs((min(f.days) - r.first_seen).days) <= REMIND_DAYS):
            return rid
    return None


def _is_new(f: Fault, rid: Optional[str], rec: Optional[Record], today: date) -> bool:
    if rec is None:
        return True
    if f.days and rec.days:
        if not f.days & rec.days:
            return True                      # the same feed, another outage
        if rid == f.id and f.id.startswith("hole:") and f.days - rec.days:
            return True                      # days that were held are gone
    return rec.gone_on is not None and (today - rec.last_told).days >= REMIND_DAYS


def _authority(sources: frozenset[str]) -> frozenset[str]:
    """Which readings may say a fault has cleared. The archive, where it can see the fault:
    an account that did not run today does not keep a feed open that is whole again."""
    return frozenset(s for s in sources if s.startswith("archive:")) or sources


def decide(faults: Sequence[Fault], state: State, today: date, blind: set[str],
           not_published: dict[str, set[date]], declared: Iterable[str] = ()) -> Decision:
    """Compare what is wrong now with what was already told."""
    new, still, nxt, used = [], [], {}, set()
    for f in faults:
        rid = _matching(f, state.faults)
        rec = state.faults.get(rid) if rid else None
        fresh = _is_new(f, rid, rec, today)
        (new if fresh else still).append(f)
        if rid and not fresh:
            used.add(rid)
        keep = None if fresh else rec
        if keep and keep.since:
            f.since = min(f.since or keep.since, keep.since)
        nxt[f.id] = Record(topic=f.topic, what=f.what,
                           first_seen=keep.first_seen if keep else today,
                           last_told=keep.last_told if keep else today,
                           since=f.since, sources=f.sources | (keep.sources if keep else
                                                              frozenset()),
                           days=f.days | (keep.days if keep else frozenset()))
    unseen: list[Fault] = []
    back = [b for b in state.back
            if (today - date.fromisoformat(b["on"])).days <= BACK_KEPT_DAYS]
    declared = set(declared)
    for rid, rec in state.faults.items():
        if rid in nxt or rid in used:
            continue
        if rec.gone_on is not None:
            if (today - rec.last_told).days < REMIND_DAYS:
                nxt[rid] = rec                              # remembered, in case it flaps
        elif _authority(rec.sources) & blind or ("s3" in blind and rec.topic != "watch"):
            nxt[rid] = rec
            unseen.append(Fault(id=rid, topic=rec.topic, what=rec.what, affects="", where="",
                                since=rec.since, days=rec.days, sources=rec.sources))
        else:
            excused = rec.days and rec.days <= not_published.get(rec.topic, set())
            how = ("SEC did not publish those days" if excused else
                   "now a declared exception" if rid in declared else "cleared")
            back.append({"what": f"{how}: {rec.what}", "on": today.isoformat()})
            nxt[rid] = Record(**{**rec.__dict__, "gone_on": today})
    remind = any((today - nxt[f.id].last_told).days >= REMIND_DAYS for f in (*still, *unseen))
    d = Decision(new=new, open=still, unseen=unseen, back=back, remind=remind,
                 state=State(faults=nxt, back=back, not_published=not_published))
    if d.send:                                              # this email tells all of it
        for rec in (nxt[f.id] for f in (*new, *still, *unseen)):
            rec.last_told = today
        d.state.back = []
    return d


# --------------------------------------------------------------------------------------
# the email
# --------------------------------------------------------------------------------------
_RANK = ("blind:everything", "watch:state", "norun:", "dark:", "unreadable:", "hole:", "tail:",
         "run:", "blind:", "")


def _rank(f: Fault) -> tuple[int, str]:
    return next(i for i, p in enumerate(_RANK) if f.id.startswith(p)), f.id


def _title(f: Fault) -> str:
    """A few words for the subject line."""
    if f.id.startswith("dark:") and f.since:
        return f"{rules.plain_name(f.topic)}: dark since {f.since}"
    if f.id.startswith("hole:") and f.days:
        return f"{rules.plain_name(f.topic)}: a gap, {min(f.days)}" + (
            f" to {max(f.days)}" if len(f.days) > 1 else "")
    return f.what


def subject_of(d: Decision, drill: bool) -> str:
    """One ASCII line under SNS's 100 characters."""
    items = sorted(d.new or d.open + d.unseen, key=_rank)
    more = len(items) - 1
    tail = f" (+{more} more)" if more > 0 else ""
    head = "DRILL - ArchonDEX feeds: " if drill else (
        "ArchonDEX feeds: " if d.new else "ArchonDEX feeds, still open: ")
    body = _title(items[0]) if items else "nothing to report"
    body = " ".join(body.encode("ascii", "ignore").decode().split())
    room = 99 - len(head) - len(tail)
    return head + (body if len(body) <= room else body[:room - 3].rstrip() + "...") + tail


def _since(f: Fault) -> str:
    """Since when, where the sentence does not already say which days."""
    return f" First seen on {f.since}." if f.since and not f.days else ""


def _written_out(group: Sequence[Fault]) -> list[str]:
    """Faults about one feed: what each one is, then once what it affects and where to look."""
    return [*(f.what + _since(f) for f in group), f"  What it affects: {group[0].affects}",
            f"  Where to look: {group[0].where}",
            *(f"  Also: {a}" for f in group for a in f.also)]


def _by_topic(faults: Sequence[Fault]) -> list[list[Fault]]:
    groups: dict[str, list[Fault]] = {}
    for f in faults:
        groups.setdefault(f.topic, []).append(f)
    return list(groups.values())


def compose(d: Decision, drill: bool = False) -> str:
    """Plain text. The first line says what is wrong and since when."""
    new = sorted(d.new, key=_rank)
    old = sorted(d.open + d.unseen, key=_rank)
    unseen = {f.id for f in d.unseen}
    lead = new or old
    out: list[str] = []
    if drill:
        out += ["DRILL. This is a test of the feed-watch email. You need to do nothing.", "",
                "What a real message would say today:" if lead else
                "A real message would not be sent today: nothing is wrong.", ""]
    groups = _by_topic(lead)
    for i, group in enumerate(groups[:FULL_ITEMS]):
        out += ([""] if i else []) + _written_out(group)
    if brief := [f for g in groups[FULL_ITEMS:] for f in g]:
        out += ["", "More:"] + [f"- {f.what}" for f in brief]
    rest = old if new else []
    if rest:
        out += ["", "Still open, told before:"]
        out += [f"- {f.what} (first reported {d.state.faults[f.id].first_seen}"
                + ("; could not be checked today)" if f.id in unseen else ")") for f in rest]
    if d.back:
        out += ["", "No longer open:"] + [f"- {b['on']}: {b['what']}" for b in d.back]
    out += ["", f"This is the daily feed watch. It writes once when something new goes wrong, "
                f"then at most every {REMIND_DAYS} days while it lasts. An item that is known "
                f"and accepted belongs in config/feed_watch_known.json."]
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------------------------
# files
# --------------------------------------------------------------------------------------
def write_json(path: Path, doc: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(doc, indent=1) + "\n")
    os.replace(tmp, path)


def save_state(path: Path, doc: dict[str, Any], now: datetime) -> None:
    """Replace the state. One that cannot be read is renamed first, never overwritten."""
    if load_state(path)[1] is not None:
        os.replace(path, path.with_name(f"{path.name}.unreadable-{now:%Y%m%dT%H%M%S}"))
    write_json(path, doc)


def state_path(root: Optional[str]) -> Path:
    if root:
        return Path(root) / STATE_REL
    from scripts.janitor_nightly import CANON              # one state, whichever worktree runs
    return CANON / STATE_REL


def commit(out_dir: Path, path: Path, now: datetime) -> int:
    pending = out_dir / "pending_state.json"
    doc = json.loads(pending.read_text())                  # absent or torn: raise, rc 1
    State.from_json(doc)
    save_state(path, doc, now)
    os.replace(pending, out_dir / "committed_state.json")
    print(f"FEED-WATCH state saved to {STATE_REL}")
    return 0


# --------------------------------------------------------------------------------------
# one run
# --------------------------------------------------------------------------------------
def run(reader: Reader, now: datetime, state_file: Path, known_file: Path = KNOWN,
        sleep: Callable[[float], None] = time.sleep) -> tuple[Decision, list[str]]:
    """Look, compare, decide. Writes nothing. Returns (decision, log lines)."""
    today = now.astimezone().date()
    state, lost = load_state(state_file)
    known = load_known(known_file, today)
    remote = Remote(reader, sleep)
    seen = look(remote, now, known.holes, state.not_published)
    faults, notes = apply_known(seen.faults, known)
    if lost:
        faults.append(lost)
    blind = seen.blind | ({"s3"} if remote.nothing_answered else set())
    d = decide(faults, state, today, blind, seen.not_published, declared=known.active)
    log = [f"FEED-WATCH {today}: {len(d.new)} new, {len(d.open)} still open, "
           f"{len(d.unseen)} not checkable today, {len(d.back)} cleared; "
           f"{remote.asked - remote.failed} of {remote.asked} objects read; "
           f"last due session {rules.last_due_session(now)}"]
    log += [f"  NEW    {f.id} | {f.what}" for f in sorted(d.new, key=_rank)]
    log += [f"  OPEN   {f.id} | {f.what}" for f in sorted(d.open, key=_rank)]
    log += [f"  UNSEEN {f.id} | {f.what}" for f in d.unseen]
    log += [f"  BACK   {b['on']} {b['what']}" for b in d.back]
    log += [f"  note   {n}" for n in (*seen.notes, *notes)]
    log += [f"  not checked: {n} ({clean(why, 90)})" for n, why in rules.not_checked().items()]
    return d, log


def main(argv: Optional[Sequence[str]] = None, reader: Optional[Reader] = None,
         now: Optional[datetime] = None, sleep: Callable[[float], None] = time.sleep) -> int:
    ap = argparse.ArgumentParser(description="Prepare one email when an information feed "
                                             "goes dark or has a hole.")
    ap.add_argument("--out-dir", help="where subject.txt, message.txt and the pending state go")
    ap.add_argument("--state-root", help="root holding data/state (default: the canonical "
                                         "worktree)")
    ap.add_argument("--known", default=str(KNOWN), help="the declared exceptions")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--commit", action="store_true",
                      help="the last message was published: make its state the real one")
    mode.add_argument("--dry-run", action="store_true", help="print; write nothing")
    ap.add_argument("--drill", action="store_true",
                    help="prepare a labelled test message; never touch the state")
    args = ap.parse_args(argv)
    now = now or datetime.now(timezone.utc)
    path = state_path(args.state_root)
    if not args.dry_run and not args.out_dir:
        ap.error("--out-dir is required unless --dry-run")
    if args.commit:
        if args.drill:
            print("FEED-WATCH drill: there is no state to save")
            return 0
        return commit(Path(args.out_dir), path, now)
    if reader is None:
        from scripts.ledger_backup import read_remote
        reader = read_remote
    d, log = run(reader, now, path, Path(args.known), sleep)
    print("\n".join(log))
    subject, message = subject_of(d, args.drill), compose(d, args.drill)
    if args.dry_run:
        print(f"--- would {'send' if d.send or args.drill else 'NOT send'} ---\n"
              f"Subject: {subject}\n\n{message}")
        return 0
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    doc = d.state.to_json(now)
    if args.drill or d.send:
        (out / "subject.txt").write_text(subject + "\n")
        (out / "message.txt").write_text(message)
        if not args.drill:
            write_json(out / "pending_state.json", doc)
        return MESSAGE_READY
    save_state(path, doc, now)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
