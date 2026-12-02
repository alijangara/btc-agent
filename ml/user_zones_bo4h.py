"""ناحیه‌هایی که کاربر روی ۴۲ چارت خام (کندل شکست ۴ ساعته) کشید: توصیف و شبیه‌سازی.

ورودی: data/ml/bo4h_user_zones.json (از PDF علامت‌خورده خوانده شده) و bo4h_clean_key.json.
برای هر ناحیه:
  - توصیف: پهنا (٪ و ATR ساعتی)، جای وسط ناحیه در حرکت (۰ = شروع حرکت، ۱ = بسته‌شدن کندل شکست)،
    فاصله از بسته‌شدن کندل شکست، هم‌پوشانی با کندل شکست، مقایسه با گرهٔ کد.
  - معامله: limit روی لبهٔ نزدیک، حد ضرر لبهٔ دور − ۰٫۱ ATR(1h)، خروج کاربر (۵۰٪ در 1R، BE، بقیه 2R)،
    از پایان چارت (۴ ساعت بعد از کندل شکست) تا ۱۴ روز انتظار، ۷ روز نگه‌داری.
    قانون برخورد: (الف) اولین لمس؛ (ب) پیوت پولبک: معتبر فقط اگر لمس قبل از تأیید اولین پیوت پولبک بعد از شکست.
    اگر قیمت در لحظهٔ پایان چارت داخل/آن‌طرف ناحیه است → ورود در قیمت بازار.
python -m ml.user_zones_bo4h
"""
import json
from datetime import timedelta

import numpy as np
import pandas as pd

from .breakout import atr
from .history import btc_hourly
from .zones import MAKER, TAKER, SLIP
from .zones_bo4h import OUT, PIVOTS, first_pullback_pivot
from .zones_v5 import simulate
from .zones_v6 import ohlc

WAIT, HOLD = pd.Timedelta(days=14), pd.Timedelta(days=7)


