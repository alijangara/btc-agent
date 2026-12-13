# Answers to the reviewer's request: v2 facts, trade log and two bounding runs

Prepared 13 December 2026. The v2 rules were not changed. The logging rerun reproduces the original run exactly: 1,679 trades, every trade's R identical (max difference 7e-15), 17,282 rows including skips.

## Not answered, not reproduced, or contradicting the report

**Contradictions with the report (corrected figures):**

1. **Established count:** it is **861 trades, +0.1852R** (n=861), not 860. Newer coins: 818 trades, +0.0662R. 861 + 818 = 1,679. The "860" came from a later rerun (13 Dec, 15:52 UTC) whose data ended a few hours later; that rerun produced 1,677 trades (see item 2).
2. **Red lines are not point-in-time.** Only their activation time is: a line becomes usable 24 hours after its third pivot. Its price, and whether it exists at all, come from clustering every pivot in the whole test period, future pivots included. Evidence: the later rerun gave ACEUSDT two new lines and moved NMRUSDT's 8.15 line to 8.155, which removed two trades. The report's statement that "red lines and all trade decisions are point-in-time" is wrong.
3. **Break-even win rate is 50.1%, not about 51%.** Established: average win +1.0157R (n=510), average loss −1.0215R (n=351). All coins: break-even 50.4%; average win +1.0023R (n=952), average loss −1.0187R (n=727). The report's "1.02 and 1.02" is right only for established coins, after rounding.
4. **Maximum concurrent open trades is 8 for established coins and 15 for all coins**, counting all entries. The report's "7" came from the weekday-only subset used in the monthly projection.
5. **The band-sweep chart omitted two runs:** k=3 (0.75 × ATR(1h)) gave 601 trades at −0.115R, and k=5 (1.25 × ATR(1h)) gave 265 trades at +0.038R.
6. **Part D, run 2 (green lines frozen at 30 June 2025):** the second-half edge on established coins falls to **+0.0654R (n=176, t=0.81)**. On the same coins with v2 lines it is +0.2085R (n=344). Most of the established-coin edge in the second half depends on daily levels drawn with future data.
7. **The "Development set" row (10 coins) includes the 3 first-round coins.** Those 3 were out-of-sample for the band width but in-sample for the 1.5R room rule, which was chosen on all 10.

**Could not answer or determine:**

- **Test start date:** why the test starts on 1 October 2023 was not recorded (A8).
- **Management settings:** where the 1R partial, 0.3R and 0.7R settings came from before 12 December 2026 is not in the repository history (A10).
- **Delisted pairs:** whether their candles can be downloaded was not verified. This sandbox has no network access to Binance, and no test was run (A8).
- **Live setup:** the owner has not specified the exchange, the account country, or whether execution is automated (A12).
- **Excursions:** these are measured on 5-minute bar extremes. Within a bar, the order of high and low is unknown, so the fill bar and the exit bar can overstate both the worst and best excursion (Part B note).

**Files delivered:**

| File | Content |
| --- | --- |
| trades.csv | 1,679 trades |
| skipped_signals.csv | 15,603 skipped signals |
| weekly_R.csv | 167 weeks |
| monthly_R.csv | 39 months |
| C*_*.csv, D_results.csv | Tables behind Parts C and D |

**Code:**

- **Export:** ml/bt_review_export.py, which ran in .github/workflows/review_export.yml.
- **Analysis:** ml/review_analysis.py.
- **Logging fields:** added to ml/bt_zones_all.py in run_coin. These change no decision; the v2 and first-holdout files reproduce row for row.

## Part B notes: trades.csv and skipped_signals.csv

**trades.csv has 1,679 rows, one per trade, and every requested column. Empty cells mean the event did not happen:**

- **target, target_R:** empty for the 118 trades with no level ahead (A4).
- **partial_t, partial_px:** empty for the 727 trades that never reached +1R.

**How the columns are defined:**

