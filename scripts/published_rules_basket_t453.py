"""T-453: five published rule sets as sleeves of ONE portfolio stacked on SPY.

Prereg: docs/Sources/prereg_published_rules_basket_t453_2026-12-22.md. Standalone; touches no engine.
The 101 formulas are not stored here (WorldQuant keeps the rights): --alphas-dir points at a checkout holding
`alphas.py` and `_formulas.py`.

    python scripts/published_rules_basket_t453.py fetch --out DIR
    python scripts/published_rules_basket_t453.py run   --out DIR --alphas-dir DIR2
    python scripts/published_rules_basket_t453.py followup --out DIR --alphas-dir DIR2   # exploratory, after run
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.request
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
from typing import Callable, Dict, List, Tuple

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
START, SPLIT, END = pd.Timestamp("2008-01-02"), pd.Timestamp("2017-01-01"), pd.Timestamp("2026-12-21")
WARM = pd.Timestamp("2007-01-03")
TURTLE = {"SPY": "eq", "QQQ": "eq", "IWM": "eq", "EFA": "eq", "EEM": "eq", "TLT": "bd", "IEF": "bd", "GLD": "mt",
          "SLV": "mt", "USO": "en", "UNG": "en", "UUP": "fx", "FXE": "fx", "FXY": "fx", "DBA": "ag"}
BOXES = {"growth_up": ["SPY", "DBC", "LQD", "EMB"], "growth_dn": ["IEF", "TLT", "TIP"],
         "infl_up": ["TIP", "DBC", "EMB"], "infl_dn": ["SPY", "IEF", "TLT"]}
AW = sorted({a for v in BOXES.values() for a in v})
SECTOR_ETF = {"Technology": "XLK", "Communication Services": "XLK", "Consumer Cyclical": "XLY",
              "Consumer Discretionary": "XLY", "Consumer Defensive": "XLP", "Consumer Staples": "XLP",
              "Healthcare": "XLV", "Health Care": "XLV", "Financial Services": "XLF", "Financials": "XLF",
              "Financial": "XLF", "Real Estate": "XLF", "Energy": "XLE", "Industrials": "XLI", "Materials": "XLB",
              "Basic Materials": "XLB", "Utilities": "XLU"}
SECTORS = sorted(set(SECTOR_ETF.values()))
# names config/sector_map.json does not carry
EXTRA = {"XLK": "AMD ACN INTC INTU TXN IBM QCOM AMAT NOW ADI LRCX PANW MU SNOW PLTR FI SQ VZ TMUS",
         "XLV": "TMO ABT DHR AMGN SYK ELV MDT GILD ISRG VRTX REGN ZTS BSX CI CVS BDX", "XLP": "PM MDLZ MO",
         "XLF": "BRK-B SPGI BLK AXP MMC C PGR SCHW COIN MARA RIOT", "XLI": "UPS RTX DE LMT ADP ETN UBER",
         "XLY": "LOW BKNG TJX DKNG ABNB", "XLE": "EOG"}
DROPPED = {"MARA", "RIOT", "DHR"}  # amendment 1: broken price histories, removed before any result was seen
COST, BORROW, SPREAD, TARGET, CAP = 5.0, 0.0030, 0.0050, 0.10, 4.0
FIELDS = ("open", "high", "low", "close", "volume")


# ------------------------------------------------------------------ data
def stocks() -> List[str]:
    etfs = set(TURTLE) | set(AW) | set(SECTORS)
    return [t for t in (x.replace(".", "-") for x in json.loads((ROOT / "config/universe.json").read_text()))
            if t not in etfs]


def sector_of(names: List[str]) -> Dict[str, str]:
    known = json.loads((ROOT / "config/sector_map.json").read_text())
    extra = {t: e for e, v in EXTRA.items() for t in v.split()}
    got = {s: extra.get(s) or SECTOR_ETF.get(known.get(s, "")) for s in names}
    if None in got.values():
        raise SystemExit(f"HALT: no sector for {[s for s, e in got.items() if e is None]}")
    return got


def fetch_one(sym: str) -> Tuple[str, pd.DataFrame | None]:
    p1, p2 = int(pd.Timestamp("2005-06-01").timestamp()), int(pd.Timestamp("2026-12-22").timestamp())
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1={p1}&period2={p2}"
           "&interval=1d&events=div%2Csplit")
    for k in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            res = json.loads(urllib.request.urlopen(req, timeout=20).read())["chart"]["result"][0]
            q = res["indicators"]["quote"][0]
            df = pd.DataFrame({f: q[f] for f in FIELDS}, dtype=float)
            adj = pd.Series(res["indicators"]["adjclose"][0]["adjclose"], dtype=float) / df["close"]
            for f in FIELDS[:4]:
                df[f] *= adj
            df.index = pd.to_datetime(res["timestamp"], unit="s").tz_localize("UTC").tz_convert(
                "America/New_York").tz_localize(None).normalize()
            return sym, df[~df.index.duplicated()].dropna(subset=["close"])
        except Exception as e:  # noqa: BLE001 - retried, then reported and halted on by load()
            err = e
            time.sleep(1.5 * (k + 1))
    print(f"  {sym}: {err!r}")
    return sym, None


def fetch(out: Path) -> None:
    syms = sorted(set(TURTLE) | set(AW) | set(SECTORS) | {"PREMX", "^IRX"} | set(stocks()))
    with ThreadPoolExecutor(6) as ex:
        got = dict(ex.map(fetch_one, syms))
    pd.to_pickle({k: v for k, v in got.items() if v is not None}, out / "prices.pkl")
    print(f"fetched {sum(v is not None for v in got.values())} of {len(syms)}; missing "
          f"{[k for k, v in got.items() if v is None]}")


def load(out: Path) -> Tuple[Dict[str, pd.DataFrame], pd.Series, List[str]]:
    raw = pd.read_pickle(out / "prices.pkl")
    need = sorted(set(TURTLE) | set(AW) | set(SECTORS) | {"PREMX", "^IRX"})
    missing = [s for s in need if s not in raw]
    if missing:
        raise SystemExit(f"HALT: missing {missing}")
    names = [s for s in stocks() if s in raw and s not in DROPPED]
    if len(names) < 80:
        raise SystemExit(f"HALT: only {len(names)} stocks")
    cal = raw["SPY"].index
    cal = cal[cal <= END]
    p = {f: pd.DataFrame({s: raw[s][f] for s in need + names if s not in ("^IRX", "PREMX")}).reindex(cal)
         for f in FIELDS}
    first = raw["EMB"].index[0]
    prox = raw["PREMX"]["close"].reindex(cal).ffill()
    old = cal < first
    spliced = prox[old] * (raw["EMB"]["close"].iloc[0] / prox.iloc[cal.searchsorted(first)])
    for f in FIELDS[:4]:
        p[f].loc[old, "EMB"] = spliced
    for f in FIELDS[:4]:
        p[f] = p[f].ffill(limit=3)
    bad = (p["close"] <= 0).to_numpy().sum()
    if bad:
        raise SystemExit(f"HALT: {bad} non-positive closes")
    rf = (raw["^IRX"]["close"].reindex(cal).ffill().bfill() / 100 / 252).clip(lower=0)
    return p, rf, names


# ------------------------------------------------------------------ execution (S2-S5): signal at close, trade at next open
def execute(W: pd.DataFrame, p: Dict[str, pd.DataFrame], rf: pd.Series, bp: float) -> pd.Series:
    c, o = p["close"][W.columns], p["open"][W.columns]
    night, day = (o / c.shift(1) - 1).fillna(0.0), (c / o - 1).fillna(0.0)
    new, old = W.shift(1).fillna(0.0), W.shift(2).fillna(0.0)
    gross = (old * night).sum(axis=1) + (new * day).sum(axis=1)
    net = new.sum(axis=1)
    carry = rf * net + SPREAD / 252 * net.clip(lower=0) + BORROW / 252 * (-new.clip(upper=0)).sum(axis=1)
    return gross - carry - (new - old).abs().sum(axis=1) * bp / 1e4


# ------------------------------------------------------------------ S1
def turtle_one(system: int, p: Dict[str, pd.DataFrame], rf: pd.Series, bp: float) -> pd.Series:
    names = list(TURTLE)
    O, H, L, C = (p[f][names].to_numpy() for f in FIELDS[:4])
    T, M = C.shape
    pc = np.vstack([np.full((1, M), np.nan), C[:-1]])
    tr = np.fmax(np.fmax(H - L, np.abs(H - pc)), np.abs(L - pc))
    N = np.full((T, M), np.nan)
    for j in range(M):
        ok = np.flatnonzero(np.isfinite(tr[:, j]) & np.isfinite(pc[:, j]))
        if len(ok) < 21:
            continue
        N[ok[0] + 19, j] = np.nanmean(tr[ok[0]:ok[0] + 20, j])
        for t in range(ok[0] + 20, T):
            N[t, j] = (19 * N[t - 1, j] + (tr[t, j] if np.isfinite(tr[t, j]) else N[t - 1, j])) / 20

    def chan(a: np.ndarray, n: int, fn: str) -> np.ndarray:
        return getattr(pd.DataFrame(a).shift(1).rolling(n), fn)().to_numpy()

    n_in, n_out = (20, 10) if system == 1 else (55, 20)
    hi, lo, hx, lx = chan(H, n_in, "max"), chan(L, n_in, "min"), chan(H, n_out, "max"), chan(L, n_out, "min")
    h55, l55 = chan(H, 55, "max"), chan(L, 55, "min")
    cash, year_eq = 1.0, 1.0
    pos: List[dict | None] = [None] * M
    virt: List[dict | None] = [None] * M
    won = [False] * M
    eq, netf, shortf = np.full(T, np.nan), np.zeros(T), np.zeros(T)
    years = p["close"].index.year
    k = bp / 1e4

    def held(j: int) -> float:
        return pos[j]["d"] * sum(u[1] for u in pos[j]["u"]) if pos[j] else 0.0

    def units(d: int, grp: str | None = None) -> int:
        return sum(len(q["u"]) for i, q in enumerate(pos) if q and q["d"] == d
                   and (grp is None or TURTLE[names[i]] == grp))

    prev = 1.0
    for t in range(max(int(p["close"].index.searchsorted(WARM)), 1), T):
        if years[t] != years[t - 1]:
            year_eq = prev
        size = max(prev * (1 - 0.2 * np.floor(max(0.0, (year_eq - prev) / year_eq) / 0.10)), 0.0)
        gross = sum(abs(held(j)) * O[t, j] for j in range(M) if pos[j])
        for j in range(M):
            if not (np.isfinite(O[t, j]) and np.isfinite(N[t - 1, j]) and np.isfinite(hi[t, j])):
                continue
            o, h, l, n = O[t, j], H[t, j], L[t, j], N[t - 1, j]
            if system == 1:
                v = virt[j]
                if v:
                    if (v["d"] > 0 and l <= v["e"] - 2 * v["n"]) or (v["d"] < 0 and h >= v["e"] + 2 * v["n"]):
                        won[j], virt[j] = False, None
                    elif (v["d"] > 0 and l <= lx[t, j]) or (v["d"] < 0 and h >= hx[t, j]):
                        won[j], virt[j] = True, None
                elif h > hi[t, j]:
                    virt[j] = {"d": 1, "e": max(o, hi[t, j]), "n": n}
                elif l < lo[t, j]:
                    virt[j] = {"d": -1, "e": min(o, lo[t, j]), "n": n}
            q = pos[j]
            if q:
                d, sh, px = q["d"], abs(held(j)), None
                if (d > 0 and l <= q["s"]) or (d < 0 and h >= q["s"]):
                    px = min(o, q["s"]) if d > 0 else max(o, q["s"])
                elif (d > 0 and l <= lx[t, j]) or (d < 0 and h >= hx[t, j]):
                    px = min(o, lx[t, j]) if d > 0 else max(o, hx[t, j])
                if px is not None:
                    cash += d * sh * px - sh * px * k
                    pos[j] = None
                    continue
            cand = []
            if q and len(q["u"]) < 4:
                trig = q["u"][-1][0] + q["d"] * 0.5 * q["u"][-1][2]
                for _ in range(4 - len(q["u"])):
                    if (q["d"] > 0 and h >= trig) or (q["d"] < 0 and l <= trig):
                        cand.append((q["d"], max(o, trig) if q["d"] > 0 else min(o, trig), q["u"][-1][2]))
                        trig = cand[-1][1] + q["d"] * 0.5 * q["u"][-1][2]
            elif not q:
                up, dn = h > hi[t, j], l < lo[t, j]
                if up != dn:
                    d, px = (1, max(o, hi[t, j])) if up else (-1, min(o, lo[t, j]))
                    if system == 1 and won[j]:
                        if d > 0 and h > h55[t, j]:
                            px = max(o, h55[t, j])
                        elif d < 0 and l < l55[t, j]:
                            px = min(o, l55[t, j])
                        else:
                            d = 0
                    if d:
                        cand.append((d, px, n))
            for d, px, nn in cand:
                sh = 0.01 * size / nn
                if units(d, TURTLE[names[j]]) >= 6 or units(d) >= 12 or gross + sh * px > 2 * prev:
                    break
                cash -= d * sh * px + sh * px * k
                gross += sh * px
                if pos[j] is None:
                    pos[j] = {"d": d, "u": []}
                pos[j]["u"].append((px, sh, nn))
                pos[j]["s"] = px - d * 2 * nn
        val = np.array([held(j) * C[t, j] if pos[j] else 0.0 for j in range(M)])
        prev = eq[t] = cash + val.sum()
        netf[t], shortf[t] = val.sum() / prev, -val[val < 0].sum() / prev
    r = pd.Series(eq, index=p["close"].index).pct_change()
    nf, sf = pd.Series(netf, r.index).shift(1).fillna(0), pd.Series(shortf, r.index).shift(1).fillna(0)
    return (r - rf * nf - SPREAD / 252 * nf.clip(lower=0) - BORROW / 252 * sf).fillna(0.0)


# ------------------------------------------------------------------ S2
def weights_all_weather(p: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    r = p["close"][AW].pct_change()
    W = pd.DataFrame(np.nan, r.index, AW)
    ends = r.index[(r.index.to_series().dt.month != r.index.to_series().shift(-1).dt.month).to_numpy()]
    for d in ends:
        h = r.loc[:d].iloc[-252:]
        if len(h) < 252 or h.isna().any().any():
            continue
        iv = 1 / h.std()
        box = {b: iv[a] / iv[a].sum() for b, a in BOXES.items()}
        cov = pd.DataFrame({b: h[w.index] @ w for b, w in box.items()}).cov().to_numpy()
        b = np.ones(4) / 4
        for _ in range(500):
            rc = b * (cov @ b)
            b = b * np.sqrt(rc.mean() / rc)
            b /= b.sum()
        w = pd.Series(0.0, AW)
        for bi, bw in zip(b, box.values()):
            w[bw.index] += bi * bw
        W.loc[d] = w
    return W.ffill().fillna(0.0)


# ------------------------------------------------------------------ S3
def _alpha_rank(job: Tuple[int, str, dict, dict]) -> Tuple[int, np.ndarray | None, str]:
    n, d, data, sector = job
    if d not in sys.path:
        sys.path.append(d)
    import alphas as A  # the checkout named by --alphas-dir
    try:
        with np.errstate(all="ignore"):
            a = A.evaluate(n, data, sector, (data["high"] + data["low"] + data["close"]) / 3)
    except A.Skip as e:
        return n, None, str(e)
    k = a.where(data["close"].notna()).rank(axis=1)
    return n, (k.sub(k.mean(axis=1), axis=0).div(k.count(axis=1).clip(lower=1), axis=0)).fillna(0).to_numpy(
        np.float32), ""


def weights_alphas(p: Dict[str, pd.DataFrame], names: List[str], adir: str, info: dict | None = None) -> pd.DataFrame:
    data = {f: p[f][names] for f in FIELDS}
    sector = sector_of(names)
    with ProcessPoolExecutor(4) as ex:
        got = list(ex.map(_alpha_rank, [(n, adir, data, sector) for n in range(1, 102)]))
    used = [(n, a) for n, a, _ in got if a is not None]
    if len(used) < 60:
        raise SystemExit(f"HALT: only {len(used)} formulas ran")
    comp = pd.DataFrame(sum(a.astype(float) for _, a in used), data["close"].index, names).where(data["close"].notna())
    if info is not None:
        fwd = (data["close"].shift(-1) / data["open"].shift(-1) - 1).rank(axis=1)
        fwd = fwd.sub(fwd.mean(axis=1), axis=0).fillna(0).to_numpy()
        sel = (comp.index >= START)[:, None]
        info["alphas_used"] = len(used)
        info["alphas_skipped"] = {n: w for n, a, w in got if a is None}
        info["alphas_positive_next_session"] = int(sum(float((a * fwd * sel).sum()) > 0 for _, a in used))
    k = comp.rank(axis=1)
    k = k.sub(k.mean(axis=1), axis=0)
    W = k.div(k.abs().sum(axis=1).replace(0, np.nan), axis=0)
    return W.where(k.count(axis=1) >= 30).fillna(0.0)


# ------------------------------------------------------------------ S4
def weights_stat_arb(p: Dict[str, pd.DataFrame], names: List[str]) -> pd.DataFrame:
    etf = [sector_of(names)[s] for s in names]
    r = p["close"].pct_change()
    R, I = r[names].to_numpy(), r[etf].to_numpy()
    cols = sorted(set(etf))
    T, M = R.shape
    state, WS, WE = np.zeros(M), np.zeros((T, M)), np.zeros((T, len(cols)))
    onehot = np.array([[e == c for c in cols] for e in etf], dtype=float)
    bmax = np.exp(-(252 / 30) / 252)
    for t in range(max(60, int(r.index.searchsorted(WARM))), T):
        a, b = R[t - 59:t + 1], I[t - 59:t + 1]
        ok = ~(np.isnan(a).any(0) | np.isnan(b).any(0))
        s, beta = np.full(M, np.nan), np.zeros(M)
        if ok.sum() >= 20:
            a, b = a[:, ok], b[:, ok]
            db = b - b.mean(0)
            be = (db * (a - a.mean(0))).sum(0) / (db ** 2).sum(0)
            X = np.cumsum(a - a.mean(0) - be * db, axis=0)
            x, y = X[:-1], X[1:]
            ar = ((x - x.mean(0)) * (y - y.mean(0))).sum(0) / ((x - x.mean(0)) ** 2).sum(0)
            c = y.mean(0) - ar * x.mean(0)
            z = y - c - ar * x
            good = (ar > 0) & (ar < bmax)
            ar_ = np.where(good, ar, 0.5)
            m = c / (1 - ar_)
            m = m - (m[good].mean() if good.any() else 0.0)
            sc = (X[-1] - m) / np.sqrt((z ** 2).mean(0) / (1 - ar_ ** 2))
            s[ok], beta[ok] = np.where(good, sc, np.nan), be
        flat = state == 0
        with np.errstate(invalid="ignore"):
            state = np.where(flat & (s < -1.25), 1.0, np.where(flat & (s > 1.25), -1.0, state))
            state = np.where((state == 1) & ~(s < -0.50), 0.0, state)
            state = np.where((state == -1) & ~(s > 0.75), 0.0, state)
        WS[t] = state / M
        WE[t] = -((state * beta) @ onehot) / M
    return pd.concat([pd.DataFrame(WS, r.index, names), pd.DataFrame(WE, r.index, cols)], axis=1)


# ------------------------------------------------------------------ S5
def weights_pairs(p: Dict[str, pd.DataFrame], names: List[str]) -> pd.DataFrame:
    c, v = p["close"][names], p["volume"][names]
    W = np.zeros(c.shape)
    first = max(int(c.index.searchsorted(WARM)), 252)
    for t0 in range(first, len(c), 126):
        f = c.iloc[t0 - 252:t0]
        live = np.flatnonzero((f.notna().all() & (v.iloc[t0 - 252:t0] > 0).all()).to_numpy())
        x = (f / f.iloc[0]).to_numpy()[:, live]
        sq = (x ** 2).sum(0)
        dist = sq[:, None] + sq[None, :] - 2 * x.T @ x
        iu = np.triu_indices(len(live), 1)
        for q in np.argsort(dist[iu], kind="stable")[:20]:
            i, j = live[iu[0][q]], live[iu[1][q]]
            base = f.iloc[0]
            sd = (f.iloc[:, i] / base.iloc[i] - f.iloc[:, j] / base.iloc[j]).std()
            s = (c.iloc[t0:t0 + 126, i] / base.iloc[i] - c.iloc[t0:t0 + 126, j] / base.iloc[j]).to_numpy()
            side = 0
            for h, val in enumerate(s):
                if side == 0:
                    side = 1 if val > 2 * sd else -1 if val < -2 * sd else 0
                elif side * val <= 0:
                    side = 0
                if h == 125:
                    side = 0
                W[t0 + h, i] -= side / 20
                W[t0 + h, j] += side / 20
    return pd.DataFrame(W, c.index, names)


# ------------------------------------------------------------------ portfolio and statistics
def scale_to_target(r: pd.Series) -> pd.Series:
    r = r.loc[WARM:]
    vol = r.rolling(252, min_periods=63).std().shift(2) * np.sqrt(252)
    vol = vol.where(vol > 1e-12)
    month = r.index.to_period("M")
    s = (TARGET / vol).clip(upper=CAP).groupby(month).transform("first")
    return (r * s.fillna(0.0)).loc[START:END]


def boot(x: np.ndarray, stat: Callable[[np.ndarray], np.ndarray], block: int = 63, n: int = 5000) -> Tuple[float, float]:
    rng = np.random.default_rng(453)
    T, k = len(x), int(np.ceil(len(x) / block))
    out = []
    for _ in range(n // 250):
        st = rng.integers(0, T - block + 1, size=(250, k))
        idx = (st[:, :, None] + np.arange(block)).reshape(250, -1)[:, :T]
        out.append(stat(x[idx]))
    lo, hi = np.percentile(np.concatenate(out), [2.5, 97.5])
    return float(lo), float(hi)


def growth(a: pd.Series, b: pd.Series | float = 0.0) -> dict:
    d = (np.log1p(a) - (np.log1p(b) if isinstance(b, pd.Series) else b)).to_numpy()
    lo, hi = boot(d, lambda z: z.mean(axis=1) * 252)
    m = d.mean() * 252
    return {"per_year": m, "ci": [lo, hi], "t_boot": m / ((hi - lo) / 3.92)}


def sharpe(r: pd.Series) -> dict:
    x = r.to_numpy()
    lo, hi = boot(x, lambda z: z.mean(axis=1) / np.maximum(z.std(axis=1), 1e-12) * np.sqrt(252))
    return {"sharpe": float(x.mean() / x.std() * np.sqrt(252)) if x.std() > 1e-12 else 0.0, "sharpe_ci": [lo, hi]}


def mdd(r: pd.Series) -> float:
    e = (1 + r).cumprod()
    return float((e / e.cummax() - 1).min())


def build(p: Dict[str, pd.DataFrame], names: List[str], adir: str, info: dict | None = None) -> Dict[str, pd.DataFrame]:
    return {"S2_all_weather": weights_all_weather(p), "S3_101_alphas": weights_alphas(p, names, adir, info),
            "S4_stat_arb": weights_stat_arb(p, names), "S5_pairs": weights_pairs(p, names)}


def run(out: Path, adir: str) -> None:
    p, rf, names = load(out)
    info: dict = {"stocks": len(names), "sessions": int((p["close"].index >= START).sum())}
    W = build(p, names, adir, info)
    cut = p["close"].index[-400]
    W_cut = build({f: v.loc[:cut] for f, v in p.items()}, names, adir)
    for k in W:  # signals must not change when later data is removed (the last month-end/forced close may)
        a, b = W[k].loc[:cut].iloc[:-30], W_cut[k].iloc[:-30]
        if float((a - b).abs().to_numpy().max()) > 1e-6:
            raise SystemExit(f"HALT: {k} looks ahead")
    spy = p["close"]["SPY"].pct_change().loc[START:END]
    res: dict = {"census": info}
    for bp in (COST, 2.0, 0.0):
        raw = {"S1_turtle": (turtle_one(1, p, rf, bp) + turtle_one(2, p, rf, bp)) / 2}
        raw.update({k: execute(w, p, rf, bp) for k, w in W.items()})
        sl = pd.DataFrame({k: scale_to_target(v) for k, v in raw.items()})
        if (sl.std() < 1e-6).any() or sl.isna().any().any():
            raise SystemExit(f"HALT: dead sleeve {sl.std().to_dict()}")
        basket = sl.mean(axis=1)
        r: dict = {"stack_vs_spy": growth(spy + basket, spy),
                   "basket_excess": {**growth(basket), **sharpe(basket), "vol": float(basket.std() * 252 ** .5)}}
        r["sleeves"] = {k: {**growth(sl[k]), **sharpe(sl[k]), "vol": float(sl[k].std() * 252 ** .5),
                            "corr_spy": float(sl[k].corr(spy))} for k in sl}
        if bp == COST:
            tn = {k: float((w.shift(1) - w.shift(2)).abs().sum(axis=1).loc[START:].mean() * 252) for k, w in W.items()}
            m = np.log1p(spy).groupby(spy.index.to_period("M")).sum()
            worst = m.nsmallest(12).index
            sm = pd.concat([sl, basket.rename("basket")], axis=1).groupby(spy.index.to_period("M")).sum()
            disp = 0.8 * spy + 0.2 * (rf.loc[START:END] + scale_to_target_basket(raw))
            r.update({"turnover_per_year": tn, "stack_each": {k: growth(spy + sl[k], spy) for k in sl},
                      "displace_vs_spy": growth(disp, spy), "corr": sl.corr().round(2).to_dict(),
                      "worst12_months_mean": sm.loc[worst].mean().to_dict(), "spy_worst12_mean": float(m[worst].mean()),
                      "halves": {nm: {"stack_vs_spy": growth((spy + basket)[s], spy[s]),
                                      **{k: growth(sl[k][s])["per_year"] for k in sl}}
                                 for nm, s in (("2008-2016", spy.index < SPLIT), ("2017-2026", spy.index >= SPLIT))},
                      "mdd": {"spy": mdd(spy), "stack": mdd(spy + basket), "displace": mdd(disp)},
                      "cagr": {"spy": float(np.exp(np.log1p(spy).mean() * 252) - 1),
                               "stack": float(np.exp(np.log1p(spy + basket).mean() * 252) - 1),
                               "displace": float(np.exp(np.log1p(disp).mean() * 252) - 1)},
                      "sharpe": {"spy": sharpe(spy - rf.loc[START:END]),
                                 "stack": sharpe(spy + basket - rf.loc[START:END])}})
        res[f"cost_{bp:g}bp"] = r
    txt = json.dumps(res, indent=1, sort_keys=True, default=float)
    (out / "results.json").write_text(txt)
    print(txt)
    print("md5", hashlib.md5(txt.encode()).hexdigest())


def followup(out: Path, adir: str) -> None:
    """F1/F2 of the prereg: the 101-alphas signal traded slower. Exploratory: written after the first run."""
    p, rf, names = load(out)
    live = p["close"][names].notna()
    slow = weights_alphas(p, names, adir).rolling(5).mean().fillna(0.0)
    top = slow.where(live).rank(axis=1, pct=True) > 0.8
    top_w = top.div(top.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    ew = live.div(live.sum(axis=1), axis=0).astype(float)
    spy = p["close"]["SPY"].pct_change().loc[START:END]
    res: dict = {"turnover": {"F1": float(slow.diff().abs().sum(axis=1).loc[START:].mean() * 252),
                              "F2": float(top_w.diff().abs().sum(axis=1).loc[START:].mean() * 252)}}
    for bp in (COST, 2.0, 0.0):
        f1 = scale_to_target(execute(slow, p, rf, bp))
        a = (execute(top_w, p, rf * 0, bp) + SPREAD / 252).loc[START:END]  # unlevered: no financing
        b = (execute(ew, p, rf * 0, bp) + SPREAD / 252).loc[START:END]
        g = {}
        for nm, m in (("all", spy.index >= START), ("2008-2016", spy.index < SPLIT), ("2017-2026", spy.index >= SPLIT)):
            g[nm] = {"F1": growth(f1[m]), "F1_stack_vs_spy": growth((spy + f1)[m], spy[m]),
                     "F2_vs_equal_weight": growth(a[m], b[m]), "F2_vs_spy": growth(a[m], spy[m]),
                     "equal_weight_vs_spy": growth(b[m], spy[m])}
        yr = f1.index.year
        res[f"cost_{bp:g}bp"] = {**g, "F1_sharpe": sharpe(f1), "F1_corr_spy": float(f1.corr(spy)),
                                 "F1_by_year": np.log1p(f1).groupby(yr).sum().round(3).to_dict(),
                                 "F2_vs_ew_by_year": (np.log1p(a) - np.log1p(b)).groupby(yr).sum().round(3).to_dict()}
    txt = json.dumps(res, indent=1, sort_keys=True, default=float)
    (out / "followup.json").write_text(txt)
    print(txt)
    print("md5", hashlib.md5(txt.encode()).hexdigest())


def scale_to_target_basket(raw: Dict[str, pd.Series]) -> pd.Series:
    """The basket itself brought to 10 % volatility (for the displacing form)."""
    parts = []
    for v in raw.values():
        r = v.loc[WARM:]
        vol = (r.rolling(252, min_periods=63).std().shift(2) * np.sqrt(252)).where(lambda z: z > 1e-12)
        parts.append(r * (TARGET / vol).clip(upper=CAP).groupby(r.index.to_period("M")).transform("first").fillna(0.0))
    return scale_to_target(pd.concat(parts, axis=1).mean(axis=1))


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("cmd", choices=["fetch", "run", "followup"])
    a.add_argument("--out", required=True, type=Path)
    a.add_argument("--alphas-dir")
    x = a.parse_args()
    x.out.mkdir(parents=True, exist_ok=True)
    if x.cmd == "fetch":
        fetch(x.out)
    elif not x.alphas_dir:
        a.error(f"{x.cmd} needs --alphas-dir")
    else:
        (run if x.cmd == "run" else followup)(x.out, x.alphas_dir)


if __name__ == "__main__":
    main()
