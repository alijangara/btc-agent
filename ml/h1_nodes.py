"""گره‌های معاملاتی ۱ساعته بین گره مقاومت و حمایت روزانه (انتخاب با چشم، تأیید با خط ایچیموکو 108 ساعته).

--pages: برای هر ماهی که قیمت ≥ 50 ساعت در محدودهٔ بین گره حمایت و مقاومت روزانه بوده یک صفحهٔ ۱ساعته
         (+ صفحهٔ اخیر)، با محور قیمت ثابت → /tmp/h1_<coin>/
--final: انتخاب‌ها از data/ml/h1_<coin>_picks.json → جعبه با کندل‌های ۱ساعتهٔ همان بازه دقیق می‌شود،
         بررسی خط: بخشی ≥ 5 کندل صاف از خط 108 ساعته در سطح گره (داخل جعبه یا ≤ 0.5 ATR1h)،
         از ۲۰ کندل قبل تا ۲۰ کندل بعد. خروجی data/ml/h1_<coin>.pdf / .json
         صفحهٔ آخر: همهٔ گره‌ها روی یک محور قیمت (برای دیدن هم‌راستایی سطح‌ها در طول زمان).
python -m ml.h1_nodes BNBUSDT --pages|--final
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
from .visual_nodes import flat_runs  # noqa: E402

N = 108


def setup(sym):
    h = pd.read_csv(OUT / "coin" / f"{sym}_1h.csv.gz", index_col=0, parse_dates=True)
    sr = json.loads((OUT / "sr_today.json").read_text())[sym]
    R = [n for n in sr["nodes"] if n["role"] == "R"][0]
    S = [n for n in sr["nodes"] if n["role"] == "S"][0]
    M = (h.high.rolling(N).max() + h.low.rolling(N).min()) / 2
    return h, R, S, M


def windows(h, R, S):
    inb = (h.low <= R["lo"]) & (h.high >= S["hi"])
    m = inb.resample("MS").sum()
    wins = [(t - pd.Timedelta("3D"), t + pd.DateOffset(months=1) + pd.Timedelta("3D")) for t, v in m.items()
            if v >= 50 and t < h.index[-1] - pd.Timedelta("45D")]
    wins.append((h.index[-1] - pd.Timedelta("30D"), h.index[-1] + pd.Timedelta("2D")))
    return wins


def draw(ax, h, M, R, S, a0, b0, title):
    x = h.loc[a0:b0]
    candles(ax, x, 0.03)
    ax.plot(M.loc[a0:b0].index, M.loc[a0:b0].values, color="#2962FF", lw=1.1)
    for nd, c in ((R, "tomato"), (S, "mediumseagreen")):
        ax.axhspan(nd["lo"], nd["hi"], color=c, alpha=.12)
    ax.set_xlim(a0, b0)
    ax.set_ylim(S["lo"], R["hi"])
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=1))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=26))
    ax.yaxis.tick_right()
    ax.tick_params(labelsize=6)
    for lab in ax.get_xticklabels():
        lab.set_rotation(90)
    ax.grid(alpha=.25)
    ax.set_title(title, fontsize=9)


def levels(grid, cnt, frac=0.8):
    """بازه‌های قیمتی که تعداد گره‌های پوشاننده ≥ frac × بیشینه است (سطح‌های هم‌راستا)."""
    thr = frac * cnt.max()
    out, s = [], None
    for g, c in zip(grid, cnt):
        if c >= thr and s is None:
            s = g
        if c < thr and s is not None:
            out.append((s, prev))
            s = None
        prev = g
    if s is not None:
        out.append((s, grid[-1]))
    return out


def confirm(h, a, runs, nd):
    t = h.index
    i = t.get_indexer([pd.Timestamp(nd["from"], tz="UTC")], method="bfill")[0]
    j = t.get_indexer([pd.Timestamp(nd["to"], tz="UTC")], method="ffill")[0]
    lo, hi = float(h.low.iloc[i:j + 1].min()), float(h.high.iloc[i:j + 1].max())
    A = a.iat[j]
    best = None
    for ra, rb, m in runs:
        if rb < i - 20 or ra > j + 20:
            continue
        gap = 0.0 if lo <= m <= hi else min(abs(m - lo), abs(m - hi)) / A
        dt = 0 if not (rb < i or ra > j) else (i - rb if rb < i else ra - j)
        if gap <= 0.5 and (best is None or (dt, gap) < (best[4], best[0])):
            best = (gap, ra, rb, m, dt)
    # حالت سخت‌گیرانه (مثل روزانه): لگ خودکار = دورترین نقطهٔ مخالف در LEG_H کندل قبل و دورترین نقطه در جهت گره
    # در LEG_H کندل بعد؛ inside = جعبه دست‌کم ۱۵٪ لگ از دو سر آن فاصله دارد؛ continued = بعد از گره دست‌کم یک
    # ارتفاع گره در جهت لگ ادامه داده. گره در حال شکل‌گیری (هنوز تمام نشده) = continued غلط.
    LEG_H = 72
    sign = {"up": 1, "down": -1}.get(nd.get("dir"))
    if sign is None:
        c0 = h.close.iat[max(0, i - 24)]
        sign = -1 if h.close.iat[i] < c0 else 1
    pre = h.iloc[max(0, i - LEG_H):i]
    post = h.iloc[j + 1:j + 1 + LEG_H]
    p0 = (pre.low.min() if sign == 1 else pre.high.max()) if len(pre) else (lo if sign == 1 else hi)
    p1 = (post.high.max() if sign == 1 else post.low.min()) if len(post) else (hi if sign == 1 else lo)
    size = abs(p1 - p0)
    inside = size > 0 and min(lo, hi) - min(p0, p1) >= 0.15 * size and max(p0, p1) - max(lo, hi) >= 0.15 * size
    far = hi if sign == 1 else lo
    forming = j >= len(h) - 3
    continued = (not forming) and sign * (p1 - far) >= (hi - lo)
    line_ok = best is not None
    return {**nd, "i": int(i), "j": int(j), "lo": lo, "hi": hi, "line_ok": line_ok, "dir_used": "up" if sign == 1 else "down",
            "inside": bool(inside), "continued": bool(continued), "forming": bool(forming),
            "confirmed": bool(line_ok and inside and continued),
            "line": None if best is None else float(best[3]), "flat": None if best is None else [int(best[1]), int(best[2])]}


def main():
    sym = sys.argv[1]
    coin = sym[:-4].lower()
    h, R, S, M = setup(sym)
    wins = windows(h, R, S)
    if "--pages" in sys.argv:
        out = Path(f"/tmp/h1_{coin}")
        out.mkdir(exist_ok=True)
        for k, (a0, b0) in enumerate(wins, 1):
            fig, ax = plt.subplots(figsize=(16.5, 8.3))
            draw(ax, h, M, R, S, a0, b0, f"{sym} 1h W{k} {a0.date()}..{b0.date()} | blue = Ichimoku 108 (1h) | "
                                         "red band = daily resistance node, green = daily support node")
            fig.tight_layout()
            fig.savefig(out / f"w{k:02d}.png", dpi=80)
            plt.close(fig)
        print(len(wins), "windows", [(str(a.date()), str(b.date())) for a, b in wins])
        return
    picks = json.loads((OUT / f"h1_{coin}_picks.json").read_text())
    a = atr(h)
    runs = flat_runs(M)
    nodes = [confirm(h, a, runs, p) for p in picks]
    for k, nd in enumerate(nodes, 1):
        nd["name"] = f"{coin.upper()}-h{k}"
    t = h.index
    meta = []
    with PdfPages(OUT / f"h1_{coin}.pdf") as pp:
        fig, ax = plt.subplots(figsize=(11.7, 8.3))
        ax.axis("off")
        ax.text(0.03, 0.95, f"{sym} 1h trading nodes between today's daily nodes\n\n"
                f"Daily resistance node {R['lo']:.4g}-{R['hi']:.4g} (red band), daily support node {S['lo']:.4g}-{S['hi']:.4g} "
                "(green band).\nPrice axis is fixed to that range on every page so levels can be compared.\n\n"
                "Nodes picked by eye on 1h (pause inside a leg), recent ones first, then every past period when price\n"
                "traded in this range. Check: a flat (>= 5 candles) part of the 1h Ichimoku-108 line at the node's level\n"
                "(inside the box or within 0.5 ATR), from 20 candles before to 20 after.\n"
                "STRICT mode (same three checks as the daily nodes): line + inside the leg (box >= 15% of the leg from both\n"
                "ends; leg = farthest opposite extreme in the 72 candles before and farthest extreme in the 72 after) +\n"
                "continued (price went on >= one box height beyond the node). Gold = passes all; dark grey dashed =\n"
                "fails at least one (named on the box); a node still forming counts as grey.\n"
                "Thick blue = the flat line used. Aligned levels on the last page use gold nodes only.\n\n"
                "Last page: all nodes on one price axis, to see which levels line up over time.\n\n"
                "Please: tick right nodes, cross wrong ones, circle missed ones.", va="top", fontsize=11)
        pp.savefig(fig)
        plt.close(fig)
        for k, (a0, b0) in enumerate(wins, 1):
            fig, ax = plt.subplots(figsize=(16.5, 8.3))
            draw(ax, h, M, R, S, a0, b0, f"{sym} 1h W{k} {a0.date()}..{b0.date()} | STRICT: gold = passes line + inside + continued, "
                                         "grey = fails (reason on box) | thick blue = flat 108 line")
            for nd in nodes:
                if t[nd["j"]] < a0 or t[nd["i"]] > b0:
                    continue
                x0, x1 = t[nd["i"]] - pd.Timedelta("30min"), t[nd["j"]] + pd.Timedelta("30min")
                ax.add_patch(Rectangle((x0, nd["lo"]), x1 - x0, nd["hi"] - nd["lo"],
                                       color="gold" if nd["confirmed"] else "dimgrey", alpha=.55 if nd["confirmed"] else .45,
                                       zorder=2, ec="black" if not nd["confirmed"] else None, ls="--", lw=.8))
                if nd["flat"]:
                    ax.plot([t[nd["flat"][0]], t[nd["flat"][1]]], [nd["line"]] * 2, color="#2962FF", lw=3.2, alpha=.8)
                fails = [k for k, v in (("line", nd["line_ok"]), ("inside", nd["inside"]),
                                         ("continued", nd["continued"])) if not v]
                if nd["forming"]:
                    fails = ["forming"] + [f for f in fails if f != "continued"]
                ax.annotate(nd["name"] + ("" if nd["confirmed"] else " (" + ", ".join(fails) + ")"), (x0, nd["hi"]),
                            fontsize=8, fontweight="bold", xytext=(0, 3), textcoords="offset points",
                            color="black" if nd["confirmed"] else "dimgrey")
            fig.tight_layout()
            pp.savefig(fig)
            b = ax.get_position()
            meta.append({"page": k + 1, "sym": sym, "xlim": list(ax.get_xlim()), "ylim": list(ax.get_ylim()),
                         "pos": [b.x0, b.y0, b.x1, b.y1]})
            plt.close(fig)
        # خلاصه: همهٔ گره‌ها روی یک محور + چند گره هر سطح قیمت را پوشانده (سطح‌های هم‌راستا)
        fig, (ax, axh) = plt.subplots(1, 2, figsize=(16.5, 8.3), gridspec_kw={"width_ratios": [4, 1]}, sharey=True)
        grid = np.linspace(S["lo"], R["hi"], 400)
        cnt = np.array([sum(n["lo"] <= g <= n["hi"] for n in nodes if n["confirmed"]) for g in grid])
        axh.barh(grid, cnt, height=grid[1] - grid[0], color="goldenrod")
        axh.set_title("gold (confirmed) nodes covering each price", fontsize=8)
        axh.grid(alpha=.25)
        for g0, g1 in levels(grid, cnt):
            for a_ in (ax, axh):
                a_.axhline(g0, color="k", lw=.6, ls="--")
                a_.axhline(g1, color="k", lw=.6, ls="--")
        for nd in nodes:
            y = t[nd["i"]].year + t[nd["i"]].dayofyear / 366
            ax.add_patch(Rectangle((y - .02, nd["lo"]), .04, nd["hi"] - nd["lo"],
                                   color="gold" if nd["confirmed"] else "grey", alpha=.7))
            ax.annotate(nd["name"].split("-")[1], (y, nd["hi"]), fontsize=7, ha="center", xytext=(0, 2),
                        textcoords="offset points")
            if nd["confirmed"]:
                ax.axhspan(nd["lo"], nd["hi"], color="gold", alpha=.05)
        for nd, c in ((R, "tomato"), (S, "mediumseagreen")):
            ax.axhspan(nd["lo"], nd["hi"], color=c, alpha=.15)
        yrs = [t[n["i"]].year + t[n["i"]].dayofyear / 366 for n in nodes]
        ax.set_xlim(min(yrs) - .2, max(yrs) + .2)
        ax.set_ylim(S["lo"], R["hi"])
        ax.yaxis.set_major_locator(MaxNLocator(nbins=26))
        ax.yaxis.tick_right()
        ax.grid(alpha=.25)
        ax.set_title(f"{sym} — all 1h nodes by time (x = year) and price; faint bands carry each node across, "
                     "so overlapping bands = levels that repeat", fontsize=9)
        fig.tight_layout()
        pp.savefig(fig)
        plt.close(fig)
    (OUT / f"h1_{coin}_pages.json").write_text(json.dumps(meta))
    grid = np.linspace(S["lo"], R["hi"], 400)
    cnt = np.array([sum(n["lo"] <= g <= n["hi"] for n in nodes if n["confirmed"]) for g in grid])
    print("aligned levels:", [(round(a_, 4), round(b_, 4)) for a_, b_ in levels(grid, cnt)], "max", cnt.max())
    keep = ["name", "from", "to", "dir_used", "lo", "hi", "line_ok", "inside", "continued", "forming", "confirmed",
            "line", "note"]
    (OUT / f"h1_{coin}.json").write_text(json.dumps([{k: n.get(k) for k in keep} for n in nodes], indent=1))
    for n in nodes:
        print(n["name"], n["from"], n["to"], n["dir_used"], f"{n['lo']:.4g}-{n['hi']:.4g}", "line", n["line_ok"],
              "inside", n["inside"], "cont", n["continued"], "forming" if n["forming"] else "", "OK" if n["confirmed"] else "grey")


if __name__ == "__main__":
    main()
