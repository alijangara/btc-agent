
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
