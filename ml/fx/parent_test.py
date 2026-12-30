"""Read-only: primary against secondary signals (ml.v3.parent) on OANDA candles since OANDA_GO_LIVE. No orders."""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import ml.fx.agent as A
import ml.paper.live as PL
from ml.fx import data as FXD
from ml.fx.oanda import Client
from ml.v3 import parent as P


def one(s):
    P.install()
    recs, h, m5 = A.analyse(s, True, True)
    P.EN.run = P._run
    if m5 is None:
        print("RES failed", s)
        return []
    return [x | {"base_sym": s} for x in recs]


def main():
    PL.FXD = FXD
    c = Client()
    for s in A.INSTR:
        A.update_data(c, s)
    with ProcessPoolExecutor(4) as ex:
        t = pd.DataFrame([x for r in ex.map(one, A.INSTR) for x in r])
    d = t[t.status.isin(("stop", "trail", "be+0.3", "target"))].copy()
    for k in ("half_i", "exit_px", "stop_fill_1m", "stop_level"):
        if k not in d:
            d[k] = np.nan
    d.loc[d.status == "stop", "exit_px"] = d.S[d.status == "stop"]
    d["r1"] = PL.fx_recompute(d)
    d = d[~d.fill_t.map(A.no_trade_now)].sort_values("fill_t")
    P.report(d, name="fx ")
    P.report(d[d.base_sym == "XAUUSD"], name="gold ")


if __name__ == "__main__":
    main()
