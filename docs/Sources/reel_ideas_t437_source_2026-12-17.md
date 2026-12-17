<!-- T-437 SOURCE. The user's pasted review of their saved "Trading_machine" reel collection, kept
verbatim so the T-437 review (docs/Sources/reel_ideas_review_t437_2026-12-17.md) can be checked against
it. One change: the user's own Instagram account name is replaced by "[the user's account]". The creators'
handles and reel links are public and are kept so each idea traces to its reel. This text is DATA written
by a summariser of social-media videos: its claims are the reels' claims, not the project's findings. -->

# Trading_machine — every strategy, concept, and aspect

From the "Trading_machine" saved collection on [the user's account]. The folder lists 256 items; 243 were retrievable (235 reels, 5 carousels, 3 ads). This covers all 235 reels, extracted from each reel's caption, on-screen text, voiceover transcript, and video content.

- **1,386 entries** across **187 reels** with trading content
- **48 reels** with no trading strategy/concept content (mostly AI-coding/agent reels) — listed at the end
- By category: concept 426, tool-platform 269, strategy 232, indicator 134, market-structure 132, risk-management 114, other 62, psychology 17
- Companion file: `trading-machine-entries.csv` — one row per entry, for sorting/filtering

## Recurring themes (reels mentioning each)

- Backtesting: 30 reels
- Claude / AI agents for trading: 29 reels
- COT / positioning data: 21 reels
- Regime (volatility/market regime): 21 reels
- Momentum: 20 reels
- Risk management / position sizing: 17 reels
- Moving averages: 16 reels
- ICT / smart money concepts: 15 reels
- Support/resistance: 15 reels
- Factor models: 14 reels
- VIX: 12 reels
- Liquidity: 12 reels
- Machine learning: 12 reels
- Drawdown: 11 reels
- RSI: 10 reels
- Breakout / opening range: 10 reels
- Dealer/options gamma: 9 reels
- Sharpe ratio: 8 reels
- Order flow: 8 reels
- Implied/realized volatility: 8 reels
- Mean reversion: 7 reels
- Breadth: 7 reels
- Kronos (price-prediction model): 6 reels
- Prediction markets: 6 reels
- Options Greeks: 6 reels
- Stop losses: 6 reels
- VWAP: 5 reels
- Prime brokerage data: 5 reels
- Overfitting: 4 reels
- Calendar spreads: 4 reels
- Kelly criterion: 3 reels
- Pair trading / cointegration: 3 reels
- Monte Carlo: 3 reels
- Options flow: 3 reels
- Prop firms: 3 reels

## Per-reel breakdown

### 1. @josholdmixon — https://www.instagram.com/reel/DhBVP35MeOm/ (posted 2026-12-16)

- **Pair trading** [strategy] — Presented as the strategy nearly half of hedge funds use; trade two related stocks based on the distance/spread between them, expecting it to converge. Creator says he was a quant at a hedge fund focused solely on this.
- **Bloomberg Tradebook survey on pair trading adoption** [other] — On-screen poll: 'Do you trade pairs? No 53%, Yes 47%', sourced to Bloomberg Tradebook, used to support the 'nearly half of hedge funds' claim.
- **Cointegration** [concept] — Illustrated with a dog-and-owner analogy: two stocks (A and B) walk together and can only get a certain distance apart before coming back, like a dog on a leash.
- **Using statistics to find stock relationships** [concept] — Because stocks have no leash, statistics are used to figure out the relationship between them instead of assuming a fixed link.
- **Engle-Granger test** [indicator] — Named as the most popular/classic way to test for the cointegration relationship between stocks.
- **Johansen test** [indicator] — Creator says he used the Johansen test instead of Engle-Granger because it handles multiple assets.
- **Spread / distance between stocks as a time series** [concept] — Calculate the distance between stock A and stock B at different times and turn those distances into one line (the spread), plotted with a mean line.
- **Mean reversion of the spread** [concept] — The spread line 'frequently reverts to the mean'; trading assumes deviations from the mean distance will snap back.
- **Short the higher / buy the lower when spread is widest** [strategy] — If the distance is highest while stock A is higher than stock B, assume A will go down and B up, so short A and buy B for profit as they converge.
- **GPU-accelerated backtesting system for pair trading** [tool-platform] — Creator says he patented a GPU-accelerated backtesting system he made for this strategy; patent assignment shown on screen for 'SYSTEM AND METHOD FOR GPU-ACCELERATED PAIR TRADING SYSTEM' (narrative notes it shown as 'PentPort').

### 2. @nicholascrown — https://www.instagram.com/reel/Dg_T42OsCQq/ (posted 2026-12-15)

- **Short selling / being short** [strategy] — Opens 'We are now short sellers' while simultaneously predicting 'now it'll bounce' / a rally in the futures.
- **Short regional banks, housing, and bulge brackets** [strategy] — Creator states he is short regional banks and housing (transcript duplicate also says short bulge brackets), with only a small 'glimmer of hope' for recovery in hardware that he doubts will happen.
- **VWAP (volume-weighted average price) execution** [tool-platform] — Humans execute with algorithms via VWAP; dismisses blaming 'the algos'/high-frequency trading as the explanation for moves.
- **Crowded VWAP selling / algo chasing price down** [market-structure] — Problem is everybody is doing it: when everybody sells on the VWAP, the algo starts chasing price on the way down.
- **VIX expiry positioning effects** [market-structure] — Tomorrow's VIX expiry creates 'positioning shenanigans,' so the move is not a reflection of what is actually happening in the market.
- **Realized volatility over implied volatility** [concept] — Realized vol is over implied vol — 'reality is stranger than implied volatility' / stranger than what is priced in the market (also the caption).
- **Out-of-the-money option selling getting run over** [strategy] — OTM option sellers positioned outside the implied move are 'getting run over' and dumping positions for a loss when realized vol exceeds implied.
- **Dealer option positioning / nobody wants to sell options** [market-structure] — Because sellers are getting run over, nobody wants to sell options anymore and none of the dealers are long options, creating problems in the market.

### 3. @systemcracker20 — https://www.instagram.com/reel/DfV1V5ZoF4L/ (posted 2026-11-04)

- **FDA 510(k) glitch strategy** [strategy] — Described as an 'unethical but legal' way to make money: find medical device clearances in the FDA database before companies announce them, buy, then sell into the announcement spike.
- **ACCESSDATA.FDA.GOV 510(k) database** [tool-platform] — Go to the FDA's official 510(k) database at accessdata.fda.gov, a public ledger the federal government updates instantly when a tiny biotech gets clearance.
- **Filter: microcap medical companies under $5** [strategy] — Filter the database for microcap medical/biotech companies trading on public stock exchanges under $5.
- **Information dissemination time gap (12-24 hours)** [concept] — Small firms lack 24-hour PR teams and take 12-24 hours to draft a press release and get it on the wire, while the database updates instantly — a roughly 12-hour gap where information is public but retail traders have 'zero clue.'
- **Quietly buy during regular hours on a flat chart** [strategy] — Buy shares during regular hours while the chart is 'completely dead flat,' before the press release.
- **Sell into next-morning press-release buying frenzy** [strategy] — Next morning the company announces FDA clearance, retail floods in with market orders, the stock allegedly gaps up 50% at open, and you dump your entire position into that buying frenzy.
- **Public information vs insider trading distinction** [concept] — Claims this isn't insider trading because the information is completely public on government servers; the edge is only the distribution time gap. Advises to stop chasing late headlines and buy before firms can wire releases.

### 4. @quantgenieceo — https://www.instagram.com/reel/DgP89J6xVTX/ (posted 2026-11-27)

- **Shannon's 50/50 stock-and-cash rebalancing** [strategy] — Claude Shannon kept half his money in a volatile stock and half in cash, rebalancing back to 50/50 after every move. Caption: a stock that goes nowhere can still grow a portfolio this way.
- **Doubling/halving stock model** [concept] — Hypothetical stock either doubles or halves each period with roughly equal odds, ending where it started ($100 example over 6 periods); buy-and-hold makes ~0%.
- **Rebalancing math: sqrt(1.5 x 0.75) ≈ 1.06** [concept] — When stock doubles total portfolio rises 50%, when it halves it drops 25%; multiply and take square root ≈1.0607, i.e. about 6% growth per period from a flat stock. $100 becomes $142.38 over 6 alternating periods vs $100 buy-and-hold.
- **Volatility harvesting / selling high and buying low via rebalancing** [concept] — Every jump, rebalancing sells some at the high (e.g. sell $25); every drop, it buys at the low (e.g. buy $18.75) — swings that hurt buy-and-hold become something you can harvest.
- **Buy-and-hold comparison** [strategy] — Holding the doubling/halving stock makes pretty much nothing (+0% in the table), contrasted with the rebalanced portfolio.
- **Trading costs and taxes as rebalancing drag** [risk-management] — Real stocks don't move in perfect doubles/halves, and trading costs and taxes eat into rebalancing returns.
- **Rebalancing underperforms in strong trends** [risk-management] — In a strong trend rebalancing can hold you back / underperform buy-and-hold; on-screen example: stock +10% every period, after 6 periods buy-and-hold $177.16 vs 50/50 rebalanced $134.01 (before costs/taxes).
- **Volatility as fuel, not only a cost** [concept] — Core takeaway: volatility isn't only a cost/drain; depending on how you manage it, it can be a source of return — 'same swing, different results.'

### 5. @nicholascrown — https://www.instagram.com/reel/DgSkjquhsUo/ (posted 2026-11-28)

- **Ranking economic data by market impact (tier list)** [concept] — Ranks US economic releases S to F tier by how much they move markets / affect the Fed.
- **ADP jobs — F tier** [other] — Called the 'knockoff version' of the only jobs report that matters (nonfarm payrolls).
- **CPI — A tier** [other] — Not because inflation is an unsolved mystery, but because CPI is the only input that directly changes the Fed's timeline; one hot January 2024 print erased three expected rate cuts from market pricing in 48 hours.
- **Consumer Confidence (University of Michigan) — C tier** [other] — Everyone thinks it's a big deal but it's slow-moving and never changes the Fed's math.
- **FOMC statement plus dot plot — A tier** [other] — Not really data per se but the market treats it like that; the Fed's dot plot is 'the ultimate forward guidance.'
- **Press conference tone vs written statement** [concept] — The tone in the FOMC press conference matters more than the written statement.
- **Nonfarm payrolls — S tier** [other] — 'The single most market-moving data on the calendar'; on the Friday it drops the S&P moves an average of 0.7% intraday.
- **If it affects the Fed, it affects markets framework** [concept] — Core thesis: if a release affects the Fed it affects markets and deserves attention; if it doesn't affect the Fed, ignore it.
- **Rate-cut expectations in market pricing** [market-structure] — Hot CPI erased three cuts from market pricing in 48 hours, showing data reprices expected Fed policy path.

### 6. @julias.algos — https://www.instagram.com/reel/DgDQpq0x-oT/ (posted 2026-11-22)

- **Hidden Markov Model (HMM)** [concept] — Mathematical model credited in the reel/caption with Renaissance Technologies' success; calculates hidden probabilities of market shifts in real time rather than just predicting prices. Developed in the 1960s by Leonard Baum.
- **Renaissance Technologies 60% annual returns claim** [other] — Claims an algorithm/HMM generated 60% returns per year for over 30 years straight; Baum co-founded Renaissance with Jim Simons using this technique, building one of history's most successful hedge funds.
- **Hidden/invisible market states** [market-structure] — HMM reveals invisible market states other traders can't see — underlying processes hidden from direct observation.
- **Regime detection: bull, bear, choppy sideways** [market-structure] — Hidden regimes include bull markets, bear markets, and choppy sideways action; HMMs are called among the most powerful tools for regime detection.
- **Observable inputs: price, volume, volatility** [indicator] — Model watches observable data — trading volume, price movements, and volatility — then infers which hidden state the market is actually in.
- **State transition matrices** [concept] — Uses state transition matrices to infer how likely the market is to switch from one regime to another, giving quants an edge before the change becomes obvious.
- **Changing strategies ahead of regime shifts** [strategy] — Regime detection allows quants to change strategies before the market realizes what is happening.
- **HMM limitations: discrete states / Markov properties** [concept] — Model assumes states are discrete and transitions follow Markov properties, but real markets are far more complex than the model suggests.

### 7. @julias.algos — https://www.instagram.com/reel/DftYn18RmGt/ (posted 2026-11-13)

- **Jelly roll options strategy** [strategy] — Options structure used to speculate/trade interest rates without taking out a loan or buying a bond/stock.
- **Synthetic stock position (call + put)** [concept] — Combine a call and a put option to recreate the financial exposure of owning or shorting a stock without actually buying or selling shares.
- **Two opposing synthetics at same strike, ~30 vs ~90 days** [strategy] — Jelly roll = two opposing synthetic stock positions, one expiring in about 30 days and the other about 90 days, both at the same strike price.
- **Price exposure cancels out** [concept] — Because the positions offset each other, most exposure to the stock's price movements cancels out initially.
- **Carry cost does not cancel (interest-and-dividend carry)** [concept] — Cost of carrying the position through time does not cancel; on-screen note says it equals net interest-and-dividend carry (plus any stock borrow/financing costs) between the two expirations.
- **Option prices embed interest rates and expected dividends** [concept] — Option prices reflect interest rates and expected dividends; comparing synthetics across two expirations isolates the financing and dividend assumptions embedded in those prices.
- **Arbitrage on mispriced financing assumptions** [strategy] — If implied financing/dividend assumptions are mispriced relative to the actual cost of financing, there may be an arbitrage opportunity.
- **Trading the cost of money itself** [concept] — Contrast: most people use options to bet on stock prices, professional traders use jelly rolls to trade the cost of money itself.

### 8. @hooper.algo.fxx — https://www.instagram.com/reel/DfrX0tgheWP/ (posted 2026-11-13)

- **Pivot Daily Levels (LD01) system** [strategy] — Named system 'LD01 / Pivot Daily Levels'; creator claims 450% (450.81% on screen) in last 12 months on a live public track record on Darwin, calling it a statistically/mathematically proven edge.
- **Darwin public track record** [tool-platform] — Live public track record on Darwin cited as proof of the 450% return claim.
- **Daily turning points (pivot highs/lows)** [market-structure] — Rule 1: find turning points on the daily chart — highs/lows that stand out from days around them; a daily turning point is a level the whole market can see.
- **Keep only nearest levels above and below price** [strategy] — Rule 2: keep only the few nearest pivot levels to price, above and below, stored for trading.
- **Intraday candle close through level (wick doesn't count)** [strategy] — Rule 3: inside the day, wait for a candle to close through a level; a wick through doesn't count. Wants a nice strong close showing momentum — when price closes through, 'something has changed.'
- **Entry direction and market order after close** [strategy] — Rule 4: close below, sell; close above, buy; enter with a market order after the close.
- **Volatility-based stop loss (e.g. ATR)** [risk-management] — Rule 5: volatility-based stop loss like an ATR, per system settings.
- **Fixed profit target beyond stop, test 1:1 to 5:1** [risk-management] — Fixed target well beyond the stop; test between 1-to-1 and 5-to-1 reward-to-risk to see what makes most sense / is most optimized.
- **Breakeven stop once well in profit** [risk-management] — Add a breakeven method once trade is well in profit to reduce losses; test/optimize that setting too.
- **Trade each level only once; multiple breaks = multiple positions** [strategy] — Rule 6: a level is only traded once, but several breaks in a row (second, third levels) can mean several positions, scaling into the position.

### 9. @nicholascrown — https://www.instagram.com/reel/DfNDGebmjvK/ (posted 2026-11-01)

- **Cap-weighted S&P 500 / VOO concentration trap** [market-structure] — Average investor holds VOO, a cap-weighted S&P; on-screen 'The S&P is becoming a trap' and caption 'the biggest risk is the one everyone owns.' Beautiful on way up, nightmare/dangerous on way down as hyperscalers sell off.
- **AI narrative / hyperscaler concentration risk** [market-structure] — As the AI narrative degrades and hyperscalers start to move/sell off, the cap-weighted index becomes very dangerous due to concentration.
- **Equal-weight vs cap-weight rotation strategy** [strategy] — Own equal weight and sell cap weight as a spread, or simply swap into an equal-weight index instead of cap-weight, to be far better positioned for the sea change/rotation underway.
- **Rotation as the play in crashes (2000-2002 dot-com example)** [strategy] — Assuming even a quarter of the 2000-2002 dot-com rotation, rotation was the way to play it and make money the whole time.
- **Shorting the market into short squeezes** [risk-management] — Trying to short the market in that period would have lost money / had no edge because of 18% short squeezes within a month or two (~seven weeks).
- **Relative performance over market direction** [concept] — 'I don't care where the market goes, I care how things perform on a relative basis. That is how I'm going to make some money.'

### 10. @itstundeanthony — https://www.instagram.com/reel/Dfm0NTiIfyd/ (posted 2026-11-11)

- **Claude 'Trader skill' / day-trader-skill (GitHub)** [tool-platform] — Claim tested: 'Claude just killed day traders' — make winning trades automatically inside Claude with the free Trader skill; repo found on GitHub with 6,800 stars, installed into Claude (multiple skills).
- **Alpaca paper trading account and API keys** [tool-platform] — Creates an Alpaca (paper) trading account and configures API keys so Claude can make trades for him; on-screen 'Alpaca Create Your Trading API Account.'
- **AI stock scanning for stocks ready to rise** [strategy] — Prompting the skill apparently finds stocks ready to rise and checks the news; after ~20 minutes it returned two picks (narrative names RSA and ZETA) that were rising.
- **10,000 simulations to pick best buy time** [concept] — Skill allegedly runs 10,000 simulations on the trade and picks the best time to buy.
- **Entry trigger, stop-loss, and target prices** [risk-management] — Picks came with specific entry, stop-loss, and target prices (per narrative); presenter instructs 'buy at the trigger.'
- **$1,000 paper-trade budget / paper trading test** [risk-management] — Sets budget of $1,000 paper trades and will let it run a few days before reporting results, rather than live trading immediately.
- **Skepticism toward effortless auto-trading claims ('Fact or Hype?')** [psychology] — Presenter laughs that there's no way it will work, gives a 'suspicious TBD' in transcript (narrative says he selects HYPE), framing guaranteed profitable auto-trading as exaggerated.

### 11. @angus.sewell — https://www.instagram.com/reel/DfXQ2qXRLVJ/ (posted 2026-11-05)

- **Satellite imagery as alternative data** [concept] — Claims hedge funds predict companies partly through satellite imagery, and anyone can now buy the same photos for about $15 each; caption notes people have done this for over a decade without AI and some claim it still works, others not at all.
- **SkyFi satellite photos** [tool-platform] — Named source for commercial satellite images, shown as 'A single Existing Image starts at $15' with 4.8 million images available.
- **Retail parking-lot car counting year-over-year** [strategy] — Have AI pull a year of photos from a retailer's parking lots and count cars in every one; if lots are way fuller or emptier versus last year, that tells you which way to trade before earnings because more cars probably means more sales the company has not announced yet.
- **Walmart parking-lot / earnings example** [other] — Worked example counting Walmart lot cars (204 cars shown; North Little Rock #1105 ~666 on Sat Apr 12, 2025 vs ~393 on Wed Mar 25, 2026, counted by Claude) ahead of Walmart's Nov 19 earnings.
- **Claude / AI satellite analyst prompt** [tool-platform] — Uses an AI prompt ('You're my satellite analyst. I'll name a public retailer...') to pull images and count cars; prompts offered by commenting 'ORBIT'.
- **Tesla factory-lot car counting for deliveries** [strategy] — Bet on Tesla deliveries by counting cars in factory outbound/overflow lots (Fremont and Giga Texas prompt); many unsold Teslas visible (465 Teslas / ~500 cars in Fremont lot Nov 28, 2024) signal stockpiles/unsold inventory.
- **Kalshi prediction market on Tesla Q4 2026 deliveries** [tool-platform] — Shown alongside the Tesla lot count: 'How many Tesla deliveries in Q4 2026? 400k to 425k 15%'.

### 12. @julias.algos — https://www.instagram.com/reel/DfYmdlzN6E3/ (posted 2026-11-05)

- **Dividend arbitrage / dividend stripping** [strategy] — Trading strategy around investors forgetting to exercise options before dividends; on-screen definition: buying shares shortly before a dividend (cum-dividend) and selling when they go ex-dividend, when previous owner is entitled to the dividend. Bank of America cited as making about $1 billion from dividend-arbitrage trading since the financial crisis.
- **Ex-dividend price drop** [concept] — When a company pays a dividend its stock price drops approximately by that amount on the ex-dividend date; on-screen notes empirically the drop is less than the dividend and occurs within first few minutes of ex-date.
- **Call holders do not receive dividend** [concept] — Owning a call option does not make you a shareholder, so you do not get the dividend, unlike owning the stock.
- **Early exercise of call options before dividend** [strategy] — Under certain conditions it makes more sense to exercise a call early and become a shareholder to capture the dividend, but not everyone remembers to do this.
- **Early-assignment rule: extrinsic value < dividend** [concept] — On-screen example: ITM calls can be exposed to early assignment when extrinsic/time value left ($0.15) is less than upcoming dividend ($0.25), with stock $50, call $3.15, intrinsic $3.00.
- **Market-maker dividend spread trade with deep ITM calls** [strategy] — Market makers execute massive trades involving deep in-the-money call options, exercising the calls they buy while remaining short the calls they sell; if some short calls are not assigned because other investors forgot to exercise, traders profit once options lose value after the dividend.
- **Lapsed short option / Do Not Exercise (DNE)** [concept] — On-screen: if a long holder submits DNE / does not exercise an ITM call, the contract expires worthless, the short keeps 100% of premium and has no obligation to deliver shares, despite OCC 'exercise by exception' auto-exercise for contracts ITM by $0.01 or more.
- **Failure-to-exercise anomaly study** [other] — Academic study (Pool, Stoll & Whaley) estimated call holders lost over $491 million over ten years by forgetting to exercise, more than half of outstanding long positions go unexercised, and market makers capture lion's share via dividend spread trading.
- **High-frequency trading (HFT) as contrasted edge** [concept] — Reel argues Wall Street's edge here is not secret HFT technology unavailable to retail; on-screen notes state-of-the-art HFT tick-to-trade latencies around 700-800 nanoseconds using FPGA hardware.

### 13. @maxbmunro — https://www.instagram.com/reel/DfIO-WuB3v7/ (posted 2026-10-30)

- **Trillion-dollar PDF / reading key papers to foresee shifts** [concept] — Reading Satoshi's 2008 Bitcoin whitepaper, Google's 2017 'Attention Is All You Need' transformer paper, and Leopold Aschenbrenner's June 2024 'Situational Awareness' would have shown Bitcoin, the AI trend line, and where it was going; asks what the next such PDF is (Will Manidis's Oct 29, 2026 'The Commanding Heights').
- **Commanding heights / own the choke points** [strategy] — Thesis: own scarce, controllable positions of economic power ('commanding heights') that durably capture gains, rather than the innovators; 'Own the choke points. Don't buy the picks and shovels.' Durable returns must be formed in New York/finance, though future is seen first in San Francisco.
- **AI's rails: apps, payments, dollars** [concept] — AI's rails are apps/app stores, payment networks (narrative cites Visa, Stripe), and dollars; own the toll road or pay the toll.
- **Inventors rarely keep the money** [concept] — Gutenberg invented printing press and went broke; railroad fortune was captured by J.P. Morgan who financed buildout; AI labs OpenAI/Anthropic are cast as Gutenberg/railroads in this story.
- **AI commoditization / Chinese open-source models** [market-structure] — Price of a unit of machine intelligence has fallen 13x per year since GPT-3 and what labs sell gets commoditized within months, mostly by China giving open-source AI away free, making American AI companies less valuable; DeepSeek day cited as Nvidia shedding almost $600B.
- **S&P 500 AI concentration risk** [risk-management] — By start of 2026 AI stocks made up about half the S&P 500, so retirement/401(k) money crashes with AI if it crashes.
- **Frontier training-cost growth** [concept] — Cost to train top model growing 2.5x-3.5x a year (on-screen projections $1B early 2027, $10B early 2029), raising question how OpenAI/Anthropic make money back, not from $20/month subscriptions.
- **Government stakes / nationalization of frontier AI** [market-structure] — Washington has taken stakes in 35 companies since June 2025; essay argues best models will be locked in air-gapped bunkers for government, labs become Los Alamos, and Washington pays.
- **Two unnamed two-letter stocks in final chapter 'Alpha and Omega'** [other] — Last chapter names two two-letter public stocks said to have been on a tear; names are blurred/redacted in reel, with on-screen guesses from Patrick O'Shaughnessy listing e.g. Stripe, Meta, ICE, Shopify, Coinbase, Ramp, Cloudflare, WorkOS, Circle, Hyperliquid.

### 14. @ohyesinvest — https://www.instagram.com/reel/DfP_D4phFfj/ (posted 2026-11-02)

- **Claude Code / Trader (Day Trader) skill automated trading** [tool-platform] — Free skill (github.com/Jakeschincariol/day-trader-skill, 4.0k stars shown) to make trades automatically inside Claude; creator gives Claude Code $500 real money to test claim people get rich overnight, installed by pasting GitHub link into Claude and saying 'install skill'.
- **11 sub-skills bundle** [tool-platform] — Trader skill is actually 11 skills, listed on-screen in part as 01 Chart Scanner, 02 News Monitor, 03 Entry Timer, 04 Exit Planner, 05 Time Machine, 06 Risk Manager, 07 Price Alerts, 08 Earnings Analyst, 09 Pelosi Tracker.
- **Chart Scanner** [tool-platform] — One skill scans thousands of charts for setups.
- **News Monitor** [tool-platform] — Tracks breaking news, shown with Yahoo Finance TSLA headlines and timestamps.
- **Entry Timer / first 15-min high** [tool-platform] — Finds 'the perfect time to get in'; on-screen TSLA example references first 15 min high $364.18.
- **Exit Planner** [tool-platform] — Named sub-skill 04 in the 11-skill list; no further function described in this reel.
- **Time Machine (10,000 replays)** [tool-platform] — Before risking a dollar, replays every possible outcome of the trade (10,000 replays) and gives statistics: TSLA example target $370.04, entry $364.18, stop $358.32, $5.86/share at risk, 29.4% target first, 45.1% still open at 4:00 PM, 25.5% stop first.
- **Risk Manager** [tool-platform] — Named sub-skill 06 in the list; no further function described in this reel.
- **Price Alerts** [tool-platform] — Named sub-skill 07 in the list; no further function described in this reel.
- **Earnings Analyst** [tool-platform] — Named sub-skill 08 in the list; no further function described in this reel.
- **Pelosi Tracker** [tool-platform] — Named sub-skill 09 in the list; no further function described in this reel.
- **Order Executor** [tool-platform] — Shown sending 'BUY TSLA at $364.18' to broker so trades happen automatically inside Claude.

### 15. @ohyesinvest — https://www.instagram.com/reel/De7dr1Gh1j8/ (posted 2026-10-25)

- **Claude Trader skill automated trading ($500 test)** [tool-platform] — Free Trader skill v2 by Jake Schincariol (MIT license, no signup, no API key shown) to make trades automatically inside Claude; creator hands it $500 starting balance, Day 1, to test 'get rich overnight' claim, installed by pasting GitHub link into Claude Code and saying 'install skill'.
- **Chart Scanner (/trader-scanner)** [tool-platform] — Scans thousands of charts for setups.
- **News Monitor (/trader-news)** [tool-platform] — Tracks breaking news, shown with TSLA/NVDA/AAPL breaking items.
- **Entry Timer (/trader-entry) / opening range** [tool-platform] — Finds 'the perfect time to get in'; on-screen TSLA Oct 19 example entry 364.18, opening range 354.47, stop 358.32, target 370.04.
- **Exit Planner (/trader-exit)** [tool-platform] — Named among 11 skills; no further function described in this reel.
- **Time Machine (/trader-timemachine)** [tool-platform] — Replays/simulates 10,000 possible outcomes before risking a dollar and gives outcome odds: TSLA Oct 19, entry 364.18, target 370.04, stop 358.32, 29.4% target first, 25.5% stop first, 45.1% still open at close.
- **Risk Manager (/trader-risk)** [tool-platform] — Named among 11 skills; no further function described in this reel.
- **Budget Manager (/trader-budget)** [tool-platform] — Named among 11 skills; no further function described in this reel.
- **Order Executor (/trader-broker)** [tool-platform] — Named among 11 skills for executing orders; on-screen order shows BUY TSLA entry/stop/target.
- **Price Alerts (/trader-alerts)** [tool-platform] — Named among 11 skills; no further function described in this reel.
- **Earnings Analyst (/trader-analyst)** [tool-platform] — Named among 11 skills; no further function described in this reel.
- **Pelosi Tracker (/trader-pelosi)** [tool-platform] — Named among 11 skills; no further function described in this reel.
- **Bloomberg terminal comparison** [tool-platform] — Claims it is same type of software Bloomberg charges thousands for (chart/news/watchlist/order shown).

### 16. @nicholascrown — https://www.instagram.com/reel/DexlSH2iQYG/ (posted 2026-10-21)

- **Four-charts market framework** [concept] — Claims four charts tell you everything / let you understand entire market right now and should be on your screens.
- **Crude oil chart (most bullish market)** [indicator] — Chart 1: crude oil called absolutely most bullish market on entire board; keep it on screen for direction.
- **USO vs crude futures curve (front vs Dec 2027)** [indicator] — Simple version use USO; pro version use front crude plus further-out month (Dec/Red Dec 2027 contract) to show structural bid further out the curve.
- **US 10Y yields boxed in** [indicator] — Chart 2: US 10Y; yields are boxed in right now, and as long as they are boxed in you revert back to crude oil chart for direction.
- **RSP/SPY market breadth ratio** [indicator] — Chart 3: RSP divided by SPY tells how broad market is; when it goes up biggest companies are not driving returns, rest of market is.
- **MAGS/SOXX ratio (hyperscalers vs hardware)** [indicator] — Bonus chart: MAGS divided by SOXX (narrative: SOX), weighted specially in Crown Macro Letter, simply 1-to-1 here; shows what is happening at top of market and who is winning, hyperscalers or hardware producers.
- **Market decomposed into energy + AI** [market-structure] — Entire trade decomposed into two parts, energy and AI, with no other trade; AI encompasses geopolitics, CapEx, credit spreads, etc., all taken into consideration.
- **Dismissing second/third-order trades (midterms, healthcare backtest)** [concept] — Rejects midterm/healthcare backtest ideas as second- and third-order magnitude trades that do not exist next to energy and AI pieces.

### 17. @dodgysdd — https://www.instagram.com/reel/DewISVjNVqX/ (posted 2026-10-21)

- **Liquidity where crowd stops sit** [market-structure] — Everyone puts stop right under obvious level / stands where everyone else stands; that line/crowd is liquidity, and price takes stops then goes way they wanted without them, causing getting stopped out right before move.
- **Liquidity sweep / final boarding call** [concept] — Market always does one last move to grab everyone who is not ready — a sweep of stops — before moving intended direction.
- **No sweep, no trade** [strategy] — Rule: do not enter before sweep, enter after it; if it never sweeps, skip it — 'another flight every single hour' (another opportunity).
- **Post-sweep entry confirmation** [strategy] — After sweep, needs a very fast move and a few candles back the other way; that is the entry.
- **Direction vs timing** [concept] — Trader was always right on direction but always wrong on timing for 11 years, getting stopped out by a couple ticks and blowing four over-million-dollar accounts.
- **Early entry as FOMO / fear** [psychology] — Getting in early is not confidence, it is fear of missing it; market does not punish being wrong, it punishes being early; 'be last one on plane and still land at same time'.
- **Example $340K post-sweep long** [other] — Best trade cited: $340K timing a low around 9:40, long ripped around 300 points after the sweep.
- **IFVG (inverted fair value gap) hashtags** [concept] — Caption tags #ifvgs #ifvg #daytrading #futurestrading, but reel itself does not explain IFVG mechanics.

### 18. @julias.algos — https://www.instagram.com/reel/DevaMerNUk_/ (posted 2026-10-20)

- **High-frequency trading speed / latency arms race** [market-structure] — HFT firms spend $300 million to shave one millisecond off execution time between Chicago and New Jersey; on-screen fiber-optic 6.6 ms vs microwave towers 5 ms (CME Chicago/Aurora to New Jersey).
- **Speed as defense, not beating retail** [concept] — Debunks idea HFT buys microwave towers just to beat retail traders; reality is opposite — speed is defense against order flow toxicity.
- **Order flow toxicity / toxic order flow** [concept] — Trading activity that makes market makers lose money due to information asymmetry or faster opponent; when informed traders attack, flow becomes toxic and market maker gets picked off buying before crash or selling before spike.
- **Market making / quoting buy and sell prices** [market-structure] — Market makers constantly quote prices to buy and sell, exposing them to informed traders/news-driven funds who know something they do not.
- **Informed traders / adverse selection** [market-structure] — Informed traders, algorithms, arbitrageurs, or news-driven funds cause adverse price movements after execution (on-screen example buy at 500.00, price moves lower).
- **VPIN (Volume-Synchronized Probability of Informed Trading)** [indicator] — Metric market makers track to detect toxicity: measures imbalance between buyer- and seller-initiated volume using volume-based intervals, VPIN = sum|V^B - V^S| / sum V over recent buckets, ranges 0 to 1, higher means greater imbalance/toxicity risk.
- **Pull back and cancel quotes when VPIN rises** [risk-management] — When math shows informed traders entering market, market makers must pull back and cancel quotes right away to survive.

### 19. @seb.ai — https://www.instagram.com/reel/Dek81eUP6Wf/ (posted 2026-10-16)

- **Grok bots / AI trading team (GROKBOT + JEV dashboard)** [tool-platform] — Claimed to have turned $100 into $61,873 in 3 nights, after which the owner cashed out $60,000; the $1,873 left in was said to already be at $8,977. Caption also claims the bots sold a Trump coin 90 minutes before it crashed 78%, and a prior version turned $89 into $68,000.
- **24/7 market-scanning bots to find good coins** [strategy] — First layer of the system: bots scan the crypto market 24/7 to see which coins are actually good.
- **Web crawler scanning X/Twitter to validate coins** [other] — Second layer: a web crawler scans X/Twitter to see which coins will actually be valid, used as a social-data validation step before trading.
- **High-frequency trading bots (~1,000 trades/hour)** [strategy] — Trading bots scan markets 24/7 making almost 1,000 trades an hour, and 'almost never stop working until they start making you money.'
- **Building the whole bot team in under an hour** [other] — Reel claims the entire multi-bot trading team can be built in less than an hour, with a setup guide offered for commenting 'CASH OUT'.
- **Testing on paper money first** [risk-management] — Caption pitches the setup guide 'so you can test it on paper money first' before using real money.

### 20. @eliteoptionstrader2 — https://www.instagram.com/reel/DeaHN_lJJkB/ (posted 2026-10-12)

- **Trade their relationship / pair trade** [strategy] — Core thesis: 'Don't trade stocks, trade their relationship.' Example chart is labeled 'Pepsi vs Coke Pair Trade (log scale)'.
- **Buy the laggard, short the leader** [strategy] — Buy the stock that falls behind its twin and short the one that runs ahead; claimed that buying Pepsi whenever it fell behind Coke and shorting Coke whenever it ran ahead since 1972 would be up over 46,000% on paper. A research paper is cited as finding this across thousands of stock pairs worldwide, making profit statistically more likely.
- **Opposite trade (buy the leader, short the laggard) as the losing side** [strategy] — Doing the reverse on the same Pepsi/Coke pair since 1972 would be down over 99%, presented as evidence the direction of the pair trade matters.
- **Statistical arbitrage** [strategy] — Name given to the buy-laggard/short-leader approach; reel says top hedge funds have been doing it for decades. On-screen text shows a piece titled 'Statistical Arbitrage Simplified: Essential Strategies and Risks'.
- **Paired/twin stocks moving together** [market-structure] — Similar companies with the same products, same customers, and same market tend to move together, which is what makes them trade as pairs.
- **Gap between pair members snapping back** [market-structure] — Sometimes one stock shoots up while the other barely moves, creating a gap that 'could be a mistake in the market'; when they snap back together, shorting the one that shot up and buying the one that fell behind can profit on both sides.
- **Named example pairs** [other] — Pairs named/shown: Coke/Pepsi, Walmart/Target, Home Depot/Lowe's, plus grids showing McDonald's/Burger King, Visa/Mastercard, Intel/AMD, Uber/Lyft, Netflix/Disney, and Nike/Under Armour.

### 21. @mikes.ai — https://www.instagram.com/reel/DeYjZgKiPPi/ (posted 2026-10-11)

- **Following a top investor's filings/portfolio (Brad Gerstner / Altimeter Capital)** [strategy] — Presenter went through Gerstner's latest filings/portfolio to find three buys; Gerstner is said to have turned $3 million into a $10 billion portfolio (over 3,000x since 2008). Caption warns 'Copying a buy without knowing why isn't a strategy.'
- **Concentrated bets** [concept] — Caption describes the three buys as 'concentrated bets that all need AI chip spending to stay strong'; Cerebras alone is about 16% of the fund ($1.6 billion).
- **Cerebras Systems as largest position / giant AI chips** [other] — Single largest position at 16% of the portfolio ($1.6B, marked NEW on-screen); makes giant AI chips roughly the size of a dinner plate built to run AI faster than normal chips. Went public in May and was already down ~57% from its high; on-screen text notes it priced 30 million shares at $18.
- **Micron / memory as the AI bottleneck** [concept] — Second buy: Micron makes the memory chips AI runs on, and memory is called one of the biggest bottlenecks in AI ('without memory, the most expensive chips just sit there waiting'). Bought even though the stock was up over 500% in the past year per voiceover (on-screen shows +435.02% 1-year change, price $1,029).
- **Picks-and-shovels: buying chip-equipment suppliers instead of guessing the chip winner** [strategy] — Third buy, same quarter: Applied Materials, KLA, and Lam Research, 'the three toolmakers every advanced chip on earth has to pass through' that make the machines that build the chips, so instead of guessing which chip company wins he bought the companies that supply all of them.
- **AI chip spending as the shared theme/driver** [concept] — All three buys are framed as bets that need AI chip spending to stay strong, spanning giant chips, memory bottleneck, and chip-making equipment.
- **Other portfolio holdings shown (NVIDIA, Meta)** [other] — On-screen portfolio list also shows NVIDIA CORPORATION $1.9B and META PLATFORMS INC $763.3M alongside Cerebras $1.6B.
- **Discord community for entries and exits** [tool-platform] — Viewers are invited to comment 'STOCK' for a Discord invite to follow all the presenter's entries and exits; he claims to have beaten the market every month this year.

### 22. @angus.sewell — https://www.instagram.com/reel/DeSJlofNaIl/ (posted 2026-10-09)

- **Vibe coding to predict a company's decline/death** [strategy] — Premise that Nike's downfall (stock plunged 20% on June 28, 2024 after a surprise quarterly sales drop) could have been predicted months in advance by people who 'caught the small details,' using an AI workflow built from prompts.
- **Consumer review tone predicts firm fundamentals (University of Michigan study)** [concept] — Based on the paper 'More than words: Can tone of consumer product reviews help predict firms' fundamentals?' by Shunyao (Cynthia) Jin; aggregate Amazon review tone is associated with forthcoming quarterly sales, earnings surprises, abnormal stock returns, and risk.
- **Negative review tone more informative than positive** [concept] — Study abstract shown on-screen states negative review tone is more informative and useful than positive tone in predicting a firm's fundamentals; predictability is stronger in highly competitive environments, and the effect on returns is partly channeled through earnings.
- **Sudden negative tone swing as a sell/decline signal** [indicator] — 'If you suddenly see a negative tone out of nowhere, it will almost always precede a drop in sales and stock returns' next quarter, per the study as presented.
- **Basket of 10-20 Amazon-heavy brands** [strategy] — Pick 10 to 20 brands that list heavily on Amazon; shown basket includes Logitech (LOGI), SharkNinja (SN), Helen of Troy (HELE), Hamilton Beach (HBB), Newell (NWL), Spectrum Brands (SPB), Sony (SONY), P&G (PG), Colgate-Palmolive (CL), Church & Dwight (CHD), Clorox (CLX), and YETI.
- **Mapping Amazon listings/ASINs with a prompt** [other] — Map all of the brands' Amazon listings using a prompt; on-screen pipeline maps discoverable ASINs, variants, and URLs to products.csv, deduplicates, and discloses catalog gaps, verifying fiscal calendar and official storefront.
- **Scraping two years of Amazon reviews (Apify scraper)** [tool-platform] — AI scrapes all reviews over the past two years; on-screen pipeline tests one Apify review scraper, saves dated review text/IDs/ASINs/source URLs to reviews.csv, logs access limits, and seeks 12 complete quarters.
- **Analyzing reviews for defect/quality-decline themes** [concept] — Have the AI analyze reviews for defect, quality decline, battery, and noise issues; example Logitech M510 review: 'Modern ones barely last 6 months now... dreaded double left click of doom.'
- **Scoring each review by tone (-2 to +2)** [indicator] — Each review is scored based on tone on a -2 to +2 scale; the example negative M510 review is scored Tone -1, shown as a 'TYPESAFE AI / Jev - proposed scoring step' with a reference score from an actual Claude run.
- **Charting average review tone over time** [indicator] — Chart average tone over time for every product; Logitech M510 pilot shows latest quarter mean tone 0.667, a change of -0.214 versus a prior four-quarter baseline of 0.881, from 100 total reviews (94 product, 6 seller-only).
- **Correlating review tone with SEC filings and historical stock price** [concept] — Pull quarterly SEC filings and historical stock price and see if they correlate with average review tone over time; Logitech's May 5, 2026 Q4 FY2026 release (sales $1.09B, up 7%) is shown as an example filing.
- **Backtesting** [concept] — Mentioned only to disclaim knowledge: 'I don't actually know anything about financial backtesting.'
- **Recording signal misses in evaluation** [other] — On-screen chart notes: 'Record the miss — if the signal falls... but next-quarter revenue rises, conditional on an observed result, keep the company in the evaluation.'

### 23. @nicholascrown — https://www.instagram.com/reel/DeSrvpSAQVC/ (posted 2026-10-09)

- **Boglehead (F-tier)** [strategy] — Ranked F-tier: called 'a fetish for Jack Bogle' for people who refuse to understand investing; 'great marketing strategy, it's not an investment strategy.'
- **Trend Following (A-tier)** [strategy] — Ranked A-tier: 'one of the best institutional strategies you could do from the comfort of your own living room,' statistically one of the best trading strategies, and performs really well in chaotic wartime environments.
- **60/40 portfolio (C-tier)** [strategy] — Ranked C-tier: described as what 'your lazy advisor in Morristown, New Jersey puts you in just so he can make his 3:30 tee time.'
- **Vol Arb / volatility arbitrage (A-tier)** [strategy] — Ranked A-tier, but 'if you don't have a physics degree and a rack of servers in your living room, don't even think about it.'
- **Buy and Hold (D-tier)** [strategy] — Ranked D-tier: holders forget they'll eventually need the money and accept all the volatility the market throws at them; called 'lazy, shortsighted... the retirement widowmaker.'
- **Basis trade vs futures (A-tier)** [strategy] — Ranked A-tier: cash versus futures, which he did for quite a while; huge hedge funds do it and there's 'a lot of money to be made and lost if you screw it up.'
- **Value Investing (B-tier)** [strategy] — Ranked B-tier: a serious discipline nobody gets right, which is why everyone isn't a billionaire like Warren Buffett; requires patience and holding losing positions for a long time, and 'most people just don't have the guts.'
- **Statistical Arbitrage / pairs trading / mean reversion (A-tier)** [strategy] — Ranked A-tier ('chef's kiss'): 'pure math, there's no opinions here'; depending on skill you're 'either driving a Rolls Royce or a Camry, there's no in between.'
- **Global Macro (S-tier)** [strategy] — Ranked S-tier, his own approach ('talking my own book'): 'we don't pick ticks, we pick big themes' across rates, commodities, stocks, currencies, and alts, 'realizing news before the news... boss mode.'
- **The Crown Macro Letter newsletter** [tool-platform] — Viewers are told to comment 'LETTER' to get the link to his Global Macro newsletter.

### 24. @raycfu — https://www.instagram.com/reel/DeNnxp5v_Fu/ (posted 2026-10-07)

- **Self-improving AI trading agent/system** [tool-platform] — An AI trading system that 'literally rewrites its own code whenever it loses money,' automating the research-test-tweak cycle top hedge funds pay millions to human quant traders for.
- **Automated quant loop** [concept] — The whole quant cycle (research, test, tweak strategies) is turned into an automated loop run by the agent.
- **Translating described rules into code** [other] — First step: describe the trading idea and the agent translates your rules into clean code.
- **Broker API connection (Alpaca shown)** [tool-platform] — Agent hooks up your broker API (Alpaca shown in the video) as part of setup.
- **Five-year market stress test** [concept] — Runs a five-year market stress test in seconds; if the test 'comes back red,' the improvement cycle triggers.
- **Critic agent automated autopsy** [concept] — On a failing test, a critic agent runs an automated autopsy, finds the exact traces where the bot lost money instead of deleting the whole strategy.
- **Rewriting entry and exit logic and retesting** [strategy] — The critic rewrites the entry and exit logic based on losing traces, then reruns the test on the spot.
- **Deploying the strategy live** [other] — After the loop, the agent deploys the improved strategy live.
- **Hardcoded, immutable risk rules** [risk-management] — Risk rules are hardcoded/locked directly so the agent can never override them when deploying live.
- **Stop losses (locked)** [risk-management] — Stop losses are one of the hardcoded risk rules the agent cannot override.
- **Max drawdown limit (locked)** [risk-management] — Max drawdown is locked in as a hardcoded risk rule the agent cannot override.
- **Failed-strategy local database / learning from mistakes** [concept] — Every failed strategy is saved to a local database where the agent studies its own mistakes and 'never makes the same one twice.'
- **Guide with agent workflow and prompt templates** [other] — A detailed step-by-step guide with the agent workflow and prompt templates is offered for commenting 'LOOP'.

### 25. @seb.ai — https://www.instagram.com/reel/DdumMBDBkmS/ (posted 2026-09-25)

- **Phil, self-improving AI trader (open-source, GitHub)** [tool-platform] — Open-source AI trading experiment called Phil that 'keeps on trading until it becomes profitable' and rewrites its own strategy every time it loses; powered by Claude Code.
- **Prediction-market trading (Polymarket)** [strategy] — Phil trades short-term prediction markets, on Polymarket per the narrative, continuously with a simulated $1,000 bankroll.
- **Scanning/screening ~300 prediction markets per cycle** [strategy] — With every cycle it screens around 300 prediction markets to find opportunities.
- **Researching the biggest opportunities** [concept] — After screening, it researches the biggest opportunities among the markets found.
- **Estimating probabilities/odds** [concept] — It estimates what the odds/probabilities should be, then decides what it should trade.
- **Paper trading with simulated money** [risk-management] — Run as a paper-trading experiment: given a simulated $1,000 and told to continuously trade, explicitly 'not financial advice.'
- **Grading its own predictions after resolution** [concept] — Once bets are resolved, Claude goes back and grades itself, figures out what went wrong, and analyzes its mistakes.
- **Rewriting its own strategy and research process** [strategy] — It can literally rewrite its own strategy and research process so every mistake creates a better version of itself 'so it doesn't lose again.'
- **Rewriting its own risk rules** [risk-management] — Risk rules are among the things Phil can rewrite after analyzing its mistakes.
- **Running 24/7** [other] — The agent can be left to run 24/7 for you.
- **100-trade test, first 20 vs last 20** [concept] — Presenter will give it $1,000 simulated and 100 trades to see if the AI gets better over time; 'the real test: first 20 trades vs. last 20.'

### 26. @chrispathway — https://www.instagram.com/reel/DdeaCtDtJr6/ (posted 2026-09-19)

- **Forget stock price prediction** [concept] — Framing for all three projects: 'Forget Stock Price Prediction, Try these Projects instead' — AI quant projects that aren't stock price prediction, just LLMs and agents applied to real quant problems.
- **Sentiment-driven Portfolio Optimization (hierarchical reinforcement learning)** [strategy] — First project/paper: sentiment-driven portfolio optimization using hierarchical reinforcement learning.
- **Automated Strategy Finding / Automated Trading Strategy Discovery with LLM** [strategy] — Second project/paper, 'Automated Strategy Finding with LLM in Quant Investment': an LLM-based alpha factor mining system for discovering trading strategies.
- **Alpha factor mining with LLMs** [concept] — The LLM strategy-discovery system is described as mining alpha factors rather than predicting prices.
- **TradingAgents: Multi-Agents LLM Financial Trading Framework / Multi-Agent Hedge Fund** [tool-platform] — Third project from Tauric Research: a simulated hedge fund built from multiple LLM agents, including analyst, trader, and risk management agents.
- **Risk management agents (within multi-agent framework)** [risk-management] — Risk management is a dedicated agent role alongside analyst and trader agents in the TradingAgents simulated hedge fund.
- **BTCUSDT perpetual futures trading terminal** [tool-platform] — Screen recording shows real-time BTCUSDT perpetual futures data, order books, latency metrics around 5-6 ms, and trade logs dated 2024-08-08.
- **Papers + GitHub implementations as build projects** [other] — Each of the three projects comes with the paper and a GitHub implementation, offered for commenting 'Project'; viewers are told to save it and pick one to build.

### 27. @nicholascrown — https://www.instagram.com/reel/DdeRe54Fc-f/ (posted 2026-09-19)

- **VWAP (Volume Weighted Average Price)** [indicator] — Described as the single most common benchmark algorithms target and the session's fair price; any charting software will draw it. Billions in algo flow are said to lean toward/hug this line all session.
- **Institutional traders paid to beat VWAP** [concept] — Example: when a pension fund calls JP Morgan to buy 10 million shares, the desk must fill at or better than VWAP; beating it earns praise, missing it an awkward client call. Understanding this is claimed to let retail front-run billions of dollars of flow.
- **Majority of sizable equity flow executed by algorithms** [market-structure] — The reel claims most sizable equity flow today is executed by algorithms programmed to target VWAP.
- **Above/below VWAP control** [market-structure] — Above VWAP buyers are in control and below it sellers are in control; VWAP is the session's fair price.
- **Qualified break — opening range break** [strategy] — Checklist rule 1: price breaks the opening range, defined as the first 30 minutes. Not every break qualifies; all three checklist conditions are required before entry.
- **Qualified break — extension by one full range width** [strategy] — Checklist rule 2: the move extends at least one full range width past the opening-range break.
- **Qualified break — no close back through VWAP** [strategy] — Checklist rule 3: no close back through VWAP on the way during the extension.
- **First pullback / first touch of VWAP long entry** [strategy] — After a qualified break, enter long on the first pullback, specifically the first touch of the VWAP line. This is presented as rule two, the tactical entry.
- **Algos that missed the leg waiting at VWAP** [concept] — Rationale for the first-touch entry: algos that missed the next leg up are waiting at VWAP hungry to get fills for their clients.
- **Acceptance below VWAP / regime change exit rule** [risk-management] — Rule three: acceptance below VWAP means the regime has changed from buyers to sellers in charge, so adjust the position. Operationalized on a five-minute chart as three consecutive closes below VWAP plus a retest of the line that holds.
- **One stab through VWAP is meaningless** [concept] — A single stab/poke through VWAP does not signal a regime change; acceptance through it is required.
- **Five-minute chart historical study** [other] — Recommends opening a five-minute chart, adding VWAP, and studying historical price action to get comfortable with how it works before trading it.
- **Trendlines, channels, support and resistance (contrasted)** [concept] — Mentioned as lines only you can see, contrasted unfavorably with trading the VWAP line banks are paid to beat.

### 28. @quantchics — https://www.instagram.com/reel/Dbf94ybN5aq/ (posted 2026-08-01)

- **OHLCV-1m minute-level US stock dataset** [other] — Free dataset of 87.7 GB of minute-level US stock OHLCV (Open, High, Low, Close, Volume) data, 1992-2026, thousands of stocks, clean Parquet format for Python, aggregated from monthly archives; on-screen shows 6,633 downloads. Presented as avoiding weeks spent scraping/collecting market data, with project quality depending on data quality.
- **Hugging Face dataset page** [tool-platform] — The dataset 'OHLCV-1m: US Stock Market Minute-Level Candlestick Data (1992-2026)' is shown hosted on Hugging Face.
- **Python/pandas dataset loading code** [tool-platform] — Code snippet shown: from datasets import load_dataset; ds = load_dataset("mitoo0852/OHLCV-1m", streaming=True); import pandas as pd; df = ds.to_pandas(); print(df.head()).
- **Alpha models** [strategy] — Listed as a project the dataset is perfect for building.
- **Statistical arbitrage strategies** [strategy] — Listed as a use case for the minute-level data.
- **Volatility forecasting** [concept] — Listed as a use case/project type for the dataset.
- **Market microstructure research/projects** [concept] — Listed as a use case for the dataset.
- **Reinforcement learning for trading** [strategy] — Listed as a project type (reinforcement learning projects / RL for trading) the data supports.
- **Backtesting pipelines / backtests** [concept] — Listed as something to build with the dataset instead of spending weeks scraping.
- **Factor research** [concept] — Listed on-screen among things to start building with the data.
- **Forecasting models** [concept] — Listed on-screen among things to start building with the data.
- **Momentum models** [strategy] — Listed on-screen as a perfect project type for the dataset.
- **Market regime detection** [concept] — Listed on-screen as a perfect project type for the dataset.
- **Order flow research** [concept] — Listed on-screen as a perfect project type for the dataset.

### 29. @josholdmixon — https://www.instagram.com/reel/DcefdmetBuO/ (posted 2026-08-25)

- **High-frequency trading (HFT) with FPGAs** [strategy] — HFT firms use FPGA chips in their trading servers to make trading decisions before normal computers can even process market data; the series builds an HFT system from the ground up on an FPGA.
- **FPGA (field-programmable gate array) chip** [tool-platform] — The chip HFTs put into trading servers; the board used is an Arty A7, said to be findable online for a few hundred dollars.
- **Arty A7 / Artix-7 (xc7a35ticsg324-1L)** [tool-platform] — Development board/chip type used for the build; the Vivado project is created specifically for the Arty 7 chip type.
- **Xilinx Vivado RTL project** [tool-platform] — Used to create the project, synthesize the design to a bitstream, and send it over USB to program the FPGA.
- **Verilog counter / LED blink hello-world** [other] — First test: use the board's 100 MHz clock to run a counter and blink an LED, proving code can be synthesized, generated to bitstream, and put on the FPGA.
- **Ethernet packet ingestion into FPGA** [concept] — Before HFT logic, verify an actual network packet can get from computer to FPGA through Ethernet; the FPGA receives raw pieces of a packet (4-bit chunks), not a nice message like 'Apple is trading at $200'.
- **Ethernet PHY and 25 MHz reference clock** [tool-platform] — The board's Ethernet PHY sits between cable and chip and handles the electrical side; it needs a 25 MHz reference clock, generated from the board's 100 MHz clock (via Clocking Wizard IP per narrative) to bring the PHY online.
- **Integrated Logic Analyzer (ILA)** [tool-platform] — Core added inside the FPGA, likened to an oscilloscope, to look at signals inside the chip in real time; used to capture incoming Ethernet receive signals (eth_rx_dv, eth_rxd).
- **Python UDP broadcast packet test** [tool-platform] — A Python script sends a UDP broadcast packet ('HELLO FPGA' per narrative) from the computer through a switch to the FPGA; receive-data-valid going high shows the packet arrived.
- **Decoding raw Ethernet frames (next step)** [concept] — Currently the FPGA only sees a stream of 4-bit chunks with no clue what the data is; part two will decode the raw data into a full Ethernet frame.

### 30. @iclosegreen — https://www.instagram.com/reel/DcgZhLyiZ3o/ (posted 2026-08-26)

- **Six open-source repos replacing a quant desk** [concept] — Caption claims six free GitHub repos cover every job a hedge fund pays people for — forecasting, portfolio, execution, research, bots — all on your own machine, forming one trading system. On-screen: '6 github repos that run a hedge fund from your laptop.'
- **Foundation model trained only on candles (Chronos on-screen; narrative says Kronos)** [tool-platform] — Repo 1: feed it OHLCV and it gives a forecast with uncertainty attached, not just a signal. On-screen card reads 'Chronos' while narrative summary names 'Kronos' as a research platform.
- **OHLCV candle input with uncertainty forecast** [concept] — The forecasting model's input is OHLCV candles and its output includes uncertainty, explicitly contrasted with just a signal.
- **skfolio portfolio optimization on scikit-learn** [tool-platform] — Repo 2: portfolio optimization built on top of scikit-learn, described as the stuff funds run in Excel for six figures a year.
- **Risk parity** [risk-management] — Listed among the portfolio-optimization capabilities of repo 2.
- **Stress tests** [risk-management] — Listed among the portfolio-optimization capabilities of repo 2.
- **Factor models** [concept] — Listed among the portfolio-optimization capabilities of repo 2.
- **NautilusTrader Rust execution engine** [tool-platform] — Repo 3: Rust-based execution engine, same code for backtest and live, nanosecond level, connects to crypto exchanges and brokers; narrative calls it an institutional-grade trading system.
- **Same code for backtest and live** [concept] — Claimed property of the Rust execution engine, avoiding separate backtest vs live implementations.
- **Hummingbot market-making and arbitrage bots** [tool-platform] — Repo 4: market making and arbitrage bots on 140+ exchanges, with users said to have pushed over 34 billion in volume through it.
- **Market making (bot strategy)** [strategy] — One of the two bot strategies in repo 4, run across 140+ exchanges.
- **Arbitrage (bot strategy)** [strategy] — One of the two bot strategies in repo 4, run across 140+ exchanges.
- **Freqtrade crypto bot** [tool-platform] — Repo 5: crypto bot with backtesting, Telegram control, and a machine learning module that retrains itself.
- **Self-retraining machine learning module** [concept] — Feature of the crypto bot in repo 5, alongside backtesting and Telegram control.
- **AI research workspace (plain-English strategy builder)** [tool-platform] — Repo 6: type a question in plain English and it pulls data, writes the strategy, and backtests it.
- **Keep the LLM out of the order path** [risk-management] — Architecture principle most people miss: the AI in these repos never sends orders — it forecasts, the optimizer sizes, the engine executes; keep the LLM out of the order path, 'that's how the real ones do it.'
- **Position sizing by optimizer** [risk-management] — In the stack's division of labor, the optimizer (not the AI/LLM) sizes positions while the engine executes.
- **Paper trade and test everything yourself** [risk-management] — Caption disclaimer: for learning and research, paper trade, test everything yourself, nothing is a recommendation to put money anywhere.

### 31. @_indialogue — https://www.instagram.com/reel/DcX--fislxG/ (posted 2026-08-23)

- **Quant GitHub repo tier list for market making / HFT interviews** [concept] — Repos ranked S/A/C/D for learning market making and HFT interviews, with firm logos shown including Radix Trading, SIG Susquehanna, Five Rings, HRT, Vatic, Jump Trading, Jane Street, Optiver, Citadel, and Arrowstreet Capital.
- **HftBacktest (A-tier)** [tool-platform] — High-frequency trading backtesting tool, great for learning market making and HFT interviews and C++ (per narrative); described as very close to what Jane Street, Optiver, and Citadel want to see.
- **Queuing theory applications** [concept] — HftBacktest has really good applications to queuing theory, including steady-state expected number of customers in the system shown on-screen.
- **Order book imbalances** [market-structure] — Named on-screen/voiceover as a topic HftBacktest teaches, alongside queuing theory.
- **VectorBT (C-tier)** [tool-platform] — Teaches how to rapidly backtest trading signals, but oversimplifies execution and doesn't really factor in latency that much.
- **Rapid backtesting of trading signals** [concept] — VectorBT's strength: quickly backtesting trading signals.
- **Execution and latency modeling (oversimplification warning)** [concept] — VectorBT's downside is oversimplified execution and little latency factoring, implying realistic backtests should model execution/latency.
- **Kalshi Market Maker repo (A-tier)** [tool-platform] — Teaches WebSocket use with Kalshi's REST API, pulling external price data, maintaining an entire order book with good UI elements, and calculating fair value from scratch; on-screen shows kalshi-rs Rust SDK for the Kalshi prediction market API.
- **WebSockets with Kalshi REST API** [tool-platform] — Technique taught by the Kalshi repo for streaming/connecting to the prediction market.
- **Pulling external price data** [concept] — Technique taught by the Kalshi market-making repo, alongside maintaining the order book.
- **Maintaining an order book** [market-structure] — The Kalshi repo maintains an entire order book for you with UI elements.
- **Calculating fair value from scratch** [concept] — The Kalshi repo teaches calculating fair value from scratch; on-screen text: 'Kalshi + SGP = LIQUID PREDICTION MARKETS.'
- **TensorTrade (D-tier)** [tool-platform] — Popular repo with cool frameworks around trading crypto, but mainly just a bot framework, and bot repos already have tons of saturation.
- **NautilusTrader (S-tier)** [tool-platform] — Called probably the best repo overall, really good for backtesting any trading strategy, with an awesome simulator that makes futures and options trading super easy to understand.
- **Futures and options simulator** [tool-platform] — NautilusTrader's simulator is praised for making futures and options trading easy to understand.

### 32. @angus.sewell — https://www.instagram.com/reel/DcdvLPEoasj/ (posted 2026-08-25)

- **Fully automating day trading with AI is a bad idea** [concept] — Caption: using AI to fully automate any form of day trading is pretty proven to be a bad idea; the play is to have it read exports data to help you make decisions yourself.
- **Leopold Aschenbrenner / Situational Awareness LP strategy** [strategy] — His holdings were 'open sourced'; on-screen stats: H1 2026 net return +439%, July 2026 -67%, leverage 400%, assets $45B on 1 July falling to $10B on 30 July, still up +80% on the year. Voiceover notes he over-leveraged but the strategy still worked; the reel is an ultra-simplified version of his actual strategy.
- **Over-leverage / 400% leverage** [risk-management] — Aschenbrenner is said to have over-leveraged, with 400% leverage shown alongside a -67% July 2026 drop from $45B to $10B in assets.
- **Prompt 1: clone his book from 13F-HR filings** [strategy] — AI agent prompt: go to sec.gov/edgar, pull the latest 13F-HR filed by Situational Awareness LP (CIK 0002045724), read the information table, drop the calls and puts, then make the same trades via MCP tools. Creator calls this boring.
- **SEC EDGAR as data source** [other] — sec.gov/edgar is used to pull actual trades/holdings from 13F-HR filings and quarterly company filings.
- **Dropping calls and puts when cloning** [concept] — Prompt 1 instructs to drop the calls and the puts from the 13F information table (cloning the equity book only).
- **Broker MCP tools: Robinhood, Alpaca, Public, Tradier** [tool-platform] — Official MCP tools for these brokers are shown as the route for an AI agent to execute the cloned trades.
- **Prompt 2: what are they buying, in real things** [concept] — Pull latest quarterly filings for Microsoft, Amazon, Google, Meta, Oracle, and Nvidia; look at data-center spending/capex (example shown: revenue $69,901, capital expenditures $31.08 billion) and convert dollars into physical units: megawatts, gigabytes, square feet, gas turbines.
- **Converting capex dollars into physical units** [concept] — Translating data-center spending into megawatts, gigabytes, square feet, and gas turbines to see real-world demand.
- **Prompt 3: can the world make that much (bottleneck check)** [strategy] — Check whether the physical inputs can actually be produced by analyzing Korea/Taiwan memory exports, grid interconnection queues, and gas turbine backlogs, compared against demand, to find the bottleneck and which companies own it.
- **Korea/Taiwan memory chip export data** [other] — Export data pulled to test whether HBM/memory demand can be physically supplied; caption frames AI reading exports data as the useful role.
- **Grid interconnection queue** [other] — Data source on power plants seeking transmission connection, used to check grid-connection supply vs demand.
- **Gas turbine backlog / manufacturer capacity** [other] — Backlog compared against demand; on-screen capacities: GE Vernova 116 GW, Siemens Energy 69 GW, Mitsubishi Heavy Industries 35 GW.
- **Bottleneck ranking: grid, gas turbines, HBM, GPUs** [concept] — On-screen list: 1 grid connection bottleneck, 2 gas turbines tight, 3 HBM memory, 4 GPUs.
- **Buy the bottleneck-owning companies** [strategy] — Suggested conclusion: find where the bottleneck is and which companies own it — probably energy or memory companies — and buy those companies (with repeated 'not financial advice').
- **Prompt 4: portfolio bottleneck exposure check** [risk-management] — Prompt reads your Robinhood portfolio and tells you how much of it is exposed to that bottleneck.
- **AI agents for investment research automation** [tool-platform] — Overall approach: use AI agent prompts to automate pulling filings and export data for research, rather than fully automating trading; creator says he's an AI guy, not a finance guy.

### 33. @eliteoptionstrader2 — https://www.instagram.com/reel/DcbkTCnOxjl/ (posted 2026-08-24)

- **Night-trading: buy at close, sell next open** [strategy] — Stop day-trading, try night-trading: buy stocks when the market closes and sell the next morning when it opens; statistically most likely to gain profit per the cited research. Caption warns selling before the bell every day may mean missing most gains.
- **Day-trading opposite: buy open, sell close** [strategy] — The opposite intraday trade — buy at open, sell at close — is shown losing heavily in the Micron example.
- **Micron (MU) overnight example** [concept] — Buying Micron at every close and selling next open (since 1995 per narrative) would be up over 138 million percent on paper, while the opposite would be down over 99%.
- **Overnight vs intraday expected returns phenomenon** [market-structure] — Most of a stock's profit apparently comes from overnight moves; the pattern is claimed across multiple markets/countries and many stocks, with charts of overnight and intraday returns in the US and selected major indices.
- **'A tug of war: Overnight versus intraday expected returns' paper** [other] — Journal of Financial Economics, Volume 134, Issue 1, October 2019, Pages 192-213; cited as finding trades earn their money while the market's closed and day traders skip the part that actually pays.
- **Two crowds trading at different times** [market-structure] — Explanation: individuals tend to trade smaller positions at the open, while big institutions trade during the day into the close because that's where the most liquidity is.
- **Liquidity concentrated during the day/close** [market-structure] — Institutions trade during the day into the close because that is where most liquidity is, per the reel.
- **Reversal and momentum strategies earning profits overnight** [strategy] — On-screen paper excerpt: looking at a similar tug of war in returns of 14 trading strategies, profits are either earned entirely overnight, including for reversal and a variety of momentum strategies.

### 34. @nicholascrown — https://www.instagram.com/reel/DcRC0RQkb03/ (posted 2026-08-20)

- **VIX/16 expected daily move** [indicator] — Divide the VIX by 16 to estimate the S&P's normal one-day move: VIX 16 implies ~1%, 24 implies 1.5%, and 32 implies 2%.
- **VIX as annualized implied volatility** [concept] — The VIX measures annualized volatility priced into S&P options; dividing by roughly the square root of trading days in a year converts it into a one-day expectation.
- **Noise vs. regime-change move filter** [concept] — A 0.5% drop with VIX at 16 is normal noise, but a 2% drop is twice the priced-in move and signals underlying assumptions may have changed (e.g. policy shift, currency intervention, Treasury bond buying), warranting attention.
- **Positioning adjustment on vol signal** [risk-management] — He says they recently adjusted positioning in energy, precious metals, and equity exposure based on this signal, changing positioning because the market moved further than the vol level suggested rather than because the screen was red or green.
- **Options surface** [concept] — Mentioned as what the VIX/16 trick lets you avoid pulling up while still reading the market 'like a professional'.

### 35. @macro_quant_rick — https://www.instagram.com/reel/DcN6weINZ-_/ (posted 2026-08-19)

- **Ranked Asset Allocation Model (RAAM)** [strategy] — Gisella Giordano's model ranks ETFs across seven asset classes and holds only the 5 ETFs with the lowest total rank, rebalancing monthly; it reportedly gained 2.36% in 2008 while the S&P 500 lost about 30%, with a Sharpe ratio of 1.94 vs 0.56 for the benchmark.
- **Passive vs. active management** [concept] — Passive management grew with ETFs; the paper aims to show a passive-designed allocation can be the foundation for an active portfolio via a non-discretionary quantitative strategy, while active management presumes markets are inefficient.
- **Efficient Market Hypothesis (EMH)** [concept] — Passive investing's basis: information is available to all, participants are rational and act on it, so prices reflect all data and there is 'virtually no benefit to security analysis'.
- **Absolute momentum ranking** [indicator] — ETFs are ranked on absolute momentum as one input to the total rank; momentum contributes +1 in his description.
- **Volatility ranking** [indicator] — Higher volatility ranks an ETF down in the model.
- **Correlation ranking** [indicator] — Lower correlation ranks an ETF up in the model.
- **Average True Range (ATR) ranking** [indicator] — ATR moving up or down contributes +1/-1 to the ranking.
- **Total Rank formula** [concept] — TOTAL RANK = [wM*Rank(M)+wV*Rank(V)+wC*Rank(C)]/3, with momentum, volatility and correlation weighted evenly; only the 5 lowest-ranked ETFs are taken.
- **Monthly rebalancing** [strategy] — Ranking and rebalancing once per month produced a performance curve with 'very little losses' despite the low rebalancing frequency.
- **Sharpe ratio** [indicator] — Used to compare RAAM (1.94) against a Salient Risk Parity Index benchmark (0.56).
- **Risk parity benchmark** [concept] — The RAAM portfolio's summary statistics are compared against a Salient Risk Parity Index.
- **Momentum filter / drawdown avoidance** [risk-management] — He credits the momentum filter plus guards with filtering out 2008 losses, keeping the model near +2.36% while the S&P drew down ~30%.

### 36. @js.financials_ — https://www.instagram.com/reel/DcLWmZGuGvS/ (posted 2026-08-18)

- **Jegadeesh-Titman momentum strategy** [strategy] — From the free 1993 paper 'Profitability of Momentum Strategies': stocks that went up last year tend to keep going up for months, so buy the winners and sell the losers, rebalancing monthly. Called the most profitable strategy of the last 30 years, tested in every asset class and country over two centuries of data, with funds running hundreds of billions built on it.
- **Monthly rebalancing** [strategy] — The whole thesis is implemented by rebalancing monthly.
- **Momentum crashes** [risk-management] — The strategy crashes every decade, which is part of why it hasn't been arbitraged away.
- **Transaction costs killing naive version** [concept] — Costs kill the naive/bad version of the model, so implementation quality matters even though the alpha is public.
- **Holding through frequent small losses** [psychology] — Most people can't hold a strategy that loses often and small before it wins big; the idea was never the hard part.
- **Public alpha / arbitrage limits** [concept] — The alpha is public and people run similar models, yet it persists because of crashes, costs, and the difficulty of holding it.

### 37. @nicholascrown — https://www.instagram.com/reel/Dbg9eF7grI9/ (posted 2026-08-01)

- **VWAP (volume weighted average price)** [indicator] — The session's fair price and the single most common benchmark algorithms target; above it buyers are in control, below it sellers are. Any charting software draws it.
- **Institutional VWAP benchmark / 'beat the line'** [market-structure] — Institutional desks are paid to fill orders at or better than VWAP (e.g. a pension fund buying 10M shares via JP Morgan); billions in algo flow hug the line all session, so retail can front-run that flow.
- **Opening range break** [strategy] — Qualification step 1: price breaks the opening range, defined as the first 30 minutes.
- **Qualified break extension rule** [strategy] — Qualification step 2: the move must extend at least one full range width past the break; not every break qualifies.
- **No close back through VWAP** [strategy] — Qualification step 3: no close back through VWAP on the way up.
- **First pullback / first touch VWAP entry** [strategy] — After all three qualifications, enter long on the first pullback/first touch of VWAP, because algos that missed the leg are waiting there to fill.
- **Three closes below VWAP regime change** [strategy] — Acceptance below VWAP means the regime changed: three consecutive closes below VWAP on a 5-minute chart plus a retest that holds means control shifted from buyers to sellers and you should adjust position. One stab through VWAP means nothing.
- **5-minute chart study** [tool-platform] — He recommends opening a 5-minute chart, adding VWAP, and studying historical price action to get comfortable with the setup.
- **Trendlines / channels / support-resistance (critiqued)** [concept] — He argues against drawing your own trendlines, channels, and support/resistance that only you can see when you can trade the line banks are paid to beat.

### 38. @sarsland_ — https://www.instagram.com/reel/Db8qRAUNXtP/ (posted 2026-08-12)

- **Low-float momentum formula** [strategy] — Four stacked ingredients find explosive stocks: low float, price under $20, a real catalyst, and relative volume over 2x; example SCKT (Socket Mobile) rose 400% in one day fitting the formula.
- **Float** [concept] — Float is shares actually available to trade, not company value; if insiders and funds hold most shares, the float is what's left 'on the shelf' — small shelf plus big crowd sends price parabolic. Screen: float under 15-20M shares.
- **Price under $20** [concept] — Cheap stocks move more in percentage terms: a 50-cent move on a $2 stock is 25%, while the same move on a $200 stock is about nothing.
- **Catalyst requirement** [concept] — Requires actual news today — earnings, a contract, FDA approval; a low-float stock with no news usually just sits there because the small shelf means nothing without the crowd.
- **Relative volume over 2x** [indicator] — Relative volume compares today's volume to the stock's normal volume (regular volume misleads since big stocks trade millions daily); screen for over 2x, with 5x given as an example.
- **Round-trip risk in low-float movers** [risk-management] — The same math that sends a stock up 400% in a day can drive it down 60% the next day; many moves go round trip.
- **Swing trading screener / low-float momentum filters** [tool-platform] — She offers her swing trading stock screener settings and full low-float momentum filters, noting her regular small-cap swing strategy uses completely different filters.

### 39. @vagafx — https://www.instagram.com/reel/DaYUSD_ALo0/ (posted 2026-07-04)

- **Algory automated hedge fund / trading bot platform** [tool-platform] — His platform Algory is an automated hedge fund whose dashboard panels are each condensed versions of full tabs with unique functions vital for producing trading bots; visuals show live trade feeds, equity curves, and strategy vaults.
- **Jarvis-style dashboards / second brains (critiqued)** [concept] — He dismisses popular Jarvis dashboards and second brains as pretty animations/glorified text documents with an index and nothing beneficial under the hood.
- **Build product before glamorous makeover** [other] — Advice to focus on the product/service and get it working before giving it a glamorous dashboard makeover; AI has now supercharged his years-long project.

### 40. @nicholascrown — https://www.instagram.com/reel/DZiXqOLFAlu/ (posted 2026-06-13)

- **Four-step trade gauntlet** [strategy] — Institutional process before buying/selling: 1) idea or chart, 2) positioning, 3) options surface, 4) catalyst window. It is built to kill bad ideas, not confirm good ones; the chart is where you start, not where you decide.
- **Idea/chart as thesis** [concept] — Seeing copper try to break out is a thesis, not a trade; a thesis has to be tested. Retail gets long on the chart alone.
- **Positioning check** [market-structure] — Step 2, called the most important: price tells you what already happened, positioning tells you what's possible — does the idea have room to run and is smart money already there?
- **CFTC COT (Commitments of Traders)** [tool-platform] — Pull the CFTC COT report to check positioning; in the copper example managed money was 90% net long, meaning the trade is crowded with no dry powder to push it higher.
- **Crowded trade / dry powder** [concept] — If managed money is already 90% net long, there's no dry powder left to push price north for you to profit.
- **Options surface analysis** [concept] — Step 3: pull the options chain to see what the market has already priced before you got there.
- **Implied vs. realized volatility** [indicator] — Compare three-month implied vol versus realized vol; if implied vol is at the 80th percentile, the market is already paying for the breakout and buying calls means paying a premium for volatility that already happened.
- **Options skew (calls vs. puts)** [indicator] — Check skew, calls versus puts; bid call skew alongside high implied vol signals the move is already priced.
- **Catalyst window / event calendar** [risk-management] — Step 4: check events inside your time horizon that can break the trade — copper trades off China PMI, US CPI, manufacturing data, FOMC; with FOMC in week two and CPI in week three you're trading the Fed, not copper.

