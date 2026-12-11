"""نسخهٔ ۳ گره روزانه، از روی اصلاحات کاربر روی ichi_nodes2.pdf (۶۹ حلقه، ۸۳ ضربدر، ۲۳ تیک).

درس‌ها: محدوده‌های بلند بین دو لگ (ابتدا/انتهای حرکت) غلط‌اند؛ گره = مکث کوتاه «داخل» لگ که خط صاف 108 کنارش است.
۱. لگ: زیگزاگ روزانه (ml.daily_nodes) با اندازه ≥ MIN_LEG_ATR×ATR.
۲. گره نامزد: پنجرهٔ MIN_D..MAX_D روزه داخل لگ با ارتفاع ≤ MAX_H×ATR، که لبهٔ دورش دست‌کم EDGE_FRAC از
   هر دو سر لگ فاصله دارد (وسط حرکت، نه سقف/کف).
۳. تأیید خط: بخشی از خط 108 که ≥ FLAT_MIN روز صاف است، هم‌زمان با گره یا تا AFTER روز بعدش، و سطحش داخل جعبه
   یا حداکثر GAP_ATR×ATR از آن.
۴. از نامزدهای هر لگ: کمترین فاصلهٔ خط، بعد بلندترین. هر لگ حداکثر MAX_PER_LEG گره (بدون هم‌پوشانی).
ارزیابی: درصد حلقه‌های کاربر که مدل پیدا کرده (هم‌پوشانی زمانی ≥ ۳۰٪ و هم‌پوشانی قیمتی)، و برعکس.
python -m ml.ichi_nodes3 [--local] [--pdf]
"""
import json
import sys

import numpy as np
import pandas as pd

from .daily_nodes import OUT, atr, legs_from, zigzag
from .ichi_nodes import N, SYMS, load
from .ichi_nodes2 import flat_segments

# پارامترها از جست‌وجوی شبکه‌ای روی حلقه‌های کاربر (بیشترین بازیابی با تعداد گره معقول)
P = dict(MIN_LEG_ATR=5.0, MIN_D=5, MAX_D=45, MAX_H=5.0, EDGE_FRAC=0.25, FLAT_MIN=5, AFTER=15, GAP_ATR=1.0,
         MAX_PER_LEG=2)


def find(d, a, M, p=P):
    H, L, A = d.high.values, d.low.values, a.values
    segs = [s for s in flat_segments(M, a) if s[1] - s[0] + 1 >= p["FLAT_MIN"]]
    out = []
    for s, e, sign in legs_from(d, zigzag(d, a)):
        p0 = L[s] if sign == 1 else H[s]
        p1 = H[e] if sign == 1 else L[e]
        size = abs(p1 - p0)
        if size < p["MIN_LEG_ATR"] * A[s] or s < N:
            continue
        lo_leg, hi_leg = min(p0, p1), max(p0, p1)
        cands = []
        for i in range(s + 1, e):
            for j in range(i + p["MIN_D"] - 1, min(e, i + p["MAX_D"])):
                lo, hi = L[i:j + 1].min(), H[i:j + 1].max()
                if hi - lo > p["MAX_H"] * A[i]:
                    break
                if lo - lo_leg < p["EDGE_FRAC"] * size or hi_leg - hi < p["EDGE_FRAC"] * size:
                    continue
                best = None
                for ta, tb, m in segs:
                    if tb < i or ta > j + p["AFTER"]:
                        continue
                    gap = 0.0 if lo <= m <= hi else min(abs(m - lo), abs(m - hi)) / A[j]
                    if gap <= p["GAP_ATR"] and (best is None or gap < best[0]):
                        best = (gap, ta, tb, m)
                if best:
                    if p.get("SORT", "long") == "long":
                        key = (best[0], -(j - i))
                    else:  # tight: سطح خط نزدیک، بعد بیشترین روز به ازای ارتفاع
                        key = (best[0], -(j - i + 1) / ((hi - lo) / A[i] + 1))
                    cands.append((key, -(j - i), i, j, lo, hi, best))
        chosen = []
        for c in sorted(cands):
            if len(chosen) >= p["MAX_PER_LEG"]:
                break
            if any(not (c[3] < o[2] or c[2] > o[3]) for o in chosen):
                continue
            chosen.append(c)
        for c in chosen:
            out.append({"i": c[2], "j": c[3], "lo": float(c[4]), "hi": float(c[5]), "dir": sign, "leg": (s, e),
                        "line": float(c[6][3]), "flat_from": c[6][1], "flat_to": c[6][2]})
    return sorted(out, key=lambda x: x["i"])


