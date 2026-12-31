"""Read-only backtest (user, 31 Dec 2026): band width 60%, moved towards the price in steps (entry at line + e x half band, stop
1.2 half bands behind it), whole trade closed at today's target 1 price (fr) or at 2R (gr). Printed as CSV."""
import argparse
import os
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

os.environ["PAPER_ALL_COINS"] = "1"  # the monthly list of the time, not the 53 coins
import ml.paper.live as L  # noqa: E402
from ml.v3 import parent as P
from ml.paper import band_test as BT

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


def feat(x, btc):
    m = pd.read_parquet(L.CACHE / f"{x['base_sym']}_5m.parquet")
    h = m.resample("1h").agg(L.AGG).dropna()
    s, E, R, p = int(x["dir"]), x["E"], abs(x["E"] - x["S"]), x["line"]
    tf, tb, tc = (pd.Timestamp(x[k]) for k in ("fill_t", "break_t", "conf_t"))
    i, j = int(m.index.searchsorted(tf)), int(m.index.searchsorted(tb + pd.Timedelta("1h")))
    k = int(h.index.searchsorted(tf.floor("h")))  # hours before k are complete
    C, H, Lo = h.close.values, h.high.values, h.low.values
    a = float(np.mean(np.maximum(H[k - 14:k] - Lo[k - 14:k], np.abs(C[k - 14:k] - C[k - 15:k - 1]))))
    c5 = m.close.values
    ch = lambda n: s * (c5[i - 1] / c5[max(0, i - 1 - n * 12)] - 1) * 100  # noqa: E731
    bi = int(btc.index.searchsorted(tf))
    bc = lambda n: s * (btc.values[bi - 1] / btc.values[bi - 1 - n * 12] - 1) * 100  # noqa: E731
    w = m.iloc[j:i]
    far = float((s * ((w.high if s == 1 else w.low) - E)).max()) / R if len(w) else 0
    g, r = sorted(x["greens"] or []), sorted(x["reds"] or [])
    lo, hi = max([v for v in g if v <= p], default=np.nan), min([v for v in g if v > p], default=np.nan)
    pos = (p - lo) / (hi - lo)
    ahead = [s * (v - E) / R for v in set(r + g) if s * (v - E) > 0 and abs(v / p - 1) > 1e-4]
    side = np.sign(C[k - 720:k] - p)
    mid = (H[k - 108:k].max() + Lo[k - 108:k].min()) / 2
    bk = int(h.index.searchsorted(tb))
    o = dict(sym=x["base_sym"], dir=s, line=p, fill=str(tf)[:16], r=x["fut"], half=int(x["half"]), status=x["status"], stop_pct=R / E * 100, atr_pct=a / E * 100,
             wait_h=(tf - tb).total_seconds() / 3600 - 1, conf_h=(tc - tb).total_seconds() / 3600, far_R=far, coin_24h=ch(24), coin_3d=ch(72), coin_7d=ch(168), coin_1h=ch(1), coin_4h=ch(4),
             btc_1h=bc(1), btc_4h=bc(4), btc_24h=bc(24), btc_3d=bc(72), btc_7d=bc(168), room_R=min(ahead, default=np.nan), zone_pos=pos if s == 1 else 1 - pos,
             third=min(abs(pos - 1 / 3), abs(pos - 2 / 3)), crosses=int((np.diff(side[side != 0]) != 0).sum()), mid108=s * (E - mid) / a, step=float(x["step"]) * 100,
             brk_body=s * (C[bk] - h.open.values[bk]) / a, sec=float(x["sec_n"]), hour=tf.hour, wd=tf.dayofweek)
    n = m.iloc[i:i + 12 * 24 * 5]
    e = int(m.index.searchsorted(pd.Timestamp(x["exit_t"])))
    q = m.iloc[i:e + 1]
    fav = s * ((q.high if s == 1 else q.low) - E) / R
    adv = -s * ((q.low if s == 1 else q.high) - E) / R
    t1 = np.flatnonzero(fav.values >= 1)
    o |= dict(x_mfe=fav.max(), x_mae_before=float(adv.values[:t1[0] + 1].max()) if len(t1) else np.nan, x_t1_h=t1[0] / 12 if len(t1) else np.nan, x_dur_h=(e - i) / 12)
    return o


from ml.paper.ichi_test import ichi  # noqa: E402


