"""روش «گره داخل کندل شکست» روی چند ارز + آزمون فیلترهای روند (کاربر: معامله فقط هم‌جهت روند).

برای هر کندل شکست 4h (BTC, ETH, SOL, XRP): گره داخل کندل روی 15m، ورود/حد ضرر/مانع/room ≥ 1R، خروج ۵۰٪ در 1R
(ml/xrp_bonode, ml/xrp_method)، کارمزد واقعی (maker 0.02% ورود، taker 0.05% + لغزش 0.02% خروج) به R.
روند در لحظهٔ شکست (فقط داده‌های بسته‌شده قبل از کندل شکست):
  sma108_1h / sma108_4h : قیمت بالای/زیر SMA108
  d_sma50               : قیمت روزانه بالای/زیر SMA50 روزانه
  d_sma50_slope         : SMA50 روزانه نسبت به ۱۰ روز قبل
  struct_4h             : دو پیوت آخر 4h (k=3): HH+HL = صعودی، LH+LL = نزولی، وگرنه رنج
  struct_1d             : همان روی روزانه (k=2)
aligned = جهت معامله با روند یکی است. خروجی: data/ml/bonode_trend.md
python -m ml.bonode_trend
"""
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from .breakout import atr, breakouts
from .history import btc_hourly
from .label_batch3 import dedup
from .xrp_bonode import node_in_candle, obstacle
from .xrp_method import simulate
from .zones_bo4h import OUT

SYMS = {"BTCUSDT": datetime(2018, 1, 1, tzinfo=timezone.utc), "ETHUSDT": datetime(2018, 1, 1, tzinfo=timezone.utc),
        "SOLUSDT": datetime(2020, 9, 1, tzinfo=timezone.utc), "XRPUSDT": datetime(2018, 6, 1, tzinfo=timezone.utc)}
COST = 0.0002 + 0.0005 + 0.0002
AGG = {"open": "first", "high": "max", "low": "min", "close": "last"}


def structure(df, k, t):
    """جهت ساختار با پیوت‌های تأییدشده تا زمان t."""
    d = df[df.index + (df.index[1] - df.index[0]) * (k + 1) <= t]
    hi, lo = d.high.values, d.low.values
    ph = [hi[i] for i in range(k, len(d) - k) if hi[i] == hi[i - k:i + k + 1].max()]
    pl = [lo[i] for i in range(k, len(d) - k) if lo[i] == lo[i - k:i + k + 1].min()]
    if len(ph) < 2 or len(pl) < 2:
        return 0
    if ph[-1] > ph[-2] and pl[-1] > pl[-2]:
        return 1
    if ph[-1] < ph[-2] and pl[-1] < pl[-2]:
        return -1
    return 0


