"""OANDA v20 REST client (demo / fxTrade Practice) for the gold & forex account.

Secrets (GitHub Actions): OANDA_TOKEN, OANDA_ACCOUNT.
python -m ml.fx.oanda check     -> account summary, instrument availability, latest candles (read-only)
"""
import os
import sys
import time

import pandas as pd
import requests

PRACTICE = "https://api-fxpractice.oanda.com"
LIVE = "https://api-fxtrade.oanda.com"


def oname(sym):
    """XAUUSD -> XAU_USD, NAS100USD -> NAS100_USD"""
    return f"{sym[:-3]}_{sym[-3:]}"


def sname(inst):
    return inst.replace("_", "")


class Client:
    def __init__(self, token=None, account=None, host=None):
        self.acc = (account or os.environ["OANDA_ACCOUNT"]).strip()
        self.host = host or os.environ.get("OANDA_HOST", PRACTICE)
        self.s = requests.Session()
        self.s.headers.update({"Authorization": f"Bearer {(token or os.environ['OANDA_TOKEN']).strip()}",
                               "Content-Type": "application/json", "Accept-Datetime-Format": "RFC3339"})
        self._inst = None

    def _req(self, method, path, **kw):
        url = f"{self.host}/v3{path}"
        for k in range(4):
            try:
                r = self.s.request(method, url, timeout=30, **kw)
                if r.status_code in (429, 500, 502, 503, 504) or (method == "GET" and r.status_code >= 500):
                    raise requests.RequestException(f"HTTP {r.status_code}")
                return r
            except requests.RequestException as e:
                if k == 3:
                    raise
                time.sleep(1 + 2 * k)
                last = e  # noqa: F841

    def get(self, path, **params):
        r = self._req("GET", path, params=params)
        r.raise_for_status()
        return r.json()

    # ---------------------------------------------------------------- account / instruments / prices
    def summary(self):
        return self.get(f"/accounts/{self.acc}/summary")["account"]

    def instruments(self):
        if self._inst is None:
            self._inst = {i["name"]: i for i in self.get(f"/accounts/{self.acc}/instruments")["instruments"]}
        return self._inst

    def pricing(self, syms):
        j = self.get(f"/accounts/{self.acc}/pricing", instruments=",".join(oname(x) for x in syms),
                     includeHomeConversions="true")
        conv = {c["currency"]: float(c["accountLoss"]) for c in j.get("homeConversions", [])}
        out = {}
        for p in j["prices"]:
            out[sname(p["instrument"])] = {"bid": float(p["bids"][0]["price"]), "ask": float(p["asks"][0]["price"]),
                                           "tradeable": p.get("tradeable", True)}
        return out, conv

    def candles(self, sym, gran="M5", start=None, count=5000, price="M"):
        p = {"granularity": gran, "price": price, "count": count}
        if start is not None:
            p["from"] = pd.Timestamp(start).isoformat()
        j = self.get(f"/instruments/{oname(sym)}/candles", **p)
        key = {"M": "mid", "B": "bid", "A": "ask"}[price]
        rows = [(pd.Timestamp(c["time"]), float(c[key]["o"]), float(c[key]["h"]), float(c[key]["l"]),
                 float(c[key]["c"])) for c in j["candles"] if c["complete"]]
        df = pd.DataFrame(rows, columns=["t", "open", "high", "low", "close"]).set_index("t")
        return df

    def history(self, sym, gran, start, end=None):
        """All complete candles from start (paged)."""
        parts, t = [], pd.Timestamp(start)
        end = end or pd.Timestamp.now(tz="UTC")
        while t < end:
            df = self.candles(sym, gran, start=t)
            if not len(df):
                break
            parts.append(df)
            nt = df.index[-1] + pd.Timedelta("1s")
            if nt <= t or len(df) < 10:
                break
            t = nt
        if not parts:
            return pd.DataFrame(columns=["open", "high", "low", "close"])
        out = pd.concat(parts)
        return out[~out.index.duplicated(keep="last")].sort_index()

    # ---------------------------------------------------------------- trading
    def fmt(self, sym, price):
        return f"{price:.{self.instruments()[oname(sym)]['displayPrecision']}f}"

    def units_round(self, sym, u):
        p = int(self.instruments()[oname(sym)].get("tradeUnitsPrecision", 0))
        return round(u, p) if p > 0 else int(u)

    def open_trades(self):
        return self.get(f"/accounts/{self.acc}/openTrades")["trades"]

    def pending_orders(self):
        return self.get(f"/accounts/{self.acc}/pendingOrders")["orders"]

    def limit_order(self, sym, units, price, sl, tp, cid, comment):
        o = {"type": "LIMIT", "instrument": oname(sym), "units": str(units), "price": self.fmt(sym, price),
             "timeInForce": "GTC", "positionFill": "DEFAULT",
             "stopLossOnFill": {"price": self.fmt(sym, sl), "timeInForce": "GTC"},
             "clientExtensions": {"id": cid, "tag": "v3", "comment": comment[:120]},
             "tradeClientExtensions": {"id": cid, "tag": "v3", "comment": comment[:120]}}
        if tp is not None:
            o["takeProfitOnFill"] = {"price": self.fmt(sym, tp), "timeInForce": "GTC"}
        r = self._req("POST", f"/accounts/{self.acc}/orders", json={"order": o})
        return r.status_code, r.json()

    def cancel(self, order_id):
        r = self._req("PUT", f"/accounts/{self.acc}/orders/{order_id}/cancel")
        return r.status_code, r.json()

    def trade_orders(self, trade_id, sl=None, trailing=None, tp=None, sym=None):
        body = {}
        if sl is not None:
            body["stopLoss"] = {"price": self.fmt(sym, sl), "timeInForce": "GTC"}
        if trailing is not None:
            body["trailingStopLoss"] = {"distance": self.fmt(sym, trailing), "timeInForce": "GTC"}
        if tp is not None:
            body["takeProfit"] = {"price": self.fmt(sym, tp), "timeInForce": "GTC"}
        r = self._req("PUT", f"/accounts/{self.acc}/trades/{trade_id}/orders", json=body)
        return r.status_code, r.json()

    def close_trade(self, trade_id):
        r = self._req("PUT", f"/accounts/{self.acc}/trades/{trade_id}/close", json={"units": "ALL"})
        return r.status_code, r.json()

    def transactions_since(self, tid):
        return self.get(f"/accounts/{self.acc}/transactions/sinceid", id=str(tid))

    def last_transaction_id(self):
        return self.summary()["lastTransactionID"]


def check():
    from ml.fx.data import INSTRUMENTS
    tok, acc = os.environ.get("OANDA_TOKEN", ""), os.environ.get("OANDA_ACCOUNT", "").strip()
    print("secrets present:", {"OANDA_TOKEN": bool(tok.strip()), "OANDA_ACCOUNT": bool(acc)})
    if not tok.strip() or not acc:
        return
    c = Client()
    a = c.summary()
    print({k: a.get(k) for k in ("currency", "balance", "NAV", "openTradeCount", "pendingOrderCount", "marginRate")})
    names = c.instruments()
    miss = [x for x in INSTRUMENTS if oname(x) not in names]
    print("our 29 available:", 29 - len(miss), "| missing:", miss)
    px, conv = c.pricing(["EURUSD", "XAUUSD", "GBPJPY"])
    print(px, conv)
    h = c.candles("EURUSD", "H1", count=3)
    print(h)


if __name__ == "__main__":
    {"check": check}[sys.argv[1]]()
