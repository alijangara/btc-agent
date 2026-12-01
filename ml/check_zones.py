"""بررسی دقیق چند ناحیهٔ مشخص (از چارت کاربر یا کد) با کندل ۱ دقیقه‌ای و قوانین توافق‌شده.
قوانین: limit روی لبهٔ نزدیک در اولین برگشت بعد از زمان شروع؛ حد ضرر = لبهٔ دور ± ۰٫۵ ATR(5m)؛ خروج 2R یا
نصف در 1R + سربه‌سر؛ ۴۸ ساعت. python -m ml.check_zones
"""
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from btc_agent.config import DATA_DIR

from .zones import MAKER, atr_1h
from .zones_v5 import simulate

ZONES = [  # (نام، جهت، پایین، بالا، شروع جستجو UTC)
    ("user_upper_supply", -1, 60650, 61000, "2026-11-27 15:00"),
    ("user_lower_demand", 1, 59150, 59350, "2026-11-29 13:30"),
    ("code_demand", 1, 58862, 59043, "2026-11-29 13:30"),
]


def main():
    from .history import btc_hourly
    m1 = btc_hourly(datetime(2026, 11, 25, tzinfo=timezone.utc), "1m")
    m5 = m1.resample("5min").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
    a5 = pd.Series(atr_1h(m5), index=m5.index)
    hi, lo, op, cl = (m1[k].values for k in ("high", "low", "open", "close"))
    L = [f"generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}; data to {m1.index[-1]}"]
    for name, sign, zl, zh, start in ZONES:
        t0 = pd.Timestamp(start, tz="UTC")
        q = m1.index.searchsorted(t0)
        near, far = (zh, zl) if sign == 1 else (zl, zh)
        touch = (lo[q:] <= near) if sign == 1 else (hi[q:] >= near)
        if not touch.any():
            L.append(f"{name}: no retest yet")
            continue
        f = q + int(np.argmax(touch))
        atr5 = float(a5[a5.index <= m1.index[f]].iloc[-1])
        stop = far - sign * 0.5 * atr5
        fill = min(near, op[f]) if sign == 1 else max(near, op[f])
        end = min(m1.index.searchsorted(m1.index[f] + pd.Timedelta(hours=48)), len(m1))
        w = slice(f, min(f + 240, len(m1)))          # ۴ ساعت اول بعد از ورود
        worst = lo[w].min() if sign == 1 else hi[w].max()
        L.append(f"\n{name} ({'long' if sign == 1 else 'short'}) zone {zl}-{zh}")
        L.append(f"  first retest {m1.index[f]:%d %b %H:%M} UTC, fill {fill:.0f}, stop {stop:.0f} (ATR5m {atr5:.0f}), "
                 f"risk {abs(fill - stop) / fill * 100:.2f}%")
        L.append(f"  worst price in first 4h after entry: {worst:.0f} "
                 f"({'below' if sign == 1 else 'above'} far edge by {(far - worst) * sign:.0f})")
        for mg in ("plain_2R", "half1R_be_2R"):
            r, g1, how, x = simulate(hi, lo, cl, f, end, sign, fill, stop, mg, MAKER)
            L.append(f"  {mg}: {r:+.2f}R, exit {how} at {m1.index[x]:%d %b %H:%M}")
        # اگر حد ضرر خورد: قیمت بعدش کجا رفت؟
        best = hi[f:end].max() if sign == 1 else lo[f:end].min()
        L.append(f"  best price within 48h: {best:.0f} (= {(best - fill) * sign / abs(fill - stop):.1f}R from entry)")
    out = DATA_DIR / "ml" / "review" / "check.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
