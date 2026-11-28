"""جمع‌کننده: همهٔ داده‌ها از منابع رایگان و بدون کلید API.

نکته: سرورهای GitHub Actions در آمریکا هستند و api.binance.com و Bybit آمریکا را مسدود می‌کنند؛
برای همین از data-api.binance.vision (دادهٔ عمومی بایننس)، Coinbase، Deribit و Hyperliquid استفاده شده.
"""
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import pandas as pd

from . import http
from .config import MACRO_TICKERS, MAX_NEWS_ITEMS, NEWS_FEEDS

BINANCE = "https://data-api.binance.vision/api/v3"
COINBASE = "https://api.exchange.coinbase.com"
DERIBIT = "https://www.deribit.com/api/v2/public"
HYPERLIQUID = "https://api.hyperliquid.xyz/info"


# ---------------------------------------------------------------- قیمت و کندل
def binance_klines(interval="1h", total=1440):
    """کندل‌های BTCUSDT. total تعداد کندل؛ چند درخواست ۱۰۰۰تایی پشت سر هم."""
    rows, end_time = [], None
    while len(rows) < total:
        params = {"symbol": "BTCUSDT", "interval": interval, "limit": min(1000, total - len(rows))}
        if end_time:
            params["endTime"] = end_time
        batch = http.get(f"{BINANCE}/klines", params=params).json()
        if not batch:
            break
        rows = batch + rows
        end_time = batch[0][0] - 1
    df = pd.DataFrame(rows, columns=["t", "open", "high", "low", "close", "volume",
                                     "ct", "qv", "n", "tb", "tq", "ig"])
    df["time"] = pd.to_datetime(df["t"], unit="ms", utc=True)
    df = df.set_index("time")[["open", "high", "low", "close", "volume"]].astype(float)
    return df[~df.index.duplicated()].sort_index()


def coinbase_candles(granularity=3600, hours_back=24):
    """کندل‌های BTC-USD کوین‌بیس (حداکثر ۳۰۰ تا در هر درخواست)."""
    end = datetime.now(timezone.utc)
    start = end - timedelta(seconds=granularity * min(300, hours_back * 3600 // granularity))
    data = http.get(f"{COINBASE}/products/BTC-USD/candles",
                    params={"granularity": granularity, "start": start.isoformat(),
                            "end": end.isoformat()}).json()
    df = pd.DataFrame(data, columns=["t", "low", "high", "open", "close", "volume"])
    df["time"] = pd.to_datetime(df["t"], unit="s", utc=True)
    return df.set_index("time").sort_index()[["open", "high", "low", "close", "volume"]].astype(float)


def coinbase_premium(binance_1h):
    """اختلاف قیمت کوین‌بیس (خریداران آمریکایی/نهادی) با بایننس در ۲۴ ساعت اخیر، به درصد."""
    cb = coinbase_candles(3600, 24)
    joined = cb[["close"]].join(binance_1h[["close"]], lsuffix="_cb", rsuffix="_bn", how="inner")
    if joined.empty:
        raise RuntimeError("no overlapping candles")
    prem = (joined["close_cb"] / joined["close_bn"] - 1) * 100
    return {"premium_now_pct": round(float(prem.iloc[-1]), 4),
            "premium_24h_avg_pct": round(float(prem.mean()), 4)}


# ---------------------------------------------------------------- مشتقات
def hyperliquid_btc():
    meta, ctxs = http.post(HYPERLIQUID, json={"type": "metaAndAssetCtxs"}).json()
    idx = next(i for i, a in enumerate(meta["universe"]) if a["name"] == "BTC")
    c = ctxs[idx]
    funding_h = float(c["funding"])
    mark = float(c["markPx"])
    return {
        "funding_hourly": funding_h,
        "funding_annualized_pct": round(funding_h * 24 * 365 * 100, 2),
        "open_interest_btc": float(c["openInterest"]),
        "open_interest_usd": round(float(c["openInterest"]) * mark),
        "mark_price": mark,
        "day_volume_usd": float(c.get("dayNtlVlm", 0)),
    }


def deribit_perp():
    r = http.get(f"{DERIBIT}/ticker", params={"instrument_name": "BTC-PERPETUAL"}).json()["result"]
    f8 = r.get("funding_8h") or 0
    return {"funding_8h": f8, "funding_annualized_pct": round(f8 * 3 * 365 * 100, 2),
            "open_interest_usd": r.get("open_interest")}


def deribit_dvol():
    """DVOL = نوسان ضمنی ۳۰ روزهٔ آپشن‌های بیت‌کوین (سالانه، درصد)."""
    now = int(datetime.now(timezone.utc).timestamp() * 1000)
    r = http.get(f"{DERIBIT}/get_volatility_index_data",
                 params={"currency": "BTC", "start_timestamp": now - 8 * 86400_000,
                         "end_timestamp": now, "resolution": "3600"}).json()["result"]["data"]
    closes = [row[4] for row in r]
    return {"dvol": round(closes[-1], 2), "dvol_7d_avg": round(sum(closes) / len(closes), 2),
            "dvol_24h_change": round(closes[-1] - closes[-25], 2) if len(closes) > 25 else None}


_OPT = re.compile(r"BTC-(\d{1,2}[A-Z]{3}\d{2})-(\d+)-([CP])")


def deribit_options():
    """نسبت Put/Call و Max Pain نزدیک‌ترین سررسید مهم (حداقل ۱ روز آینده)."""
    items = http.get(f"{DERIBIT}/get_book_summary_by_currency",
                     params={"currency": "BTC", "kind": "option"}).json()["result"]
    rows = []
    for it in items:
        m = _OPT.match(it["instrument_name"])
        if m:
            exp = datetime.strptime(m.group(1), "%d%b%y").replace(hour=8, tzinfo=timezone.utc)
            rows.append({"exp": exp, "strike": float(m.group(2)), "type": m.group(3),
                         "oi": float(it.get("open_interest") or 0)})
    df = pd.DataFrame(rows)
    calls, puts = df[df.type == "C"].oi.sum(), df[df.type == "P"].oi.sum()
    now = datetime.now(timezone.utc)
    by_exp = df[df.exp > now + timedelta(hours=20)].groupby("exp").oi.sum()
    # بزرگ‌ترین سررسید در ۱۰ روز آینده، وگرنه نزدیک‌ترین
    soon = by_exp[by_exp.index < now + timedelta(days=10)]
    exp = (soon.idxmax() if not soon.empty else by_exp.index.min())
    e = df[df.exp == exp]
    strikes = sorted(e.strike.unique())

    def pain(s):
        c = e[e.type == "C"]
        p = e[e.type == "P"]
        return ((s - c.strike).clip(lower=0) * c.oi).sum() + ((p.strike - s).clip(lower=0) * p.oi).sum()

    max_pain = min(strikes, key=pain)
    return {"put_call_oi_ratio": round(puts / calls, 3) if calls else None,
            "key_expiry": exp.strftime("%Y-%m-%d"), "key_expiry_oi_btc": round(float(e.oi.sum())),
            "max_pain": max_pain}


# ---------------------------------------------------------------- ماکرو و همبستگی
def yahoo_daily(ticker, rng="3mo"):
    j = http.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}",
                 params={"range": rng, "interval": "1d"}).json()["chart"]["result"][0]
    s = pd.Series(j["indicators"]["quote"][0]["close"],
                  index=pd.to_datetime(j["timestamp"], unit="s", utc=True).normalize())
    return s.dropna()


