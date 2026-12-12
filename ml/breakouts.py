"""شکست‌ها روی نمودار خطی + خطوط قله/دره (از بازبینی کاربر ۲۰۲۶-۱۲-۱۲: «عبور وسط یک حرکت بزرگ و یک‌طرفه که
قیمت از خط رد می‌شود و ادامه می‌دهد»؛ عبور تأییدنشده کادر نمی‌خورد).
رویداد = عبورهای قیمت بسته‌شدن از یک خط که کمتر از GAP روز با هم فاصله دارند (آخرین عبور = جهت رویداد).
شکست (دور ۲): (۱) بعد از آخرین عبور قیمت دست‌کم FOLLOW در همان جهت از خط دور شود پیش از بسته‌شدن آن‌سوی خط،
(۲) داخل لگی هم‌جهت با اندازهٔ دست‌کم LEGMIN، (۳) حرکت دور عبور (MOVE_W روز قبل تا بعد) دست‌کم MOVE.
در انتظار = شرط ۱ و ۳ برقرار، هنوز نه ادامه کافی و نه برگشت.
python -m ml.breakouts [start]
"""
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

from .bt_strategy import load  # noqa: E402
from .daily_nodes import OUT, price  # noqa: E402
from .swing_levels import fmt, legs, levels, pivots  # noqa: E402

GAP, FOLLOW, LEGMIN, MOVE, MOVE_W = 10, 0.05, 0.20, 0.40, 30  # دور ۲ بازبینی کاربر
SYMS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "ADAUSDT", "LINKUSDT", "SOLUSDT", "XRPUSDT"]


def breakouts(dall, i0, L):
    lg = legs(dall)
    cl = dall.close.values
    out = []
    for p in L:
        xs = [k for k in range(max(i0, 1), len(cl)) if np.sign(cl[k] - p) not in (0, np.sign(cl[k - 1] - p))]
        groups, g = [], []
        for k in xs:
            if g and k - g[-1] > GAP:
                groups.append(g); g = []
            g.append(k)
        if g:
            groups.append(g)
        for g in groups:
            k = g[-1]
            s = int(np.sign(cl[k] - p))
            ext, back = 0.0, False
            for j in range(k, len(cl)):
                if np.sign(cl[j] - p) == -s:
                    back = True
                    break
                ext = max(ext, s * (cl[j] / p - 1))
                if ext >= FOLLOW:
                    break
            lgc = [(a, b, sg) for a, b, sg in lg if a <= k <= b]
            if not lgc:
                continue
            a, b, sg = lgc[0]
            size = abs(price(dall, (b, sg)) / price(dall, (a, -sg)) - 1)
            if sg != s or size < LEGMIN:
                continue
            # حرکت بزرگ دور عبور: از دورترین نقطهٔ مخالف در MOVE_W روز قبل تا دورترین نقطه در MOVE_W روز بعد
            pre, post = dall.iloc[max(0, k - MOVE_W):k + 1], dall.iloc[k:k + MOVE_W + 1]
            mv = post.high.max() / pre.low.min() - 1 if s == 1 else pre.high.max() / post.low.min() - 1
            if mv < MOVE and k + MOVE_W < len(cl):
                continue
            state = "confirmed" if ext >= FOLLOW else ("failed" if back else "pending")
            if state != "failed":
                out.append(dict(k=k, first=g[0], level=p, dir=s, state=state, leg=size))
    return out


def main():
    start = sys.argv[1] if len(sys.argv) > 1 else "2023-10-01"
    allb, meta = {}, {}
    with PdfPages(OUT / "breakouts_all.pdf") as pp:
        for sym in SYMS:
            _, dall = load(sym)
            i0 = dall.index.searchsorted(pd.Timestamp(start, tz="UTC"))
            d = dall.iloc[i0:]
            L = [p for p, _, _ in levels(pivots(d, 10), 0.015, 0.15, 2)]
            bo = breakouts(dall, i0, L)
            t = dall.index
            fig, ax = plt.subplots(figsize=(18, 8.5))
            ax.plot(d.index, d.close.values, color="#2962ff", lw=1.8)
            for p in L:
                ax.axhline(p, color="#00897b", lw=2)
                ax.text(d.index[-1] + pd.Timedelta("3D"), p, f" {fmt(p)}", va="bottom", fontsize=10, color="#00695c",
                        fontweight="bold")
            for b in bo:
                x0 = t[b["first"]] - pd.Timedelta("6D")
                x1 = t[b["k"]] + pd.Timedelta("6D")
                p = b["level"]
                ok = b["state"] == "confirmed"
                ax.add_patch(plt.Rectangle((matplotlib.dates.date2num(x0), p * 0.95), (x1 - x0).days, p * 0.10,
                                           fill=False, ec="red" if ok else "#888", lw=2.6 if ok else 1.8,
                                           ls="-" if ok else "--", zorder=5))
            n_ok = sum(b["state"] == "confirmed" for b in bo)
            ax.set_xlim(d.index[0], d.index[-1] + pd.Timedelta("75D"))
            ax.set_title(f"{sym} 1D close {start} → {d.index[-1].date()} | red = breakout (confirmed, {n_ok}) | "
                         f"grey dashed = not confirmed yet", fontsize=12)
            ax.grid(alpha=.25)
            ax.yaxis.tick_right()
            fig.tight_layout()
            pp.savefig(fig)
            bb = ax.get_position()
            meta[sym] = {"xlim": list(ax.get_xlim()), "ylim": list(ax.get_ylim()), "pos": [bb.x0, bb.y0, bb.x1, bb.y1],
                         "levels": L}
            plt.close(fig)
            allb[sym] = [{**b, "date": str(t[b["k"]].date()), "first": str(t[b["first"]].date()), "k": int(b["k"])}
                         for b in bo]
            print(sym, n_ok, "confirmed,", len(bo) - n_ok, "pending")
    (OUT / "breakouts_all.json").write_text(json.dumps(allb, indent=1))
    (OUT / "breakouts_meta.json").write_text(json.dumps(meta))


if __name__ == "__main__":
    main()
