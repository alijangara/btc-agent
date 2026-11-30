"""نسخهٔ ۵ — ناحیه‌های «پذیرش قیمت» چندروزه، بر اساس نمونه‌های کاربر (مثل ۸۳٬۸۰۰ تا ۸۵٬۱۰۰ در سپتامبر/اکتبر ۲۰۲۶).

تعریف (قبل از دیدن نتایج ثابت شده):
  ناحیه: در پایان هر روز (UTC)، روی N روز گذشته (N = 3 یا 7) کوتاه‌ترین نوار قیمتی را پیدا می‌کنیم که ۷۰٪
         قیمت‌های بسته‌شدن ساعتی داخلش است (= جایی که بازار بیشترین زمان را گذرانده). شرط‌ها: ارتفاع ۰٫۸٪ تا
         ۲٫۵٪، و آخرین قیمت هنوز داخل نوار باشد. ناحیه‌های تکراری/هم‌پوشان حذف می‌شوند.
  شکست: اولین بسته‌شدن ساعتی بیرون نوار (حداکثر تا ۱۰ روز بعد). قیمت باید به اندازهٔ ارتفاع ناحیه از لبه دور
         شود، قبل از اینکه برگردد؛ وگرنه هنوز رنج است و ناحیه کنار گذاشته می‌شود.
  معاملهٔ A (واکنش): اولین برگشت به لبهٔ نزدیک (بدون محدودیت زمانی) → limit در جهت شکست؛ حد ضرر = لبهٔ دور
         ± ۰٫۵ ATR ساعتی.
  معاملهٔ B (سطح رد شد): اگر A حد ضرر خورد، در همان قیمت در جهت مخالف وارد می‌شویم (market)؛ حد ضرر = وسط ناحیه.
  معاملهٔ A2 (برگشت دوم): اگر A حد ضرر نخورد، برگشت بعدی به لبهٔ نزدیک با همان قوانین A.
  خروج: plain_2R یا half1R_be_2R (۵۰٪ در 1R، حد ضرر به ورود، بقیه 2R). بستن اجباری بعد از ۵ روز.
  شبیه‌سازی ۱۵ دقیقه‌ای؛ محافظه‌کارانه؛ کارمزد واقعی.
پایه (placebo): نوارهایی با همان ارتفاع، دور یک قیمت تصادفی در همان پنجره (نه لزوماً جایی که بازار وقت گذرانده).

python -m ml.zones_v5 [--cache | --synthetic]
"""
import argparse
import logging
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from btc_agent.config import DATA_DIR

from .zones import MAKER, SELECTION_END, SLIP, TAKER, atr_1h, stats

log = logging.getLogger("ml")
OUT = DATA_DIR / "ml"
WINDOWS = [3, 7]
SHARE = 0.70
MIN_H, MAX_H = 0.008, 0.025
BREAK_SEARCH_H = 240
STOP_BUF_ATR = 0.5
TIME_STOP = pd.Timedelta(days=5)
MGMTS = ["plain_2R", "half1R_be_2R"]


def simulate(hi, lo, cl, f, end, sign, fill, stop, mgmt, entry_cost):
    """خروجی: (R خالص، آیا به 1R رسید، نحوهٔ خروج، اندیس کندل خروج)."""
    risk = (fill - stop) * sign
    c = lambda p: p * fill / risk  # noqa: E731
    exit_bad = TAKER + SLIP
    t1, t2 = fill + sign * risk, fill + sign * 2 * risk
    half, got1 = False, False
    for j in range(f, end):
        hit_stop = (lo[j] <= stop) if sign == 1 else (hi[j] >= stop)
        if not half and hit_stop:
            return -1 - c(entry_cost + exit_bad), got1, "stop", j
        if half and ((lo[j] <= fill) if sign == 1 else (hi[j] >= fill)):
            return 0.5 - c(entry_cost + 0.5 * MAKER + 0.5 * exit_bad), True, "half_then_be", j
        if j > f:
            if (hi[j] >= t1) if sign == 1 else (lo[j] <= t1):
                got1 = True
                if mgmt == "half1R_be_2R" and not half:
                    half = True
            if (hi[j] >= t2) if sign == 1 else (lo[j] <= t2):
                return (2 if mgmt == "plain_2R" else 1.5) - c(entry_cost + MAKER), True, "target", j
    last = (cl[end - 1] - fill) * sign / risk
    if half:
        return 0.5 + 0.5 * last - c(entry_cost + 0.5 * MAKER + 0.5 * exit_bad), True, "half_then_time", end - 1
    return last - c(entry_cost + exit_bad), got1, "time", end - 1


