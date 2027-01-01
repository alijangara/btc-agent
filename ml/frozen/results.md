# Results of the frozen tests (rules_2027-01-01.md)

## Stage 0 (1 Jan 2027)
- Rebuilt: 1,154 trades, 40.5% wins, +0.200R; code written anew gives the same 1,154 trades.
- Future knowledge: data cut at 561 random moments, 0 trades changed. Swing points are used from the close of day i+10; line and ATR from the day before the breakout.
- Stop and target in one 5m bar: 1 trade; 1m bars show the stop first (as counted).
- Error: the holiday list began in 2023, so 26 Dec 2022 was not excluded. Before 1,154 / +0.2001R, after 1,153 / +0.1986R.
- Data: coins chosen by December 2026 volume, delisted coins missing; MOVR, GLMR, HEI end on 22 Dec 2026; funding files missing for 99 trades (26 coins).
Approved by the user on 1 Jan 2027, 15:06 London.

## Test 1 (1 Jan 2027, run 53156305819): the line FAILED
| | trades | wins | average | 95% by months | worst fall |
|---|---|---|---|---|---|
| A green line | 1,045 | 40.2% | +0.194R | +0.05 to +0.33 | 48R |
| B 28-day high/low | 2,467 | 38.5% | +0.139R | -0.01 to +0.29 | 94R |

Difference A - B +0.056R (95% -0.07 to +0.18), needed +0.10R. Group 53 +0.117R, group 134 -0.043R (needed > 0 in both).
Left out for missing funding: A 108 (+0.236R), B 306 (+0.176R), 45 coins. Still open at the end and therefore left out as well: part of these.
By the rules version B goes to test 2. Waiting for the user.

## Test 2, first step (1 Jan 2027): STOPPED before any run, no profit was looked at
Data before Dec 2021: 69 of the 187 coins have at least 60 days (52 one year, 28 two years); 53 of the 69 have futures funding, the archive begins in January 2020.
Already used: yes. Jan - Nov 2021: the v3 test of the line method (green and red lines, up to 160 coins of that time, breakouts from 1 Jan 2021;
its report also covers Dec 2021 - Sep 2023). 2018 - 2020: zone, 4h-breakout and model studies, mostly on a few coins; the line method was not tested there.
Correction: Dec 2021 - Nov 2023 had been called "never seen" on 1 Jan 2027. That holds for the exact green-line and FTC rules, not for the data.
The exact 28-day rule itself was never run on those years. By the rule "if used, stop" test 2 is not run.
