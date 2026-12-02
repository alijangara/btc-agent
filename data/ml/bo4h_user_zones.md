# User zones on the 42 4h-breakout charts (2017-2022)

charts marked: 26 of 42; zones: 27; trades filled: 25

## Shape of user zones vs code nodes (median)

- width: 2.70% = 2.6 ATR(1h)  (code: 1.82%)
- position of zone middle in the move (0 = move start, 1 = breakout close): 0.62 (code: 0.25-0.75 by rule)
- near edge distance from breakout close: 1.46 ATR(4h)
- overlaps the breakout candle: 85%
- zone starts 15 h before the breakout
- overlap with code node: 25% (0 = completely different place)

## Trades on user zones (user exit, first touch after chart end)

- all filled: n=25, total -9.32R, avg -0.37R, wins 36%
- first pullback only (piv_1h_k2): n=2, total -2.05R, avg -1.03R, wins 0%
- first pullback only (piv_1h_k3): n=3, total -1.58R, avg -0.53R, wins 33%
- first pullback only (piv_4h_k2): n=14, total -3.46R, avg -0.25R, wins 43%
- code trades on charts you skipped: n=16, total -7.22R, avg -0.45R, wins 31%
- code trades on charts you marked: n=26, total -13.19R, avg -0.51R, wins 31%

## Per zone

| # | dir | zone | code node | frac | width ATR1h | result | R | 1st pullback (1h k3) |
|---|---|---|---|---|---|---|---|---|
| 1.1 | L | 7939-8056 | 7602-7710 | 0.96 | 1.7 | target | +1.47 | False |
| 2.1 | L | 7935-8053 | 7654-7790 | 0.75 | 1.6 | target | +1.47 | False |
| 5.1 | S | 3498-3542 | 3729-3829 | 0.81 | 0.6 | stop | -1.06 | False |
| 8.1 | L | 7197-7462 | 6750-7088 | 0.75 | 2.0 | stop | -1.02 | False |
| 10.1 | L | 11671-12005 | 10861-11152 | 0.82 | 2.2 | half_then_be | +0.48 | False |
| 12.1 | L | 10754-11067 | 10631-10780 | 0.62 | 2.8 | stop | -1.03 | False |
| 13.1 | L | 10762-11056 | 11465-11648 | 0.32 | 2.3 | stop | -1.03 | False |
| 14.1 | S | 7911-8095 | 7920-8012 | 0.36 | 2.4 | stop | -1.04 | False |
| 16.1 | S | 6832-6952 | 7008-7073 | 0.68 | 2.9 | stop | -1.05 | False |
| 18.1 | L | 8546-8970 | 8681-8932 | 0.71 | 3.1 | stop | -1.02 | True |
| 19.1 | L | 9015-9391 | 9125-9315 | 0.51 | 3.3 | stop | -1.02 | False |
| 21.1 | L | 11099-11451 | 11034-11190 | 0.65 | 3.5 | stop | -1.03 | False |
| 21.2 | L | 9806-10447 | 11034-11190 | -0.40 | 6.5 | not filled | +0.00 | nan |
| 22.1 | L | 12080-12211 | 11811-11947 | 0.73 | 2.0 | half_then_be | +0.44 | False |
| 23.1 | L | 16157-16474 | 16107-16292 | 0.58 | 2.6 | target | +1.48 | False |
| 24.1 | L | 16528-17098 | 16538-16786 | 0.69 | 4.1 | stop | -1.03 | False |
| 25.1 | L | 31006-31848 | 28625-29290 | 0.95 | 2.5 | stop | -1.03 | True |
| 29.1 | S | 30368-31086 | 30407-30984 | 0.60 | 2.8 | stop | -1.04 | False |
| 31.1 | L | 45764-46692 | 45833-46666 | 0.61 | 1.9 | stop | -1.04 | False |
| 33.1 | L | 63002-64584 | 62311-63629 | 0.61 | 3.3 | half_then_be | +0.47 | True |
| 34.1 | L | 61523-63336 | 61619-62328 | 0.46 | 3.6 | half_then_be | +0.48 | False |
| 35.1 | S | 56467-58016 | 56073-57166 | 0.38 | 2.4 | stop | -1.03 | False |
| 36.1 | L | 40192-42978 | 40180-40885 | 0.70 | 8.0 | half_then_be | +0.49 | False |
| 37.1 | S | 36603-37918 | 37085-37981 | 0.55 | 2.9 | stop | -1.02 | False |
| 39.1 | S | 41763-42497 | 42107-42897 | 0.63 | 2.6 | half_then_be | +0.46 | False |
| 40.1 | S | 24534-26312 | 20852-21794 | -0.50 | 6.8 | not filled | +0.00 | nan |
| 42.1 | L | 19685-19901 | 19292-19451 | 0.60 | 2.2 | stop | -1.08 | False |