- **Times:** all UTC. breakout_close_t is the close of the breakout candle. confirmation_bar_close_t is the close of the 1-hour bar in which price first reached 1 × ATR(1h) beyond the band; the exact minute is not recorded by the code.
- **coin_set:** development (7), first round (3), first holdout (10) or new.
- **first_trading_date:** the first daily candle on Binance.
- **vol90_usd_at_fill:** the average daily dollar volume of the 90 days before the fill day, from hourly base volume × hourly close. This approximates quote volume.
- **red_line_pivots:** pivots in the line's full-period cluster (the same count used to select it).
- **atr1h_at_breakout:** ATR(1h) at the breakout bar. The band uses the smoothed 5-minute ATR, so band_half_width is given separately.
- **Excursions (worst/best, in R from entry):** measured on 5-minute bar extremes from the fill bar to the exit bar. The order of high and low inside a bar is unknown, so the fill and exit bars can overstate them. A stopped trade can show a worst value beyond −1R for this reason.
- **Fill quality:** beyond_entry_fillbar_pct and beyond_entry_first_hour_pct give how far price traded past the limit, as a percentage of price.
- **n_other_open:** trades on any coin open at the fill moment.
- **btc_trend_at_fill:** BTC's own 108-hour trend filter (up, down or neutral) on the hour before the fill.

**skipped_signals.csv has 15,603 rows:** every confirmed breakout that did not become a counted trade.

| Reason | Signals |
| --- | --- |
| Room rule | 9,103 (red line blocking 7,479, green 1,624) |
| Trend filter | 6,059 |
| Price never returned before the data end | 436 |
| Filled but still open at the data end, excluded from all totals | 5 |

There is no "weekend" reason, because the v2 backtest has no weekend rule.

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

## Part C: analyses of the 1,679 trades

"First" = fills before 1 Jul 2025, "second" = from 1 Jul 2025. t = per-trade mean / standard error (trades treated as independent). Every average is shown with its trade count.


### C1. Longs and shorts

Both sides are positive on established coins in both halves. On all coins, longs earned almost nothing in the second half (+0.0158R, n=366).

| set | half | side | trades | win % | avg R | t |
| --- | --- | --- | --- | --- | --- | --- |
| established | both | long | 399 | 60.4% | +0.2011 | 3.89 |
| established | both | short | 462 | 58.2% | +0.1714 | 3.52 |
| established | first | long | 226 | 60.6% | +0.2335 | 3.30 |
| established | first | short | 226 | 55.8% | +0.1317 | 1.87 |
| established | second | long | 173 | 60.1% | +0.1588 | 2.11 |
| established | second | short | 236 | 60.6% | +0.2094 | 3.11 |
| all | both | long | 761 | 55.6% | +0.0905 | 2.44 |
| all | both | short | 918 | 57.6% | +0.1577 | 4.58 |
| all | first | long | 395 | 58.0% | +0.1596 | 3.05 |
| all | first | short | 437 | 57.2% | +0.1556 | 3.10 |
| all | second | long | 366 | 53.0% | +0.0158 | 0.30 |
| all | second | short | 481 | 58.0% | +0.1596 | 3.37 |

### C2. Established coins without the tuning coins

Removing the coins used to set or check parameters lowers the established average from +0.1852R (n=861) to +0.1291R (n=564), still positive in both halves.

| established coins | half | trades | win % | avg R | t |
| --- | --- | --- | --- | --- | --- |
| excl. development 10 (43 coins) | both | 710 | 58.0% | +0.1566 | 4.02 |
|  | first | 375 | 57.3% | +0.1615 | 2.95 |
|  | second | 335 | 58.8% | +0.1510 | 2.73 |
| excl. development 10 + holdout 10 (33 coins) | both | 564 | 57.1% | +0.1291 | 2.99 |
|  | first | 302 | 56.0% | +0.1266 | 2.10 |
|  | second | 262 | 58.4% | +0.1320 | 2.14 |

### C3. Weekly and monthly R

Weekly R stays significant after a Newey-West correction (4 lags). The best single month (Nov 2024) holds 18% of established-coin R and 20% of all-coin R.

