"""Chart windows as compact arrays and the reading answers. Pure numpy."""
import numpy as np

ROWS = 96
W = {"d": 360, "h4": 360, "h1": 240, "m5": 288}


def view(o, h, l, c, n, greens, line, b, ROWS=ROWS):
    """Last n candles -> (cols uint8 [n, 5]: low, high, body low, body high, state (0 empty, 1 up, 2 down); rows uint8 [ROWS] line bits)."""
    m = min(n, len(c))
    o, h, l, c = (np.log(x[-m:]) for x in (o, h, l, c))
    lo, hi = min(l.min(), np.log(line - b)), max(h.max(), np.log(line + b))
    pad = (hi - lo) * .03 + 1e-9
    lo, hi = lo - pad, hi + pad
    r = lambda v: np.clip((v - lo) / (hi - lo) * ROWS, 0, ROWS - 1).astype(np.uint8)  # noqa: E731  row 0 = lowest price
    cols = np.zeros((n, 5), np.uint8)
    cols[n - m:] = np.stack([r(l), r(h), r(np.minimum(o, c)), r(np.maximum(o, c)), np.where(c >= o, 1, 2)], 1)
    rows = np.zeros(ROWS, np.uint8)
    g = sorted(greens)
    for v, bit in [(x, 1) for x in g] + [(p + (q - p) * f, 2) for p, q in zip(g, g[1:]) for f in (1 / 3, 2 / 3)] + [(line, 4)]:
        if lo < np.log(v) < hi:
            rows[r(np.log(v))] |= bit
    rows[r(np.log(line - b)):r(np.log(line + b)) + 1] |= 8
    return cols, rows


def trend(c, greens):
    """(direction, age in days) of the last confirmed break of a green line: a close beyond it, then a close beyond the next blue line."""
    g = np.array(sorted(greens), float)
    if not len(g):
        return 0, 0
    step = float(np.median(np.diff(np.log(g)))) if len(g) > 1 else .2
    z, t, age, pend, lvl = np.searchsorted(g, c), 0, 0, 0, 0.0
    for i in range(1, len(c)):
        if z[i] > z[i - 1]:
            a = g[z[i] - 1]
            n = g[z[i]] if z[i] < len(g) else a * np.exp(step)
            pend, lvl = 1, a + (n - a) / 3
        elif z[i] < z[i - 1]:
            a = g[z[i]]
            n = g[z[i] - 1] if z[i] > 0 else a * np.exp(-step)
            pend, lvl = -1, a - (a - n) / 3
        if pend and pend * (c[i] - lvl) > 0:
            t, age, pend = pend, i, 0
    return t, len(c) - 1 - age


def crossings(c, line):
    s = np.sign(c - line)
    s = s[s != 0]
    return int((s[1:] != s[:-1]).sum())


def states(o, h, l, c, greens):
    """State after every daily close by the user's full rule (rules_stage1c.md): 1 up, -1 down, 0 wait."""
    g = np.array(sorted(greens), float)
    n = len(c)
    out = np.zeros(n, np.int8)
    if not len(g):
        return out
    step = float(np.median(np.diff(np.log(g)))) if len(g) > 1 else .2
    z = np.searchsorted(g, c)
    T = d = 0  # trend; direction of an unconfirmed break
    G = lvl = ext = 0.0
    day = 0
    for i in range(1, n):
        if z[i] != z[i - 1]:
            s = 1 if z[i] > z[i - 1] else -1
            a = g[z[i] - 1] if s == 1 else g[z[i]]
            back = d == -s and s * (c[i] - G) > 0  # closes back over the line of the unconfirmed break
            if not back and (s != d or s * (a - G) > 0):
                j = z[i] if s == 1 else z[i] - 1
                b = g[j] if 0 <= j < len(g) else a * np.exp(s * step)
                d, G, lvl, ext, day = s, a, a + (b - a) / 3, (h if s == 1 else l)[i], i
        if d:
            e = (h if d == 1 else l)[i]
            if d * (e - ext) > 0:
                ext, day = e, i
            if d * (c[i] - lvl) > 0:
                T, d = d, 0
            elif d * (c[i] - G) < 0 and day < i:
                d = 0
            elif d == T:
                d = 0
        out[i] = 0 if d else T
    return out
