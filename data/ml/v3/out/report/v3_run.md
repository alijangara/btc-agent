# v3 point-in-time run — result

**FAIL.** The pass mark is not met. Per the pre-registration, development stops here; nothing was tuned after the result was seen.

| Criterion (primary, long-only, double costs) | Required | Result |
|---|---|---|
| Average R per trade (3,105 trades) | ≥ +0.08 | **−0.0437** |
| Weekly Newey-West t (4 lags) | ≥ 2 | **−1.25** |
| Average 2021-01..2023-09 (n=1,009) | > 0 | +0.0024 |
| Average 2023-10..end (n=2,096) | > 0 | **−0.0659** |

Every one of the three numbers fails (the first sub-period is positive but trivially so). The secondary version (no steadiness rule for greens) fails the same way: long −0.0386 R, t −1.05.

## Contradictions and deviations (read first)

1. **Red-line retirement is almost never triggered.** The prompt/PDF rule (retire a red line only if it is no longer strictly inside any green zone) fired 1–2 times in ~70,000 activated lines. In practice red lines are permanent once activated.
2. **Storage.** The pre-registration says a GitHub release "v3-data". The session token cannot create releases, so data is stored on the orphan branch `v3-data` (folder `v3/`, one parquet per instrument) in alijangara/btc-agent.
3. **Price is outside every green zone 53% of the time.** Point-in-time greens only contain levels already confirmed, so at new highs/lows there is no zone above/below price ("open-ended zone"). Median instrument: 53% of hours (IQR 34–72%). v2 never had this, because its greens were drawn from the full period.
4. **v3 greens overlap v2 greens only 29%** (share of v2 green lines within ±1.5% of a v3 green line in force, from 2023-10; median instrument 31%, range 2–61%, 116 instruments). The v2 line set was substantially a product of hindsight.

## What was run

- Universe: 534 instruments ever in the monthly point-in-time universe (52 in Jan 2021 → 320; median 222.5), from 926 Binance USDT symbols (720 after stablecoin/leveraged exclusions), delisted pairs included (archive + data-api), split at gaps > 7 days.
- Period: signals from 2020-12-31 23:00 UTC to data end 2026-12-13 00:00 UTC (exclusive).
- All v2 rules unchanged (band ±8×ATR(5m), 1h close breakout, ≥1×ATR(1h) confirmation, first return entry, far-edge stop, 108h trend with 24h slope, 1.5R room rule, half at +1R, stop to +0.3R, 0.7R trail). Lines rebuilt point-in-time: greens known at day i+10 close; reds known at bar i+24, activated event-driven, price fixed at activation.
- Fills: trade-through entry (low ≤ E − max(0.02%·E, tick)); stop exits filled from 1-minute bars (7,681/7,681 stop exits had a 1m fill; median slippage 0.0025R, mean 0.035R); shorts pay 0.01% funding per 8h. Double costs double fees and fixed slippage only.

## Acceptance tests

- **(a) v2 regression:** 116/116 coins identical to v2 (17,282 rows, 1,679 trades, R equal). PASS.
- **(b) truncation (data cut 2025-06-30 vs full, 17 coins incl. delisted WAVES/FTT/LUNA/SRM):** 3,766 (primary) / 3,759 (secondary) records before the cut; 0 missing, 0 extra, 0 differences in fill time, E, S, T, exit time, exit status, exit price; 1,284 / 1,293 red lines identical. PASS — no lookahead.

## Results (double costs unless stated)

| Version | Side | Trades | Win rate | Avg R (single) | Avg R (double) | Weekly NW t (double) | Total R (double) |
|---|---|---|---|---|---|---|---|
| primary | long | 3,105 | 50.7% | −0.030 | −0.044 | −1.25 | −135.8 |
| primary | short | 4,923 | 50.6% | −0.022 | −0.037 | −1.13 | −182.8 |
| primary | both | 8,028 | 50.6% | −0.026 | −0.040 | −1.91 | −318.5 |
| secondary | long | 3,095 | 50.7% | −0.025 | −0.039 | −1.05 | −119.6 |
| secondary | short | 4,892 | 50.3% | −0.023 | −0.037 | −1.07 | −182.1 |
| secondary | both | 7,987 | 50.5% | −0.024 | −0.038 | −1.71 | −301.7 |

**Primary by period (avg R double):** long +0.002 / −0.020 / −0.169 and short −0.062 / −0.031 / −0.010 for 2021-01..2023-09 / 2023-10..2025-06 / 2025-07..end.

**Primary by year (avg R single, long | short):** 2021 +0.056 | −0.046; 2022 −0.055 | −0.107; 2023 +0.003 | −0.076; 2024 +0.047 | −0.065; 2025 −0.130 | +0.016; 2026 −0.248 | +0.055. No year is positive on both sides; the side that works flips with the market regime.

**By target type (primary, both sides):** green 4,127 at −0.018; open-ended zone 2,426 at −0.037; red 573 at −0.118; none 902 at −0.098.

**Top-20 by volume vs rest (primary, both):** 660 at −0.044 vs 7,368 at −0.039 — no subset rescues it.

**Max 5 open trades (primary, both):** 3,654 of 8,028 taken, −1.44 R/month, −0.028 avg, max drawdown 146 R.

**Concentration:** max drawdown 382 R (primary, both); 42 of 72 months negative.

**Exits (primary, both):** stop 3,964, trail 3,717, target 333, delisted close 14.

**Skip reasons (primary, long | short):** no room 22,158 | 30,553; against trend 18,697 | 16,542; not in universe 13,805 | 15,517; no return yet 272 | 2,575.

## Interpretation

Once the lines are drawn only from what was known at the time, the strategy's average result is slightly negative on both sides, in both versions, at single and double costs. The v2 edge (+0.13 to +0.19 R) depended on lines drawn with knowledge of the future: v2's green set overlaps point-in-time greens by only 29%, and v2's red lines used full-period clustering. The earlier D2 test (frozen greens, second half: +0.065 R, t 0.81) already pointed this way.

No placebo was run: with the main result negative it cannot change the decision.

## Files (branch main, `data/ml/v3/out/report/`)

- `decision.json`, `summary.csv`, `periods.csv`, `years.csv`, `exits.csv`, `target_type.csv`, `top20_split.csv`, `cap5.csv`, `concentration.csv`, `stop_slippage.csv`
- `trades_v3_{primary,secondary}.csv` (side in column `dir`; `r1` single costs, `r2` double costs)
- `skipped_signals_v3_{primary,secondary}.csv`, `skip_reasons.csv`
- `weekly_R_v3_{v}.csv`, `monthly_R_v3_{v}.csv` (columns by side: long/short/both × r1/r2)
- `line_diag.csv`, `green_match.csv`, `../acceptance_truncation.csv`, `../regress_*.csv`
- Pre-registration: `data/ml/bt_zones_v2_oos2_prereg.txt` (commit 6d93be6).
