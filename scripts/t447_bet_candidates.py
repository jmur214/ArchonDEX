"""T-447 — may the damped offense (T-298) or the 5 % bitcoin leg (T-272) be opened as a labelled paper BET?

Pre-registration: docs/Sources/prereg_bet_candidates_t447_2026-12-16.md. It is a DRAFT until the director
freezes it; `run` refuses to start before that. Sections named below are sections of that document.

Commands
    controls  --data-root ROOT
        Reproduce PUBLISHED numbers only (T-298, T-312, T-311, T-272) and compare Idea B's inputs with the current
        substrate. Computes no new result. Exits non-zero unless every target is met.
    run       --data-root ROOT --out DIR --frozen-prereg-sha256 HEX
        THE STUDY, once. Order: the freeze guard, the output guard, the input md5 pins, every control (HALT on a
        miss), then Ideas A and B. Writes DIR/results.json and DIR/results.md5, never over an earlier run.
        Deterministic: fixed seed, no timestamps, no paths in the JSON.

ROOT is the checkout that holds data/ (read only, nothing is written there). Fail closed: a missing or
md5-mismatched input, a control miss, a broken invariant, a cost charged on a bar without a trade, a
non-finite return or a degenerate bootstrap raises.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.metrics_engine import MetricsEngine                          # noqa: E402
from core.trend_overlay import TrendOverlay                            # noqa: E402
from scripts import b5_levered_diversified as b5                       # noqa: E402  (import only)
from scripts import deep_reverify_sleeve_t311 as t311                  # noqa: E402
from scripts import offense_campaign_t312_t315 as oc                   # noqa: E402
from scripts import t315_static_cost_rerun_t399 as t399                # noqa: E402
from scripts import t409_real_money_home as t409                       # noqa: E402

PREREG_PATH = ROOT / "docs" / "Sources" / "prereg_bet_candidates_t447_2026-12-16.md"
T298_SCRIPT = ROOT / "scripts" / "asymmetric_damping_t298.py"
T298_DEAD_ROOT = "ROOT = '/Users/jacksonmurphy/Dev/trading_machine-agent-d'"
BTC_PATHS = Path("/Users/jacksonmurphy/Dev/_holding_dashboard_v2_wip_from_agent_c_2026-10-14/cockpit/"
                 "dashboard_v2/demo_fixtures/btc_shadow_t272.parquet")
TAX_SNAPSHOT = Path("/Users/jacksonmurphy/Dev/_research_snapshots/t409_real_money_home_2026-11-20/inputs")
BTC_PATHS_MD5 = "cbef51f9f6a629eb2ea3d6cf7a4aeef3"

# ------------------------------------------------------------------ frozen parameters (prereg section 3) ----
TD = t311.TD
SPEEDS = tuple(t311.SPEEDS)                # 42 / 105 / 210 days
MAX_E = 2.0
BAND, TOL = 2.0 / 3.0, 1e-9                # T-298: re-enter only when target - held > 2/3
SPLICE = pd.Timestamp("1993-02-01")        # T-306 provenance: a gross index before, SPY (net of its fee) from here on
ER_1X = t311.ER["equity"]                  # 9 bp/yr
ER_2X, SPREAD = oc.SSO_ER, oc.SPREAD       # 0.89 %/yr; 60 bp over the cash leg
SLIP_1X, SLIP_2X = oc.SLIP_EQ, oc.SLIP_SSO  # measured: 0.51 and 2.2 bp per traded dollar
SLIP_2X_GRID_BP = (0.0, 5.0, 10.0)         # reported beside the measured 2.2
LAST_BAR = pd.Timestamp("2026-04-17")      # the substrate's last equity bar; anything else is a different substrate
PRIMARY = "PRIMARY_1968_2026"
SPY_ERA = "1993_2026_SPY_era"
WINDOWS: Tuple[Tuple[str, str, str], ...] = (
    (PRIMARY, "1968-01-01", "2026-04-17"),                       # T-312's frozen primary window (D-B)
    ("1962_2026", "1962-01-01", "2026-04-17"),                   # D-A
    ("1927_2026", "1926-07-01", "2026-04-17"),                   # from the first bar with all three averages
    ("1933_2026", "1933-01-01", "2026-04-17"),                   # T-312's own re-cut
    ("1968_2000_before_T298", "1968-01-01", "2000-08-29"),       # never seen when the rule was chosen
    ("2000_2026_T298_window", "2000-08-30", "2026-04-17"),       # the window the rule was chosen on
    (SPY_ERA, "1993-02-01", "2026-04-17"),                       # the only era whose closes are a tradable price
)
CUT_1929 = ("1929-09-01", "1932-07-31")
S2_END = pd.Timestamp("2025-12-31")        # B-5's financing snapshot ends here
ERP_HAIRCUT = 0.02
N_BOOT, SEED = 1000, 0
BLOCKS: Tuple[Tuple[str, Optional[int]], ...] = (("auto", None), ("21d", 21), ("63d", 63), ("252d", 252))
DIST_2X = t409.DIST["sso"]                 # the 2x fund's distribution, 0.6 %/yr, taxed as ordinary income
TAX_ROWS: Tuple[Tuple[str, float, float], ...] = (
    ("roth", 0.0, 0.0),                    # no tax at all
    ("taxable_working", 0.29, 0.20),       # 24 % + 5 % state; 15 % + 5 %
    ("taxable_low", 0.17, 0.05),           # 12 % + 5 %; 0 % + 5 %
)
BTC_W = 0.05
BTC_WINDOW = ("2015-04-27", "2025-12-31")

# ------------------------------------------------------------------ published numbers (the controls) ----
PUB_T298 = {"bar": 74_104, "v1": {0: 78_534, 1.55: 74_093, 5: 65_088, 10: 53_940},
            "damped": {0: 96_320, 1.55: 94_208, 5: 89_672, 10: 83_482},
            "ci_vs_bar": (-15.98, 22.29), "ci_vs_v1": (-7.51, 9.11)}
PUB_T312 = {"1968": ("1968-01-01", 3_363_893, 3_294_909, (-1486, 1438)),
            "1962": ("1962-01-01", 5_647_734, 7_988_176, (-2635, 6285))}
PUB_T399_GATED = (-0.04, -2.94, 3.22)       # T-399 R.2: T-312's damped arm, d(log growth) %/yr and its interval, 1968 on
PUB_T311 = {"TREND SLEEVE": 1_957_667, "buy-hold EQUITY": 5_726_097}
PUB_T272 = {"A": 20_248, "B": 28_059}


class T447Halt(RuntimeError):
    """A fail-closed halt in the measurement path. Never caught inside this module."""


class FreezeGuard(RuntimeError):
    """The study was started without the frozen pre-registration."""


# ================================================================== guards ====
def file_hash(path: Path, algo: str) -> str:
    h = hashlib.new(algo)
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_freeze(sha: Optional[str], prereg: Path = PREREG_PATH) -> str:
    """The prereg must say FROZEN and its SHA-256 must be the one named on the command line.

    The refusal never prints the file's own hash: T-421's guard did, so two commands would have run a draft."""
    if not sha:
        raise FreezeGuard("the study runs only after the freeze: pass --frozen-prereg-sha256 <the SHA-256 the "
                          "director's freeze record gives>")
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise FreezeGuard("--frozen-prereg-sha256 is not a 64-character lower-case hex SHA-256")
    if not prereg.is_file():
        raise FreezeGuard(f"the prereg file is missing: {prereg.name}")
    front = prereg.read_text().split("---")
    status = re.search(r"^status:\s*(\S+)", front[1], re.M) if len(front) > 2 else None
    if status is None or status.group(1) != "FROZEN":
        raise FreezeGuard("the prereg's front matter does not say `status: FROZEN`; only the director sets it")
    if file_hash(prereg, "sha256") != sha:
        raise FreezeGuard("--frozen-prereg-sha256 does not match the prereg file: it changed after the freeze, or "
                          "the hash is not the freeze record's")
    return sha


def check_out(out: Path, data_root: Path) -> Path:
    """Never under a data/ tree, never over an earlier run."""
    for base in t409.guarded_data_dirs(data_root):
        if t409._inside(out, base):
            raise T447Halt(f"refusing to write under a data/ tree: {out}")
    if (out / "results.json").exists():
        raise T447Halt(f"{out} already holds a run; a run is never overwritten")
    return out


@contextlib.contextmanager
def pointed_at(data_root: Path) -> Iterator[None]:
    """The imported engines read data/ under their own checkout; point them at `data_root` and put them back."""
    old = (t311.SUB, b5.SUB, b5.INPUTS, b5.MANIFEST)
    t311.SUB = b5.SUB = data_root / "data/research/substrate_multidecade"
    b5.INPUTS = data_root / "data/research/b5/inputs"
    b5.MANIFEST = b5.INPUTS / "MANIFEST.json"
    try:
        yield
    finally:
        t311.SUB, b5.SUB, b5.INPUTS, b5.MANIFEST = old


def require(path: Path, md5: str) -> Path:
    if not path.is_file():
        raise T447Halt(f"missing input: {path}")
    if file_hash(path, "md5") != md5:
        raise T447Halt(f"input is not the frozen one (md5 differs): {path}")
    return path


def check_inputs(data_root: Path, btc: Path = BTC_PATHS, tax: Path = TAX_SNAPSHOT) -> Dict[str, str]:
    """Every file this study reads, by md5. A stale or rebuilt file halts here, before a return is parsed."""
    pins = {str(data_root / "data/research/substrate_multidecade" / n): m for n, m in b5.SUBSTRATE_MD5.items()}
    for key in ("spy", "bond", "gold", "dgs3mo"):
        rel, m = t409.CONTROL_FILES[key]
        pins[str(data_root / rel)] = m
    pins[str(btc)] = BTC_PATHS_MD5
    pins[str(tax / t409.INPUT_NAMES["shiller"])] = t409.INPUT_MD5["shiller"]
    for p, m in pins.items():
        require(Path(p), m)
    b5.verify_snapshot()
    return {Path(p).name: m for p, m in sorted(pins.items())}


# ================================================================== the engine ====
def exposure_target(px: pd.Series, lag: int) -> pd.Series:
    """T-284/T-298's target exposure: 2 x the share of the three averages the close is above, held `lag` bars
    later. lag=1 is T-298's frozen rule: today's return is earned on yesterday's close. NaN until all three
    averages exist."""
    if lag < 1:
        raise T447Halt("lag < 1 would trade on a price not yet known")
    sig = pd.concat([TrendOverlay(s, enabled=True).exposure(px) for s in SPEEDS], axis=1)
    return (MAX_E * sig.mean(axis=1, skipna=False)).clip(upper=MAX_E).shift(lag)


def damp(target: pd.Series, band: float = BAND) -> pd.Series:
    """T-298: cut at once, add only when the target is more than `band` above what is held."""
    held, out = np.nan, np.full(len(target), np.nan)
    for i, v in enumerate(target.to_numpy(dtype=float)):
        if np.isnan(v):
            if not np.isnan(held):
                raise T447Halt("the target exposure has a hole after its first value")
            continue
        if np.isnan(held) or v < held - TOL or v - held > band + TOL:
            held = v
        out[i] = held
    e = pd.Series(out, index=target.index)
    if bool((e > target + TOL).any()):
        raise T447Halt("invariant broken: held exposure above the target")
    return e


@dataclass(frozen=True)
class Funds:
    """Daily returns of the three things held: the 1x fund (also THE BAR), the 2x fund, and cash."""
    one: pd.Series
    two: pd.Series
    cash: pd.Series


def make_funds(eq_ret: pd.Series, cash: pd.Series, fee: str = "splice", er_1x: float = ER_1X,
               borrow: Optional[pd.Series] = None) -> Funds:
    """fee="splice" (the study): the 1x fund's fee is taken out once, and the 2x fund levers the index before that
    fee, on both sides of the 1993-02-01 splice. The bar IS the arm's own 1x fund, so the two cannot differ.
    fee="t312" (controls only): the published convention. It subtracts the fee again after the splice and adds
    it back before levering on both sides."""
    fee_1x = er_1x / TD
    if fee == "splice":
        before = pd.Series(eq_ret.index < SPLICE, index=eq_ret.index)
        gross = eq_ret + np.where(before, 0.0, fee_1x)
        one = eq_ret - np.where(before, fee_1x, 0.0)
    elif fee == "t312":
        gross, one = eq_ret + fee_1x, eq_ret - fee_1x
    else:
        raise T447Halt(f"unknown fee convention {fee!r}")
    b = cash if borrow is None else borrow
    return Funds(one=one, two=2.0 * gross - (b + SPREAD / TD) - ER_2X / TD, cash=cash)


def weights(e: pd.Series) -> Tuple[pd.Series, pd.Series]:
    """Dollars in the 1x and the 2x fund per dollar of wealth; the rest is cash."""
    return e.where(e <= 1.0, 2.0 - e), (e - 1.0).clip(lower=0.0)


def trade_costs(e: pd.Series, slip_1x: float = SLIP_1X, slip_2x: float = SLIP_2X, legs: str = "both") -> pd.Series:
    """Slippage per bar. legs="both" (the study): every dollar traded in either fund. legs="t312" (controls): the
    published rule, which leaves the 1x side of a 1x<->2x switch free."""
    w1, w2 = weights(e)
    d2 = w2.diff().abs().fillna(0.0)
    d1 = (w1.diff().abs().fillna(0.0) if legs == "both"
          else (e.diff().abs().fillna(0.0) - d2).clip(lower=0.0))
    return d1 * slip_1x + d2 * slip_2x


def audit_costs(e: pd.Series, cost: pd.Series, slip_1x: float, slip_2x: float) -> None:
    """T-315 charged a yearly cost every day and nothing noticed. Cost may fall only on a bar where the exposure
    changed, and its total must equal the dollars traded times the slippage, recounted here trade by trade."""
    ev, cv = e.to_numpy(), cost.to_numpy()
    moved = np.concatenate([[False], np.abs(np.diff(ev)) > TOL])
    if bool((np.abs(cv[~moved]) > 1e-15).any()):
        raise T447Halt("cost audit: a cost was charged on a bar without a trade")
    want = 0.0
    for i in np.nonzero(moved)[0]:
        a, b = ev[i - 1], ev[i]
        one = abs((b if b <= 1 else 2 - b) - (a if a <= 1 else 2 - a))
        want += one * slip_1x + abs(max(b - 1, 0.0) - max(a - 1, 0.0)) * slip_2x
    if abs(cv.sum() - want) > 1e-9 * max(1.0, want):
        raise T447Halt(f"cost audit: charged {cv.sum():.8f} against {want:.8f} for the trades made")


def arm_returns(e: pd.Series, f: Funds, slip_1x: float = SLIP_1X, slip_2x: float = SLIP_2X,
                legs: str = "both") -> pd.Series:
    """Daily net return of holding exposure `e`: cash below 1x, a 1x/2x mix above."""
    w1, w2 = weights(e)
    cost = trade_costs(e, slip_1x, slip_2x, legs)
    if legs == "both":
        audit_costs(e, cost, slip_1x, slip_2x)
    r = w1 * f.one + w2 * f.two + (1.0 - w1 - w2) * f.cash - cost
    if not np.isfinite(r.to_numpy()).all():
        raise T447Halt("non-finite arm return")
    return r


# ================================================================== statistics ====
def log_gap(a: pd.Series, b: pd.Series) -> pd.Series:
    """Daily log-growth difference on identical bars."""
    if not a.index.equals(b.index):
        raise T447Halt("the arm and its comparison are not on the same bars")
    return np.log1p(a) - np.log1p(b)


def interval(d: pd.Series, years: float, block: Optional[int]) -> Dict[str, float]:
    """d(log growth) a year with the project's block bootstrap (MetricsEngine.bootstrap_distribution, moving
    blocks, 1,000 draws). A degenerate result halts: the engine returns zeros for a short series (T-421)."""
    s = MetricsEngine.bootstrap_distribution(d, lambda x: float(x.sum()) / years, n_iterations=N_BOOT,
                                             block_length=block, seed=SEED)
    if s["n_iterations"] != N_BOOT or s["std"] is None or not np.isfinite(s["std"]) or s["std"] < 1e-12:
        raise T447Halt("degenerate bootstrap")
    return {"point": s["point_estimate"], "ci_low": s["ci_low"], "ci_high": s["ci_high"],
            "share_ahead": s["p_above_zero"], "block": s["block_length"]}


def rolling(a: pd.Series, b: pd.Series, years: int) -> Dict[str, float]:
    """Every `years`-long window that starts on the first bar of a month and fits inside the series."""
    idx = a.index
    la = np.concatenate([[0.0], np.log1p(a.to_numpy()).cumsum()])
    lb = np.concatenate([[0.0], np.log1p(b.to_numpy()).cumsum()])
    month = np.asarray(idx.year) * 12 + np.asarray(idx.month)
    starts = np.nonzero(np.concatenate([[True], month[1:] != month[:-1]]))[0]
    rows = []
    for i in starts:
        j = int(idx.searchsorted(idx[i] + pd.DateOffset(years=years)))
        if j >= len(idx):
            break
        rows.append(((la[j] - la[i]) / years, (lb[j] - lb[i]) / years, i))
    if not rows:
        return {"n_windows": 0}
    ga, gb, i0 = (np.array(x) for x in zip(*rows))
    k, m = int(np.argmin(ga)), int(np.argmin(ga - gb))
    return {"n_windows": len(rows), "share_behind": float((ga < gb).mean()),
            "worst_arm_log_per_yr": float(ga[k]), "worst_arm_start": str(idx[int(i0[k])].date()),
            "worst_bar_log_per_yr": float(gb.min()),
            "worst_gap_log_per_yr": float((ga - gb)[m]), "worst_gap_start": str(idx[int(i0[m])].date())}


def describe(r: pd.Series) -> Dict[str, float]:
    eq = oc.eqc(r)
    return {"wealth_10k": oc.wealth(r), "cagr": t311.cagr(eq), "maxdd": t311.maxdd(eq), "bars": int(len(r)),
            "first": str(r.index[0].date()), "last": str(r.index[-1].date())}


def turnover(e: pd.Series, years: float) -> Dict[str, float]:
    w1, w2 = weights(e)
    de = e.diff().abs().fillna(0.0)
    return {"exposure_units_per_yr": float(de.sum() / years),
            "dollars_traded_per_dollar_per_yr": float((w1.diff().abs().sum() + w2.diff().abs().sum()) / years),
            "trade_days_per_yr": float((de > TOL).sum() / years), "mean_exposure": float(e.mean()),
            "share_of_days_above_1x": float((e > 1.0 + TOL).mean()), "share_of_days_below_1x": float((e < 1.0 - TOL).mean())}


# ================================================================== Idea A ====
@dataclass(frozen=True)
class Market:
    px: pd.Series
    ret: pd.Series
    cash: pd.Series


def load_market() -> Market:
    """T-306 equity and cash through T-311's loader (calendar guard asserted). The last bar must be the frozen one."""
    legs, cash = t311.load_substrate(["equity"])
    px = legs["equity"]
    if px.index[-1] != LAST_BAR:
        raise T447Halt(f"the substrate ends {px.index[-1].date()}, not {LAST_BAR.date()}")
    return Market(px=px, ret=px.pct_change().dropna(), cash=cash)