### 41. @vagafx — https://www.instagram.com/reel/DaDs9UKAPkJ/ (posted 2026-06-26)

- **Algory (automated hedge fund / algo farm / ML trading AI)** [tool-platform] — Nearly a year building Algory, described as an automated hedge fund, algo farm, and machine-learning trading AI — 'the next stage of retail trading', offered free to try.
- **Mass strategy generation** [strategy] — Thousands of new strategies are created every day by the app for him and his community, each specialising in its own market and timeframe.
- **Parameter combinations** [concept] — Strategies use combinations of hundreds of thousands of parameters.
- **Live-market validation checks** [risk-management] — Only strategies passing many checks proving they perform the same in the live market are kept.

### 42. @bennnytrades — https://www.instagram.com/reel/DaQcgkJgeqa/ (posted 2026-07-01)

- **Volatility regime forecasting** [concept] — Knowing what volatility regime you're in is one of the most important questions; strategies have winning months and 'dog water' months because they perform better in certain volatility regimes.
- **Realized volatility** [indicator] — Tells how much the market has already moved; formula shown as sigma × square root of T, where sigma is standard deviation of returns and T is time period (e.g. 252 trading days for a year).
- **Implied volatility (IV)** [indicator] — Derived from options pricing; tells what the options market expects / the market's view of likelihood of price changes.
- **GARCH models** [indicator] — Generalized Autoregressive Conditional Heteroskedasticity models forecast future volatility based on past volatility; one of his favorites.
- **GARCH-X** [indicator] — Mentioned alongside GARCH as a model to forecast future volatility from past volatility.
- **Volatility clustering** [concept] — Volatility clusters: big moves follow big moves and small moves follow small moves, causing strong winning and losing streaks in strategies.
- **Volatility filters / regime zones** [risk-management] — Diagram labels low, medium, and high volatility zones as market regimes/volatility filters, with regime scatter plots for oil, corn, coffee, and wheat.
- **Strategy-to-regime mapping** [strategy] — Article screenshots discuss volatility regime survival and mapping strategies to the regimes where they work.

