"""ایدهٔ کاربر: هر چه فاصلهٔ قیمت از میانگین ۱۰۸ کندل بیشتر باشد، حرکت بعدی برعکس آن است (بازگشت به میانگین).

دو نوع «میانگین ۱۰۸»:  SMA108 (میانگین بسته‌شدن) و MID108 (میانهٔ ایچیموکو: (بالاترین+پایین‌ترین ۱۰۸ کندل)/۲).
سه تایم‌فریم: 1h، 4h، 1d (از ۲۰۱۷-۰۸). انحراف = log(قیمت / میانگین).
برای هر افق آینده:
  - همبستگی رتبه‌ای انحراف با بازده آینده (منفی = بازگشت به میانگین، همان ایدهٔ کاربر).
  - بازده آینده در دهک‌های انحراف (آستانه‌ها فقط از دورهٔ انتخاب ≤ ۲۰۲۲).
  - استراتژی: ۱۰٪ پایینی انحراف → خرید، ۱۰٪ بالایی → فروش؛ نمونه‌برداری بدون هم‌پوشانی (هر H کندل یک نمونه).
همه در مقایسه با بازده معمولی (بیت‌کوین در کل صعودی بوده).
python -m ml.ma_deviation
"""
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from btc_agent.config import DATA_DIR

OUT = DATA_DIR / "ml"
SPLIT = pd.Timestamp("2023-01-01", tz="UTC")
HORIZONS = {"1h": [24, 72, 168], "4h": [6, 18, 42], "1d": [7, 30, 90]}
LABEL = {"1h": "h", "4h": "×4h", "1d": "d"}


def load():
    from datetime import datetime as dt
    from .history import btc_hourly
    h = btc_hourly(dt(2017, 8, 17, tzinfo=timezone.utc), "1h")
    agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
    return {"1h": h, "4h": h.resample("4h").agg(agg).dropna(), "1d": h.resample("1D").agg(agg).dropna()}


def tstat(x):
    x = np.asarray(x, float)
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))) if len(x) > 2 else np.nan


def analyse(df, tf):
    out = []
    sma = df.close.rolling(108).mean()
    mid = (df.high.rolling(108).max() + df.low.rolling(108).min()) / 2
    for kind, base in (("SMA108", sma), ("MID108", mid)):
        dev = np.log(df.close / base)
        for H in HORIZONS[tf]:
            fwd = np.log(df.close.shift(-H) / df.close)
            d = pd.DataFrame({"dev": dev, "fwd": fwd}).dropna()
            sel, conf = d[d.index < SPLIT], d[d.index >= SPLIT]
            lo_t, hi_t = sel.dev.quantile(0.1), sel.dev.quantile(0.9)
            row = {"tf": tf, "kind": kind, "H": H, "lo_thr_pct": round((np.exp(lo_t) - 1) * 100, 1),
                   "hi_thr_pct": round((np.exp(hi_t) - 1) * 100, 1)}
            for tag, part in (("sel", sel), ("conf", conf)):
                ns = part.iloc[::H]                     # بدون هم‌پوشانی
                row[f"{tag}_spearman"] = round(float(ns.dev.corr(ns.fwd, method="spearman")), 3)
                base_ret = ns.fwd.mean()
                low, high = ns[ns.dev <= lo_t], ns[ns.dev >= hi_t]
                row[f"{tag}_base_ret_pct"] = round(base_ret * 100, 2)
                row[f"{tag}_n_low"] = int(len(low))
                row[f"{tag}_low_ret_pct"] = round(low.fwd.mean() * 100, 2) if len(low) else None
                row[f"{tag}_low_up_pct"] = round((low.fwd > 0).mean() * 100) if len(low) else None
                row[f"{tag}_n_high"] = int(len(high))
                row[f"{tag}_high_ret_pct"] = round(high.fwd.mean() * 100, 2) if len(high) else None
                row[f"{tag}_high_down_pct"] = round((high.fwd < 0).mean() * 100) if len(high) else None
                strat = pd.concat([low.fwd, -high.fwd])
                row[f"{tag}_contrarian_ret_pct"] = round(strat.mean() * 100, 2) if len(strat) else None
                row[f"{tag}_contrarian_t"] = round(tstat(strat), 2) if len(strat) > 2 else None
                # نسبت به بازده معمولی: خرید پایین منهای میانگین، فروش بالا به اضافهٔ میانگین
                row[f"{tag}_contrarian_excess_pct"] = round(
                    (pd.concat([low.fwd - base_ret, -(high.fwd - base_ret)]).mean()) * 100, 2) if len(strat) else None
            # دهک‌ها روی کل داده (برای دیدن شکل رابطه)
            q = pd.qcut(d.iloc[::H].dev, 10, labels=False, duplicates="drop")
            row["deciles_fwd_pct"] = [round(v * 100, 2) for v in d.iloc[::H].groupby(q).fwd.mean().values]
            out.append(row)
    return out


def main():
    data = load()
    rows = []
    for tf, df in data.items():
        rows += analyse(df, tf)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "ma_deviation.json").write_text(json.dumps(rows, indent=1))
    L = [f"# Distance from the 108-period average → reversal? ({datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC})", "",
         "Spearman < 0 means: the further price is above the average, the lower the next return (the user's idea). "
         "Extremes = bottom/top 10% of deviation, thresholds fixed on ≤2022 data. Contrarian = long the bottom 10%, short the "
         "top 10%. 'excess' = vs the normal return in that period (BTC drifted up). Non-overlapping samples. "
         "Selection ≤ 2022, confirmation 2023+.", "",
         "| tf | avg | horizon | thresholds (below / above avg) | sel. spearman | conf. spearman | sel. contrarian (excess) t | conf. contrarian (excess) t | conf. after far-below: up% | conf. after far-above: down% |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['tf']} | {r['kind']} | {r['H']}{LABEL[r['tf']]} | {r['lo_thr_pct']}% / +{r['hi_thr_pct']}% | "
                 f"{r['sel_spearman']} | {r['conf_spearman']} | {r['sel_contrarian_ret_pct']}% ({r['sel_contrarian_excess_pct']}%) t={r['sel_contrarian_t']} | "
                 f"{r['conf_contrarian_ret_pct']}% ({r['conf_contrarian_excess_pct']}%) t={r['conf_contrarian_t']} | "
                 f"{r['conf_low_up_pct']}% (n={r['conf_n_low']}) | {r['conf_high_down_pct']}% (n={r['conf_n_high']}) |")
    L += ["", "## Average next return by deviation decile (all years; decile 1 = furthest below the average)", "",
          "| tf | avg | horizon | d1 | d2 | d3 | d4 | d5 | d6 | d7 | d8 | d9 | d10 |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['tf']} | {r['kind']} | {r['H']}{LABEL[r['tf']]} | " + " | ".join(f"{v:+.2f}%" for v in r["deciles_fwd_pct"]) + " |")
    L += ["", "If the idea holds: decile 1 (far below) should have clearly higher next returns than decile 10 (far above), "
          "Spearman negative in BOTH periods, contrarian excess positive with t ≥ 2."]
    md = "\n".join(L)
    (OUT / "ma_deviation.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
