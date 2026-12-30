"""Study: is a breakout only the second return of a bigger move? (user, 30 Dec 2026, ARBUSDT: sell on 0.0974 while the main line
of the fall, 0.1005, had been broken and had already had its first return.)

A signal on line L (say a sell) is SECONDARY if another line P above it
  - had a real breakout in the same direction in the last DAYS days before the breakout of L,
  - price moved at least 1 ATR(1h) away and then came back to the entry of P (its first return is over),
  - and no 1h candle closed back beyond P's band since: the move of P is still the same move.
install() wraps the engine: every record gets sec_n = distance to the nearest such P in steps (nan: primary signal)."""
import numpy as np
import pandas as pd

import ml.v3.engine as EN

DAYS = 10
_run, _brk = EN.run, EN.breakouts


def annotate(recs, ev, arr, idx):
    if not recs or not ev:
        return recs
    C, H, L = arr
    for r in recs:
        k, s, l0 = int(idx.get_loc(r["break_t"])), r["dir"], r["line"]
        best = None
        for p, kp, sp, b, a in ev:
            if sp != s or not (k - 24 * DAYS <= kp < k) or s * (l0 - p) <= 0:
                continue
            c, x, y = s * C[kp + 1:k + 1], (H if s == 1 else -L)[kp + 1:k + 1], (L if s == 1 else -H)[kp + 1:k + 1]
            edge = s * p + b
            if (c < s * p - b).any():
                continue  # closed back beyond the whole band: that move is over
            away = np.flatnonzero(x >= edge + a)
            if not away.size or not (y[away[0] + 1:] <= edge).any():
                continue  # no first return yet
            n = abs(np.log(l0 / p)) / np.log(1 + (r.get("step") or EN.STEP_DEFAULT))
            if best is None or n < best[0]:
                j = away[0] + 1 + int(np.flatnonzero(y[away[0] + 1:] <= edge)[0])
                best = (n, p, idx[kp], idx[kp + 1 + j], edge)
        r["sec_n"], r["sec_p"], r["sec_t"], r["sec_r"], r["sec_e"] = best or (np.nan, np.nan, None, None, np.nan)
    return recs


def install():
    def run(sym, h, *a, **k):
        ev, arr = [], []

        def brk(C, H, L, p, b5, a1h, k0, send):
            out = _brk(C, H, L, p, b5, a1h, k0, send)
            arr[:] = [C, H, L]
            ev.extend((p, j, s, b5[j], a1h[j]) for j, s in out)
            return out
        EN.breakouts = brk
        try:
            recs = _run(sym, h, *a, **k)
        finally:
            EN.breakouts = _brk
        return annotate(recs, ev, arr, h.index)
    EN.run = run


def report(d, r="r1", name=""):
    """d: closed trades with the column r (result in R) and sec_n."""
    mid = d.fill_t.quantile(.5)

    def show(n, x):
        if len(x):
            v, a, b = x[r], x[r][x.fill_t < mid], x[r][x.fill_t >= mid]
            print(f"RES {name}{n}: {len(x)} win {(v > 0).mean():.2f} avg {v.mean():+.3f} se {v.std() / len(v) ** .5:.3f} total {v.sum():+.1f}R halves {a.mean():+.3f} {b.mean():+.3f}")
    show("all", d)
    for m in (1.5, 3, 5, 99):
        show(f"primary (parent within {m} steps excluded)", d[~(d.sec_n <= m)])
        show(f"   secondary within {m} steps", d[d.sec_n <= m])
