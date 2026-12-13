
## Part A: implementation facts

### A1. Coin sets

All 20 coins of the first three sets are established; of the 96 "new" coins, 33 are established and 63 are newer (53 established in total). First trading date is the first daily candle on Binance (ml/universe.py, `main`, stored in data/ml/bt_univ_list.csv).

| Set | Coins | When it was used |
| --- | --- | --- |
| Development (7) | BTC 2017-08-17, ETH 2017-08-17, BNB 2017-11-06, ADA 2018-04-17, XRP 2018-05-04, LINK 2019-01-16, SOL 2020-08-11 (all established) | Trend choice (BTC only), band sweep, then the sensitivity sweep |
| First round (3) | DOGE 2019-07-05, DOT 2020-08-18, AVAX 2020-09-22 (all established) | Held out for the band width (k=8 pre-registered 12 Dec 18:29 UTC); in-sample for the 1.5R room rule |
| First holdout (10) | LTC 2017-12-13, XLM 2018-05-31, TRX 2018-06-11, ETC 2018-06-12, ATOM 2019-04-29, BCH 2019-11-28, UNI 2020-09-17, NEAR 2020-10-14, AAVE 2020-10-15, FIL 2020-10-15 (all established) | Pre-registered 12 Dec |
| New (96 in the list; 95 traded) | Full list below; 33 established, 63 newer. BLURUSDT produced no trade. | Pre-registered 13 Dec |

**Where the first-round coins sit:** they are inside the report's "Development set, 10 coins" row (151 trades, +0.32R). On their own, at k=8 with the 1R room rule then in force, they made 56 trades, +15.61R, +0.279R (DOGE n=15, −2.81R; AVAX n=25, +12.12R; DOT n=16, +6.29R). Source: data/ml/bt_zones_oos.csv.

<details><summary>The 96 "new" coins: first trading date, established, trades</summary>

