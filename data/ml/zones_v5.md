# Zones v5 — multi-day acceptance zones (2026-11-30 22:16 UTC)

Zone = shortest price band holding 70% of hourly closes over the last N days (0.8–2.5% tall, price still inside). Break = first 1h close outside, price must travel one zone-height away before returning. A = first retest, limit at near edge in break direction, stop far edge ±0.5 ATR. B = if A is stopped, enter the other way at the stop, stop at zone middle. A2 = second retest if A was not stopped. 5-day time stop, 15m simulation, realistic costs. Selection ≤ 2022, confirmation 2023+.

## Exit: plain_2R

### N = 3 days

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% |
|---|---|---|---|---|---|---|
| A (first retest) | 44 | -0.428 (-2.3) | 32 | +0.086 (0.34) | 41% | 59% |
| A long | 18 | -0.706 (-3.06) | 18 | -0.039 (-0.12) | 39% | 61% |
| A short | 26 | -0.236 (-0.88) | 14 | +0.247 (0.6) | 43% | 57% |
| A, retest within 1 day | 23 | -0.524 (-2.14) | 14 | +0.679 (1.63) | 57% | 71% |
| A, retest after 1 day | 21 | -0.324 (-1.12) | 18 | -0.374 (-1.34) | 28% | 50% |
| B (level failed → trade the break) | 34 | -0.406 (-1.8) | 20 | -0.532 (-1.89) | 20% | 35% |
| A + B per zone | 44 | -0.770 (-2.8) | 32 | -0.208 (-0.61) | 53% | 72% |
| A2 (second retest) | 8 | -0.676 (-1.79) | 12 | +0.208 (0.46) | 42% | 67% |
| PLACEBO A (random bands) | 72 | -0.557 (-4.47) | 67 | -0.164 (-1.01) | 30% | 52% |
| PLACEBO A + B | 72 | -0.659 (-3.28) | 67 | -0.293 (-1.3) | 51% | 70% |

### N = 7 days

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% |
|---|---|---|---|---|---|---|
| A (first retest) | 12 | +0.002 (0.01) | 21 | -0.179 (-0.64) | 29% | 43% |
| A long | 8 | +0.148 (0.27) | 8 | -0.084 (-0.18) | 25% | 38% |
| A short | 4 | -0.289 (-0.38) | 13 | -0.238 (-0.65) | 31% | 46% |
| A, retest within 1 day | 4 | +0.475 (0.54) | 4 | -0.836 (-3.77) | 0% | 25% |
| A, retest after 1 day | 8 | -0.234 (-0.48) | 17 | -0.025 (-0.07) | 35% | 47% |
| B (level failed → trade the break) | 7 | +0.195 (0.32) | 13 | -0.185 (-0.46) | 31% | 46% |
| A + B per zone | 12 | +0.116 (0.22) | 21 | -0.294 (-0.76) | 48% | 67% |
| A2 (second retest) | 5 | -0.435 (-0.72) | 6 | -0.534 (-1.06) | 17% | 50% |
| PLACEBO A (random bands) | 29 | -0.146 (-0.62) | 37 | -0.324 (-1.72) | 30% | 27% |
| PLACEBO A + B | 29 | +0.142 (0.48) | 37 | -0.425 (-1.53) | 51% | 51% |

## Exit: half1R_be_2R

### N = 3 days

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% |
|---|---|---|---|---|---|---|
| A (first retest) | 44 | -0.382 (-2.47) | 32 | +0.164 (0.85) | 59% | 59% |
| A long | 18 | -0.565 (-2.93) | 18 | +0.099 (0.41) | 61% | 61% |
| A short | 26 | -0.255 (-1.13) | 14 | +0.249 (0.77) | 57% | 57% |
| A, retest within 1 day | 23 | -0.480 (-2.27) | 14 | +0.536 (1.79) | 71% | 71% |
| A, retest after 1 day | 21 | -0.275 (-1.2) | 18 | -0.125 (-0.52) | 50% | 50% |
| B (level failed → trade the break) | 29 | -0.387 (-1.93) | 14 | -0.491 (-1.65) | 29% | 29% |
| A + B per zone | 44 | -0.665 (-2.93) | 32 | -0.012 (-0.05) | 69% | 72% |
| A2 (second retest) | 13 | -0.313 (-1.1) | 18 | -0.126 (-0.52) | 50% | 50% |
| PLACEBO A (random bands) | 72 | -0.497 (-4.86) | 67 | +0.002 (0.02) | 52% | 52% |
| PLACEBO A + B | 72 | -0.698 (-4.4) | 67 | -0.112 (-0.66) | 64% | 70% |

### N = 7 days

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% |
|---|---|---|---|---|---|---|
| A (first retest) | 12 | -0.207 (-0.7) | 21 | -0.167 (-0.74) | 43% | 43% |
| A long | 8 | -0.293 (-0.85) | 8 | -0.128 (-0.32) | 38% | 38% |
| A short | 4 | -0.035 (-0.06) | 13 | -0.190 (-0.67) | 46% | 46% |
| A, retest within 1 day | 4 | -0.028 (-0.04) | 4 | -0.676 (-1.76) | 25% | 25% |
| A, retest after 1 day | 8 | -0.296 (-0.86) | 17 | -0.047 (-0.18) | 47% | 47% |
| B (level failed → trade the break) | 6 | -0.172 (-0.39) | 11 | -0.151 (-0.43) | 45% | 45% |
| A + B per zone | 12 | -0.292 (-0.77) | 21 | -0.246 (-0.82) | 57% | 67% |
| A2 (second retest) | 6 | -0.370 (-0.83) | 8 | -0.535 (-1.56) | 25% | 25% |
| PLACEBO A (random bands) | 29 | -0.313 (-1.77) | 37 | -0.373 (-2.3) | 32% | 27% |
| PLACEBO A + B | 29 | -0.177 (-0.76) | 37 | -0.539 (-2.27) | 51% | 51% |

Median zone height 1.86%, median stop distance 2.10%, zones traded: 109.

For the idea to be real: A (and/or A+B) must be positive in BOTH periods and clearly beat the placebo. t below ~2 = not proven.