| Set | Weeks | Mean R/week | t (Newey-West, 4 lags) | t (plain) |
| --- | --- | --- | --- | --- |
| established | 167 | +0.9547 | **4.22** | 3.78 |
| all | 167 | +1.2790 | **3.89** | 3.45 |

| Set, half (weeks from 30 Jun 2025 = second) | Weeks | Mean R/week | t (NW 4) |
| --- | --- | --- | --- |
| established, first | 91 | +0.9328 | 2.62 |
| established, second | 76 | +0.9809 | 3.49 |
| all, first | 91 | +1.4886 | 2.71 |
| all, second | 76 | +1.0281 | 2.86 |

| Set | Total R | Best month | Share | Best 3 months | Share | Losing months |
| --- | --- | --- | --- | --- | --- | --- |
| established | 159.4303 | 2024-11 (+29.22R) | 18.3% | 2024-11, 2024-02, 2024-06 | 36.3% | 10 of 39 |
| all | 213.5978 | 2024-11 (+42.69R) | 20.0% | 2024-11, 2024-06, 2024-02 | 43.0% | 10 of 39 |

Weekly series: weekly_R.csv (weeks start Monday, UTC; empty weeks included as 0). Monthly series: monthly_R.csv.

### C4. Weekend against weekday entries

Over the whole period, weekend and weekday entries earn about the same. In the second half, weekend entries were weak: +0.0703R (n=112) on established coins.

| set | half | entry day | trades | win % | avg R | t |
| --- | --- | --- | --- | --- | --- | --- |
| established | both | weekday | 626 | 59.3% | +0.1905 | 4.55 |
| established | both | weekend | 235 | 59.2% | +0.1709 | 2.57 |
| established | first | weekday | 329 | 56.5% | +0.1527 | 2.58 |
| established | first | weekend | 123 | 62.6% | +0.2625 | 2.84 |
| established | second | weekday | 297 | 62.3% | +0.2324 | 3.94 |
| established | second | weekend | 112 | 55.4% | +0.0703 | 0.74 |
| all | both | weekday | 1205 | 56.3% | +0.1288 | 4.27 |
| all | both | weekend | 474 | 57.8% | +0.1232 | 2.68 |
| all | first | weekday | 591 | 55.7% | +0.1299 | 2.97 |
| all | first | weekend | 241 | 62.2% | +0.2252 | 3.51 |
| all | second | weekday | 614 | 56.8% | +0.1277 | 3.06 |
| all | second | weekend | 233 | 53.2% | +0.0177 | 0.27 |

### C5. Stop study

A stop at 0.625R of the current distance would have raised the average on established coins from +0.1852R to +0.2077R (n=861). It helped in both halves: +0.1807R in the first (actual +0.1826R, about equal) and +0.2375R in the second (actual +0.1880R). A 0.5R stop lowers the average.

**Method:**

- **Touched trades:** a trade "touched" the closer stop if its worst 5-minute extreme before the +1R partial (or before exit if there was no partial) reached −k × R. A touched trade counts as −1 new R, minus the stop-exit costs divided by k.
- **Other trades:** they keep the same price path, partial, trail and target, so their R scales by 1/k.
- **Bias:** bar extremes include the fill bar, whose intrabar order is unknown, so this overstates touches slightly.

| Set | Half | Trades | Winners | Actual avg R | Winners never worse than 0.5 / 0.625 / 0.75R | Avg R, stop at 0.5R (n stopped) | at 0.625R | at 0.75R |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| established | both | 861 | 510 | +0.1852 | 62.7% / 78.2% / 85.9% | +0.1072 (541) | +0.2077 (462) | +0.1923 (423) |
| established | first | 452 | 263 | +0.1826 | 59.3% / 76.8% / 84.4% | +0.0549 (296) | +0.1807 (250) | +0.1727 (230) |
| established | second | 409 | 247 | +0.1880 | 66.4% / 79.8% / 87.5% | +0.1650 (245) | +0.2375 (212) | +0.2138 (193) |
| all | both | 1679 | 952 | +0.1272 | 64.7% / 79.2% / 87.0% | +0.0805 (1063) | +0.1578 (925) | +0.1461 (851) |
| all | first | 832 | 479 | +0.1575 | 62.4% / 78.1% / 86.0% | +0.0837 (533) | +0.1742 (458) | +0.1657 (420) |
| all | second | 847 | 473 | +0.0975 | 67.0% / 80.3% / 87.9% | +0.0773 (530) | +0.1417 (467) | +0.1268 (431) |

