# Learning with both batches (cross-validated: fit on one batch, test on the other)

## 1) Leg start within 3h of yours

| rule | batch 2 | batch 3 |
|---|---|---|
| anchored 12 | 61% | 68% |
| anchored 16 | 50% | 77% |
| impulse 0.8 / retr 0.35 | 50% | 50% |
| impulse 0.8 / retr 0.5 | 50% | 50% |
| anchored 8 | 39% | 55% |
| impulse 0.6 / retr 0.35 | 39% | 50% |
| impulse 0.6 / retr 0.5 | 39% | 50% |
| impulse 0.4 / retr 0.25 | 33% | 55% |
| impulse 0.6 / retr 0.25 | 33% | 55% |
| anchored 24 | 44% | 41% |

cross-validation: fit on 2 -> anchored 12: test on 3 = 68%; fit on 3 -> anchored 16: test on 2 = 50%

## 2) Node, using the best leg rule (anchored 12)

| node rule | batch 2 mean IoU (>=0.5) | batch 3 mean IoU (>=0.5) |
|---|---|---|
| box15 0.30-0.70 W3.0 | 0.44 (44%) | 0.54 (71%) |
| box15 0.30-0.70 W5.0 | 0.52 (61%) | 0.44 (38%) |
| band 0.25-0.60 | 0.46 (33%) | 0.46 (52%) |
| band 0.30-0.70 | 0.50 (44%) | 0.42 (38%) |
| band 0.33-0.67 | 0.49 (39%) | 0.42 (33%) |
| band 0.35-0.75 | 0.51 (44%) | 0.38 (29%) |
| box15 0.25-0.75 W3.0 | 0.40 (50%) | 0.46 (52%) |
| box15 0.25-0.75 W5.0 | 0.46 (44%) | 0.40 (33%) |
| band 0.40-0.70 | 0.50 (44%) | 0.36 (29%) |
| box15 0.30-0.70 W8.0 | 0.40 (22%) | 0.33 (10%) |
| box15 0.25-0.75 W8.0 | 0.40 (17%) | 0.31 (10%) |

## 3) Trade vs NO (medians, and band fitted on one batch, tested on the other)

```
             speed  hours   size  bo_atr  spike  top3  pre_trend
batch trade                                                     
2     False   0.87   15.5  10.10    4.70   0.30  0.68       4.88
      True    0.83   16.0  10.95    5.76   0.32  0.65       0.71
3     False   0.75   15.0  11.63    4.38   0.32  0.69       4.80
      True    1.07   11.0  11.61    5.55   0.30  0.67       3.66
```

- speed: fit 2: 0.42-0.99 (fit 77%) -> test 3: 37% (always-trade 73%) | fit 3: 0.24-2.47 (fit 77%) -> test 2: 60% (always-trade 60%)
- size: fit 2: 7.24-13.97 (fit 73%) -> test 3: 50% (always-trade 73%) | fit 3: 4.37-21.23 (fit 77%) -> test 2: 63% (always-trade 60%)
- hours: fit 2: 14.00-17.00 (fit 67%) -> test 3: 27% (always-trade 73%) | fit 3: 6.00-19.00 (fit 73%) -> test 2: 57% (always-trade 60%)
- bo_atr: fit 2: 4.05-9.76 (fit 73%) -> test 3: 73% (always-trade 73%) | fit 3: 3.16-8.93 (fit 80%) -> test 2: 60% (always-trade 60%)
- spike: fit 2: 0.17-0.60 (fit 67%) -> test 3: 77% (always-trade 73%) | fit 3: 0.21-0.53 (fit 87%) -> test 2: 63% (always-trade 60%)
- top3: fit 2: 0.47-0.79 (fit 67%) -> test 3: 70% (always-trade 73%) | fit 3: 0.49-0.97 (fit 80%) -> test 2: 60% (always-trade 60%)
- pre_trend: fit 2: -2.41-4.45 (fit 83%) -> test 3: 67% (always-trade 73%) | fit 3: -1.98-9.77 (fit 77%) -> test 2: 60% (always-trade 60%)
- two-sided (too fast OR too slow): fit 2: spike<=0.60 & pre_trend<=4.4 (fit 87%) -> test 3: 67% (always-trade 73%) | fit 3: spike<=0.53 & pre_trend<=9.8 (fit 80%) -> test 2: 60% (always-trade 60%)