def haircut_market(m: Market, a_year: float) -> Market:
    """The same market with `a_year` less equity return. The price is rebuilt, so the trend rule sees it too."""
    r = oc.erp_haircut(m.ret, a_year)
    return Market(px=pd.concat([pd.Series([1.0], index=m.px.index[:1]), (1.0 + r).cumprod()]), ret=r, cash=m.cash)


def build(m: Market, lag: int = 1, borrow: Optional[pd.Series] = None, slip_2x: float = SLIP_2X) -> Dict[str, pd.Series]:
    """The damped arm, its undamped parent and the bar on every bar where the rule is defined. The exposure is
    computed once on the whole history; windows are cut from the result."""
    target = exposure_target(m.px, lag).reindex(m.ret.index).dropna()
    held = damp(target)
    f = make_funds(m.ret, m.cash.reindex(m.ret.index), borrow=borrow)
    f = Funds(*(s.reindex(target.index) for s in (f.one, f.two, f.cash)))
    return {"damped": arm_returns(held, f, slip_2x=slip_2x), "parent": arm_returns(target, f, slip_2x=slip_2x),
            "bar": f.one, "e": held, "e_parent": target}


def cut(b: Dict[str, pd.Series], start: str, end: str) -> Dict[str, pd.Series]:
    mask = (b["bar"].index >= pd.Timestamp(start)) & (b["bar"].index <= pd.Timestamp(end))
    if int(mask.sum()) < 2 * TD:
        raise T447Halt(f"window {start}..{end} has fewer than two years of bars")
    return {k: v[mask] for k, v in b.items()}


