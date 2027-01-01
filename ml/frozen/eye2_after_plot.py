"""Draws the charts of eye2_after.py: python eye2_after_plot.py DATA.json OUTDIR"""
import json
import os
import sys

import eye_plot as P
import pandas as pd

plt, here = P.plt, os.path.dirname(os.path.abspath(__file__)) + "/"
C = json.load(open(here + "eye2_charts.json"))
for q, d in json.load(open(sys.argv[1])).items():
    s, p, n, c = d["dir"], d["line"], len(d["bars"]), dict(C[q])
    x = [[v / p * 100 for v in z] for z in d["bars"]]
    c["E"] = d["E"] / p * 100
    b = abs(c["E"] - 100)
    E, ST, T = c["E"], 100 - s * b, c["E"] + s * 4 * b
    lo, hi = min(min(z[2] for z in x), T, ST), max(max(z[1] for z in x), T, ST)
    e = (hi - lo) * .05
    f, a = plt.subplots(figsize=(9, 9.5), dpi=110, facecolor=P.S)
    a.set_facecolor(P.S)
    P.panel(a, x, c, lo - e, hi + e, True)
    a.collections[-1].remove()  # the entry marker of the quiz picture
    a.axvspan(d["k"] - .5, n * 1.05, color="#000000", alpha=.035, lw=0, zorder=0)
    a.axvline(d["k"] - .5, color=P.M, lw=1, ls=":", zorder=3)
    for v, t in ((T, "Target 2R"), (ST, "Stop"), (E, "Entry")):
        a.plot([d["k"], n * 1.045], [v, v], color=P.I, lw=1.3, zorder=6)
        a.text(n * 1.045, v, t, ha="right", va="bottom", fontsize=10.5, color=P.I, zorder=8, bbox=dict(boxstyle="round,pad=.12", fc=P.S, ec="none", alpha=.85))
    a.scatter(d["k"], E, marker="^" if s == 1 else "v", s=150, color=P.I, zorder=9)
    win = d["st"] == "target"
    a.scatter(d["x"], T if win else ST, marker="o" if win else "X", s=150, color=P.GRN if win else P.RED, ec=P.S, lw=1.5, zorder=9)
    t0 = pd.Timestamp(d["t0"])
    step = max(1, round(n / 24 / 6))
    k = [i for i in range(0, n, 24 * step)]
    a.set_xticks(k, [f"{t0 + pd.Timedelta(hours=i):%-d %b}" for i in k])
    hrs = (pd.Timestamp(d["exit"]) - pd.Timestamp(d["fill"])).total_seconds() / 3600
    f.text(.07, .955, f"Chart {q}: {d['sym'].replace('USDT', '')} {'BUY' if s == 1 else 'SELL'}, {'WON' if win else 'LOST'} {d['r']:+.1f}R", fontsize=19, color=P.I, weight="bold")
    f.text(.07, .928, f"Entry {d['fill']} UTC, closed after {hrs / 24:.1f} days. 1h candles, red line = 100.", fontsize=11, color=P.M)
    f.text(.07, .905, "Grey side = what you could not see. Triangle = entry, " + ("green dot = target." if win else "red cross = stop."), fontsize=11, color=P.M)
    f.subplots_adjust(left=.07, right=.98, top=.885, bottom=.045)
    f.savefig(f"{sys.argv[2]}/yes_{int(q):02d}_{d['sym']}.png")
    plt.close(f)
