"""Read-only: the user's zone system (1 Jan 2027). Fixed before the run.
Direction. Green lines as known at the last daily close. Break: daily close 0.5 daily ATR beyond a green line whose last clear side (0.5 ATR)
was the other one -> direction = side of the break. When price comes within 0.5 daily ATR of the next green line in that direction:
WAIT. There either the line breaks (direction goes on) or a 1h pivot (Khakestar) with its tip within 0.5 ATR of the line, against the
direction, is confirmed -> the direction turns round. A daily break the other way turns it at any time.
Trade. Red line with blue <= 0.1 step (1/3 or 2/3 of its green zone), real breakout (1h close beyond the band after price had settled on
the other side) in the direction and after the direction began, direction unchanged until the entry.
V1 confirmed by one step of travel (off after a 1h close back across the line), then the first return: limit at the near edge, 30 days
V2 the same, confirmed by >= 12h and >= 2 ATR(1h) beyond the edge     V3 next open after the breakout, no return
Stop far edge. Exit: whole trade at 2R (r2) or at the next green line (rg, only if >= 1R away). After fees, no weekends/holidays.
Main variant V1 r2; pass: net > 0 in all three periods (2021-12..2023-11, 2023-12..2025-11, 2025-12..2026-12) and better than the same
trades without the direction. sk/sf: direction at the breakout / at the entry against the trade side (1 same, 0 wait or none, -1 against)."""
import traceback
from concurrent.futures import ProcessPoolExecutor

import ml.paper.ideas_test as I
from ml.bt_strategy import FEE_LIM, FEE_STOP
from ml.v3 import khakestar as K

np, pd, EN, L, LN = I.np, I.pd, I.EN, I.L, I.LN
H1, D1 = I.H1, I.D1


def leave(sim, i, s, E, S, T, taker):
    """As Sim.run with any target price."""
    R, n, c = s * (E - S), len(sim.o), E / (s * (E - S))
    f1 = FEE_STOP if taker else FEE_LIM
    for a in range(i, n, 4000):
        b = min(n, a + 4000)
        st = np.flatnonzero((sim.l[a:b] <= S) if s == 1 else (sim.h[a:b] >= S))
        tg = np.flatnonzero((sim.h[a:b] >= T) if s == 1 else (sim.l[a:b] <= T))
        if a == i:
            tg = tg[tg > 0]
        x, y = (st[0] if len(st) else 10**9), (tg[0] if len(tg) else 10**9)
        if x == y == 10**9:
            continue
        if x <= y:
            j = a + x
            px = S if j == i else (min(S, sim.o[j]) if s == 1 else max(S, sim.o[j]))
            return s * (px - E) / R - c * (f1 + FEE_STOP), j
        return s * (T - E) / R - c * (f1 + FEE_LIM), a + y
    return s * (sim.c[-1] - E) / R, n - 1


def directions(d, h, green, dpos, pv):
    """Per 1h bar (known at its close): direction 1/-1/0 (0 = wait/none), id of the running direction, how it began, next green line."""
    C, H, Lo = h.close.values, h.high.values, h.low.values
    dc, dh, dl = d.close.values, d.high.values, d.low.values
    pc = np.r_[dc[0], dc[:-1]]
    at = pd.Series(np.maximum(dh - dl, np.maximum(abs(dh - pc), abs(dl - pc)))).rolling(14).mean().values
    ev = {}
    for j in range(30, len(d)):
        w, best = .5 * at[j], None
        for p in green[j - 1]:
            s = 1 if dc[j] > p + w else -1 if dc[j] < p - w else 0
            if not s:
                continue
            for i in range(j - 1, max(15, j - 300), -1):
                if abs(dc[i] - p) > .5 * at[i]:
                    if (dc[i] > p) != (s > 0) and (best is None or abs(dc[j] - p) < abs(dc[j] - best[1])):
                        best = (s, p)
                    break
        if best:
            ev[j] = best
    last_bar = np.searchsorted(h.index, d.index + D1) - 1  # last 1h bar of each day
    at_close = {int(k): j for j, k in enumerate(last_bar)}
    by = {}
    for x in pv:
        by.setdefault(x[1], []).append(x)
    n = len(h)
    D, ID, SRC, OPP = np.zeros(n, int), np.zeros(n, int), np.zeros(n, int), np.full(n, np.nan)
    s, wait, ident, src = 0, None, 0, 0
    for k in range(n):
        j = dpos[k]
        if s and j >= 15:
            w = .5 * at[j]
            if wait is None:
                g = [p for p in green[j] if s * (p - C[k - 1]) > 0]
                if g:
                    o = min(g, key=lambda p: abs(p - C[k - 1]))
                    OPP[k] = o
                    if s * ((H if s == 1 else Lo)[k] - o) >= -w:
                        wait = (o, k)
            if wait is not None:
                for side, c, e, tip in by.get(k, ()):  # side 1 = top
                    if side == s and e >= wait[1] - 1 and abs(tip - wait[0]) <= w:
                        s, wait, src = -s, None, 2
                        ident += 1
                        break
        q = at_close.get(k)
        if q is not None and q in ev and (ev[q][0] != s or wait is not None):
            s, wait, src = ev[q][0], None, 1
            ident += 1
        D[k], ID[k], SRC[k] = (s if wait is None else 0), ident, src
    return D, ID, SRC, OPP


