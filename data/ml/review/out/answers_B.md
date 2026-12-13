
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