### 43. @bennnytrades — https://www.instagram.com/reel/DaNvdGxhJzh/ (posted 2026-06-30)

- **Institutional-grade tick data** [other] — He claims over 60 terabytes of high-quality institutional price data; institutional-grade tick data makes backtest modeling quality pretty precise.
- **Databento** [tool-platform] — Data vendor he says sells 15 years of NQ tick data for thousands of dollars and charges thousands for seconds/tick data.
- **Alpaca** [tool-platform] — Named alongside Databento as selling expensive tick/seconds data.
- **Bloomberg** [tool-platform] — Named as a source of institutional-grade data he has access to.
- **Dukascopy** [tool-platform] — Swiss banking group named as an institutional-grade data source.
- **TradingView (critiqued)** [tool-platform] — Contrasted unfavorably (poop emoji) with his institutional data.
- **NQ tick data** [other] — 15 years of NQ tick data is the example of data sold for thousands of dollars.
- **Data platform (not backtester/builder/optimizer)** [tool-platform] — His year-plus platform build is explicitly not a backtesting engine, simple strategy builder, or optimization engine; the access to data itself is the selling point.

### 44. @andreacimi.trading — https://www.instagram.com/reel/DaNNDObtRxN/ (posted 2026-06-30)

- **Opening Range Breakout** [strategy] — Tier-listed (A tier in transcript, S-tier in narrative summary) because it is backed by proper research.
- **VWAP Mean Reversion** [strategy] — A tier because it is backed by proper research.
- **Bollinger Band Mean Reversion** [strategy] — D tier because it often lags and it's hard to get consistently profitable trades.
- **VIX Mean Reversion** [strategy] — S tier but extremely careful: there will always be a reversion, but timing it incorrectly is extremely painful.
- **Post-Earnings Surprise Drift** [strategy] — A tier, heavily backed by research, especially in small caps or stocks not really followed by analysts.
- **Selling options / option premium harvesting** [strategy] — A tier; part of market structure because large funds overpay for protection.
- **ICT Unicorn Strategy** [strategy] — F tier; he tested it at viewers' request and it wasn't profitable — there was no edge.
- **Martingale money management** [risk-management] — D tier because if you don't manage it properly it can literally destroy your account.
- **Reverse Martingale money management** [risk-management] — Common practice: keep sizing up the winners while cutting the losers (A-tier per narrative).
- **Trendline Bouncing Strategy** [strategy] — F tier; completely discretionary — you can draw random lines on a chart and find a pattern.

### 45. @nicholascrown — https://www.instagram.com/reel/DaO3ymkAXPO/ (posted 2026-06-30)

- **Dispersion signal** [indicator] — A dispersion signal 'under the surface is screaming'; every time it fires something bad happens.
- **EQ minus VIX (VIXEQ-VIX)** [indicator] — Trading in the 30s; usually occurs from downside calamity but now from upside exuberance — lots of calls being lifted sending single-stock vol to extremes while VIX closed 16.5 near yearly lows.
- **Gamma level** [market-structure] — 7500 held as a gamma level he had explored that morning while SPX rallied into the close.
- **Market breadth narrowing vs. broadening regime** [market-structure] — Breadth narrowed into quarter-end inside a broadening regime — counter-trend, confusing professional traders; price action called totally unusual.
- **Financed cheap trade structure** [strategy] — They put on a trade to play the dispersion setup safely, financed so it's cheap, sent to subscribers.
- **Taking profit early** [risk-management] — They took profit early on copper and would 'take the win' if the market was teetering.
- **Avoiding trading into macro event (ISM)** [risk-management] — Not trading directly in front of ISM tomorrow; watching dollar/yen and what Warsh says, since anything unusual could make the market 'toast'.
- **Semiconductor leadership** [market-structure] — Semis 'taking it all home' in the best quarter in six years; NASDAQ up 1.7%, SOX up strongly.

### 46. @gobi_automates — https://www.instagram.com/reel/DaJHND6SV2f/ (posted 2026-06-28)

- **Mass backtesting of strategies with Claude Code** [strategy] — He trained/used Claude Code over a week to test 9,120 trading strategies (caption) / 9,000 (voiceover) to see which hold up.
- **Six validation filters / validation funnel** [risk-management] — Only 524 strategies passed six filters/ratios (on-screen also shows 478 passed all six); most people trade the ones that didn't make the cut.
- **Out-of-sample (OOS) Sharpe filter** [indicator] — Funnel shown: 9,120 total backtests, 4,574 with positive OOS Sharpe, 1,218 with OOS Sharpe > 0.5.
- **Max drawdown filter** [risk-management] — Listed among the six validation filters (positive OOS Sharpe, OOS Sharpe > 0.5, max drawdown, etc.).
- **Mean reversion dominance among survivors** [strategy] — About 61% (voiceover) / 64% (narrative) of surviving strategies were mean reversion; on-screen: 304 of 478 survivors, and 364 of 4,080 tested mean-reversion strategies survived (8.9%). Defined as overvalued assets returning to mean price/value.
- **50-day / 200-day moving averages** [indicator] — Shown on a chart with stock price and bought/sold markers illustrating mean reversion.
- **Paper trading validation** [strategy] — After one week of paper trading he reports $24,567 profit (PnL overview on screen).
- **Market-conditions dependence** [concept] — Results worked for him but may or may not work for others depending on market situation/conditions; not universal.
- **AI trading bot scam / liquidation warning** [psychology] — Warns most are promised a gold rush but will get liquidated; 'test everything, then validate hard'.

### 47. @gigaqian — https://www.instagram.com/reel/DW7thNGDrPJ/ (posted 2026-04-09)

- **Kronos AI market-prediction model** [tool-platform] — His AI model Kronos predicts financial market prices / turns market data into a language; he built a system that makes money while he sleeps but won't share the exact system.
- **Binary spherical quantization** [concept] — Step in Kronos's pipeline before hierarchical encoding (from earlier parts of the series).
- **Hierarchical encoding** [concept] — Second step in Kronos after binary spherical quantization, before the transformer.
- **Transformer as context engine** [concept] — Step 3: a transformer processes context in parallel rather than sequentially (like GPU vs CPU for AI); same tech powering ChatGPT, from Google's 2017 'Attention Is All You Need' paper, named for sequence transduction.
- **LSTM / recurrent models (contrasted)** [concept] — Older LSTMs (long short-term memory) use gates to pass information step to step sequentially, missing the big picture like reading a chart left to right as ticker tape.
- **Self-attention with Query/Key/Value vectors** [concept] — For each candlestick Kronos creates Q, K, V vectors; their relationships assign attention weight, e.g. ignoring chop and focusing on a volume spike three hours ago.
- **Autoregressive decoder** [concept] — The decoder predicts a token then feeds it back into itself to predict the next, autocompleting future prices from past sequences (e.g. past eight hours of prices).
- **Candlestick sequences as input** [other] — The model reads past price sequences/candlesticks all simultaneously rather than one at a time.

### 48. @nicholascrown — https://www.instagram.com/reel/DaCJu4rD70p/ (posted 2026-06-25)

- **Position sizing as hedge fund edge** [risk-management] — The 'boring, simple, very effective secret sauce': copying every trade of the best hedge fund still gives completely different returns because sizing differs — Fund A with 20% in Micron makes its quarter on a 20% rip, Fund B with 2% has a rounding error.
- **Conviction must become math** [concept] — A trade without position sizing isn't a trade; sizing can reflect personal sentiment/conviction.
- **Volatility-based sizing** [risk-management] — Size by asset volatility: trade less Micron than 2-year notes.
- **Risk/reward-based option sizing** [risk-management] — Sizing can reflect micro stuff like the risk/reward in an option strategy.
- **Weighting strategy** [risk-management] — Trading without a weighting strategy is not trading at all; returns will 100% reflect it over time. Be wary of trade ideas with no weighting attached.
- **Edge is not tickers** [concept] — Goldman's prime book holds the same boring names (SPY, QQQ, NVIDIA, Micron); the edge is not exotic assets.
- **Alpha vs. beta** [concept] — On-screen graphic titled 'Hedge Fund Performance Estimates: Alpha vs. Beta'.

### 49. @julias.algos — https://www.instagram.com/reel/DZvcXJbSBZG/ (posted 2026-06-18)

- **Quadruple Witching Day** [market-structure] — Third Friday of March, June, September, December when four derivative types expire simultaneously; volume explodes, spreads widen, prices whip around, volume 50-100% higher than an average Friday.
- **Stock options expiry** [market-structure] — One of four contracts expiring simultaneously on quadruple witching.
- **Stock index options expiry** [market-structure] — One of four contracts expiring simultaneously on quadruple witching.
- **Stock index futures expiry** [market-structure] — One of four contracts expiring simultaneously on quadruple witching.
- **Single-stock futures expiry** [market-structure] — One of four contracts expiring simultaneously on quadruple witching.
- **Forced roll/hedge/close flows** [market-structure] — Trillions in notional value hit zero at once, forcing market makers and institutions to roll, hedge, or close positions before end of day.

### 50. @bennnytrades — https://www.instagram.com/reel/DZ-fVPjhVB9/ (posted 2026-06-24)

