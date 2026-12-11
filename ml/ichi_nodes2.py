"""گره معاملاتی = گرهی که خط صاف ایچیموکو 108 تأییدش کند (خط صاف و گره از نظر مکانی نزدیک هم).

خط M = (سقف ۱۰۸ روزه + کف ۱۰۸ روزه)/2.
۱. بخش صاف خط: ≥ FLAT_MIN روز پشت سر هم بدون تغییر M؛ بخش‌های پشت سر هم با اختلاف سطح ≤ 0.3 ATR یکی می‌شوند.
۲. برای هر بخش صاف با سطح m: روزهایی که کندلشان به نوار m ± BAND_ATR×ATR می‌رسد، از LOOKBACK روز قبل از شروع
   بخش صاف تا پایانش. خوشهٔ این روزها (فاصلهٔ مجاز بین روزها ≤ GAP روز) = ناحیهٔ استراحت در کنار خط.
   آخرین خوشهٔ ≥ MIN_DAYS روزه انتخاب می‌شود؛ جعبه = بالاترین سقف و پایین‌ترین کف آن روزها.
۳. خروج: بعد از جعبه، قیمت ≥ DEP_ATR×ATR از یک لبه دور شده باشد؛ جهت گره = جهت خروج.
python -m ml.ichi_nodes2 [--local]
"""
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from .daily_nodes import OUT, atr, candles, style  # noqa: E402
from .ichi_nodes import N, SYMS, load  # noqa: E402

FLAT_MIN, BOX_ATR, MIN_DAYS, DEP_ATR, DEP_BARS, LEG_DAYS, CONFIRM_DAYS, NEAR_LEG = 5, 4.0, 5, 2.0, 20, 90, 30, 0.25


def flat_segments(M, a):
    v = M.values
    segs, s = [], None
    for i in range(N, len(v)):
        if v[i] == v[i - 1]:
            s = i - 1 if s is None else s
        else:
            if s is not None and i - s >= FLAT_MIN:
                segs.append([s, i - 1, v[s]])
            s = None
    if s is not None and len(v) - s >= FLAT_MIN:
        segs.append([s, len(v) - 1, v[s]])
    out = []
    for sg in segs:
        if out and sg[0] - out[-1][1] <= 3 and abs(sg[2] - out[-1][2]) <= 0.3 * a.iat[sg[0]]:
            out[-1][1] = sg[1]
        else:
            out.append(sg)
    return out


def rest_zones(d, a):
    """ناحیه‌های استراحت: بلندترین پنجره‌های ≥ MIN_DAYS روزه با ارتفاع ≤ BOX_ATR×ATR، بدون هم‌پوشانی."""
    H, L, A, n = d.high.values, d.low.values, a.values, len(d)
    cands = []
    for i in range(N, n):
        lim = BOX_ATR * A[i - 1]
        hi, lo, j = H[i], L[i], i
        while j + 1 < n and max(hi, H[j + 1]) - min(lo, L[j + 1]) <= lim:
            j += 1
            hi, lo = max(hi, H[j]), min(lo, L[j])
        if j - i + 1 >= MIN_DAYS:
            cands.append((i, j, lo, hi))
    out = []
    for c in sorted(cands, key=lambda c: -(c[1] - c[0])):
        if any(not (c[1] < o[0] or c[0] > o[1]) for o in out):
            continue
        out.append(c)
    return sorted(out)


def find_nodes(d, a, M):
    H, L, A, n = d.high.values, d.low.values, a.values, len(d)
    segs = flat_segments(M, a)
    out = []
    for i, j, lo, hi in rest_zones(d, a):
        # خروج و اندازهٔ حرکت بعد از خروج (تا وقتی قیمت به جعبه برنگشته، حداکثر LEG_DAYS روز)
        sign, kd = 0, None
        for k in range(j + 1, min(n, j + 1 + DEP_BARS)):
            if H[k] - hi >= DEP_ATR * A[j]:
                sign, kd = 1, k
                break
            if lo - L[k] >= DEP_ATR * A[j]:
                sign, kd = -1, k
                break
        if not sign:
            continue
        ext = hi if sign == 1 else lo
        for k in range(kd, min(n, kd + LEG_DAYS)):
            if (sign == 1 and L[k] <= hi) or (sign == -1 and H[k] >= lo):
                break
            ext = max(ext, H[k]) if sign == 1 else min(ext, L[k])
        leg = abs(ext - (hi if sign == 1 else lo))
        best = None
        for ta, tb, m in segs:
            if tb < i or ta > j + CONFIRM_DAYS:
                continue
            gap = 0.0 if lo <= m <= hi else min(abs(m - lo), abs(m - hi))
            if gap <= NEAR_LEG * leg and (best is None or gap < best[0]):
                best = (gap, ta, tb, m)
        if best is None:
            continue
        out.append({"i": i, "j": j, "lo": float(lo), "hi": float(hi), "dir": sign, "dep": kd, "line": float(best[3]),
                    "flat_from": best[1], "flat_to": best[2], "gap_leg": round(best[0] / leg, 2) if leg else 0.0})
    return out


