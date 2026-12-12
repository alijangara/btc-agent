"""گره مقاومت و حمایتی که قیمت امروز بین آن‌هاست (روزانه، انتخاب با چشم) — از data/ml/sr_today_picks.json.
خروجی: data/ml/sr_today.pdf (برای هر ارز: کل بازه از قدیمی‌ترین گره تا امروز + بزرگنمایی ۱۲۰ روز اخیر)
python -m ml.sr_today [--local]
"""
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

from .daily_nodes import OUT, candles  # noqa: E402
from .ichi_nodes import N, load  # noqa: E402

COL = {"R": "tomato", "R2": "salmon", "S": "mediumseagreen"}


def main():
    picks = json.loads((OUT / "sr_today_picks.json").read_text())
    out = {}
    only = [a for a in sys.argv[1:] if a.endswith("USDT")]
    if only:
        old = json.loads((OUT / "sr_today.json").read_text()) if (OUT / "sr_today.json").exists() else {}
        out.update(old)
    name = "sr_today.pdf" if not only else f"sr_today_{only[0][:-4].lower()}.pdf"
    with PdfPages(OUT / name) as pp:
        for sym, nodes in picks.items():
            if sym in ("date", "user_review", "blind_test_LINK") or (only and sym not in only):
                continue
            d = load(sym)
            M = (d.high.rolling(N).max() + d.low.rolling(N).min()) / 2
            last = d.close.iloc[-1]
            for nd in nodes:
                x = d.loc[nd["from"]:nd["to"]]
                nd["lo"], nd["hi"] = float(x.low.min()), float(x.high.max())
            out[sym] = {"last_close": float(last), "date": str(d.index[-1].date()), "nodes": nodes}
            t0 = min(pd.Timestamp(n["from"], tz="UTC") for n in nodes) - pd.Timedelta("60D")
            for a0, title in ((t0, "full view"), (d.index[-1] - pd.Timedelta("120D"), "last 120 days")):
                x = d.loc[a0:]
                fig, ax = plt.subplots(figsize=(16.5, 8.3))
                candles(ax, x, 0.7)
                ax.plot(M.loc[a0:].index, M.loc[a0:].values, color="#2962FF", lw=1.1)
                xe = d.index[-1] + pd.Timedelta("15D")
                for nd in nodes:
                    f, t = pd.Timestamp(nd["from"], tz="UTC"), pd.Timestamp(nd["to"], tz="UTC") + pd.Timedelta("1D")
                    c = COL[nd["role"]]
                    ax.add_patch(Rectangle((f, nd["lo"]), t - f, nd["hi"] - nd["lo"], color=c, alpha=.55, zorder=3))
                    ax.add_patch(Rectangle((t, nd["lo"]), xe - t, nd["hi"] - nd["lo"], color=c, alpha=.13, zorder=1))
                    if f >= a0:
                        ax.annotate(nd["name"], (f, nd["hi"]), fontsize=8, fontweight="bold", xytext=(0, 3),
                                    textcoords="offset points")
                    else:
                        ax.annotate(nd["name"], (a0, nd["hi"]), fontsize=8, fontweight="bold", xytext=(3, 3),
                                    textcoords="offset points")
                ax.axhline(last, color="k", ls=":", lw=1)
                ax.annotate(f"last close {last:.4g}", (d.index[-1], last), fontsize=8, xytext=(5, -12),
                            textcoords="offset points")
                ax.set_xlim(a0, xe)
                lo = min(x.low.min(), min(n["lo"] for n in nodes if n["role"] == "S"))
                ax.set_ylim(lo * .93, x.high.max() * 1.03)
                ax.xaxis.set_major_locator(mdates.AutoDateLocator())
                ax.yaxis.set_major_locator(MaxNLocator(nbins=22))
                ax.yaxis.tick_right()
                ax.grid(alpha=.25)
                ax.tick_params(labelsize=7)
                ax.set_title(f"{sym} daily — {title} | red = resistance node above price, green = support node below "
                             f"| shaded band = node level carried to today | blue = Ichimoku 108", fontsize=9)
                fig.tight_layout()
                pp.savefig(fig)
                plt.close(fig)
    (OUT / "sr_today.json").write_text(json.dumps(out, indent=1))
    for s, v in out.items():
        print(s, v["date"], v["last_close"], [(n["role"], round(n["lo"], 4), round(n["hi"], 4)) for n in v["nodes"]])


if __name__ == "__main__":
    main()
