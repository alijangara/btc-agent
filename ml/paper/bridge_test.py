"""Read-only: can what works on the daily green lines (rule C2) be carried over to 1h trading? (user, 1 Jan 2027). Fixed before the run.
Rule C2 on bars of any timeframe TF: close 0.5 ATR(14 bars) beyond a line after 5 closes on its other side, on the right side of the
50-bar average; price goes 1 ATR beyond the edge; then limit at line + 0.5 ATR within 30 bars (off after a close back across the line);
stop 0.5 ATR behind the line; whole trade out at 2R; after fees; no entries on weekends/holidays.
1. T1 T4 T8 T12  red lines, rule on 1h / 4h / 8h / 12h bars          G4 G12  green lines, rule on 4h / 12h bars
2. F1 F4         lines built like the green ones from 1h / 4h bars (10 bars each side, tolerance and spacing x sqrt(TF/24h)), rule on the same bars
3. R0 Rf RBf     1h trades on red lines (pivot_conf, ftc_test); judged only with ctx = 1: last daily break of a green line (<= 30 days) and the
                 50-day average both point in the trade direction
4. Et Ef         C2 on the green lines (daily), but entry only after a 1h pivot (Khakestar) forms at the level within 72h; stop behind
                 the pivot (t) or that / the far edge (f)
Extra columns for T and R rows: near = distance to the nearest green line in % (<= 1.5 counts as "on green"), touch = pivots in the red line.
Variants judged: T4 T8 T12 T1 G4 G12 F1 F4 Et Ef, T4/T8/T12 on green (near <= 1.5), T4/T8/T12 with ctx, R0/Rf/RBf with ctx, same on green.
Search 1 Dec 2023 - 30 Nov 2025 (both years > 0, >= 200 trades); the best one is tested once on Dec 2025 - Dec 2026."""
import traceback
from concurrent.futures import ProcessPoolExecutor

import ml.paper.ftc_test as FT
import ml.paper.ideas_test as I
import ml.paper.pivot_conf as PC
from ml.v3 import khakestar as K

np, pd, EN, L, LN = I.np, I.pd, I.EN, I.L, I.LN


TFS, OWN, STASH = (1, 4, 8, 12), (1, 4), {}  # timeframes of T, of F; what blue_test needs from the last call


def atr(d, n=14):
    c = d.close.shift().fillna(d.close.iloc[0])
    return pd.concat([d.high - d.low, (d.high - c).abs(), (d.low - c).abs()], axis=1).max(axis=1).rolling(n).mean().values


