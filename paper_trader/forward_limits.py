# paper_trader/forward_limits.py
"""What a forward paper record's own written rules say about it now (T-450).

A pre-registration states when a forward test stops and when it is read. Written rules that
nothing evaluates are not rules: the analyst's broken news feed sat in 95 of 95 notes
because the check that would have caught it was never read. This module evaluates them from
the record's own rows, so the code and not a person decides that a limit was reached.

Pure functions of (rows, rules, today): no clock, no network, no file.

ROWS are the record, oldest first: ``{"date", "as_of", "book", "bench"}``, where ``book``
and ``bench`` are values that both start at 1. They are append-only, so a limit that was
reached stays reached even when the book later recovers.

RULES (any may be absent):
  * ``trail_points``           stop the first time the book is this many points behind;
  * ``trail_points_month_end`` stop when it is MORE than this many points behind at a month's
                               last row, once ``trail_after_days`` have passed;
  * ``peak_drawdown``          pause when the book is more than this share below its own
                               peak, until a person writes ``drawdown_reviewed`` (a date).
"""
from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence

NOT_STARTED, RUNNING, PAUSED, STOPPED, ENDED = (
    "not_started", "running", "paused", "stopped", "ended")
_EPS = 1e-9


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


def _days(a: str, b: str) -> int:
    return (_dt.date.fromisoformat(str(b)[:10]) - _dt.date.fromisoformat(str(a)[:10])).days


def month_end_rows(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The last row of every month that is over: a month counts as over once a later row
    belongs to the next one. The current month is never judged early."""
    return [a for a, b in zip(rows, rows[1:]) if str(a["as_of"])[:7] != str(b["as_of"])[:7]]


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
        after = int(rules.get("trail_after_days", 0))
        hit = next((r for r in month_end_rows(rows)
                    if _days(start, r["as_of"]) > after and behind(r) > float(limit) + _EPS),
                   None)
        if hit:
            stops.append(Verdict(STOPPED, f"{behind(hit):.1f} points behind its benchmark at a "
                                          f"month's end (limit {limit})", str(hit["as_of"])[:10]))
    if stops:
        return min(stops, key=lambda v: v.since or "")
    if max_days is not None and _days(start, today) >= int(max_days):
        return Verdict(ENDED, f"the {max_days}-day window that began {start} is over; "
                              f"what happens next is a person's decision", str(today)[:10])
    limit = rules.get("peak_drawdown")
    if limit is not None:
        reviewed = str(rules.get("drawdown_reviewed") or "")[:10]
        peak = 0.0
        for r in rows:
            peak = max(peak, float(r["book"]))
            fall = 1.0 - float(r["book"]) / peak if peak > 0 else 0.0
            if fall > float(limit) + _EPS and str(r["as_of"])[:10] > reviewed:
                return Verdict(PAUSED, f"{fall:.0%} below its own peak (limit "
                                       f"{float(limit):.0%}); no new calls until a person "
                                       f"reviews it", str(r["as_of"])[:10])
    return Verdict(RUNNING, f"running since {start}", start)


def reads_due(rows: Sequence[Dict[str, Any]], reads: Sequence[Dict[str, Any]], *,
              today: str) -> List[str]:
    """The scheduled reads whose date has come and that name no write-up in ``done``."""
    if not rows:
        return []
    age = _days(str(rows[0]["as_of"]), today)
    return [f"the {r['id']} read is due (day {r['after_days']}, now day {age}) and no write-up "
            f"is recorded" for r in reads if age >= int(r["after_days"]) and not r.get("done")]


def voided_share(rows: Sequence[Dict[str, Any]], window: int) -> Optional[float]:
    """Of the last ``window`` rows, the share whose call was made and filed nothing. None
    until the window is full."""
    last = list(rows)[-int(window):]
    if len(last) < int(window):
        return None
    return sum(1 for r in last if str(r.get("call", "")).startswith("invalid")) / len(last)
