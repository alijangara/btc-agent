"""معامله روی خطوط ۱۵ دقیقه (کاربر ۲۰۲۶-۱۲-۱۳): سبز روزانه → قرمز ۱ ساعته (مثل v2) → نارنجی ۱۵ دقیقه.
خطوط نارنجی: قله/درهٔ ۲۴ کندل ۱۵ دقیقه، تلرانس ۰٫۲۵٪، فاصله ۱٫۲۵٪، حداقل ۳ برخورد، داخل منطقهٔ سبز؛
خطی که کمتر از ۱٫۲۵٪ با خط قرمز یا سبز فاصله دارد حذف می‌شود (همان خط بالاتر است). معامله فقط روی خطوط نارنجی.
مرز: band=m15 → ± ۲ ATR پانزده‌دقیقه (میانگین ۲۴ ساعت) | band=h1 → ± ۸ ATR پنج‌دقیقه (≈ ۲ ATR یک‌ساعته، مثل v2).
شکست: بسته‌شدن ۱۵ دقیقه بیرون مرز + ۱ ATR پانزده‌دقیقه دور شدن؛ ورود اولین برگشت؛ استاپ مرز دور؛
هدف: لبهٔ نزدیک نزدیک‌ترین خط جلوتر (نارنجی/قرمز/سبز)، حداقل ۱٫۵R؛ مدیریت v2؛ بدون ورود شنبه/یکشنبه.
روند هر دو ثبت می‌شود: t15 (خط ۱۰۸ کندل ۱۵ دقیقه، شیب ۹۶ کندل) و t1h (همان v2).
python -m ml.bt_m15 K N  → data/ml/bt_m15_<K>.csv   (ارزهای قدیمی: فهرست ok و شروع ≤ ۲۰۲۰)
"""
import sys
import time
import traceback
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from .bt_strategy import load, simulate
from .daily_nodes import OUT, atr
from .history import btc_hourly
from .swing_levels import levels, pivots

START, MT, NB = "2023-10-01", 3, 24
MIN_ROOM, CONF_ATR = 1.5, 1.0
AGG = {"open": "first", "high": "max", "low": "min", "close": "last"}


def lines_in(piv, off, lo, hi, tol, gap):
    pz = [x for x in piv if lo <= x[1] <= hi]
    out = []
    for p, c, _ in levels(pz, tol, gap, MT):
        if lo < p < hi:
            idx = sorted(i for i, q, _ in pz if abs(q / p - 1) <= tol)
            out.append((p, off + idx[min(MT, len(idx)) - 1] + NB))
    return out


def trend_arr(df, lb):
    M = (df.high.rolling(108).max() + df.low.rolling(108).min()) / 2
    return np.where((df.close > M) & (M >= M.shift(lb)), 1, np.where((df.close < M) & (M <= M.shift(lb)), -1, 0))


