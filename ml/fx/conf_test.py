"""Read-only: 80% of one step against a full step on OANDA candles since OANDA_GO_LIVE. No orders."""
import numpy as np
import pandas as pd

import ml.fx.agent as A
import ml.paper.live as PL
from ml.fx import data as FXD
from ml.fx.oanda import Client


def main():
    PL.FXD = FXD
    c, res, r = Client(), {1.0: [], .8: []}, {}
    for sym in A.INSTR:
        A.update_data(c, sym)
        for v in res:
            A.CONF_FRAC = v
            got = A.analyse(sym, True, True)
            if got[2] is None:
                print("RES FAILED", sym, v)
                continue
            for x in got[0]:
                x["base_sym"] = sym
                x["k"] = f"{sym}|{x['line']:.8g}|{x['dir']}|{x['break_t']}"
            res[v] += got[0]
    for v in res:
        t = pd.DataFrame(res[v])
        w = t[(t.status == "no return yet") & (pd.to_datetime(t.break_t) >= pd.Timestamp("2026-12-21T20:00Z"))]
        print(f"RES x{v} signals {len(t)} waiting:", [(x.base_sym, x.dir, f"{x.E:.6g}", f"{x.S:.6g}", str(x.break_t)[5:16]) for x in w.itertuples()])
        d = t[t.status.isin(("stop", "trail", "be+0.3", "target"))].copy()
        for k in ("half_i", "exit_px", "stop_fill_1m", "stop_level"):
            if k not in d:
                d[k] = np.nan
        d.loc[d.status == "stop", "exit_px"] = d.S[d.status == "stop"]
        d["r1"] = PL.fx_recompute(d)
        d = d[~d.fill_t.map(A.no_trade_now)].sort_values("fill_t")
        n = len(d) // 2
        r[v] = d
        print(f"RES x{v} closed {len(d)} win {(d.r1 > 0).mean():.2f} avg {d.r1.mean():+.3f} total {d.r1.sum():+.1f}R halves {d.r1[:n].mean():+.3f} {d.r1[n:].mean():+.3f}")
    a, b = r[1.0], r[.8]
    for n, x in (("only at 80%", b[~b.k.isin(a.k)]), ("only at 100%", a[~a.k.isin(b.k)])):
        print(f"RES {n}: {len(x)} win {(x.r1 > 0).mean():.2f} avg {x.r1.mean():+.3f}R total {x.r1.sum():+.1f}R")


if __name__ == "__main__":
    main()
