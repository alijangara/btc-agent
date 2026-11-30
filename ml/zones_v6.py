"""نسخهٔ ۶ — روش چندتایم‌فریمی کاربر: کندل شکست ۱ ساعته → گرهٔ «وسط حرکت» در ۵ یا ۱۵ دقیقه → معامله در اولین برگشت.

تعریف (قبل از دیدن نتایج ثابت شده):
  کندل شکست (۱ ساعته، صعودی؛ نزولی برعکس):
    - هسته (اجباری): بسته‌شدن بالای بالاترین قیمت ۲۴ کندل قبل + ۰٫۲ ATR؛ بدنه ≥ ۱٫۵ × میانگین بدنهٔ ۲۰ کندل قبل؛
      بسته‌شدن در ۲۵٪ بالایی کندل.
    - تکمیلی (جدا سنجیده می‌شوند): حجم ≥ ۱٫۵ × میانگین ۲۰ کندل؛ بدنه ≥ ۶۰٪ طول کندل؛ کندل بعد زیر سطح بسته نشود.
  حرکت: از پایین‌ترین قیمت ۲۴ کندل قبل تا بسته‌شدن کندل شکست.
  گره (۵m یا ۱۵m): جعبه‌ای با ≥۴ کندل که ارتفاعش ≤ ۲ × ATR همان تایم‌فریم است، بین شروع حرکت و بسته‌شدن کندل شکست
    تشکیل شده، با بسته‌شدن بالای جعبه خارج شده، و وسطش بین ۲۵٪ تا ۷۵٪ ارتفاع حرکت است. اگر چند جعبه: نزدیک‌ترین به ۵۰٪.
    اگر قیمت قبل از بسته‌شدن کندل شکست به جعبه برگشته باشد، کنار گذاشته می‌شود (اولین برگشت از دست رفته).
  معامله: اولین برگشت به لبهٔ نزدیک بعد از بسته‌شدن کندل شکست (بدون محدودیت زمانی)؛ limit؛ حد ضرر = لبهٔ دور ± ۰٫۵ ATR
    همان تایم‌فریم؛ خروج plain_2R یا half1R_be_2R؛ بستن اجباری بعد از ۴۸ ساعت. شبیه‌سازی روی کندل ۱ دقیقه‌ای.
  پایه: کندل‌های ۱ ساعتهٔ تصادفی (جهت = رنگ کندل) با همان انتخاب گره و همان معامله.

python -m ml.zones_v6 [--cache | --synthetic]
"""
import argparse
import logging
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from btc_agent.config import DATA_DIR

from .zones import MAKER, SELECTION_END, atr_1h, stats
from .zones_v5 import simulate

log = logging.getLogger("ml")
OUT = DATA_DIR / "ml"
CACHE = Path(__file__).resolve().parent.parent / "ml_cache"
LOOK = 24
LTFS = ["5min", "15min"]
BOX_K = 2.0
MIN_BOX = 4
STOP_BUF = 0.5
TIME_STOP = pd.Timedelta(hours=48)
MGMTS = ["plain_2R", "half1R_be_2R"]


def ohlc(m1, rule):
    return m1.resample(rule).agg({"open": "first", "high": "max", "low": "min", "close": "last",
                                  "volume": "sum"}).dropna()


def breakouts(h):
    o, hi, lo, c, v = (h[k].values for k in ("open", "high", "low", "close", "volume"))
    atr = atr_1h(h)
    body = np.abs(c - o)
    rng = hi - lo
    avg_body = pd.Series(body).shift(1).rolling(20).mean().values
    avg_vol = pd.Series(v).shift(1).rolling(20).mean().values
    hh24 = pd.Series(hi).shift(1).rolling(LOOK).max().values
    ll24 = pd.Series(lo).shift(1).rolling(LOOK).min().values
    out = []
    for b in range(LOOK + 25, len(c) - 2):
        if rng[b] <= 0:
            continue
        for sign, lvl in ((1, hh24[b]), (-1, ll24[b])):
            if not (sign * (c[b] - lvl) > 0.2 * atr[b]):
                continue
            if body[b] < 1.5 * avg_body[b] or sign * (c[b] - o[b]) <= 0:
                continue
            loc = (c[b] - lo[b]) / rng[b] if sign == 1 else (hi[b] - c[b]) / rng[b]
            if loc < 0.75:
                continue
            out.append({"b": b, "dir": sign, "level": lvl,
                        "vol_ok": v[b] >= 1.5 * avg_vol[b], "full_ok": body[b] / rng[b] >= 0.6,
                        "follow_ok": sign * (c[b + 1] - lvl) > 0})
    return out


