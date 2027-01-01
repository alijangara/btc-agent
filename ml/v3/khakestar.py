"""Price pivots by the definition of Saeed Khakestar (user, 31 Dec 2026), read from excerpts of his students' notes.

Top (bottom is the mirror image); a = average true range of the ATR_N bars before the bar, "master candle" = range >= MASTER x a:
1. leg:      price rose at least LEG x a (three candles' worth) since the last turn, without a turn in between;
2. return:   price fell at least BACK x a from the highest high;
3. cover:    a bar closed below the open of the last rising master candle of that leg.
   Single-candle pivot ("tabsareh"): the candle of the high does it alone: master candle, upper shadow >= PIN of its range.
   Without cover: a close LEG x ATR away from the extreme (the larger of the ATR then and now). Needed after a crash, whose candle
   is so long that nothing covers it for months (own choice; before it some coins had no pivots from 10 Oct 2025 on).
A turn that meets 2 and 3 but not 1 is only a minor turn. A move that goes on after minor turns, or that goes beyond an earlier
pivot of the same side, is still the same move: it is measured from the last pivot on the other side (else the real extreme after an
early pivot would be missed). The earlier pivot stays in the list; `beyond` marks the later one.
Zone: from the tip of the shadow to the body of the candle at the extreme (normally about half an ATR).
Everything is known at the close of bar `conf`; nothing is changed later (no repainting).
Own choices, not in the notes: ATR_N = 24 (one day of 1h bars) and PIN."""
import numpy as np
import pandas as pd

ATR_N, MASTER, LEG, BACK, PIN = 24, .8, 3.0, .8, .6


def true_range(h):
    c = h.close.shift()
    return pd.concat([h.high - h.low, (h.high - c).abs(), (h.low - c).abs()], axis=1).max(axis=1)


def find(h, all_turns=False):
    """h: bars with open, high, low, close. Returns a DataFrame, one row per pivot, in order of confirmation."""
    A = true_range(h).rolling(ATR_N).mean().shift().values
    O, H, L, C = (h[c].values for c in ("open", "high", "low", "close"))
    out, n = [], len(h)
    if n <= ATR_N + 1:
        return pd.DataFrame(out)
    # mirrored series so that a top and a bottom use the same code
    view = {1: (O, H, L, C), -1: (-O, -L, -H, -C)}
    s = 0  # side of the running leg (1 rising)
    k0 = ATR_N + 1
    ext = {1: k0, -1: k0}
    start = {1: L[k0], -1: -H[k0]}  # where the leg began, in the mirrored view

    def turn(d, i):
        """Is the extreme of a leg in direction d confirmed at bar i? -> (bar of the extreme, kind)"""
        o, hi, lo, c = view[d]
        e, a = ext[d], A[ext[d]]
        if hi[e] - lo[i] < BACK * a:
            return None
        if i == e:
            r = hi[e] - lo[e]
            top = hi[e] - max(o[e], c[e])
            return (e, "single") if r >= MASTER * a and top >= PIN * r and hi[e] - c[e] >= PIN * r else None
        if hi[e] - c[i] >= LEG * max(a, A[i]):  # a whole leg the other way (measured with today's ATR) ends the move in any case
            return e, "move"
        for j in range(e, max(k0, begin[d]) - 1, -1):  # last rising master candle of the leg
            if c[j] > o[j] and hi[j] - lo[j] >= MASTER * A[j]:
                return (e, "cover") if c[i] < o[j] else None
        return (e, "cover") if c[i] < lo[e] else None  # leg without a master candle: below the candle of the extreme

    begin = {1: k0, -1: k0}
    base, best = {1: None, -1: None}, {1: -np.inf, -1: -np.inf}  # last pivot on the other side; furthest pivot of this side since
    for i in range(k0, n):
        if s and view[s][2][i] < start[s]:  # price went beyond the last turn: the move before it was not over
            s = -s
            ext[s] = i
        for d in ((s,) if s else (1, -1)):
            hi = view[d][1]
            if ext[d] < 0 or hi[i] > hi[ext[d]]:
                ext[d] = i
        hit = None
        for d in ((s,) if s else (1, -1)):
            hit = turn(d, i)
            if hit:
                break
        if not hit:
            continue
        e, kind = hit
        o, hi, lo, c = view[d]
        leg, beyond = (hi[e] - start[d]) / A[e], False
        # same move as before: no pivot on the other side since `base`, and a new extreme
        if base[d] is not None and hi[e] > best[d]:
            beyond = best[d] > -np.inf
            leg = max(leg, (hi[e] - base[d]) / A[e])
        if s and (leg >= LEG or all_turns):
            tip, body = d * hi[e], d * max(o[e], c[e])
            out.append({"side": d, "bar": e, "t": h.index[e], "conf": i, "conf_t": h.index[i], "price": tip, "body": body, "atr": A[e],
                        "leg_atr": leg, "back_atr": (hi[e] - lo[i]) / A[e], "zone_atr": abs(tip - body) / A[e], "kind": kind, "pivot": leg >= LEG, "beyond": beyond})
        if leg >= LEG:
            best[d], base[-d], best[-d] = hi[e], -hi[e], -np.inf  # a pivot: the other side is measured from here
        # the new leg runs the other way, from this extreme
        s = -d
        start[s], begin[s] = -hi[e], e
        x = view[s][1]
        ext[s] = e + 1 + int(np.argmax(x[e + 1:i + 1])) if i > e else -1  # from the bars after the extreme: one bar is not both ends
    return pd.DataFrame(out)


def with_higher(h, p, rule="4h"):
    """Marks the pivots that are also pivots on the higher timeframe (they belong to that one)."""
    b = h.resample(rule).agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    q = find(b)
    k = set() if q.empty else {(int(x.side), float(x.price)) for x in q.itertuples()}
    return p.assign(higher=[(int(x.side), float(x.price)) in k for x in p.itertuples()])
