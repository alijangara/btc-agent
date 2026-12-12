"""صفحه‌های ماهانهٔ ۱ساعته برای انتخاب چشمی گره‌ها در کل یک دوره (برای آزمون روی گذشته).
نامزدهای مکث کوتاه (ml.h1_cands) بدون محدودیت قیمت، محور قیمت خودکار، گره‌های روزانهٔ تأییدشده کم‌رنگ.
python -m ml.bt_pages BNBUSDT 2024-01-01 2026-12-31 → data/ml/bt_<coin>_cands.json + /tmp/bt_<coin>/mYYYY-MM.png
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

from .daily_nodes import OUT, atr, candles  # noqa: E402
from .h1_cands import cands  # noqa: E402

N = 108


def main():
    sym, a0, b0 = sys.argv[1], sys.argv[2], sys.argv[3]
    coin = sym[:-4].lower()
    h = pd.read_csv(OUT / "coin" / f"{sym}_1h.csv.gz", index_col=0, parse_dates=True)
    M = (h.high.rolling(N).max() + h.low.rolling(N).min()) / 2
    a = atr(h)
    t = h.index
    cs = cands(h, a, 0, 1e12)
    lo_t, hi_t = pd.Timestamp(a0, tz="UTC"), pd.Timestamp(b0, tz="UTC")
    cs = [c for c in cs if lo_t - pd.Timedelta("40D") <= t[c[0]] <= hi_t]
    js = [{"id": f"c{k + 1}", "from": str(t[i])[:16], "to": str(t[j])[:16], "lo": lo, "hi": hi,
           "dir": "up" if s == 1 else "down"} for k, (i, j, lo, hi, s) in enumerate(cs)]
    (OUT / f"bt_{coin}_cands.json").write_text(json.dumps(js, indent=1))
    daily = json.loads((OUT / f"bt_{coin}_daily.json").read_text()) if (OUT / f"bt_{coin}_daily.json").exists() else []
    out = Path(f"/tmp/bt_{coin}")
    out.mkdir(exist_ok=True)
    for m0 in pd.date_range(lo_t, hi_t, freq="MS"):
        w0, w1 = m0 - pd.Timedelta("2D"), m0 + pd.DateOffset(months=1) + pd.Timedelta("2D")
        x = h.loc[w0:w1]
        if len(x) < 24:
            continue
        fig, ax = plt.subplots(figsize=(16.5, 8.3))
        candles(ax, x, 0.03)
        ax.plot(M.loc[w0:w1].index, M.loc[w0:w1].values, color="#2962FF", lw=1.1)
        for dn in daily:
            ax.axhspan(dn["lo"], dn["hi"], color="tomato", alpha=.07)
        for c, (i, j, lo, hi, s) in zip(js, cs):
            if t[j] < w0 or t[i] > w1:
                continue
            ax.add_patch(Rectangle((t[i], lo), t[j] - t[i] + pd.Timedelta("1h"), hi - lo, fill=False,
                                   ec="purple", lw=1.1, zorder=4))
            ax.annotate(c["id"], (t[i], hi), fontsize=7, color="purple", xytext=(0, 2), textcoords="offset points")
        ax.set_xlim(w0, w1)
        ax.set_ylim(x.low.min() * .985, x.high.max() * 1.015)
        ax.xaxis.set_major_locator(mdates.DayLocator(interval=1))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
        ax.yaxis.set_major_locator(MaxNLocator(nbins=24))
        ax.yaxis.tick_right()
        ax.tick_params(labelsize=6)
        for lab in ax.get_xticklabels():
            lab.set_rotation(90)
        ax.grid(alpha=.25)
        ax.set_title(f"{sym} 1h {m0.strftime('%Y-%m')} | purple = candidate short pauses | blue = Ichimoku 108 (1h) | "
                     "faint red bands = approved daily nodes", fontsize=9)
        fig.tight_layout()
        fig.savefig(out / f"m{m0.strftime('%Y-%m')}.png", dpi=85)
        plt.close(fig)
    print(len(js), "candidates")


if __name__ == "__main__":
    main()
