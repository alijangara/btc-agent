# BNBUSDT backtest 2024-01-01 → now

Approved daily nodes: 22. 1h gold nodes picked by eye: 119.

| set | trades | win | avg R | total R | profit factor | max DD (R) | exits |
|---|---|---|---|---|---|---|---|
| A: daily node, first touch | 0 | – | – | – | – | – |
| B: 1h gold, trend=leg, same-zone gap=0R | 8 | 62% | +0.12 | +1.0 | 1.32 | 2.1 | trail 4, stop 3, target 1 |
| B: 1h gold, trend=line, same-zone gap=0R | 7 | 71% | +0.41 | +2.8 | 2.36 | 1.1 | trail 4, stop 2, target 1 |
| B: 1h gold, trend=node, same-zone gap=0R | 8 | 75% | +0.61 | +4.9 | 3.32 | 1.1 | target 3, trail 3, stop 2 |
| B: 1h gold, trend=2of3, same-zone gap=0R | 4 | 50% | -0.19 | -0.8 | 0.64 | 2.1 | trail 2, stop 2 |
| B: 1h gold, trend=3of3, same-zone gap=0R | 4 | 50% | -0.19 | -0.8 | 0.64 | 2.1 | trail 2, stop 2 |
| B: 1h gold, trend=leg, same-zone gap=0.5R | 15 | 60% | +0.09 | +1.3 | 1.21 | 3.4 | trail 7, stop 6, target 2 |
| B: 1h gold, trend=line, same-zone gap=0.5R | 13 | 69% | +0.40 | +5.2 | 2.24 | 1.6 | trail 7, stop 4, target 2 |
| B: 1h gold, trend=node, same-zone gap=0.5R | 13 | 69% | +0.46 | +5.9 | 2.42 | 2.1 | trail 5, target 4, stop 4 |
| B: 1h gold, trend=2of3, same-zone gap=0.5R | 7 | 43% | -0.25 | -1.8 | 0.58 | 4.2 | stop 4, trail 2, target 1 |
| B: 1h gold, trend=3of3, same-zone gap=0.5R | 6 | 50% | -0.12 | -0.7 | 0.76 | 3.2 | stop 3, trail 2, target 1 |

By year (B, same-zone gap 0 = exact spec):

| trend | year | trades | win | avg R | total R | profit factor | max DD | exits |
|---|---|---|---|---|---|---|---|---|
| leg | 2024 | 5 | 80% | +0.48 | +2.4 | 3.36 | 1.0 | trail 3, stop 1, target 1 |
| leg | 2025 | 3 | 33% | -0.48 | -1.4 | 0.32 | 2.1 | stop 2, trail 1 |
| line | 2024 | 2 | 100% | +0.72 | +1.4 | ∞ | 0.0 | trail 2 |
| line | 2025 | 5 | 60% | +0.28 | +1.4 | 1.67 | 1.1 | trail 2, stop 2, target 1 |
| node | 2024 | 3 | 100% | +1.15 | +3.5 | ∞ | 0.0 | target 2, trail 1 |
| node | 2025 | 5 | 60% | +0.28 | +1.4 | 1.67 | 1.1 | trail 2, stop 2, target 1 |
| 2of3 | 2024 | 1 | 100% | +0.67 | +0.7 | ∞ | 0.0 | trail 1 |
| 2of3 | 2025 | 3 | 33% | -0.48 | -1.4 | 0.32 | 2.1 | stop 2, trail 1 |
| 3of3 | 2024 | 1 | 100% | +0.67 | +0.7 | ∞ | 0.0 | trail 1 |
| 3of3 | 2025 | 3 | 33% | -0.48 | -1.4 | 0.32 | 2.1 | stop 2, trail 1 |

Setups not traded:

- 2of3 / gap 0.0 / no room: 12
- 2of3 / gap 0.0 / too fast: 4
- 2of3 / gap 0.5 / no room: 9
- 2of3 / gap 0.5 / too fast: 4
- 3of3 / gap 0.0 / no room: 11
- 3of3 / gap 0.0 / too fast: 4
- 3of3 / gap 0.5 / no room: 9
- 3of3 / gap 0.5 / too fast: 4
- all / gap nan / no room: 2
- leg / gap 0.0 / no room: 26
- leg / gap 0.0 / too fast: 7
- leg / gap 0.5 / no room: 19
- leg / gap 0.5 / too fast: 7
- line / gap 0.0 / no room: 22
- line / gap 0.0 / too fast: 6
- line / gap 0.5 / no room: 16
- line / gap 0.5 / too fast: 6
- node / gap 0.0 / no room: 19
- node / gap 0.0 / too fast: 9
- node / gap 0.5 / no room: 14
- node / gap 0.5 / too fast: 9
