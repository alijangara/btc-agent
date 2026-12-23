"""Replay 30 Nov 2026 -> now, rules of 23 Dec incl. one return per line: trailing exit vs whole trade closed at
N band widths with a stop that never moves. Read-only."""
import argparse
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

import ml.bt_strategy as B
import ml.paper.live as L

L.SWITCH = None
L.chart = L.send = L.write_app_data = lambda *a, **k: None
sim0, cap0, GOT = B.simulate, L.cap_open, {}


def fixed(n):
    def f(h, i, s, E, S, T, m1, need):
        keep, B.PART_R = B.PART_R, 1e9
        try:
            return sim0(h, i, s, E, S, E + s * n * abs(E - S), m1, need)
        finally:
            B.PART_R = keep
    return f


def cap(f):
    GOT["f"] = f.copy()
    return cap0(f)


L.cap_open = cap


def main():
    s = pd.Timestamp("2026-11-30T14:00Z")
    L.GO_LIVE, L.RN.SIG_START, L.CAP_FROM, L.EN.USE_TARGET, L.EN.ONCE = s, s - pd.Timedelta("1h"), s, False, "dir"
    base = {}
    for k in (4, 8):
        for name, n in (("trailing", None), ("full 2x", 2), ("full 1x", 1), ("full 1.5x", 1.5), ("full 3x", 3)):
            L.EN.BAND_K, L.EN.simulate, L.OUT = float(k), (sim0 if n is None else fixed(n)), Path("/tmp/fxt") / f"{k}{name}"
            L.OUT.mkdir(parents=True, exist_ok=True)
            for f in Path("data/paper").glob("universe_*.csv"):
                shutil.copy(f, L.OUT)
            L.cycle(argparse.Namespace(syms="", workers=4))
            L.update_cache = lambda a, b: (pd.read_parquet(L.CACHE / f"{a}_5m.parquet"),
                                           pd.read_parquet(L.CACHE / f"{a}_1h.parquet"))
            t = pd.read_csv(L.OUT / "trades.csv")
            c = t[t.status != "open"]
            a = GOT["f"].copy()
            o = a.status == "open"
            a.loc[o, "r"] = [L.open_r(x) for _, x in a[o].iterrows()]
            a["r"] = a.r.astype(float)
            a.index = a.sym + a.line.astype(str) + a.dir.astype(str) + a.fill_t.astype(str)
            if n is None:
                base[k] = a
            j = a.join(base[k][["r"]].rename(columns={"r": "r0"}), how="inner")
            z = j.r - j.r0
            u = z.sub(z.mean()).groupby(j.fill_t.dt.strftime("%F")).sum()
            mid = a.fill_t.sort_values().iloc[len(a) // 2]
            w, l_ = c[c.r1 > 0], c[c.r1 <= 0]
            q = c.sort_values("exit_t").pnl_gbp.cumsum()
            print(f"RES K{k} {name:9s} ALL n {len(a)} open {o.sum()} win {(a.r > 0).mean():.2f} avg {a.r.mean():+.3f} tot {a.r.sum():+.1f} "
                  f"h1 {a.r[a.fill_t < mid].mean():+.3f} h2 {a.r[a.fill_t >= mid].mean():+.3f} t {z.sum() / max(np.sqrt((u ** 2).sum()), 1e-9):+.2f} | "
                  f"CAP20 taken {len(t)} closed {len(c)} win {(c.r1 > 0).mean():.3f} avgW {w.pnl_gbp.mean():.1f} avgL {l_.pnl_gbp.mean():.1f} "
                  f"({w.r1.mean():.2f}R/{l_.r1.mean():.2f}R) avg {c.r1.mean():+.3f} gbp {c.pnl_gbp.sum():+.0f} maxdd {(q - q.cummax().clip(lower=0)).min():.0f} "
                  f"openR {t.r_open.sum():+.1f} st {c.status.value_counts().to_dict()}", flush=True)


if __name__ == "__main__":
    main()
