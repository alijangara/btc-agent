# Full node model on round-2 charts

- trade / no agreement: 63% of 30 charts
  - you TRADE, model TRADE: 17; you TRADE, model NO: 1; you NO, model TRADE: 10; both NO: 2
- leg start error (charts both trade): median 0.0 h, within 3h 53%
- node IoU (charts both trade): mean 0.48, >=0.5 on 41%

| chart | you | model | leg start err h | node IoU |
|---|---|---|---|---|
| 1 | trade | trade | 0.0 | 0.37 |
| 2 | no | no | nan | nan |
| 3 | no | trade | nan | nan |
| 4 | no | trade | nan | nan |
| 5 | no | trade | nan | nan |
| 6 | trade | no | nan | nan |
| 7 | trade | trade | 0.0 | 0.69 |
| 8 | trade | trade | 12.0 | 0.65 |
| 9 | no | trade | nan | nan |
| 10 | trade | trade | 0.0 | 0.91 |
| 11 | no | trade | nan | nan |
| 12 | no | trade | nan | nan |
| 13 | no | no | nan | nan |
| 14 | trade | trade | 0.0 | 0.65 |
| 15 | trade | trade | 10.0 | 0.32 |
| 16 | trade | trade | 6.0 | 0.41 |
| 17 | trade | trade | 0.0 | 0.22 |
| 18 | trade | trade | 12.0 | 0.49 |
| 19 | no | trade | nan | nan |
| 20 | no | trade | nan | nan |
| 21 | trade | trade | 21.0 | 0.03 |
| 22 | no | trade | nan | nan |
| 23 | trade | trade | 4.0 | 0.13 |
| 24 | trade | trade | 0.0 | 0.35 |
| 25 | no | trade | nan | nan |
| 26 | trade | trade | 0.0 | 0.68 |
| 27 | trade | trade | 0.0 | 0.92 |
| 28 | trade | trade | 0.0 | 0.89 |
| 29 | trade | trade | 17.0 | 0.46 |
| 30 | trade | trade | 24.0 | 0.00 |