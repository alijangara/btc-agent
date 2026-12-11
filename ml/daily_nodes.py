"""لگ‌های حرکتی روزانه و گره‌های معاملاتی داخل آن‌ها — پیشنهاد مدل برای اصلاح توسط کاربر.

لگ: زیگزاگ روزانه با برگشت ≥ ZZ_K×ATR14؛ دو لگ هم‌جهت که پولبک بینشان < MERGE_RETR لگ قبلی است
و لگ بعدی سقف/کف قبلی را می‌شکند یکی می‌شوند. لگ معتبر: اندازه ≥ MIN_LEG_ATR×ATR و ≥ MIN_DAYS روز.
گره: رشته‌ای از ≥2 کندل روزانهٔ «غیر ایمپالس» داخل لگ (ایمپالس = بدنه در جهت لگ ≥ IMP_ATR×ATR)،
که بالای ۱۰٪ ابتدایی لگ است، ارتفاعش ≤ MAX_NODE_FRAC اندازهٔ لگ است و قیمت بعد از آن دست‌کم
یک برابر ارتفاع گره در جهت لگ ادامه داده.
خروجی: data/ml/dnodes_<coin>.pdf (صفحهٔ مرور سالانه + یک صفحه برای هر لگ: روزانه و 4h) و dnodes_<coin>.json
python -m ml.daily_nodes [BTCUSDT]
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "data" / "ml"
AGG = {"open": "first", "high": "max", "low": "min", "close": "last"}
ZZ_K, MERGE_RETR, MIN_LEG_ATR, MIN_DAYS = 3.0, 0.5, 6.0, 3
IMP_ATR, MAX_NODE_FRAC, MIN_NODE = 0.7, 0.35, 2
DEP_BARS, DEP_ATR = 3, 1.5


def atr(d, n=14):
    pc = d.close.shift()
    tr = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1)
    return tr.rolling(n, min_periods=5).mean().bfill()


def zigzag(d, a):
    H, L, A, n = d.high.values, d.low.values, a.values, len(d)
    piv, trend, hi, lo = [], 0, 0, 0
    for i in range(n):
        if trend == 0:
            if H[i] > H[hi]:
                hi = i
            if L[i] < L[lo]:
                lo = i
            if H[i] - L[lo] >= ZZ_K * A[i] and lo < i:
                piv.append((lo, -1)); trend, hi = 1, i
            elif H[hi] - L[i] >= ZZ_K * A[i] and hi < i:
                piv.append((hi, 1)); trend, lo = -1, i
        elif trend == 1:
            if H[i] >= H[hi]:
                hi = i
            elif H[hi] - L[i] >= ZZ_K * A[hi]:
                piv.append((hi, 1)); trend, lo = -1, i
        else:
            if L[i] <= L[lo]:
                lo = i
            elif H[i] - L[lo] >= ZZ_K * A[lo]:
                piv.append((lo, -1)); trend, hi = 1, i
    piv.append((hi, 1) if trend == 1 else (lo, -1))
    return piv


def price(d, p):
    i, t = p
    return d.high.iat[i] if t == 1 else d.low.iat[i]


def legs_from(d, piv):
    pts = [(i, t, price(d, (i, t))) for i, t in piv]
    changed = True
    while changed:
        changed = False
        for k in range(len(pts) - 3):
            (_, _, p0), (_, _, p1), (_, _, p2), (_, t3, p3) = pts[k:k + 4]
            sign = 1 if p1 > p0 else -1
            if abs(p1 - p2) < MERGE_RETR * abs(p1 - p0) and sign * (p3 - p1) > 0:
                del pts[k + 1:k + 3]
                changed = True
                break
    return [(pts[k][0], pts[k + 1][0], 1 if pts[k + 1][2] > pts[k][2] else -1) for k in range(len(pts) - 1)]


def nodes_in(d, a, s, e, sign):
    O, H, L, C = d.open.values, d.high.values, d.low.values, d.close.values
    p0 = L[s] if sign == 1 else H[s]
    p1 = H[e] if sign == 1 else L[e]
    size = abs(p1 - p0)
    imp = [sign * (C[i] - O[i]) >= IMP_ATR * a.iat[i] for i in range(len(d))]
    runs, i = [], s + 1
    while i < e:
        if imp[i]:
            i += 1
            continue
        j = i
        while j + 1 < e and not imp[j + 1]:
            j += 1
        runs.append((i, j))
        i = j + 1
    merged = []
    for r in runs:
        if merged and r[0] - merged[-1][1] == 2:
            i0 = merged[-1][0]
            if H[i0:r[1] + 1].max() - L[i0:r[1] + 1].min() <= MAX_NODE_FRAC * size:
                merged[-1] = (i0, r[1])
                continue
        merged.append(r)
    runs = merged
    out = []
    for i, j in runs:
        if j - i + 1 < MIN_NODE:
            continue
        lo, hi = L[i:j + 1].min(), H[i:j + 1].max()
        if hi - lo > MAX_NODE_FRAC * size:
            continue
        near = lo if sign == 1 else hi
        if sign * (near - p0) < 0.10 * size:
            continue
        if sign * (p1 - (hi if sign == 1 else lo)) < (hi - lo):
            continue
        k1 = min(e, j + DEP_BARS)
        far = H[j + 1:k1 + 1].max() if sign == 1 else L[j + 1:k1 + 1].min()
        dep = sign * (far - (hi if sign == 1 else lo)) / a.iat[j]
        if dep < DEP_ATR:
            continue
        out.append({"i": i, "j": j, "lo": float(lo), "hi": float(hi), "dep_atr": round(float(dep), 1)})
    return out, float(p0), float(p1)


def first_touch(d, nd, sign, limit=150):
    lo, hi = nd["lo"], nd["hi"]
    for k in range(nd["j"] + 2, min(len(d), nd["j"] + limit)):
        if d.low.iat[k] <= hi and d.high.iat[k] >= lo:
            return k
    return min(len(d) - 1, nd["j"] + limit)


def candles(ax, x, w):
    up = x.close >= x.open
    for col, m in (("#26a69a", up), ("#ef5350", ~up)):
        ax.vlines(x.index[m], x.low[m], x.high[m], color=col, lw=0.6)
        ax.bar(x.index[m], (x.close - x.open)[m].abs().clip(lower=x.close.mean() * 1e-5), w,
               bottom=np.minimum(x.open, x.close)[m], color=col)


def style(ax, title):
    ax.set_title(title, fontsize=9)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=14))
    ax.yaxis.tick_right()
    ax.tick_params(labelsize=6)
    ax.grid(alpha=.2)
    for lab in ax.get_xticklabels():
        lab.set_rotation(25)
        lab.set_ha("right")


def draw_leg(ax, d, L, a, b, labels=True, ext=True):
    t = d.index
    ax.plot([t[L["s"]], t[L["e"]]], [L["p0"], L["p1"]], color="royalblue" if L["dir"] == 1 else "darkorange",
            lw=2.2, alpha=.75, zorder=4)
    if labels:
        ax.annotate(f"L{L['id']}", (t[L["e"]], L["p1"]), fontsize=8, fontweight="bold",
                    xytext=(4, 6 * L["dir"]), textcoords="offset points", color="navy")
    for nd in L["nodes"]:
        x0, x1 = t[nd["i"]] - pd.Timedelta("12h"), t[nd["j"]] + pd.Timedelta("12h")
        ax.add_patch(Rectangle((x0, nd["lo"]), x1 - x0, nd["hi"] - nd["lo"], color="gold", alpha=.55, zorder=3))
        if ext:
            xe = min(t[nd["touch"]], b)
            if xe > x1:
                ax.add_patch(Rectangle((x1, nd["lo"]), xe - x1, nd["hi"] - nd["lo"], fill=False,
                                       ec="goldenrod", ls="--", lw=.7, zorder=3))
        if labels:
            ax.annotate(nd["name"], (x0, nd["hi"] if L["dir"] == -1 else nd["lo"]), fontsize=7, color="saddlebrown",
                        xytext=(-2, 4 if L["dir"] == -1 else -10), textcoords="offset points", ha="right")


def main():
    sym = sys.argv[1] if len(sys.argv) > 1 else "BTCUSDT"
    local = OUT / "coin" / f"{sym}_1h.csv.gz"
    if "--local" in sys.argv and local.exists():
        h1 = pd.read_csv(local, index_col=0, parse_dates=True)
    else:
        from .history import btc_hourly
        h1 = btc_hourly(datetime(2018, 1, 1, tzinfo=timezone.utc), "1h", sym)
    d = h1.resample("1D").agg(AGG).dropna()
    h4 = h1.resample("4h").agg(AGG).dropna()
    d = d.iloc[:-1] if d.index[-1] + pd.Timedelta("1D") > h1.index[-1] + pd.Timedelta("1h") else d
    a = atr(d)
    legs = []
    for s, e, sign in legs_from(d, zigzag(d, a)):
        size = abs((d.high.iat[e] - d.low.iat[s]) if sign == 1 else (d.high.iat[s] - d.low.iat[e]))
        if size < MIN_LEG_ATR * a.iat[s] or e - s < MIN_DAYS:
            continue
        nds, p0, p1 = nodes_in(d, a, s, e, sign)
        L = {"id": len(legs) + 1, "s": s, "e": e, "dir": sign, "p0": p0, "p1": p1, "nodes": nds,
             "size_atr": round(size / a.iat[s], 1)}
        for k, nd in enumerate(nds):
            nd["name"] = f"L{L['id']}-N{k + 1}"
            nd["touch"] = first_touch(d, nd, sign)
        legs.append(L)

    coin = sym[:-4].lower()
    t = d.index
    key = [{"leg": f"L{L['id']}", "dir": "up" if L["dir"] == 1 else "down", "start": str(t[L["s"]].date()),
            "end": str(t[L["e"]].date()), "p0": L["p0"], "p1": L["p1"], "size_atr": L["size_atr"],
            "nodes": [{"node": nd["name"], "from": str(t[nd["i"]].date()), "to": str(t[nd["j"]].date()),
                       "lo": nd["lo"], "hi": nd["hi"], "departure_atr": nd["dep_atr"],
                       "first_return": str(t[nd["touch"]].date())} for nd in L["nodes"]]} for L in legs]
    (OUT / f"dnodes_{coin}.json").write_text(json.dumps(key, indent=1))

    with PdfPages(OUT / f"dnodes_{coin}.pdf") as pdf:
        fig, ax = plt.subplots(figsize=(11.7, 8.3))
        ax.axis("off")
        nn = sum(len(L["nodes"]) for L in legs)
        txt = (f"{sym} daily — model's legs and nodes ({len(legs)} legs, {nn} nodes)\n\n"
               f"Leg: daily zigzag, reversal >= {ZZ_K} ATR14; legs merged when the pullback < {MERGE_RETR:.0%}\n"
               f"of the prior leg and the next leg makes a new extreme; leg >= {MIN_LEG_ATR} ATR and >= {MIN_DAYS} days.\n"
               f"Node: >= {MIN_NODE} consecutive daily candles with no impulse candle (impulse = body in leg direction\n"
               f">= {IMP_ATR} ATR), above the first 10% of the leg, height <= {MAX_NODE_FRAC:.0%} of the leg,\n"
               f"price continued at least one node-height beyond it, and price left the node fast\n"
               f"(within {DEP_BARS} days it went >= {DEP_ATR} ATR beyond the node edge).\n\n"
               "Blue line = up leg, orange line = down leg. Gold box = node. Dashed box = node carried\n"
               "forward until price first returns to it.\n\n"
               "Pages 2+: one page per year (overview, to spot missed legs).\n"
               "Then one page per leg: daily with context (top) and 4h of the leg (bottom).\n"
               "Please mark: wrong/missing legs, wrong/missing nodes, correct box edges.")
        ax.text(0.03, 0.95, txt, va="top", fontsize=11, family="monospace")
        pdf.savefig(fig); plt.close(fig)

        for yr in sorted(set(t.year)):
            a0, b0 = pd.Timestamp(f"{yr}-01-01", tz="UTC"), pd.Timestamp(f"{yr + 1}-01-01", tz="UTC")
            x = d.loc[a0:b0]
            if len(x) < 20:
                continue
            fig, ax = plt.subplots(figsize=(16.5, 8.3))
            candles(ax, x, 0.7)
            for L in legs:
                if t[L["e"]] >= a0 and t[L["s"]] < b0:
                    draw_leg(ax, d, L, a0, b0, ext=False)
            ax.set_xlim(a0 - pd.Timedelta("2D"), min(b0, t[-1] + pd.Timedelta("3D")))
            ax.set_ylim(x.low.min() * .97, x.high.max() * 1.03)
            style(ax, f"{sym} daily {yr} — overview")
            fig.tight_layout(); pdf.savefig(fig); plt.close(fig)

        for L in legs:
            s, e = L["s"], L["e"]
            a0, b0 = t[max(0, s - 45)], t[min(len(t) - 1, e + 45)]
            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11.7, 16.5), gridspec_kw={"height_ratios": [1, 1]})
            x = d.loc[a0:b0]
            candles(ax1, x, 0.7)
            for M in legs:
                if M is not L and t[M["e"]] >= a0 and t[M["s"]] <= b0:
                    draw_leg(ax1, d, M, a0, b0, labels=False, ext=False)
            draw_leg(ax1, d, L, a0, b0)
            ax1.set_ylim(x.low.min() * .97, x.high.max() * 1.03)
            ax1.set_xlim(a0 - pd.Timedelta("1D"), b0 + pd.Timedelta("1D"))
            names = ", ".join(f"{n['name']} {t[n['i']].date()}..{t[n['j']].date()}" for n in L["nodes"]) or "no node"
            style(ax1, f"{sym} daily | L{L['id']} {'UP' if L['dir'] == 1 else 'DOWN'} {t[s].date()} -> {t[e].date()} "
                       f"({L['size_atr']} ATR) | {names}")
            c0, c1 = t[s] - pd.Timedelta("3D"), t[e] + pd.Timedelta("4D")
            y = h4.loc[c0:c1]
            candles(ax2, y, 0.11)
            for nd in L["nodes"]:
                x0, x1 = t[nd["i"]], t[nd["j"]] + pd.Timedelta("1D")
                ax2.add_patch(Rectangle((x0, nd["lo"]), x1 - x0, nd["hi"] - nd["lo"], color="gold", alpha=.45, zorder=3))
                ax2.annotate(nd["name"], (x0, nd["hi"]), fontsize=7, color="saddlebrown",
                             xytext=(0, 3), textcoords="offset points")
            ax2.set_ylim(y.low.min() * .985, y.high.max() * 1.015)
            ax2.set_xlim(c0, c1)
            style(ax2, f"4h of L{L['id']}")
            fig.tight_layout(); pdf.savefig(fig); plt.close(fig)
    print(f"{sym}: {len(legs)} legs, {sum(len(L['nodes']) for L in legs)} nodes")


if __name__ == "__main__":
    main()
