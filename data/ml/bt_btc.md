# BTCUSDT backtest 2024-01-01 → now

Approved daily nodes: 9. 1h gold nodes picked by eye: 144.

| set | trades | win | avg R | total R | profit factor | max DD (R) | exits |
|---|---|---|---|---|---|---|---|
| A: daily node, first touch | 1 | 0% | -1.01 | -1.0 | 0.00 | 1.0 | stop 1 |
| B: 1h gold, trend=leg, same-zone gap=0R | 18 | 44% | -0.15 | -2.8 | 0.74 | 6.6 | stop 10, trail 6, target 2 |
| B: 1h gold, trend=line, same-zone gap=0R | 15 | 53% | +0.09 | +1.3 | 1.18 | 5.0 | stop 7, trail 6, target 2 |
| B: 1h gold, trend=node, same-zone gap=0R | 16 | 50% | +0.01 | +0.1 | 1.01 | 5.9 | stop 8, trail 4, target 4 |
| B: 1h gold, trend=2of3, same-zone gap=0R | 9 | 44% | -0.10 | -0.9 | 0.83 | 3.5 | stop 5, trail 3, target 1 |
| B: 1h gold, trend=3of3, same-zone gap=0R | 9 | 44% | -0.10 | -0.9 | 0.83 | 3.5 | stop 5, trail 3, target 1 |
| B: 1h gold, trend=leg, same-zone gap=0.5R | 25 | 44% | -0.16 | -3.9 | 0.74 | 8.2 | stop 14, trail 8, target 3 |
| B: 1h gold, trend=line, same-zone gap=0.5R | 19 | 47% | -0.04 | -0.8 | 0.92 | 7.1 | stop 10, trail 7, target 2 |
| B: 1h gold, trend=node, same-zone gap=0.5R | 20 | 50% | +0.00 | +0.0 | 1.00 | 7.0 | stop 10, trail 5, target 5 |
| B: 1h gold, trend=2of3, same-zone gap=0.5R | 12 | 42% | -0.17 | -2.0 | 0.73 | 4.6 | stop 7, trail 4, target 1 |
| B: 1h gold, trend=3of3, same-zone gap=0.5R | 12 | 42% | -0.17 | -2.0 | 0.73 | 4.6 | stop 7, trail 4, target 1 |

By year (B, same-zone gap 0 = exact spec):

| trend | year | trades | win | avg R | total R | profit factor | max DD | exits |
|---|---|---|---|---|---|---|---|---|
| leg | 2024 | 7 | 57% | +0.12 | +0.8 | 1.26 | 2.4 | trail 4, stop 3 |
| leg | 2025 | 7 | 14% | -0.76 | -5.3 | 0.19 | 6.6 | stop 6, trail 1 |
| leg | 2026 | 4 | 75% | +0.44 | +1.7 | 2.63 | 1.1 | target 2, trail 1, stop 1 |
| line | 2024 | 6 | 50% | +0.02 | +0.1 | 1.04 | 2.4 | trail 3, stop 3 |
| line | 2025 | 7 | 43% | -0.08 | -0.5 | 0.87 | 4.3 | stop 4, trail 2, target 1 |
| line | 2026 | 2 | 100% | +0.86 | +1.7 | ∞ | 0.0 | target 1, trail 1 |
| node | 2024 | 5 | 60% | +0.23 | +1.2 | 1.56 | 2.1 | trail 3, stop 2 |
| node | 2025 | 6 | 17% | -0.71 | -4.3 | 0.22 | 5.5 | stop 5, target 1 |
| node | 2026 | 5 | 80% | +0.64 | +3.2 | 4.01 | 1.1 | target 3, trail 1, stop 1 |
| 2of3 | 2024 | 5 | 60% | +0.23 | +1.2 | 1.56 | 2.1 | trail 3, stop 2 |
| 2of3 | 2025 | 3 | 0% | -1.05 | -3.2 | 0.00 | 3.2 | stop 3 |
| 2of3 | 2026 | 1 | 100% | +1.07 | +1.1 | ∞ | 0.0 | target 1 |
| 3of3 | 2024 | 5 | 60% | +0.23 | +1.2 | 1.56 | 2.1 | trail 3, stop 2 |
| 3of3 | 2025 | 3 | 0% | -1.05 | -3.2 | 0.00 | 3.2 | stop 3 |
| 3of3 | 2026 | 1 | 100% | +1.07 | +1.1 | ∞ | 0.0 | target 1 |

Setups not traded:

- 2of3 / gap 0.0 / no room: 8
- 2of3 / gap 0.0 / too fast: 5
- 2of3 / gap 0.5 / no room: 5
- 2of3 / gap 0.5 / too fast: 5
- 3of3 / gap 0.0 / no room: 8
- 3of3 / gap 0.0 / too fast: 5
- 3of3 / gap 0.5 / no room: 5
- 3of3 / gap 0.5 / too fast: 5
- all / gap nan / no room: 1
- leg / gap 0.0 / no room: 18
- leg / gap 0.0 / too fast: 16
- leg / gap 0.5 / no room: 11
- leg / gap 0.5 / too fast: 16
- line / gap 0.0 / no room: 18
- line / gap 0.0 / too fast: 17
- line / gap 0.5 / no room: 14
- line / gap 0.5 / too fast: 17
- node / gap 0.0 / no room: 17
- node / gap 0.0 / too fast: 9
- node / gap 0.5 / no room: 13
- node / gap 0.5 / too fast: 9
