"""غربال بازارهای Dukascopy بر اساس نوسان: کندل روزانه سالانه (BID_candles_day_1) → دامنهٔ روزانهٔ میانه ٪،
تعداد لگ‌های ≥۲۰٪ (زیگزاگ روی بسته‌شدن) در سال، از ۲۰۲۰. خروجی data/ml/dukas_screen.csv
python -m ml.dukas_screen
"""
import lzma
import struct
import sys
import time

import numpy as np
import pandas as pd
import requests

from .zones_bo4h import OUT

URL = "https://datafeed.dukascopy.com/datafeed/{s}/{y}/BID_candles_day_1.bi5"
CANDS = {
    "fx": ["EURUSD", "GBPJPY", "EURJPY", "AUDJPY", "GBPAUD", "GBPNZD", "USDZAR", "USDMXN", "USDTRY"],
    "index": ["USATECHIDXUSD", "USA500IDXUSD", "USA30IDXUSD", "DEUIDXEUR", "JPNIDXJPY", "HKGIDXHKD"],
    "commodity": ["XAUUSD", "XAGUSD", "XPTUSD", "XPDUSD", "LIGHTCMDUSD", "BRENTCMDUSD", "GASCMDUSD",
                  "COPPERCMDUSD"],
    "stock": ["TSLAUSUSD", "NVDAUSUSD", "AMDUSUSD", "AAPLUSUSD", "NFLXUSUSD", "METAUSUSD", "AMZNUSUSD",
              "COINUSUSD", "MSTRUSUSD", "PLTRUSUSD", "BABAUSUSD"],
}


def year(sess, s, y):
    for k in range(8):
        try:
            r = sess.get(URL.format(s=s, y=y), timeout=30)
        except requests.RequestException:
            time.sleep(3 * (k + 1))
            continue
        if r.status_code == 404 or (r.ok and not r.content):
            return []
        if r.ok:
            t0 = pd.Timestamp(f"{y}-01-01", tz="UTC")
            return [(t0 + pd.Timedelta(seconds=t), o, h, l_, c, v)
                    for t, o, c, l_, h, v in struct.iter_unpack(">iiiiif", lzma.decompress(r.content))]
        time.sleep(5 * (k + 1))
    return []


def legs(c, th=0.20):
    """تعداد برگشت‌های ≥th (زیگزاگ روی بسته‌شدن)."""
    hi = lo = c[0]
    d, n = 0, 0
    for x in c[1:]:
        if d >= 0:
            hi = max(hi, x)
            if x <= hi / (1 + th):
                n, d, lo = n + 1, -1, x
                continue
        if d <= 0:
            lo = min(lo, x)
            if x >= lo * (1 + th):
                n, d, hi = n + 1, 1, x
    return n


def main():
    sess = requests.Session()
    sess.headers["User-Agent"] = "Mozilla/5.0"
    rows = []
    for grp, syms in CANDS.items():
        for s in syms:
            data = []
            for y in range(2020, 2027):
                data += year(sess, s, y)
                time.sleep(0.2)
            if not data:
                print(s, "no data", flush=True)
                continue
            d = pd.DataFrame(data, columns=["t", "o", "h", "l", "c", "v"]).set_index("t")
            d = d[(d.v > 0) & (d.h > d.l)]
            rng = (d.h / d.l - 1) * 100
            yrs = (d.index[-1] - d.index[0]).days / 365.25
            rows.append({"group": grp, "sym": s, "from": d.index[0].date(), "days": len(d),
                         "range_pct": round(rng.median(), 2), "legs20_per_y": round(legs(d.c.values) / yrs, 1)})
            print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(OUT / "dukas_screen.csv", index=False)


if __name__ == "__main__":
    main()