def main():
    Z = json.load(open(OUT / "bo4h_user_zones.json"))
    K = {k["n"]: k for k in json.load(open(OUT / "bo4h_clean_key.json"))}
    T = pd.read_csv(OUT / "bo4h_sel_trades.csv", parse_dates=["t_start", "breakout_time"])
    t0 = T.t_start.min() - timedelta(days=6)
    m1 = btc_hourly(t0.to_pydatetime(), "1m")
    m1 = m1[m1.index <= T.breakout_time.max() + WAIT + HOLD + pd.Timedelta(days=2)]
    h1, h4 = ohlc(m1, "1h"), ohlc(m1, "4h")
    a1, a4 = atr(h1), atr(h4)
    mi = m1.index
    mh, ml, mo, mc = (m1[k].values for k in ("high", "low", "open", "close"))
    rows = []
    for z in Z:
        n, k, tr = z["n"], K[z["n"]], T.iloc[z["n"] - 1]
        sign = k["dir"]
        bt = pd.Timestamp(k["breakout_time"])
        bc = h4.loc[bt]
        end_px, start_px = bc.close, tr.start_px
        move = end_px - start_px
        A1 = a1.asof(bt)
        A4 = a4.asof(bt - pd.Timedelta("4h"))
        t_chart_end = pd.Timestamp(k["chart_to"])
        boxes = z["boxes"] or [None]
        for bi, b in enumerate(boxes):
            row = {"n": n, "dir": sign, "breakout_time": bt, "code_lo": k["code_zone"][0], "code_hi": k["code_zone"][1],
                   "code_r": tr.r, "marked": b is not None}
            if b is None:
                rows.append(row)
                continue
            lo, hi = b["lo"], b["hi"]
            mid = (lo + hi) / 2
            ov = max(0, min(hi, k["code_zone"][1]) - max(lo, k["code_zone"][0]))
            row.update({"box": bi + 1, "lo": lo, "hi": hi, "t_from": b["t_from"],
                        "width_pct": (hi - lo) / mid * 100, "width_atr1h": (hi - lo) / A1,
                        "frac_in_move": (mid - start_px) / move,
                        "near_edge_from_close_atr4h": ((end_px - (hi if sign == 1 else lo)) * sign) / A4,
                        "overlaps_breakout_candle": bool(lo <= bc.high and hi >= bc.low),
                        "hours_before_breakout": (bt - pd.Timestamp(b["t_from"], tz="UTC")).total_seconds() / 3600,
                        "overlap_with_code_pct": ov / (hi - lo) * 100})
            near, far = (hi, lo) if sign == 1 else (lo, hi)
            stop = far - sign * 0.1 * A1
            q = mi.searchsorted(t_chart_end)
            already = (mc[q - 1] - near) * sign <= 0          # قیمت همین حالا داخل/آن‌طرف ناحیه
            if already:
                f, fill, cost = q, mo[q], TAKER + SLIP
            else:
                qe = mi.searchsorted(t_chart_end + WAIT)
                touch = (ml[q:qe] <= near) if sign == 1 else (mh[q:qe] >= near)
                if not touch.any():
                    row.update({"result": "not filled", "r": 0.0})
                    rows.append(row)
                    continue
                f = q + int(np.argmax(touch))
                fill, cost = (min(near, mo[f]) if sign == 1 else max(near, mo[f])), MAKER
            if (fill - stop) * sign <= 0:
                row.update({"result": "price beyond stop at chart end", "r": 0.0})
                rows.append(row)
                continue
            end = min(mi.searchsorted(mi[f] + HOLD), len(mi))
            r, g1, how, xi = simulate(mh, ml, mc, f, end, sign, fill, stop, "half1R_be_2R", cost)
            row.update({"result": how, "r": r, "fill_time": mi[f], "exit_time": mi[xi], "fill": fill, "stop": stop,
                        "risk_pct": (fill - stop) * sign / fill * 100, "entered_at_market": already})
            for name, (ptf, kk) in PIVOTS.items():
                ct = first_pullback_pivot(h4 if ptf == "4h" else h1, kk, pd.Timedelta(ptf), bt + pd.Timedelta("4h"), sign)
                row[name] = bool(mi[f] < ct)
            rows.append(row)
    d = pd.DataFrame(rows)
    d.to_csv(OUT / "bo4h_user_zones_sim.csv", index=False)
    u = d[d.marked]
    tr_ = u[u.r.notna() & ~u.result.isin(["not filled", "price beyond stop at chart end"])]
    L = ["# User zones on the 42 4h-breakout charts (2017-2022)", "",
         f"charts marked: {d[d.marked].n.nunique()} of 42; zones: {len(u)}; trades filled: {len(tr_)}", "",
         "## Shape of user zones vs code nodes (median)", "",
         f"- width: {u.width_pct.median():.2f}% = {u.width_atr1h.median():.1f} ATR(1h)  (code: "
         f"{((d.code_hi - d.code_lo) / d.code_lo * 100).median():.2f}%)",
         f"- position of zone middle in the move (0 = move start, 1 = breakout close): {u.frac_in_move.median():.2f} "
         f"(code: 0.25-0.75 by rule)",
         f"- near edge distance from breakout close: {u.near_edge_from_close_atr4h.median():.2f} ATR(4h)",
         f"- overlaps the breakout candle: {u.overlaps_breakout_candle.mean() * 100:.0f}%",
         f"- zone starts {u.hours_before_breakout.median():.0f} h before the breakout",
         f"- overlap with code node: {u.overlap_with_code_pct.median():.0f}% (0 = completely different place)", "",
         "## Trades on user zones (user exit, first touch after chart end)", ""]
    def s(g, lab):
        g = g[g.r.notna()]
        return (f"- {lab}: n={len(g)}, total {g.r.sum():+.2f}R, avg {g.r.mean():+.2f}R, "
                f"wins {np.mean(g.r > 0) * 100:.0f}%") if len(g) else f"- {lab}: n=0"
    L.append(s(tr_, "all filled"))
    for name in PIVOTS:
        L.append(s(tr_[tr_[name] == True], f"first pullback only ({name})"))  # noqa: E712
    L.append(s(d[~d.marked].assign(r=d.code_r), "code trades on charts you skipped"))
    L.append(s(d[d.marked].drop_duplicates("n").assign(r=lambda x: x.code_r), "code trades on charts you marked"))
    L += ["", "## Per zone", "",
          "| # | dir | zone | code node | frac | width ATR1h | result | R | 1st pullback (1h k3) |", "|---|---|---|---|---|---|---|---|---|"]
    for _, r in u.iterrows():
        L.append(f"| {r.n}.{int(r.box)} | {'L' if r.dir == 1 else 'S'} | {r.lo:.0f}-{r.hi:.0f} | {r.code_lo:.0f}-{r.code_hi:.0f} | "
                 f"{r.frac_in_move:.2f} | {r.width_atr1h:.1f} | {r.get('result')} | {r.r:+.2f} | {r.get('piv_1h_k3')} |")
    md = "\n".join(L)
    (OUT / "bo4h_user_zones.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
