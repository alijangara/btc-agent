"""Read-only: 1h pivots by Khakestar's definition (ml/v3/khakestar.py) on the 53 coins, last 12 months, and bars for charts."""
from concurrent.futures import ProcessPoolExecutor

import ml.paper.year_test as Y
import numpy as np
import pandas as pd

from ml.swing_levels import pivots
from ml.v3 import khakestar as K


def one(sym):
    Y.setup()
    _, h = Y.load(sym, pd.read_csv(Y.L.D.OUTD / "symbols.csv").set_index("sym"))
    h = h[h.index >= h.index[-1] - pd.Timedelta("370D")]
    p = K.with_higher(h, K.find(h))
    t = K.find(h, all_turns=True)
    f, bad = K.find(h), 0
    for n in (1500, 4000, 7001):  # no repainting
        q, w = K.find(h.iloc[:n]), f[f.conf < n]
        bad += len(q) != len(w) or not np.array_equal(q[["bar", "conf", "price"]].values, w[["bar", "conf", "price"]].values)
    ours = {(int(k), float(v)) for i, v, k in pivots(h, 24)}
    mine = {(int(x.side), float(x.price)) for x in p.itertuples()}
    days = (h.index[-1] - h.index[0]).days
    d = (p.conf - p.bar)
    row = [sym, len(p) / days * 7, len(t) / days * 7, d.median(), d.quantile(.9), p.leg_atr.median(), p.zone_atr.median(), (p.kind == "single").mean(),
           p.higher.mean(), len(ours) / days * 7, len(ours & mine) / max(1, len(ours)), bad]
    return row, h.tail(24 * 20 + 60) if sym in ("BTCUSDT", "ETHUSDT", "SOLUSDT") else None


def main():
    Y.setup()
    print("PIV,sym,per_week,turns_week,delay_med,delay_p90,leg,zone,single,also4h,ours_week,ours_found,repaint")
    with ProcessPoolExecutor(4) as ex:
        for r, b in ex.map(one, Y.L.FIXED):
            print("PIV," + ",".join(f"{v:.4g}" if not isinstance(v, str) else v for v in r), flush=True)
            if b is not None:
                for t, x in b.iterrows():
                    print(f"BAR,{r[0]},{int(t.timestamp())},{x.open:.8g},{x.high:.8g},{x.low:.8g},{x.close:.8g}")


if __name__ == "__main__":
    main()
