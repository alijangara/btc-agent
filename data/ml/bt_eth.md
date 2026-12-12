# ETHUSDT backtest 2024-01-01 → now

Approved daily nodes: 14. 1h gold nodes picked by eye: 126.

| set | trades | win | avg R | total R | profit factor | max DD (R) | exits |
|---|---|---|---|---|---|---|---|
| A: daily node, first touch | 0 | – | – | – | – | – |
| B: 1h gold, trend=leg, same-zone gap=0R | 14 | 64% | +0.11 | +1.5 | 1.30 | 2.0 | trail 9, stop 5 |
| B: 1h gold, trend=line, same-zone gap=0R | 10 | 60% | +0.03 | +0.3 | 1.08 | 2.5 | trail 6, stop 4 |
| B: 1h gold, trend=node, same-zone gap=0R | 7 | 71% | +0.33 | +2.3 | 2.13 | 1.1 | trail 4, stop 2, target 1 |
| B: 1h gold, trend=2of3, same-zone gap=0R | 3 | 67% | +0.21 | +0.6 | 1.63 | 1.0 | trail 2, stop 1 |
| B: 1h gold, trend=3of3, same-zone gap=0R | 3 | 67% | +0.21 | +0.6 | 1.63 | 1.0 | trail 2, stop 1 |
| B: 1h gold, trend=leg, same-zone gap=0.5R | 17 | 65% | +0.13 | +2.1 | 1.35 | 2.0 | trail 10, stop 6, target 1 |
| B: 1h gold, trend=line, same-zone gap=0.5R | 13 | 69% | +0.21 | +2.7 | 1.65 | 2.1 | trail 8, stop 4, target 1 |
| B: 1h gold, trend=node, same-zone gap=0.5R | 9 | 78% | +0.45 | +4.1 | 2.98 | 1.1 | trail 5, stop 2, target 2 |
| B: 1h gold, trend=2of3, same-zone gap=0.5R | 3 | 67% | +0.21 | +0.6 | 1.63 | 1.0 | trail 2, stop 1 |
| B: 1h gold, trend=3of3, same-zone gap=0.5R | 3 | 67% | +0.21 | +0.6 | 1.63 | 1.0 | trail 2, stop 1 |

By year (B, same-zone gap 0 = exact spec):

| trend | year | trades | win | avg R | total R | profit factor | max DD | exits |
|---|---|---|---|---|---|---|---|---|
| leg | 2024 | 7 | 57% | +0.01 | +0.0 | 1.02 | 2.0 | trail 4, stop 3 |
| leg | 2025 | 1 | 100% | +0.75 | +0.8 | ∞ | 0.0 | trail 1 |
| leg | 2026 | 6 | 67% | +0.12 | +0.7 | 1.35 | 1.4 | trail 4, stop 2 |
| line | 2024 | 6 | 67% | +0.17 | +1.0 | 1.49 | 1.0 | trail 4, stop 2 |
| line | 2026 | 4 | 50% | -0.17 | -0.7 | 0.68 | 2.1 | trail 2, stop 2 |
| node | 2024 | 5 | 80% | +0.54 | +2.7 | 3.64 | 1.0 | trail 3, stop 1, target 1 |
| node | 2026 | 2 | 50% | -0.17 | -0.3 | 0.68 | 1.1 | trail 1, stop 1 |
| 2of3 | 2024 | 3 | 67% | +0.21 | +0.6 | 1.63 | 1.0 | trail 2, stop 1 |
| 3of3 | 2024 | 3 | 67% | +0.21 | +0.6 | 1.63 | 1.0 | trail 2, stop 1 |

Setups not traded:

- 2of3 / gap 0.0 / no room: 5
- 2of3 / gap 0.0 / too fast: 7
- 2of3 / gap 0.5 / no room: 5
- 2of3 / gap 0.5 / too fast: 7
- 3of3 / gap 0.0 / no room: 5
- 3of3 / gap 0.0 / too fast: 7
- 3of3 / gap 0.5 / no room: 5
- 3of3 / gap 0.5 / too fast: 7
- all / gap nan / no room: 2
- all / gap nan / too fast: 1
- leg / gap 0.0 / no room: 24
- leg / gap 0.0 / too fast: 18
- leg / gap 0.5 / no room: 21
- leg / gap 0.5 / too fast: 18
- line / gap 0.0 / no room: 16
- line / gap 0.0 / too fast: 15
- line / gap 0.5 / no room: 13
- line / gap 0.5 / too fast: 15
- node / gap 0.0 / no room: 18
- node / gap 0.0 / too fast: 21
- node / gap 0.5 / no room: 16
- node / gap 0.5 / too fast: 21