def one(sym):
    try:
        I.setup()
        sy = pd.read_csv(L.D.OUTD / "symbols.csv").set_index("sym")
        m5, h = I.load(sym, sy)
        d = h.resample("1D").agg(L.AGG).dropna().iloc[:-1]
        green = [tuple(x or ()) for x in LN.green_pit(d)[0]]
        dpos = d.index.searchsorted(h.index.normalize(), "left") - 1
        reds = LN.red_pit(h, lambda k: green[dpos[k]] if dpos[k] >= 0 else ())
        pre, sim, out, last, ix = EN.prep(h, m5), I.Sim(m5), [], {}, h.index
        a, b5 = pre["a1h"], pre["b5"]
        C, H, Lo = h.close.values, h.high.values, h.low.values
        off = max(0, int(ix.searchsorted(I.GO - pd.Timedelta("200D"))))
        pv = [(int(x.side), int(x.conf) + off, int(x.bar) + off, float(x.price)) for x in K.find(h.iloc[off:]).itertuples()]
        D, ID, SRC, OPP = directions(d, h, green, dpos, pv)
        g0, v0 = int(ix.searchsorted(I.GO)), int(np.flatnonzero(~np.isnan(b5))[0])

        def steps(k):
            return EN.step_of([z["p"] for z in reds if z["act"] <= k and (z["ret"] is None or z["ret"] > k)])

        def add(v, p, s, k, i, E, S, taker):
            if i >= len(sim.o) or not I.GO <= sim.t[i] < I.END or I.closed_day(sim.t[i]) or s * (E - S) <= 0 or last.get((v, p, s), -1) >= i:
                return
            t = sim.t[i]
            kf = int(ix.searchsorted(t.floor("h"))) - 1
            g = green[dpos[kf]]
            lo, hi = max([x for x in g if x <= p], default=np.nan), min([x for x in g if x > p], default=np.nan)
            x = [abs(np.log(p / (lo + (hi - lo) * f))) / np.log(1 + steps(kf)) for f in (1 / 3, 2 / 3)]
            R = s * (E - S)
            r2, j = leave(sim, i, s, E, S, E + s * 2 * R, taker)
            T = hi if s == 1 else lo
            rg, jg = leave(sim, i, s, E, S, T, taker) if s * (T - E) >= R else (99.0, i)
            last[(v, p, s)] = j
            same = ID[k] == ID[kf]
            out.append({"v": v, "sym": sym, "dir": s, "line": p, "brk": f"{ix[k]:%Y-%m-%d %H:%M}", "fill": f"{t:%Y-%m-%d %H:%M}", "E": E, "S": S, "risk": R / E * 100, "r2": r2, "days": (j - i) / 288,
                        "rg": rg, "gR": s * (T - E) / R if T == T else 99.0, "gdays": (jg - i) / 288, "blue": 99.0 if np.isnan(x[0]) else min(x),
                        "sk": int(D[k] * s), "sf": int(D[kf] * s), "same": int(same), "src": int(SRC[k]), "zlo": lo, "zhi": hi})

        for q in reds:
            p, k0, k1 = q["p"], max(q["act"] + 1, g0 - 24 * 30, v0 + 1), min(len(h) - 2, (q["ret"] or 10**9) - 1)
            if k0 >= k1:
                continue
            for k, s in EN.breakouts(C, H, Lo, p, b5, a, max(q["act"] - 24 * 90, v0), k1):
                if k < k0:
                    continue
                b = b5[k]
                near, far = p + s * b, p - s * b
                i = sim.at(ix[k] + H1)
                if i < len(sim.o):
                    add("V3", p, s, k, i, float(sim.o[i]), far, True)
                x = H if s == 1 else Lo
                stp = steps(k)
                goal1 = max(s * p * (1 + stp) if s == 1 else -p / (1 + stp), s * near + a[k])
                for v, goal in (("V1", goal1), ("V2", s * near + 2 * a[k])):
                    ok = s * x[k] >= goal and v == "V1"
                    for j in range(k + 1, min(k + 24 * 30, k1)):
                        if ok:
                            i0, i1 = sim.at(ix[j]), sim.at(ix[j] + H1)
                            f = np.flatnonzero((sim.l[i0:i1] <= near * .9998) if s == 1 else (sim.h[i0:i1] >= near * 1.0002))
                            if len(f):
                                add(v, p, s, k, i0 + int(f[0]), near, far, False)
                                break
                        elif s * (C[j] - p) < 0:
                            break
                        else:
                            ok = s * x[j] >= goal and (v == "V1" or j - k >= 12)
        on = D[g0:]
        return sym, out, f"trades {len(out)} with direction {np.mean(on != 0):.2f} turns {len(set(ID[g0:]))} by pivot {np.mean(SRC[g0:] == 2):.2f}"
    except Exception:
        return sym, [], "FAILED " + traceback.format_exc()[-500:].replace("\n", " | ")


def main():
    I.setup()
    head = False
    with ProcessPoolExecutor(4) as ex:
        for sym, out, note in ex.map(one, L.FIXED):
            print("RES", sym, note, flush=True)
            for r in out:
                if not head:
                    print("CSV," + ",".join(r))
                    head = True
                print("CSV," + ",".join(f"{v:.6g}" if isinstance(v, float) else str(v) for v in r.values()), flush=True)


if __name__ == "__main__":
    main()
