"""Read-only: Ichimoku (9, 26, 52) on 15m, 1h and 4h just before the entry of every trade since 30 Nov. Printed as CSV."""
import argparse
import os
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

os.environ["PAPER_ALL_COINS"] = "1"  # the monthly list of the time, not the 53 coins
import ml.paper.live as L  # noqa: E402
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


AGG = {"open": "first", "high": "max", "low": "min", "close": "last"}


def ichi(m, tf, E, s, rule):
    """All values signed so that + is in the direction of the trade; only complete candles before the entry."""
    g = m.resample(rule).agg(AGG).dropna()
    g = g[g.index + pd.Timedelta(rule) <= tf]
    mid = lambda n: (g.high.rolling(n).max() + g.low.rolling(n).min()) / 2  # noqa: E731
    te, ki, sb = mid(9), mid(26), mid(52)
    sa = (te + ki) / 2
    top, bot = max(sa.iloc[-26], sb.iloc[-26]), min(sa.iloc[-26], sb.iloc[-26])  # the cloud drawn at the next candle
    tr = pd.concat([g.high - g.low, (g.high - g.close.shift()).abs(), (g.low - g.close.shift()).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14).mean().iloc[-1]
    c = g.close.iloc[-1]
    side = lambda p: s * (1 if p > top else -1 if p < bot else 0)  # noqa: E731
    return dict(cloud=side(E), tk=s * float(np.sign(te.iloc[-1] - ki.iloc[-1])), chikou=s * float(np.sign(c - g.close.iloc[-27])),
                future=s * float(np.sign(sa.iloc[-1] - sb.iloc[-1])), kijun_dist=s * (E - ki.iloc[-1]) / atr,
                edge_dist=s * (E - (top if s == 1 else bot)) / atr, thick=(top - bot) / atr)


def main():
    P.install()
    f = replay(False)
    f = f[f.fill_t < pd.Timestamp("2026-12-31T17:13Z")]
    out = []
    for x in f.to_dict("records"):
        try:
            m = pd.read_parquet(L.CACHE / f"{x['base_sym']}_5m.parquet")
            o = dict(sym=x["base_sym"], dir=int(x["dir"]), fill=str(pd.Timestamp(x["fill_t"]))[:16], line=x["line"])
            for r, n in (("15min", "m15"), ("1h", "h1"), ("4h", "h4")):
                o |= {f"{n}_{k}": v for k, v in ichi(m, pd.Timestamp(x["fill_t"]), x["E"], int(x["dir"]), r).items()}
            out.append(o)
        except Exception as e:
            print("RES failed", x["base_sym"], x["fill_t"], type(e).__name__, str(e)[:90])
    d = pd.DataFrame(out)
    print("CSV," + ",".join(d.columns))
    for r in d.itertuples(index=False):
        print("CSV," + ",".join(f"{v:.6g}" if isinstance(v, float) else str(v) for v in r))


if __name__ == "__main__":
    main()
