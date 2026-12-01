"""Do v9 node trades do better when taken in the direction of the 108 average?

For each v9 trade, deviation = log(close / MA) of the last CLOSED 1h candle before the fill
(no look-ahead). MA = SMA108 or MID108 (Ichimoku-style midline), on 1h and 4h.
aligned = long above the MA or short below it. Also split by |deviation| strength
(thresholds from the selection period <= 2022 only).
python -m ml.ma_align
"""
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from btc_agent.config import DATA_DIR

OUT = DATA_DIR / "ml"
SPLIT = pd.Timestamp("2023-01-01", tz="UTC")


def tstat(x):
    x = np.asarray(x, float)
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))) if len(x) > 2 else np.nan


def devs(h):
    agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
    out = {}
    for tf, df, step in (("1h", h, "1h"), ("4h", h.resample("4h").agg(agg).dropna(), "4h")):
        sma = df.close.rolling(108).mean()
        mid = (df.high.rolling(108).max() + df.low.rolling(108).min()) / 2
        for kind, base in (("SMA108", sma), ("MID108", mid)):
            s = np.log(df.close / base)
            s.index = s.index + pd.Timedelta(step)      # known at candle close
            out[f"{kind}_{tf}"] = s.dropna()
    return out


def main():
    from .history import btc_hourly
    h = btc_hourly(datetime(2017, 8, 17, tzinfo=timezone.utc), "1h")
    t = pd.read_csv(OUT / "zones_v9_trades.csv.gz", parse_dates=["fill_time"])
    t = t.sort_values("fill_time").reset_index(drop=True)
    D = devs(h)
    for k, s in D.items():
        m = pd.merge_asof(t[["fill_time"]], s.rename(k).to_frame(), left_on="fill_time",
                          right_index=True, direction="backward")
        t[k] = m[k].values
    t["period"] = np.where(t.fill_time < SPLIT, "sel", "conf")
    rows = []
    for k in D:
        d = t.dropna(subset=[k])
        aligned = np.sign(d[k]) == d["dir"]
        absd = d[k].abs()
        thr = absd[d.period == "sel"].quantile(0.8)
        d = d.assign(grp=np.where(aligned, "with", "against"),
                     strong=np.where(absd >= thr, "far", "near"))
        for (entry, mgmt), g in d.groupby(["entry", "mgmt"]):
            for per in ("sel", "conf"):
                gp = g[g.period == per]
                row = {"ma": k, "entry": entry, "mgmt": mgmt, "period": per,
                       "far_thr_pct": round((np.exp(thr) - 1) * 100, 1)}
                for grp in ("with", "against"):
                    x = gp[gp.grp == grp].r
                    row[f"{grp}_n"], row[f"{grp}_R"] = len(x), round(x.mean(), 3)
                    row[f"{grp}_t"] = round(tstat(x), 1)
                    for st in ("far", "near"):
                        y = gp[(gp.grp == grp) & (gp.strong == st)].r
                        row[f"{grp}_{st}_n"], row[f"{grp}_{st}_R"] = len(y), round(y.mean(), 3) if len(y) else None
                rows.append(row)
    res = pd.DataFrame(rows)
    (OUT / "ma_align.json").write_text(json.dumps(rows, indent=1, default=str))
    lines = ["# v9 nodes vs 108 average direction", "",
             "R per trade after costs. with = long above MA / short below. far = top 20% |deviation| (sel-period threshold).", ""]
    cols = ["ma", "entry", "mgmt", "period", "with_n", "with_R", "with_t", "against_n", "against_R", "against_t",
            "with_far_R", "with_near_R", "against_far_R", "against_near_R", "far_thr_pct"]
    sub = res[cols]
    lines.append("| " + " | ".join(cols) + " |")
    lines.append("|" + "---|" * len(cols))
    for _, r in sub.iterrows():
        lines.append("| " + " | ".join(str(v) for v in r.values) + " |")
    (OUT / "ma_align.md").write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