def one(sym):
    try:
        I.setup()
        sy = pd.read_csv(L.D.OUTD / "symbols.csv").set_index("sym")
        m5, h = I.load(sym, sy)
        d = h.resample("1D").agg(L.AGG).dropna().iloc[:-1]
        green = [tuple(x or ()) for x in LN.green_pit(d)[0]]
        dpos = d.index.searchsorted(h.index.normalize(), "left") - 1
        reds = LN.red_pit(h, lambda k: green[dpos[k]] if dpos[k] >= 0 else ())
        sim, out, last, ix = I.Sim(m5), [], {}, h.index
        C, H, Lo = h.close.values, h.high.values, h.low.values

        def add(v, line, s, i, E, S, taker, key, touch=0):
            if i >= len(sim.o) or not I.GO <= sim.t[i] < I.END or I.closed_day(sim.t[i]) or s * (E - S) <= 0 or last.get((v, key, s), -1) >= i:
                return
            st, r, g, j = sim.run(i, s, E, S, taker)
            last[(v, key, s)] = j
            out.append({"v": v, "sym": sym, "dir": s, "line": line, "fill": f"{sim.t[i]:%Y-%m-%d %H:%M}", "risk": abs(E - S) / E * 100, "st": st, "r": r, "gross": g, "days": (j - i) / 288, "touch": touch, "E": E})

        off = int(ix.searchsorted(I.GO - pd.Timedelta("90D")))
        piv = {1: [], -1: []}
        for x in K.find(h.iloc[off:]).itertuples():
            piv[-int(x.side)].append((int(x.bar) + off, int(x.conf) + off, float(x.price), float(x.atr)))
        tips = {s: np.array([p[0] for p in piv[s]]) for s in piv}

        def pivot_entry(p, s, t, near, far, key):
            k = int(ix.searchsorted(t, "right")) - 1  # the 1h bar of the touch
            for e, c, tip, at in piv[s][int(np.searchsorted(tips[s], k)):]:
                if c > min(k + 72, len(h) - 2) or (s * (C[k:c + 1] - far) < 0).any():
                    return
                if s * (tip - near) > 0 or s * (C[c] - p) <= 0:
                    continue
                i = sim.at(ix[c] + I.H1)
                if i < len(sim.o):
                    E, S = float(sim.o[i]), tip - s * .1 * at
                    add("Et", p, s, i, E, S, True, key)
                    add("Ef", p, s, i, E, min(S, far) if s == 1 else max(S, far), True, key)
                return

        def c2(v, b, sets, dt, tol, touches=None, hourly=False):
            bc, bh, bl, at = b.close.values, b.high.values, b.low.values, atr(b)
            ma = b.close.rolling(50).mean().values
            for j in range(max(60, int(b.index.searchsorted(I.GO)) - 40), len(b) - 1):
                w = .5 * at[j - 1]
                for p in sets[j - 1]:
                    s = 1 if bc[j] > p + w else -1 if bc[j] < p - w else 0
                    if s == 0 or s * (bc[j - 1] - p) >= 0 or s * (bc[j] - ma[j]) <= 0 or not (s * (bc[j - 5:j] - p) < 0).all():
                        continue
                    key, away, e = round(np.log(p) / tol), False, p + s * w
                    for n in range(j + 1, min(j + 31, len(b))):
                        if away:
                            i0, i1 = sim.at(b.index[n]), sim.at(b.index[n] + dt)
                            q = np.flatnonzero((sim.l[i0:i1] <= e * .9998) if s == 1 else (sim.h[i0:i1] >= e * 1.0002))
                            if len(q):
                                i = i0 + int(q[0])
                                if hourly:
                                    pivot_entry(p, s, sim.t[i], e, p - s * w, key)
                                else:
                                    add(v, p, s, i, e, p - s * w, False, key, (touches or {}).get(p, 0))
                                break
                        if s * (bc[n] - p) < 0:
                            break
                        away = away or s * ((bh[n] if s == 1 else bl[n]) - e) >= at[j - 1]

        D1 = pd.Timedelta("1D")
        c2("E", d, green, D1, .02, hourly=True)
        c2("C2", d, green, D1, .02)
        touches = {q["p"]: int(q.get("n", q.get("touches", 0)) or 0) for q in reds}
        for tf in TFS:
            dt = pd.Timedelta(hours=tf)
            b = h if tf == 1 else h.resample(f"{tf}h").agg(L.AGG).dropna()
            ke = ix.searchsorted(b.index + dt) - 1
            sets = [() for _ in range(len(b))]
            j0 = max(0, int(b.index.searchsorted(I.GO)) - 100)
            for q in reds:
                a, z = int(np.searchsorted(ke, q["act"])), int(np.searchsorted(ke, q["ret"])) if q["ret"] is not None else len(b)
                for j in range(max(a, j0), z):
                    sets[j] += (q["p"],)
            c2(f"T{tf}", b, sets, dt, .005, touches)
            if tf in (4, 12):
                gp = d.index.searchsorted((b.index + dt).normalize(), "left") - 1  # last day that is complete at the close of the bar
                c2(f"G{tf}", b, [green[x] if x >= 0 else () for x in gp], dt, .02)
            if tf in OWN:
                f, keep = (tf / 24) ** .5, (LN.G_TOL, LN.G_GAP)
                try:
                    LN.G_TOL, LN.G_GAP = keep[0] * f, keep[1] * f
                    bb = b[b.index >= I.GO - pd.Timedelta("365D" if tf == 1 else "1095D")]
                    fs = [tuple(x or ()) for x in LN.green_pit(bb)[0]]
                finally:
                    LN.G_TOL, LN.G_GAP = keep
                c2(f"F{tf}", bb, fs, dt, .02 * f)
        for mod, keep in ((PC, ("R0", "Rf")), (FT, ("RBf",))):
            res = mod.one(sym)
            if "FAILED" in res[2]:
                raise RuntimeError(res[2])
            for r in res[1]:
                if r["v"] in keep:
                    out.append(r | {"touch": touches.get(r["line"], 0)})
        # daily context
        dc, da = d.close.values, atr(d)
        ma, brk = d.close.rolling(50).mean().values, [(0, -999)]
        for j in range(1, len(d)):
            cur = brk[-1]
            if j > 20:
                for p in green[j - 1]:
                    w = .5 * da[j - 1]
                    s = 1 if dc[j] > p + w else -1 if dc[j] < p - w else 0
                    if s and (s * (dc[j - 5:j] - p) < 0).all():
                        cur = (s, j)
            brk.append(cur)
        for r in out:
            j = int(d.index.searchsorted(pd.Timestamp(r["fill"], tz="UTC").normalize())) - 1
            s = r["dir"]
            r["brk"] = int(brk[j][0] == s and j - brk[j][1] <= 30)
            r["ctx"] = int(brk[j][0] == s and j - brk[j][1] <= 30 and s * (dc[j] - ma[j]) > 0)
            r["near"] = min((abs(p / r["line"] - 1) * 100 for p in green[j]), default=99.0)
        STASH.update(green=green, reds=reds, d=d, h=h, m5=m5)
        return sym, out, f"trades {len(out)}"
    except Exception:
        return sym, [], "FAILED " + traceback.format_exc()[-600:].replace("\n", " | ")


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
