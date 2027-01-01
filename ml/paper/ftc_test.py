"""Read-only: trade the return to a fresh 1h pivot (RTP) at its FTC level, at a flipped red line (user, 1 Jan 2027).
Fixed before the run. Example for a buy; a sell is the mirror image.
1. Real breakout of a red line, price >= 12h and >= 2 ATR(1h) away, first return to its band (R). Within 24h a low forms in the band.
2. Pivot with at least 3 candles of departure, no 1h close beyond the far edge:
   A  pivot by Khakestar's definition (cover or pin bar) and at least 3 closed 1h candles after the candle of the tip
   B  three 1h candles in a row that close in the trade direction right after the lowest candle (or up to 3 candles later)
   the last candle closes on the right side of the line.
3. FTC = middle of the box from the tip to the end of the covering candle (B: of the third candle); pin bar: middle of its shadow.
   Limit there for 72h. Stop t = 0.1 ATR behind the tip, f = that or the far edge, whichever is further. Whole trade out at 2R.
N = the same pivots anywhere, no level (control). SET rows count how often the return to FTC comes within 72h.
Search 1 Dec 2023 - 30 Nov 2025; the best of RAt RAf RBt RBf is tested once on 1 Dec 2025 - 31 Dec 2026."""
import traceback
from concurrent.futures import ProcessPoolExecutor

import ml.paper.ideas_test as I
from ml.v3 import khakestar as K

np, pd, EN, L, LN = I.np, I.pd, I.EN, I.L, I.LN
LIFE = 72


