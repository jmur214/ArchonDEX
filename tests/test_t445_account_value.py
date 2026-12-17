"""T-445: an impossible number from the broker stops the run; it never becomes a trade.

The broker client reads a missing account value as 0.0. Every target sized on 0 is 0 shares, so
each constructor staged a sale of everything held, with nothing marked degraded. And the price
adjustment for International Paper's 2026-12-07 spin-off made every earlier close negative.
"""
from __future__ import annotations

import contextlib
import io
import json

import pandas as pd
import pytest

import scripts.run_paper_cloud_day as drv
from paper_trader.offense_sso_constructor import OffenseSSOConstructor
from paper_trader.sleeve_btc_constructor import SleeveBtcConstructor
from tests import test_daily_run_writes_under_its_root_2026_11_19 as daily
from tests.test_paper_fleet_driver_t288 import _closes, _FakeData, _om_cfg

BAD = [0.0, -5.0, None, "", "n/a", float("nan"), float("inf")]
BOOKS = [(OffenseSSOConstructor, ("SPY", "SSO", "AGG", "GLD"), {"SSO": 110}),
         (SleeveBtcConstructor, ("SPY", "AGG", "GLD", "IBIT"), {"SPY": 10, "AGG": 30, "GLD": 9, "IBIT": 8})]


def _family(tmp_path, book, equity):
    constructor, universe, held = book
    closes, today = _closes()
    om, cfg = _om_cfg(tmp_path)
    out = drv._run_family_strategy(
        constructor=constructor(tif="day"), fetch_universe=universe, tracking_universe=universe,
        client=_FakeData(closes, equity=equity), om=om, cfg=cfg, today=today,
        broker_positions=held, cap=10_000.0)
    return out[2], out[5], out[6]


@pytest.mark.parametrize("book", BOOKS, ids=["offense", "btc"])
@pytest.mark.parametrize("equity", BAD, ids=repr)
def test_a_family_book_halts_and_stages_nothing(tmp_path, book, equity):
    with pytest.raises(drv._FailClosed) as halt:
        _family(tmp_path, book, equity)
    assert halt.value.code == 71 and "account value is unusable" in halt.value.msg
    journal = tmp_path / "o.jsonl"
    assert not journal.exists() or journal.read_text() == ""


def test_a_missing_key_halts_too():
    class _NoKey:
        def get_account(self):
            return {"cash": 5.0}
    with pytest.raises(drv._FailClosed):
        drv._account_value_or_halt(_NoKey())


@pytest.mark.parametrize("equity,sized", [(100_000.0, 10_000.0), ("9876.5", 9_876.5), (0.01, 0.01)])
def test_a_readable_value_is_used_unchanged(tmp_path, equity, sized):
    _, sizing, read = _family(tmp_path, BOOKS[0], equity)
    assert (sizing, read) == (sized, float(equity))


class _Account:
    """One account's real main(), offline. Account 1 sizes inline, the others on the family path."""

    def __init__(self, root, monkeypatch, strategy="trend_sleeve"):
        self.strategy = strategy
        self.root, self.client, self.cloud = root, daily._client(), daily._Cloud()
        self.value = {"equity": 100_000.0, "cash": 100_000.0, "status": "ACTIVE"}
        self.client.get_account = lambda: dict(self.value)
        self.metrics, self.err, self.out = [], io.StringIO(), io.StringIO()
        self.cloud.emit_metrics = lambda **kw: self.metrics.append(kw)
        daily._hermetic(monkeypatch)
        daily._seed(root)
        assert self.run() == 70 and self.staged() == []     # a first run only seeds the price marks

    def run(self) -> int:
        self.metrics.clear()
        with contextlib.redirect_stderr(self.err), contextlib.redirect_stdout(self.out):
            return drv.main(["--allocator", "mean_variance", "--strategy", self.strategy,
                             "--sleeve-notional-cap", "10000"],
                            now=daily.NOW, client=self.client, cloud=self.cloud, root=str(self.root))

    def lose_the_value_after_the_orders(self, monkeypatch) -> None:
        cycle = drv.PaperScheduler.run_trading_day

        def _then_lost(scheduler, *a, **k):
            out = cycle(scheduler, *a, **k)
            self.value["equity"] = 0.0
            return out
        monkeypatch.setattr(drv.PaperScheduler, "run_trading_day", _then_lost)

    def staged(self) -> list[str]:
        """The order journal. Sending itself waits for market hours on the real clock."""
        journal = self.root / "data/paper_state/orders.jsonl"
        rows = journal.read_text().splitlines() if journal.exists() else []
        return sorted({json.loads(row)["ticker"] for row in rows})

    def tracked(self) -> str:
        return (self.root / "data/state/sleeve_tracking.json").read_text()


