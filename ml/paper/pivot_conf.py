"""Read-only: a 1h pivot (Khakestar's definition, ml/v3/khakestar.py) as confirmation of a trade on 1h levels (user, 1 Jan 2027).
Fixed before the run. Price comes back to a level after >= 12h and >= 2 ATR(1h) away; within 24h a pivot in the trade direction must
form with its tip in the level's band or beyond its near edge, no 1h close beyond the far edge before, confirming close on the right side of
the level -> entry at the next open. Whole trade closes at 2R, fixed stop, after fees, no entries on weekends/holidays.
R  red line, first return after a real breakout (today's method) | H  red line that was not broken (bounce)
Z  zone of an earlier 1h pivot, first return within 30 days
stop: t = 0.1 ATR behind the pivot tip, f = that or the far edge of the band, whichever is further
Controls: R0/H0/Z0 = same visits, limit at the near edge, no pivot | P = every pivot, no level at all (stop t)
Search 1 Dec 2023 - 30 Nov 2025; the best of Rt Rf Ht Hf Zt (>= 300 trades) is tested once on 1 Dec 2025 - 31 Dec 2026."""
import traceback
from concurrent.futures import ProcessPoolExecutor

import ml.paper.ideas_test as I
from ml.v3 import khakestar as K

np, pd, EN, L, LN = I.np, I.pd, I.EN, I.L, I.LN


def one(sym):
    try:
        I.setup()
        sy = pd.read_csv(L.D.OUTD / "symbols.csv").set_index("sym")
        m5, h = I.load(sym, sy)
        d = h.resample("1D").agg(L.AGG).dropna().iloc[:-1]
        sets, _ = LN.green_pit(d)
        dpos = d.index.searchsorted(h.index.normalize(), "left") - 1
        reds = LN.red_pit(h, lambda k: sets[dpos[k]] if dpos[k] >= 0 else ())
        pre, sim, out, last = EN.prep(h, m5), I.Sim(m5), [], {}
        a, b5, ix = pre["a1h"], pre["b5"], h.index
        C, H, Lo = h.close.values, h.high.values, h.low.values
        off = int(ix.searchsorted(I.GO - pd.Timedelta("90D")))
        pv = K.find(h.iloc[off:])
        P = [(-int(x.side), int(x.bar) + off, int(x.conf) + off, float(x.price), float(x.body), float(x.atr)) for x in pv.itertuples()]
        by = {1: [p for p in P if p[0] == 1], -1: [p for p in P if p[0] == -1]}
        bars = {s: np.array([p[1] for p in by[s]]) for s in by}

        def add(v, line, s, i, E, S, taker, key):
            if i >= len(sim.o) or not I.GO <= sim.t[i] < I.END or I.closed_day(sim.t[i]) or s * (E - S) <= 0 or last.get((v, key, s), -1) >= i:
                return
            st, r, g, j = sim.run(i, s, E, S, taker)
            last[(v, key, s)] = j
            out.append({"v": v, "sym": sym, "dir": s, "line": line, "fill": f"{sim.t[i]:%Y-%m-%d %H:%M}", "risk": abs(E - S) / E * 100, "st": st, "r": r, "gross": g, "days": (j - i) / 288, "E": E})

        def limit(v, line, s, k, E, S, key):
            i0, i1 = sim.at(ix[k]), sim.at(ix[k] + I.H1)
            w = np.flatnonzero((sim.l[i0:i1] <= E * .9998) if s == 1 else (sim.h[i0:i1] >= E * 1.0002))
            if len(w):
                add(v, line, s, i0 + int(w[0]), E, S, False, key)

        def confirm(v, line, s, k, near, far, mid, key, both):
            """First pivot of the visit that began at bar k."""
            n = int(np.searchsorted(bars[s], k))
            for _, e, c, tip, _, at in by[s][n:]:
                if c > min(k + 24, len(h) - 2):
                    return
                if (s * (C[k:c + 1] - far) < 0).any():
                    return
                if s * (tip - near) > 0 or s * (C[c] - mid) <= 0:
                    continue
                i = sim.at(ix[c] + I.H1)
                if i < len(sim.o):
                    E, S = float(sim.o[i]), tip - s * .1 * at
                    add(v + "t", line, s, i, E, S, True, key)
                    if both:
                        add(v + "f", line, s, i, E, min(S, far) if s == 1 else max(S, far), True, key)
                return

        for s, e, c, tip, body, at in P:
            i = sim.at(ix[c] + I.H1)
            if i < len(sim.o):
                add("P", tip, s, i, float(sim.o[i]), tip - s * .1 * at, True, e)
            # its zone as a level
            away = False
            for k in range(c + 1, min(c + 720, len(h) - 2)):
                if s * (C[k] - tip) < 0:
                    break
                x = Lo[k] if s == 1 else H[k]
                if away and k - c >= 12 and s * (x - body) <= 0:
                    limit("Z0", tip, s, k, body, tip - s * .1 * at, e)
                    confirm("Z", tip, s, k, body, tip, tip, e, False)
                    break
                if s * (x - body) <= 0:
                    away = False
                away = away or s * (C[k] - body) >= 2 * a[k]
        g0, v0 = int(ix.searchsorted(I.GO)), int(np.flatnonzero(~np.isnan(b5))[0])
        for q in reds:
            p, k0, k1 = q["p"], max(q["act"] + 1, g0 - 24 * 60, v0, 1), min(len(h) - 2, (q["ret"] or 10**9) - 1)
            for s in (1, -1):
                far, since, fresh, other = 0.0, k0, False, False
                lo, sc, sp = (Lo if s == 1 else -H), s * C, s * p
                for k in range(k0, k1):
                    if sc[k] < sp - b5[k]:
                        far, since, other = 0.0, k, True
                    elif lo[k] <= sp + b5[k]:
                        far, since = 0.0, k
                    else:
                        far = max(far, (sc[k] - sp - b5[k]) / a[k] if a[k] > 0 else 0)
                    if other and sc[k] > sp + b5[k]:
                        other, fresh = False, True
                    if k - since >= 12 and far >= 2 and lo[k + 1] <= sp + b5[k]:
                        v, near, fa = ("R" if fresh else "H"), p + s * b5[k], p - s * b5[k]
                        limit(v + "0", p, s, k + 1, near, fa, p)
                        confirm(v, p, s, k + 1, near, fa, p, p, True)
                        fresh = False
        return sym, out, f"trades {len(out)}"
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
