"""Replay 30 Nov 2026 -> now: old rules vs the rules of 23 Dec (half band, no final target). Read-only."""
import argparse
import shutil
from pathlib import Path

import pandas as pd

import ml.paper.live as L

L.SWITCH = None
L.chart = L.send = L.write_app_data = lambda *a, **k: None


def main():
    s = pd.Timestamp("2026-11-30T14:00Z")
    L.GO_LIVE, L.RN.SIG_START, L.CAP_FROM = s, s - pd.Timedelta("1h"), s
    for name, k, tgt, cap in (("old", 8, True, 20), ("old_nocap", 8, True, 10**6), ("new", 4, False, 20),
                              ("new_nocap", 4, False, 10**6), ("half_with_target", 4, True, 20), ("oldband_notarget", 8, False, 20)):
        L.EN.BAND_K, L.EN.USE_TARGET, L.MAX_OPEN, L.OUT = float(k), tgt, cap, Path("/tmp/rt") / name
        L.OUT.mkdir(parents=True, exist_ok=True)
        for f in Path("data/paper").glob("universe_*.csv"):
            shutil.copy(f, L.OUT)
        L.cycle(argparse.Namespace(syms="", workers=4))
        L.update_cache = lambda a, b: (pd.read_parquet(L.CACHE / f"{a}_5m.parquet"),
                                       pd.read_parquet(L.CACHE / f"{a}_1h.parquet"))
        t = pd.read_csv(L.OUT / "trades.csv")
        c = t[t.status != "open"]
        v = t.r1.where(t.status != "open", t.r_open)
        w = v.groupby(t.fill_t.str[:10]).sum()
        print(f"RES {name}: taken {len(t)} closed {len(c)} win {(c.r1 > 0).mean():.2f} stop {(c.status == 'stop').sum()} "
              f"avg {c.r1.mean():+.3f} tot {c.r1.sum():+.1f} gbp {c.pnl_gbp.sum():+.0f} inclopen {v.sum():+.1f} "
              f"days+ {(w > 0).sum()}/{len(w)} avgwin {c.r1[c.r1 > 0].mean():.2f}", flush=True)


if __name__ == "__main__":
    main()