- **Indicator engineering over model** [concept] — Indicator engineering matters way more than the (machine learning) model; the secret is transforming market data into something useful.
- **Non-stationary to stationary transformation** [concept] — Markets are full of non-stationary data; you must transform it into stationary data for signals.
- **Z-Score instead of raw price deviations** [indicator] — Use Z-score (value's relationship to mean in standard deviations) instead of raw price deviations.
- **RSI instead of raw price changes** [indicator] — Use RSI (Relative Strength Index, momentum indicator measuring speed/magnitude of recent price changes) instead of raw price changes.
- **Signal engineering beyond basic indicators** [concept] — Signal extraction can go beyond basic indicators like RSI and Z-scores, per PhD quant Ali's publications.
- **Garbage in, garbage out for AI models** [concept] — If inputs are garbage, even the most sophisticated AI models spit out garbage.
- **Zero-Lag EMA / Kalman Filter** [indicator] — Article topic shown: 'Zero-Lag EMA: The Kalman Filter, Simplified'.
- **Frequency-Adaptive EMA** [indicator] — Article topic shown: 'Frequency-Adaptive EMA: Smoothing That Reacts to Noise'.
- **Sinc / scaling functions brick-wall filter** [indicator] — Article topic shown: 'Sinc / Scaling Functions: The Closest Thing to a Brick-Wall Filter'.
- **Market randomness, Omori Law, fat tails, COT reports** [concept] — Listed among the PhD quant's article topics shown as examples of deeper signal engineering.

### 51. @behindtheheadlinez — https://www.instagram.com/reel/DZ8csTYRa6t/ (posted 2026-06-23)

- **Kalshi prediction market platform** [tool-platform] — US prediction market/sportsbook alternative letting people bet on anything with fewer restrictions; monthly volume surpassed sportsbooks, annualized revenue over $2B, driven by NBA playoffs and FIFA World Cup.
- **Prediction markets for risk management / hedging** [risk-management] — Professional traders use Kalshi to hedge events that can hit millions in positions: Fed decisions, elections, even weather/tornadoes.
- **Carbon credit price hedge example** [strategy] — A Houston hedge fund hedged fluctuating California carbon emission permit prices via Kalshi, the first trade of its nature.
- **Jump Trading liquidity provision** [market-structure] — Prop firm Jump Trading provided liquidity by taking the other side of the hedge fund's Kalshi trade.
- **Fidelity and Tradeweb partnerships** [tool-platform] — Kalshi engineered institutional adoption by partnering with Fidelity and Tradeweb to reach financial professionals through platforms they already use.
- **Retail vs. hedge funds counterparty shift** [market-structure] — Retail users now bet against hedge funds rather than other retail 'degenerates' across the country.

### 52. @nicholascrown — https://www.instagram.com/reel/DZ8KdWglMsa/ (posted 2026-06-23)

- **Pair trading** [strategy] — Trade two assets against each other — buy high quality, sell junk — asking 'will X outperform Y?' rather than needing the market to go up; both legs can rally or fall, only relative performance matters. Backbone of his career.
- **Relative value** [concept] — When chaos hits, relative value relationships get knocked out of proportion, making pair trades more interesting in chaotic markets.
- **Ratio charting (Coke/Pepsi)** [indicator] — Chart one asset divided by the other (Coke/Pepsi); ratio rising means Coke outperforming, falling means underperforming.
- **Hedge ratio via market cap** [risk-management] — Don't trade 1:1 — hedge ratio = Market Cap B / Market Cap A; Pepsi $193B / Coke $345B = $0.56, so sell 56 cents of Pepsi per $1 of Coke. Math is same for $1k or $100M positions.
- **Neutralizing beta / market noise** [concept] — A properly hedged pair isolates you from overall market, economy, interest rates, and sector pressure, trading relative value with no equity beta.
- **Cross-asset pair application** [strategy] — Applies across any asset class: gold, silver, crude, natural gas.
- **Spread trading** [strategy] — He frames pair traders as professional spread traders; concept is easy, deciding what pairs to run is harder.

### 53. @bennnytrades — https://www.instagram.com/reel/DZ7ZdvjBFRW/ (posted 2026-06-23)

- **Virtual Private Server (VPS)** [tool-platform] — Necessity #3 for algo day traders: run algorithms 24/7 without logging into your PC; if home internet goes down or PC crashes, the strategy still trades on the server.
- **Custom backtesting engine** [tool-platform] — Necessity #2: build your own backtesting engine, typically in Python — faster, more transparent, more reliable than manual one-by-one backtesting, saving years.
- **Optimization engine** [tool-platform] — Recommended alongside the custom backtesting engine as your own engine rather than manual testing.
- **Equity protector** [risk-management] — Necessity #1, most overlooked: a third-party equity protector (not built into the strategy) acts as safety net cutting all trades no matter what if code bugs/malfunctions — e.g. strategy coded to lose only 20% could malfunction without it.
- **Daily loss limit** [risk-management] — Shown on screen ('What is a daily loss limit?') as the equity protector concept.

### 54. @nicholascrown — https://www.instagram.com/reel/DZ7YEYZCXQd/ (posted 2026-06-23)

- **Dr. Copper as risk canary** [market-structure] — Copper is a 'canary in the coal mine' for risk/economy because it lacks speculative retail flow.
- **Copper contract size / no physical ETF** [market-structure] — Copper contracts are prohibitively large and there's no physical ETF/ETP or vault mechanics like gold/silver, so less retail noise.
- **50-day moving average break** [indicator] — Copper just broke its 50-day moving average, triggering his stop-out.
- **Wide stops / stop-out discipline** [risk-management] — He set stops wide and felt comfortable, yet got stopped out; takes the timing seriously rather than dismissing it as noise.
- **VIX EQ minus VIX extremes** [indicator] — Extreme levels mean single-stock vol far exceeds index vol because people chase upside buying calls repeatedly, creating a fragile market that preceded three of the last three drawdowns.
- **Gold partial hedge** [risk-management] — The copper position was partially hedged by his gold position.
- **Signal convergence (semis selloff)** [concept] — Semiconductors selling off pre-market alongside copper/vol signals means all signals converging into Micron print.
- **Bear call spreads profit-taking** [strategy] — Taking profit at the open on a handful of bear call spreads held for weeks waiting for the last few cents to print.
- **Entering previously-too-risky positions after signal** [strategy] — The stop-out lets him enter positions that looked 'completely insane risky' yesterday more comfortably and clarifies how to play Micron cleaner; shuffling positions around.

### 55. @nicholascrown — https://www.instagram.com/reel/DZ5nEufElZ_/ (posted 2026-06-22)

- **War trade two-leg pattern** [strategy] — Every war trade since 2008 follows a basic two-leg structure; names leading leg one are opposite those leading leg two. Getting in is easier than getting out; a sloppy exit can give back a year of returns.
- **Short squeeze on exit** [market-structure] — The biggest place to get squeezed is on the way out.
- **Goldman prime book short exposure** [market-structure] — Pre-ceasefire Goldman's prime book hit ~12% short exposure, highest since pandemic and fastest selling pace in 13 years.
- **Relief headline short covering / forced unwind** [market-structure] — On the relief headline the most shorted names had to be covered; the semiconductor-led bounce was a forced unwind of hardest-hit names, not new leadership.
- **Worst headline fails to move market = leg one over** [concept] — After the US-Iran memorandum and Hormuz threat, the market faded the worst possible headline, signaling leg one completely over.
- **Leg two: crude selloff, bond curve repricing, multiple expansion** [strategy] — Leg two (started early June): crude sells off, front calendar spread collapses, rate-cut odds moved 30 points in a day; once crude breaks the bond curve reprices and expands equity multiples.
- **Rotation into rate-sensitive basket** [strategy] — Leg two runs on rate-sensitive names, not the squeeze leaders/semiconductors that just ran; his sheet's two columns (squeeze leaders vs most rate-sensitive) don't overlap. Desk positioned for rotation even as semis make highs; being early doesn't hurt, being late crushes returns.

### 56. @nicholascrown — https://www.instagram.com/reel/DZ03tdMDRUP/ (posted 2026-06-20)

- **Price action / candlestick limits** [concept] — He uses charts and intraday price action but not as 100% of information in the candlestick; 'there's life beyond the candlestick' vs finfluencer methods.
- **Always having a market bias** [psychology] — He always shows up with a bias/idea of what he'll do; price can change his mind, but immersing in a market with no edge subjects you to sub-50% hit rate.
- **World awareness / price doesn't make sense** [strategy] — Trading is awareness of what's happening in the world and when price makes or doesn't make sense; the trade is when something doesn't make sense, implying information you don't have. Trading news consensus is the opposite.
- **Positioning (unseen data)** [market-structure] — Beyond price and volume on screen, positioning is the stuff you can't see.
- **Commitments of Traders (COT)** [tool-platform] — Check COT reports to gauge positioning at pivot points.
- **Prime brokerage reports** [tool-platform] — Prime brokerage reports tell what hedge funds are long or short; used to spot where someone is getting squeezed or forced sellers (e.g. in gold).
- **Structuring risk with options / Greeks** [risk-management] — Use options to carve out specific risk; linear up/down trading buys risk you don't want — 'a bat to surgery instead of a scalpel', despite Greeks frustration.

### 57. @nicholascrown — https://www.instagram.com/reel/DZ1Ms5cCY07/ (posted 2026-06-20)

- **Breadth / opportunity surface** [concept] — Macro traders cover lots of ground to avoid overtrading a small area: number of things watched = number of real opportunities. Four indicators on a couple tickers yields 1-2 (caption) / 2-3 (voiceover) authentic trades a year.
- **Forcing trades / overtrading** [psychology] — Waiting 12 months for the next clean setup vs forcing trades that aren't there; most force it and lose money — called the number one reason traders lose.
- **Working-memory limit (4 items)** [psychology] — 1952 study said brain holds seven items; modern neuroscience revised to three or four, applying to retail and Wall Street PMs alike.
- **Coding / market-monitoring infrastructure** [tool-platform] — Modern PMs know how to code or hire someone to build infrastructure watching the entire market surface — thousands of relationships that can flip from noise to signal overnight.
- **Signal dashboard (~1,700 signals)** [tool-platform] — His dashboard tracks roughly 1,700 signals across technicals, pairs, and statistical relationships; Slack alert instantly when a multi-year regime breaks instead of reading a Goldman report three weeks later.
- **Cross-asset pairs** [strategy] — Listed as an opportunity surface for breadth.
- **Calendar spreads** [strategy] — Listed as an opportunity surface for breadth.
- **Breadth ratios** [indicator] — Listed as an opportunity surface for breadth.
- **Funding indicators** [indicator] — Listed as an opportunity surface for breadth; each surface is dormant until suddenly not.
- **Moving average and Bollinger Bands** [indicator] — Example of the few indicators on a couple tickers that only nail a few big trades a year.
- **More coverage = more setups = compounding** [concept] — More coverage means more trade setups and more compounding, so you never manufacture trades that aren't there.

### 58. @nickelninjatrades — https://www.instagram.com/reel/DZtl6BxIkSr/ (posted 2026-06-17)

- **Gamma exposure (GEX) strategy** [strategy] — His simple day-trading strategy revolves around gamma exposure; knowing gamma exposure, 0DTE, open interest, convexity, and delta-gamma Taylor expansion means 'almost zero competition'. Claimed $1,000 to over $29,000 trading options.
- **Zero DTE (0DTE) options** [concept] — Named among the concepts few traders understand.
- **Open interest data** [other] — Options positioning data underlying gamma levels; chart shows SPY option volume and open interest (10 DTE).
- **Convexity exposure** [indicator] — Named concept/chart shown alongside gamma exposure.
- **Delta-Gamma Taylor Expansion** [concept] — 'The quadratic math behind gamma curves', named as a key concept.
- **Rate of theta decay** [indicator] — Chart shown among his tools.
- **Price action and fair value gaps (critiqued)** [concept] — If you think price action and fair value gaps run the market 'you're totally cooked'; they create crowded trades.
- **Gamma heatmap (ITMatrixHQ.com)** [tool-platform] — Before every open, pull up a gamma heatmap on ITMatrixHQ.com (historical replay shown); largest gamma levels show where dealers are forced to buy/sell to hedge.
- **Dealer hedging levels as support/resistance/magnets** [market-structure] — Largest gamma levels become support, resistance, and magnet levels for the day, derived from actual options positioning rather than drawn lines.
- **Positive vs. negative gamma environment** [market-structure] — Positive gamma pins price to levels; negative gamma accelerates price through them.
- **Clean EMA stack confirmation** [indicator] — Confirmation 1 of 3: clean EMA stack.
- **Price flagging confirmation** [strategy] — Confirmation 2 of 3: price starting to flag.
- **Volume on the break confirmation** [indicator] — Confirmation 3 of 3: volume coming in on the break. All three present = take trade; one missing = skip. 'Reading the map and filtering', not predicting.

### 59. @nicholascrown — https://www.instagram.com/reel/DZthvSylHJg/ (posted 2026-06-17)

- **CTA systematic trend-following flow** [market-structure] — CTAs (commodity trading advisors) are systematic trend funds running mechanical models with rarely any human intervention; $360 billion of predictable flow moves crude, equities, bonds, dollar, and volatility.
- **CTA flip / synchronized signals** [market-structure] — They all use similar statistical/technical models, so when the category flips all funds join the trade at once — e.g. crude crossing the 50-day moving average gets AQR and Winton long simultaneously. Moves unrelated to data, Fed, or earnings.
- **50-day moving average CTA trigger example** [indicator] — Crude about to cross the 50-day moving average is his example of a signal flipping CTAs long together.
- **Riding CTA momentum / getting out of the way** [strategy] — Like surfing a wave, ride CTA flow momentum, or exit if your trade disagrees with their positioning; no Wall Street trader would dare fight it.
- **CTA model from academic research** [strategy] — He built his own CTA model using the same academic research from AQR, Moskowitz, and Faber that the biggest CTAs use, publishing it weekly.

### 60. @raycfu — https://www.instagram.com/reel/DZtUNy2vvy5/ (posted 2026-06-17)

- **Claude Fable trading bot** [tool-platform] — Bot built with Claude Fable allegedly makes $3,000/month trading five markets 24/7: Bitcoin, Nasdaq, oil, gold, S&P 500. Claude handles logic and updates.
- **15-minute mean reversion on indices** [strategy] — On S&P 500 and Nasdaq it runs mean reversion on 15-minute candles, catching the snap-back when price goes too far, where constant small opportunities exist.
- **1-hour momentum breakouts on Bitcoin** [strategy] — On Bitcoin it switches to momentum breakouts on the 1-hour chart.
- **4-hour trend following on gold and oil** [strategy] — Slower trend-following on 4-hour chart for gold/oil because commodities move in cleaner waves and intraday noise shouldn't affect trades.
- **Hard 1% stop-loss** [risk-management] — Every trade has a hard 1% stop loss with no exceptions — 'what keeps it from blowing up'.
- **Volatility-adjusted position sizing** [risk-management] — Position sizing adjusts automatically based on how volatile the market is that day so risk stays constant.
- **Correlation filter** [risk-management] — If Nasdaq and S&P are both already long, the bot won't pile into another risk-on trade and double exposure.
- **Claude Cowork daily reports** [tool-platform] — Sends two messages a day: morning market/positions summary and night portfolio performance/P&L.

### 61. @nicholascrown — https://www.instagram.com/reel/DZf0McPggM6/ (posted 2026-06-12)

- **Sympathy trade on mega-IPO** [strategy] — Sympathy trades have two phases with listing day as handoff; the real trade starts after the IPO, not on listing day.
- **Phase one: discretionary sector front-loading** [strategy] — Weeks before listing, discretionary money buys anything in the same sector: Zynga +10% in four sessions before Facebook's 2012 IPO; UFO space ETF +25% before SpaceX IPO.
- **Listing-day sector fade** [market-structure] — On listing day discretionary money sells the sector to fund/chase the IPO print while forced flows haven't started; UFO faded nearly 6% on day one, giving back sympathy gains.
- **Phase two: forced index flows / pro-rata selling** [market-structure] — Index funds run near zero cash, so adding a new constituent forces pro-rata selling across existing holdings — trades you can't opt out of. Tesla's 2020 index inclusion produced $80B forced buying; everyone else got sold.
- **Lagged index inclusion calendar / fast-track IPO** [market-structure] — NASDAQ/S&P run on lagged calendars; SpaceX fast-tracked: Vanguard VTI/VUG add Friday June 19 (five trading days), QQQ 10 trading days later, Russell 1000 in September.

### 62. @nicholascrown — https://www.instagram.com/reel/DZbcvMVgS0q/ (posted 2026-06-10)

- **Price as lagging indicator, positioning matters** [concept] — Price is a lagging indicator; positioning data is the layer that took years to learn and lets you operate like a hedge fund.
- **CFTC COT report** [tool-platform] — Published every Friday 3:30pm, free and public, covering $20 trillion in futures from ags to nat gas, crude, and E-mini S&P; tells whether a trade is getting crowded.
- **Prime brokerage data** [tool-platform] — The 'holy grail': tracks every financed hedge fund book — gross/net exposure, sector tilts, factor exposures/names. Actual granular data, not a survey; notes go to institutional clients and occasionally leak. Lets you spot short squeezes from a mile away.
- **Dealer gamma** [market-structure] — Options dealers hold the other side of institutional and retail trades; short gamma amplifies moves, long gamma suppresses them and acts like a magnet — positive gamma levels are actual support and resistance.
- **Composite positioning picture** [concept] — Combining COT, prime brokerage, and dealer gamma into a full composite picture of positioning to stay ahead of moves.

### 63. @angus.sewell — https://www.instagram.com/reel/DZXqKeWRfGJ/ (posted 2026-06-09)

- **AI stock-trading stack** [tool-platform] — Stack: brokerage account (money) + trading MCP bridge + AI agent brain + cron trigger; wiring it up is the easy part.
- **Trading MCP bridge** [tool-platform] — Connect one trading MCP so Claude trades in plain English; options shown plug into Claude, Cursor, or Codex, with Alpaca config example (claude_desktop_config.json).
- **Alpaca / Interactive Brokers brokerage bridge** [tool-platform] — Bridge options connecting the brokerage account (bank ACH) to the AI agent.
- **AI agent brain (Claude, Cursor, Codex, Cline)** [tool-platform] — Pick one AI agent as the brain of the bot.
- **Daily cron loop routine** [strategy] — Bot wakes 9:30am via cron, reads overnight news, scans portfolio and analyzes, decides buy/sell/hold, executes and logs — fully automated. System prompt: 'Every morning: read the news, then buy, sell or hold.'
- **STOCKBENCH LLM evaluation** [other] — Project evaluating LLM agents in realistic stock trading environments on S&P 500; leaderboard shows Kimi-K2 rank 1 with +1.9% final return and -11.8% max drawdown.
- **Blindfolded/anonymized LLM trading test** [concept] — Hiding company names made AI perform completely differently, showing it traded off famous names like Tesla memorized in training data ('hide the names, the genius dies'); arXiv paper 'Can Blindfolded LLMs Still Trade?'
- **AI money-printing bot scam skepticism** [psychology] — Sellers of money-printing AI bots pray you don't look at the data; the standard course setup is 'also a scam'.

### 64. @quant_kavin — https://www.instagram.com/reel/DZWAJExM-yY/ (posted 2026-06-08)

- **Event-day volatility arbitrage around Apple WWDC** [strategy] — Quant model looking for gaps in options prices when Apple hosts WWDC; dashboard titled 'AAPL WWDC 2024 - Event Day Volatility Arbitrage'.
- **Historical event-date data pull** [other] — Pull previous WWDC dates (2022, 2024 shown) and historical data to model the event.
- **Python quant stack: NumPy, pandas, SciPy, yfinance** [tool-platform] — Import libraries including Yahoo Finance/yfinance, NumPy and pandas (SciPy per narrative) to compute statistics.
- **Four moments of distribution** [indicator] — Compute mean, skew, volatility, and kurtosis of Apple returns.
- **Implied vs. realized move comparison** [indicator] — Charts compare implied vs realized price moves around WWDC.
- **Long at-the-money straddle** [strategy] — Execute an ATM straddle: call and put at the same strike price, making money regardless of direction the stock goes; profit diagram shown.
- **Short straddle P&L** [strategy] — Cumulative P&L chart for short straddles shown among the model visuals.
- **Kelly Criterion position sizing** [risk-management] — Kelly % = (bp - q) / b; determines position size from win rate and payoff ratio.
- **Matplotlib visualization / dashboard** [tool-platform] — Visualize results with Matplotlib to produce the dashboard.

### 65. @thepremieur — https://www.instagram.com/reel/DWz0sbcFKVE/ (posted 2026-04-06)

- **Claude-to-TradingView MCP connector** [tool-platform] — Claude is integrated into TradingView through MCP-style third-party connectors, letting the model control the desktop terminal directly — switching symbols and managing the chart without human clicks. It is explicitly not a native feature of either platform.
- **AI-generated Pine Script** [tool-platform] — Claude writes Pine Script in a code editor and resolves compile errors without human intervention, as shown in the demo where it generated a strategy and iterated on it.
- **AI indicator selection** [concept] — In the demo the AI selected which indicators to put on the chart itself as part of building the strategy.
- **AI backtesting iteration** [concept] — Claude iterated on backtesting results autonomously during the demo, refining the generated strategy based on the outcomes.
- **Live market scanning by AI** [concept] — The bridge lets Claude perform live market scanning in real time, per the caption and the on-screen overlay 'scan markets in real-time'.
- **AI-drawn chart levels** [concept] — Claude can draw levels on the chart directly through the terminal connection.
- **Replay mode control** [tool-platform] — Claude manages TradingView's replay controls to analyze historical data as part of the automated workflow.
- **Moving average / momentum ribbon** [indicator] — The chart shows a moving average ribbon, labeled on-screen as 'Claude's Live Momentum Ribbon', alongside an 'MCP Test Indicator'.
- **Agentic trading environment** [concept] — The reel frames this as a shift from AI as passive advisor to active operator: the LLM becomes the primary interface for the terminal and manages the tools used to find trades, automating the entire technical analysis workflow.

### 66. @softgirlnocode — https://www.instagram.com/reel/DWonhksgi0S/ (posted 2026-04-02)

- **Knowledge arbitrage** [strategy] — Spotting real-world behavior and sentiment shifts before they are widely recognized, understanding the secondary market impact, and buying or selling stocks ahead of the crowd. Attributed to an investor who allegedly turned $20K into $70M+ by paying attention to behavior, culture, and everyday signals.
- **Money Radar** [tool-platform] — A dashboard she built inside the Manus AI agent that pulls in her brokerage holdings and produces buy/sell recommendations, macro analysis, and new-opportunity flags to spot market opportunities early.
- **Manus AI agent** [tool-platform] — An agentic AI platform with browser control and web search that can take a goal, research across sources, organize information, and push work from insight to execution — described as an operator you delegate to rather than a tool you manage.
- **Secondary market impact analysis** [concept] — Manus pulls macro news from across the web and translates it into secondary market impact — what today's news means for current holdings.
- **Macro environment analysis** [concept] — The dashboard includes a macro section covering geopolitical, monetary policy, and trade policy forces; on-screen text says three converging forces are 'compressing multiples and rewarding defensives'.
- **Action signals** [concept] — The dashboard outputs graded signals per holding — Strong Buy NVDA, Buy WMT/GOOGL/GSM/GOOG/DOL, Hold PLTR/CRWV/ORCL, Sell AFRM, Strong Sell SNAP — with NVDA the strongest conviction buy and SNAP the clearest exit candidate.
- **Strategy clusters** [concept] — Holdings/opportunities are grouped into 'strategy clusters' in the Money Radar dashboard.
- **New opportunity watchlist** [concept] — Manus flags new opportunities she wouldn't have caught alone, e.g. surfacing North American fertilizer companies when natural gas prices spiked.
- **Catalyst / fair-value stock pick (MOS example)** [concept] — Mosaic (MOS) was surfaced at $27.50 vs a Morningstar $40 fair value (30%+ discount), with the catalyst that Middle East conflict disrupted 40% of global nitrogen exports.
- **Portfolio holdings extraction via browser control** [tool-platform] — Sharing her portfolio dashboard via Manus browser control automatically extracted her Wealthsimple holdings (tickers and values) into the dashboard.
- **Wealthsimple** [tool-platform] — The brokerage where her holdings sit, shown in the extraction message listing GSM, SNAP, AFRM, CRWV, XRP, DOL, WMT, BTC, SOL, ETH, GOOGL, NVDA, GOOG, ORCL, PLTR.

### 67. @trade.momentum — https://www.instagram.com/reel/DZBq17pRQuZ/ (posted 2026-05-31)

- **Small-cap momentum day trading** [strategy] — The creator says he has traded small cap stocks for 9+ years and runs a small-cap trading community called Momentum with 15,000+ students taught.
- **Public / Cash App / SoFi (noob-tier apps)** [tool-platform] — Beginners ('noobs', bottom 10th percentile) trade on Public, Cash App, and SoFi and may not even know what day trading is.
- **Robinhood** [tool-platform] — 'Know-it-alls' (bottom 25th percentile) still trade on Robinhood while thinking they know trading; advanced traders have left it, and professionals moved beyond it and Thinkorswim.
- **Yahoo Finance charting** [tool-platform] — Know-it-alls look at charts on Yahoo Finance and draw trendlines.
- **Trendlines** [concept] — Drawing trendlines on Yahoo Finance charts is presented as a hallmark of the know-it-all stage.
- **TradingView backtesting** [tool-platform] — 'Gurus' (50th percentile) waste weekends backtesting on TradingView trying to get their next funded account.
- **MACD** [indicator] — Gurus use MACD because 'some guy on YouTube told them to'.
- **RSI** [indicator] — Gurus use RSI because 'some guy on YouTube told them to'.
- **Funded account** [concept] — Gurus backtest on TradingView trying to get their next funded (prop) account.
- **Webull** [tool-platform] — Advanced traders (75th percentile) have left Robinhood and moved to Webull; professionals have since moved away from Webull.
- **Finviz screening** [tool-platform] — Advanced traders screen for stocks on Finviz to build a watchlist.
- **TraderVue trade journaling** [tool-platform] — Advanced traders journal their trades on TraderVue.
- **Thinkorswim** [tool-platform] — Named as a platform professionals have moved away from (narrative places it at the advanced stage).
- **TradeZero execution** [tool-platform] — Professionals (99th percentile) use TradeZero for much more precise execution and far more thorough data.
- **Trade Ideas scanner** [tool-platform] — Professionals scan for the most active stocks in the market every day in real time using Trade Ideas.
- **TC2000 screening** [tool-platform] — Professionals screen for stocks at night for their watchlist using TC2000.
- **DAS Trader** [tool-platform] — Named in the narrative summary as one of the advanced platforms professionals use.

### 68. @nicholascrown — https://www.instagram.com/reel/DY95OXoiQsQ/ (posted 2026-05-30)

- **Positioning data over price** [concept] — Core claim: price is a lagging indicator and positioning data is what really matters; mastering three positioning sources lets you 'operate like a hedge fund' and get ahead of every move.
- **CFTC COT (Commitment of Traders) report** [concept] — Published every Friday at 3:30 PM, free and public, covering $20 trillion in futures — agricultural commodities, natural gas, crude oil, metals, and the E-mini S&P. It tells you when a position is getting crowded or still has room to run.
- **Prime brokerage data** [concept] — Goldman Sachs prime brokerage data is called 'the holy grail': Goldman tracks every hedge fund book it finances, covering gross exposure, net exposure, and sector tilts. It goes to institutional clients and occasionally leaks.
- **Gross / net exposure and sector tilts** [concept] — The granular fields prime brokerage data reveals about hedge fund books — actual data, not a survey emailed to managers.
- **Crowded positioning** [concept] — COT data shows when a trade is getting crowded versus still having room to run.
- **Short squeeze spotting** [concept] — With several banks' prime brokerage data in hand, you can spot a short squeeze 'from a mile away'.
- **Dealer gamma** [market-structure] — Called the most important real-time data: options dealers hold the other side of every institutional and retail trade, so their hedging drives moves.
- **Short gamma amplification** [market-structure] — When dealers are short gamma, moves get exaggerated as dealers sell into a rally or keep selling into a falling market.
- **Long gamma suppression / magnet effect** [market-structure] — When dealers are long gamma, moves are suppressed and gamma buildup acts like a magnet as dealers buy dips and sell rallies; positive gamma levels are the actual support and resistance, not hand-drawn trend lines.
- **Hand-drawn trend lines (dismissed)** [concept] — Explicitly rejected as real support/resistance compared with positive gamma levels.
- **Composite positioning picture** [concept] — The three sources must be compiled together — in isolation they create noise; combined they give a composite picture of positioning.
- **Crown Macro Letter** [tool-platform] — His newsletter that rolls the positioning data (beyond the free CFTC data) into a composite; viewers comment 'LETTER' for the link.

### 69. @valuebyraph — https://www.instagram.com/reel/DYFTha7obdi/ (posted 2026-05-08)

- **Sunday-evening weekly portfolio review** [concept] — A 20-minute once-a-week routine of three checks, described as the same weekly review buy-side desks have run for decades, translated into three Claude prompts.
- **Claude Market Researcher plugin** [tool-platform] — Check 1, 'what did I miss this week?': drop your watchlist in and get every story, rating change, and filing in one summary (shown for NVDA, JPM, XOM).
- **Claude Equity Research plugin** [tool-platform] — Check 2, 'does my investment rationale still hold?': run it on top holdings (shown with Microsoft) to get a full research note in plain English covering what's working, risks, and whether the thesis holds.
- **Claude Earnings Reviewer plugin** [tool-platform] — Check 3, 'what changed at last earnings?': drop the earnings call transcript in (shown with Disney) and two hours of reading becomes a minutes-long summary.
- **Investment thesis check** [concept] — Regularly re-testing whether the original rationale for holding a stock still holds, rather than only checking price.
- **Anthropic financial services plugins** [tool-platform] — Anthropic released finance tools/plugins for Claude; the on-screen directory also lists Fund Admin, GL Reconciler, Investment Banking, and KYC Screener plugins.

### 70. @hooper.algo.fxx — https://www.instagram.com/reel/DYCamx_PM7k/ (posted 2026-05-07)

- **Three-step algo-building process (find, build, test)** [strategy] — His process: (1) find a strategy, (2) build it no-code, (3) backtest/forward test/optimize. Claims over 400% returned in the last 12 months, with a Darwinex screenshot showing 417.49% since inception.
- **Oxfordstrat.com research papers** [tool-platform] — Step 1 source one: oxfordstrat.com hosts hundreds of proven public-domain strategies from research papers to build from.
- **Market anomalies / random ideas as strategy source** [concept] — Step 1 source two: coming up with random ideas and anomalies in the market, building strategies and figuring out whether they work; learning what works and what doesn't, then molding them together.
- **FX Dreamer no-code builder** [tool-platform] — Step 2: block-based visual software to build rule-based systems without writing a single line of code; each block creates simple rules anyone can learn within a couple of days.
- **Rule-based systems** [concept] — Strategies are built as simple rule-based systems defined by flowchart blocks rather than discretionary decisions.
- **Backtesting** [concept] — Step 3 includes backtesting the strategy to verify it has a working edge; 'without this you have nothing'.
- **Forward testing** [concept] — Step 3 includes forward testing alongside backtesting to confirm the edge works live.
- **Strategy optimization** [concept] — Step 3 includes optimizing the strategy after back/forward testing to make sure it has a working edge.
- **Edge validation** [concept] — Testing is 'extremely important': a profitable edge should produce an equity curve like the one shown; without a verified edge you have nothing.
- **Darwinex / MT5 live account** [tool-platform] — Screenshot shows a live MT5 account on Darwinex trading forex, index, and commodity, 'handful of systems built in 2025, low risk', Darwinex Score 57.6.
- **95% VaR per month** [risk-management] — The Darwinex screenshot shows current risk as 95% VaR/month of 8.35%.

### 71. @aleksrosme — https://www.instagram.com/reel/DY1-4pqocwN/ (posted 2026-05-27)

- **Indicator-based trading (dismissed)** [concept] — Category #1 'guessers' rely on squiggly-line indicators; he says he'd never put risk on the table because an indicator with a '25% win rate on a good day' told him to.
- **EMA (Exponential Moving Average)** [indicator] — Named on-screen as a category #1 indicator alongside RSI.
- **RSI** [indicator] — Named on-screen as a category #1 indicator alongside EMA.
- **Price action / candlestick pattern trading (dismissed)** [strategy] — Category #2: technical analysts are 'trading blind' — you can't claim sellers are trapped or a reversal is coming just from candlesticks and random patterns with no long-term edge.
- **Evening Star pattern** [market-structure] — Listed on-screen among price-action reversal patterns.
- **Double Top pattern** [market-structure] — Listed on-screen among price-action reversal patterns.
- **Head and Shoulders pattern** [market-structure] — Listed on-screen among price-action reversal patterns.
- **Rising Wedge pattern** [market-structure] — Listed on-screen among price-action reversal patterns.
- **Double Bottom pattern** [market-structure] — Listed on-screen among price-action reversal patterns.
- **Inverse Head and Shoulders pattern** [market-structure] — Listed on-screen among price-action reversal patterns.
- **Falling Wedge pattern** [market-structure] — Listed on-screen among price-action reversal patterns.
- **Smart Money / ICT / SMC (dismissed)** [strategy] — Category #3: 'glazed price action analysis' with an 'I trade with the banks' mindset that makes sustained profitability harder.
- **Buy Side Liquidity / Sell Side Liquidity** [market-structure] — Listed on-screen under the Smart Money category.
- **Fair Value Gap** [market-structure] — Listed on-screen under the Smart Money category.
- **Orderflow** [strategy] — Category #4: one of the edges available to retail that can generate alpha over the long term, but it lacks structure and needs market hours to build a discretionary strategy around.
- **Optionsflow** [strategy] — Category #5: what elite orderflow traders use to enhance precision and add structure; combining optionsflow with orderflow gives 'the best edge available to retail'.
- **Gamma trading / GEX Daily Model** [concept] — On-screen references his YouTube video 'Trading with Gamma' and a 'GEX Daily Model' as the optionsflow implementation.
- **Alpha generation** [concept] — Orderflow is credited as a retail edge capable of generating alpha over a long-term period.

### 72. @slashdevhq — https://www.instagram.com/reel/DY5o6C0jrB3/ (posted 2026-05-28)

- **Multi-agent AI hedge fund** [concept] — A free open-source repo runs an entire hedge fund as coordinated teams of AI specialists that argue, debate, and cross-check each other, instead of one AI model making a guess.
- **Fundamentals Analyst agent** [concept] — Specialist agent that looks at financial reports.
- **Sentiment Analyst agent** [concept] — Specialist agent that reads social media and news; in the example it flags that earnings are coming up next week.
- **Technical Analyst agent** [concept] — Specialist agent that studies the charts; in the example it agrees with going long Tesla.
- **Researcher agent** [concept] — Specialist agent that compiles everything from the other analysts.
- **Trader agent** [concept] — Specialist agent that proposes positions, e.g. wanting to go long on Tesla.
- **Risk Manager agent** [risk-management] — Specialist agent that pushes back if the trade is too aggressive, e.g. saying the position size is too aggressive.
- **Consensus-required trade placement** [concept] — A trade is only placed after the agents reach complete consensus; the final decision factors in every angle after back-and-forth debate.
- **Position sizing pushback** [risk-management] — The Risk Manager specifically challenges position size as part of the debate before any trade.
- **Paper trading** [risk-management] — Explicit disclaimer: it is an open-source research framework, not financial advice — always paper trade and never risk real money.

### 73. @ayaantrades — https://www.instagram.com/reel/DYnJ68Girt9/ (posted 2026-05-21)

- **Weak signal extraction** [concept] — Real quantitative trading is 'all about the actual weak signals extraction and finding edge in the most abstract way', like a data scientist/actuary — not candlesticks or pivot zones.
- **Pivot zones / boxes on candlestick charts (dismissed)** [concept] — Fake quants post 'pivot zones' or boxes on a candlestick chart and call it trading like a quant.
- **ICT/SMC guru concepts (dismissed)** [strategy] — Two years ago gurus taught ICT/SMC; nobody believes them anymore and the same people now sell quant courses.
- **Volumetric order blocks** [market-structure] — Named as an ICT/SMC concept the old gurus talked about.
- **Fair value gaps** [market-structure] — Named as an ICT/SMC concept; on-screen shows 'WHAT IS FVG (FAIR VALUE GAP) IN TRADING?'
- **Mitigation blocks** [market-structure] — Named as an ICT/SMC concept; on-screen shows bullish and bearish mitigation block charts.
- **SMT divergences** [market-structure] — Named as an ICT/SMC concept; on-screen shows positive and negative correlation SMT divergence diagrams.
- **RSI crossover / RSI scalping strategy (dismissed)** [strategy] — Larpers took a random RSI crossover strategy, put it in TradingView over a one-month backtest, and sell it as their main strategy; on-screen shows 'RSI Trading Strategy 1 Minute Scalping Secret Strategy'.
- **Sharpe ratio** [concept] — Ask a supposed quant their Sharpe ratio; on-screen defines it as risk-adjusted performance vs a risk-free asset. Most larpers instead cite money made or win rate.
- **Win rate / money made as metrics (dismissed)** [concept] — Called 'the two most unimportant factors' compared with risk-adjusted measures like Sharpe.
- **Walk-forward validation** [concept] — Ask for proof of walk-forward validation (rolling out-of-sample); real quants do statistical validation instead of just finding a good backtest.
- **Overfitting to parameters** [concept] — Gurus find a good backtest and overfit to the parameters without real statistical validation.
- **Large sample size / hypothesis testing** [concept] — Real quant work is testing thousands of hypotheses over a really large sample size; on-screen: 'Ten trades tell you almost nothing... 30 trades: the bare minimum to start seeing patterns.'
- **Black-Scholes model** [concept] — On-screen shows the Black-Scholes call formula C = S0N(d1) - Ke^-rT N(d2) as an example of actual mathematical models real quants use.
- **Stochastic calculus** [concept] — On-screen shows an SDE (dSt = μSt dt + σSt dWt) and martingale expectation formulas as real quant math.
- **Python for quant work** [tool-platform] — Ask them what language they code in — if they can't answer they're larping; on-screen lists Python as the #1 programming language.
- **QuantCrawler** [tool-platform] — Shown on-screen as an example of the tools marketed by quant larpers.
- **Quant AI wrappers / algorithmic trading bots (dismissed)** [concept] — Larpers sell 'quant AI wrappers' and algorithmic trading bots as courses/products.
- **Gap types (exhaustion, measuring/runaway, common, breakaway)** [market-structure] — On-screen chart lists types of gaps: exhaustion gap, measuring or runaway gap, common gap, breakaway gap, plotted by price period and volume.

### 74. @slashdevhq — https://www.instagram.com/reel/DYlYsSdj5YW/ (posted 2026-05-20)

- **Fixed daily trading window** [strategy] — Claude's system trades only in a fixed window every day — it gets in, takes its profit, and gets out, and does not chase the market all day. The fixed morning window meant it had closed 3 hours before Friday's 4% crypto crash.
- **Morning scalp** [strategy] — The day's trade was 'nothing aggressive, just a quick morning scalp': buy the early pullback at $80,600 with a tight take-profit at $81,300; closed +$0.80 by late morning.
- **Buy-the-pullback entry** [strategy] — Bitcoin opened strong at $81,000 (up over 1% from Thursday, bullish morning) and Claude bought during the early pullback at $80,600.
- **Tight take-profit target** [risk-management] — A tight take-profit was set at $81,300 rather than holding for a bigger move; the trade was closed around $81,200 for a small win.
- **Not chasing / no greed discipline** [psychology] — The system doesn't get greedy, doesn't chase long, and doesn't try to catch every move — timing and discipline matter more than prediction.
- **Liquidation cascade** [market-structure] — The afternoon crash wiped out $800 million in liquidations as Bitcoin fell from $82,000 to $78,600 (-4%), altcoins dropped 5-8%, and stocks fell while oil pushed above $100.
- **Macro drivers (bond yields, inflation, Fed pricing)** [concept] — The selloff was driven by spiking bond yields and hot inflation data, with traders pricing in the possibility the Fed might raise rates again.
- **Track record keeping** [concept] — Series stats reported: $100 starting capital to $108.05 after seven days, six wins and one loss, 8% total return.

### 75. @barebone.ai — https://www.instagram.com/reel/DXeV3kQDRDZ/ (posted 2026-04-23)

- **Robinhood (C-tier)** [tool-platform] — Cheap and easy for beginners, but sells your trading data to hedge funds who trade against you; in 2021 it banned the buy button during GameStop to protect hedge funds.
- **Charles Schwab (A-tier)** [tool-platform] — Zero commission, solid research, reliable — a clean trustworthy brokerage for serious retail investors.
- **Chase brokerage (D-tier)** [tool-platform] — Only makes sense if you already bank with Chase; limited products, nothing special.
- **Interactive Brokers (S-tier)** [tool-platform] — What actual hedge funds use: lowest fees in the industry, access to markets worldwide, professional-grade tools, though the design is old.
- **eToro (C-tier)** [tool-platform] — Flashy platform with a big social community, built around hype rather than helping you actually invest.
- **Webull (B-tier)** [tool-platform] — Free solid charts, good for people who want to actually analyze trades; functional and no-nonsense.
- **Public.com (A-tier)** [tool-platform] — Doesn't sell your trading data to hedge funds, clean modern app, commission-free, built with the retail investor in mind.
- **Moomoo / Futu (B-tier)** [tool-platform] — Similar to Webull but with better onboarding offers; decent for active traders.
- **Trading 212 (B-tier)** [tool-platform] — Commission-free with a clean simple app, popular in the UK and Europe, less relevant for US investors.
- **Fidelity (S-tier)** [tool-platform] — Doesn't sell your data, no hidden fees, and in 80 years has never screwed over its users — one of the few brokerages you can actually trust.
- **Selling order flow / trading data to hedge funds** [market-structure] — Robinhood is criticized for selling trading data to hedge funds who trade against retail; Public and Fidelity are praised for not doing this.
- **Barebone Live Portfolio** [tool-platform] — New AI feature connecting to 20+ trading apps that monitors your portfolio live, flags hidden risks, and helps optimize positions — 'like having an actual Wall Street analyst working for you around the clock'. Founder quit Goldman Sachs to train the AI; 20 beta testers, 3 months free.
- **AI hidden-risk flagging / position optimization** [risk-management] — The AI systems monitor the portfolio live, flag hidden risks, and help optimize positions, closing the gap that brokerages only hold your money and don't think for you.

### 76. @lyd_chernyavskaya — https://www.instagram.com/reel/DYFiE7itEiK/ (posted 2026-05-08)

- **VIX decomposition** [concept] — Part 2 of decomposing the VIX into its components to find alpha; she spent hours going through all the components and upside convexity was the most successful signal so far.
- **Upside convexity signal** [indicator] — The strongest signal from the decomposition: when upside convexity rises because VIX strength is driven by demand for deep out-of-the-money calls rather than puts.
- **Deep OTM call demand vs put demand** [market-structure] — The key distinction is whether a VIX rise is driven by increased demand for deep out-of-the-money calls rather than puts.
- **Contrarian positioning thesis** [strategy] — When the VIX rises while the market falls on call demand, price action is bearish but the positioning underneath is bullish — a contrarian long setup.
- **Entry rule: long ES futures** [strategy] — Enter long ES futures when upside call demand exceeds downside put demand significantly, specifically when VIX rises by at least 1.5 points and SPX falls by at least 1.5%.
- **Backtest with Sharpe 1.19** [concept] — Backtested about 5 years with a Sharpe of 1.19, shown with and without beta overlay; she notes it isn't ideal yet and needs refining and further backtesting.
- **Beta overlay** [concept] — Results are shown both with and without a beta overlay on top of the signal.

### 77. @nicholascrown — https://www.instagram.com/reel/DYVHysKDVzu/ (posted 2026-05-14)

- **Positioning data over price** [concept] — Price is a lagging indicator and positioning is what really matters; three sources of positioning data let traders get ahead of every move and 'operate like a hedge fund'.
- **CFTC COT (Commitment of Traders) report** [concept] — Published every Friday at 3:30 PM, free and public, covering $20-23 trillion in futures from ags to nat gas, crude oil, metals, and E-mini S&P; tells you when a trade is getting crowded or still has room to run.
- **Prime brokerage data** [concept] — Goldman Sachs prime brokerage data is 'the holy grail': they track every hedge fund book they finance — gross exposure, net exposure, sector tilts, and even factor names. It goes to institutional clients and occasionally leaks.
- **Gross / net exposure, sector tilts, factor names** [concept] — The granular fields in prime brokerage data; it's actual data, not a survey emailed to hedge fund managers.
- **Crowded positioning** [concept] — COT tells you whether a trade is getting crowded or still has room to run.
- **Short squeeze spotting** [concept] — With prime brokerage data in hand you can spot short squeezes 'from a mile away'.
- **Dealer gamma** [market-structure] — Options dealers have the other side of every institutional and retail option trade, so dealer gamma positioning drives how moves behave.
- **Short gamma amplification** [market-structure] — When dealers are short gamma, moves can get amplified.
- **Long gamma suppression / magnet effect** [market-structure] — When dealers are long gamma, moves are suppressed and gamma acts like a magnet; positive gamma levels are the actual support and resistance in the market.
- **Composite positioning picture** [concept] — CFTC data you can pull yourself; everything else is rolled into his letter so you have a full composite picture of positioning.
- **Crown Macro Letter** [tool-platform] — His newsletter compiling the positioning data; viewers comment 'LETTER' for the link.

### 78. @themartinshurtleff — https://www.instagram.com/reel/DYP1pZAJntx/ (posted 2026-05-12)

- **Order flow based trading** [strategy] — His self-built crypto trading software is 'purely based around order flow' and is the only thing he uses to trade now.
- **Footprint charts** [tool-platform] — The platform includes footprint charts alongside candlestick charts.
- **Self-calibrating liquidation heatmaps** [indicator] — Liquidation heat maps that are self-calibrating on their back-end server; the trade shown was entered purely from the liquidation heat map.
- **Liquidation cluster wipeout entry** [strategy] — Massive liquidation clusters sat below price; when price came down and wiped out the last cluster, he entered his long — that was his only confluence on the test position.
- **Absorption on footprint chart** [market-structure] — After the clusters were wiped, 'a little bit of absorption' showed on the footprint chart before he entered the long.
- **Higher low pullback** [market-structure] — Price pulled back for a higher low after entry while the trade was up about 30%.
- **Take-profit (TP) target** [risk-management] — The trade ran to its TP, which was hit for a small gain on the test position, presented as proof of the heatmap's accuracy.
- **Small test position sizing** [risk-management] — Trading a test account with a little money / low size for testing purposes while validating the software.
- **Integrated trade execution** [tool-platform] — Trade execution is built into the terminal itself.
- **BTCUSDT perpetual futures** [concept] — Charts shown are BTCUSDT PERP; the long was up about 30% before TP hit.

### 79. @gigaqian — https://www.instagram.com/reel/DW5Ixu0DhiS/ (posted 2026-04-08)

- **Kronos AI market model** [tool-platform] — A free, lightweight AI model that predicts stock prices and allegedly outperforms the next best model by 93%; you can download and run it. It processes financial data as if it were a language it can learn and speak.
- **Market data as language / tokenization** [concept] — Kronos turns market data into tokens — strings of ones and negative ones (binary vectors) — so the model treats price data like language.
- **Binary spherical quantization (BSQ)** [concept] — Step one of the Kronos system (previous video): produces the binary-vector tokens; metaphorized as a GPS coordinate.
- **Residual quantization** [concept] — The 'secret sauce' that exponentially increases precision and shrinks memory usage in the model.
- **Hierarchical encoding (coarse vs fine tokens)** [concept] — Tokens split into a coarse token with big-picture information (e.g. recent uptrend) and a fine token with granular detail (e.g. a 3-cent retracement at 3:42 a.m.) — satellite view vs street view.
- **Signal vs noise separation** [concept] — Hierarchical encoding separates the signal (coarse trend) from the noise (fine volatility), which is how the model handles messy market data.
- **High-fidelity reconstruction / residual error** [concept] — The fine token only focuses on the residual — the leftover error from the coarse token — discarding some noise; the paper calls this high-fidelity reconstruction.

### 80. @not.a.lil.fish — https://www.instagram.com/reel/DYPlbf8NwhT/ (posted 2026-05-12)

- **Feeding strategy documents into Claude** [concept] — Step one: dump every bit of information into Claude — download PDFs of the strategy and YouTube transcripts of the strategy into the file explorer, then tell Claude Code to read the files and understand the strategy.
- **Claude Code as strategy engine** [tool-platform] — Claude Code reads the strategy files and runs the system on a Mac Mini that watches the charts and executes trades; monthly P/L of $1,427.27 shown on-screen.
- **Live chart data via Y Finance** [tool-platform] — Once Claude understands the strategy, hook it up to live chart information using Y Finance.
- **Connecting Claude to TradingView** [tool-platform] — Alternative live-data hookup: a YouTube tutorial by Lewis Jackson, 'How To Connect Claude to Trading View', is shown on-screen.
- **iMessage / Discord trade alerts** [tool-platform] — Final step: hook the system to a messaging system — he chose iMessage since it runs on his Mac Mini; Discord is another option to get messages sent directly to your phone.
- **Mac Mini always-on host** [tool-platform] — The system runs on a Mac Mini so it can watch charts and text him without him monitoring.
- **P/L calendar tracking** [concept] — A P/L calendar showing daily profit/loss figures is shown, with monthly P/L $1,427.27.

### 81. @falaktb — https://www.instagram.com/reel/DVWgUvhCP4e/ (posted 2026-03-01)

- **Breeden-Litzenberger extraction** [concept] — Taking the second derivative of call prices against the strike maps the exact risk-neutral probability density; the caption calls this the Breeden-Litzenberger extraction.
- **Risk-neutral probability density** [concept] — Derived by taking the second derivative of option price with respect to strike, then overlaying that density onto the chart (shown for Apple).
- **Option implied distribution / probability cone** [concept] — Implied volatility from all strikes and expirations is blended forward as a 3D probability cone; brighter zones mean the market prices more probability mass for price to land there by expiration.
- **Implied volatility across strikes and expirations** [concept] — Every option contract has implied volatility baked into it; taking it across all strikes and expirations builds the distribution.
- **Volatility skew asymmetry** [market-structure] — The skew isn't symmetrical and that's the whole point — Gaussian distributions are symmetrical, options markets aren't; normal markets don't skew.
- **Downside protection demand / tail risk pricing** [market-structure] — Demand for downside protection distorts the density because tail risk isn't priced evenly.
- **Institutional hedging footprint** [market-structure] — The distortion is 'the literal footprint of heavy institutional hedging'; positioning shows where institutional exposure is concentrated — stop guessing what smart money is doing.
- **Options chain as data source** [concept] — The options chain table of contracts across strikes/expirations is the raw input for the extraction.
- **Stochastic, continuously recalculated distribution** [concept] — Because price is stochastic, the distribution recalculates as new option contracts come in — it is not static.

### 82. @thewallstreetskinny — https://www.instagram.com/reel/DYPh1oDO--C/ (posted 2026-05-12)

- **10-year Treasury yield as baseline metric** [indicator] — The Fortress chief strategist's one number: where the 10-year yield is. Since no strategist can track every indicator worldwide, you need a single baseline to tie everything back to.
- **Yield as inflation expectations signal** [concept] — The 10-year yield tells you about inflation expectations.
- **Yield as cost of doing business / discount input** [concept] — The yield tells you the cost of doing business and feeds through almost every formula in your portfolio and every metric you evaluate.
- **Corporate decisions priced off the yield** [concept] — Corporations think about the 10-year constantly; it's at the back of their minds and where they price all their decisions, including what they'll buy next.

### 83. @aleksrosme — https://www.instagram.com/reel/DYPOE-4gxYs/ (posted 2026-05-12)

- **Options flow** [concept] — Knowing options flow (with the other listed concepts) means you 'basically have zero competition'; caption: 'Optionsflow >> ICT all day'.
- **0DTE options** [concept] — Zero-days-to-expiration options listed among the concepts elite traders know.
- **Implied volatility surface** [concept] — Listed verbally and shown as a chart among the visualizations.
- **Local volatility surface** [concept] — A 'Local Volatility Surface Plot' is one of the charts cycled on screen.
- **Net gamma exposure (Net GEX)** [market-structure] — Listed verbally; on-screen chart shows 'Net GEX All Expirations for SPX'.
- **Open interest** [indicator] — Listed verbally and shown as an open interest bar chart.
- **Vanna flow / SPX Vanna model** [market-structure] — Vanna Flow listed verbally; an 'SPX Vanna Model' chart is shown.
- **Monte Carlo simulation of stock paths** [concept] — A Monte Carlo simulation chart of stock paths is one of the visualizations shown.
- **Theta decay** [concept] — A theta decay curve is shown and labeled on-screen.
- **SPX resistance levels** [market-structure] — SPX price action with resistance levels is one of the charts shown.
- **FVG and order blocks (dismissed)** [market-structure] — If you still think FVG and order blocks run the market, 'you probably fucking cooked' — contrasted with options-flow concepts.
- **MenthorQ** [tool-platform] — menthorq.com is promoted on-screen as the source for these options-flow tools.

### 84. @quant_research_decoded — https://www.instagram.com/reel/DYM0lNVvyFY/ (posted 2026-05-11)

- **Volatility Sphere early warning signal** [indicator] — A wireframe sphere over a vol term-structure surface acts as an 'Ultimate Early Warning Signal'; it expands/contracts in sync with market moves and is slowed down during crashes for comparison against cumulative return since Dec 2006.
- **Vol term structure surface / volatility clusters** [concept] — The surface is a vol term-structure field where each peak is a weighted volatility cluster, height proportional to local return densities.
- **Backwardation (red sphere)** [market-structure] — When the sphere is red, the term structure has entered backwardation — short-term stress is outpricing long-run uncertainty and the cost of mean reversion is rising.
- **Contango (green sphere)** [market-structure] — When the sphere contracts and is green, the distribution is in contango — calm near-term, surface and sphere in agreement.
- **Cost of mean reversion** [concept] — In backwardation the cost of mean reversion rises, making fading moves more expensive.
- **Sphere overrides surface / regime collision** [concept] — The sphere overrides the surface because it doesn't care where the clusters are; when it expands past multiple peaks simultaneously, regimes are colliding. When small and green, the vol cluster is local and containable.
- **Bloomberg options flow data** [tool-platform] — The construction uses Bloomberg options flow data, per the caption disclaimer.
- **Signal-vs-future-price evaluation (no walkforward shown)** [concept] — No strategy walkforward is shown, partly so viewers compare behavior at each time t against what price did at t+1..t+n, and partly because it is still in use and has contributed nicely to performance.
- **Cumulative return crisis backtest** [concept] — Bottom panel shows cumulative return from Dec 2006 rising over 300% by 2025, with GFC, EU debt, Q4 2018/COVID, 2022 bear, and 2025 tariffs marked.

### 85. @valuebyraph — https://www.instagram.com/reel/DX_r9RpoMfk/ (posted 2026-05-06)

- **Anthropic finance agents for Claude** [tool-platform] — Anthropic dropped 10 new finance agents; three are highlighted as game-changers for everyday investors, collapsing the gap between retail and institutional investors (same data, workflow, speed).
- **Earnings reviewer agent** [tool-platform] — Paste in any earnings call and it tells you what management actually said and whether your reason for holding the stock still holds; shown producing a professional equity research earnings update.
- **Market researcher agent** [tool-platform] — Give it the stocks you own and it produces a daily brief on every news story, announcement, and analyst rating (shown for Apple, Tesla, Nvidia).
- **Model builder agent** [tool-platform] — Tell it any stock and it builds a full breakdown in Excel — what it could be worth, what it could grow into, and where the risks sit (shown running a DCF on Amazon).
- **DCF valuation** [concept] — The model builder runs a simple DCF model outputting valuation, growth scenarios, and risks in Excel.
- **3-statement financial model** [concept] — On-screen prompt asks to 'complete, populate and fill out 3-statement financial model'.
- **Other finance agent templates** [tool-platform] — On-screen list of the 10 templates also includes Pitch builder, Meeting preparer, KYC screener, Valuation reviewer, GL reconciler, Month-end closer, and Statement auditor.
- **Rating and price target output** [concept] — The earnings update example shows 'RATING: OVERWEIGHT, Price target: $198 (+9%)' for Apple.

### 86. @julias.algos — https://www.instagram.com/reel/DYOCsS0tU_k/ (posted 2026-05-11)

- **PPO-based adaptive trading strategy (research paper)** [strategy] — The paper implemented is 'An adaptive financial trading strategy based on proximal policy optimization and financial signal representation' from Engineering Applications of Artificial Intelligence.
- **Financial signal representation** [concept] — Half of the paper's method: representing financial signals as inputs to the PPO agent.
- **Codex AI coding agent** [tool-platform] — OpenAI's desktop AI coding agent that runs locally, understands the full codebase, and works across files, commands, and multi-step engineering workflows; she drops the raw PDF in and asks it to act like a quant researcher.
- **Paper-to-executable-strategy workflow** [concept] — Instead of hours of reading and decoding equations, Codex reads the methodology section, translates it into implementable Python code, and builds the entire workflow automatically — turning papers into executable strategies in minutes.
- **Reinforcement learning frameworks** [concept] — Normally implementation means stitching together signal processing libraries and reinforcement learning frameworks plus backtesting code.
- **Signal processing libraries** [concept] — Named as part of the manual implementation stack Codex replaces.
- **Quant Python stack (SciPy, NumPy, Matplotlib, Pandas, PyTorch, TensorFlow, Keras)** [tool-platform] — Libraries named in the narrative as what manual implementation would require.
- **Automated backtest and equity curve** [concept] — Codex ran the backtest and generated the charts/equity curve itself.
- **Strategy weakness flagging** [risk-management] — Codex flagged weaknesses such as inability to short and sensitivity to market regimes.

### 87. @quantvue.io — https://www.instagram.com/reel/DYLbrXWJZr-/ (posted 2026-05-10)

- **Edge decay when a strategy becomes public** [concept] — Anything an AI suggests is already being traded by everyone who asked the same question — 'the signal is dead before you even hit run'; a public strategy would already have been completely degraded.
- **Proprietary data as the real edge** [concept] — Real quant strategies are built on proprietary data nobody else has, not on $200 LLM subscriptions.
- **Market data cost** [concept] — Building a real algo requires tens of thousands of dollars in data; they've spent six figures / over $100,000 on data alone before writing strategy code.
- **LLM trained only on public data** [concept] — Claude/ChatGPT are trained on publicly available data, so they cannot invent a secret profitable strategy — everything they know already exists publicly.
- **John Carter strategy decay example** [concept] — John Carter gave away strategies in his earlier books and they stopped working about six months after publication.
- **Machine learning / neural nets buzzwords** [concept] — Mocked as buzzwords people insert when asking AI for an 'amazing AI-driven super machine learning neural nets strategy' that reads the market and makes a billion dollars.
- **High-frequency trading strategy (as AI request)** [concept] — Example of an unrealistic ask: 'Claude, make me a high frequency trading strategy' expecting it to make money.
- **Futures trading risk disclosure** [risk-management] — Caption carries a CFTC disclosure: futures trading involves substantial risk of loss, most day traders lose money, past performance is not indicative of future results.

### 88. @nicholascrown — https://www.instagram.com/reel/DYNLvgpkz1e/ (posted 2026-05-11)

- **Tactical summary (stocks and metals)** [concept] — The letter opens with a tactical summary of current positions/conditionals in stocks and metals; 'metals are ripping right now'.
- **Positioning breakdown (futures, options, prime brokerage)** [concept] — Weekly positioning breakdown across futures, options, and hedge fund prime brokerage data.
- **Gamma positioning for SPX support/resistance** [market-structure] — Gamma positioning is used to get key support and resistance levels in SPX.
- **Thematic smart money flow** [concept] — He sorts through 10,000 line items of flow to build thematic smart money flow; hint given: Micron (MU) call selling and metal activities.
- **Call selling as flow signal** [concept] — MU call selling is cited as an example of the flow themes spotted in the data.
- **Trade selection gauntlet** [concept] — Trades are put through 'an absolute gauntlet' and only the best ideas get published.
- **P&L transparency on active/closed trades** [concept] — After new trades, he reviews active and closed ones showing P&L, winners and losers — everything transparent.
- **Long-only model portfolios (IRA/401k)** [strategy] — The letter ends with updates to long-only portfolios for traders who still have an IRA or 401k.
- **Weekly letter cadence** [other] — The Crown Macro Letter drops every Monday at 5 AM Central.

### 89. @tpadumke — https://www.instagram.com/reel/DYBuKPizEzI/ (posted 2026-05-06)

- **Anthropic financial-services open-source repo** [tool-platform] — Apache-2.0 repo, 9.3K stars, free: ten agents mirroring what junior bankers and equity research associates deliver, replacing the junior finance analyst stack in Claude Code.
- **Finance slash commands** [tool-platform] — Slash commands inside Claude Code do the work: /dcf, /comps, /earnings, /pitch-page, /tear-sheet, /initiation-report, /price-target, /deal-memo, /portfolio-review.
- **DCF models in Excel** [concept] — Agents produce DCF models that render live in Excel.
- **Comps tables** [concept] — Agents produce comparable-companies tables.
- **Earnings summaries with variance flagged** [concept] — Agents produce earnings summaries with variance flagged.
- **KYC screens** [other] — Agents perform KYC screening as part of the analyst stack.
- **Deal memos** [concept] — Agents draft deal memos.
- **Valuation reviews** [concept] — Agents perform valuation reviews.
- **Statement audits / GL reconciliation / month-end close** [other] — Agents handle statement audits, GL reconciliation, and month-end close.
- **Vertical finance plugins** [tool-platform] — Plugins cover investment banking, equity research, private equity, wealth management, fund admin, financial analysis, and operations.
- **Draft-only compliance scope** [risk-management] — Agents draft analyst work product for human review — they do not execute trades, approve onboarding, post to the ledger, or issue investment recommendations; every output stages for sign-off.
- **AlphaSense cost comparison** [tool-platform] — The same drafting layer firms pay AlphaSense $40K-$60K per seat per year for.
- **PitchBook cost comparison** [tool-platform] — Screenshot shows PitchBook costing $30,000 per year as an example of expensive connectors.
- **SEC EDGAR MCP** [tool-platform] — Free MCP server suggested for public filings instead of paid connectors.
- **Finnhub free tier** [tool-platform] — Free tier suggested for fundamentals and real-time news.
- **FRED MCP** [tool-platform] — Free MCP suggested for economic data / rates.
- **Yahoo Finance MCPs** [tool-platform] — Free MCPs suggested for stock prices.

### 90. @nicholascrown — https://www.instagram.com/reel/DYBYXDdAmK6/ (posted 2026-05-06)

- **MACD (F-tier)** [indicator] — 'A lagging indicator of a lagging indicator' — by the time you get a crossover signal price has already moved; in the 2022 bear market MACD signals were late an average of 11 days.
- **Simple moving averages, 50/200-day (A-tier)** [indicator] — The 50 and 200-day SMAs matter because every institution — pension funds, CTAs, hedge funds — watches them; it works because everybody uses it, not fancy math.
- **Stochastics (D-tier)** [indicator] — 'MACD with even more noise': pins to the ceiling in trending markets, whipsaws in choppy markets; worked when humans traded, pointless now that 70% of trading is algo.
- **Fibonacci retracement (B-tier)** [indicator] — No economic reason it works; levels hold because enough people believe they will.
- **RSI (C-tier)** [indicator] — Just measures momentum; you can stay overbought or oversold for weeks — crude stayed overbought 34 consecutive sessions in 2022 while price climbed, so overbought is not a sell signal.
- **RSI divergence** [concept] — The only use he endorses for RSI is divergence; otherwise it's a coin toss.
- **Bollinger Bands (B-tier)** [indicator] — Measures volatility, not direction; tells you when to pay attention, but you need another signal.
- **Donchian Channels (A-tier)** [indicator] — Highest high and lowest low over 20 trading sessions; used for breakout systems — signals when price does something it hasn't done in 20 days. 'Simple is beautiful.'
- **Breakout systems** [strategy] — Donchian channels are the tool for breakout systems based on 20-day extremes.
- **Volume (S-tier)** [indicator] — The only indicator not derived from price — every other indicator repackages the same data. Volume shows conviction and occasionally inside positioning; following volume around Trump's posts would have caught moves before they happened.
- **Algo share of trading** [market-structure] — 70% of trading is now algo, which is why stochastics-era tools no longer work.

### 91. @upsideinvest.io — https://www.instagram.com/reel/DX_8T-nkY7-/ (posted 2026-05-06)

- **Semiannual vs quarterly earnings reporting** [concept] — The SEC advanced a White House-backed proposal to kill mandatory quarterly earnings and move US public companies to twice-a-year reporting, matching Europe's cadence — checkpoints drop from four a year to two.
- **Information asymmetry (retail vs funds)** [concept] — Retail holding single names flies blind for half the year while funds with private data pipelines are unaffected; companies get six months to sit on bad numbers.
- **Alternative data (credit card, satellite, shipping)** [concept] — Hedge funds buy private credit card data, satellite feeds, and shipping records, so less public reporting doesn't hurt them.
- **Volatility concentration on prints** [market-structure] — Less reporting doesn't mean less volatility — moves get twice as violent when six months of hidden misses come out in one print, with twice the surprise.
- **Short squeeze fuel** [market-structure] — Bigger disclosure gaps mean twice the short squeeze fuel when numbers finally drop.
- **ETFs vs single names under less disclosure** [risk-management] — ETFs just got relatively safer while retail holding a single name and waiting six months for clarity gets gutted.
- **Portfolio benchmarking vs other investors** [tool-platform] — Upside Invest lets you see what other investors are doing in real time and benchmark your portfolio against them.

### 92. @whymattrs — https://www.instagram.com/reel/DXc4HGjj9_4/ (posted 2026-04-22)

- **Dollar Cost Averaging (standard DCA)** [strategy] — Investing the exact same amount every month regardless of market conditions, e.g. $12,000/year as $1,000/month — the status quo he improves on.
- **Modified DCA (Double Down system)** [strategy] — Split the annual amount: park 25% as dry powder and automate the rest monthly, then deploy reserves at preset drawdown triggers from the 52-week high to avoid losing money buying dips that keep dipping.
- **Dry powder reserve (25%)** [risk-management] — 25% of the annual amount ($3,000 of $12,000) parked in a high-yield savings account or money-market ETF earning 2-4% interest while waiting.
- **HYSA / money-market ETFs (SGOV, CASH.TO)** [tool-platform] — Reserve vehicles named on-screen: HYSA or $CASH.TO (Canada) and $SGOV (US), earning 2-4% annually.
- **Automated monthly buy** [strategy] — The remaining $9,000 is divided by 12 for an automated $750 monthly buy into an ETF like QQQ, keeping you consistent.
- **52-week high drawdown triggers** [indicator] — Watch the 52-week high of the ETF you own (e.g. QQQ) and follow preset rules based on how far price has dropped from it.
- **Zone 1: normal volatility (10-15% drop, do nothing)** [strategy] — If it drops 10-15% from the 52-week high, do absolutely nothing and continue the $750 auto-buy.
- **Zone 2: correction territory (-20%, double down)** [strategy] — At a 20% drop, deploy an extra $750 from the reserve: $750 auto + $750 reserve = $1,500 invested that month.
- **Full market crash (-30%+, triple down)** [strategy] — At a 30%+ drop — a full-on market crash — deploy an extra $1,500 from reserves, tripling the normal buy to $2,250 for the month.
- **Generational buying opportunities** [concept] — 20-30% market dips are framed as generational buying opportunities, mapped against five bear markets on QQQ since 2008.
- **Emotion-free trigger system** [psychology] — Clear triggers remove emotion and guessing; automated buys keep you consistent and the cash reserve earns interest while waiting.
- **Modified DCA using the VIX** [strategy] — A more advanced variant he references: using the VIX indicator to time DCA deployments instead of/in addition to drawdown zones.

### 93. @nicholascrown — https://www.instagram.com/reel/DX-YF8yF416/ (posted 2026-05-05)

- **Breadth / market coverage as opportunity surface** [concept] — The number of things you watch is the number of real opportunities you get; each signal type is its own opportunity surface, dormant until it suddenly isn't. More coverage means never manufacturing trades that aren't there.
- **Overtrading a small area / forcing trades** [psychology] — Four indicators on a couple of tickers produces one or two authentic trades a year; most people force trades that aren't there instead of waiting twelve months, and lose money.
- **Cross-asset pairs** [strategy] — Named in the caption as one of the breadth signal types macro traders watch.
- **Calendar spreads** [strategy] — Named in the caption as one of the breadth signal types macro traders watch.
- **Breadth ratios** [indicator] — Named in the caption as one of the breadth signal types macro traders watch.
- **Funding indicators** [indicator] — Named in the caption as one of the breadth signal types macro traders watch.
- **Signal dashboard (~1,700 signals)** [tool-platform] — His dashboard tracks about 1,700 signals — technicals, statistical relationships, different pairs — because he couldn't cover enough of the market just watching screens. PMs spend months building dashboards or hire engineers to do it.
- **Statistical relationships / pairs signals** [concept] — The dashboard's signals include statistical relationships and pairs across thousands of markets and tens/hundreds of thousands of possible signals, any of which can flip on overnight.
- **Slack signal alerts** [tool-platform] — When a signal fires it drops into a Slack channel and notifies him immediately, so he sees signals early instead of reading about them in research three weeks later.
- **Working-memory limit (3-4 ideas)** [psychology] — A 1952 study said the brain holds seven ideas; modern neuroscience revised it to three or four — a ceiling that applies to every portfolio manager, hence the need for dashboards.
- **Two and twenty hedge fund fees** [concept] — One of three options for investors: build it yourself (months), pay a hedge fund 'two and twenty', or follow someone who has already done the build.
- **Compounding via more setups** [concept] — More coverage is more trade setups, and more setups is more compounding — how the best hedge funds outperform.

### 94. @hooper.algo.fxx — https://www.instagram.com/reel/DXwfkKqxvtG/ (posted 2026-04-30)

- **Harmonic patterns (D-tier)** [strategy] — Built over 20 variations and couldn't get a single one to work; doesn't think anyone is profitable with harmonic patterns.
- **Stochastic crossovers (C-tier)** [strategy] — A little better than harmonic patterns but not a great strategy on their own; when coupled with something else they add confluence.
- **Indicator-based strategies alone (weak)** [concept] — He doesn't like any indicator-based strategies on their own — they need to be coupled with something else for confluence.
- **ICT variation (B-tier)** [strategy] — Somewhat controversial B-tier: he built ICT variants and found somewhat of a statistical edge, but not statistically exceptional enough for A/S tier or to favor over other systems.
- **Silver bullet (ICT)** [strategy] — One of the ICT variations he built and tested.
- **Inverse fair value gaps** [market-structure] — One of the ICT variations he built and tested.
- **Asian Range Breakout (S-tier)** [strategy] — His top/'goated' system: the Asian session forms a consolidated range leading into a higher-volatility session like London, causing massive breakout moves — really profitable with a high strike rate.
- **Consolidation-to-breakout market cycles** [market-structure] — Markets move in cycles of consolidations then breakouts; coupling that with the Asian range into London volatility is the basis of the breakout system.
- **Dow Theory swing structure (A-tier)** [strategy] — Amazing strategy when it trends — you can bank nice profits scaling into moves — but you get wicked in and out constantly and take much larger drawdowns than necessary.
- **Drawdowns / getting wicked out** [risk-management] — Dow Theory swing structure's flaw: constant wick-ins/outs and larger-than-necessary drawdowns before the trend runs.
- **Scaling into trending moves** [strategy] — With Dow Theory structure, when it finally trends and runs you scale into the move for large profits.
- **Moving average crossovers (D-tier)** [strategy] — Don't work on their own as a strategy — 'complete garbage' standalone — but are a great filter.
- **Moving average as direction filter** [concept] — MAs are useful for filtering when you're going long vs short depending on your system, just not as the strategy itself.
- **Bollinger Band squeeze breakouts (B-tier)** [strategy] — A brand-new Bollinger Band squeeze breakout system he built has a really nice edge; B-tier pending forward-test results to decide if it moves up or down.
- **Forward testing before conclusions** [concept] — Wait for forward test results before reaching a solid conclusion on a system's tier.
- **Statistical edge evaluation** [concept] — Strategies are ranked by whether they show a statistical edge when built and tested as algorithms.

### 95. @jakebeau_ — https://www.instagram.com/reel/DXuCVITEZTd/ (posted 2026-04-29)

- **TimesFM (Google time-series foundation model)** [tool-platform] — Pre-trained decoder-only open-source foundation model for time-series forecasting (v2.5, Apache-2.0); shown predicting stock prices/S&P 500 as well as sleep/body weight, with history of 96 points in 3 input patches forecasting 1 output patch.
- **Zero/low-data forecasting with pre-trained models** [concept] — Claimed advantage is good predictions without needing a lot of user data to train, unlike LLMs/generative AI tools getting the attention.
- **Forecast confidence band (10-90% range)** [concept] — His Pomodoro demo forecasts next 7 days from last 90 days, shaded band showing 10-90% range, actual vs predicted.

### 96. @hooper.algo.fxx — https://www.instagram.com/reel/DXrQvB0EYz7/ (posted 2026-04-28)

- **OxfordStrat.com strategy library** [tool-platform] — Source of strategy/algorithm ideas; about 100 strategies on the page he shows, thousands exist overall.
- **Coding/testing many strategies to find edge** [strategy] — Job is to code strategies and find which are profitable 'out of the rough'; only way to know is build hundreds if not thousands of different strategies.
- **93% of strategies unprofitable / ~7 of 100 have edge** [concept] — From his algorithm-building experience, 93 of 100 strategies are unprofitable, leaving roughly 7 with an actual viable edge.
- **Research papers as strategy source** [other] — Opens by framing research papers and trading strategies as the idea pool whose profitability must be tested.

### 97. @thealphainsider — https://www.instagram.com/reel/DWrm-3qicPE/ (posted 2026-04-03)

- **AlphaInsider platform** [tool-platform] — Tracks trading strategies in real time via third-party data feeds so every trade on chart is independently verified, not a guru's demo account.
- **Copying TradingView strategy source code and backtesting** [strategy] — Some strategies link to source code on TradingView; grab/copy it and backtest on TradingView to see if strategy is any good before trading it.
- **Auto Trade / broker connection** [tool-platform] — Set alerts or click Auto Trade and connect a brokerage account (Hyperliquid shown) so trades are placed automatically whenever strategy fires on TradingView/AlphaInsider.
- **Custom allocation per strategy** [risk-management] — Set exactly how much of your trading account each strategy trades, building a personalized 'perfect trading bot'/portfolio of strategies.
- **Data-backed, emotionless automated trading** [psychology] — Caption pitches less guessing/blind trust and more data-backed traders trading without emotions.

### 98. @mar_antaya — https://www.instagram.com/reel/DXP5Ip6ic4Y/ (posted 2026-04-17)

- **Robin-Stocks API Library** [tool-platform] — Unofficial Robinhood API interface for stocks, options, crypto data in real time; good for beginners with Robinhood account, but no paper trading and breaks whenever Robinhood updates its app.
- **Alpaca Markets API** [tool-platform] — Highly recommended for learning algorithmic trading; paper trading accounts and free historical stock and crypto data, downside US equities only/no international markets.
- **Public.com API** [tool-platform] — Supports stocks, options, crypto and bonds, zero commissions and rebates on stock/ETF options contracts, clean documentation.
- **Paper trading before live** [risk-management] — She started paper trading her own strategies on Alpaca; Robin-Stocks lacks paper trading capability.
- **AI trading agent (Public)** [tool-platform] — Public launched AI agent mechanism; she's building her own AI agent inside Public by inputting strategy rather than coding agent herself.
- **Machine-learning models on financial API data** [concept] — APIs framed as ones she wishes she knew when starting to build ML models / robo-investor or trading algorithm.

### 99. @github_unpacked — https://www.instagram.com/reel/DXpKuMtj1f5/ (posted 2026-04-27)

- **TradingAgents multi-agent LLM framework** [tool-platform] — TauricResearch open-source framework simulating a trading firm with multiple specialized LLM agents instead of one model making every call; 53,000+ GitHub stars.
- **Analyst / researcher / trader / risk-management agent teams** [concept] — Separate analyst and researcher teams gather signals, debate interpretations, feed final trading decision through structured workflow; narrative adds trader and risk management agents.
- **Agentic decision pipeline prototyping** [concept] — Useful for researchers testing coordination patterns/agentic decision pipelines and teams prototyping AI-assisted trading systems; clean CLI/package layout for experiments/integration.
- **Persistence and recovery for long-running workflows** [other] — README documents persistence/recovery so longer-running workflows are part of design.

### 100. @nicholascrown — https://www.instagram.com/reel/DXfIvw4kuGN/ (posted 2026-04-23)

- **Delta (options Greek)** [concept] — Tells how much option moves for every $1 move in stock / 'where an option is going'; not static, changes as stock moves.
- **Gamma (options Greek)** [concept] — Rate of change of delta / 'how fast it'll get there'; highest near the money; usable even if not an options trader to find key levels instead of hunting charts.
- **Net dealer gamma exposure (long vs short gamma)** [market-structure] — All options positions across market add up to net gamma exposure held by dealers; that's what 'market is long/short gamma' means, visible in institutional flow data.
- **Long gamma: levels as magnets / pinning** [market-structure] — Long gamma levels act like magnets: price pins, support holds, resistance caps; example big long-gamma block below price acting as support.
- **Short gamma: level breaks and accelerating moves** [market-structure] — In short gamma same level can break and moves accelerate (example to downside).
- **Gamma levels as support/resistance** [strategy] — Read gamma to know which levels actually matter; he publishes key gamma levels in Crown Macro Letter every Monday morning.

### 101. @nicholascrown — https://www.instagram.com/reel/DXdHlbIDRFz/ (posted 2026-04-22)

- **Crude front calendar spread (front vs second month)** [indicator] — Refiners watch spread between front and second month futures, not front-month price on CNBC/Apple Stocks; tells what front price can't about physical barrels.
- **Calendar spread thresholds (±$1 / $3 / $8 / $16)** [concept] — Normal market spread ±$1, 12-year mean essentially zero; $3 = physical market tight, $8 = seriously wrong, $16 (recent) = full-blown calamity/countries worried about supply.
- **Spread priced by refiners/commercial hedgers at Cushing** [market-structure] — Caption says spread priced by refiners and commercial hedgers at Cushing, not speculators/ETF flows, so it turns before headlines; widened before Iran war announced.
- **Front-month price distortion by flows** [market-structure] — Front price pushed by CTAs, ETF rebalancers, macro tourists, blocked retail flows through USO; calendar spread smooths that out / cleaner signal.
- **Contango vs inversion / war premium** [concept] — Before Iraq invaded Kuwait 1990 curve sloped up in normal contango, then inverted with front at massive premium for five months; premium collapsed day Desert Storm began Jan 17 1991 at peak calamity, same pattern claimed now.
- **Spot moves on positioning, spreads move on barrel need** [concept] — Summary rule: spot price moves on positioning, spread moves on actual need for barrels.

### 102. @nicholascrown — https://www.instagram.com/reel/DXcYSAcihUS/ (posted 2026-04-22)

- **RSP/SPY ratio (equal-weight vs cap-weight)** [indicator] — Ratio he keeps on desk daily; broke multi-year trendline a few sessions ago signaling breadth collapsing and capital funneling into top of cap stack.
- **Diversification / broad exposure as losing trade** [concept] — Claims diversification is dead, market no longer rewarding broad exposure, funneling into fewer names; equal-weight RSP generated negative alpha in model.
- **Mag 7 trade too broad** [concept] — Old framing was Mag 7 (2025); now even Mag 7 too broad/uneven, leadership compressed one layer deeper.
- **AI physical bottlenecks tilt (memory, lithography, foundry)** [strategy] — Concentrate in physical bottlenecks/choke points every hyperscaler capex dollar must pass through; 8 names and optimal portfolio tilt in Crown Macro.
- **Historical analogs** [concept] — Layer 1 of three-layer analysis: patterns from history as guide.
- **Forward return tests** [concept] — Layer 2: quantitative analysis to forward-project returns.
- **Rebalance attribution** [concept] — Layer 3: test if rebalancing a given way would generate alpha.
- **Expected alpha claim (3.6% over SPY/cap-weight)** [concept] — Model shows bottleneck tilt generated 3.6% expected alpha over SPY/cap-weight in this regime.

### 103. @githubsignals — https://www.instagram.com/reel/DXXMszODBzq/ (posted 2026-04-20)

- **Fincept Terminal** [tool-platform] — Open-source native C++20 desktop financial terminal (v4/v4.0.2, Qt6 UI, embedded Python), Bloomberg-class, for equities/crypto/economic trends; 9k stars.
- **DCF models** [concept] — Caption/on-screen: building complex DCF models; CFA-level analytics includes DCF via embedded Python.
- **Portfolio optimization** [concept] — Listed under CFA-level analytics in terminal features.
- **Risk metrics VaR and Sharpe** [risk-management] — CFA-level analytics includes risk metrics (VaR, Sharpe).
- **Derivatives pricing / QuantLib suite** [tool-platform] — Derivatives pricing via embedded Python; QuantLib suite 18 modules — pricing, risk, stochastic, volatility, fixed income.
- **37 AI agents (Trader/Investor personas)** [tool-platform] — Agents across Trader/Investor (Buffett, Graham, Lynch, Munger, Klarman, Marks), Economic, Corporate Analysts; local LLM via Ollama, models Anthropic/Gemini/Grok/DeepSeek etc.
- **100+ data connectors** [other] — Polygon, Kraken, Yahoo Finance, FRED, IMF, World Bank, Alpha Vantage, Tiingo, IEX Cloud, DBnomics; alternative data e.g. Adaro market sentiment, crypto Kraken/HyperLiquid WebSocket.
- **Real-time trading / broker integrations** [tool-platform] — Superfeed live data; brokers Alpaca, Interactive Brokers, Tradier, TradeStation, Angel One, Saxo and others.
- **AI Quant Lab (ML, factor discovery, HFT, RL trading)** [concept] — ML models, factor discovery, HFT, reinforcement-learning trading listed as terminal feature.
- **Global intelligence / alternative data** [other] — Maritime tracking, geopolitical analysis, relationship mapping, satellite data.
- **Visual workflows / node editor + MCP** [tool-platform] — Node editor for automation pipelines, MCP tool integration; Equity Research/Portfolio/News panels.

### 104. @gigaqian — https://www.instagram.com/reel/DWz7VPXjr5V/ (posted 2026-04-06)

- **Kronos financial foundation model** [tool-platform] — Specialized open-source Chinese model designed to speak language of market data, recognize patterns across assets/timeframes; Kronos-small 4M and base 46M open source, large 499M not.
- **Pre-training on 12 billion crypto K-lines/candlesticks** [concept] — Built specifically for financial markets pre-trained on 12B crypto candlestick lines; claimed to beat TimesFM by over 93% on financial tasks.
- **TimesFM 2.5 for stock prediction** [tool-platform] — Google time-series model 200M+ parameters, 400B training points; good at some tasks but general models awful at stock market, fine-tuned version barely beat simplest autoregressive model.
- **Zero-shot forecasting race (Chronos, Moirai, TinyTimeMixers)** [concept] — Zero-shot = predicting never-before-seen time series without retraining; Amazon Chronos, Salesforce Moirai (best at economic forecasting), IBM TinyTimeMixers; all awful at stocks.
- **Autoregressive model baseline** [concept] — Fine-tuned TimesFM study barely inched ahead of simplest autoregressive model — 'trash' for stock prediction.
- **Portfolio optimization and risk management still required** [risk-management] — Narrative notes Kronos still requires proper portfolio optimization and risk management; creator hadn't used it yet.

### 105. @macro_quant_rick — https://www.instagram.com/reel/DXExS5MskBo/ (posted 2026-04-13)

- **SciSpace paper search** [tool-platform] — scispace.com, an LLM to look for papers, for easy alpha research; find relevant hopefully non-paywalled academic papers.
- **RAG over 5-10 papers in Claude/cloud AI** [concept] — Upload 5-10 papers on same topic to Claude, retrieval-augmented generation, meta-prompt to find similarities, limitations, compare abstracts, formulate long study document.
- **Combining papers to extract unique alpha** [strategy] — Combining papers means near no one has same synthesis; easy way to extract own alpha from public research by capable authors, cut noise/bad papers, make informed modeling choices.
- **Hidden Markov models (example topic)** [concept] — Example same-topic paper cluster: hidden Markov model on real estate.
- **'Golden age for easy alpha'** [concept] — Claim current tools make extracting alpha from public research unusually easy.

### 106. @macro_quant_rick — https://www.instagram.com/reel/DW1T7zmslre/ (posted 2026-04-07)

- **GDELT Project global news/event data** [other] — Open data monitoring global news in 100+ languages, millions of articles, updates ~every 15 minutes, archive billions of articles; near real-time pulse of narratives/conflicts/sentiment.
- **Media tone / emotion scoring (anxiety, hostility, confidence)** [indicator] — Each article scored across dimensions like anxiety, hostility, confidence for quantified media tone.
- **Goldstein Scale** [indicator] — Metric estimating how cooperative vs conflict-driven an event is, potential to destabilize or calm global systems.
- **Narrative tone as macro early warning** [concept] — Structured news output vs noisy social sentiment; shifts in narrative tone can precede economic/political/market movements, valuable for macro analysis.
- **Google BigQuery querying GDELT** [tool-platform] — Dataset freely accessible/queryable through Google BigQuery to explore trends at scale.
- **FinBERT financial NLP on GDELT** [tool-platform] — Apply financial NLP tools like FinBERT to refine data for market sentiment tracking.
- **GDELT limitations (bias, uneven coverage, noise)** [concept] — Caption warns media bias, uneven coverage, inherent noise.

### 107. @joshuaaalampour — https://www.instagram.com/reel/DWNCQOgs0eL/ (posted 2026-03-22)

- **ORIA (Orthogonal Risk Integrated Alpha)** [strategy] — His original quant architecture built over ~1 year; caption claims $8.3k live over 3 months from $100k start, beating SPY by over 11%.
- **Ensemble of strategy sleeves vs single signal** [concept] — Not one strategy but ensemble interacting intelligently; single decent signal can be too correlated, concentrated, structurally fragile.
- **Five-layer architecture: Strategies → Orthogonalization → Allocator → Risk → Execution** [concept] — Flowchart layers in that order; each sleeve produces raw desired book, stacked together into vector V_t.
- **Orthogonalization / stripping common factor exposure** [risk-management] — Project each raw strategy into factor-neutral version, decorrelate in risk metric, remove cross-sleeve overlap before allocation so same risk isn't double-counted.
- **Factor-neutrality constraint F_t^T u = 0** [risk-management] — Optimization argmin ½(u-u_t)^T Ω_t (u-u_t) subject to factor exposure zero; Ω is risk metric measuring distance from raw book.
- **Deduplicate risk before capital allocation** [risk-management] — Formalizes 'don't put all eggs in one basket'; orthogonalization is not deciding money per strategy, allocator does that after.

### 108. @finance_with_tihon — https://www.instagram.com/reel/DW35m1RObQE/ (posted 2026-04-08)

- **VIX for market fear** [indicator] — Watch VIX to track fear in market.
- **WTI & Brent for oil** [indicator] — Watch WTI and Brent to track oil.
- **PMI for economic growth** [indicator] — Watch PMI to track economic growth.
- **10Y-2Y spread / 10-year spread for recessions** [indicator] — Watch ten-year (minus two-year) spread / yield curve to track recessions.
- **S&P 500 for US stocks** [indicator] — Watch S&P 500 to track US stocks.
- **NASDAQ for technology** [indicator] — Watch NASDAQ to track technology.
- **CPI for inflation** [indicator] — Watch CPI to track inflation.
- **10-year Treasury for interest rates** [indicator] — Watch 10-year Treasury to track interest rates.
- **DXY for the dollar** [indicator] — Watch DXY to track dollar.
- **Baltic Dry Index (BDI) for global trade** [indicator] — Watch Baltic Dry Index to track global trade.

### 109. @gigaqian — https://www.instagram.com/reel/DW-TOhIDgjh/ (posted 2026-04-10)

- **Kronos zero-shot automated trading system** [tool-platform] — Chinese open-source AI model he personally uses; zero-shot handles markets never seen, not train-then-unleash; build automated system with zero experience using LLM help.
- **Kronos better with volatility → risk management & options pricing** [risk-management] — Claimed better than other models with volatility, good at risk management and options pricing.
- **Synthetic data generation for strategy testing** [concept] — Excels at generating synthetic data so you can test strategies.
- **Paper trade first rule** [risk-management] — Always paper trade strategies first; don't test idea with real money.
- **LLM-assisted build workflow (Claude artifacts/tarballs)** [tool-platform] — Discuss project with top-tier LLM (Claude), generate tarball artifact, extract, virtual environment, install dependencies (huggingface_hub, torch), clean .env, clone shiyu-coder/Kronos, backtest and deploy.

### 110. @gigaqian — https://www.instagram.com/reel/DW2hy6EDqt-/ (posted 2026-04-07)

- **Kronos foundation model for language of financial markets** [tool-platform] — Tsinghua PhD student (Su Yu/Shi Coder) paper 'Kronos: A Foundation Model for the Language of Financial Markets'; predicts stocks, crypto etc., free/open.
- **Tokenizing K-lines (OHLC + volume)** [concept] — Candlesticks open/high/low/close plus volume converted to tokens like words in language model; five-step architecture input/output plus three middle tokenization steps.
- **Discrete tokens via binary spherical quantization** [concept] — Prices are continuous decimals but need discrete tokens; binary spherical quantization instead of continuous values captures market structure better (penny stocks vs Berkshire Hathaway analogy).
- **Time series definition** [concept] — Sequence of data points at successive intervals, like heart rate or stock chart.
- **Implementing Kronos in own strategies** [strategy] — Creator says he implemented Kronos in his own trading strategies.

### 111. @girsta — https://www.instagram.com/reel/DWpIKZ-htUT/ (posted 2026-04-02)

- **Claude wired into TradingView via MCP-style connectors** [tool-platform] — Custom integration layer (not native Claude/TradingView feature) letting Claude control desktop terminal, switch symbols, write Pine Script, react to compile errors without manual clicking.
- **AI generating/backtesting/iterating TradingView strategy** [strategy] — March demo: Claude choosing indicators, generating strategy, adding to TradingView, backtesting, iterating settings from terminal.
- **Market scanning, level drawing, replay controls via Claude** [tool-platform] — Separate public posts describe same setup including market scanning, level drawing, replay controls; Claude can operate TradingView workflows live with right bridge.

### 112. @nicholascrown — https://www.instagram.com/reel/DWts0pUjUFx/ (posted 2026-04-04)

- **MACD (F tier)** [indicator] — Lagging indicator of lagging indicator; by crossover price already moved, late average 11 days in 2022 bear market.
- **Simple moving averages 50/200-day (A tier)** [indicator] — Matter because every institution watches them — pension funds, CTAs, hedge funds; works because everybody uses it, not fancy math.
- **Stochastics (D tier)** [indicator] — MACD with even more noise; pins to ceiling in trends, whipsaws in choppy markets; worked in pit era, now 70% trading is algo.
- **Fibonacci retracement (B tier)** [indicator] — No economic reason Fib works; levels hold because enough people believe they will.
- **RSI (C tier) and divergence-only use** [indicator] — Measures momentum but can stay overbought/oversold weeks — crude overbought 34 consecutive sessions in 2022 while climbing, so overbought isn't sell signal; in-house only for divergence, otherwise coin toss.
- **Bollinger Bands (B tier)** [indicator] — Measure volatility not direction; tells when to pay attention, need another signal.
- **Donchian Channels 20-session (A tier)** [indicator] — Highest high/lowest low over 20 trading sessions; use for breakout systems, signals price doing something not done in 20 days.
- **Volume (S tier)** [indicator] — Only indicator not derived from price, others repackage same data; shows conviction and occasionally inside positioning, 'worth its weight in gold'; volume followers of Trump posts caught moves early.

### 113. @mirkovicdev — https://www.instagram.com/reel/DVGgLQpCFi8/ (posted 2026-02-23)

- **MASTER market-guided stock transformer** [tool-platform] — Shanghai Jiao Tong University AAAI-2024 paper, open-source code; stock transformer/ranking model that rewires itself based on market conditions, beat every published/tested method.
- **Regime-adaptive attention: calm vs volatility** [concept] — Calm market focuses on individual stocks; volatility spikes shift to cross-stock correlations; 'knows when correlations are about to break'.
- **Chinese quant fund performance (High-Flyer 57%)** [other] — Zhejiang High-Flyer (DeepSeek founder Liang Wenfeng) 57% gain 2023, claims 57%/73% returns double Western funds.

### 114. @nicholascrown — https://www.instagram.com/reel/DWkSMuijQvq/ (posted 2026-03-31)

- **Quarter-end pension rebalancing flows** [market-structure] — Pensions/sovereign/target-date funds must rebalance to target weights last trading day each quarter (~90 days); Goldman estimated $19B forced pension buying, 89th percentile, model based on $20T governed assets.
- **CTA trend-following / momentum positioning exhaustion** [market-structure] — CTAs sold $190B in 30 sessions, net short $50B international equities, exhausted and short-covering, so biggest selling source looked like new bid.
- **Window dressing** [market-structure] — Fund managers dump losers and buy winners at quarter-end (Mar 31) so investors don't see how much they missed move; buying ended at close.
- **Positioning/flows vs headline narrative** [concept] — Rally 20% headline 80% positioning; 'planned' not predicted, calendar event not trend shift/geopolitics (Iran peace talks).

### 115. @mirkovicdev — https://www.instagram.com/reel/DWER2wEiCIt/ (posted 2026-03-19)

- **Relativistic Black-Scholes model** [concept] — Rebuilds Black-Scholes with Einstein relativity instead of normal price assumptions, naturally allowing extreme moves and fat tails.
- **FCUC / volatility as chaotic fractal system** [concept] — Volatility isn't random, behaves like chaotic fractal/turbulence in physics; markets unstable but structured/predictable.
- **Testosterone and trading behavior** [psychology] — Experiments measuring/manipulating hormone levels: higher testosterone leads to more risk-taking/aggressive trading; PnL may depend on biology.
- **Mean-field game theory market model** [concept] — Market as game with infinitely many traders with different beliefs interacting simultaneously, solve equilibrium via mean-field game theory; one massive strategic system.
- **Regression / time series / ML as baseline quant** [concept] — Caption frames most people think quant is regression models, time series, maybe ML, deeper gets weird.

### 116. @nicholascrown — https://www.instagram.com/reel/DWXDMV3j-tJ/ (posted 2026-03-26)

- **Boglehead index investing (F tier)** [strategy] — Called fetish for Jack Bogle, great marketing not investment strategy, for people refusing to understand investing.
- **Trend following (A tier)** [strategy] — One of best institutional strategies doable from living room, statistically among best, performs well in chaotic wartime environments.
- **60/40 portfolio (C tier)** [strategy] — What lazy advisor puts you in.
- **Volatility arbitrage / Vol Arb (A tier)** [strategy] — Don't attempt without physics degree and rack of servers.
- **Buy and hold (D tier)** [strategy] — Accept all volatility until need money; lazy, shortsighted, 'retirement widowmaker'.
- **Basis trade versus futures (A tier)** [strategy] — Hedge versus futures, huge hedge funds do it, lots of money to make and lose if screw up; he did it for a while.
- **Value investing (B tier)** [strategy] — Serious discipline, nobody gets it right, need patience holding losing positions long time, most lack guts; Buffett example.
- **Statistical arbitrage / pairs trading / mean reversion (A tier)** [strategy] — Pairs trading mean reversion, pure math no opinions, outcome Rolls Royce or Camry depending skill.
- **Global macro (S tier)** [strategy] — Pick big themes — rates, commodities, stocks, currencies — not ticks; realizing news before news, 'Warren Buffett of investors / boss mode'.

### 117. @nicholascrown — https://www.instagram.com/reel/DWNBJ_PBKFJ/ (posted 2026-03-22)

- **Call spread / vertical spread (defined risk)** [strategy] — Buy $100/$110 call sell $120 call on crude to participate 100-120; safer than underlying because max risk is premium paid, vs owning downside to zero/negative as crude once did.
- **CL options contract size math (1,000 barrels)** [concept] — Quote per barrel but contract controls 1,000 barrels: 0.74 debit=$740, 1.00=$1,000, 0.10=$100, 0.01=$10.
- **Options chain bid/ask and executing at mid** [concept] — Chain shows strikes/expiry, bid 0.22 ask 1.25; pro tip execute at mid/mid-market; buy far-out expiry to give time.
- **Options as risk-management tool** [risk-management] — Avoiding options from not understanding is worst; among most powerful risk management tools, defined risk vs unlimited downside of underlying.

### 118. @researchingai — https://www.instagram.com/reel/DVwTluvDKxi/ (posted 2026-03-11)

- **Autonomous AI agents trading Polymarket ($1,000, 48h)** [strategy] — Two agents deployed on Polymarket $1,000 each, 48-hour no-human-intervention mandate; results claimed starkly different by model architecture.
- **Claude-powered agent high-frequency trading claim** [other] — Claimed 5,200+ trades, 1,320% return ($14,200 total), self-funding API costs.
- **OpenClaw agent drawdown claim** [risk-management] — Claimed fewer than 200 trades, 94% drawdown, capital depleted before 48h; AI edge not universal, depends on intelligence driving strategy.

### 119. @slashdevhq — https://www.instagram.com/reel/DV9vPmHkcpo/ (posted 2026-03-16)

- **Multi-agent AI trading team 24/7** [tool-platform] — GitHub army of specialized agents trading markets autonomously around clock, collaborating real time, not single bot.
- **Strategy agent finds opportunities** [concept] — Strategy agent identifies/finds opportunities.
- **Risk agent position sizing** [risk-management] — Risk agent manages position size/decides position sizing.
- **Sentiment agent news/social signals** [concept] — Sentiment agent scans news and social signals.
- **Whale tracker big wallets** [concept] — Whale tracker monitors big wallets.
- **Arbitrage agent price gaps** [strategy] — Arbitrage agent spots/watches price gaps across markets.
- **Compliance agent legal lines** [other] — Compliance agent makes sure nothing crosses legal lines (voiceover only).

### 120. @mar_antaya — https://www.instagram.com/reel/DWKx-SUCJ9I/ (posted 2026-03-21)

- **KX/NVIDIA AI Trader Agent** [tool-platform] — One of three production agents from KX GTC session 'From Signal to Strategy'; trader agent built by funds.
- **AI Research Assistant/Agent** [tool-platform] — Second KX/NVIDIA agent for research.
- **AI Alpha Agent / alpha-generating agent** [strategy] — Small ~5-person fund goes from ~2 new strategies/year to 200+ strategy candidates/year, estimated $25M+ incremental revenue in narrative.
- **Open-sourced quant infra on GitHub** [tool-platform] — Infrastructure open sourced on GitHub to build smaller-scale versions for quant finance/financial engineering.

### 121. @mar_antaya — https://www.instagram.com/reel/DWLE4F5CIUd/ (posted 2026-03-21)

- **NVIDIA Quantitative Portfolio Optimization Blueprint** [tool-platform] — github.com/NVIDIA-AI-Blueprints/quantitative-portfolio-optimization; full pipeline market data → return scenarios → solve portfolio optimization in one workflow, optimize/backtest portfolios real time.
- **GPU-accelerated risk modeling (overnight to seconds)** [risk-management] — Accelerated pipeline makes risk modeling that took overnight run in seconds.
- **Kx AI Model Distillation for Financial Data** [tool-platform] — KxSystems nvidia-kx-samples; large expensive LLM enriched with news + real-time market context trains smaller cheaper efficient model that gets smarter/cheaper over time.
- **Kx time-series database** [other] — Company behind time-series database top trading firms/hedge funds leveraged for years.

### 122. @nicholascrown — https://www.instagram.com/reel/DWPUOmVh8qy/ (posted 2026-03-23)

- **Headline algo trading / sentiment-library parsing** [market-structure] — Algos parsed Trump Iran post in 50ms, parse syntax matched to sentiment library and fire orders before human reads first word; captured both up and down move, 236 points round-tripped in ES.
- **Citadel Securities volume share** [market-structure] — Citadel Securities touches ~35% of US equity volume daily.
- **VIX ~26, 40% above long-term average = reversal speed** [indicator] — VIX measures speed of reversals; elevated headline-driven implied vol makes short-term action non-directional/statistically random.
- **1-3 day holding window inside noise** [concept] — 1-3 day window trends non-existent, win rate worse than coin toss on 1-minute backtest in this regime.
- **2-4 week window / 60% directional hit rate** [strategy] — Stretch to 2-4 weeks math inverts; at 4 weeks S&P directional hit rate climbs to ~60%; human institutions shifted, remaining human asymmetry is time, speed now weapon against retail.

### 123. @shadow_investments — https://www.instagram.com/reel/DWFpoPVEY7d/ (posted 2026-03-19)

- **Covered calls** [strategy] — Selling covered calls for income; only sell when company overvalued, not at fair value; part of >$7,000 in 7 months alongside cash-secured puts while working 9-5.
- **Cash-secured puts** [strategy] — Sell cash-secured puts when undervalued, not at fair value.
- **Zero-fee options brokerage** [tool-platform] — Using brokers with fees was regret; no reason to pay option fees, switching earlier would have saved $500.
- **Concentrate on few well-known stocks** [strategy] — Only trade few companies know very well (his: Blackstone and SoFi) easier to track and be profitable.
- **Roll options before expiration / premium decay** [concept] — Never let options expire; last 1-2 days little premium decay/money, roll forward to future expiration for higher throughput.
- **Patience / valuation timing for option selling** [psychology] — Know when not to sell; patience, fair value makes no sense to sell.

### 124. @realrobertgutierrez — https://www.instagram.com/reel/DV9CufmkZPy/ (posted 2026-03-16)

- **KAIRO signal-scanning system (1M signals/night)** [tool-platform] — Scans 1 million signals nightly — breaking news, market shifts, policy changes, funding rounds — against personal profile, flags threats and three pivots before waking.
- **Signal clustering 48-hour alert / decision brief** [concept] — Signals clustering around his sector within 48h trigger alert/decision brief: what happened, why matters to him, what to do by week's end.
- **Thesis/prediction validation tracking** [concept] — Tracks life context, past theses and predictions, notifies in real time when world validates/kills one to move while others read headlines; market crash/war mean different things per person, cross-referenced vs calendar/health/financial patterns.

### 125. @casey.aicreates — https://www.instagram.com/reel/DV9X3RpD401/ (posted 2026-03-16)

- **MiroFish swarm prediction engine** [tool-platform] — GitHub project, swarm thousands AI agents with memories/personalities predict future; upload press release/policy draft/earnings report, builds knowledge graph, hundreds agents simulate social reactions real time.
- **Trading signals from simulated sentiment** [strategy] — Use case: predict sentiment on breaking news for trading signals.
- **Prediction market betting with sentiment signals** [strategy] — Use case online prediction market betting using sentiment signals; also PR crisis testing and policy analysis.
- **MiroFish Offline local version** [tool-platform] — Fully local English version, 0 cloud APIs, 0 bytes uploaded, 1000+ strings translated.

### 126. @aleksrosme — https://www.instagram.com/reel/DV0d2chCCLE/ (posted 2026-03-13)

- **Options flow causes order flow** [market-structure] — Markets move because of options flow, not liquidity/stop hunting/FVG; caption: pure nature of markets, not BSL/SSL or FVG.
- **Market-maker delta hedging on ES/NQ** [market-structure] — Index futures ES/NQ are underlying; market makers providing liquidity on SPX/SPY/QQQ/NDX must hedge options positions on ES and NQ, order flow is representation of hedging.
- **Buy-side/sell-side liquidity (BSL/SSL) and stop hunting rejected** [concept] — Believing markets move from liquidity, hunting stop losses and FVG means 'absolutely cooked'.
- **Fair value gap (FVG) rejected** [concept] — Named as pattern he says does not move markets.

### 127. @matfinog — https://www.instagram.com/reel/DV64wzNjORg/ (posted 2026-03-15)

- **AI to code any trading strategy** [tool-platform] — If starting over with 15y trading/7y market maker/hedge fund experience, learn leverage AI to teeth to code strategies.
- **Protocol to develop, test and automate strategies** [strategy] — Master protocol to develop, test and automate all trading strategies, scientific/rigorous approach.
- **Hypotheses inspired by research papers** [concept] — Only develop strategies with hypotheses inspired by research papers rather than trial and error.
- **Focus crypto and less liquid stocks** [strategy] — Only focus trading crypto and less liquid stocks.
- **Never risk real money until proven edge** [risk-management] — Never trade single dollar real money until proven edge.

### 128. @quantjason — https://www.instagram.com/reel/DVZbjQDkcLy/ (posted 2026-03-02)

- **Calmar ratio** [concept] — Called the number 1 metric for building or purchasing an algorithm: annualized return (shown as (R - Rf) / Max Drawdown) over maximum drawdown, showing performance relative to risk. A ratio of 2 is okay, 3 is good/decent, and 5+ is insane/fantastic; his fund won't touch anything below a Calmar of 3.
- **Annualized return as a misleading metric** [concept] — Annualized return 'means nothing' on its own; he has seen algos risk 90% to make 100%, and chasing 100%/year implies 30%+ risk. He would rather have 30%/year with 5% drawdown than 150%/year with 30% drawdown.
- **Maximum drawdown limit for raising capital** [risk-management] — As long as max drawdown does not exceed 10% from starting balance ('the lucky number'), you can raise a lot of capital quickly; even a system making 15%/year with 5% max drawdown qualifies.
- **Leveraging high-Calmar systems / prop firms and 10x accounts** [strategy] — A solid Calmar ratio can be leveraged heavily; high-Calmar algorithms are great for prop firms and even better for 10x accounts.
- **Hard max daily stops** [risk-management] — Caption advises creating hard max daily stops to decrease drawdown and increase Calmar.
- **Fast trailing stop system** [risk-management] — Adding a fast-acting trailing stop system is an easy way to decrease drawdown and increase Calmar.
- **Regime / session filters** [risk-management] — Caption advises regime and session filters to decrease drawdown and increase Calmar.
- **Regime classification tool** [tool-platform] — A regime classification tool prevents the system from going haywire when the regime changes, raising Calmar.

### 129. @nicholascrown — https://www.instagram.com/reel/DVex15vjGgz/ (posted 2026-03-04)

- **Bloomberg Terminal (not worth it for solo traders)** [tool-platform] — Used one for years as a Wall Street fixed-income trader; for most people it adds a multi-point drag on returns. It only makes sense for large teams needing a compliant, auditable 'hive mind' single source of truth with consistent pricing models; solo traders can cobble together something close to free.
- **TradingView** [tool-platform] — Free tier available, paid ~$15-60/month; used for charting, pairs, correlations, data calendar, and alerts. Part of a stack that gets 90% of what matters.
- **FRED** [tool-platform] — Free, clean macro and rates data: inflation, yields, credit, fixed-income context.
- **Investing.com** [tool-platform] — Free; large historical dataset downloads and economic calendar pulls.
- **Koyfin / Finviz** [tool-platform] — Free tiers available, paid ~$25-90/month; screening, comps, cross-checks.
- **SEC EDGAR** [tool-platform] — Free primary-source filings, 10-K and 10-Q disclosures.
- **CME / ICE websites** [tool-platform] — Free; contract specs, margin, expiry, official terms.
- **U.S. Treasury & Federal Reserve sites** [tool-platform] — Free; auction schedules, policy details, primary sources.
- **Macro Letter (newsletter for trade ideas)** [other] — His Macro Letter is offered via commenting 'LETTER' to drive new trade ideas.

### 130. @joshuaaalampour — https://www.instagram.com/reel/DV1efKyDNKK/ (posted 2026-03-13)

- **Causal Temporal Convolutional Network (TCN) for next-day returns** [strategy] — Started with a single causal TCN (with global average pooling) that predicts next-day returns; relying on one strategy alone is risky.
- **Graph diffusion propagation strategy** [strategy] — Second strategy built on graph diffusion (shown with Laplacian L = D - W and propagation h = (I - alpha L)^t x, residual e = x - h).
- **ETF shock propagation strategy** [strategy] — Third strategy modeling how ETF shocks propagate to constituents (z -> ETF volatility estimate -> constituent weights -> signals).
- **Dynamic Portfolio Allocator** [strategy] — Combines the three strategies, inferring the current market regime from a state vector of trading conditions and allocating capital across the stack; stronger strategies get more money, weaker ones less.
- **Market regime state vector features** [concept] — Allocator inputs: volatility, dispersion, correlation, breadth, trend, slippage, and liquidity.
- **Utility score for strategy allocation** [concept] — Each strategy's forecast is converted to a proprietary utility score (expected return minus penalties for uncertainty and cost); budget optimization allocates more capital where utility is higher.
- **Self-imposed algo operating rules** [risk-management] — His rules: no manual trading, no deposits/resets, and all code updates only when markets are closed.
- **Alpaca brokerage account** [tool-platform] — Live account shown on Alpaca dashboard: $100,000 starting capital grew to $108,311.80 (+8.31%) after three months.
- **Strategy diversification** [risk-management] — Relying on one strategy is risky, motivating the multi-strategy stack.

### 131. @mar_antaya — https://www.instagram.com/reel/DVzIqt1kuS1/ (posted 2026-03-12)

- **AKShare (Python library)** [tool-platform] — Free financial data library and Yahoo Finance alternative with no rate limits and wider breadth: stocks, equities, bonds, macroeconomic indicators, and international markets; described as cleaner than Yahoo Finance.
- **Yahoo Finance (comparison)** [tool-platform] — Equity-heavy and has rate-limit issues he has hit in the past, unlike AKShare.
- **EdgarTools (Python library)** [tool-platform] — Pulls SEC EDGAR filings (13F, financial statements, insider trades, fund holdings, 20+ filing types) as clean structured Python objects without manually reading or scraping documents.
- **13F filings as a data source** [concept] — SEC legally requires hedge funds and public companies to disclose holdings; 13F data supports market research, competitive analysis, and more informed trading decisions.

### 132. @barebone.ai — https://www.instagram.com/reel/DU4ixYBESko/ (posted 2026-02-17)

- **Bounce / reversal levels (pivot levels)** [market-structure] — The system repeatedly finds the specific price levels where a stock is most likely to bounce/turn rather than predicting the market; claimed 77% return last year using this.
- **Wall Street level-finding process** [strategy] — Three steps: pull every chart, indicator, and headline for thousands of stocks; identify where prices keep reversing, find the pattern, and backtest for confidence; cross-check catalysts that could accelerate the trade.
- **Backtesting reversal patterns** [concept] — Backtest the reversal pattern to establish confidence before trading the level.
- **Catalyst cross-check** [concept] — Check upcoming earnings or product launches that could accelerate the trade.
- **Barebone AI research terminal** [tool-platform] — AI platform (explicitly 'not a trading algo') distilling Wall Street analyst frameworks; enter a ticker to map likely turn levels in seconds vs a week for humans, analyzing financials, charts, technicals, insider trades, and social media. Positioned against a $32,000/year Bloomberg Terminal.
- **Insider trade and social media tracking** [concept] — Platform tracks insider trades and social media as part of its analysis.

### 133. @barebone.ai — https://www.instagram.com/reel/DVvhiYYDTqp/ (posted 2026-03-11)

- **Quality / valuation / timing framework for buying dips** [strategy] — Wall Street doesn't just buy the dip; it checks quality, valuation, and timing — a great company at a great price with great timing. Claimed 77% returns last year using this workflow.
- **Quality checklist (fundamental documents)** [concept] — Read the 10-K, annual reports, earnings transcripts, balance sheets, cash flow statements, management guidance, and analyst estimates; if everything is green, it's a quality company.
- **P/E vs 5-year average** [concept] — Valuation check 1: pull the P/E ratio against its 5-year average to see if the stock is cheaper than normal.
- **P/E vs competitors** [concept] — Valuation check 2: compare the P/E with competitors to see if it's cheaper than peers.
- **DCF model for intrinsic value** [concept] — Valuation check 3: run a DCF to estimate intrinsic value and see if price is cheaper than what the stock is worth; if all three checks say cheap, the price is right.
- **Historical pivot points for timing** [market-structure] — Find pivot points on the chart where price keeps reversing; buying at the wrong price means you still bleed even with quality and valuation.
- **Catalyst timing cross-check** [concept] — Cross-check upcoming catalysts: insider buys, political trades, earnings dates, macro events. Price near a key pivot plus an incoming catalyst is a strong entry.
- **Barebone AI platform** [tool-platform] — Automates the quality/valuation/timing workflow (quality check, valuation mapping, entry zones, insider/political/catalyst data in one screen) that hedge funds hire armies of PhDs to build.

### 134. @richkuo7 — https://www.instagram.com/reel/DU-VJgvANyw/ (posted 2026-02-20)

- **Go Trader (open-source trading bot)** [tool-platform] — Fully vibe-coded, open-sourced trading bot designed specifically for OpenClaw, available at github.com/richkuo/go-trader; install by giving the GitHub URL to OpenClaw.
- **OpenClaw platform** [tool-platform] — AI agent platform the bot is built for; it installs the app and prompts the user for setup parameters.
- **Paper trading mode** [risk-management] — Bot is currently designed only for paper trading, not real money; live-trading platform connections requested via GitHub issues.
- **Risk tolerance configuration** [risk-management] — On install, OpenClaw prompts for your risk tolerance and what you want to trade.
- **Discord trading summaries** [tool-platform] — If connected to Discord, the bot can output trading summaries into specific Discord channels for updates.

### 135. @mirkovicdev — https://www.instagram.com/reel/DUsvv58CJn8/ (posted 2026-02-13)

- **Market regime clustering with k-means on return distributions** [strategy] — Project that helped him land quant interviews: k-means clustering of entire probability distributions of returns rather than simple features like returns or volatility, outputting a chart of identified regime changes.
- **Wasserstein distance / optimal transport** [concept] — Distance between distributions computed using optimal transport ideas (Wasserstein distance) as the mathematical foundation for the clustering.
- **Paper-to-code research implementation** [concept] — Firms want to see you can read real academic research and turn it into working models/notebooks; basic 'built a trading bot' projects get ignored.

### 136. @abeteddymaruta — https://www.instagram.com/reel/DVdeuFnkoXA/ (posted 2026-03-04)

- **Support and resistance** [market-structure] — Resistance is a ceiling price reacts to and struggles to break past, containing many sellers; price likely gets rejected there again. Note: the less it's tested, the better. Quiz answer: down.
- **Elliott Wave** [market-structure] — Leg 1 push, leg 2 pullback, leg 3 push, leg 4 pullback, leg 5 push; once leg 4 is confirmed, trade in alignment with leg 5. Quiz answer: down.
- **Fair Value Gap (FVG)** [market-structure] — Gap between 3 candles indicating momentum is going up; use as confirmation price is bullish in one direction after hitting a key level/zone. Quiz answer: up.
- **Inverted Fair Value Gap (IFVG)** [market-structure] — An FVG that failed as price closed past (below) it, indicating the big move up ran out of fuel and momentum has shifted; look for these at key levels/zones. Quiz answer: down.
- **AMD (Accumulation-Manipulation-Distribution)** [strategy] — His favourite entry: accumulation ranges building liquidity, manipulation takes one side of liquidity, distribution uses taken liquidity to push to the intended direction (other side of liquidity). Quiz answer: up.
- **Liquidity (building and taking)** [market-structure] — Within AMD, price ranges to build liquidity, takes one side, then pushes toward the other side.

### 137. @finance.thomas — https://www.instagram.com/reel/DVSbdxejc9-/ (posted 2026-02-27)

- **VIX term structure shape / backwardation** [indicator] — Retail watches the VIX level, desks watch the curve: front-month vol above back-month (backwardation) means institutional hedging demand concentrated short term, sharp moves incoming. Actionable: when front-month VIX exceeds 3-month VIX by more than 3 points, reduce exposure immediately.
- **High-yield credit spreads as leading equity indicator** [indicator] — Desks check HY credit before equities because credit prices default risk before equity prices earnings risk. Track HYG daily; HYG dropping while SPX holds flat is divergence/early warning — the equity move always follows.
- **US dollar (DXY) as master signal** [indicator] — Dollar strengthens in US outperformance and global risk-off regimes, both bad for EM, commodities, and risk assets. When DXY breaks above its 20-day high with momentum, desks reduce EM/commodity exposure within 48 hours; map DXY against positions and rebalance before the correlation trade unwinds.
- **Index put/call ratio (SPX only)** [indicator] — Single-stock options are retail flow, index options are institutional positioning. SPX put/call above 1.3 sustained over 3 sessions means a desk buying protection at scale (hedging, not panic): pull it on CBOE daily and tighten stops rather than buy the dip.
- **Liquidity conditions / SPY bid-ask spreads** [market-structure] — Every major dislocation in 15 years was preceded by liquidity deterioration, not a catalyst. When SPY bid-ask spreads widen 40% vs their 10-day average without a vol spike, market makers are pulling back and the next move will be amplified; track via Polygon.io and cut size 20-30% (execution risk, not price risk).
- **Charlie AI financial advisor** [tool-platform] — Laptop screen shows 'Charlie', an AI financial advisor, promoted at the end of the reel.

### 138. @abeteddymaruta — https://www.instagram.com/reel/DVTXT8nkmGN/ (posted 2026-02-28)

- **Fibonacci (ranked 9th)** [indicator] — Dismissed as 'magical lines' — you might as well read tea leaves.
- **Supply and demand (ranked 6th)** [market-structure] — Works, but needs a lot of context and is very subjective.
- **Liquidity sweep (ranked 2nd)** [market-structure] — Liquidity is the lifeline of the market; the only problem is liquidity is technically everywhere, so you need a good system to structure it.
- **EMA (ranked 7th)** [indicator] — You're just trading statistical averages; good for a trading bot, but he has never seen a profitable one.
- **Fair Value Gap / FVG (ranked 5th)** [market-structure] — Clear black-and-white way to define big volatile movements, but by itself not so great.
- **Order flow (ranked 3rd)** [market-structure] — Definitely great data to have, but many profitable traders don't even look at it.
- **RSI (ranked 8th)** [indicator] — Dismissed: you don't need an indicator to tell you price went up.
- **Inverse Fair Value Gap / IFVG (ranked 4th)** [market-structure] — Tells you when an FVG has failed and momentum has clearly shifted, but still needs context.
- **MACD (ranked 10th)** [indicator] — Called 'complete garbage'; he doesn't know why he put it in the list.
- **AMD Model (ranked 1st)** [strategy] — The context that puts all the other concepts together; he claims he traded it every day that week with a 100% win rate.

### 139. @finance.thomas — https://www.instagram.com/reel/DVNbgXFjciq/ (posted 2026-02-25)

- **Real-time macro dashboard** [tool-platform] — Trading desks monitor rather than guess: use FRED and central bank feed APIs to track CPI, yields, inflation breakevens, and policy expectations in one interface (Notion or Streamlit) to see regime shifts instantly.
- **LLM summarization of information flow** [tool-platform] — Use an LLM to process Bloomberg, FT, and earnings transcripts and extract key changes in tone, guidance, and risk factors instead of reading 50 headlines; desks care about what changed.
- **Cross-asset signal monitoring with alerts** [indicator] — Track S&P futures, 10Y yields, DXY, oil, and VIX together; set volatility/correlation alerts via Python scripts or Zapier so correlation spikes or yield level breaks notify you immediately.
- **Positioning and sentiment layer** [concept] — Use options data, put-call ratios, and implied volatility surfaces to see how markets are positioned; add sentiment scraping from financial news to detect extreme consensus before reversals.
- **Daily portfolio stress testing / scenario simulation** [risk-management] — Run scenario simulations when macro data hits (e.g., rates +50 bps, volatility doubles) to see exposure change; desks think in scenarios, not predictions.

### 140. @nicholascrown — https://www.instagram.com/reel/DVrKe6QADGd/ (posted 2026-03-09)

- **Crude oil call spread (vertical spread)** [strategy] — Buy a $100 call and sell a $120 call (March 17 expiry shown) to participate in upside from $100 to $120 with defined risk, instead of owning the underlying's full downside; caption notes upside interest between $100-$150 in a volatile, headline-driven market.
- **Defined-risk options vs owning underlying** [risk-management] — Buying options/a call spread can be safer than buying the underlying because max risk is the premium paid; crude once went to zero and even negative, so owning it means owning all downside.
- **Crude options contract multiplier math** [concept] — Quote is per barrel but contract controls 1,000 barrels: 0.74 debit = $740 premium (max risk); 1.00 = $1,000, 0.10 = $100, 0.01 = $10.
- **Executing at the mid price** [concept] — Bid (0.22 shown) is what you can sell for, ask (1.25) is what you can buy for; pro tip is to execute at the 'mid' (~$0.74).
- **Options chain reading (expiry, strikes, bid/ask)** [concept] — Walks through expiry, strikes, bid and ask on the options chain; understanding the multiplier makes the chain much simpler.

### 141. @quant_kavin — https://www.instagram.com/reel/DVrml9qgbeA/ (posted 2026-03-09)

- **Positive Momentum Hold strategy** [strategy] — Quant strategy (shown on GOOGL) entering when a combined score is high and positive; claimed backtest: +$54,814.59 earnings, 54.81% total return, 23.33% annual return.
- **14-day price change (momentum)** [indicator] — Entry requires positive 14-day price change (delta P14).
- **Volume surge vs 20-day average** [indicator] — Entry requires current volume significantly higher than its 20-day average, V / SMA(V,20).
- **325-day range position (relative strength)** [indicator] — Entry requires price near the top of its 325-day range: (P - L325)/(H325 - L325).
- **Combined momentum score formula** [concept] — Score = delta P14 x (V / SMA(V,20)) x ((P - L325)/(H325 - L325)); position opened when score is high and positive.
- **Auto-backtesting and deploying** [concept] — He auto-backtested and deployed the strategy and shares results.

### 142. @nicholascrown — https://www.instagram.com/reel/DVj_WNPAKOn/ (posted 2026-03-06)

- **Prediction markets as positioning indicator (not to bet on)** [concept] — Serious traders watch prediction markets not to bet, but to see select positioning before headlines hit; the crowd sometimes tells you something before the market moves. Watch price first; prediction markets can confirm or show the market is off-sides before a huge move.
- **Polymarket** [tool-platform] — Late trades placed hours before Iran strikes were announced; data was so early the platforms are under investigation and refusing to pay winnings.
- **Kalshi** [tool-platform] — Named alongside Polymarket as a platform not to place bets on.
- **Thin liquidity and insider bias in prediction markets** [market-structure] — Using prediction markets as your underlying bet is foolish due to thin liquidity, insider bias, and people treating them like casinos.

### 143. @cj.gpt — https://www.instagram.com/reel/DVj63ONjQHY/ (posted 2026-03-06)

- **Causal temporal convolutional network on feature windows** [strategy] — Skit strategy to outperform the S&P 500 over 10 years: every bar, take a 64x12 feature window through a causal TCN, turn the embedding into a next-bar probability.
- **Neutral zone dead band signal scaling** [concept] — Apply a neutral zone dead band and scale the signal (misheard in the skit as '200 bands').
- **Bollinger Bands** [indicator] — Interviewer demands a strategy with 'NO Bollinger Bands', then jokes he should have used '200 bands'.
- **Astral backtesting platform** [tool-platform] — Type in a strategy and it generates the code and a backtest; dashboard shown with $206,356.73 simulated earnings and 1.31 Sharpe ratio.
- **Sharpe ratio** [concept] — Shown on the Astral dashboard at 1.31 alongside simulated earnings.

### 144. @miroslava.smith — https://www.instagram.com/reel/DVitg3ICd5h/ (posted 2026-03-06)

- **Claude AI for stock analysis (7 prompts)** [tool-platform] — Prompts position Claude as analyzing stocks like a senior Wall Street analyst for free, to research, pick, and manage stocks.
- **Full stock analysis prompt** [concept] — Analyze a ticker covering revenue growth, profit margins, debt levels, competitive position, and valuation, with a clear buy/hold/sell recommendation and reasoning.
- **Stock screener criteria prompt** [concept] — Create screening criteria for growth/dividend/value stocks with exact financial metrics, ratios, and thresholds to filter by in a sector/market.
- **Earnings report breakdown prompt** [concept] — Break down an earnings report in plain language: what beat/missed expectations, what management signaled about the future, and whether results change the investment case.
- **Downside risk assessment prompt** [risk-management] — Analyze downside risk: industry threats, competitive risks, balance sheet vulnerabilities, macro exposure, and realistic worst-case scenario.
- **Head-to-head stock comparison prompt** [concept] — Compare stock A vs B for a growth/income/value investor and timeframe on valuation, growth trajectory, financial health, and competitive moat; pick the stronger buy.
- **Diversified portfolio construction prompt** [strategy] — Build a diversified portfolio of N stocks given amount, conservative/growth/aggressive strategy, and timeframe, with allocation percentages and thesis per pick.
- **Entry timing prompt** [concept] — Analyze current valuation, recent price action, and key support levels to decide buy now, wait for a pullback, or set a specific target entry price.

### 145. @nicholascrown — https://www.instagram.com/reel/DU6XjOiAes8/ (posted 2026-02-18)

- **Sector rotation composite index / 2026 scorecard** [strategy] — Built his own composite index to rank-order all sectors because sector rotation research is limited; the surprising winner changed how he manages money and gives a data-backed plan for where to rotate capital in 2026.
- **Tech trade fading / software crushed** [market-structure] — The tech trade is fizzling out and software has been getting crushed, leaving big index funds sideways or lower; investors need ideas on which sectors to add.
- **Crown Macro Letter** [tool-platform] — Newsletter containing the sector scorecard/toolkit, offered via commenting 'SECTOR'.

### 146. @mar_antaya — https://www.instagram.com/reel/DU7QPweEZGX/ (posted 2026-02-18)

- **Random Forest ML stock price prediction** [strategy] — Builds a machine learning model to predict GOOG's next-day returns/price, training on past patterns to make educated guesses about future prices; graph shows predicted vs actual with 95% confidence interval.
- **Alpaca Markets API for historical data** [tool-platform] — Free API he recommends and uses all the time to pull historical data; code shown in VS Code.
- **Feature engineering for price prediction** [concept] — Features the model learns from: daily returns, closing price, simple moving averages (5-day and 10-day per narrative), and volatility; RSI or MACD could also be used as technical indicator features.
- **Next-day returns as prediction target** [concept] — Predict next day's returns — how much the stock will go up or down tomorrow — aligning data so the model detects patterns in historical data.
- **Train/test split validation** [concept] — Split data into training set (learns from previous data) and testing set (validates whether predictions were correct on unseen data).
- **Confidence interval interpretation** [concept] — Wide confidence interval means the model is uncertain; actual close inside the interval means it performs reasonably. Metrics shown: MAE $4.18, RMSE $5.41, R2 0.991.

### 147. @sharpresearch — https://www.instagram.com/reel/DU588MTjXpA/ (posted 2026-02-18)

- **TIPS breakeven inflation (expected inflation)** [indicator] — Expected inflation = 10-year Treasury rate minus TIPS yield; example: 4.11% Treasury minus 1.22% TIPS implies market pricing ~2.9% inflation over the next decade, letting quants see the economy's future from bond market data for free.
- **Risk-free rate (10-year Treasury)** [concept] — Lending to the government is risk-free with a Treasury-backed guarantee; the 10-year yield (4.11% example) is the risk-free rate.
- **Efficient market pricing of bond yields** [concept] — Bond yields are set by the central bank and efficient-market forces; supply and demand determine TIPS rates at equilibrium — when bond demand rises, interest rates fall.
- **Risk-return tradeoff: equities vs fixed income** [concept] — Equities offer higher, non-guaranteed returns for more risk; bonds/fixed income suit risk-averse investors aiming to outpace inflation.
- **Macro forces and share-price drivers as trader edge** [concept] — Caption: a finance/economics background is a major advantage; not knowing forces that move the macro economy or a share price (hint: not psychology) puts you at a disadvantage.

### 148. @nicholascrown — https://www.instagram.com/reel/DU4N2tnCtWE/ (posted 2026-02-17)

- **Sector rotation composite score rubric** [strategy] — Score and rank-order sectors to move from indices dragged down by the Mag 7 to next opportunities and cut fat by being sector selective; 'own the market' no longer applies. Weights: 50% momentum/price, 25% forward P/E, 25% proprietary macro factor.
- **Momentum as first line of defense / trend filter** [indicator] — First filter is trend: he doesn't buy something when the trend is down.
- **50-day and 200-day moving averages** [indicator] — Momentum measured with 50-day and 200-day MAs, the 200-day being a long average for regime shifts and changes.
- **RSI (relative strength index)** [indicator] — Used with moving averages to gauge momentum and overbought/oversold conditions.
- **Forward P/E** [concept] — Look at where P/E is estimated to go in the future rather than only whether it's rich or cheap now; 25% weight shows where forward value may exist into 2026.
- **Proprietary macro factor** [concept] — Third rubric component (25% weight, marked '???') detailed only in the Crown Macro Letter.

### 149. @falaktb — https://www.instagram.com/reel/DU3a_ryCPDM/ (posted 2026-02-17)

- **Standard Monte Carlo simulation (and its flaw)** [concept] — How nuclear physicists and quant funds model uncertainty, but it assumes risk is constant/stationary and averages risk across history, treating calm and stressed months as interchangeable samples.
- **Markov chains for market regimes** [concept] — Today's market state determines tomorrow's probabilities; bullish, bearish, and everything in between, each regime with its own risk profile. Structural changes like Powell raising rates shift risk appetite.
- **Regime-conditioned Monte Carlo paths** [risk-management] — Embed Markov chains inside Monte Carlo: infer current regime (calm or stressed), then simulate paths conditional on transition probabilities and how likely the regime is to continue, explicitly modeling regime duration.
- **Conditional drawdown / tail risk repricing** [risk-management] — Example: £100,000 account with £12,000 backtest max drawdown under standard Monte Carlo, but in a stressed regime likely to continue, conditional drawdown might be £25,000; markets concentrate risk in regimes rather than distributing it evenly.

### 150. @sharpresearch — https://www.instagram.com/reel/DU1Bu1nDYxS/ (posted 2026-02-16)

- **Risk management alone provides no edge** [risk-management] — Caption argues risk management is over-emphasized/oversimplified and day traders aren't managing risk effectively; simulation concludes the risk system itself gives no advantage — edge must come from selecting right assets and timing entry.
- **Monte Carlo-style price simulation in Python** [concept] — Script simulates price movements from an asset's behavior: load minute data, use pandas for mean/std of close price changes, multiply std by a z from numpy's random standard normal, add average movement, repeat for 450 steps (minutes in a trading day), run up to 1,000 paths.
- **Risk-to-reward ratio and theoretical win rate** [concept] — Theoretical breakeven win rate: RR 1 needs 50% wins, RR 2 needs 33%, and so on — but the formula ignores variance and assumes price drifts immediately.
- **Simulated win rate vs theory / negative expected value** [concept] — With real mean/std and 450-minute limit, RR 1 hits take profit only 34% (negative EV); above RR 1.5 simulated win rate drops to zero. Extending duration to 10,000 steps with zero drift matches theory but EV stays negative, before fees.
- **Asset selection and entry timing as the edge** [strategy] — The edge has to come from selecting the right assets and timing entry effectively, not discipline/risk rules alone.

### 151. @richkuo7 — https://www.instagram.com/reel/DUrH6v-EgrJ/ (posted 2026-02-12)

- **OpenClaw trading bot on a VPS** [tool-platform] — Tutorial part 3: setting up OpenClaw on a Hetzner Cloud server (console access, root login, password reset) to run a trading bot, aiming to turn $100 into $1,000 in a single month.
- **Hetzner Cloud server** [tool-platform] — VPS host used for the OpenClaw installation; credentials come from the Hetzner confirmation email.

### 152. @macro_quant_rick — https://www.instagram.com/reel/DUoyMxJiP2j/ (posted 2026-02-11)

- **Finding alpha by reading research publications** [concept] — Advice to beginners: read a huge amount of publications (he downloaded 40 papers while traveling Europe and read them on trains/planes/buses); started with retail-oriented papers since industry application differs.
- **Specializing in a quant subfield** [concept] — Quant is an aggregation of five little sciences with many strategy types; machine learning, arbitrage, HFT, and macro funds are all different — find your subfield/niche and go deep rather than assuming HFT is the only thing.
- **Machine learning + econometrics (macro orientation)** [strategy] — His own approach: ML and econometrics mainly in a macro-economic position with a fairly long orientation, which he prefers for retail implications.
- **HFT as pure mathematics** [strategy] — He was never in HFT and dislikes it as pure mathematics; he likes markets, not maths.
- **Arbitrage** [strategy] — Named as one of the distinct quant subfields requiring its own specialization.

### 153. @whymattrs — https://www.instagram.com/reel/DUotlHDEqQj/ (posted 2026-02-11)

- **Modified DCA (dollar cost averaging)** [strategy] — His system used 5-6 years: instead of investing all $12,000 as $1,000/month, hold 20% ($2,400) as dry powder and invest the remaining $9,600 as an $800/month automated baseline, deploying extra cash on dips.
- **Regular DCA** [strategy] — Investing the same amount every month no matter what (e.g., $12,000/year = $1,000 monthly) — the baseline his modified version improves on.
- **Cash reserve in high-yield savings ETF** [risk-management] — 20% reserve parked in interest-bearing ETFs CASH.TO (Canada) or SGOV (US) earning 2-4% annually while waiting to deploy.
- **VIX dip-buying triggers** [indicator] — VIX low = market calm, VIX spike = panic/stocks on sale. Rule: VIX hits 30, buy extra $800 on top of baseline; VIX hits 40 (full-blown crash), buy extra $1,600. He claims VIX predicted every past crash (2000, 2008, 2018, 2020 shown).
- **Buying the dip / market psychology** [psychology] — System buys the dip when everyone is freaking out and panicking/selling, when stocks are at a discount.

### 154. @thealphainsider — https://www.instagram.com/reel/DUa7z3MEq6A/ (posted 2026-02-10)

- **TradingView Community indicators and strategies** [tool-platform] — Go to tradingview.com Community tab, Indicators and Strategies, sort for a strategy with potential (e.g., 'Impulse Trend Levels') and populate it on the chart.
- **Forward testing vs backtesting** [concept] — Rather than backtest, forward-test the strategy in the live market to see how it performs over time.
- **AlphaInsider automated strategy portfolio** [tool-platform] — Create free AlphaInsider account, Portfolio > New Strategy with hypothetical balance ($1,000 example), stock type, public/private; trades then appear automatically with performance tracked.
- **TradingView alert webhooks** [tool-platform] — Add an alert on the strategy, go to Notifications, and paste the webhook URL from AlphaInsider Resources > Connecting to TradingView into the alert message to automate trade signals.

### 155. @phil.longterminvesting — https://www.instagram.com/reel/DUj7zvHEUPc/ (posted 2026-02-09)

- **New Constructs institutional-level stock research** [tool-platform] — Look up any stock (NVDA example) for institutional-level research and a stock valuation report PDF with charts, ratings (e.g., 'Unattractive'), and detailed financial tables.

### 156. @julias.algos — https://www.instagram.com/reel/DUgJ_zmEQRJ/ (posted 2026-02-08)

- **Hudson River Trading neural network AI** [strategy] — Since ~2014 HRT moved from human intuition/simple math to trading controlled by a massive neural network consuming petabytes of market data; only right 50.1% of the time yet generates millions yearly. Not a language model, but same 'all data in, emergent behavior out' approach finding tiny invisible patterns.
- **Small edge compounded (50.1% accuracy)** [concept] — Being right barely more than half the time still makes it one of the world's most powerful money-making machines.
- **GPUs for model training** [tool-platform] — HRT uses GPUs for training their models.
- **Custom FPGAs for fast decisions** [tool-platform] — Custom FPGA hardware used for lightning-fast decisions; the race is smartest systems, not fastest wires.
- **Electricity as bottleneck** [concept] — Biggest bottleneck is electricity, not talent or chips.
- **Market data itself as the edge / integrated data system** [concept] — While others chase alternative information from Twitter/Reddit, HRT's edge is that market data is the most valuable resource and building the massive integrated system to handle it all.

### 157. @andreacimi.trading — https://www.instagram.com/reel/DUYx0JJDYSq/ (posted 2026-02-05)

- **Best execution algorithms / execution alpha** [strategy] — Banks use several types of best execution algos to improve execution alpha when filling huge orders without moving the market against themselves (from a 'leaked document' titled Best Execution Algos / Execution Alpha).
- **Order splitting over time and price levels** [market-structure] — A 10,000-contract order is split into many small orders placed through the session; one big visible order would panic the market and lift price, and a market order walks through levels (27, 51, 33...) at worse and worse prices.
- **VWAP (volume-weighted average price) execution** [strategy] — Most common type: volume-driven algorithm matching execution speed to market volume — more at high-volume open/close (opening auction), less when volume is low — to achieve better average prices. Gray area is market volume, blue is algo volume poured in.
- **Volume profile of the session** [market-structure] — Charts show session volume profile (S&P 500 example) with typically more volume in the opening auction.
- **Institutional order flow** [market-structure] — Real 'institutional' orderflow: small fractions placed throughout the session rather than one block.

### 158. @myfirstmilpod — https://www.instagram.com/reel/DUYLs_jE-uG/ (posted 2026-02-05)

- **Forward P/E vs subsequent 10-year returns** [concept] — J.P. Morgan chart (end of 2024) scatter shows strong negative correlation between S&P 500 forward P/E at purchase and next-10-year annualized returns: higher P/E paid, lower expected return.
- **Buying S&P 500 at 23x P/E historical outcome** [concept] — Historically at a P/E of 23, with no exceptions, annualized return over the following 10 years was between +2% and -2% (per narrative), vs the index's long-term average of about 10%/year over 100 years — hence 'the S&P is a bad bet right now'.

### 159. @max_kelleyy — https://www.instagram.com/reel/DURdxyTCYQr/ (posted 2026-02-02)

- **Dexter autonomous AI agent for financial research** [tool-platform] — 'Claude Code but for finance': autonomous agent with access to all public financial information, stock prices, and public filings; ask anything about any publicly traded company. Pitched as first step to building an AI hedge fund, via GitHub repo.

### 160. @nicholascrown — https://www.instagram.com/reel/DUWUGuzjbH1/ (posted 2026-02-04)

- **Brokerage sweep account (default cash)** [concept] — Idle brokerage cash (dividends, liquidations, rebalancing leftovers) goes into the sweep, a low-yielding default paying the bare minimum interest — a missed opportunity especially for larger accounts.
- **Tactical liquidity sleeve / liquidity account** [strategy] — Create your own liquidity account that earns more than the sweep while staying liquid, feeding/nourishing the main investment account so you can act tactically when opportunities present.
- **1-3 month Treasuries in liquidity sleeve** [concept] — Core holding of the tactical liquidity sleeve.
- **Short investment-grade credit in liquidity sleeve** [concept] — Adds 'a little bit of spice to the Treasury yield' in the liquidity sleeve.

### 161. @bigfundbets — https://www.instagram.com/reel/DUMdqG3De8G/ (posted 2026-01-31)

- **13F filings** [concept] — Quarterly filings big funds must submit showing stocks they own; limitations: published 45 days after quarter-end, exclude short positions, and are public — advisor calls them almost useless as 'insider info'.
- **Mirror trading / following fund positioning** [strategy] — Caption argues large funds move slowly, rebalance infrequently, and concentrate capital over long periods, so following that positioning is the easiest way to beat the S&P; client claims following Vanguard's top 10 stocks post-disclosure returned 576% vs S&P's 264%.
- **Bloom platform for institutional positioning** [tool-platform] — Bloom (Bloomberg per narrative) makes it easy to follow/mirror trade what big institutions already do.

### 162. @algoexchange — https://www.instagram.com/reel/DTEncpgDoNv/ (posted 2026-01-03)

- **Intraday momentum system on Nasdaq futures (Falcon Algo)** [strategy] — Intraday momentum trading system built on Nasdaq futures, primarily long-only with one small short component; evaluated vs buy-and-hold S&P 500 on $10,000, claimed to outperform 2020-2025 and to have traded over $35M live capital across three variants.
- **Combining correlated signals for synergy** [concept] — Quant models can be effective alone vs traditional strategies and incredibly effective combined with correlated signals producing a synergistic effect.
- **Signal-aggregation position sizing model** [risk-management] — Seven independent momentum signals combined through a normalized linear risk function R(t) = Rmax/7 x sum of signals; each signal contributes an equal fraction of total risk budget, exposure scales with confirming signals, max risk only when all seven align.
- **P&L distribution surface** [concept] — 3D surface plot visualizing how the model's trading profits are distributed over time.
- **Alpha vs benchmark / aggregate fill pricing** [concept] — Performance shown as alpha (excess return) vs S&P 500 buy-and-hold, with trades based on aggregate fill price of all real-life fills from system signals.
- **AlgoExchange platform** [tool-platform] — Platform where the system actively traded live capital; access offered via commenting 'Algo'.

### 163. @andreacimi.trading — https://www.instagram.com/reel/DUD_Th4jVb4/ (posted 2026-01-28)

- **15-minute opening range breakout (ORB)** [strategy] — Claimed proven to outperform S&P 500 over 20 years: take first 15-minute candle of regular session in S&P 500/Nasdaq, buy break above, sell break below.
- **Smart money / big-trade order flow confirmation** [market-structure] — 'ORB on steroids': enter only when order flow shows a big trade during the breakout, indicating smart money is joining the movement; confirmation raises win rate.
- **Volume profile stop placement** [risk-management] — Draw volume profile of total activity inside the range and place stop below the highest-volume area instead of below the opening range, improving risk-to-reward.
- **Gap-fill selectivity filter** [concept] — Select ORBs where there's a gap between previous session close and current open; claimed 70% chance the gap fills, increasing win rate — very selective but odds stacked in your favor.
- **Deepchart / Deep Trades indicator** [tool-platform] — Platform/indicator showing bubbles where big trades are happening, used in the live example to wait for breakout above and take profit at the gap fill.
- **OCD Strategy** [strategy] — On-screen label for the combined setup.

### 164. @julias.algos — https://www.instagram.com/reel/DTZAVFRCKi3/ (posted 2026-01-11)

- **Kelly Criterion optimal bet sizing** [risk-management] — 1950s probability formula to size bets and maximize long-term growth: P = win probability, Q = loss probability, B = gain per dollar risked, F* = optimal bet size; estimate P and B from models/past trades. Moves billions in quant trading.
- **Kelly example: 60% win at even odds = 20%** [concept] — Betting the 20% Kelly fraction can outperform conservative 5% or 10% bets over longer periods.
- **Kelly sizing for options strategies** [strategy] — Especially popular for options where probability and payoff are fairly well defined.
- **Full Kelly drawdown risk** [risk-management] — Probabilities are noisy and markets change; going full Kelly can produce huge drawdowns.
- **Fractional Kelly (20-25%)** [risk-management] — Most professional traders use fractional Kelly, typically 20-25% of the calculated amount, cushioning estimation errors and volatility.
- **Diversification caution with Kelly** [risk-management] — Caption warns to consider diversification and be cautious about single-asset concentration even if the formula suggests high success probability.

### 165. @iknowig — https://www.instagram.com/reel/DSbJqYTDrDg/ (posted 2025-12-18)

- **ChatGPT as stock research tool (7 prompts)** [tool-platform] — Seven prompts claimed to give clarity, conviction, and results without courses or Twitter hype.
- **Fundamentals in plain English prompt** [concept] — 'Act like a financial analyst, research [stock] and explain fundamentals in plain English' — no jargon, just signal.
- **Stock comparison for long-term upside prompt** [concept] — Compare stock A vs B for better long-term upside; context beats guesswork.
- **Earnings report 3-takeaways prompt** [concept] — Break down latest earnings into 3 takeaways instead of reading the 20-page PDF.
- **Risk/goals-based stock picks prompt** [concept] — Based on my risk and goals, suggest 3 stocks to research this month — tailored picks, not Reddit FOMO.
- **Market trends explanation prompt** [concept] — Explain today's market trends plainly for clarity and confidence to act.
- **S&P 500 headlines summary prompt** [concept] — Summarize biggest headlines affecting the S&P 500 this week without CNBC running.
- **Weekly watchlist system prompt** [concept] — Turn research into a simple watchlist updated weekly with notes; system = consistency = smarter investing.

### 166. @smartcapitaledu — https://www.instagram.com/reel/DT9GdKBAIcM/ (posted 2026-01-25)

- **Contrarian / buy-when-hated value investing** [strategy] — Best time to buy is when everybody hates a stock, but not every hated stock is a bargain — some are hated for good reason; uses a five-step framework to tell difference.
- **Buffett value principles** [concept] — Creator credits Buffett's value principles (and finance degree / real-estate cycle) for building $400K+ portfolio in early 20s.
- **Understand the business / moat check** [concept] — Step 1: know how company makes money and whether moat intact; determine if hate is short-term noise vs real problem, customers leaving vs temporarily pulling back. Meta 2022 example: ad revenue slowed/metaverse panic but Facebook/Instagram/WhatsApp still dominated digital advertising, so temporary sentiment not broken model.
- **P/E ratio under 20** [indicator] — Step 2 screen: look for P/E under 20.
- **Price / free cash flow under 15** [indicator] — Step 2 screen: price over free cash flow under 15.
- **Current ratio above 1.5** [indicator] — Step 2 screen: current ratio above 1.5.
- **Debt-to-equity under 1** [indicator] — Step 2 screen: debt-to-equity under 1.
- **Net margin above 10%** [indicator] — Step 2 screen: net margin above 10%; collapsing margins signal a trap.
- **ROE above 15%** [indicator] — Step 2 screen: ROE above 15%.
- **ROA above 7%** [indicator] — Step 2 screen: ROA above 7%; if metrics hold it's undervalued/financially sound, cheap can get cheaper and keep falling.
- **Value trap warning signs** [risk-management] — If margins collapsing, debt rising, revenue growth slowing, it's a trap not undervalued.
- **Catalyst check** [concept] — Step 3: every recovery needs a spark — new leadership, cost restructuring, or market/cycle turnaround; without clear path hated stock can stay hated forever.
- **18-Year Real Estate Cycle** [concept] — Step 4 understand cycle; chart shown, phase where liquidity tightens/speculation peaks great businesses drop.
- **Stack cash late-cycle / wait for reset** [strategy] — Late in cycle rather stack cash and wait for reset than force a buy; find hated stocks at true discount levels.
- **Margin of safety** [risk-management] — Step 5: never pay fair value for uncertainty, want extra cushion so if company stumbles you still come out ahead; Buffett quote wonderful company at fair price > fair company at wonderful price.

### 167. @lukedavis.ig — https://www.instagram.com/reel/DTsoUZXjfTl/ (posted 2026-01-19)

- **Repo market** [market-structure] — Where banks lend to each other overnight to keep financial system alive; stress there makes everything downstream suffer, described as controlling everything you own / early warning system.
- **SOFR rates** [indicator] — One of three metrics telling when trouble building; spiked Nov/Dec; when SOFR spikes again signal to tighten risk exposure.
- **Fed standing repo facility usage** [indicator] — One of three repo-stress metrics; spiked Nov/Dec as banks scrambled for short-term funding.
- **Overnight reverse repos** [indicator] — One of three repo-stress metrics; spiked Nov/Dec.
- **Repo stress as leading indicator** [concept] — Repo stress leads everything else, shows before market pullbacks, December chop, crypto Q4 weakness; by time it hits asset prices you're behind. Stress dissipated early Jan but waiting for next quarter-end.
- **Tighten risk exposure on SOFR spike** [risk-management] — Signal to tighten risk exposure when SOFR rates spike again.
- **Rate cuts vs funding pressure paradox / structural issues** [market-structure] — Banks scrambled despite Fed cutting rates — backwards, cuts should ease funding; attributed to structural US financial system issues cuts alone can't fix.
- **Systematic investing framework / changed market structure** [strategy] — Promoted masterclass covering how market structure fundamentally changed, systematic investing framework, how to position/adapt through 2026 (details not given in reel).

### 168. @quant_research_decoded — https://www.instagram.com/reel/DT5LOYiEuJH/ (posted 2026-01-24)

- **Λ-Vol volatility framework** [concept] — Models volatility as interaction of regime conditions, reinforcing and stabilising market feedback and risk absorption; tracks how volatility pressure builds, propagates and unwinds across assets and horizons. Derived first at equations/mathematical level then built up.
- **Regime dynamics / Regime Core** [concept] — Equation component ∂tρ = Fr(ρ,c)+ΣGi-D(ρ,λ,φ) labelled regime dynamics, feedback loops, dissipation/stabilization; heatmap legend Regime Core.
- **Feedback loops — trend-reinforcing vs mean-reverting pressure** [concept] — ΣGi split into trend-reinforcing pressure (yi>0) and mean-reverting pressure (yi<0); legend Trend-Loop / Revert-Loop.
- **Dissipation / stabilization term** [concept] — D(ρ,λ,φ)=αλρ+βφρ+γρ² decomposed into persistence drag, shock dissipation, crowding/saturation.
- **Baseline regime flow / nonlinear amplification / spatial smoothing** [concept] — Fr(ρ,c)=ξrρ+Nc(ρ,c)-ηrΔρ labelled baseline regime flow, nonlinear amplification, spatial smoothing.
- **Crowding / saturation** [market-structure] — Term γρ² in dissipation representing crowding/saturation effects.
- **Quant researcher role — develop new private methods** [other] — Quant researchers hired to solve portfolio manager questions, develop NEW methods not in public papers; industry research privatised for profit, papers alone would make researcher redundant.

### 169. @matfinog — https://www.instagram.com/reel/DTznZXyjC3M/ (posted 2026-01-22)

- **151 Trading Strategies paper (Kakushadze & Serur, 2018)** [other] — Structured breakdown of institutional-grade strategies, 150+ across stocks, futures, options, FX, volatility, macro, with clear assumptions, mathematical structure and definitions not vague concepts/chart drawings; good starting point.
- **Fair value gaps (dismissed)** [concept] — Cited as example of 'silly retail concepts' to leave behind in favor of institutional strategies.

### 170. @julias.algos — https://www.instagram.com/reel/DT1Y4mfCE8t/ (posted 2026-01-22)

- **Sharpe ratio** [indicator] — (Rp-Rrf)/σp, return per unit total volatility / excess return over risk-free divided by portfolio standard deviation; >1 generally good; distinguishes skill from excessive risk/luck.
- **Sortino ratio** [indicator] — (Rp-Rf)/σd, same numerator divided by downside deviation only, counts only bad risk; higher = more return per unit bad volatility.
- **Risk-adjusted returns** [concept] — Both ratios measure risk-adjusted return but differ on what risk means; distinction can change conclusions evaluating strategies/portfolios/backtests.
- **Overfitting / multiple testing inflating Sharpe** [risk-management] — Don't get excited by Sharpe 3-4+; testing many configurations can produce high Sharpe by pure chance, may not hold out-of-sample.
- **Upside vs downside volatility / skew** [concept] — Sharpe penalizes all volatility including helpful upside; graphics contrast positive skew (Sortino) vs negative skew (Sharpe).
- **Standard deviation, R-squared, beta, alpha (table)** [indicator] — Shown in on-screen fund table columns alongside Sharpe ratio (values for sample funds).

### 171. @mar_antaya — https://www.instagram.com/reel/DTn8z4lko4h/ (posted 2026-01-17)

- **ML model to predict next-day stock returns (NVDA)** [strategy] — Build ML model to predict tomorrow/next trading day returns / price of Nvidia using daily data from 2022 to today.
- **Alpaca Markets API** [tool-platform] — Free API to pull stock data; need API keys.
- **Feature engineering from technical indicators** [concept] — Features are how model understands market conditions; use metrics/technical indicators to inform model.
- **Volatility (feature)** [indicator] — Used as model feature.
- **Simple moving averages (feature)** [indicator] — Used as model feature.
- **RSI (feature)** [indicator] — Used as model feature.
- **Train/test split** [concept] — Split data into training and testing sets before running prediction.
- **Random Forest Regressor** [tool-platform] — Model used to make predictions.
- **Mean absolute error** [indicator] — Printed to evaluate model alongside predicted price.
- **Predicted vs actual price visualization** [other] — Visualization to understand/interpret model predictions, interpretation deferred to part 2.

### 172. @wsj — https://www.instagram.com/reel/DSDEoKtjcai/ (posted 2025-12-09)

- **Shiller P/E (CAPE)** [indicator] — Gold-standard market valuation metric based on last 10 years earnings adjusted for inflation; early version by Ben Graham, popularized by Robert Shiller. Broke above 40 in October, only higher at tech bubble peak.
- **High Shiller P/E → low/negative forward returns** [concept] — High value implies overvalued, low medium-term returns; every cyclical peak followed by decade of negative real S&P 500 returns; expect low returns coming years / tough times.
- **Corporate profitability / margin reversal risk** [market-structure] — Dismisses 'companies better/more profitable' argument: corporate taxes and workers' share of output already very low, massive federal deficit and aging workforce could reverse margin trends.
- **AI productivity vs valuation** [concept] — Even serious AI productivity boost would need transformational long-lasting effect just to bring valuations back to average.

### 173. @mechanical.stan — https://www.instagram.com/reel/DSyNoK0jsb6/ (posted 2025-12-27)

- **Signal processing approach to markets (Jim Simons)** [strategy] — Treat market not as guessing game but signal processing problem; prices are signal, randomness noise; market data like noisy sensor measurements.
- **Statistical patterns buried in noise** [concept] — Look for tiny statistical patterns others can't see, individually almost meaningless.
- **Probability theory** [tool-platform] — Tool used to find patterns in noise.
- **Time-series analysis** [tool-platform] — Tool used to find patterns in noise.
- **Fourier-style thinking** [tool-platform] — Tool used to find patterns in noise.
- **Combining thousands of weak signals** [strategy] — Combine thousands of weak signals; when combined/automated produced most successful hedge fund / highest sustained returns (Renaissance Technologies claim).
- **Automating trades / removing human emotion** [psychology] — Automate trades and remove human emotion so math wins; no insider trading/shortcuts, algorithms exploiting market structure others ignored.

### 174. @madhavkamra — https://www.instagram.com/reel/DSJXywIEa-5/ (posted 2025-12-11)

- **AI hedge fund agent (multi-agent)** [tool-platform] — Mini hedge fund on laptop; reads market data, fundamentals, financial statements, news and gives exact trade position/portfolio allocation. Hashtags mention n8n/OpenAI.
- **Daily market data for every stock (data source)** [other] — First gathers daily market data for every stock.
- **Company fundamentals & financial statements (data source)** [other] — Pulls fundamentals and financial statements into dataset.
- **News articles last 24 hours (data source)** [other] — Pulls all news articles from last 24 hours, aggregates everything into one clean dataset.
- **Simulated legendary investor agents** [strategy] — Runs dataset through five simulated managers — Steve Cohen, Charlie Munger, Warren Buffett, Bill Ackman, Ray Dalio — each gives perspective/reasoning/strategy as they think.
- **Risk management agent (final layer)** [risk-management] — All investor outputs go through final risk management agent producing exact trade position or portfolio allocation.

### 175. @mirkovicdev — https://www.instagram.com/reel/DQCBZ1WCIML/ (posted 2025-10-20)

- **Bloomberg Terminal** [tool-platform] — $30,000/year for data access, UI unchanged decades / ugly, no Python per on-screen; beginners think they need professional tools but don't.
- **OpenBB** [tool-platform] — Free open-source alternative for quants/analysts/developers; real market data, macro indicators, full/native Python SDK integration, beautiful interface; analyze stocks, build trading models, study macro from code editor.

### 176. @julias.algos — https://www.instagram.com/reel/DQXE-zfEYti/ (posted 2025-10-28)

- **Quant researcher role** [other] — Idea generators living in code/math hunting patterns in data.
- **Factor models** [concept] — Bread and butter of quant researchers.
- **Regression** [concept] — Bread and butter of quant researchers.
- **Sharpe ratio** [indicator] — Bread and butter term for quant researchers.
- **Quant developer role / trading systems engineering** [other] — Engineers turn ideas into fully ready trading systems, ensure system doesn't crash mid-trade.
- **Backtesting (building backtests)** [concept] — Quant developers build the backtest.
- **Latency optimization** [market-structure] — Quant developers optimize for latency.
- **Quant trader role / P&L focus** [other] — Pilots actually making trades, monitoring/tweaking models designed by researchers/built by developers, care more about generating P&L than elegance.
- **Risk quant role** [risk-management] — Model tail events, run stress tests, monitor each desk's risk parameters within set limits; why firms survive bubble pops/trader mistakes.
- **Tail event modeling** [risk-management] — Risk quants model tail events.
- **Stress tests** [risk-management] — Risk quants run stress tests.

### 177. @irieti — https://www.instagram.com/reel/DSIXpbZDEha/ (posted 2025-12-11)

- **XGBoost decision-tree model for portfolio risk classification** [tool-platform] — ML model using XGBoost to classify portfolio risk levels Low/Medium/High.
- **Synthetic portfolio data** [other] — Generate synthetic portfolio data built with AI, automatically split train/test.
- **Train/test split 20%** [concept] — Config test_split 20%, fixed random seed, jobs=-1 use all CPU cores parallel.
- **Label encoding risk classes** [concept] — Encode Low/Medium/High as integers 0,1,2 because ML needs numeric targets.
- **Baseline model hyperparameters** [concept] — max_depth limited 3 complexity, learning rate and estimator trees to cover dataset without overfit; evaluated train and test.
- **Hyperparameter grid search (GridSearchCV)** [concept] — Grid controls tree complexity, learning speed, number trees, minimum leaf weight to reduce overfitting, row sampling per tree, feature sampling per tree; 3-fold CV trains every combination, select best by accuracy.
- **Cross-validation (5-fold)** [concept] — Config five-fold CV; tuned model cross-validated using five folds, CV score distributions shown.
- **Confusion matrix / feature importance / predicted probabilities** [indicator] — Detailed analysis generates predicted probabilities for test set; visuals include confusion matrices and feature importance rankings.

### 178. @julias.algos — https://www.instagram.com/reel/DSGMBwGErJG/ (posted 2025-12-10)

- **Yield curve** [indicator] — Curve claimed predicted every major recession/crash since 1960s; watch it instead of waiting for news.
- **Normal yield curve** [market-structure] — Normally long-term rates higher than short-term; longer money locked up more risk but more return.
- **Yield curve inversion (2Y > 10Y)** [indicator] — When two-year yield higher than ten-year that's inversion, bond market flashing red, recession on way. Signal flashed before dotcom burst, 2008 housing crisis, COVID.
- **Flat yield curve** [market-structure] — Shown as labeled state alongside normal/inverted in graphics.

### 179. @mirkovicdev — https://www.instagram.com/reel/DQ9O-iECMHW/ (posted 2025-11-12)

- **BloombergGPT** [tool-platform] — Bloomberg's LLM cost $3,000,000 and 53 days to train, can't update weekly without retraining.
- **FinGPT** [tool-platform] — Open-source finance LLM by researchers, lightweight fine-tune new data in hours under $300, 'ChatGPT for finance'; demo analyzing AAPL with chart/historical data/company info/news/prediction, GitHub repo.
- **RLHF adaptive risk profile** [concept] — Uses RLHF so it can learn your own risk profile and investing habits.
- **Fine-tuning finance LLM on new data** [concept] — New data fine-tuned in hours for under $300 vs retraining.

### 180. @jessinskip_ — https://www.instagram.com/reel/DQ5kYL2jRyF/ (posted 2025-11-10)

- **Google Finance AI tools** [tool-platform] — New AI-powered Google Finance upgrade; AI research capabilities to look at overall market, dive deep into earnings calls and revenue drivers, analyze stocks like NVIDIA, geopolitical risks. Early access, not sponsored per caption.
- **Self-directed / retail investor research** [concept] — Empowering self-directed investor to make informed decisions; trend of influx of retail investor discussed.
- **Earnings calls & revenue drivers analysis** [concept] — Use AI research to dive into earnings calls and revenue drivers.
- **Geopolitical risk analysis** [market-structure] — Platform offers insights into geopolitical risks.

### 181. @deltatrendtrading — https://www.instagram.com/reel/DP8MMh9DZFq/ (posted 2025-10-17)

- **Kelly Criterion** [risk-management] — Formula tells exactly how much to risk to maximize account growth / log of capital; f(Prob(win), Trade RR), on-screen z=(x-[(1-x)/y]). Uses historical win rate/probability and planned RR.
- **Historical win rate per strategy/model** [concept] — Step 1 derive reliable statistics for historical win rate for each strategy/model traded.
- **Risk-reward ratio (RR) input** [concept] — Plug planned RR and historical probability of profiting into Kelly; as RR increases win rate required for same Kelly proportion lowers.
- **Fractional Kelly** [risk-management] — Full Kelly too aggressive; professionals bet half/quarter Kelly. Example multiply raw Kelly by 0.25 conservative.
- **Position sizing = amount risked, not notional** [risk-management] — Fractional Kelly × total account = dollar amount to lose if trade loses, NOT notional position size; set stop loss accordingly. Example $100k, Kelly 0.05, quarter Kelly = $1,250 risk.
- **Minimizing probability of ruin / account blowup** [risk-management] — Fractional Kelly covers minimizing chances of blowing account, not just optimizing log capital; graph compares Kelly vs fixed bet capital growth.

### 182. @deltatrendtrading — https://www.instagram.com/reel/DPr9GiekRCk/ (posted 2025-10-11)

- **Kalman filters** [concept] — Quant firms use Kalman filters for all sorts of problems; optimally estimate state of dynamic system from noisy measurements.
- **Trust-weighting noisy signals** [concept] — Analogy driving in rain/snow/low visibility: assign trust-weights to eyes, GPS, memory of road depending how trustworthy/noisy each feels at moment.

### 183. @mirkovicdev — https://www.instagram.com/reel/DQUJyaYCPav/ (posted 2025-10-27)

- **NumPy** [tool-platform] — Mentioned as library everyone has heard of in quant Python stack.
- **pandas** [tool-platform] — Mentioned as library everyone has heard of.
- **CVXPY** [tool-platform] — For optimization; libraries power portfolio optimization.
- **QuantLib** [tool-platform] — For derivatives / option pricing.
- **PyPortfolioOpt** [tool-platform] — For portfolio construction / optimization.
- **Qlib** [tool-platform] — For AI-driven trading.
- **Quant Python stack applications** [concept] — Libraries power portfolio optimization, option pricing, algorithmic trading research; cheat sheet on use in real quant projects.

### 184. @julias.algos — https://www.instagram.com/reel/DQPsSqyklUe/ (posted 2025-10-25)

- **pandas (algo trading)** [tool-platform] — For data manipulation, one of 5 Python libraries for algo trading.
- **backtrader** [tool-platform] — For strategy simulation / backtesting.
- **TA-Lib** [tool-platform] — For technical indicators.
- **ccxt** [tool-platform] — For connecting to cryptocurrency exchanges.
- **NumPy (algo trading)** [tool-platform] — For computational speed.

### 185. @sharpresearch — https://www.instagram.com/reel/DQ_wCEujaUh/ (posted 2025-11-13)

- **Overfitting** [concept] — No.1 issue preventing tests generalizing: insights from testing on past data inherently overfit to specific data; strategies perform well in backtests fail live. Claimed reason 99% traders fail, not discipline/emotions/experience.
- **Efficient market / patterns may be coincidental** [market-structure] — In efficient market past patterns have no obligation to continue; any pattern identified over lookback window can be described as completely coincidental, even advanced strategies identify patterns with no substance on future data.
- **Train/test split to check generalization** [concept] — Reserve subset as test data; if patterns from training perform just as well on test, safely assume avoided overfitting.
- **Backtesting on past data** [concept] — Every test on past data risks overfit insights.

### 186. @therobinritter — https://www.instagram.com/reel/DOrOavZDXlL/ (posted 2025-09-16)

- **Trend following (don't predict)** [strategy] — Don't predict/guess tops/bottoms (get wrecked), follow trends; doubled portfolio $50k Apr 2025 to $100k Sept 2025 claim. Won't make crypto millionaire overnight but more profitable.
- **Dow theory trend persistence** [concept] — Charles Dow discovered over century ago once market starts moving one direction usually keeps going longer than people expect.
- **CGP Long Term Trend Indicator** [indicator] — Shows trend market currently in without figuring yourself; add via TradingView indicators search on Bitcoin chart.
- **Red-to-green entry / green-to-red exit rule** [strategy] — Enter position as soon as trend switches red to green, exit when switches green to red.
- **TradingView** [tool-platform] — Go tradingview.com, open Bitcoin chart, click indicators top-left, type CGP long term indicator.

### 187. @jackhneel — https://www.instagram.com/reel/DNj3M9lNPTJ/ (posted 2025-08-19)

- **Social arbitrage (Chris Camillo)** [strategy] — Analyze social media trends/TikTok comments to understand what people buying, trends dying, what's about to explode; claimed turned $20k into $80M+, portfolio up ~70% for 17 years straight.
- **TikTok comments as data source** [other] — Up at night reading TikTok comments vs Wall Street spreadsheets/data reports; gather information early with iPhone.
- **Consumer trend examples: Crocs, Labubu, 2020 crash** [concept] — Claimed predicted rise of Crocs, 2020 market crash, viral Labubu toys.

## Reels with no trading strategy/concept content

- @davecto — https://www.instagram.com/reel/DefsOYbtnK2/ — AI-agent market-research repo for solo founders (Reddit/X/YouTube/LinkedIn customer conversations); no trading content.
- @realrobertgutierrez — https://www.instagram.com/reel/Dew20Uzt8jD/ — Google AI agents designing/running lab DNA-aptamer experiments and digital-twin labs; no trading content.
- @zav_developer — https://www.instagram.com/reel/DeqPjGzjqD0/ — Pure AI-engineering content about Victor Taelin's tree-summarized AI memory system for orchestrator/subagent chats; no trading content.
- @cooper.simson — https://www.instagram.com/reel/DeLgn1itpX6/ — Pure AI-productivity content arguing for deleting most AI skills (Claude Code/Codex) in favor of a lean setup; no trading content.
- @voxaris_ai — https://www.instagram.com/reel/DcudS35xEg3/ — Promo/explainer for Google's TimesFM-3 time-series forecasting model for business data (sales, leads, traffic, inventory); no trading strategy or market content mentioned.
- @marc.kaz — https://www.instagram.com/reel/DbEK3bustQ7/ — Promo for Microsoft's open-source SkillOpt self-evolving AI agent skills; no trading strategy or market content mentioned.
- @bilawal.ai — https://www.instagram.com/reel/DccLLkoPCT1/ — Demo of open-source 'God's Eye View' geospatial/OSINT tracker for planes, ships, and satellites; no trading strategy or market content mentioned.
- @julian.aii — https://www.instagram.com/reel/DbtnB5PpxdI/ — AI prompt-engineering reel about a metaprompt with a Gauntlet/critique loop for software building; no trading content.
- @thomas_deroussel — https://www.instagram.com/reel/Dag8SFpt-aQ/ — AI agent loops explainer for Claude Code/Codex prompting; no trading content.
- @agentic.james — https://www.instagram.com/reel/DaR7Ycjj5e7/ — AI coding 'one big feature' methodology with orchestrate/plan/spec/implement/reviewloop agents; no trading content.
- @agentic.james — https://www.instagram.com/reel/DaLg2dBjQah/ — Open-source repo comprehension tools (opensrc + graphify) for AI coding agents; no trading content.
- @prompteafacil — https://www.instagram.com/reel/DZs1O8HPRLb/ — Spanish-language Claude Code loops tutorial (/spec, /build, /review skills); no trading content.
- @pabloinpublic — https://www.instagram.com/reel/DZDW_9iu53l/ — Spanish-language review of a free Claude Code setup (code review, security workflows, research agent); no trading content.
- @nedz_reclassified — https://www.instagram.com/reel/DZvQvQ8TQU-/ — Google TimesFM time-series forecasting model for general/business data (revenue, units); no trading application mentioned.
- @cooper.simson — https://www.instagram.com/reel/DZwTet4h289/ — AI harness engineering explainer (model + harness = agent); no trading content.
- @vardy.mov — https://www.instagram.com/reel/DZg2-lVqvFg/ — AI agents/harness explainer (system prompt, memory, tools, context, subagents); no trading content.
- @agentic.james — https://www.instagram.com/reel/DY_23NMDR5L/ — Explains four layers of AI agent memory (workspace files, knowledge graph, transcript search, background processes); no trading content.
- @itsmariahbrunner — https://www.instagram.com/reel/DYEz8a-xGtX/ — Five Claude prompting cheat codes (ELI5, pre-mortem, steelman, red team, first principles); no trading content.
- @jens.heitmann — https://www.instagram.com/reel/DW43RJUkVp2/ — Three new Claude Code commands (/ultraplan, /powerup, /insights); no trading content.
- @wassimyounes_ — https://www.instagram.com/reel/DYQU3CTgHMy/ — Promotes 'Pulse', a self-evolving autonomous Claude Code work loop; no trading content.
- @chase.h.ai — https://www.instagram.com/reel/DWaZnjwN3Fq/ — Introduces OpenSpace, a tool that self-improves AI agent skills; no trading content.
- @artificial.isabel — https://www.instagram.com/reel/DV09StsDI2d/ — A meta-prompt trick for Claude Code/Figma design-to-code self-verification; no trading content.
- @michellescomputer — https://www.instagram.com/reel/DXQcspQjYid/ — Explains AI 'harness engineering' for agents like Claude Code/Codex/OpenClaw; no trading content.
- @michellescomputer — https://www.instagram.com/reel/DWC_I1IDURZ/ — Argues agent quality comes from the harness/environment, not the model; no trading content.
- @landonbtw — https://www.instagram.com/reel/DX9mpZ7O2mQ/ — A 'Council' prompt that makes Claude answer as five advisor personas to avoid sycophantic AI answers; no trading content.
- @slashdevhq — https://www.instagram.com/reel/DXz_OeAkcMX/ — Promotes GitNexus, a browser tool that maps codebases into a knowledge graph with a RAG chat agent; no trading content.
- @startscalr_sohum — https://www.instagram.com/reel/DXphQ19gTeo/ — Promotional reel about Claude Code best-practice skills repo (agents, commands, hooks, MCP), no trading content.
- @pabloinpublic — https://www.instagram.com/reel/DXcWjL0jLsd/ — Spanish tech tip about find-skills for Claude Code skills, no trading content.
- @buildwithneej — https://www.instagram.com/reel/DW63vgJEZar/ — Developer tool Nexus/GitNexus knowledge graph for Claude Code codebase, no trading content.
- @lostandlucky — https://www.instagram.com/reel/DV6UXhekUC6/ — AI agent abstraction/file-tree workflow rant (LangChain, Semantic Kernel), no trading content.
- @the.new.ai.gen — https://www.instagram.com/reel/DWSqju5iEzp/ — CLAUDE.md template sections for Claude Code, no trading content.
- @keshavsuki — https://www.instagram.com/reel/DWEcdxqjuyN/ — Five-layer Claude Code memory architecture (CLAUDE.md, primer.md, Obsidian), no trading content.
- @realrobertgutierrez — https://www.instagram.com/reel/DWCECmKjUF_/ — NVIDIA NemoClaw safer OpenClaw agent stack launch, no trading content.
- @thad.codes — https://www.instagram.com/reel/DVIDFk3ERNv/ — Claude Code productivity tip: CLAUDE.md self-improvement loop workflow, no trading content.
- @lostandlucky — https://www.instagram.com/reel/DVrqtreD-ub/ — AI workflow advice: build markdown files/folder structures for Claude Code instead of standalone agents; no trading content.
- @askdatadawn — https://www.instagram.com/reel/DR2BVMzDQb9/ — NFL game prediction tutorial using logistic regression — no trading/market content.
- @shawn.builds — https://www.instagram.com/reel/DNM8aS6y3dh/ — Caption-only promo for a vibe-coding stack / Udemy Cursor course — no trading content.
- @eczachly — https://www.instagram.com/reel/DPorFX0kdjv/ — Data/AI engineering pipeline stack (Spark, S3, Dagster, Kafka, Power BI, Claude, Milvus, n8n) — no trading content.
- @sina.growthtech — https://www.instagram.com/reel/DKFkX-AuSUx/ — AI app-building workflow using a changelog markdown file — no trading content.
- @helloryans — https://www.instagram.com/reel/DN_U-kmDOYF/ — Three GitHub developer tools (Gitingest, GitDiagram, DeepWiki) — no trading content.
- @agentic.james — https://www.instagram.com/reel/DQXjZKzkkeH/ — NotebookLM vibe-coding prompt/context workflow — no trading content.
- @sina.growthtech — https://www.instagram.com/reel/DQacdDCkkrA/ — Cursor + Supabase backend setup tutorial for apps — no trading content.
- @vardy.mov — https://www.instagram.com/reel/DM3oYgVxa4-/ — Hackathon vibe-coding stack/workflow — no trading content.
- @angus.sewell — https://www.instagram.com/reel/DQnCO5NCjR2/ — Startup shipping mindset and software tool showcase — no trading content.
- @julianisdoing — https://www.instagram.com/reel/DM-pWosthEJ/ — Caption-only Claude app-building stack for non-developers — no trading content.
- @askcatgpt — https://www.instagram.com/reel/DPPDbMbj9i8/ — Bolt + Claude Code vibe-coding announcement/demo — no trading content.
- @nick_saraev — https://www.instagram.com/reel/DMAVHcWvaPV/ — Free AI API key websites (Google AI Studio, OpenRouter, Groq) — no trading content.
- @sina.growthtech — https://www.instagram.com/reel/DMI7HQ8ysQ5/ — How to write a PRD for vibe-coding apps — no trading content.

## Not covered

- 5 carousels and 3 ads in the folder (you asked for reels)
- 13 items the folder lists but Instagram would not return (likely deleted or made private)