def test_account_1_halts_and_stages_nothing(tmp_path, monkeypatch):
    acct = _Account(tmp_path, monkeypatch)
    acct.value["equity"] = 0.0
    assert acct.run() == 71 and acct.staged() == []
    assert acct.metrics == [{"happened": True, "canonical": False}]
    assert "account value is unusable" in acct.err.getvalue()


def test_account_1_trades_on_a_readable_value(tmp_path, monkeypatch):
    acct = _Account(tmp_path, monkeypatch)
    acct.value["equity"] = 123_456.0
    assert acct.run() == 0 and acct.staged() == ["AGG", "GLD", "SPY"]
    assert "123456" in acct.tracked()           # the tracker does write on this path


def test_a_value_lost_after_the_orders_does_not_reach_the_record_or_the_analyst(tmp_path, monkeypatch):
    import paper_trader.intel_pulse as ip
    acct, seen = _Account(tmp_path, monkeypatch), []
    acct.value["equity"] = 123_456.0
    pulse = ip.run_intel_pulse
    acct.lose_the_value_after_the_orders(monkeypatch)
    monkeypatch.setattr(ip, "run_intel_pulse",
                        lambda *a, **k: (seen.append(k["portfolios"]["sleeve"]), pulse(*a, **k))[1])
    acct.client.list_positions = lambda: [{"symbol": "SPY", "qty": 4, "avg_entry_price": 600.0}]
    acct.run()
    point = json.loads(acct.tracked())
    assert point["points"][-1]["sleeve_equity"] == 123_456.0
    assert "recording $123,456.00, read before them" in acct.out.getvalue()
    assert len(seen) == 1 and 0.0 < seen[0]["SPY"] < 0.05       # about 4 x $700 of $123,456


@pytest.mark.parametrize("after,recorded", [(0.0, 500.0), (float("nan"), 500.0), (510.0, 510.0)])
def test_the_value_a_tracker_records(after, recorded):
    class _Broker:
        def get_account(self):
            return {"equity": after}
    assert drv._account_value_after_orders(_Broker(), 500.0) == recorded


def test_accounts_2_and_3_record_the_value_read_before_the_orders(tmp_path, monkeypatch):
    acct = _Account(tmp_path, monkeypatch, strategy="sleeve_btc")
    acct.value["equity"] = 123_456.0
    acct.lose_the_value_after_the_orders(monkeypatch)
    acct.run()
    point = json.loads((tmp_path / "data/state/sleeve_btc_tracking.json").read_text())["points"][-1]
    assert 123_456.0 in point.values() and 0.0 not in (point.get("equity"), point.get("sleeve_equity"))


def _client_returning(series: dict):
    """The real AlpacaPaperClient.fetch_daily_closes on a fake data service."""
    from paper_trader.paper_client import AlpacaPaperClient
    days = pd.date_range("2026-12-03", periods=3, freq="D", tz="UTC")
    frame = pd.concat({t: pd.DataFrame({"close": v}, index=days) for t, v in series.items()})

    class _Service:
        def get_stock_bars(self, request):
            return type("Bars", (), {"df": frame})()
    client = AlpacaPaperClient.__new__(AlpacaPaperClient)
    client._data_client = _Service()
    return client


@pytest.mark.parametrize("bad", [-42.75, 0.0, float("nan"), float("inf")], ids=repr)
def test_a_series_with_an_impossible_price_is_refused_and_named(bad, capsys):
    got = _client_returning({"IP": [bad, 32.05, 31.0], "SPY": [600.0, 601.0, 602.0]}) \
        .fetch_daily_closes(["IP", "SPY"])
    assert list(got) == ["SPY"] and list(got["SPY"]) == [600.0, 601.0, 602.0]
    assert f"IP refused — 1 of 3 closes are not positive numbers (first {bad} on 2026-12-03)" in capsys.readouterr().err


def test_a_traded_asset_with_an_impossible_price_halts_the_run(tmp_path):
    closes, today = _closes()
    closes = {t: s for t, s in closes.items() if t != "SSO"}        # what the fetch now returns
    om, cfg = _om_cfg(tmp_path)
    constructor, universe, held = BOOKS[0]
    with pytest.raises(drv._FailClosed) as halt:
        drv._run_family_strategy(
            constructor=constructor(tif="day"), fetch_universe=universe, tracking_universe=universe,
            client=_FakeData(closes), om=om, cfg=cfg, today=today, broker_positions=held, cap=10_000.0)
    assert halt.value.code == 68