def random_candles(h, n, seed=3):
    rng = np.random.default_rng(seed)
    o, c = h.open.values, h.close.values
    idx = np.sort(rng.choice(np.arange(LOOK + 25, len(h) - 2), size=n, replace=False))
    return [{"b": int(b), "dir": 1 if c[b] >= o[b] else -1, "level": np.nan,
             "vol_ok": False, "full_ok": False, "follow_ok": False} for b in idx]


def find_node(lt, lt_atr, t_from, t_to, sign, start_px, end_px):
    """گره وسط حرکت روی تایم‌فریم کوچک، بین t_from و t_to."""
    i0, i1 = lt.index.searchsorted(t_from), lt.index.searchsorted(t_to)
    hi, lo, cl = lt.high.values, lt.low.values, lt.close.values
    move = (end_px - start_px) * sign
    if move <= 0:
        return None
    best, i = None, i0
    while i < i1 - MIN_BOX:
        top, bot, e, j = hi[i], lo[i], i, i + 1
        lim = BOX_K * lt_atr[i]
        while j < i1 and j - i < 48:
            nt, nb = max(top, hi[j]), min(bot, lo[j])
            if nt - nb > lim:
                break
            top, bot, e, j = nt, nb, j, j + 1
        if e - i + 1 >= MIN_BOX and e + 1 < i1:
            out = (cl[e + 1] > top) if sign == 1 else (cl[e + 1] < bot)
            mid = (top + bot) / 2
            frac = (mid - start_px) * sign / move
            if out and 0.25 <= frac <= 0.75:
                if best is None or abs(frac - 0.5) < abs(best["frac"] - 0.5):
                    best = {"top": top, "bot": bot, "frac": frac, "end": e, "atr": lt_atr[e]}
            i = e + 1
        else:
            i += 1
    return best


def run(h, m1, ltf, cands, label):
    lt = ohlc(m1, ltf)
    lt_atr = atr_1h(lt)
    hh, hl, hc = h.high.values, h.low.values, h.close.values
    mi = m1.index
    mh, ml, mo, mc = (m1[k].values for k in ("high", "low", "open", "close"))
    hidx = h.index
    rows = []
    for cd in cands:
        b, sign = cd["b"], cd["dir"]
        t_start_win = hidx[b - LOOK]
        seg = slice(b - LOOK, b + 1)
        k_ext = int(np.argmin(hl[seg])) if sign == 1 else int(np.argmax(hh[seg]))
        start_px = hl[b - LOOK + k_ext] if sign == 1 else hh[b - LOOK + k_ext]
        t_from = hidx[b - LOOK + k_ext]
        t_close = hidx[b] + pd.Timedelta(hours=1)
        node = find_node(lt, lt_atr, t_from, t_close, sign, start_px, hc[b])
        if node is None:
            continue
        near, far = (node["top"], node["bot"]) if sign == 1 else (node["bot"], node["top"])
        # اگر قبل از بسته‌شدن کندل شکست به گره برگشته، اولین برگشت از دست رفته
        q_node_end = mi.searchsorted(lt.index[node["end"]] + (lt.index[1] - lt.index[0]))
        q_close = mi.searchsorted(t_close)
        pre = (ml[q_node_end + 1:q_close] <= near) if sign == 1 else (mh[q_node_end + 1:q_close] >= near)
        if pre.any():
            continue
        # اولین برگشت: اول روی ساعتی (سریع)، بعد دقیق روی ۱ دقیقه
        touch_h = (hl[b + 1:] <= near) if sign == 1 else (hh[b + 1:] >= near)
        if not touch_h.any():
            continue
        th = b + 1 + int(np.argmax(touch_h))
        q0, q1 = mi.searchsorted(hidx[th]), mi.searchsorted(hidx[th] + pd.Timedelta(hours=1))
        segm = (ml[q0:q1] <= near) if sign == 1 else (mh[q0:q1] >= near)
        if not segm.any():
            continue
        f = q0 + int(np.argmax(segm))
        fill = min(near, mo[f]) if sign == 1 else max(near, mo[f])
        stop = far - sign * STOP_BUF * node["atr"]
        if (fill - stop) * sign <= 0:
            continue
        end = min(mi.searchsorted(mi[f] + TIME_STOP), len(mi))
        if end <= f + 1:
            continue
        for mg in MGMTS:
            r, g1, how, _ = simulate(mh, ml, mc, f, end, sign, fill, stop, mg, MAKER)
            rows.append({"set": label, "ltf": ltf, "mgmt": mg, "dir": sign, "fill_time": mi[f],
                         "breakout_time": hidx[b], "node_top": node["top"], "node_bot": node["bot"],
                         "node_frac": node["frac"], "hours_to_retest": (mi[f] - t_close).total_seconds() / 3600,
                         "risk_pct": (fill - stop) * sign / fill * 100, "vol_ok": cd["vol_ok"],
                         "full_ok": cd["full_ok"], "follow_ok": cd["follow_ok"],
                         "follow_valid": mi[f] >= t_close + pd.Timedelta(hours=1),
                         "r": r, "reached_1R": g1, "exit": how})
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


