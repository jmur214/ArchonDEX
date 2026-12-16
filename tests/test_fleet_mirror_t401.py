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
from paper_trader.fleet_mirror import MIRROR_REV, SLICE_REL, build_slice, read_prev_slice
from paper_trader.paper_client import FakePaperClient

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _no_fill_wait(monkeypatch):
    """The scheduler waits 8 x 2 s for a resting DAY order; its injectable
    ``sleep_fn`` keeps these worlds instant (the driver passes none)."""
    monkeypatch.setattr(drv, "PaperScheduler",
                        partial(drv.PaperScheduler, sleep_fn=lambda _s: None))


# =========================================================================== #
# 0. the reader and the arithmetic, pure
# =========================================================================== #
def _write_prev(root: Path, payload) -> Path:
    p = root / SLICE_REL
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(payload if isinstance(payload, str) else json.dumps(payload))
    return p


REV = {"mirror_rev": MIRROR_REV}                 # a slice this code wrote
FMX = Path(__file__).parent / "fixtures" / "fleet_mirror"
# The three accounts' REAL slices as the deployed (rev-1) code wrote them, read
# read-only from S3 on 2026-11-17: account 1 e91e624b…, account 2 1109941b…,
# account 3 b0cafc6a….
REAL_REV1 = {1: FMX / "slice_rev1_account1_real_2026_11_17.json",
             2: FMX / "slice_rev1_account2_real_2026_11_17.json",
             3: FMX / "slice_rev1_account3_real_2026_11_17.json"}


def test_reader_returns_the_previous_sessions_values(tmp_path):
    _write_prev(tmp_path, {**REV, "run_date": "2026-11-16", "tier_equity": 9_950.25,
                           "tier_cap": 10_583.0})
    prev = read_prev_slice(str(tmp_path), "2026-11-17")
    assert (prev.tier_equity, prev.tier_cap, prev.run_date, prev.reason) == \
           (9_950.25, 10_583.0, "2026-11-16", None)


@pytest.mark.parametrize("payload, needle", [
    (None, "no previous slice"),
    ("{not json", "unreadable (JSONDecodeError"),
    ("[1, 2]", "not a JSON object"),
    ({**REV, "tier_equity": 9_000.0}, "no run_date"),
    ({**REV, "run_date": "2026-11-17", "tier_equity": 9_000.0}, "a re-run"),
    ({**REV, "run_date": "2026-11-16", "tier_equity": None,
      "tier_equity_unknown_reason": "no price for VOO"}, "no price for VOO"),
    ({**REV, "run_date": "2026-11-16", "tier_equity": "9000"}, "has no tier_equity"),
    ({"run_date": "2026-11-16", "tier_equity": 9_000.0}, "mirror rev 1 (unmarked)"),
    ({"mirror_rev": 1, "run_date": "2026-11-16", "tier_equity": 9_000.0}, "mirror rev 1,"),
    ({"mirror_rev": "2", "run_date": "2026-11-16", "tier_equity": 9_000.0}, "mirror rev '2',"),
    ({"mirror_rev": 3, "run_date": "2026-11-16", "tier_equity": 9_000.0},
     "mirror rev 3, not 2 — NEWER than this code"),
], ids=["absent", "bad-json", "not-object", "no-date", "same-day", "null", "string",
        "unmarked", "rev1", "rev-not-int", "rev3-newer"])
def test_reader_names_every_way_the_value_can_be_absent(tmp_path, payload, needle):
    if payload is not None:
        _write_prev(tmp_path, payload)
    prev = read_prev_slice(str(tmp_path), "2026-11-17")
    assert prev.tier_equity is None
    assert needle in prev.reason, prev.reason