### C6. How far trades ran

**About 60% of trades reach +1R; only 2 to 3% reach +3R.** Shares are of all trades reaching each level at any point before exit (best 5-minute extreme). The trailing half exits at a median of +0.84R on established coins (n=510).

| Set | Half | Trades | ≥0.5R | ≥1R | ≥1.5R | ≥2R | ≥3R |
| --- | --- | --- | --- | --- | --- | --- | --- |
| established | both | 861 | 73.0% | 59.6% | 31.5% | 13.7% | 2.8% |
| established | first | 452 | 71.2% | 58.4% | 32.7% | 14.2% | 2.6% |
| established | second | 409 | 75.1% | 60.9% | 30.1% | 13.2% | 2.9% |
| all | both | 1679 | 71.5% | 57.0% | 29.2% | 11.7% | 2.4% |
| all | first | 832 | 71.8% | 57.8% | 31.1% | 12.4% | 2.2% |
| all | second | 847 | 71.2% | 56.2% | 27.4% | 11.0% | 2.7% |

Trailing-half exit in R (trades that took the +1R partial):

| Set | Trailing halves | Mean | Median | p25 | p75 | p90 | 0.3–0.5R | 0.5–1R | 1–1.5R | 1.5–2R | 2–3R | 3–5R | >5R |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| established | 510 | +1.0614 | +0.8385 | +0.5297 | +1.4154 | +2.0407 | 113 | 190 | 92 | 62 | 42 | 10 | 1 |
| all | 952 | +1.0309 | +0.8151 | +0.5201 | +1.3628 | +1.9700 | 219 | 360 | 164 | 122 | 74 | 12 | 1 |

### C7. Touch-only fills

**71 established trades (139 overall) never traded 0.02% beyond the entry inside the fill bar; 11 (31) never did within the first hour.** These are the fills a live limit order might miss. Over the whole period they did no worse than the rest. In the second half the established touch-only group was weaker: +0.1158R (n=34) against +0.1946R (n=375).

| set | half | fill-bar test | trades | win % | avg R | t |
| --- | --- | --- | --- | --- | --- | --- |
| established | both | touch-only (fill bar) | 71 | 59.2% | +0.2140 | 1.65 |
| established | both | traded through | 790 | 59.2% | +0.1826 | 4.96 |
| established | first | touch-only (fill bar) | 37 | 62.2% | +0.3042 | 1.66 |
| established | first | traded through | 415 | 57.8% | +0.1717 | 3.31 |
| established | second | touch-only (fill bar) | 34 | 55.9% | +0.1158 | 0.63 |
| established | second | traded through | 375 | 60.8% | +0.1946 | 3.73 |
| all | both | touch-only (fill bar) | 139 | 58.3% | +0.1809 | 2.01 |
| all | both | traded through | 1540 | 56.6% | +0.1224 | 4.66 |
| all | first | touch-only (fill bar) | 68 | 57.4% | +0.1804 | 1.37 |
| all | first | traded through | 764 | 57.6% | +0.1555 | 4.13 |
| all | second | touch-only (fill bar) | 71 | 59.2% | +0.1813 | 1.46 |
| all | second | traded through | 776 | 55.5% | +0.0898 | 2.45 |

