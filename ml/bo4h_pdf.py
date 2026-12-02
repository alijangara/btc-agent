"""PDF: هر معامله از استراتژی شکست ۴ ساعته (گره ۱ ساعته، خروج کاربر، دورهٔ ≤ ۲۰۲۲) با چارت.
python -m ml.bo4h_pdf
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from .breakout import breakouts  # noqa: E402
from .zones import SELECTION_END  # noqa: E402
from .zones_bo4h import OUT, run  # noqa: E402
from .zones_v6 import load_1m, ohlc  # noqa: E402


def draw(ax, d, width):
    x = d.index
    up = d.close >= d.open
    for col, m in (("#26a69a", up), ("#ef5350", ~up)):
        ax.vlines(x[m], d.low[m], d.high[m], color=col, lw=0.6)
        ax.bar(x[m], (d.close - d.open)[m].abs().clip(lower=d.close.mean() * 1e-5), width,
               bottom=np.minimum(d.open, d.close)[m], color=col)


def main():
    m1 = load_1m(False)
    h4, h1 = ohlc(m1, "4h"), ohlc(m1, "1h")
    dev = (h1.close / h1.close.rolling(108).mean() - 1).dropna()
    dev.index = dev.index + pd.Timedelta("1h")
    bo = [x for x in breakouts(h4) if x["b"] < len(h4) - 1]
    t = run(h4, h1, "1h", m1, dev, bo, "breakout", h1)
    t = t[(t.mgmt == "half1R_be_2R") & (t.fill_time <= SELECTION_END)].reset_index(drop=True)
    t.to_csv(OUT / "bo4h_sel_trades.csv", index=False)
    with PdfPages(OUT / "bo4h_trades.pdf") as pdf:
        fig, ax = plt.subplots(figsize=(11.7, 8.3))
        ax.axis("off")
        ax.set_title(f"4h breakout -> 1h node -> first touch | {len(t)} trades 2017-2022 | "
                     f"total {t.r.sum():+.1f}R, avg {t.r.mean():+.2f}R, wins {np.mean(t.r > 0) * 100:.0f}%", fontsize=11)
        cols = ["#", "breakout (UTC)", "dir", "node", "entry", "stop", "risk%", "fill (UTC)", "exit", "R"]
        rows = [[i + 1, f"{r.breakout_time:%Y-%m-%d %H:%M}", "long" if r.dir == 1 else "short",
                 f"{r.zone_lo:.0f}-{r.zone_hi:.0f}", f"{r.fill:.0f}", f"{r.stop:.0f}", f"{r.risk_pct:.2f}",
                 f"{r.fill_time:%Y-%m-%d %H:%M}", r.exit, f"{r.r:+.2f}"] for i, r in t.iterrows()]
        tb = ax.table(cellText=rows, colLabels=cols, loc="center", cellLoc="center")
        tb.auto_set_font_size(False)
        tb.set_fontsize(6.5)
        tb.scale(1, 0.95)
        pdf.savefig(fig)
        plt.close(fig)
        for i, r in t.iterrows():
            t0 = min(r.t_start, r.breakout_time) - pd.Timedelta(hours=24)
            t1 = r.exit_time + pd.Timedelta(hours=24)
            span_h = (t1 - t0).total_seconds() / 3600
            d, w, tf = (h1, 0.03, "1h") if span_h <= 320 else (h4, 0.12, "4h")
            d = d.loc[t0:t1]
            fig, ax = plt.subplots(figsize=(11.7, 8.3))
            draw(ax, d, w)
            sign = r.dir
            risk = abs(r.fill - r.stop)
            ax.add_patch(Rectangle((r.t_start, r.zone_lo), r.breakout_time + pd.Timedelta("4h") - r.t_start,
                                   r.zone_hi - r.zone_lo, color="gold", alpha=0.35, label="node (1h)"))
            ax.axvspan(r.breakout_time, r.breakout_time + pd.Timedelta("4h"), color="royalblue", alpha=0.12,
                       label="4h breakout candle")
            ax.axhline(r.level, color="royalblue", ls=":", lw=1, label=f"broken level {r.level:.0f}")
            for y, c, lab in ((r.fill, "black", "entry"), (r.stop, "red", "stop"),
                              (r.fill + sign * risk, "green", "1R"), (r.fill + sign * 2 * risk, "darkgreen", "2R")):
                ax.hlines(y, r.fill_time, r.exit_time, color=c, lw=1.2, ls="--")
                ax.text(r.exit_time, y, f" {lab} {y:.0f}", color=c, fontsize=8, va="center")
            ax.plot([r.fill_time], [r.fill], marker="^" if sign == 1 else "v", color="black", ms=10)
            ax.axvline(r.exit_time, color="gray", lw=0.8)
            ax.plot([r.t_start], [r.start_px], marker="o", color="purple", ms=6, label="move start")
            ax.set_title(f"#{i + 1}  {'LONG' if sign == 1 else 'SHORT'}  breakout {r.breakout_time:%Y-%m-%d %H:%M} UTC  |  "
                         f"fill {r.fill_time:%m-%d %H:%M}  exit {r.exit_time:%m-%d %H:%M} ({r.exit})  |  "
                         f"result {r.r:+.2f}R  |  1st pullback (1h k3): {'YES' if r.piv_1h_k3 else 'no'}  |  MA108 {r.ma108_dev * 100:+.1f}%  |  {tf} candles", fontsize=9)
            ax.legend(loc="upper left", fontsize=7)
            ax.grid(alpha=0.2)
            fig.autofmt_xdate()
            pdf.savefig(fig)
            plt.close(fig)
    print("trades:", len(t), "sum R", round(t.r.sum(), 2))


if __name__ == "__main__":
    main()