@pytest.mark.parametrize("acct", [1, 2, 3])
def test_LOCK_R1_a_real_rev1_slice_is_not_a_previous_day(tmp_path, acct):
    """REQUIRED 1. Each account's first post-deploy day compares against a slice the
    OLD arithmetic wrote. On account 2's 11-17 slice (cash clipped at 0.0) the new
    code would have read day_change -1,656.02 with no reason."""
    shutil.copy(REAL_REV1[acct], tmp_path / "x.json")
    _write_prev(tmp_path, (tmp_path / "x.json").read_text())
    prev = read_prev_slice(str(tmp_path), "2026-11-18")
    assert prev.tier_equity is None and prev.run_date == "2026-11-17"
    assert "mirror rev 1 (unmarked)" in prev.reason, prev.reason
    s = build_slice(**{**_BASE, "run_date": "2026-11-18"}, prev_tier_equity=prev.tier_equity,
                    prev_tier_cap=prev.tier_cap, prev_unavailable_reason=prev.reason,
                    prev_run_date=prev.run_date)
    assert s["day_change"] is None and "mirror rev" in s["day_change_unknown_reason"]
    assert s["mirror_rev"] == MIRROR_REV


def test_reader_lets_a_code_error_through_rather_than_nulling_it(tmp_path, monkeypatch):
    """The class (2) belongs to: a bug inside the read must not become a null."""
    _write_prev(tmp_path, {**REV, "run_date": "2026-11-16", "tier_equity": 1.0})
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


def _drive_sleeve(root: Path, capsys, today: dt.date = dt.date(2026, 9, 17)) -> dict:
    """Account 1 (trend_sleeve, --sleeve-notional-cap 10000) — by default on
    2026-09-17, the same world test_fleet_mirror_t357 drives."""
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
                 now=dt.datetime(today.year, today.month, today.day, 9, 45,
                                 tzinfo=dt.timezone.utc),
                 client=_C(), cloud=_Cloud(), root=str(root))
    out = capsys.readouterr().out
    assert "11. MIRROR   tier_equity" in out, f"the mirror step did not complete\n{out[-2000:]}"
    return json.loads((root / SLICE_REL).read_text())


def test_LOCK_2_a_previous_slice_yields_a_real_day_change(tmp_path, capsys):
    """THE lock for (2). Before T-401 this slice read day_change: null with the
    previous file sitting right there. It also says which session it is measured
    from (REQUIRED 4), so a change across a skipped session is never one day's."""
    _write_prev(tmp_path, {**REV, "run_date": "2026-09-16", "tier_equity": 9_900.0,
                           "tier_cap": 10_000.0})
    s = _drive_sleeve(tmp_path, capsys)
    assert s["tier_equity"] is not None
    assert s["day_change"] is not None, s
    assert s["day_change"] == round(s["tier_equity"] - 9_900.0, 2)
    assert s["day_change_since"] == "2026-09-16"
    assert s["mirror_rev"] == MIRROR_REV
    assert "day_change_unknown_reason" not in s


def test_LOCK_R1_account_1s_first_day_after_deploy_reads_null_with_a_reason(tmp_path, capsys):
    """REQUIRED 1 by EXECUTION, on account 1's real 2026-11-17 slice."""
    shutil.copy(REAL_REV1[1], tmp_path / "x.json")
    _write_prev(tmp_path, (tmp_path / "x.json").read_text())
    s = _drive_sleeve(tmp_path, capsys, today=dt.date(2026, 11, 18))
    assert s["day_change"] is None and "day_change_since" not in s
    assert "mirror rev 1 (unmarked)" in s["day_change_unknown_reason"], s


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
    _write_prev(tmp_path, {**REV, "run_date": "2026-11-10", "tier_equity": 10_583.0,
                           "tier_cap": 10_583.0})
    s, sizing_cap = _drive_deploy(tmp_path, monkeypatch, capsys, today=dt.date(2026, 11, 11))
    assert sizing_cap == s["tier_cap"] == 11_166.0
    assert s["day_change"] == 0.0, s
    assert s["day_change_excludes_cap_step"] == 583.0
    assert s["day_change_since"] == "2026-11-10"


