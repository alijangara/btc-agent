# ADAUSDT backtest 2024-01-01 → now

Approved daily nodes: 21. 1h gold nodes picked by eye: 144.

| set | trades | win | avg R | total R | profit factor | max DD (R) | exits |
|---|---|---|---|---|---|---|---|
| A: daily node, first touch | 1 | 0% | -1.01 | -1.0 | 0.00 | 1.0 | stop 1 |
| B: 1h gold, trend=leg, same-zone gap=0R | 17 | 53% | +0.00 | +0.1 | 1.01 | 2.8 | stop 8, trail 7, target 2 |
| B: 1h gold, trend=line, same-zone gap=0R | 13 | 46% | -0.03 | -0.4 | 0.95 | 3.4 | stop 7, trail 4, target 2 |
| B: 1h gold, trend=node, same-zone gap=0R | 10 | 60% | +0.31 | +3.1 | 1.74 | 2.1 | stop 4, target 3, trail 3 |
| B: 1h gold, trend=2of3, same-zone gap=0R | 6 | 50% | +0.00 | +0.0 | 1.00 | 2.1 | stop 3, trail 2, target 1 |
| B: 1h gold, trend=3of3, same-zone gap=0R | 5 | 40% | -0.14 | -0.7 | 0.78 | 2.1 | stop 3, target 1, trail 1 |
| B: 1h gold, trend=leg, same-zone gap=0.5R | 25 | 44% | -0.18 | -4.4 | 0.69 | 7.2 | stop 14, trail 8, target 3 |
| B: 1h gold, trend=line, same-zone gap=0.5R | 20 | 35% | -0.29 | -5.9 | 0.56 | 7.9 | stop 13, trail 5, target 2 |
| B: 1h gold, trend=node, same-zone gap=0.5R | 15 | 40% | -0.14 | -2.1 | 0.78 | 6.2 | stop 9, target 3, trail 3 |
| B: 1h gold, trend=2of3, same-zone gap=0.5R | 8 | 38% | -0.26 | -2.0 | 0.60 | 3.4 | stop 5, trail 2, target 1 |
| B: 1h gold, trend=3of3, same-zone gap=0.5R | 7 | 29% | -0.39 | -2.8 | 0.47 | 4.1 | stop 5, target 1, trail 1 |

By year (B, same-zone gap 0 = exact spec):

| trend | year | trades | win | avg R | total R | profit factor | max DD | exits |
|---|---|---|---|---|---|---|---|---|
| leg | 2024 | 8 | 50% | -0.12 | -0.9 | 0.77 | 2.5 | stop 4, trail 3, target 1 |
| leg | 2025 | 3 | 33% | -0.35 | -1.1 | 0.49 | 2.1 | stop 2, trail 1 |
| leg | 2026 | 6 | 67% | +0.34 | +2.0 | 2.00 | 2.1 | trail 3, stop 2, target 1 |
| line | 2024 | 6 | 33% | -0.39 | -2.4 | 0.43 | 2.4 | stop 4, target 1, trail 1 |
| line | 2025 | 4 | 50% | -0.06 | -0.2 | 0.89 | 2.1 | trail 2, stop 2 |
| line | 2026 | 3 | 67% | +0.75 | +2.2 | 3.17 | 1.0 | target 1, stop 1, trail 1 |
| node | 2024 | 4 | 25% | -0.52 | -2.1 | 0.33 | 2.1 | stop 3, target 1 |
| node | 2025 | 1 | 100% | +0.82 | +0.8 | ∞ | 0.0 | trail 1 |
| node | 2026 | 5 | 80% | +0.86 | +4.3 | 5.18 | 1.0 | target 2, trail 2, stop 1 |
| 2of3 | 2024 | 3 | 33% | -0.35 | -1.0 | 0.50 | 2.1 | stop 2, target 1 |
| 2of3 | 2026 | 3 | 67% | +0.35 | +1.1 | 2.02 | 1.0 | trail 2, stop 1 |
| 3of3 | 2024 | 3 | 33% | -0.35 | -1.0 | 0.50 | 2.1 | stop 2, target 1 |
| 3of3 | 2026 | 2 | 50% | +0.17 | +0.3 | 1.34 | 1.0 | stop 1, trail 1 |

Setups not traded:

- 2of3 / gap 0.0 / no room: 7
- 2of3 / gap 0.0 / too fast: 6
- 2of3 / gap 0.5 / no room: 5
- 2of3 / gap 0.5 / too fast: 6
- 3of3 / gap 0.0 / no room: 7
- 3of3 / gap 0.0 / too fast: 6
- 3of3 / gap 0.5 / no room: 5
- 3of3 / gap 0.5 / too fast: 6
- all / gap nan / too fast: 1
- leg / gap 0.0 / no room: 19
- leg / gap 0.0 / too fast: 13
- leg / gap 0.5 / no room: 11
- leg / gap 0.5 / too fast: 13
- line / gap 0.0 / no room: 18
- line / gap 0.0 / too fast: 9
- line / gap 0.5 / no room: 11
- line / gap 0.5 / too fast: 9
- node / gap 0.0 / no room: 16
- node / gap 0.0 / too fast: 13
- node / gap 0.5 / no room: 11
- node / gap 0.5 / too fast: 13
