# Daily nodes with the Ichimoku 108 conversion line

Line = (108-day high + 108-day low)/2. Up event = new 108-day high; down event = new 108-day low.
Pause = >= 5 days between two same-direction events with no opposite event (the line is flat).
Node = latest base in the pause: >= 3 candles, height <= 3.0 ATR, price left it by >= 1.5 ATR within 3 days and did not come back before the next event.

Check without labels: first return to the node's near edge after the leg resumed; entry at near edge, stop at far edge, target 1:1 (simulated on 1h bars, same hour = loss). Placebo = same boxes moved to a random price level (±25%), 20 repeats.

| coin | share of days line is flat | method | nodes | returned | win 1:1 | avg R |
|---|---|---|---|---|---|---|
| BTC | 78% | ichimoku-108 pause | 45 | 36 | 33% | -0.33 |
| BTC | 78% | zigzag (previous) | 39 | 32 | 38% | -0.25 |
| BTC |  | placebo (random level, same side) | 45 | 36 | 31% | -0.39 |
| ETH | 77% | ichimoku-108 pause | 42 | 39 | 59% | +0.18 |
| ETH | 77% | zigzag (previous) | 36 | 31 | 35% | -0.29 |
| ETH |  | placebo (random level, same side) | 42 | 39 | 59% | +0.18 |
| SOL | 77% | ichimoku-108 pause | 32 | 26 | 62% | +0.23 |
| SOL | 77% | zigzag (previous) | 27 | 21 | 52% | +0.05 |
| SOL |  | placebo (random level, same side) | 32 | 25 | 63% | +0.26 |
| XRP | 86% | ichimoku-108 pause | 26 | 23 | 35% | -0.30 |
| XRP | 86% | zigzag (previous) | 34 | 31 | 61% | +0.23 |
| XRP |  | placebo (random level, same side) | 26 | 22 | 35% | -0.29 |
