# LINKUSDT backtest 2024-01-01 → now

Approved daily nodes: 21. 1h gold nodes picked by eye: 147.

| set | trades | win | avg R | total R | profit factor | max DD (R) | exits |
|---|---|---|---|---|---|---|---|
| A: daily node, first touch | 0 | – | – | – | – | – |
| B: 1h gold, trend=leg, same-zone gap=0R | 16 | 62% | +0.23 | +3.6 | 1.58 | 2.3 | trail 7, stop 6, target 3 |
| B: 1h gold, trend=line, same-zone gap=0R | 12 | 58% | +0.10 | +1.2 | 1.24 | 1.7 | trail 6, stop 5, target 1 |
| B: 1h gold, trend=node, same-zone gap=0R | 12 | 58% | +0.15 | +1.8 | 1.34 | 2.2 | stop 5, trail 5, target 2 |
| B: 1h gold, trend=2of3, same-zone gap=0R | 7 | 86% | +0.66 | +4.6 | 5.47 | 1.0 | trail 5, stop 1, target 1 |
| B: 1h gold, trend=3of3, same-zone gap=0R | 7 | 86% | +0.66 | +4.6 | 5.47 | 1.0 | trail 5, stop 1, target 1 |
| B: 1h gold, trend=leg, same-zone gap=0.5R | 22 | 59% | +0.17 | +3.8 | 1.41 | 3.4 | stop 9, trail 8, target 5 |
| B: 1h gold, trend=line, same-zone gap=0.5R | 15 | 53% | +0.02 | +0.2 | 1.03 | 2.1 | stop 7, trail 7, target 1 |
| B: 1h gold, trend=node, same-zone gap=0.5R | 17 | 47% | -0.10 | -1.7 | 0.82 | 3.1 | stop 9, trail 6, target 2 |
| B: 1h gold, trend=2of3, same-zone gap=0.5R | 9 | 67% | +0.29 | +2.6 | 1.83 | 1.0 | trail 5, stop 3, target 1 |
| B: 1h gold, trend=3of3, same-zone gap=0.5R | 9 | 67% | +0.29 | +2.6 | 1.83 | 1.0 | trail 5, stop 3, target 1 |

By year (B, same-zone gap 0 = exact spec):

| trend | year | trades | win | avg R | total R | profit factor | max DD | exits |
|---|---|---|---|---|---|---|---|---|
| leg | 2024 | 10 | 70% | +0.40 | +4.0 | 2.31 | 1.4 | trail 4, stop 3, target 3 |
| leg | 2025 | 1 | 100% | +1.02 | +1.0 | ∞ | 0.0 | trail 1 |
| leg | 2026 | 5 | 40% | -0.28 | -1.4 | 0.55 | 2.3 | stop 3, trail 2 |
| line | 2024 | 9 | 56% | +0.03 | +0.3 | 1.07 | 1.7 | stop 4, trail 4, target 1 |
| line | 2025 | 1 | 100% | +1.02 | +1.0 | ∞ | 0.0 | trail 1 |
| line | 2026 | 2 | 50% | -0.06 | -0.1 | 0.89 | 1.0 | trail 1, stop 1 |
| node | 2024 | 9 | 56% | +0.09 | +0.9 | 1.21 | 2.2 | stop 4, trail 3, target 2 |
| node | 2025 | 1 | 100% | +1.02 | +1.0 | ∞ | 0.0 | trail 1 |
| node | 2026 | 2 | 50% | -0.06 | -0.1 | 0.89 | 1.0 | trail 1, stop 1 |
| 2of3 | 2024 | 5 | 80% | +0.54 | +2.7 | 3.61 | 1.0 | trail 3, stop 1, target 1 |
| 2of3 | 2025 | 1 | 100% | +1.02 | +1.0 | ∞ | 0.0 | trail 1 |
| 2of3 | 2026 | 1 | 100% | +0.91 | +0.9 | ∞ | 0.0 | trail 1 |
| 3of3 | 2024 | 5 | 80% | +0.54 | +2.7 | 3.61 | 1.0 | trail 3, stop 1, target 1 |
| 3of3 | 2025 | 1 | 100% | +1.02 | +1.0 | ∞ | 0.0 | trail 1 |
| 3of3 | 2026 | 1 | 100% | +0.91 | +0.9 | ∞ | 0.0 | trail 1 |

Setups not traded:

- 2of3 / gap 0.0 / no room: 10
- 2of3 / gap 0.0 / too fast: 5
- 2of3 / gap 0.5 / no room: 8
- 2of3 / gap 0.5 / too fast: 5
- 3of3 / gap 0.0 / no room: 9
- 3of3 / gap 0.0 / too fast: 4
- 3of3 / gap 0.5 / no room: 7
- 3of3 / gap 0.5 / too fast: 4
- leg / gap 0.0 / no room: 30
- leg / gap 0.0 / too fast: 10
- leg / gap 0.5 / no room: 24
- leg / gap 0.5 / too fast: 10
- line / gap 0.0 / no room: 23
- line / gap 0.0 / too fast: 8
- line / gap 0.5 / no room: 20
- line / gap 0.5 / too fast: 8
- node / gap 0.0 / no room: 26
- node / gap 0.0 / too fast: 11
- node / gap 0.5 / no room: 21
- node / gap 0.5 / too fast: 11
