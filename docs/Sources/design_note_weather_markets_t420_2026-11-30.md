---
task_id: T-420
title: Kalshi daily weather markets — can a rule that takes when a free public forecast disagrees with the price clear the bar?
date: 2026-11-30
type: PRE-RUN DESIGN NOTE (public pages and public no-auth endpoints only; no account, no key, no paid source)
status: PROPOSAL. No hypothesis measured. No forecast was joined to any price, and no price or forecast to any outcome. N_trials consumed 0. The two sketches in §5 are DRAFTS; nothing is frozen.
follows: T-403 (docs/Sources/design_note_prediction_markets_t403_2026-11-17.md), T-407 (docs/Sources/design_note_prediction_market_information_t407_2026-11-19.md), T-410 §1 and §3.3 (docs/Sources/ideas_census_desk_t410_2026-11-20.md)
---

# T-420: Kalshi daily weather markets and a free-forecast taker rule

## 0. The answer, in plain language

1. **This is not worth a pre-registered trading test; I recommend closing it unrun, with no trial spent.**
2. The idea needs the free government forecast to know something Kalshi's price does not, and the best public evidence says the reverse: a September 2026 study of 7,590 city-days found that Kalshi's prices forecast tomorrow's high about 10 % more accurately than the best free forecast, and that the forecasts drift toward the price rather than the price toward the forecasts.
3. A rule that buys when the two disagree is therefore betting on the less accurate side, and it pays about 2.2 cents a contract (fee plus half the spread) each time.
4. The test itself is possible on free data: Kalshi serves hourly bid and ask prices for every settled weather contract back to August 2021 (19,034 city-day events on 1,939 days), NOAA keeps what its forecasts said at each hour, and the outcomes come with the contracts.
5. But that history can only prove an edge of about 4 to 6 cents a contract, and the evidence leaves room for 0 to 2 cents, so I put the chance of a pass at about 1–2 % on the history (range 0.5–3 %) and about half a percent on a further 12 months of new data; those odds rest on my own scenario weights (§3.5).
6. If a 2-cent edge were real it would be worth roughly $500–$2,000 a year, because only a few dollars sit at the quoted price the afternoon before (a median of $4 at the best offer and about $80 within five cents, in one snapshot); a $1,000 account would saturate it.
7. To collect even that, you would have to open a Kalshi account in your own name outside any IRA, accept a tax treatment nobody has settled (in the worst reading, tax on gross winnings), and let a program place real-money orders, which your ruling of 2026-11-20 excludes until something confidently outperforms.
8. One fact in the brief is out of date: since the contracts of 14 August 2026 these markets settle on The Weather Company's figure for the same climate station, no longer on the National Weather Service's report itself.

**Markers.** **V** = verified today (2026-11-30) by reading the page or the API myself; the source number follows. **R** = recalled, or seen only as a search excerpt, or taken from an earlier project note; not verified today. **[S n]** = source n at the end. "Mine" = my arithmetic or judgement.

---

## 1. The facts

### 1.1 The markets

**What Kalshi lists** (V [S1]: the public `/series` list has 17,244 series; 550 are in "Climate and Weather"; all 550 have `fee_type: quadratic`, `fee_multiplier: 1`).

| Contract type | Series | Settled events | Span | Note |
|---|---|---|---|---|
| **Daily high temperature**, US cities | 24 active (+1 retired Houston series) | **13,049** | 2021-08-06 → 2026-11-29 | The subject of this note |
| **Daily low temperature**, US cities | 24 active | **5,985** | 2025-12-13 → 2026-11-29 | Same 24 stations as the highs |
| Hourly "directional" temperature | 10 with events | 18,180 | 2026-03-10 → today | One strike, above/below, a named hour; settles 25–35 min after close on The Weather Company's reading (V [S4]). A live-observation race, not a forecast market |
| Daily rain | NYC 869 (2021-09-08 → 2026-07-15), Seattle 339 (2021-08 → 2022-08), a multi-city "where will it rain" series 133 (2026-07-15 →), and 16 single-day city events | 1,357 | | Thin; one city for most of the history |
| A multi-city daily-high experiment (`KXCITIESWEATHER`) | 1 | 4,182 | 38 days, 2024-12-12 → 2025-03-04 | Not examined |
| Weekly (average temperature in 11 cities, weekend rain) | 15 with events | 100 | 2026-08 → | Too few |
| Monthly (rain totals, snow by city, tornado count, hottest month) | 51 with events | 261 | | Too few |
| International daily highs and lows (London, Tokyo, Toronto, …) | 41 | **0 settled, 0 open** | | In the catalogue, not trading (V [S1]) |
| Hurricanes, earthquakes, sea ice, ski openings and other one-off or annual series | 295 | not scanned | | Not per-event material |

Counts are events, not outcomes. They come from `GET /events?series_ticker=…&status=settled` for the 255 daily, hourly, weekly and monthly series (438 requests, 0 errors; V [S1]).

**Daily highs, by city** (V [S1]; first settled event → settled events): New York 2021-08-06 → 1,938; Chicago 2021-08-19 → 1,926; Miami and Austin 2023-05-11 → 1,298 and 1,295; Philadelphia and Denver 2024-11-20 → 740 each; Los Angeles 2025-01-05 → 694; San Francisco, Seattle, Las Vegas, New Orleans and Washington DC 2026-01-14 → 317–320 each; Atlanta, Phoenix, Minneapolis and Boston 2026-02-04/05 → 298–299 each; Houston, Dallas, Oklahoma City and San Antonio 2026-02-11 → 292 each; San Diego, Trenton, Newark and Louisville 2026-08-19/28 → 94–103 each.

**Events per day** (V [S1], counted): 1.9 in 2021, 2.0 in 2022, 3.3 in 2023, 4.3 in 2024, 7.4 in 2025, 37.6 in 2026, and **48 a day now** (24 highs + 24 lows). Two thirds of all events (12,532 of 19,034) are from 2026.

**The strike ladder** (V [S1]).
- Six strikes per event: an open lower tail, four buckets each **2 °F wide** (for example "62° to 63°"), and an open upper tail. The ladder is re-cut every day around the expected value.
- Exactly one strike pays $1. The event, not the strike, is the unit of observation.
- This is newer than the markets. In my sample, 2021 events had **one or two** strikes (a single above/below question, or a pair), and 2022 events mostly two or four. The six-strike ladder first appears in December 2022 and is universal from 2023.
- Prices move in 1-cent ticks; contract quantities can be fractional (sizes such as 0.26 appear in the live book).

