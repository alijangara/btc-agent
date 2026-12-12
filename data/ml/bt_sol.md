# SOLUSDT backtest 2024-01-01 → now

Approved daily nodes: 10. 1h gold nodes picked by eye: 145.

| set | trades | win | avg R | total R | profit factor | max DD (R) | exits |
|---|---|---|---|---|---|---|---|
| A: daily node, first touch | 1 | 0% | -1.01 | -1.0 | 0.00 | 1.0 | stop 1 |
| B: 1h gold, trend=leg, same-zone gap=0R | 22 | 45% | -0.05 | -1.2 | 0.90 | 4.4 | stop 12, trail 6, target 4 |
| B: 1h gold, trend=line, same-zone gap=0R | 15 | 33% | -0.32 | -4.9 | 0.53 | 6.8 | stop 10, trail 4, target 1 |
| B: 1h gold, trend=node, same-zone gap=0R | 11 | 45% | -0.07 | -0.8 | 0.88 | 4.4 | stop 6, trail 4, target 1 |
| B: 1h gold, trend=2of3, same-zone gap=0R | 10 | 50% | +0.03 | +0.3 | 1.06 | 3.4 | stop 5, trail 4, target 1 |
| B: 1h gold, trend=3of3, same-zone gap=0R | 10 | 50% | +0.03 | +0.3 | 1.06 | 3.4 | stop 5, trail 4, target 1 |
| B: 1h gold, trend=leg, same-zone gap=0.5R | 27 | 48% | -0.02 | -0.5 | 0.96 | 5.5 | stop 14, trail 8, target 5 |
| B: 1h gold, trend=line, same-zone gap=0.5R | 19 | 37% | -0.28 | -5.3 | 0.57 | 7.8 | stop 12, trail 6, target 1 |
| B: 1h gold, trend=node, same-zone gap=0.5R | 17 | 53% | +0.05 | +0.9 | 1.11 | 5.5 | stop 8, trail 6, target 3 |
| B: 1h gold, trend=2of3, same-zone gap=0.5R | 14 | 57% | +0.14 | +2.0 | 1.32 | 3.4 | stop 6, trail 6, target 2 |
| B: 1h gold, trend=3of3, same-zone gap=0.5R | 13 | 54% | +0.07 | +0.9 | 1.14 | 4.4 | stop 6, trail 6, target 1 |

By year (B, same-zone gap 0 = exact spec):

| trend | year | trades | win | avg R | total R | profit factor | max DD | exits |
|---|---|---|---|---|---|---|---|---|
| leg | 2024 | 14 | 57% | +0.23 | +3.2 | 1.52 | 4.1 | stop 6, trail 5, target 3 |
| leg | 2025 | 5 | 40% | -0.24 | -1.2 | 0.61 | 2.0 | stop 3, target 1, trail 1 |
| leg | 2026 | 3 | 0% | -1.06 | -3.2 | 0.00 | 3.2 | stop 3 |
| line | 2024 | 8 | 50% | +0.07 | +0.6 | 1.14 | 3.1 | stop 4, trail 3, target 1 |
| line | 2025 | 4 | 25% | -0.57 | -2.3 | 0.25 | 3.1 | stop 3, trail 1 |
| line | 2026 | 3 | 0% | -1.05 | -3.1 | 0.00 | 3.1 | stop 3 |
| node | 2024 | 5 | 80% | +0.73 | +3.6 | 4.56 | 1.0 | trail 3, stop 1, target 1 |
| node | 2025 | 3 | 33% | -0.42 | -1.3 | 0.38 | 2.0 | stop 2, trail 1 |
| node | 2026 | 3 | 0% | -1.05 | -3.1 | 0.00 | 3.1 | stop 3 |
| 2of3 | 2024 | 5 | 80% | +0.73 | +3.6 | 4.56 | 1.0 | trail 3, stop 1, target 1 |
| 2of3 | 2025 | 3 | 33% | -0.42 | -1.3 | 0.38 | 2.0 | stop 2, trail 1 |
| 2of3 | 2026 | 2 | 0% | -1.05 | -2.1 | 0.00 | 2.1 | stop 2 |
| 3of3 | 2024 | 5 | 80% | +0.73 | +3.6 | 4.56 | 1.0 | trail 3, stop 1, target 1 |
| 3of3 | 2025 | 3 | 33% | -0.42 | -1.3 | 0.38 | 2.0 | stop 2, trail 1 |
| 3of3 | 2026 | 2 | 0% | -1.05 | -2.1 | 0.00 | 2.1 | stop 2 |

Setups not traded:

- 2of3 / gap 0.0 / no room: 6
- 2of3 / gap 0.0 / too fast: 1
- 2of3 / gap 0.5 / no room: 2
- 2of3 / gap 0.5 / too fast: 1
- 3of3 / gap 0.0 / no room: 5
- 3of3 / gap 0.0 / too fast: 1
- 3of3 / gap 0.5 / no room: 2
- 3of3 / gap 0.5 / too fast: 1
- all / gap nan / no room: 1
- all / gap nan / too fast: 1
- leg / gap 0.0 / no room: 17
- leg / gap 0.0 / too fast: 6
- leg / gap 0.5 / no room: 12
- leg / gap 0.5 / too fast: 6
- line / gap 0.0 / no room: 17
- line / gap 0.0 / too fast: 8
- line / gap 0.5 / no room: 13
- line / gap 0.5 / too fast: 8
- node / gap 0.0 / no room: 15
- node / gap 0.0 / too fast: 6
- node / gap 0.5 / no room: 9
- node / gap 0.5 / too fast: 6
