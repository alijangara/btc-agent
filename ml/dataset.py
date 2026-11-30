"""ساخت دیتاست «نقطه‌ای در زمان» (point-in-time).

برای هر روز کاری d، لحظهٔ تصمیم T = ساعت ۰۸:۳۰ نیویورکِ همان روز است (همان زمانی که گزارش می‌رسد).
- ویژگی‌ها فقط از داده‌هایی ساخته می‌شوند که تا T واقعاً موجود بوده (کندل‌های بسته‌شده، بسته‌شدن
  روز قبل بازار سهام، و غیره). این مهم‌ترین قانون برای بک‌تست صادقانه است.
- هدف‌ها (targets) از T تا ۲۴ ساعت بعد از باز شدن نیویورک حساب می‌شوند:
    y_high = log(بالاترین قیمت / قیمت مرجع)    y_low = log(پایین‌ترین قیمت / قیمت مرجع)
    y_ret  = log(قیمت پایان / قیمت مرجع)
  قیمت مرجع = بسته‌شدن آخرین کندل ۱ ساعتهٔ کامل قبل از T.
"""
from datetime import datetime, time as dtime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

NY = ZoneInfo("America/New_York")
LON = ZoneInfo("Europe/London")
H = pd.Timedelta(hours=1)


def _rsi(c, n):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def hourly_features(h):
    """ویژگی‌هایی که در لحظهٔ بسته‌شدن هر کندل ساعتی معتبرند."""
    c, hi, lo = h.close, h.high, h.low
    lr = np.log(c).diff()
    f = pd.DataFrame(index=h.index)
    for n in (1, 4, 24, 72, 168, 720):
        f[f"ret_{n}h"] = np.log(c / c.shift(n))
    for n in (24, 168, 720):
        f[f"rv_{n}h"] = lr.rolling(n).std() * np.sqrt(24)          # نوسان تحقق‌یافته، مقیاس روزانه
    f["rv_ratio_24_720"] = f["rv_24h"] / f["rv_720h"]
    f["range_24h"] = np.log(hi.rolling(24).max() / lo.rolling(24).min())
    f["range_168h_avg"] = np.log(hi / lo).rolling(168).sum() / 7
    for name, span in (("ema20d", 480), ("ema50d", 1200), ("ema200d", 4800)):
        f[f"dist_{name}"] = np.log(c / c.ewm(span=span, adjust=False).mean())
    f["rsi_4h_equiv"] = _rsi(c, 56)
    f["rsi_d_equiv"] = _rsi(c, 336)
    v24 = h.quote_volume.rolling(24).sum() if "quote_volume" in h else h.volume.rolling(24).sum()
    f["vol_ratio_24h_30d"] = v24 / v24.rolling(720).mean()
    for n, tag in ((168, "7d"), (720, "30d")):
        f[f"dist_high_{tag}"] = np.log(c / hi.rolling(n).max())
        f[f"dist_low_{tag}"] = np.log(c / lo.rolling(n).min())
    return f


def daily_atr_pct(h):
    """ATR14 روزانه (همان فرمول ایجنت فعلی) به‌صورت درصدی از قیمت، روی روزهای UTC."""
    d = h.resample("1D").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    pc = d.close.shift()
    tr = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1)
    return (tr.ewm(alpha=1 / 14, adjust=False).mean() / d.close).rename("atr14d_pct")


def _last_before(s, t):
    """آخرین مقدارِ سری با ایندکس <= t (یا NaN)."""
    if s is None or len(s) == 0:
        return np.nan
    i = s.index.searchsorted(t, side="right") - 1
    return s.iloc[i] if i >= 0 else np.nan


