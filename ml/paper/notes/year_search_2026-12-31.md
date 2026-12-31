# Search on one year of trades: rule frozen before the test (31 Dec 2026)

Search period: entries 1 Dec 2025 - 31 Jul 2026 (1,766 trades, -0.070R each). Test, once: 1 Aug - 30 Nov 2026 14:00 UTC.
Ridge, gradient boosting and random forest on 39 entry facts, checked month by month inside the search period: no skill.
Frozen rule (all three; current band, current exit):
1. price on the right side of the 1h cloud at the entry (above for a buy, below for a sell);
2. breakout candle body at most 2.1 x ATR(1h);
3. entry in the 40% of the 90-day range that lies in the direction of the trade (upper for a buy, lower for a sell).
Search period: 621 trades, +0.082R, 4 of 8 months positive (so weak already).
Pass: average after fees > 0, better than the trades left out, at least 3 of 4 months positive. Secondary, for information: rule 1 alone, 2R exit.

Result of the test (Aug - Nov 2026): 374 trades +0.036R (left out: -0.113R), 3 of 4 months positive: passed, weakly. Dec 2026: 105 trades -0.183R.

## Second test, fixed before it was run: 1 Dec 2023 - 30 Nov 2025, same 53 coins, same rule, nothing changed
Pass: average after fees > 0 in BOTH years, better than the trades left out, at least 13 of 24 months positive.

Result of the second test: FAILED. 3,423 trades -0.112R (left out: -0.051R); year 1 -0.045R, year 2 -0.169R; 7 of 24 months positive.
All 8,754 trades of the current method in these two years: -0.075R each (95% range by weeks -0.128 to -0.022).
