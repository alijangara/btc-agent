"""Acceptance test (a): the v3 engine with v2's full-period lines, v2 fills and v2 data windows must reproduce the v2
log (data/ml/review_export_*.csv, var=base) row for row: every trade and every skipped signal.
Compares coin, line, side, breakout, fill, entry, stop, target, exit time, status and R. Prints no profit figures.
python -m ml.v3.regress   (sharded)  -> data/ml/v3/out/regress_<k>.csv
"""
import os
import time
from datetime import datetime, timezone

import pandas as pd

from ..bt_strategy import load
from ..history import btc_hourly
from ..zones_bo4h import OUT
from . import engine as EN
from .lines import v2_lines

K = ["line", "dir", "break_t", "fill_t", "E", "S", "T", "exit_t", "status", "r"]


def norm(df):
    d = df.copy()
    for c in K:
        if c not in d:
            d[c] = None
    for c in ["break_t", "fill_t", "exit_t"]:
        d[c] = pd.to_datetime(d[c], utc=True, format="mixed").astype(str)
    for c in ["line", "E", "S", "T", "r"]:
        d[c] = pd.to_numeric(d[c]).round(9)
    d["dir"] = d["dir"].astype(float)
    return d[K].fillna("NA").astype(str).sort_values(K).reset_index(drop=True)


def main():
    k, n = int(os.environ.get("SHARD", 0)), int(os.environ.get("NSHARDS", 1))
    u = pd.read_csv(OUT / "bt_univ_list.csv")
    syms = u[u.ok].sym.tolist()[k::n]
    caps = pd.concat([pd.read_csv(OUT / f"review_caps_{i}.csv") for i in range(6)]).set_index("sym")
    ref = pd.concat([pd.read_csv(OUT / f"review_export_{i}.csv") for i in range(6)])
    ref = ref[ref["var"] == "base"]
    D = OUT / "coin"
    rows = []
    for sym in syms:
        t0 = time.time()
        got = []
        if not (D / f"{sym}_5m.csv.gz").exists():
            c = caps.loc[sym]
            h1 = btc_hourly(datetime(2023, 6, 1, tzinfo=timezone.utc), "1h", sym)
            m5 = btc_hourly(datetime(2023, 9, 20, tzinfo=timezone.utc), "5m", sym)
            got = [D / f"{sym}_1h.csv.gz", D / f"{sym}_5m.csv.gz"]
            h1[["open", "high", "low", "close", "volume"]][:pd.Timestamp(c.h1_end)].to_csv(got[0], compression="gzip")
            m5[["open", "high", "low", "close"]][:pd.Timestamp(c.m5_end)].round(8).to_csv(got[1], compression="gzip")
        h, d = load(sym)
        m5 = pd.read_csv(D / f"{sym}_5m.csv.gz", index_col=0, parse_dates=True)
        h = h[: m5.index[-1]]
        g, reds = v2_lines(h, d)
        recs = EN.run(sym, h, m5, lambda _k: g, reds, mode="v2")
        a, b = norm(pd.DataFrame(recs)), norm(ref[ref.sym == sym])
        same = len(a) == len(b) and bool((a == b).all().all())
        rows.append({"sym": sym, "rows_new": len(a), "rows_v2": len(b), "identical": same,
                     "trades_new": int((a.r != "NA").sum()), "trades_v2": int((b.r != "NA").sum())})
        print(sym, len(a), len(b), same, f"{time.time() - t0:.0f}s", flush=True)
        for f in got:
            f.unlink(missing_ok=True)
    (OUT / "v3" / "out").mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT / "v3" / "out" / f"regress_{k}.csv", index=False)


if __name__ == "__main__":
    main()
