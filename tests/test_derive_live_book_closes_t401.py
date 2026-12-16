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


CLOSES_1117 = {"momentum_satellite": FIX / "momentum_closes_derived_2026_11_17.json",
               "quality_satellite": FIX / "quality_closes_derived_2026_11_17.json"}


@pytest.mark.slow
def test_LOCK_3_the_tool_reproduces_the_committed_11_17_closes_exactly():
    """The fast restatement tests below read these two files; this proves the tool
    still produces them, byte for byte, from the committed book copies — with
    spy_null replayed for quality, and quality's SPY required to EQUAL momentum's
    (momentum's span starts after spy_null's, so agreement is its only SPY check)."""
    q, q_prov = _derive_file("book_quality_satellite_real_2026_11_17.json", QUALITY_SAT,
                             cross=[("book_spy_null_real_2026_11_17.json", SPY_NULL)])
    assert q == json.loads(CLOSES_1117["quality_satellite"].read_text())
    assert q_prov["cross_checks"][0]["clean_days_reproduced"] == 78
    st = json.loads((FIX / "book_momentum_satellite_real_2026_11_17.json").read_text())
    m, m_prov = dv.derive(st, MOMENTUM_SAT, agree_with=[("quality closes", q)])
    assert m == json.loads(CLOSES_1117["momentum_satellite"].read_text())
    assert "NO replay cross-check covers this derivation" in m_prov["cross_check_note"]
    assert m_prov["agreements"][0]["symbols"] == ["SPY"]
    assert m_prov["agreements"][0]["common_days"] == 46


def _restate(tmp_path, name: str, spec, split: str) -> tuple:
    out = tmp_path / f"{spec.name}.restated.json"
    assert repair.main(["--state", str(FIX / name), "--book", spec.name, "--split", split,
                        "--closes", str(CLOSES_1117[spec.name]), "--feed-json", str(FEED),
                        "--out", str(out)]) == 0
    new = json.loads(out.read_text())
    return {d["date"]: d for d in new["days"]}, new


def test_LOCK_3_momentum_restated_on_the_2026_11_17_copy(tmp_path):
    by, new = _restate(tmp_path, "book_momentum_satellite_real_2026_11_17.json",
                       MOMENTUM_SAT, "MTUM:2026-11-05:4")
    # by hand: 333 x 4 = 1332 MTUM + $168.2775; at 65.59 the rule buys 2 → 1334 +
    # $37.0778 → $87,534.1378; on 11-17 at 65.6501 (the file's own last_px):
    # 1334 x 65.6501 + 37.0778 = $87,614.3112
    assert by["2026-11-05"]["book_nav"] == 87_534.1378
    assert by["2026-11-05"]["recorded"]["book_growth"] == 0.220097
    assert by["2026-11-17"]["book_nav"] == 87_614.3112
    assert by["2026-11-17"]["book_growth"] == 0.876143
    assert by["2026-11-17"]["twin_nav"] == by["2026-11-17"]["recorded"]["twin_nav"]
    # REVIEW 5: the parked 11-16 row held the UNSPLIT side (23,028.1278). It is
    # restated to the held side after the split (= the restated 11-13 nav), stays
    # degraded, and keeps what was recorded.
    p = by["2026-11-16"]
    assert p["degraded"] is True and p["restated"] is True
    assert p["book_nav"] == by["2026-11-13"]["book_nav"] == 91_589.4978
    assert p["recorded"] == {"book_nav": 23_028.1278, "twin_nav": 99_611.7254}
    assert p["twin_nav"] == 99_611.7254
    assert new["restatement"]["parked_days_held_nav_restated"] == ["2026-11-16"]


def test_LOCK_3_quality_restated_on_the_2026_11_17_copy(tmp_path):
    by, new = _restate(tmp_path, "book_quality_satellite_real_2026_11_17.json",
                       QUALITY_SAT, "QUAL:2026-11-05:4")
    # by hand: 108 SPY + 91 QUAL + $168.9967 on 11-04; 91 x 4 = 364 QUAL; at SPY
    # 756.61 / QUAL 56.49 the rule sells 2 QUAL → $102,445.2198
    assert by["2026-11-05"]["book_nav"] == 102_445.2198
    assert by["2026-11-05"]["recorded"]["book_growth"] == 0.870198
    assert by["2026-11-17"]["book_nav"] == 99_937.1683
    assert by["2026-11-17"]["book_growth"] == 0.999372
    p = by["2026-11-16"]
    assert p["degraded"] is True and p["book_nav"] == by["2026-11-13"]["book_nav"]
    assert p["recorded"]["book_nav"] == 86_907.3162


