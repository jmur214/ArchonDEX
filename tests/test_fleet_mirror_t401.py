# tests/test_fleet_mirror_t401.py
"""T-401 — the fleet mirror's cap and its day_change, locked by EXECUTING main().

(1) The mirror measured against the BASE cap (`args.sleeve_notional_cap`) while
    the deploy candidate SIZES off the contribution-grown cap (`deploy_cap`,
    $10,000 + $583 per whole month since 2026-09-11). total_change therefore read
    every contribution as performance. The reset runbook's finding F9 / R8.
(2) day_change was null on every slice ever written: the block called
    `json.loads` without importing `json`, inside `except Exception: _prev =
    None`, so the NameError was swallowed on every run.

Every driver test here runs `scripts.run_paper_cloud_day.main` end to end on a
fake broker and a tmp root; nothing reads production code as text. The one
static test asks the COMPILER's symbol table, not a regex, for names a function
reads that nothing defines — the class (2) belongs to.
"""
from __future__ import annotations

import builtins
import datetime as dt
import json
import shutil
import symtable
import types
from functools import partial
from pathlib import Path
from unittest import mock

import pandas as pd
import pytest

import scripts.run_paper_cloud_day as drv
from paper_trader.fleet_mirror import SLICE_REL, build_slice, read_prev_slice
from paper_trader.paper_client import FakePaperClient

REPO = Path(__file__).resolve().parents[1]


# =========================================================================== #
# 0. the reader and the arithmetic, pure
# =========================================================================== #
def _write_prev(root: Path, payload) -> Path:
    p = root / SLICE_REL
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(payload if isinstance(payload, str) else json.dumps(payload))
    return p


def test_reader_returns_the_previous_sessions_values(tmp_path):
    _write_prev(tmp_path, {"run_date": "2026-11-16", "tier_equity": 9_950.25,
                           "tier_cap": 10_583.0})
    prev = read_prev_slice(str(tmp_path), "2026-11-17")
    assert (prev.tier_equity, prev.tier_cap, prev.run_date, prev.reason) == \
           (9_950.25, 10_583.0, "2026-11-16", None)


@pytest.mark.parametrize("payload, needle", [
    (None, "no previous slice"),
    ("{not json", "unreadable (JSONDecodeError"),
    ("[1, 2]", "not a JSON object"),
    ({"tier_equity": 9_000.0}, "no run_date"),
    ({"run_date": "2026-11-17", "tier_equity": 9_000.0}, "a re-run"),
    ({"run_date": "2026-11-16", "tier_equity": None,
      "tier_equity_unknown_reason": "no price for VOO"}, "no price for VOO"),
    ({"run_date": "2026-11-16", "tier_equity": "9000"}, "has no tier_equity"),
], ids=["absent", "bad-json", "not-object", "no-date", "same-day", "null", "string"])
def test_reader_names_every_way_the_value_can_be_absent(tmp_path, payload, needle):
    if payload is not None:
        _write_prev(tmp_path, payload)
    prev = read_prev_slice(str(tmp_path), "2026-11-17")
    assert prev.tier_equity is None
    assert needle in prev.reason, prev.reason


def test_reader_lets_a_code_error_through_rather_than_nulling_it(tmp_path, monkeypatch):
    """The class (2) belongs to: a bug inside the read must not become a null."""
    _write_prev(tmp_path, {"run_date": "2026-11-16", "tier_equity": 1.0})
    import paper_trader.fleet_mirror as fm

    def _bug(_s):
        raise NameError("name 'json' is not defined")
    monkeypatch.setattr(fm.json, "loads", _bug)
    with pytest.raises(NameError):
        fm.read_prev_slice(str(tmp_path), "2026-11-17")


_BASE = dict(account_id="deploy_candidate", strategy="deploy_candidate",
             run_date="2026-11-11", as_of="2026-11-11T14:51:00+00:00", canonical=True,
             positions={}, closes={}, tier_cap=11_166.0)


def test_day_change_excludes_a_contribution_step():
    """Flat across a contribution: tier_equity steps 10,583 → 11,166 with the cap.
    That is capital arriving, not a day's gain."""
    s = build_slice(**_BASE, prev_tier_equity=10_583.0, prev_tier_cap=10_583.0)
    assert s["tier_equity"] == 11_166.0
    assert s["day_change"] == 0.0
    assert s["day_change_excludes_cap_step"] == 583.0


