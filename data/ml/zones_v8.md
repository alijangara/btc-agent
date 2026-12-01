# Zones v8 — counter-colour candles inside 1h legs (2026-12-01 12:25 UTC)

Leg = 1h zigzag on closes, ends when the pullback exceeds 33% of the leg (and ≥1.5 ATR). Node = the whole red 1h candle(s) inside an up-leg (green inside a down-leg), confirmed when the leg makes a new extreme. First touch only, limit at near edge, stop far edge ± b·ATR(1h), room to the leg extreme ≥ 1R. 48h time stop, 1-minute simulation, realistic costs. Selection ≤ 2022, confirmation 2023+. 'with_trend' = same rules on same-colour candles (control).

## Stop buffer 0.2 ATR — exit half1R_be_2R

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% | median risk |
|---|---|---|---|---|---|---|---|
| COUNTER candles (your nodes) | 4141 | -0.199 (-11.19) | 3067 | -0.215 (-10.15) | 46% | 46% | 0.80% |
|   long (red in up-leg) | 2344 | -0.230 (-9.31) | 1976 | -0.253 (-9.86) | 45% | 45% | 0.79% |
|   short (green in down-leg) | 1797 | -0.160 (-6.28) | 1091 | -0.146 (-3.93) | 49% | 49% | 0.80% |
|   node in lower third of leg | 622 | -0.331 (-7.96) | 428 | -0.310 (-5.85) | 41% | 40% | 0.72% |
|   node in middle third | 1281 | -0.041 (-1.33) | 820 | -0.018 (-0.46) | 55% | 55% | 0.86% |
|   node in upper third | 2238 | -0.254 (-10.04) | 1819 | -0.281 (-9.95) | 44% | 44% | 0.79% |
|   1 candle | 2672 | -0.207 (-9.71) | 1984 | -0.219 (-8.06) | 48% | 48% | 0.71% |
|   2+ candles | 1469 | -0.186 (-5.81) | 1083 | -0.207 (-6.2) | 45% | 43% | 1.03% |
|   room ≥ 2R | 2903 | -0.186 (-8.43) | 2227 | -0.223 (-8.77) | 47% | 47% | 0.76% |
|   touched within 12h | 1994 | -0.274 (-10.05) | 1543 | -0.271 (-8.62) | 45% | 45% | 0.71% |
|   touched after 12h | 2147 | -0.130 (-5.62) | 1524 | -0.158 (-5.59) | 48% | 47% | 0.89% |
| CONTROL same-colour candles | 4329 | -0.190 (-10.84) | 3195 | -0.202 (-10.26) | 47% | 47% | 0.82% |

## Stop buffer 0.2 ATR — exit plain_2R

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% | median risk |
|---|---|---|---|---|---|---|---|
| COUNTER candles (your nodes) | 4141 | -0.221 (-9.81) | 3067 | -0.232 (-8.75) | 32% | 46% | 0.80% |
|   long (red in up-leg) | 2344 | -0.255 (-8.39) | 1976 | -0.279 (-8.64) | 30% | 45% | 0.79% |
|   short (green in down-leg) | 1797 | -0.175 (-5.26) | 1091 | -0.148 (-3.19) | 35% | 49% | 0.80% |
|   node in lower third of leg | 622 | -0.356 (-6.67) | 428 | -0.354 (-5.36) | 27% | 40% | 0.72% |
|   node in middle third | 1281 | -0.008 (-0.2) | 820 | -0.015 (-0.29) | 39% | 55% | 0.86% |
|   node in upper third | 2238 | -0.304 (-9.85) | 1819 | -0.302 (-8.7) | 30% | 44% | 0.79% |
|   1 candle | 2672 | -0.244 (-8.92) | 1984 | -0.239 (-7.04) | 32% | 48% | 0.71% |
|   2+ candles | 1469 | -0.178 (-4.53) | 1083 | -0.219 (-5.21) | 31% | 43% | 1.03% |
|   room ≥ 2R | 2903 | -0.206 (-7.42) | 2227 | -0.237 (-7.47) | 32% | 47% | 0.76% |
|   touched within 12h | 1994 | -0.303 (-9.05) | 1543 | -0.291 (-7.52) | 31% | 45% | 0.71% |
|   touched after 12h | 2147 | -0.144 (-4.78) | 1524 | -0.173 (-4.77) | 33% | 47% | 0.89% |
| CONTROL same-colour candles | 4329 | -0.180 (-8.12) | 3195 | -0.201 (-7.92) | 32% | 47% | 0.82% |

