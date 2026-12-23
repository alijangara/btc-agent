"""v3 results (step 6/7): recompute exits with 1-minute stop fills, costs, funding; pass/fail; all report tables.
python -m ml.v3.post   -> data/ml/v3/out/report/*.csv and the exports trades_v3.csv, skipped_signals_v3.csv,
                          weekly_R_v3.csv, monthly_R_v3.csv
"""
import glob
import json
from pathlib import Path

import numpy as np
import pandas as pd

from ..bt_strategy import FEE_LIM, FEE_STOP, PART_FRAC, PART_R

OUT = Path("data/ml/v3/out")
import os
import sys
TAG = sys.argv[sys.argv.index("--tag") + 1] if "--tag" in sys.argv else os.environ.get("POST_TAG", "full")
REP = OUT / ("report" if TAG == "full" else f"report_{TAG}")
DONE = ("stop", "trail", "be+0.3", "target", "delisted close")
STOPS = ("stop", "trail", "be+0.3")
P1, P2 = pd.Timestamp("2023-10-01", tz="UTC"), pd.Timestamp("2025-07-01", tz="UTC")
FUND = 0.0001  # per 8 hours, shorts (assumption)


def load(name, tag=None):
    tag = tag or TAG
    fs = sorted(glob.glob(str(OUT / f"{name}_{tag}_*.parquet")))
    return pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True) if fs else pd.DataFrame()


def nw_t(x, lags=4):
    x = np.asarray(x, float)
    T = len(x)
    if T < 3:
        return np.nan
    e = x - x.mean()
    g = [e[j:] @ e[:T - j] / T for j in range(lags + 1)]
    v = g[0] + 2 * sum((1 - j / (lags + 1)) * g[j] for j in range(1, lags + 1))
    return x.mean() / np.sqrt(v / T) if v > 0 else np.nan


def tt(r):
    r = pd.Series(r).dropna()
    return r.mean() / r.std(ddof=1) * np.sqrt(len(r)) if len(r) > 2 else np.nan


def recompute(t):
    """R at single and double costs with 1-minute stop fills; funding on shorts."""
    t = t.copy()
    s = t.dir.astype(int)
    E, S = t.E.astype(float), t.S.astype(float)
    R = (E - S).abs()
    half = t.half_i.notna()
    px = t.exit_px.astype(float).copy()
    stopx = t.status.isin(STOPS)
    lvl = pd.to_numeric(t.get("stop_level"), errors="coerce")
    fill1 = pd.to_numeric(t.get("stop_fill_1m"), errors="coerce")
    px = np.where(stopx & fill1.notna(), fill1, np.where(stopx, lvl, px))
    t["exit_px_v3"] = px
    t["stop_slip_R"] = np.where(stopx & fill1.notna(), s * (lvl - fill1) / R, np.nan)
    t["no_1m"] = stopx & fill1.isna()
    gross = np.where(half, PART_FRAC * PART_R + (1 - PART_FRAC) * s * (px - E) / R, s * (px - E) / R)
    stop_exit = stopx | t.status.isin(("delisted close", "closed by user"))
    ex_fee = np.where(stop_exit, FEE_STOP, FEE_LIM)
    cost = FEE_LIM * E / R + np.where(half, PART_FRAC * FEE_LIM + (1 - PART_FRAC) * ex_fee, ex_fee) * E / R
    ft = pd.to_datetime(t.fill_t, utc=True, format="mixed")
    et = pd.to_datetime(t.exit_t, utc=True, format="mixed")
    pt = pd.to_datetime(t.get("partial_t"), utc=True, format="mixed", errors="coerce")
    hrs_full = np.where(half, (pt - ft).dt.total_seconds() / 3600, (et - ft).dt.total_seconds() / 3600)
    hrs_half = np.where(half, (et - pt).dt.total_seconds() / 3600, 0.0)
    fund = np.where(s == -1, FUND * (np.nan_to_num(hrs_full) + 0.5 * np.nan_to_num(hrs_half)) / 8 * E / R, 0.0)
    t["gross_R"], t["cost_R"], t["fund_R"] = gross, cost, fund
    t["r1"] = gross - cost - fund
    t["r2"] = gross - 2 * cost - fund
    t["fill_t"], t["exit_t"] = ft, et
    return t


