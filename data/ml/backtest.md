# Backtest — 2026-11-30 20:13 UTC

Data: 2018-07-20 → 2026-11-27 (2175 weekdays). Walk-forward test: 2021-01-01 → 2026-11-27 (1541 days).

## Range (symmetric ±w around the price at 08:30 NY, next ~24h)

Target coverage 68%: a good model hits ~68% with the NARROWEST width.

| period | model coverage | model width | current formula coverage | current width |
|---|---|---|---|---|
| all test years | 66% | ±4.14% | 67% | ±4.22% |
| last 12 months | 67% | ±3.35% | 63% | ±3.11% |

How often the CURRENT report's ±1σ ('68%') and ±2σ ('95%') ranges actually held, by year:

| year | ±1σ held | ±2σ held |
|---|---|---|
| 2021 | 48% | 88% |
| 2022 | 50% | 86% |
| 2023 | 49% | 87% |
| 2024 | 45% | 85% |
| 2025 | 46% | 87% |
| 2026 | 38% | 85% |

## Direction (up or down from 08:30 NY to ~24h after NY open)

| model | accuracy | AUC | log loss | avg ret if followed | confident share | confident accuracy |
|---|---|---|---|---|---|---|
| gbm (all) | 50.6% | 0.5152 | 0.7278 | 1.0 bps | 74% | 0.5144 |
| logistic (all) | 51.1% | 0.5211 | 0.7034 | 9.7 bps | 49% | 0.5326 |
| base_rate (all) | 49.5% | 0.4924 | 0.6952 | -1.6 bps | 0% | - |
| momentum_24h (all) | 46.8% | 0.4679 | 0.6965 | -3.5 bps | 0% | - |
| current_rules (all) | 49.2% | 0.489 | 0.7196 | 3.4 bps | 66% | 0.4886 |
| gbm (last 12m) | 50.8% | 0.4999 | 0.7258 | -0.2 bps | 67% | 0.4943 |
| logistic (last 12m) | 53.4% | 0.5256 | 0.692 | 19.0 bps | 26% | 0.597 |
| base_rate (last 12m) | 44.3% | 0.5072 | 0.6956 | -33.5 bps | 0% | - |
| current_rules (last 12m) | 48.5% | 0.4932 | 0.7077 | -2.7 bps | 61% | 0.5094 |

Log loss: lower is better; base_rate ≈ 0.693 means no skill. AUC 0.5 = coin flip.

## Most important features (last 12 months, permutation importance)

Range: range_168h_avg (0.0605), dow (0.0406), atr14d_pct (0.0368), rv_168h (0.0097), iv_rv_spread (0.0073), rv_24h (0.0063), Nasdaq100_fut_chg_1d (0.0059), dvol_chg_24h (0.0058), ret_72h (0.0049), dist_ema50d (0.0044)

Direction: ret_720h (0.00976), DXY_chg_1d (0.00535), dist_prev_high (0.0036), dist_high_30d (0.00257), ret_72h (0.00255), Nasdaq100_fut_chg_1d (0.0021), ret_24h (0.00122), Nasdaq100_fut_chg_5d (0.00114), dvol_chg_24h (0.00103), rv_168h (0.001)

Chosen direction model for the final fit: **logistic**