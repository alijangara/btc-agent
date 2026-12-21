"""OANDA v20 REST client (demo / fxTrade Practice) for the gold & forex paper account.

Secrets (GitHub Actions): OANDA_TOKEN, OANDA_ACCOUNT. Nothing here places an order unless a function says so.
python -m ml.fx.oanda check     -> account summary, instrument availability, latest candles (read-only)
"""
import os
import sys

import pandas as pd
import requests

PRACTICE = "https://api-fxpractice.oanda.com"
LIVE = "https://api-fxtrade.oanda.com"


def _host():
    return os.environ.get("OANDA_HOST", PRACTICE)


def _s():
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {os.environ['OANDA_TOKEN'].strip()}",
                      "Accept-Datetime-Format": "RFC3339"})
    return s


def oname(sym):
    """XAUUSD -> XAU_USD"""
    return f"{sym[:3]}_{sym[3:]}"


def candles(s, sym, gran="M5", count=500, start=None, price="M"):
    p = {"granularity": gran, "price": price}
    if start is not None:
        p.update({"from": pd.Timestamp(start).isoformat(), "count": count})
    else:
        p["count"] = count
    r = s.get(f"{_host()}/v3/instruments/{oname(sym)}/candles", params=p, timeout=30)
    r.raise_for_status()
    key = {"M": "mid", "B": "bid", "A": "ask"}[price]
    rows = [(pd.Timestamp(c["time"]), float(c[key]["o"]), float(c[key]["h"]), float(c[key]["l"]),
             float(c[key]["c"]), c["complete"]) for c in r.json()["candles"]]
    return pd.DataFrame(rows, columns=["t", "open", "high", "low", "close", "complete"]).set_index("t")


def check():
    from ml.fx.data import INSTRUMENTS
    tok, acc = os.environ.get("OANDA_TOKEN", ""), os.environ.get("OANDA_ACCOUNT", "").strip()
    print("secrets present:", {"OANDA_TOKEN": bool(tok.strip()), "OANDA_ACCOUNT": bool(acc)},
          "| account id format:", (acc[:4] + "…" + acc[-4:]) if acc else None)
    if not tok.strip() or not acc:
        return
    s = _s()
    for host in (PRACTICE, LIVE):
        r = s.get(f"{host}/v3/accounts", timeout=30)
        print("host", host.split("//")[1], "->", r.status_code, (r.json().get("accounts") if r.ok else r.text[:200]))
        if r.ok:
            os.environ["OANDA_HOST"] = host
            break
    r = s.get(f"{_host()}/v3/accounts/{acc}/summary", timeout=30)
    print("summary", r.status_code)
    if r.ok:
        a = r.json()["account"]
        print({k: a.get(k) for k in ("currency", "balance", "NAV", "openTradeCount", "openPositionCount",
                                     "marginRate", "hedgingEnabled", "guaranteedStopLossOrderMode")})
    else:
        print(r.text[:300])
        return
    r = s.get(f"{_host()}/v3/accounts/{acc}/instruments", timeout=30)
    names = {i["name"]: i for i in r.json().get("instruments", [])} if r.ok else {}
    miss = [x for x in INSTRUMENTS if oname(x) not in names]
    print("tradable instruments:", len(names), "| our 29 available:", 29 - len(miss), "| missing:", miss)
    for sym in ("EURUSD", "XAUUSD", "GBPJPY"):
        if oname(sym) not in names:
            continue
        m5 = candles(s, sym, "M5", 3)
        h1 = candles(s, sym, "H1", 5000)
        print(sym, "M5 latest:", m5.tail(2).to_dict("index"), "| H1 bars:", len(h1), "from", h1.index[0])
        i = names[oname(sym)]
        print("   pip location", i.get("pipLocation"), "min units", i.get("minimumTradeSize"),
              "margin", i.get("marginRate"))
    q = s.get(f"{_host()}/v3/accounts/{acc}/pricing", params={"instruments": "EUR_USD,XAU_USD"}, timeout=30)
    if q.ok:
        for p in q.json()["prices"]:
            print("price", p["instrument"], "bid", p["bids"][0]["price"], "ask", p["asks"][0]["price"],
                  "tradeable", p.get("tradeable"))


if __name__ == "__main__":
    {"check": check}[sys.argv[1]]()
