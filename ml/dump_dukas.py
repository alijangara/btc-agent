"""طلای اسپات (XAU/USD) از دادهٔ تاریخی رایگان Dukascopy: کندل‌های ۱ دقیقه‌ای روزانه (BID)
→ data/ml/coin/XAUUSD_1h.csv.gz و XAUUSD_5m.csv.gz (همان قالب ارزها).
python -m ml.dump_dukas XAUUSD 2023-06-01 [END] [SUFFIX]   (END اختیاری، SUFFIX برای فایل جدا مثل _old)
"""
import threading
from concurrent.futures import ThreadPoolExecutor
import lzma
import struct
import sys
import time
from datetime import date, timedelta

import pandas as pd
import requests

from .zones_bo4h import OUT

URL = "https://datafeed.dukascopy.com/datafeed/{s}/{y}/{m:02d}/{d:02d}/BID_candles_min_1.bi5"
POINT = {"XAUUSD": 1000, "XAGUSD": 1000, "LIGHTCMDUSD": 1000, "BRENTCMDUSD": 1000}


def day(sess, sym, dt):
    r = None
    for k in range(14):
        try:
            r = sess.get(URL.format(s=sym, y=dt.year, m=dt.month - 1, d=dt.day), timeout=30)
        except requests.RequestException as e:
            print("retry", dt, type(e).__name__, flush=True)
            time.sleep(3 * (k + 1))
            continue
        if r.status_code == 404 or (r.ok and not r.content):
            return []
        if r.ok:
            raw = lzma.decompress(r.content)
            t0 = pd.Timestamp(dt, tz="UTC")
            return [(t0 + pd.Timedelta(seconds=t), o, h, l_, c, v)
                    for t, o, c, l_, h, v in struct.iter_unpack(">iiiiif", raw)]
        print("retry", dt, r.status_code, flush=True)
        time.sleep(min(60, 5 * (k + 1)))
    print("MISSING", dt, getattr(r, "status_code", None), flush=True)  # روز از دست رفته (گزارش می‌شود)
    return []


_tl = threading.local()


def fetch(sym, dt):
    if not hasattr(_tl, "s"):
        _tl.s = requests.Session()
        _tl.s.headers["User-Agent"] = "Mozilla/5.0"
    out = day(_tl.s, sym, dt)
    if dt.day == 1:
        print(dt, len(out), flush=True)
    time.sleep(0.2)
    return out


def main():
    sym = sys.argv[1] if len(sys.argv) > 1 else "XAUUSD"
    d0 = date.fromisoformat(sys.argv[2] if len(sys.argv) > 2 else "2023-06-01")
    d1 = date.fromisoformat(sys.argv[3]) if len(sys.argv) > 3 else date.today()
    suf = sys.argv[4] if len(sys.argv) > 4 else ""
    days = [d0 + timedelta(days=i) for i in range((d1 - d0).days)]
    with ThreadPoolExecutor(2) as ex:
        rows = [r for part in ex.map(lambda x: fetch(sym, x), days) for r in part]
    m1 = pd.DataFrame(rows, columns=["t", "open", "high", "low", "close", "volume"]).set_index("t")
    m1[["open", "high", "low", "close"]] /= POINT.get(sym, 1000)
    m1 = m1[m1.volume > 0]  # دقیقه‌های بدون معامله (تعطیلی) حذف
    agg = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
    m5 = m1.resample("5min").agg(agg).dropna()
    h1 = m1.resample("1h").agg(agg).dropna()
    m5[["open", "high", "low", "close"]].round(3).to_csv(OUT / "coin" / f"{sym}_5m{suf}.csv.gz", compression="gzip")
    h1.round(3).to_csv(OUT / "coin" / f"{sym}_1h{suf}.csv.gz", compression="gzip")
    print(sym, "1m", len(m1), "5m", len(m5), "1h", len(h1), h1.index[0], h1.index[-1])
    print(h1.close.resample("QE").last().round(1).to_string())


if __name__ == "__main__":
    main()
