"""یادگیری با دو دسته برچسب (دور ۲ و دور ۳، هر کدام ۳۰ شکست ۴ ساعته ۲۰۲۳+).
اعتبارسنجی متقابل: پارامترها روی یک دسته انتخاب و روی دستهٔ دیگر سنجیده می‌شوند (هر دو جهت).

۱) لگ: دو خانوادهٔ قانون
   - impulse(V, RETR): بلندترین شروعی که سرعت ≥ V ATR/h و اصلاح داخلی ≤ RETR (از اوج ۲۴ ساعت آخر به عقب)
   - anchored(H): شروع = کف/سقف بازهٔ [شکست − H ساعت، پایان کندل شکست]، پایان = اوج بعد از آن
   امتیاز = سهم چارت‌هایی که شروع لگ مدل ≤ ۳ ساعت با یکی از شروع‌های کاربر فاصله دارد.
۲) گره با لگ مدل: باند میانی لگ (fl..fh) یا طولانی‌ترین تراکم 15m در باند؛ امتیاز IoU با بهترین گرهٔ کاربر.
۳) معامله/نه (توضیح کاربر: حرکت خیلی تند یا خیلی کند → نه): باند دوطرفه روی سرعت/اندازه/مدت لگ مدل.
python -m ml.learn3
"""
import itertools
import json

import numpy as np
import pandas as pd

from .breakout import atr
from .history import btc_hourly
from .learn2 import impulse_leg, true_leg
from .learn_zones import candidates, iou
from .zones_bo4h import OUT


def ts(s):
    t = pd.Timestamp(s)
    return t.tz_localize("UTC") if t.tzinfo is None else t


def load():
    charts = []
    for batch, kf, uf in ((2, "label2_key.json", "label2_user.json"), (3, "label3_key.json", "label3_user.json")):
        K = {k["n"]: k for k in json.load(open(OUT / kf))}
        U = {u["n"]: u for u in json.load(open(OUT / uf))}
        for n, k in K.items():
            u = U[n]
            charts.append({"batch": batch, "n": n, "dir": k["dir"], "bt": ts(k["breakout_time"]),
                           "c_from": ts(k["chart_from"]), "c_to": ts(k["chart_to"]), "trade": bool(u["trade"]),
                           "legs": u["legs"], "nodes": [x for x in u["nodes"]] if u["n"] != 4 or batch != 3 else []})
    return charts


def anchored_leg(d, sign, bt, H):
    w = d.loc[bt - pd.Timedelta(hours=H): bt + pd.Timedelta("3h")]
    if not len(w):
        return None, None
    s = w.low.idxmin() if sign == 1 else w.high.idxmax()
    rest = d.loc[s:]
    e = rest.high.idxmax() if sign == 1 else rest.low.idxmin()
    return d.index.get_loc(s), d.index.get_loc(e)


