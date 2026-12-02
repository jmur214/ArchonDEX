# Archived: the `damped_offense_t298` live book (T-425, 2026-12-01)

Retired on the owner's approval of 2026-12-01, under the rule that a durable record
that is never fed gets retired, not fed (the T-355 analyst-desk precedent,
2026-09-16). Archived per `[NN-ARCHIVE]`: the code is kept here verbatim, and the
state object in S3 is left alone.

## Why

The book never recorded a day. Its stance feed was unreachable from its first
session, not only after account 2 changed strategy.

- `scripts/run_paper_cloud_day.py` evaluates the live books inside
  `if args.strategy == "trend_sleeve" and sleeve_closes:`, so only account 1's run
  reaches them. The offense stance (`_offense_expo_SSO`) was set by a nested
  `if args.strategy == "offense_sso":` check in that same block, which can never be
  true there. It was already nested that way in the T-328 commit `0ba2836f`
  (2026-07-28). The book was not fed while account 2 still ran `offense_sso`
  (to 2026-09-10), and it was not fed afterwards.
- The S3 object, read read-only on 2026-12-01
  (`s3://archondex-results-407539788432/paper_state/data/state/book_damped_offense.json`,
  LastModified 2026-12-01 14:53:38 UTC (08:53:38 CST), 17,556 bytes): 88 rows, 2026-07-29 to
  2026-12-01, 0 clean, every row `strategy stance unavailable → parked (no fabricated
  exposure)`, `side.book` and `side.twin` both `null`. No share was ever held.
- The consumers saw two different things:
  - The clock census reported `book_damped_offense_rolled` as ADVANCED every day,
    because a parked row carries a date (2026-12-01 heartbeat:
    `last=2026-12-01`). The record looked alive, but it was accruing nothing.
  - `fleet_health` failed every night on it (`parked 88 consecutive session(s)` on
    2026-12-01). An alarm that is always on hides the next real failure.
  - The weekly digest printed "no data this period (investigate)".
- No gate read it. It was report-only and never fed anything that promotes.

The question it was built for (T-298 damped offense) straddled in backtest, and
the gated-offense family was refuted (T-312). Feeding it now would mean giving
account 1's run the offense constructor's stance — a new live-path wiring — to
revive a book whose research thread is closed.

## The S3 object

`paper_state/data/state/book_damped_offense.json` is **not deleted and not
moved by this change**. It is out of `DURABLE_PATHS`, so the daily run no longer
pulls it or pushes it, and it stays frozen as its last pre-deploy run left it.
The director archives it.

## What was removed (verbatim)

### `paper_trader/live_books.py`, module docstring item 2

```text
  2. DAMPED_OFFENSE  — the T-298 asymmetric-damping config whose backtest edge STRADDLED at
                       depth. A live forward record is the ONLY evidence that can revive or
                       bury it. Twin = SPY.
```

### `paper_trader/live_books.py`, the weight function

```python
def _offense_weights(closes: Dict[str, float], equity: float) -> Dict[str, float]:
    """T-298 damped offense: SSO at the damped ensemble fraction, remainder in cash.
    Same fail-closed contract as the sleeve."""
    e = closes.get("_offense_expo_SSO")
    if e is None:
        return {}
    return {"SSO": float(e)}
```

### `paper_trader/live_books.py`, the spec

```python
DAMPED_OFFENSE = BookSpec(
    name="damped_offense_t298", state_path="data/state/book_damped_offense.json",
    symbols=("SSO", "SPY"), weights_fn=_offense_weights, twin_weights_fn=_static({"SPY": 1.0}),
    gate="T-298 carried forward: Δwealth vs SPY must be POSITIVE at block-bootstrap CI over "
         "the accrual AND realized MaxDD must stay within the backtest's −30.6% bound. "
         "Neither is evaluable until the record is long enough to bootstrap — days-accrued "
         "is displayed so a short record is never mistaken for a verdict.",
    can_evidence="that the damped config RUNS live at the measured slippage, its realized "
                 "exposure path (~1.1× mean), turnover, and drawdown behavior.",
    cannot_evidence="a revival of the straddling backtest edge on a short horizon. T-298's "
                    "Δwealth CI straddled at depth; only a long forward record can move that, "
                    "and this book cannot shorten the wait.")
```

### `paper_trader/live_books.py`, the registry

```python
ALL_BOOKS: tuple = (SPY_NULL, DAMPED_OFFENSE, QUALITY_SAT, SLEEVE_TIER50K, MOMENTUM_SAT)
```

### `scripts/run_paper_cloud_day.py`, the stance feed (unreachable: inside the `trend_sleeve` branch)

```python
                if args.strategy == "offense_sso":
                    for _t, _e in (getattr(plan, "signals", {}) or {}).items():
                        _bpx[f"_offense_expo_{_t}"] = float(_e)
```

and the block comment above it, in its original wording (the comment itself stays, reworded to describe the four remaining books):

```python
            # --- T-328 LIVE BOOKS: the performance laboratory. Four report-only NAV-vs-twin
            # books (SPY null / damped-offense T-298 / quality satellite / sleeve-at-$50K).
            # Performance testing scales through BOOKS, not accounts. The sleeve + offense
            # books need a live STANCE, supplied from this run's own plan signals — absent
            # it they park (never a fabricated exposure). Report-only, zero order effect. -- #
```

### `paper_trader/cloud_state.py`, `DURABLE_PATHS`

```python
    "data/state/book_damped_offense.json",
```

### `paper_trader/clock_census.py`, `_ROLLED`

```python
    ("book_damped_offense_rolled", "data/state/book_damped_offense.json"),
```

### `scripts/fleet_health.py`, `BOOKS`

```python
BOOKS: Tuple[str, ...] = (
    "book_spy_null.json", "book_damped_offense.json", "book_quality_satellite.json",
    "book_sleeve_tier50k.json", "book_momentum_satellite.json",
)
```

### `tests/test_live_books_t328.py`, the stance-parking test (now run on `SLEEVE_TIER50K`)

```python
def test_fail_closed_when_strategy_stance_unavailable(tmp_path):
    b = LiveBook(DAMPED_OFFENSE, root=str(tmp_path))
    b.record("2026-07-28", {"SSO": 100.0, "SPY": 600.0})   # no _offense_expo_SSO
    d = b._state()["days"][-1]
    assert d["degraded"] is True and "stance unavailable" in d["reason"]
```

## Reviving it

Do not restore it as it was. A revival needs a pre-registered reason, a stance
feed that the account-1 run can actually reach, a driver test that drives
`main()` and shows a clean row being written, and a fresh t=0. The 88 parked rows
are a record of the defect, not a history to extend.
