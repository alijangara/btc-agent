# Search on one year of trades: rule frozen before the test (31 Dec 2026)

Search period: entries 1 Dec 2025 - 31 Jul 2026 (1,766 trades, -0.070R each). Test, once: 1 Aug - 30 Nov 2026 14:00 UTC.
Ridge, gradient boosting and random forest on 39 entry facts, checked month by month inside the search period: no skill.
Frozen rule (all three; current band, current exit):
1. price on the right side of the 1h cloud at the entry (above for a buy, below for a sell);
2. breakout candle body at most 2.1 x ATR(1h);
3. entry in the 40% of the 90-day range that lies in the direction of the trade (upper for a buy, lower for a sell).
Search period: 621 trades, +0.082R, 4 of 8 months positive (so weak already).
Pass: average after fees > 0, better than the trades left out, at least 3 of 4 months positive. Secondary, for information: rule 1 alone, 2R exit.

Result of the test (Aug - Nov 2026): 374 trades +0.036R (left out: -0.113R), 3 of 4 months positive: passed, weakly. Dec 2026: 105 trades -0.183R.

## Second test, fixed before it was run: 1 Dec 2023 - 30 Nov 2025, same 53 coins, same rule, nothing changed
Pass: average after fees > 0 in BOTH years, better than the trades left out, at least 13 of 24 months positive.

Result of the second test: FAILED. 3,423 trades -0.112R (left out: -0.051R); year 1 -0.045R, year 2 -0.169R; 7 of 24 months positive.
All 8,754 trades of the current method in these two years: -0.075R each (95% range by weeks -0.128 to -0.022).

## New entries with target 2R, whole trade closed there (ml/paper/ideas_test.py), search period Dec 2023 - Nov 2025, net per trade
A1 breakout -0.006 (21,903) | A2 breakout after one step -0.011 (12,063) | B1 bounce -0.089 (17,548) | B2 bounce confirmed -0.061 (13,526)
first return after a breakout: B1f -0.016, B2f -0.030 | C1 green line breakout -0.057 (501) | C2 first return to a broken green line +0.194 (356)
Chosen, frozen: C2. One test on 1 Dec 2025 - 30 Dec 2026. Pass: average after fees > 0 and most months > 0. Best of 8, so luck is likely part of it.

Test of C2 (Dec 2025 - Dec 2026): PASSED. 102 trades +0.488R net (95% by weeks +0.13 to +0.82), 9 of 13 months positive.
Checks: random prices -0.039 +- 0.038 (no bias in the code); same rule on lines moved by 4-10%: 2,603 trades +0.007R, real lines
458 trades +0.260R, difference +0.25R (95% +0.11 to +0.39). Whole period: 22 of 37 months positive, max drawdown 30R, at most 12 open.
Open points: best of 8 ideas, only coins that still trade, results come in clusters. Not on any agent; needs the user's explicit order.

## 1h pivot (Khakestar) as confirmation on 1h levels (ml/paper/pivot_conf.py), target 2R, Dec 2023 - Nov 2025, net per trade
R0 no pivot -0.016 | Rt -0.053 | Rf -0.011 || H0 -0.089 | Ht -0.067 | Hf -0.048 || Zt -0.139 || P (every pivot, no level) -0.102
No variant above zero. Best, tested once on Dec 2025 - Dec 2026 as agreed: Rf.
(Those figures had two faults in the pivot code: after the crash of 10 Oct 2025 about 18 coins had no pivots for months. Fixed and both periods run again; see the reply of 1 Jan 2027 and runs of pivot_conf after that.)

## Return to a fresh 1h pivot at FTC on flipped 1h lines (ml/paper/ftc_test.py), target 2R, Dec 2023 - Nov 2025, net per trade
RAt -0.057 | RAf -0.024 | RBt -0.032 | RBf -0.018 | NAt (no level) -0.126. Return to FTC within 72h: 80-84% of the setups.
None above zero. Best, tested once on Dec 2025 - Dec 2026 as agreed: RBf.

