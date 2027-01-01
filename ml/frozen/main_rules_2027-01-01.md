# One backtest of the user's rules, fixed on 1 Jan 2027 before the run

Rule (USER), applied to the R0 signals of ml/paper/pivot_conf.py, 53 coins, Dec 2021 - Dec 2026:
1. real first return: first_ret.py with the agent's old constants (settled 12h and 2 ATR, away 1 ATR, near zone 0.5 ATR);
2. main line: a green line or a blue dashed line (1/3, 2/3) lies within 1.2 half bands of the red line (chosen from his answers, not from results);
3. room: no green line between entry and the 2R target. This also covers most of "the green line was lost again"; the rest of that reason is not coded.
Agreement with his 60 answers: 46 (11 of his 19 yes, 35 of his 41 no). The judgement "too noisy" is not coded.
Entry near edge, stop far edge, whole trade out at 2R, after fees. The 60 charts of the eye tests are left out.

Passes when all hold: at least 300 trades; average above 0 with the lower 95% bound (weeks resampled) above 0; positive before and after 1 June 2024; better than the other first returns.
No other variant is run. The data has been used before, so a pass still needs new trades. If it fails, my advice is to leave the 1h red lines.