| set | half | first-hour test | trades | win % | avg R | t |
| --- | --- | --- | --- | --- | --- | --- |
| established | both | touch-only (first hour) | 11 | 72.7% | +0.5132 | 1.55 |
| established | both | traded through | 850 | 59.1% | +0.1809 | 5.08 |
| established | first | touch-only (first hour) | 7 | 85.7% | +0.8935 | 2.31 |
| established | first | traded through | 445 | 57.8% | +0.1714 | 3.41 |
| established | second | touch-only (first hour) | 4 | 50.0% | -0.1523 | -0.30 |
| established | second | traded through | 405 | 60.5% | +0.1914 | 3.79 |
| all | both | touch-only (first hour) | 31 | 61.3% | +0.2569 | 1.31 |
| all | both | traded through | 1648 | 56.6% | +0.1248 | 4.90 |
| all | first | touch-only (first hour) | 16 | 62.5% | +0.3154 | 1.10 |
| all | first | traded through | 816 | 57.5% | +0.1544 | 4.23 |
| all | second | touch-only (first hour) | 15 | 60.0% | +0.1945 | 0.70 |
| all | second | traded through | 832 | 55.8% | +0.0957 | 2.70 |

### C8. Target source

Trades whose target was a red line earned about nothing: +0.0438R (n=127) on established coins and +0.0228R (n=235) on all coins. Green-line targets earned +0.1942R (n=669) and +0.1426R (n=1,326). Room-rule skips came mostly from red lines.

| Set | Room skips caused by a red line | by a green line |
| --- | --- | --- |
| established | 3,754 | 714 |
| newer | 3,725 | 910 |
| all | 7,479 | 1,624 |

| set | half | target | trades | win % | avg R | t |
| --- | --- | --- | --- | --- | --- | --- |
| established | both | green | 669 | 59.6% | +0.1942 | 4.85 |
| established | both | none | 65 | 67.7% | +0.3686 | 2.94 |
| established | both | red | 127 | 52.8% | +0.0438 | 0.46 |
| established | first | green | 360 | 58.9% | +0.1961 | 3.54 |
| established | first | none | 29 | 72.4% | +0.4887 | 2.58 |
| established | first | red | 63 | 47.6% | -0.0356 | -0.25 |
| established | second | green | 309 | 60.5% | +0.1920 | 3.32 |
| established | second | none | 36 | 63.9% | +0.2718 | 1.62 |
| established | second | red | 64 | 57.8% | +0.1220 | 0.95 |
| all | both | green | 1326 | 57.4% | +0.1426 | 5.03 |
| all | both | none | 118 | 57.6% | +0.1623 | 1.68 |
| all | both | red | 235 | 52.3% | +0.0228 | 0.34 |
| all | first | green | 679 | 58.3% | +0.1740 | 4.36 |
| all | first | none | 48 | 62.5% | +0.2665 | 1.76 |
| all | first | red | 105 | 50.5% | +0.0012 | 0.01 |
| all | second | green | 647 | 56.4% | +0.1097 | 2.73 |
| all | second | none | 70 | 54.3% | +0.0909 | 0.73 |
| all | second | red | 130 | 53.8% | +0.0403 | 0.45 |

### C9. Red lines within one band-width of a green line

**On established coins, both groups are positive in both halves.** On all coins, on-green trades fell to +0.0519R (n=570) in the second half, against +0.1912R (n=277) for the rest.

| set | half | line | trades | win % | avg R | t |
| --- | --- | --- | --- | --- | --- | --- |
| established | both | on green | 591 | 59.0% | +0.1765 | 4.15 |
| established | both | other | 270 | 59.6% | +0.2041 | 3.19 |
| established | first | on green | 315 | 58.4% | +0.1828 | 3.08 |
| established | first | other | 137 | 57.7% | +0.1819 | 1.96 |
| established | second | on green | 276 | 59.8% | +0.1693 | 2.78 |
| established | second | other | 133 | 61.6% | +0.2270 | 2.56 |
| all | both | on green | 1125 | 55.6% | +0.1022 | 3.33 |
| all | both | other | 554 | 58.8% | +0.1779 | 4.03 |
| all | first | on green | 555 | 57.5% | +0.1539 | 3.48 |
| all | first | other | 277 | 57.8% | +0.1646 | 2.60 |
| all | second | on green | 570 | 53.9% | +0.0519 | 1.22 |
| all | second | other | 277 | 59.9% | +0.1912 | 3.10 |

### C10. Coin age and volume at trade date

