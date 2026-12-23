"""Read-only: old against new signal rules on OANDA candles since OANDA_GO_LIVE, broker limits, and charts. No orders."""
import base64
import io

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import ml.fx.agent as A
from ml.daily_nodes import atr
from ml.fx.oanda import Client, oname
import ml.paper.live as PL
from ml.fx import data as FXD

LIVE = pd.Timestamp("2026-12-21T21:00Z")


def main():
    PL.FXD = FXD
    c = Client()
    ins = c.instruments()
    res, charts = {True: [], False: []}, []
    ratio = []
    for sym in A.INSTR:
        A.update_data(c, sym)
        for new in (False, True):
            got = A.analyse(sym, new, True)
            if len(got) == 3 and got[2] is None:
                print("RES FAILED", sym, new)
                continue
            recs, h, m5 = got
            for x in recs:
                x["base_sym"] = sym
            res[new] += recs
            if new:
                a5, a1 = atr(m5).resample("1h").mean(), atr(h).reindex(m5.resample("1h").last().index)
                ratio.append(float((a5 / a1).median()))
                charts += [(x, h) for x in recs]
                i = ins[oname(sym)]
                R = np.median([abs(x["E"] - x["S"]) for x in recs]) if recs else np.nan
                px = float(m5.close.iloc[-1])
                print(f"RES {sym} signals {len(recs)} bars5 from {m5.index[0]:%d %b} R {R:.5g} = {R / px * 100:.2f}% trail {0.7 * R:.5g} min {i['minimumTrailingStopDistance']} "
                      f"margin {float(i['marginRate']):.3f} -> per trade {0.0025 / (R / px) * float(i['marginRate']) * 100:.1f}% of NAV", flush=True)
    print("RES ATR5/ATR1h median", np.round(np.nanmedian(ratio), 3), np.round(np.nanpercentile(ratio, [10, 90]), 3))
    for new in (False, True):
        t = pd.DataFrame(res[new])
        print("RES", "new" if new else "old", len(t), t.status.value_counts().to_dict())
        d = t[t.status.isin(("stop", "trail", "be+0.3", "target"))].copy()
        for k in ("half_i", "exit_px", "stop_fill_1m", "stop_level"):
            if k not in d:
                d[k] = np.nan
        d.loc[d.status == "stop", "exit_px"] = d.S[d.status == "stop"]
        assert d.exit_px.notna().all()
        d["r1"] = PL.fx_recompute(d)
        d = d.sort_values("fill_t")
        d = d[~d.fill_t.map(A.no_trade_now)]
        n = len(d) // 2
        print(f"RES {'new' if new else 'old'} closed {len(d)} win {(d.r1 > 0).mean():.2f} avg {d.r1.mean():+.3f} total {d.r1.sum():+.1f}R halves {d.r1[:n].mean():+.3f} {d.r1[n:].mean():+.3f}")
        w = t[(t.status == "no return yet") & (pd.to_datetime(t.break_t) >= LIVE - pd.Timedelta("1h"))]
        print("RES waiting now, live period:", [(x.base_sym, x.dir, f"{x.E:.6g}", str(x.break_t)[5:16]) for x in w.itertuples()])
    rng = np.random.default_rng(1)
    pick = [charts[i] for i in rng.permutation(len(charts))[:12]]
    f, ax = plt.subplots(4, 3, figsize=(16, 14))
    for a, (x, h) in zip(ax.flat, pick):
        b = x["break_t"]
        k = h.index.get_loc(b)
        q = h.iloc[max(0, k - 130): k + 130]
        up = (q.close >= q.open).map({True: "#1a9c6b", False: "#d2453d"})
        i = range(len(q))
        a.vlines(i, q.low, q.high, color=up, lw=.8)
        a.vlines(i, q[["open", "close"]].min(axis=1), q[["open", "close"]].max(axis=1), color=up, lw=2.2)
        a.axhspan(min(x["E"], x["S"]), max(x["E"], x["S"]), color="#8e5bd0", alpha=.25)
        a.axhline(x["line"], color="red", lw=1)
        a.axvline(q.index.get_loc(b), color="blue", ls=":", lw=.8)
        if x.get("fill_t") is not None and x["fill_t"].floor("h") in q.index:
            a.axvline(q.index.get_loc(x["fill_t"].floor("h")), color="green", ls=":", lw=1)
        a.set_title(f"{x['base_sym']} {'BUY' if x['dir'] == 1 else 'SELL'} {b:%d %b %H:%M} {x['status'][:20]}", fontsize=9)
        a.set_xticks([])
    f.tight_layout()
    o = io.BytesIO()
    f.savefig(o, dpi=75)
    s = base64.b64encode(o.getvalue()).decode()
    for i in range(0, len(s), 4000):
        print(f"PNG,fx,{i // 4000},{s[i:i + 4000]}", flush=True)


if __name__ == "__main__":
    main()
