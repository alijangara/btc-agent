# BNBUSDT backtest 2024-01-01 → now

Approved daily nodes: 22. 1h gold nodes picked by eye: 119.

| set | trades | win | avg R | total R | profit factor | max DD (R) | exits |
|---|---|---|---|---|---|---|---|
| A: daily node, first touch | 0 | – | – | – | – | – |
| B: 1h gold, trend=leg, same-zone gap=0R | 5 | 60% | +0.13 | +0.7 | 1.32 | 2.1 | trail 2, stop 2, target 1 |
| B: 1h gold, trend=line, same-zone gap=0R | 6 | 67% | +0.36 | +2.2 | 2.04 | 1.1 | trail 3, stop 2, target 1 |
| B: 1h gold, trend=node, same-zone gap=0R | 7 | 71% | +0.60 | +4.2 | 3.00 | 1.1 | target 3, trail 2, stop 2 |
| B: 1h gold, trend=2of3, same-zone gap=0R | 3 | 33% | -0.48 | -1.4 | 0.32 | 2.1 | stop 2, trail 1 |
| B: 1h gold, trend=3of3, same-zone gap=0R | 3 | 33% | -0.48 | -1.4 | 0.32 | 2.1 | stop 2, trail 1 |
| B: 1h gold, trend=leg, same-zone gap=0.5R | 11 | 64% | +0.18 | +2.0 | 1.48 | 2.3 | trail 5, stop 4, target 2 |
| B: 1h gold, trend=line, same-zone gap=0.5R | 12 | 67% | +0.38 | +4.5 | 2.08 | 1.6 | trail 6, stop 4, target 2 |
| B: 1h gold, trend=node, same-zone gap=0.5R | 11 | 73% | +0.57 | +6.3 | 2.99 | 1.2 | target 4, trail 4, stop 3 |
| B: 1h gold, trend=2of3, same-zone gap=0.5R | 5 | 40% | -0.28 | -1.4 | 0.55 | 3.2 | stop 3, target 1, trail 1 |
| B: 1h gold, trend=3of3, same-zone gap=0.5R | 5 | 40% | -0.28 | -1.4 | 0.55 | 3.2 | stop 3, target 1, trail 1 |

By year (B, same-zone gap 0 = exact spec):

| trend | year | trades | win | avg R | total R | profit factor | max DD | exits |
|---|---|---|---|---|---|---|---|---|
| leg | 2024 | 2 | 100% | +1.05 | +2.1 | ∞ | 0.0 | trail 1, target 1 |
| leg | 2025 | 3 | 33% | -0.48 | -1.4 | 0.32 | 2.1 | stop 2, trail 1 |
| line | 2024 | 1 | 100% | +0.77 | +0.8 | ∞ | 0.0 | trail 1 |
| line | 2025 | 5 | 60% | +0.28 | +1.4 | 1.67 | 1.1 | trail 2, stop 2, target 1 |
| node | 2024 | 2 | 100% | +1.40 | +2.8 | ∞ | 0.0 | target 2 |
| node | 2025 | 5 | 60% | +0.28 | +1.4 | 1.67 | 1.1 | trail 2, stop 2, target 1 |
| 2of3 | 2025 | 3 | 33% | -0.48 | -1.4 | 0.32 | 2.1 | stop 2, trail 1 |
| 3of3 | 2025 | 3 | 33% | -0.48 | -1.4 | 0.32 | 2.1 | stop 2, trail 1 |

Setups not traded:

- 2of3 / gap 0.0 / no room: 9
- 2of3 / gap 0.0 / too fast: 2
- 2of3 / gap 0.5 / no room: 7
- 2of3 / gap 0.5 / too fast: 2
- 3of3 / gap 0.0 / no room: 9
- 3of3 / gap 0.0 / too fast: 2
- 3of3 / gap 0.5 / no room: 7
- 3of3 / gap 0.5 / too fast: 2
- all / gap nan / no room: 2
- leg / gap 0.0 / no room: 20
- leg / gap 0.0 / too fast: 4
- leg / gap 0.5 / no room: 14
- leg / gap 0.5 / too fast: 4
- line / gap 0.0 / no room: 19
- line / gap 0.0 / too fast: 3
- line / gap 0.5 / no room: 13
- line / gap 0.5 / too fast: 3
- node / gap 0.0 / no room: 16
- node / gap 0.0 / too fast: 4
- node / gap 0.5 / no room: 12
- node / gap 0.5 / too fast: 4