def run_coin(sym, bks=None, tmodes=("all",)):
    h, d = load(sym)
    m5 = pd.read_csv(OUT / "coin" / f"{sym}_5m.csv.gz", index_col=0, parse_dates=True)
    h = h[: m5.index[-1]]
    i0d = d.index.searchsorted(pd.Timestamp(START, tz="UTC"))
    green = sorted(p for p, _, _ in levels(pivots(d.iloc[i0d:], 10), 0.015, 0.15, 2))
    wh = h[START:]
    offh = h.index.get_loc(wh.index[0])
    pivh = pivots(wh, NB)
    m15 = m5.resample("15min").agg(AGG).dropna()
    w15 = m15[START:]
    off15 = m15.index.get_loc(w15.index[0])
    piv15 = pivots(w15, NB)
    red, orange = [], []
    for lo, hi in zip(green[:-1], green[1:]):
        red += [(p, h.index[min(k, len(h) - 1)]) for p, k in lines_in(pivh, offh, lo, hi, 0.005, 0.025)]
        orange += [(p, k, lo, hi) for p, k in lines_in(piv15, off15, lo, hi, 0.0025, 0.0125)]
    higher = [p for p, _ in red] + green
    orange = [o for o in orange if min(abs(o[0] / q - 1) for q in higher) >= 0.0125]
    a15 = atr(m15)
    a15s = a15.rolling(96, min_periods=1).mean()
    bands = {"m15": 2 * a15s,
             "h1": (8 * atr(m5).resample("1h").mean().rolling(24, min_periods=1).mean())
             .reindex(m15.index, method="ffill")}
    if bks:
        bands = {f"k{kk:g}": kk * a15s for kk in bks}
    t15 = trend_arr(m15, 96)
    t1h = pd.Series(trend_arr(h, 24), h.index)
    C, H, L = m15.close.values, m15.high.values, m15.low.values
    end = len(m15) - 1
    rows = []
    for bm, band, tm in [(a, b_, t_) for a, b_ in bands.items() for t_ in tmodes]:
        bv = band.values
        for p, known, lo, hi in orange:
            last_out, k = 0, known
            while k <= end:
                b = bv[k]
                s = 1 if C[k] > p + b else -1 if C[k] < p - b else 0
                if s == 0 or s == last_out or last_out == 0:
                    last_out = s or last_out
                    k += 1
                    continue
                last_out = s
                edge = p + s * b
                conf = None
                for j in range(k + 1, end + 1):
                    if (L[j] <= edge) if s == 1 else (H[j] >= edge):
                        break
                    if s * ((H[j] if s == 1 else L[j]) - edge) >= CONF_ATR * a15.iat[k]:
                        conf = j
                        break
                if conf is None:
                    k += 1
                    continue
                E, S_ = edge, p - s * b
                seg = m5[m15.index[conf] + pd.Timedelta("15min"):]
                hit = seg.index[(seg.low <= E) if s == 1 else (seg.high >= E)]
                if not len(hit):
                    break
                ft = hit[0]
                fi = m5.index.get_loc(ft)
                fk = m15.index.searchsorted(ft.floor("15min"))
                hk = h.index.searchsorted(ft.floor("h"))
                R_ = abs(E - S_)
                cand = [(q, q - s * b) for q, kk, _, _ in orange if kk <= fk and q != p and tm == "all"] + \
                       [(q, q - s * b) for q, t in red if t <= ft] + [(q, q - s * b) for q in green]
                ahead = [(q, t) for q, t in cand if s * (q - E) > 0]
                T = (min(ahead) if s == 1 else max(ahead))[1] if ahead else None
                rec = {"sym": sym, "band": bm, "tmode": tm, "line": p, "dir": s, "break_t": m15.index[k], "fill_t": ft, "E": E,
                       "S": S_, "T": T, "R_pct": R_ / E * 100, "wait_bars": fk - k,
                       "tr15": int(t15[fk - 1]), "tr1h": int(t1h.iat[hk - 1]),
                       "room_R": None if T is None else s * (T - E) / R_}
                if ft.dayofweek >= 5:
                    rec["status"] = "weekend"
                elif T is not None and s * (T - E) < MIN_ROOM * R_:
                    rec["status"] = "no room"
                else:
                    r, st, ie, _ = simulate(m5, fi, s, E, S_, T, {}, set())
                    rec.update(r=r, status=st, exit_t=m5.index[ie])
                rows.append(rec)
                k, last_out = fk + 1, 0
    return pd.DataFrame(rows), len(red), len(orange)


def main():
    k, n = int(sys.argv[1]), int(sys.argv[2])
    u = pd.read_csv(OUT / "bt_univ_list.csv")
    syms = u[u.ok & (pd.to_datetime(u.listed).dt.year <= 2020)].sym.tolist()[k::n]
    d = OUT / "coin"
    out, t0 = [], time.time()
    for sym in syms:
        got = []
        try:
            if not (d / f"{sym}_5m.csv.gz").exists():
                h1 = btc_hourly(datetime(2023, 6, 1, tzinfo=timezone.utc), "1h", sym)
                h1[["open", "high", "low", "close", "volume"]].to_csv(d / f"{sym}_1h.csv.gz", compression="gzip")
                m5 = btc_hourly(datetime(2023, 9, 20, tzinfo=timezone.utc), "5m", sym)
                m5[["open", "high", "low", "close"]].round(8).to_csv(d / f"{sym}_5m.csv.gz", compression="gzip")
                got = [d / f"{sym}_1h.csv.gz", d / f"{sym}_5m.csv.gz"]
            df, nr, no = run_coin(sym)
            out.append(df)
            x = df[df.r.notna()] if "r" in df else df.iloc[0:0]
            print(sym, "red", nr, "orange", no, "trades", len(x), f"{time.time() - t0:.0f}s", flush=True)
        except Exception:
            print(sym, "ERROR", traceback.format_exc().splitlines()[-1], flush=True)
        finally:
            for f in got:
                f.unlink(missing_ok=True)
        if out:
            pd.concat(out).to_csv(OUT / f"bt_m15_{k}.csv", index=False)


if __name__ == "__main__":
    main()