def read(b: Dict[str, pd.Series], blocks: Sequence[Tuple[str, Optional[int]]] = BLOCKS[:1]) -> Dict[str, object]:
    """The two differences with intervals, and the description of the three series."""
    yrs = t399.span_years(b["bar"])
    out: Dict[str, object] = {"years": yrs}
    for name, other in (("vs_bar", "bar"), ("vs_parent", "parent")):
        d = log_gap(b["damped"], b[other])
        out[name] = {lab: interval(d, yrs, L) for lab, L in blocks}
    out["series"] = {k: describe(b[k]) for k in ("damped", "parent", "bar")}
    out["turnover"] = {"damped": turnover(b["e"], yrs), "parent": turnover(b["e_parent"], yrs)}
    out["rolling_10y"] = rolling(b["damped"], b["bar"], 10)
    out["rolling_20y"] = rolling(b["damped"], b["bar"], 20)
    return out


def gap_only(b: Dict[str, pd.Series]) -> Dict[str, object]:
    yrs = t399.span_years(b["bar"])
    return {"years": yrs, "vs_bar": interval(log_gap(b["damped"], b["bar"]), yrs, None),
            "vs_parent": interval(log_gap(b["damped"], b["parent"]), yrs, None)}


def excise(b: Dict[str, pd.Series], a: str, z: str) -> Tuple[Dict[str, pd.Series], float]:
    """Drop the bars a..z from every series (the exposures keep their full-history values); the years kept."""
    idx = b["bar"].index
    gone = (idx >= pd.Timestamp(a)) & (idx <= pd.Timestamp(z))
    if not gone.any():
        raise T447Halt("nothing to excise: the window does not hold 1929-32")
    yrs = t399.span_years(b["bar"]) - (pd.Timestamp(z) - pd.Timestamp(a)).days / 365.25
    return {k: v[~gone] for k, v in b.items()}, yrs


