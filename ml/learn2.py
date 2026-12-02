"""یادگیری از برچسب‌های دور دوم (۳۰ شکست ۴ ساعته ۲۰۲۳+، لگ روی 1h و گره روی 15m).

A) لگ کاربر روی داده: شروع = کف/سقف واقعی نزدیک نقطهٔ شروع خط کاربر، پایان = اوج تا آن زمان.
   ویژگی‌ها: اندازه (٪ و ATR)، مدت، بیشترین اصلاح داخلی (نسبت به اندازهٔ لگ تا آن لحظه).
B) تشخیص لگ: «آخرین لگ» با آستانهٔ اصلاح r روی 1h یا 15m؛ مقایسه با شروع لگ کاربر (آخرین لگ کاربر).
C) گره با لگ کاربر: جعبه‌های تراکم 15m داخل لگ؛ پارامترها (W, M, بازهٔ frac, سیاست) با IoU قیمتی.
D) گره با لگ مدل (زنجیرهٔ کامل)، leave-one-out.
E) معامله/بدون معامله: ویژگی‌های لگ آخر در چارت‌های «نه» در برابر چارت‌های معامله.
python -m ml.learn2
"""
import itertools
import json
from datetime import timedelta

import numpy as np
import pandas as pd

from .breakout import atr
from .history import btc_hourly
from .learn_zones import candidates, final_leg, iou
from .zones_bo4h import OUT

TZ = "UTC"


def ts(s):
    return pd.Timestamp(s, tz=TZ)


def true_leg(h, sign, t_s, t_e, t_end_chart):
    """نقطهٔ شروع/پایان واقعی نزدیک خط کاربر."""
    # خط کاربر معمولاً کمی سمت راست کندل‌ها کشیده شده → پنجرهٔ جستجو بیشتر به عقب
    w0 = h.loc[t_s - pd.Timedelta(hours=16): min(t_s + pd.Timedelta(hours=4), t_end_chart)]
    s = w0.low.idxmin() if sign == 1 else w0.high.idxmax()
    w1 = h.loc[s: max(min(t_e + pd.Timedelta(hours=6), t_end_chart), s)]
    e = w1.high.idxmax() if sign == 1 else w1.low.idxmin()
    return s, e


def max_retr(seg, sign):
    x_hi = seg.high.values if sign == 1 else -seg.low.values
    x_lo = seg.low.values if sign == 1 else -seg.high.values
    size = x_hi.max() - x_lo[0]
    pm = np.maximum.accumulate(x_hi)[:-1]
    return float(((pm - x_lo[1:]).max() / size)) if len(seg) > 1 and size > 0 else 0.0


def impulse_leg(d, sign, a, v, retr):
    """لگ ضربه‌ای: از اوج/کف انتهای چارت به عقب؛ بلندترین شروعی که سرعت میانگین ≥ v ATR در ساعت
    و بیشترین اصلاح داخلی ≤ retr باشد. a = ATR(1h) در شروع."""
    hi, lo = d.high.values, d.low.values
    x_hi, x_lo = (hi, lo) if sign == 1 else (-lo, -hi)
    pk = int(np.argmax(x_hi[-24:])) + len(d) - min(24, len(d))
    best = None
    for st in range(pk - 2, max(-1, pk - 60), -1):
        if x_lo[st] > x_lo[st:pk + 1].min():
            continue
        size = x_hi[pk] - x_lo[st]
        if size <= 0:
            continue
        hrs = pk - st
        pm = np.maximum.accumulate(x_hi[st:pk + 1])[:-1]
        rr = (pm - x_lo[st + 1:pk + 1]).max() / size
        if size / a[st] / hrs >= v and rr <= retr and size / a[st] >= 5:
            best = st
    return best, pk