def test_day_change_without_a_cap_step_is_the_plain_difference():
    s = build_slice(**{**_BASE, "tier_cap": 10_000.0}, prev_tier_equity=9_900.0,
                    prev_tier_cap=10_000.0)
    assert s["day_change"] == 100.0 and "day_change_excludes_cap_step" not in s


def test_a_null_day_change_always_says_why():
    s = build_slice(**_BASE, prev_unavailable_reason="no previous slice at X")
    assert s["day_change"] is None
    assert s["day_change_unknown_reason"] == "no previous slice at X"
    gone = build_slice(**_BASE, prev_tier_equity=11_000.0, prev_tier_cap=None)
    assert gone["day_change"] is None and "cap changed" in gone["day_change_unknown_reason"]


# =========================================================================== #
# 1. the driver — account 1's path (trend_sleeve, no contributed cap)
# =========================================================================== #
class _Cloud:
    def __init__(self) -> None:
        self.cfg = types.SimpleNamespace(enabled=False, s3_root="LOCAL", prefix="x")

    def pull(self) -> bool:
        return False

    def push(self) -> bool:
        return True

    def emit_metrics(self, **kw) -> None:
        pass

    def pull_readonly_from(self, *a, **k) -> None:
        return None


def _base_root(root: Path) -> None:
    (root / "config").mkdir(parents=True, exist_ok=True)
    for f in ("substantially_identical.json", "deploy_candidate.json"):
        shutil.copy(REPO / "config" / f, root / "config" / f)
    (root / "config/llm_settings.json").write_text(json.dumps(
        {"llm": {"kill_switch": False, "trading_kill_switch": False,
                 "monthly_budget_usd": 30.0, "max_output_tokens": 1500}}))


def _drive_sleeve(root: Path, capsys) -> dict:
    """Account 1 (trend_sleeve, --sleeve-notional-cap 10000) on 2026-09-17 —
    the same world test_fleet_mirror_t357 drives."""
    today = dt.date(2026, 9, 17)
    _base_root(root)
    idx = pd.bdate_range(end=pd.Timestamp(today) - pd.Timedelta(days=1), periods=400)
    base = {"SPY": 600.0, "AGG": 98.0, "GLD": 420.0}
    series = {t: pd.Series([v * (1 + 0.0004 * i) for i in range(len(idx))], index=idx)
              for t, v in base.items()}

    class _C(FakePaperClient):
        def get_account(self):
            return {"equity": 100_000.0, "cash": 100_000.0, "status": "ACTIVE"}

        def list_positions(self):
            return []

        def fetch_daily_closes(self, tickers, lookback_days=400):
            return {t: series.get(t, pd.Series(
                [100.0 * (1 + 0.0004 * i) for i in range(len(idx))], index=idx))
                for t in tickers}

        def fetch_latest_prices(self, tickers):
            return {t: float(series[t].iloc[-1]) if t in series else 100.0
                    for t in tickers}

        def trading_days(self, start, end):
            return {today}

    from intelligence.analyst import eval_harness as eh
    redirected = partial(eh.run, pred_log=root / "data/intel/analyst_predictions.jsonl",
                         summary=root / "data/intel/analyst_eval_summary.json")
    with mock.patch.object(eh, "run", redirected):
        drv.main(["--allocator", "mean_variance", "--strategy", "trend_sleeve",
                  "--sleeve-notional-cap", "10000"],
                 now=dt.datetime(2026, 9, 17, 9, 45, tzinfo=dt.timezone.utc),
                 client=_C(), cloud=_Cloud(), root=str(root))
    out = capsys.readouterr().out
    assert "11. MIRROR   tier_equity" in out, f"the mirror step did not complete\n{out[-2000:]}"
    return json.loads((root / SLICE_REL).read_text())


def test_LOCK_2_a_previous_slice_yields_a_real_day_change(tmp_path, capsys):
    """THE lock for (2). Before T-401 this slice read day_change: null with the
    previous file sitting right there."""
    _write_prev(tmp_path, {"run_date": "2026-09-16", "tier_equity": 9_900.0,
                           "tier_cap": 10_000.0})
    s = _drive_sleeve(tmp_path, capsys)
    assert s["tier_equity"] is not None
    assert s["day_change"] is not None, s
    assert s["day_change"] == round(s["tier_equity"] - 9_900.0, 2)
    assert "day_change_unknown_reason" not in s


def test_LOCK_2_an_unreadable_previous_slice_is_a_REASON_not_a_silent_null(tmp_path, capsys):
    _write_prev(tmp_path, "{this is not json")
    s = _drive_sleeve(tmp_path, capsys)
    assert s["day_change"] is None
    assert "unreadable (JSONDecodeError" in s["day_change_unknown_reason"], s