def user_boxes(d, sym):
    u = json.loads((OUT / "ichi2_user.json").read_text())
    out = []
    for lp in u["loops"]:
        if lp["sym"] != sym:
            continue
        x = d.loc[lp["from"]:lp["to"]]
        if len(x) < 2:
            continue
        x = x[(x.low <= lp["hi"]) & (x.high >= lp["lo"])]
        if len(x) < 2:
            continue
        out.append({"i": d.index.get_loc(x.index[0]), "j": d.index.get_loc(x.index[-1]),
                    "lo": max(lp["lo"], x.low.min()), "hi": min(lp["hi"], x.high.max())})
    return out


def match(a, b):
    ov = min(a["j"], b["j"]) - max(a["i"], b["i"]) + 1
    if ov <= 0:
        return False
    if ov < 0.3 * min(a["j"] - a["i"] + 1, b["j"] - b["i"] + 1):
        return False
    return a["lo"] <= b["hi"] and b["lo"] <= a["hi"]


def iou(a, b):
    t = max(0, min(a["j"], b["j"]) - max(a["i"], b["i"]) + 1) / (max(a["j"], b["j"]) - min(a["i"], b["i"]) + 1)
    q = max(0, min(a["hi"], b["hi"]) - max(a["lo"], b["lo"])) / (max(a["hi"], b["hi"]) - min(a["lo"], b["lo"]))
    return t * q


def evaluate(p=P, verbose=True):
    tot_u = hit_u = tot_m = hit_m = 0
    res = {}
    for sym in SYMS:
        d = load(sym)
        a = atr(d)
        M = (d.high.rolling(N).max() + d.low.rolling(N).min()) / 2
        nodes = find(d, a, M, p)
        ub = user_boxes(d, sym)
        hu = sum(any(match(u, n) for n in nodes) for u in ub)
        ious = [max([iou(u, n) for n in nodes] + [0]) for u in ub]
        res.setdefault("_iou", []).extend(ious)
        # دقت فقط در بازه‌هایی که کاربر دیده و گره کشیده (صفحه‌هایی با حلقه) معنا دارد؛ اینجا کل را گزارش می‌کنیم
        hm = sum(any(match(u, n) for u in ub) for n in nodes)
        tot_u += len(ub); hit_u += hu; tot_m += len(nodes); hit_m += hm
        res[sym] = (nodes, ub, d, M)
        if verbose:
            print(f"{sym}: user nodes {len(ub)}, found {hu} ({hu / max(1, len(ub)):.0%}); model nodes {len(nodes)}, "
                  f"matching a user node {hm}")
    res["iou"] = float(np.mean(res.pop("_iou")))
    if verbose:
        print(f"mean best IoU with your boxes: {res['iou']:.2f}")
        print(f"ALL: recall {hit_u}/{tot_u} = {hit_u / tot_u:.0%}; model nodes {tot_m}, of which on a user node {hit_m}")
    return hit_u / tot_u, tot_m, hit_m, res