def main():
    key = {}
    meta = []
    with PdfPages(OUT / "ichi_nodes2.pdf") as pdf:
        fig, ax = plt.subplots(figsize=(11.7, 8.3))
        ax.axis("off")
        ax.text(0.03, 0.95, __doc__.split("python -m")[0].replace("۱.", "1.").replace("۲.", "2.").replace("۳.", "3."),
                va="top", fontsize=10)
        ax.text(0.03, 0.35, "Rule: a trading node is a rest zone confirmed by a flat Ichimoku-108 line.\n"
                "Box = the days whose candles reach the flat line's level (+-0.5 ATR), from 45 days before the\n"
                "line went flat until it moved again (gaps up to 3 days allowed). Then price must leave the box by\n"
                ">= 2 ATR within 20 days; the node's direction = the side price left on.\n\n"
                "Blue = Ichimoku 108 line; thick blue segment = the flat part that confirms the node.\n"
                "Gold box = node price left upward, pink = node price left downward.\n"
                "Please tell me only which node numbers are wrong and which nodes are missing.",
                va="top", fontsize=11)
        pdf.savefig(fig)
        plt.close(fig)
        for sym in SYMS:
            d = load(sym)
            a = atr(d)
            M = (d.high.rolling(N).max() + d.low.rolling(N).min()) / 2
            nodes = find_nodes(d, a, M)
            t = d.index
            for q, nd in enumerate(nodes):
                nd["name"] = f"{sym[:3]}-{q + 1}"
            key[sym] = [{"node": nd["name"], "dir": "up" if nd["dir"] == 1 else "down",
                         "from": str(t[nd["i"]].date()), "to": str(t[nd["j"]].date()), "lo": nd["lo"], "hi": nd["hi"],
                         "line": nd["line"], "flat": f"{t[nd['flat_from']].date()}..{t[nd['flat_to']].date()}"}
                        for nd in nodes]
            for y0 in pd.date_range(t[N].normalize().replace(day=1), t[-1], freq="6MS"):
                y1 = y0 + pd.DateOffset(months=6)
                x = d.loc[y0:y1]
                if len(x) < 20:
                    continue
                fig, ax = plt.subplots(figsize=(16.5, 8.3))
                candles(ax, x, 0.7)
                ax.plot(M.loc[y0:y1].index, M.loc[y0:y1].values, color="#2962FF", lw=1.2)
                for nd in nodes:
                    if t[nd["j"]] < y0 or t[nd["i"]] > y1:
                        continue
                    x0, x1 = t[nd["i"]] - pd.Timedelta("12h"), t[nd["j"]] + pd.Timedelta("12h")
                    ax.add_patch(Rectangle((x0, nd["lo"]), x1 - x0, nd["hi"] - nd["lo"],
                                           color="gold" if nd["dir"] == 1 else "orchid", alpha=.45, zorder=2))
                    ax.plot([t[nd["flat_from"]], t[nd["flat_to"]]], [nd["line"]] * 2, color="#2962FF", lw=3.5,
                            alpha=.8, zorder=4)
                    ax.annotate(nd["name"], (x0, nd["hi"]), fontsize=9, fontweight="bold",
                                xytext=(0, 3), textcoords="offset points")
                ax.set_xlim(y0, y1)
                ax.set_ylim(x.low.min() * .95, x.high.max() * 1.04)
                style(ax, f"{sym} daily {y0.date()}..{(y1 - pd.Timedelta('1D')).date()} | blue = Ichimoku 108 line "
                          "(thick = flat part confirming a node) | gold = node left upward, pink = left downward")
                fig.tight_layout()
                pdf.savefig(fig)
                b = ax.get_position()
                meta.append({"page": len(meta) + 2, "sym": sym, "xlim": list(ax.get_xlim()), "ylim": list(ax.get_ylim()),
                             "pos": [b.x0, b.y0, b.x1, b.y1]})
                plt.close(fig)
            print(sym, len(nodes), "nodes")
    (OUT / "ichi_nodes2.json").write_text(json.dumps(key, indent=1))
    (OUT / "ichi_nodes2_pages.json").write_text(json.dumps(meta))


if __name__ == "__main__":
    main()
