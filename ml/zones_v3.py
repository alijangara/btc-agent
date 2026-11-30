"""نسخهٔ ۳ گره‌ها: حد ضرر دورتر + مدیریت خروج (بستن ۵۰٪ در 1R و انتقال حد ضرر به نقطهٔ ورود).

همان تعریف گره (≥۴ کندل ۱ ساعته با بدنهٔ هم‌پوشان، خروج ظرف ۳ کندل)، همان ورود (limit روی لبهٔ نزدیک
در اولین برگشت). متغیرها:
  - لبه: wick / body       - خروج: ≥۱ یا ≥۲ برابر ارتفاع گره
  - حد ضرر: لبهٔ دور + ۰٫۱ / ۰٫۵ / ۱٫۰ ATR
  - مدیریت خروج:
      plain_2R      تارگت ثابت 2R
      half1R_be_2R  ۵۰٪ در 1R بسته می‌شود، حد ضرر به ورود، بقیه تا 2R
      half1R_be_3R  همان، بقیه تا 3R
      half1R_be_ext همان، بقیه تا سقف/کف حرکت خروج (اگر دورتر از 1R باشد؛ وگرنه 2R)
  - فیلتر روند: همه / فقط هم‌جهت با EMA ۵۰ روزه
شبیه‌سازی روی کندل ۱۵ دقیقه‌ای. محافظه‌کارانه: در کندل ورود اول حد ضرر بررسی می‌شود؛ بعد از رسیدن به 1R،
حد ضرر سربه‌سر از کندل بعد فعال می‌شود. کارمزد: ورود و تارگت‌ها maker ۰٫۰۲٪، حد ضرر/سربه‌سر/بستن
اجباری taker ۰٫۰۵٪ + ۰٫۰۲٪ لغزش.

python -m ml.zones_v3 [--cache | --synthetic]
"""
import argparse
import json
import logging
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from btc_agent.config import DATA_DIR

from .zones import (DEP_CANDLES, EXPIRY_H, MAKER, SELECTION_END, SLIP, TAKER, TIME_STOP_H, atr_1h, departure,
                    find_bases, stats)

log = logging.getLogger("ml")
OUT = DATA_DIR / "ml"
BUFFERS = [0.1, 0.5, 1.0]
MGMT = ["plain_2R", "half1R_be_2R", "half1R_be_3R", "half1R_be_ext"]
EDGES = ["wick", "body"]
MULTS = [1, 2]


def simulate(hi, lo, cl, f, end, sign, fill, stop, ext, mgmt):
    """یک معامله از کندل f تا end. خروجی: (R خالص، آیا به 1R رسید، نتیجه)."""
    risk = (fill - stop) * sign
    c = lambda pct: pct * fill / risk           # noqa: E731  کارمزد به واحد R
    if mgmt == "plain_2R":
        tg, t1, got1 = fill + sign * 2 * risk, fill + sign * risk, False
        for j in range(f, end):
            if (lo[j] <= stop) if sign == 1 else (hi[j] >= stop):
                return -1 - c(MAKER + TAKER + SLIP), got1, "stop"
            if j > f and ((hi[j] >= t1) if sign == 1 else (lo[j] <= t1)):
                got1 = True
            if j > f and ((hi[j] >= tg) if sign == 1 else (lo[j] <= tg)):
                return 2 - c(2 * MAKER), True, "target"
        r = (cl[end - 1] - fill) * sign / risk
        return r - c(MAKER + TAKER + SLIP), got1, "time"
    t1 = fill + sign * risk
    mult = {"half1R_be_2R": 2, "half1R_be_3R": 3}.get(mgmt)
    if mgmt == "half1R_be_ext":
        mult = (ext - fill) * sign / risk if (ext - fill) * sign > 1.05 * risk else 2
    t2 = fill + sign * mult * risk
    half_done, j1 = False, None
    for j in range(f, end):
        if not half_done:
            if (lo[j] <= stop) if sign == 1 else (hi[j] >= stop):
                return -1 - c(MAKER + TAKER + SLIP), False, "stop"
            if j > f and ((hi[j] >= t1) if sign == 1 else (lo[j] <= t1)):
                half_done, j1 = True, j
                if (hi[j] >= t2) if sign == 1 else (lo[j] <= t2):          # هر دو تارگت در همان کندل
                    return 0.5 + 0.5 * mult - c(2 * MAKER), True, "target2"
            continue
        if (lo[j] <= fill) if sign == 1 else (hi[j] >= fill):              # سربه‌سر
            return 0.5 - c(MAKER + 0.5 * MAKER + 0.5 * (TAKER + SLIP)), True, "half_then_be"
        if (hi[j] >= t2) if sign == 1 else (lo[j] <= t2):
            return 0.5 + 0.5 * mult - c(2 * MAKER), True, "target2"
    last = (cl[end - 1] - fill) * sign / risk
    if half_done:
        return 0.5 + 0.5 * last - c(MAKER + 0.5 * MAKER + 0.5 * (TAKER + SLIP)), True, "half_then_time"
    return last - c(MAKER + TAKER + SLIP), False, "time"


