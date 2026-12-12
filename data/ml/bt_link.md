# LINKUSDT backtest 2024-01-01 → now

Approved daily nodes: 21. 1h gold nodes picked by eye: 147.

| set | trades | win | avg R | total R | profit factor | max DD (R) | exits |
|---|---|---|---|---|---|---|---|
| A: daily node, first touch | 0 | – | – | – | – | – |
| B: 1h gold, trend=leg, same-zone gap=0R | 11 | 45% | -0.15 | -1.7 | 0.73 | 2.3 | stop 6, trail 4, target 1 |
| B: 1h gold, trend=line, same-zone gap=0R | 7 | 43% | -0.23 | -1.6 | 0.61 | 2.3 | stop 4, trail 3 |
| B: 1h gold, trend=node, same-zone gap=0R | 7 | 57% | +0.09 | +0.7 | 1.21 | 1.0 | stop 3, trail 3, target 1 |
| B: 1h gold, trend=2of3, same-zone gap=0R | 4 | 75% | +0.37 | +1.5 | 2.41 | 1.0 | trail 3, stop 1 |
| B: 1h gold, trend=3of3, same-zone gap=0R | 4 | 75% | +0.37 | +1.5 | 2.41 | 1.0 | trail 3, stop 1 |
| B: 1h gold, trend=leg, same-zone gap=0.5R | 17 | 47% | -0.09 | -1.5 | 0.84 | 3.4 | stop 9, trail 5, target 3 |
| B: 1h gold, trend=line, same-zone gap=0.5R | 10 | 40% | -0.26 | -2.6 | 0.58 | 2.6 | stop 6, trail 4 |
| B: 1h gold, trend=node, same-zone gap=0.5R | 12 | 42% | -0.23 | -2.8 | 0.61 | 3.8 | stop 7, trail 4, target 1 |
| B: 1h gold, trend=2of3, same-zone gap=0.5R | 6 | 50% | -0.10 | -0.6 | 0.81 | 1.4 | trail 3, stop 3 |
| B: 1h gold, trend=3of3, same-zone gap=0.5R | 6 | 50% | -0.10 | -0.6 | 0.81 | 1.4 | trail 3, stop 3 |

By year (B, same-zone gap 0 = exact spec):

| trend | year | trades | win | avg R | total R | profit factor | max DD | exits |
|---|---|---|---|---|---|---|---|---|
| leg | 2024 | 6 | 50% | -0.04 | -0.2 | 0.92 | 2.0 | stop 3, trail 2, target 1 |
| leg | 2026 | 5 | 40% | -0.28 | -1.4 | 0.55 | 2.3 | stop 3, trail 2 |
| line | 2024 | 5 | 40% | -0.30 | -1.5 | 0.52 | 2.3 | stop 3, trail 2 |
| line | 2026 | 2 | 50% | -0.06 | -0.1 | 0.89 | 1.0 | trail 1, stop 1 |
| node | 2024 | 5 | 60% | +0.15 | +0.8 | 1.37 | 1.0 | stop 2, trail 2, target 1 |
| node | 2026 | 2 | 50% | -0.06 | -0.1 | 0.89 | 1.0 | trail 1, stop 1 |
| 2of3 | 2024 | 3 | 67% | +0.18 | +0.6 | 1.53 | 1.0 | trail 2, stop 1 |
| 2of3 | 2026 | 1 | 100% | +0.91 | +0.9 | ∞ | 0.0 | trail 1 |
| 3of3 | 2024 | 3 | 67% | +0.18 | +0.6 | 1.53 | 1.0 | trail 2, stop 1 |
| 3of3 | 2026 | 1 | 100% | +0.91 | +0.9 | ∞ | 0.0 | trail 1 |

Setups not traded:

- 2of3 / gap 0.0 / no room: 8
- 2of3 / gap 0.0 / too fast: 4
- 2of3 / gap 0.5 / no room: 6
- 2of3 / gap 0.5 / too fast: 4
- 3of3 / gap 0.0 / no room: 8
- 3of3 / gap 0.0 / too fast: 3
- 3of3 / gap 0.5 / no room: 6
- 3of3 / gap 0.5 / too fast: 3
- leg / gap 0.0 / no room: 23
- leg / gap 0.0 / too fast: 8
- leg / gap 0.5 / no room: 17
- leg / gap 0.5 / too fast: 8
- line / gap 0.0 / no room: 18
- line / gap 0.0 / too fast: 4
- line / gap 0.5 / no room: 15
- line / gap 0.5 / too fast: 4
- node / gap 0.0 / no room: 19
- node / gap 0.0 / too fast: 8
- node / gap 0.5 / no room: 14
- node / gap 0.5 / too fast: 8
