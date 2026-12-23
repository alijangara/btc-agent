"""Same entries, different exits: which exit improves average win against average loss? Read-only."""
import argparse
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

import ml.paper.live as L
from ml.bt_strategy import FEE_LIM, FEE_STOP

L.SWITCH = None
L.chart = L.send = L.write_app_data = lambda *a, **k: None
# name: (partial at R, fraction closed there, stop moves to, trail distance, use final target, stop size)
V = {"old rules": (1, .5, .3, .7, True, 1), "no final target": (1, .5, .3, .7, False, 1),
     "no half-close, trail .7": (1, 0, .3, .7, False, 1), "no half-close, trail 1": (1, 0, 0, 1, False, 1),
     "half at 1R, trail 1": (1, .5, 0, 1, False, 1), "close quarter at 1R": (1, .25, .3, .7, False, 1),
     "all at 1R": (1, 1, 0, 1, False, 1), "all at 1.5R": (1.5, 1, 0, 1, False, 1), "all at 2R": (2, 1, 0, 1, False, 1),
     "half at 1.5R, trail 1": (1.5, .5, .5, 1, False, 1),
     "stop at line (half), 1R/.5/.7": (1, .5, .3, .7, False, .5), "stop at line, all at 2R": (2, 1, 0, 1, False, .5)}


def sim(H, Lo, C, s, E, S, T, v):
    p, f, be, tr, use_t, k = v
    R = abs(E - S) * k
    hi, lo = (s * (H - E) / R, s * (Lo - E) / R)
    fav, adv = (hi, lo) if s == 1 else (lo, hi)
    t = s * (T - E) / R if use_t and np.isfinite(T) else np.inf
    c = E / R
    stop, half, best = -1.0, False, 0.0
    if adv[0] <= -1:
        return -1 - (FEE_LIM + FEE_STOP) * c, True
    for i in range(1, len(fav)):
        g = f if half else 0
        if adv[i] <= stop:
            return g * p + (1 - g) * stop - c * (FEE_LIM + g * FEE_LIM + (1 - g) * FEE_STOP), True
        if not half and t <= fav[i] and fav[i] < p:
            return t - 2 * FEE_LIM * c, True
        if not half and fav[i] >= p:
            half, stop, best = True, be, p
            if f == 1:
                return p - 2 * FEE_LIM * c, True
        if half:
            best = max(best, fav[i])
            if fav[i] >= t:
                return f * p + (1 - f) * t - 2 * FEE_LIM * c, True
            stop = max(stop, best - tr)
    g = f if half else 0
    return g * p + (1 - g) * s * (C[-1] - E) / R - 2 * FEE_LIM * c, False


def main():
    s = pd.Timestamp("2026-11-30T14:00Z")
    L.GO_LIVE, L.RN.SIG_START, L.CAP_FROM, L.MAX_OPEN, L.EN.USE_TARGET = s, s - pd.Timedelta("1h"), s, 10**6, True
    live = pd.read_csv("data/paper/trades.csv")
    live["id"] = live.base_sym + live.fill_t.str[:16] + live.dir.astype(str)
    lid = set(live.id[live.status != "open"])
    for k in (8, 4):
        L.EN.BAND_K, L.OUT = float(k), Path("/tmp/mt") / str(k)
        L.OUT.mkdir(parents=True, exist_ok=True)
        for f in Path("data/paper").glob("universe_*.csv"):
            shutil.copy(f, L.OUT)
        L.cycle(argparse.Namespace(syms="", workers=4))
        L.update_cache = lambda a, b: (pd.read_parquet(L.CACHE / f"{a}_5m.parquet"),
                                       pd.read_parquet(L.CACHE / f"{a}_1h.parquet"))
        t = pd.read_csv(L.OUT / "trades.csv")
        files = {f.name[:-11]: f for f in L.CACHE.glob("*_5m.parquet")}
        rows, miss = [], 0
        for b, g in t.groupby("base_sym"):
            f = files.get(b) or files.get(b + "USDT")
            if f is None:
                miss += len(g)
                continue
            m = pd.read_parquet(f)
            for x in g.itertuples():
                q = m[m.index >= pd.Timestamp(x.fill_t)]
                if not len(q):
                    miss += 1
                    continue
                a = (q.high.values, q.low.values, q.close.values, int(x.dir), x.E, x.S, float(x.T))
                eng = x.r1 if x.status != "open" else x.r_open
                rows.append({"d": x.fill_t[:10], "eng": eng, "live": b + x.fill_t[:16] + str(x.dir) in lid,
                             **{n: sim(*a, v)[0] for n, v in V.items()}})
        D = pd.DataFrame(rows)
        print(f"RES band {k}: n {len(D)} missing {miss} | engine mean {D.eng.mean():+.3f} vs sim {D['old rules'].mean():+.3f} "
              f"maxdiff {(D.eng - D['old rules']).abs().quantile(.95):.3f} live matched {D.live.sum()}/{len(lid)}")
        mid = sorted(D.d)[len(D) // 2]
        for sub, X in (("all", D), ("live", D[D.live])):
            if len(X) < 10:
                continue
            for n in V:
                r = X[n]
                z = r - X["old rules"]
                u = z.sub(z.mean()).groupby(X.d).sum()
                tt = z.sum() / max(np.sqrt((u ** 2).sum()), 1e-9)
                w, l_ = r[r > 0], r[r <= 0]
                print(f"RES {k} {sub} | {n:30s} win {len(w) / len(r):.2f} avgW {w.mean():.2f} avgL {l_.mean():.2f} "
                      f"mean {r.mean():+.3f} tot {r.sum():+.1f} | half1 {r[X.d < mid].mean():+.3f} half2 {r[X.d >= mid].mean():+.3f} t {tt:+.2f}", flush=True)


if __name__ == "__main__":
    main()
