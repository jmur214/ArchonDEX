# Proposal for the owner's ruling: a "bet" track beside the proof gate (2026-12-07)

A proposal only. Nothing here is in force, no rule file is changed, and no test was run for it. It turns finding F1 and proposal 1 of `docs/Audit/what_are_we_missing_audit_2026-12-03.md` into wording the owner can accept, amend or reject.

## The decision

Should an idea that cannot be PROVEN in a human lifetime be allowed to run small, on paper, as a stated bet with a fixed loss limit?

## Why it needs a ruling

The gate asks for t ≥ 2.96 on the difference in log wealth against SPY. By the audit's arithmetic a strategy with a true information ratio of 0.5 (an excellent professional) clears that in 26 years of data 34 % of the time, and needs about 35 years for an even chance. One with 0.3 needs about 97 years. So "it did not pass" says almost nothing about whether an idea works, and since 2026-11-14 nine tests were closed unrun because they could not pass. The gate is right for calling something proven. It is the only door, and that is the problem.

## What does not change

- The proof gate, every `[NN-…]` rule, bootstrap intervals on every risk-adjusted number, pre-registration, the honest trial count.
- The words "proven", "deployment evidence" and "beats the robo" keep their present meaning. Nothing on the bet track may be described with them.
- `[NN-AI-GATE]`: an AI component still cannot be integrated on a bet.
- Real money. This proposal is paper-only. Putting real money on a bet is a separate decision.

## What is added (proposed wording)

> **Bet track.** An idea may run forward on paper as a BET when all of these are written down before it starts:
> 1. a reason it should work that does not depend on the backtest (who is on the other side, and why they keep losing);
> 2. a point estimate that is not negative on the honest substrate, quoted with its interval, however wide;
> 3. a loss limit: the bet stops, by rule, when it trails its benchmark by L points since its start;
> 4. a review date, at most 12 months out, and what would be concluded at each outcome;
> 5. its family, so trials are counted within the family and not across the whole project.
>
> A bet is labelled BET everywhere it appears. Its result is reported as plain forward returns against its benchmark. A bet that hits its loss limit is recorded as "stopped at its limit", one that reaches its review date is recorded with what it earned. Neither is "proven" or "refuted".
>
> At most K bets run at once. A bet does not add to the project-wide trial count used by the proof gate; a bet that later seeks the word "proven" is tested by the proof gate from scratch.

And one change of label, independent of the above:

> A test whose point estimate is positive and whose interval includes zero is filed as **not proven**, not as **refuted**. "Refuted" is kept for a negative point estimate or an interval that excludes the claimed effect.

## What the owner sets

| Setting | Suggested | Why |
|---|---|---|
| Loss limit L | 10 points behind the benchmark | large enough not to trip on one bad quarter, small enough to matter |
| Bets at once, K | 3 | each needs watching; more than a few is a search again |
| Where | idle paper accounts only | no real money, no change to accounts 1–3 |

## What would be eligible first (quoted from the audit; none re-checked here)

- The 5 % BTC leg: cleared both paired intervals and was kept "exploratory".
- Damped offense (T-298): passed both gates; its forward book was never fed and was retired (T-425).
- Static 2× leverage: +1.66 %/yr, interval [−2.76, +5.83] — positive point, not proven, filed as refuted.
- The PM desk and the rule book built today already run this way (pre-registered, paper, stop conditions, no claim).

Under `[NN-SUBSTRATE-REVERIFY]` each of these would need its number re-run on the current substrate before it started.

## What could go wrong

- It becomes a back door: everything that fails the gate is re-filed as a bet. The cap K, the written reason (item 1) and the loss limit are the guards. If K is ever raised, that is this risk happening.
- A bet does well for a year by luck and is talked about as if proven. The label rule is the guard, and the PM desk's power table shows how little one year says.
- Reviewing bets takes the attention the audit said (F5) was already going to record-keeping. Three bets, one page each, one review date each.

## Ruling asked for

Accept as written, accept with different L or K, accept only the label change, or reject. On acceptance the director writes it into the rules; until then nothing changes.
