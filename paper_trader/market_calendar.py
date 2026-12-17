# paper_trader/market_calendar.py
"""Trading-calendar + auction-window awareness for the paper loop (T-185).

Two host-independent concerns the persistent loop needs:
  1. **Trading-day awareness** — run only on trading days; skip
     weekends/holidays/early-closes (don't fire-and-error on a closed
     day). Backed by Alpaca's calendar API when a client is supplied,
     with a deterministic offline fallback (``core.nyse_calendar``, the
     exchange's closures BY RULE) so tests + offline runs still work. Until
     T-448 the fallback was a typed list for 2026 only: from 2027-01-01 it
     would have called New Year's Day a trading day.
  2. **Auction submission windows** — the T-169 live finding: Alpaca
     accepts an **OPG** order only in the **7:00pm (prev day) → 9:28am
     ET** window (code 40310000 otherwise), and **CLS** before
     **15:50 ET**. The scheduler gates submission on these.

All times are America/New_York. Pure/deterministic given an injected
`now_et`; never raises (calendar fetch failure → fallback).
"""
from __future__ import annotations

from datetime import date as _date, datetime, time
from typing import Dict, Optional, Set, Tuple
from zoneinfo import ZoneInfo

from core.nyse_calendar import is_session

ET = ZoneInfo("America/New_York")

OPG_OPEN = time(19, 0)        # 7:00pm prev day
OPG_CLOSE = time(9, 28)       # 9:28am
CLS_CUTOFF = time(15, 50)     # 3:50pm
REGULAR_OPEN = time(9, 30)    # 9:30am ET regular-session open
REGULAR_CLOSE = time(16, 0)   # 4:00pm ET close


def now_et() -> datetime:
    return datetime.now(ET)


class MarketCalendar:
    def __init__(self, client=None, holidays: Optional[Set[_date]] = None):
        """`client`: an AlpacaPaperClient (or anything exposing
        ``trading_days(start, end)`` → set[date]). None ⇒ offline
        fallback. `holidays`: override the fallback holiday set (tests)."""
        self.client = client
        self._holidays = holidays
        self._trading_day_cache: Dict[Tuple[int, int], Set[_date]] = {}

    # ------------------------------------------------------------------ #
    def is_trading_day(self, d: Optional[_date] = None) -> bool:
        d = d or now_et().date()
        # Live: ask the broker calendar (authoritative). Never raise.
        if self.client is not None:
            try:
                days = self._broker_trading_days(d)
                if days is not None:
                    return d in days
            except Exception:
                pass
        # Offline fallback: weekday and not a scheduled holiday.
        if self._holidays is not None:
            return d.weekday() < 5 and d not in self._holidays
        return is_session(d)

    def _broker_trading_days(self, around: _date) -> Optional[Set[_date]]:
        """The broker's trading days for ``around``'s month, fetched once per month asked
        about. T-448: ONE month (the first asked, so today's) used to be cached and used for
        every date, so any day of an earlier month was "not a trading day". The no-trades
        alarm counts sessions back to the last order: on 2026-12-16 it read 12 for account 2,
        whose last order was 22 sessions earlier, and stayed silent past its limit of 20."""
        key = (around.year, around.month)
        if key not in self._trading_day_cache:
            fn = getattr(self.client, "trading_days", None)
            if fn is None:
                return None
            start = around.replace(day=1)
            end = _date(around.year + (around.month == 12), around.month % 12 + 1, 1)
            self._trading_day_cache[key] = set(fn(start.isoformat(), end.isoformat()))
        return self._trading_day_cache[key]

    # ------------------------------ windows --------------------------- #
    def is_opg_window(self, now: Optional[datetime] = None) -> bool:
        """True iff submitting an OPG order is currently allowed
        (7:00pm prev → 9:28am ET). Spans midnight."""
        t = (now or now_et()).astimezone(ET).time()
        return t >= OPG_OPEN or t < OPG_CLOSE

    def is_cls_window(self, now: Optional[datetime] = None) -> bool:
        """True iff submitting a CLS order is currently allowed (before
        15:50 ET on a trading day)."""
        t = (now or now_et()).astimezone(ET).time()
        return t < CLS_CUTOFF

    def is_market_open(self, now: Optional[datetime] = None) -> bool:
        """True iff the REGULAR session is open now — the submit gate for a
        market DAY order (T-238 Option A: Alpaca PAPER fills DAY orders but
        expires OPG auction orders, so the paper sleeve trades DAY post-open).
        Prefers the broker clock when the client exposes one (authoritative for
        early closes); else a deterministic offline fallback (trading day +
        9:30–16:00 ET). Never raises."""
        now = now or now_et()
        clk = getattr(self.client, "get_clock", None)
        if clk is not None:
            try:
                v = getattr(clk(), "is_open", None)
                if v is not None:
                    return bool(v)
            except Exception:
                pass
        et = now.astimezone(ET)
        return (self.is_trading_day(et.date())
                and REGULAR_OPEN <= et.time() < REGULAR_CLOSE)

    def auction_window_open(self, tif: str, now: Optional[datetime] = None) -> bool:
        tif = str(tif).lower()
        if tif == "opg":
            return self.is_opg_window(now)
        if tif == "cls":
            return self.is_cls_window(now)
        if tif == "day":
            return self.is_market_open(now)   # DAY fills in the regular session
        return True   # other TIFs unrestricted

    def window_reason(self, tif: str, now: Optional[datetime] = None) -> str:
        t = (now or now_et()).astimezone(ET)
        if str(tif).lower() == "opg":
            return (f"OPG window is 7:00pm–9:28am ET; now {t:%H:%M} ET → "
                    f"{'OPEN' if self.is_opg_window(now) else 'CLOSED (defer to window)'}")
        if str(tif).lower() == "cls":
            return (f"CLS cutoff 15:50 ET; now {t:%H:%M} ET → "
                    f"{'OPEN' if self.is_cls_window(now) else 'CLOSED'}")
        if str(tif).lower() == "day":
            return (f"DAY fills in the regular session 9:30–16:00 ET; now "
                    f"{t:%H:%M} ET → {'OPEN' if self.is_market_open(now) else 'CLOSED (defer)'}")
        return "no window restriction"
