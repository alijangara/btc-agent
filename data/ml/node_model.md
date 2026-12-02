# Full node model on round-2 charts

- trade / no agreement: 63% of 30 charts
  - you TRADE, model TRADE: 17; you TRADE, model NO: 1; you NO, model TRADE: 10; both NO: 2
- leg start error (charts both trade): median 0.0 h, within 3h 53%
- node IoU (charts both trade): mean 0.48, >=0.5 on 41%
- trade filter learned: move_h_0.2 <= 32.00 -> agreement 77% (leave-one-out 53%); you NO but model TRADE now: 3, you TRADE but model NO: 4

medians (False = your NO, True = your TRADE):
```
user_trade       False  True 
imp_speed         0.84   0.85
imp_atr           9.86  10.39
move_h_0.15       1.50   0.00
move_speed_0.15   1.15   1.29
move_h_0.2       64.50   8.50
move_speed_0.2    0.36   0.88
move_h_0.25      77.00  45.50
move_speed_0.25   0.33   0.38
```

| chart | you | model | model+filter | leg start err h | node IoU |
|---|---|---|---|---|---|
| 1 | trade | trade | no | 0.0 | 0.37 |
| 2 | no | no | no | nan | nan |
| 3 | no | trade | no | nan | nan |
| 4 | no | trade | trade | nan | nan |
| 5 | no | trade | no | nan | nan |
| 6 | trade | no | no | nan | nan |
| 7 | trade | trade | trade | 0.0 | 0.69 |
| 8 | trade | trade | trade | 12.0 | 0.65 |
| 9 | no | trade | trade | nan | nan |
| 10 | trade | trade | trade | 0.0 | 0.91 |
| 11 | no | trade | no | nan | nan |
| 12 | no | trade | no | nan | nan |
| 13 | no | no | no | nan | nan |
| 14 | trade | trade | trade | 0.0 | 0.65 |
| 15 | trade | trade | trade | 10.0 | 0.32 |
| 16 | trade | trade | trade | 6.0 | 0.41 |
| 17 | trade | trade | trade | 0.0 | 0.22 |
| 18 | trade | trade | no | 12.0 | 0.49 |
| 19 | no | trade | no | nan | nan |
| 20 | no | trade | no | nan | nan |
| 21 | trade | trade | trade | 21.0 | 0.03 |
| 22 | no | trade | trade | nan | nan |
| 23 | trade | trade | trade | 4.0 | 0.13 |
| 24 | trade | trade | trade | 0.0 | 0.35 |
| 25 | no | trade | no | nan | nan |
| 26 | trade | trade | trade | 0.0 | 0.68 |
| 27 | trade | trade | no | 0.0 | 0.92 |
| 28 | trade | trade | trade | 0.0 | 0.89 |
| 29 | trade | trade | trade | 17.0 | 0.46 |
| 30 | trade | trade | trade | 24.0 | 0.00 |