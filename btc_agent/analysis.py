"""حسابدار: اندیکاتورها، سطوح، مناطق عرضه و تقاضا، Volume Profile، سشن‌ها و محدودهٔ آماری.
همهٔ عددهای گزارش از همین فایل می‌آیند؛ LLM فقط تفسیرشان می‌کند."""
import math
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from .config import FORECAST_HOURS, LONDON_OPEN_HOUR, LONDON_TZ


# ---------------------------------------------------------------- اندیکاتورها
def ema(s, n):
    return s.ewm(span=n, adjust=False).mean()


def rsi(s, n=14):
    d = s.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def atr(df, n=14):
    pc = df["close"].shift()
    tr = pd.concat([df.high - df.low, (df.high - pc).abs(), (df.low - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def macd_hist(s):
    m = ema(s, 12) - ema(s, 26)
    return m - ema(m, 9)


def resample(df, rule):
    return df.resample(rule).agg({"open": "first", "high": "max", "low": "min",
                                  "close": "last", "volume": "sum"}).dropna()


def indicators(daily, h4):
    c, c4 = daily.close, h4.close
    return {
        "price": round(float(c.iloc[-1]), 1),
        "ema20_d": round(float(ema(c, 20).iloc[-1]), 1),
        "ema50_d": round(float(ema(c, 50).iloc[-1]), 1),
        "ema200_d": round(float(ema(c, 200).iloc[-1]), 1),
        "rsi14_d": round(float(rsi(c).iloc[-1]), 1),
        "rsi14_4h": round(float(rsi(c4).iloc[-1]), 1),
        "macd_hist_d": round(float(macd_hist(c).iloc[-1]), 1),
        "macd_hist_4h": round(float(macd_hist(c4).iloc[-1]), 1),
        "atr14_d": round(float(atr(daily).iloc[-1]), 1),
        "atr14_4h": round(float(atr(h4).iloc[-1]), 1),
        "chg_24h_pct": round(float((c.iloc[-1] / c.iloc[-2] - 1) * 100), 2),
        "chg_7d_pct": round(float((c.iloc[-1] / c.iloc[-8] - 1) * 100), 2),
    }


# ---------------------------------------------------------------- سطوح حمایت و مقاومت
def swing_levels(h4, price, window=3, tol=0.005, max_dist=0.12):
    """پیوت‌های سقف و کف ۴ ساعته را خوشه‌بندی می‌کند؛ هر چه لمس بیشتر، سطح قوی‌تر."""
    hi, lo = h4.high.values, h4.low.values
    pts = []
    for i in range(window, len(h4) - window):
        if hi[i] == hi[i - window:i + window + 1].max():
            pts.append(hi[i])
        if lo[i] == lo[i - window:i + window + 1].min():
            pts.append(lo[i])
    pts.sort()
    clusters = []
    for p in pts:
        if clusters and abs(p / clusters[-1][-1] - 1) < tol:
            clusters[-1].append(p)
        else:
            clusters.append([p])
    levels = [{"price": round(float(np.mean(c)), 0), "touches": len(c)} for c in clusters]
    levels = [lv for lv in levels if abs(lv["price"] / price - 1) < max_dist]
    sup = sorted([lv for lv in levels if lv["price"] < price], key=lambda x: -x["price"])[:4]
    res = sorted([lv for lv in levels if lv["price"] > price], key=lambda x: x["price"])[:4]
    return {"supports": sup, "resistances": res}


# ---------------------------------------------------------------- مناطق عرضه و تقاضا
def supply_demand_zones(h4, price, impulse_atr=1.5, max_zones=3):
    """منطقهٔ تقاضا: کندلِ «پایه» قبل از یک حرکت انفجاری صعودی. منطقهٔ عرضه: برعکس.
    منطقه‌هایی که قیمت با بسته‌شدن از آن‌ها عبور کرده حذف می‌شوند؛ تعداد تست‌ها هم شمرده می‌شود."""
    a = atr(h4).values
    o, h, l, c = (h4[k].values for k in ("open", "high", "low", "close"))
    demand, supply = [], []
    for i in range(20, len(h4) - 2):
        move = c[i + 2] - c[i]
        body = abs(c[i] - o[i])
        if body > 0.7 * a[i]:            # پایه باید کندل کوچک باشد
            continue
        if move > impulse_atr * a[i]:
            zone = (l[i], max(o[i], c[i]))
            later = slice(i + 3, None)
            if (c[later] < zone[0]).any():
                continue
            tests = int(((l[later] <= zone[1]) & (l[later] >= zone[0] * 0.998)).sum())
            demand.append({"low": round(zone[0]), "high": round(zone[1]), "tests": tests,
                           "formed": h4.index[i].strftime("%m-%d %H:%M")})
        elif move < -impulse_atr * a[i]:
            zone = (min(o[i], c[i]), h[i])
            later = slice(i + 3, None)
            if (c[later] > zone[1]).any():
                continue
            tests = int(((h[later] >= zone[0]) & (h[later] <= zone[1] * 1.002)).sum())
            supply.append({"low": round(zone[0]), "high": round(zone[1]), "tests": tests,
                           "formed": h4.index[i].strftime("%m-%d %H:%M")})
    demand = sorted([z for z in demand if z["high"] < price], key=lambda z: -z["high"])[:max_zones]
    supply = sorted([z for z in supply if z["low"] > price], key=lambda z: z["low"])[:max_zones]
    return {"demand": demand, "supply": supply}


# ---------------------------------------------------------------- Volume Profile
def volume_profile(h1, days=30, bins=120):
    d = h1[h1.index >= h1.index[-1] - pd.Timedelta(days=days)]
    tp = (d.high + d.low + d.close) / 3
    hist, edges = np.histogram(tp, bins=bins, weights=d.volume)
    mids = (edges[:-1] + edges[1:]) / 2
    poc_i = int(hist.argmax())
    total, lo_i, hi_i, acc = hist.sum(), poc_i, poc_i, hist[poc_i]
    while acc < 0.7 * total:                      # Value Area = ۷۰٪ حجم دور POC
        up = hist[hi_i + 1] if hi_i + 1 < bins else -1
        dn = hist[lo_i - 1] if lo_i > 0 else -1
        if up >= dn:
            hi_i += 1
            acc += up
        else:
            lo_i -= 1
            acc += dn
    # گره‌های کم‌حجم (LVN) داخل محدوده: قیمت معمولاً سریع از آن‌ها عبور می‌کند
    thr = np.percentile(hist, 15)
    lvn = [round(float(mids[i])) for i in range(1, bins - 1)
           if hist[i] <= thr and hist[i] < hist[i - 1] and hist[i] < hist[i + 1]]
    return {"days": days, "poc": round(float(mids[poc_i])), "vah": round(float(mids[hi_i])),
            "val": round(float(mids[lo_i])), "low_volume_nodes": lvn[:6]}


# ---------------------------------------------------------------- سشن‌ها
def london_window(now=None):
    """زمان باز شدن بعدی (یا امروزِ) لندن به UTC و پایان افق پیش‌بینی."""
    now = now or datetime.now(timezone.utc)
    lon = now.astimezone(ZoneInfo(LONDON_TZ))
    open_local = lon.replace(hour=LONDON_OPEN_HOUR, minute=0, second=0, microsecond=0)
    if lon >= open_local + timedelta(hours=4):   # اگر خیلی دیر اجرا شد، روز کاری بعد
        open_local += timedelta(days=1)
    while open_local.weekday() >= 5:
        open_local += timedelta(days=1)
    start = open_local.astimezone(timezone.utc)
    return start, start + timedelta(hours=FORECAST_HOURS)


def sessions(h1, window_start):
    lon = ZoneInfo(LONDON_TZ)
    ws_local = window_start.astimezone(lon)
    asia_start = ws_local.replace(hour=0).astimezone(timezone.utc)
    asia = h1[(h1.index >= asia_start) & (h1.index < window_start)]
    day = h1.index[-1].normalize()
    prev = h1[(h1.index >= day - pd.Timedelta(days=1)) & (h1.index < day)]
    week_start = day - pd.Timedelta(days=day.weekday())
    week = h1[h1.index >= week_start]
    out = {
        "asia_high": round(float(asia.high.max())) if len(asia) else None,
        "asia_low": round(float(asia.low.min())) if len(asia) else None,
        "prev_day_high": round(float(prev.high.max())) if len(prev) else None,
        "prev_day_low": round(float(prev.low.min())) if len(prev) else None,
        "week_open": round(float(week.open.iloc[0])) if len(week) else None,
    }
    # دوشنبه: حرکت آخر هفته و گپ تقریبی CME (بستهٔ جمعه ساعت ۱۶ شیکاگو)
    if ws_local.weekday() == 0:
        chi = ZoneInfo("America/Chicago")
        fri = (ws_local - timedelta(days=3)).astimezone(chi).replace(hour=16, minute=0, second=0, microsecond=0)
        fri_utc = fri.astimezone(timezone.utc)
        before = h1[h1.index <= fri_utc]
        weekend = h1[h1.index > fri_utc]
        if len(before) and len(weekend):
            cme_close = float(before.close.iloc[-1])
            now_p = float(h1.close.iloc[-1])
            out["weekend"] = {
                "cme_friday_close_approx": round(cme_close),
                "move_since_pct": round((now_p / cme_close - 1) * 100, 2),
                "weekend_high": round(float(weekend.high.max())),
                "weekend_low": round(float(weekend.low.min())),
                "note": "CME gap ≈ فاصلهٔ قیمت فعلی تا بستهٔ جمعهٔ CME؛ اغلب (نه همیشه) پر می‌شود",
            }
    return out


# ---------------------------------------------------------------- محدودهٔ آماری
def expected_range(price, atr_d, dvol=None, score=0.0, event_risk=False, monday=False):
    """σ روزانه از ترکیب نوسان ضمنی آپشن‌ها (DVOL) و ATR. ±۱σ ≈ ۶۸٪ و ±۲σ ≈ ۹۵٪ احتمال
    (با فرض توزیع نرمال؛ بازار واقعی دُم چاق‌تری دارد، پس محدودهٔ ۹۵٪ را خوش‌بینانه بدان)."""
    sig_atr = (atr_d / price) / 1.6            # ATR روزانه تقریباً ۱٫۶ برابر σ بازده روزانه است
    if dvol:
        sig_iv = dvol / 100 / math.sqrt(365)
        sigma = 0.6 * sig_iv + 0.4 * sig_atr
    else:
        sig_iv, sigma = None, sig_atr
    mult = 1.0 * (1.2 if event_risk else 1.0) * (1.1 if monday else 1.0)
    sigma *= mult
    drift = 0.25 * (score / 2) * sigma           # امتیاز کلی مرکز محدوده را کمی جابه‌جا می‌کند
    center = price * (1 + drift)
    return {
        "sigma_pct": round(sigma * 100, 2),
        "sigma_iv_pct": round(sig_iv * 100, 2) if sig_iv else None,
        "sigma_atr_pct": round(sig_atr * 100, 2),
        "multiplier": mult,
        "center": round(center),
        "range_68": [round(center * (1 - sigma)), round(center * (1 + sigma))],
        "range_95": [round(center * (1 - 2 * sigma)), round(center * (1 + 2 * sigma))],
    }