def test_LOCK_R1_account_2s_first_day_after_deploy_reads_null_with_a_reason(
        tmp_path, monkeypatch, capsys):
    """REQUIRED 1 by EXECUTION, on account 2's real 2026-11-17 slice (cash clipped
    to 0.0 at the base cap). Unguarded, the change against it is arithmetic noise
    from the old formula — the review measured -1,656.02 on the account's real
    positions — published as a day's loss with no reason."""
    shutil.copy(REAL_REV1[2], tmp_path / "x.json")
    _write_prev(tmp_path, (tmp_path / "x.json").read_text())
    s, _ = _drive_deploy(tmp_path, monkeypatch, capsys, today=dt.date(2026, 11, 18))
    assert s["day_change"] is None and "day_change_since" not in s
    assert "mirror rev 1 (unmarked)" in s["day_change_unknown_reason"], s


# =========================================================================== #
# 3. item (4): the mirror values the POST-trade book — a reset account's
#    seeding day, arrival day and first settled day, one persistent fake broker
#    (the independent runbook review's sim_reset.py world, 2026-11-17)
# =========================================================================== #
RESET_PX = {"VOO": 680.26, "MTUM": 65.71, "SGOV": 100.58, "SPY": 739.95, "AGG": 95.15,
            "GLD": 352.93}


START_CASH = 103_514.78


