"""آزمون استراتژی روی گذشته: جایگاه و روند روزانه + معامله روی گره‌های ۱ساعتهٔ طلایی (و اولین برخورد گره روزانه).

ورودی‌ها (همه با چشم انتخاب و تأیید شده‌اند):
  data/ml/bt_<coin>_daily.json    گره‌های روزانهٔ تأییدشده (تیک کاربر / سبز بدون ضربدر / حلقه‌های کاربر)
  data/ml/bt_<coin>_h1_picks.json گره‌های ۱ساعته که با چشم انتخاب شده‌اند → سه بررسی سخت‌گیرانه (ml.h1_nodes.confirm)
                                  فقط طلایی‌ها معامله می‌شوند
زمان «شناخته‌شدن» (بدون نگاه به آینده):
  گره ۱ساعته: اولین کندلی که سه شرط فقط با داده‌های تا همان لحظه برقرارند (known_pit)
  گره روزانه: روزی که قیمت بسته‌شدن دست‌کم یک ارتفاع گره از آن دور شده (فردای آن روز قابل استفاده است)
روند روزانه (روی روزهای بسته‌شده): leg = جهت زیگزاگ ۳ATR در آن روز؛ line = قیمت بالای/زیر خط 108 روزانه و خط
  هم‌جهت (M امروز در برابر ۵ روز قبل)؛ node = جهت خروج قیمت از آخرین گره روزانهٔ شناخته‌شده؛ 2of3 و 3of3.
معامله‌ها:
  A) اولین برخورد با گره روزانه (بدون شرط روند): از بالا → خرید روی لبهٔ بالا، استاپ لبهٔ پایین، هدف لبهٔ نزدیک
     گره روزانهٔ بعدی بالا (و برعکس برای فروش).
  B) اولین برخورد با گره ۱ساعتهٔ طلایی، فقط در جهت روند: ورود لبهٔ نزدیک، استاپ لبهٔ دور، هدف لبهٔ نزدیک اولین گره
     ۱ساعتهٔ طلایی شناخته‌شده در جهت معامله (اگر نبود، گره روزانهٔ مقابل).
  شرط جای حرکت ≥ 1R. گره‌ای که قبل از شناخته‌شدن لمس شده، یا اولین برخوردش خلاف روند بوده، مصرف می‌شود.
مدیریت: نصف در 1R، استاپ به ورود + 0.3R، بعد از آن استاپ = بهترین قیمت − 0.7R (هرگز عقب نمی‌رود)، بقیه تا هدف.
هزینه: ورود و هدف 0.02٪ (سفارش محدود)، استاپ 0.05٪ + 0.02٪ لغزش.
کندلی که هم به سطح سود و هم به استاپ می‌رسد: اگر کندل‌های ۱ دقیقه‌ای آن ساعت در کش باشد با آن‌ها حل می‌شود،
  وگرنه استاپ اول حساب می‌شود و ساعت در فهرست data/ml/bt_<coin>_need1m.json ثبت می‌شود.
python -m ml.bt_strategy BNBUSDT [--fetch1m]
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from .daily_nodes import AGG, OUT, atr
from .h1_nodes import confirm
from .visual_nodes import flat_runs

N = 108
FEE_LIM, FEE_STOP = 0.0002, 0.0007
START = pd.Timestamp("2024-01-01", tz="UTC")
VARIANTS = ["leg", "line", "node", "2of3", "3of3"]


# ---------- داده ----------
def load(sym):
    h = pd.read_csv(OUT / "coin" / f"{sym}_1h.csv.gz", index_col=0, parse_dates=True)
    d = h.resample("1D").agg(AGG).dropna()
    if d.index[-1] + pd.Timedelta("1D") > h.index[-1] + pd.Timedelta("1h"):
        d = d.iloc[:-1]
    return h, d


def cache_path(coin):
    return OUT / f"bt_{coin}_1m.json"


# ---------- گره‌ها ----------
def daily_nodes(d, coin):
    out = []
    for n in json.loads((OUT / f"bt_{coin}_daily.json").read_text()):
        j = d.index.get_indexer([pd.Timestamp(n["to"], tz="UTC")], method="ffill")[0]
        hgt = n["hi"] - n["lo"]
        known, dep = None, 0
        for k in range(j + 1, len(d)):
            c = d.close.iat[k]
            if c >= n["hi"] + hgt:
                known, dep = k, 1
                break
            if c <= n["lo"] - hgt:
                known, dep = k, -1
                break
        if known is None:
            continue
        out.append({**n, "j": int(j), "known_day": int(known), "dep": dep,
                    "known_t": d.index[known] + pd.Timedelta("1D")})
    return out


def merge_adjacent(h, picks, gap_h=3):
    """جعبه‌های هم‌جهت که پشت سر هم‌اند (فاصله ≤ ۳ کندل) و از نظر قیمت هم‌پوشانی دارند یک گره‌اند (بازبینی T7)."""
    def rng(p):
        w = h.loc[pd.Timestamp(p["from"], tz="UTC"):pd.Timestamp(p["to"], tz="UTC")]
        return w.low.min(), w.high.max()
    out = []
    for p in sorted(picks, key=lambda x: x["from"]):
        if out and out[-1]["dir"] == p["dir"]:
            q = out[-1]
            gap = (pd.Timestamp(p["from"]) - pd.Timestamp(q["to"])) / pd.Timedelta("1h")
            (a0, a1), (b0, b1) = rng(q), rng(p)
            if gap <= gap_h and a0 <= b1 and b0 <= a1:
                out[-1] = {**q, "to": p["to"], "note": q.get("note", "") + " + " + p.get("note", "") + " (merged)"}
                continue
        out.append(dict(p))
    return out


def h1_gold(h, coin):
    a = atr(h)
    M = (h.high.rolling(N).max() + h.low.rolling(N).min()) / 2
    runs = flat_runs(M)
    picks = merge_adjacent(h, json.loads((OUT / f"bt_{coin}_h1_picks.json").read_text()))
    nodes = []
    for k, p in enumerate(picks, 1):
        c = confirm(h, a, runs, p)
        c["name"] = f"h{k}"
        c["known_i"] = known_pit(h, c, runs, a) if c["confirmed"] else None
        nodes.append(c)
    return nodes


# ---------- روند روزانه ----------
def trend_votes(d, dnodes):
    a = atr(d)
    H, L = d.high.values, d.low.values
    n = len(d)
    leg = np.zeros(n)
    trend, hi, lo = 0, 0, 0
    for i in range(n):
        A = a.iat[i]
        if trend == 0:
            hi = i if H[i] > H[hi] else hi
            lo = i if L[i] < L[lo] else lo
            if H[i] - L[lo] >= 3 * A and lo < i:
                trend, hi = 1, i
            elif H[hi] - L[i] >= 3 * A and hi < i:
                trend, lo = -1, i
        elif trend == 1:
            if H[i] >= H[hi]:
                hi = i
            elif H[hi] - L[i] >= 3 * A:
                trend, lo = -1, i
        else:
            if L[i] <= L[lo]:
                lo = i
            elif H[i] - L[lo] >= 3 * A:
                trend, hi = 1, i
        leg[i] = trend
    M = (d.high.rolling(N).max() + d.low.rolling(N).min()) / 2
    up = (d.close > M) & (M >= M.shift(5))
    dn = (d.close < M) & (M <= M.shift(5))
    line = np.where(up, 1, np.where(dn, -1, 0))
    node = np.zeros(n)
    for i in range(n):
        known = [x for x in dnodes if x["known_day"] <= i]
        if known:
            node[i] = max(known, key=lambda x: x["known_day"])["dep"]
    s = leg + line + node
    return pd.DataFrame({"leg": leg, "line": line, "node": node,
                         "2of3": np.where(s >= 2, 1, np.where(s <= -2, -1, 0)),
                         "3of3": np.where(s >= 3, 1, np.where(s <= -3, -1, 0))}, index=d.index)


# ---------- شبیه‌سازی یک معامله ----------
def bars_from(h, i0, m1):
    """کندل‌ها از ایندکس i0؛ هر ساعتی که در کش ۱ دقیقه‌ای است به ۶۰ کندل باز می‌شود."""
    for i in range(i0, len(h)):
        key = str(h.index[i])[:13]
        if key in m1:
            for o, hi, lo, c in m1[key]:
                yield i, o, hi, lo, c, False
        else:
            yield i, h.open.iat[i], h.high.iat[i], h.low.iat[i], h.close.iat[i], True


PART_R, PART_FRAC, BE_R, TRAIL_R = 1.0, 0.5, 0.3, 0.7  # مدیریت: بخشی در PART_R، استاپ به ورود+BE_R، متحرک TRAIL_R


def simulate(h, i_fill, sign, E, S, T, m1, need, part=True):
    """از کندلی که سفارش در آن پر شده. خروجی: R خالص، وضعیت، ساعت خروج."""
    R = abs(E - S)
    one = E + sign * PART_R * R if part else sign * float("inf")  # part=False: no partial close, everything out at T
    stop = S
    half = False
    best = E
    first = True
    ev = {"half_i": None}
    if T is None:
        T = float("inf") * sign
    pf = PART_FRAC
    for i, o, hi, lo, c, coarse in bars_from(h, i_fill, m1):
        fav = hi if sign == 1 else lo
        adv = lo if sign == 1 else hi
        hit_stop = (adv <= stop) if sign == 1 else (adv >= stop)
        if first and not coarse and not ((lo <= E) if sign == 1 else (hi >= E)):
            continue  # کندل ۱ دقیقه‌ای قبل از رسیدن قیمت به سفارش
        if first:
            first = False
            reach_one = (fav >= one) if sign == 1 else (fav <= one)
            if hit_stop and (reach_one and coarse):
                need.add(str(h.index[i])[:13])
            if hit_stop:
                return -1 - cost(E, R, stop=True), "stop", i, ev
            continue
        reach_one = (not half) and ((fav >= one) if sign == 1 else (fav <= one))
        reach_t = (fav >= T) if sign == 1 else (fav <= T)
        new_best = (fav > best) if sign == 1 else (fav < best)
        if hit_stop and coarse and (reach_one or (half and (reach_t or new_best))):
            need.add(str(h.index[i])[:13])
        if hit_stop:
            if not half:
                ex = sign * (stop - E) / R
                return ex - cost(E, R, stop=True), "stop", i, ev
            ex = pf * PART_R + (1 - pf) * sign * (stop - E) / R
            ev["exit_px"] = stop
            return ex - cost(E, R, stop=True, half=True), \
                "trail" if sign * (stop - E) > BE_R * R + 1e-6 * R else "be+0.3", i, ev
        if not half and reach_t and not reach_one:
            ev["exit_px"] = T
            return sign * (T - E) / R - cost(E, R, stop=False), "target", i, ev
        if reach_one:
            half = True
            ev["half_i"] = i
            stop = E + sign * BE_R * R
            best = one
        if half:
            best = max(best, hi) if sign == 1 else min(best, lo)
            if reach_t:
                ev["exit_px"] = T
                return pf * PART_R + (1 - pf) * sign * (T - E) / R - cost(E, R, stop=False, half=True), "target", i, ev
            trail = best - sign * TRAIL_R * R
            stop = max(stop, trail) if sign == 1 else min(stop, trail)
    return None, "open", len(h) - 1, ev


def cost(E, R, stop, half=False):
    entry = FEE_LIM * E / R
    if not half:
        return entry + (FEE_STOP if stop else FEE_LIM) * E / R
    return entry + PART_FRAC * FEE_LIM * E / R + (1 - PART_FRAC) * (FEE_STOP if stop else FEE_LIM) * E / R


# ---------- پیدا کردن معامله‌ها ----------
def first_touch(h, start, lo, hi):
    L, H = h.low.values, h.high.values
    for k in range(start, len(h)):
        if L[k] <= hi and H[k] >= lo:
            return k
    return None


def retest(h, start, lo, hi):
    """اول قیمت باید کامل از گره جدا شود (کندلی کاملاً بالا یا پایین آن)، بعد اولین برگشت به گره = اولین برخورد.
    خروجی: (کندل جدا شدن، سمت ۱=بالا/−۱=پایین، کندل برخورد یا None)"""
    L, H = h.low.values, h.high.values
    for k in range(start, len(h)):
        if L[k] > hi or H[k] < lo:
            side = 1 if L[k] > hi else -1
            return k, side, first_touch(h, k + 1, lo, hi)
    return None, 0, None


NEAR, AWAY, REB, FAST_ATR, FAST_H = 0.4, 0.75, 0.75, 3.0, 3
MAX_RET = 2  # user 2026-12-12: second return allowed when the first missed the edge


def first_return(h, start, lo, hi, armed_after=None):
    """اولین برگشت (بازبینی کاربر): بعد از جدا شدن، قیمت باید دست‌کم AWAY×ارتفاع گره از لبه دور شود؛ بعد اولین باری
    که دوباره تا NEAR×ارتفاع به لبه نزدیک می‌شود «اولین برگشت» شروع می‌شود و تا وقتی قیمت از نزدیک‌ترین نقطه‌اش
    REB×ارتفاع دور نشده ادامه دارد. اگر در این مدت به لبه رسید → پر شدن، وگرنه گره مصرف شده (معامله نمی‌شود). armed_after: سفارش فقط بعد از این کندل فعال است (گره باید تا آن موقع شناخته شده باشد)؛ اگر اولین
    برگشت قبل از آن باشد گره مصرف شده.
    خروجی: (سمت، کندل پر شدن یا None، دلیل)"""
    dk, side, _ = retest(h, start, lo, hi)
    if dk is None:
        return 0, None, "never left"
    H_, L_ = h.high.values, h.low.values
    edge, hgt = (hi if side == 1 else lo), hi - lo
    mx, inret, ext, k_ext, n_ret = 0.0, False, None, None, 0
    for k in range(dk, len(h)):
        adv = side * ((L_[k] if side == 1 else H_[k]) - edge)
        fav = side * ((H_[k] if side == 1 else L_[k]) - edge)
        if not inret and mx >= AWAY * hgt and adv <= NEAR * hgt:
            inret, ext, k_ext = True, adv, k  # شروع اولین برگشت
        if inret or adv <= 0:  # هر برخورد واقعی با لبه هم برگشت حساب می‌شود، حتی پیش از دور شدن کامل
            if adv <= 0:
                if armed_after is not None and k <= armed_after:
                    return side, None, "first return before node known"
                return side, k, "first return touched"
            if adv < ext:
                ext, k_ext = adv, k
            elif k > k_ext and fav - ext >= REB * hgt:
                # بعد از نزدیک‌ترین نقطه، قیمت دست‌کم REB×ارتفاع دور شد بی‌آنکه به لبه برسد → اولین برگشت تمام و گره مصرف شد
                n_ret += 1
                if n_ret >= MAX_RET:
                    return side, None, "first return missed edge"
                inret, mx = False, fav  # آزمایشی: اجازهٔ برگشت بعدی
                continue
        mx = max(mx, fav)
    return side, None, "no return yet"


def too_fast(h, a, k, sign, E):
    """قیمت در FAST_H ساعت آخر بیش از FAST_ATR×ATR به سمت گره حرکت کرده (بازبینی T23)."""
    k0 = max(0, k - FAST_H + 1)
    move = sign * (h.open.iat[k0] - E)
    return move > FAST_ATR * a.iat[max(0, k0 - 1)]


def known_pit(h, x, runs, a):
    """اولین کندلی که هر سه شرط فقط با داده‌های تا همان لحظه برقرار است (بدون نگاه به آینده)."""
    i, j, lo, hi = x["i"], x["j"], x["lo"], x["hi"]
    sign = 1 if x["dir_used"] == "up" else -1
    pre = h.iloc[max(0, i - 72):i]
    p0 = (pre.low.min() if sign == 1 else pre.high.max()) if len(pre) else (lo if sign == 1 else hi)
    A = a.iat[j]
    H, L = h.high.values, h.low.values
    p1 = hi if sign == 1 else lo
    for k in range(j + 1, min(len(h), j + 73)):
        p1 = max(p1, H[k]) if sign == 1 else min(p1, L[k])
        size = abs(p1 - p0)
        inside = size > 0 and min(lo, hi) - min(p0, p1) >= 0.15 * size and max(p0, p1) - max(lo, hi) >= 0.15 * size
        far = hi if sign == 1 else lo
        cont = sign * (p1 - far) >= hi - lo
        line = False
        for ra, rb, m in runs:
            if rb < i - 20 or ra > min(j + 20, k - 4):
                continue
            if ra + 4 > k:
                continue
            gap = 0.0 if lo <= m <= hi else min(abs(m - lo), abs(m - hi)) / A
            if gap <= 0.5:
                line = True
                break
        if inside and cont and line:
            return k
    return None


def run(sym, variant_list=VARIANTS, zone_gap=0.0):
    """zone_gap: گره مانعی که لبهٔ نزدیکش کمتر از zone_gap×R از ورود فاصله دارد هم‌سطح حساب می‌شود و مانع نیست."""
    coin = sym[:-4].lower()
    h, d = load(sym)
    m1 = json.loads(cache_path(coin).read_text()) if cache_path(coin).exists() else {}
    dn = daily_nodes(d, coin)
    gold = [n for n in h1_gold(h, coin) if n["confirmed"]]
    tv = trend_votes(d, dn)
    a1 = atr(h)
    t = h.index
    day_of = d.index.get_indexer(t.floor("D"), method="ffill") - 1  # آخرین روز بسته‌شده
    need = set()
    trades = []

    def target_daily(sign, entry, at):
        lv = [x["lo"] if sign == 1 else x["hi"] for x in dn if x["known_t"] <= at]
        lv = [v for v in lv if sign * (v - entry) > 0]
        return (min(lv) if sign == 1 else max(lv)) if lv else None

    # A) اولین برخورد با گره روزانه
    for x in dn:
        k0 = t.searchsorted(x["known_t"])
        if k0 >= len(h):
            continue
        j_end = t.searchsorted(pd.Timestamp(x["to"], tz="UTC") + pd.Timedelta("1D"))
        sign, k, why = first_return(h, j_end, x["lo"], x["hi"], armed_after=k0 - 1)
        if k is None or t[k] < START:
            continue
        E, S = (x["hi"], x["lo"]) if sign == 1 else (x["lo"], x["hi"])
        T = target_daily(sign, E, t[k])
        fast = too_fast(h, a1, k, sign, E)
        rec = {"type": "A daily first touch", "node": f"{x['src']} {x['from']}..{x['to']}", "dir": sign,
               "fill_t": t[k], "E": E, "S": S, "T": T, "variant": "all"}
        if fast:
            rec.update(r=None, status="too fast")
        elif T is not None and sign * (T - E) < abs(E - S):
            rec.update(r=None, status="no room")
        else:  # بدون مانع = بدون سقف، فقط حد ضرر متحرک
            r, st, ie, ev = simulate(h, k, sign, E, S, T, m1, need)
            rec.update(r=r, status=st, exit_t=t[ie], fill_i=k, exit_i=ie, half_i=ev["half_i"], exit_px=ev.get("exit_px"))
        trades.append(rec)

    # B) گره‌های ۱ساعتهٔ طلایی در جهت روند
    for var in variant_list:
        for x in gold:
            if x["known_i"] is None:
                continue
            sign, ft, why = first_return(h, x["j"] + 1, x["lo"], x["hi"], armed_after=x["known_i"])
            if ft is None or t[ft] < START:
                continue
            di = day_of[ft]
            tr = (tv[var].iat[di] if di >= 0 else 0) if var != "none" else 0
            if var != "none" and tr != sign:
                continue
            E, S = (x["hi"], x["lo"]) if sign == 1 else (x["lo"], x["hi"])
            Rr = abs(E - S)
            obst = [o["lo"] if sign == 1 else o["hi"] for o in gold
                    if o is not x and o["known_i"] is not None and o["known_i"] < ft
                    and sign * ((o["lo"] if sign == 1 else o["hi"]) - E) > zone_gap * Rr]
            T = (min(obst) if sign == 1 else max(obst)) if obst else target_daily(sign, E, t[ft])
            rec = {"type": "B 1h node", "node": f"{x['name']} {x['from']}..{x['to']}", "dir": sign, "fill_t": t[ft],
                   "E": E, "S": S, "T": T, "variant": var}
            rec["zone_gap"] = zone_gap
            if too_fast(h, a1, ft, sign, E):
                rec.update(r=None, status="too fast")
            elif T is not None and sign * (T - E) < abs(E - S):
                rec.update(r=None, status="no room")
            else:
                r, st, ie, ev = simulate(h, ft, sign, E, S, T, m1, need)
                rec.update(r=r, status=st, exit_t=t[ie], fill_i=ft, exit_i=ie, half_i=ev["half_i"],
                           exit_px=ev.get("exit_px"), node_i=x["i"], node_j=x["j"])
            trades.append(rec)
    return trades, need, gold, dn, tv


def stats(x):
    if not len(x):
        return "| 0 | – | – | – | – | – |"
    w, l = x[x.r > 0].r.sum(), -x[x.r <= 0].r.sum()
    pf = f"{w / l:.2f}" if l > 0 else "∞"
    eq = x.sort_values("fill_t").r.cumsum()
    dd = (eq.cummax().clip(lower=0) - eq).max()
    return (f"| {len(x)} | {(x.r > 0).mean():.0%} | {x.r.mean():+.2f} | {x.r.sum():+.1f} | {pf} | {dd:.1f} | "
            + ", ".join(f"{k} {v}" for k, v in x.status.value_counts().items()) + " |")


def report(sym, df, ngold, ndaily):
    coin = sym[:-4].lower()
    done = df[df.r.notna()].copy()
    done["year"] = pd.to_datetime(done.fill_t).dt.year
    L = [f"# {sym} backtest {START.date()} → now", "",
         f"Approved daily nodes: {ndaily}. 1h gold nodes picked by eye: {ngold}.", "",
         "| set | trades | win | avg R | total R | profit factor | max DD (R) | exits |",
         "|---|---|---|---|---|---|---|---|",
         "| A: daily node, first touch " + stats(done[done.type.str.startswith("A")])]
    for g in sorted(df.zone_gap.dropna().unique()):
        for v in VARIANTS:
            x = done[(done.variant == v) & (done.zone_gap == g)]
            L.append(f"| B: 1h gold, trend={v}, same-zone gap={g:g}R " + stats(x))
    L += ["", "By year (B, same-zone gap 0 = exact spec):", "",
          "| trend | year | trades | win | avg R | total R | profit factor | max DD | exits |",
          "|---|---|---|---|---|---|---|---|---|"]
    for v in VARIANTS:
        for y, x in done[(done.variant == v) & (done.zone_gap == 0)].groupby("year"):
            L.append(f"| {v} | {y} " + stats(x))
    sk = df[df.r.isna()].groupby(["variant", "zone_gap", "status"], dropna=False).size()
    L += ["", "Setups not traded:", ""] + [f"- {k[0]} / gap {k[1]} / {k[2]}: {n}" for k, n in sk.items()]
    (OUT / f"bt_{coin}.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


def pdf(sym, df, h, gold, dn):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from .daily_nodes import candles
    coin = sym[:-4].lower()
    x = df[df.r.notna() & ((df.zone_gap == 0) | df.type.str.startswith("A"))].copy()
    x = x.sort_values("fill_t").drop_duplicates(["node", "fill_t"])
    var_of = df[df.r.notna() & (df.zone_gap == 0)].groupby(["node", "fill_t"]).variant.apply(lambda s: ",".join(s))
    t = h.index
    with PdfPages(OUT / f"bt_{coin}_trades.pdf") as pp:
        for n, (_, r) in enumerate(x.iterrows(), 1):
            i0 = int(r.get("node_i", r.fill_i - 120)) if pd.notna(r.get("node_i")) else int(r.fill_i) - 120
            a0 = max(0, min(i0, int(r.fill_i)) - 48)
            b0 = min(len(h), int(r.exit_i) + 36)
            if b0 - a0 > 900:
                a0 = int(r.fill_i) - 300
            w = h.iloc[a0:b0]
            fig, ax = plt.subplots(figsize=(16, 8.2))
            candles(ax, w, 0.7 / 24)
            sign, E, S = r.dir, r.E, r.S
            R = abs(E - S)
            # گره‌های طلایی شناخته‌شده در این بازه (کم‌رنگ) + گره معامله (پررنگ)
            for g in gold:
                if g["known_i"] is not None and g["known_i"] < r.fill_i and g["j"] >= a0 - 2000:
                    lo_, hi_ = g["lo"], g["hi"]
                    if w.low.min() - R * 2 < hi_ and lo_ < w.high.max() + R * 2:
                        if g["i"] >= a0:
                            ax.add_patch(plt.Rectangle((matplotlib.dates.date2num(t[g["i"]]), lo_),
                                                       (g["j"] - g["i"] + 1) / 24, hi_ - lo_, fill=False, ec="#b8860b", lw=1))
                        else:
                            ax.hlines([lo_, hi_], t[a0], t[b0 - 1], color="#b8860b", lw=.6, ls="--", alpha=.6)
            for dnode in dn:
                if dnode["known_t"] <= t[int(r.fill_i)]:
                    ax.axhspan(dnode["lo"], dnode["hi"], color="red", alpha=.06, lw=0)
            if pd.notna(r.get("node_i")) and r.node_i < a0:
                ax.axhspan(min(E, S), max(E, S), color="#d4a017", alpha=.18, lw=0)
                ax.text(t[a0], max(E, S), f"  traded node from {str(t[int(r.node_i)])[:16]} (off chart)",
                        va="bottom", fontsize=9, color="#8a6d00", fontweight="bold")
            if pd.notna(r.get("node_i")):
                ax.add_patch(plt.Rectangle((matplotlib.dates.date2num(t[int(r.node_i)]), min(E, S)),
                                           (r.node_j - r.node_i + 1) / 24, R, fill=False, ec="#d4a017", lw=2.5))
            xs = [t[int(r.fill_i)], t[int(r.exit_i)]]
            ax.hlines(E, *xs, color="k", lw=1.2, ls="--", label=f"entry {E:.2f}")
            ax.hlines(S, *xs, color="red", lw=1.2, label=f"stop {S:.2f}")
            ax.hlines(E + sign * R, *xs, color="#2e7d32", lw=1, ls=":", label=f"1R {E + sign * R:.2f} (close half)")
            ax.hlines(E + sign * 0.3 * R, *xs, color="#888", lw=.8, ls=":", label="entry + 0.3R")
            if pd.notna(r["T"]):
                ax.hlines(r["T"], *xs, color="#1565c0", lw=1.5, label=f"target {r['T']:.2f}")
            ax.plot([t[int(r.fill_i)]], [E], marker="^" if sign == 1 else "v", ms=14, color="k")
            if pd.notna(r.half_i):
                ax.plot([t[int(r.half_i)]], [E + sign * R], marker="o", ms=10, color="#2e7d32")
            ex = r.exit_px if pd.notna(r.exit_px) else S
            ax.plot([t[int(r.exit_i)]], [ex], marker="X", ms=13, color="#c62828" if r.r <= 0 else "#2e7d32")
            ys = [w.low.min(), w.high.max(), E, S]
            if pd.notna(r["T"]) and abs(r["T"] - E) <= 4 * R:
                ys.append(r["T"])  # هدف خیلی دور نمودار را له می‌کند
            y0, y1 = min(ys), max(ys)
            ax.set_ylim(y0 - 0.04 * (y1 - y0), y1 + 0.04 * (y1 - y0))
            ax.set_xlim(t[a0], t[b0 - 1])
            ax.yaxis.tick_right()
            ax.legend(loc="upper left", fontsize=8)
            vs = var_of.get((r.node, r.fill_t), "all")
            ax.set_title(f"T{n}  {sym}  {'LONG' if sign == 1 else 'SHORT'}  {r.type}  [{r.node}]  "
                         f"fill {str(r.fill_t)[:16]}  exit {str(r.exit_t)[:16]}  {r.status}  {r.r:+.2f}R  | trend: {vs}",
                         fontsize=10)
            ax.grid(alpha=.25)
            fig.tight_layout()
            pp.savefig(fig)
            plt.close(fig)
    print(len(x), "trade pages")


def fetch1m(sym):
    coin = sym[:-4].lower()
    need = json.loads((OUT / f"bt_{coin}_need1m.json").read_text())
    cache = json.loads(cache_path(coin).read_text()) if cache_path(coin).exists() else {}
    for key in need:
        if key in cache:
            continue
        t0 = int(pd.Timestamp(key + ":00", tz="UTC").timestamp() * 1000)
        url = (f"https://data-api.binance.vision/api/v3/klines?symbol={sym}&interval=1m&startTime={t0}"
               f"&endTime={t0 + 3600_000 - 1}&limit=60")
        for _ in range(3):
            try:
                rows = json.loads(urllib.request.urlopen(url, timeout=20).read())
                break
            except Exception:
                time.sleep(2)
        else:
            continue
        cache[key] = [[float(r[1]), float(r[2]), float(r[3]), float(r[4])] for r in rows]
    cache_path(coin).write_text(json.dumps(cache))
    print(len(cache), "hours cached")


def main():
    sym = sys.argv[1]
    coin = sym[:-4].lower()
    if "--fetch1m" in sys.argv:
        fetch1m(sym)
    tr0, need, gold, dn, tv = run(sym, zone_gap=0.0)
    tr1, need1, _, _, _ = run(sym, zone_gap=0.5)
    tr = tr0 + [r for r in tr1 if not r["type"].startswith("A")]
    need |= need1
    (OUT / f"bt_{coin}_need1m.json").write_text(json.dumps(sorted(need)))
    print(len(need), "ambiguous hours without 1m data")
    df = pd.DataFrame(tr)
    df.to_csv(OUT / f"bt_{coin}_trades.csv", index=False)
    report(sym, df, len(gold), len(dn))
    h, _ = load(sym)
    pdf(sym, df, h, gold, dn)


if __name__ == "__main__":
    main()
