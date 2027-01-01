# Backtest of the user's "first return", fixed on 1 Jan 2027 before the run

- Signals: the 37,864 first returns R0 of ml/paper/pivot_conf.py (53 coins, Dec 2021 - Dec 2026). Entry near edge, stop far edge, whole trade out at 2R, after fees.
- Kept (FIRST): by ml/frozen/first_ret.py no return has happened since the last real breakout in the last 90 days. Constants are the ones the crypto agent already had: settled 12h and 2 ATR, near zone 0.5 ATR. Nothing was fitted to results.
- One change after the comparison with answers 1-20: the entry edge is the one drawn on the chart (band at the signal), not the band at the breakout (chart 15 was called a touch only because of that).
- Passes when: FIRST average above 0 with the lower 95% bound (weeks resampled) above 0, at least 300 trades, and both halves (before / after June 2024) positive.
- The data has been used before, so a pass would still need new trades. No other variant is run.
