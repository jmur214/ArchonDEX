# tests/test_damped_offense_retired_t425.py
"""T-425 — the `damped_offense_t298` live book is retired, not fed.

Evidence (read-only from S3, 2026-12-01): `paper_state/data/state/book_damped_offense.json`
holds 88 rows, 2026-07-29 .. 2026-12-01, every one "strategy stance unavailable → parked",
and both sides are null. The stance feed sat inside the driver's `trend_sleeve` branch
behind an `offense_sso` check that can never be true there, so it never ran, not even
while account 2 still traded `offense_sso`. The clock census counted each parked row as
the clock advancing; fleet_health failed every night on the parked streak.

These locks check three things: the book is out of every registry; nothing that remains
treats its absence (or its frozen S3 copy) as a fault; and the real daily driver still
records the four remaining books. The last is checked by EXECUTION, because the
live-books block is fail-open: a leftover reference to the retired spec would be
swallowed as one `LIVE-BOOK warn` line while every book silently stopped.
"""
from __future__ import annotations

import datetime as _dt
import json
import shutil
import types
from pathlib import Path

import pandas as pd

from paper_trader import live_books
from paper_trader.clock_census import EXEMPT, REGISTRY, run_census
from paper_trader.cloud_state import DURABLE_DIRS, DURABLE_PATHS

RETIRED_NAME = "damped_offense_t298"
RETIRED_REL = "data/state/book_damped_offense.json"
REMAINING = ("spy_null", "quality_satellite", "sleeve_tier_50k", "momentum_satellite")


# ---------------------------------------------------------------- the registries
def test_the_retired_book_is_out_of_every_registry():
    assert tuple(b.name for b in live_books.ALL_BOOKS) == REMAINING
    assert not hasattr(live_books, "DAMPED_OFFENSE")
    assert not hasattr(live_books, "_offense_weights")
    assert RETIRED_REL not in DURABLE_PATHS
    assert not any(RETIRED_REL.startswith(d.rstrip("/") + "/") for d in DURABLE_DIRS)
    assert RETIRED_REL not in EXEMPT, (
        "the retired book should be OUT of the durable set entirely, not exempted into "
        "it — its S3 object is frozen as the record (the T-355 precedent)")
    assert not [c.name for c in REGISTRY if RETIRED_REL in c.covers]
    assert "book_damped_offense_rolled" not in {c.name for c in REGISTRY}
    from scripts import fleet_health as fh
    assert Path(RETIRED_REL).name not in fh.BOOKS


def test_every_remaining_book_is_still_durable_and_clocked():
    """The retirement must not take a live book's persistence or clock with it."""
    clocked = {p for c in REGISTRY for p in c.covers}
    for spec in live_books.ALL_BOOKS:
        assert spec.state_path in DURABLE_PATHS, spec.name
        assert spec.state_path in clocked, spec.name


def _string_parts(tree) -> list:
    """Every string literal in a module, f-string pieces included (comments are not in
    the AST, so the retirement notes that name the feed do not count)."""
    import ast
    return [n.value for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)]


def test_the_driver_no_longer_builds_the_offense_stance_feed():
    """The removed feed wrote `_bpx[f"_offense_expo_{_t}"]`. Its only reader was the
    retired book, so if it comes back it is a dead write into the books' price dict,
    and nothing else would notice. Reading the driver's own source (AST)."""
    import ast
    src = (Path(_drv.__file__)).read_text()
    hits = [s for s in _string_parts(ast.parse(src)) if "_offense_expo_" in s]
    assert not hits, f"the retired offense stance feed is back in the driver: {hits}"


def test_no_swept_module_still_names_the_retired_path():
    """If code ever writes the path again, the durability census must see it as an
    UNREGISTERED WRITER. Today nothing in the swept venues names it at all."""
    from core.durability_census import scan_writers
    assert RETIRED_REL not in scan_writers()


# ---------------------------------------------------------------- the census
def _seed_census_root(root: Path, day: str) -> None:
    (root / "data/state").mkdir(parents=True, exist_ok=True)
    for spec in live_books.ALL_BOOKS:
        (root / spec.state_path).write_text(json.dumps({"days": [{"date": day}]}))


