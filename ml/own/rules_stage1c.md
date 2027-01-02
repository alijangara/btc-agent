# Stage 1, third training: the trend eye. Fixed on 2 Jan 2027 before it starts

The user's complete trend rule (2 Jan 2027), three states:
- UP / DOWN: last confirmed break of a green line: a daily close beyond it and a daily close beyond the next blue dashed line.
- WAIT: a daily close on the other side of a green line against the trend, not yet confirmed. It ends when
  - the break is confirmed (daily close beyond the next blue line): the trend turns; or
  - a return pivot forms: the extreme since the break has 24 later 1h candles without a new extreme, and a daily candle closes back on the old side of the green line: the old trend goes on.
  Before the first confirmed break in the window the state is WAIT as well.
("24 later 1h candles at the close of day i" is the same as "the extreme was made before day i", so daily candles are enough to compute it.)

Changes: a new daily eye only (the four eyes of eye_stage1b stay as they are); picture twice as high; a second daily window zoomed on the last 110 days; endless fresh drills (real candles of all timeframes, also upside down, made-up green lines) mixed with real charts and real lines; the eye reads left to right and must name the state along the way.

Learns on all coins except 15 new exam coins (seed 9, from the 134, not the 15 of the second training), before 15 June 2025. Exam: real lines, every day from 1 July 2025.
Mark: average hit rate over the three states >= 85%. Also reported: how often UP is called DOWN or the reverse.
Agreed limit proposed to the user: if this fails, no fourth training; the direction then comes from the calculation.
Length is set by time. No profit or loss anywhere.
