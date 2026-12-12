# ADAUSDT backtest 2024-01-01 → now

Approved daily nodes: 21. 1h gold nodes picked by eye: 144.

| set | trades | win | avg R | total R | profit factor | max DD (R) | exits |
|---|---|---|---|---|---|---|---|
| A: daily node, first touch | 1 | 0% | -1.01 | -1.0 | 0.00 | 1.0 | stop 1 |
| B: 1h gold, trend=leg, same-zone gap=0R | 12 | 58% | +0.09 | +1.0 | 1.20 | 2.5 | stop 5, trail 5, target 2 |
| B: 1h gold, trend=line, same-zone gap=0R | 8 | 50% | +0.08 | +0.6 | 1.15 | 2.1 | stop 4, target 2, trail 2 |
| B: 1h gold, trend=node, same-zone gap=0R | 8 | 62% | +0.34 | +2.7 | 1.88 | 2.1 | stop 3, target 3, trail 2 |
| B: 1h gold, trend=2of3, same-zone gap=0R | 4 | 50% | -0.08 | -0.3 | 0.84 | 2.1 | stop 2, target 1, trail 1 |
| B: 1h gold, trend=3of3, same-zone gap=0R | 3 | 33% | -0.35 | -1.0 | 0.50 | 2.1 | stop 2, target 1 |
| B: 1h gold, trend=leg, same-zone gap=0.5R | 17 | 47% | -0.12 | -2.1 | 0.78 | 4.7 | stop 9, trail 5, target 3 |
| B: 1h gold, trend=line, same-zone gap=0.5R | 11 | 36% | -0.22 | -2.4 | 0.66 | 4.1 | stop 7, target 2, trail 2 |
| B: 1h gold, trend=node, same-zone gap=0.5R | 11 | 45% | -0.03 | -0.3 | 0.95 | 4.1 | stop 6, target 3, trail 2 |
| B: 1h gold, trend=2of3, same-zone gap=0.5R | 5 | 40% | -0.27 | -1.3 | 0.56 | 2.1 | stop 3, target 1, trail 1 |
| B: 1h gold, trend=3of3, same-zone gap=0.5R | 4 | 25% | -0.51 | -2.1 | 0.33 | 2.1 | stop 3, target 1 |

By year (B, same-zone gap 0 = exact spec):

| trend | year | trades | win | avg R | total R | profit factor | max DD | exits |
|---|---|---|---|---|---|---|---|---|
| leg | 2024 | 6 | 50% | -0.11 | -0.6 | 0.79 | 2.5 | stop 3, trail 2, target 1 |
| leg | 2025 | 2 | 50% | -0.01 | -0.0 | 0.98 | 1.0 | trail 1, stop 1 |
| leg | 2026 | 4 | 75% | +0.43 | +1.7 | 2.67 | 1.0 | trail 2, stop 1, target 1 |
| line | 2024 | 4 | 25% | -0.52 | -2.1 | 0.33 | 2.1 | stop 3, target 1 |
| line | 2025 | 3 | 67% | +0.27 | +0.8 | 1.77 | 1.0 | trail 2, stop 1 |
| line | 2026 | 1 | 100% | +1.89 | +1.9 | ∞ | 0.0 | target 1 |
| node | 2024 | 4 | 25% | -0.52 | -2.1 | 0.33 | 2.1 | stop 3, target 1 |
| node | 2025 | 1 | 100% | +0.82 | +0.8 | ∞ | 0.0 | trail 1 |
| node | 2026 | 3 | 100% | +1.32 | +4.0 | ∞ | 0.0 | target 2, trail 1 |
| 2of3 | 2024 | 3 | 33% | -0.35 | -1.0 | 0.50 | 2.1 | stop 2, target 1 |
| 2of3 | 2026 | 1 | 100% | +0.71 | +0.7 | ∞ | 0.0 | trail 1 |
| 3of3 | 2024 | 3 | 33% | -0.35 | -1.0 | 0.50 | 2.1 | stop 2, target 1 |

Setups not traded:

- 2of3 / gap 0.0 / no room: 4
- 2of3 / gap 0.0 / too fast: 3
- 2of3 / gap 0.5 / no room: 3
- 2of3 / gap 0.5 / too fast: 3
- 3of3 / gap 0.0 / no room: 4
- 3of3 / gap 0.0 / too fast: 3
- 3of3 / gap 0.5 / no room: 3
- 3of3 / gap 0.5 / too fast: 3
- all / gap nan / too fast: 1
- leg / gap 0.0 / no room: 12
- leg / gap 0.0 / too fast: 6
- leg / gap 0.5 / no room: 7
- leg / gap 0.5 / too fast: 6
- line / gap 0.0 / no room: 10
- line / gap 0.0 / too fast: 5
- line / gap 0.5 / no room: 7
- line / gap 0.5 / too fast: 5
- node / gap 0.0 / no room: 10
- node / gap 0.0 / too fast: 7
- node / gap 0.5 / no room: 7
- node / gap 0.5 / too fast: 7