def test_the_census_neither_misses_nor_reports_the_retired_book(tmp_path):
    """Absent (the container never pulls it now) or present but frozen (a stray copy):
    either way the census names nothing about it, so no alarm fires."""
    day = "2026-12-02"
    _seed_census_root(tmp_path, day)
    absent = run_census(root=str(tmp_path), as_of=day)
    (tmp_path / RETIRED_REL).write_text(json.dumps(
        {"days": [{"date": "2026-12-01", "degraded": True,
                   "reason": "strategy stance unavailable → parked"}]}))
    frozen = run_census(root=str(tmp_path), as_of=day)
    for c in (absent, frozen):
        assert not [k for k in c["detail"] if "damped" in k]
        assert not [m for m in c["missed"] if "damped" in m["clock"]]
    assert absent["missed"] == frozen["missed"]
    for spec_clock in ("book_spy_null_rolled", "book_quality_sat_rolled",
                       "book_sleeve_tier_rolled", "book_momentum_sat_rolled"):
        assert absent["detail"][spec_clock]["status"] == "ADVANCED"


# ---------------------------------------------------------------- the driver (EXECUTION)
import scripts.run_paper_cloud_day as _drv  # noqa: E402
from paper_trader.paper_client import FakePaperClient as _FPC  # noqa: E402


class _Cloud:
    def __init__(self):
        self.cfg = types.SimpleNamespace(enabled=False, s3_root="LOCAL", prefix="x")

    def pull(self):
        return False

    def push(self):
        return True

    def emit_metrics(self, **kw):
        pass

    def pull_readonly_from(self, *a, **k):
        pass


def _drive_pulse(root: Path) -> list:
    """One real account-1 day through `main()`; returns every ticker list fetched."""
    today = _dt.date(2026, 12, 2)
    now = _dt.datetime(2026, 12, 2, 14, 45, tzinfo=_dt.timezone.utc)
    (root / "config").mkdir(parents=True, exist_ok=True)
    shutil.copy("config/substantially_identical.json",
                root / "config/substantially_identical.json")
    (root / "config/llm_settings.json").write_text(json.dumps(
        {"llm": {"kill_switch": False, "trading_kill_switch": False,
                 "monthly_budget_usd": 30.0, "max_output_tokens": 1500}}))
    # 400 bars: the trend overlay fails CLOSED on short history, so a short fixture
    # never reaches the books block.
    idx = pd.bdate_range(end=pd.Timestamp(today) - pd.Timedelta(days=1), periods=400)
    base = {"SPY": 600.0, "AGG": 98.0, "GLD": 420.0}
    series = {t: pd.Series([v * (1 + 0.0004 * i) for i in range(len(idx))], index=idx)
              for t, v in base.items()}
    fetched: list = []

    class _C(_FPC):
        def get_account(self):
            return {"equity": 100_000.0, "cash": 100_000.0, "status": "ACTIVE"}

        def list_positions(self):
            return []

        def fetch_daily_closes(self, tickers, lookback_days=400):
            fetched.append(sorted(tickers))
            return {t: series.get(t, pd.Series(
                [100.0 * (1 + 0.0004 * i) for i in range(len(idx))], index=idx))
                for t in tickers}

        def fetch_latest_prices(self, tickers):
            return {t: float(series[t].iloc[-1]) if t in series else 100.0
                    for t in tickers}

        def trading_days(self, start, end):
            return {today}

    _drv.main(["--allocator", "mean_variance", "--strategy", "trend_sleeve",
               "--sleeve-notional-cap", "10000"],
              now=now, client=_C(), cloud=_Cloud(), root=str(root))
    return fetched


def test_the_pulse_records_the_four_remaining_books_and_not_the_retired_one(tmp_path, capsys):
    fetched = _drive_pulse(tmp_path)
    out = capsys.readouterr().out
    assert "LIVE-BOOK warn" not in out, out[-3000:]
    for name in REMAINING:
        assert f"LIVE-BOOK[{name}]" in out, f"{name} not recorded\n" + out[-3000:]
    assert RETIRED_NAME not in out
    assert not (tmp_path / RETIRED_REL).exists()
    for spec in live_books.ALL_BOOKS:
        st = json.loads((tmp_path / spec.state_path).read_text())
        assert [d["date"] for d in st["days"]] == ["2026-12-02"], spec.name
    # SSO was in the books' fetch only for the retired book; nothing else asks for it.
    assert not [t for t in fetched if "SSO" in t], fetched
