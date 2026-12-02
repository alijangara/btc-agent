"""استراتژی کندل شکست روی ۴ ساعته (تعریف کلی ۲ دسامبر ۲۰۲۶، ml/breakout.py).

قوانین (قبل از دیدن نتایج ثابت):
  کندل شکست 4h: بسته‌شدن پشت سقف/کف ۹۶ کندل قبل، با فاصلهٔ ≥ ۱ ATR(4h)، بدنه ≥ ۱٫۵× میانگین و ≥ ۷۰٪ کندل.
  حرکت: از کف (شکست صعودی) / سقف (نزولی) ۲۴ کندل 4h قبل تا بسته‌شدن کندل شکست.
  گره روی تایم پایین‌تر (1h یا 15m): جعبهٔ ≥۴ کندلی با ارتفاع ≤ ۲ ATR همان تایم، در بازهٔ شروع حرکت تا بسته‌شدن
       کندل شکست، وسطش در ۲۵ تا ۷۵٪ ارتفاع حرکت. چند جعبه → نزدیک‌ترین به ۵۰٪.
  ورود: limit روی لبهٔ نزدیک گره، فقط اولین لمس (حداکثر ۱۴ روز انتظار). حد ضرر: لبهٔ دور − ۰٫۱ ATR(LTF).
  خروج: half1R_be_2R (روش کاربر) و plain_2R؛ حداکثر ۷ روز؛ شبیه‌سازی ۱ دقیقه‌ای؛ کارمزد واقعی.
  گروه‌های فرعی: در جهت / خلاف SMA108 ساعته؛ کندل ۴ ساعته تصادفی (placebo).
python -m ml.zones_bo4h [--cache]
"""
import argparse
import logging

import numpy as np
import pandas as pd

from btc_agent.config import DATA_DIR

from .breakout import atr, breakouts
from .zones import MAKER, SELECTION_END, stats
from .zones_v5 import simulate
from .zones_v6 import load_1m, ohlc

log = logging.getLogger("ml")
OUT = DATA_DIR / "ml"
MOVE_LOOK = 24
BOX_K, MIN_BOX, MAX_BOX = 2.0, 4, 60
WAIT = pd.Timedelta(days=14)
TIME_STOP = pd.Timedelta(days=7)
MGMTS = ["half1R_be_2R", "plain_2R"]


def find_node(lt, a, t_from, t_to, start_px, end_px):
    i0, i1 = lt.index.searchsorted(t_from), lt.index.searchsorted(t_to)
    hi, lo = lt.high.values, lt.low.values
    move = end_px - start_px
    best, i = None, i0
    while i < i1 - MIN_BOX:
        top, bot, e, j = hi[i], lo[i], i, i + 1
        lim = BOX_K * a[i]
        while j < i1 and j - i < MAX_BOX:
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
                    best = {"top": top, "bot": bot, "frac": frac, "n": n, "atr": a[e], "key": key}
            i = e + 1
        else:
            i += 1
    return best


def first_pullback_pivot(p, k, step, t_close, sign):
    """زمان تأیید اولین پیوت پولبک بعد از بسته‌شدن کندل شکست.
    خرید: کفی که از k کندل قبلش پایین‌تر و از k کندل بعدش پایین‌تر یا برابر است؛ تأیید = بسته‌شدن k-امین کندل بعد."""
    i0 = p.index.searchsorted(t_close)
    x = p.low.values if sign == 1 else -p.high.values
    for j in range(max(i0, k), len(p) - k):
        if x[j] < x[j - k:j].min() and x[j] <= x[j + 1:j + k + 1].min():
            return p.index[j + k] + step
    return pd.Timestamp.max.tz_localize("UTC")


PIVOTS = {"piv_1h_k2": ("1h", 2), "piv_1h_k3": ("1h", 3), "piv_4h_k2": ("4h", 2)}


def run(h4, lt, ltf, m1, sma_dev, cands, label, h1=None):
    a = atr(lt).values
    mi = m1.index
    mh, ml, mo, mc = (m1[k].values for k in ("high", "low", "open", "close"))
    rows, seen = [], set()
    for cd in cands:
        b, sign = cd["b"], cd["dir"]
        if b < MOVE_LOOK or b >= len(h4) - 1:
            continue
        seg = slice(b - MOVE_LOOK, b + 1)
        k = int(np.argmin(h4.low.values[seg])) if sign == 1 else int(np.argmax(h4.high.values[seg]))
        t_start = h4.index[b - MOVE_LOOK + k]
        start_px = h4.low.values[b - MOVE_LOOK + k] if sign == 1 else h4.high.values[b - MOVE_LOOK + k]
        t_close = h4.index[b] + pd.Timedelta("4h")
        end_px = h4.close.values[b]
        if (end_px - start_px) * sign <= 0:
            continue
        node = find_node(lt, a, t_start, t_close, start_px, end_px)
        if node is None:
            continue
        zl, zh = node["bot"], node["top"]
        key = (round(zl), round(zh), sign)
        if key in seen:
            continue
        seen.add(key)
        near, far = (zh, zl) if sign == 1 else (zl, zh)
        q = mi.searchsorted(t_close)
        qe = mi.searchsorted(t_close + WAIT)
        touch = (ml[q:qe] <= near) if sign == 1 else (mh[q:qe] >= near)
        if not touch.any():
            continue
        f = q + int(np.argmax(touch))
        fill = min(near, mo[f]) if sign == 1 else max(near, mo[f])
        stop = far - sign * 0.1 * node["atr"]
        end = min(mi.searchsorted(mi[f] + TIME_STOP), len(mi))
        if (fill - stop) * sign <= 0 or end <= f + 1:
            continue
        dv = sma_dev.asof(mi[f]) if len(sma_dev) else np.nan
        align = "with" if (dv > 0) == (sign == 1) else "against"
        piv = {}
        for name, (ptf, k) in PIVOTS.items():
            pdf_ = h4 if ptf == "4h" or h1 is None else h1
            ct = first_pullback_pivot(pdf_, k, pd.Timedelta(ptf), t_close, sign)
            piv[name] = mi[f] < ct
        for mg in MGMTS:
            r, g1, how, xi = simulate(mh, ml, mc, f, end, sign, fill, stop, mg, MAKER)
            rows.append({"fill": fill, "stop": stop, "t_start": t_start, "start_px": start_px,
                         "level": cd.get("level"), "exit_time": mi[xi], "set": label, "ltf": ltf, "mgmt": mg, "dir": sign, "breakout_time": h4.index[b],
                         "zone_lo": zl, "zone_hi": zh, "frac": node["frac"], "fill_time": mi[f], "r": r,
                         "reached_1R": g1, "exit": how, "risk_pct": (fill - stop) * sign / fill * 100,
                         "hours_to_retest": (mi[f] - t_close).total_seconds() / 3600,
                         "ma108_dev": dv, "ma108": align, "far": abs(dv) >= 0.07 if np.isfinite(dv) else False, **piv})
    return pd.DataFrame(rows)


