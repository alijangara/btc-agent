"""نسخهٔ ۷ — دو اصلاح از بررسی زندهٔ کاربر (۲۹ و ۳۰ نوامبر ۲۰۲۶):
  ۱) گره می‌تواند رنجی باشد که «قبل از» حرکت تشکیل شده؛ شرط این است که از نظر «قیمت» وسط حرکت باشد.
  ۲) ورود بعد از sweep: قیمت از لبهٔ دور گره عبور کند (شکار حد ضرر) و دوباره داخل گره بسته شود → ورود.

تعریف (قبل از دیدن نتایج ثابت شده):
  کندل شکست ۱۵m: بسته‌شدن بیرون سقف/کف ۲۴ ساعت قبل + ۰٫۲ ATR، بدنه ≥ ۱٫۵× میانگین، بسته‌شدن در ۲۵٪ انتهایی.
  حرکت: از سقف/کف ۲۴ ساعت قبل (شروع حرکت) تا بسته‌شدن کندل شکست.
  گره (۵m): جعبهٔ ≥۴ کندلی، ارتفاع ≤ ۲ ATR(5m)، تشکیل‌شده از ۲۴ ساعت قبل از شروع حرکت تا بسته‌شدن کندل شکست
         (جهت خروج از جعبه مهم نیست)، وسطش ۲۵ تا ۷۵٪ ارتفاع حرکت. چند جعبه → نزدیک‌ترین به ۵۰٪ (برابر → بزرگ‌تر).
  ورود E1 (اولین لمس): limit روی لبهٔ نزدیک؛ حد ضرر = لبهٔ دور ± ۰٫۵ ATR(5m).
  ورود E2 (sweep و بازگشت): بعد از اولین لمس، اگر قیمت از لبهٔ دور عبور کرد و ظرف ۱۲ ساعت یک کندل ۵m دوباره داخل
         گره بسته شد → ورود market در همان بسته‌شدن؛ حد ضرر = انتهای sweep ± ۰٫۲ ATR(5m). اگر sweep عمیق‌تر از
         max(۲× ارتفاع گره، ۳ ATR) شد، شکست واقعی است و E2 لغو می‌شود. اگر sweep نیامد، E2 معامله ندارد.
  E1+E2: اگر E1 حد ضرر خورد و بعد E2 فعال شد، هر دو حساب می‌شوند (همان کاری که معامله‌گر انجام می‌دهد).
  خروج: plain_2R یا half1R_be_2R؛ ۴۸ ساعت؛ شبیه‌سازی ۱ دقیقه‌ای؛ کارمزد واقعی.
  پایه: کندل‌های ۱۵ دقیقه‌ای تصادفی با همان انتخاب گره و همان معاملات.

python -m ml.zones_v7 [--cache | --synthetic]
"""
import argparse
import logging
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from btc_agent.config import DATA_DIR

from .latest_breakout import breakouts15
from .zones import MAKER, SELECTION_END, SLIP, TAKER, atr_1h, stats
from .zones_v5 import simulate
from .zones_v6 import load_1m, ohlc

log = logging.getLogger("ml")
OUT = DATA_DIR / "ml"
LOOK = 96
BOX_K, MIN_BOX = 2.0, 4
RECLAIM_H = 12
TIME_STOP = pd.Timedelta(hours=48)
MGMTS = ["plain_2R", "half1R_be_2R"]


def find_node(m5, a5, t_from, t_to, start_px, end_px):
    i0, i1 = m5.index.searchsorted(t_from), m5.index.searchsorted(t_to)
    hi, lo = m5.high.values, m5.low.values
    move = end_px - start_px
    if move == 0:
        return None
    best, i = None, i0
    while i < i1 - MIN_BOX:
        top, bot, e, j = hi[i], lo[i], i, i + 1
        lim = BOX_K * a5[i]
        while j < i1 and j - i < 48:
            nt, nb = max(top, hi[j]), min(bot, lo[j])
            if nt - nb > lim:
                break
            top, bot, e, j = nt, nb, j, j + 1
        n = e - i + 1
        if n >= MIN_BOX:
            frac = ((top + bot) / 2 - start_px) / move
            if 0.25 <= frac <= 0.75:
                key = (abs(frac - 0.5), -n)
                if best is None or key < best["key"]:
                    best = {"top": top, "bot": bot, "frac": frac, "n": n, "end": e, "atr": a5[e], "key": key}
            i = e + 1
        else:
            i += 1
    return best


