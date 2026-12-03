"""لگ چندتایم‌فریمی (توضیح کاربر: لگ اصلی گاهی مال تایم بالاتر است و لگ 1h مدل فقط نیمهٔ دوم آن).
چهار دسته: BTC2, BTC3, ETH1, SOL1 (۱۲۰ چارت). ارزیابی leave-one-set-out.

قانون:
  ۱) لگ 4h: final_leg روی کندل‌های 4h پنجرهٔ چارت با اصلاح داخلی ≤ R4.
  ۲) اگر داخل لگ 4h یک تراکم 1h (پهنا ≤ W1 × ATR1h، ≥ M1 کندل) با وسط بین ۰٫۲۵ و ۰٫۷۵ لگ هست و قبل از
     شروع ضربهٔ 1h (کف ۱۲ ساعت قبل از شکست) تمام شده → لگ = لگ 4h، گره = آن تراکم.
  ۳) وگرنه لگ = ضربهٔ 1h، گره = طولانی‌ترین تراکم 15m (پهنا ≤ W15 × ATR15m) با وسط بین ۰٫۳ و ۰٫۷.
امتیاز لگ = شروع لگ ≤ ۴ ساعت از شروع لگ کاربر (یک کندل 4h). امتیاز گره = IoU قیمتی.
python -m ml.learn5
"""
import itertools
import json

import numpy as np
import pandas as pd

from .breakout import atr
from .history import btc_hourly
from .learn2 import true_leg
from .learn3 import anchored_leg, ts
from .learn4 import base_box, base_leg
from .learn_zones import candidates, final_leg, iou
from .zones_bo4h import OUT
from .zones_v6 import ohlc

SETS = [("BTC2", "BTCUSDT", "label2_key.json", "label2_user.json"),
        ("BTC3", "BTCUSDT", "label3_key.json", "label3_user.json"),
        ("ETH1", "ETHUSDT", "eth1_key.json", "eth1_user.json"),
        ("SOL1", "SOLUSDT", "sol1_key.json", "sol1_user.json")]


def load():
    C = []
    for name, sym, kf, uf in SETS:
        K = {k["n"]: k for k in json.load(open(OUT / kf))}
        for u in json.load(open(OUT / uf)):
            k = K[u["n"]]
            C.append({"set": name, "sym": sym, "n": u["n"], "dir": k["dir"], "bt": ts(k["breakout_time"]),
                      "c_from": ts(k["chart_from"]), "c_to": ts(k["chart_to"]), "trade": bool(u["trade"]),
                      "legs": u["legs"], "nodes": [] if (name == "BTC3" and u["n"] == 4) else u["nodes"]})
    return C


def model(c, R4, W1, M1, W15, use4h=True):
    d1, sign = c["d1"], c["dir"]
    s1, p1 = anchored_leg(d1, sign, c["bt"], 12)
    if use4h == "base":
        b = base_box(d1, c["a1v"], c["bt"], W1, M1)
        if b is not None:
            if R4 == "X24":
                st, _ = base_leg(d1, sign, b, 24)
            else:   # شروع از لگ 4h، ولی حداکثر ۷۲ ساعت قبل از شروع پایه
                d4 = c["d4"].loc[d1.index[max(0, b["s"] - 72)]:]
                s4, _ = final_leg(d4, sign, R4)
                w = d1.loc[d4.index[s4]: d4.index[s4] + pd.Timedelta("3h")]
                st = d1.index.get_loc(w.low.idxmin() if sign == 1 else w.high.idxmax())
                st = min(st, b["s"])
            return st, (b["lo"], b["hi"]), "4h"
        use4h = False
    if use4h:
        d4 = c["d4"]
        s4, p4 = final_leg(d4, sign, R4)
        t_s4 = d4.index[s4]
        if t_s4 < d1.index[s1]:
            a = d4.low.iloc[s4] if sign == 1 else d4.high.iloc[s4]
            b = d4.high.iloc[p4] if sign == 1 else d4.low.iloc[p4]
            i_s = d1.index.searchsorted(t_s4)
            pool = []
            for x in c["cands1"][W1]:
                if x["L"] < M1 or x["s"] < i_s or x["e"] > s1 + 1:
                    continue
                fr = ((x["lo"] + x["hi"]) / 2 - a) / (b - a)
                if 0.25 <= fr <= 0.75:
                    pool.append(x)
            if pool:
                x = max(pool, key=lambda x: (x["L"], x["e"]))
                st = d1.index.get_loc((d1.loc[t_s4: t_s4 + pd.Timedelta("3h")].low.idxmin() if sign == 1 else
                                       d1.loc[t_s4: t_s4 + pd.Timedelta("3h")].high.idxmax()))
                return st, (x["lo"], x["hi"]), "4h"
    p_s = d1.low.iloc[s1] if sign == 1 else d1.high.iloc[s1]
    p_e = d1.high.iloc[p1] if sign == 1 else d1.low.iloc[p1]
    seg = c["d15"].loc[d1.index[s1]: d1.index[p1] + pd.Timedelta("45min")]
    aa = c["a15v"][c["d15"].index.get_indexer(seg.index)]
    pool = [x for x in candidates(seg, aa, W15, False) if x["L"] >= 4 and
            0.3 <= ((x["lo"] + x["hi"]) / 2 - p_s) / (p_e - p_s) <= 0.7]
    if pool:
        x = max(pool, key=lambda x: x["L"])
        return s1, (x["lo"], x["hi"]), "1h"
    return s1, tuple(sorted([p_s + 0.25 * (p_e - p_s), p_s + 0.6 * (p_e - p_s)])), "1h-band"


