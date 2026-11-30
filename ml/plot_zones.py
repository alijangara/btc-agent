"""چارت مقایسه: گره‌هایی که کد (نسخهٔ ۴) پیدا می‌کند، روی همان بازه‌هایی که کاربر نمونه فرستاده.

هر گره یک جعبه است: سبز = تقاضا، قرمز = عرضه. جعبه از شروع رنج تا اولین برگشت (یا انتهای چارت) کشیده می‌شود.
روی اولین برگشت: ✓ = معامله (نصف در 1R + سربه‌سر) با سود بسته شد، ✗ = حد ضرر، ○ = هنوز برنگشته.
خروجی: data/ml/charts/*.png

python -m ml.plot_zones [--synthetic]
"""
import argparse
from datetime import datetime, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from btc_agent.config import DATA_DIR  # noqa: E402

from .zones import atr_1h  # noqa: E402
from .zones_v3 import simulate  # noqa: E402
from .zones_v4 import AWAY_ATR, STOP_BUF, find_boxes  # noqa: E402

OUT = DATA_DIR / "ml" / "charts"

# (نام فایل، تایم‌فریم، تایم‌فریم ریز برای شبیه‌سازی، شروع، پایان، k)
PANELS = [
    ("1_sep20_oct04_1h", "1h", "15m", "2026-09-19", "2026-10-04"),
    ("2_oct04_oct20_1h", "1h", "15m", "2026-10-04", "2026-10-20"),
    ("3_nov20_nov24_1h", "1h", "15m", "2026-11-20", "2026-11-24"),
    ("4_nov30_5m", "5m", "1m", "2026-11-30 00:00", "2026-11-30 21:00"),
]
TIME_STOP = {"1h": pd.Timedelta(hours=72), "5m": pd.Timedelta(hours=6)}


def detect(h, lo_tf, k, t0, t1, tf):
    hh, hl, hc = h.high.values, h.low.values, h.close.values
    atr = atr_1h(h)
    mi = lo_tf.index
    mh, ml, mo, mc = (lo_tf[c].values for c in ("high", "low", "open", "close"))
    zones = []
    for s, e, top, bot in find_boxes(hh, hl, atr, k):
        if not (t0 <= h.index[e] < t1) or s < 20:
            continue
        a = atr[e]
        sign = k_out = None
        for j in range(e + 1, min(e + 4, len(hh))):
            if hc[j] > top:
                sign, k_out = 1, j
                break
            if hc[j] < bot:
                sign, k_out = -1, j
                break
        if sign is None:
            continue
        near, far = (top, bot) if sign == 1 else (bot, top)
        away = near + sign * AWAY_ATR * a
        reached = (hh[k_out:] >= away) if sign == 1 else (hl[k_out:] <= away)
        touched = (hl[k_out:] <= near) if sign == 1 else (hh[k_out:] >= near)
        if not reached.any():
            continue
        ia = int(np.argmax(reached))
        if touched[1:ia + 1].any():
            continue
        z = {"start": h.index[s], "formed": h.index[e], "top": top, "bot": bot, "dir": sign,
             "retest": None, "result": "open"}
        after = touched[ia + 1:]
        if after.any():
            it = k_out + ia + 1 + int(np.argmax(after))
            z["retest"] = h.index[it]
            q0 = mi.searchsorted(h.index[it])
            q1 = mi.searchsorted(h.index[it] + (h.index[1] - h.index[0]))
            seg = ml[q0:q1] <= near if sign == 1 else mh[q0:q1] >= near
            if seg.any():
                f = q0 + int(np.argmax(seg))
                fill = min(near, mo[f]) if sign == 1 else max(near, mo[f])
                stop = far - sign * STOP_BUF * a
                end = min(mi.searchsorted(mi[f] + TIME_STOP[tf]), len(mi))
                ext = hh[k_out:it].max() if sign == 1 else hl[k_out:it].min()
                if end > f + 1:
                    r, _, how = simulate(mh, ml, mc, f, end, sign, fill, stop, ext, "half1R_be_2R")
                    z["result"], z["r"], z["how"] = ("win" if r > 0 else "loss"), r, how
        zones.append(z)
    return zones


