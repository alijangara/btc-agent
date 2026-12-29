"""Read-only: signals on step lines (empty areas) since OANDA_GO_LIVE, against the real red lines and against the same step
lines moved by half a step. No orders."""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import ml.fx.agent as A
import ml.paper.live as PL
from ml.fx import data as FXD
from ml.fx.oanda import Client
from ml.v3 import lines as LN
from ml.v3 import run as RN


def one(s):
    out, fill = [], LN.fill_gap
    RN.STEP_LINES = True
    for v in ("step", "moved"):
        LN.fill_gap = fill if v == "step" else (lambda a, b, x, y, st: [q * (1 + st) ** .5 for q in fill(a, b, x, y, st) if q * (1 + st) ** .5 < b])
        recs, h, m5 = A.analyse(s, True, True)
        if m5 is None:
            print("RES failed", s)
            continue
        syn = {round(x["p"], 9) for x in RN.LAST_SYN}
        for x in recs:
            isyn = round(x["line"], 9) in syn
            if v == "step" or isyn:
                out.append(x | {"base_sym": s, "kind": v if isyn else "real"})
        if s in ("NAS100USD", "XAUUSD") and v == "step":
            print("RES", s, "step lines now", [round(x["p"], 1) for x in RN.LAST_SYN if x["ret"] is None and abs(x["p"] / m5.close.iloc[-1] - 1) < .06])
    LN.fill_gap = fill
    return out


def main():
    PL.FXD = FXD
    c = Client()
    for s in A.INSTR:
        A.update_data(c, s)
    print("RES data loaded", flush=True)
    with ProcessPoolExecutor(4) as ex:
        t = pd.DataFrame([x for r in ex.map(one, A.INSTR) for x in r])
    print("RES signals", t.groupby("kind").status.value_counts().to_dict())
    d = t[t.status.isin(("stop", "trail", "be+0.3", "target"))].copy()
    for k in ("half_i", "exit_px", "stop_fill_1m", "stop_level"):
        if k not in d:
            d[k] = np.nan
    d.loc[d.status == "stop", "exit_px"] = d.S[d.status == "stop"]
    d["r1"] = PL.fx_recompute(d)
    d = d[~d.fill_t.map(A.no_trade_now)].sort_values("fill_t")
    g = lambda s: "gold" if s == "XAUUSD" else "indices" if s in FXD.INDICES else "forex"  # noqa: E731
    d["grp"] = d.base_sym.map(g)
    mid = d.fill_t.quantile(.5)
    print("RES period", d.fill_t.min(), d.fill_t.max())
    for k, x in d.groupby("kind"):
        a, b = x.r1[x.fill_t < mid], x.r1[x.fill_t >= mid]
        print(f"RES {k}: {len(x)} win {(x.r1 > 0).mean():.2f} avg {x.r1.mean():+.3f} se {x.r1.std() / len(x) ** .5:.3f} total {x.r1.sum():+.1f}R halves {a.mean():+.3f} ({len(a)}) {b.mean():+.3f} ({len(b)})")
        for q, y in x.groupby("grp"):
            print(f"RES    {k} {q}: {len(y)} win {(y.r1 > 0).mean():.2f} avg {y.r1.mean():+.3f} total {y.r1.sum():+.1f}R")
    y = d[(d.kind != "moved") & d.base_sym.isin(FXD.INDICES)]
    print("RES by index", y.groupby(["base_sym", "kind"]).r1.agg(["size", "mean", "sum"]).round(2).to_dict("index"))


if __name__ == "__main__":
    main()
