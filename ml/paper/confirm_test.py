"""Read-only: what do the winning trades have in common that the losing ones do not? Features known before the entry (and a few
after it, marked x_), for the account trades and the replay since 30 Nov. Printed as CSV."""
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


def bars(sym, a, b):
    """5m candles with quote volume and taker-buy quote volume."""
    import requests
    out, t = [], int(a.timestamp() * 1000)
    while t < b.timestamp() * 1000:
        k = requests.get("https://data-api.binance.vision/api/v3/klines", params=dict(symbol=sym, interval="5m", startTime=t, endTime=int(b.timestamp() * 1000), limit=1000), timeout=30).json()
        if not k:
            break
        out += k
        t = k[-1][0] + 300000
    d = pd.DataFrame([[r[0], *map(float, (r[1], r[4], r[7], r[10]))] for r in out], columns=["t", "open", "close", "q", "tb"])
    d.index = pd.to_datetime(d.t, unit="ms", utc=True)
    return d


def volume(x):
    s, tf, tb = int(x["dir"]), pd.Timestamp(x["fill_t"]), pd.Timestamp(x["break_t"])
    d = bars(x["base_sym"], tb - pd.Timedelta("7D"), tf)
    d = d[d.index < tf]  # complete candles before the one with the entry
    hq = d.q.resample("1h").sum()
    med = hq[hq.index < tb].median()
    dl = lambda w: float(s * (2 * w.tb.sum() / w.q.sum() - 1)) if len(w) and w.q.sum() > 0 else np.nan  # noqa: E731
    b = d[(d.index >= tb) & (d.index < tb + pd.Timedelta("1h"))]
    p3, p1 = d[d.index >= tf - pd.Timedelta("3h")], d[d.index >= tf - pd.Timedelta("1h")]
    return dict(vol_brk=b.q.sum() / med, vol_pull=p3.q.sum() / 3 / med, vol_pull_brk=p3.q.sum() / 3 / b.q.sum(), tk_brk=dl(b), tk_3h=dl(p3), tk_1h=dl(p1), tk_15m=dl(d.tail(3)))


def candle(x):
    """Same signal, entry at the close of the first 5m/15m candle that turns back in our direction beyond the entry."""
    import ml.paper.band_test as BT
    s, E, S, tf = int(x["dir"]), x["E"], x["S"], pd.Timestamp(x["fill_t"])
    m = L._fetch(x["base_sym"], "1m", tf.floor("15min"))
    m = m[m.index < tf + pd.Timedelta("12D")]
    lo = s * (m.low if s == 1 else m.high).values
    i0 = int(np.flatnonzero((lo <= s * E) & (m.index >= tf))[0]) if ((lo <= s * E) & (m.index >= tf)).any() else int(m.index.searchsorted(tf))
    o = {"c_base": BT.trail(m, s, E, S, i0)[1]}
    for n in (5, 15):
        g = m.resample(f"{n}min").agg(L.AGG).dropna()
        o[f"c{n}"], o[f"c{n}_e"] = 0.0, np.nan
        for t, y in g[g.index >= m.index[i0].floor(f"{n}min")].iterrows():
            j = int(m.index.searchsorted(t + pd.Timedelta(minutes=n)))
            if t > tf + pd.Timedelta("4h") or (lo[i0:j] <= s * S).any() or j >= len(m):
                break
            if s * (y.close - E) > 0 and s * (y.close - y.open) > 0:
                e = float(y.close)
                o[f"c{n}"] = BT.trail(m, s, e, S, j)[1] - e / abs(e - S) * (BT.FEE_STOP - BT.FEE_LIM)
                o[f"c{n}_e"] = s * (e - E) / abs(E - S)
                break
    return o


def main():
    import traceback
    from concurrent.futures import ThreadPoolExecutor
    P.install()
    f = replay(False)
    f = f[f.fill_t < pd.Timestamp("2026-12-31T17:13Z")]
    acct = pd.read_csv("data/paper_archive/2026-12-31/trades.csv")
    kk = lambda d: d.base_sym + "|" + d.dir.astype(int).astype(str) + "|" + pd.to_datetime(d.fill_t, utc=True, format="mixed").dt.strftime("%m-%d %H:%M")  # noqa: E731
    ak = dict(zip(kk(acct), acct.r1))
    f["kk"] = kk(f)
    print("RES account", len(ak), "in the replay", int(f.kk.isin(list(ak)).sum()), "closed trades", len(f))
    px = {}
    for s in L.month_universe("2026-12").sym:
        try:
            px[s] = pd.read_parquet(L.CACHE / f"{s}_5m.parquet").close
        except Exception:
            pass
    C = pd.DataFrame(px).sort_index().ffill()
    btc = C["BTCUSDT"].dropna()

    def one(x):
        try:
            s, tf = int(x["dir"]), pd.Timestamp(x["fill_t"])
            i = int(C.index.searchsorted(tf)) - 1
            o = feat(x, btc) | {"acct": ak.get(x["kk"], np.nan)}
            for h in (1, 4, 24):
                r = (C.values[i] / C.values[i - 12 * h] - 1) * s
                o[f"brd_{h}h"] = float(np.nanmean(r > 0))
            m = pd.read_parquet(L.CACHE / f"{x['base_sym']}_5m.parquet")
            a, b = int(m.index.searchsorted(pd.Timestamp(x["break_t"]) + pd.Timedelta("1h"))), int(m.index.searchsorted(tf))
            w = s * (m.high if s == 1 else m.low).values[a:b]
            hrs = (b - a - int(w.argmax())) / 12 if len(w) else np.nan
            o["pull_h"] = hrs
            o["pull_spd"] = (w.max() - s * x["E"]) / (o["atr_pct"] / 100 * x["E"]) / max(hrs, 1 / 12) if len(w) else np.nan
            return o | volume(x) | candle(x)
        except Exception:
            traceback.print_exc()
            return None
    with ThreadPoolExecutor(6) as ex:
        d = pd.DataFrame([r for r in ex.map(one, f.to_dict("records")) if r])
    print("CSV," + ",".join(d.columns))
    for r in d.itertuples(index=False):
        print("CSV," + ",".join(f"{v:.5g}" if isinstance(v, float) else str(v) for v in r))


if __name__ == "__main__":
    main()
