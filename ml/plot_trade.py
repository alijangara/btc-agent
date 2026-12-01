"""چارت آخرین معاملات ناموفق (حد ضرر) نسخهٔ ۷، برای بررسی با کاربر.
python -m ml.plot_trade [--n 2]  → data/ml/review/fail_*.png و fails.txt
"""
import argparse
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from btc_agent.config import DATA_DIR  # noqa: E402

from .latest_breakout import candles  # noqa: E402
from .zones import atr_1h  # noqa: E402

LON = ZoneInfo("Europe/London")
OUT = DATA_DIR / "ml" / "review"


def main(n=2):
    t = pd.read_csv(DATA_DIR / "ml" / "zones_v7_trades.csv.gz", parse_dates=["breakout_time", "first_touch", "fill_time"])
    e = t[(t["set"] == "breakout") & (t.entry == "E1") & (t.mgmt == "plain_2R") & (t.exit == "stop")]
    e = e.sort_values("breakout_time").tail(n).iloc[::-1]
    from .history import btc_hourly
    start = e.breakout_time.min() - pd.Timedelta(days=3)
    m15, m5, m1 = (btc_hourly(start.to_pydatetime(), tf) for tf in ("15m", "5m", "1m"))
    a5 = pd.Series(atr_1h(m5), index=m5.index)
    texts = []
    for k, (_, z) in enumerate(e.iterrows()):
        sign = int(z.dir)
        near, far = (z.zone_hi, z.zone_lo) if sign == 1 else (z.zone_lo, z.zone_hi)
        atr5 = float(a5[a5.index <= z.first_touch].iloc[-1])
        stop = far - sign * 0.5 * atr5
        risk = abs(near - stop)
        q = m1.index.searchsorted(z.first_touch)
        after = m1.iloc[q:q + 48 * 60]
        hit = after[(after.low <= stop) if sign == 1 else (after.high >= stop)]
        t_stop = hit.index[0] if len(hit) else None
        worst = after.low.min() if sign == 1 else after.high.max()
        best = (after.high.max() - near) / risk if sign == 1 else (near - after.low.min()) / risk
        t0 = z.breakout_time - pd.Timedelta(hours=30)
        t1 = (t_stop or z.first_touch) + pd.Timedelta(hours=10)
        fig, (a1, a2) = plt.subplots(2, 1, figsize=(12, 13), dpi=100)
        d15 = m15[(m15.index >= t0) & (m15.index <= t1)]
        candles(a1, d15, pd.Timedelta(minutes=15) * 0.7)
        z0 = z.first_touch - pd.Timedelta(hours=3)
        z1 = (t_stop or z.first_touch) + pd.Timedelta(hours=3)
        d5 = m5[(m5.index >= z0) & (m5.index <= z1)]
        candles(a2, d5, pd.Timedelta(minutes=5) * 0.7)
        col = "#2e7d32" if sign == 1 else "#c62828"
        for ax, x0 in ((a1, t0), (a2, z0)):
            ax.add_patch(Rectangle((x0, z.zone_lo), (t_stop or t1) - x0, z.zone_hi - z.zone_lo,
                                   facecolor=col, alpha=0.18, edgecolor=col))
            ax.axhline(near, color=col, linewidth=1)
            ax.axhline(stop, color="#b71c1c", linestyle="--", linewidth=1)
            ax.axvline(z.first_touch, color="#1565c0", linestyle=":", linewidth=1)
            if t_stop is not None:
                ax.axvline(t_stop, color="#b71c1c", linestyle=":", linewidth=1)
            ax.grid(alpha=0.25)
            ax.yaxis.tick_right()
            ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d %H:%M", tz=LON))
        bt = z.breakout_time.tz_convert(LON)
        a1.axvspan(z.breakout_time, z.breakout_time + pd.Timedelta(minutes=15), color="#f9a825", alpha=0.35)
        a1.set_title(f"15m — breakout {bt:%a %d %b %H:%M} London ({'UP' if sign == 1 else 'DOWN'}, yellow). "
                     f"Box = code's node; solid = entry, red dashed = stop", fontsize=11)
        a2.set_title("5m zoom — blue dotted = first touch (entry), red dotted = stop hit", fontsize=11)
        name = f"fail_{k + 1}"
        fig.tight_layout()
        fig.savefig(OUT / f"{name}.png")
        plt.close(fig)
        texts.append(
            f"[{name}] breakout {bt:%a %d %b %H:%M} London, {'LONG' if sign == 1 else 'SHORT'}; node {z.zone_lo:.0f}–{z.zone_hi:.0f} "
            f"({z.frac * 100:.0f}% of move, {int(z.box_n)} 5m candles)\n"
            f"  entry {near:.0f} at {z.first_touch.tz_convert(LON):%d %H:%M}, stop {stop:.0f} (risk {risk / near * 100:.2f}%)\n"
            f"  stop hit {t_stop.tz_convert(LON):%d %H:%M} London; worst price {worst:.0f} "
            f"({(far - worst) * sign:.0f} beyond the far edge); best move within 48h = {best:.1f}R" if t_stop is not None else "")
    OUT.mkdir(parents=True, exist_ok=True)
    txt = f"generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}\n" + "\n\n".join(texts)
    (OUT / "fails.txt").write_text(txt)
    print(txt)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=2)
    main(ap.parse_args().n)