def block(t, col):
    r = t[col]
    if not len(t):
        return {"trades": 0}
    w = t.set_index("fill_t")[col].resample("W-MON", label="left", closed="left").sum()
    return {"trades": len(t), "win_rate": round((r > 0).mean(), 4), "avg_R": round(r.mean(), 4),
            "t_trade": round(tt(r), 2), "t_weekly_NW4": round(nw_t(w.values), 2), "total_R": round(r.sum(), 2)}


def summary(t, label):
    rows = []
    for side, g in (("long", t[t.dir == 1]), ("short", t[t.dir == -1]), ("both", t)):
        for cost, col in (("single", "r1"), ("double", "r2")):
            rows.append({"set": label, "side": side, "costs": cost, **block(g, col)})
    return rows


def periods(t):
    return {"2021-01..2023-09": t[t.fill_t < P1], "2023-10..2025-06": t[(t.fill_t >= P1) & (t.fill_t < P2)],
            "2025-07..end": t[t.fill_t >= P2]}


def dd(r):
    c = np.cumsum(r)
    return float((np.maximum.accumulate(np.r_[0, c]) - np.r_[0, c]).max()) if len(r) else 0.0


def cap5(t, col):
    t = t.sort_values("fill_t")
    open_ex, keep = [], []
    for i, row in t.iterrows():
        open_ex = [e for e in open_ex if e > row.fill_t]
        if len(open_ex) < 5:
            keep.append(i)
            open_ex.append(row.exit_t)
    return t.loc[keep]


