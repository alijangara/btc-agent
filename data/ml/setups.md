# Setup backtest — 2026-11-30 22:16 UTC

2175 weekdays, 2018-07-20 → 2026-11-27. Decision at 08:30 NY, orders valid until 16:00 NY, exit at stop/target or 24h after NY open. Costs 0.1% round trip included. Conservative: stop wins ties inside a candle.

Selection period = 2018–2022, confirmation period = 2023–2026 (never used to pick anything).

## Setups ranked by confirmation-period average R (min 40 trades in each period)

✅ = positive in both periods. ⭐ = also statistically meaningful (t ≥ 1 in selection, t ≥ 2 in confirmation).

| setup | target | sel. avg R (t) | conf. avg R (t) | conf. n | conf. win% | years + | robust |
|---|---|---|---|---|---|---|---|
| mean_reversion_24h|long | 3.0R | -0.100 (-0.81) | +0.187 (1.26) | 53 | 56.6 | 5/9 |  |
| mean_reversion_24h|long | 1.0R | -0.069 (-0.68) | +0.178 (1.54) | 53 | 62.3 | 5/9 |  |
| mean_reversion_24h|long | 2.0R | -0.090 (-0.76) | +0.158 (1.14) | 53 | 56.6 | 5/9 |  |
| mean_reversion_24h|long | 1.5R | -0.076 (-0.67) | +0.128 (0.99) | 53 | 56.6 | 4/9 |  |
| london_sweep_reversal|short | 3.0R | -0.045 (-0.38) | +0.090 (0.68) | 133 | 39.1 | 6/9 |  |
| momentum_24h|short | 3.0R | -0.099 (-1.12) | +0.038 (0.35) | 120 | 40.0 | 2/9 |  |
| prev_day_breakout|long | 3.0R | +0.051 (0.67) | +0.038 (0.48) | 228 | 43.0 | 4/9 | ✅ |
| random_baseline|short | 3.0R | -0.107 (-2.44) | +0.014 (0.28) | 488 | 44.7 | 4/9 |  |
| random_baseline|short | 1.5R | -0.089 (-2.24) | +0.001 (0.03) | 488 | 46.7 | 4/9 |  |
| random_baseline|short | 2.0R | -0.088 (-2.08) | +0.001 (0.03) | 488 | 44.9 | 4/9 |  |
| prev_day_breakout|long | 1.5R | +0.013 (0.19) | -0.007 (-0.11) | 228 | 44.7 | 5/9 |  |
| london_sweep_reversal|short | 2.0R | -0.126 (-1.27) | -0.009 (-0.08) | 133 | 40.6 | 4/9 |  |
| trend_pullback_london|short | 3.0R | -0.207 (-1.95) | -0.014 (-0.1) | 105 | 38.1 | 2/9 |  |
| momentum_24h|short | 2.0R | -0.107 (-1.34) | -0.015 (-0.16) | 120 | 40.0 | 1/9 |  |
| trend_pullback_london|short | 2.0R | -0.197 (-1.95) | -0.019 (-0.15) | 105 | 40.0 | 2/9 |  |
| momentum_24h|long | 3.0R | +0.179 (1.87) | -0.020 (-0.21) | 137 | 38.7 | 5/9 |  |
| trend_pullback_london|short | 1.0R | -0.152 (-1.75) | -0.020 (-0.21) | 105 | 52.4 | 3/9 |  |
| prev_day_breakout|long | 1.0R | -0.021 (-0.37) | -0.028 (-0.5) | 228 | 48.7 | 3/9 |  |
| prev_day_breakout|long | 2.0R | +0.029 (0.41) | -0.028 (-0.4) | 228 | 43.0 | 5/9 |  |
| random_baseline|short | 1.0R | -0.076 (-2.1) | -0.029 (-0.74) | 488 | 49.8 | 3/9 |  |

Random baseline (should be ≈ minus costs): random_baseline|short 2R avg -0.047; random_baseline|long 2R avg -0.055

## ML filter (walk-forward from 2021-01-01, target 2.0R, take EV > 0.15R)

| policy | n | win% | avg R | total R | PF | t | max DD (R) |
|---|---|---|---|---|---|---|---|
| unfiltered_all_setups | 3488 | 37.0 | -0.144 | -503.1 | 0.75 | -7.43 | 507.4 |
| filtered_all | 1608 | 38.1 | -0.131 | -210.1 | 0.76 | -4.75 | 212.9 |
| one_trade_per_day | 914 | 38.6 | -0.130 | -118.8 | 0.75 | -3.72 | 121.9 |

One trade per day, by year:

| year | n | win% | avg R | total R |
|---|---|---|---|---|
| 2021 | 153 | 41.8 | -0.015 | -2.3 |
| 2022 | 178 | 32.6 | -0.227 | -40.5 |
| 2023 | 157 | 37.6 | -0.139 | -21.8 |
| 2024 | 158 | 46.2 | -0.012 | -1.9 |
| 2025 | 137 | 43.1 | -0.107 | -14.7 |
| 2026 | 131 | 30.5 | -0.288 | -37.7 |

Calibration (does predicted win probability match reality?):

| predicted p | n | actual win% | avg R |
|---|---|---|---|
| 0.00-0.30 | 675 | 31.6 | -0.231 |
| 0.30-0.35 | 665 | 39.2 | -0.083 |
| 0.35-0.40 | 819 | 38.1 | -0.150 |
| 0.40-0.50 | 1007 | 38.1 | -0.135 |
| 0.50-1.00 | 322 | 37.9 | -0.104 |

Breakeven win rate at 2R ≈ 33% plus costs. Treat any t-stat below ~2 as not proven.