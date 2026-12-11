"""گره‌های روزانه با چشم (انتخاب دستی Claude از روی تصویر) + تأیید عددی.

مرحلهٔ ۱ (--pages): چارت‌های خام شش‌ماهه با خط ایچیموکو 108 و شبکهٔ تاریخ هفتگی → /tmp/vis_<coin>/pNN.png
مرحلهٔ ۲ (--final): انتخاب‌ها از data/ml/visual_<coin>_picks.json خوانده می‌شود: هر گره = بازهٔ تاریخ + جهت لگ
   + شروع و پایان لگ. جعبهٔ گره با کندل‌های همان بازه دقیق می‌شود (بالاترین سقف / پایین‌ترین کف).
   تأیید عددی:
     line: بخشی از خط 108 که ≥۵ روز صاف است، از ۲۰ روز قبل تا ۲۰ روز بعد از گره، در سطح قیمت گره
           (داخل جعبه یا ≤ 0.5 ATR از لبه) — لازم نیست از درون گره بگذرد
     inside: لبه‌های جعبه دست‌کم ۱۵٪ اندازهٔ لگ از سر و تهِ لگ فاصله دارند
     continued: قیمت بعد از گره دست‌کم ۱ برابر ارتفاع گره در جهت لگ از لبهٔ دور گره جلو رفته
   خروجی: data/ml/visual_<coin>.pdf و visual_<coin>.json
python -m ml.visual_nodes BNBUSDT --pages | --final  [--local]
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

from .daily_nodes import OUT, atr, candles  # noqa: E402
from .ichi_nodes import N, load  # noqa: E402


def pages(d):
    t = d.index
    return [(y0, y0 + pd.DateOffset(months=6)) for y0 in pd.date_range(t[N].normalize().replace(day=1), t[-1], freq="6MS")]


def base(ax, d, M, y0, y1, title):
    x = d.loc[y0:y1]
    candles(ax, x, 0.7)
    ax.plot(M.loc[y0:y1].index, M.loc[y0:y1].values, color="#2962FF", lw=1.3)
    ax.set_xlim(y0, y1)
    ax.set_ylim(x.low.min() * .95, x.high.max() * 1.04)
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO, interval=1))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=20))
    ax.yaxis.tick_right()
    ax.tick_params(labelsize=6)
    ax.grid(alpha=.25)
    ax.set_title(title, fontsize=9)
    for lab in ax.get_xticklabels():
        lab.set_rotation(90)


def flat_runs(M):
    v = M.values
    runs, s = [], None
    for i in range(1, len(v)):
        if v[i] == v[i - 1] and not np.isnan(v[i]):
            s = i - 1 if s is None else s
        else:
            if s is not None:
                runs.append((s, i - 1, v[s]))
            s = None
    if s is not None:
        runs.append((s, len(v) - 1, v[s]))
    return [r for r in runs if r[1] - r[0] + 1 >= 5]


def confirm(d, a, M, runs, nd):
    t = d.index
    i, j = t.get_indexer([pd.Timestamp(nd["from"], tz="UTC")], method="bfill")[0], \
        t.get_indexer([pd.Timestamp(nd["to"], tz="UTC")], method="ffill")[0]
    lo, hi = d.low.iloc[i:j + 1].min(), d.high.iloc[i:j + 1].max()
    s = t.get_indexer([pd.Timestamp(nd["leg"][0], tz="UTC")], method="nearest")[0]
    e = t.get_indexer([pd.Timestamp(nd["leg"][1], tz="UTC")], method="nearest")[0]
    sign = 1 if nd["dir"] == "up" else -1
    w0, w1 = max(0, s - 3), min(len(d) - 1, s + 3)
    p0 = d.low.iloc[w0:w1 + 1].min() if sign == 1 else d.high.iloc[w0:w1 + 1].max()
    w0, w1 = max(0, e - 3), min(len(d) - 1, e + 3)
    p1 = d.high.iloc[w0:w1 + 1].max() if sign == 1 else d.low.iloc[w0:w1 + 1].min()
    size = abs(p1 - p0)
    A = a.iat[j]
    # خط «حمایت» می‌کند: بخشی صاف (≥۵ روز) در سطح قیمت گره (داخل جعبه یا ≤ 0.5 ATR از لبه‌ها)، از ۲۰ روز قبل
    # تا ۲۰ روز بعد از گره؛ لازم نیست از درون گره رد شود (اصلاح کاربر روی BNB)
    best = None
    for ra, rb, m in runs:
        if rb < i - 20 or ra > j + 20:
            continue
        gap = 0.0 if lo <= m <= hi else min(abs(m - lo), abs(m - hi)) / A
        dt = 0 if not (rb < i or ra > j) else (i - rb if rb < i else ra - j)
        if gap <= 0.5 and (best is None or (dt, gap) < (best[4], best[0])):
            best = (gap, ra, rb, m, dt)
    line_ok = best is not None
    inside = min(lo, hi) - min(p0, p1) >= 0.15 * size and max(p0, p1) - max(lo, hi) >= 0.15 * size
    far = hi if sign == 1 else lo
    after = d.iloc[j + 1:min(len(d), j + 61)]
    ext = (after.high.max() if sign == 1 else after.low.min()) if len(after) else far
    continued = sign * (ext - far) >= (hi - lo)
    return {**nd, "i": int(i), "j": int(j), "lo": float(lo), "hi": float(hi), "s": int(s), "e": int(e),
            "p0": float(p0), "p1": float(p1), "line": None if best is None else float(best[3]),
            "line_gap_atr": None if best is None else round(best[0], 2),
            "flat": None if best is None else [int(best[1]), int(best[2])],
            "line_ok": bool(line_ok), "inside": bool(inside), "continued": bool(continued),
            "confirmed": bool(line_ok and inside and continued)}


def main():
    sym = sys.argv[1]
    coin = sym[:-4].lower()
    d = load(sym)
    a = atr(d)
    M = (d.high.rolling(N).max() + d.low.rolling(N).min()) / 2
    if "--pages" in sys.argv:
        out = Path(f"/tmp/vis_{coin}")
        out.mkdir(exist_ok=True)
        for k, (y0, y1) in enumerate(pages(d), 1):
            fig, ax = plt.subplots(figsize=(16.5, 8.3))
            base(ax, d, M, y0, y1, f"{sym} daily P{k} {y0.date()}..{(y1 - pd.Timedelta('1D')).date()} | blue = Ichimoku 108")
            fig.tight_layout()
            fig.savefig(out / f"p{k:02d}.png", dpi=80)
            plt.close(fig)
        print(len(pages(d)), "pages")
        return
    picks = json.loads((OUT / f"visual_{coin}_picks.json").read_text())
    runs = flat_runs(M)
    nodes = [confirm(d, a, M, runs, nd) for nd in picks]
    for k, nd in enumerate(nodes, 1):
        nd["name"] = f"{coin.upper()}-{k}"
    t = d.index
    meta = []
    with PdfPages(OUT / f"visual_{coin}.pdf") as pp:
        fig, ax = plt.subplots(figsize=(11.7, 8.3))
        ax.axis("off")
        nc = sum(n["confirmed"] for n in nodes)
        ax.text(0.03, 0.95,
                f"{sym} daily — nodes picked by eye (Claude), then checked with numbers\n\n"
                f"{len(nodes)} nodes picked; {nc} pass all three checks.\n\n"
                "Picking (by eye): find the leg (a clear one-direction move), then the pause INSIDE it where price\n"
                "slowed down before continuing; the flat Ichimoku-108 line should sit at or next to the pause.\n\n"
                "Checks (numbers):\n"
                "  line      - a flat (>= 5 days) part of the 108 line at the node's price level (inside the box or\n"
                "              within 0.5 ATR), from 20 days before to 20 days after the node (need not pass through it)\n"
                "  inside    - the box is at least 15% of the leg away from both ends of the leg\n"
                "  continued - after the pause price went on in the leg direction by at least one box height\n\n"
                "Green box = passes all checks. Grey box = fails at least one (failed checks are written on it).\n"
                "Thin line = the leg I saw. Thick blue = the flat part of the 108 line used for the check.\n\n"
                "Please: tick the right nodes, cross the wrong ones, circle the ones I missed.",
                va="top", fontsize=11)
        pp.savefig(fig)
        plt.close(fig)
        for k, (y0, y1) in enumerate(pages(d), 1):
            fig, ax = plt.subplots(figsize=(16.5, 8.3))
            base(ax, d, M, y0, y1, f"{sym} daily P{k} {y0.date()}..{(y1 - pd.Timedelta('1D')).date()} | "
                                   "green = node passes checks, grey = fails | thin line = leg | thick blue = flat 108 line")
            for nd in nodes:
                if t[nd["j"]] < y0 or t[nd["i"]] > y1:
                    continue
                ax.plot([t[nd["s"]], t[nd["e"]]], [nd["p0"], nd["p1"]], color="navy", lw=1, alpha=.6)
                x0, x1 = t[nd["i"]] - pd.Timedelta("12h"), t[nd["j"]] + pd.Timedelta("12h")
                ok = nd["confirmed"]
                ax.add_patch(Rectangle((x0, nd["lo"]), x1 - x0, nd["hi"] - nd["lo"],
                                       color="limegreen" if ok else "grey", alpha=.35, zorder=2))
                if nd["flat"]:
                    ax.plot([t[nd["flat"][0]], t[nd["flat"][1]]], [nd["line"]] * 2, color="#2962FF", lw=3.5, alpha=.8)
                fails = [c for c in ("line", "inside", "continued") if not nd[c if c != "line" else "line_ok"]]
                ax.annotate(nd["name"] + ("" if ok else " (" + ", ".join(fails) + ")"), (x0, nd["hi"]),
                            fontsize=8, fontweight="bold", xytext=(0, 3), textcoords="offset points")
            fig.tight_layout()
            pp.savefig(fig)
            b = ax.get_position()
            meta.append({"page": k + 1, "sym": sym, "xlim": list(ax.get_xlim()), "ylim": list(ax.get_ylim()),
                         "pos": [b.x0, b.y0, b.x1, b.y1]})
            plt.close(fig)
    (OUT / f"visual_{coin}_pages.json").write_text(json.dumps(meta))
    keep = ["name", "dir", "from", "to", "leg", "lo", "hi", "line", "line_gap_atr", "line_ok", "inside", "continued",
            "confirmed", "note"]
    (OUT / f"visual_{coin}.json").write_text(json.dumps([{k: n.get(k) for k in keep} for n in nodes], indent=1))
    print(f"{len(nodes)} picked, {sum(n['confirmed'] for n in nodes)} confirmed")
    for n in nodes:
        print(n["name"], n["from"], n["to"], n["dir"], f"{n['lo']:.4g}-{n['hi']:.4g}", "line", n["line_gap_atr"],
              "inside", n["inside"], "cont", n["continued"])


if __name__ == "__main__":
    main()
