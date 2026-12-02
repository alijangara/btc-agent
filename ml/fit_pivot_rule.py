"""یادگیری تعریف «اولین پیوت پولبک» از برچسب‌های کاربر (۲ دسامبر ۲۰۲۶، Selected_pivots.pdf).

برچسب = زمان تقریبی کندل پیوتی که کاربر برخورد اول می‌داند (۲۱ چارت).
قانون‌های نامزد: اولین پیوت بعد از بسته‌شدن کندل شکست، روی 1h با k کندل هر طرف، که عمق پولبک آن
(از بالاترین قیمت بعد از شکست تا کف پیوت، برای فروش برعکس) دست‌کم d باشد؛ d به سه شکل:
ATR(4h) لحظهٔ شکست، کسری از کل حرکت (شروع حرکت → اوج بعد از شکست)، درصد قیمت.
امتیاز = تعداد برچسب‌هایی که پیوت انتخابی ±TOL ساعت از برچسب است.
python -m ml.fit_pivot_rule
"""
import json
from datetime import timedelta

import numpy as np
import pandas as pd

from .breakout import atr
from .history import btc_hourly
from .zones_bo4h import OUT
from .zones_v6 import ohlc

TOL = pd.Timedelta(hours=12)
LABELS = {  # n: (کاربر, زمان پیوت UTC)
    1: ("blue", "2018-07-25 12:00"), 2: ("blue", "2018-07-25 12:00"), 5: ("blue", "2018-12-07 16:00"),
    10: ("blue", "2019-06-26 20:00"), 13: ("blue", "2019-08-06 20:00"), 22: ("blue", "2020-08-18 12:00"),
    31: ("blue", "2021-08-14 08:00"), 33: ("blue", "2021-10-21 00:00"), 36: ("blue", "2022-02-08 16:00"),
    39: ("blue", "2022-04-12 12:00"), 42: ("blue", "2022-10-28 12:00"),
    18: ("k3", "2020-04-30 10:00"), 21: ("k3", "2020-08-01 13:00"), 25: ("k3", "2021-01-02 21:00"),
    8: ("circle", "2019-05-14 18:00"), 12: ("circle", "2019-08-06 20:00"), 19: ("circle", "2020-05-09 06:00"),
    23: ("circle", "2020-11-19 12:00"), 24: ("circle", "2020-11-19 12:00"), 34: ("circle", "2021-11-11 00:00"),
    40: ("circle", "2022-06-16 00:00"),
}


def pivots(h, k, t_from, sign):
    i0 = h.index.searchsorted(t_from)
    x = h.low.values if sign == 1 else -h.high.values
    ext = h.high.values if sign == 1 else -h.low.values
    out, run_ext = [], -np.inf
    for j in range(i0, len(h) - k):
        run_ext = max(run_ext, ext[j])
        if j >= k and x[j] < x[j - k:j].min() and x[j] <= x[j + 1:j + k + 1].min():
            out.append((h.index[j], j, run_ext - (x[j] if sign == 1 else x[j])))  # depth in price
    return out


def main():
    K = {k["n"]: k for k in json.load(open(OUT / "bo4h_clean_key.json"))}
    T = pd.read_csv(OUT / "bo4h_sel_trades.csv", parse_dates=["breakout_time"])
    h1 = btc_hourly((T.breakout_time.min() - timedelta(days=8)).to_pydatetime(), "1h")
    h1 = h1[h1.index <= T.breakout_time.max() + pd.Timedelta(days=30)]
    h4 = ohlc(h1, "4h")
    a4 = atr(h4)
    cases = []
    for n, (who, ts) in LABELS.items():
        k, tr = K[n], T.iloc[n - 1]
        sign, bt = k["dir"], pd.Timestamp(k["breakout_time"])
        t_close = bt + pd.Timedelta("4h")
        A = a4.asof(bt - pd.Timedelta("4h"))
        cases.append({"n": n, "who": who, "label": pd.Timestamp(ts, tz="UTC"), "sign": sign, "t_close": t_close,
                      "A": A, "start": tr.start_px, "px": h1.close.asof(bt)})
    results = []
    for kk in (1, 2, 3, 5, 8):
        piv = {c["n"]: pivots(h1, kk, c["t_close"] - pd.Timedelta("4h"), c["sign"]) for c in cases}
        for unit in ("atr4h", "frac_move", "pct"):
            grid = {"atr4h": np.arange(0, 6.01, 0.25), "frac_move": np.arange(0, 0.81, 0.05),
                    "pct": np.arange(0, 12.01, 0.5)}[unit]
            for d in grid:
                hits, detail = 0, []
                for c in cases:
                    chosen = None
                    for t, j, dep in piv[c["n"]]:
                        sign = c["sign"]
                        if unit == "atr4h":
                            v = dep / c["A"]
                        elif unit == "pct":
                            v = dep / c["px"] * 100
                        else:   # عمق نسبت به کل حرکت (شروع حرکت تا اوج تا آن لحظه)
                            peak = (h1.high if sign == 1 else h1.low).loc[c["t_close"] - pd.Timedelta("4h"):t]
                            top = peak.max() if sign == 1 else peak.min()
                            v = dep / max(abs(top - c["start"]), 1e-9)
                        if v >= d:
                            chosen = t
                            break
                    ok = chosen is not None and abs(chosen - c["label"]) <= TOL
                    hits += ok
                    detail.append((c["n"], c["who"], str(chosen)[:13] if chosen is not None else None, ok))
                results.append({"k": kk, "unit": unit, "d": round(float(d), 2), "hits": hits, "detail": detail})
    R = sorted(results, key=lambda r: -r["hits"])
    L = [f"# Fit of 'first pullback pivot' to user labels ({len(cases)} charts, tolerance ±{TOL})", "",
         "| k (1h) | depth unit | min depth | matches | blue | k3 | circle |", "|---|---|---|---|---|---|---|"]
    for r in R[:25]:
        by = {w: sum(ok for _, ww, _, ok in r["detail"] if ww == w) for w in ("blue", "k3", "circle")}
        L.append(f"| {r['k']} | {r['unit']} | {r['d']} | {r['hits']}/{len(cases)} | {by['blue']}/11 | {by['k3']}/3 | {by['circle']}/7 |")
    best = R[0]
    L += ["", f"## Best rule detail: k={best['k']}, {best['unit']} >= {best['d']}", "",
          "| chart | your label | rule's pivot | match |", "|---|---|---|---|"]
    lab = {c["n"]: c["label"] for c in cases}
    for n, who, ch, ok in best["detail"]:
        L.append(f"| {n} | {who} {lab[n]:%m-%d %H:%M} | {ch} | {'yes' if ok else 'NO'} |")
    md = "\n".join(L)
    (OUT / "pivot_fit.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