def test_LOCK_2_no_previous_slice_is_a_named_first_run(tmp_path, capsys):
    s = _drive_sleeve(tmp_path, capsys)
    assert s["day_change"] is None
    assert "no previous slice" in s["day_change_unknown_reason"], s


def test_LOCK_1_account_1_without_a_contributed_cap_reads_the_base_cap(tmp_path, capsys):
    assert _drive_sleeve(tmp_path, capsys)["tier_cap"] == 10_000.0


def test_LOCK_2_the_driver_reads_no_name_that_nothing_defines():
    """The compiler's own symbol table: every name a function in the driver
    reads as a global must exist on the imported module or in builtins. The
    `json` NameError lived in exactly such a name for the mirror's whole life."""
    path = Path(drv.__file__)
    defined = set(vars(drv)) | set(dir(builtins))
    undefined = []

    def walk(t) -> None:
        for s in t.get_symbols():
            if (t.get_type() != "module" and s.is_global() and not s.is_declared_global()
                    and s.is_referenced() and s.get_name() not in defined):
                undefined.append(f"{t.get_name()}:{t.get_lineno()} reads {s.get_name()!r}")
        for c in t.get_children():
            walk(c)

    walk(symtable.symtable(path.read_text(), str(path), "exec"))
    assert undefined == [], undefined


# =========================================================================== #
# 2. the driver — account 2's path (deploy_candidate, the contributed cap)
# =========================================================================== #
def _drive_deploy(root: Path, monkeypatch, capsys, *, today: dt.date,
                  contributions: bool = True) -> tuple:
    """A FLAT deploy-candidate account. Returns (slice, the `cap` sizing used),
    the second read by wrapping the REAL `_run_family_strategy`."""
    _base_root(root)
    if not contributions:
        cfg = json.loads((root / "config/deploy_candidate.json").read_text())
        cfg["contributions"]["enabled"] = False
        (root / "config/deploy_candidate.json").write_text(json.dumps(cfg))
    px = {"VOO": 680.26, "MTUM": 65.71, "SGOV": 100.58,
          "SPY": 739.95, "AGG": 95.15, "GLD": 352.93}
    idx = pd.bdate_range(end=pd.Timestamp(today) - pd.Timedelta(days=1), periods=80)
    series = {t: pd.Series([v] * len(idx), index=idx) for t, v in px.items()}
    now = dt.datetime(today.year, today.month, today.day, 14, 51, tzinfo=dt.timezone.utc)

    class _C(FakePaperClient):
        def get_clock(self):
            return types.SimpleNamespace(is_open=True)

        def get_account(self):
            return {"equity": 100_000.0, "cash": 100_000.0, "status": "ACTIVE"}

        def list_positions(self):
            return []

        def fetch_daily_closes(self, tickers, lookback_days=400):
            return {t: series[t] for t in tickers if t in series}

        def fetch_latest_prices(self, tickers):
            return {t: px[t] for t in tickers if t in px}

        def trading_days(self, start, end):
            return {today}

    caps: list = []
    real = drv._run_family_strategy

    def _spy(**kw):
        caps.append(kw["cap"])
        return real(**kw)
    monkeypatch.setattr(drv, "_run_family_strategy", _spy)
    drv.main(["--allocator", "mean_variance", "--strategy", "deploy_candidate",
              "--sleeve-notional-cap", "10000"],
             now=now, client=_C(), cloud=_Cloud(), root=str(root),
             ca_fetch=lambda *a, **k: {})
    out = capsys.readouterr().out
    assert "11. MIRROR   tier_equity" in out, f"the mirror step did not complete\n{out[-2000:]}"
    assert len(caps) == 1, caps
    return json.loads((root / SLICE_REL).read_text()), caps[0]


def test_LOCK_1_the_mirror_reads_the_cap_SIZING_used(tmp_path, monkeypatch, capsys):
    """THE lock for (1). 2026-11-17: two whole months since 2026-09-11 →
    $10,000 + 2 x $583 = $11,166 sizes the book; the mirror must say the same."""
    s, sizing_cap = _drive_deploy(tmp_path, monkeypatch, capsys, today=dt.date(2026, 11, 17))
    assert sizing_cap == 11_166.0
    assert s["tier_cap"] == sizing_cap, (s["tier_cap"], sizing_cap)
    assert s["total_change"] == 0.0, "a flat book at its contributed cap has made nothing"


