"""Read-only: what ends a breakout before the step is reached? now: any touch of the entry; line: a 1h close back across the
line; band: a 1h close beyond the whole band. OANDA candles since OANDA_GO_LIVE, no orders."""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import ml.fx.agent as A
import ml.paper.live as PL
from ml.fx import data as FXD
from ml.fx.oanda import Client

V = {"now": False, "line": "line", "band": True}


def one(s):
    out = []
    for v, q in V.items():
        A.EN.CONF_LOOSE = q
        recs, h, m5 = A.analyse(s, True, True)
        if m5 is None:
            print("RES failed", s, v)
            continue
        out += [x | {"base_sym": s, "v": v, "k": f"{s}|{x['line']:.8g}|{x['dir']}|{x['break_t']}"} for x in recs]
    A.EN.CONF_LOOSE = False
    return out


def show(n, x):
    if len(x):
        m = len(x) // 2
        print(f"RES {n}: {len(x)} win {(x.r1 > 0).mean():.2f} avg {x.r1.mean():+.3f} se {x.r1.std() / len(x) ** .5:.3f} total {x.r1.sum():+.1f}R halves {x.r1[:m].mean():+.3f} {x.r1[m:].mean():+.3f}")


def main():
    PL.FXD = FXD
    c = Client()
    for s in A.INSTR:
        A.update_data(c, s)
    with ProcessPoolExecutor(4) as ex:
        t = pd.DataFrame([x for r in ex.map(one, A.INSTR) for x in r])
    for v in V:
        w = t[(t.v == v) & (t.status == "no return yet") & (pd.to_datetime(t.break_t) >= pd.Timestamp("2026-12-21T20:00Z"))]
        print(f"RES waiting {v}:", [(x.base_sym, x.dir, f"{x.line:.6g}", f"{x.E:.6g}", f"{x.S:.6g}", str(x.break_t)[5:16]) for x in w.itertuples()])
    d = t[t.status.isin(("stop", "trail", "be+0.3", "target"))].copy()
    for k in ("half_i", "exit_px", "stop_fill_1m", "stop_level"):
        if k not in d:
            d[k] = np.nan
    d.loc[d.status == "stop", "exit_px"] = d.S[d.status == "stop"]
    d["r1"] = PL.fx_recompute(d)
    d = d[~d.fill_t.map(A.no_trade_now)].sort_values("fill_t")
    b = d[d.v == "now"]
    for v in V:
        x = d[d.v == v]
        show(v, x)
        if v != "now":
            show(f"   added by {v}", x[~x.k.isin(b.k)])
            show(f"   added by {v}, gold", x[~x.k.isin(b.k) & (x.base_sym == "XAUUSD")])
            show(f"   lost by {v}", b[~b.k.isin(x.k)])


if __name__ == "__main__":
    main()
