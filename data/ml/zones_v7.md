# Zones v7 — price-middle node (may form before the move) + sweep-and-reclaim entry (2026-12-01 06:41 UTC)

15m breakout candle → 5m node whose middle is 25–75% of the move's price range (formed from 24h before the move start up to the breakout close). E1 = limit at near edge on first touch, stop far edge ±0.5 ATR(5m). E2 = after a sweep beyond the far edge, enter when a 5m candle closes back inside (within 12h), stop beyond the sweep extreme. E1+E2 = take E1, and if stopped, re-enter with E2. 48h time stop, 1m simulation, realistic costs. Selection ≤ 2022, confirmation 2023+.

## Exit: plain_2R

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% | median risk |
|---|---|---|---|---|---|---|---|
| E1 first touch | 2007 | -0.125 (-3.85) | 1851 | -0.300 (-8.53) | 32% | 47% | 0.52% |
| E1 long | 1162 | -0.127 (-2.97) | 1036 | -0.329 (-6.97) | 32% | 46% | 0.51% |
| E1 short | 845 | -0.122 (-2.45) | 815 | -0.264 (-4.99) | 33% | 48% | 0.53% |
| E2 sweep & reclaim (all) | 1051 | -0.361 (-7.88) | 970 | -0.664 (-12.54) | 32% | 48% | 0.40% |
| E2 after E1 was stopped | 935 | -0.488 (-10.43) | 856 | -0.792 (-14.74) | 28% | 44% | 0.41% |
| E1 + E2 per zone | 2007 | -0.352 (-8.31) | 1851 | -0.666 (-13.69) | 42% | 47% | 0.52% |
| PLACEBO E1 | 1921 | -0.122 (-3.67) | 1656 | -0.253 (-6.81) | 33% | 49% | 0.51% |
| PLACEBO E2 | 1086 | -0.319 (-6.77) | 938 | -0.660 (-12.26) | 33% | 50% | 0.34% |
| PLACEBO E1 + E2 per zone | 1921 | -0.344 (-7.71) | 1656 | -0.650 (-12.26) | 45% | 49% | 0.51% |

## Exit: half1R_be_2R

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% | median risk |
|---|---|---|---|---|---|---|---|
| E1 first touch | 2007 | -0.153 (-6.2) | 1851 | -0.310 (-11.34) | 46% | 47% | 0.52% |
| E1 long | 1162 | -0.151 (-4.64) | 1036 | -0.332 (-8.97) | 45% | 46% | 0.51% |
| E1 short | 845 | -0.157 (-4.1) | 815 | -0.283 (-6.96) | 47% | 48% | 0.53% |
| E2 sweep & reclaim (all) | 1051 | -0.354 (-9.87) | 970 | -0.654 (-15.11) | 39% | 48% | 0.40% |
| E2 after E1 was stopped | 692 | -0.471 (-10.92) | 647 | -0.769 (-15.29) | 33% | 42% | 0.43% |
| E1 + E2 per zone | 2007 | -0.316 (-9.86) | 1851 | -0.579 (-15.21) | 49% | 47% | 0.52% |
| PLACEBO E1 | 1921 | -0.106 (-4.16) | 1656 | -0.258 (-8.93) | 48% | 49% | 0.51% |
| PLACEBO E2 | 1086 | -0.375 (-10.34) | 938 | -0.640 (-14.64) | 40% | 50% | 0.34% |
| PLACEBO E1 + E2 per zone | 1921 | -0.289 (-8.53) | 1656 | -0.576 (-13.67) | 51% | 49% | 0.51% |

Zones with a first touch: 3858; median node 0.41% tall; share of E1 trades stopped then followed by a valid reclaim (E2): 46%

Real edge = positive in BOTH periods and clearly better than placebo. t below ~2 = not proven.