def detect(h, n_days, placebo=False, seed=5):
    cl = h.close.values
    rng = np.random.default_rng(seed)
    hours = h.index.hour
    day_ends = np.where(hours == 23)[0]
    zones, recent = [], []
    m_len = n_days * 24
    k = int(np.ceil(SHARE * m_len))
    heights = []
    for i in day_ends:
        if i < 1500 + m_len or i + 10 >= len(cl):
            continue
        w = np.sort(cl[i - m_len + 1:i + 1])
        widths = w[k - 1:] - w[:m_len - k + 1]
        j = int(np.argmin(widths))
        lo, hi = w[j], w[j + k - 1]
        mid = (lo + hi) / 2
        hp = (hi - lo) / mid
        if not (MIN_H <= hp <= MAX_H) or not (lo <= cl[i] <= hi):
            continue
        if placebo:
            c = cl[i - m_len + 1 + int(rng.integers(0, m_len))]
            lo, hi = c * (1 - hp / 2), c * (1 + hp / 2)   # همان ارتفاع، ولی جایی تصادفی در همان پنجره
        # حذف تکراری: هم‌پوشانی > ۵۰٪ با ناحیه‌ای که هنوز در بازهٔ جستجوی شکست است
        if any(i < r_end and min(hi, rh) - max(lo, rl) > 0.5 * (hi - lo) for rl, rh, r_end in recent):
            continue
        recent = [r for r in recent if r[2] > i] + [(lo, hi, i + BREAK_SEARCH_H)]
        zones.append((i, lo, hi))
        heights.append(hp)
    return zones


def run(h, m15, placebo=False):
    hh, hl, hc = h.high.values, h.low.values, h.close.values
    atr = atr_1h(h)
    mi = m15.index
    mh, ml, mo, mc = (m15[c].values for c in ("high", "low", "open", "close"))
    rows = []
    for n_days in WINDOWS:
        for i, lo, hi in detect(h, n_days, placebo):
            H, a = hi - lo, atr[i]
            sign = k_out = None
            for k in range(i + 1, min(i + 1 + BREAK_SEARCH_H, len(hc))):
                if hc[k] > hi:
                    sign, k_out = 1, k
                    break
                if hc[k] < lo:
                    sign, k_out = -1, k
                    break
            if sign is None:
                continue
            near, far = (hi, lo) if sign == 1 else (lo, hi)
            away = near + sign * H
            reached = (hh[k_out:] >= away) if sign == 1 else (hl[k_out:] <= away)
            touched = (hl[k_out:] <= near) if sign == 1 else (hh[k_out:] >= near)
            if not reached.any():
                continue
            ia = int(np.argmax(reached))
            if touched[1:ia + 1].any():
                continue
            base = {"window_days": n_days, "dir": sign, "zone_lo": lo, "zone_hi": hi, "height_pct": H / ((hi + lo) / 2) * 100,
                    "formed": h.index[i], "broke": h.index[k_out]}
            # جستجوی برگشت‌ها روی ۱۵ دقیقه، از بعد از رسیدن به away
            start_q = mi.searchsorted(h.index[k_out + ia] + pd.Timedelta(hours=1))
            stop_a = far - sign * STOP_BUF_ATR * a
            for mg in MGMTS:
                q = start_q
                for n_ret in (1, 2):
                    seg = (ml[q:] <= near) if sign == 1 else (mh[q:] >= near)
                    if not seg.any():
                        break
                    f = q + int(np.argmax(seg))
                    fill = min(near, mo[f]) if sign == 1 else max(near, mo[f])
                    if (fill - stop_a) * sign <= 0:
                        break
                    end = min(mi.searchsorted(mi[f] + TIME_STOP), len(mi))
                    if end <= f + 1:
                        break
                    r, g1, how, x = simulate(mh, ml, mc, f, end, sign, fill, stop_a, mg, MAKER)
                    rows.append({**base, "trade": "A" if n_ret == 1 else "A2", "mgmt": mg, "fill_time": mi[f],
                                 "days_to_retest": (mi[f] - h.index[k_out]).total_seconds() / 86400,
                                 "risk_pct": (fill - stop_a) * sign / fill * 100, "r": r, "reached_1R": g1, "exit": how})
                    if how == "stop":
                        # معاملهٔ B: سطح رد شد → ورود در جهت مخالف، حد ضرر وسط ناحیه
                        sb, fb = -sign, stop_a
                        stop_b = (lo + hi) / 2
                        if n_ret == 1 and (fb - stop_b) * sb > 0:
                            end_b = min(mi.searchsorted(mi[x] + TIME_STOP), len(mi))
                            if end_b > x + 1:
                                rb, gb, howb, _ = simulate(mh, ml, mc, x, end_b, sb, fb, stop_b, mg, TAKER + SLIP)
                                rows.append({**base, "trade": "B", "mgmt": mg, "fill_time": mi[x],
                                             "days_to_retest": np.nan, "risk_pct": (fb - stop_b) * sb / fb * 100,
                                             "r": rb, "reached_1R": gb, "exit": howb})
                        break
                    q = x + 1
                    # برای برگشت دوم، قیمت باید دوباره از لبه دور شده باشد (حداقل ۱ ATR)
                    away2 = (mh[q:] >= near + a) if sign == 1 else (ml[q:] <= near - a)
                    if not away2.any():
                        break
                    q = q + int(np.argmax(away2)) + 1
    return pd.DataFrame(rows)


