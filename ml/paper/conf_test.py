"""Read-only: what ends a breakout before the step is reached (touch of the entry / 1h close across the line); crypto replay since 30 Nov, current rules."""
import argparse
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

import ml.paper.live as L

FEES = {}


def replay(frac):
    got, cap0 = {}, L.cap_open
    L.SWITCH = None
    L.chart = L.send = lambda *a, **k: None
    L.write_app_data = lambda *a, **k: None

    def cap(f):
        got["f"] = f.copy()
        return cap0(f)
    L.cap_open = cap
    s, E = pd.Timestamp("2026-11-30T14:00Z"), L.EN
    L.GO_LIVE, L.RN.SIG_START, L.CAP_FROM, E.USE_TARGET, E.ONCE = s, s - pd.Timedelta("1h"), s, False, "dir"
    E.ZONE, E.ZONE_AGE, E.CONF_STEP, E.NEAR_WICK, E.NEAR_LIM = True, 730, True, True, True
    E.BAND_K, E.EST, E.EST_H, E.EST_ATR, L.OUT = 4.0, True, 12, 2.0, Path(f"/tmp/ct{frac}")
    L.OUT.mkdir(parents=True, exist_ok=True)
    for f in Path("data/paper").glob("universe_*.csv"):
        shutil.copy(f, L.OUT)
    E.CONF_LOOSE = frac
    L.cycle(argparse.Namespace(syms="", workers=4))
    f = got["f"]
    f = f[f.status.isin(L.DONE)].copy()
    q = L.recompute(f)
    f["fut"] = q["r1"].values
    f["px"] = np.asarray(q["exit_px_v3"], float)
    f["R"] = (f.E - f.S).abs()
    f["stop"] = f.R / f.E
    f["half"] = f.half_i.notna()
    g = f.dir * (f.px - f.E) / f.R
    f["gross"] = np.where(f.half, .5 + .5 * g, g)
    for k, (m, t) in FEES.items():
        f[k] = f.gross - (m + np.where(f.half, .5 * m + .5 * t, t)) / f.stop
    f["fill_t"], f["exit_t"] = pd.to_datetime(f.fill_t, utc=True), pd.to_datetime(f.exit_t, utc=True)
    L.cap_open = cap0
    return f.sort_values(["fill_t", "key"])


def main():
    r = {}
    for v in (False, "line", True):
        f = r[v] = replay(v)
        d = f.fill_t < pd.Timestamp("2026-12-15", tz="UTC")
        print(f"RES loose {v}: closed {len(f)} win {(f.fut > 0).mean():.2f} avg {f.fut.mean():+.3f}R total {f.fut.sum():+.1f}R | halves {f.fut[d].mean():+.3f} ({d.sum()}) {f.fut[~d].mean():+.3f} ({(~d).sum()})", flush=True)
    a, b = r[False], r["line"]
    for n, x in (("added by line", b[~b.key.isin(a.key)]), ("lost by line", a[~a.key.isin(b.key)]), ("both", a[a.key.isin(b.key)])):
        print(f"RES {n}: {len(x)} win {(x.fut > 0).mean():.2f} avg {x.fut.mean():+.3f}R total {x.fut.sum():+.1f}R")


if __name__ == "__main__":
    main()