def report(t):
    L = [f"# Zones v6 — 1h breakout candle → mid-move node on 5m/15m → first retest ({datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC})", "",
         "Breakout (core): 1h close beyond the prior 24h high/low by ≥0.2 ATR, body ≥1.5× avg body, close in the outer 25%. "
         "Node: ≥4-candle box (≤2 ATR of that timeframe) between the move start and the breakout close, middle at 25–75% "
         "of the move. Trade: first retest after the breakout candle closes, limit at near edge, stop far edge ±0.5 ATR, "
         "48h time stop, 1-minute simulation, realistic costs. Selection ≤ 2022, confirmation 2023+.", ""]
    for mg in MGMTS:
        L += [f"## Exit: {mg}", ""]
        for ltf in LTFS:
            g = t[(t["set"] == "breakout") & (t.ltf == ltf) & (t.mgmt == mg)]
            p = t[(t["set"] == "placebo") & (t.ltf == ltf) & (t.mgmt == mg)]
            L += [f"### Node on {ltf}", ""] + HDR
            L.append(line("core breakout", g))
            L.append(line("+ volume ≥1.5×", g[g.vol_ok]))
            L.append(line("+ full body ≥60%", g[g.full_ok]))
            L.append(line("+ next candle confirms", g[g.follow_ok & g.follow_valid]))
            L.append(line("+ all three", g[g.vol_ok & g.full_ok & g.follow_ok & g.follow_valid]))
            L.append(line("long", g[g.dir == 1]))
            L.append(line("short", g[g.dir == -1]))
            L.append(line("retest within 4h", g[g.hours_to_retest <= 4]))
            L.append(line("retest after 4h", g[g.hours_to_retest > 4]))
            L.append(line("PLACEBO (random 1h candles)", p))
            L += [""]
    L += ["For the method to be real: positive in BOTH periods, clearly better than the placebo. t below ~2 = not proven."]
    return "\n".join(L)


def load_1m(use_cache):
    path = CACHE / "btc_1m.pkl"
    if use_cache and path.exists():
        return pd.read_pickle(path)
    from .history import START, btc_hourly
    m1 = btc_hourly(START, "1m")
    if use_cache:
        CACHE.mkdir(exist_ok=True)
        m1.to_pickle(path)
    return m1


def main(use_cache=False, synthetic=False):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if synthetic:
        rng = np.random.default_rng(0)                      # مسیر ۱ دقیقه‌ای ساختگی، فقط برای تست کد
        n = 600_000
        idx = pd.date_range(pd.Timestamp.now(tz="UTC").floor("h") - pd.Timedelta(minutes=n), periods=n, freq="1min")
        vol = 0.0007 * np.exp(np.convolve(rng.normal(0, 0.15, n), np.ones(240) / 15, "same"))
        cl = 60000 * np.exp(np.cumsum(vol * rng.standard_normal(n)))
        op = np.r_[cl[0], cl[:-1]]
        wig = np.abs(rng.normal(0, 1, n)) * vol * cl * 0.5
        m1 = pd.DataFrame({"open": op, "high": np.maximum(op, cl) + wig, "low": np.minimum(op, cl) - wig,
                           "close": cl, "volume": rng.uniform(5, 50, n)}, index=idx)
    else:
        m1 = load_1m(use_cache)
    log.info("1m candles: %d (%s → %s)", len(m1), m1.index.min(), m1.index.max())
    h = ohlc(m1, "1h")
    bo = breakouts(h)
    pl = random_candles(h, min(len(bo), len(h) // 4))
    log.info("breakout candles: %d", len(bo))
    t = pd.concat([run(h, m1, ltf, bo, "breakout") for ltf in LTFS] +
                  [run(h, m1, ltf, pl, "placebo") for ltf in LTFS], ignore_index=True)
    log.info("v6 rows: %d", len(t))
    OUT.mkdir(parents=True, exist_ok=True)
    t.to_csv(OUT / "zones_v6_trades.csv.gz", compression="gzip", index=False)
    md = report(t)
    (OUT / "zones_v6.md").write_text(md)
    print(md)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", action="store_true")
    ap.add_argument("--synthetic", action="store_true")
    a = ap.parse_args()
    main(a.cache, a.synthetic)
