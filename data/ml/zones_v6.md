# Zones v6 — 1h breakout candle → mid-move node on 5m/15m → first retest (2026-11-30 22:53 UTC)

Breakout (core): 1h close beyond the prior 24h high/low by ≥0.2 ATR, body ≥1.5× avg body, close in the outer 25%. Node: ≥4-candle box (≤2 ATR of that timeframe) between the move start and the breakout close, middle at 25–75% of the move. Trade: first retest after the breakout candle closes, limit at near edge, stop far edge ±0.5 ATR, 48h time stop, 1-minute simulation, realistic costs. Selection ≤ 2022, confirmation 2023+.

## Exit: plain_2R

### Node on 5min

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% | median risk |
|---|---|---|---|---|---|---|---|
| core breakout | 62 | -0.015 (-0.08) | 92 | -0.405 (-2.73) | 28% | 40% | 0.46% |
| + volume ≥1.5× | 51 | -0.066 (-0.31) | 77 | -0.404 (-2.48) | 29% | 39% | 0.45% |
| + full body ≥60% | 58 | +0.072 (0.36) | 87 | -0.423 (-2.76) | 28% | 40% | 0.46% |
| + next candle confirms | 46 | -0.015 (-0.07) | 76 | -0.389 (-2.34) | 29% | 41% | 0.45% |
| + all three | 39 | -0.046 (-0.19) | 60 | -0.315 (-1.63) | 32% | 42% | 0.44% |
| long | 37 | -0.073 (-0.29) | 43 | -0.423 (-1.98) | 28% | 37% | 0.45% |
| short | 25 | +0.070 (0.22) | 49 | -0.389 (-1.87) | 29% | 43% | 0.47% |
| retest within 4h | 9 | -0.498 (-1.07) | 7 | -0.786 (-1.71) | 14% | 29% | 0.58% |
| retest after 4h | 53 | +0.067 (0.32) | 85 | -0.374 (-2.39) | 29% | 41% | 0.46% |
| PLACEBO (random 1h candles) | 53 | -0.222 (-1.15) | 68 | -0.425 (-2.42) | 28% | 43% | 0.42% |

### Node on 15min

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% | median risk |
|---|---|---|---|---|---|---|---|
| core breakout | 31 | -0.301 (-1.23) | 37 | +0.071 (0.28) | 41% | 57% | 0.79% |
| + volume ≥1.5× | 25 | -0.483 (-1.93) | 32 | +0.070 (0.26) | 41% | 56% | 0.79% |
| + full body ≥60% | 30 | -0.376 (-1.56) | 34 | +0.094 (0.36) | 41% | 56% | 0.79% |
| + next candle confirms | 23 | -0.291 (-1.01) | 30 | -0.051 (-0.18) | 37% | 50% | 0.80% |
| + all three | 20 | -0.477 (-1.69) | 26 | -0.108 (-0.37) | 35% | 50% | 0.79% |
| long | 24 | -0.710 (-3.36) | 20 | +0.278 (0.77) | 50% | 55% | 0.79% |
| short | 7 | +1.100 (1.97) | 17 | -0.174 (-0.51) | 29% | 59% | 0.81% |
| retest within 4h | 4 | +0.434 (0.5) | 6 | -0.127 (-0.2) | 33% | 50% | 0.81% |
| retest after 4h | 27 | -0.410 (-1.64) | 31 | +0.109 (0.39) | 42% | 58% | 0.79% |
| PLACEBO (random 1h candles) | 23 | -0.044 (-0.14) | 19 | -0.171 (-0.51) | 32% | 53% | 0.80% |

## Exit: half1R_be_2R

### Node on 5min

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% | median risk |
|---|---|---|---|---|---|---|---|
| core breakout | 62 | -0.118 (-0.79) | 92 | -0.403 (-3.41) | 39% | 40% | 0.46% |
| + volume ≥1.5× | 51 | -0.161 (-0.96) | 77 | -0.421 (-3.24) | 38% | 39% | 0.45% |
| + full body ≥60% | 58 | -0.065 (-0.41) | 87 | -0.409 (-3.36) | 39% | 40% | 0.46% |
| + next candle confirms | 46 | -0.145 (-0.81) | 76 | -0.388 (-2.92) | 39% | 41% | 0.45% |
| + all three | 39 | -0.200 (-1.03) | 60 | -0.347 (-2.24) | 40% | 42% | 0.44% |
| long | 37 | -0.138 (-0.71) | 43 | -0.467 (-2.74) | 37% | 37% | 0.45% |
| short | 25 | -0.090 (-0.37) | 49 | -0.348 (-2.1) | 41% | 43% | 0.47% |
| retest within 4h | 9 | -0.724 (-2.2) | 7 | -0.778 (-2.63) | 29% | 29% | 0.58% |
| retest after 4h | 53 | -0.016 (-0.1) | 85 | -0.372 (-2.97) | 40% | 41% | 0.46% |
| PLACEBO (random 1h candles) | 53 | -0.095 (-0.62) | 68 | -0.350 (-2.4) | 43% | 43% | 0.42% |

### Node on 15min

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% | median risk |
|---|---|---|---|---|---|---|---|
| core breakout | 31 | -0.299 (-1.56) | 37 | -0.006 (-0.03) | 51% | 57% | 0.79% |
| + volume ≥1.5× | 25 | -0.480 (-2.51) | 32 | -0.035 (-0.17) | 50% | 56% | 0.79% |
| + full body ≥60% | 30 | -0.357 (-1.9) | 34 | +0.017 (0.08) | 53% | 56% | 0.79% |
| + next candle confirms | 23 | -0.378 (-1.73) | 30 | -0.181 (-0.86) | 43% | 50% | 0.80% |
| + all three | 20 | -0.527 (-2.53) | 26 | -0.172 (-0.75) | 46% | 50% | 0.79% |
| long | 24 | -0.518 (-2.65) | 20 | -0.072 (-0.25) | 45% | 55% | 0.79% |
| short | 7 | +0.453 (1.06) | 17 | +0.071 (0.26) | 59% | 59% | 0.81% |
| retest within 4h | 4 | +0.184 (0.25) | 6 | -0.035 (-0.07) | 50% | 50% | 0.81% |
| retest after 4h | 27 | -0.370 (-1.91) | 31 | -0.001 (-0.0) | 52% | 58% | 0.79% |
| PLACEBO (random 1h candles) | 23 | +0.072 (0.31) | 19 | -0.125 (-0.47) | 47% | 53% | 0.80% |

For the method to be real: positive in BOTH periods, clearly better than the placebo. t below ~2 = not proven.