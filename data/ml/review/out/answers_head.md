# Answers to the reviewer's request: v2 facts, trade log and two bounding runs

Prepared 13 December 2026. The v2 rules were not changed. The logging rerun reproduces the original run exactly: 1,679 trades, every trade's R identical (max difference 7e-15), 17,282 rows including skips.

## Not answered, not reproduced, or contradicting the report

**Contradictions with the report (corrected figures):**

1. **Established count:** it is **861 trades, +0.1852R** (n=861), not 860. Newer coins: 818 trades, +0.0662R. 861 + 818 = 1,679. The "860" came from a later rerun (13 Dec, 15:52 UTC) whose data ended a few hours later; that rerun produced 1,677 trades (see item 2).
2. **Red lines are not point-in-time.** Only their activation time is: a line becomes usable 24 hours after its third pivot. Its price, and whether it exists at all, come from clustering every pivot in the whole test period, future pivots included. Evidence: the later rerun gave ACEUSDT two new lines and moved NMRUSDT's 8.15 line to 8.155, which removed two trades. The report's statement that "red lines and all trade decisions are point-in-time" is wrong.
3. **Break-even win rate is 50.1%, not about 51%.** Established: average win +1.0157R (n=510), average loss −1.0215R (n=351). All coins: break-even 50.4%; average win +1.0023R (n=952), average loss −1.0187R (n=727). The report's "1.02 and 1.02" is right only for established coins, after rounding.
4. **Maximum concurrent open trades is 8 for established coins and 15 for all coins**, counting all entries. The report's "7" came from the weekday-only subset used in the monthly projection.
5. **The band-sweep chart omitted two runs:** k=3 (0.75 × ATR(1h)) gave 601 trades at −0.115R, and k=5 (1.25 × ATR(1h)) gave 265 trades at +0.038R.
6. **Part D, run 2 (green lines frozen at 30 June 2025):** the second-half edge on established coins falls to **+0.0654R (n=176, t=0.81)**. On the same coins with v2 lines it is +0.2085R (n=344). Most of the established-coin edge in the second half depends on daily levels drawn with future data.
7. **The "Development set" row (10 coins) includes the 3 first-round coins.** Those 3 were out-of-sample for the band width but in-sample for the 1.5R room rule, which was chosen on all 10.

**Could not answer or determine:**

- **Test start date:** why the test starts on 1 October 2023 was not recorded (A8).
- **Management settings:** where the 1R partial, 0.3R and 0.7R settings came from before 12 December 2026 is not in the repository history (A10).
- **Delisted pairs:** whether their candles can be downloaded was not verified. This sandbox has no network access to Binance, and no test was run (A8).
- **Live setup:** the owner has not specified the exchange, the account country, or whether execution is automated (A12).
- **Excursions:** these are measured on 5-minute bar extremes. Within a bar, the order of high and low is unknown, so the fill bar and the exit bar can overstate both the worst and best excursion (Part B note).

**Files delivered:**

| File | Content |
| --- | --- |
| trades.csv | 1,679 trades |
| skipped_signals.csv | 15,603 skipped signals |
| weekly_R.csv | 167 weeks |
| monthly_R.csv | 39 months |
| C*_*.csv, D_results.csv | Tables behind Parts C and D |

**Code:**

- **Export:** ml/bt_review_export.py, which ran in .github/workflows/review_export.yml.
- **Analysis:** ml/review_analysis.py.
- **Logging fields:** added to ml/bt_zones_all.py in run_coin. These change no decision; the v2 and first-holdout files reproduce row for row.
