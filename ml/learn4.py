"""یادگیری با سه دسته: BTC دور ۲، BTC دور ۳، ETH (اصلاح کاربر روی جواب مدل، با دلیل «تند/کند»).

۱) لگ: سه قانون
   - anchored12: کف/سقف ۱۲ ساعت قبل از کندل شکست → اوج بعد از آن (ضربهٔ شکست)
   - base(X): «پایهٔ پرتاب» = تراکم 1h شامل قیمت باز شدن کندل شکست؛ شروع لگ = کف/سقف X ساعت قبل از شروع پایه
   - hybrid: اگر پایه (≥ M کندل) وجود دارد → base، وگرنه anchored12
   امتیاز = شروع لگ مدل ≤ ۳ ساعت از شروع لگ کاربر.
۲) گره: در base → خود پایه؛ در anchored → تراکم 15m وسط لگ. IoU با گرهٔ کاربر.
۳) تند / کند / معامله: ویژگی‌های ضربهٔ شکست؛ میانه‌ها به تفکیک دلیل (ETH)، و قانون دوطرفه
   (fit روی ETH، امتحان روی BTC و برعکس).
python -m ml.learn4
"""
import itertools
import json

import numpy as np
import pandas as pd

from .breakout import atr
from .history import btc_hourly
from .learn2 import true_leg
from .learn3 import anchored_leg, ts
from .learn_zones import candidates, iou
from .zones_bo4h import OUT
from .zones_v6 import ohlc


def load():
    sets = [("BTC2", "BTCUSDT", "label2_key.json", "label2_user.json"),
            ("BTC3", "BTCUSDT", "label3_key.json", "label3_user.json"),
            ("ETH1", "ETHUSDT", "eth1_key.json", "eth1_user.json")]
    C = []
    for name, sym, kf, uf in sets:
        K = {k["n"]: k for k in json.load(open(OUT / kf))}
        for u in json.load(open(OUT / uf)):
            k = K[u["n"]]
            C.append({"set": name, "sym": sym, "n": u["n"], "dir": k["dir"], "bt": ts(k["breakout_time"]),
                      "c_from": ts(k["chart_from"]), "c_to": ts(k["chart_to"]), "trade": bool(u["trade"]),
                      "reason": u.get("reason"), "legs": u["legs"],
                      "nodes": [] if (name == "BTC3" and u["n"] == 4) else u["nodes"]})
    return C


def base_box(d, a1v, bt, W, M):
    """تراکم 1h که قیمت باز شدن کندل شکست داخلش است و نزدیک شکست تمام شده."""
    bo_open = d.loc[bt:].open.iloc[0]
    n = d.index.get_loc(d.loc[bt:].index[0])
    pool = [c for c in candidates(d, a1v, W, False) if c["L"] >= M and n - 8 <= c["e"] <= n + 3
            and c["lo"] <= bo_open <= c["hi"]]
    return max(pool, key=lambda c: (c["L"], c["e"])) if pool else None


def base_leg(d, sign, base, X):
    s0 = max(0, base["s"] - X)
    w = d.iloc[s0: base["s"] + 1]
    st = d.index.get_loc(w.low.idxmin() if sign == 1 else w.high.idxmax())
    rest = d.iloc[st:]
    pk = d.index.get_loc(rest.high.idxmax() if sign == 1 else rest.low.idxmin())
    return st, pk


