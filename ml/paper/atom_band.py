"""Read-only: the band the user drew on ATOM 5.286 (4.84 - 5.71, fixed) on every return to it, June 2024 - Aug 2025 (1 Jan 2027).
Return = price was >= 12h and >= 2 ATR(1h) outside the band. Buy from above at 5.71 (stop 4.84), sell from below at 4.84 (stop 5.71),
whole trade out at 2R, one open trade per side. `var` = band 4.3 x the agent's band of that hour instead of the fixed one."""
import ml.paper.ideas_test as I

np, pd, EN = I.np, I.pd, I.EN


def main():
    I.setup()
    sym, p = "ATOMUSDT", 5.286
    m5, h = I.load(sym, pd.read_csv(I.L.D.OUTD / "symbols.csv").set_index("sym"))
    pre, sim, ix = EN.prep(h, m5), I.Sim(m5), h.index
    a, b5, C, H, Lo = pre["a1h"], pre["b5"], h.close.values, h.high.values, h.low.values
    k0, k1 = (int(ix.searchsorted(pd.Timestamp(t, tz="UTC"))) for t in ("2024-06-15", "2025-08-10"))
    print("TR,band,side,fill,entry,stop,target,status,r,end,weekend,best_R")
    for name in ("fixed", "agent", "var"):
        for s in (1, -1):
            far, since, busy = 0.0, k0, -1
            lo, sc = (Lo if s == 1 else -H), s * C
            for k in range(k0, k1):
                w = {"agent": 1, "var": 4.3}.get(name, 0) * b5[k]
                E, S = (5.71, 4.84)[::s] if name == "fixed" else (p + s * w, p - s * w)
                if lo[k] <= s * E:
                    far, since = 0.0, k
                else:
                    far = max(far, (sc[k] - s * E) / a[k])
                if k - since < 12 or far < 2 or lo[k + 1] > s * E:
                    continue
                i0, i1 = sim.at(ix[k + 1]), sim.at(ix[k + 1] + I.H1)
                z = np.flatnonzero((sim.l[i0:i1] <= E * .9998) if s == 1 else (sim.h[i0:i1] >= E * 1.0002))
                if not len(z):
                    continue
                i = i0 + int(z[0])
                if i <= busy:
                    print(f"SKIP,{name},{s},{sim.t[i]:%Y-%m-%d %H:%M}")
                    continue
                st, r, g, j = sim.run(i, s, E, S, False)
                wk = int(I.closed_day(sim.t[i]))
                if not wk:
                    busy = j
                best = ((sim.h[i:j + 1].max() - E) if s == 1 else (E - sim.l[i:j + 1].min())) / abs(E - S)
                print(f"TR,{name},{s},{sim.t[i]:%Y-%m-%d %H:%M},{E:.4g},{S:.4g},{E + 2 * (E - S):.4g},{st},{r:.3f},{sim.t[j]:%Y-%m-%d %H:%M},{wk},{best:.2f}")


if __name__ == "__main__":
    main()
