"""Replay 30 Nov 2026 -> now with the "one return per line" rule in several versions. Read-only."""
import argparse
import shutil
from pathlib import Path

import pandas as pd

import ml.paper.live as L

L.SWITCH = None
L.chart = L.send = lambda *a, **k: None
GOT = {}


def grab(*a, **k):
    for x in list(a) + list(k.values()):
        if isinstance(x, pd.DataFrame) and "status" in x and (x.status == "no return yet").any():
            GOT["r"] = x


L.write_app_data = grab
cap0 = L.cap_open


def cap(f):
    GOT["f"] = f.copy()
    return cap0(f)


L.cap_open = cap


def main():
    s = pd.Timestamp("2026-11-30T14:00Z")
    L.GO_LIVE, L.RN.SIG_START, L.CAP_FROM, L.EN.USE_TARGET = s, s - pd.Timedelta("1h"), s, False
    pend = {}
    for k in (4, 8):
        for name, mode, z in (("off", "", 0), ("touch only", "dir", 0), ("zone 0.5", "dir", .5), ("zone 1.0", "dir", 1.0),
                              ("zone 0.5, both dirs", "any", .5)):
            L.EN.BAND_K, L.EN.ONCE, L.EN.ONCE_ZONE, L.OUT = float(k), mode, z, Path("/tmp/ot") / f"{k}{name}"
            L.OUT.mkdir(parents=True, exist_ok=True)
            for f in Path("data/paper").glob("universe_*.csv"):
                shutil.copy(f, L.OUT)
            L.cycle(argparse.Namespace(syms="", workers=4))
            L.update_cache = lambda a, b: (pd.read_parquet(L.CACHE / f"{a}_5m.parquet"),
                                           pd.read_parquet(L.CACHE / f"{a}_1h.parquet"))
            t = pd.read_csv(L.OUT / "trades.csv")
            c = t[t.status != "open"]
            a = GOT["f"]
            a = a[a.status.isin(L.DONE)]
            r = GOT["r"]
            q = r[r.status == "no return yet"]
            key = set(q.sym + "|" + q.line.astype(str) + "|" + q.dir.astype(str))
            pend[(k, name)] = key
            gone = pend[(k, "off")] - key
            vc = r.status.astype(str).value_counts()
            print(f"RES K{k} {name:20s} all closed {len(a)} avg {a.r.mean():+.3f} win {(a.r > 0).mean():.2f} | cap20 taken {len(t)} "
                  f"closed {len(c)} win {(c.r1 > 0).mean():.2f} avg {c.r1.mean():+.3f} gbp {c.pnl_gbp.sum():+.0f} | queue {len(key)} "
                  f"removed {len(gone)} | used {vc.get('line already used', 0)} near {vc.filter(like='turned').sum()} "
                  f"doge {r[(r.sym == 'DOGEUSDT') & (r.line == 0.04765)][['break_t', 'dir', 'status']].astype(str).values.tolist()}", flush=True)


if __name__ == "__main__":
    main()
