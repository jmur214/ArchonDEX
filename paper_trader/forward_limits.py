# paper_trader/forward_limits.py
"""What a forward paper record's own written rules say about it now (T-450).

A pre-registration states when a forward test stops and when it is read. Written rules that
nothing evaluates are not rules: the analyst's broken news feed sat in 95 of 95 notes
because the check that would have caught it was never read. This module evaluates them from
the record's own rows, so the code and not a person decides that a limit was reached.

Pure functions of (rows, rules, today): no clock, no network, no file.

ROWS are the record, oldest first, one per trading session: ``{"date", "as_of", "book",
"bench"}``. ``as_of`` is the session the values belong to, ``date`` the day the row was
written, and ``book`` and ``bench`` both start at 1. A limit that was reached stays reached
even when the book later recovers.

RULES (any may be absent):
  * ``trail_points``           stop the first time the book is this many points behind;
  * ``trail_points_month_end`` stop when it is MORE than this many points behind at a month's
                               last session, from ``trail_after_months`` after the start;
  * ``peak_drawdown``          pause when the book is more than this share below its own
                               peak, until a date in ``drawdown_reviews`` (a person's). The
                               peak is then counted afresh from the review. A review that
                               reached the test late counts from the session in
                               ``reviews_seen``, never from before anyone could act on it.
"""
from __future__ import annotations

import calendar
import datetime as _dt
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

NOT_STARTED, RUNNING, PAUSED, STOPPED, ENDED = (
    "not_started", "running", "paused", "stopped", "ended")
_EPS = 1e-9
# a call that was paid for, or tried, and filed nothing. Not here: a day the desk was not
# asked (late, paused, budget, already filed, no run).
_VOIDED = ("invalid", "error:", "skipped:refusal", "skipped:loop_exhausted",
           "skipped:model_call_error", "skipped:attempts_exhausted")


@dataclass(frozen=True)
class Verdict:
    state: str
    why: str
    since: Optional[str] = None

    @property
    def may_spend(self) -> bool:
        """May a new paid call be made? Only while the test runs or has not begun."""
        return self.state in (NOT_STARTED, RUNNING)


def behind(row: Dict[str, Any]) -> float:
    """Points the book trails its benchmark by, since the start (negative = ahead)."""
    return 100.0 * (float(row["bench"]) - float(row["book"]))


def _date(day: Any) -> _dt.date:
    return _dt.date.fromisoformat(str(day)[:10])


def _add_months(day: str, n: int) -> str:
    """The same day ``n`` months later, or that month's last day when it has no such day."""
    d = _date(day)
    y, m = divmod(d.year * 12 + d.month - 1 + int(n), 12)
    return str(_dt.date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1])))


def month_end_rows(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The last row of every month that is over. A month is over once a row was WRITTEN in a
    later one: the current month is never judged early, and a finished one never late."""
    seen = [str(r.get("date") or r["as_of"])[:7] for r in rows[-1:]]
    nexts = [str(r["as_of"])[:7] for r in rows[1:]] + seen
    return [r for r, after in zip(rows, nexts) if str(r["as_of"])[:7] < after]


def pauses(rows: Sequence[Dict[str, Any]], rules: Dict[str, Any]
           ) -> List[Tuple[str, Optional[str]]]:
    """[(the session the limit was passed, the last session it held for or None)]."""
    limit = rules.get("peak_drawdown")
    if limit is None:
        return []
    reviews = [str(d)[:10] for d in rules.get("drawdown_reviews") or []]
    seen = rules.get("reviews_seen") or {}
    out: List[Tuple[str, Optional[str]]] = []
    peak, until = 0.0, ""
    for r in rows:
        day, book = str(r["as_of"])[:10], float(r["book"])
        if day <= until:                 # still paused; the last value before it resumes
            peak = book                  # is where the new peak starts
            continue
        peak = max(peak, book)
        if peak > 0 and 1.0 - book / peak > float(limit) + _EPS:
            end = min((max(d, seen.get(d, d)) for d in reviews if d >= day), default=None)
            out.append((day, end))
            if end is None:
                break
            peak, until = book, end
    return out


def judge(rows: Sequence[Dict[str, Any]], rules: Dict[str, Any], *, today: str,
          max_days: Optional[int] = None) -> Verdict:
    """The state of a forward test. The earliest limit reached wins; a stop outranks a
    pause, and a test past ``max_days`` has ended: its decision belongs to a person."""
    if not rows:
        return Verdict(NOT_STARTED, "no record yet")
    start = str(rows[0]["as_of"])[:10]
    stops: List[Verdict] = []
    limit = rules.get("trail_points")
    if limit is not None:
        hit = next((r for r in rows if behind(r) >= float(limit) - _EPS), None)
        if hit:
            stops.append(Verdict(STOPPED, f"{behind(hit):.1f} points behind its benchmark "
                                          f"(limit {limit})", str(hit["as_of"])[:10]))
    limit = rules.get("trail_points_month_end")
    if limit is not None:
        first = _add_months(start, int(rules.get("trail_after_months", 0)))
        hit = next((r for r in month_end_rows(rows)
                    if str(r["as_of"])[:10] >= first and behind(r) > float(limit) + _EPS),
                   None)
        if hit:
            stops.append(Verdict(STOPPED, f"{behind(hit):.1f} points behind its benchmark at a "
                                          f"month's end (limit {limit})", str(hit["as_of"])[:10]))
    if stops:
        return min(stops, key=lambda v: v.since or "")
    if max_days is not None and (_date(today) - _date(start)).days >= int(max_days):
        return Verdict(ENDED, f"the {max_days}-day window that began {start} is over; "
                              f"what happens next is a person's decision", str(today)[:10])
    open_pause = [since for since, until in pauses(rows, rules)
                  if until is None or until >= str(today)[:10]]
    if open_pause:
        return Verdict(PAUSED, f"more than {float(rules['peak_drawdown']):.0%} below its own "
                               f"peak; no new calls and no purchases until a person reviews it",
                       open_pause[0])
    return Verdict(RUNNING, f"running since {start}", start)


def reads_due(rows: Sequence[Dict[str, Any]], reads: Sequence[Dict[str, Any]], *,
              today: str) -> List[str]:
    """The scheduled reads whose date has come and that name no write-up in ``done``."""
    if not rows:
        return []
    age = (_date(today) - _date(rows[0]["as_of"])).days
    return [f"the {r['id']} read is due (day {r['after_days']}, now day {age}) and no write-up "
            f"is recorded" for r in reads if age >= int(r["after_days"]) and not r.get("done")]


def voided(call: Any) -> bool:
    """Was this call tried and did it file nothing?"""
    return str(call or "").startswith(_VOIDED)


def voided_share(rows: Sequence[Dict[str, Any]], window: int) -> Optional[float]:
    """Of the last ``window`` sessions, the share whose call was voided. None until the
    window is full."""
    last = list(rows)[-int(window):]
    if len(last) < int(window):
        return None
    return sum(voided(r.get("call")) for r in last) / len(last)
