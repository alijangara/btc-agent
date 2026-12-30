"""Main lines, for display only (user, 30 Dec 2026; definition: ml.v3.parent, but shown from the breakout on).

A line is a main line while
  - it had a real breakout in the last DAYS days, and
  - no 1h candle has closed back beyond the other side of its band since: the move is still the same move.
Trading never reads this. All errors end in an empty list."""
import traceback

import numpy as np
import pandas as pd

import ml.v3.engine as EN

DAYS, BAND = 10, 4.0


def main_lines(h, m5, lines, at=None):
    """Prices of the main lines at the close of the last complete hour `at` (index into h; default: the last row of h).
    lines: dicts with p, act, ret (rows of h)."""
    try:
        K = len(h) - 1 if at is None else min(int(at), len(h) - 1)
        a = max(0, K - 24 * 110)
        w = h.iloc[a:K + 1]
        t1 = w.index[-1] + pd.Timedelta("1h")
        i1 = int(m5.index.searchsorted(t1))
        i0 = int(m5.index.searchsorted(t1 - pd.Timedelta(days=60)))
        a1h = EN.atr(w).values
        b5 = (BAND * EN.atr(m5.iloc[i0:i1]).resample("1h").mean().rolling(24, min_periods=1).mean()).reindex(w.index).ffill().values
        b5 = np.where(np.isnan(b5), BAND * EN.ATR_5M_1H * pd.Series(a1h).rolling(24, min_periods=1).mean().values, b5)
        C, H, L = w.close.values, w.high.values, w.low.values
        n, end = 24 * DAYS, len(w) - 1
        lo, hi = L[-n - 1:].min(), H[-n - 1:].max()
        out = set()
        for x in lines:
            p = float(x["p"])
            if x["act"] > K or (x["ret"] is not None and x["ret"] <= K) or not lo <= p <= hi:
                continue
            for k, s in EN.breakouts(C, H, L, p, b5, a1h, 0, end):
                if k >= end - n and not (s * (C[k + 1:] - p) < -b5[k]).any():
                    out.add(p)
        return sorted(out)
    except Exception:
        traceback.print_exc()
        return []


def third_lines(greens, lines, K):
    """The rule in use since 30 Dec 2026 (user): the room between two neighbouring green lines is cut into three equal parts;
    the red line nearest to 1/3 and the one nearest to 2/3 are the main lines, if not more than half a step away.
    lines: dicts with p, act, ret; K: last complete hour. Display only."""
    try:
        on = [x for x in lines if x["act"] <= K and (x["ret"] is None or x["ret"] > K)]
        real = [float(x["p"]) for x in on if not x.get("syn")]
        if not real or len(greens) < 2:
            return []
        far = 0.5 * np.log(1 + EN.step_of(real))
        p, g, out = np.array(sorted({float(x["p"]) for x in on})), sorted(float(v) for v in greens), set()
        for lo, hi in zip(g, g[1:]):
            q = p[(p > lo) & (p < hi)]
            for b in (lo + (hi - lo) / 3, lo + 2 * (hi - lo) / 3):
                if q.size:
                    d = np.abs(np.log(q / b))
                    if d.min() <= far + 1e-12:
                        out.add(float(q[int(d.argmin())]))
        return sorted(out)
    except Exception:
        traceback.print_exc()
        return []