def build(data, include_unlabeled_today=False):
    h = data["btc_1h"]
    hf = hourly_features(h)
    atr = daily_atr_pct(h)
    dvol = data["dvol"]["dvol"] if len(data.get("dvol", [])) else None
    fund = data["funding"]["funding"] if len(data.get("funding", [])) else None
    fund24 = fund.rolling(24, min_periods=12).mean() * 24 * 365 * 100 if fund is not None else None
    fng = data["fng"]["fng"] if len(data.get("fng", [])) else None
    macro = data.get("macro", pd.DataFrame())

    first = h.index[0] + pd.Timedelta(days=200)        # تا EMA200 روزانه معنا پیدا کند
    last = h.index[-1]
    rows = []
    day = first.normalize()
    while day <= last:
        d = day.date()
        day += pd.Timedelta(days=1)
        if d.weekday() >= 5:
            continue
        T = pd.Timestamp(datetime.combine(d, dtime(8, 30), NY)).tz_convert("UTC")
        open_ = pd.Timestamp(datetime.combine(d, dtime(9, 30), NY)).tz_convert("UTC")
        end = open_ + pd.Timedelta(hours=24)
        last_closed = T.floor("h") - H                 # کندلی که قبل از T بسته شده
        if last_closed not in hf.index:
            continue
        labeled = end <= last + H
        if not labeled and not include_unlabeled_today:
            continue
        r = {"date": pd.Timestamp(d), "T_utc": T}
        r.update(hf.loc[last_closed].to_dict())
        ref = h.close.loc[last_closed]
        r["ref_price"] = ref

        # سشن‌ها: آسیا = ۰۰:۰۰ تا ۰۸:۰۰ لندن، لندن = ۰۸:۰۰ لندن تا T
        d0 = pd.Timestamp(datetime.combine(d, dtime(0, 0), LON)).tz_convert("UTC")
        d8 = pd.Timestamp(datetime.combine(d, dtime(8, 0), LON)).tz_convert("UTC")
        asia = h[(h.index >= d0) & (h.index < d8)]
        lon = h[(h.index >= d8) & (h.index <= last_closed)]
        prev = h[(h.index >= d0 - pd.Timedelta(days=1)) & (h.index < d0)]
        if len(asia) and len(lon) and len(prev):
            ah, al, lh, ll = asia.high.max(), asia.low.min(), lon.high.max(), lon.low.min()
            r["asia_range"] = np.log(ah / al)
            r["london_range"] = np.log(lh / ll)
            r["london_pos"] = (ref - ll) / (lh - ll) if lh > ll else 0.5
            r["london_swept_asia_high"] = float(lh > ah)
            r["london_swept_asia_low"] = float(ll < al)
            r["dist_prev_high"] = np.log(ref / prev.high.max())
            r["dist_prev_low"] = np.log(ref / prev.low.min())
        r["dow"] = d.weekday()
        r["is_monday"] = float(d.weekday() == 0)

        # ATR روزانه از روزهای UTC کامل‌شده قبل از امروز
        r["atr14d_pct"] = _last_before(atr, pd.Timestamp(d, tz="UTC") - pd.Timedelta(days=1))
        if dvol is not None:
            r["dvol"] = _last_before(dvol, last_closed)
            r["dvol_chg_24h"] = r["dvol"] - _last_before(dvol, last_closed - pd.Timedelta(hours=24))
            r["iv_rv_spread"] = r["dvol"] / 100 / np.sqrt(365) - r["rv_168h"] if not np.isnan(r["dvol"]) else np.nan
        r["funding_ann_24h"] = _last_before(fund24, last_closed) if fund24 is not None else np.nan
        if fng is not None:
            r["fng"] = _last_before(fng, T)
            r["fng_chg_7d"] = r["fng"] - _last_before(fng, T - pd.Timedelta(days=7))
        # ماکرو: فقط روزهای معاملاتی قبل از امروز (امروز هنوز بازار سهام باز نشده)
        if len(macro):
            m = macro[macro.index < pd.Timestamp(d, tz="UTC")]
            for col in macro.columns:
                s = m[col].dropna()
                if len(s) >= 6:
                    r[f"{col}_chg_1d"] = np.log(s.iloc[-1] / s.iloc[-2])
                    r[f"{col}_chg_5d"] = np.log(s.iloc[-1] / s.iloc[-6])

        # سیگمای فرمول فعلی ایجنت (برای مقایسه)
        sig_atr = r["atr14d_pct"] / 1.6
        dv = r.get("dvol", np.nan)
        r["sigma_current"] = (0.6 * dv / 100 / np.sqrt(365) + 0.4 * sig_atr) if not np.isnan(dv) else sig_atr
        r["sigma_current"] *= 1.1 if d.weekday() == 0 else 1.0

        if labeled:
            w = h[(h.index >= T.ceil("h")) & (h.index < end)]
            if len(w) < 20:
                continue
            r["y_high"] = np.log(w.high.max() / ref)
            r["y_low"] = np.log(w.low.min() / ref)
            r["y_ret"] = np.log(w.close.iloc[-1] / ref)
            r["y_exc"] = max(r["y_high"], -r["y_low"])          # بزرگ‌ترین فاصله از قیمت مرجع
        rows.append(r)
    df = pd.DataFrame(rows).set_index("date").sort_index()
    return df.replace([np.inf, -np.inf], np.nan)


TARGETS = ["y_high", "y_low", "y_ret", "y_exc"]
NON_FEATURES = set(TARGETS) | {"T_utc", "ref_price", "sigma_current"}


def feature_columns(df):
    return [c for c in df.columns if c not in NON_FEATURES]