class _FillingBroker(FakePaperClient):
    """A flat paper broker at its own prices. Market DAY orders fill at once
    (``fill_now``) or REST (``pending``). Two timing hooks reproduce the review:
      * ``race_on_first_list`` — every resting order fills INSIDE the run's first
        ``list_positions()`` (the capture), i.e. after the capture-time poll saw
        it unfilled (the review's attack_race);
      * ``complete_after_capture[coid] = qty`` — that order fills ``qty`` more on
        its first poll AFTER the capture (a partial completed in-run)."""

    def __init__(self, cash: float = START_CASH) -> None:
        super().__init__()
        self.px = dict(RESET_PX)
        self.cash, self.pos, self.today = cash, {}, None
        self.by_coid: dict = {}
        self.fill_now = True
        self.pending: dict = {}
        self.n_lists = 0
        self.race_on_first_list = False
        self.complete_after_capture: dict = {}
        self.lag_next_list = None

    def begin(self, day: dt.date) -> None:
        self.today, self.n_lists = day, 0

    def fill(self, o: dict, qty: int) -> None:
        sign = 1 if o["side"] == "buy" else -1
        self.pos[o["symbol"]] = self.pos.get(o["symbol"], 0) + sign * qty
        self.cash -= sign * qty * self.px[o["symbol"]]
        o["filled_qty"] += qty
        o["filled_avg_price"] = self.px[o["symbol"]]
        o["filled_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
        o["status"] = "filled" if o["filled_qty"] >= o["qty"] else "partially_filled"
        if o["status"] == "filled":
            self.pending.pop(o["client_order_id"], None)

    def spent(self) -> float:
        return START_CASH - self.cash

    def held(self) -> dict:
        return {t: q for t, q in self.pos.items() if q}

    def get_clock(self):
        return types.SimpleNamespace(is_open=True)

    def get_account(self):
        eq = self.cash + sum(q * self.px[t] for t, q in self.pos.items())
        return {"equity": eq, "cash": self.cash, "status": "ACTIVE"}

    def list_positions(self):
        self.n_lists += 1
        if self.lag_next_list is not None:        # a LAGGING positions endpoint, once
            lagged, self.lag_next_list = self.lag_next_list, None
            return [{"symbol": s, "qty": q} for s, q in lagged.items() if q]
        if self.race_on_first_list and self.n_lists == 1:
            self.race_on_first_list = False
            for o in list(self.pending.values()):
                self.fill(o, o["qty"] - o["filled_qty"])
        return [{"symbol": s, "qty": q} for s, q in self.pos.items() if q]

    def submit_order(self, client_order_id, symbol, qty, side, tif):
        o = {"broker_order_id": "b-" + client_order_id[-10:],
             "client_order_id": client_order_id, "status": "accepted", "symbol": symbol,
             "qty": int(qty), "filled_qty": 0, "filled_avg_price": None, "filled_at": None,
             "side": side, "tif": tif}
        self.by_coid[client_order_id] = o
        self.submitted.append(o)
        if self.fill_now:
            self.fill(o, int(qty))
        else:
            self.pending[client_order_id] = o
        return dict(o)

    def get_order(self, client_order_id):
        from paper_trader.paper_client import ORDER_ABSENT
        o = self.by_coid.get(client_order_id)
        if o is None:
            return ORDER_ABSENT
        if self.n_lists >= 1 and client_order_id in self.complete_after_capture:
            self.fill(o, self.complete_after_capture.pop(client_order_id))
        return dict(o)

    def list_orders(self, after=None):
        return [dict(v) for v in self.by_coid.values()]

    def fetch_daily_closes(self, tickers, lookback_days=400):
        idx = pd.bdate_range(end=pd.Timestamp(self.today) - pd.Timedelta(days=1), periods=80)
        return {t: pd.Series([self.px[t]] * len(idx), index=idx)
                for t in tickers if t in self.px}

    def fetch_latest_prices(self, tickers):
        return {t: self.px[t] for t in tickers if t in self.px}

    def trading_days(self, start, end):
        s, e = (dt.date.fromisoformat(str(x)[:10]) for x in (start, end))
        return {s + dt.timedelta(n) for n in range((e - s).days + 1)
                if (s + dt.timedelta(n)).weekday() < 5}


def _run_day(root: Path, broker: _FillingBroker, day: dt.date, capsys) -> dict:
    broker.begin(day)
    drv.main(["--allocator", "mean_variance", "--strategy", "deploy_candidate",
              "--sleeve-notional-cap", "10000"],
             now=dt.datetime(day.year, day.month, day.day, 14, 50, tzinfo=dt.timezone.utc),
             client=broker, cloud=_Cloud(), root=str(root))
    log = capsys.readouterr().out
    assert "11. MIRROR   tier_equity" in log, f"{day}: mirror did not complete\n{log[-2000:]}"
    return json.loads((root / SLICE_REL).read_text())


def _rows(s: dict) -> dict:
    return {p["ticker"]: p["qty"] for p in s["positions"]}


def _the_broker_s_own_valuation(broker: _FillingBroker, cap: float = 11_166.0) -> float:
    """What the slice MUST read, from the broker's side alone: its holdings at its
    prices plus the cap less what it actually spent (no commission in the fake)."""
    return round(sum(q * broker.px[t] for t, q in broker.held().items())
                 + cap - broker.spent(), 2)


SEED, ARRIVE, NEXT = dt.date(2026, 11, 19), dt.date(2026, 11, 20), dt.date(2026, 11, 23)


def _reset_account_days(root: Path, capsys) -> list:
    """Seeding (11-19), arrival (11-20), first settled day (11-23): the slice and
    the broker's holdings after each run."""
    _base_root(root)
    broker = _FillingBroker()
    out = []
    for day in (SEED, ARRIVE, NEXT):
        s = _run_day(root, broker, day, capsys)
        out.append((s, broker.held(), len(broker.submitted)))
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


# --------------------------------------------------------------------------- #
# REQUIRED 2 (a)-(c), REQUIRED 3 — the review's surviving mutations and its race
# --------------------------------------------------------------------------- #
def test_LOCK_4a_a_SELL_filled_in_run_is_valued_after_the_sale(tmp_path, capsys):
    """MTUM +40% after the arrival: the bands SELL MTUM in-run. The mirror must hold
    what the broker holds AFTER the sale (the review's M1 — the sign dropped on a
    post-capture fill — read 25 + k)."""
    _base_root(tmp_path)
    b = _FillingBroker()
    _run_day(tmp_path, b, SEED, capsys)
    _run_day(tmp_path, b, ARRIVE, capsys)
    n0 = len(b.submitted)
    b.px["MTUM"] = round(65.71 * 1.4, 2)
    s = _run_day(tmp_path, b, NEXT, capsys)
    sells = [o for o in b.submitted[n0:] if o["side"] == "sell" and o["symbol"] == "MTUM"]
    assert sells and all(o["status"] == "filled" for o in sells), b.submitted[n0:]
    assert b.held()["MTUM"] < 25, "the world must actually sell"
    assert _rows(s) == b.held(), (_rows(s), b.held())
    assert s["tier_equity"] == _the_broker_s_own_valuation(b), s
    assert "tier_equity_unknown_reason" not in s


def _partial_world(root: Path, capsys):
    """Arrival orders REST unfilled. Before the next run the MTUM buy fills 10 of 25
    (VOO and SGOV fully); its other 15 fill on its first poll AFTER that run's
    capture."""
    _base_root(root)
    b = _FillingBroker()
    _run_day(root, b, SEED, capsys)
    b.fill_now = False
    _run_day(root, b, ARRIVE, capsys)
    resting = {o["symbol"]: o for o in b.pending.values()}
    assert set(resting) == {"MTUM", "SGOV", "VOO"}, resting
    mtum = resting["MTUM"]
    b.fill(mtum, 10)
    b.fill(resting["SGOV"], resting["SGOV"]["qty"])
    b.fill(resting["VOO"], resting["VOO"]["qty"])
    b.complete_after_capture[mtum["client_order_id"]] = mtum["qty"] - 10
    b.fill_now = True
    return b, mtum["client_order_id"]


def test_LOCK_4b_a_partial_fill_completed_after_the_capture(tmp_path, capsys):
    """A pre-existing order, 10 filled before the capture, 15 after it. The mirror
    adds exactly the 15 the journal recorded since the capture."""
    b, coid = _partial_world(tmp_path, capsys)
    s = _run_day(tmp_path, b, NEXT, capsys)
    assert b.by_coid[coid]["status"] == "filled" and not b.complete_after_capture
    assert _rows(s) == b.held(), (_rows(s), b.held())
    assert s["tier_equity"] == _the_broker_s_own_valuation(b), s


def test_LOCK_4c_the_capture_is_a_COPY_live_records_mutated_after_it_do_not_leak(
        tmp_path, monkeypatch, capsys):
    """The poll after the capture rewrites the live OrderRecord (10 → 25). What the
    mirror is handed as 'filled at the capture' must still say 10 (the review's
    M10 read the live records and added 0)."""
    b, coid = _partial_world(tmp_path, capsys)
    seen = {}
    real = drv._mirror_book

    def _spy(orders, pre, at_capture):
        orders = list(orders)
        seen["live"] = {o.client_order_id: int(o.filled_qty or 0) for o in orders}
        seen["capture"] = dict(at_capture)
        seen["pre"] = dict(pre)
        return real(orders, pre, at_capture)
    monkeypatch.setattr(drv, "_mirror_book", _spy)
    _run_day(tmp_path, b, NEXT, capsys)
    assert seen["live"][coid] == 25, "the live record was updated after the capture"
    assert seen["capture"][coid] == 10, seen["capture"]
    assert seen["pre"]["MTUM"] == 10


def test_LOCK_R3_a_fill_already_inside_the_capture_is_never_published_twice(tmp_path,
                                                                          capsys):
    """REQUIRED 3, the review's attack_race world A: the arrival orders rest; they
    fill between the capture-time poll and list_positions(), so the capture holds
    them and the ack sweep journals them again. Before the fix: MTUM 50 against the
    broker's 25, tier_equity 22,255 against 11,166."""
    _base_root(tmp_path)
    b = _FillingBroker()
    _run_day(tmp_path, b, SEED, capsys)
    b.fill_now = False
    _run_day(tmp_path, b, ARRIVE, capsys)
    b.race_on_first_list = True
    s = _run_day(tmp_path, b, NEXT, capsys)
    assert b.held() == {"MTUM": 25, "SGOV": 6, "VOO": 13}
    assert s["tier_equity"] is None and s["cash"] is None, s
    assert "positions disagree after trading" in s["tier_equity_unknown_reason"]
    assert "tier_equity and tier cash withheld" in s["tier_equity_unknown_reason"]
    assert _rows(s) == b.held(), "the rows show the broker, never the doubled book"
    assert s["total_change"] is None and s["day_change"] is None


def test_REVIEW_B_world_G_a_lagging_endpoint_withholds_cash_with_tier_equity(
        tmp_path, monkeypatch, capsys):
    """The review's world G: on the arrival day the re-read returns the PRE-trade
    capture (an endpoint that lags its own fills). The slice used to print rows []
    beside cash 63.32 — two views that disagree, paired as if one. Now neither the
    total nor the cash is published; the reason names both views."""
    _base_root(tmp_path)
    b = _FillingBroker()
    _run_day(tmp_path, b, SEED, capsys)
    real = drv._mirror_book

    def _arm_the_lag(orders, pre, at_capture):
        out = real(orders, pre, at_capture)
        b.lag_next_list = dict(pre)            # the mirror's re-read sees the capture
        return out
    monkeypatch.setattr(drv, "_mirror_book", _arm_the_lag)
    s = _run_day(tmp_path, b, ARRIVE, capsys)
    assert b.held() == {"MTUM": 25, "SGOV": 6, "VOO": 13}, "the trades did fill"
    assert s["tier_equity"] is None and s["cash"] is None, s
    assert "the broker holds {}" in s["tier_equity_unknown_reason"]
    assert "'MTUM': 25" in s["tier_equity_unknown_reason"]
    assert _rows(s) == {} and "tier_cash_overdrawn_reason" not in s
    assert s["total_change"] is None and s["day_change"] is None
    monkeypatch.setattr(drv, "_mirror_book", real)
    nxt = _run_day(tmp_path, b, NEXT, capsys)            # the endpoint healthy again
    assert nxt["tier_equity"] == _the_broker_s_own_valuation(b) == 11_166.0
    assert nxt["cash"] == 76.39


def test_LOCK_R3_control_the_same_fills_seen_by_the_poll_publish_normally(tmp_path, capsys):
    """World B: the fills land BEFORE the capture-time poll — no race, no withhold."""
    _base_root(tmp_path)
    b = _FillingBroker()
    _run_day(tmp_path, b, SEED, capsys)
    b.fill_now = False
    _run_day(tmp_path, b, ARRIVE, capsys)
    for o in list(b.pending.values()):
        b.fill(o, o["qty"])
    s = _run_day(tmp_path, b, NEXT, capsys)
    assert _rows(s) == b.held() == {"MTUM": 25, "SGOV": 6, "VOO": 13}
    assert s["tier_equity"] == _the_broker_s_own_valuation(b) == 11_166.0
    assert "tier_equity_unknown_reason" not in s


def test_LOCK_R3_a_failed_re_read_withholds_rather_than_vouching(tmp_path, monkeypatch,
                                                                 capsys):
    _base_root(tmp_path)
    b = _FillingBroker()
    _run_day(tmp_path, b, SEED, capsys)
    _run_day(tmp_path, b, ARRIVE, capsys)
    real_list = b.list_positions
    calls = {"n": 0}

    def _flaky():
        calls["n"] += 1
        if calls["n"] > 1 and b.n_lists >= 1 and calls.get("fail_from") == calls["n"]:
            raise ConnectionError("read timed out")
        return real_list()
    # every read works except the last one of the run (the mirror's re-read)
    b.list_positions = _flaky
    monkeypatch.setattr(drv, "_mirror_book", (lambda real: (
        lambda o, p, c: (calls.__setitem__("fail_from", calls["n"] + 1), real(o, p, c))[1]))(
        drv._mirror_book))
    s = _run_day(tmp_path, b, NEXT, capsys)
    assert s["tier_equity"] is None
    assert "could not be re-read after trading (ConnectionError)" in \
        s["tier_equity_unknown_reason"], s


# =========================================================================== #
# 5. account 3's path (llm_analyst) — a net basis at or below zero (2026-12-15)
# =========================================================================== #
class _NotesCloud(_Cloud):
    def pull_readonly_from(self, source_prefix, rels) -> dict:
        return {"enabled": True, "source": source_prefix, "ok": True, "rels": {}}


def _analyst_day(root: Path, broker: _FillingBroker, day: dt.date, spy_weight: float,
                 capsys) -> dict:
    """One account-3 run acting on a schema-valid note dated the day before."""
    asof, h64 = (day - dt.timedelta(days=1)).isoformat(), "a" * 64
    d = root / "data/intel/analyst_notes"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"note_{asof}.json").write_text(json.dumps({
        "as_of": asof, "market_assessment": "test",
        "hypothetical_actions": [{"account": "shadow", "symbol": "SPY",
                                  "set_weight": spy_weight, "target_weight": spy_weight}],
        "provenance": {"model_id_requested": "m", "model_id_served": "m",
                       "prompt_version": "daily/v2", "prompt_sha256": h64,
                       "input_bundle_sha256": h64},
        "usage": {"input_tokens": 1, "output_tokens": 1, "cost_usd": 0.0}}))
    broker.begin(day)
    drv.main(["--allocator", "mean_variance", "--strategy", "llm_analyst",
              "--sleeve-notional-cap", "10000"],
             now=dt.datetime(day.year, day.month, day.day, 14, 55, tzinfo=dt.timezone.utc),
             client=broker, cloud=_NotesCloud(), root=str(root))
    out = capsys.readouterr().out
    assert "11. MIRROR   tier_equity" in out, out[-2000:]
    return json.loads((root / SLICE_REL).read_text())


