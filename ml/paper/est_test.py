"""Real-breakout rule (EN.EST): replay 30 Nov 2026 -> now, and charts of the waiting orders it drops / keeps. Read-only."""
import argparse
import base64
import io
import shutil
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

import ml.paper.live as L

L.SWITCH = None
L.chart = L.send = lambda *a, **k: None
GOT, cap0 = {}, L.cap_open


def grab(*a, **k):
    for x in a:
        if isinstance(x, pd.DataFrame) and "status" in x and "conf_t" in x and (x.status == "no return yet").any():
            GOT["r"] = x


def cap(f):
    GOT["f"] = f.copy()
    return cap0(f)


L.write_app_data, L.cap_open = grab, cap


def sheet(q, name):
    q = q.head(12)
    if not len(q):
        return
    fig, ax = plt.subplots((len(q) + 2) // 3, 3, figsize=(16, 3.6 * ((len(q) + 2) // 3)), squeeze=False)
    for a in ax.flat[len(q):]:
        a.axis("off")
    for a, x in zip(ax.flat, q.itertuples()):
        h = pd.read_parquet(L.CACHE / f"{x.sym}_1h.parquet")
        b = pd.Timestamp(x.break_t)
        h = h[h.index >= b - pd.Timedelta(days=6)]
        h = h[h.index <= b + pd.Timedelta(days=6)]
        i = range(len(h))
        up = h.close >= h.open
        a.vlines(i, h.low, h.high, color=up.map({True: "#1a9c6b", False: "#d2453d"}), lw=.8)
        a.vlines(i, h[["open", "close"]].min(axis=1), h[["open", "close"]].max(axis=1), color=up.map({True: "#1a9c6b", False: "#d2453d"}), lw=2.4)
        a.axhspan(min(x.E, x.S), max(x.E, x.S), color="#8e5bd0", alpha=.25)
        a.axhline(x.line, color="red", lw=1)
        a.axvline(h.index.get_indexer([b])[0], color="blue", lw=.8, ls=":")
        a.set_title(f"{x.sym} {'BUY' if x.dir == 1 else 'SELL'} {b:%d %b %H:%M} {x.status[:22]}", fontsize=9)
        a.set_xticks([])
    fig.tight_layout()
    o = io.BytesIO()
    fig.savefig(o, dpi=75)
    plt.close(fig)
    b = base64.b64encode(o.getvalue()).decode()
    for i in range(0, len(b), 4000):
        print(f"PNG,{name},{i // 4000},{b[i:i + 4000]}", flush=True)


def main():
    s = pd.Timestamp("2026-11-30T14:00Z")
    L.GO_LIVE, L.RN.SIG_START, L.CAP_FROM, L.EN.USE_TARGET, L.EN.ONCE = s, s - pd.Timedelta("1h"), s, False, "dir"
    live = pd.Timestamp("2026-12-16T14:00Z")
    kk = lambda q: q.sym + "|" + q.line.astype(str) + "|" + q.dir.astype(str) + "|" + q.break_t.astype(str)  # noqa: E731
    for k in (4,):
        old = None
        for name, L.EN.ZONE, L.EN.ZONE_OUT in (("now", False, .3), ("zone 30%", True, .3), ("zone 0%", True, 0.), ("one-sided only", True, 99.)):
            est, eh, ea, L.EN.CONF_STEP, L.EN.NEAR_WICK, L.EN.NEAR_LIM = True, 12, 2., True, True, True
            L.EN.BAND_K, L.EN.EST, L.EN.EST_H, L.EN.EST_ATR, L.OUT = float(k), est, eh, ea, Path("/tmp/et") / f"{k}{name.replace(" ", "")}"
            shutil.rmtree(L.OUT, ignore_errors=True)
            L.OUT.mkdir(parents=True, exist_ok=True)
            for f in Path("data/paper").glob("universe_*.csv"):
                shutil.copy(f, L.OUT)
            L.cycle(argparse.Namespace(syms="", workers=4))
            L.update_cache = lambda a, b: (pd.read_parquet(L.CACHE / f"{a}_5m.parquet"),
                                           pd.read_parquet(L.CACHE / f"{a}_1h.parquet"))
            t = pd.read_csv(L.OUT / "trades.csv")
            c = t[t.status != "open"]
            a = GOT["f"]
            a = a[a.status.isin(L.DONE)].sort_values("fill_t")
            r = GOT["r"].copy()
            r["break_t"] = pd.to_datetime(r.break_t, utc=True)
            q = r[(r.status == "no return yet") & (r.break_t >= live)]
            n = len(a) // 2
            print(f"RES K{k} {name:7s} all closed {len(a)} avg {a.r.mean():+.3f} (h1 {a.r[:n].mean():+.3f} h2 {a.r[n:].mean():+.3f}) win {(a.r > 0).mean():.2f} | "
                  f"cap20 closed {len(c)} win {(c.r1 > 0).mean():.2f} avg {c.r1.mean():+.3f} gbp {c.pnl_gbp.sum():+.0f} | "
                  f"zone ends {r.status.astype(str).str.startswith('zone').sum()} (one side {(r.status == 'zone: no green line on one side').sum()}) queue {sorted(q.sym + q.dir.map({1: '+', -1: '-'}))}", flush=True)
            if old is None:
                old = q
            elif name == "zone 30%" and k == 4:
                sheet(old[~kk(old).isin(kk(q))], "dropped")
                sheet(q, "kept")
                f = r[r.status.isin(L.DONE + ("open",))].sort_values("break_t")
                sheet(f.sample(min(12, len(f)), random_state=1), "sample")


if __name__ == "__main__":
    main()
