"""گره‌های روزانه با کمک خط تبدیل ایچیموکو 108 (میانهٔ سقف و کف ۱۰۸ روزه).

خط M = (بالاترین سقف ۱۰۸ روز + پایین‌ترین کف ۱۰۸ روز) / 2 — همان خط آبی Ichimoku 108 26 5 2 در تریدینگ‌ویو.
رویداد صعودی = سقف ۱۰۸ روزهٔ تازه (خط به خاطر سقف تازه بالا می‌رود)؛ رویداد نزولی = کف ۱۰۸ روزهٔ تازه.
مکث = فاصلهٔ ≥ GAP_MIN روزه بین دو رویداد هم‌جهت پشت سر هم، بدون رویداد مخالف در میانه (خط در این فاصله صاف است).
گره = پایهٔ قیمت در آن مکث که حرکت از آن ادامه یافته: پنجرهٔ ≥ MIN_LEN کندل با ارتفاع ≤ MAX_H_ATR×ATR،
که قیمت بعد از آن ظرف DEP_BARS روز ≥ DEP_ATR×ATR از لبه‌اش دور شده و تا رویداد بعدی به آن برنگشته؛
از بین پنجره‌های معتبر، دیرترین (نزدیک‌ترین به ادامهٔ حرکت) و در صورت تساوی بلندترین.

ارزیابی بدون برچسب: اولین بازگشت قیمت به لبهٔ نزدیک گره بعد از رویداد بعدی؛ ورود در لبهٔ نزدیک، استاپ در لبهٔ دور،
هدف ۱ به ۱ (کندل روزانه، اگر هر دو در یک روز = باخت). مقایسه با: همان جعبه‌ها در سطح قیمتی تصادفی (placebo)
و گره‌های روش زیگزاگ (ml.daily_nodes).
python -m ml.ichi_nodes [--local]
"""
import json
import sys
from datetime import datetime, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from .daily_nodes import AGG, OUT, atr, candles, legs_from, nodes_in, style, zigzag, MIN_LEG_ATR, MIN_DAYS  # noqa: E402

N, GAP_MIN, MIN_LEN, MAX_H_ATR, DEP_BARS, DEP_ATR = 108, 5, 3, 3.0, 3, 1.5
_H1 = {}
SYMS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT"]


def load(sym):
    p = OUT / "coin" / f"{sym}_1h.csv.gz"
    if "--local" in sys.argv and p.exists():
        h1 = pd.read_csv(p, index_col=0, parse_dates=True)
    else:
        from .history import btc_hourly
        h1 = btc_hourly(datetime(2018, 1, 1, tzinfo=timezone.utc), "1h", sym)
    d = h1.resample("1D").agg(AGG).dropna()
    if d.index[-1] + pd.Timedelta("1D") > h1.index[-1] + pd.Timedelta("1h"):
        d = d.iloc[:-1]
    _H1["cur"] = h1
    return d


def find_nodes(d, a):
    H, L, A = d.high.values, d.low.values, a.values
    HH = d.high.rolling(N).max().values
    LL = d.low.rolling(N).min().values
    n = len(d)
    up = np.zeros(n, bool)
    dn = np.zeros(n, bool)
    up[N:] = H[N:] > HH[N - 1:-1]
    dn[N:] = L[N:] < LL[N - 1:-1]
    out = []
    for sign, ev, opp in ((1, up, dn), (-1, dn, up)):
        idx = np.flatnonzero(ev)
        for e1, e2 in zip(idx[:-1], idx[1:]):
            if e2 - e1 < GAP_MIN or opp[e1 + 1:e2].any():
                continue
            best = None
            for j in range(e2 - 1, e1, -1):
                for i in range(j - MIN_LEN + 1, e1, -1):
                    lo, hi = L[i:j + 1].min(), H[i:j + 1].max()
                    if hi - lo > MAX_H_ATR * A[j]:
                        break
                    edge_far = hi if sign == 1 else lo
                    k1 = min(n - 1, j + DEP_BARS)
                    seg = H[j + 1:k1 + 1] if sign == 1 else L[j + 1:k1 + 1]
                    hit = np.flatnonzero(sign * (seg - edge_far) >= DEP_ATR * A[j])
                    if not len(hit):
                        continue
                    kd = j + 1 + hit[0]
                    near = hi if sign == 1 else lo
                    back = (L[kd + 1:e2 + 1] <= near).any() if sign == 1 else (H[kd + 1:e2 + 1] >= near).any()
                    if back:
                        continue
                    if best is None or i < best[0]:
                        best = (i, j, lo, hi)
                if best is not None:
                    break
            if best:
                i, j, lo, hi = best
                out.append({"dir": sign, "i": int(i), "j": int(j), "lo": float(lo), "hi": float(hi),
                            "e1": int(e1), "e2": int(e2)})
    return sorted(out, key=lambda x: x["i"]), up, dn