def bridge(m: Market) -> Dict[str, float]:
    """From T-312's published point to the study's, one correction at a time (d log growth a year, primary window)."""
    start, end = (pd.Timestamp(x) for x in WINDOWS[0][1:])
    er = m.ret[(m.ret.index >= start) & (m.ret.index <= end)]
    cr = m.cash.reindex(er.index)
    bar = (er - ER_1X / TD).dropna()
    g = oc.gated_t298(m.px, er, cr)[0]
    yrs = t399.span_years(bar)
    out = {"t312_as_published": float((np.log1p(g).sum() - np.log1p(bar).sum()) / yrs)}
    held = damp(exposure_target(m.px, 1).reindex(m.ret.index).dropna())
    held = held.reindex(er.index)
    for lab, fee, legs in (("lag_corrected", "t312", "t312"), ("fee_corrected", "splice", "t312"),
                           ("both_fund_costs", "splice", "both")):
        f = make_funds(er, cr, fee=fee)
        r = arm_returns(held, f, legs=legs)
        out[lab] = float(log_gap(r, f.one).sum() / t399.span_years(f.one))
    return out


def idea_a(m: Market, tax_dir: Path) -> Dict[str, object]:
    base = build(m)
    res: Dict[str, object] = {"windows": {}}
    for name, a, z in WINDOWS:
        res["windows"][name] = read(cut(base, a, z), BLOCKS if name == PRIMARY else BLOCKS[:1])
    prim = (WINDOWS[0][1], WINDOWS[0][2])
    # harsher financing: B-5's bill/SOFR charge on the borrowed half, to the end of its snapshot
    s2 = m.ret.index[(m.ret.index >= pd.Timestamp(prim[0])) & (m.ret.index <= S2_END)]
    borrow = m.cash.reindex(m.ret.index).copy()
    borrow.loc[s2] = t399.b5_cash_argument(m.px, s2, b5.financing_base())
    end = str(S2_END.date())
    res["financing"] = {"t306_cash": gap_only(cut(base, prim[0], end)),
                        "b5_bill_sofr": gap_only(cut(build(m, borrow=borrow), prim[0], end))}
    late = build(m, lag=2)
    res["fill_one_close_later"] = {PRIMARY: gap_only(cut(late, *prim)),
                                   SPY_ERA: gap_only(cut(late, "1993-02-01", prim[1]))}
    poor = build(haircut_market(m, ERP_HAIRCUT))
    res["equity_premium_2_points_lower"] = {PRIMARY: gap_only(cut(poor, *prim)),
                                            "1927_2026": gap_only(cut(poor, "1926-07-01", prim[1]))}
    long_ = cut(base, "1926-07-01", prim[1])
    kept, yrs = excise(long_, *CUT_1929)
    res["1927_2026_without_1929_32"] = {
        "years": yrs, "vs_bar": interval(log_gap(kept["damped"], kept["bar"]), yrs, None),
        "vs_parent": interval(log_gap(kept["damped"], kept["parent"]), yrs, None)}
    res["slippage_2x_bp"] = {f"{bp:g}": gap_only(cut(build(m, slip_2x=bp / 1e4), *prim)) for bp in SLIP_2X_GRID_BP}
    res["bridge_from_t312"] = bridge(m)
    res["after_tax"] = after_tax(cut(base, *prim), m, tax_dir)
    res["eligibility"] = eligibility_a(res)
    return res


