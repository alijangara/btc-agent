"""Read-only: does the history of a level matter? (user, 1 Jan 2027). Fixed before the run.
Visit: price comes to the band of a red line (+- b) after >= 12h and >= 2 ATR(1h) away from it. It ends "held" when price is 2 ATR back
beyond the near edge, or "broken" when a 1h bar closes beyond the far edge, whichever is first. History of a visit = the visits of the
365 days before it (both sides of the line, also from before the line was drawn) that had already ended.
Trade on every visit: limit at the near edge, stop far edge, whole trade out at 2R, after fees.
Facts: n visits, held share, last result, breaks, days since the last visit, age of the line, pivots in the line, flip = first return
after a break; blue = distance to the dashed blue line in steps (<= 0.1 = overlap).
One line is drawn at random (seed 2027) among those with >= 6 visits, most of them while it overlapped a blue line."""
import random
import traceback
from concurrent.futures import ProcessPoolExecutor

import ml.paper.ideas_test as I

np, pd, EN, L, LN = I.np, I.pd, I.EN, I.L, I.LN
H1, MULT = I.H1, 1.0  # MULT: size of the band against the agent's


def one(sym):
    try:
        I.setup()
        sy = pd.read_csv(L.D.OUTD / "symbols.csv").set_index("sym")
        m5, h = I.load(sym, sy)
        d = h.resample("1D").agg(L.AGG).dropna().iloc[:-1]
        green = [tuple(x or ()) for x in LN.green_pit(d)[0]]
        dpos = d.index.searchsorted(h.index.normalize(), "left") - 1
        reds = LN.red_pit(h, lambda k: green[dpos[k]] if dpos[k] >= 0 else ())
        pre, sim, out, ix = EN.prep(h, m5), I.Sim(m5), [], h.index
        a, b5 = pre["a1h"], MULT * np.where(np.isnan(pre["b5"]), pre["a1h"], pre["b5"])
        C, H, Lo = h.close.values, h.high.values, h.low.values
        g0 = int(ix.searchsorted(I.GO))
        for q in reds:
            p, k1 = q["p"], min(len(h) - 2, (q["ret"] or 10**9) - 1)
            if k1 <= g0:
                continue
            k0, ev = max(30, q["act"] - 8760, g0 - 8760), []
            for s in (1, -1):
                far, since, fresh, other = 0.0, k0, False, False
                lo, sc, sp = (Lo if s == 1 else -H), s * C, s * p
                hi = H if s == 1 else -Lo
                for k in range(k0, k1):
                    b = b5[k]
                    if sc[k] < sp - b:
                        far, since, other = 0.0, k, True
                    elif lo[k] <= sp + b:
                        far, since = 0.0, k
                    else:
                        far = max(far, (sc[k] - sp - b) / a[k] if a[k] > 0 else 0)
                    if other and sc[k] > sp + b:
                        other, fresh = False, True
                    if k - since >= 12 and far >= 2 and lo[k + 1] <= sp + b:
                        end, res = None, None
                        for j in range(k + 1, min(k + 2000, len(h))):
                            if sc[j] < sp - b:
                                end, res = j, 0
                                break
                            if j > k + 1 and hi[j] >= sp + b + 2 * a[k]:
                                end, res = j, 1
                                break
                        ev.append((k + 1, s, b, end, res, fresh))
                        fresh = False
            ev.sort()
            for k, s, b, end, res, fresh in ev:
                t = {"sym": sym, "line": p, "dir": s, "bar": f"{ix[k]:%Y-%m-%d %H:%M}", "res": -1 if res is None else res, "flip": int(fresh), "fill": "", "r": 99.0, "gross": 99.0, "risk": 2 * b / p * 100}
                old = [e for e in ev if e[3] is not None and e[3] < k and k - e[0] <= 8760]
                t |= {"n": len(old), "held": sum(e[4] for e in old), "last": old[-1][4] if old else -1, "since": (k - old[-1][0]) / 24 if old else -1,
                      "same": sum(e[1] == s for e in old), "same_held": sum(e[4] for e in old if e[1] == s),
                      "age": (k - q["act"]) / 24, "touches": q["touches"], "live": int(k > q["act"])}
                g = green[dpos[k]] if dpos[k] >= 0 else ()
                lo_, hi_ = max([v for v in g if v <= p], default=np.nan), min([v for v in g if v > p], default=np.nan)
                st = EN.step_of([z["p"] for z in reds if z["act"] <= k and (z["ret"] is None or z["ret"] > k)]) if k > q["act"] else np.nan
                x = [abs(np.log(p / (lo_ + (hi_ - lo_) * f))) / np.log(1 + st) for f in (1 / 3, 2 / 3)]
                t["blue"] = 99.0 if np.isnan(x[0]) else min(x)
                if k > q["act"] and I.GO <= ix[k] < I.END:
                    E, S = p + s * b, p - s * b
                    i0, i1 = sim.at(ix[k]), sim.at(ix[k] + H1)
                    w = np.flatnonzero((sim.l[i0:i1] <= E * .9998) if s == 1 else (sim.h[i0:i1] >= E * 1.0002))
                    if len(w) and not I.closed_day(sim.t[i0 + int(w[0])]):
                        i = i0 + int(w[0])
                        _, r, g_, _ = sim.run(i, s, E, S, False)
                        t |= {"fill": f"{sim.t[i]:%Y-%m-%d %H:%M}", "r": r, "gross": g_}
                out.append(t)
        return sym, out, f"visits {len(out)}"
    except Exception:
        return sym, [], "FAILED " + traceback.format_exc()[-500:].replace("\n", " | ")


def main():
    I.setup()
    head, lines = False, {}
    with ProcessPoolExecutor(4) as ex:
        for sym, out, note in ex.map(one, L.FIXED):
            print("RES", sym, note, flush=True)
            for r in out:
                if r["live"]:
                    lines.setdefault((sym, r["line"]), []).append(r["blue"] <= .1)
                if r["fill"]:
                    if not head:
                        print("CSV," + ",".join(r))
                        head = True
                    print("CSV," + ",".join(f"{v:.6g}" if isinstance(v, float) else str(v) for v in r.values()), flush=True)
    pool = sorted(k for k, v in lines.items() if len(v) >= 6 and np.mean(v) > .5)
    sym, p = random.Random(2027).choice(pool)
    print(f"PICK {sym} {p:.8g} out of {len(pool)} lines")
    vis = [r for r in one(sym)[1] if r["line"] == p]
    for r in vis:
        print("VIS," + ",".join(f"{v:.6g}" if isinstance(v, float) else str(v) for v in r.values()))
    _, h = I.load(sym)
    a, z = pd.Timestamp(vis[0]["bar"], tz="UTC") - pd.Timedelta("20D"), pd.Timestamp(vis[-1]["bar"], tz="UTC") + pd.Timedelta("20D")
    for t, x in h[(h.index >= a) & (h.index <= z)].resample("12h").agg(L.AGG).dropna().iterrows():
        print(f"BAR,{int(t.timestamp())},{x.open:.8g},{x.high:.8g},{x.low:.8g},{x.close:.8g}")


if __name__ == "__main__":
    main()