def test_LOCK_1_contributions_off_the_mirror_reads_the_base_cap(tmp_path, monkeypatch, capsys):
    s, sizing_cap = _drive_deploy(tmp_path, monkeypatch, capsys,
                                  today=dt.date(2026, 11, 17), contributions=False)
    assert sizing_cap == 10_000.0 and s["tier_cap"] == 10_000.0


def test_LOCK_1_2_the_day_a_contribution_lands_is_not_a_days_gain(tmp_path, monkeypatch,
                                                                    capsys):
    """2026-11-11 is the second whole month: the cap steps 10,583 → 11,166. A flat
    book's day_change is 0, not +583, and the slice says what it excluded."""
    _write_prev(tmp_path, {"run_date": "2026-11-10", "tier_equity": 10_583.0,
                           "tier_cap": 10_583.0})
    s, sizing_cap = _drive_deploy(tmp_path, monkeypatch, capsys, today=dt.date(2026, 11, 11))
    assert sizing_cap == s["tier_cap"] == 11_166.0
    assert s["day_change"] == 0.0, s
    assert s["day_change_excludes_cap_step"] == 583.0


# =========================================================================== #
# 3. item (4): the mirror values the POST-trade book — a reset account's
#    seeding day, arrival day and first settled day, one persistent fake broker
#    (the independent runbook review's sim_reset.py world, 2026-11-17)
# =========================================================================== #
RESET_PX = {"VOO": 680.26, "MTUM": 65.71, "SGOV": 100.58, "SPY": 739.95, "AGG": 95.15,
            "GLD": 352.93}


class _FillingBroker(FakePaperClient):
    """A flat paper broker whose market DAY orders fill at once at RESET_PX."""

    def __init__(self, cash: float) -> None:
        super().__init__()
        self.cash, self.pos, self.today = cash, {}, None
        self.by_coid: dict = {}

    def get_clock(self):
        return types.SimpleNamespace(is_open=True)

    def get_account(self):
        eq = self.cash + sum(q * RESET_PX[t] for t, q in self.pos.items())
        return {"equity": eq, "cash": self.cash, "status": "ACTIVE"}

    def list_positions(self):
        return [{"symbol": s, "qty": q} for s, q in self.pos.items() if q]

    def submit_order(self, client_order_id, symbol, qty, side, tif):
        sign = 1 if side == "buy" else -1
        self.pos[symbol] = self.pos.get(symbol, 0) + sign * int(qty)
        self.cash -= sign * int(qty) * RESET_PX[symbol]
        o = {"broker_order_id": "b-" + client_order_id[-10:],
             "client_order_id": client_order_id, "status": "filled", "symbol": symbol,
             "qty": int(qty), "filled_qty": int(qty), "filled_avg_price": RESET_PX[symbol],
             "filled_at": dt.datetime.now(dt.timezone.utc).isoformat(), "side": side,
             "tif": tif}
        self.by_coid[client_order_id] = o
        self.submitted.append(o)
        return dict(o)

    def get_order(self, client_order_id):
        from paper_trader.paper_client import ORDER_ABSENT
        o = self.by_coid.get(client_order_id)
        return dict(o) if o else ORDER_ABSENT

    def list_orders(self, after=None):
        return [dict(v) for v in self.by_coid.values()]

    def fetch_daily_closes(self, tickers, lookback_days=400):
        idx = pd.bdate_range(end=pd.Timestamp(self.today) - pd.Timedelta(days=1), periods=80)
        return {t: pd.Series([RESET_PX[t]] * len(idx), index=idx)
                for t in tickers if t in RESET_PX}

    def fetch_latest_prices(self, tickers):
        return {t: RESET_PX[t] for t in tickers if t in RESET_PX}

    def trading_days(self, start, end):
        s, e = (dt.date.fromisoformat(str(x)[:10]) for x in (start, end))
        return {s + dt.timedelta(n) for n in range((e - s).days + 1)
                if (s + dt.timedelta(n)).weekday() < 5}


def _reset_account_days(root: Path, capsys) -> list:
    """Seeding (11-19), arrival (11-20), first settled day (11-23): the slice and
    the broker's holdings after each run."""
    _base_root(root)
    broker = _FillingBroker(103_514.78)
    out = []
    for day in (dt.date(2026, 11, 19), dt.date(2026, 11, 20), dt.date(2026, 11, 23)):
        broker.today = day
        drv.main(["--allocator", "mean_variance", "--strategy", "deploy_candidate",
                  "--sleeve-notional-cap", "10000"],
                 now=dt.datetime(day.year, day.month, day.day, 14, 50,
                                 tzinfo=dt.timezone.utc),
                 client=broker, cloud=_Cloud(), root=str(root))
        log = capsys.readouterr().out
        assert "11. MIRROR   tier_equity" in log, f"{day}: mirror did not complete\n{log[-2000:]}"
        out.append((json.loads((root / SLICE_REL).read_text()),
                    {t: q for t, q in broker.pos.items() if q}, len(broker.submitted)))
    return out


