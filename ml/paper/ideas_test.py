"""Read-only: other entries on the same lines, always with target 2R where the WHOLE trade closes and a fixed stop (user, 31 Dec 2026).
Fixed before the run (band = line +- b, b = 4 x ATR5m as in the agent; entries on weekends and holidays are not taken):
A1 breakout: real breakout (1h close beyond the band after price had settled on the other side) -> buy/sell at the next open; stop far edge.
A2 breakout after one step: stop order one step beyond the line, off after a 1h close back across the line; stop at the near edge.
B1 bounce: line whose band was not touched for 12h while price was at least 2 ATR(1h) away -> limit at the near edge; stop far edge.
   The first return after a real breakout is today's method and is reported apart (B1f).
B2 bounce confirmed: after such a touch the first 1h close back outside the band within 12h, no close beyond the far edge before; stop far edge.
C1 green line, daily: close 0.5 daily ATR beyond a green line after 5 closes on its other side, in the direction of the 50-day average ->
   next open; stop 0.5 daily ATR behind the line.
C2 first return: after C1 price goes 1 daily ATR beyond the entry edge, then limit at line + 0.5 ATR within 30 days (off after a daily
   close back across the line); stop 0.5 ATR behind the line.
Search period 1 Dec 2023 - 30 Nov 2025. Best idea (highest average, >= 300 trades) is tested once on 1 Dec 2025 - 30 Dec 2026.
Good = average after fees > 0 in both years and most months > 0."""
import traceback
from concurrent.futures import ProcessPoolExecutor

from ml.paper.year_test import END, EN, GO, L, RN, load, setup  # first: sets the cache folder
import numpy as np
import pandas as pd

from ml.bt_strategy import FEE_LIM, FEE_STOP
from ml.paper.band_test import closed_day
from ml.v3 import lines as LN

H1, D1 = pd.Timedelta("1h"), pd.Timedelta("1D")


class Sim:
    def __init__(self, m5):
        self.t, self.o, self.h, self.l, self.c = m5.index, m5.open.values, m5.high.values, m5.low.values, m5.close.values

    def at(self, t):
        return int(self.t.searchsorted(t))

    def run(self, i, s, E, S, taker):
        """R after fees with target 2R. In one 5m bar the stop counts first; no target in the entry bar; gaps fill at the open."""
        R, n = s * (E - S), len(self.o)
        T, c = E + s * 2 * R, E / R
        for a in range(i, n, 4000):
            b = min(n, a + 4000)
            st = np.flatnonzero((self.l[a:b] <= S) if s == 1 else (self.h[a:b] >= S))
            tg = np.flatnonzero((self.h[a:b] >= T) if s == 1 else (self.l[a:b] <= T))
            if a == i:
                tg = tg[tg > 0]
            x, y = (st[0] if len(st) else 10**9), (tg[0] if len(tg) else 10**9)
            if x == y == 10**9:
                continue
            f1 = FEE_STOP if taker else FEE_LIM
            if x <= y:
                j = a + x
                px = S if j == i else (min(S, self.o[j]) if s == 1 else max(S, self.o[j]))
                return "stop", s * (px - E) / R - c * (f1 + FEE_STOP), s * (px - E) / R, j
            return "target", 2 - c * (f1 + FEE_LIM), 2.0, a + y
        g = s * (self.c[-1] - E) / R
        return "open", g, g, n - 1


