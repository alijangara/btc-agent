"""Read-only: why is there no red line between the two green lines around the price? Pivots there and their best clusters."""
import os

import pandas as pd

import ml.fx.agent as A
from ml.fx.oanda import Client
from ml.v3 import lines as LN


def main():
    s = os.environ["SYM"].split(":")[1]
    A.update_data(Client(), s)
    _, _, inf = A.analyse(s)
    h = pd.read_parquet(A.CACHE / f"{s}_H1.parquet")
    g, P = sorted(inf["greens"]), inf["px"]
    lo, hi = max(x for x in g if x <= P), min([x for x in g if x > P] or [9e9])
    print("RES", s, P, "zone", lo, hi, "tolerance %", LN.R_TOL * 100, "gap %", LN.R_GAP * 100, "green tol %", LN.G_TOL * 100, "green gap %", LN.G_GAP * 100)
    w = h[h.index >= h.index[-1] - LN.RED_WINDOW]
    i = (w.low < hi) & (w.high > lo)
    print("RES hours in the zone", int(i.sum()), "of", len(w), "by month", w.index[i].strftime("%Y-%m").value_counts().sort_index().to_dict())
    pv = [(w.index[a], p, k) for a, p, k in LN.pivots(w, LN.R_N) if a + LN.R_N < len(w) and lo < p < hi]
    print("RES pivots", len(pv), [(f"{t:%m-%d}", round(p), k) for t, p, k in sorted(pv, key=lambda x: x[1])])
    import numpy as np
    px, kd = np.array([p for _, p, _ in pv]), np.array([k for _, _, k in pv])
    for tol in (LN.R_TOL, LN.R_TOL * 1.5, LN.R_TOL * 2, LN.R_TOL * 3):
        c = LN.candidates(px, kd, tol)
        kept = []
        for x in c:
            if x[2] >= 3 and all(abs(x[1] / q - 1) > LN.R_GAP for q in kept):
                kept.append(x[1])
        print(f"RES tolerance {tol * 100:.3f}% (+-{P * tol:.0f} points): most pivots together {max(x[2] for x in c)}, lines {[round(q) for q in sorted(kept)]}")
    import pickle
    c = pickle.loads((A.CACHE / f"{s}_lines.pkl").read_bytes())
    for x in c["v"][2]:
        if lo < x["p"] < hi * 1.01:
            print("RES engine line", {q: (str(h.index[v]) if q in ("act", "ret") and v is not None else v) for q, v in x.items()})
    k = [(sc, round(m, 2), n) for sc, m, n, _, _ in LN.candidates(px, kd, LN.R_TOL) if n >= 3]
    print("RES clusters now", k)
    for x in c["v"][1][-14:]:
        print("RES green", x)
    d = h.resample("1D").agg(A.AGG).dropna()
    print("RES daily pivots in zone", [(f"{d.index[a]:%Y-%m-%d}", round(p), k) for a, p, k in LN.pivots(d, LN.G_N) if lo * .99 < p < hi * 1.01])


if __name__ == "__main__":
    main()