def eligibility_a(res: Dict[str, object]) -> Dict[str, object]:
    """Prereg section 4, applied mechanically. Intervals are quoted and never decide. The comparison with the
    undamped parent is reported and does not decide: damping loses to its parent in a market that truly trends."""
    p = res["windows"][PRIMARY]
    e1 = p["vs_bar"]["auto"]["point"]
    e2 = res["financing"]["b5_bill_sofr"]["vs_bar"]["point"]
    e3 = res["windows"][SPY_ERA]["vs_bar"]["auto"]["point"]
    parent = p["vs_parent"]["auto"]["point"]
    late = res["fill_one_close_later"][PRIMARY]["vs_bar"]["point"]
    tax = res["after_tax"]["taxable_working"]["gap_liquidated"]
    if not all(np.isfinite(x) for x in (e1, e2, e3, parent, late, tax)):
        raise T447Halt("a deciding number is not finite")
    ok = e1 >= 0 and e2 >= 0 and e3 >= 0
    verdict = "INELIGIBLE" if not ok else ("ELIGIBLE" if late >= 0 else "ELIGIBLE_ONLY_IF_FILLED_AT_THE_CLOSE")
    return {"E1_primary_vs_buy_and_hold": e1, "E2_with_b5_financing": e2, "E3_SPY_era": e3,
            "reported_vs_undamped_parent": parent, "fill_one_close_later": late, "after_tax_working": tax,
            "verdict": verdict, "label": None if not ok else ("ROTH_ONLY" if tax < 0 else "NO_TAX_LABEL")}


# ================================================================== after tax ====
def net_year(st: float, lt: float, cf_st: float, cf_lt: float, t_ord: float, t_lt: float) -> Tuple[float, float, float]:
    """Schedule D netting at flat rates: each kind against its own carryover, then one against the other. Unused
    losses carry forward; the $3,000 ordinary offset is ignored. Returns (tax, new_cf_st, new_cf_lt)."""
    s, g = st - cf_st, lt - cf_lt
    if s >= 0 and g >= 0:
        return s * t_ord + g * t_lt, 0.0, 0.0
    if s < 0 and g < 0:
        return 0.0, -s, -g
    tot = s + g
    if tot >= 0:
        return tot * (t_lt if s < 0 else t_ord), 0.0, 0.0
    return 0.0, (-tot if s < 0 else 0.0), (-tot if g < 0 else 0.0)