def run(m15, m5, m1, cands, label):
    a5 = atr_1h(m5)
    mi = m1.index
    mh, ml, mo, mc = (m1[k].values for k in ("high", "low", "open", "close"))
    i5 = m5.index
    c5, l5, h5 = m5.close.values, m5.low.values, m5.high.values
    rows, seen = [], set()
    for cd in cands:
        b, sign = cd["b"], cd["dir"]
        seg = slice(b - LOOK, b + 1)
        k = int(np.argmax(m15.high.values[seg])) if sign == -1 else int(np.argmin(m15.low.values[seg]))
        t_start = m15.index[b - LOOK + k]
        start_px = m15.high.values[b - LOOK + k] if sign == -1 else m15.low.values[b - LOOK + k]
        t_close = m15.index[b] + pd.Timedelta(minutes=15)
        node = find_node(m5, a5, t_start - pd.Timedelta(hours=24), t_close, start_px, m15.close.values[b])
        if node is None:
            continue
        zl, zh, H, a = node["bot"], node["top"], node["top"] - node["bot"], node["atr"]
        key = (round(zl), round(zh), sign)
        if key in seen:              # همان گره از کندل شکست قبلی → یک بار حساب شود
            continue
        seen.add(key)
        near, far = (zh, zl) if sign == 1 else (zl, zh)
        q = mi.searchsorted(t_close)
        touch = (ml[q:] <= near) if sign == 1 else (mh[q:] >= near)
        if not touch.any():
            continue
        f = q + int(np.argmax(touch))
        base = {"set": label, "zone_id": f"{label}|{m15.index[b]}|{sign}", "dir": sign, "breakout_time": m15.index[b], "zone_lo": zl, "zone_hi": zh,
                "frac": node["frac"], "box_n": node["n"], "first_touch": mi[f],
                "hours_to_retest": (mi[f] - t_close).total_seconds() / 3600}
        # E1
        fill1 = min(near, mo[f]) if sign == 1 else max(near, mo[f])
        stop1 = far - sign * 0.5 * a
        end1 = min(mi.searchsorted(mi[f] + TIME_STOP), len(mi))
        e1 = {}
        if (fill1 - stop1) * sign > 0 and end1 > f + 1:
            for mg in MGMTS:
                r, g1, how, x = simulate(mh, ml, mc, f, end1, sign, fill1, stop1, mg, MAKER)
                e1[mg] = (r, g1, how)
                rows.append({**base, "entry": "E1", "mgmt": mg, "fill_time": mi[f], "r": r, "reached_1R": g1,
                             "exit": how, "risk_pct": (fill1 - stop1) * sign / fill1 * 100})
        # E2: sweep از لبهٔ دور و بازگشت (روی کندل‌های ۵m)
        p = i5.searchsorted(mi[f])
        limit_depth = max(2 * H, 3 * a)
        sw = None
        for j in range(p, min(p + 288, len(i5))):         # تا ۲۴ ساعت بعد از اولین لمس دنبال sweep
            beyond = (l5[j] < far) if sign == 1 else (h5[j] > far)
            if beyond:
                sw = j
                break
            if (c5[j] - near) * sign > 2 * H + a:          # قیمت از گره دور شد؛ sweep نیامد
                break
        if sw is None:
            continue
        ext, rec = (l5[sw] if sign == 1 else h5[sw]), None
        for j in range(sw, min(sw + RECLAIM_H * 12, len(i5))):
            ext = min(ext, l5[j]) if sign == 1 else max(ext, h5[j])
            if (far - ext) * sign > limit_depth:
                break
            if (c5[j] > far) if sign == 1 else (c5[j] < far):
                rec = j
                break
        if rec is None:
            continue
        fill2 = c5[rec]
        stop2 = ext - sign * 0.2 * a
        f2 = mi.searchsorted(i5[rec] + pd.Timedelta(minutes=5))
        end2 = min(mi.searchsorted(mi[min(f2, len(mi) - 1)] + TIME_STOP), len(mi))
        if (fill2 - stop2) * sign <= 0 or f2 >= len(mi) - 2 or end2 <= f2 + 1:
            continue
        for mg in MGMTS:
            r, g1, how, _ = simulate(mh, ml, mc, f2, end2, sign, fill2, stop2, mg, TAKER + SLIP)
            rows.append({**base, "entry": "E2", "mgmt": mg, "fill_time": mi[f2], "r": r, "reached_1R": g1,
                         "exit": how, "risk_pct": (fill2 - stop2) * sign / fill2 * 100,
                         "e1_was_stopped": e1.get(mg, (0, 0, ""))[2] == "stop"})
    return pd.DataFrame(rows)


HDR = ["| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% | median risk |",
       "|---|---|---|---|---|---|---|---|"]


def line(label, g):
    se, co = g[g.fill_time <= SELECTION_END], g[g.fill_time > SELECTION_END]
    a, b = stats(se.r), stats(co.r)
    if a.get("n", 0) < 3 or b.get("n", 0) < 3:
        return f"| {label} | {a.get('n', 0)} | – | {b.get('n', 0)} | – | – | – | – |"
    return (f"| {label} | {a['n']} | {a['avg_r']:+.3f} ({a['t_stat']}) | {b['n']} | {b['avg_r']:+.3f} ({b['t_stat']}) | "
            f"{np.mean(co.r > 0) * 100:.0f}% | {co.reached_1R.mean() * 100:.0f}% | {g.risk_pct.median():.2f}% |")


