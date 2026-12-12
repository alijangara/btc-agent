"""گره‌های ۱ ساعته در محدوده‌هایی که کاربر روی zone_nodes_all علامت زد (کاربر ۲۰۲۶-۱۲-۱۲: «از روی فایل قبلی برو یک
ساعته و گره‌ها را در آن مناطق علامت بزن»).
مناطق = (الف) دایره‌های کاربر که قیمت و یکی از خطوط از داخلشان می‌گذرد (data/ml/zone_nodes_review1_circles.json)
        (ب) همهٔ محدوده‌های شکست تأییدشده (فلش‌های «1H time» به این‌ها اشاره می‌کنند).
در هر منطقه: ساعت‌هایی که کندل ۱ ساعته خط را قطع کرده = عبور. گره = طولانی‌ترین مکث ۵..۴۸ ساعته با ارتفاع
≤ ۲٫۵ ATR ساعتی، حرکت خالص ≤ ۴۰٪ ارتفاع، فاصله از خط ≤ ۱ ATR، بدون کندل > ۲٫۵ ATR، که به عبور بچسبد (قبل یا بعد).
python -m ml.h1_zone_nodes
"""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from .breakouts import SYMS, breakouts  # noqa: E402
from .bt_strategy import load  # noqa: E402
from .daily_nodes import OUT, atr, candles  # noqa: E402
from .swing_levels import fmt, levels, pivots  # noqa: E402
from .zone_nodes2 import pause  # noqa: E402

H_MIN, H_MAX, ADJ_H, SPAN_H = 5, 48, 6, 96


def main():
    circ = json.loads((OUT / "zone_nodes_review1_circles.json").read_text())
    res = {}
    with PdfPages(OUT / "h1_zone_nodes.pdf") as pp:
        fig, ax = plt.subplots(figsize=(11.7, 8.3))
        ax.axis("off")
        ax.text(0.03, 0.95, "1H nodes in the areas you marked on zone_nodes_all (circles and '1H time' arrows)\n\n"
                "One panel per area: 1h candles, the teal peak/trough line, red shade = hours where price crossed it,\n"
                "orange box = 1h node (longest 5-48h pause right at the line, touching the crossing, before or after).\n"
                "Title: 'your circle' = you circled this area; 'breakout' = breakout zone your arrows pointed to.\n\n"
                "Please tick right nodes, cross wrong ones, redraw wrong boxes.", va="top", fontsize=12)
        pp.savefig(fig)
        plt.close(fig)
        for sym in SYMS:
            h, d = load(sym)
            i0 = d.index.searchsorted(pd.Timestamp("2023-10-01", tz="UTC"))
            ah = atr(h)
            Lv = [p for p, _, _ in levels(pivots(d.iloc[i0:], 10), 0.015, 0.15, 2)]
            t, th = d.index, h.index
            areas = []
            for c in circ:
                if c["sym"] != sym or not c["price_in"] or not c["levels"] or c["days"] > 30:
                    continue
                for p in c["levels"]:
                    p = min(Lv, key=lambda x: abs(x / p - 1))
                    areas.append({"src": "your circle", "p": p, "d0": pd.Timestamp(c["t0"], tz="UTC") - pd.Timedelta("1D"),
                                  "d1": pd.Timestamp(c["t1"], tz="UTC") + pd.Timedelta("2D")})
            for b in breakouts(d, i0, Lv):
                if b["state"] != "confirmed":
                    continue
                a = {"src": "breakout", "p": b["level"], "d0": t[b["first"]] - pd.Timedelta("1D"),
                     "d1": t[b["k"]] + pd.Timedelta("2D"), "dir": b["dir"]}
                dup = [x for x in areas if x["p"] == a["p"] and not (a["d1"] < x["d0"] or a["d0"] > x["d1"])]
                if dup:
                    for x in dup:
                        x["src"] = "your circle + breakout"
                        x["dir"] = b["dir"]
                else:
                    areas.append(a)
            areas.sort(key=lambda x: x["d0"])
            nodes = []
            for a in areas:
                p = a["p"]
                hz = h.loc[a["d0"]:a["d1"]]
                cross = [th.get_loc(x) for x in hz.index if hz.low[x] <= p <= hz.high[x]]
                if not cross:
                    continue
                c0, c1 = cross[0], cross[-1]
                # عبور = آخرین خوشهٔ عبور (۴۸ ساعت آخر)، یعنی جایی که قیمت خط را واقعاً ترک کرد
                c0 = [k for k in cross if k >= c1 - 48][0]
                s = a.get("dir") or (1 if h.close.iat[min(len(h) - 1, c1 + 24)] > p else -1)
                got = pause(h, ah, c0 - 72, c1 + 72, p, H_MIN, H_MAX, c0 - ADJ_H, c1 + ADJ_H, s, c0)
                nd = {"src": a["src"], "level": p, "dir": "up" if s == 1 else "down", "c0": c0, "c1": c1,
                      "cross": [str(th[c0])[:16], str(th[c1])[:16]]}
                if got:
                    _, i, j, lo, hi = got
                    if any("i" in n and not (j < n["i"] or i > n["j"]) for n in nodes):
                        continue
                    nd.update(i=i, j=j, lo=lo, hi=hi, **{"from": str(th[i])[:16], "to": str(th[j])[:16]})
                nodes.append(nd)
            for n_, nd in enumerate(nodes, 1):
                nd["name"] = f"{sym[:-4]}-h{n_}"
            for g in range(0, len(nodes), 4):
                fig, axs = plt.subplots(2, 2, figsize=(16.5, 8.3))
                for ax, nd in zip(axs.flat, nodes[g:g + 4]):
                    a0 = max(0, nd["c0"] - SPAN_H)
                    b0 = min(len(h), nd["c1"] + SPAN_H)
                    w = h.iloc[a0:b0]
                    candles(ax, w, 0.7 / 24)
                    ax.axhline(nd["level"], color="#00897b", lw=1.6)
                    ax.axvspan(th[nd["c0"]], th[nd["c1"]], color="red", alpha=.08)
                    if "i" in nd:
                        x0, x1 = th[nd["i"]] - pd.Timedelta("30min"), th[nd["j"]] + pd.Timedelta("30min")
                        ax.add_patch(Rectangle((x0, nd["lo"]), x1 - x0, nd["hi"] - nd["lo"], fc="#ffcc80",
                                               ec="#e65100", lw=2, alpha=.55, zorder=2))
                        ax.annotate(nd["name"], (x0, nd["hi"]), fontsize=9, fontweight="bold", color="#e65100",
                                    xytext=(0, 3), textcoords="offset points")
                    ax.set_title(f"{nd['name']}  {sym} 1h  {nd['dir']} through {fmt(nd['level'])}  "
                                 f"{nd['cross'][0][:10]}  [{nd['src']}]" + ("" if "i" in nd else "  — no 1h pause found"),
                                 fontsize=9)
                    ax.set_xlim(w.index[0], w.index[-1])
                    ax.yaxis.tick_right()
                    ax.tick_params(labelsize=6)
                    ax.grid(alpha=.25)
                    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
                for ax in list(axs.flat)[len(nodes[g:g + 4]):]:
                    ax.axis("off")
                fig.tight_layout()
                pp.savefig(fig)
                plt.close(fig)
            res[sym] = [{k: v for k, v in n.items() if k not in ("i", "j", "c0", "c1")} for n in nodes]
            print(sym, len(nodes), "areas,", sum("i" in n for n in nodes), "1h nodes,",
                  sum("circle" in n["src"] for n in nodes), "from your circles")
    (OUT / "h1_zone_nodes.json").write_text(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
