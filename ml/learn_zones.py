"""یاد گرفتن انتخاب ناحیه از ناحیه‌هایی که کاربر کورکورانه روی ۲۶ چارت کشید (همان بازه‌ای که کاربر دید: تا ۴ ساعت بعد از کندل شکست).

۱) نامزدها: هر جعبهٔ تراکم روی 1h که تا بسته‌شدن کندل شکست تمام شده: برای هر کندل پایانی e، بلندترین
   بازه‌ای که پهنایش ≤ W × ATR(1h) است (سقف/کف با سایه یا با بدنه).
۲) انتخابگر پارامتری: حداقل طول M، پنجرهٔ پایان (E ساعت قبل از بسته‌شدن کندل شکست)، و سیاست انتخاب
   (پنجره نسبت به انتهای چارت) (آخرین / بلندترین / شامل قیمت باز شدن کندل شکست / نزدیک‌ترین به سطح شکسته‌شده).
۳) امتیاز = هم‌پوشانی قیمتی (IoU) با جعبهٔ کاربر (اگر دو جعبه، بهترین). ارزیابی leave-one-out:
   پارامترها روی ۲۵ چارت انتخاب، روی چارت ۲۶-ام سنجیده می‌شود.
python -m ml.learn_zones
"""
import itertools
import json
from datetime import timedelta

import numpy as np
import pandas as pd

from .breakout import atr
from .history import btc_hourly
from .zones_bo4h import OUT


def iou(a, b):
    inter = max(0.0, min(a[1], b[1]) - max(a[0], b[0]))
    uni = max(a[1], b[1]) - min(a[0], b[0])
    return inter / uni if uni > 0 else 0.0


def candidates(d, a1, W, body):
    hi = np.maximum(d.open, d.close).values if body else d.high.values
    lo = np.minimum(d.open, d.close).values if body else d.low.values
    out = []
    for e in range(len(d)):
        top, bot, s = hi[e], lo[e], e
        for s2 in range(e - 1, max(-1, e - 72), -1):
            nt, nb = max(top, hi[s2]), min(bot, lo[s2])
            if nt - nb > W * a1[e]:
                break
            top, bot, s = nt, nb, s2
        out.append({"s": s, "e": e, "L": e - s + 1, "lo": bot, "hi": top})
    return out


def final_leg(d, sign, retr=0.33):
    """آخرین لگ: از اوج/کف چارت به عقب؛ بزرگ‌ترین لگی که هیچ اصلاح داخلش (از سقف قبلی تا کف بعدی)
    بیش از retr × اندازهٔ لگ نباشد."""
    hi, lo = d.high.values, d.low.values
    x_hi, x_lo = (hi, lo) if sign == 1 else (-lo, -hi)
    peak = int(np.argmax(x_hi))
    best, best_size = peak, 0.0
    for start in range(peak - 1, -1, -1):
        if x_lo[start] > x_lo[start:peak + 1].min():
            continue                       # شروع لگ باید پایین‌ترین نقطه تا اوج باشد
        size = x_hi[peak] - x_lo[start]
        prev_max = np.maximum.accumulate(x_hi[start:peak + 1])[:-1]
        dd = (prev_max - x_lo[start + 1:peak + 1]).max() if peak > start else 0
        if dd <= retr * size and size > best_size:
            best, best_size = start, size
    return best, peak


def leg_nodes(d, sign, gap, start, peak):
    """گره‌ها: خوشه‌های کندل خلاف‌رنگ (با سایه) داخل لگ؛ gap = حداکثر کندل هم‌جهت بین آن‌ها."""
    o, c, hi, lo = d.open.values, d.close.values, d.high.values, d.low.values
    counter = (c < o) if sign == 1 else (c > o)
    out, i = [], start
    while i <= peak:
        if counter[i]:
            j, last, g = i, i, 0
            while j + 1 <= peak and (counter[j + 1] or g < gap):
                j += 1
                if counter[j]:
                    last, g = j, 0
                else:
                    g += 1
            out.append({"s": i, "e": last, "L": last - i + 1, "lo": lo[i:last + 1].min(), "hi": hi[i:last + 1].max()})
            i = last + 1
        else:
            i += 1
    return out