def simulate_account(e: pd.Series, f: Funds, dy: np.ndarray, t_ord: float, t_lt: float,
                     slip_1x: float = SLIP_1X, slip_2x: float = SLIP_2X) -> Dict[str, object]:
    """One account in dollars and tax lots (T-409's LotBook: highest basis sold first, one lot a month, held 12
    months = long-term). It trades only when the exposure changes, at the close before the bar that earns the new
    exposure, and drifts in between. Dividends are reinvested and taxed in their year. A loss sale is a wash sale
    when the same fund is bought again within 30 days. Tax is paid on the last bar of each year, from cash first."""
    n = len(e)
    w1, w2 = (w.to_numpy() for w in weights(e))
    W = {1: w1, 2: w2}
    dist = {1: dy / TD, 2: np.full(n, DIST_2X / TD)}
    price = {k: np.concatenate([[1.0], np.cumprod(1.0 + r.to_numpy() - dist[k])]) for k, r in ((1, f.one), (2, f.two))}
    cash_r, dates = f.cash.to_numpy(), e.index
    month = np.asarray(dates.year) * 12 + np.asarray(dates.month)
    year_end = np.concatenate([np.asarray(dates.year)[1:] != np.asarray(dates.year)[:-1], [True]])
    moved = np.concatenate([[False], np.abs(np.diff(e.to_numpy())) > TOL])
    buys = {k: dates[moved & (np.diff(W[k], prepend=W[k][0]) > TOL)] for k in (1, 2)}
    books = {1: t409.LotBook(), 2: t409.LotBook()}
    start = 10_000.0
    cash = start
    for k in (1, 2):                                                   # the opening purchase is free, as for the bar
        books[k].buy(start * W[k][0], 1.0, int(month[0]))
        cash -= start * W[k][0] if W[k][0] > 0 else 0.0
    st = lt = qual = ordy = cf_st = cf_lt = paid = 0.0
    nav = np.empty(n)
    for i in range(n):
        t = int(month[i])
        p0, p1 = {k: price[k][i] for k in books}, {k: price[k][i + 1] for k in books}
        if moved[i]:
            total = cash + sum(books[k].value(p0[k]) for k in books)
            gap = {k: total * W[k][i] - books[k].value(p0[k]) for k in books}
            for k in (1, 2):
                if gap[k] < 0:
                    j = buys[k].searchsorted(dates[i])
                    wash = j < len(buys[k]) and (buys[k][j] - dates[i]).days <= 30
                    got, s_, l_ = books[k].sell_hifo(-gap[k], p0[k], t, wash=bool(wash))
                    st, lt, cash = st + s_, lt + l_, cash + got
            cash -= abs(gap[1]) * slip_1x + abs(gap[2]) * slip_2x
            for k in (1, 2):
                if gap[k] > 0:
                    spend = min(gap[k], max(cash, 0.0))
                    books[k].buy(spend, p0[k], t)
                    cash -= spend
        ordy += cash * cash_r[i]
        cash *= 1.0 + cash_r[i]
        for k in (1, 2):
            d = books[k].value(p0[k]) * dist[k][i]
            if d > 0:
                qual, ordy = (qual + d, ordy) if k == 1 else (qual, ordy + d)
                books[k].buy(d, p1[k], t)
        if year_end[i]:
            tax, cf_st, cf_lt = net_year(st, lt, cf_st, cf_lt, t_ord, t_lt)
            tax += qual * t_lt + ordy * t_ord
            st = lt = qual = ordy = 0.0
            paid += tax
            from_cash = min(tax, max(cash, 0.0))
            cash -= from_cash
            rest, held = tax - from_cash, sum(books[k].value(p1[k]) for k in books)
            if rest > 0:
                for k in (1, 2):
                    v = books[k].value(p1[k])
                    if v > 0:
                        _, s_, l_ = books[k].sell_hifo(rest * v / held, p1[k], t)
                        st, lt = st + s_, lt + l_
        nav[i] = cash + sum(books[k].value(p1[k]) for k in books)
    for k in (1, 2):
        _, s_, l_ = books[k].sell_hifo(books[k].value(p1[k]), p1[k], int(month[-1]))
        st, lt = st + s_ - books[k].wash_carry, lt + l_
    final_tax = net_year(st, lt, cf_st, cf_lt, t_ord, t_lt)[0]
    if not np.isfinite(nav).all() or (nav <= 0).any():
        raise T447Halt("the account simulation left the positive numbers")
    return {"nav": pd.Series(nav, index=dates), "liquidated": float(nav[-1] - final_tax), "tax_paid": float(paid),
            "final_tax": float(final_tax)}


def after_tax(b: Dict[str, pd.Series], m: Market, tax_dir: Path) -> Dict[str, object]:
    """Prereg section 5: the damped arm against buy-and-hold in the same account, Roth beside taxable."""
    idx = b["bar"].index
    dp, carried = t409.load_dividend_yield(tax_dir / t409.INPUT_NAMES["shiller"], idx[-1].to_period("M"))
    dy = dp.reindex(idx.to_period("M")).to_numpy(dtype=float)
    if not np.isfinite(dy).all():
        raise T447Halt("the dividend yield does not cover the window")
    f = make_funds(m.ret, m.cash.reindex(m.ret.index))
    f = Funds(*(s.reindex(idx) for s in (f.one, f.two, f.cash)))
    ones = pd.Series(1.0, index=idx)
    yrs = t399.span_years(b["bar"])
    out: Dict[str, object] = {"dividend_yield_mean": float(dy.mean()), "dividend_yield_months_carried": carried}
    for lab, t_ord, t_lt in TAX_ROWS:
        a, h = simulate_account(b["e"], f, dy, t_ord, t_lt), simulate_account(ones, f, dy, t_ord, t_lt)
        ra, rh = (np.concatenate([[x["nav"].iloc[0] / 10_000.0 - 1.0], x["nav"].pct_change().to_numpy()[1:]])
                  for x in (a, h))
        out[lab] = {"gap_liquidated": float(np.log(a["liquidated"] / h["liquidated"]) / yrs),
                    "gap_never_sold": float(np.log(a["nav"].iloc[-1] / h["nav"].iloc[-1]) / yrs),
                    "gap_never_sold_interval_252d": interval(pd.Series(np.log1p(ra) - np.log1p(rh), index=idx), yrs, 252),
                    "damped": {k: a[k] for k in ("liquidated", "tax_paid", "final_tax")},
                    "buy_and_hold": {k: h[k] for k in ("liquidated", "tax_paid", "final_tax")}}
    return out


# ================================================================== Idea B ====
def load_btc_paths(path: Path = BTC_PATHS) -> pd.DataFrame:
    """T-272's own daily paths ($10,000 each): A = the base sleeve, B = 95 % of it + the 5 % bitcoin leg."""
    d = pd.read_parquet(require(path, BTC_PATHS_MD5)).set_index("date")[["shadow_A", "shadow_B"]].astype(float)
    if str(d.index[0].date()) != BTC_WINDOW[0] or str(d.index[-1].date()) != BTC_WINDOW[1]:
        raise T447Halt("the T-272 paths do not span the published window")
    return d.rename(columns={"shadow_A": "A", "shadow_B": "B"})


def implied_leg(d: pd.DataFrame) -> pd.Series:
    """The bitcoin leg's daily return, solved from B = 0.95 A + 0.05 leg. No bitcoin price is on disk."""
    r = d.pct_change().dropna()
    return (r["B"] - (1.0 - BTC_W) * r["A"]) / BTC_W