def per_zone(g):
    """E1 + (اگر E1 حد ضرر خورد) E2 → نتیجه به ازای هر ناحیه."""
    e1 = g[g.entry == "E1"].set_index("zone_id")
    e2 = g[(g.entry == "E2") & (g.e1_was_stopped == True)].set_index("zone_id")  # noqa: E712
    tot = e1.r.add(e2.r, fill_value=0)
    return pd.DataFrame({"r": tot, "fill_time": e1.fill_time.reindex(tot.index).fillna(e2.fill_time),
                         "reached_1R": e1.reached_1R.reindex(tot.index).fillna(False),
                         "risk_pct": e1.risk_pct.reindex(tot.index).fillna(0)}).dropna(subset=["fill_time"])


def report(t):
    L = [f"# Zones v7 — price-middle node (may form before the move) + sweep-and-reclaim entry "
         f"({datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC})", "",
         "15m breakout candle → 5m node whose middle is 25–75% of the move's price range (formed from 24h before the move "
         "start up to the breakout close). E1 = limit at near edge on first touch, stop far edge ±0.5 ATR(5m). "
         "E2 = after a sweep beyond the far edge, enter when a 5m candle closes back inside (within 12h), stop beyond the "
         "sweep extreme. E1+E2 = take E1, and if stopped, re-enter with E2. 48h time stop, 1m simulation, realistic costs. "
         "Selection ≤ 2022, confirmation 2023+.", ""]
    for mg in MGMTS:
        g = t[(t["set"] == "breakout") & (t.mgmt == mg)]
        p = t[(t["set"] == "placebo") & (t.mgmt == mg)]
        L += [f"## Exit: {mg}", ""] + HDR
        L.append(line("E1 first touch", g[g.entry == "E1"]))
        L.append(line("E1 long", g[(g.entry == "E1") & (g.dir == 1)]))
        L.append(line("E1 short", g[(g.entry == "E1") & (g.dir == -1)]))
        L.append(line("E2 sweep & reclaim (all)", g[g.entry == "E2"]))
        L.append(line("E2 after E1 was stopped", g[(g.entry == "E2") & (g.e1_was_stopped == True)]))  # noqa: E712
        L.append(line("E1 + E2 per zone", per_zone(g)))
        L.append(line("PLACEBO E1", p[p.entry == "E1"]))
        L.append(line("PLACEBO E2", p[p.entry == "E2"]))
        L.append(line("PLACEBO E1 + E2 per zone", per_zone(p)))
        L += [""]
    e = t[(t["set"] == "breakout") & (t.mgmt == "plain_2R") & (t.entry == "E1")]
    if len(e):
        L += [f"Zones with a first touch: {len(e)}; median node {((e.zone_hi - e.zone_lo) / e.zone_lo * 100).median():.2f}% tall; "
              f"share of E1 trades stopped then followed by a valid reclaim (E2): "
              f"{(t[(t['set'] == 'breakout') & (t.mgmt == 'plain_2R') & (t.entry == 'E2')].e1_was_stopped == True).sum() / max(len(e), 1) * 100:.0f}%", ""]  # noqa: E712
    L += ["Real edge = positive in BOTH periods and clearly better than placebo. t below ~2 = not proven."]
    return "\n".join(L)


def main(use_cache=False, synthetic=False):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if synthetic:
        rng = np.random.default_rng(1)
        n = 400_000
        idx = pd.date_range(pd.Timestamp.now(tz="UTC").floor("h") - pd.Timedelta(minutes=n), periods=n, freq="1min")
        vol = 0.0007 * np.exp(np.convolve(rng.normal(0, 0.15, n), np.ones(240) / 15, "same"))
        cl = 60000 * np.exp(np.cumsum(vol * rng.standard_normal(n)))
        op = np.r_[cl[0], cl[:-1]]
        wig = np.abs(rng.normal(0, 1, n)) * vol * cl * 0.5
        m1 = pd.DataFrame({"open": op, "high": np.maximum(op, cl) + wig, "low": np.minimum(op, cl) - wig,
                           "close": cl, "volume": rng.uniform(5, 50, n)}, index=idx)
    else:
        m1 = load_1m(use_cache)
    m15, m5 = ohlc(m1, "15min"), ohlc(m1, "5min")
    bo = breakouts15(m15)
    bo = [x for x in bo if x["b"] < len(m15) - 1]
    rng = np.random.default_rng(9)
    o, c = m15.open.values, m15.close.values
    pidx = np.sort(rng.choice(np.arange(LOOK + 25, len(m15) - 2), size=min(len(bo), len(m15) // 10), replace=False))
    pl = [{"b": int(i), "dir": 1 if c[i] >= o[i] else -1} for i in pidx]
    log.info("15m breakouts: %d", len(bo))
    t = pd.concat([run(m15, m5, m1, bo, "breakout"), run(m15, m5, m1, pl, "placebo")], ignore_index=True)
    log.info("v7 rows: %d", len(t))
    OUT.mkdir(parents=True, exist_ok=True)
    t.to_csv(OUT / "zones_v7_trades.csv.gz", compression="gzip", index=False)
    md = report(t)
    (OUT / "zones_v7.md").write_text(md)
    print(md)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", action="store_true")
    ap.add_argument("--synthetic", action="store_true")
    a = ap.parse_args()
    main(a.cache, a.synthetic)