def test_LOCK_5_a_short_and_a_closed_winner_keep_their_tier_cash(tmp_path, capsys):
    """The driver passed the basis only when it was POSITIVE. On account 3's real
    journal it was zero or below on 23 sessions (2026-08-31..11-04): an open short
    read null with a false reason ("no basis supplied"), and a flat book that had
    made money read exactly its cap with total_change 0.00 — the profit dropped."""
    _base_root(tmp_path)
    b = _FillingBroker()
    b.px.update({"SPY": 700.0, "AGG": 96.0, "GLD": 340.0})
    marks = tmp_path / "data/state/price_basis_marks.json"      # past the seeding day
    marks.parent.mkdir(parents=True, exist_ok=True)
    marks.write_text(json.dumps({"marks": {t: {"px": b.px[t], "run_date": "2026-11-16"}
                                           for t in ("SPY", "AGG", "GLD")}}))
    short = _analyst_day(tmp_path, b, dt.date(2026, 11, 17), -0.10, capsys)
    assert b.held() == {"SPY": -1}
    assert short["cash"] == 10_700.0, "the short's proceeds are tier cash"
    assert short["tier_equity"] == 10_000.0 and short["total_change"] == 0.0, short
    assert "tier_equity_unknown_reason" not in short

    b.px["SPY"] = 690.0                                         # covered at a $10 profit
    flat = _analyst_day(tmp_path, b, dt.date(2026, 11, 18), 0.0, capsys)
    assert b.held() == {} and flat["positions"] == []
    assert flat["cash"] == flat["tier_equity"] == 10_010.0, "the closed profit is kept"
    assert flat["total_change"] == 10.0 and flat["day_change"] == 10.0


def test_LOCK_5_held_shares_with_no_journal_fill_stay_unknown():
    """The fail-closed half: shares this journal never bought have no known cost, so
    the basis is None — passing 0.0 would claim the whole cap as cash beside them."""
    staged = types.SimpleNamespace(client_order_id="a", ticker="VOO", side="buy",
                                   filled_qty=0, filled_avg_price=None)
    basis, pos = drv._mirror_book([staged], {"VOO": 12}, {})
    assert basis is None and pos == {"VOO": 12}
    s = build_slice(account_id="x", strategy="x", run_date="2026-11-17", as_of="t",
                    canonical=True, positions=pos, closes={"VOO": 600.0},
                    tier_cap=10_000.0, basis_dollars=basis)
    assert s["tier_equity"] is None and s["cash"] is None and s["total_change"] is None
    assert "tier cash unknown" in s["tier_equity_unknown_reason"]