**The highest third of 90-day dollar volume earns the most in both halves:** +0.2819R (n=338) on established coins and +0.2007R (n=560) on all coins. By coin age on all coins: over 3 years +0.1357R (n=1,259), 1 to 3 years +0.0961R (n=347), under 1 year +0.1289R (n=73). Almost every established-coin trade is in the >3-year bucket. Volume thirds are cut on all 1,679 trades at $3.54M and $16.47M a day. Volume is an approximation: hourly base volume × hourly close.

| set | half | coin age | trades | win % | avg R | t |
| --- | --- | --- | --- | --- | --- | --- |
| established | both | 1-3y | 1 | 100.0% | +0.8530 |  |
| established | both | >3y | 860 | 59.2% | +0.1844 | 5.20 |
| established | first | 1-3y | 1 | 100.0% | +0.8530 |  |
| established | first | >3y | 451 | 58.1% | +0.1811 | 3.62 |
| established | second | >3y | 409 | 60.4% | +0.1880 | 3.75 |
| all | both | <1y | 73 | 57.5% | +0.1289 | 1.08 |
| all | both | 1-3y | 347 | 55.9% | +0.0961 | 1.77 |
| all | both | >3y | 1259 | 56.9% | +0.1357 | 4.63 |
| all | first | <1y | 73 | 57.5% | +0.1289 | 1.08 |
| all | first | 1-3y | 177 | 58.2% | +0.1504 | 1.97 |
| all | first | >3y | 582 | 57.4% | +0.1632 | 3.72 |
| all | second | 1-3y | 170 | 53.5% | +0.0395 | 0.51 |
| all | second | >3y | 677 | 56.4% | +0.1120 | 2.84 |

| set | half | 90-day $ volume third | trades | win % | avg R | t |
| --- | --- | --- | --- | --- | --- | --- |
| established | both | low (<$3.5M) | 284 | 57.0% | +0.1282 | 2.11 |
| established | both | mid | 239 | 56.9% | +0.1161 | 1.76 |
| established | both | high (>$16.5M) | 338 | 62.7% | +0.2819 | 4.89 |
| established | first | low (<$3.5M) | 107 | 49.5% | +0.0077 | 0.08 |
| established | first | mid | 134 | 60.4% | +0.2094 | 2.34 |
| established | first | high (>$16.5M) | 211 | 61.1% | +0.2542 | 3.44 |
| established | second | low (<$3.5M) | 177 | 61.6% | +0.2010 | 2.68 |
| established | second | mid | 105 | 52.4% | -0.0029 | -0.03 |
| established | second | high (>$16.5M) | 127 | 65.4% | +0.3278 | 3.55 |
| all | both | low (<$3.5M) | 560 | 56.1% | +0.1021 | 2.37 |
| all | both | mid | 559 | 54.6% | +0.0788 | 1.81 |
| all | both | high (>$16.5M) | 560 | 59.5% | +0.2007 | 4.52 |
| all | first | low (<$3.5M) | 177 | 53.7% | +0.0757 | 0.96 |
| all | first | mid | 297 | 57.6% | +0.1540 | 2.56 |
| all | first | high (>$16.5M) | 358 | 59.5% | +0.2008 | 3.62 |
| all | second | low (<$3.5M) | 383 | 57.2% | +0.1142 | 2.22 |
| all | second | mid | 262 | 51.2% | -0.0064 | -0.10 |
| all | second | high (>$16.5M) | 202 | 59.4% | +0.2004 | 2.70 |

### C11. Concurrency and worst 24-hour loss

**At most 8 established trades (15 overall) were open at once. The worst cluster of trades closing within 24 hours lost 5.10R (5 trades, established) and 9.15R (9 trades, all).**

Share of hours with a given number of open trades (hourly grid from first fill to last exit):

| Open trades | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10–15 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| established (27,769 h; mean 1.50) | 30.5% | 27.4% | 20.9% | 10.0% | 7.0% | 2.5% | 1.4% | 0.3% | 0.1% | 0 | 0 |
| all (27,967 h; mean 2.87) | 15.2% | 16.7% | 18.7% | 16.6% | 11.6% | 8.4% | 5.4% | 2.8% | 1.8% | 1.5% | 1.3% |

