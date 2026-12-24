"""Read-only: coins whose current price has no green line above or below."""
import pickle

import pandas as pd

import ml.paper.live as L

out = {"no line below": [], "no line above": [], "no lines": []}
n = 0
for s in L.month_universe("2026-12").sym:
    try:
        g = sorted(pickle.load(open(L.CACHE / f"{s}_lines.pkl", "rb"))["v"][0][-1])
        h = pd.read_parquet(L.CACHE / f"{s}_1h.parquet")
    except Exception as e:
        print("skip", s, e)
        continue
    n += 1
    px = float(h.close.iloc[-1])
    k = None if g and g[0] < px < g[-1] else "no lines" if not g else "no line below" if px <= g[0] else "no line above"
    if k:
        out[k].append((s[:-4], round((h.index[-1] - h.index[0]).days / 365, 1)))
print("RES coins", n, {k: len(v) for k, v in out.items()})
for k, v in out.items():
    y = pd.Series([a for _, a in v], dtype=float)
    print("RES", k, "years of data: median", y.median(), "under 2 years:", int((y < 2).sum()), v)

young = [x for k in out for x in out[k] if x[1] < 2]
print("RES left out now (one side open and under 2 years):", len(young), young)
