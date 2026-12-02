"""چارت‌های خام (بدون هیچ علامتی) برای ۴۲ کندل شکست ۴ ساعته، تا کاربر ناحیه‌ها را خودش بکشد.
هر چارت: کندل ۱ ساعته از ۴۸ ساعت قبل از شروع حرکت تا ۴ ساعت بعد از بسته‌شدن کندل شکست (آینده نشان داده نمی‌شود).
فقط شمارهٔ چارت در گوشه. کلید در bo4h_clean_key.json.
python -m ml.bo4h_clean_pdf
"""
import json
from datetime import timedelta

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

from .bo4h_pdf import draw  # noqa: E402
from .history import btc_hourly  # noqa: E402
from .zones_bo4h import OUT  # noqa: E402


def main():
    t = pd.read_csv(OUT / "bo4h_sel_trades.csv", parse_dates=["breakout_time", "t_start"])
    h1 = btc_hourly((t.t_start.min() - timedelta(days=4)).to_pydatetime(), "1h")
    key = []
    with PdfPages(OUT / "bo4h_clean.pdf") as pdf:
        for i, r in t.iterrows():
            t0 = r.t_start - pd.Timedelta(hours=48)
            t1 = r.breakout_time + pd.Timedelta(hours=8)          # کندل شکست (۴ ساعت) + ۴ ساعت بعد
            d = h1.loc[t0:t1 - pd.Timedelta(hours=1)]
            fig, ax = plt.subplots(figsize=(11.7, 8.3))
            draw(ax, d, 0.03)
            ax.yaxis.set_major_locator(MaxNLocator(nbins=20))
            ax.yaxis.tick_right()
            ax.grid(alpha=0.25)
            ax.text(0.01, 0.98, f"{i + 1}", transform=ax.transAxes, fontsize=14, va="top")
            fig.autofmt_xdate()
            ylim, xlim = ax.get_ylim(), ax.get_xlim()
            bb = ax.get_position()
            pdf.savefig(fig)
            plt.close(fig)
            key.append({"n": i + 1, "breakout_time": str(r.breakout_time), "dir": int(r.dir),
                        "code_zone": [r.zone_lo, r.zone_hi], "chart_from": str(t0), "chart_to": str(t1),
                        "ylim": list(ylim), "xlim": list(xlim), "axes_bbox": [bb.x0, bb.y0, bb.x1, bb.y1]})
    (OUT / "bo4h_clean_key.json").write_text(json.dumps(key, indent=1))
    print("charts:", len(key))


if __name__ == "__main__":
    main()