## Carrying the green-line result over to 1h trading (ml/paper/bridge_test.py), target 2R, Dec 2023 - Nov 2025, net per trade
Alone, no gain: T1 -0.085 T4 -0.064 T8 -0.036 T12 +0.023 | F1 -0.076 F4 -0.080 | G4 -0.037 G12 +0.009 | C2 with 1h pivot entry Et +0.105 Ef +0.102 (C2 +0.194)
Red line within 1.5% of a green one AND trade with the daily context (ctx): T1 -0.127 T4 +0.145 T8 +0.065 T12 +0.198 R0 +0.102 Rf +0.096 RBf +0.001
Frozen before the one test (Dec 2025 - Dec 2026): primary T12 ctx+green (best, 272 trades, both years > 0);
secondary, because the user wants 1h: R0 ctx+green (662 trades, +0.102, both years > 0). Pass: net > 0 and better than the same rule without the two filters.

## Red lines on a dashed blue line (blue <= 0.1 step): one frozen rule on unseen years (1 Jan 2027, written before the run)
Dec 2023 - Dec 2026, all entries: R0 -0.057 Rf -0.058 T4 -0.111 T12 -0.042, only RBf (three candles away, limit at FTC, stop far edge or
behind the pivot, 2R) was positive in both periods: +0.089 / +0.108, 450 trades, 95% -0.05 to +0.24.
Test: RBf with blue <= 0.1 on 1 Dec 2021 - 30 Nov 2023, no other condition. Pass: net > 0 and better than RBf on the other red lines.
Result: FAILED. 187 trades -0.033R (other red lines -0.001R), 8 of 24 months positive.

## The same hard test for C2 (daily green lines), written before the run: unchanged rule on 1 Dec 2021 - 30 Nov 2023, real against moved lines
Pass: net > 0 and better than the moved lines.
Result: PASSED. 204 trades, 45% wins, +0.341R net (95% +0.10 to +0.57), moved lines +0.158R (1,280). Five years: 662 trades, 43%, +0.285R
(95% +0.14 to +0.43), moved lines +0.057R, 36 of 61 months positive, max drawdown 30R. Still only coins that trade today.

## The user's zone system (ml/paper/zone_test.py), Dec 2021 - Dec 2026, net per trade
Main variant V1 2R, blue + direction: 305 trades +0.064R (95% -0.10 to +0.23); periods -0.096 / +0.117 / +0.166 -> NOT passed (one period < 0),
but better than the same trades without the direction (-0.055R, 1,483). Exit at the opposite green line: -0.096R.
Found afterwards (not a test): only the direction that came from a reversal pivot at the green line: V1 +0.092 (158), V2 +0.236 (78),
V3 +0.076 (376), each > 0 in all three periods; direction from a break: +0.034 / -0.078 / -0.196. All red lines: no such effect.
All red lines with the direction rule: V1 -0.066 (5,495). By distance to the blue line the result does not fade but drops at once after 0.1 step: likely luck.

## Final test on other coins, written before the run (1 Jan 2027)
Coins: the December 2026 universe without the 53 traded ones (134). Dec 2021 - Dec 2026 (as far as a coin has data).
Rule: zone_test V1 (one step, first return), blue <= 0.1, direction from a reversal pivot at the green line (src = 2), unchanged until the entry, 2R.
Pass: net > 0 and better than the same red lines without the direction rule. Fail -> the idea is put aside. V2 and V3 are shown for information.
For comparison on the same coins: C2 (daily green lines), unchanged, against lines moved by 7%.
Result: FAILED. 115 trades, 30% wins, -0.139R (same lines without the rule -0.069R); V2 -0.165 (52), V3 +0.063 (262). Put aside.
C2 on the same coins: 492 trades, 37%, +0.086R (95% -0.08 to +0.26) and NOT better than moved lines (+0.127R, 1,073). So the advantage of
the green lines themselves was seen on the 53 coins only. All 187 coins: 1,154 trades about +0.20R, moved lines about +0.07R.
Expectation for C2 lowered; paper account at most.
