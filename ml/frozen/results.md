# Results of the frozen tests (rules_2027-01-01.md)

## Stage 0 (1 Jan 2027)
- Rebuilt: 1,154 trades, 40.5% wins, +0.200R; code written anew gives the same 1,154 trades.
- Future knowledge: data cut at 561 random moments, 0 trades changed. Swing points are used from the close of day i+10; line and ATR from the day before the breakout.
- Stop and target in one 5m bar: 1 trade; 1m bars show the stop first (as counted).
- Error: the holiday list began in 2023, so 26 Dec 2022 was not excluded. Before 1,154 / +0.2001R, after 1,153 / +0.1986R.
- Data: coins chosen by December 2026 volume, delisted coins missing; MOVR, GLMR, HEI end on 22 Dec 2026; funding files missing for 99 trades (26 coins).
Waiting for the user's approval before test 1.
