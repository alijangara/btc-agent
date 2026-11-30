# Zones v4 — box ranges, level history, no expiry (2026-11-30 21:36 UTC)

Box = ≥4 1h candles whose high–low fits in k×ATR; departure = first close outside; price must move ≥1 ATR away before the first retest counts; zone valid until first touch. Limit at near edge, stop far edge ±0.5 ATR, 72h time stop, 15m simulation, realistic costs. 'hist' = major swing highs/lows (±24h) inside the zone's price band in the 60 days before it formed. Selection ≤ 2022, confirmation 2023+.

## Exit: plain_2R

### k2 (box height ≤ 2 ATR) — by level history

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% |
|---|---|---|---|---|---|---|
| hist 0 | 429 | +0.097 (1.42) | 327 | -0.039 (-0.51) | 36% | 49% |
| hist 1 | 427 | -0.121 (-1.89) | 287 | -0.026 (-0.31) | 36% | 51% |
| hist 2 | 339 | -0.141 (-1.93) | 274 | -0.210 (-2.63) | 30% | 46% |
| hist 3-4 | 330 | -0.085 (-1.15) | 293 | +0.023 (0.28) | 38% | 50% |
| hist 5+ | 157 | +0.025 (0.24) | 165 | -0.106 (-1.05) | 35% | 50% |
| ALL | 1682 | -0.049 (-1.48) | 1346 | -0.066 (-1.76) | 35% | 49% |
| ALL, trend-aligned | 885 | +0.002 (0.05) | 719 | -0.097 (-1.92) | 35% | 49% |
| hist ≥2, trend-aligned | 446 | -0.065 (-1.0) | 401 | -0.116 (-1.73) | 33% | 49% |
| long only | 835 | -0.114 (-2.48) | 685 | -0.022 (-0.42) | 37% | 50% |
| short only | 847 | +0.016 (0.33) | 661 | -0.111 (-2.1) | 33% | 48% |

### k3 (box height ≤ 3 ATR) — by level history

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% |
|---|---|---|---|---|---|---|
| hist 0 | 243 | +0.054 (0.67) | 179 | +0.005 (0.05) | 39% | 44% |
| hist 1 | 283 | -0.145 (-1.96) | 196 | -0.073 (-0.79) | 38% | 38% |
| hist 2 | 241 | -0.134 (-1.65) | 202 | -0.107 (-1.19) | 34% | 43% |
| hist 3-4 | 329 | +0.064 (0.89) | 305 | -0.185 (-2.66) | 33% | 44% |
| hist 5+ | 277 | -0.076 (-1.07) | 286 | -0.056 (-0.77) | 38% | 41% |
| ALL | 1373 | -0.044 (-1.3) | 1168 | -0.092 (-2.5) | 36% | 42% |
| ALL, trend-aligned | 749 | +0.012 (0.25) | 628 | -0.089 (-1.78) | 36% | 42% |
| hist ≥2, trend-aligned | 477 | -0.001 (-0.02) | 441 | -0.140 (-2.39) | 34% | 40% |
| long only | 657 | -0.068 (-1.39) | 594 | -0.009 (-0.18) | 40% | 45% |
| short only | 716 | -0.022 (-0.47) | 574 | -0.178 (-3.46) | 32% | 39% |

### Placebo (random boxes, same rules)

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% |
|---|---|---|---|---|---|---|
| ALL | 1188 | -0.038 (-1.02) | 986 | -0.105 (-2.6) | 36% | 44% |
| hist 0 | 258 | -0.028 (-0.33) | 180 | +0.103 (1.02) | 42% | 50% |
| hist 1 | 252 | -0.073 (-0.89) | 167 | -0.117 (-1.15) | 37% | 43% |
| hist 2 | 208 | -0.038 (-0.4) | 148 | -0.286 (-2.75) | 28% | 38% |
| hist 3-4 | 255 | -0.018 (-0.21) | 260 | -0.195 (-2.58) | 33% | 47% |
| hist 5+ | 215 | -0.036 (-0.46) | 231 | -0.041 (-0.52) | 40% | 39% |

