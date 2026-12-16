"""T-435: the test suite froze the laptop it runs on (2026-12-02 and 2026-12-14, 03:07).

Three locks:
  * a test never reads the checkout's real news archive (540 MB on disk, ~3 GB in memory);
  * the foundry's market-wide features cut their price panel by position, never by copying it;
  * a suite that outgrows its memory ceiling stops itself and names the running test.
"""
from __future__ import annotations

import datetime as dt
import os
import pathlib
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from core.feature_foundry.sources.local_ohlcv import rows_at_or_before
from intelligence import news_panel

REPO = Path(__file__).resolve().parents[1]
LIVE_CONFTEST = REPO / "tests" / "conftest.py"


# ── the real news archive ──────────────────────────────────────────────────────────────
@pytest.fixture
def archive_untouchable(monkeypatch):
    """Any listing of the checkout's archive raises. A worktree has no archive, so reading it
    there would pass silently; this makes the attempt itself the failure."""
    real = pathlib.Path.glob

    def glob(self, pattern, **kw):
        if self == news_panel.ROOT / news_panel.PANEL_REL:
            raise AssertionError("a test read the checkout's real news archive")
        return real(self, pattern, **kw)
    monkeypatch.setattr(pathlib.Path, "glob", glob)


def test_the_real_archive_is_never_read(archive_untouchable):
    got = news_panel.load_panel(as_of=dt.date(2026, 9, 16))
    assert got.empty and list(got.columns) == news_panel.SCHEMA


def test_the_spy_does_see_the_unguarded_loader(archive_untouchable):
    with pytest.raises(AssertionError, match="real news archive"):
        news_panel.load_panel.__wrapped__(as_of=dt.date(2026, 9, 16))


def test_the_analysts_note_sections_never_read_it(archive_untouchable):
    from intelligence.analyst import context_builder as cb
    as_of = dt.date(2026, 9, 16)
    for section in (cb._news_section(as_of, ["SPY"]), cb._market_tape_section(as_of)):
        assert section["reason"] == "empty_panel"          # not `news_error:` / `tape_error:`


@pytest.fixture(scope="module")
def read_from_a_module_fixture():
    return news_panel.load_panel


def test_the_guard_is_up_before_a_module_scoped_fixture(read_from_a_module_fixture):
    assert hasattr(read_from_a_module_fixture, "__wrapped__")


def test_a_test_with_its_own_panel_gets_the_real_loader(tmp_path, monkeypatch):
    row = {c: "" for c in news_panel.SCHEMA}
    days = ["2026-09-14", "2026-09-15", "2026-09-16"]
    pd.DataFrame([{**row, "article_id": d, "created_at": pd.Timestamp(d, tz="UTC")}
                  for d in days]).to_parquet(tmp_path / "news_202609.parquet", index=False)
    monkeypatch.setattr(news_panel, "PANEL_DIR", tmp_path)
    got = news_panel.load_panel(as_of=dt.date(2026, 9, 16))
    assert list(got["article_id"]) == days[:2]


# ── the price panel is cut, not copied ─────────────────────────────────────────────────
def _panel(dates) -> pd.DataFrame:
    rng = np.random.default_rng(3)
    vals = 50 + rng.normal(0, 1, (len(dates), 6)).cumsum(axis=0)
    vals[5, 2] = np.nan
    return pd.DataFrame(vals, index=dates, columns=list("ABCDEF"))


DATES = [d.date() for d in pd.bdate_range("2024-01-02", periods=90)]


def test_a_sorted_panel_is_cut_without_a_copy():
    panel = _panel(DATES)
    cut = rows_at_or_before(panel, DATES[70])
    assert np.shares_memory(cut.to_numpy(), panel.to_numpy())
    assert not np.shares_memory(panel.loc[panel.index <= DATES[70]].to_numpy(), panel.to_numpy())


@pytest.mark.parametrize("order", ["sorted", "repeated", "unsorted"])
def test_the_cut_holds_the_same_rows_as_the_mask(order):
    dates = {"sorted": DATES, "repeated": sorted(DATES + DATES[10:14]),
             "unsorted": DATES[40:] + DATES[:40]}[order]
    panel = _panel(dates)
    asks = [DATES[0] - dt.timedelta(days=1), *DATES, DATES[4] + dt.timedelta(days=1),
            DATES[-1] + dt.timedelta(days=9)]
    for d in asks:
        pd.testing.assert_frame_equal(rows_at_or_before(panel, d), panel.loc[panel.index <= d])


@pytest.mark.parametrize("name, build", [("dispersion_60d", "_compute_dispersion"),
                                         ("correlation_average_60d", "_compute_avg_correlation")])
def test_the_market_wide_features_do_not_copy_their_panel(name, build, monkeypatch):
    import importlib
    import core.feature_foundry.features  # noqa: F401 — registers the features
    mod = importlib.import_module(f"core.feature_foundry.features.{name}")
    seen = []
    real = mod.rows_at_or_before
    monkeypatch.setattr(mod, "_ensure_panel_loaded", lambda: _panel(DATES))
    monkeypatch.setattr(mod, "rows_at_or_before", lambda p, d: seen.append(d) or real(p, d))
    assert getattr(mod, build)(DATES[80]) is not None and seen == [DATES[80]]


# ── the memory ceiling ─────────────────────────────────────────────────────────────────
HOG = '''
import time
def test_before(): pass
def test_hog():
    held = bytearray(300 * 2**20)
    held[::4096] = b"x" * len(held[::4096])
    time.sleep(8)
def test_after(): pass
'''


@pytest.fixture
def layout(tmp_path) -> Path:
    (tmp_path / "tests").mkdir()
    shutil.copy(LIVE_CONFTEST, tmp_path / "tests" / "conftest.py")
    (tmp_path / "tests" / "test_planted.py").write_text(HOG)
    return tmp_path


def _pytest(layout: Path, ceiling: str) -> "subprocess.CompletedProcess[str]":
    env = {**os.environ, "ARCHONDEX_SUITE_MEM_MB": ceiling}
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"],
                          cwd=layout, env=env, capture_output=True, text=True, timeout=120)


def test_past_the_ceiling_the_run_stops_and_names_the_test(layout):
    r = _pytest(layout, "250")
    assert r.returncode == 70, r.stdout + r.stderr
    from scripts.janitor_nightly import forensic_lines
    named = forensic_lines(r.stdout + r.stderr)
    assert len(named) == 1 and named[0].startswith("FAILED tests/test_planted.py::test_hog - memory")
    assert "passed" not in r.stdout                        # it never claims a finished run


def test_under_the_ceiling_the_run_is_untouched(layout):
    r = _pytest(layout, "4000")
    assert r.returncode == 0 and "3 passed" in r.stdout, r.stdout + r.stderr


def test_the_default_ceiling_is_half_the_machine(monkeypatch):
    import conftest
    monkeypatch.delenv("ARCHONDEX_SUITE_MEM_MB", raising=False)
    total = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 2**20
    assert conftest._memory_ceiling_mb() == pytest.approx(total / 2)
    assert conftest._footprint_mb() > 20