def build(h, m15):
    hh, hl, hc = h.high.values, h.low.values, h.close.values
    o = h.open.values
    atr = atr_1h(h)
    ema1200 = h.close.ewm(span=1200, adjust=False).mean().values
    mi = m15.index
    mh, ml, mo, mc = (m15[k].values for k in ("high", "low", "open", "close"))
    rows = []
    for s, e in find_bases(h):
        if e < 1300 or e + DEP_CANDLES + 1 >= len(h):
            continue
        for edge in EDGES:
            if edge == "wick":
                zh, zl = hh[s:e + 1].max(), hl[s:e + 1].min()
            else:
                zh, zl = np.maximum(o[s:e + 1], hc[s:e + 1]).max(), np.minimum(o[s:e + 1], hc[s:e + 1]).min()
            if zh <= zl:
                continue
            for m in MULTS:
                dep = departure(hh, hl, hc, e, zh, zl, m)
                if dep is None:
                    continue
                sign, k = dep
                t0 = h.index[k] + pd.Timedelta(hours=1)
                i0, i1 = mi.searchsorted(t0), mi.searchsorted(t0 + pd.Timedelta(hours=EXPIRY_H))
                near = zh if sign == 1 else zl
                touch = ml[i0:i1] <= near if sign == 1 else mh[i0:i1] >= near
                if not touch.any():
                    continue
                f = i0 + int(np.argmax(touch))
                ext = (mh[i0:f].max() if sign == 1 else ml[i0:f].min()) if f > i0 else near
                fill = min(near, mo[f]) if sign == 1 else max(near, mo[f])
                end = min(mi.searchsorted(mi[f] + pd.Timedelta(hours=TIME_STOP_H)), len(mi))
                fi = max(h.index.searchsorted(mi[f]) - 1, 0)
                trend_ok = sign * (hc[fi] - ema1200[fi]) > 0
                for b in BUFFERS:
                    stop = (zl - b * atr[e]) if sign == 1 else (zh + b * atr[e])
                    risk = (fill - stop) * sign
                    if risk <= 0:
                        continue
                    for mg in MGMT:
                        r, hit1, how = simulate(mh, ml, mc, f, end, sign, fill, stop, ext, mg)
                        rows.append({"fill_time": mi[f], "edge": edge, "m": m, "buffer": b, "mgmt": mg,
                                     "dir": sign, "trend_ok": trend_ok, "risk_pct": risk / fill * 100,
                                     "r": r, "reached_1R": hit1, "exit": how})
    return pd.DataFrame(rows)


def report(t):
    sel_end = SELECTION_END
    L = [f"# Zones v3 — wider stops and exit management ({datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC})", "",
         "Same zones and entries as before (≥4 1h candles with overlapping bodies; first retest; limit at near edge). "
         "Simulated on 15m. Realistic costs. Selection = up to 2022, confirmation = 2023+.",
         "'profit%' = share of trades closed with net profit > 0 (for half-at-1R, includes +0.5R break-even exits). "
         "'1R%' = share that reached 1R before the stop.", "",
         "⭐ = positive in both periods with t ≥ 1 (selection) and t ≥ 2 (confirmation). ✅ = positive in both periods.", "",
         "| edge | m | stop buf (ATR) | exit | trend filter | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% | median risk | |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    rows = []
    for (edge, m, b, mg), g in t.groupby(["edge", "m", "buffer", "mgmt"]):
        for tf, gg in (("all", g), ("trend", g[g.trend_ok])):
            se, co = gg[gg.fill_time <= sel_end], gg[gg.fill_time > sel_end]
            ss, cs = stats(se.r), stats(co.r)
            if cs.get("n", 0) < 30 or ss.get("n", 0) < 30:
                continue
            flag = "⭐" if ss["avg_r"] > 0 and ss["t_stat"] >= 1 and cs["t_stat"] >= 2 else \
                "✅" if ss["avg_r"] > 0 and cs["avg_r"] > 0 else ""
            rows.append((cs["avg_r"], f"| {edge} | {m} | {b} | {mg} | {tf} | {ss['n']} | {ss['avg_r']:+.3f} ({ss['t_stat']}) | "
                         f"{cs['n']} | {cs['avg_r']:+.3f} ({cs['t_stat']}) | {np.mean(co.r > 0) * 100:.0f}% | "
                         f"{co.reached_1R.mean() * 100:.0f}% | {gg.risk_pct.median():.2f}% | {flag} |"))
    L += [r for _, r in sorted(rows, key=lambda x: -x[0])]
    # مقایسهٔ مستقیم مدیریت خروج روی همهٔ معاملات (برای جواب دادن به سؤال «کدام بهتر است»)
    L += ["", "## Exit management head-to-head (all zones, both periods, buffer 0.5 ATR)", "",
          "| exit | n | avg R | profit% | win/loss mix |", "|---|---|---|---|---|"]
    g = t[t.buffer == 0.5]
    for mg, gg in g.groupby("mgmt"):
        mix = ", ".join(f"{k} {v:.0%}" for k, v in gg.exit.value_counts(normalize=True).items())
        L.append(f"| {mg} | {len(gg)} | {gg.r.mean():+.3f} | {np.mean(gg.r > 0) * 100:.0f}% | {mix} |")
    hit = t[(t.buffer == 0.5) & (t.mgmt == "half1R_be_2R")]
    L += ["", f"Of trades that reached 1R, share that then also reached 2R (vs. falling back to entry): "
          f"{(hit[hit.reached_1R].exit == 'target2').mean() * 100:.0f}%"]
    return "\n".join(L)


def main(use_cache=False, synthetic=False):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if synthetic:
        from .synthetic import hourly_from_15m, make_15m
        m15 = make_15m()
        h = hourly_from_15m(m15)
    else:
        from .history import load_all
        d = load_all(use_cache)
        h, m15 = d["btc_1h"], d["btc_15m"]
    t = build(h, m15)
    log.info("v3 simulated rows: %d", len(t))
    OUT.mkdir(parents=True, exist_ok=True)
    t.to_csv(OUT / "zones_v3_trades.csv.gz", compression="gzip", index=False)
    md = report(t)
    (OUT / "zones_v3.md").write_text(md)
    print(md)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", action="store_true")
    ap.add_argument("--synthetic", action="store_true")
    a = ap.parse_args()
    main(a.cache, a.synthetic)