def macro(btc_daily):
    out = {}
    btc_ret = btc_daily["close"].pct_change()
    btc_ret.index = btc_ret.index.normalize()
    for name, tk in MACRO_TICKERS.items():
        try:
            s = yahoo_daily(tk)
            r = s.pct_change()
            corr = r.to_frame("x").join(btc_ret.rename("btc"), how="inner").tail(30).corr().iloc[0, 1]
            out[name] = {"last": round(float(s.iloc[-1]), 4),
                         "chg_1d_pct": round(float(r.iloc[-1] * 100), 3),
                         "chg_5d_pct": round(float((s.iloc[-1] / s.iloc[-6] - 1) * 100), 3),
                         "corr_30d_with_btc": None if pd.isna(corr) else round(float(corr), 2),
                         "as_of": s.index[-1].strftime("%Y-%m-%d")}
        except Exception as e:  # noqa: BLE001
            out[name] = {"error": str(e)[:100]}
    return out


# ---------------------------------------------------------------- سنتیمنت
def fear_greed():
    d = http.get("https://api.alternative.me/fng/", params={"limit": 7}).json()["data"]
    return {"value": int(d[0]["value"]), "label": d[0]["value_classification"],
            "week_ago": int(d[-1]["value"])}


# ---------------------------------------------------------------- تقویم اقتصادی
def economic_calendar(hours_ahead=36):
    """رویدادهای پراهمیت دلار آمریکا در ۳۶ ساعت آینده (ForexFactory)."""
    items = http.get("https://nfs.faireconomy.media/ff_calendar_thisweek.json").json()
    now = datetime.now(timezone.utc)
    out = []
    for it in items:
        if it.get("country") != "USD" or it.get("impact") not in ("High", "Medium"):
            continue
        try:
            t = datetime.fromisoformat(it["date"]).astimezone(timezone.utc)
        except (KeyError, ValueError):
            continue
        if now - timedelta(hours=2) <= t <= now + timedelta(hours=hours_ahead):
            out.append({"time_utc": t.strftime("%a %H:%M"), "event": it.get("title"),
                        "impact": it["impact"], "forecast": it.get("forecast"),
                        "previous": it.get("previous")})
    return out


# ---------------------------------------------------------------- اخبار
def _norm(title):
    return re.sub(r"[^a-z0-9 ]", "", title.lower())[:70]


def news(since_hours=24):
    cutoff = datetime.now(timezone.utc) - timedelta(hours=since_hours)
    seen, items = set(), []
    for url in NEWS_FEEDS:
        try:
            root = ET.fromstring(http.get(url, retries=2).content)
        except Exception:  # noqa: BLE001
            continue
        for it in root.iter("item"):
            title = (it.findtext("title") or "").strip()
            pub = it.findtext("pubDate")
            try:
                t = parsedate_to_datetime(pub).astimezone(timezone.utc) if pub else None
            except (TypeError, ValueError):
                t = None
            if not title or (t and t < cutoff):
                continue
            key = _norm(title)
            if key in seen:
                continue
            seen.add(key)
            desc = re.sub(r"<[^>]+>", "", it.findtext("description") or "")[:240]
            items.append({"title": title, "summary": desc.strip(),
                          "source": url.split("/")[2].replace("www.", ""),
                          "published": t.strftime("%m-%d %H:%M") if t else "?",
                          "_t": t or cutoff})
    items.sort(key=lambda x: x["_t"], reverse=True)
    for i, it in enumerate(items):
        it.pop("_t")
        it["id"] = i
    return items[:MAX_NEWS_ITEMS]