def select_leg(cands, d, sign, start, peak, fr_lo, fr_hi, fresh, pick="mid", bo_open=None):
    hi, lo = d.high.values, d.low.values
    a, b = (lo[start], hi[peak]) if sign == 1 else (hi[start], lo[peak])
    pool = []
    for c in cands:
        if c["s"] < start or c["e"] > peak:
            continue
        frac = ((c["lo"] + c["hi"]) / 2 - a) / (b - a)
        if not fr_lo <= frac <= fr_hi:
            continue
        if fresh:     # بعد از اینکه قیمت به اندازهٔ یک ارتفاع گره از آن دور شد، دیگر برنگشته باشد
            H = c["hi"] - c["lo"]
            rest = range(c["e"] + 1, len(hi))
            left = next((j for j in rest if ((hi[j] >= c["hi"] + H) if sign == 1 else (lo[j] <= c["lo"] - H))), None)
            if left is not None:
                after = lo[left + 1:] if sign == 1 else hi[left + 1:]
                if len(after) and ((after.min() <= c["hi"]) if sign == 1 else (after.max() >= c["lo"])):
                    continue
        pool.append((abs(frac - 0.5), -c["L"], c))
    if not pool:
        return None
    if pick == "latest":
        return max(pool, key=lambda t: (t[2]["e"], t[2]["L"]))[2]
    if pick == "bo_open":
        p2 = [t for t in pool if t[2]["lo"] <= bo_open <= t[2]["hi"]]
        return max(p2 or pool, key=lambda t: (t[2]["e"], t[2]["L"]))[2]
    return min(pool, key=lambda t: t[:2])[2]


POLICIES = ["latest", "longest", "contains_bo_open", "nearest_level", "latest_long"]


def select(cands, M, E, policy, n, bo_open, level):
    pool = [c for c in cands if c["L"] >= M and c["e"] >= n - 1 - E]
    if not pool:
        return None
    if policy == "latest":
        return max(pool, key=lambda c: (c["e"], c["L"]))
    if policy == "longest":
        return max(pool, key=lambda c: (c["L"], c["e"]))
    if policy == "latest_long":      # آخرین جعبه از میان بلندترین‌ها (≥ ۷۵٪ بلندترین)
        Lm = max(c["L"] for c in pool)
        return max([c for c in pool if c["L"] >= 0.75 * Lm], key=lambda c: c["e"])
    if policy == "contains_bo_open":
        p2 = [c for c in pool if c["lo"] <= bo_open <= c["hi"]]
        return max(p2 or pool, key=lambda c: (c["L"], c["e"]))
    if policy == "nearest_level":
        return min(pool, key=lambda c: (min(abs(c["hi"] - level), abs(c["lo"] - level)), -c["L"]))


