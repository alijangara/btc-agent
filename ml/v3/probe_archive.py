"""Step 1b: can candles of delisted Binance pairs be downloaded from the public archive (data.binance.vision)?"""
import io
import json
import re
import zipfile

import requests

S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
BASE = "https://data.binance.vision/"
OUT = "data/ml/v3/out/probe_archive.json"


def ls(prefix):
    keys, prefs, marker = [], [], ""
    while True:
        r = requests.get(S3, params={"delimiter": "/", "prefix": prefix, "marker": marker}, timeout=60)
        r.raise_for_status()
        t = r.text
        keys += re.findall(r"<Key>([^<]+)</Key>", t)
        prefs += re.findall(r"<Prefix>([^<]+)</Prefix>", t)[1:] if marker == "" else re.findall(r"<Prefix>([^<]+)</Prefix>", t)[1:]
        if "<IsTruncated>true</IsTruncated>" not in t:
            break
        marker = (keys or prefs)[-1]
    return keys, prefs


def fetch(path):
    r = requests.get(BASE + path, timeout=60)
    if r.status_code != 200:
        return {"path": path, "status": r.status_code}
    z = zipfile.ZipFile(io.BytesIO(r.content))
    rows = z.read(z.namelist()[0]).decode().strip().splitlines()
    return {"path": path, "status": 200, "rows": len(rows), "first": rows[0][:120], "last": rows[-1][:120]}


def main():
    res = {}
    _, syms = ls("data/spot/monthly/klines/")
    syms = [s.split("/")[-2] for s in syms]
    usdt = [s for s in syms if s.endswith("USDT")]
    res["archive_symbols"] = len(syms)
    res["archive_usdt_symbols"] = len(usdt)
    info = requests.get("https://data-api.binance.vision/api/v3/exchangeInfo", timeout=60).json()["symbols"]
    trading = {s["symbol"] for s in info if s["status"] == "TRADING"}
    listed = {s["symbol"]: s["status"] for s in info}
    res["usdt_in_archive_not_trading_now"] = len([s for s in usdt if s not in trading])
    res["usdt_not_trading_sample"] = [s for s in usdt if s not in trading][:60]
    tests = {}
    for sym in ["WAVESUSDT", "SRMUSDT", "OMGUSDT", "MULTIUSDT", "BCCUSDT"]:
        keys, _ = ls(f"data/spot/monthly/klines/{sym}/5m/")
        months = sorted(re.findall(r"-(\d{4}-\d{2})\.zip$", " ".join(k for k in keys if k.endswith(".zip"))) or
                        [k[-11:-4] for k in keys if k.endswith(".zip")])
        d = {"exchangeInfo_status": listed.get(sym, "absent"), "months_5m": len(months),
             "first_month": months[0] if months else None, "last_month": months[-1] if months else None}
        if months:
            d["sample_5m"] = fetch(f"data/spot/monthly/klines/{sym}/5m/{sym}-5m-{months[-1]}.zip")
            d["sample_1d"] = fetch(f"data/spot/monthly/klines/{sym}/1d/{sym}-1d-{months[-1]}.zip")
            day = months[-1] + "-01"
            d["sample_1m_daily"] = fetch(f"data/spot/daily/klines/{sym}/1m/{sym}-1m-{day}.zip")
        r = requests.get("https://data-api.binance.vision/api/v3/klines", params={"symbol": sym, "interval": "1d", "limit": 2}, timeout=30)
        d["live_klines_endpoint"] = f"{r.status_code} {r.text[:80]}"
        tests[sym] = d
    tests["BTCUSDT_1m_daily_2021-03-15"] = fetch("data/spot/daily/klines/BTCUSDT/1m/BTCUSDT-1m-2021-03-15.zip")
    tests["BTCUSDT_5m_monthly_2017-08"] = fetch("data/spot/monthly/klines/BTCUSDT/5m/BTCUSDT-5m-2017-08.zip")
    tests["BTCUSDT_5m_daily_2026-12-10"] = fetch("data/spot/daily/klines/BTCUSDT/5m/BTCUSDT-5m-2026-12-10.zip")
    res["tests"] = tests
    import os
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(res, open(OUT, "w"), indent=1)
    print(json.dumps(res, indent=1)[:6000])


if __name__ == "__main__":
    main()
