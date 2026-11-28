"""به هر سیگنال نمره‌ای بین ۲- (خیلی نزولی) تا ۲+ (خیلی صعودی) می‌دهد، با توضیح کوتاه."""
from .config import SIGNAL_WEIGHTS


def _clamp(x, lo=-2.0, hi=2.0):
    return max(lo, min(hi, x))


def score_all(ind, deriv, prev_state, macro, fng, premium, news_score):
    s = {}

    # روند: موقعیت قیمت نسبت به EMAهای روزانه
    p = ind["price"]
    t = sum([p > ind["ema20_d"], p > ind["ema50_d"], p > ind["ema200_d"]])
    s["trend"] = (_clamp((t - 1.5) * 1.2), f"قیمت بالای {t} از ۳ میانگین EMA20/50/200 روزانه")

    # مومنتوم: RSI و MACD چهارساعته
    r = ind["rsi14_4h"]
    if r > 75:
        m, why = -1.0, f"RSI 4h={r} اشباع خرید"
    elif r < 25:
        m, why = 1.0, f"RSI 4h={r} اشباع فروش"
    else:
        m, why = (r - 50) / 20, f"RSI 4h={r}"
    m += 0.5 if ind["macd_hist_4h"] > 0 else -0.5
    s["momentum"] = (_clamp(m), why + f"، MACD 4h {'مثبت' if ind['macd_hist_4h'] > 0 else 'منفی'}")

    # فاندینگ: معکوس (contrarian) — فاندینگ خیلی مثبت یعنی لانگ‌های شلوغ
    fr = deriv.get("funding_annualized_pct_avg")
    if fr is not None:
        if fr > 30:
            v = -1.5
        elif fr > 15:
            v = -0.75
        elif fr < -10:
            v = 1.0
        elif fr < 0:
            v = 0.4
        else:
            v = 0.0
        s["funding"] = (v, f"فاندینگ سالانه ≈ {fr}٪")

    # اوپن اینترست: تغییر نسبت به اجرای قبلی، همراه با جهت قیمت
    oi = deriv.get("hl_oi_btc")
    prev_oi, prev_px = prev_state.get("hl_oi_btc"), prev_state.get("price")
    if oi and prev_oi and prev_px:
        doi = (oi / prev_oi - 1) * 100
        dpx = (p / prev_px - 1) * 100
        if doi > 3 and dpx > 0:
            v, why = (0.5 if (fr or 0) < 20 else -0.75), "قیمت↑ و OI↑"
        elif doi > 3 and dpx < 0:
            v, why = -0.75, "قیمت↓ و OI↑ (شورت‌های جدید)"
        elif doi < -3 and dpx > 0:
            v, why = 0.25, "قیمت↑ و OI↓ (شورت اسکوییز)"
        elif doi < -3 and dpx < 0:
            v, why = 0.0, "قیمت↓ و OI↓ (لیکوییدیشن لانگ‌ها/تخلیه)"
        else:
            v, why = 0.0, "OI تقریباً ثابت"
        s["open_interest"] = (v, f"{why}؛ تغییر OI {doi:+.1f}٪ از اجرای قبل")

    # ترس و طمع: معکوس
    if fng:
        f = fng["value"]
        v = 1.0 if f < 20 else 0.5 if f < 35 else -1.0 if f > 80 else -0.5 if f > 65 else 0.0
        s["fear_greed"] = (v, f"شاخص ترس و طمع {f} ({fng['label']})")

    # دلار: رابطهٔ معکوس
    dxy = (macro or {}).get("DXY", {})
    if "chg_1d_pct" in dxy:
        s["dxy"] = (_clamp(-dxy["chg_1d_pct"] / 0.3), f"DXY روز قبل {dxy['chg_1d_pct']:+.2f}٪")

    # نزدک: با علامت همبستگی واقعی ۳۰ روزه
    nq = (macro or {}).get("Nasdaq100_fut", {})
    if "chg_1d_pct" in nq:
        corr = nq.get("corr_30d_with_btc") or 0.3
        s["nasdaq"] = (_clamp(nq["chg_1d_pct"] / 1.0 * (1 if corr >= 0 else -1) * min(1, abs(corr) * 2)),
                       f"نزدک فیوچرز {nq['chg_1d_pct']:+.2f}٪، همبستگی ۳۰ روزه {corr}")

    # پرمیوم کوین‌بیس: تقاضای اسپات آمریکا (پراکسی رفتار نهادی‌ها/نهنگ‌ها)
    if premium:
        pr = premium["premium_24h_avg_pct"]
        s["coinbase_premium"] = (_clamp(pr / 0.05), f"میانگین پرمیوم کوین‌بیس ۲۴ ساعت {pr:+.3f}٪")

    if news_score is not None:
        s["news"] = (_clamp(news_score), f"امتیاز وزنی اخبار {news_score:+.2f}")

    num = sum(SIGNAL_WEIGHTS.get(k, 1) * v for k, (v, _) in s.items())
    den = sum(SIGNAL_WEIGHTS.get(k, 1) for k in s)
    composite = round(num / den, 3) if den else 0.0
    return {k: {"score": round(v, 2), "why": w} for k, (v, w) in s.items()}, composite


def bias_label(composite):
    if composite > 0.35:
        return "bullish"
    if composite < -0.35:
        return "bearish"
    return "neutral"