def one(sym):
    try:
        I.setup()
        sy = pd.read_csv(L.D.OUTD / "symbols.csv").set_index("sym")
        m5, h = I.load(sym, sy)
        d = h.resample("1D").agg(L.AGG).dropna().iloc[:-1]
        sets, _ = LN.green_pit(d)
        dpos = d.index.searchsorted(h.index.normalize(), "left") - 1
        reds = LN.red_pit(h, lambda k: sets[dpos[k]] if dpos[k] >= 0 else ())
        pre, sim, out, last, cnt = EN.prep(h, m5), I.Sim(m5), [], {}, {}
        a, b5, ix = pre["a1h"], pre["b5"], h.index
        O, C, H, Lo = h.open.values, h.close.values, h.high.values, h.low.values
        off = int(ix.searchsorted(I.GO - pd.Timedelta("90D")))
        piv = {1: [], -1: []}  # trade side -> (bar of tip, bar the setup is complete, tip, ftc, atr)
        for x in K.find(h.iloc[off:]).itertuples():
            s, e, c = -int(x.side), int(x.bar) + off, int(x.conf) + off
            end = H[c] if s == 1 else Lo[c]
            piv[s].append((e, max(c, e + 3), float(x.price), (x.price + (x.body if x.kind == "single" else end)) / 2, float(x.atr)))
        tips = {s: np.array([p[0] for p in piv[s]]) for s in piv}

        def add(v, line, s, i, E, S, key):
            if not I.GO <= sim.t[i] < I.END or I.closed_day(sim.t[i]) or s * (E - S) <= 0 or last.get((v, key, s), -1) >= i:
                return
            st, r, g, j = sim.run(i, s, E, S, False)
            last[(v, key, s)] = j
            out.append({"v": v, "sym": sym, "dir": s, "line": line, "fill": f"{sim.t[i]:%Y-%m-%d %H:%M}", "risk": abs(E - S) / E * 100, "st": st, "r": r, "gross": g, "days": (j - i) / 288, "E": E})

        def rtp(v, line, s, j, tip, ftc, at, far, key):
            """Limit at FTC from the close of bar j on."""
            t0 = ix[j] + I.H1
            if not I.GO <= t0 < I.END or s * (C[j] - ftc) <= 0:
                return
            i0, i1 = sim.at(t0), sim.at(t0 + LIFE * I.H1)
            w = np.flatnonzero((sim.l[i0:i1] <= ftc * .9998) if s == 1 else (sim.h[i0:i1] >= ftc * 1.0002))
            n = cnt.setdefault(v, [0, 0])
            n[0] += 1
            n[1] += bool(len(w))
            if len(w):
                S = tip - s * .1 * at
                add(v + "t", line, s, i0 + int(w[0]), ftc, S, key)
                if far is not None:
                    add(v + "f", line, s, i0 + int(w[0]), ftc, min(S, far) if s == 1 else max(S, far), key)

        def three(s, k, n):
            """B: from bar k on, first three candles in a row in direction s whose start is within 3 bars of the extreme so far."""
            for j in range(k + 2, min(k + n, len(h) - 1)):
                if all(s * (C[z] - O[z]) > 0 for z in (j - 2, j - 1, j)):
                    w = Lo[k:j + 1] if s == 1 else -H[k:j + 1]
                    e = k + int(np.argmin(w))
                    if j - 2 - e <= 3 and e <= j - 2:
                        return e, j
            return None

        for s in piv:
            for e, j, tip, ftc, at in piv[s]:
                if j < len(h) - 1 and not (s * ((Lo if s == 1 else H)[e + 1:j + 1] - tip) < 0).any():
                    rtp("NA", tip, s, j, tip, ftc, at, None, e)
        g0, v0 = int(ix.searchsorted(I.GO)), int(np.flatnonzero(~np.isnan(b5))[0])
        for q in reds:
            p, k0, k1 = q["p"], max(q["act"] + 1, g0 - 24 * 60, v0, 1), min(len(h) - 2, (q["ret"] or 10**9) - 1)
            for s in (1, -1):
                far, since, fresh, other = 0.0, k0, False, False
                x, sc, sp = (Lo if s == 1 else H), s * C, s * p
                lo = s * x
                for k in range(k0, k1):
                    if sc[k] < sp - b5[k]:
                        far, since, other = 0.0, k, True
                    elif lo[k] <= sp + b5[k]:
                        far, since = 0.0, k
                    else:
                        far = max(far, (sc[k] - sp - b5[k]) / a[k] if a[k] > 0 else 0)
                    if other and sc[k] > sp + b5[k]:
                        other, fresh = False, True
                    if not (k - since >= 12 and far >= 2 and lo[k + 1] <= sp + b5[k]):
                        continue
                    was, fresh = fresh, False
                    if not was:
                        continue
                    t, near, fa = k + 1, p + s * b5[k], p - s * b5[k]
                    for e, j, tip, ftc, at in piv[s][int(np.searchsorted(tips[s], t)):]:
                        if e > t + 24 or j >= len(h) - 1 or (sc[t:j + 1] < s * fa).any():
                            break
                        if s * (tip - near) > 0 or sc[j] <= sp or (lo[e + 1:j + 1] < s * tip).any():
                            continue
                        rtp("RA", p, s, j, tip, ftc, at, fa, p)
                        break
                    z = three(s, t, 30)
                    if z and not (sc[t:z[1] + 1] < s * fa).any() and sc[z[1]] > sp:
                        e, j = z
                        tip = float(x[e])
                        rtp("RB", p, s, j, tip, (tip + float((H if s == 1 else Lo)[j])) / 2, float(a[e]), fa, p)
        return sym, out, f"trades {len(out)}", cnt
    except Exception:
        return sym, [], "FAILED " + traceback.format_exc()[-500:].replace("\n", " | "), {}


def main():
    I.setup()
    head, tot = False, {}
    with ProcessPoolExecutor(4) as ex:
        for sym, out, note, cnt in ex.map(one, L.FIXED):
            print("RES", sym, note, flush=True)
            for v, (n, m) in cnt.items():
                t = tot.setdefault(v, [0, 0])
                t[0] += n
                t[1] += m
            for r in out:
                if not head:
                    print("CSV," + ",".join(r))
                    head = True
                print("CSV," + ",".join(f"{v:.6g}" if isinstance(v, float) else str(v) for v in r.values()), flush=True)
    for v, (n, m) in tot.items():
        print(f"SET {v} setups {n} returned {m} {m / n:.3f}")


if __name__ == "__main__":
    main()
