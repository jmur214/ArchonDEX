# T-440 — can the event desk be judged against the options market's expected move? (2026-12-16)

Counts and power arithmetic only. No realised move was read, no model was called, N_trials 0.
Reproduce: `python -m scripts.event_desk_options_overlap_t440` (execution manual, T-440).

## Answer

**Yes, in about a year and a half, and the data is already being collected.** The T-437 review expected this to close
for lack of overlap, on the belief that the desk reads mostly small companies. It reads S&P 500 members only (all 102
companies it has called so far), so every one of the 45 archived names is in its range.

## The count

Desk calls to 2026-12-16, archive from 2026-11-24:

| | |
|---|---|
| Calls, run days | 165, over 6 run days (2026-12-02 → 12-16) |
| Calls on the 45 archived names | 11 (10 filings, 9 names) |
| with an options capture from the filing date | 8 |
| **with a capture from BEFORE the filing** | **10 (9 separate moves)** |

A capture from the filing date is the wrong test: most filings land before the open or during the day, and that
evening's prices already know. The usable capture is the last close before EDGAR accepted the filing, with a real call
and put at the strike nearest the price.

**Yearly rate**, from the 2023–2025 filing panel for the same names and the desk's own item list: 576 calls, 469
filings, **453 separate company-days** (442 / 444 / 472), of which 187 are earnings days.

## What that buys

Bar: z = 2.96, 80 % power. "Moves" are separate company-days, since several items in one filing share one move.

**Does the desk add anything the options market did not already have?** (partial rank correlation)

| Size of the added information | moves needed | years | at the ordinary z = 1.96 |
|---|---|---|---|
| 0.30 | 165 | 0.4 | 0.2 |
| 0.20 | 378 | 0.8 | 0.5 |
| **0.15** | **676** | **1.5** | 0.8 |
| 0.10 | 1,527 | 3.4 | 1.8 |
| 0.05 | 6,123 | 13.5 | 7.4 |

**Does the desk rank moves better than the options market outright?** This needs 3.7 years for 0.45 against an assumed
0.35, and 15 years for 0.40 against 0.35. It is the wrong question: a desk can be worth having without beating the
market's own forecast.

Both formulas were checked against a simulation (`tests/test_t440_event_desk_options_overlap.py`).

## The test, fixed before any move is read

- **Question.** Does `materiality` rank the size of the move after a filing, once the implied move **and the kind of
  filing** are held fixed? Without the second control the desk would score for knowing that an earnings report is an
  earnings report.
- **Unit.** One company-day. The highest `materiality` among that day's items counts.
- **Outcome.** |company return − SPY return| from the last close before acceptance to the next close after it.
- **Yardstick.** The straddle at the strike nearest the price, first expiry after the filing, over the price, scaled to
  one day by the square root of time.
- **Statistic.** Partial rank correlation given the implied move and an earnings flag. Block bootstrap by calendar week,
  because earnings cluster.
- **One look,** at 676 usable company-days (about mid-2028 at this rate). No look before then.
- **Pass:** the bootstrap lower bound at z = 2.96 is above zero. A pass licenses no trade. **A fail** means the desk's
  materiality score tells you nothing the options market did not, and the score is dropped.
- Prompt versions are pooled only if the desk's input version has not changed; otherwise the count restarts.

Nothing needs building now. The desk's calls and the daily options capture both already accrue.

## The optional $0 check: does the score lean toward big companies?

Rank correlation of `materiality` with market value inside each kind of event: **0.007 (p = 0.96) on 64 calls**. The
size file covers only 64 of the 165 calls, so this rules out a large lean only (roughly beyond ± 0.25). Worth
repeating with a fuller size file before any forward pass of the desk is believed.

## Limits

- Six run days is a thin base for the observed rate (11 calls, about 1.8 a day against the 2.3 the filing panel
  implies; December has few earnings reports). The yearly figure rests on the panel.
- The 80 % power figures assume separate company-days are independent. Earnings weeks make them less so, which
  lengthens the wait. The weekly bootstrap prices that in at the look.
- 0.35 for the options market's own rank correlation, and 0.3 between it and the desk, are assumptions. They affect
  only the second question.
- The archive is on the free indicative feed, and it depends on the owner's pending ruling on Alpaca's data terms.
