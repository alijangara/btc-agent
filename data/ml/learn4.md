# Three sets: BTC round 2, BTC round 3, ETH (your corrections)

## 1-2) Leg (start within 3h) and node (mean IoU / share >=0.5) per set

| rule | BTC2 leg | BTC2 node | BTC3 leg | BTC3 node | ETH1 leg | ETH1 node | avg |
|---|---|---|---|---|---|---|---|
| anchored12 | 61% | 0.41 (39%) | 68% | 0.55 (71%) | 50% | 0.35 (33%) | 1.04 |
| hybrid W2.0 M8 X24 | 50% | 0.40 (44%) | 59% | 0.53 (67%) | 58% | 0.46 (58%) | 1.02 |
| hybrid W2.0 M6 X24 | 50% | 0.40 (44%) | 59% | 0.47 (57%) | 58% | 0.46 (58%) | 1.00 |
| hybrid W2.0 M8 X36 | 44% | 0.40 (44%) | 59% | 0.53 (67%) | 58% | 0.46 (58%) | 1.00 |
| hybrid W2.0 M6 X36 | 44% | 0.40 (44%) | 59% | 0.47 (57%) | 58% | 0.46 (58%) | 0.98 |
| hybrid W2.0 M4 X24 | 39% | 0.37 (44%) | 50% | 0.38 (43%) | 67% | 0.48 (58%) | 0.93 |
| hybrid W2.0 M8 X12 | 44% | 0.40 (44%) | 59% | 0.53 (67%) | 33% | 0.46 (58%) | 0.92 |
| hybrid W2.0 M6 X12 | 44% | 0.40 (44%) | 55% | 0.47 (57%) | 33% | 0.46 (58%) | 0.89 |
| hybrid W3.0 M8 X36 | 33% | 0.35 (44%) | 45% | 0.44 (52%) | 50% | 0.57 (58%) | 0.88 |
| hybrid W3.0 M8 X24 | 39% | 0.35 (44%) | 41% | 0.44 (52%) | 42% | 0.57 (58%) | 0.86 |
| hybrid W2.0 M4 X36 | 33% | 0.37 (44%) | 41% | 0.38 (43%) | 58% | 0.48 (58%) | 0.85 |
| hybrid W3.0 M6 X12 | 50% | 0.35 (44%) | 41% | 0.37 (43%) | 33% | 0.59 (67%) | 0.85 |
| anchored12 | 61% | 0.41 (39%) | 68% | 0.55 (71%) | 50% | 0.35 (33%) | 1.04 |

leave-one-set-out:
- pick on ['BTC3', 'ETH1'] -> hybrid W2.0 M8 X24; on BTC2: leg 50%, node 0.40
- pick on ['BTC2', 'ETH1'] -> hybrid W2.0 M6 X24; on BTC3: leg 59%, node 0.47
- pick on ['BTC2', 'BTC3'] -> anchored12; on ETH1: leg 50%, node 0.35

## 3) Fast / slow / trade: medians

```
             speed  hours  size_atr  spike  bo_body_atr4  bo_wick  pre_trend  vol_ratio  move_pct
set  reason                                                                                      
BTC2 no       0.87   15.5     10.10   0.30          2.36     0.19       4.88       1.07      4.45
     trade    0.83   16.0     10.95   0.32          2.63     0.15       0.71       0.96      5.38
BTC3 no       0.75   15.0     11.63   0.32          2.47     0.21       4.80       1.28      8.27
     trade    1.07   11.0     11.61   0.30          2.54     0.20       3.66       1.08      6.09
ETH1 fast     1.30   12.0     15.51   0.53          3.67     0.17       0.45       0.98      7.05
     no       0.78   15.0     10.99   0.39          2.84     0.25       1.69       1.30      7.87
     slow     0.76   14.0     12.99   0.23          2.50     0.14       6.22       1.43     12.66
     trade    1.00   13.5     10.04   0.40          2.38     0.19       2.52       1.11      7.44
```

two-sided band per feature (trade if lo <= x <= hi): fit on ETH -> test on BTC2+BTC3, and fit on BTC -> test on ETH
- speed: ETH fit 0.52-0.68 (70%) -> BTC 37% (always-trade 67%) | BTC fit 0.42-1.93 (72%) -> ETH 57% (always-no 60%)
- hours: ETH fit 10.00-10.00 (67%) -> BTC 37% (always-trade 67%) | BTC fit 4.00-19.00 (67%) -> ETH 40% (always-no 60%)
- size_atr: ETH fit 6.79-8.85 (77%) -> BTC 43% (always-trade 67%) | BTC fit 6.72-21.23 (73%) -> ETH 43% (always-no 60%)
- spike: ETH fit 0.30-0.42 (83%) -> BTC 45% (always-trade 67%) | BTC fit 0.21-0.53 (75%) -> ETH 63% (always-no 60%)
- bo_body_atr4: ETH fit 1.66-2.55 (77%) -> BTC 52% (always-trade 67%) | BTC fit 1.61-3.96 (77%) -> ETH 50% (always-no 60%)
- bo_wick: ETH fit 0.16-0.21 (73%) -> BTC 45% (always-trade 67%) | BTC fit 0.02-0.28 (68%) -> ETH 40% (always-no 60%)
- pre_trend: ETH fit 2.47-5.03 (73%) -> BTC 45% (always-trade 67%) | BTC fit -2.41-4.45 (75%) -> ETH 50% (always-no 60%)
- vol_ratio: ETH fit 0.94-1.20 (77%) -> BTC 45% (always-trade 67%) | BTC fit 0.65-1.90 (70%) -> ETH 47% (always-no 60%)
- move_pct: ETH fit 3.84-4.40 (70%) -> BTC 28% (always-trade 67%) | BTC fit 1.99-10.02 (72%) -> ETH 43% (always-no 60%)