def draw(h, zones, t0, t1, title, path, tf):
    v = h[(h.index >= t0) & (h.index < t1)]
    fig, ax = plt.subplots(figsize=(16, 8), dpi=110)
    w = (v.index[1] - v.index[0]) * 0.7
    up = v.close >= v.open
    ax.vlines(v.index, v.low, v.high, color=np.where(up, "#26a69a", "#ef5350"), linewidth=0.8)
    ax.bar(v.index[up], (v.close - v.open)[up], w, bottom=v.open[up], color="#26a69a")
    ax.bar(v.index[~up], (v.open - v.close)[~up], w, bottom=v.close[~up], color="#ef5350")
    for n, z in enumerate(zones, 1):
        x0 = max(z["start"], v.index[0])
        x1 = min(z["retest"] or v.index[-1], v.index[-1])
        if x1 <= x0:
            continue
        col = "#2e7d32" if z["dir"] == 1 else "#c62828"
        ax.add_patch(Rectangle((x0, z["bot"]), x1 - x0, z["top"] - z["bot"], facecolor=col, alpha=0.15,
                               edgecolor=col, linewidth=1.2))
        ax.text(x0, z["top"] if z["dir"] == -1 else z["bot"], f" {n}", color=col, fontsize=11, fontweight="bold",
                va="bottom" if z["dir"] == -1 else "top")
        if z["retest"] is not None and z["retest"] <= v.index[-1]:
            mark = {"win": "✓", "loss": "✗"}.get(z["result"], "?")
            y = z["top"] if z["dir"] == 1 else z["bot"]
            ax.text(z["retest"], y, mark, color="#1b5e20" if z["result"] == "win" else "#b71c1c",
                    fontsize=16, fontweight="bold", ha="center", va="center")
    ax.set_title(title, fontsize=13)
    ax.grid(alpha=0.25)
    ax.yaxis.tick_right()
    ax.set_xlim(v.index[0], v.index[-1] + w)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def load(tf, lo_tf, start, synthetic):
    if synthetic:
        from .synthetic import hourly_from_15m, make_15m
        m = make_15m()
        return hourly_from_15m(m), m
    from .history import btc_hourly
    s = pd.Timestamp(start, tz="UTC") - pd.Timedelta(days=10)
    return btc_hourly(s.to_pydatetime(), tf), btc_hourly(s.to_pydatetime(), lo_tf)


def main(synthetic=False):
    OUT.mkdir(parents=True, exist_ok=True)
    summary = []
    for name, tf, lo_tf, a, b in PANELS:
        t0, t1 = pd.Timestamp(a, tz="UTC"), pd.Timestamp(b, tz="UTC")
        if synthetic:
            t1 = pd.Timestamp.now(tz="UTC").floor("h") - pd.Timedelta(days=2)
            t0 = t1 - pd.Timedelta(days=5)
        h, lo = load(tf, lo_tf, a, synthetic)
        for k in (2, 3):
            zones = detect(h, lo, k, t0, t1, tf)
            path = OUT / f"{name}_k{k}.png"
            title = (f"BTCUSDT {tf} — code zones (box ≤ {k}×ATR, ≥4 candles, close outside, ≥1 ATR away). "
                     f"Green = demand, red = supply. ✓ win / ✗ stop on first retest")
            draw(h, zones, t0, t1, title, path, tf)
            res = [z["result"] for z in zones]
            summary.append(f"{path.name}: {len(zones)} zones, retested {sum(r != 'open' for r in res)}, "
                           f"wins {res.count('win')}, losses {res.count('loss')}")
            for n, z in enumerate(zones, 1):
                summary.append(f"   #{n} {'demand' if z['dir'] == 1 else 'supply'} {z['bot']:.0f}–{z['top']:.0f} "
                               f"formed {z['formed']:%m-%d %H:%M} retest {z['retest']:%m-%d %H:%M} {z['result']}"
                               if z["retest"] is not None else
                               f"   #{n} {'demand' if z['dir'] == 1 else 'supply'} {z['bot']:.0f}–{z['top']:.0f} "
                               f"formed {z['formed']:%m-%d %H:%M} not retested")
    (OUT / "zones_list.txt").write_text(f"generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}\n" + "\n".join(summary))
    print("\n".join(summary))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true")
    main(ap.parse_args().synthetic)