| Coin | First trading date | Established | Trades |
| --- | --- | --- | --- |
| VETUSDT | 2018-07-25 | yes | 24 |
| ZILUSDT | 2019-02-19 | yes | 9 |
| FETUSDT | 2019-02-28 | yes | 10 |
| BATUSDT | 2019-03-04 | yes | 21 |
| ZECUSDT | 2019-03-21 | yes | 14 |
| IOSTUSDT | 2019-03-22 | yes | 29 |
| DASHUSDT | 2019-03-28 | yes | 23 |
| ONEUSDT | 2019-06-01 | yes | 17 |
| ALGOUSDT | 2019-06-22 | yes | 11 |
| CHZUSDT | 2019-09-06 | yes | 16 |
| HBARUSDT | 2019-09-29 | yes | 12 |
| STXUSDT | 2019-10-25 | yes | 7 |
| KAVAUSDT | 2019-10-25 | yes | 8 |
| RLCUSDT | 2019-11-14 | yes | 13 |
| OGNUSDT | 2020-01-09 | yes | 18 |
| LSKUSDT | 2020-02-06 | yes | 10 |
| COTIUSDT | 2020-02-26 | yes | 29 |
| COMPUSDT | 2020-06-25 | yes | 9 |
| ZENUSDT | 2020-07-06 | yes | 20 |
| VTHOUSDT | 2020-07-17 | yes | 17 |
| JSTUSDT | 2020-08-11 | yes | 35 |
| SANDUSDT | 2020-08-14 | yes | 17 |
| CRVUSDT | 2020-08-15 | yes | 16 |
| NMRUSDT | 2020-08-19 | yes | 24 |
| RSRUSDT | 2020-08-27 | yes | 14 |
| TRBUSDT | 2020-08-29 | yes | 22 |
| RUNEUSDT | 2020-09-04 | yes | 24 |
| INJUSDT | 2020-10-21 | yes | 19 |
| AUDIOUSDT | 2020-10-23 | yes | 9 |
| AXSUSDT | 2020-11-04 | yes | 11 |
| AVAUSDT | 2020-11-24 | yes | 24 |
| SKLUSDT | 2020-12-01 | yes | 21 |
| GRTUSDT | 2020-12-17 | yes | 11 |
| CELOUSDT | 2021-01-05 | no | 22 |
| CKBUSDT | 2021-01-26 | no | 17 |
| CAKEUSDT | 2021-02-19 | no | 18 |
| DODOUSDT | 2021-02-19 | no | 12 |
| ALICEUSDT | 2021-03-15 | no | 24 |
| SUPERUSDT | 2021-03-25 | no | 15 |
| CFXUSDT | 2021-03-29 | no | 12 |
| SHIBUSDT | 2021-05-10 | no | 11 |
| ICPUSDT | 2021-05-11 | no | 9 |
| ARUSDT | 2021-05-14 | no | 21 |
| GTCUSDT | 2021-06-10 | no | 14 |
| PHAUSDT | 2021-06-25 | no | 20 |
| DEXEUSDT | 2021-07-23 | no | 19 |
| QNTUSDT | 2021-07-29 | no | 21 |
| RAYUSDT | 2021-08-10 | no | 18 |
| MINAUSDT | 2021-08-10 | no | 15 |
| GALAUSDT | 2021-09-13 | no | 16 |
| RADUSDT | 2021-10-07 | no | 12 |
| RAREUSDT | 2021-10-11 | no | 11 |
| MOVRUSDT | 2021-11-08 | no | 12 |
| QIUSDT | 2021-11-15 | no | 10 |
| AMPUSDT | 2021-11-23 | no | 3 |
| GLMRUSDT | 2022-01-11 | no | 16 |
| API3USDT | 2022-01-21 | no | 14 |
| APEUSDT | 2022-03-17 | no | 11 |
| LDOUSDT | 2022-05-09 | no | 22 |
| OPUSDT | 2022-06-01 | no | 11 |
| LUNCUSDT | 2022-09-09 | no | 11 |
| APTUSDT | 2022-10-19 | no | 18 |
| MAGICUSDT | 2022-12-12 | no | 12 |
| SYNUSDT | 2023-02-22 | no | 16 |
| PROMUSDT | 2023-03-17 | no | 18 |
| ARBUSDT | 2023-03-23 | no | 14 |
| SUIUSDT | 2023-05-03 | no | 11 |
| PEPEUSDT | 2023-05-05 | no | 8 |
| FLOKIUSDT | 2023-05-05 | no | 7 |
| PENDLEUSDT | 2023-07-03 | no | 16 |
| WLDUSDT | 2023-07-24 | no | 10 |
| SEIUSDT | 2023-08-15 | no | 18 |
| CYBERUSDT | 2023-08-15 | no | 14 |
| ARKUSDT | 2023-09-22 | no | 8 |
| TIAUSDT | 2023-10-31 | no | 9 |
| MEMEUSDT | 2023-11-03 | no | 9 |
| ORDIUSDT | 2023-11-07 | no | 19 |
| BEAMXUSDT | 2023-11-14 | no | 13 |
| BLURUSDT | 2023-11-24 | no | 0 |
| JTOUSDT | 2023-12-07 | no | 14 |
| BONKUSDT | 2023-12-15 | no | 13 |
| ACEUSDT | 2023-12-18 | no | 7 |
| AIUSDT | 2024-01-04 | no | 7 |
| ALTUSDT | 2024-01-25 | no | 8 |
| PYTHUSDT | 2024-02-02 | no | 10 |
| STRKUSDT | 2024-02-20 | no | 9 |
| PORTALUSDT | 2024-02-29 | no | 16 |
| WIFUSDT | 2024-03-05 | no | 6 |
| BOMEUSDT | 2024-03-16 | no | 9 |
| ETHFIUSDT | 2024-03-18 | no | 18 |
| ENAUSDT | 2024-04-02 | no | 12 |
| WUSDT | 2024-04-03 | no | 6 |
| SAGAUSDT | 2024-04-09 | no | 9 |
| TAOUSDT | 2024-04-11 | no | 17 |
| REZUSDT | 2024-04-30 | no | 8 |
| BBUSDT | 2024-05-13 | no | 12 |

</details>

### A2. Band and ATR smoothing

**The band is fixed at the breakout candle.** It does not move while the limit order waits or while the trade is open. The **24-hour smoothing is trailing**.