def outcome(d, start, sign, lo, hi, limit=365):
    """اولین برخورد به لبهٔ نزدیک بعد از روز start (روی کندل 1h)؛ +1 اگر ۱R در جهت گره قبل از استاپ،
    -1 اگر استاپ (هر دو در یک ساعت = باخت)، 0 اگر برخورد نشد."""
    h = _H1["cur"]
    t0 = d.index[start] + pd.Timedelta("1D")
    x = h.loc[t0:t0 + pd.Timedelta(days=limit)]
    H, L = x.high.values, x.low.values
    E, S = (hi, lo) if sign == 1 else (lo, hi)
    R = abs(E - S)
    T = E + sign * R
    k = 0
    end = len(x)
    while k < end:
        touched = L[k] <= E if sign == 1 else H[k] >= E
        if touched:
            break
        k += 1
    if k >= end:
        return 0
    H, L = h.high.values, h.low.values
    k = h.index.get_loc(x.index[k])
    for m in range(k, len(h)):
        hit_s = L[m] <= S if sign == 1 else H[m] >= S
        hit_t = H[m] >= T if sign == 1 else L[m] <= T
        if hit_s:
            return -1
        if hit_t and m > k:
            return 1
    return 0


def zz_nodes(d, a):
    out = []
    for s, e, sign in legs_from(d, zigzag(d, a)):
        size = abs((d.high.iat[e] - d.low.iat[s]) if sign == 1 else (d.high.iat[s] - d.low.iat[e]))
        if size < MIN_LEG_ATR * a.iat[s] or e - s < MIN_DAYS:
            continue
        nds, _, _ = nodes_in(d, a, s, e, sign)
        for nd in nds:
            out.append({"dir": sign, "i": nd["i"], "j": nd["j"], "lo": nd["lo"], "hi": nd["hi"], "e2": e})
    return out


def score(d, nodes, rng=None):
    res = []
    for nd in nodes:
        lo, hi = nd["lo"], nd["hi"]
        if rng is not None:
            c = d.close.iat[nd["e2"]]
            near = hi if nd["dir"] == 1 else lo
            dist = abs(c - near) * rng.uniform(0.5, 1.5)
            new_near = c - nd["dir"] * dist
            lo, hi = lo + new_near - near, hi + new_near - near
        res.append(outcome(d, nd["e2"], nd["dir"], lo, hi))
    r = np.array(res)
    t = r[r != 0]
    return len(r), len(t), (t > 0).mean() if len(t) else np.nan, t.mean() if len(t) else np.nan


