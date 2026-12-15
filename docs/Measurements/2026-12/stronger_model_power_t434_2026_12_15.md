# T-434 — how long would it take to show that a stronger model forecasts better than the current analyst model? (2026-12-15)

Point-in-time arithmetic on recorded scores and past prices. No model was called, no arm was run, N_trials 0.
Director, on the user's yes of 2026-12-15.

## Answer

**Do not run it.** Even if a stronger model cut the score error by about 10 % (0.025 on a score near 0.26), an
80 %-power verdict at one-sided 5 % needs about **6 to 22 years** on the questions the analysts answer today. Half
that improvement needs 13 to 44 years. No budget changes this: the limit is independent outcomes, not model calls.

## Why: the questions repeat the same few outcomes

Each note answers three anchor questions (`intelligence/analyst/question_anchor.py`): SPY against AGG to month-end,
an SPY drawdown over 5 % within 30 days, and one over 10 % within 90 days. Every month-end question in a month ends on
the same day, and consecutive drawdown windows overlap almost entirely. On SPY and AGG total-return closes,
2003-09-29 → 2026-04-17 (5,674 note days), 250 notes a year are worth only:

| question | past rate | independent outcomes a year (HAC, lags 60 / 130 / 250) | by annual blocks |
|---|---|---|---|
| SPY beats AGG to month-end | 0.554 | 36.5 / 37.7 / 40.5 | 33.3 |
| SPY drawdown ≥ 5 % in 30 days | 0.233 | 10.3 / 7.3 / 5.6 | 4.6 |
| SPY drawdown ≥ 10 % in 90 days | 0.172 | 5.9 / 3.9 / 3.3 | 3.3 |

## Years to a verdict

The paired score difference between a model that is off by a fixed amount and one that is exactly at the past rate,
built on the same 2003–2026 outcomes; long-run variance by HAC (lags 130 and 250) and by annual blocks.

| improvement in score | all three questions, errors in the same direction | opposite directions | return question only |
|---|---|---|---|
| 0.0500 | 5.0 – 7.1 | 7.5 – 11.0 | 3.1 – 3.9 |
| 0.0250 | 10.0 – 14.2 | 15.0 – 22.1 | 6.3 – 7.7 |
| 0.0125 | 19.9 – 28.4 | 30.0 – 44.1 | 12.5 – 15.4 |
| 0.0050 | 50 – 71 | 75 – 110 | 31 – 39 |

Cross-check on the live record: the two arms run today share 142 identical scored questions on 61 note dates
(2026-07-28 → 2026-11-25). Their mean score difference is −0.0069 with a HAC standard error of 0.013 to 0.015: the
existing comparison of arms cannot separate a difference of 0.025 after four months either.

## A replay on past days does not help

- The raw archive keeps each day's reply and the SHA-256 of its input, not the input. An exact replay is impossible.
- It would not add power: a replay scores the same dates and therefore the same few outcomes.
- Dates before a model's training cut-off leak the answers.

## Correction: "worse than the base rate" was read too strongly

The eval's `vs_base_rate` comparison uses the mean outcome of the SCORED rows, a hindsight constant. Its docstring says
so ("which works against the model"), and it is the right conservative choice for a gate. It is the wrong number to
quote as "the analyst does worse than guessing the historical average", which the director told the user on 2026-12-15.
Scored against rates known beforehand (the past rates above, 357 anchor-type rows of both arms):

| | analysts | past rate, known beforehand | scored rows' own mean (hindsight) |
|---|---|---|---|
| mean squared score, lower is better | 0.2616 | 0.2712 | 0.2371 |

So the analysts are roughly LEVEL with a fair guess, and neither sign is evidence: the record holds only five
month-end outcomes. The gate is unchanged and still reads `clears: False`, with no bound before 520 note dates.

## What would change this answer

Many more independent questions per month. The one such design already examined (T-424, 8-K press releases, about 240
filings a month) came to years at its own plausible effect. Questions on returns also cap the achievable gain: a real
but small return skill moves this score by far less than 0.005.

## Limits

- "Stronger model" is represented by a fixed calibration gap. A model whose errors change sign from day to day would
  be separated sooner; a model with real timing skill gains differently. Neither rescues a 6-year figure.
- The past-rate table uses three fixed rates chosen after seeing the questions, not the outcomes; the few non-anchor
  drawdown rows are scored with the nearest anchor's rate.
- Price data: the local total-return cache, which carries known pre-2018 dividend-era errors for some names; SPY and
  AGG outcomes at these thresholds are insensitive to them, which was not separately tested.

## Method

Outcomes by the eval's own rules (drawdown from the running peak inside the window; return difference above zero).
Independent outcomes a year = 252 × γ₀ / long-run variance, Bartlett weights. Years = 2.49² × long-run variance /
(gain² × 252). Analyst rows: `paper_state/data/intel/analyst_predictions.jsonl`, the S3 object of 2026-12-15 08:53.