@contextlib.contextmanager
def corrected_sleeve(n: int) -> Iterator[None]:
    """T-311's sleeve with two conventions put right, for a window after the splice. (1) SPY's price is already
    net of its fee, so the equity leg pays it once, like the bar. (2) The published code multiplies a flip's cost
    by the leg's weight twice (once inside the leg, once when the legs are averaged), so it charges 1/n of it."""
    old = (t311.ER, t311.TXN)
    t311.ER, t311.TXN = {**t311.ER, "equity": 0.0}, t311.TXN * n
    try:
        yield
    finally:
        t311.ER, t311.TXN = old


def idea_b(m: Market, btc: Path) -> Dict[str, object]:
    d = load_btc_paths(btc)
    old, leg = d.pct_change().dropna(), implied_leg(d)
    legs, cash = t311.load_substrate(["equity", "bond", "gold"])
    if leg.index[0] < SPLICE:
        raise T447Halt("Idea B's corrections hold only after the splice")
    with corrected_sleeve(len(legs)):
        base = t311.sleeve_returns(legs, cash).reindex(leg.index)
    bar = make_funds(m.ret, m.cash.reindex(m.ret.index)).one.reindex(leg.index)
    if base.isna().any() or bar.isna().any():
        raise T447Halt("the current substrate does not cover T-272's bars")
    new = (1.0 - BTC_W) * base + BTC_W * leg
    yrs = t399.span_years(leg)
    out: Dict[str, object] = {"years": yrs, "series": {k: describe(s) for k, s in (
        ("with_btc_current_base", new), ("base_current", base), ("bar", bar),
        ("with_btc_t272", old["B"]), ("base_t272", old["A"]))}}
    for lab, a, b in (("with_btc_vs_bar", new, bar), ("with_btc_vs_base", new, base), ("base_vs_bar", base, bar),
                      ("t272_with_btc_vs_base", old["B"], old["A"])):
        out[lab] = {n: interval(log_gap(a, b), yrs, L) for n, L in BLOCKS}
    point = out["with_btc_vs_bar"]["auto"]["point"]
    out["eligibility"] = {"E1_vs_buy_and_hold": point, "verdict": "ELIGIBLE" if point >= 0 else "INELIGIBLE"}
    return out


# ================================================================== controls ====
def run_t298_script(data_root: Path) -> Dict[str, object]:
    """Execute T-298's own script unchanged except for its hard-coded checkout, which no longer exists."""
    src = T298_SCRIPT.read_text()
    if src.count(T298_DEAD_ROOT) != 1:
        raise T447Halt("T-298's script is not the one this control was written for")
    ns: Dict[str, object] = {"__name__": "t298_reproduction"}
    path, flag = list(sys.path), sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            exec(compile(src.replace(T298_DEAD_ROOT, f"ROOT = {str(data_root)!r}"), str(T298_SCRIPT), "exec"), ns)
    finally:
        sys.path[:], sys.dont_write_bytecode = path, flag
    return ns


def _row(rows: List[Dict[str, object]], name: str, target: float, got: float, tol: float) -> None:
    rows.append({"control": name, "target": target, "got": float(got), "pass": bool(abs(got - target) <= tol)})


def settle(rows: List[Dict[str, object]]) -> Dict[str, object]:
    """One missed target halts everything."""
    bad = [r["control"] for r in rows if not r["pass"]]
    if bad or not rows:
        raise T447Halt("controls FAILED, nothing may be quoted: " + "; ".join(map(str, bad)))
    return {"rows": rows, "all_pass": True}


