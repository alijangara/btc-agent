"""دستهٔ اتریوم برای اصلاح کاربر: ۳۰ کندل شکست ۴ ساعته ETHUSDT (۲۰۲۳+) با لگ و گرهٔ مدل روی چارت.
مدل (از learn3): لگ = کف/سقف ۱۲ ساعت قبل از کندل شکست تا اوج/کف بعد از آن (1h)؛
گره = طولانی‌ترین تراکم 15m (پهنا ≤ ۳ ATR15m، ≥ ۴ کندل) با وسط بین ۰٫۳ و ۰٫۷ لگ؛ وگرنه باند ۰٫۲۵–۰٫۶۰ لگ.
صفحهٔ 1h: خط آبی = لگ مدل. صفحهٔ 15m: جعبهٔ آبی = گرهٔ مدل.
python -m ml.eth_batch
"""
import json
from datetime import datetime, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

from .bo4h_pdf import draw  # noqa: E402
from .breakout import atr, breakouts  # noqa: E402
from .history import btc_hourly  # noqa: E402
from .label_batch3 import dedup  # noqa: E402
from .learn3 import anchored_leg  # noqa: E402
from .learn_zones import candidates  # noqa: E402
from .zones_bo4h import OUT  # noqa: E402
from .zones_v6 import ohlc  # noqa: E402

SYM, N, SEED = "ETHUSDT", 30, 5


def model(d1, d15, a15v, sign, bt):
    st, pk = anchored_leg(d1, sign, bt, 12)
    p_s = d1.low.iloc[st] if sign == 1 else d1.high.iloc[st]
    p_e = d1.high.iloc[pk] if sign == 1 else d1.low.iloc[pk]
    seg = d15.loc[d1.index[st]: d1.index[pk] + pd.Timedelta("45min")]
    aa = a15v[d15.index.get_indexer(seg.index)]
    pool = [x for x in candidates(seg, aa, 3.0, False) if x["L"] >= 4 and
            0.3 <= ((x["lo"] + x["hi"]) / 2 - p_s) / (p_e - p_s) <= 0.7]
    if pool:
        b = max(pool, key=lambda x: x["L"])
        node = {"lo": b["lo"], "hi": b["hi"], "t_from": seg.index[b["s"]], "t_to": seg.index[b["e"]] + pd.Timedelta("15min"),
                "how": "15m box"}
    else:
        lo, hi = sorted([p_s + 0.25 * (p_e - p_s), p_s + 0.6 * (p_e - p_s)])
        node = {"lo": lo, "hi": hi, "t_from": d1.index[st], "t_to": d1.index[pk], "how": "band"}
    return d1.index[st], p_s, d1.index[pk], p_e, node


def page(pdf, d, width, label, leg=None, node=None):
    fig, ax = plt.subplots(figsize=(11.7, 8.3))
    draw(ax, d, width)
    if leg:
        ax.plot([leg[0], leg[2]], [leg[1], leg[3]], color="royalblue", lw=2)
    if node:
        ax.add_patch(Rectangle((node["t_from"], node["lo"]), node["t_to"] - node["t_from"], node["hi"] - node["lo"],
                               fill=False, ec="royalblue", lw=2))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=24))
    ax.yaxis.tick_right()
    ax.grid(alpha=0.25)
    ax.text(0.01, 0.98, label, transform=ax.transAxes, fontsize=14, va="top")
    fig.autofmt_xdate()
    info = {"ylim": list(ax.get_ylim()), "xlim": list(ax.get_xlim()), "axes_bbox": list(ax.get_position().bounds)}
    pdf.savefig(fig)
    plt.close(fig)
    return info


def main():
    start = datetime(2022, 12, 20, tzinfo=timezone.utc)
    h1 = btc_hourly(start, "1h", SYM)
    m15 = btc_hourly(start, "15m", SYM)
    a15 = atr(m15)
    h4 = ohlc(h1, "4h")
    bo = [x for x in dedup(breakouts(h4)) if x["time"] >= pd.Timestamp("2023-01-01", tz="UTC") and x["b"] < len(h4) - 2]
    rng = np.random.default_rng(SEED)
    pick = sorted([bo[i] for i in rng.choice(len(bo), min(N, len(bo)), replace=False)], key=lambda x: x["time"])
    key = []
    with PdfPages(OUT / "eth1.pdf") as pdf:
        for n, x in enumerate(pick, 1):
            b, sign, bt = x["b"], x["dir"], x["time"]
            seg = slice(b - 24, b + 1)
            k = int(np.argmin(h4.low.values[seg])) if sign == 1 else int(np.argmax(h4.high.values[seg]))
            t0, t1 = h4.index[b - 24 + k] - pd.Timedelta(hours=48), bt + pd.Timedelta(hours=8)
            d1 = h1.loc[t0:t1 - pd.Timedelta("1h")]
            d15all = m15.loc[t0:t1 - pd.Timedelta("15min")]
            ts_, ps_, te_, pe_, node = model(d1, d15all, a15.loc[d15all.index].values, sign, bt)
            d15 = d15all.loc[max(ts_ - pd.Timedelta(hours=24), t1 - pd.Timedelta(hours=110)):]
            i1 = page(pdf, d1, 0.03, f"E{n}", leg=(ts_, ps_, te_, pe_))
            i2 = page(pdf, d15, 0.0075, f"E{n}  (15m)", leg=(ts_, ps_, te_, pe_), node=node)
            key.append({"n": n, "symbol": SYM, "dir": int(sign), "breakout_time": str(bt), "chart_from": str(t0),
                        "chart_to": str(t1), "model_leg": [str(ts_), float(ps_), str(te_), float(pe_)],
                        "model_node": {k_: (str(v) if isinstance(v, pd.Timestamp) else v) for k_, v in node.items()},
                        "page_1h": i1, "page_15m": i2})
    (OUT / "eth1_key.json").write_text(json.dumps(key, indent=1, default=float))
    print("ETH 4h breakouts 2023+ (dedup):", len(bo), "picked", len(pick))


if __name__ == "__main__":
    main()
