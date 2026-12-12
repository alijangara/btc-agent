# XRPUSDT backtest 2024-01-01 → now

Approved daily nodes: 5. 1h gold nodes picked by eye: 132.

| set | trades | win | avg R | total R | profit factor | max DD (R) | exits |
|---|---|---|---|---|---|---|---|
| A: daily node, first touch | 0 | – | – | – | – | – |
| B: 1h gold, trend=leg, same-zone gap=0R | 17 | 35% | -0.23 | -3.9 | 0.66 | 5.5 | stop 11, target 4, trail 2 |
| B: 1h gold, trend=line, same-zone gap=0R | 19 | 32% | -0.35 | -6.6 | 0.51 | 6.6 | stop 13, trail 4, target 2 |
| B: 1h gold, trend=node, same-zone gap=0R | 15 | 33% | -0.30 | -4.5 | 0.56 | 4.5 | stop 10, trail 3, target 2 |
| B: 1h gold, trend=2of3, same-zone gap=0R | 9 | 22% | -0.44 | -4.0 | 0.44 | 4.0 | stop 7, trail 1, target 1 |
| B: 1h gold, trend=3of3, same-zone gap=0R | 9 | 22% | -0.44 | -4.0 | 0.44 | 4.0 | stop 7, trail 1, target 1 |
| B: 1h gold, trend=leg, same-zone gap=0.5R | 18 | 39% | -0.18 | -3.2 | 0.72 | 5.5 | stop 11, target 4, trail 3 |
| B: 1h gold, trend=line, same-zone gap=0.5R | 23 | 30% | -0.37 | -8.5 | 0.48 | 8.5 | stop 16, trail 4, target 3 |
| B: 1h gold, trend=node, same-zone gap=0.5R | 19 | 37% | -0.25 | -4.7 | 0.62 | 5.6 | stop 12, trail 4, target 3 |
| B: 1h gold, trend=2of3, same-zone gap=0.5R | 9 | 22% | -0.44 | -4.0 | 0.44 | 4.0 | stop 7, trail 1, target 1 |
| B: 1h gold, trend=3of3, same-zone gap=0.5R | 9 | 22% | -0.44 | -4.0 | 0.44 | 4.0 | stop 7, trail 1, target 1 |

By year (B, same-zone gap 0 = exact spec):

| trend | year | trades | win | avg R | total R | profit factor | max DD | exits |
|---|---|---|---|---|---|---|---|---|
| leg | 2024 | 7 | 14% | -0.79 | -5.5 | 0.10 | 5.5 | stop 6, trail 1 |
| leg | 2025 | 2 | 100% | +1.63 | +3.3 | ∞ | 0.0 | trail 1, target 1 |
| leg | 2026 | 8 | 38% | -0.20 | -1.6 | 0.69 | 3.0 | stop 5, target 3 |
| line | 2024 | 8 | 12% | -0.82 | -6.5 | 0.09 | 6.5 | stop 7, trail 1 |
| line | 2025 | 2 | 100% | +1.52 | +3.0 | ∞ | 0.0 | trail 2 |
| line | 2026 | 9 | 33% | -0.35 | -3.1 | 0.50 | 4.5 | stop 6, target 2, trail 1 |
| node | 2024 | 4 | 0% | -1.02 | -4.1 | 0.00 | 4.1 | stop 4 |
| node | 2025 | 3 | 67% | +0.67 | +2.0 | 2.92 | 1.0 | trail 2, stop 1 |
| node | 2026 | 8 | 38% | -0.30 | -2.4 | 0.54 | 2.4 | stop 5, target 2, trail 1 |
| 2of3 | 2024 | 3 | 0% | -1.02 | -3.1 | 0.00 | 3.1 | stop 3 |
| 2of3 | 2025 | 1 | 100% | +2.14 | +2.1 | ∞ | 0.0 | trail 1 |
| 2of3 | 2026 | 5 | 20% | -0.62 | -3.1 | 0.25 | 3.1 | stop 4, target 1 |
| 3of3 | 2024 | 3 | 0% | -1.02 | -3.1 | 0.00 | 3.1 | stop 3 |
| 3of3 | 2025 | 1 | 100% | +2.14 | +2.1 | ∞ | 0.0 | trail 1 |
| 3of3 | 2026 | 5 | 20% | -0.62 | -3.1 | 0.25 | 3.1 | stop 4, target 1 |

Setups not traded:

- 2of3 / gap 0.0 / no room: 6
- 2of3 / gap 0.0 / too fast: 8
- 2of3 / gap 0.5 / no room: 6
- 2of3 / gap 0.5 / too fast: 8
- 3of3 / gap 0.0 / no room: 6
- 3of3 / gap 0.0 / too fast: 4
- 3of3 / gap 0.5 / no room: 6
- 3of3 / gap 0.5 / too fast: 4
- leg / gap 0.0 / no room: 19
- leg / gap 0.0 / too fast: 13
- leg / gap 0.5 / no room: 18
- leg / gap 0.5 / too fast: 13
- line / gap 0.0 / no room: 17
- line / gap 0.0 / too fast: 12
- line / gap 0.5 / no room: 13
- line / gap 0.5 / too fast: 12
- node / gap 0.0 / no room: 14
- node / gap 0.0 / too fast: 12
- node / gap 0.5 / no room: 10
- node / gap 0.5 / too fast: 12