def main():
    Z = {z["n"]: z for z in json.load(open(OUT / "bo4h_user_zones.json"))}
    K = {k["n"]: k for k in json.load(open(OUT / "bo4h_clean_key.json"))}
    T = pd.read_csv(OUT / "bo4h_sel_trades.csv", parse_dates=["breakout_time"])
    h1 = btc_hourly((T.breakout_time.min() - timedelta(days=12)).to_pydatetime(), "1h")
    a1all = atr(h1)
    m15 = btc_hourly((T.breakout_time.min() - timedelta(days=12)).to_pydatetime(), "15m")
    a15all = atr(m15)
    charts = []
    for n, z in Z.items():
        if not z["boxes"]:
            continue
        k = K[n]
        bt = pd.Timestamp(k["breakout_time"])
        d = h1.loc[pd.Timestamp(k["chart_from"]): pd.Timestamp(k["chart_to"]) - pd.Timedelta("1h")]  # همان چیزی که کاربر دید
        bo = h1.loc[bt: bt + pd.Timedelta("3h")]
        charts.append({"n": n, "dir": k["dir"], "d": d, "a1": a1all.loc[d.index].values,
                       "user": [(b["lo"], b["hi"]) for b in z["boxes"]],
                       "bo_open": bo.open.iloc[0], "bo_close": bo.close.iloc[-1],
                       "level": T.iloc[n - 1].level, "code": tuple(k["code_zone"]),
                       "d15": m15.loc[d.index[0]: d.index[-1] + pd.Timedelta("45min")]})
        charts[-1]["a15"] = a15all.loc[charts[-1]["d15"].index].values
    # --- توصیف رابطهٔ جعبهٔ کاربر با کندل شکست
    desc = []
    for c in charts:
        lo, hi = max(c["user"], key=lambda u: -abs((u[0] + u[1]) / 2 - c["bo_open"]))
        desc.append({"n": c["n"], "contains_bo_open": lo <= c["bo_open"] <= hi,
                     "contains_level": lo <= c["level"] <= hi,
                     "code_iou": max(iou(c["code"], u) for u in c["user"])})
    D = pd.DataFrame(desc)
    # --- جستجوی پارامترها
    grid = list(itertools.product([1.0, 1.5, 2.0, 2.5, 3.0, 4.0], [True, False], [3, 4, 6, 8, 12],
                                  [0, 4, 8, 16, 24, 48], POLICIES))
    cache = {}
    for c in charts:
        for W, body in {(g[0], g[1]) for g in grid}:
            cache[(c["n"], W, body)] = candidates(c["d"], c["a1"], W, body)
    score = {}
    for g in grid:
        W, body, M, E, pol = g
        s = []
        for c in charts:
            b = select(cache[(c["n"], W, body)], M, E, pol, len(c["d"]), c["bo_open"], c["level"])
            s.append(max(iou((b["lo"], b["hi"]), u) for u in c["user"]) if b else 0.0)
        score[g] = np.array(s)
    # --- قانون لگ (توضیح کاربر: گره وسط لگ حرکتی، دست‌نخورده، کل گره با سایه)
    leg = {c["n"]: final_leg(c["d"], c["dir"]) for c in charts}
    for kind, gap, (fl, fh), fresh, W in itertools.product(["counter", "box"], [0, 1, 2], [(0.25, 0.75), (0.2, 0.8), (0.3, 0.7)],
                                                          [True, False], [2.0, 3.0]):
        if kind == "box" and gap:
            continue
        if kind == "counter" and W != 2.0:
            continue
        g = ("leg_" + kind, gap, fl, fh, fresh, W)
        sc = []
        for c in charts:
            st, pk = leg[c["n"]]
            cands = leg_nodes(c["d"], c["dir"], gap, st, pk) if kind == "counter" else \
                [x for x in cache[(c["n"], W, False)] if x["L"] >= 3]
            b = select_leg(cands, c["d"], c["dir"], st, pk, fl, fh, fresh)
            sc.append(max(iou((b["lo"], b["hi"]), u) for u in c["user"]) if b else 0.0)
            c.setdefault("legpick", {})[g] = b
        score[g] = np.array(sc)
        grid.append(g)
    # --- تصحیح کاربر (چارت ۳۱): لگ از کف V (شروع حرکت) تا اوج؛ گره = مکث داخل همین لگ.
    for W, M, (fl, fh), fresh, pick in itertools.product([2.0, 3.0, 4.0], [3, 4, 6], [(0.2, 0.8), (0.1, 0.9), (0.25, 0.75)],
                                                         [True, False], ["mid", "latest", "bo_open"]):
        g = ("legV_box", W, M, fl, fh, "fresh" if fresh else "any", pick)
        sc = []
        for c in charts:
            st, pk = leg[c["n"]]
            cands = [x for x in cache[(c["n"], W, False)] if x["L"] >= M]
            b = select_leg(cands, c["d"], c["dir"], st, pk, fl, fh, fresh, pick, c["bo_open"])
            sc.append(max(iou((b["lo"], b["hi"]), u) for u in c["user"]) if b else 0.0)
            c.setdefault("legpick", {})[g] = b
        score[g] = np.array(sc)
        grid.append(g)
    # --- گره در تایم پایین‌تر (۱۵ دقیقه): اگر روی 1h گرهٔ مناسب نبود (یا همیشه)
    def c15(c, W, M):
        out = []
        idx = c["d"].index
        for x in candidates(c["d15"], c["a15"], W, False):
            if x["L"] < M:
                continue
            ts, te = c["d15"].index[x["s"]], c["d15"].index[x["e"]]
            sh, eh = idx.searchsorted(ts.floor("h")), idx.searchsorted(te.floor("h"))
            if eh < len(idx):
                out.append({**x, "s": sh, "e": eh, "L15": x["L"], "L": x["L"] / 4})
        return out
    for W1, W15, M15, (fl, fh), mode in itertools.product([3.0], [2.0, 3.0, 4.0], [4, 6, 8], [(0.25, 0.75), (0.2, 0.8)],
                                                          ["fallback", "always15", "both"]):
        g = ("legV_15m", W1, W15, M15, fl, fh, mode)
        sc = []
        for c in charts:
            st, pk = leg[c["n"]]
            b = None
            if mode in ("fallback", "both"):
                b = select_leg([x for x in cache[(c["n"], W1, False)] if x["L"] >= 4], c["d"], c["dir"], st, pk, fl, fh, True, "latest")
            if mode == "always15" or (mode == "fallback" and b is None):
                b = select_leg(c15(c, W15, M15), c["d"], c["dir"], st, pk, fl, fh, True, "latest")
            if mode == "both":
                b2 = select_leg(c15(c, W15, M15), c["d"], c["dir"], st, pk, fl, fh, True, "latest")
                if b2 is not None and (b is None or b2["e"] > b["e"]):
                    b = b2
            sc.append(max(iou((b["lo"], b["hi"]), u) for u in c["user"]) if b else 0.0)
            c.setdefault("legpick", {})[g] = b
        score[g] = np.array(sc)
        grid.append(g)
    # --- ترکیبی: لگ ضربه‌ای از پایهٔ پرتاب (جعبهٔ شامل open کندل شکست) تا اوج؛ گره وسط آن، وگرنه خود پایه
    for W, M, gap, (fl, fh), kind, fb in itertools.product([2.0, 3.0], [3, 4], [0, 1], [(0.25, 0.75), (0.3, 0.8), (0.2, 0.7)],
                                                          ["counter", "box"], [True, False]):
        if kind == "box" and gap:
            continue
        g = ("impulse_" + kind, W, M, gap, fl, fh, "fallback_base" if fb else "no_fallback")
        sc = []
        for c in charts:
            base = select(cache[(c["n"], W, False)], M, 8, "contains_bo_open", len(c["d"]), c["bo_open"], c["level"])
            b = None
            if base:
                d, sign = c["d"], c["dir"]
                x_hi = d.high.values if sign == 1 else -d.low.values
                st = base["s"] + int(np.argmin((d.low.values if sign == 1 else -d.high.values)[base["s"]:base["e"] + 1]))
                pk = st + int(np.argmax(x_hi[st:]))
                if pk > base["e"]:
                    cands = leg_nodes(d, sign, gap, base["e"] + 1, pk) if kind == "counter" else \
                        [x for x in cache[(c["n"], W, False)] if x["L"] >= 2 and x["s"] > base["e"]]
                    b = select_leg(cands, d, sign, st, pk, fl, fh, True)
                if b is None and fb:
                    b = base
            sc.append(max(iou((b["lo"], b["hi"]), u) for u in c["user"]) if b else 0.0)
            c.setdefault("legpick", {})[g] = b
        score[g] = np.array(sc)
        grid.append(g)
    best = sorted(grid, key=lambda g: -score[g].mean())
    # --- leave-one-out
    loo = []
    for i, c in enumerate(charts):
        g = max(grid, key=lambda g: np.delete(score[g], i).mean())
        loo.append({"n": c["n"], "iou": score[g][i], "params": g})
    L = pd.DataFrame(loo)
    lines = ["# Learning your zone selection (26 charts, 1h, past only)", "",
             f"- code node (old rule) vs your zone: mean price-IoU {D.code_iou.mean():.2f}, "
             f">=0.5 on {(D.code_iou >= 0.5).mean() * 100:.0f}% of charts",
             f"- your zone contains the 4h breakout candle's OPEN: {D.contains_bo_open.mean() * 100:.0f}% of charts",
             f"- your zone contains the broken level (96-candle high/low): {D.contains_level.mean() * 100:.0f}%", "",
             "## Best rules (in-sample)", "", "| W (ATR1h) | body only | min candles | ends within h of chart end | pick | mean IoU | IoU>=0.5 |",
             "|---|---|---|---|---|---|---|"]
    for g in best[:12]:
        lines.append("| " + " | ".join(str(x) for x in g) + f" | {score[g].mean():.2f} | {(score[g] >= 0.5).mean() * 100:.0f}% |")
    lines += ["", "best leg rule: " + str(max([g for g in grid if str(g[0]).startswith('leg_')], key=lambda g: score[g].mean()))
              + f" mean IoU {max(score[g].mean() for g in grid if str(g[0]).startswith('leg_')):.2f}"]
    lines += ["", f"## Leave-one-out (honest): mean IoU {L.iou.mean():.2f}, IoU>=0.5 on {(L.iou >= 0.5).mean() * 100:.0f}% "
              f"(old code rule: {D.code_iou.mean():.2f} / {(D.code_iou >= 0.5).mean() * 100:.0f}%)", "",
              "| chart | IoU (LOO) | leg-rule IoU | your zone | model zone (best rule) | leg-rule zone |", "|---|---|---|---|---|---|"]
    gl = max([g for g in grid if str(g[0]).startswith(("leg_", "impulse_", "legV_"))], key=lambda g: score[g].mean())
    gb = best[0]
    picks = {}
    for c in charts:
        b = c["legpick"][gb] if str(gb[0]).startswith(("leg_", "impulse_", "legV_")) else \
            select(cache[(c["n"], gb[0], gb[1])], gb[2], gb[3], gb[4], len(c["d"]), c["bo_open"], c["level"])
        picks[c["n"]] = b
        bl = c["legpick"][gl]
        lz = f"{bl['lo']:.0f}-{bl['hi']:.0f}" if bl else "none"
        lines.append(f"| {c['n']} | {L.set_index('n').iou[c['n']]:.2f} | {score[gl][charts.index(c)]:.2f} | "
                     + ", ".join(f"{u[0]:.0f}-{u[1]:.0f}" for u in c["user"])
                     + (f" | {b['lo']:.0f}-{b['hi']:.0f} ({b['L']} candles, {c['d'].index[b['s']]:%m-%d %H:%M}"
                        f"→{c['d'].index[b['e']]:%H:%M})" if b else " | none") + f" | {lz} |")
    md = "\n".join(lines)
    (OUT / "learn_zones.md").write_text(md)
    json.dump({str(n): {"lo": b["lo"], "hi": b["hi"], "t_from": str(charts[[c["n"] for c in charts].index(n)]["d"].index[b["s"]]),
                        "t_to": str(charts[[c["n"] for c in charts].index(n)]["d"].index[b["e"]])} for n, b in picks.items() if b},
              open(OUT / "learn_zones_picks.json", "w"), indent=1)
    print(md)


if __name__ == "__main__":
    main()