def test_LOCK_4_the_arrival_day_values_the_book_it_just_bought(tmp_path, capsys):
    """THE lock for (4). Before T-401 the arrival day read tier_equity 0.0,
    positions [] and total_change -cap: the basis had the three buys, the
    positions were the pre-trade (empty) capture."""
    (seed, seed_pos, n0), (arr, arr_pos, n1), _ = _reset_account_days(tmp_path, capsys)
    assert n0 == 0 and seed_pos == {}, "the seeding day stands down and buys nothing"
    assert n1 == 3 and arr_pos == {"MTUM": 25, "SGOV": 6, "VOO": 13}
    held = {p["ticker"]: p["qty"] for p in arr["positions"]}
    assert held == arr_pos, (held, arr_pos)
    spent = 25 * 65.71 + 6 * 100.58 + 13 * 680.26                       # 11,089.61
    assert arr["tier_cap"] == 11_166.0
    assert arr["cash"] == round(11_166.0 - spent, 2) == 76.39
    # the fake fills at the quote with no commission, so cap minus costs IS the cap
    assert arr["tier_equity"] == 11_166.0 and arr["total_change"] == 0.0
    assert "tier_cash_overdrawn_reason" not in arr


def test_LOCK_4_a_no_trade_day_values_the_broker_capture_unchanged(tmp_path, capsys):
    _, (arr, arr_pos, n1), (settled, settled_pos, n2) = _reset_account_days(tmp_path, capsys)
    assert n2 == n1, "the settled day trades nothing"
    assert {p["ticker"]: p["qty"] for p in settled["positions"]} == settled_pos == arr_pos
    assert settled["tier_equity"] == 11_166.0 and settled["cash"] == 76.39
    assert settled["day_change"] == 0.0, settled


def test_LOCK_4_no_fill_since_the_capture_returns_the_capture_and_the_old_basis():
    """The no-trade path, pure: positions are the capture (same object content),
    and the basis is the T-357 loop's number."""
    o = types.SimpleNamespace
    orders = [o(client_order_id="a", ticker="VOO", side="buy", filled_qty=13,
                filled_avg_price=680.26),
              o(client_order_id="b", ticker="MTUM", side="sell", filled_qty=2,
                filled_avg_price=65.0),
              o(client_order_id="c", ticker="SGOV", side="buy", filled_qty=0,
                filled_avg_price=None)]
    capture = {"VOO": 13, "MTUM": 23}
    basis, pos = drv._mirror_book(orders, capture, {"a": 13, "b": 2, "c": 0})
    old = 0.0                                    # the T-357 loop, verbatim
    for _o in orders:
        _fq = int(getattr(_o, "filled_qty", 0) or 0)
        _fp = getattr(_o, "filled_avg_price", None)
        if _fq > 0 and _fp:
            _sign = 1 if str(_o.side).lower() in ("buy", "long", "cover") else -1
            old += _sign * _fq * float(_fp)
    assert pos == capture and basis == old
    # …and a fill recorded after the capture moves the positions by exactly it
    _, pos2 = drv._mirror_book(orders, capture, {"a": 10, "b": 2, "c": 0})
    assert pos2 == {"VOO": 16, "MTUM": 23}


def test_LOCK_4_a_basis_above_the_cap_is_shown_negative_and_says_why():
    """Clipping tier cash at zero hid an overdraft and credited it to
    total_change as gain (the review's D+3 at the base cap: +$1,089.61 that was
    never earned)."""
    s = build_slice(account_id="deploy_candidate", strategy="deploy_candidate",
                    run_date="2026-11-23", as_of="x", canonical=True,
                    positions={"MTUM": 25, "SGOV": 6, "VOO": 13}, closes=RESET_PX,
                    tier_cap=10_000.0, basis_dollars=11_089.61)
    assert s["cash"] == -1_089.61
    assert s["tier_equity"] == 10_000.0 and s["total_change"] == 0.0
    assert "exceeds the tier cap" in s["tier_cash_overdrawn_reason"]
