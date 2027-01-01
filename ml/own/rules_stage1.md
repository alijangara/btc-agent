# The user's own model, stage 1: can a raw eye learn to read the chart? Fixed on 1 Jan 2027 before any training

- Small network with random starting weights, no ready-made model, no profit or loss anywhere in this stage.
- Four separate windows, one eye each, in the user's order: daily (360 candles), 4h (360), 1h (240), 5m (288). Only closed candles. Green, blue dashed, red line and band are drawn at the same prices in all windows.
- Moments: random hours, 53 coins, the nearest active red line within 12%. Learns on 43 coins before 15 June 2025; exam on 10 other coins (seed 7) from 1 July 2025 on.
- Reading tasks, answers computed from the chart:
  - trend: direction of the last confirmed break of a green line by the user's rule (daily close beyond it and a daily close beyond the next blue line; alive until the opposite one);
  - return10 / return60: no real breakout / first return still to come / already used (first_ret.py), seen over 10 / 60 days;
  - noise: how often 1h closes crossed the red line in 10 days; speed: size of the 3-day move against the usual 4h candle; approach: last 2 hours on 5m;
  - match: do the daily + 4h and the 1h + 5m windows belong to the same moment?
- Pass marks: trend >= 85%, return10 >= 80% (average over the three classes), noise and speed R2 >= 0.70, match >= 85%. return60 and approach are only reported.
- Training length is set by time, not by the exam score. If a mark is missed, stage 2 does not start with this eye.