- **Band:** `b = b5.iat[k]` is read at breakout bar k. Entry `E = p + s·b` and stop `S = p − s·b` are set once, and `simulate` receives those fixed values.
- **Smoothing:** `b5 = 8 × atr(m5).resample("1h").mean().rolling(24, min_periods=1).mean()`. pandas `rolling` is right-aligned (trailing). The hourly mean for bar k uses only the 5-minute bars inside hour k, which are known at that bar's close, when the breakout is decided.
- **ATR:** `atr` is a 14-bar trailing mean of true range, with `bfill` only to fill the first bars of the series.

Checked: ml/bt_zones_all.py `run_coin`; ml/daily_nodes.py `atr`; ml/bt_strategy.py `simulate`.

### A3. Red-line prices and lifetime

**A red line's price is fixed for the whole test, and that fixed price is computed from every pivot in the period, including future ones.** Lines never expire and are never removed.

- **How the price is set:** `levels()` clusters all 24-hour pivots between 1 Oct 2023 and the data end. The line price is the cluster median, and which lines exist depends on whole-period cluster scores.
- **What is point-in-time:** only the activation time, `known` = index of the 3rd pivot near the line + 24 bars.

This contradicts the report (see the top list, item 2).

Checked: ml/bt_zones_all.py `run_coin`; ml/swing_levels.py `pivots`, `levels`.

### A4. Price beyond the outermost green lines

**Red lines exist only strictly between two adjacent green lines, so no line exists beyond the outermost green lines.** But an entry can sit beyond a zone's boundary, because the entry is the band edge (line ± 2 × ATR(1h)). When that boundary is the outermost green line, no level lies ahead, the trade has no fixed target, and the room rule does not apply.

- **No-target trades:** 118 of the 1,679 (65 of the 861 established) had no target. All 118 had their entry beyond the outermost green line in the trade direction.
- **Entries beyond their own zone's bound:** 1,033 trades in total. In all but those 118, a further green line lay ahead.

Checked: ml/bt_zones_all.py `run_coin` (`if not lo < p < hi`) and `target`.

### A5. Same-bar stop and target

**The stop is assumed to come first** whenever a 5-minute bar touches both the stop and the +1R partial or the target, both before and after the partial.

- **Fill bar:** only the stop is checked on the fill bar. The +1R partial and the target cannot trigger in the bar where the trade fills.
- **Stopped in the fill bar:** yes, this can happen. It happened in 8 trades (6 established).

The 1-minute refinement in `simulate` (`m1`, `need`) is not used by bt_zones_all, which passes `{}`.

Checked: ml/bt_strategy.py `simulate`.

### A6. When the trail starts

**The trailing stop starts only after the +1R partial.** Before that the stop stays at the far band edge. At +1R the stop moves to entry + 0.3R, then trails at best − 0.7R and never moves back.

Checked: ml/bt_strategy.py `simulate` (the `if half:` branch).

### A7. Volume and "still trading" rules

**Both were measured once, on 13 Dec 2026 (about 12:30 UTC), not at each trade date.**

- **Volume:** the average quote volume of the last 90 daily candles.
- **Trading status:** status "TRADING" in exchangeInfo at that moment.

Per-trade 90-day dollar volume is now in trades.csv: hourly base volume × hourly close, a 90-day trailing average up to the day before the fill.

Checked: ml/universe.py `main`.

### A8. Start date and earlier data

**No reason for the 1 October 2023 start was recorded.** START = "2023-10-01" first appears when the daily line drawer was written (commit d54ee41, 12 Dec 2026, 10:45 UTC) and was carried into every later backtest.

**Data held locally:**

- 1-hour candles from 2018 for the 20 original coins (ml/dump_h1.py).
- 5-minute candles from 20 Sep 2023 only, for those 20 coins.
- Nothing for the other 95. Their data was downloaded inside GitHub Actions and deleted after each run.
- No 1-minute candles.

**Downloadable:** the code uses Binance's public data API (ml/history.py `btc_hourly`, data-api.binance.vision `/api/v3/klines`). It serves 1-minute and 5-minute klines back to each pair's listing date. Earlier 5-minute data for the 53 established coins can be fetched the same way, at about 2 minutes per coin per 3 years in Actions.

