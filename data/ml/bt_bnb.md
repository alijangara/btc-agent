# BNBUSDT backtest 2024-01-01 → now

Approved daily nodes: 22. 1h gold nodes picked by eye: 133.

| set | trades | win | avg R | total R | profit factor | max DD (R) | exits |
|---|---|---|---|---|---|---|---|
| A: daily node, first touch | 0 | – | – | – | – | – |
| B: 1h gold, trend=leg, same-zone gap=0R | 18 | 50% | +0.06 | +1.2 | 1.12 | 2.8 | stop 9, trail 5, target 4 |
| B: 1h gold, trend=line, same-zone gap=0R | 17 | 59% | +0.30 | +5.1 | 1.70 | 4.1 | stop 7, trail 5, target 5 |
| B: 1h gold, trend=node, same-zone gap=0R | 18 | 61% | +0.38 | +6.8 | 1.92 | 2.4 | stop 7, target 6, trail 5 |
| B: 1h gold, trend=2of3, same-zone gap=0R | 11 | 64% | +0.39 | +4.3 | 2.03 | 2.1 | trail 4, stop 4, target 3 |
| B: 1h gold, trend=3of3, same-zone gap=0R | 11 | 64% | +0.39 | +4.3 | 2.03 | 2.1 | trail 4, stop 4, target 3 |
| B: 1h gold, trend=leg, same-zone gap=0.5R | 30 | 50% | +0.02 | +0.6 | 1.04 | 3.3 | stop 15, trail 9, target 6 |
| B: 1h gold, trend=line, same-zone gap=0.5R | 26 | 62% | +0.34 | +8.8 | 1.85 | 3.1 | stop 10, trail 8, target 8 |
| B: 1h gold, trend=node, same-zone gap=0.5R | 27 | 63% | +0.37 | +10.0 | 1.96 | 3.1 | stop 10, target 9, trail 8 |
| B: 1h gold, trend=2of3, same-zone gap=0.5R | 16 | 56% | +0.22 | +3.5 | 1.48 | 3.2 | stop 7, trail 5, target 4 |
| B: 1h gold, trend=3of3, same-zone gap=0.5R | 15 | 60% | +0.30 | +4.5 | 1.72 | 3.2 | stop 6, trail 5, target 4 |

By year (B, same-zone gap 0 = exact spec):

| trend | year | trades | win | avg R | total R | profit factor | max DD | exits |
|---|---|---|---|---|---|---|---|---|
| leg | 2024 | 10 | 40% | -0.25 | -2.5 | 0.59 | 2.8 | stop 6, trail 2, target 2 |
| leg | 2025 | 8 | 62% | +0.46 | +3.7 | 2.17 | 2.1 | trail 3, stop 3, target 2 |
| line | 2024 | 6 | 33% | -0.41 | -2.4 | 0.41 | 4.1 | stop 4, trail 1, target 1 |
| line | 2025 | 11 | 73% | +0.68 | +7.5 | 3.38 | 2.1 | target 4, trail 4, stop 3 |
| node | 2024 | 7 | 57% | +0.20 | +1.4 | 1.45 | 2.4 | target 3, stop 3, trail 1 |
| node | 2025 | 10 | 70% | +0.65 | +6.5 | 3.06 | 2.1 | trail 4, target 3, stop 3 |
| node | 2026 | 1 | 0% | -1.11 | -1.1 | 0.00 | 1.1 | stop 1 |
| 2of3 | 2024 | 3 | 67% | +0.21 | +0.6 | 1.62 | 1.0 | trail 1, stop 1, target 1 |
| 2of3 | 2025 | 8 | 62% | +0.46 | +3.7 | 2.17 | 2.1 | trail 3, stop 3, target 2 |
| 3of3 | 2024 | 3 | 67% | +0.21 | +0.6 | 1.62 | 1.0 | trail 1, stop 1, target 1 |
| 3of3 | 2025 | 8 | 62% | +0.46 | +3.7 | 2.17 | 2.1 | trail 3, stop 3, target 2 |

Setups not traded:

- 2of3 / gap 0.0 / no room: 15
- 2of3 / gap 0.5 / no room: 10
- 3of3 / gap 0.0 / no room: 14
- 3of3 / gap 0.5 / no room: 10
- all / gap nan / no room: 2
- leg / gap 0.0 / no room: 37
- leg / gap 0.5 / no room: 25
- line / gap 0.0 / no room: 29
- line / gap 0.5 / no room: 20
- node / gap 0.0 / no room: 28
- node / gap 0.5 / no room: 19