def main():
    rng = np.random.default_rng(7)
    lines = ["# Daily nodes with the Ichimoku 108 conversion line\n",
             f"Line = (108-day high + 108-day low)/2. Up event = new 108-day high; down event = new 108-day low.",
             f"Pause = >= {GAP_MIN} days between two same-direction events with no opposite event (the line is flat).",
             f"Node = latest base in the pause: >= {MIN_LEN} candles, height <= {MAX_H_ATR} ATR, price left it by "
             f">= {DEP_ATR} ATR within {DEP_BARS} days and did not come back before the next event.\n",
             "Check without labels: first return to the node's near edge after the leg resumed; entry at near edge, "
             "stop at far edge, target 1:1 (simulated on 1h bars, same hour = loss). Placebo = same boxes moved to a random price "
             "level (±25%), 20 repeats.\n",
             "| coin | share of days line is flat | method | nodes | returned | win 1:1 | avg R |", "|---|---|---|---|---|---|---|"]
    allkey = {}
    pdf = PdfPages(OUT / "ichi_nodes.pdf")
    for sym in SYMS:
        d = load(sym)
        a = atr(d)
        M = (d.high.rolling(N).max() + d.low.rolling(N).min()) / 2
        flat = (M.diff() == 0)[N:].mean()
        nodes, up, dn = find_nodes(d, a)
        zz = zz_nodes(d, a)
        for name, nd in (("ichimoku-108 pause", nodes), ("zigzag (previous)", zz)):
            n, k, w, r = score(d, nd)
            lines.append(f"| {sym[:-4]} | {flat:.0%} | {name} | {n} | {k} | {w:.0%} | {r:+.2f} |")
        P = [score(d, nodes, rng) for _ in range(20)]
        lines.append(f"| {sym[:-4]} |  | placebo (random level, same side) | {P[0][0]} | {np.mean([p[1] for p in P]):.0f} | "
                     f"{np.nanmean([p[2] for p in P]):.0%} | {np.nanmean([p[3] for p in P]):+.2f} |")
        t = d.index
        allkey[sym] = [{"node": f"N{q + 1}", "dir": "up" if x["dir"] == 1 else "down", "from": str(t[x["i"]].date()),
                        "to": str(t[x["j"]].date()), "lo": x["lo"], "hi": x["hi"],
                        "pause_from": str(t[x["e1"]].date()), "resumed": str(t[x["e2"]].date())}
                       for q, x in enumerate(nodes)]
        # چارت: هر نیم سال یک صفحه، با خط 108
        for y0 in pd.date_range(t[N].normalize().replace(day=1), t[-1], freq="6MS"):
            y1 = y0 + pd.DateOffset(months=6)
            x = d.loc[y0:y1]
            if len(x) < 20:
                continue
            fig, ax = plt.subplots(figsize=(16.5, 8.3))
            candles(ax, x, 0.7)
            ax.plot(M.loc[y0:y1].index, M.loc[y0:y1].values, color="#2962FF", lw=1.4)
            for q, nd in enumerate(nodes):
                if y0 <= t[nd["j"]] <= y1 or y0 <= t[nd["i"]] <= y1:
                    x0, x1 = t[nd["i"]] - pd.Timedelta("12h"), t[nd["j"]] + pd.Timedelta("12h")
                    ax.add_patch(Rectangle((x0, nd["lo"]), x1 - x0, nd["hi"] - nd["lo"],
                                           color="gold" if nd["dir"] == 1 else "orchid", alpha=.6, zorder=3))
                    ax.annotate(f"N{q + 1}{'↑' if nd['dir'] == 1 else '↓'}", (x0, nd["hi"]), fontsize=8,
                                xytext=(0, 3), textcoords="offset points", color="black")
            ev = x.index
            ax.scatter(ev[up[t.get_indexer(ev)]], x.high[up[t.get_indexer(ev)]] * 1.01, marker="^", s=8, color="green")
            ax.scatter(ev[dn[t.get_indexer(ev)]], x.low[dn[t.get_indexer(ev)]] * 0.99, marker="v", s=8, color="red")
            ax.set_xlim(y0, y1)
            ax.set_ylim(x.low.min() * .95, x.high.max() * 1.04)
            style(ax, f"{sym} daily {y0.date()}..{(y1 - pd.Timedelta('1D')).date()} | blue = Ichimoku 108 line | "
                      "green/red marks = new 108-day high/low | gold = node (up), pink = node (down)")
            fig.tight_layout()
            pdf.savefig(fig)
            plt.close(fig)
        print(sym, len(nodes), "nodes")
    pdf.close()
    (OUT / "ichi_nodes.md").write_text("\n".join(lines) + "\n")
    (OUT / "ichi_nodes.json").write_text(json.dumps(allkey, indent=1))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