**Delisted pairs: not verified.** The klines endpoint takes a live symbol. Whether Binance's monthly archive files cover delisted pairs, and whether this setup can reach them, was not tested.

### A9. Origin of the no-weekend rule

**It is a practical constraint from the owner, not a test result.** On 13 Dec 2026 the owner asked for a one-month projection "on condition that it doesn't trade at weekends". The v2 backtest itself trades every day; the rule was applied only to the monthly projection. Weekend against weekday results are in C4.

### A10. Where each parameter came from

All times are 2026, UTC, from git history and data/ml/bt_zones_v2_oos2_prereg.txt.

| Parameter | How and where it was set | Evidence |
| --- | --- | --- |
| Green lines (10-day pivots, ±1.5%, 2 touches, 15% spacing) | Drawn and adjusted visually with the owner on BTC, then all coins, 12 Dec 10:45 to 16:00. No backtest selection. | ml/swing_levels.py, commit d54ee41 |
| Red lines (24h pivots, ±0.5%, 3 touches, 2.5% spacing) | Set when red lines were first drawn in the BTC tuning zone (59,365 to 73,914, Feb to Aug 2026), 12 Dec 17:31. Shown to the owner. | 19ef1e3 |
| 1 × ATR(1h) confirmation | Offered by me as the definition of "close beyond and moves away"; the owner chose that option, 12 Dec about 17:40. | bt_zone_h1.py, 4dbef9c |
| 108-hour midline + 24-hour slope | Compared on the BTC tuning zone only, 12 Dec 17:54. The owner's TradingView chart already showed "Ichimoku 108 26 5 2". | data/ml/bt_zone_h1_btc_trend.csv |
| Band width (k = 8 × ATR(5m)) | Owner's first spec was k=2. Swept k=3 to 16 on the 7 development coins, 12 Dec 18:24. k=8 was pre-registered at 18:29 and tested on DOGE/AVAX/DOT. | e90d030, da139b0 |
| 1.5R room rule | One-at-a-time sweep on 10 coins (7 + 3), base room 1R, 12 Dec 18:53. 1.5R was the best setting and became v2 at 18:59. | c0fc48b, data/ml/bt_sweep_summary.csv |
| Partial at 1R, stop to +0.3R, trail 0.7R | Already in the stage-1 backtester at its first commit (bb55d98, 12 Dec 09:00) as the owner's "old management". Its origin before that is not recorded. Never optimised; sensitivities in the sweep below. | ml/bt_strategy.py |

**Trend choice on the BTC tuning zone** (12 Dec 17:54):

| Trend filter | Trades | Win | Total R | Avg R |
| --- | --- | --- | --- | --- |
| none | 11 | 55% | −0.87 | −0.08 |
| daily node | 7 | 43% | −1.85 | −0.26 |
| daily leg | 6 | 67% | +0.52 | +0.09 |
| daily line | 5 | 40% | −1.40 | −0.28 |
| 2 of 3 | 1 | 0% | −1.26 | −1.26 |
| **1h 108 midline (chosen)** | 5 | 80% | +1.61 | +0.32 |

**Band sweep on the 7 development coins** (12 Dec 18:11 to 18:24; room 1R):

| k × ATR(5m) | ≈ × ATR(1h) | Trades | Total R | Avg R |
| --- | --- | --- | --- | --- |
| 2 | 0.5 | 910 | −120.8 | −0.133 |
| 3 | 0.75 | 601 | −69.2 | −0.115 |
| 4 | 1.0 | 398 | +6.9 | +0.017 |
| 5 | 1.25 | 265 | +10.1 | +0.038 |
| 6 | 1.5 | 198 | +18.2 | +0.092 |
| **8** | **2.0** | **142** | **+30.3** | **+0.214** |
| 10 | 2.5 | 103 | +25.1 | +0.244 |
| 12 | 3.0 | 93 | +21.9 | +0.236 |
| 16 | 4.0 | 64 | +13.2 | +0.207 |

**One-at-a-time sensitivity on 10 coins** (12 Dec 18:53; base = k=8, room 1R, 198 trades, +0.232R):