def main():
    C = load()
    t0 = min(c["c_from"] for c in C) - pd.Timedelta(days=3)
    h1 = btc_hourly(t0.to_pydatetime(), "1h")
    m15 = btc_hourly(t0.to_pydatetime(), "15m")
    a1, a15 = atr(h1), atr(m15)
    for c in C:
        c["d1"] = h1.loc[c["c_from"]: c["c_to"] - pd.Timedelta("1h")]
        c["a1v"] = a1.loc[c["d1"].index].values
        c["d15"] = m15.loc[c["c_from"]: c["c_to"] - pd.Timedelta("15min")]
        c["a15v"] = a15.loc[c["d15"].index].values
        c["ustarts"] = []
        for lg in c["legs"]:
            s, e = true_leg(h1, c["dir"], ts(lg["t_start"]), ts(lg["t_end"]), c["c_to"] - pd.Timedelta("1h"))
            c["ustarts"].append(s)
    # ---------- ۱) لگ
    rules = [("impulse", v, r) for v in (0.4, 0.6, 0.8, 1.0, 1.2, 1.5) for r in (0.25, 0.35, 0.5)] + \
            [("anchored", H, None) for H in (4, 8, 12, 16, 24, 36)]
    legs = {}
    for rule in rules:
        for i, c in enumerate(C):
            if rule[0] == "impulse":
                st, pk = impulse_leg(c["d1"], c["dir"], c["a1v"], rule[1], rule[2])
            else:
                st, pk = anchored_leg(c["d1"], c["dir"], c["bt"], rule[1])
            legs[(rule, i)] = (st, pk)

    def leg_ok(rule, i):
        c = C[i]
        st, _ = legs[(rule, i)]
        if st is None or not c["ustarts"]:
            return False
        return min(abs((c["d1"].index[st] - u).total_seconds()) / 3600 for u in c["ustarts"]) <= 3

    lab = [i for i, c in enumerate(C) if c["trade"] and c["ustarts"]]
    leg_score = {r: {b: np.mean([leg_ok(r, i) for i in lab if C[i]["batch"] == b]) for b in (2, 3)} for r in rules}
    L = ["# Learning with both batches (cross-validated: fit on one batch, test on the other)", "",
         "## 1) Leg start within 3h of yours", "", "| rule | batch 2 | batch 3 |", "|---|---|---|"]
    for r in sorted(rules, key=lambda r: -(leg_score[r][2] + leg_score[r][3]))[:10]:
        L.append(f"| {r[0]} {r[1]}{'' if r[2] is None else ' / retr ' + str(r[2])} | {leg_score[r][2] * 100:.0f}% | {leg_score[r][3] * 100:.0f}% |")
    cv = []
    for fit_b, test_b in ((2, 3), (3, 2)):
        best = max(rules, key=lambda r: leg_score[r][fit_b])
        cv.append((fit_b, test_b, best, leg_score[best][test_b]))
    L += ["", "cross-validation: " + "; ".join(f"fit on {a} -> {b[0]} {b[1]}: test on {t} = {s * 100:.0f}%" for a, t, b, s in cv)]
    best_leg = max(rules, key=lambda r: leg_score[r][2] + leg_score[r][3])
    # ---------- ۲) گره با لگ مدل
    def node_for(c, st, pk, mode, fl, fh, W):
        d1, sign = c["d1"], c["dir"]
        p_s = d1.low.iloc[st] if sign == 1 else d1.high.iloc[st]
        p_e = d1.high.iloc[pk] if sign == 1 else d1.low.iloc[pk]
        if mode == "band":
            return sorted([p_s + fl * (p_e - p_s), p_s + fh * (p_e - p_s)])
        seg = c["d15"].loc[d1.index[st]: d1.index[pk] + pd.Timedelta("45min")]
        aa = c["a15v"][c["d15"].index.get_indexer(seg.index)]
        pool = [x for x in candidates(seg, aa, W, False) if x["L"] >= 4 and
                fl <= ((x["lo"] + x["hi"]) / 2 - p_s) / (p_e - p_s) <= fh]
        if not pool:
            return sorted([p_s + fl * (p_e - p_s), p_s + fh * (p_e - p_s)])
        b = max(pool, key=lambda x: x["L"])
        return [b["lo"], b["hi"]]
    nrules = [("band", fl, fh, None) for fl, fh in ((1 / 3, 2 / 3), (0.3, 0.7), (0.25, 0.6), (0.35, 0.75), (0.4, 0.7))] + \
             [("box15", fl, fh, W) for (fl, fh), W in itertools.product(((0.3, 0.7), (0.25, 0.75)), (3.0, 5.0, 8.0))]
    nlab = [i for i in lab if C[i]["nodes"]]
    nsc = {}
    for nr in nrules:
        for b in (2, 3):
            v = []
            for i in nlab:
                if C[i]["batch"] != b:
                    continue
                st, pk = legs[(best_leg, i)]
                if st is None:
                    v.append(0.0)
                    continue
                z = node_for(C[i], st, pk, *nr)
                v.append(max(iou(z, (x["lo"], x["hi"])) for x in C[i]["nodes"]))
            nsc[(nr, b)] = np.array(v)
    L += ["", f"## 2) Node, using the best leg rule ({best_leg[0]} {best_leg[1]})", "",
          "| node rule | batch 2 mean IoU (>=0.5) | batch 3 mean IoU (>=0.5) |", "|---|---|---|"]
    for nr in sorted(nrules, key=lambda nr: -(nsc[(nr, 2)].mean() + nsc[(nr, 3)].mean())):
        L.append(f"| {nr[0]} {nr[1]:.2f}-{nr[2]:.2f}{'' if nr[3] is None else ' W' + str(nr[3])} | "
                 f"{nsc[(nr, 2)].mean():.2f} ({(nsc[(nr, 2)] >= 0.5).mean() * 100:.0f}%) | "
                 f"{nsc[(nr, 3)].mean():.2f} ({(nsc[(nr, 3)] >= 0.5).mean() * 100:.0f}%) |")
    # ---------- ۳) معامله / نه: باند دوطرفه
    F = []
    for i, c in enumerate(C):
        st, pk = legs[(best_leg, i)]
        if st is None:
            F.append({"i": i, "speed": np.nan, "hours": np.nan, "size": np.nan})
            continue
        d1, sign = c["d1"], c["dir"]
        size = abs((d1.high.iloc[pk] - d1.low.iloc[st]) if sign == 1 else (d1.high.iloc[st] - d1.low.iloc[pk])) / c["a1v"][st]
        hrs = max(pk - st, 1)
        bo = d1.loc[c["bt"]: c["bt"] + pd.Timedelta("3h")]
        seg = d1.iloc[st:pk + 1]
        legsz = size * c["a1v"][st]
        spike = (seg.close - seg.open).abs().max() / legsz if legsz > 0 else np.nan
        top3 = np.sort((seg.close - seg.open).abs().values)[-3:].sum() / legsz if legsz > 0 else np.nan
        # روند قبل از لگ: چند ساعت قبل از شروع لگ، قیمت در همان جهت رفته (شیب ۴۸ ساعته بر حسب ATR)
        pre = d1.iloc[max(0, st - 48):st + 1]
        pre_trend = sign * (pre.close.iloc[-1] - pre.close.iloc[0]) / c["a1v"][st] if len(pre) > 1 else np.nan
        F.append({"i": i, "speed": size / hrs, "hours": hrs, "size": size, "spike": spike, "top3": top3,
                  "pre_trend": pre_trend,
                  "bo_atr": abs(bo.close.iloc[-1] - bo.open.iloc[0]) / c["a1v"][st] if len(bo) else np.nan})
    F = pd.DataFrame(F)
    F["trade"] = [c["trade"] for c in C]
    F["batch"] = [c["batch"] for c in C]
    L += ["", "## 3) Trade vs NO (medians, and band fitted on one batch, tested on the other)", "",
          "```", F.groupby(["batch", "trade"])[["speed", "hours", "size", "bo_atr", "spike", "top3", "pre_trend"]].median().round(2).to_string(), "```", ""]

    def fit_band(D, f):
        vals = np.sort(D[f].dropna().unique())
        best = (-1, None, None)
        for lo, hi in itertools.combinations_with_replacement(vals, 2):
            pred = D[f].between(lo, hi)
            acc = (pred == D.trade).mean()
            if acc > best[0]:
                best = (acc, lo, hi)
        return best
    for f in ("speed", "size", "hours", "bo_atr", "spike", "top3", "pre_trend"):
        line = []
        for fb, tb in ((2, 3), (3, 2)):
            acc, lo, hi = fit_band(F[F.batch == fb], f)
            T = F[F.batch == tb]
            tacc = (T[f].between(lo, hi) == T.trade).mean()
            base = max(T.trade.mean(), 1 - T.trade.mean())
            line.append(f"fit {fb}: {lo:.2f}-{hi:.2f} (fit {acc * 100:.0f}%) -> test {tb}: {tacc * 100:.0f}% (always-trade {base * 100:.0f}%)")
        L.append(f"- {f}: " + " | ".join(line))
    # دو شرط: خیلی تند (spike بالا) یا خیلی کند (pre_trend بالا = روند آرام طولانی قبل از لگ) → نه
    def fit2(D):
        best = (-1, None, None)
        for a_ in np.unique(np.r_[D.spike.dropna().values, 9]):
            for b_ in np.unique(np.r_[D.pre_trend.dropna().values, 99]):
                pred = (D.spike <= a_) & (D.pre_trend <= b_)
                acc = (pred == D.trade).mean()
                if acc > best[0]:
                    best = (acc, a_, b_)
        return best
    line = []
    for fb, tb in ((2, 3), (3, 2)):
        acc, a_, b_ = fit2(F[F.batch == fb])
        T = F[F.batch == tb]
        tacc = (((T.spike <= a_) & (T.pre_trend <= b_)) == T.trade).mean()
        line.append(f"fit {fb}: spike<={a_:.2f} & pre_trend<={b_:.1f} (fit {acc * 100:.0f}%) -> test {tb}: {tacc * 100:.0f}% "
                    f"(always-trade {max(T.trade.mean(), 1 - T.trade.mean()) * 100:.0f}%)")
    L.append("- two-sided (too fast OR too slow): " + " | ".join(line))
    md = "\n".join(L)
    (OUT / "learn3.md").write_text(md)
    F.to_csv(OUT / "learn3_features.csv", index=False)
    print(md)


if __name__ == "__main__":
    main()