def main():
    REP.mkdir(parents=True, exist_ok=True)
    u = pd.read_csv(OUT / "universe.csv")
    top = set(zip(u[u["rank"] <= 20].month, u[u["rank"] <= 20].inst))
    res = {}
    allsum, per, yrs, conc, tgt, exits, split, capr, slip = [], [], [], [], [], [], [], [], []
    for v in ("primary", "secondary"):
        rec = load(f"v3_rec_{v}")
        if not len(rec):
            continue
        rec["fill_t_"] = pd.to_datetime(rec.fill_t, utc=True, format="mixed", errors="coerce")
        tr = rec[rec.status.isin(DONE)].copy()
        if "partial_t" not in tr:
            tr["partial_t"] = None
        t = recompute(tr)
        t["month"] = t.fill_t.dt.strftime("%Y-%m")
        t["top20"] = [(m, s) in top for m, s in zip(t.month, t.sym)]
        t["open_zone"] = (t.zlo.astype(float) <= 0) | np.isinf(t.zhi.astype(float))
        t["target_type"] = np.where(t.open_zone, "open-ended zone", t.T_src.fillna("none"))
        res[v] = t
        allsum += summary(t, v)
        for pn, g in periods(t).items():
            for side, gg in (("long", g[g.dir == 1]), ("short", g[g.dir == -1]), ("both", g)):
                for cost, col in (("single", "r1"), ("double", "r2")):
                    per.append({"version": v, "period": pn, "side": side, "costs": cost, **block(gg, col)})
        for y, g in t.groupby(t.fill_t.dt.year):
            for side, gg in (("long", g[g.dir == 1]), ("short", g[g.dir == -1]), ("both", g)):
                yrs.append({"version": v, "year": y, "side": side, **block(gg, "r2")})
        for side, g in (("long", t[t.dir == 1]), ("short", t[t.dir == -1]), ("both", t)):
            m = g.set_index("fill_t").r2.resample("MS").sum()
            tot = m.sum()
            best = m.sort_values(ascending=False)
            conc.append({"version": v, "side": side, "total_R_double": round(tot, 2),
                         "best_month": str(best.index[0].date()) if len(best) else None,
                         "best_month_share": round(best.iloc[0] / tot, 4) if tot > 0 else None,
                         "best3_share": round(best.iloc[:3].sum() / tot, 4) if tot > 0 else None,
                         "max_drawdown_R_double": round(dd(g.sort_values("exit_t").r2.values), 2),
                         "losing_months": int((m < 0).sum()), "months": len(m)})
            exits.append({"version": v, "side": side, **g.status.value_counts().to_dict()})
            for tg, gg in g.groupby("target_type"):
                tgt.append({"version": v, "side": side, "target_type": tg, **block(gg, "r2")})
            for tp, gg in g.groupby("top20"):
                split.append({"version": v, "side": side, "top20_by_volume": tp, **block(gg, "r2")})
            c = cap5(g, "r2")
            cm = c.set_index("fill_t").r2.resample("MS").sum()
            capr.append({"version": v, "side": side, "trades_taken": len(c), "of": len(g),
                         "R_per_month_double": round(cm.mean(), 3), "avg_R_double": round(c.r2.mean(), 4),
                         "max_drawdown_R_double": round(dd(c.sort_values("exit_t").r2.values), 2)})
            sl = g[g.stop_slip_R.notna()]
            slip.append({"version": v, "side": side, "stop_exits": int(g.status.isin(STOPS).sum()),
                         "with_1m_fill": len(sl), "without_1m": int(g.no_1m.sum()),
                         "avg_slip_R": round(sl.stop_slip_R.mean(), 4) if len(sl) else None,
                         "median_slip_R": round(sl.stop_slip_R.median(), 4) if len(sl) else None})
        res[v + "_open"] = int((rec.status == "open").sum())
    # pass / fail (primary, long-only, double costs)
    p = res["primary"]
    L = p[p.dir == 1]
    w = L.set_index("fill_t").r2.resample("W-MON", label="left", closed="left").sum()
    a1 = L[L.fill_t < P1].r2.mean()
    a2 = L[L.fill_t >= P1].r2.mean()
    crit = {"long_trades": len(L), "avg_R_double": round(L.r2.mean(), 4), "weekly_NW4_t_double": round(nw_t(w.values), 3),
            "avg_2021_01_2023_09": round(a1, 4), "n_2021_01_2023_09": int((L.fill_t < P1).sum()),
            "avg_2023_10_end": round(a2, 4), "n_2023_10_end": int((L.fill_t >= P1).sum())}
    crit["pass"] = bool(crit["avg_R_double"] >= 0.08 and crit["weekly_NW4_t_double"] >= 2 and a1 > 0 and a2 > 0)
    json.dump(crit, open(REP / "decision.json", "w"), indent=1)
    for name, rows in (("summary", allsum), ("periods", per), ("years", yrs), ("concentration", conc),
                       ("exits", exits), ("target_type", tgt), ("top20_split", split), ("cap5", capr),
                       ("stop_slippage", slip)):
        pd.DataFrame(rows).to_csv(REP / f"{name}.csv", index=False)
    # exports
    for v in ("primary", "secondary"):
        t = res.get(v)
        if t is None:
            continue
        t.to_csv(REP / f"trades_v3_{v}.csv", index=False)
        for side, g in (("long", t[t.dir == 1]), ("short", t[t.dir == -1])):
            pass
        wk = pd.concat({f"{side}_{c}": (t[t.dir == sd] if sd else t).set_index("fill_t")[c].resample(
            "W-MON", label="left", closed="left").sum() for side, sd in (("long", 1), ("short", -1), ("both", 0))
            for c in ("r1", "r2")}, axis=1).fillna(0)
        wk.index = wk.index.date
        wk.index.name = "week_start_monday"
        wk.round(4).to_csv(REP / f"weekly_R_v3_{v}.csv")
        mo = pd.concat({f"{side}_{c}": (t[t.dir == sd] if sd else t).set_index("fill_t")[c].resample("MS").sum()
                        for side, sd in (("long", 1), ("short", -1), ("both", 0)) for c in ("r1", "r2")},
                       axis=1).fillna(0)
        mo.index = mo.index.strftime("%Y-%m")
        mo.index.name = "month"
        mo.round(4).to_csv(REP / f"monthly_R_v3_{v}.csv")
    print(json.dumps(crit, indent=1))


if __name__ == "__main__":
    main()