def line(label, g):
    se, co = g[g.fill_time <= SELECTION_END], g[g.fill_time > SELECTION_END]
    a, b = stats(se.r), stats(co.r)
    if a.get("n", 0) < 3 or b.get("n", 0) < 3:
        return f"| {label} | {a.get('n', 0)} | – | {b.get('n', 0)} | – | – | – |"
    return (f"| {label} | {a['n']} | {a['avg_r']:+.3f} ({a['t_stat']}) | {b['n']} | {b['avg_r']:+.3f} ({b['t_stat']}) | "
            f"{np.mean(co.r > 0) * 100:.0f}% | {co.reached_1R.mean() * 100:.0f}% |")


HDR = ["| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% |",
       "|---|---|---|---|---|---|---|"]


def combined(g):
    """A و (در صورت شکست) B برای هر ناحیه جمع می‌شوند → نتیجه به ازای هر ناحیه."""
    x = g[g.trade.isin(["A", "B"])]
    agg = x.groupby(["window_days", "formed", "zone_lo"]).agg(r=("r", "sum"), fill_time=("fill_time", "min"),
                                                              reached_1R=("reached_1R", "max"))
    return agg.reset_index()


def report(t, p):
    L = [f"# Zones v5 — multi-day acceptance zones ({datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC})", "",
         "Zone = shortest price band holding 70% of hourly closes over the last N days (0.8–2.5% tall, price still "
         "inside). Break = first 1h close outside, price must travel one zone-height away before returning. "
         "A = first retest, limit at near edge in break direction, stop far edge ±0.5 ATR. "
         "B = if A is stopped, enter the other way at the stop, stop at zone middle. A2 = second retest if A was not stopped. "
         "5-day time stop, 15m simulation, realistic costs. Selection ≤ 2022, confirmation 2023+.", ""]
    for mg in MGMTS:
        L += [f"## Exit: {mg}", ""]
        for nd in WINDOWS:
            g = t[(t.mgmt == mg) & (t.window_days == nd)]
            pg = p[(p.mgmt == mg) & (p.window_days == nd)]
            L += [f"### N = {nd} days", ""] + HDR
            A = g[g.trade == "A"]
            L.append(line("A (first retest)", A))
            L.append(line("A long", A[A.dir == 1]))
            L.append(line("A short", A[A.dir == -1]))
            L.append(line("A, retest within 1 day", A[A.days_to_retest <= 1]))
            L.append(line("A, retest after 1 day", A[A.days_to_retest > 1]))
            L.append(line("B (level failed → trade the break)", g[g.trade == "B"]))
            L.append(line("A + B per zone", combined(g)))
            L.append(line("A2 (second retest)", g[g.trade == "A2"]))
            L.append(line("PLACEBO A (random bands)", pg[pg.trade == "A"]))
            L.append(line("PLACEBO A + B", combined(pg)))
            L += [""]
    a = t[(t.trade == "A") & (t.mgmt == "plain_2R")]
    if len(a):
        L += [f"Median zone height {a.height_pct.median():.2f}%, median stop distance {a.risk_pct.median():.2f}%, "
              f"zones traded: {len(a)}.", ""]
    L += ["For the idea to be real: A (and/or A+B) must be positive in BOTH periods and clearly beat the placebo. "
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
    t, p = run(h, m15), run(h, m15, placebo=True)
    log.info("v5 rows: %d (placebo %d)", len(t), len(p))
    OUT.mkdir(parents=True, exist_ok=True)
    t.to_csv(OUT / "zones_v5_trades.csv.gz", compression="gzip", index=False)
    md = report(t, p)
    (OUT / "zones_v5.md").write_text(md)
    print(md)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", action="store_true")
    ap.add_argument("--synthetic", action="store_true")
    a = ap.parse_args()
    main(a.cache, a.synthetic)
