# BNBUSDT backtest 2024-01-01 → now

Approved daily nodes: 22. 1h gold nodes picked by eye: 133.

| set | trades | win | avg R | total R | profit factor | max DD (R) | exits |
|---|---|---|---|---|---|---|---|
| A: daily node, first touch | 0 | – | – | – | – | – |
| B: 1h gold, trend=leg, same-zone gap=0R | 18 | 39% | -0.30 | -5.4 | 0.53 | 5.4 | stop 11, trail 4, target 3 |
| B: 1h gold, trend=line, same-zone gap=0R | 17 | 47% | -0.08 | -1.4 | 0.85 | 4.1 | stop 9, trail 4, target 4 |
| B: 1h gold, trend=node, same-zone gap=0R | 18 | 50% | +0.02 | +0.3 | 1.03 | 4.5 | stop 9, target 5, trail 4 |
| B: 1h gold, trend=2of3, same-zone gap=0R | 11 | 45% | -0.20 | -2.2 | 0.66 | 5.3 | stop 6, trail 3, target 2 |
| B: 1h gold, trend=3of3, same-zone gap=0R | 11 | 45% | -0.20 | -2.2 | 0.66 | 5.3 | stop 6, trail 3, target 2 |
| B: 1h gold, trend=leg, same-zone gap=0.5R | 30 | 40% | -0.27 | -8.2 | 0.57 | 10.8 | stop 18, trail 7, target 5 |
| B: 1h gold, trend=line, same-zone gap=0.5R | 26 | 50% | +0.00 | +0.0 | 1.00 | 5.6 | stop 13, target 7, trail 6 |
| B: 1h gold, trend=node, same-zone gap=0.5R | 27 | 52% | +0.05 | +1.2 | 1.09 | 7.8 | stop 13, target 8, trail 6 |
| B: 1h gold, trend=2of3, same-zone gap=0.5R | 16 | 38% | -0.33 | -5.3 | 0.50 | 9.5 | stop 10, trail 3, target 3 |
| B: 1h gold, trend=3of3, same-zone gap=0.5R | 15 | 40% | -0.28 | -4.3 | 0.55 | 8.5 | stop 9, trail 3, target 3 |

By year (B, same-zone gap 0 = exact spec):

| trend | year | trades | win | avg R | total R | profit factor | max DD | exits |
|---|---|---|---|---|---|---|---|---|
| leg | 2024 | 10 | 40% | -0.25 | -2.5 | 0.59 | 2.8 | stop 6, trail 2, target 2 |
| leg | 2025 | 8 | 38% | -0.35 | -2.8 | 0.47 | 5.3 | stop 5, trail 2, target 1 |
| line | 2024 | 6 | 33% | -0.41 | -2.4 | 0.41 | 4.1 | stop 4, trail 1, target 1 |
| line | 2025 | 11 | 55% | +0.09 | +1.0 | 1.19 | 3.4 | stop 5, target 3, trail 3 |
| node | 2024 | 7 | 57% | +0.20 | +1.4 | 1.45 | 2.4 | target 3, stop 3, trail 1 |
| node | 2025 | 10 | 50% | +0.00 | +0.0 | 1.00 | 3.4 | stop 5, trail 3, target 2 |
| node | 2026 | 1 | 0% | -1.11 | -1.1 | 0.00 | 1.1 | stop 1 |
| 2of3 | 2024 | 3 | 67% | +0.21 | +0.6 | 1.62 | 1.0 | trail 1, stop 1, target 1 |
| 2of3 | 2025 | 8 | 38% | -0.35 | -2.8 | 0.47 | 5.3 | stop 5, trail 2, target 1 |
| 3of3 | 2024 | 3 | 67% | +0.21 | +0.6 | 1.62 | 1.0 | trail 1, stop 1, target 1 |
| 3of3 | 2025 | 8 | 38% | -0.35 | -2.8 | 0.47 | 5.3 | stop 5, trail 2, target 1 |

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
