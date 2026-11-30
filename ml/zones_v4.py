"""نسخهٔ ۴ گره‌ها — بر اساس نمونه‌های چارت کاربر.

تعریف (قبل از دیدن نتایج ثابت شده):
  - رنج = جعبه‌ای که قیمت دست‌کم ۴ کندل ۱ ساعته داخلش مانده؛ ارتفاع جعبه (سقف تا کف با سایه‌ها)
    ≤ k × ATR(14) ساعتی. k = 2 یا 3. جعبه تا جایی که شرط برقرار است بزرگ می‌شود (حداکثر ۷۲ کندل).
  - خروج = اولین کندلی که بیرون جعبه بسته شود (حداکثر ۳ کندل بعد از پایان جعبه).
    بالا → تقاضا (خرید)، پایین → عرضه (فروش).
  - قیمت باید قبل از برگشت دست‌کم ۱ ATR از لبهٔ جعبه دور شود؛ اگر قبلش برگشت، گره دور ریخته می‌شود.
  - اعتبار: تا اولین برخورد، بدون محدودیت زمانی.
  - سابقهٔ سطح = تعداد سقف/کف‌های مهم ساعتی (۲۴ کندل هر طرف) در ۶۰ روز قبل از تشکیل جعبه که قیمتشان
    داخل محدودهٔ جعبه (± ۰٫۲۵ ATR) بوده.
معامله:
  - limit روی لبهٔ نزدیک در اولین برگشت؛ حد ضرر = لبهٔ دور ± ۰٫۵ ATR.
  - خروج: plain_2R یا half1R_be_2R (۵۰٪ در 1R، حد ضرر به ورود، بقیه تا 2R)؛ بستن اجباری بعد از ۷۲ ساعت.
  - شبیه‌سازی ۱۵ دقیقه‌ای، کارمزد واقعی، محافظه‌کارانه.
پایه (placebo): جعبه‌های تصادفی ۴ تا ۱۲ کندلی بدون شرط ارتفاع، با همان قوانین خروج و معامله.

python -m ml.zones_v4 [--cache | --synthetic]
"""
import argparse
import logging
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from btc_agent.config import DATA_DIR

from .zones import SELECTION_END, atr_1h, stats
from .zones_v3 import simulate

log = logging.getLogger("ml")
OUT = DATA_DIR / "ml"
MIN_BASE, MAX_BASE = 4, 72
KS = [2.0, 3.0]
AWAY_ATR = 1.0
STOP_BUF = 0.5
TIME_STOP_H = 72
HIST_DAYS = 60
PIVOT_W = 24   # فقط سقف/کف‌های مهم: بالاترین/پایین‌ترین قیمت در ۲۴ ساعت قبل و بعد
HIST_BAND_ATR = 0.25
MGMTS = ["plain_2R", "half1R_be_2R"]


def find_boxes(hh, hl, atr, k):
    n, i, out = len(hh), 0, []
    while i < n - MIN_BASE:
        top, bot, e, j = hh[i], hl[i], i, i + 1
        lim = k * atr[i]
        while j < n and j - i < MAX_BASE:
            nt, nb = max(top, hh[j]), min(bot, hl[j])
            if nt - nb > lim:
                break
            top, bot, e, j = nt, nb, j, j + 1
        if e - i + 1 >= MIN_BASE:
            out.append((i, e, top, bot))
            i = e + 1
        else:
            i += 1
    return out


def random_boxes(hh, hl, n_boxes, seed=11):
    rng = np.random.default_rng(seed)
    starts = np.sort(rng.choice(np.arange(1500, len(hh) - 100), size=n_boxes, replace=False))
    out = []
    for s in starts:
        e = s + int(rng.integers(3, 12))
        out.append((s, e, hh[s:e + 1].max(), hl[s:e + 1].min()))
    return out


def pivots(hh, hl, w=PIVOT_W):
    s_hi = pd.Series(hh).rolling(2 * w + 1, center=True).max().values
    s_lo = pd.Series(hl).rolling(2 * w + 1, center=True).min().values
    idx = np.where((hh == s_hi) | (hl == s_lo))[0]
    price = np.where(hh[idx] == s_hi[idx], hh[idx], hl[idx])
    return idx, price