| Set | Worst total R of trades closing within 24 h | Window start | Trades |
| --- | --- | --- | --- |
| established | −5.0951 | 2024-07-26 08:30 UTC | 5 |
| all | −9.1475 | 2025-03-02 22:20 UTC | 9 |
## Part D: how much depends on future daily levels

**Both runs show that the green lines, drawn with future data, carry much of the result.**

- **D1 (green lines removed from decisions):** the established average falls from +0.1852R (n=861) to +0.0854R (n=1,564).
- **D2 (green lines frozen at 30 June 2025):** the second-half established average falls from +0.2085R (n=344, same coins) to +0.0654R (n=176, t=0.81). All coins fall from +0.1172R (n=650) to +0.0907R (n=323, t=1.57).

Both runs were pre-registered in data/ml/bt_zones_v2_oos2_prereg.txt before execution and needed only a flag. They were run in the same pass as the logging rerun, with the same per-coin data ends.

| Run | Set | Trades | Win % | Avg R | Total R | t | Trail | Stop | Target |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v2 base, full period | established | 861 | 59.2% | +0.1852 | +159.43 | 5.23 | 442 | 351 | 68 |
| v2 base, full period | all | 1679 | 56.7% | +0.1272 | +213.60 | 5.04 | 831 | 727 | 121 |
| D1 no green targets/room, full period | established | 1564 | 54.2% | +0.0854 | +133.63 | 3.19 | 832 | 717 | 15 |
| D1 no green targets/room, full period | all | 3279 | 52.0% | +0.0372 | +121.91 | 2.03 | 1685 | 1573 | 21 |
| v2 base, second half | established | 409 | 60.4% | +0.1880 | +76.91 | 3.75 | 221 | 162 | 26 |
| v2 base, second half | all | 847 | 55.8% | +0.0975 | +82.56 | 2.77 | 422 | 374 | 51 |
| D1, second half | established | 691 | 54.9% | +0.0821 | +56.70 | 2.07 | 372 | 312 | 7 |
| D1, second half | all | 1576 | 51.5% | +0.0148 | +23.31 | 0.56 | 800 | 765 | 11 |
| D2 greens frozen 2025-06-30, fills from 2025-07-01 | established | 176 | 53.4% | +0.0654 | +11.50 | 0.81 | 87 | 82 | 7 |
| D2 greens frozen 2025-06-30, fills from 2025-07-01 | all | 323 | 55.4% | +0.0907 | +29.30 | 1.57 | 167 | 144 | 12 |
| v2 base second half, coins with D2 trades | established | 344 | 61.3% | +0.2085 | +71.73 | 3.82 | 188 | 133 | 23 |
| v2 base second half, coins with D2 trades | all | 650 | 57.1% | +0.1172 | +76.21 | 2.95 | 334 | 279 | 37 |

**D1 (`GREEN_TARGETS=False`, ml/bt_zones_all.py `target`):**

- **Setup:** green lines still bound the zones. The room rule and targets use known red lines only.
- **Targets:** 92.8% of D1 trades have no fixed target (base: 7.0%), so the room rule rarely applies. Trade count roughly doubles and the average falls by about half on established coins.
- **Second half:** +0.0821R (n=691) for established coins and +0.0148R (n=1,576) for all coins.

**D2 (`GREEN_END="2025-06-30"`, ml/bt_zones_all.py `run_coin`):**

- **Setup:** green lines come from daily data up to 30 Jun 2025 only. Pivots in the last 10 days before the cut-off use incomplete windows, but no data after the cut-off.
- **Coverage:** only fills from 1 Jul 2025 are counted. 82 of the 115 coins produced trades; 3,863 second-half signals against 8,988 in the base run, because price left the frozen zones.
- **Red lines unchanged:** they still use full-period pivots (A3), so D2 removes only part of the lookahead.
- **Comparison:** the "v2 base second half, coins with D2 trades" row is the like-for-like comparison.