def pdf():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.patches import Rectangle
    from .daily_nodes import candles, style
    _, _, _, res = evaluate(verbose=False)
    key = {}
    with PdfPages(OUT / "ichi_nodes3.pdf") as pp:
        fig, ax = plt.subplots(figsize=(11.7, 8.3))
        ax.axis("off")
        ax.text(0.03, 0.95, "Daily nodes v3 — learned from your marks on ichi_nodes2.pdf\n\n"
                "Node = a pause INSIDE a leg (not the range at the top/bottom of a move), with a flat Ichimoku-108 line\n"
                "at its level (inside the box or within 1 ATR), during the pause or up to 15 days after it.\n"
                "  - leg: daily zigzag, >= 5 ATR\n"
                "  - pause: 5-45 days, height <= 5 ATR, at least 25% of the leg away from both ends of the leg\n"
                "  - line: flat >= 5 days\n"
                "  - at most 2 nodes per leg (closest line first, then longest)\n\n"
                "Gold/pink box = model's node (up/down leg), numbered. Thin blue line = leg.\n"
                "Red dashed box = the node you circled last time (for comparison).\n"
                "Thick blue = flat part of the Ichimoku-108 line that confirms the node.", va="top", fontsize=11)
        pp.savefig(fig)
        plt.close(fig)
        for sym in SYMS:
            nodes, ub, d, M = res[sym]
            t = d.index
            for q, nd in enumerate(nodes):
                nd["name"] = f"{sym[:3]}-{q + 1}"
            key[sym] = [{"node": nd["name"], "dir": "up" if nd["dir"] == 1 else "down", "from": str(t[nd["i"]].date()),
                         "to": str(t[nd["j"]].date()), "lo": nd["lo"], "hi": nd["hi"], "line": nd["line"],
                         "leg": f"{t[nd['leg'][0]].date()}..{t[nd['leg'][1]].date()}"} for nd in nodes]
            for y0 in pd.date_range(t[N].normalize().replace(day=1), t[-1], freq="6MS"):
                y1 = y0 + pd.DateOffset(months=6)
                x = d.loc[y0:y1]
                if len(x) < 20:
                    continue
                fig, ax = plt.subplots(figsize=(16.5, 8.3))
                candles(ax, x, 0.7)
                ax.plot(M.loc[y0:y1].index, M.loc[y0:y1].values, color="#2962FF", lw=1.2)
                legs_drawn = set()
                for nd in nodes:
                    if t[nd["j"]] < y0 or t[nd["i"]] > y1:
                        continue
                    s_, e_ = nd["leg"]
                    if (s_, e_) not in legs_drawn:
                        legs_drawn.add((s_, e_))
                        ps = d.low.iat[s_] if nd["dir"] == 1 else d.high.iat[s_]
                        pe = d.high.iat[e_] if nd["dir"] == 1 else d.low.iat[e_]
                        ax.plot([t[s_], t[e_]], [ps, pe], color="navy", lw=1, alpha=.5)
                    x0, x1 = t[nd["i"]] - pd.Timedelta("12h"), t[nd["j"]] + pd.Timedelta("12h")
                    ax.add_patch(Rectangle((x0, nd["lo"]), x1 - x0, nd["hi"] - nd["lo"],
                                           color="gold" if nd["dir"] == 1 else "orchid", alpha=.55, zorder=2))
                    ax.plot([t[nd["flat_from"]], t[nd["flat_to"]]], [nd["line"]] * 2, color="#2962FF", lw=3.5,
                            alpha=.8, zorder=4)
                    ax.annotate(nd["name"], (x0, nd["hi"]), fontsize=9, fontweight="bold",
                                xytext=(0, 3), textcoords="offset points")
                for u in ub:
                    if t[u["j"]] < y0 or t[u["i"]] > y1:
                        continue
                    x0, x1 = t[u["i"]] - pd.Timedelta("12h"), t[u["j"]] + pd.Timedelta("12h")
                    ax.add_patch(Rectangle((x0, u["lo"]), x1 - x0, u["hi"] - u["lo"], fill=False, ec="red",
                                           ls="--", lw=1.3, zorder=5))
                ax.set_xlim(y0, y1)
                ax.set_ylim(x.low.min() * .95, x.high.max() * 1.04)
                style(ax, f"{sym} daily {y0.date()}..{(y1 - pd.Timedelta('1D')).date()} | v3 | "
                          "gold/pink = model node, red dashed = your node, thick blue = flat 108 line")
                fig.tight_layout()
                pp.savefig(fig)
                plt.close(fig)
    (OUT / "ichi_nodes3.json").write_text(json.dumps(key, indent=1))


if __name__ == "__main__":
    evaluate()
    if "--pdf" in sys.argv:
        pdf()