HDR = ["| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. win% | conf. 1R% | median risk |",
       "|---|---|---|---|---|---|---|---|"]


def line(label, g):
    se, co = g[g.fill_time <= SELECTION_END], g[g.fill_time > SELECTION_END]
    a, b = stats(se.r), stats(co.r)
    if a.get("n", 0) < 3 or b.get("n", 0) < 3:
        return f"| {label} | {a.get('n', 0)} | – | {b.get('n', 0)} | – | – | – | – |"
    return (f"| {label} | {a['n']} | {a['avg_r']:+.3f} ({a['t_stat']}) | {b['n']} | {b['avg_r']:+.3f} ({b['t_stat']}) | "
            f"{np.mean(co.r > 0) * 100:.0f}% | {co.reached_1R.mean() * 100:.0f}% | {g.risk_pct.median():.2f}% |")


def report(t, n_bo):
    L = ["# 4h breakout candle → node on lower TF → first touch", "",
         f"4h breakout candles found (new definition): {n_bo}. Selection ≤ 2022, confirmation 2023+. R after costs.", ""]
    for ltf in ("1h", "15m"):
        for mg in MGMTS:
            g = t[(t.ltf == ltf) & (t.mgmt == mg)]
            b, p = g[g.set == "breakout"], g[g.set == "placebo"]
            L += [f"## node on {ltf}, exit {mg}", ""] + HDR
            L.append(line("all", b))
            L.append(line("long", b[b.dir == 1]))
            L.append(line("short", b[b.dir == -1]))
            L.append(line("with MA108 (1h)", b[b.ma108 == "with"]))
            L.append(line("against MA108", b[b.ma108 == "against"]))
            L.append(line("against MA108, far (>7%)", b[(b.ma108 == "against") & b.far]))
            L.append(line("retest within 24h", b[b.hours_to_retest <= 24]))
            L.append(line("retest after 24h", b[b.hours_to_retest > 24]))
            for name in PIVOTS:
                L.append(line(f"FIRST PULLBACK only ({name})", b[b[name]]))
                L.append(line(f"  not first pullback ({name})", b[~b[name]]))
                L.append(line(f"  placebo, first pullback ({name})", p[p[name]]))
            L.append(line("PLACEBO (random 4h candles)", p))
            L += [""]
    L += ["Real edge = positive in BOTH periods and clearly better than placebo. t below ~2 = not proven."]
    return "\n".join(L)


def main(use_cache=False):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    m1 = load_1m(use_cache)
    h4, h1, m15 = ohlc(m1, "4h"), ohlc(m1, "1h"), ohlc(m1, "15min")
    sma = h1.close.rolling(108).mean()
    dev = (h1.close / sma - 1).dropna()
    dev.index = dev.index + pd.Timedelta("1h")
    bo = [x for x in breakouts(h4) if x["b"] < len(h4) - 1]
    rng = np.random.default_rng(9)
    o, c = h4.open.values, h4.close.values
    pidx = np.sort(rng.choice(np.arange(130, len(h4) - 2), size=min(len(h4) - 200, max(5 * len(bo), 300)), replace=False))
    pl = [{"b": int(i), "dir": 1 if c[i] >= o[i] else -1} for i in pidx]
    log.info("4h breakouts: %d", len(bo))
    parts = []
    for ltf, lt in (("1h", h1), ("15m", m15)):
        parts += [run(h4, lt, ltf, m1, dev, bo, "breakout", h1), run(h4, lt, ltf, m1, dev, pl, "placebo", h1)]
    t = pd.concat(parts, ignore_index=True)
    OUT.mkdir(parents=True, exist_ok=True)
    t.to_csv(OUT / "zones_bo4h_trades.csv.gz", compression="gzip", index=False)
    md = report(t, len(bo))
    (OUT / "zones_bo4h.md").write_text(md)
    print(md)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", action="store_true")
    main(ap.parse_args().cache)
