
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