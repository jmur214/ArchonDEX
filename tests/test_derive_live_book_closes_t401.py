# tests/test_derive_live_book_closes_t401.py
"""T-401 item 3 — recovering the prices a live book was marked at, from its own record.

The repair script restates a book across the 2026-11-05 split, and needs the
prices the live run marked it at. The run kept none of them (``last_px`` holds
only the latest, since 2026-11-16). ``scripts/derive_live_book_closes.py``
rebuilds them by replaying the book from inception with the real
``LiveBook._step``, solving one unknown price a day, and accepting only the start
that lands EXACTLY on the file's recorded end state.

Fast tier: a synthetic book built with ``_step`` at KNOWN prices (one trade day,
one parked day), and every refusal. Slow tier (expensive replays of the real
files; nightly): the committed 11-10 momentum fixture closes reproduced by a
second, independent method; the 2026-11-17 S3 copies of momentum_satellite,
quality_satellite and spy_null (md5 1b671e77…, baf35797…, 7119a0d6…, read
read-only from s3://archondex-results-407539788432/paper_state/data/state/ on
2026-11-17 after that day's 14:48 UTC run) derived, cross-checked and restated
end to end.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import scripts.derive_live_book_closes as dv
import scripts.repair_live_book_split_2026_11_05 as repair
from paper_trader.live_books import (MOMENTUM_SAT, QUALITY_SAT, SPY_NULL, BookSpec,
                                     LiveBook, _static)

FIX = Path(__file__).parent / "fixtures" / "corporate_actions"
FEED = FIX / "alpaca_corporate_actions_2026_11_05.json"

# --------------------------------------------------------------------------- #
# a synthetic book at KNOWN prices
# --------------------------------------------------------------------------- #
SYN = BookSpec(name="synthetic_t401", state_path="data/state/book_synthetic_t401.json",
               symbols=("SPY", "QQQ"), weights_fn=_static({"SPY": 0.8, "QQQ": 0.2}),
               twin_weights_fn=_static({"SPY": 1.0}), notional=10_000.0,
               twin_notional=10_000.0, whole_shares=True)
# ~$60 / ~$48 so the $10,000 book holds ~133 and ~41 shares: a tick then moves the
# nav by 0.004-0.013, and the floors move on most days (rebalance trades).
SYN_PX = [("2026-10-01", 60.137, 48.012), ("2026-10-02", 60.49, 47.633),
          ("2026-10-05", 59.812, 46.9551), ("2026-10-06", 60.3, 45.547),
          ("2026-10-07", None, None),                         # parked: held, no step
          ("2026-10-08", 61.125, 44.918), ("2026-10-09", 61.54, 43.806),
          ("2026-10-12", 60.907, 43.1995), ("2026-10-13", 61.233, 43.64)]


def _synthetic() -> tuple:
    book = twin = None
    days, trades = [], 0
    for date, spy, qqq in SYN_PX:
        if spy is None:
            days.append({"date": date, "degraded": True, "reason": "test park",
                         "book_nav": book["nav"], "twin_nav": twin["nav"]})
            continue
        px = {"SPY": spy, "QQQ": qqq}
        before = dict((book or {}).get("shares") or {})
        book = LiveBook._step(book, {"SPY": 0.8, "QQQ": 0.2}, px, 10_000.0, True)
        twin = LiveBook._step(twin, {"SPY": 1.0}, px, 10_000.0, True)
        trades += bool(before) and before != book["shares"]
        days.append({"date": date, "degraded": False, "book_nav": book["nav"],
                     "twin_nav": twin["nav"]})
    st = {"_schema": "live_book/v1", "book": SYN.name, "side": {"book": book, "twin": twin},
          "days": days, "last_px": {"SPY": SYN_PX[-1][1], "QQQ": SYN_PX[-1][2]}}
    return st, trades


@pytest.mark.slow
def test_the_synthetic_world_has_a_trade_day_and_a_parked_day():
    st, trades = _synthetic()
    assert trades >= 1, "the derivation must be exercised across a rebalance trade"
    assert any(d["degraded"] for d in st["days"])


@pytest.mark.slow
def test_LOCK_3_known_prices_are_recovered_exactly():
    st, _ = _synthetic()
    prices, prov = dv.derive(st, SYN)
    want = {d: {"SPY": s, "QQQ": q} for d, s, q in SYN_PX if s is not None}
    assert prices == want
    assert prov["twin"]["landed_on_end_state"] == 1
    assert prov["book_side"]["landed_on_end_state"] == 1
    assert prov["degraded_days_held"] == ["2026-10-07"]


@pytest.mark.slow
def test_LOCK_3_the_end_state_PINS_the_start():
    """Many starts reproduce every nav; one lands on the recorded side. A wrong
    end state therefore refuses — the pin is what makes the prices unique."""
    st, _ = _synthetic()
    st["side"]["book"]["cash"] = round(st["side"]["book"]["cash"] + 0.01, 4)
    with pytest.raises(dv.DeriveRefused, match="none lands on the recorded end state"):
        dv.derive(st, SYN)
    st, _ = _synthetic()
    st["last_px"]["QQQ"] = 43.6401
    with pytest.raises(dv.DeriveRefused, match="none lands on the recorded end state"):
        dv.derive(st, SYN)


@pytest.mark.slow
def test_LOCK_3_a_tampered_nav_is_refused():
    """$0.002 on one day's nav: either no 4-dp price reproduces it, or the price
    that absorbs it moves a rebalance and the path no longer lands on the end state.
    Never a silent success."""
    st, _ = _synthetic()
    held_day = next(i for i, d in enumerate(st["days"]) if d["date"] == "2026-10-09")
    st["days"][held_day]["book_nav"] = round(st["days"][held_day]["book_nav"] + 0.002, 4)
    with pytest.raises(dv.DeriveRefused,
                       match="no 4-dp price for QQQ reproduces|none lands on the recorded end"):
        dv.derive(st, SYN)


@pytest.mark.parametrize("mutate, needle", [
    (lambda st: st.__setitem__("side", {}), "no end-state side"),
    (lambda st: st.__setitem__("restatement", {"x": 1}), "already been restated"),
    (lambda st: st.__setitem__("book", "other"), "not a live_book/v1 file"),
], ids=["no-side", "restated", "wrong-book"])
def test_refusals_on_the_file(mutate, needle):
    st, _ = _synthetic()
    mutate(st)
    with pytest.raises(dv.DeriveRefused, match=needle):
        dv.derive(st, SYN)


def test_refusals_on_the_book_kind():
    st, _ = _synthetic()
    with pytest.raises(dv.DeriveRefused, match="fractional"):
        dv.derive({**st, "book": "spy_null"}, SPY_NULL)
    dyn = BookSpec(name=SYN.name, state_path=SYN.state_path, symbols=SYN.symbols,
                   weights_fn=lambda c, e: {}, twin_weights_fn=SYN.twin_weights_fn)
    with pytest.raises(dv.DeriveRefused, match="no STATIC weights"):
        dv.derive(st, dyn)


def test_a_cross_check_the_derivation_cannot_cover_is_REFUSED_not_skipped():
    st, _ = _synthetic()
    other = json.loads(json.dumps(st))
    other["days"].insert(0, {"date": "2026-09-30", "degraded": False,
                             "book_nav": 9_999.0, "twin_nav": 9_999.0})
    with pytest.raises(dv.DeriveRefused, match="not priced by this derivation"):
        dv.derive(st, SYN, cross=[(other, SYN)])


@pytest.mark.slow
def test_LOCK_3_a_cross_check_that_does_not_reproduce_is_REFUSED():
    st, _ = _synthetic()
    other = json.loads(json.dumps(st))
    other["days"][-1]["twin_nav"] = round(other["days"][-1]["twin_nav"] + 0.01, 4)
    with pytest.raises(dv.DeriveRefused, match="cross-check synthetic_t401 FAILED"):
        dv.derive(st, SYN, cross=[(other, SYN)])
    prices, prov = dv.derive(st, SYN, cross=[(json.loads(json.dumps(st)), SYN)])
    assert prov["cross_checks"][0]["clean_days_reproduced"] == len(prices)


def test_cli_local_copies_only(tmp_path):
    st, _ = _synthetic()
    src = tmp_path / "book.json"
    src.write_text(json.dumps(st))
    assert dv.main(["--state", "s3://bucket/x.json", "--book", "momentum_satellite",
                    "--out", str(tmp_path / "o.json")]) == 2
    exists = tmp_path / "exists.json"
    exists.write_text("{}")
    assert dv.main(["--state", str(src), "--book", "momentum_satellite",
                    "--out", str(exists)]) == 2
    assert exists.read_text() == "{}"
    live = repair.REPO_DATA / "state" / "closes_t401_test.json"
    assert dv.main(["--state", str(src), "--book", "momentum_satellite",
                    "--out", str(live)]) == 2
    assert not live.exists()
    assert dv.main(["--state", str(src), "--book", "momentum_satellite", "--out",
                    str(tmp_path / "o.json"), "--cross-check", "s3://b/k.json"]) == 2


# --------------------------------------------------------------------------- #
# the real files (expensive replays → the nightly slow tier)
# --------------------------------------------------------------------------- #
def _derive_file(name: str, spec, cross=()) -> tuple:
    st = json.loads((FIX / name).read_text())
    return dv.derive(st, spec, [(json.loads((FIX / c).read_text()), s) for c, s in cross])


@pytest.mark.slow
def test_LOCK_3_the_committed_momentum_closes_are_reproduced_by_a_second_method():
    """The 11-10 fixture closes were derived by the split fix's builder; this tool
    reaches them independently, and the anchor it proves (333 MTUM + $168.2775,
    held unchanged since 2026-09-14) is the one the repair script derives."""
    prices, prov = _derive_file("book_momentum_satellite_real_2026_11_10.json", MOMENTUM_SAT)
    fixture = json.loads((FIX / "momentum_closes_derived_from_recorded_navs.json").read_text())
    assert {d: prices[d] for d in fixture} == fixture
    assert prov["book_side"]["first_side"]["shares"] == {"MTUM": 333.0}
    assert prov["book_side"]["first_side"]["cash"] == 168.2775


def _restate(tmp_path, name: str, spec, split: str, cross=()) -> dict:
    prices, _ = _derive_file(name, spec, cross)
    closes = tmp_path / f"closes_{spec.name}.json"
    closes.write_text(json.dumps(prices))
    out = tmp_path / f"{spec.name}.restated.json"
    assert repair.main(["--state", str(FIX / name), "--book", spec.name, "--split", split,
                        "--closes", str(closes), "--feed-json", str(FEED),
                        "--out", str(out)]) == 0
    return {d["date"]: d for d in json.loads(out.read_text())["days"]}


@pytest.mark.slow
def test_LOCK_3_momentum_restated_on_the_2026_11_17_copy(tmp_path):
    by = _restate(tmp_path, "book_momentum_satellite_real_2026_11_17.json", MOMENTUM_SAT,
                  "MTUM:2026-11-05:4")
    # by hand: 333 x 4 = 1332 MTUM + $168.2775; at 65.59 the rule buys 2 → 1334 +
    # $37.0778 → $87,534.1378; on 11-17 at 65.6501 (the file's own last_px):
    # 1334 x 65.6501 + 37.0778 = $87,614.3112
    assert by["2026-11-05"]["book_nav"] == 87_534.1378
    assert by["2026-11-05"]["recorded"]["book_growth"] == 0.220097
    assert by["2026-11-17"]["book_nav"] == 87_614.3112
    assert by["2026-11-17"]["book_growth"] == 0.876143
    assert by["2026-11-16"]["degraded"] is True and "restated" not in by["2026-11-16"]
    assert by["2026-11-17"]["twin_nav"] == by["2026-11-17"]["recorded"]["twin_nav"]


@pytest.mark.slow
def test_LOCK_3_quality_restated_and_spy_null_cross_checked(tmp_path):
    by = _restate(tmp_path, "book_quality_satellite_real_2026_11_17.json", QUALITY_SAT,
                  "QUAL:2026-11-05:4",
                  cross=[("book_spy_null_real_2026_11_17.json", SPY_NULL)])
    # by hand: 108 SPY + 91 QUAL + $168.9967 on 11-04; 91 x 4 = 364 QUAL; at SPY
    # 756.61 / QUAL 56.49 the rule sells 2 QUAL → $102,445.2198
    assert by["2026-11-05"]["book_nav"] == 102_445.2198
    assert by["2026-11-05"]["recorded"]["book_growth"] == 0.870198
    assert by["2026-11-17"]["book_nav"] == 99_937.1683
    assert by["2026-11-17"]["book_growth"] == 0.999372
