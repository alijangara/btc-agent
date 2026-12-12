"""گره‌های روزانه با کمک محل تقریبی (کاربر ۲۰۲۶-۱۲-۱۲: «هدف یاد دادن مکان تقریبی گره‌ها بود»؛ گره می‌تواند قبل یا
بعد از عبور باشد).
1) خطوط قله/دره (ml.swing_levels) و شکست‌ها (ml.breakouts، قانون دور ۲) = محدودهٔ جست‌وجو.
2) در هر محدوده (از FIRST_PAD روز قبل از اولین عبور تا PAD روز بعد از آخرین عبور، داخل همان لگ) طولانی‌ترین مکث:
   پنجرهٔ MIN_D..MAX_D روزه با ارتفاع ≤ H_ATR×ATR و حرکت خالص ≤ NET×ارتفاع که خط از داخلش بگذرد. مساوی → جعبهٔ کوتاه‌تر.
3) سه شرط سخت‌گیرانه (ml.visual_nodes.confirm): خط ۱۰۸ صاف، داخل لگ، ادامهٔ حرکت → سبز / خاکستری.
python -m ml.zone_nodes [start]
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

from .breakouts import SYMS, breakouts  # noqa: E402
from .bt_strategy import load  # noqa: E402
from .daily_nodes import OUT, atr  # noqa: E402
from .swing_levels import fmt, legs, levels, pivots  # noqa: E402
from .visual_nodes import base, confirm, flat_runs  # noqa: E402

N = 108
META = []
PAD, MIN_D, MAX_D, H_ATR, NET = 25, 3, 30, 3.0, 0.4


def find_node(d, a, lo_i, hi_i, p):
    H, L, O, C = d.high.values, d.low.values, d.open.values, d.close.values
    best = None
    for i in range(lo_i, hi_i - MIN_D + 2):
        for j in range(i + MIN_D - 1, min(hi_i, i + MAX_D - 1) + 1):
            lo, hi = L[i:j + 1].min(), H[i:j + 1].max()
            A = a.iat[j]
            if hi - lo > H_ATR * A:
                break
            if not (lo <= p <= hi):
                continue
            if abs(C[j] - O[i]) > NET * (hi - lo):  # مکث = حرکت خالص کم نسبت به ارتفاع جعبه (نه سرازیری)
                continue
            key = (j - i + 1, -(hi - lo) / A)
            if best is None or key > best[0]:
                best = (key, i, j)
    return best


def main():
    start = sys.argv[1] if len(sys.argv) > 1 else "2023-10-01"
    allnodes = {}
    with PdfPages(OUT / "zone_nodes_all.pdf") as pp:
        fig, ax = plt.subplots(figsize=(11.7, 8.3))
        ax.axis("off")
        ax.text(0.03, 0.95,
                "Daily nodes found inside the breakout zones (where a big leg crosses a peak/trough line)\n\n"
                "Teal lines = peak/trough levels. Faint red band = breakout zone (the search area).\n"
                "Box = the longest pause in that zone (3-30 days, height <= 3 ATR, net move <= 40% of its height) that the line passes through.\n"
                "Green = passes the 3 checks (flat 108 line at the level, inside the leg, price continued);\n"
                "grey = fails (failed checks written on the box). Thick blue = flat 108 line used.\n\n"
                "Please: tick right nodes, cross wrong ones, redraw boxes that are the wrong size or place.",
                va="top", fontsize=12)
        pp.savefig(fig)
        plt.close(fig)
        for sym in SYMS:
            _, dall = load(sym)
            i0 = dall.index.searchsorted(pd.Timestamp(start, tz="UTC"))
            a = atr(dall)
            M = (dall.high.rolling(N).max() + dall.low.rolling(N).min()) / 2
            runs = flat_runs(M)
            Lv = [p for p, _, _ in levels(pivots(dall.iloc[i0:], 10), 0.015, 0.15, 2)]
            bo = [b for b in breakouts(dall, i0, Lv) if b["state"] == "confirmed"]
            lg = legs(dall)
            t = dall.index
            nodes = []
            for b in bo:
                k, f, s = b["k"], b["first"], b["dir"]
                la, lb, _ = [x for x in lg if x[0] <= k <= x[1]][0]
                lo_i, hi_i = max(la + 1, f - PAD), min(lb - 1, k + PAD)
                fnd = find_node(dall, a, lo_i, hi_i, b["level"])
                if fnd is None:
                    continue
                _, i, j = fnd
                if any(not (j < n["i"] or i > n["j"]) for n in nodes):
                    continue
                nd = {"dir": "up" if s == 1 else "down", "from": str(t[i].date()), "to": str(t[j].date()),
                      "leg": [str(t[la].date()), str(t[lb].date())], "level": b["level"],
                      "zone": [str(t[f].date()), str(t[k].date())]}
                nodes.append(confirm(dall, a, M, runs, nd))
            nodes.sort(key=lambda n: n["i"])
            c = sym[:-4]
            for n_, nd in enumerate(nodes, 1):
                nd["name"] = f"{c}-Z{n_}"
            allnodes[sym] = [{k: v for k, v in n.items() if k in ("name", "dir", "from", "to", "leg", "level", "zone",
                                                                     "lo", "hi", "line_ok", "inside", "continued",
                                                                     "confirmed")} for n in nodes]
            pages = [(y0, y0 + pd.DateOffset(months=6)) for y0 in
                     pd.date_range(t[i0].normalize().replace(day=1), t[-1], freq="6MS")]
            for k_, (y0, y1) in enumerate(pages, 1):
                fig, ax = plt.subplots(figsize=(16.5, 8.3))
                base(ax, dall, M, y0, y1, f"{sym} daily {y0.date()}..{(y1 - pd.Timedelta('1D')).date()} | "
                                          "teal = peak/trough lines | red band = breakout zone | "
                                          "green node = passes checks, grey = fails")
                yl = ax.get_ylim()
                for p in Lv:
                    if yl[0] < p < yl[1]:
                        ax.axhline(p, color="#00897b", lw=1.6, alpha=.8)
                        ax.text(y1, p, f" {fmt(p)}", fontsize=7, color="#00695c", va="bottom")
                for b in bo:
                    x0, x1 = t[b["first"]] - pd.Timedelta("3D"), t[b["k"]] + pd.Timedelta("3D")
                    if x1 < y0 or x0 > y1:
                        continue
                    ax.add_patch(Rectangle((x0, b["level"] * 0.97), x1 - x0, b["level"] * 0.06, color="red",
                                           alpha=.12, lw=0))
                for nd in nodes:
                    if t[nd["j"]] < y0 or t[nd["i"]] > y1:
                        continue
                    x0, x1 = t[nd["i"]] - pd.Timedelta("12h"), t[nd["j"]] + pd.Timedelta("12h")
                    ok = nd["confirmed"]
                    ax.add_patch(Rectangle((x0, nd["lo"]), x1 - x0, nd["hi"] - nd["lo"],
                                           color="limegreen" if ok else "grey", alpha=.35, zorder=2))
                    if nd["flat"]:
                        ax.plot([t[nd["flat"][0]], t[nd["flat"][1]]], [nd["line"]] * 2, color="#2962FF", lw=3.5,
                                alpha=.8)
                    fails = [c_ for c_ in ("line", "inside", "continued") if not nd[c_ if c_ != "line" else "line_ok"]]
                    ax.annotate(nd["name"] + ("" if ok else " (" + ", ".join(fails) + ")"), (x0, nd["hi"]),
                                fontsize=8, fontweight="bold", xytext=(0, 3), textcoords="offset points")
                fig.tight_layout()
                pp.savefig(fig)
                bb = ax.get_position()
                META.append({"sym": sym, "xlim": list(ax.get_xlim()), "ylim": list(ax.get_ylim()),
                             "pos": [bb.x0, bb.y0, bb.x1, bb.y1]})
                plt.close(fig)
            print(sym, len(bo), "zones,", len(nodes), "nodes,", sum(n["confirmed"] for n in nodes), "green")
    (OUT / "zone_nodes_all.json").write_text(json.dumps(allnodes, indent=1))
    (OUT / "zone_nodes_all_meta.json").write_text(json.dumps(META))


if __name__ == "__main__":
    main()
