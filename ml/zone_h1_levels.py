"""خطوط قله/درهٔ ۱ ساعته داخل یک منطقه بین دو خط سبز روزانه (کاربر ۲۰۲۶-۱۲-۱۲).
همان روش خطوط روزانه (ml.swing_levels): قله/دره = بالاترین سقف/پایین‌ترین کف در N کندل قبل و بعد؛
هر جا دست‌کم MT قله/دره در فاصلهٔ TOL از هم باشند یک خط؛ خطوط دست‌کم GAP از هم فاصله دارند. فقط خطوط داخل منطقه.
python -m ml.zone_h1_levels BTCUSDT 59365.46 73913.5 2026-02-01 2026-08-25 [N TOL GAP MT]
"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from .bt_strategy import load  # noqa: E402
from .daily_nodes import OUT, atr  # noqa: E402
from .swing_levels import fmt, levels, pivots  # noqa: E402


def main():
    sym, lo, hi, a0, a1 = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4], sys.argv[5]
    n, tol, gap, mt = [float(x) for x in (sys.argv[6:10] + ["24", "0.005", "0.025", "3"][len(sys.argv[6:10]):])]
    h, _ = load(sym)
    w = h[a0:a1]
    piv = [x for x in pivots(w, int(n)) if lo <= x[1] <= hi]
    lv = [x for x in levels(piv, tol, gap, int(mt)) if lo < x[0] < hi]
    ah = atr(h).loc[w.index]
    fig, ax = plt.subplots(figsize=(18, 8.5))
    ax.plot(w.index, w.close.values, color="#2962ff", lw=1.0)
    for p in (lo, hi):
        ax.axhline(p, color="#00897b", lw=2.4)
        ax.plot(w.index, p + ah.values, color="#ef6c00", lw=.8)
        ax.plot(w.index, p - ah.values, color="#ef6c00", lw=.8)
        ax.text(w.index[-1], p, f" {fmt(p)}", va="bottom", color="#00695c", fontweight="bold")
    for p, c, _ in lv:
        ax.axhline(p, color="#d32f2f", lw=1.8)
        ax.text(w.index[-1], p, f" {fmt(p)} ({c})", va="center", color="#b71c1c", fontsize=9, fontweight="bold")
    ax.set_xlim(w.index[0], w.index[-1] + (w.index[-1] - w.index[0]) * 0.07)
    ax.set_ylim(min(lo, w.low.min()) * 0.98, max(hi, w.high.max()) * 1.01)
    ax.set_title(f"{sym} 1h close {a0} → {a1} | green = daily lines {fmt(lo)} – {fmt(hi)} (orange ±1 ATR 1h) | "
                 f"red = 1h peak/trough lines (pivot {int(n)}h, tolerance {tol:.1%}, min {int(mt)} touches)", fontsize=10)
    ax.grid(alpha=.25)
    ax.yaxis.tick_right()
    fig.tight_layout()
    f = OUT / f"zone_h1_levels_{sym[:-4].lower()}.png"
    fig.savefig(f, dpi=110)
    print(f, len(piv), "pivots")
    for p, c, _ in lv:
        print(f"{fmt(p)}  touches={c}")


if __name__ == "__main__":
    main()