# --------------------------------------------------------------------------- #
# REVIEW 2(d): the three refusals no test reached (fast: the search is replaced
# by the true start, so only the refusal under test can stop the run)
# --------------------------------------------------------------------------- #
SYN_DAY1 = {"SPY": SYN_PX[0][1], "QQQ": SYN_PX[0][2]}
SYN_QQQ = tuple(q for _, s, q in SYN_PX if s is not None)


def _true_start(copies: int = 1):
    def _fake(nav1, w, notional, pinned, sym):
        side = LiveBook._step(None, w, {**pinned, sym: SYN_DAY1[sym]}, notional, True)
        return [dv._Path(side, (SYN_DAY1[sym],))] * copies
    return _fake


def test_the_true_start_alone_recovers_the_synthetic_prices(monkeypatch):
    """Positive control for the three refusals below."""
    monkeypatch.setattr(dv, "_starts", _true_start())
    st, _ = _synthetic()
    prices, _ = dv.derive(st, SYN)
    assert tuple(prices[d]["QQQ"] for d in sorted(prices)) == SYN_QQQ


def test_LOCK_3d_two_paths_landing_with_DIFFERENT_prices_is_ambiguous(monkeypatch):
    monkeypatch.setattr(dv, "_starts", _true_start())
    real_next = dv._next

    def _with_a_twin(path, nav, w, notional, pinned, sym):
        out = real_next(path, nav, w, notional, pinned, sym)
        if sym == "QQQ" and path.px == SYN_QQQ[:2]:      # day 3: one more path,
            out = out + [dv._Path(o.side, o.px[:-1] + (round(o.px[-1] + 0.0001, 4),))
                         for o in out]                    # same side, other price
        return out
    monkeypatch.setattr(dv, "_next", _with_a_twin)
    st, _ = _synthetic()
    with pytest.raises(dv.DeriveRefused, match="DIFFERENT prices — ambiguous"):
        dv.derive(st, SYN)


def test_LOCK_3d_a_price_off_the_4dp_grid_is_REFUSED(monkeypatch):
    """Unreachable from the search itself (every candidate is round(t x 1e-4, 4));
    the check guards the output if the search ever changes."""
    monkeypatch.setattr(dv, "_starts", _true_start())
    real = dv.solve_symbol

    def _off(days, nav_key, *a, **k):
        px, prov = real(days, nav_key, *a, **k)
        if nav_key != "book_nav":               # the book's own solve, after the twin's
            return px, prov
        d0 = sorted(px)[0]
        return {**px, d0: px[d0] + 0.00005}, prov
    monkeypatch.setattr(dv, "solve_symbol", _off)
    st, _ = _synthetic()
    with pytest.raises(dv.DeriveRefused, match="off the 4-dp grid"):
        dv.derive(st, SYN)


def test_LOCK_3d_more_live_paths_than_MAX_PATHS_is_REFUSED_not_truncated(monkeypatch):
    monkeypatch.setattr(dv, "_starts", _true_start(copies=60))
    monkeypatch.setattr(dv, "MAX_PATHS", 50)
    st, _ = _synthetic()
    with pytest.raises(dv.DeriveRefused, match="live paths > 50"):
        dv.derive(st, SYN)


def test_agree_with_refuses_a_disagreement_and_an_empty_overlap():
    a = {"2026-11-04": {"SPY": 767.46}}
    assert dv.agree(a, "x", {"2026-11-04": {"SPY": 767.46, "QUAL": 1.0}})["agree"] is True
    with pytest.raises(dv.DeriveRefused, match="1 disagreement"):
        dv.agree(a, "x", {"2026-11-04": {"SPY": 767.47}})
    with pytest.raises(dv.DeriveRefused, match="no common"):
        dv.agree(a, "x", {"2026-11-05": {"SPY": 767.46}})
