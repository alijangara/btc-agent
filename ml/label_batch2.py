"""دور دوم برچسب‌گذاری: کندل‌های شکست ۴ ساعته از ۲۰۲۳ به بعد (کاربر ندیده).
برای هر نمونه دو صفحه بدون هیچ علامتی (فقط شماره):
  ۱) 1h: از ۴۸ ساعت قبل از شروع حرکت تا ۴ ساعت بعد از کندل شکست.
  ۲) 15m: همان پایان، از کمی قبل از شروع لگ (تشخیص کد) — برای کشیدن گره‌های تایم پایین.
کلید: label2_key.json (زمان‌ها، محدودهٔ محورها برای خواندن جعبه‌ها).
python -m ml.label_batch2
"""
import json
from datetime import datetime, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

from .bo4h_pdf import draw  # noqa: E402
from .breakout import breakouts  # noqa: E402
from .history import btc_hourly  # noqa: E402
from .learn_zones import final_leg  # noqa: E402
from .zones_bo4h import OUT  # noqa: E402
from .zones_v6 import ohlc  # noqa: E402

N_MAX, SEED = 30, 21


def page(pdf, d, width, label):
    fig, ax = plt.subplots(figsize=(11.7, 8.3))
    draw(ax, d, width)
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
    h1 = btc_hourly(datetime(2022, 12, 20, tzinfo=timezone.utc), "1h")
    m15 = btc_hourly(datetime(2022, 12, 20, tzinfo=timezone.utc), "15m")
    h4 = ohlc(h1, "4h")
    bo = [x for x in breakouts(h4) if x["time"] >= pd.Timestamp("2023-01-01", tz="UTC") and x["b"] < len(h4) - 2]
    keep, last = [], None
    for x in bo:                                   # شکست‌های پشت‌سرهم (کمتر از ۲۴ ساعت) → فقط اولی
        if last is None or x["time"] - last > pd.Timedelta(hours=24):
            keep.append(x)
        last = x["time"]
    rng = np.random.default_rng(SEED)
    if len(keep) > N_MAX:
        keep = [keep[i] for i in sorted(rng.choice(len(keep), N_MAX, replace=False))]
    key = []
    with PdfPages(OUT / "label2.pdf") as pdf:
        for n, x in enumerate(keep, 1):
            b, sign, bt = x["b"], x["dir"], x["time"]
            seg = slice(b - 24, b + 1)
            k = int(np.argmin(h4.low.values[seg])) if sign == 1 else int(np.argmax(h4.high.values[seg]))
            t_start = h4.index[b - 24 + k]
            t0, t1 = t_start - pd.Timedelta(hours=48), bt + pd.Timedelta(hours=8)
            d1 = h1.loc[t0:t1 - pd.Timedelta("1h")]
            st, pk = final_leg(d1, sign)
            f0 = max(d1.index[st] - pd.Timedelta(hours=6), t1 - pd.Timedelta(hours=110))
            d15 = m15.loc[f0:t1 - pd.Timedelta("15min")]
            i1 = page(pdf, d1, 0.03, f"{n}")
            i2 = page(pdf, d15, 0.0075, f"{n}  (15m)")
            key.append({"n": n, "dir": int(sign), "breakout_time": str(bt), "level": float(x["level"]),
                        "chart_from": str(t0), "chart_to": str(t1), "m15_from": str(d15.index[0]),
                        "code_leg": [str(d1.index[st]), str(d1.index[pk])], "page_1h": i1, "page_15m": i2})
    (OUT / "label2_key.json").write_text(json.dumps(key, indent=1))
    print("2023+ breakouts:", len(bo), "after de-dup:", len(keep), "pages:", 2 * len(keep))


if __name__ == "__main__":
    main()
