"""What-if on the paper account (read-only; the live agent and engine are not changed).
base : as live (band +-8xATR5m = about +-2xATR1h; stop on the far edge)
stop1: same signals and entries; stop 1xATR1h beyond the line instead of 2 (stop distance 3 ATR instead of 4)
band1: whole purple band halved (entry, stop and target edges at 1xATR1h)
Each is run with the live 20-trade cap and without it. Prints tables and CSV rows."""
import argparse
import shutil
from pathlib import Path

import pandas as pd

import ml.paper.live as L

L.SWITCH = None  # study of the rules before 23 Dec 2026

EN, RN = L.EN, L.RN
SIM, RUNV, UPD = EN.simulate, RN.run_version, L.update_cache
FRAC = 1.0
DUMP = {}


def sim(m5, fi, s, E, S, T, a, b):
    return SIM(m5, fi, s, E, E - s * abs(E - S) * FRAC, T, a, b)


def runv(*a, **k):
    out = RUNV(*a, **k)
    for x in out[0]:
        x["S"] = x["E"] - x["dir"] * abs(x["E"] - x["S"]) * FRAC
    return out


def cached(sym, sy):
    return pd.read_parquet(L.CACHE / f"{sym}_5m.parquet"), pd.read_parquet(L.CACHE / f"{sym}_1h.parquet")


def main():
    global FRAC
    EN.simulate, RN.run_version = sim, runv
    L.chart = lambda *a, **k: None
    L.send = lambda *a, **k: None
    L.write_app_data = lambda now, r, *a: DUMP.__setitem__("r", r)
    res = {}
    for name, frac, k, cap in (("base", 1, 8, 20), ("base_nocap", 1, 8, 10**6), ("stop1", .75, 8, 20),
                               ("stop1_nocap", .75, 8, 10**6), ("band1", 1, 4, 20), ("band1_nocap", 1, 4, 10**6)):
        FRAC, EN.BAND_K, L.MAX_OPEN = frac, float(k), cap
        L.OUT = Path("/tmp/st") / name
        L.OUT.mkdir(parents=True, exist_ok=True)
        for f in Path("data/paper").glob("universe_*.csv"):
            shutil.copy(f, L.OUT)
        L.cycle(argparse.Namespace(syms="", workers=4))
        L.update_cache = cached  # freeze the data after the first run
        r = DUMP["r"]
        t = pd.read_csv(L.OUT / "trades.csv")
        res[name] = t
        c = t[t.status != "open"]
        print(f"RES {name}: signals {len(r)} filled {r.fill_t.notna().sum()} taken {len(t)} closed {len(c)} "
              f"open {len(t) - len(c)} fullstop {(c.status == 'stop').sum()} wins {(c.r1 > 0).sum()} "
              f"avg {c.r1.mean():+.3f} tot {c.r1.sum():+.2f} gbp {c.pnl_gbp.sum():+.2f} openR {t.r_open.sum():+.2f} "
              f"exits {c.status.value_counts().to_dict()} recs {r.status.value_counts().to_dict()}", flush=True)
    keep = ["key", "fill_t", "E", "S", "T", "status", "partial_t", "exit_t", "r1", "r_open", "pnl_gbp"]
    for name in ("base", "stop1_nocap", "band1_nocap", "stop1", "band1"):
        for row in res[name][keep].to_csv(index=False).splitlines():
            print(f"CSV,{name},{row}")


if __name__ == "__main__":
    main()
