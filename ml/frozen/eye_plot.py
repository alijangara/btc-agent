"""Draws the charts of the eye test from eye_charts.json: python eye_plot.py FIRST LAST OUTDIR [charts file] [name prefix]"""
import json
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

S, I, M, G, RED, GRN, BLU, BAND = "#fcfcfb", "#0b0b0b", "#52514e", "#e1e0d9", "#d03b3b", "#0ca30c", "#2a78d6", "#4a3aa7"


def panel(a, bars, c, lo, hi, main):
    w = .36
    for i, (o, h, l, cl) in enumerate(bars):
        up = cl >= o
        a.plot([i, i], [l, h], color=M, lw=.8, zorder=3)
        a.add_patch(plt.Rectangle((i - w, min(o, cl)), 2 * w, max(abs(cl - o), (hi - lo) * .0006), fc=S if up else M, ec=M, lw=.8, zorder=4))
    n = len(bars)
    g = sorted(c["green"])
    for v in c["red"]:
        if lo < v < hi and abs(v - 100) > 1e-3:
            a.axhline(v, color=RED, lw=.8, alpha=.55, zorder=2)
    a.axhline(100, color=RED, lw=2, zorder=5)
    for v in g:
        if lo < v < hi:
            a.axhline(v, color=GRN, lw=2, zorder=2)
    for p, q in zip(g[:-1], g[1:]):
        for f in (1 / 3, 2 / 3):
            v = p + (q - p) * f
            if lo < v < hi:
                a.axhline(v, color=BLU, lw=1.3, ls=(0, (5, 4)), zorder=2)
    s, b = c["dir"], abs(c["E"] - 100)
    a.axhspan(100 - b, 100 + b, color=BAND, alpha=.13, lw=0, zorder=1)
    a.scatter(n + (1.5 if main else 2), c["E"], marker="^" if s == 1 else "v", s=130 if main else 60, color=I, zorder=7, clip_on=False)
    a.set_xlim(-1, n + n * .05)
    a.set_ylim(lo, hi)
    a.grid(axis="y", color=G, lw=.6)
    a.set_axisbelow(True)
    for z in ("top", "right", "left"):
        a.spines[z].set_visible(False)
    a.spines["bottom"].set_color("#c3c2b7")
    a.tick_params(colors=M, length=0, labelsize=10)


def draw(c, path):
    s, b = c["dir"], abs(c["E"] - 100)
    E, ST, T = c["E"], 100 - s * b, c["E"] + s * 4 * b
    f, (a, d) = plt.subplots(2, 1, figsize=(9, 13), dpi=110, facecolor=S, gridspec_kw={"height_ratios": [1.75, 1]})
    for ax in (a, d):
        ax.set_facecolor(S)
    x = c["h1"]
    lo, hi = min(min(z[2] for z in x), T, ST), max(max(z[1] for z in x), T, ST)
    e = (hi - lo) * .04
    panel(a, x, c, lo - e, hi + e, True)
    for v, t in ((T, "Target 2R"), (ST, "Stop"), (E, "Entry")):
        a.plot([len(x) * .86, len(x) * 1.045], [v, v], color=I, lw=1.3, ls="-", zorder=6)
        a.text(len(x) * .855, v, t, ha="right", va="center", fontsize=10.5, color=I, zorder=8, bbox=dict(boxstyle="round,pad=.15", fc=S, ec="none", alpha=.85))
    k = [len(x) - 24 * i for i in range(10, -1, -2)]
    a.set_xticks(k, ["now" if i == 0 else f"-{i} days" for i in range(10, -1, -2)])
    y = c["h6"]
    lo, hi = min(z[2] for z in y), max(z[1] for z in y)
    e = (hi - lo) * .05
    panel(d, y, c, lo - e, hi + e, False)
    m = len(y) / 4
    st = [i for i in (90, 60, 30, 0) if i * 4 <= len(y) + 2]
    d.set_xticks([len(y) - i * 4 for i in st], ["now" if i == 0 else f"-{i} days" for i in st])
    f.text(.06, .972, f"Chart {c['q']}: {'BUY' if s == 1 else 'SELL'}?", fontsize=20, color=I, weight="bold")
    f.text(.06, .953, "Price came back to the broken red line for the first time. Red line = 100.", fontsize=11, color=M)
    a.set_title("1h candles, last 10 days", loc="left", fontsize=11.5, color=I)
    d.set_title("6h candles, last 90 days", loc="left", fontsize=11.5, color=I)
    f.legend(handles=[Line2D([], [], color=RED, lw=2, label="Red line"), Line2D([], [], color=GRN, lw=2, label="Green line"), Line2D([], [], color=BLU, lw=1.3, ls="--", label="1/3 and 2/3"), Patch(fc=BAND, alpha=.2, label="Band")],
             loc="upper left", bbox_to_anchor=(.05, .949), ncol=4, frameon=False, fontsize=10.5, labelcolor=M)
    f.subplots_adjust(left=.07, right=.98, top=.9, bottom=.03, hspace=.13)
    f.savefig(path)
    plt.close(f)


if __name__ == "__main__":
    p, q, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    c = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), sys.argv[4] if len(sys.argv) > 4 else "eye_charts.json")))
    pre = sys.argv[5] if len(sys.argv) > 5 else "chart"
    for i in range(p, q + 1):
        draw(c[str(i)], f"{out}/{pre}_{i:02d}.png")
