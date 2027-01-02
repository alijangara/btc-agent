# Stage 2: the user's own model learns from trades. Approved by the user on 2 Jan 2027 (20:23), fixed before any result is seen

Trades: first visits to a broken red line (R0 of ml/paper/pivot_conf.py), all 187 coins, fills Dec 2021 - Dec 2026, entry near edge, stop far edge, whole trade out at 2R, after fees.
- Only in the direction of the trend. WAIT: no trade. Against the trend: no trade. The trend eye must see the trend and the calculation must confirm it (the user: the eye detects, the number confirms).
- What the model sees at the last closed hour before the entry: the four eyes of eye_stage1b, the trend eye, and numbers for the eight lessons. Sells are turned upside down, so that every trade looks like a buy.
- The brain is a small network with random starting weights, average of 5; it gives the chance of reaching 2R. It takes a trade when the expected profit after fees is at least 0.10R.
- Learns on trades closed before the exam quarter; first exam quarter June - August 2023, then every three months with new learning. The last 15% of the learning trades (latest in time) decide when learning stops and how confident the answers may be.
- The eyes learned reading (no profit or loss, no future prices) on charts up to June 2025.

Step 1, health, made-up results on the real charts (no real result used):
- V: a pattern that can be seen only (the far end of the move lies 80 or more hours back in the last 120) wins 45%, all others 33%;
- N: a pattern in the numbers (slower than usual and nearer than usual to a blue or green line) wins 45%, all others 33%;
  each passes when the model takes >= 300 trades, at least 70% of them with the pattern, and the lower 95% bound of their average is above 0;
- S: real results shuffled over the trades, 10 times: passes when at most one of the ten shows a profit with the lower 95% bound above 0 (>= 300 trades).
If one fails, stop and tell the user.

Step 2, exam, once. Passes when all hold:
1. >= 300 trades; 2. average after fees above 0 with the lower 95% bound (weeks resampled) above 0; 3. positive in both halves of the exam period (before / from 15 March 2025);
4. average better than all trades in the trend direction of the same period.
Judged: eyes + numbers together. Only reported: eyes alone, numbers alone.
Passed: a separate paper account. Failed: no tuning on this data.
