# BTCUSDT backtest 2024-01-01 → now

Approved daily nodes: 9. 1h gold nodes picked by eye: 144.

| set | trades | win | avg R | total R | profit factor | max DD (R) | exits |
|---|---|---|---|---|---|---|---|
| A: daily node, first touch | 1 | 0% | -1.01 | -1.0 | 0.00 | 1.0 | stop 1 |
| B: 1h gold, trend=leg, same-zone gap=0R | 18 | 44% | -0.13 | -2.3 | 0.78 | 6.6 | stop 10, trail 6, target 2 |
| B: 1h gold, trend=line, same-zone gap=0R | 15 | 53% | +0.12 | +1.8 | 1.24 | 5.0 | stop 7, trail 6, target 2 |
| B: 1h gold, trend=node, same-zone gap=0R | 16 | 50% | +0.03 | +0.6 | 1.06 | 5.9 | stop 8, trail 4, target 4 |
| B: 1h gold, trend=2of3, same-zone gap=0R | 9 | 44% | -0.05 | -0.5 | 0.91 | 3.5 | stop 5, trail 3, target 1 |
| B: 1h gold, trend=3of3, same-zone gap=0R | 9 | 44% | -0.05 | -0.5 | 0.91 | 3.5 | stop 5, trail 3, target 1 |
| B: 1h gold, trend=leg, same-zone gap=0.5R | 25 | 44% | -0.14 | -3.5 | 0.77 | 8.2 | stop 14, trail 8, target 3 |
| B: 1h gold, trend=line, same-zone gap=0.5R | 19 | 47% | -0.02 | -0.3 | 0.97 | 7.1 | stop 10, trail 7, target 2 |
| B: 1h gold, trend=node, same-zone gap=0.5R | 20 | 50% | +0.02 | +0.5 | 1.04 | 7.0 | stop 10, trail 5, target 5 |
| B: 1h gold, trend=2of3, same-zone gap=0.5R | 12 | 42% | -0.13 | -1.6 | 0.79 | 4.6 | stop 7, trail 4, target 1 |
| B: 1h gold, trend=3of3, same-zone gap=0.5R | 12 | 42% | -0.13 | -1.6 | 0.79 | 4.6 | stop 7, trail 4, target 1 |

By year (B, same-zone gap 0 = exact spec):

| trend | year | trades | win | avg R | total R | profit factor | max DD | exits |
|---|---|---|---|---|---|---|---|---|
| leg | 2024 | 7 | 57% | +0.18 | +1.3 | 1.40 | 2.4 | trail 4, stop 3 |
| leg | 2025 | 7 | 14% | -0.76 | -5.3 | 0.19 | 6.6 | stop 6, trail 1 |
| leg | 2026 | 4 | 75% | +0.44 | +1.7 | 2.63 | 1.1 | target 2, trail 1, stop 1 |
| line | 2024 | 6 | 50% | +0.09 | +0.6 | 1.18 | 2.4 | trail 3, stop 3 |
| line | 2025 | 7 | 43% | -0.07 | -0.5 | 0.89 | 4.3 | stop 4, trail 2, target 1 |
| line | 2026 | 2 | 100% | +0.86 | +1.7 | ∞ | 0.0 | target 1, trail 1 |
| node | 2024 | 5 | 60% | +0.32 | +1.6 | 1.77 | 2.1 | trail 3, stop 2 |
| node | 2025 | 6 | 17% | -0.71 | -4.3 | 0.22 | 5.5 | stop 5, target 1 |
| node | 2026 | 5 | 80% | +0.64 | +3.2 | 4.01 | 1.1 | target 3, trail 1, stop 1 |
| 2of3 | 2024 | 5 | 60% | +0.32 | +1.6 | 1.77 | 2.1 | trail 3, stop 2 |
| 2of3 | 2025 | 3 | 0% | -1.05 | -3.2 | 0.00 | 3.2 | stop 3 |
| 2of3 | 2026 | 1 | 100% | +1.07 | +1.1 | ∞ | 0.0 | target 1 |
| 3of3 | 2024 | 5 | 60% | +0.32 | +1.6 | 1.77 | 2.1 | trail 3, stop 2 |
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
