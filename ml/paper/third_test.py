"""Read-only: signals on the dashed blue lines (1/3 and 2/3 between two green lines) instead of the red ones, same rules; and a
control with lines at 1/6, 1/2 and 5/6. With the features of the five conditions and the 1h cloud. Printed as CSV."""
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


from ml.paper.ichi_test import ichi  # noqa: E402
from ml.v3 import lines as LNS  # noqa: E402
from ml.v3 import run as RUN  # noqa: E402

FR = (1 / 3, 2 / 3)


def zone_lines(h, green_hour, reds, step_of):
    """Lines at the fractions FR of every room between two neighbouring green lines, from the day the pair is known until it
    changes (point-in-time)."""
    idx, on, out, last = h.index, {}, [], None
    for k in np.flatnonzero(np.r_[True, idx.normalize()[1:] != idx.normalize()[:-1]]):
        g = tuple(green_hour(int(k)))
        if g == last:
            continue
        last = g
        z = sorted(g)
        new = {}
        for lo, hi in zip(z, z[1:]):
            new[(lo, hi)] = on.get((lo, hi)) or [{"p": float(lo + (hi - lo) * q), "act": int(k), "ret": None, "zlo": lo, "zhi": hi, "touches": 0, "born_t": idx[k], "syn": True} for q in FR]
            if (lo, hi) not in on:
                out += new[(lo, hi)]
        for key, ls in on.items():
            if key not in new:
                for x in ls:
                    x["ret"] = int(k)
        on = new
    return [x for x in out if x["ret"] is None or x["ret"] > x["act"]]


def install():
    """Only the zone lines are traded, and only they can be the 'bigger move' of condition 4."""
    LNS.step_lines, RUN.STEP_LINES = zone_lines, True
    run0 = P._run

    def run(sym, h, m5, gh, lines, *a, **k):
        syn = [x for x in lines if x.get("syn")]
        ev, arr, real = [], [], [x for x in lines if not x.get("syn")]

        def brk(C, H, Lo, p, b5, a1h, k0, send):
            out = P._brk(C, H, Lo, p, b5, a1h, k0, send)
            arr[:] = [C, H, Lo]
            if p in ps:
                ev.extend((p, j, s, b5[j], a1h[j]) for j, s in out)
            return out
        ps = {x["p"] for x in syn}
        P.EN.breakouts = brk
        try:
            recs = run0(sym, h, m5, gh, real + syn, *a, **k)
        finally:
            P.EN.breakouts = P._brk
        recs = [r for r in recs if r["line"] in ps]
        return P.annotate(recs, ev, arr, h.index)
    P.EN.run = run


def main():
    global FR
    install()
    rows = []
    for name, fr, loose in (("third", (1 / 3, 2 / 3), False), ("control", (1 / 6, 1 / 2, 5 / 6), False), ("third_new", (1 / 3, 2 / 3), "line")):
        FR = fr
        f = replay(loose)
        f = f[f.fill_t < pd.Timestamp("2026-12-31T17:13Z")]
        print("RES", name, len(f), f"{f.fut.mean():+.3f}", flush=True)
        btc = pd.read_parquet(L.CACHE / "BTCUSDT_5m.parquet").close
        for x in f.to_dict("records"):
            try:
                if pd.isna(x.get("sec_n")):
                    x["sec_n"] = np.nan
                m = pd.read_parquet(L.CACHE / f"{x['base_sym']}_5m.parquet")
                o = feat(x, btc)
                rows.append(o | {"set": name, "cloud": ichi(m, pd.Timestamp(x["fill_t"]), x["E"], int(x["dir"]), "1h")["cloud"]})
            except Exception as e:
                print("RES failed", name, x["base_sym"], type(e).__name__, str(e)[:90])
    d = pd.DataFrame(rows)
    print("CSV," + ",".join(d.columns))
    for r in d.itertuples(index=False):
        print("CSV," + ",".join(f"{v:.6g}" if isinstance(v, float) else str(v) for v in r))


if __name__ == "__main__":
    main()