| Setting | Trades | Avg R | t |
| --- | --- | --- | --- |
| room 1.5R (chosen) | 151 | +0.320 | 3.76 |
| room 2R | 123 | +0.315 | 3.34 |
| no partial | 198 | +0.260 | 3.09 |
| trend slope 48h | 176 | +0.258 | 3.28 |
| expiry 24h | 167 | +0.236 | 2.92 |
| line min 2 touches | 206 | +0.234 | 3.18 |
| expiry 7d / stop to entry+0 / base | 198 | +0.232 | 3.11 |
| pivot 48h | 185 | +0.231 | 3.08 |
| confirmation 2 × ATR(1h) | 139 | +0.229 | 2.69 |
| trail 1R | 198 | +0.228 | 2.99 |
| line min 4 touches | 179 | +0.228 | 2.92 |
| trend slope 12h | 204 | +0.227 | 3.08 |
| band 10 × ATR(5m) | 144 | +0.225 | 2.72 |
| confirmation 0.5 × ATR(1h) | 207 | +0.209 | 2.85 |
| expiry 72h | 192 | +0.209 | 2.78 |
| partial at 1.5R | 198 | +0.208 | 2.27 |
| trail 0.5R | 198 | +0.192 | 2.71 |
| no trend filter | 280 | +0.188 | 3.00 |
| room 0.5R | 270 | +0.187 | 3.06 |
| pivot 12h | 203 | +0.077 | 1.04 |
| band 6 × ATR(5m) | 266 | +0.077 | 1.18 |

**Later variants:** all run after v2 was frozen; none adopted.

| When | Variant | Coins | Result |
| --- | --- | --- | --- |
| 12 Dec 09:00 to 10:00 | Stage 1: hand-picked nodes, daily trend variants | 7 coins | No robust edge (exact figures in data/ml/bt_*_trades.csv of that stage) |
| 12 Dec 22:42 | Daily-node rule for red-on-green lines | 10 + 10 | Node trades 0.00R with the 1h trend filter (n=199); reverted at 22:48 |
| 12 Dec 23:38 | Volatility-scaled spacing | 20 coins | Avg fell to +0.115 and +0.042 |
| 13 Dec 09:58 | Step lines | 20 coins + gold | 330 trades, +0.246R; gold −8.0R |
| 13 Dec 15:52 | Exit variants M1 to M7 and frequency variants F1 to F3 | 115 coins | data/ml/bt_univ2_*.csv |
| 13 Dec 19:43 | 15-minute lines | 53 established + 20 coins | About 0R |

**Pre-registered out-of-sample runs:**

| Date | Run | Trades | Avg R |
| --- | --- | --- | --- |
| 12 Dec | DOGE/AVAX/DOT | 56 | +0.279 |
| 12 Dec | 10 holdout coins | 146 | +0.263 |
| 12 Dec | Gold (PAXG) | 14 | +0.45 |
| 13 Dec | Gold (XAU/USD) | 48 | −0.24 |
| 13 Dec | Silver | 26 | −0.02 |
| 13 Dec | WTI | 40 | +0.25 |
| 13 Dec | Universe (95 new coins) | 1,382 | +0.092 |

### A11. Which figures are right

**All coins: 1,679 trades, +0.1272R. Established: 861 trades, +0.1852R. Newer: 818 trades, +0.0662R.**

- **The 860:** it came from the 13 Dec 15:52 rerun (data/ml/bt_univ2_*.csv, variant F0). That rerun used later data ends, so red lines changed (see A3). It has 1,677 trades: established 860 at +0.1840R, newer 817.
- **Break-even:** 50.1% for established coins and 50.4% for all coins, as given in the top list. "About 51%" was wrong.

### A12. Timezone, shorts and live setup

**Daily bars and the weekend are both in UTC.**

- **Daily bars:** pandas `resample("1D")` on UTC timestamps (ml/bt_strategy.py `load`).
- **Weekend:** in the projection, the fill time's weekday in UTC.

**Shorts:** the data is Binance spot, and spot cannot be shorted directly. Live shorts would need margin borrowing or perpetual futures; nothing has been decided. Funding and borrow costs are not modelled.

**What the owner has said:** they are in the UK (Europe/London) and want "this agent" to trade a £1,000 account with no weekend entries. An hourly Telegram bot already exists for alerts. Exchange, account country and whether execution is automated have not been discussed.
