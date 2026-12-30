"""Read-only: the last 10 secondary signals (ml.v3.parent), one per coin, printed for charts; crypto replay since 30 Nov, current rules."""
import argparse
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

import ml.paper.live as L
from ml.v3 import parent as P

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
    print("RES columns ok", "sec_n" in f)
    z = f[(f.base_sym == "ARBUSDT") & (f.break_t.astype(str) >= "2026-12-20")] if "sec_n" in f else f[:0]
    for x in z.itertuples():
        print("RES ARB", x.line, x.dir, x.break_t, x.fill_t, x.status, "parent", x.sec_p, x.sec_t, x.sec_n)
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
    import json
    P.install()
    f = replay(False)
    f = f[f.sec_n <= 3].sort_values("fill_t", ascending=False).drop_duplicates("base_sym").head(10)
    for x in f.itertuples():
        m = pd.read_parquet(L.CACHE / f"{x.base_sym}_5m.parquet")
        h = m.resample("1h").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
        a, b = pd.Timestamp(x.sec_t) - pd.Timedelta("48h"), pd.Timestamp(x.exit_t) + pd.Timedelta("18h")
        h = h[(h.index >= a) & (h.index <= b)]
        half = m.index[int(x.half_i)].isoformat() if x.half else None
        o = {k: str(getattr(x, k)) for k in ("base_sym", "status", "break_t", "conf_t", "fill_t", "exit_t", "sec_t", "sec_r")}
        o |= {k: float(getattr(x, k)) for k in ("dir", "line", "E", "S", "fut", "px", "sec_p", "sec_e", "sec_n")} | {"half": half}
        o["h"] = [[int(t.timestamp()), *(float(f"{v:.7g}") for v in r)] for t, r in zip(h.index, h.values)]
        print("CHART " + json.dumps(o, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    main()
