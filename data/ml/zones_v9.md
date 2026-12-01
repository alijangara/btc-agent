# Zones v9 — main 1h node + lower-TF exit node + target at next obstacle (2026-12-01 20:02 UTC)

Main node = counter-colour 1h candle(s) inside a leg (v8, incl. wick-extreme candles). Exit node = last ≥4-candle box (15m or 5m) inside the main node before price closed out of it. Entry = limit at the exit node's near edge on first touch; stop = main node far edge (no buffer); target = nearest obstacle (leg extreme or next node of the same leg), only if ≥1R. 48h, 1-minute simulation, realistic costs. Selection ≤ 2022, confirmation 2023+.

## Exit: obstacle

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. win% | median risk | median target R |
|---|---|---|---|---|---|---|---|
| exit_15min — your nodes | 3189 | -0.306 (-8.08) | 2262 | -0.259 (-5.69) | 29% | 0.56% | 2.39 |
| exit_15min — your nodes, middle third of leg | 937 | -0.175 (-3.19) | 644 | -0.186 (-2.4) | 31% | 0.58% | 2.32 |
| exit_15min — control (same colour) | 2745 | -0.318 (-8.51) | 1899 | -0.245 (-5.16) | 29% | 0.60% | 2.49 |
| exit_5min — your nodes | 3516 | -0.291 (-7.53) | 2681 | -0.354 (-8.08) | 27% | 0.47% | 2.68 |
| exit_5min — your nodes, middle third of leg | 1017 | -0.133 (-2.17) | 744 | -0.327 (-4.41) | 28% | 0.49% | 2.67 |
| exit_5min — control (same colour) | 3006 | -0.328 (-8.21) | 2119 | -0.307 (-6.39) | 27% | 0.54% | 2.74 |
| main_edge — your nodes | 3047 | -0.289 (-7.47) | 2261 | -0.237 (-5.16) | 31% | 0.61% | 2.19 |
| main_edge — your nodes, middle third of leg | 862 | -0.116 (-2.11) | 606 | -0.183 (-2.64) | 33% | 0.64% | 2.13 |
| main_edge — control (same colour) | 2637 | -0.322 (-8.52) | 1893 | -0.229 (-5.18) | 31% | 0.66% | 2.19 |

## Exit: fixed_1R

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. win% | median risk | median target R |
|---|---|---|---|---|---|---|---|
| exit_15min — your nodes | 3189 | -0.249 (-8.42) | 2262 | -0.299 (-11.42) | 47% | 0.56% | 2.39 |
| exit_15min — your nodes, middle third of leg | 937 | -0.163 (-4.76) | 644 | -0.222 (-5.22) | 49% | 0.58% | 2.32 |
| exit_15min — control (same colour) | 2745 | -0.233 (-8.35) | 1899 | -0.265 (-9.9) | 47% | 0.60% | 2.49 |
| exit_5min — your nodes | 3516 | -0.244 (-8.88) | 2681 | -0.357 (-14.46) | 47% | 0.47% | 2.68 |
| exit_5min — your nodes, middle third of leg | 1017 | -0.149 (-4.46) | 744 | -0.296 (-6.88) | 49% | 0.49% | 2.67 |
| exit_5min — control (same colour) | 3006 | -0.263 (-9.94) | 2119 | -0.318 (-12.13) | 47% | 0.54% | 2.74 |
| main_edge — your nodes | 3047 | -0.250 (-8.13) | 2261 | -0.304 (-10.59) | 46% | 0.61% | 2.19 |
| main_edge — your nodes, middle third of leg | 862 | -0.115 (-3.25) | 606 | -0.208 (-4.8) | 48% | 0.64% | 2.13 |
| main_edge — control (same colour) | 2637 | -0.235 (-8.09) | 1893 | -0.249 (-9.01) | 47% | 0.66% | 2.19 |

## Exit: half1R_be_2R

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. win% | median risk | median target R |
|---|---|---|---|---|---|---|---|
| exit_15min — your nodes | 3189 | -0.267 (-8.92) | 2262 | -0.310 (-11.42) | 45% | 0.56% | 2.39 |
| exit_15min — your nodes, middle third of leg | 937 | -0.183 (-5.16) | 644 | -0.232 (-5.18) | 48% | 0.58% | 2.32 |
| exit_15min — control (same colour) | 2745 | -0.256 (-9.02) | 1899 | -0.257 (-9.1) | 46% | 0.60% | 2.49 |
| exit_5min — your nodes | 3516 | -0.256 (-9.13) | 2681 | -0.361 (-14.04) | 45% | 0.47% | 2.68 |
| exit_5min — your nodes, middle third of leg | 1017 | -0.151 (-4.28) | 744 | -0.289 (-6.35) | 47% | 0.49% | 2.67 |
| exit_5min — control (same colour) | 3006 | -0.274 (-10.15) | 2119 | -0.312 (-11.39) | 45% | 0.54% | 2.74 |
| main_edge — your nodes | 3047 | -0.264 (-8.49) | 2261 | -0.308 (-10.39) | 45% | 0.61% | 2.19 |
| main_edge — your nodes, middle third of leg | 862 | -0.132 (-3.58) | 606 | -0.217 (-4.77) | 47% | 0.64% | 2.13 |
| main_edge — control (same colour) | 2637 | -0.259 (-8.81) | 1893 | -0.241 (-8.29) | 47% | 0.66% | 2.19 |

## Main nodes in the last 3 days (compare with your chart)

| formed (UTC) | leg | node low | node high | 15m exit-node entry | 5m exit-node entry |
|---|---|---|---|---|---|
| 29 Nov 12:00 | up | 58700 | 59174 | 59058 | 59043 |
| 30 Nov 01:00 | up | 59644 | 60456 | 60155 | 60155 |
| 30 Nov 10:00 | down | 59249 | 59739 | – | 59625 |
| 30 Nov 12:00 | down | 59005 | 59930 | – | 59224 |
| 30 Nov 16:00 | down | 58723 | 59256 | 58723 | 58861 |
| 01 Dec 00:00 | up | 59267 | 59675 | 59675 | 59500 |
| 01 Dec 04:00 | up | 60312 | 60760 | 60760 | 60746 |

Real edge = positive in BOTH periods and better than the control. t below ~2 = not proven.