def one(sym):
    try:
        setup()
        sy = pd.read_csv(L.D.OUTD / "symbols.csv").set_index("sym")
        m5, h = load(sym, sy)
        d = h.resample("1D").agg(L.AGG).dropna().iloc[:-1]
        sets, _ = LN.green_pit(d)
        dpos = d.index.searchsorted(h.index.normalize(), "left") - 1
        reds = LN.red_pit(h, lambda k: sets[dpos[k]] if dpos[k] >= 0 else ())
        pre, sim, out = EN.prep(h, m5), Sim(m5), []
        a, b5 = pre["a1h"], pre["b5"]
        C, H, Lo, ix = h.close.values, h.high.values, h.low.values, h.index
        last = {}

        def add(v, line, s, i, E, S, taker, key):
            if i >= len(sim.o) or not GO <= sim.t[i] < END or closed_day(sim.t[i]) or s * (E - S) <= 0 or last.get((v, key, s), -1) >= i:
                return
            st, r, g, j = sim.run(i, s, E, S, taker)
            last[(v, key, s)] = j  # one trade per line and side at a time
            out.append({"v": v, "sym": sym, "dir": s, "line": line, "fill": f"{sim.t[i]:%Y-%m-%d %H:%M}", "risk": abs(E - S) / E * 100, "st": st, "r": r, "gross": g, "days": (j - i) / 288})

        g0 = int(ix.searchsorted(GO))
        for q in reds:
            p, k0, k1 = q["p"], max(q["act"] + 1, g0 - 24 * 60, 1), min(len(h) - 2, (q["ret"] or 10**9) - 1)
            if k0 >= k1 or np.isnan(b5[k0]):
                k0 = max(k0, int(np.flatnonzero(~np.isnan(b5))[0]))
            if k0 >= k1:
                continue
            for k, s in EN.breakouts(C, H, Lo, p, b5, a, max(q["act"] - 24 * 90, int(np.flatnonzero(~np.isnan(b5))[0])), k1):
                if k < k0 or k < g0 - 24 * 30:
                    continue
                b = b5[k]
                i = sim.at(ix[k] + H1)
                if i < len(sim.o):
                    add("A1", p, s, i, float(sim.o[i]), p - s * b, True, p)
                act = [x["p"] for x in reds if x["act"] <= k and (x["ret"] is None or x["ret"] > k)]
                stp = EN.step_of(act)
                goal = p * (1 + stp) if s == 1 else p / (1 + stp)
                if s * (goal - p) <= 1.5 * b:
                    continue
                for j in range(k + 1, min(k1, k + 24 * 30)):
                    if s * ((H[j] if s == 1 else Lo[j]) - goal) >= 0:
                        i0, i1 = sim.at(ix[j]), sim.at(ix[j] + H1)
                        w = np.flatnonzero((sim.h[i0:i1] >= goal) if s == 1 else (sim.l[i0:i1] <= goal))
                        if len(w):
                            i = i0 + int(w[0])
                            E = max(goal, sim.o[i]) if s == 1 else min(goal, sim.o[i])
                            add("A2", p, s, i, float(E), p + s * b, True, p)
                        break
                    if s * (C[j] - p) < 0:
                        break
            # bounces
            for s in (1, -1):
                far, since, fresh, k = 0.0, k0, False, k0
                hi, lo = (H, Lo) if s == 1 else (-Lo, -H)
                sc, sp = s * C, s * p
                was_other = False
                while k < k1:
                    if sc[k] < sp - b5[k]:  # closed beyond the far edge: price is on the other side
                        far, since, was_other = 0.0, k, True
                    elif lo[k] <= sp + b5[k]:
                        far, since = 0.0, k
                    else:
                        far = max(far, (sc[k] - sp - b5[k]) / a[k] if a[k] > 0 else 0)
                    if was_other and sc[k] > sp + b5[k]:
                        was_other, fresh = False, True  # came through the line: the next return is today's method
                    if k - since >= 12 and far >= 2:
                        edge = sp + b5[k]
                        if lo[k + 1] <= edge:
                            b, E, S = b5[k], s * edge, p - s * b5[k]
                            i0, i1 = sim.at(ix[k + 1]), sim.at(ix[k + 1] + H1)
                            x = sim.l[i0:i1] if s == 1 else -sim.h[i0:i1]
                            w = np.flatnonzero(x <= edge - abs(edge) * 0.0002)
                            tag = "f" if fresh else ""
                            if len(w):
                                add("B1" + tag, p, s, i0 + int(w[0]), E, S, False, p)
                            for j in range(k + 1, min(k + 13, k1)):
                                if sc[j] < sp - b:
                                    break
                                if sc[j] > edge:
                                    i = sim.at(ix[j] + H1)
                                    if i < len(sim.o):
                                        add("B2" + tag, p, s, i, float(sim.o[i]), S, True, p)
                                    break
                            fresh = False
                    k += 1
        # green lines, daily
        dc, dh, dl = d.close.values, d.high.values, d.low.values
        pc = np.r_[dc[0], dc[:-1]]
        ad = pd.Series(np.maximum(dh - dl, np.maximum(abs(dh - pc), abs(dl - pc)))).rolling(14).mean().values
        for j in range(max(60, int(d.index.searchsorted(GO)) - 40), len(d) - 1):
            ma = dc[j - 49:j + 1].mean()
            for p in sets[j - 1] or ():
                b = .5 * ad[j - 1]
                s = 1 if dc[j] > p + b else -1 if dc[j] < p - b else 0
                if s == 0 or not (s * (dc[j - 5:j] - p) < 0).all() or s * (dc[j] - ma) <= 0:
                    continue
                i, key = sim.at(d.index[j] + D1), round(np.log(p) / .02)
                if i < len(sim.o) and sim.t[i] - d.index[j] < 2 * D1:
                    add("C1", p, s, i, float(sim.o[i]), p - s * b, True, key)
                away = False
                for n in range(j + 1, min(j + 31, len(d))):
                    e = p + s * b
                    if away:
                        i0, i1 = sim.at(d.index[n]), sim.at(d.index[n] + D1)
                        w = np.flatnonzero((sim.l[i0:i1] <= e * .9998) if s == 1 else (sim.h[i0:i1] >= e * 1.0002))
                        if len(w):
                            add("C2", p, s, i0 + int(w[0]), e, p - s * b, False, key)
                            break
                    if s * (dc[n] - p) < 0:
                        break
                    away = away or s * ((dh[n] if s == 1 else dl[n]) - e) >= ad[j - 1]
        return sym, out, f"trades {len(out)}"
    except Exception:
        return sym, [], "FAILED " + traceback.format_exc()[-500:].replace("\n", " | ")


def main():
    setup()
    with ProcessPoolExecutor(4) as ex:
        head = False
        for sym, out, note in ex.map(one, L.FIXED):
            print("RES", sym, note, flush=True)
            for r in out:
                if not head:
                    print("CSV," + ",".join(r))
                    head = True
                print("CSV," + ",".join(f"{v:.6g}" if isinstance(v, float) else str(v) for v in r.values()), flush=True)


if __name__ == "__main__":
    main()
