"""No test can fetch fundamentals from the real provider into the cache (T-449).

Outside a canonical or hermetic run, `DataManager.fetch_historical_fundamentals` answers a cache MISS
by asking Yahoo and WRITING the reply into the pinned scope. On 2026-10-22 a test run did that to the
canonical cache twice (`AAPL_fundamentals.parquet`). The session guard in conftest reports such a
write after the fact; this fixture stops the fetch. The real provider's first read is replaced by a
raise, so a regression fails here instead of reaching the network. (Blocking Python sockets does NOT
do that: yfinance fetches through curl_cffi, which never touches the `socket` module.)
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from engines.data_manager import data_manager as dmmod
from tests.test_fundamentals_miss_refusal_2026_10_15 import _FakeTicker, _dm

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _an_ordinary_test(monkeypatch):
    """Neither the canonical nor the hermetic switch is set: the state most tests run in."""
    monkeypatch.delenv(dmmod.REFUSE_YFINANCE_ENV, raising=False)
    monkeypatch.delenv("ARCHONDEX_HERMETIC", raising=False)
    dmmod.reset_fundamentals_log()
    yield
    dmmod.reset_fundamentals_log()


def test_a_miss_is_blocked_before_the_real_provider(tmp_path, monkeypatch):
    def asked(self):
        raise OSError("the real provider was asked")
    monkeypatch.setattr(dmmod.yf.Ticker, "quarterly_income_stmt", property(asked))
    dm = _dm(tmp_path)
    assert dm.fetch_historical_fundamentals("AAPL").empty
    dm.prefetch_fundamentals(["MSFT"])
    s = dmmod.fundamentals_miss_summary()
    assert s["blocked"] == ["AAPL", "MSFT"], s                   # blocked, not "asked and got nothing"
    assert list((dm.cache_dir / "parquet").iterdir()) == []


def test_a_test_that_brings_its_own_provider_still_drives_the_real_path(tmp_path, monkeypatch):
    monkeypatch.setattr(dmmod.yf, "Ticker", _FakeTicker)
    dm = _dm(tmp_path)
    assert not dm.fetch_historical_fundamentals("FAKE").empty
    assert dm._fundamentals_cache_path("FAKE").exists()


def test_production_is_untouched():
    """The fixture is a test-side patch: a plain process keeps the un-patched gate."""
    code = ("import core.hermetic as h; "
            "print(h.hermetic_block('data_manager.fetch_historical_fundamentals', 'AAPL'))")
    env = {k: v for k, v in os.environ.items() if k != "ARCHONDEX_HERMETIC"}
    out = subprocess.run([sys.executable, "-c", code], cwd=REPO, env=env, capture_output=True, text=True)
    assert out.stdout.strip() == "False", out.stderr
