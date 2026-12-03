"""دانلود دادهٔ تاریخی برای آموزش مدل (همه از منابع رایگان و بدون کلید).

- قیمت ۱ ساعتهٔ BTCUSDT بایننس از ۲۰۱۸
- DVOL (نوسان ضمنی آپشن‌ها) دریبیت از ۲۰۲۱، ۱ ساعته
- فاندینگ ساعتی Hyperliquid از ۲۰۲۳
- شاخص ترس و طمع از ۲۰۱۸، روزانه
- بسته‌شدن روزانهٔ DXY، نزدک، S&P، طلا، بازده ۱۰ ساله و USDJPY از Yahoo

خروجی: DataFrameهایی با ایندکس زمانی UTC. با --cache در پوشهٔ ml_cache/ ذخیره می‌شوند.
"""
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from btc_agent import http
from btc_agent.config import MACRO_TICKERS

log = logging.getLogger("ml")
CACHE = Path(__file__).resolve().parent.parent / "ml_cache"
START = datetime(2018, 1, 1, tzinfo=timezone.utc)


def _ms(dt):
    return int(dt.timestamp() * 1000)


def btc_hourly(start=START, interval="1h", symbol="BTCUSDT"):
    step_ms = {"1h": 3600_000, "15m": 900_000, "5m": 300_000, "1m": 60_000}[interval]
    rows, t = [], _ms(start)
    now = _ms(datetime.now(timezone.utc))
    while t < now:
        batch = http.get("https://data-api.binance.vision/api/v3/klines",
                         params={"symbol": symbol, "interval": interval, "startTime": t, "limit": 1000}).json()
        if not batch:
            break
        rows += batch
        t = batch[-1][0] + step_ms
        time.sleep(0.1)
    df = pd.DataFrame(rows).iloc[:, :8]
    df.columns = ["t", "open", "high", "low", "close", "volume", "ct", "quote_volume"]
    df.index = pd.to_datetime(df.pop("t"), unit="ms", utc=True)
    df = df[["open", "high", "low", "close", "volume", "quote_volume"]].astype(float)
    df = df[~df.index.duplicated()].sort_index()
    now = pd.Timestamp.now(tz="UTC")
    return df[df.index + pd.Timedelta(milliseconds=step_ms) <= now]   # فقط کندل‌های بسته‌شده


def btc_15m():
    return btc_hourly(START, "15m")


def dvol_hourly():
    out, start = [], datetime(2021, 3, 24, tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    step = 40 * 86400_000
    t = _ms(start)
    while t < _ms(now):
        r = http.get("https://www.deribit.com/api/v2/public/get_volatility_index_data",
                     params={"currency": "BTC", "start_timestamp": t, "end_timestamp": t + step,
                             "resolution": "3600"}).json()["result"]["data"]
        out += r
        t += step
        time.sleep(0.15)
    df = pd.DataFrame(out, columns=["t", "open", "high", "low", "close"])
    df.index = pd.to_datetime(df.pop("t"), unit="ms", utc=True)
    return df[~df.index.duplicated()].sort_index()[["close"]].rename(columns={"close": "dvol"})


def hl_funding():
    out, t = [], _ms(datetime(2023, 5, 1, tzinfo=timezone.utc))
    now = _ms(datetime.now(timezone.utc))
    while t < now:
        batch = http.post("https://api.hyperliquid.xyz/info",
                          json={"type": "fundingHistory", "coin": "BTC", "startTime": t}).json()
        if not batch:
            break
        out += batch
        nt = batch[-1]["time"] + 1
        if nt <= t:
            break
        t = nt
        time.sleep(0.2)
    df = pd.DataFrame(out)
    df.index = pd.to_datetime(df["time"], unit="ms", utc=True)
    return df[~df.index.duplicated()].sort_index()[["fundingRate"]].astype(float).rename(columns={"fundingRate": "funding"})


def fear_greed():
    d = http.get("https://api.alternative.me/fng/", params={"limit": 0}).json()["data"]
    df = pd.DataFrame(d)
    df.index = pd.to_datetime(df["timestamp"].astype(int), unit="s", utc=True)
    return df[["value"]].astype(float).rename(columns={"value": "fng"}).sort_index()


def yahoo_daily():
    cols = {}
    for name, tk in MACRO_TICKERS.items():
        try:
            j = http.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{tk}",
                         params={"range": "10y", "interval": "1d"}).json()["chart"]["result"][0]
            s = pd.Series(j["indicators"]["quote"][0]["close"],
                          index=pd.to_datetime(j["timestamp"], unit="s", utc=True).normalize())
            cols[name] = s[~s.index.duplicated()]
        except Exception as e:  # noqa: BLE001
            log.warning("yahoo %s failed: %s", name, e)
    return pd.DataFrame(cols).sort_index()


SOURCES = {"btc_1h": btc_hourly, "btc_15m": btc_15m, "dvol": dvol_hourly, "funding": hl_funding,
           "fng": fear_greed, "macro": yahoo_daily}


def load_all(use_cache=False):
    data = {}
    for name, fn in SOURCES.items():
        path = CACHE / f"{name}.pkl"
        if use_cache and path.exists():
            data[name] = pd.read_pickle(path)
            continue
        t0 = time.time()
        try:
            data[name] = fn()
            log.info("downloaded %s: %d rows (%s → %s) in %.0fs", name, len(data[name]),
                     data[name].index.min(), data[name].index.max(), time.time() - t0)
        except Exception as e:  # noqa: BLE001
            if name in ("btc_1h", "btc_15m"):
                raise
            log.warning("source %s failed, continuing without it: %s", name, e)
            data[name] = pd.DataFrame()
        if use_cache:
            CACHE.mkdir(exist_ok=True)
            data[name].to_pickle(path)
    return data