def variants(x, m):
    s, line, b = int(x["dir"]), float(x["line"]), abs(x["E"] - x["S"]) / 2
    fill, brk = pd.Timestamp(x["fill_t"]), pd.Timestamp(x["break_t"])
    h = m.resample("1h").agg(L.AGG).dropna()
    c = h.close.shift()
    a = pd.concat([h.high - h.low, (h.high - c).abs(), (h.low - c).abs()], axis=1).max(axis=1).rolling(14).mean()[brk]
    m = m[m.index >= fill]
    lo, hi = (m.low.values, m.high.values) if s == 1 else (-m.high.values, -m.low.values)
    T, o = line + s * 3 * b, {}
    A = BT.trail(m, s, float(x["E"]), float(x["S"]), 0)
    o |= {"ts100": A[0], "tr100": A[1]}
    for e in (.6, .65, .7, .75, .8, .85, .9, .95, 1.0):
        k, E, S = f"{e * 100:.0f}", line + s * b * e, line + s * b * (e - 1.2)
        w = np.flatnonzero(lo <= s * E - abs(E) * 0.0002) if e < 1 else np.array([0])
        i = int(w[0]) if len(w) else None
        if i is not None and e < 1:
            near = np.flatnonzero(lo[:i] <= s * E + .5 * a)
            if len(near) and (hi[near[0] + 1:i] >= s * E + 1.5 * a).any() or BT.closed_day(m.index[i]):
                i = None
        if i is None:
            o |= {f"fs{k}": "none", f"fr{k}": 0.0, f"gs{k}": "none", f"gr{k}": 0.0}
            continue
        F, G = BT.full(m, s, E, S, T, i), BT.full(m, s, E, S, E + s * 2.4 * b, i)
        o |= {f"fs{k}": F[0], f"fr{k}": F[1], f"gs{k}": G[0], f"gr{k}": G[1]}
    return o


from ml.paper.ichi_test import ichi  # noqa: E402


def variants(x, m):
    s, line, b = int(x["dir"]), float(x["line"]), abs(x["E"] - x["S"]) / 2
    fill, brk = pd.Timestamp(x["fill_t"]), pd.Timestamp(x["break_t"])
    h = m.resample("1h").agg(L.AGG).dropna()
    c = h.close.shift()
    a = pd.concat([h.high - h.low, (h.high - c).abs(), (h.low - c).abs()], axis=1).max(axis=1).rolling(14).mean()[brk]
    m = m[m.index >= fill]
    lo, hi = (m.low.values, m.high.values) if s == 1 else (-m.high.values, -m.low.values)
    T, o = line + s * 3 * b, {}
    for f in (1.0, .8, .6):
        k, E, S = f"{f * 100:.0f}", line + s * b * f, line - s * b * f
        w = np.flatnonzero(lo <= s * E - abs(E) * 0.0002) if f < 1 else np.array([0])
        i = int(w[0]) if len(w) else None
        if i is not None and f < 1:
            near = np.flatnonzero(lo[:i] <= s * E + .5 * a)
            if len(near) and (hi[near[0] + 1:i] >= s * E + 1.5 * a).any() or BT.closed_day(m.index[i]):
                i = None
        if i is None:
            o |= {f"fs{k}": "none", f"fr{k}": 0.0, f"ts{k}": "none", f"tr{k}": 0.0, f"ft{k}": None}
            continue
        A, B = BT.full(m, s, E, S, T, i), BT.trail(m, s, E, S, i)
        o |= {f"fs{k}": A[0], f"fr{k}": A[1], f"ts{k}": B[0], f"tr{k}": B[1], f"ft{k}": m.index[i]}
    return o


def main():
    P.install()
    rows = []
    for name, loose in (("old", False), ("now", "line")):
        f = replay(loose)
        f = f[f.fill_t < pd.Timestamp("2026-12-31T17:13Z")]
        print("RES", name, len(f), f"{f.fut.mean():+.3f}", flush=True)
        btc = pd.read_parquet(L.CACHE / "BTCUSDT_5m.parquet").close
        for x in f.to_dict("records"):
            try:
                m = pd.read_parquet(L.CACHE / f"{x['base_sym']}_5m.parquet")
                g, p = sorted(x["greens"] or []), x["line"]
                lo, hi = max([v for v in g if v <= p], default=np.nan), min([v for v in g if v > p], default=np.nan)
                t = [lo + (hi - lo) / 3, lo + 2 * (hi - lo) / 3]
                s, v = int(x["dir"]), variants(x, m)
                o = feat(x, btc) | v | {"set": name, "cloud": ichi(m, pd.Timestamp(x["fill_t"]), x["E"], s, "1h")["cloud"],
                                        "near": min(abs(np.log(p / q)) for q in t) / np.log(1 + float(x["step"])), "in53": x["base_sym"] in L.FIXED}
                rows.append(o)
            except Exception as e:
                print("RES failed", name, x["base_sym"], type(e).__name__, str(e)[:90])
    d = pd.DataFrame(rows)
    print("CSV," + ",".join(d.columns))
    for r in d.itertuples(index=False):
        print("CSV," + ",".join(f"{v:.6g}" if isinstance(v, float) else str(v) for v in r))


if __name__ == "__main__":
    main()
