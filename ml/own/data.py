"""Random moments of one coin: four windows and the reading answers (no profit or loss)."""
import os
import traceback

os.environ.setdefault("SYM", "2021-12-01:2027-01-01")
import ml.paper.ideas_test as I  # noqa: E402
from ml.frozen import first_ret as F  # noqa: E402
from ml.own import views as V  # noqa: E402

np, pd, EN, L, LN = I.np, I.pd, I.EN, I.L, I.LN
H1 = pd.Timedelta("1h")
ST = {"none": 0, "first": 1, "used": 2}


def arr(x):
    return tuple(x[k].values for k in ("open", "high", "low", "close"))


class Coin:
    def __init__(self, sym):
        I.setup()
        EN.EST_H, EN.EST_ATR = 12, 2.0
        self.m5, self.h = I.load(sym, pd.read_csv(L.D.OUTD / "symbols.csv").set_index("sym"))
        h = self.h
        self.d = h.resample("1D").agg(L.AGG).dropna().iloc[:-1]
        self.h4 = h.resample("4h").agg(L.AGG).dropna()
        self.sets, _ = LN.green_pit(self.d)
        self.dpos = self.d.index.searchsorted(h.index.normalize(), "left") - 1
        self.reds = LN.red_pit(h, lambda k: self.sets[self.dpos[k]] if self.dpos[k] >= 0 else ())
        self.pre = EN.prep(h, self.m5)
        self.A = {"d": arr(self.d), "h4": arr(self.h4), "h1": arr(h), "m5": arr(self.m5)}
        self.tr = {}

    def ends(self, k):
        """Number of closed candles of every window at the close of 1h bar k."""
        t = self.h.index[k] + H1
        return {"d": int(self.d.index.searchsorted(t - pd.Timedelta("1D"), "right")), "h4": int(self.h4.index.searchsorted(t - pd.Timedelta("4h"), "right")),
                "h1": k + 1, "m5": int(self.m5.index.searchsorted(t))}

    def windows(self, k, p):
        g = self.sets[self.dpos[k]] if self.dpos[k] >= 0 else ()
        e, out = self.ends(k), {}
        for n, w in V.W.items():
            x = tuple(v[max(0, e[n] - w):e[n]] for v in self.A[n])
            if len(x[0]) < (60 if n == "d" else w):
                return None
            out[n] = V.view(*x, w, g, p, self.pre["b5"][k])
        return out, e

    def ret(self, k, p, s, days):
        C, H, Lo = self.h.close.values, self.h.high.values, self.h.low.values
        b, u = F.state(C, H, Lo, p, self.pre["b5"], self.pre["a1h"], s, max(k - 24 * days, 1), k, .5, p + s * self.pre["b5"][k])
        return ST["none"] if b is None else ST["first"] if u is None else ST["used"]

    def answers(self, k, p, s, e):
        j = self.dpos[k]
        if j not in self.tr:
            self.tr[j] = V.trend(self.A["d"][3][max(0, e["d"] - 360):e["d"]], self.sets[j])[0]
        c1, h4, m = self.A["h1"][3][k - 239:k + 1], tuple(v[e["h4"] - 360:e["h4"]] for v in self.A["h4"]), tuple(v[e["m5"] - 288:e["m5"]] for v in self.A["m5"])
        sp = abs(np.log(h4[3][-1] / h4[3][-19])) / np.mean(np.log(h4[1] / h4[2]))
        ap = np.log(m[3][-1] / m[3][-25]) / max(np.mean(np.log(m[1] / m[2])), 1e-6)
        return [self.tr[j], self.ret(k, p, s, 10), self.ret(k, p, s, 60), np.log1p(V.crossings(c1, p)), np.log1p(sp), np.clip(ap, -15, 15)]


def drills(x, n, rng, before):
    """Trend drills: real candles of a random timeframe and length, made-up green lines, answer by the user's rule."""
    out = []
    for _ in range(n * 3):
        if len(out) == n:
            break
        tf = ("d", "h4", "h1")[rng.integers(3)]
        ix = {"d": x.d, "h4": x.h4, "h1": x.h}[tf].index
        last, m = int(ix.searchsorted(before)), int(rng.integers(150, 361))
        if last <= m + 5:
            continue
        e = int(rng.integers(m, last))
        o, h, l, c = (v[e - m:e] for v in x.A[tf])
        lo, hi = np.log(l.min()), np.log(h.max())
        st = (hi - lo) * rng.uniform(.2, 1.1)
        g = [lo - rng.uniform(0, 1.5) * st]
        while g[-1] < hi + st:
            g.append(g[-1] + st * rng.uniform(.7, 1.5))
        g = np.exp(g)
        t = V.trend(c, g)[0]
        if t:
            p = c[-1] * np.exp((hi - lo) * rng.uniform(-.15, .15))
            out.append((*V.view(o, h, l, c, V.W["d"], g, p, p * (hi - lo) * rng.uniform(.01, .05)), t))
    return [np.stack([v[0] for v in out]), np.stack([v[1] for v in out]), np.array([v[2] for v in out], np.float32)] if out else None


def moments(a):
    sym, n, seed, nd, before = a
    try:
        x = Coin(sym)
        C, b5, ix = x.h.close.values, x.pre["b5"], x.h.index
        lo = max(int(ix.searchsorted(I.GO)), int(np.flatnonzero(~np.isnan(b5))[0]) + 24 * 62)
        hi = int(ix.searchsorted(I.END)) - 1
        rng, P = np.random.default_rng(seed), np.array([q["p"] for q in x.reds])
        act, ret = np.array([q["act"] for q in x.reds]), np.array([q["ret"] or 10**9 for q in x.reds])
        out = []
        for k in np.sort(rng.choice(np.arange(lo, hi), min(n, hi - lo), replace=False)):
            k = int(k)
            m = np.flatnonzero((act <= k) & (ret > k) & (np.abs(C[k] - P) > b5[k]) & (np.abs(C[k] / P - 1) < .12))
            if not len(m):
                continue
            p = float(P[m[np.argmin(np.abs(C[k] - P[m]))]])
            w = x.windows(k, p)
            if w:
                out.append((ix[k].value, *[v for n_ in V.W for v in w[0][n_]], x.answers(k, p, 1 if C[k] > p else -1, w[1])))
        if not out:
            return sym, None, None, "no moments"
        z = list(zip(*out))
        dr = drills(x, nd, rng, before) if nd else None
        return sym, [np.array(z[0])] + [np.stack(v) for v in z[1:-1]] + [np.array(z[-1], np.float32)], dr, f"{len(out)} moments, {len(dr[2]) if dr else 0} drills"
    except Exception:
        return sym, None, None, "FAILED " + traceback.format_exc()[-600:].replace("\n", " | ")