## Exit: half1R_be_2R

### k2 (box height ≤ 2 ATR) — by level history

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% |
|---|---|---|---|---|---|---|
| hist 0 | 429 | +0.001 (0.02) | 327 | -0.070 (-1.2) | 50% | 49% |
| hist 1 | 427 | -0.096 (-1.94) | 287 | -0.034 (-0.53) | 51% | 51% |
| hist 2 | 339 | -0.064 (-1.11) | 274 | -0.155 (-2.43) | 46% | 46% |
| hist 3-4 | 330 | -0.047 (-0.8) | 293 | -0.032 (-0.51) | 50% | 50% |
| hist 5+ | 157 | +0.029 (0.34) | 165 | -0.037 (-0.45) | 51% | 50% |
| ALL | 1682 | -0.044 (-1.69) | 1346 | -0.067 (-2.31) | 49% | 49% |
| ALL, trend-aligned | 885 | +0.002 (0.05) | 719 | -0.069 (-1.77) | 50% | 49% |
| hist ≥2, trend-aligned | 446 | -0.028 (-0.55) | 401 | -0.070 (-1.33) | 50% | 49% |
| long only | 835 | -0.066 (-1.8) | 685 | -0.038 (-0.93) | 50% | 50% |
| short only | 847 | -0.022 (-0.6) | 661 | -0.097 (-2.37) | 48% | 48% |

### k3 (box height ≤ 3 ATR) — by level history

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% |
|---|---|---|---|---|---|---|
| hist 0 | 243 | +0.045 (0.68) | 179 | -0.028 (-0.35) | 48% | 44% |
| hist 1 | 283 | -0.145 (-2.39) | 196 | -0.145 (-1.91) | 44% | 38% |
| hist 2 | 241 | -0.066 (-0.98) | 202 | -0.103 (-1.43) | 47% | 43% |
| hist 3-4 | 329 | -0.000 (-0.0) | 305 | -0.113 (-1.94) | 47% | 44% |
| hist 5+ | 277 | -0.094 (-1.6) | 286 | -0.077 (-1.24) | 46% | 41% |
| ALL | 1373 | -0.052 (-1.89) | 1168 | -0.095 (-3.12) | 46% | 42% |
| ALL, trend-aligned | 749 | -0.019 (-0.49) | 628 | -0.090 (-2.18) | 47% | 42% |
| hist ≥2, trend-aligned | 477 | -0.031 (-0.65) | 441 | -0.128 (-2.62) | 44% | 40% |
| long only | 657 | -0.085 (-2.11) | 594 | -0.028 (-0.66) | 49% | 45% |
| short only | 716 | -0.022 (-0.58) | 574 | -0.163 (-3.84) | 43% | 39% |

### Placebo (random boxes, same rules)

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% |
|---|---|---|---|---|---|---|
| ALL | 1188 | -0.049 (-1.63) | 986 | -0.092 (-2.83) | 48% | 44% |
| hist 0 | 258 | -0.025 (-0.38) | 180 | +0.005 (0.06) | 52% | 50% |
| hist 1 | 252 | -0.070 (-1.07) | 167 | -0.121 (-1.49) | 47% | 43% |
| hist 2 | 208 | -0.084 (-1.14) | 148 | -0.248 (-2.9) | 40% | 38% |
| hist 3-4 | 255 | -0.062 (-0.96) | 260 | -0.078 (-1.28) | 50% | 47% |
| hist 5+ | 215 | -0.003 (-0.04) | 231 | -0.064 (-0.96) | 46% | 39% |

## Retest timing

Share of first retests by days after departure: ≤1d 73%, 1–5d 15%, 5–30d 7%, >30d 5%

If the user's idea is right, avg R should rise clearly with 'hist' and beat the placebo in BOTH periods. t below ~2 = not proven.