## Stop buffer 0.2 ATR — exit leg_extreme

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% | median risk |
|---|---|---|---|---|---|---|---|
| COUNTER candles (your nodes) | 4141 | -0.255 (-8.65) | 3067 | -0.143 (-3.38) | 26% | 46% | 0.80% |
|   long (red in up-leg) | 2344 | -0.311 (-8.29) | 1976 | -0.247 (-4.96) | 24% | 45% | 0.79% |
|   short (green in down-leg) | 1797 | -0.183 (-3.87) | 1091 | +0.045 (0.58) | 30% | 49% | 0.80% |
|   node in lower third of leg | 622 | -0.442 (-4.45) | 428 | -0.170 (-1.2) | 16% | 40% | 0.72% |
|   node in middle third | 1281 | -0.087 (-1.65) | 820 | +0.244 (2.48) | 31% | 55% | 0.86% |
|   node in upper third | 2238 | -0.300 (-8.33) | 1819 | -0.311 (-7.01) | 26% | 44% | 0.79% |
|   1 candle | 2672 | -0.266 (-7.1) | 1984 | -0.090 (-1.54) | 26% | 48% | 0.71% |
|   2+ candles | 1469 | -0.237 (-4.94) | 1083 | -0.240 (-4.48) | 27% | 43% | 1.03% |
|   room ≥ 2R | 2903 | -0.256 (-6.46) | 2227 | -0.121 (-2.15) | 22% | 47% | 0.76% |
|   touched within 12h | 1994 | -0.311 (-8.78) | 1543 | -0.227 (-4.61) | 31% | 45% | 0.71% |
|   touched after 12h | 2147 | -0.204 (-4.39) | 1524 | -0.058 (-0.85) | 22% | 47% | 0.89% |
| CONTROL same-colour candles | 4329 | -0.181 (-5.69) | 3195 | -0.144 (-3.73) | 27% | 47% | 0.82% |

## Stop buffer 0.5 ATR — exit half1R_be_2R

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% | median risk |
|---|---|---|---|---|---|---|---|
| COUNTER candles (your nodes) | 3753 | -0.182 (-5.05) | 2798 | -0.275 (-2.48) | 47% | 46% | 1.02% |
|   long (red in up-leg) | 2116 | -0.179 (-7.6) | 1822 | -0.368 (-2.17) | 46% | 45% | 1.02% |
|   short (green in down-leg) | 1637 | -0.186 (-2.42) | 976 | -0.103 (-2.87) | 49% | 49% | 1.01% |
|   node in lower third of leg | 622 | -0.299 (-7.15) | 425 | -0.256 (-4.84) | 41% | 40% | 0.92% |
|   node in middle third | 1207 | +0.005 (0.17) | 760 | -0.010 (-0.24) | 54% | 54% | 1.09% |
|   node in upper third | 1924 | -0.261 (-3.97) | 1613 | -0.405 (-2.12) | 45% | 45% | 1.01% |
|   1 candle | 2411 | -0.208 (-3.88) | 1799 | -0.323 (-1.88) | 48% | 48% | 0.93% |
|   2+ candles | 1342 | -0.135 (-4.63) | 999 | -0.189 (-5.53) | 44% | 43% | 1.26% |
|   room ≥ 2R | 2434 | -0.196 (-3.69) | 1926 | -0.354 (-2.2) | 46% | 46% | 0.97% |
|   touched within 12h | 1619 | -0.271 (-3.5) | 1278 | -0.447 (-1.85) | 46% | 45% | 0.91% |
|   touched after 12h | 2134 | -0.114 (-4.9) | 1520 | -0.131 (-4.74) | 48% | 47% | 1.12% |
| CONTROL same-colour candles | 3893 | -0.138 (-7.91) | 2915 | -0.163 (-7.82) | 47% | 46% | 1.05% |

