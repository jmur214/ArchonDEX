# Session Summary: 2026-12-16 (evening)

## What was worked on

- Merged and pushed, on the user's word: T-437 to T-441 (`8235573d`), the T-442 analyst-news fix (`6d17b0dc`), and the 2026-12-07 cloud branch with the PM desk, its rule-book control and the bet-track proposal (`12d3f888`, T-443 and T-444). Full suite on the last merge: 7,382 passed, 0 failed.
- Ran the PM desk by hand on real inputs with no model call, fixed what it showed, and followed two of the faults into the live paper path (T-445, T-446).

## What was decided

- The user: merge both branches; make the T-439 fundamentals fix at the next planned re-pin, not before; deploy T-442 to the three paper accounts on 2026-12-17 in the afternoon only if the 10:27 CT check is clean; merge the cloud branch and work on it.
- The director: T-445 and T-446 stay on their branches. T-445 changes the paper path, and T-446 adds names to the news archived from Alpaca, which the standing rule stops until the user has read those terms.

- The user, about 22:05 CT ("yes to all four"): T-445 rides in the 2026-12-17 image with T-442; T-446 waits until they have read Alpaca's terms; one paid PM desk test call, limit $6; the bet track adopted as proposed, on paper only.
- Done the same evening: T-445 merged (`6270e950`, 7,412 passed, 0 failed); the test call made ($0.53, six of six declared marks, outside the record) and three faults it showed fixed; the bet track written into the rules as `[NN-BET-TRACK]` with the closed label `not_proven`.

## What was learned

- 87 passing tests and an independent review had missed wrong fundamentals in 21 % of 67 sampled companies. One free run on real data showed it.
- Alpaca's full adjustment can produce negative prices after a spin-off (International Paper, 2026-12-07). Our client accepted them.
- A missing account value became 0.0, and every order builder answered by staging a sale of everything. Reproduced offline; never seen in production.
- The live S&P 500 list had no owner and no age check. It stood still for six months.

## Pick up next time

- 2026-12-17 10:27 CT: first-artifact check of `paper-sha-8de0febe`. If clean: the T-433 alert with one DRILL email.
- The T-442 + T-445 image that afternoon if the check is clean; T-446 stays out.
- The user's: the PM desk's paper account and size. Then the wiring, propose-first.
- Merging T-446 makes every image build demand a fresh live list: run `python -m scripts.refresh_live_membership` in main first.

## Files touched

- `intelligence/pm_desk/`, `paper_trader/clock_census.py`, `tests/test_pm_desk_real_filings.py` (in main)
- `scripts/run_paper_cloud_day.py`, `paper_trader/paper_client.py` (branch `t445-account-value`)
- `scripts/refresh_live_membership.py`, `scripts/build_paper_image.sh` (branch `t446-stock-list`)
