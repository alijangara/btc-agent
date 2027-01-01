"""The base rule of rules_2027-01-01.md, written anew (not copied from ideas_test). Levels come from a function so that versions A and B
share every other line of code."""
import numpy as np
import pandas as pd

from ml.v3 import lines as LN

LIM, MKT, THRU = .0002, .0007, .0002
DAY = pd.Timedelta("1D")


def daily(h):
    return h.resample("1D").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna().iloc[:-1]


def atr14(d):
    pc = d.close.shift().fillna(d.close.iloc[0])
    return pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1).rolling(14).mean().values


def levels_green(d):
    sets = LN.green_pit(d)[0]
    return lambda j, s: sets[j - 1] or ()


def levels_28(d):
    H, Lo = d.high.values, d.low.values
    return lambda j, s: (float(H[j - 28:j].max()) if s == 1 else float(Lo[j - 28:j].min()),)


def trades(d, m5, levels, start, end, closed):
    """List of trades; prices only, no fees."""
    C, H, Lo, A = d.close.values, d.high.values, d.low.values, atr14(d)
    t, o, hi, lo, c = m5.index, m5.open.values, m5.high.values, m5.low.values, m5.close.values
    day0 = t.searchsorted(d.index)
    day1 = t.searchsorted(d.index + DAY)
    out, busy = [], {}
    for j in range(max(60, int(d.index.searchsorted(start)) - 40), len(d) - 1):
        mean50, half = C[j - 49:j + 1].mean(), .5 * A[j - 1]
        for s in (1, -1):
            if s * (C[j] - mean50) <= 0:
                continue
            for p in levels(j, s):
                if s * (C[j] - p) <= half or (s * (C[j - 5:j] - p) >= 0).any():
                    continue
                E, S, T = p + s * half, p - s * half, p + s * 5 * half
                far = False
                for n in range(j + 1, min(j + 31, len(d))):
                    if far:
                        x = lo[day0[n]:day1[n]] <= E * (1 - THRU) if s == 1 else hi[day0[n]:day1[n]] >= E * (1 + THRU)
                        if x.any():
                            i = int(day0[n] + x.argmax())
                            key = (round(np.log(p) / .02), s)
                            if start <= t[i] < end and not closed(t[i]) and busy.get(key, -1) < i:
                                st, px, k, amb = leave(o, hi, lo, c, i, s, S, T)
                                busy[key] = k
                                out.append({"dir": s, "level": float(p), "brk": d.index[j], "fill": t[i], "exit": t[k], "E": E, "S": S, "T": T, "st": st, "px": float(px), "amb": amb})
                            break
                    if s * (C[n] - p) < 0:
                        break
                    far = far or s * ((H[n] if s == 1 else Lo[n]) - E) >= 2 * half
    return out


def leave(o, hi, lo, c, i, s, S, T):
    """-> status, exit price, bar, ambiguity: '' | 'both' (stop and target in one bar) | 'entry' (target touched in the entry bar)."""
    n, a = len(o), i
    first = "entry" if (hi[i] >= T if s == 1 else lo[i] <= T) else ""
    while a < n:
        b = min(n, a + 5000)
        x = lo[a:b] <= S if s == 1 else hi[a:b] >= S
        y = hi[a:b] >= T if s == 1 else lo[a:b] <= T
        if a == i:
            y = y.copy()
            y[0] = False
        if x.any() or y.any():
            p, q = (int(x.argmax()) if x.any() else 10**9), (int(y.argmax()) if y.any() else 10**9)
            if p <= q:
                k = a + p
                px = S if k == i else (min(S, o[k]) if s == 1 else max(S, o[k]))
                return "stop", px, k, first or ("both" if p == q else "")
            return "target", T, a + q, first
        a = b
    return "open", c[-1], n - 1, first


def gross_fee(x):
    R = abs(x["E"] - x["S"])
    g = x["dir"] * (x["px"] - x["E"]) / R
    fee = 0.0 if x["st"] == "open" else x["E"] / R * (LIM + (LIM if x["st"] == "target" else MKT))
    return g, fee
