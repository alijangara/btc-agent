"""Read-only: wait until price leaves the whole range it made around a red line (user, 1 Jan 2027). Fixed before the run.
Range: >= 3 crossings of the line by 1h closes, each <= 72h after the one before. Edges = highest high / lowest low between the first and
the last crossing, at least the agent's band (line +- b). Only what had been seen by then is used.
Exit: first 1h close beyond an edge within 240h after the last crossing (no crossing in between); one trade per range.
X1 next open, stop the other edge | X2 first return to the broken edge (limit, after >= 1 ATR beyond it, valid 240h, off after a 1h close
back across the line), stop the other edge | X3 as X2, stop line -+ b | X4 as X1, stop line -+ b. Whole trade out at 2R, after fees.
blue / brk as in blue_test. Dec 2023 - Nov 2025 picks the best of X1-X4, Dec 2025 - Dec 2026 tests it.
SHIFT: the same on lines moved by a share of the price (nobody's level), as control."""
import traceback
from concurrent.futures import ProcessPoolExecutor

import ml.paper.ideas_test as I

np, pd, EN, L, LN = I.np, I.pd, I.EN, I.L, I.LN
H1 = I.H1


def one(a_):
    sym, shift = a_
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
        dc, dh, dl = d.close.values, d.high.values, d.low.values
        pc = np.r_[dc[0], dc[:-1]]
        da = pd.Series(np.maximum(dh - dl, np.maximum(abs(dh - pc), abs(dl - pc)))).rolling(14).mean().values
        brk = [(0, -999)]
        for j in range(1, len(d)):
            cur = brk[-1]
            if j > 20:
                for p in green[j - 1]:
                    w = .5 * da[j - 1]
                    s = 1 if dc[j] > p + w else -1 if dc[j] < p - w else 0
                    if s and (s * (dc[j - 5:j] - p) < 0).all():
                        cur = (s, j)
            brk.append(cur)

        def add(v, q, p, s, i, E, S, taker, w):
            if i >= len(sim.o) or not I.GO <= sim.t[i] < I.END or I.closed_day(sim.t[i]) or s * (E - S) <= 0 or last.get((v, p, s), -1) >= i:
                return
            st, r, g, j = sim.run(i, s, E, S, taker)
            last[(v, p, s)] = j
            t = sim.t[i]
            k, y = int(ix.searchsorted(t.floor("h"))) - 1, int(d.index.searchsorted(t.normalize())) - 1
            gr = green[y]
            lo, hi = max([x for x in gr if x <= q["p"]], default=np.nan), min([x for x in gr if x > q["p"]], default=np.nan)
            stp = EN.step_of([z["p"] for z in reds if z["act"] <= k and (z["ret"] is None or z["ret"] > k)])
            x = [abs(np.log(q["p"] / (lo + (hi - lo) * f))) / np.log(1 + stp) for f in (1 / 3, 2 / 3)]
            out.append({"shift": shift, "v": v, "sym": sym, "dir": s, "line": p, "fill": f"{t:%Y-%m-%d %H:%M}", "E": E, "S": S, "risk": abs(E - S) / E * 100, "width": w, "st": st, "r": r, "gross": g,
                        "days": (j - i) / 288, "blue": 99.0 if np.isnan(x[0]) else min(x), "brk": int(brk[y][0] == s and y - brk[y][1] <= 30)})

        g0, v0 = int(ix.searchsorted(I.GO)), int(np.flatnonzero(~np.isnan(b5))[0])
        for q in reds:
            p = q["p"] * (1 + shift)
            k0, k1 = max(q["act"] + 1, g0 - 24 * 30, v0 + 1), min(len(h) - 2, (q["ret"] or 10**9) - 1)
            if k1 - k0 < 10:
                continue
            side = np.sign(C[k0 - 1:k1] - p)
            cross = k0 + np.flatnonzero((side[1:] != side[:-1]))
            n = 0  # crossings in the running range
            for z, c in enumerate(cross):
                if z and c - cross[z - 1] <= 72 and n > 0:
                    n += 1
                else:
                    n, first = 1, c
                if n < 3:
                    continue
                end = min(cross[z + 1] if z + 1 < len(cross) else k1, c + 241, k1)
                b = b5[c]
                top, bot = max(H[first:c + 1].max(), p + b), min(Lo[first:c + 1].min(), p - b)
                w = np.flatnonzero((C[c + 1:end] > top) | (C[c + 1:end] < bot))
                if not len(w):
                    continue
                k = c + 1 + int(w[0])
                s = 1 if C[k] > top else -1
                edge, opp, near = (top, bot, p - b) if s == 1 else (bot, top, p + b)
                width, n = (top - bot) / p * 100, 0  # the range is used up
                i = sim.at(ix[k] + H1)
                if i < len(sim.o):
                    E = float(sim.o[i])
                    add("X1", q, p, s, i, E, opp, True, width)
                    add("X4", q, p, s, i, E, near, True, width)
                away = s * ((H if s == 1 else Lo)[k] - edge) >= a[k]
                for j in range(k + 1, min(k + 241, k1)):
                    if away:
                        i0, i1 = sim.at(ix[j]), sim.at(ix[j] + H1)
                        f = np.flatnonzero((sim.l[i0:i1] <= edge * .9998) if s == 1 else (sim.h[i0:i1] >= edge * 1.0002))
                        if len(f):
                            add("X2", q, p, s, i0 + int(f[0]), edge, opp, False, width)
                            add("X3", q, p, s, i0 + int(f[0]), edge, near, False, width)
                            break
                    if s * (C[j] - p) < 0:
                        break
                    away = away or s * ((H if s == 1 else Lo)[j] - edge) >= a[k]
        return sym, out, f"trades {len(out)}"
    except Exception:
        return sym, [], "FAILED " + traceback.format_exc()[-500:].replace("\n", " | ")


def pre_(s):
    I.setup()
    I.load(s, pd.read_csv(L.D.OUTD / "symbols.csv").set_index("sym"))


def main():
    I.setup()
    head = False
    with ProcessPoolExecutor(4) as ex:
        list(ex.map(pre_, L.FIXED))
        for sym, out, note in ex.map(one, [(s, z) for s in L.FIXED for z in (0.0, -.013, .013)]):
            print("RES", sym, note, flush=True)
            for r in out:
                if not head:
                    print("CSV," + ",".join(r))
                    head = True
                print("CSV," + ",".join(f"{v:.6g}" if isinstance(v, float) else str(v) for v in r.values()), flush=True)


if __name__ == "__main__":
    main()