def controls(data_root: Path, btc: Path = BTC_PATHS) -> Dict[str, object]:
    """Published numbers only. Raises unless every one is met."""
    rows: List[Dict[str, object]] = []
    # T-298, its own code, its own window
    ns = run_t298_script(data_root)
    common = ns["common"]
    _row(rows, "T-298 bar $", PUB_T298["bar"], ns["BAR"], 0.5)
    for lab, e in (("v1", ns["e_target"]), ("damped", ns["e_asym"])):
        for bp, want in PUB_T298[lab].items():
            got = ns["stats"](ns["arm"](e, bp).reindex(common).dropna())["wealth"]
            _row(rows, f"T-298 {lab} @{bp} bp $", want, got, 0.5)
    a5 = ns["arm"](ns["e_asym"], 5).reindex(common).dropna()
    for lab, keys in (("ci_vs_bar", ("lo", "hi")), ("ci_vs_v1", ("lo2", "hi2"))):      # the script's own intervals
        for want, k in zip(PUB_T298[lab], keys):
            _row(rows, f"T-298 {lab}", want, ns[k], 0.005)
    # the study's engine, set to T-298's conventions, is T-298
    spy, rf = ns["spy"], ns["rf"]
    f = make_funds(ns["spy_tr"].dropna(), rf.reindex(ns["spy_tr"].dropna().index), fee="t312", er_1x=ns["SPY_ER"])
    tgt = exposure_target(spy, 1)
    same_e = float((tgt.reindex(common) - ns["e_target"].reindex(common)).abs().max())
    mine = damp(tgt.reindex(f.one.index).dropna())
    r = arm_returns(mine, Funds(*(s.reindex(mine.index) for s in (f.one, f.two, f.cash))),
                    slip_1x=ns["SPY_SLIP"] + ns["TXN"], slip_2x=5e-4 + ns["TXN"], legs="t312")
    _row(rows, "engine vs T-298's code: largest exposure gap", 0.0, same_e, 1e-12)
    _row(rows, "engine vs T-298's code: largest daily return gap", 0.0, float((r.reindex(common) - a5).abs().max()), 1e-12)
    # T-312, its own code on the T-306 substrate; then the study's engine set to T-312's conventions (lag TWO)
    m = load_market()
    for lab, (start, bar_d, arm_d, ci) in PUB_T312.items():
        er = m.ret[m.ret.index >= pd.Timestamp(start)]
        cr = m.cash.reindex(er.index)
        bar = (er - ER_1X / TD).dropna()
        g, viol, _ = oc.gated_t298(m.px, er, cr)
        _row(rows, f"T-312 {lab} bar $", bar_d, oc.wealth(bar), 0.5)
        _row(rows, f"T-312 {lab} damped $", arm_d, oc.wealth(g), 0.5)
        s = t399.arm_stats(g, bar)                                          # T-312's own draws (T-399 tests it)
        for want, key in zip(ci, ("dw_lo", "dw_hi")):
            _row(rows, f"T-312 {lab} CI", want, s[key], 0.5)
        _row(rows, f"T-312 {lab} invariant violations", 0, viol, 0)
        if lab == "1968":
            for want, key in zip(PUB_T399_GATED, ("dlog_per_yr", "dlog_lo", "dlog_hi")):
                _row(rows, f"T-399 on T-312's damped arm, {key}, %/yr", want, s[key] * 100, 0.005)
        f = make_funds(er, cr, fee="t312")
        e2 = damp(exposure_target(m.px, 2).reindex(er.index).iloc[1:])      # T-312 starts its state one bar in
        r = arm_returns(e2, Funds(*(s.reindex(e2.index) for s in (f.one, f.two, f.cash))), legs="t312")
        _row(rows, f"engine at lag 2 vs T-312's code, {lab}: largest daily return gap", 0.0,
             float((r - g).abs().max()), 1e-12)
    # T-311, its own arms on the common bars of its 2-asset window
    legs, cash = t311.load_substrate(["equity", "bond"])
    arms = {"TREND SLEEVE": t311.sleeve_returns(legs, cash), "buy-hold EQUITY": t311.buyhold_equity(legs)}
    start = max(r.index[0] for r in arms.values())
    for k, want in PUB_T311.items():
        eq = oc.eqc(arms[k][arms[k].index >= start])
        _row(rows, f"T-311 {k} $", want, 10_000 * eq.iloc[-1] / eq.iloc[0], 0.5)
    # T-272: the stored paths end on the published dollars, and the recovered leg rebuilds B from A
    d = load_btc_paths(btc)
    for k, want in PUB_T272.items():
        _row(rows, f"T-272 {k} $", want, d[k].iloc[-1], 0.5)
    ra = d.pct_change().dropna()
    again = 10_000 * float((1 + (1 - BTC_W) * ra["A"] + BTC_W * implied_leg(d)).prod())
    _row(rows, "T-272 B rebuilt from A and the recovered leg $", d["B"].iloc[-1], again, 0.01)
    for k, v in input_identity(data_root).items():
        _row(rows, f"Idea B input, {k}: largest daily return gap, T-272's file vs today's substrate", 0.0, v, 1e-12)
    return settle(rows)


def input_identity(data_root: Path) -> Dict[str, float]:
    """Idea B: are T-272's three base-sleeve price files the same series as today's substrate on its window (with
    the 210 bars its trend rule looks back)? Inputs only; no strategy return is computed."""
    legs, _ = t311.load_substrate(["equity", "bond", "gold"])
    native = {k: t311._leg(k) for k in legs}
    files = {"equity": ("spy", "Close"), "bond": ("bond", None), "gold": ("gold", None)}
    out = {}
    for k, (key, col) in files.items():
        x = pd.read_csv(data_root / t409.CONTROL_FILES[key][0], parse_dates=[0], index_col=0)
        x = (x[col] if col else x.iloc[:, 0]).astype(float).sort_index().pct_change().loc["2014-06-01":BTC_WINDOW[1]]
        y = native[k].pct_change().loc["2014-06-01":BTC_WINDOW[1]]
        if not x.index.equals(y.index):
            raise T447Halt(f"{k}: the two files are not on the same bars")
        out[k] = float((x - y).abs().max())
    return out


# ================================================================== commands ====
def print_controls(c: Dict[str, object]) -> None:
    for r in c["rows"]:
        print(f"  {'PASS' if r['pass'] else 'FAIL'}  {r['control']:<86} target {r['target']:>14,.2f}  got "
              + (f"{r['got']:>14,.2f}" if abs(r["got"]) >= 0.01 or r["got"] == 0 else f"{r['got']:>14.2e}"))


def cmd_controls(args: argparse.Namespace) -> int:
    root = Path(args.data_root).resolve()
    with pointed_at(root):
        check_inputs(root)
        print_controls(controls(root))
    print("every control passes; no new result was computed")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    sha = check_freeze(args.frozen_prereg_sha256)                # before any input is opened
    root, out = Path(args.data_root).resolve(), Path(args.out)
    check_out(out, root)
    with pointed_at(root):
        pins = check_inputs(root)
        ctl = controls(root)
        print_controls(ctl)
        m = load_market()
        res = {"task": "T-447", "idea_a": idea_a(m, TAX_SNAPSHOT), "idea_b": idea_b(m, BTC_PATHS), "controls": ctl,
               "provenance": {"prereg_sha256": sha, "input_md5": pins, "script_sha256": file_hash(Path(__file__), "sha256"),
                              "metrics_engine_sha256": file_hash(ROOT / "core/metrics_engine.py", "sha256"),
                              "bootstrap": {"draws": N_BOOT, "seed": SEED}}}
    text = json.dumps(res, sort_keys=True, indent=1, allow_nan=False)         # a NaN halts before anything is written
    digest = t409.canonical_md5(res)
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(text)
    (out / "results.md5").write_text(digest + "\n")
    print(json.dumps({"A": res["idea_a"]["eligibility"], "B": res["idea_b"]["eligibility"]}, indent=1))
    print(f"results md5 {digest}")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("controls", help="reproduce published numbers only")
    c.add_argument("--data-root", required=True)
    c.set_defaults(fn=cmd_controls)
    r = sub.add_parser("run", help="the study; refuses without the frozen prereg's SHA-256")
    r.add_argument("--data-root", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--frozen-prereg-sha256", dest="frozen_prereg_sha256", default=None)
    r.set_defaults(fn=cmd_run)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