def main():
    U = {r["n"]: r for r in json.load(open(OUT / "label2_user.json"))}
    K = {k["n"]: k for k in json.load(open(OUT / "label2_key.json"))}
    start = min(ts(k["chart_from"]) for k in K.values()) - timedelta(days=3)
    h1 = btc_hourly(start.to_pydatetime(), "1h")
    m15 = btc_hourly(start.to_pydatetime(), "15m")
    a1, a15 = atr(h1), atr(m15)
    L = ["# Round-2 labels: learning legs and nodes (30 charts, 2023+)", ""]
    # ---------------- A
    rows = []
    for n, u in U.items():
        k = K[n]
        sign, t_end = k["dir"], ts(k["chart_to"]) - pd.Timedelta("1h")
        for j, lg in enumerate(u["legs"]):
            s, e = true_leg(h1, sign, ts(lg["t_start"]), ts(lg["t_end"]), t_end)
            seg1, seg15 = h1.loc[s:e], m15.loc[s:e + pd.Timedelta("45min")]
            p_s = seg1.low.iloc[0] if sign == 1 else seg1.high.iloc[0]
            p_e = seg1.high.max() if sign == 1 else seg1.low.min()
            A = a1.asof(s)
            rows.append({"n": n, "leg": j, "start": s, "end": e, "hours": (e - s).total_seconds() / 3600,
                         "size_pct": abs(p_e - p_s) / p_s * 100, "size_atr1h": abs(p_e - p_s) / A,
                         "retr_1h": max_retr(seg1, sign), "retr_15m": max_retr(seg15, sign),
                         "ends_at_chart_end_h": (t_end - e).total_seconds() / 3600,
                         "speed_atr_per_h": abs(p_e - p_s) / A / max((e - s).total_seconds() / 3600, 1)})
    A_ = pd.DataFrame(rows)
    L += ["## A) Your legs measured on the data", "",
          f"- legs: {len(A_)} on {A_.n.nunique()} charts",
          f"- duration (h): median {A_.hours.median():.0f}, range {A_.hours.min():.0f}-{A_.hours.max():.0f}",
          f"- size: median {A_.size_pct.median():.1f}% = {A_.size_atr1h.median():.1f} ATR(1h) (range {A_.size_atr1h.min():.1f}-{A_.size_atr1h.max():.1f})",
          f"- deepest pullback inside the leg: 1h median {A_.retr_1h.median():.2f} (max {A_.retr_1h.max():.2f}); "
          f"15m median {A_.retr_15m.median():.2f} (max {A_.retr_15m.max():.2f})",
          f"- speed: median {A_.speed_atr_per_h.median():.2f} ATR(1h) per hour", "",
          "| chart | leg | start | end | h | size % | ATR | retr 1h | retr 15m |", "|---|---|---|---|---|---|---|---|---|"]
    for _, r in A_.iterrows():
        L.append(f"| {r.n} | {r.leg} | {r.start:%m-%d %H:%M} | {r.end:%m-%d %H:%M} | {r.hours:.0f} | {r.size_pct:.1f} | "
                 f"{r.size_atr1h:.1f} | {r.retr_1h:.2f} | {r.retr_15m:.2f} |")
    # ---------------- B: آخرین لگ کاربر در برابر تشخیص مدل
    last = A_.sort_values("end").groupby("n").tail(1).set_index("n")
    resB = []
    for tf, r in itertools.product(["1h", "15m"], [0.1, 0.15, 0.2, 0.25, 0.33, 0.4]):
        errs = []
        for n, lr in last.iterrows():
            k = K[n]
            d = (h1 if tf == "1h" else m15).loc[ts(k["chart_from"]): ts(k["chart_to"]) - pd.Timedelta("15min")]
            st, pk = final_leg(d, k["dir"], r)
            errs.append(abs((d.index[st] - lr.start).total_seconds()) / 3600)
        errs = np.array(errs)
        resB.append({"tf": tf, "r": r, "median_err_h": np.median(errs), "within3h": (errs <= 3).mean(),
                     "within6h": (errs <= 6).mean()})
    for v, rt in itertools.product([0.3, 0.4, 0.5, 0.6, 0.8], [0.3, 0.35, 0.45]):
        errs = []
        for n, lr in last.iterrows():
            k = K[n]
            d = h1.loc[ts(k["chart_from"]): ts(k["chart_to"]) - pd.Timedelta("1h")]
            st, pk = impulse_leg(d, k["dir"], a1.loc[d.index].values, v, rt)
            errs.append(abs((d.index[st] - lr.start).total_seconds()) / 3600 if st is not None else 99)
        errs = np.array(errs)
        resB.append({"tf": f"impulse v>={v}", "r": rt, "median_err_h": np.median(errs), "within3h": (errs <= 3).mean(),
                     "within6h": (errs <= 6).mean()})
    B = pd.DataFrame(resB).sort_values(["within3h", "within6h"], ascending=False)
    bestB = B.iloc[0]
    L += ["", "## B) Detecting the LAST leg start (vs your start)", "",
          "| tf | max pullback r | median error h | within 3h | within 6h |", "|---|---|---|---|---|"]
    for _, r in B.head(8).iterrows():
        L.append(f"| {r.tf} | {r.r} | {r.median_err_h:.1f} | {r.within3h * 100:.0f}% | {r.within6h * 100:.0f}% |")
    # ---------------- C: گره روی 15m با لگ کاربر
    nodes = []
    for n, u in U.items():
        for nd in u["nodes"]:
            mid = (nd["lo"] + nd["hi"]) / 2
            legs = A_[A_.n == n]
            best_leg = None
            for _, lr in legs.iterrows():
                seg = h1.loc[lr.start:lr.end]
                lo, hi = seg.low.min(), seg.high.max()
                if lo <= mid <= hi:
                    best_leg = lr
            if best_leg is None and len(legs):
                best_leg = legs.iloc[-1]
            if best_leg is not None:
                nodes.append((n, nd, best_leg))
    desc = []
    for n, nd, lr in nodes:
        sign = K[n]["dir"]
        seg = h1.loc[lr.start:lr.end]
        p_s = seg.low.iloc[0] if sign == 1 else seg.high.iloc[0]
        p_e = seg.high.max() if sign == 1 else seg.low.min()
        frac = ((nd["lo"] + nd["hi"]) / 2 - p_s) / (p_e - p_s)
        A15 = a15.asof(ts(nd["t_from"]))
        desc.append({"n": n, "frac": frac, "w_atr15": (nd["hi"] - nd["lo"]) / A15,
                     "w_frac_leg": (nd["hi"] - nd["lo"]) / abs(p_e - p_s),
                     "hours": (ts(nd["t_to"]) - ts(nd["t_from"])).total_seconds() / 3600})
    C_ = pd.DataFrame(desc)
    L += ["", "## C) Your nodes relative to your legs", "",
          f"- nodes: {len(C_)}; position in leg (0 = start, 1 = end): median {C_.frac.median():.2f}, "
          f"range {C_.frac.min():.2f}-{C_.frac.max():.2f}",
          f"- height: median {C_.w_atr15.median():.1f} ATR(15m) = {C_.w_frac_leg.median():.2f} of the leg",
          f"- drawn width: median {C_.hours.median():.1f} h", ""]
    grid = list(itertools.product([2.0, 3.0, 4.0, 5.0], [3, 4, 6, 8], [(0.2, 0.8), (0.25, 0.75), (0.3, 0.7)],
                                  ["mid", "longest", "latest"]))
    sc = {g: [] for g in grid}
    for n, nd, lr in nodes:
        sign = K[n]["dir"]
        d = m15.loc[lr.start: lr.end + pd.Timedelta("45min")]
        aa = a15.loc[d.index].values
        seg = h1.loc[lr.start:lr.end]
        p_s = seg.low.iloc[0] if sign == 1 else seg.high.iloc[0]
        p_e = seg.high.max() if sign == 1 else seg.low.min()
        for W in {g[0] for g in grid}:
            cands = candidates(d, aa, W, False)
            for g in [g for g in grid if g[0] == W]:
                _, M, (fl, fh), pol = g
                pool = []
                for c in cands:
                    if c["L"] < M:
                        continue
                    fr = ((c["lo"] + c["hi"]) / 2 - p_s) / (p_e - p_s)
                    if fl <= fr <= fh:
                        pool.append((abs(fr - 0.5), c))
                if not pool:
                    sc[g].append(0.0)
                    continue
                if pol == "mid":
                    b = min(pool, key=lambda t: (t[0], -t[1]["L"]))[1]
                elif pol == "longest":
                    b = max(pool, key=lambda t: (t[1]["L"], -t[0]))[1]
                else:
                    b = max(pool, key=lambda t: (t[1]["e"], t[1]["L"]))[1]
                sc[g].append(iou((b["lo"], b["hi"]), (nd["lo"], nd["hi"])))
    for band in [(1 / 3, 2 / 3), (0.3, 0.7), (0.35, 0.65)]:
        g = ("band", band)
        v = []
        for n, nd, lr in nodes:
            sign = K[n]["dir"]
            seg = h1.loc[lr.start:lr.end]
            p_s = seg.low.iloc[0] if sign == 1 else seg.high.iloc[0]
            p_e = seg.high.max() if sign == 1 else seg.low.min()
            a_, b_ = sorted([p_s + band[0] * (p_e - p_s), p_s + band[1] * (p_e - p_s)])
            v.append(iou((a_, b_), (nd["lo"], nd["hi"])))
        sc[g] = v
        grid.append(g)
    best = sorted(grid, key=lambda g: -np.mean(sc[g]))
    arr = {g: np.array(v) for g, v in sc.items()}
    loo = [arr[max(grid, key=lambda g: np.delete(arr[g], i).mean())][i] for i in range(len(nodes))]
    L += ["### Node finder on 15m given YOUR leg", "",
          "| W (ATR15m) | min 15m candles | frac band | pick | mean IoU | IoU>=0.5 |", "|---|---|---|---|---|---|"]
    for g in best[:8]:
        if g[0] == "band":
            L.append(f"| middle band {g[1][0]:.2f}-{g[1][1]:.2f} of leg | – | – | – | {arr[g].mean():.2f} | {(arr[g] >= 0.5).mean() * 100:.0f}% |")
        else:
            L.append(f"| {g[0]} | {g[1]} | {g[2][0]}-{g[2][1]} | {g[3]} | {arr[g].mean():.2f} | {(arr[g] >= 0.5).mean() * 100:.0f}% |")
    L += ["", f"leave-one-out: mean IoU {np.mean(loo):.2f}, IoU>=0.5 on {np.mean(np.array(loo) >= 0.5) * 100:.0f}%"]
    # ---------------- E: معامله / نه
    feats = []
    for n, k in K.items():
        sign = k["dir"]
        d = h1.loc[ts(k["chart_from"]): ts(k["chart_to"]) - pd.Timedelta("1h")]
        st, pk = final_leg(d, sign, float(bestB.r)) if bestB.tf == "1h" else final_leg(d, sign, 0.33)
        seg = d.iloc[st:pk + 1]
        A = a1.asof(d.index[st])
        size = abs((seg.high.max() - seg.low.iloc[0]) if sign == 1 else (seg.high.iloc[0] - seg.low.min()))
        hrs = max(pk - st, 1)
        bo = h1.loc[ts(k["breakout_time"]): ts(k["breakout_time"]) + pd.Timedelta("3h")]
        feats.append({"n": n, "trade": U[n]["trade"], "leg_atr": size / A, "leg_hours": hrs, "speed": size / A / hrs,
                      "leg_retr": max_retr(seg, sign), "bo_body_atr": abs(bo.close.iloc[-1] - bo.open.iloc[0]) / A,
                      "pre_range_atr": (d.high.iloc[:st + 1].max() - d.low.iloc[:st + 1].min()) / A if st > 0 else np.nan,
                      "trend_dev_pct": (d.close.iloc[-1] / h1.close.loc[:d.index[-1]].rolling(108).mean().iloc[-1] - 1) * 100 * sign})
    E = pd.DataFrame(feats)
    L += ["", "## E) Charts you trade vs charts you said NO (medians)", "",
          "| feature | trade | no |", "|---|---|---|"]
    for f in ["leg_atr", "leg_hours", "speed", "leg_retr", "bo_body_atr", "pre_range_atr", "trend_dev_pct"]:
        L.append(f"| {f} | {E[E.trade][f].median():.2f} | {E[~E.trade][f].median():.2f} |")
    md = "\n".join(L)
    (OUT / "learn2.md").write_text(md)
    A_.to_csv(OUT / "learn2_legs.csv", index=False)
    E.to_csv(OUT / "learn2_trade_features.csv", index=False)
    print(md)


if __name__ == "__main__":
    main()
