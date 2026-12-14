import pandas as pd
from .data import rel_get, TMP
f = rel_get("daily_0.parquet", TMP)
d = pd.read_parquet(f)
print(d.dtypes); print(d.head()); print(d.tail()); print(d.groupby("sym").size().head())
g = d[d.sym == d.sym.iloc[-1]]
print(g.tail(3))
