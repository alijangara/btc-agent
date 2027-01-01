"""The user's "first return" (marks on charts 16, 17, 20 of the eye test, 1 Jan 2027) in code.
Real breakout = engine.breakouts: price was settled on the other side (>= EST_H hours and >= EST_ATR beyond the band); a weak
crossing back does not start the count again. After it price moves 1 ATR(1h) away. The first time it then comes back to the entry, or within
Z ATR of it and turns 1 ATR away, is the first return; everything later is a second return."""
import numpy as np

import ml.v3.engine as EN


def first(C, H, L, e, s, a, k, last, Z, A=1.0):
    """(bar, "touch" | "near") at which the first return of the breakout at bar k happened up to bar last, or None."""
    lo, hi, c, e = (L if s == 1 else -H)[k + 1:last + 1], (H if s == 1 else -L)[k + 1:last + 1], s * C[k + 1:last + 1], s * e
    g = np.flatnonzero(hi >= e + A * a)
    if not g.size:
        return None
    i = int(g[0]) + 1
    t = np.flatnonzero(lo[i:] <= e)
    t = i + int(t[0]) if t.size else len(lo)
    n = np.flatnonzero(lo[i:t] <= e + Z * a)
    if n.size:
        j = i + int(n[0])
        w = np.flatnonzero(c[j:t] >= e + (Z + 1) * a)
        if w.size:
            return k + 1 + j, "near"
    return (k + 1 + t, "touch") if t < len(lo) else None


def state(C, H, L, p, b5, a1h, s, k0, last, Z, edge=None, A=1.0):
    """Last real breakout in direction s since bar k0 and its first return up to bar last."""
    b = [k for k, d in EN.breakouts(C, H, L, p, b5, a1h, k0, last) if d == s]
    if not b:
        return None, None
    k = b[-1]
    return k, first(C, H, L, p + s * b5[k] if edge is None else edge, s, a1h[k], k, last, Z, A)