def main():
    C = load()
    data = {}
    for sym in {c["sym"] for c in C}:
        t0 = min(c["c_from"] for c in C if c["sym"] == sym) - pd.Timedelta(days=12)
        h1 = btc_hourly(t0.to_pydatetime(), "1h", sym)
        m15 = btc_hourly(t0.to_pydatetime(), "15m", sym)
        data[sym] = (h1, m15, atr(h1), atr(m15))
    W1s = (2.0, 3.0, 4.0, 6.0)
    for c in C:
        h1, m15, a1, a15 = data[c["sym"]]
        c["d1"] = h1.loc[c["c_from"]: c["c_to"] - pd.Timedelta("1h")]
        c["a1v"] = a1.loc[c["d1"].index].values
        c["d15"] = m15.loc[c["c_from"]: c["c_to"] - pd.Timedelta("15min")]
        c["a15v"] = a15.loc[c["d15"].index].values
        c["d4"] = ohlc(c["d1"], "4h")
        c["cands1"] = {W: candidates(c["d1"], c["a1v"], W, False) for W in W1s}
        c["ustarts"] = []
        for lg in c["legs"]:
            if lg.get("src") == "model_ok":
                c["ustarts"].append(ts(lg["t_start"]))
            else:
                s, _ = true_leg(h1, c["dir"], ts(lg["t_start"]), ts(lg["t_end"]), c["c_to"] - pd.Timedelta("1h"))
                c["ustarts"].append(s)
    rules = [("1h only", None, None, None, W15) for W15 in (3.0, 5.0, 8.0)] + \
            [("4h+1h", R4, W1, M1, W15) for R4, W1, M1, W15 in itertools.product((0.33, 0.5), W1s, (6, 8), (5.0,))] + \
            [("base", R4, W1, M1, W15) for R4, W1, M1, W15 in itertools.product(("X24", 0.33, 0.5), (2.0, 3.0, 4.0), (8, 12, 16), (5.0,))]
    names = [s[0] for s in SETS]
    res, used4h = {}, {}
    for r in rules:
        for s in names:
            lg, nd, n4 = [], [], 0
            for c in C:
                if c["set"] != s or not c["trade"]:
                    continue
                st, z, how = model(c, r[1], r[2], r[3], r[4], use4h={"1h only": False, "4h+1h": True, "base": "base"}[r[0]])
                n4 += how == "4h"
                if c["ustarts"]:
                    lg.append(min(abs((c["d1"].index[st] - u).total_seconds()) / 3600 for u in c["ustarts"]) <= 4)
                if c["nodes"]:
                    nd.append(max(iou(z, (x["lo"], x["hi"])) for x in c["nodes"]))
            res[(r, s)] = (np.mean(lg), np.mean(nd), np.mean(np.array(nd) >= 0.5))
            used4h[(r, s)] = n4
    sc = {r: np.mean([res[(r, s)][0] + res[(r, s)][1] for s in names]) for r in rules}
    nm = lambda r: r[0] if r[0] == "1h only" and False else (f"1h only W15={r[4]}" if r[0] == "1h only" else
                                                              f"{r[0]} R{r[1]} W1={r[2]} M{r[3]} W15={r[4]}")
    L = ["# Multi-timeframe leg (4h main leg, 1h node inside) — 4 sets, 120 charts", "",
         "leg = start within 4h of yours; node = mean IoU (share >= 0.5); [n] = charts where the 4h leg was used", "",
         "| rule | " + " | ".join(f"{s} leg | {s} node" for s in names) + " | avg |", "|---|" + "---|" * (2 * len(names) + 1)]
    for r in sorted(rules, key=lambda r: -sc[r])[:12] + [x for x in rules if x[0] == "1h only"]:
        L.append(f"| {nm(r)} | " + " | ".join(f"{res[(r, s)][0] * 100:.0f}% [{used4h[(r, s)]}] | {res[(r, s)][1]:.2f} "
                                             f"({res[(r, s)][2] * 100:.0f}%)" for s in names) + f" | {sc[r]:.2f} |")
    L += ["", "leave-one-set-out (rule picked on the other three sets):"]
    for s in names:
        o = [x for x in names if x != s]
        r = max(rules, key=lambda r: np.mean([res[(r, x)][0] + res[(r, x)][1] for x in o]))
        base = max([x for x in rules if x[0] == "1h only"], key=lambda r: np.mean([res[(r, x)][0] + res[(r, x)][1] for x in o]))
        L.append(f"- test {s}: {nm(r)} -> leg {res[(r, s)][0] * 100:.0f}%, node {res[(r, s)][1]:.2f} ({res[(r, s)][2] * 100:.0f}%) "
                 f"| 1h-only best ({nm(base)}): leg {res[(base, s)][0] * 100:.0f}%, node {res[(base, s)][1]:.2f}")
    md = "\n".join(L)
    (OUT / "learn5.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
