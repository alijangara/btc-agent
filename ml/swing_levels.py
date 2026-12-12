"""خطوط افقی روی قله‌ها و دره‌ها: سطح‌هایی که چند قله و دره (چه سقف چه کف) تقریباً روی یک قیمت افتاده‌اند.
1) قله/دره = نقطه‌ای که در N روز قبل و بعد بالاترین سقف / پایین‌ترین کف است (فراکتال).
2) برای هر قیمت کاندید، قله‌ها و دره‌هایی که در فاصلهٔ TOL (درصد) از آن هستند شمرده می‌شوند.
3) سطح‌ها به‌ترتیب بیشترین برخورد انتخاب می‌شوند، با حداقل فاصلهٔ GAP درصد از هم.
python -m ml.swing_levels BTCUSDT 2023-10-01 [N TOL GAP MINTOUCH]
"""
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from .daily_nodes import OUT, candles
from .bt_strategy import load
from .daily_nodes import atr, zigzag, legs_from, price


def pivots(d, n):
    H, L = d.high.values, d.low.values
    out = []
    for i in range(len(d)):
        a, b = max(0, i - n), min(len(d), i + n + 1)
        if H[i] == H[a:b].max():
            out.append((i, H[i], 1))
        if L[i] == L[a:b].min():
            out.append((i, L[i], -1))
    return out


def pivots_close(d, n):
    C = d.close.values
    out = []
    for i in range(len(d)):
        a, b = max(0, i - n), min(len(d), i + n + 1)
        if C[i] == C[a:b].max():
            out.append((i, C[i], 1))
        if C[i] == C[a:b].min():
            out.append((i, C[i], -1))
    return out


def levels(piv, tol, gap, mintouch):
    px = np.array([p for _, p, _ in piv])
    cands = []
    for c in px:
        m = np.abs(px / c - 1) <= tol
        kinds = {k for (_, _, k), ok in zip(piv, m) if ok}
        cands.append((m.sum() + (1 if len(kinds) == 2 else 0), float(np.median(px[m])), m.sum(), len(kinds) == 2))
    cands.sort(key=lambda x: -x[0])
    chosen = []
    for score, lv, n, both in cands:
        if n < mintouch:
            break
        if all(abs(lv / c - 1) > gap for c, _, _ in chosen):
            chosen.append((lv, n, both))
    return sorted(chosen, key=lambda x: -x[0])


MERGE = 0.382  # برگشتی کمتر از ۳۸٪ لگ (لگاریتمی) جزو همان لگ است


def legs(d):
    pts = [(i, t, np.log(price(d, (i, t)))) for i, t in zigzag(d, atr(d))]
    changed = True
    while changed:
        changed = False
        for k in range(len(pts) - 3):
            (_, _, p0), (_, _, p1), (_, _, p2), (_, _, p3) = pts[k:k + 4]
            sign = 1 if p1 > p0 else -1
            if abs(p1 - p2) < MERGE * abs(p1 - p0) and sign * (p3 - p1) > 0:
                del pts[k + 1:k + 3]
                changed = True
                break
    return [(pts[k][0], pts[k + 1][0], 1 if pts[k + 1][2] > pts[k][2] else -1) for k in range(len(pts) - 1)]


def fmt(p):
    return f"{p:,.1f}" if p >= 100 else f"{p:.{max(2, 4 - int(np.floor(np.log10(p))) - 1)}f}"


