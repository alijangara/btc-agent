# Zones v4 — box ranges, level history, no expiry (2026-11-30 22:16 UTC)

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
| hist 1 | 283 | -0.145 (-1.96) | 197 | -0.074 (-0.8) | 38% | 38% |
| hist 2 | 241 | -0.134 (-1.65) | 202 | -0.107 (-1.19) | 34% | 43% |
| hist 3-4 | 329 | +0.064 (0.89) | 305 | -0.185 (-2.66) | 33% | 44% |
| hist 5+ | 277 | -0.076 (-1.07) | 286 | -0.056 (-0.77) | 38% | 41% |
| ALL | 1373 | -0.044 (-1.3) | 1169 | -0.092 (-2.51) | 36% | 42% |
| ALL, trend-aligned | 749 | +0.012 (0.25) | 629 | -0.089 (-1.79) | 36% | 42% |
| hist ≥2, trend-aligned | 477 | -0.001 (-0.02) | 441 | -0.140 (-2.39) | 34% | 40% |
| long only | 657 | -0.068 (-1.39) | 594 | -0.009 (-0.18) | 40% | 45% |
| short only | 716 | -0.022 (-0.47) | 575 | -0.178 (-3.47) | 32% | 39% |

### Placebo (random boxes, same rules)

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% |
|---|---|---|---|---|---|---|
| ALL | 1169 | -0.087 (-2.38) | 1019 | -0.150 (-3.81) | 35% | 41% |
| hist 0 | 243 | +0.039 (0.44) | 195 | -0.116 (-1.23) | 34% | 42% |
| hist 1 | 264 | -0.170 (-2.22) | 186 | -0.227 (-2.38) | 30% | 42% |
| hist 2 | 196 | -0.269 (-3.1) | 148 | -0.130 (-1.25) | 38% | 47% |
| hist 3-4 | 258 | -0.041 (-0.51) | 259 | -0.121 (-1.56) | 37% | 42% |
| hist 5+ | 208 | -0.017 (-0.21) | 231 | -0.160 (-2.1) | 35% | 35% |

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
| hist 1 | 283 | -0.145 (-2.39) | 197 | -0.146 (-1.94) | 44% | 38% |
| hist 2 | 241 | -0.066 (-0.98) | 202 | -0.103 (-1.43) | 47% | 43% |
| hist 3-4 | 329 | -0.000 (-0.0) | 305 | -0.113 (-1.94) | 47% | 44% |
| hist 5+ | 277 | -0.094 (-1.6) | 286 | -0.077 (-1.24) | 46% | 41% |
| ALL | 1373 | -0.052 (-1.89) | 1169 | -0.095 (-3.13) | 46% | 42% |
| ALL, trend-aligned | 749 | -0.019 (-0.49) | 629 | -0.090 (-2.19) | 47% | 42% |
| hist ≥2, trend-aligned | 477 | -0.031 (-0.65) | 441 | -0.128 (-2.62) | 44% | 40% |
| long only | 657 | -0.085 (-2.11) | 594 | -0.028 (-0.66) | 49% | 45% |
| short only | 716 | -0.022 (-0.58) | 575 | -0.164 (-3.85) | 43% | 39% |

### Placebo (random boxes, same rules)

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% |
|---|---|---|---|---|---|---|
| ALL | 1169 | -0.073 (-2.42) | 1019 | -0.134 (-4.19) | 46% | 41% |
| hist 0 | 243 | -0.002 (-0.02) | 195 | -0.153 (-2.03) | 44% | 42% |
| hist 1 | 264 | -0.088 (-1.4) | 186 | -0.184 (-2.42) | 45% | 42% |
| hist 2 | 196 | -0.215 (-2.98) | 148 | -0.073 (-0.88) | 52% | 47% |
| hist 3-4 | 258 | -0.027 (-0.43) | 259 | -0.112 (-1.77) | 47% | 42% |
| hist 5+ | 208 | -0.057 (-0.89) | 231 | -0.140 (-2.16) | 44% | 35% |

## Retest timing

Share of first retests by days after departure: ≤1d 73%, 1–5d 15%, 5–30d 7%, >30d 5%

If the user's idea is right, avg R should rise clearly with 'hist' and beat the placebo in BOTH periods. t below ~2 = not proven.