def main():
    rows = []
    for sym, start in SYMS.items():
        h1 = btc_hourly(start, "1h", sym)
        m15 = btc_hourly(start, "15m", sym)
        a1 = atr(h1)
        h4 = h1.resample("4h").agg(AGG).dropna()
        d1 = h1.resample("1D").agg(AGG).dropna()
        s108_1h = h1.close.rolling(108).mean()
        s108_4h = h4.close.rolling(108).mean()
        s50d = d1.close.rolling(50).mean()
        for x in dedup(breakouts(h4)):
            if not 600 < x["b"] < len(h4) - 2:
                continue
            bt, sign = x["time"], x["dir"]
            b4 = h4.loc[bt]
            nd = node_in_candle(m15, bt, sign, abs(b4.close - b4.open))
            if nd is None:
                continue
            E = nd["hi"] if sign == 1 else nd["lo"]
            S = (nd["lo"] if sign == 1 else nd["hi"]) - sign * 0.1 * a1.asof(bt)
            R = abs(E - S)
            ob = obstacle(h4, bt, sign, b4.high if sign == 1 else b4.low, E)
            room = abs(ob - E) / R if ob is not None else np.inf
            if room < 1:
                continue
            tgt = E + sign * 2 * R if room >= 2 else (ob if ob is not None else E + sign * 2 * R)
            res = simulate(m15, bt + pd.Timedelta("4h"), sign, E, S, tgt)
            if res["result"] == "not filled":
                continue
            r = res["r"] - COST * E / R
            # روند (فقط داده‌های بسته‌شده)
            c1 = h1.close[h1.index < bt]
            c4 = h4.close[h4.index < bt]
            dd = d1[d1.index + pd.Timedelta("1D") <= bt]
            sd = s50d.loc[dd.index]
            tr = {"sma108_1h": np.sign(c1.iloc[-1] - s108_1h[h1.index < bt].iloc[-1]),
                  "sma108_4h": np.sign(c4.iloc[-1] - s108_4h[h4.index < bt].iloc[-1]),
                  "d_sma50": np.sign(dd.close.iloc[-1] - sd.iloc[-1]),
                  "d_sma50_slope": np.sign(sd.iloc[-1] - sd.iloc[-11]),
                  "struct_4h": structure(h4[h4.index >= bt - pd.Timedelta(days=30)], 3, bt),
                  "struct_1d": structure(d1[d1.index >= bt - pd.Timedelta(days=150)], 2, bt)}
            rows.append({"sym": sym, "bt": str(bt), "dir": sign, "r": round(r, 3), "result": res["result"],
                         "risk_pct": R / E * 100, **{k: int(v) if np.isfinite(v) else 0 for k, v in tr.items()}})
        print(sym, "trades so far", len(rows), flush=True)
    D = pd.DataFrame(rows)
    D["period"] = np.where(pd.to_datetime(D.bt) < pd.Timestamp("2023-01-01", tz="UTC"), "<=2022", "2023+")
    D.to_csv(OUT / "bonode_trend_trades.csv", index=False)

    def st(g):
        return f"{len(g)} | {g.r.sum():+.1f} | {g.r.mean():+.3f} | {(g.r > 0).mean() * 100:.0f}%" if len(g) else "0 | – | – | –"
    L = ["# Node-inside-breakout-candle + trend filters (BTC, ETH, SOL, XRP)", "",
         f"all filled trades: {st(D)}  (n | total R | avg R | win%), costs included", "",
         "## By coin", "", "| coin | n | total R | avg R | win% |", "|---|---|---|---|---|"]
    for s, g in D.groupby("sym"):
        L.append(f"| {s} | {st(g)} |")
    L += ["", "## By period", "", "| period | n | total R | avg R | win% |", "|---|---|---|---|---|"]
    for s, g in D.groupby("period"):
        L.append(f"| {s} | {st(g)} |")
    for f in ["sma108_1h", "sma108_4h", "d_sma50", "d_sma50_slope", "struct_4h", "struct_1d"]:
        al = D[D[f] == D.dir]
        ag = D[D[f] == -D.dir]
        nu = D[D[f] == 0]
        L += ["", f"## Trend = {f}", "", "| group | n | total R | avg R | win% |", "|---|---|---|---|---|",
              f"| WITH trend | {st(al)} |", f"| AGAINST trend | {st(ag)} |"] + ([f"| no trend / range | {st(nu)} |"] if len(nu) else [])
        L += ["", "| with trend, by coin and period | n | total R | avg R | win% |", "|---|---|---|---|---|"]
        for (s, p), g in al.groupby(["sym", "period"]):
            L.append(f"| {s} {p} | {st(g)} |")
        L += ["", "| AGAINST trend, by period | n | total R | avg R | win% |", "|---|---|---|---|---|"]
        for p, g in ag.groupby("period"):
            L.append(f"| {p} | {st(g)} |")
    # ترکیب: هر دو (MA108 4h و ساختار 4h) هم‌جهت
    both = D[(D.sma108_4h == D.dir) & (D.struct_4h == D.dir)]
    L += ["", "## Combined: sma108_4h AND struct_4h with trend", "", f"| with both | {st(both)} |",
          f"| rest | {st(D.drop(both.index))} |"]
    md = "\n".join(L)
    (OUT / "bonode_trend.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