def run(h, m15, placebo=False):
    hh, hl, hc = h.high.values, h.low.values, h.close.values
    atr = atr_1h(h)
    ema1200 = h.close.ewm(span=1200, adjust=False).mean().values
    piv_i, piv_p = pivots(hh, hl)
    mi = m15.index
    mh, ml, mo, mc = (m15[c].values for c in ("high", "low", "open", "close"))
    h_index = h.index
    rows = []
    sets = [("placebo", random_boxes(hh, hl, len(hh) // 6))] if placebo else [(f"k{k:g}", find_boxes(hh, hl, atr, k)) for k in KS]
    for name, boxes in sets:
        for s, e, top, bot in boxes:
            if s < 1500 or e + 4 >= len(hh) or top <= bot:
                continue
            a = atr[e]
            # خروج: اولین بسته‌شدن بیرون جعبه در ۳ کندل بعد
            sign = k_out = None
            for k in range(e + 1, min(e + 4, len(hh))):
                if hc[k] > top:
                    sign, k_out = 1, k
                    break
                if hc[k] < bot:
                    sign, k_out = -1, k
                    break
            if sign is None:
                continue
            near, far = (top, bot) if sign == 1 else (bot, top)
            away_lvl = near + sign * AWAY_ATR * a
            # کندل‌های ساعتی بعد از خروج: اول باید به away برسد، بعد اولین لمس لبهٔ نزدیک
            rest_hi, rest_lo = hh[k_out:], hl[k_out:]
            reached = rest_hi >= away_lvl if sign == 1 else rest_lo <= away_lvl
            touched = rest_lo <= near if sign == 1 else rest_hi >= near
            if not reached.any():
                continue
            ia = int(np.argmax(reached))
            if touched[1:ia + 1].any():          # قبل از دور شدن برگشت → ادامهٔ رنج
                continue
            t_after = touched[ia + 1:]
            if not t_after.any():
                continue
            it = k_out + ia + 1 + int(np.argmax(t_after))   # کندل ساعتیِ اولین برگشت
            # جزئیات روی ۱۵ دقیقه: اولین کندل ۱۵ دقیقه‌ای داخل آن ساعت که لبه را لمس کرد
            q0 = mi.searchsorted(h_index[it])
            q1 = mi.searchsorted(h_index[it] + pd.Timedelta(hours=1))
            seg = ml[q0:q1] <= near if sign == 1 else mh[q0:q1] >= near
            if not seg.any():
                continue
            f = q0 + int(np.argmax(seg))
            fill = min(near, mo[f]) if sign == 1 else max(near, mo[f])
            stop = far - sign * STOP_BUF * a
            risk = (fill - stop) * sign
            if risk <= 0:
                continue
            end = min(mi.searchsorted(mi[f] + pd.Timedelta(hours=TIME_STOP_H)), len(mi))
            ext = hh[k_out:it].max() if sign == 1 else hl[k_out:it].min()
            # سابقهٔ سطح
            lo_i = h_index.searchsorted(h_index[s] - pd.Timedelta(days=HIST_DAYS))
            m_ = (piv_i >= lo_i) & (piv_i < s - PIVOT_W)
            band = (piv_p[m_] >= bot - HIST_BAND_ATR * a) & (piv_p[m_] <= top + HIST_BAND_ATR * a)
            hist = int(band.sum())
            fi = max(it - 1, 0)
            for mg in MGMTS:
                r, hit1, how = simulate(mh, ml, mc, f, end, sign, fill, stop, ext, mg)
                rows.append({"set": name, "mgmt": mg, "fill_time": mi[f], "formed": h_index[e], "dir": sign,
                             "base_len": e - s + 1, "height_atr": (top - bot) / a, "hist": hist,
                             "days_to_retest": (mi[f] - h_index[k_out]).total_seconds() / 86400,
                             "trend_ok": sign * (hc[fi] - ema1200[fi]) > 0, "risk_pct": risk / fill * 100,
                             "r": r, "reached_1R": hit1, "exit": how})
    return pd.DataFrame(rows)


def table(df, title):
    L = [f"### {title}", "", "| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% |",
         "|---|---|---|---|---|---|---|"]
    return L


def line(label, g):
    se, co = g[g.fill_time <= SELECTION_END], g[g.fill_time > SELECTION_END]
    a, b = stats(se.r), stats(co.r)
    if a.get("n", 0) < 3 or b.get("n", 0) < 3:
        return f"| {label} | {a.get('n', 0)} | – | {b.get('n', 0)} | – | – | – |"
    return (f"| {label} | {a['n']} | {a['avg_r']:+.3f} ({a['t_stat']}) | {b['n']} | {b['avg_r']:+.3f} ({b['t_stat']}) | "
            f"{np.mean(co.r > 0) * 100:.0f}% | {co.reached_1R.mean() * 100:.0f}% |")


def hist_bucket(x):
    return "0" if x == 0 else "1" if x == 1 else "2" if x == 2 else "3-4" if x <= 4 else "5+"


def report(t, p):
    L = [f"# Zones v4 — box ranges, level history, no expiry ({datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC})", "",
         "Box = ≥4 1h candles whose high–low fits in k×ATR; departure = first close outside; price must move ≥1 ATR away "
         "before the first retest counts; zone valid until first touch. Limit at near edge, stop far edge ±0.5 ATR, "
         "72h time stop, 15m simulation, realistic costs. 'hist' = major swing highs/lows (±24h) inside the zone's price band in the "
         "60 days before it formed. Selection ≤ 2022, confirmation 2023+.", ""]
    for mg in MGMTS:
        L += [f"## Exit: {mg}", ""]
        for st in ("k2", "k3"):
            g = t[(t.set == st) & (t.mgmt == mg)]
            L += table(g, f"{st} (box height ≤ {st[1:]} ATR) — by level history")
            for b in ("0", "1", "2", "3-4", "5+"):
                L.append(line(f"hist {b}", g[g["hist"].map(hist_bucket) == b]))
            L.append(line("ALL", g))
            L.append(line("ALL, trend-aligned", g[g.trend_ok]))
            L.append(line("hist ≥2, trend-aligned", g[(g["hist"] >= 2) & g.trend_ok]))
            L.append(line("long only", g[g.dir == 1]))
            L.append(line("short only", g[g.dir == -1]))
            L += [""]
        pp = p[p.mgmt == mg]
        L += table(pp, "Placebo (random boxes, same rules)")
        L.append(line("ALL", pp))
        for b in ("0", "1", "2", "3-4", "5+"):
            L.append(line(f"hist {b}", pp[pp["hist"].map(hist_bucket) == b]))
        L += [""]
    g = t[(t.mgmt == "plain_2R")]
    L += ["## Retest timing", "",
          "Share of first retests by days after departure: " + ", ".join(
              f"{lab} {np.mean((g.days_to_retest > lo) & (g.days_to_retest <= hi)) * 100:.0f}%"
              for lab, lo, hi in (("≤1d", 0, 1), ("1–5d", 1, 5), ("5–30d", 5, 30), (">30d", 30, 1e9))), ""]
    L += ["If the user's idea is right, avg R should rise clearly with 'hist' and beat the placebo in BOTH periods. "
          "t below ~2 = not proven."]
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
    t = run(h, m15)
    p = run(h, m15, placebo=True)
    log.info("v4 trades: %d (placebo %d)", len(t), len(p))
    OUT.mkdir(parents=True, exist_ok=True)
    t.to_csv(OUT / "zones_v4_trades.csv.gz", compression="gzip", index=False)
    md = report(t, p)
    (OUT / "zones_v4.md").write_text(md)
    print(md)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", action="store_true")
    ap.add_argument("--synthetic", action="store_true")
    a = ap.parse_args()
    main(a.cache, a.synthetic)
