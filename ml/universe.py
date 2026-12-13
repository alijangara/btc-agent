"""فهرست بازارهای ارز دیجیتال برای تست گسترده (قانون انتخاب از قبل ثابت، مستقل از نتیجهٔ بک‌تست):
جفت‌های USDT اسپات بایننس در حال معامله؛ بدون استیبل‌کوین، توکن‌های پگ/رپ و اهرمی؛
میانگین حجم روزانهٔ ۹۰ روز اخیر ≥ ۱ میلیون دلار؛ شروع معاملات ≤ ۲۰۲۴-۰۶-۰۱.
python -m ml.universe → data/ml/bt_univ_list.csv
"""
import time

import pandas as pd

from btc_agent import http

from .zones_bo4h import OUT

API = "https://data-api.binance.vision/api/v3"
STABLE = {"USDC", "FDUSD", "TUSD", "BUSD", "DAI", "USDP", "EUR", "AEUR", "USDE", "XUSD", "BFUSD", "RLUSD", "USD1",
          "EURI", "GBP", "TRY", "BRL", "PYUSD", "USDS", "UST", "USTC", "SUSD", "PAXG", "WBTC", "WBETH", "BETH", "BNSOL"}
DONE = {"BTC", "ETH", "BNB", "ADA", "LINK", "SOL", "XRP", "DOGE", "AVAX", "DOT", "LTC", "ETC", "BCH", "TRX", "XLM",
        "ATOM", "UNI", "FIL", "NEAR", "AAVE"}
MIN_VOL, LISTED_BY = 1e6, "2024-06-01"


def main():
    info = http.get(f"{API}/exchangeInfo").json()["symbols"]
    syms = [s for s in info if s["quoteAsset"] == "USDT" and s["status"] == "TRADING"
            and s.get("isSpotTradingAllowed", True) and s["baseAsset"] not in STABLE
            and not s["baseAsset"].endswith(("UP", "DOWN", "BULL", "BEAR"))]
    rows = []
    for s in syms:
        k = http.get(f"{API}/klines", params={"symbol": s["symbol"], "interval": "1d", "limit": 90}).json()
        first = http.get(f"{API}/klines", params={"symbol": s["symbol"], "interval": "1d", "startTime": 0,
                                                  "limit": 1}).json()
        if not k or not first:
            continue
        vol = sum(float(x[7]) for x in k) / len(k)
        t0 = pd.Timestamp(first[0][0], unit="ms", tz="UTC")
        rows.append({"sym": s["symbol"], "base": s["baseAsset"], "vol90_musd": round(vol / 1e6, 1),
                     "listed": t0.date(), "done": s["baseAsset"] in DONE})
        time.sleep(0.05)
    df = pd.DataFrame(rows)
    df["ok"] = (df.vol90_musd >= MIN_VOL / 1e6) & (pd.to_datetime(df.listed) <= LISTED_BY)
    df.sort_values("vol90_musd", ascending=False).to_csv(OUT / "bt_univ_list.csv", index=False)
    print("all", len(df), "eligible", int(df.ok.sum()), "new", int((df.ok & ~df.done).sum()))


if __name__ == "__main__":
    main()
