"""تعریف کلی کندل شکست (مستقل از تایم‌فریم) — تعریف کاربر، ۲ دسامبر ۲۰۲۶.

کندل شکست باید ورود سفارش‌های قوی و تغییر تعادل عرضه و تقاضا را نشان دهد:
 1. بسته‌شدن قطعی پشت سطح: close آن‌طرف سطح (عبور با سایه کافی نیست)، کندل هم‌رنگ جهت شکست.
 2. لانگ‌بار / اسپایک: بدنه ≥ BODY_X × میانگین بدنهٔ ۲۰ کندل قبل، و سایه‌ها کوتاه:
    بدنه ≥ BODY_PCT از کل کندل.
 3. فاصله ≥ ATR_X × ATR از سطح در بسته‌شدن (ATR(14) همان تایم‌فریم، تا کندل قبل — تا خود کندل
    شکست ATR را بزرگ نکند).
سطح: بالاترین سقف / پایین‌ترین کف LOOK کندل قبل.
"""
import numpy as np
import pandas as pd

BODY_X = 1.5
BODY_PCT = 0.70
ATR_X = 1.0
LOOK = 96


def atr(df, n=14):
    pc = df.close.shift()
    tr = pd.concat([df.high - df.low, (df.high - pc).abs(), (df.low - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def breakouts(df, look=LOOK, body_x=BODY_X, body_pct=BODY_PCT, atr_x=ATR_X):
    o, hi, lo, c = (df[k].values for k in ("open", "high", "low", "close"))
    v = df["volume"].values if "volume" in df else np.ones(len(c))
    a = atr(df).shift(1).values
    body, rng = np.abs(c - o), hi - lo
    avg_body = pd.Series(body).shift(1).rolling(20).mean().values
    avg_vol = pd.Series(v).shift(1).rolling(20).mean().values
    hh = pd.Series(hi).shift(1).rolling(look).max().values
    ll = pd.Series(lo).shift(1).rolling(look).min().values
    out = []
    for b in range(look + 21, len(c)):
        if rng[b] <= 0 or not np.isfinite(a[b]):
            continue
        for sign, lvl in ((1, hh[b]), (-1, ll[b])):
            dist = sign * (c[b] - lvl)
            if sign * (c[b] - o[b]) <= 0:                       # هم‌رنگ جهت شکست
                continue
            if dist < atr_x * a[b]:                             # ۱ و ۳: بسته‌شدن پشت سطح با ≥ ۱ ATR
                continue
            if body[b] < body_x * avg_body[b] or body[b] < body_pct * rng[b]:   # ۲: لانگ‌بار، سایهٔ کوتاه
                continue
            loc = (c[b] - lo[b]) / rng[b] if sign == 1 else (hi[b] - c[b]) / rng[b]
            out.append({"b": b, "time": df.index[b], "dir": sign, "level": lvl,
                        "dist_atr": dist / a[b], "body_x": body[b] / avg_body[b], "body_pct": body[b] / rng[b],
                        "close_loc": loc, "vol_x": v[b] / avg_vol[b] if avg_vol[b] else np.nan,
                        "follow": (sign * (c[b + 1] - lvl) > 0) if b + 1 < len(c) else None})
    return out


def count_report():
    """چند کندل شکست در سال گذشته، با تعریف قدیم و جدید، روی چند تایم‌فریم."""
    from datetime import datetime, timedelta, timezone
    from .history import btc_hourly
    start = datetime.now(timezone.utc) - timedelta(days=365)
    m15 = btc_hourly(start, "15m")
    agg = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
    tfs = {"15m": m15, "1h": m15.resample("1h").agg(agg).dropna(),
           "4h": m15.resample("4h").agg(agg).dropna()}
    for tf, d in tfs.items():
        new = breakouts(d)
        old = breakouts(d, body_pct=0.0, atr_x=0.2)
        print(f"{tf}: new definition {len(new)} in 365 days (old {len(old)}); "
              f"follow-through next candle {np.mean([x['follow'] for x in new if x['follow'] is not None]) * 100:.0f}%")
        for x in new[-3:]:
            print(f"   {x['time']:%Y-%m-%d %H:%M} {'up' if x['dir'] == 1 else 'down'} level {x['level']:.0f} "
                  f"dist {x['dist_atr']:.1f} ATR, body {x['body_pct'] * 100:.0f}% of candle, {x['body_x']:.1f}x avg")


if __name__ == "__main__":
    count_report()
