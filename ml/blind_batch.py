"""برچسب‌زنی کور: گره‌های تصادفی از بک‌تست نسخهٔ ۹، چارت فقط تا لحظهٔ قبل از ورود، بدون تاریخ، قیمت شاخص‌شده (ورود = ۱۰۰).
کاربر برای هر چارت می‌گوید «می‌گیرم/نمی‌گیرم»؛ نتیجهٔ واقعی در key.json است و بعد از هر ۱۰ جواب اعلام می‌شود.
python -m ml.blind_batch [--n 30] [--seed 1]   → data/ml/blind/qNN.png و key.json
"""
import argparse
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from btc_agent import http  # noqa: E402
from btc_agent.config import DATA_DIR  # noqa: E402

from .latest_breakout import candles  # noqa: E402

OUT = DATA_DIR / "ml" / "blind"


def klines(interval, start, end):
    ms = {"1h": 3600_000, "15m": 900_000}[interval]
    rows, t, e = [], int(start.timestamp() * 1000), int(end.timestamp() * 1000)
    while t < e:
        b = http.get("https://data-api.binance.vision/api/v3/klines",
                     params={"symbol": "BTCUSDT", "interval": interval, "startTime": t, "endTime": e, "limit": 1000}).json()
        if not b:
            break
        rows += b
        t = b[-1][0] + ms
    df = pd.DataFrame(rows).iloc[:, :5]
    df.columns = ["t", "open", "high", "low", "close"]
    df.index = pd.to_datetime(df.pop("t"), unit="ms", utc=True)
    return df.astype(float)


def main(n=30, seed=1):
    t = pd.read_csv(DATA_DIR / "ml" / "zones_v9_trades.csv.gz", parse_dates=["fill_time"])
    t = t[(t["set"] == "counter") & (t.entry == "exit_15min")]
    t = t[(t.fill_time >= "2019-01-01") & (t.fill_time < "2026-01-01")]
    piv = t.pivot_table(index=["fill_time", "dir", "zone_lo", "zone_hi", "entry_px", "room_R", "pos_in_leg"],
                        columns="mgmt", values="r").reset_index()
    sample = piv.sample(n=n, random_state=seed).reset_index(drop=True)
    OUT.mkdir(parents=True, exist_ok=True)
    key = []
    for k, z in sample.iterrows():
        sign = int(z.dir)
        ft = z.fill_time
        cut_h = ft.floor("h")                    # فقط کندل‌های ساعتیِ بسته‌شده قبل از ساعتِ ورود
        cut_15 = ft.floor("15min")
        h = klines("1h", cut_h - pd.Timedelta(days=6), cut_h - pd.Timedelta(seconds=1))
        m = klines("15m", cut_15 - pd.Timedelta(hours=18), cut_15 - pd.Timedelta(seconds=1))
        ent = z.entry_px
        far = z.zone_lo if sign == 1 else z.zone_hi
        risk = abs(ent - far)
        tgt = ent + sign * z.room_R * risk
        sc = lambda x: x / ent * 100  # noqa: E731
        fig, (a1, a2) = plt.subplots(2, 1, figsize=(11, 12), dpi=95)
        for ax, d, w in ((a1, h, pd.Timedelta(hours=1)), (a2, m, pd.Timedelta(minutes=15))):
            ds = d.copy()
            for c in ("open", "high", "low", "close"):
                ds[c] = sc(ds[c])
            ds.index = range(len(ds))
            candles(ax, ds, 0.7)
            ax.add_patch(Rectangle((0, sc(z.zone_lo)), len(ds) + 6, sc(z.zone_hi) - sc(z.zone_lo),
                                   facecolor="#9e9e9e", alpha=0.25, edgecolor="#424242"))
            ax.axhline(100, color="#1565c0", linewidth=1.2)
            ax.axhline(sc(far), color="#c62828", linewidth=1.2, linestyle="--")
            ax.axhline(sc(tgt), color="#2e7d32", linewidth=1.2, linestyle="--")
            ax.set_xlim(-1, len(ds) + 6)
            ax.set_xticks([])
            ax.yaxis.tick_right()
            ax.grid(alpha=0.2)
        a1.set_title(f"#{k + 1}  1h — {'LONG' if sign == 1 else 'SHORT'} idea. Grey = node, blue = entry (100), "
                     f"red = stop, green = target ({z.room_R:.1f}R). Chart ends just before entry.", fontsize=10)
        a2.set_title("15m zoom (last 18h before entry)", fontsize=10)
        fig.tight_layout()
        fig.savefig(OUT / f"q{k + 1:02d}.png")
        plt.close(fig)
        key.append({"q": k + 1, "fill_time": str(ft), "dir": sign, "room_R": round(z.room_R, 2),
                    "pos_in_leg": round(z.pos_in_leg, 2), "r_obstacle": round(z.obstacle, 3),
                    "r_fixed_1R": round(z.fixed_1R, 3), "r_half": round(z.half1R_be_2R, 3)})
    (OUT / "key.json").write_text(json.dumps(key, indent=1))
    print(f"made {len(key)} blind charts; avg r_obstacle of sample {np.mean([x['r_obstacle'] for x in key]):+.3f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    main(a.n, a.seed)
