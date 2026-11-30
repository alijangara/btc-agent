"""حسابدار: اندیکاتورها، سطوح، مناطق عرضه و تقاضا، Volume Profile، سشن‌ها و محدودهٔ آماری.
همهٔ عددهای گزارش از همین فایل می‌آیند؛ LLM فقط تفسیرشان می‌کند."""
import math
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from .config import EVENT_MULT, FORECAST_HOURS, LONDON_TZ, NY_CLOSE, NY_OPEN, NY_TZ, RANGE_K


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
def ny_window(now=None):
    """زمان باز شدن بعدی (یا امروزِ) نیویورک به UTC، پایان افق پیش‌بینی و پایان اعتبار معامله."""
    now = now or datetime.now(timezone.utc)
    ny = now.astimezone(ZoneInfo(NY_TZ))
    open_local = ny.replace(hour=NY_OPEN[0], minute=NY_OPEN[1], second=0, microsecond=0)
    if ny >= open_local + timedelta(hours=3):    # اگر خیلی دیر اجرا شد، روز کاری بعد
        open_local += timedelta(days=1)
    while open_local.weekday() >= 5:
        open_local += timedelta(days=1)
    close_local = open_local.replace(hour=NY_CLOSE[0], minute=NY_CLOSE[1])
    start = open_local.astimezone(timezone.utc)
    return start, start + timedelta(hours=FORECAST_HOURS), close_local.astimezone(timezone.utc)


def _hl(df):
    return (round(float(df.high.max())), round(float(df.low.min()))) if len(df) else (None, None)


def sessions(h1, window_start):
    """سقف و کف سشن آسیا و لندنِ همان روز، روز قبل، و (دوشنبه‌ها) آخر هفته و گپ CME."""
    lon, ny_tz = ZoneInfo(LONDON_TZ), ZoneInfo(NY_TZ)
    ny_open_local = window_start.astimezone(ny_tz)
    day_lon = window_start.astimezone(lon).replace(hour=0, minute=0, second=0, microsecond=0)
    asia_s, london_s = day_lon.astimezone(timezone.utc), day_lon.replace(hour=8).astimezone(timezone.utc)
    asia = h1[(h1.index >= asia_s) & (h1.index < london_s)]
    london = h1[(h1.index >= london_s) & (h1.index < window_start)]
    prev_s = asia_s - timedelta(days=1)
    prev = h1[(h1.index >= prev_s) & (h1.index < asia_s)]
    day = h1.index[-1].normalize()
    week = h1[h1.index >= day - pd.Timedelta(days=day.weekday())]
    out = {}
    out["asia_high"], out["asia_low"] = _hl(asia)
    out["london_high_so_far"], out["london_low_so_far"] = _hl(london)
    out["prev_day_high"], out["prev_day_low"] = _hl(prev)
    out["week_open"] = round(float(week.open.iloc[0])) if len(week) else None
    out["note"] = "Asia = 00:00-08:00 London; London = 08:00 London until the report."
    # دوشنبه: حرکت آخر هفته و گپ CME (بستهٔ جمعه ۱۶:۰۰ و بازگشایی یکشنبه ۱۷:۰۰ شیکاگو)
    if ny_open_local.weekday() == 0:
        chi = ZoneInfo("America/Chicago")
        base = ny_open_local.astimezone(chi)
        fri = (base - timedelta(days=3)).replace(hour=16, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
        sun = (base - timedelta(days=1)).replace(hour=17, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
        before, at_sun = h1[h1.index <= fri], h1[h1.index <= sun]
        weekend = h1[(h1.index > fri) & (h1.index <= sun)]
        if len(before) and len(at_sun) and len(weekend):
            fc, so = float(before.close.iloc[-1]), float(at_sun.close.iloc[-1])
            out["weekend"] = {
                "cme_friday_close_approx": round(fc), "cme_sunday_open_approx": round(so),
                "cme_gap_pct": round((so / fc - 1) * 100, 2),
                "weekend_high": round(float(weekend.high.max())), "weekend_low": round(float(weekend.low.min())),
                "note": "CME gap between Friday close and Sunday open often (not always) gets filled.",
            }
    return out


# ---------------------------------------------------------------- محدودهٔ آماری
def expected_range(price, atr_d, dvol=None, event_risk=False, dow=0):
    """σ روزانه از ترکیب نوسان ضمنی آپشن‌ها (DVOL) و ATR.
    رنج‌ها با ضریب‌های کالیبره‌شده از بک‌تست ساخته می‌شوند (RANGE_K)، نه با فرض توزیع نرمال؛
    یعنی «رنج ۶۸٪» واقعاً حدود ۶۸٪ روزهای گذشته حفظ شده. مرکز رنج = قیمت فعلی
    (بک‌تست نشان داد امتیاز جهت مهارت ثابت‌شده‌ای ندارد، پس رنج را جابه‌جا نمی‌کنیم)."""
    sig_atr = (atr_d / price) / 1.6            # ATR روزانه تقریباً ۱٫۶ برابر σ بازده روزانه است
    if dvol:
        sig_iv = dvol / 100 / math.sqrt(365)
        sigma = 0.6 * sig_iv + 0.4 * sig_atr
    else:
        sig_iv, sigma = None, sig_atr
    mult = EVENT_MULT if event_risk else 1.0
    sigma *= mult
    k68, k95 = RANGE_K.get(dow, (1.4, 2.85))
    return {
        "sigma_pct": round(sigma * 100, 2),
        "sigma_iv_pct": round(sig_iv * 100, 2) if sig_iv else None,
        "sigma_atr_pct": round(sig_atr * 100, 2),
        "event_multiplier": mult,
        "k68": k68, "k95": k95,
        "center": round(price),
        "range_68": [round(price * (1 - k68 * sigma)), round(price * (1 + k68 * sigma))],
        "range_95": [round(price * (1 - k95 * sigma)), round(price * (1 + k95 * sigma))],
        "note": "Ranges calibrated on 2023-2026 data: the 68%/95% ranges actually held on ~68%/95% of past days. "
                "Typical (median) max move from the report price over 24h is about 1.2 sigma.",
    }