def main():
    sym, start = sys.argv[1], sys.argv[2]
    args = [x for x in sys.argv if not x.startswith("--")]
    n, tol, gap, mt = [float(x) for x in (args[3:7] + ["10", "0.02", "0.08", "3"][len(args[3:7]):])]
    hall, dall = load(sym)
    i0 = dall.index.searchsorted(pd.Timestamp(start, tz="UTC"))
    lg = [(a - i0, b - i0, s) for a, b, s in legs(dall) if b > i0]
    d = dall.iloc[i0:]
    piv = pivots(d, int(n))
    lv = levels(piv, tol, gap, int(mt))
    line = "--line" in sys.argv
    # نمودار خطی (قیمت بسته‌شدن) فقط برای نمایش است؛ خطوط همان خطوط قبلی (از سقف و کف کندل‌ها) هستند
    fig, ax = plt.subplots(figsize=(18, 8.5))
    t = d.index
    if line:
        ax.plot(t, d.close.values, color="#2962ff", lw=1.8)
        for p, c, both in lv:
            ax.axhline(p, color="#00897b", lw=2.2)
            ax.text(t[-1] + pd.Timedelta("3D"), p, f" {fmt(p)}", va="center", fontsize=10, color="#00695c",
                    fontweight="bold")
            if "--atr" in sys.argv:  # خطوط ±۱ ATR تایم ۱ ساعته (کاربر)، که با ATR هر روز جابه‌جا می‌شوند
                ah = atr(hall)
                A = ah.resample("1D").mean().reindex(t, method="ffill").values  # میانگین ATR ساعتیِ هر روز
                for sg in (1, -1):
                    ax.plot(t, p + sg * A, color="#ef6c00", lw=1.2, alpha=.9)
        ax.set_xlim(t[0], t[-1] + pd.Timedelta("75D"))
        if "--atr" in sys.argv:
            ax.set_title(f"{sym} 1D close  {start} → {t[-1].date()} | teal = peak/trough lines | "
                         "orange = ±1 ATR of the 1h chart (daily average, changes day by day)", fontsize=12)
        else:
            ax.set_title(f"{sym} 1D close  {start} → {t[-1].date()} | horizontal lines through peaks and troughs",
                         fontsize=12)
        ax.grid(alpha=.25)
        ax.yaxis.tick_right()
        fig.tight_layout()
        f = OUT / f"levels_{sym[:-4].lower()}_line{'_atr' if '--atr' in sys.argv else ''}.png"
        fig.savefig(f, dpi=110)
        import json
        b = ax.get_position()
        (OUT / f"levels_{sym[:-4].lower()}_line_meta.json").write_text(json.dumps(
            {"xlim": list(ax.get_xlim()), "ylim": list(ax.get_ylim()), "pos": [b.x0, b.y0, b.x1, b.y1],
             "levels": [p for p, _, _ in lv]}))
        print(f)
        for p, c, both in lv:
            print(f"{fmt(p)}  touches={c}")
        return
    candles(ax, d, 0.7)
    for i, p, k in piv:
        ax.plot(t[i], p, marker="v" if k == 1 else "^", color="#d62728" if k == 1 else "#2ca02c", ms=5,
                ls="none", alpha=.7)
    for a, b, sg in lg:
        pa = price(dall, (a + i0, -sg)); pb = price(dall, (b + i0, sg))
        xa = t[max(a, 0)]
        if a < 0:  # لگ از قبل از بازه شروع شده: از ابتدای نمودار
            pa = pa + (pb - pa) * (-a) / (b - a)
        ax.plot([xa, t[b]], [pa, pb], color="#1565c0" if sg == 1 else "#c62828", lw=2.4, alpha=.75, zorder=3)
        ax.text(t[b], pb, f" {(pb / price(dall, (a + i0, -sg)) - 1):+.0%}", fontsize=8,
                color="#1565c0" if sg == 1 else "#c62828", va="bottom" if sg == 1 else "top", fontweight="bold")
    for p, c, both in lv:
        ax.axhline(p, color="#00897b", lw=2.2)
        ax.text(t[-1] + pd.Timedelta("3D"), p, f" {fmt(p)}  ({c} touches)", va="center", fontsize=9, color="#00695c")
    import os
    for u in [float(x) for x in os.environ.get("USER_LINES", "").split(",") if x]:
        ax.axhline(u, color="#555", lw=1.2, ls="--")
        ax.text(t[0], u, f" your line {u:,.0f}", va="bottom", fontsize=8, color="#444")
    if "--cross" in sys.argv:
        A = atr(dall).iloc[i0:].values
        boxes = []
        for a, b, sg in lg:
            a0 = max(a, 0)
            pa = price(dall, (a + i0, -sg)); pb = price(dall, (b + i0, sg))
            for p, c, both in lv:
                lo_, hi_ = min(pa, pb), max(pa, pb)
                if not (lo_ * (1 - tol) <= p <= hi_ * (1 + tol)):
                    continue
                # زمان برخورد روی خط لگ (لگاریتمی، مثل محاسبهٔ درصد)
                f = 0.5 if pa == pb else np.clip((np.log(p) - np.log(pa)) / (np.log(pb) - np.log(pa)), 0, 1)
                tc = int(round(a + f * (b - a)))
                tc = min(max(tc, a0), b)
                # کندل‌های پشت سر هم داخل لگ که سطح را لمس کرده‌اند، نزدیک‌ترین به نقطهٔ برخورد
                hit = [k for k in range(a0, b + 1) if d.low.iat[k] <= p <= d.high.iat[k]]
                if not hit:
                    hit = [tc]
                k0 = min(hit, key=lambda k: abs(k - tc))
                i1 = i2 = k0
                while i1 - 1 in hit:
                    i1 -= 1
                while i2 + 1 in hit:
                    i2 += 1
                boxes.append([p, i1, i2, min(0.5 * A[k0], 0.03 * p)])  # ارتفاع: نصف ATR، حداکثر ۳٪
        # حداقل عرض ۵ روز؛ جعبه‌های هم‌سطح که روی هم می‌افتند (پایان یک لگ و شروع لگ بعد) یکی می‌شوند
        boxes = sorted([[p, min(i1, (i1 + i2) // 2 - 2), max(i2, (i1 + i2) // 2 + 2), h] for p, i1, i2, h in boxes])
        merged = []
        for bx in boxes:
            if merged and merged[-1][0] == bx[0] and bx[1] <= merged[-1][2] + 1:
                merged[-1][2] = max(merged[-1][2], bx[2]); merged[-1][3] = max(merged[-1][3], bx[3])
            else:
                merged.append(bx)
        for p, i1, i2, h in merged:
            i1, i2 = max(i1, 0), min(i2, len(t) - 1)
            ax.add_patch(plt.Rectangle((mdates.date2num(t[i1] - pd.Timedelta("12h")), p - h), i2 - i1 + 1, 2 * h,
                                       fill=True, fc="#ffb300", alpha=.35, ec="#e65100", lw=2, zorder=4))
        nbox = len(merged)
        print(nbox, "boxes")
    ax.set_xlim(t[0], t[-1] + pd.Timedelta("75D"))
    ax.set_title(f"{sym} 1D  {start} → {t[-1].date()} | green = lines through peaks (▼) and troughs (▲) | blue/red = up/down legs | "
                 f"pivot window {int(n)}d, tolerance {tol:.1%}", fontsize=11)
    ax.grid(alpha=.25)
    ax.yaxis.tick_right()
    fig.tight_layout()
    f = OUT / f"levels_{sym[:-4].lower()}{'_x' if '--cross' in sys.argv else ''}.png"
    if "--cross" in sys.argv:
        ax.set_title(ax.get_title() + " | orange boxes = leg crosses a line", fontsize=10)
    fig.savefig(f, dpi=110)
    print(f)
    for p, c, both in lv:
        print(f"{fmt(p)}  touches={c}  highs+lows={both}")


if __name__ == "__main__":
    main()