def main():
    C = load()
    data = {}
    for sym in ("BTCUSDT", "ETHUSDT"):
        t0 = min(c["c_from"] for c in C if c["sym"] == sym) - pd.Timedelta(days=3)
        h1 = btc_hourly(t0.to_pydatetime(), "1h", sym)
        m15 = btc_hourly(t0.to_pydatetime(), "15m", sym)
        data[sym] = (h1, m15, atr(h1), atr(m15), ohlc(h1, "4h"))
    for c in C:
        h1, m15, a1, a15, h4 = data[c["sym"]]
        c["d1"] = h1.loc[c["c_from"]: c["c_to"] - pd.Timedelta("1h")]
        c["a1v"] = a1.loc[c["d1"].index].values
        c["d15"] = m15.loc[c["c_from"]: c["c_to"] - pd.Timedelta("15min")]
        c["a15v"] = a15.loc[c["d15"].index].values
        c["ustarts"] = []
        for lg in c["legs"]:
            if lg.get("src") == "model_ok":
                c["ustarts"].append(ts(lg["t_start"]))
            else:
                s, _ = true_leg(h1, c["dir"], ts(lg["t_start"]), ts(lg["t_end"]), c["c_to"] - pd.Timedelta("1h"))
                c["ustarts"].append(s)
    sets = ["BTC2", "BTC3", "ETH1"]
    # ---------- ۱) لگ + ۲) گره
    rules = [("anchored12", None, None, None)] + \
            [("base", W, M, X) for W, M, X in itertools.product((2.0, 3.0), (4, 6, 8), (12, 24, 36))] + \
            [("hybrid", W, M, X) for W, M, X in itertools.product((2.0, 3.0), (4, 6, 8), (12, 24, 36))]

    def run(rule, c):
        d, sign = c["d1"], c["dir"]
        b = None
        if rule[0] in ("base", "hybrid"):
            b = base_box(d, c["a1v"], c["bt"], rule[1], rule[2])
        if b is not None:
            st, pk = base_leg(d, sign, b, rule[3])
            return st, pk, (b["lo"], b["hi"]), "base"
        if rule[0] == "base":
            return None, None, None, None
        st, pk = anchored_leg(d, sign, c["bt"], 12)
        p_s = d.low.iloc[st] if sign == 1 else d.high.iloc[st]
        p_e = d.high.iloc[pk] if sign == 1 else d.low.iloc[pk]
        seg = c["d15"].loc[d.index[st]: d.index[pk] + pd.Timedelta("45min")]
        aa = c["a15v"][c["d15"].index.get_indexer(seg.index)]
        pool = [x for x in candidates(seg, aa, 3.0, False) if x["L"] >= 4 and
                0.3 <= ((x["lo"] + x["hi"]) / 2 - p_s) / (p_e - p_s) <= 0.7]
        z = (pool and (max(pool, key=lambda x: x["L"])["lo"], max(pool, key=lambda x: x["L"])["hi"])) or \
            tuple(sorted([p_s + 0.25 * (p_e - p_s), p_s + 0.6 * (p_e - p_s)]))
        return st, pk, z, "anchored"

    res = {}
    for rule in rules:
        for s in sets:
            leg_ok, ious = [], []
            for c in C:
                if c["set"] != s or not c["trade"]:
                    continue
                st, pk, z, how = run(rule, c)
                if c["ustarts"]:
                    leg_ok.append(st is not None and min(abs((c["d1"].index[st] - u).total_seconds()) / 3600
                                                         for u in c["ustarts"]) <= 3)
                if c["nodes"]:
                    ious.append(max(iou(z, (x["lo"], x["hi"])) for x in c["nodes"]) if z else 0.0)
            res[(rule, s)] = (np.mean(leg_ok), np.mean(ious), np.mean(np.array(ious) >= 0.5))
    L = ["# Three sets: BTC round 2, BTC round 3, ETH (your corrections)", "",
         "## 1-2) Leg (start within 3h) and node (mean IoU / share >=0.5) per set", "",
         "| rule | " + " | ".join(f"{s} leg | {s} node" for s in sets) + " | avg |",
         "|---|" + "---|" * (2 * len(sets) + 1)]
    score = {r: np.mean([res[(r, s)][0] + res[(r, s)][1] for s in sets]) for r in rules}
    for r in sorted(rules, key=lambda r: -score[r])[:12] + [rules[0]]:
        nm = r[0] if r[0] == "anchored12" else f"{r[0]} W{r[1]} M{r[2]} X{r[3]}"
        L.append(f"| {nm} | " + " | ".join(f"{res[(r, s)][0] * 100:.0f}% | {res[(r, s)][1]:.2f} ({res[(r, s)][2] * 100:.0f}%)"
                                           for s in sets) + f" | {score[r]:.2f} |")
    # اعتبارسنجی متقابل: انتخاب قانون روی دو دسته، امتحان روی سومی
    L += ["", "leave-one-set-out:"]
    for s in sets:
        others = [o for o in sets if o != s]
        r = max(rules, key=lambda r: np.mean([res[(r, o)][0] + res[(r, o)][1] for o in others]))
        nm = r[0] if r[0] == "anchored12" else f"{r[0]} W{r[1]} M{r[2]} X{r[3]}"
        L.append(f"- pick on {others} -> {nm}; on {s}: leg {res[(r, s)][0] * 100:.0f}%, node {res[(r, s)][1]:.2f}")
    # ---------- ۳) تند / کند
    F = []
    for c in C:
        h1, m15, a1, a15, h4 = data[c["sym"]]
        d, sign = c["d1"], c["dir"]
        st, pk = anchored_leg(d, sign, c["bt"], 12)
        A = c["a1v"][st]
        size = abs((d.high.iloc[pk] - d.low.iloc[st]) if sign == 1 else (d.high.iloc[st] - d.low.iloc[pk]))
        seg = d.iloc[st:pk + 1]
        b4 = h4.loc[c["bt"]]
        a4 = atr(h4).asof(c["bt"] - pd.Timedelta("4h"))
        pre = d.iloc[max(0, st - 48):st + 1]
        vol_ratio = A / np.nanmean(c["a1v"][:max(st - 24, 5)]) if st > 10 else np.nan
        F.append({"set": c["set"], "n": c["n"], "trade": c["trade"], "reason": c["reason"] or ("trade" if c["trade"] else "no"),
                  "speed": size / A / max(pk - st, 1), "hours": pk - st, "size_atr": size / A,
                  "spike": (seg.close - seg.open).abs().max() / size if size else np.nan,
                  "bo_body_atr4": abs(b4.close - b4.open) / a4, "bo_wick": 1 - abs(b4.close - b4.open) / (b4.high - b4.low),
                  "pre_trend": sign * (pre.close.iloc[-1] - pre.close.iloc[0]) / A if len(pre) > 1 else np.nan,
                  "vol_ratio": vol_ratio,
                  "move_pct": size / d.close.iloc[st] * 100})
    F = pd.DataFrame(F)
    feats = ["speed", "hours", "size_atr", "spike", "bo_body_atr4", "bo_wick", "pre_trend", "vol_ratio", "move_pct"]
    L += ["", "## 3) Fast / slow / trade: medians", "", "```",
          F.groupby(["set", "reason"])[feats].median().round(2).to_string(), "```", ""]
    # قانون دوطرفه: معامله اگر lo <= f <= hi
    def fit_band(D, f):
        v = np.sort(D[f].dropna().unique())
        best = (-1, None, None)
        for lo, hi in itertools.combinations_with_replacement(v, 2):
            acc = (D[f].between(lo, hi) == D.trade).mean()
            if acc > best[0]:
                best = (acc, lo, hi)
        return best
    L.append("two-sided band per feature (trade if lo <= x <= hi): fit on ETH -> test on BTC2+BTC3, and fit on BTC -> test on ETH")
    E, B = F[F.set == "ETH1"], F[F.set != "ETH1"]
    for f in feats:
        a1_, lo, hi = fit_band(E, f)
        t1 = (B[f].between(lo, hi) == B.trade).mean()
        a2_, lo2, hi2 = fit_band(B, f)
        t2 = (E[f].between(lo2, hi2) == E.trade).mean()
        L.append(f"- {f}: ETH fit {lo:.2f}-{hi:.2f} ({a1_ * 100:.0f}%) -> BTC {t1 * 100:.0f}% (always-trade {B.trade.mean() * 100:.0f}%) | "
                 f"BTC fit {lo2:.2f}-{hi2:.2f} ({a2_ * 100:.0f}%) -> ETH {t2 * 100:.0f}% (always-no {100 - E.trade.mean() * 100:.0f}%)")
    md = "\n".join(L)
    (OUT / "learn4.md").write_text(md)
    F.to_csv(OUT / "learn4_features.csv", index=False)
    print(md)


if __name__ == "__main__":
    main()