## Stop buffer 0.5 ATR — exit plain_2R

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% | median risk |
|---|---|---|---|---|---|---|---|
| COUNTER candles (your nodes) | 3753 | -0.195 (-5.04) | 2798 | -0.298 (-2.65) | 32% | 46% | 1.02% |
|   long (red in up-leg) | 2116 | -0.189 (-6.32) | 1822 | -0.400 (-2.34) | 31% | 45% | 1.02% |
|   short (green in down-leg) | 1637 | -0.202 (-2.54) | 976 | -0.108 (-2.33) | 35% | 49% | 1.01% |
|   node in lower third of leg | 622 | -0.278 (-5.15) | 425 | -0.238 (-3.55) | 30% | 40% | 0.92% |
|   node in middle third | 1207 | +0.028 (0.68) | 760 | -0.005 (-0.09) | 38% | 54% | 1.09% |
|   node in upper third | 1924 | -0.307 (-4.5) | 1613 | -0.452 (-2.35) | 30% | 45% | 1.01% |
|   1 candle | 2411 | -0.236 (-4.19) | 1799 | -0.350 (-2.02) | 33% | 48% | 0.93% |
|   2+ candles | 1342 | -0.120 (-3.23) | 999 | -0.204 (-4.76) | 32% | 43% | 1.26% |
|   room ≥ 2R | 2434 | -0.210 (-3.75) | 1926 | -0.380 (-2.35) | 31% | 46% | 0.97% |
|   touched within 12h | 1619 | -0.302 (-3.77) | 1278 | -0.472 (-1.95) | 31% | 45% | 0.91% |
|   touched after 12h | 2134 | -0.113 (-3.78) | 1520 | -0.151 (-4.25) | 33% | 47% | 1.12% |
| CONTROL same-colour candles | 3893 | -0.140 (-6.25) | 2915 | -0.173 (-6.58) | 33% | 46% | 1.05% |

## Stop buffer 0.5 ATR — exit leg_extreme

| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% | median risk |
|---|---|---|---|---|---|---|---|
| COUNTER candles (your nodes) | 3753 | -0.223 (-5.3) | 2798 | -0.231 (-2.01) | 29% | 46% | 1.02% |
|   long (red in up-leg) | 2116 | -0.228 (-6.33) | 1822 | -0.350 (-2.01) | 28% | 45% | 1.02% |
|   short (green in down-leg) | 1637 | -0.217 (-2.57) | 976 | -0.010 (-0.15) | 32% | 49% | 1.01% |
|   node in lower third of leg | 622 | -0.420 (-4.91) | 425 | -0.156 (-1.29) | 19% | 40% | 0.92% |
|   node in middle third | 1207 | -0.026 (-0.51) | 760 | +0.192 (2.29) | 34% | 54% | 1.09% |
|   node in upper third | 1924 | -0.283 (-4.03) | 1613 | -0.450 (-2.33) | 30% | 45% | 1.01% |
|   1 candle | 2411 | -0.252 (-4.17) | 1799 | -0.245 (-1.39) | 29% | 48% | 0.93% |
|   2+ candles | 1342 | -0.171 (-3.78) | 999 | -0.206 (-4.02) | 29% | 43% | 1.26% |
|   room ≥ 2R | 2434 | -0.251 (-4.0) | 1926 | -0.292 (-1.76) | 23% | 46% | 0.97% |
|   touched within 12h | 1619 | -0.290 (-3.59) | 1278 | -0.416 (-1.71) | 34% | 45% | 0.91% |
|   touched after 12h | 2134 | -0.173 (-4.13) | 1520 | -0.076 (-1.33) | 25% | 47% | 1.12% |
| CONTROL same-colour candles | 3893 | -0.156 (-5.62) | 2915 | -0.134 (-3.79) | 29% | 46% | 1.05% |

Real edge = positive in BOTH periods and clearly better than the control. t below ~2 = not proven.

## Nodes found in the last 5 days (for comparison with the user's chart)

| formed (UTC) | leg | node low | node high | candles | confirmed (UTC) |
|---|---|---|---|---|---|
| 26 Nov 14:00 | up | 59915 | 60968 | 3 | 27 Nov 02:00 |
| 26 Nov 18:00 | up | 60398 | 60768 | 1 | 27 Nov 02:00 |
| 26 Nov 22:00 | up | 60463 | 60821 | 1 | 27 Nov 02:00 |
| 29 Nov 12:00 | up | 58700 | 59174 | 1 | 29 Nov 14:00 |
| 30 Nov 10:00 | down | 59249 | 59739 | 1 | 30 Nov 12:00 |
| 30 Nov 16:00 | down | 58723 | 59256 | 1 | 30 Nov 18:00 |
| 01 Dec 00:00 | up | 59267 | 59675 | 2 | 01 Dec 03:00 |