**Settlement source and station** (V [S1], read from each market's rules text).
- Through the event of **2026-08-13**: "the highest temperature recorded in Central Park, New York … as reported by the National Weather Service's Climatological Report (Daily)".
- From the event of **2026-08-14**: "the maximum temperature recorded at New York City (CLINYC) … according to The Weather Company". The station is unchanged (the code is the NWS climate-report code); the source that reports it changed. The same switch on the same day is in the Chicago high, Los Angeles high and New York low series I read.
- The 24 stations, by the climate-report code in today's rules: NYC (Central Park), MDW (Chicago Midway), MIA, AUS, DEN, PHL, LAX, SFO, SEA, LAS, MSY, DCA, ATL, PHX, MSP, BOS, HOU (Hobby), DFW, OKC, SAT, SAN, TTN, EWR, SDF.
- Contract terms (V [S2], PDF dated 2026-11-03): the Source Agencies are "in hierarchical order, The Weather Company (TWC), National Weather Service, the national weather service for <area>". Only the first official non-preliminary report counts. Revisions after expiration are ignored. If Kalshi judges that report materially wrong it may delay; if no reliable data arrives, the markets "resolve to the last fair price, as determined by the Exchange in its sole discretion".
- The climate day runs on local **standard** time, so in summer it is 1:00 AM to 12:59 AM local (V [S4]). Kalshi's help page, last updated 2026-07-22, still names the NWS report for daily markets; it is stale on the source.
- A companion filing adds The Weather Company as the first source for the rain and other weather-event contracts as well (V [S3], filings dated 2026-08-18 and 2026-09-02).
- Whether The Weather Company's figure always equals the NWS report's figure for the same station: **not verified**. Its portal describes "verified climate observations from official government climate stations" (V [S5]); I compared no data.

**Listing and closing** (V [S1]).
- A market lists at **10:00 AM Eastern the day before** (14:00 UTC in summer, 15:00 UTC in winter), for every city.
- It closes at the end of the event day. For New York that was 11:59 PM Eastern in the July 2022, 2024 and 2025 events I read and 12:59 AM Eastern by July 2026. Since the August 2026 change it is about midnight to 1:00 AM local time in every city.
- It expires "the sooner of the first 7:00 or 8:00 AM ET following the release of the data … or one week after".

**Fees** (formula V [S7] from a Wayback capture of 2026-06-12, "effective Feb 5, 2026"; the live page returned HTTP 429. Structure V [S1] today).
- Taker: `round up to the next cent ( 0.07 × C × P × (1 − P) )`, per order. That is 1.47 c a contract at 30 c and 1.75 c at 50 c on a 100-lot. A one-contract order between 20 c and 80 c pays 2 c.
- Maker: nothing on weather. The series that carry a maker fee (about 160) are flagged `quadratic_with_maker_fees` in the API, and none is in this category.
- No settlement fee; ACH is free (V [S7]).

**Position limit** (V [S2]): a Position Accountability Level of $25,000 per strike, per member. It is not a hard cap, and it is irrelevant at this size.

**Who may not trade** (V [S1]): employees of the source agencies, and anyone holding material non-public information on the underlying.

### 1.2 Free price history

**The endpoints work for weather with no account** (V [S1]).
- `GET /historical/markets/{ticker}/candlesticks` serves markets settled before the moving cutoff (today 2026-10-01); `GET /series/{series}/markets/{ticker}/candlesticks` serves later ones.
- Each candle has open/high/low/close of the yes bid, the yes ask and the trade price, plus volume and open interest. Resolution is 1 minute, 1 hour or 1 day. A 2026 strike had 32 one-minute candles in one hour of the afternoon before; a 2022 strike had 1.
- History reaches the first events (a candle series exists for `HIGHNY-21AUG10`).
- Candles carry **no sizes**. Depth can only be read live (§3.6).
- The field names differ between the two tiers (`close` in the historical tier, `close_dollars` in the live tier). A reader that assumes one will silently read nulls from the other.

**The sample** (V [S1]; counts and quotes only).
- 400 events: 10 drawn at random (seed 420) from each of 40 series-by-year cells. The cells are the seven long-listed high series in every year they existed, four of the thirteen high series added in early 2026 (Atlanta, Dallas, Washington, San Francisco), and four of the seven low series listed in December 2025 (Austin, Denver, New York, Philadelphia).
- For each strike I read hourly candles from the listing up to **08:00 local on the event day and no later**, and took the closing bid and ask of the last candle at or before each decision time. 2,689 requests, 0 errors, 6 HTTP 429 answers retried.
- "Two-sided" = bid ≥ 1 c, ask ≤ 99 c, ask > bid. "Live strike" = two-sided with a mid between 5 c and 95 c. "Cost" = half the quoted spread plus the taker fee at the ask, for the highest-priced strike.

| Group (events) | Decision time | Events with ≥ 3 two-sided strikes | Spread of live strikes: median / 75th / 90th | Favourite's mid (median) | Cost (median) | Sum of the six asks | Contracts traded by then (median) |
|---|---|---|---|---|---|---|---|
| Highs, 7 long-listed cities, **2026** (70) | day before, 12:00 local | 100 % | 1 c / 2 c / 4 c | 0.40 | **2.2 c** | 1.06 | 2,122 |
| ″ | day before, 18:00 local | 100 % | 1 c / 2 c / 4 c | 0.45 | **2.2 c** | 1.07 | 6,870 |
| ″ | event day, 08:00 local | 99 % | 2 c / 3 c / 4 c | 0.52 | 2.7 c | 1.08 | 31,400 |
| Highs, cities added in 2026 (40) | day before, 18:00 local | 100 % | 1 c / 3 c / 5 c | 0.39 | 2.2 c | 1.06 | 2,763 |
| ″ | event day, 08:00 local | 95 % | 2 c / 4 c / 6 c | 0.46 | 2.7 c | 1.06 | 10,994 |
| Lows, 2026 (40) | day before, 18:00 local | 100 % | 3 c / 6 c / 8 c | 0.39 | 3.5 c | 1.08 | 1,187 |
| ″ | event day, 08:00 local | 57 % | 8 c / 14 c / 23 c | 0.86 | 3.8 c | 1.13 | 6,861 |
| Highs, 7 cities, 2025 (70) | day before, 18:00 local | 100 % | 4 c / 5 c / 9 c | 0.41 | 3.7 c | 1.15 | 2,728 |
| Highs, 2024 (60) | day before, 18:00 local | 98 % | 5 c / 7 c / 11 c | 0.44 | 4.6 c | 1.24 | 2,343 |
| ″ | event day, 08:00 local | 82 % | 9 c / 26 c / 70 c | 0.49 | 5.7 c | 1.50 | 6,228 |
| Highs, 2021–2023 (80) | day before, 18:00 local | 60 % | 5 c / 7 c / 14 c | 0.46 | 4.2 c | 1.20 | 1,008 |
| ″ | event day, 08:00 local | 40 % | 7 c / 31 c / 56 c | 0.48 | 5.5 c | 1.36 | 1,756 |

What the sample says:
- **Coverage is near-complete from 2023 and complete in 2026.** By year, at 18:00 local the day before, the share of sampled events with at least three two-sided strikes was 0 of 20 in 2021 (one- and two-strike events), 10 of 20 in 2022, 38 of 40 in 2023, 59 of 60 in 2024, 102 of 110 in 2025 and 150 of 150 in 2026. The eight 2025 misses are the first weeks of the low series (December 2025), which opened almost unquoted (spreads near 87 c).
- **The brief's first example time does not work.** At 10:00 local the day before, only about half of the events were even listed (48–57 % of the highs), because every market lists at 10:00 Eastern. For Eastern cities that is the listing instant. I therefore measured 12:00 and 18:00 local as well.
- **For the lows, 08:00 on the event day is after the event.** The low usually falls near sunrise, so by 08:00 the favourite's mid is 0.86 and only two strikes are still live. The lows' only forecast-time decision points are on the day before.
- **The market became a different market in 2026.** The median spread fell from 4–5 c to 1 c, the cost of a taker from about 4 c to 2.2 c, and the price of buying all six strikes from $1.15–$1.24 to $1.06–$1.08.
- **Most trading happens on the event day.** Median lifetime volume per event (contracts, V [S1]): 5,325 in 2021–2023; 15,334 in 2024; 55,642 in 2025; 154,058 in 2026 for the long-listed highs; 48,679 for the 2026 cities; 19,684 for the lows. Against that 154,058, the median traded by 18:00 the day before was 6,870 (about 4 %) and by 08:00 on the day 31,400 (about 20 %); these are ratios of medians. The liquid part of this market is the part that watches the thermometer, not the part that reads tomorrow's forecast.

### 1.3 Free point-in-time forecasts

| Archive | What it holds | Kalshi's stations | History | Cadence | Distribution or point | Issue time kept? |
|---|---|---|---|---|---|---|
| **NOAA National Blend of Models text bulletins**, public AWS bucket `noaa-nbm-grib2-pds`, prefix `blend.YYYYMMDD/HH/text/` (V [S17]) | Five station bulletins per cycle: NBS, NBH, NBE, NBX and **NBP** | All 27 station codes I checked (the 24 in use and KORD, KIAH, KDAL) are in the 2023-07-15 13 UTC NBP file, which holds 9,576 stations | Bucket starts 2020-05-18; text present on 2021-08-05 and on 2026-11-28 | Every cycle I checked (00, 01, 06, 07, 12, 13, 18, 19 UTC) | **NBP is a distribution**: the mean, standard deviation and 10th/25th/50th/75th/90th percentiles of the daily maximum and minimum | Yes: the object's posting time. The 13 UTC NBS file was posted at 14:21 UTC and the NBP at 14:36 UTC on 2023-07-15 |
| **Iowa Environmental Mesonet MOS archive** (V [S16]) | GFS MOS, NAM MOS, NBS, NBE, LAMP | KNYC returned rows for GFS, NBS and NBE runs of 2021-08-05 | GFS MOS 2003-12-16 → now; NBS 2018-11-07 → now; NBE 2020-07-23 → now; LAMP 2020-07-12 → now; NAM MOS 2008-12-09 → **2026-11-03 (ended)** | Four cycles a day archived | Point: the max/min field (`n_x`, `txn`) and 3-hourly temperatures | Yes: the run time is a column |
| NDFD, the official gridded forecast, `noaa-ndfd-pds` (bucket V [S18]; depth not checked) | Gridded official forecast | Nearest grid point | Not checked | Several a day | Point | Not checked |
| GEFS ensemble, `noaa-gefs-pds` (V [S18]) | Global ensemble, gridded (31 members: R) | Nearest grid point; raw model output needs bias correction | 2017-01-01 → now | Four a day | A raw ensemble (a distribution only after correction) | Cycle time |
| GFS `noaa-gfs-bdp-pds`, HRRR `noaa-hrrr-bdp-pds` (V [S18]) | Raw model grids | Nearest grid point | GFS 2021-02 → now; HRRR 2014-07-30 → now | 4 a day; hourly | Point | Cycle time |
| The NWS point-forecast API (api.weather.gov) | Current forecast only | — | **No archive** (R) | — | — | — |

**The simplest honest forecast input is the NBP bulletin**: free, hourly, a stated distribution for exactly these stations, with a posting time. One file is about 35 MB (all stations); a study needs one or two files per day.

**How large the errors are** (V [S10], Table 2 of the study in §1.4: root-mean-square error in °F, seven cities pooled, January 2022 → 12 August 2026).

| Forecast | 11:00 ET the day before | 19:00 local the day before | 08:40 ET on the day |
|---|---|---|---|
| **Kalshi's price-implied forecast** | **2.44** | **2.21** | **1.88** |
| National Blend of Models | 2.70 | 2.45 | 2.12 |
| LAMP (bias-corrected) | 2.83 | 2.63 | 2.19 |
| NDFD (the official forecast) | 2.83 | 2.66 | 2.33 |
| GFS MOS | 3.17 | 2.95 | 2.69 |
| HRRR (bias-corrected) | 3.32 | 3.07 | 2.63 |
| ECMWF (bias-corrected) | 3.31 | 3.16 | 2.68 |
| Optimal out-of-sample combination of the six | 2.45 | 2.25 | 1.90 |

- By city, the Blend's day-before error is 1.6 °F in Miami and 2.6–3.5 °F in the other six (V [S10]).
- On 4.6 % of days the calendar-day high falls outside the daytime window that the Blend, NDFD and MOS forecast (V [S10]). A rule must handle those days by a stated convention.
- The NWS's own long-run verification (V [S19] for the document; the numbers are in figures only) covers 79 stations. My recollection is a day-one maximum-temperature mean absolute error near 3 °F for GFS MOS, a little lower for the official forecast (R).
- Mine: with an error of 2.2–2.7 °F and 2 °F buckets, the most likely bucket has a probability of roughly 30–35 %. That matches the favourite's median mid of 0.39–0.45 the day before.

### 1.4 What is already known

1. **Crosier, "Prediction Markets Beat the Weather Forecast on Tomorrow's High Temperature", arXiv 2609.23969, 21 September 2026** (V [S10], read in full). A preprint by one author with no stated affiliation; not peer reviewed.
   - Data: Kalshi daily highs in seven cities, 7,590 city-days, to 12 August 2026 (the last NWS-settled day). The market's forecast is the mean of the distribution implied by the strike mids.
   - The market beats **every** public product at all three times in the table above, by 9.8 % to 30.6 % in RMSE. Every gap is significant at 1 %.
   - It beats the **optimal combination** of the six by 3.1 %, 4.3 % and 3.0 %. The last is significant only at 10 %, and not at all without the liquidity screens.
   - It beats the Blend in six of seven cities; the exception is Miami, where the forecast is already within 1.6 °F. The margin is 10–16 % from November to June and 1–4 % from July to October.
   - **The price does not react to forecast updates.** A typical disagreement of 1.49 °F moves the next Blend revision 0.063 °F toward the market; a typical Blend revision of 0.43 °F moves the market 0.016 °F. "When the new forecast lands, it does not seem to be news to the traders."
   - It tests no trading rule and reports no returns, fees or spreads.
   - Its screens drop 14 % of observations as illiquid, "almost all" from 2022–2024.
2. **Brown (2026), a working paper on ForecastEx temperature markets** (R: cited by [S10] as concurrent work; I could not find or read it, and Interactive Brokers' pages returned HTTP 403 [S21]). Per [S10], it compares ForecastEx prices with twenty forecast products at 24 locations over seven months of 2026 and finds the market ahead of every one. The author's posts on the broker's site are promotional and I read only search excerpts of them.
3. **Bürgi, Deng & Whelan (2026), Table 8** (V [S11]). For "Climate & Weather" contracts (29,924 observations, 2021 → April 2025), pre-fee profit in cents = −0.997 + 0.031 × price. Cheap contracts lose and dear ones gain a little, before fees; the line crosses zero near 32 c. Across all categories the paper finds takers lose on average (T-403 [S25]).
4. **OddsReference, "Forecast Efficiency in CFTC-Regulated Weather Prediction Markets"** (V [S12], read). **A website, not a journal**: no named author, no peer review, on a site that sells betting calculators and carries an affiliate disclosure. It reports that a GFS/NAM MOS model picks the right bucket 33 % of the time, yet no rule clears fees. I do **not** rely on its numbers: it describes six buckets "typically 5 °F wide" and settlement on GHCN stations, and both contradict the 2 °F ladder and climate-report settlement I read from the API today.
5. **A public GitHub snapshot of a Kalshi weather bot** (V [S13]; an anonymous account's README). It has never traded: "has never had live Kalshi credentials installed". Its model-versus-price strategy "was measured to lose money" on cheap far-out buckets (no figures). Its main strategy is not a forecast rule at all: it buys a bucket once live observations have already locked it in.
6. **A University of Texas student's blog** (V [S14], September 2025): a calibration dashboard for seven cities; it states no numbers.
7. **Kalshi's own research** (R [S22]: the pages returned HTTP 429; search excerpts only): daily weather calibration "close to the diagonal". It is the company's self-assessment.
8. **Who makes these markets: not established.** Nothing I could read names a market maker. Volume (R, press): the category is "on pace" for $1.1 billion a year per a Kalshi release quoted by Gizmodo (V [S6] for the quotation), up 500 % in a year.

**Reading these together.** Nobody has published a credible, costed test of a forecast-versus-price taker rule on these markets. But the one careful study measures the quantity such a rule depends on, and it points the wrong way.

---

## 2. Practicalities the owner must know

| Item | Finding |
|---|---|
| IRA | **No route found.** Kalshi offers individual accounts only; tastytrade says Kalshi contracts are "not IRAs" (R: T-403 [S25]). A search today found nothing newer than a 2025 statement of intent by Kalshi's chief executive (R) |
| Tax | **Unsettled** (R: T-403 §3 [S25]). The candidate treatments run from §1256 (60/40) to wagering, where losses offset winnings only for itemizers. A tax-press excerpt says the IRS had issued no guidance as of July 2026 (R [S23]). Kalshi's forms do not characterize trading profit (R: T-403). A rule that turns its stake over daily makes the wagering reading expensive |
| Automation | Kalshi documents a trading API with rate tiers; the Basic tier allows about 20 reads and 10 writes a second (V [S9]). Its keys are scoped and signed (R: T-403 [S25]). Nothing I read forbids automated orders |
| Kalshi's Developer Agreement (V [S8]: the PDF on Kalshi's public bucket, marked v1.1, undated) | "Use of Kalshi APIs is expressly limited to facilitating a member's own trading on the Exchange." An API user "must be a Member". It prohibits "collecting, caching, aggregating, or storing data or content accessed via the API except for purposes of facilitating your own trading on Kalshi". See §7, item 2 |
| Kalshi's rulebook on automated trading | **Not read** (the kalshi.com documents returned HTTP 429) |
| Engineering | An order path touches `live_trader/` and Engine B limits: propose-first under the project rules. No such path exists today |
| ForecastEx (Interactive Brokers) | It lists daily-high temperature contracts: an initial ten US cities since November 2025, hourly contracts since November 2026, settled on airport station readings (R: search excerpts of the broker's pages, which returned HTTP 403; [S10] cites a study of 24 ForecastEx locations). Its fee is "$0.01 … per contract, charged to each side" (V [S20]). **IRA eligibility: UNCONFIRMED**; the ForecastEx FAQ does not mention retirement accounts (V [S20]) and I found no statement either way. The same reported result applies there: the price beats the forecasts |

---

## 3. The arithmetic

### 3.1 The bar
`z_c` = the expected maximum of 372 null t-statistics = **2.96** (the project's formula, reproduced: 2.962). A real effect needs an expected t of 3.80 for 80 % power. Per-event designs: t = (mean net edge ÷ per-event SD) × √(independent events) (T-410 §1.3 [S25]).

### 3.2 How many independent events
- **History:** 19,034 city-day events on **1,939 settlement days**. From 2025-01-01: 15,244 on 698 days. From 2026-01-01: 12,532 on 333 days. Settled on The Weather Company (2026-08-14 on): 5,097 on 108 days.
- **Forward:** 48 a day, so 17,520 a year on 365 days.
- **Clustering.** Cities share weather systems, and New York, Newark, Trenton and Philadelphia are nearly one forecast problem. A city's high and low also share an air mass. Standard errors are clustered by settlement date. For planning I use a design effect of 1 + (m − 1)·ρ_c per day, with m events that day and ρ_c the same-day correlation of the rule's profit across events. **ρ_c is my judgement: 0.10, with 0.05 and 0.20 as sensitivities.** A test would measure it.
- Persistence across days (a regime in which the forecast runs warm all week) lowers the count further. The project's block bootstrap by date handles that at measurement; this planning table does not.

| Effective independent events | ρ_c = 0.05 | **ρ_c = 0.10** | ρ_c = 0.20 | Days (the floor) |
|---|---|---|---|---|
| All history | 9,747 | **7,336** | 5,256 | 1,939 |
| 2025 on | 6,375 | **4,284** | 2,670 | 698 |
| 2026 on | 4,337 | **2,647** | 1,491 | 333 |
| Weather-Company-settled only | 1,539 | **907** | 498 | 108 |
| Forward, per year | 5,230 | **3,074** | 1,685 | 365 |

### 3.3 What the evidence leaves room for (mine)
- Take the study's opening-hour numbers: market error 2.44 °F, Blend error 2.70 °F, and a typical disagreement of 1.49 °F. Those three imply an error correlation of 0.84. The best blend of the two then puts a weight **w ≈ 0.20** on the Blend and 0.80 on the market, and improves the market's error by under 1 %.
- That weight is fragile. If the disagreement were 1.2 °F it would be 0.04; at 1.8 °F, 0.29. The 1.49 is pooled over all hours, not measured at one decision time. It also includes the noise of reading a mean out of six strike mids, and noise in the market reading inflates the weight without being tradeable. **Plausible range: 0 to 0.3, most of the mass below 0.1.**
- What a weight is worth: when the forecast is d degrees from the market, the best estimate moves w·d. For the best-placed strike, a 1 °F move in the estimate changes its probability by about 7.6 c (2 °F bucket, 2.4 °F error). A disagreement of 2 °F or more occurs on about 18 % of city-days and averages 2.7 °F. Gross edge on those days ≈ 7.6 × 2.7 × w = **20.5 c × w**.
- Cost: 2.2 c measured (§1.2), and I add 0.2 c for fee rounding on small lots and a first tick of slippage: **2.4 c**. Break-even weight: **w ≈ 0.12**.

| Weight on the free forecast | Net edge per traded contract | My prior |
|---|---|---|
| ≤ 0.10 | ≤ 0 (the rule pays the cost) | **75 %** |
| ≈ 0.15 | +0.7 c | 15 % |
| ≈ 0.20 | +1.7 c | 8 % |
| ≈ 0.30 | +3.75 c | 2 % |

### 3.4 The edge the bar requires
Net cents per contract, which is also cents per $1 of contract notional. Per-contract SD 45 c (√(p(1−p)) for prices between 25 c and 75 c; mine). ρ_c = 0.10. Each cell shows the edge that reaches t = 2.96, then the edge for 80 % power.

| Sample | If the rule traded every event | If it trades 18 % of events (a ≥ 2 °F disagreement) |
|---|---|---|
| All history | 1.6 c / 2.0 c | **3.7 c / 4.7 c** |
| 2025 on | 2.0 c / 2.6 c | 4.8 c / 6.2 c |
| 2026 on | 2.6 c / 3.3 c | 6.1 c / 7.8 c |
| Weather-Company-settled only | 4.4 c / 5.7 c | 10.4 c / 13.4 c |
| **Forward 6 months** | 3.4 c / 4.4 c | **8.0 c / 10.3 c** |
| **Forward 12 months** | 2.4 c / 3.1 c | **5.7 c / 7.3 c** |
| 2026 on + forward 12 months | 1.8 c / 2.3 c | 4.2 c / 5.3 c |

At ρ_c = 0.05 these fall by about 13–23 %; at 0.20 they rise by about 18–35 %. On a 33 c contract, 4.7 c is 14 % of the stake per trade.

### 3.5 Pass probability
P(pass) = Σ prior(s) × Φ(E[t | s] − 2.96), over the four scenarios of §3.3 (the method of T-410 §1.5). A net loser cannot pass, so the first scenario contributes nothing.

| Sample | Central (18 % traded, ρ_c 0.10) | Range (18–25 % traded, ρ_c 0.05–0.20) | At a one-trial bar (z 1.645), central |
|---|---|---|---|
| All history | **1.6 %** | 1.1–3.1 % | 7 % |
| 2025 on (the liquid era) | **0.8 %** | 0.5–2.0 % | 5 % |
| Forward 6 months | 0.2 % | 0.1–0.7 % | 3 % |
| Forward 12 months | 0.5 % | 0.3–1.6 % | 5 % |
| 2026 on + forward 12 months | 1.2 % | 0.6–3.0 % | 6 % |

- The all-history figure flatters the rule. Before 2026 a taker paid 4–6 c, not 2.2 c, and three quarters of the sampled 2021–2022 events had fewer than three quoted strikes.
- About two thirds of that probability comes from the 2 % scenario in which the free forecast deserves a weight near 0.3. In the 8 % scenario the edge is real and still fails the bar about nineteen times in twenty.
- **What is judgement here:** the four priors, ρ_c, the 18 % trade share, the 45 c SD, and the mapping from weight to cents. What is not: the event counts, the costs, and the study's error figures.

### 3.6 Capacity and dollars
**Depth, one live snapshot** (V [S1]: 2026-11-30 20:16 UTC, 15:16 Eastern, a Monday; 96 open events; top of book for every strike and a five-level book for the two highest-priced strikes of each event).

| Events | Spread of live strikes: median (25th–75th) | $ at the best offer, live strikes: median (25th–75th) | $ at the favourite's best offer | $ on offer within five price levels: median (25th–75th) | Contracts traded so far (median) |
|---|---|---|---|---|---|
| Highs listed five hours earlier (tomorrow's high) | 4 c (1–7 c) | **$4** ($2–$8) | $14 | **$81** ($43–$135) | 626 |
| Lows listed five hours earlier | 11 c (7–15 c) | $2 ($1–$5) | $3 | $36 ($25–$50) | 135 |
| Highs on their event day (mid-afternoon) | 7 c (2–9 c) | $4 ($1–$21) | $24 | $86 ($15–$217) | 11,426 |

- The snapshot's spreads are wider than the 2026 sample's (4 c against 1 c the afternoon before). One Monday after a holiday is not a census; I report both.
- **Dollars a day.** If the rule fired on 18 % of 48 events, that is about nine trades a day. At the touch it could stake about $4–$14 per high and $2–$5 per low: **$25–$80 a day, $10,000–$30,000 a year** of stake, with about $35–$110 in flight. Taking five levels would stake up to about $500 a day and pay 1–4 c more per contract, which is more than the edge in every scenario but the last.
- **Dollars a year if the edge were real** (stake × edge ÷ a 33 c price):
  - +0.7 c: **$200–$650**;
  - +1.7 c: **$500–$1,600**, perhaps $2,000 with patient orders;
  - +3.75 c (deep enough to walk the book): **$1,100–$3,400** at the touch, up to about $10,000 if the five-level depth refills daily. One snapshot does not show that it does.
- **Expected value, before any proof:** 15 % × ~$400 + 8 % × ~$1,000 + 2 % × ~$5,000 ≈ **$250 a year**. The test could only confirm the last of those scenarios with any reliability (2 % × a 53 % pass × ~$5,000, plus a few dollars from the others), so the value reachable through the gate is about **$60 a year**. That is the same order as every other candidate in T-410.
- **Being small is no handicap here, and no help either.** A $1,000 account saturates the opportunity. But whoever is quoting 1 c spreads has already put the forecast into the price.

---

## 4. Why I do not think the taker form can work (trying to break it first)

1. **The counterparty is not a forecaster who is slower than the government. It is whoever is already ahead of it.** The study's regressions show the Blend moving toward the price. A taker armed with the Blend holds the stale side.
2. **The fee is the binding cost and it is largest exactly where the trade is.** At 30–50 c the fee alone is 1.5–1.75 c; the spread adds half a cent. Unlike the spread, the fee does not shrink as the market gets more competitive.
3. **The forecast-time market is thin; the liquid market is the observation-time market.** Four percent of an event's volume trades by the evening before. A forecast rule lives in the thin part.
4. **The early history is a different substrate, twice over.** Before 2026 the spreads were 4–5 c, and before 2023 most events had too few strikes; a pooled test would lean on a market that no longer exists. And on 2026-08-14 the settlement source changed, which leaves 108 days on the current one. Under `[NN-SUBSTRATE-REVERIFY]` a pooled pass would still owe a re-run on the current substrate.
5. **What could rescue it, honestly:** the study measures the mean, and a rule trades buckets. Prices could be right on average and wrong in shape, for example too much in the tails (the favourite–longshot pattern of [S11]). That is T-403's hypothesis, which is already drafted and already rated a low prior. It is not this one.

---

## 5. Two hypothesis sketches (DRAFT pre-registration; nothing frozen; nothing run)

Both use the same inputs, fixed before any outcome is read.
- **Universe:** every settled daily **high**-temperature event in the 24 US city series with a settlement date from **2025-01-01** to the freeze date (9,259 events on 698 days today). The start is chosen from coverage and spreads alone (§1.2). Earlier events are a labelled secondary, never the verdict. Lows, rain and hourly markets are out.
- **Decision time:** **18:00 local time on the day before** the event. One time only.
- **Forecast:** the most recent NBP bulletin for the settlement station whose posting time on the public bucket is at least 30 minutes before the decision time. Model probability `q` for each strike: a piecewise-linear distribution through the bulletin's 10th, 25th, 50th, 75th and 90th percentiles of the daily maximum, with normal tails matched at the 10th and 90th. The settled value is a whole degree, so "62° to 63°" is the interval [61.5, 63.5).
- **Price:** the closing yes bid and yes ask of the last hourly candle ending at or before the decision time.
- **Outcome:** Kalshi's own `result` field for each strike.
- **Fail closed (`[NN-FAIL-CLOSED]`):** an event with no bulletin in the 12 hours before the decision time, or fewer than three two-sided strikes, is dropped and **counted**. More than 5 % dropped is a FAIL of the run, not a smaller sample.

### H1 — information: does the free forecast add anything to the price? (not a trade)
- **Statistic:** β in `y − m = β·(q − m) + ε`, over every two-sided strike of every event, where `y` is 1 if the strike paid and `m` is the bid–ask midpoint. Standard errors clustered by settlement date, and the project's block bootstrap by date.
- **PASS (information exists):** t(β) ≥ z_c and bootstrap `ci_low(β)` > 0.
- **Falsifier, by upper bound:** if the one-sided 95 % upper bound of β is below the **break-even weight** (0.12 on today's costs; recomputed from the measured cost at freeze, before outcomes are read), the verdict is **CLOSED**: no taker rule built on this forecast can cover the fee and half the spread. Anything between is INCONCLUSIVE and is recorded as such, with no second look.
- **Scope of a CLOSED verdict:** this forecast (NBM percentiles), this time, daily highs, 2025 on, the taker form. It does not cover maker orders, same-day rules that use live observations, other forecast sources, or lows.
- **Known bias, stated in advance:** noise in the midpoint pushes β upward. With 1 c spreads it is negligible; before 2025 it is not, which is one more reason for the window.
- **Planning power (mine):** a standard error of about 0.026 at ρ_c 0.10, computed in temperature terms (2.42 °F of residual error over 1.49 °F of disagreement and 3,876 effective events); the strike-level form may be less sharp. A true weight of 0.10 is detected with about 80 % power; a true weight of 0.05 or less is closed about 85 % of the time or more. On my priors, with the 75 % of §3.3 split as 45 % near zero, 20 % near 0.05 and 10 % near 0.10: **≈ 64 % CLOSED, ≈ 36 % information detected**. "Detected" is far from "tradeable".
- **Trials consumed: 1.**

### H2 — the trade: a taker at the ask, net of fee (only if H1 passes)
- **Rule:** for each event, compute for every strike the net gap of buying Yes, `q − ask − fee(ask)`, and of buying No, `(1 − q) − (1 − bid) − fee(1 − bid)`. Take the single largest gap in the event. Trade it if it is at least **3 c**. One position per event, held to settlement.
- **Cost model:** fill at that ask (or 1 − bid) **plus 1 c** of slippage, because candles carry no size and the snapshot found a median of $4 at the best offer. Fee by the published formula on a 10-contract order, rounded up to the cent.
- **Primary statistic:** mean net profit per traded event, in cents per contract, with standard errors clustered by settlement date and the block bootstrap by date.
- **PASS needs all of:** t ≥ z_c; bootstrap `ci_low` > 0; mean ≥ +1.0 c; at least 300 traded events; no single city supplying more than half the profit; a clean census; and a positive mean (not necessarily significant) on the Weather-Company-settled sub-window. Without the last it is labelled "under the prior substrate; re-verify required".
- **REFUTED** if the mean is ≤ 0 or t < z_c at the single evaluation. **Scope:** NBM percentiles, 18:00 local the day before, taker, daily highs, 2025 on.
- **Pass probability:** about 1 % on this window (§3.5).
- **Trials consumed: 1.** Any second decision time, threshold, forecast source or city set is a new trial.

**Cost of running H1:** about 56,000 candle requests (9,259 events × 6 strikes), 5 to 8 hours at the rate the public endpoint accepted today; about 700 NBP files of 35 MB each, streamed and discarded; one or two days of building, with tests. No account, no money.

---

## 6. Recommendation

**Default: CLOSE UNRUN. Zero trials.**

- The premise is contradicted by the best available measurement on the same markets, over nearly the whole history a test would use.
- The plausible net edge (0 to +2 c) sits below what the history can prove (4 to 6 c). The chance of a pass is about 1–2 %.
- A pass would buy a pilot worth $500–$2,000 a year, in a taxable account with an unsettled tax treatment, on an order path the owner has ruled out for now.
- A null would add little: it would re-measure what the study already shows.

**If the director would rather close this family by measurement than by citation: freeze H1 alone.** It is the cheaper and more decisive of the two. It uses every strike, needs no threshold, and about two times in three it returns a CLOSED verdict with an upper bound, which is stronger than a failure to reject. It costs one trial and two days. H2 is frozen only if H1 passes.

**Do not collect forward data first.** The venue and NOAA already keep the prices and the forecasts, so waiting buys nothing but depth readings. The one thing a recorder would add is order-book size, and the Developer Agreement question (§7, item 2) should be answered before the project stores more of Kalshi's data.

**What would reopen it:**
1. a replicated finding that some public forecast beats the price in a named city or season;
2. a fee cut on weather contracts (the fee is about two thirds of the taker's cost; without it the break-even weight falls from 0.12 to about 0.03);
3. the same contracts in an IRA-eligible venue with a flat fee, if ForecastEx's eligibility is ever confirmed.

---

## 7. Incidental findings (not fixed; for the director)

1. **The settlement source changed on 2026-08-14.** Any future use of these markets, as a trade or as information, spans two substrates. Kalshi's own help page still describes the old one.
2. **Kalshi's Developer Agreement and the project's Kalshi archive.** The v1.1 text limits API use to "facilitating a member's own trading", requires the user to be a Member, and prohibits storing API data for any other purpose [S8]. The public endpoints need no key, and the API documentation provides for unauthenticated reads. But the project is not a member, and its daily archive (T-405) and the T-403, T-407 and T-420 censuses read and store API data for research. I am not a lawyer and I do not know that v1.1 is the current version. It is the owner's call whether this matters; it should be an informed one.
3. **A reader keyed to one candle schema reads nulls from the other tier** (`close` against `close_dollars`). The T-405 defect class; relevant to any future candle reader.
4. **The published "paper" most likely to be found by a search (OddsReference) misdescribes the contracts.** It should not be cited inside the project as evidence.

---

## 8. What I could not verify

1. Kalshi's live fee schedule (HTTP 429). The 0.07 coefficient is from a June 2026 Wayback capture; today's API confirms the fee type, not the number.
2. Kalshi's rulebook provisions on automated trading (not read), and the date and currency of the Developer Agreement PDF.
3. Who makes these markets.
4. ForecastEx's weather contract list, settlement source and IRA eligibility (the broker's pages returned HTTP 403; search excerpts only).
5. Brown (2026); Kalshi's own calibration research (HTTP 429); a Bloomberg article of 2026-04-10 on these markets (not read).
6. Whether The Weather Company's figure always equals the NWS climate report's.
7. The NWS verification numbers (figures only), the depth of the NDFD bucket, and the ECMWF open-data archive.
8. Depth at 08:00 local on the event day. The snapshot was taken once, mid-afternoon.
9. ρ_c, the trade share, and the weight-to-cents mapping: planning values, deliberately not measured, because measuring them would join forecasts to prices.
10. The 1.49 °F disagreement is pooled over all hours in [S10]; its value at one decision time is unknown.
11. The 295 one-off, annual and custom climate series were not scanned for events.
12. Everything on tax (§2).

---

## 9. Method, departures from the brief, and provenance

- **Hosts and volume.** Kalshi's public API: about 3,500 requests in all, at no more than about four a second, with 12 HTTP 429 answers retried and no errors. User-Agent `python-urllib`; no project name, no contact detail, no account. Also read: the Iowa Environmental Mesonet (3 requests), NOAA's public buckets (about 25 listings and one 35 MB bulletin), arXiv, the Wayback Machine, cftc.gov, weather.gov, and the pages in Sources.
- **What was joined to what.** Nothing. I counted events, read quotes at fixed times, read rules text, listed forecast archives and checked that station blocks exist. No forecast value was compared with any price, and no price or forecast with any result.
- **Outcome exposure, disclosed.**
  - My first two probes printed post-event quotes of seven single strikes, all New York highs: two strikes of 29 November 2026, and one each of 15 July 2022, 2024, 2025 and 2026 and 20 November 2026. End-of-life quotes reveal those strikes' outcomes. They were not recorded or used.
  - Every later candle pull ends at 08:00 local on the event day. The market listings the API returns always carry the result fields; my scripts never read, stored or printed them.
  - For the low-temperature events, the 08:00 quote falls after the low has usually occurred, so the quotes of those 80 sampled events partly reveal outcomes. They sit in the scratch file as quotes and were used only for the coverage rows. The depth snapshot likewise saw live quotes of that afternoon's events.
- **Departures.**
  - Decision times: I added 12:00 and 18:00 local the day before, because 10:00 local is the listing instant for Eastern cities.
  - I did not reuse the client in `scripts/archive_altdata_t136.py` (its User-Agent names the project); I read it with the Read tool only and wrote a 30-line helper.
  - One NBM bulletin was downloaded to check station coverage; its forecast values were not used.
- **Scripts** (in the session scratchpad under `t420/scripts/`, not in the repo; nothing was written under `data/`):
  - `kget.py`: the HTTP helper;
  - `s01_series.py`, `s03_count_events.py`, `s04_summarize_events.py`: the series list and the settled-event census;
  - `s02_probe_one.py`, `s05_probe_hist.py`, `s10_rules_text.py`: rules text, ladder shape and the settlement-source dates;
  - `s06_sample_quotes.py`, `s08_analyze_quotes.py`, `s12_checks.py`: the 400-event quote sample;
  - `s09_live_depth.py`, `s11_analyze_depth.py`: the live depth snapshot;
  - `s07_power.py`: the tables of §3;
  - `nbp_stations.py`, `pdftxt.py`, `htmltxt.py`: station check and text extraction.

---

## Sources (read 2026-11-30 unless marked)

1. Kalshi public API, live reads: `GET https://api.elections.kalshi.com/trade-api/v2/series`, `/series/KXHIGHNY`, `/events?series_ticker=…&status=settled`, `/events?series_ticker=…&status=open&with_nested_markets=true`, `/markets?event_ticker=…`, `/historical/cutoff`, `/historical/markets?event_ticker=…`, `/historical/markets/{ticker}/candlesticks`, `/series/{series}/markets/{ticker}/candlesticks`, `/markets/{ticker}/orderbook?depth=5`
2. Kalshi contract terms, GLOBALTEMPERATURE (PDF created 2026-11-03), https://assets.kalshi.com/contract_terms/GLOBALTEMPERATURE.pdf
3. KalshiEX LLC filings with the CFTC, WEATHEREVENT contract terms (redlines), https://www.cftc.gov/filings/orgrules/rules08182618127.pdf and https://www.cftc.gov/filings/orgrules/rules09022622971.pdf
4. Kalshi Help Center, "Weather markets" (last updated 2026-07-22), https://help.kalshi.com/markets/popular-markets/weather-markets
5. The Weather Company and Kalshi climate data portal, https://weather.com/kalshi
6. Gizmodo, "Kalshi teams up with The Weather Co. on markets that are nearly impossible to insider trade", 2026-08-27, https://gizmodo.com/kalshi-teams-up-with-the-weather-co-on-markets-that-are-nearly-impossible-to-insider-trade-2000803871
7. Kalshi fee schedule, Wayback capture of 2026-06-12 ("Last updated and effective: Feb 5, 2026"), https://web.archive.org/web/20260612075630id_/https://kalshi.com/docs/kalshi-fee-schedule.pdf ; the live https://kalshi.com/docs/kalshi-fee-schedule.pdf returned HTTP 429; Help Center "Fees" (last updated 2026-04-19), https://help.kalshi.com/en/articles/13823805-fees
8. Kalshi Developer Agreement, v1.1 (undated PDF), https://kalshi-public-docs.s3.amazonaws.com/Kalshi-Developer-Agreement.pdf
9. Kalshi API documentation, "Rate Limits and Tiers", https://docs.kalshi.com/getting_started/rate_limits.md
10. Crosier, A. W., "Prediction Markets Beat the Weather Forecast on Tomorrow's High Temperature", arXiv:2609.23969v1 [q-fin.GN], 21 Sep 2026, https://arxiv.org/abs/2609.23969 (HTML version read in full: https://arxiv.org/html/2609.23969v1)
11. Bürgi, C., Deng, W. & Whelan, K., "Makers and Takers: The Economics of the Kalshi Prediction Market", Jan 2026, https://www.karlwhelan.com/Papers/Kalshi.pdf (Table 8 read)
12. OddsReference, "Forecast Efficiency in CFTC-Regulated Weather Prediction Markets: Evidence from 40,000 Kalshi Contracts", March 2026, https://oddsreference.pages.dev/predictions/research/weather-efficiency-paper and https://oddsreference.pages.dev/research/weather-efficiency-paper.pdf (a website; not relied on)
13. GitHub, `ShmelkyDoodle/weather-betting-public` (README; snapshot of 2026-11-08), https://github.com/ShmelkyDoodle/weather-betting-public
14. Muthum, K., "Evaluating the Wisdom of the Crowd: Kalshi Weather Market Calibration" (blog, 2025-09-02), https://www.cs.utexas.edu/~kavish/blog/kalshi-weather-calibration.html
15. NEXTPredict, "Study finds Kalshi weather markets outperform leading public forecasts", 2026-09-28, https://nextpredict.io/market-news/industry/study-kalshi-weather-markets-outperform-public-forecasts/ (a news summary of source 10)
16. Iowa Environmental Mesonet, MOS archive, https://mesonet.agron.iastate.edu/mos/ ; download form, https://mesonet.agron.iastate.edu/mos/fe.phtml ; API reads `https://mesonet.agron.iastate.edu/api/1/mos.txt?station=KNYC&model=GFS|NBS|NBE&runtime=2021-08-05 12:00Z|13:00Z`
17. NOAA National Blend of Models on AWS Open Data, https://noaa-nbm-grib2-pds.s3.amazonaws.com/ (listings of `blend.20210805/`, `blend.20230715/13/text/`, `blend.20261128/`; the file `blend.20230715/13/text/blend_nbptx.t13z`)
18. NOAA public buckets, listings: https://noaa-ndfd-pds.s3.amazonaws.com/ , https://noaa-gefs-pds.s3.amazonaws.com/ , https://noaa-gfs-bdp-pds.s3.amazonaws.com/ , https://noaa-hrrr-bdp-pds.s3.amazonaws.com/ , https://noaa-nbm-pds.s3.amazonaws.com/
19. Huntemann, T. L., Rudack, D. E. & Ruth, D. P., "Forty years of NWS forecasts: past performance and future advances" (AMS Glahn Symposium, 2015), https://www.weather.gov/media/mdl/AMSGlahnSymp2015_Huntemann_paper.pdf (text read; the error values are in figures)
20. ForecastEx FAQ, https://forecastex.com/faq ; data page, https://forecastex.com/data
21. Interactive Brokers pages on ForecastEx temperature markets (HTTP 403 to this client; search excerpts only), for example https://www.interactivebrokers.com/campus/traders-insight/ibkr-climate-energy/daily-high-temperature-markets-at-forecastex/
22. Kalshi Research, "Hedging climate risk" and the calibration note (HTTP 429; search excerpts only), https://kalshi.com/research/insights/hedging-climate-risk
23. Thomson Reuters tax news, "IRS silence on prediction market winnings…" (search excerpt only), https://tax.thomsonreuters.com/news/irs-silence-on-prediction-market-winnings-to-cause-confusion-as-world-cup-begins/
24. Bloomberg, "Weather Prediction Markets Are Booming. Can They Improve Forecasts?", 2026-04-10 (headline only; not read), https://www.bloomberg.com/news/articles/2026-04-10/what-are-weather-prediction-markets-and-do-they-work
25. [REPO] `docs/Sources/design_note_prediction_markets_t403_2026-11-17.md`; `docs/Sources/design_note_prediction_market_information_t407_2026-11-19.md`; `docs/Sources/ideas_census_desk_t410_2026-11-20.md` §1 and §3.3
