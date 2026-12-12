"""گره در محدودهٔ شکست، دور ۲ (بازبینی کاربر روی zone_nodes_all):
- گرهٔ روزانه فقط وقتی درست است که مکث درست کنار خط و چسبیده به زمان عبور باشد (قبل از عبور زیر/روی خط، یا بعد از
  عبور روی خط). جعبه‌هایی که چند روز دورتر از عبور یا دور از خط بودند ضربدر خوردند.
- اگر قیمت بدون مکث روزانه از خط رد شده، گره را باید در تایم ۱ ساعته سر همان عبور پیدا کرد («1H time»).
- رنگ سبز/خاکستری (سه شرط) با تأییدهای کاربر جور نبود؛ فعلاً فقط نوشته می‌شود و انتخاب را تعیین نمی‌کند.
روزانه: پنجرهٔ ۴..۳۰ روزه، ارتفاع ≤ ۲٫۵ ATR، حرکت خالص ≤ ۴۰٪ ارتفاع، فاصله از خط ≤ ۱ ATR، هیچ کندلی بزرگ‌تر از ۲٫۵ ATR قبل از مکث، و از نظر زمان باید
  عبور را لمس کند (i ≤ آخرین عبور + ADJ_D و j ≥ اولین عبور − ADJ_D).
۱ ساعته (اگر روزانه پیدا نشد): همان شرط‌ها روی کندل ۱ ساعته (۵..۴۸ کندل، ATR ساعتی) دور زمان عبور (± ۳ روز)،
  و باید از ساعت عبور بگذرد یا ≤ ADJ_H ساعت با آن فاصله داشته باشد.
python -m ml.zone_nodes2
"""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from .breakouts import SYMS, breakouts  # noqa: E402
from .bt_strategy import load  # noqa: E402
from .daily_nodes import OUT, atr, candles  # noqa: E402
from .swing_levels import fmt, levels, pivots  # noqa: E402
from .visual_nodes import base, confirm, flat_runs  # noqa: E402

N = 108
H_ATR, NET, GAP_ATR = 2.5, 0.4, 1.0
D_MIN, D_MAX, ADJ_D = 4, 30, 2
H_MIN, H_MAX, ADJ_H = 5, 48, 6


BIG_C, APPROACH_ATR = 2.5, 1.0


def pause(df, a, i_lo, i_hi, p, nmin, nmax, must_lo, must_hi, side=0, cross0=None):
    """طولانی‌ترین مکث در [i_lo, i_hi] که خط را لمس کند و بازهٔ زمانی [must_lo, must_hi] را بپوشاند/لمس کند."""
    H, L, O, C = df.high.values, df.low.values, df.open.values, df.close.values
    best = None
    i_hi = min(i_hi, len(df) - 1)
    for i in range(max(0, i_lo), i_hi - nmin + 2):
        if i > must_hi:
            break
        A0 = a.iat[max(0, i - 1)]
        for j in range(i + nmin - 1, min(i_hi, i + nmax - 1) + 1):
            lo, hi = L[i:j + 1].min(), H[i:j + 1].max()
            A = a.iat[j]
            if hi - lo > H_ATR * A or (H[i:j + 1] - L[i:j + 1]).max() > BIG_C * A0:  # کندل خیلی بزرگ (مثل کندل ریزش) مکث نیست
                break
            if j < must_lo:
                continue
            gap = 0.0 if lo <= p <= hi else min(abs(p - lo), abs(p - hi))
            # نزدیک شدن به خط قبل از عبور (مکث زیر خط در شکست رو به بالا و برعکس): تا APPROACH_ATR مجاز است
            approach = cross0 is not None and j <= cross0 and side * (p - hi if side == 1 else lo - p) * side >= 0 \
                and (hi <= p if side == 1 else lo >= p)
            if gap > (APPROACH_ATR if approach else GAP_ATR) * A or abs(C[j] - O[i]) > NET * (hi - lo):
                continue
            key = (j - i + 1, -gap / A, -(hi - lo) / A)
            if best is None or key > best[0]:
                best = (key, i, j, float(lo), float(hi))
    return best


def main():
    start = "2023-10-01"
    out = {}
    pdf_d = PdfPages(OUT / "zone_nodes2_daily.pdf")
    pdf_h = PdfPages(OUT / "zone_nodes2_1h.pdf")
    for pdf, txt in [(pdf_d, "DAILY nodes in breakout zones (round 2)\n\nBlue box = daily node: a pause right at the line, "
                      "touching the breakout in time.\nOrange mark '1H' = no daily pause there; the node was searched "
                      "on 1h (see the 1h file).\nRed band = breakout zone. Teal = peak/trough lines.\n\n"
                      "Please tick right nodes, cross wrong ones, redraw wrong boxes."),
                     (pdf_h, "1H nodes in breakout zones (round 2)\n\nOne panel per breakout where price crossed the "
                      "line without a daily pause.\nTeal = the line; red shade = the crossing hours; orange box = "
                      "1h node (pause right at the line, touching the crossing).\n'none' = no 1h pause found.\n\n"
                      "Please tick right nodes, cross wrong ones, redraw wrong boxes.")]:
        fig, ax = plt.subplots(figsize=(11.7, 8.3))
        ax.axis("off")
        ax.text(0.03, 0.95, txt, va="top", fontsize=12)
        pdf.savefig(fig)
        plt.close(fig)
    for sym in SYMS:
        h, dall = load(sym)
        i0 = dall.index.searchsorted(pd.Timestamp(start, tz="UTC"))
        a = atr(dall)
        ah = atr(h)
        M = (dall.high.rolling(N).max() + dall.low.rolling(N).min()) / 2
        runs = flat_runs(M)
        Lv = [p for p, _, _ in levels(pivots(dall.iloc[i0:], 10), 0.015, 0.15, 2)]
        bo = [b for b in breakouts(dall, i0, Lv) if b["state"] == "confirmed"]
        t = dall.index
        th = h.index
        nodes = []
        for b in bo:
            k, f, s, p = b["k"], b["first"], b["dir"], b["level"]
            got = pause(dall, a, f - 25, k + 25, p, D_MIN, D_MAX, f - ADJ_D, k + ADJ_D, s, f)
            if got:
                _, i, j, lo, hi = got
                nd = {"tf": "1d", "dir": "up" if s == 1 else "down", "from": str(t[i].date()),
                      "to": str(t[j].date()), "lo": lo, "hi": hi, "level": p,
                      "zone": [str(t[f].date()), str(t[k].date())]}
                if any(n["tf"] == "1d" and not (nd["to"] < n["from"] or nd["from"] > n["to"]) for n in nodes):
                    continue
                c = confirm(dall, a, M, runs, {**nd, "leg": [str(t[max(0, i - 30)].date()), str(t[min(len(t) - 1, j + 30)].date())]})
                nd.update(checks={x: c[x] for x in ("line_ok", "inside", "continued")}, i=i, j=j)
                nodes.append(nd)
                continue
            # ساعت‌های عبور: کندل‌های ساعتیِ روزهای f..k که از خط رد شده‌اند
            d0, d1 = t[f] - pd.Timedelta("1D"), t[k] + pd.Timedelta("1D")
            hz = h.loc[d0:d1]
            cross = [th.get_loc(x) for x in hz.index if hz.low[x] <= p <= hz.high[x]]
            if not cross:
                cross = [th.searchsorted(t[k])]
            c0, c1 = cross[0], cross[-1]
            got = pause(h, ah, c0 - 72, c1 + 72, p, H_MIN, H_MAX, c0 - ADJ_H, c1 + ADJ_H, s, c0)
            nd = {"tf": "1h", "dir": "up" if s == 1 else "down", "level": p, "zone": [str(t[f].date()), str(t[k].date())],
                  "cross": [str(th[c0])[:16], str(th[c1])[:16]], "c0": c0, "c1": c1}
            if got:
                _, i, j, lo, hi = got
                nd.update({"from": str(th[i])[:16], "to": str(th[j])[:16], "lo": lo, "hi": hi, "i": i, "j": j})
            nodes.append(nd)
        nodes.sort(key=lambda n: n["zone"][0])
        c_ = sym[:-4]
        for n_, nd in enumerate(nodes, 1):
            nd["name"] = f"{c_}-{'D' if nd['tf'] == '1d' else 'H'}{n_}"
        # صفحه‌های روزانه
        pages = [(y0, y0 + pd.DateOffset(months=6)) for y0 in
                 pd.date_range(t[i0].normalize().replace(day=1), t[-1], freq="6MS")]
        for y0, y1 in pages:
            fig, ax = plt.subplots(figsize=(16.5, 8.3))
            base(ax, dall, M, y0, y1, f"{sym} daily {y0.date()}..{(y1 - pd.Timedelta('1D')).date()} | blue box = daily "
                                      "node | orange 1H = node searched on 1h | red band = breakout zone")
            yl = ax.get_ylim()
            for p in Lv:
                if yl[0] < p < yl[1]:
                    ax.axhline(p, color="#00897b", lw=1.6, alpha=.8)
                    ax.text(y1, p, f" {fmt(p)}", fontsize=7, color="#00695c", va="bottom")
            for b in bo:
                x0, x1 = t[b["first"]] - pd.Timedelta("3D"), t[b["k"]] + pd.Timedelta("3D")
                if x1 < y0 or x0 > y1:
                    continue
                ax.add_patch(Rectangle((x0, b["level"] * 0.97), x1 - x0, b["level"] * 0.06, color="red", alpha=.10, lw=0))
            for nd in nodes:
                if nd["tf"] == "1d":
                    x0, x1 = t[nd["i"]] - pd.Timedelta("12h"), t[nd["j"]] + pd.Timedelta("12h")
                    if x1 < y0 or x0 > y1:
                        continue
                    ax.add_patch(Rectangle((x0, nd["lo"]), x1 - x0, nd["hi"] - nd["lo"], fill=True, fc="#90caf9",
                                           ec="#0d47a1", lw=1.8, alpha=.45, zorder=2))
                    ax.annotate(nd["name"], (x0, nd["hi"]), fontsize=8, fontweight="bold", xytext=(0, 3),
                                textcoords="offset points", color="#0d47a1")
                else:
                    x = th[nd["c0"]]
                    if not (y0 <= x <= y1):
                        continue
                    ax.annotate(f"{nd['name']} 1H" + ("" if "i" in nd else " (none)"), (x, nd["level"]), fontsize=8,
                                fontweight="bold", color="#e65100", xytext=(4, 10), textcoords="offset points",
                                arrowprops=dict(arrowstyle="-", color="#e65100"))
                    ax.plot([x], [nd["level"]], "o", ms=9, mfc="none", mec="#e65100", mew=2)
            fig.tight_layout()
            pdf_d.savefig(fig)
            plt.close(fig)
        # پنل‌های ۱ ساعته
        hn = [n for n in nodes if n["tf"] == "1h"]
        for g in range(0, len(hn), 4):
            fig, axs = plt.subplots(2, 2, figsize=(16.5, 8.3))
            for ax, nd in zip(axs.flat, hn[g:g + 4]):
                lo_i, hi_i = nd["c0"] - 96, nd["c1"] + 96
                w = h.iloc[max(0, lo_i):min(len(h), hi_i)]
                candles(ax, w, 0.7 / 24)
                ax.axhline(nd["level"], color="#00897b", lw=1.6)
                ax.axvspan(th[nd["c0"]], th[nd["c1"]], color="red", alpha=.08)
                if "i" in nd:
                    x0, x1 = th[nd["i"]] - pd.Timedelta("30min"), th[nd["j"]] + pd.Timedelta("30min")
                    ax.add_patch(Rectangle((x0, nd["lo"]), x1 - x0, nd["hi"] - nd["lo"], fc="#ffcc80", ec="#e65100",
                                           lw=1.8, alpha=.5, zorder=2))
                ax.set_title(f"{nd['name']} {sym} 1h  {nd['dir']} through {fmt(nd['level'])}  crossing "
                             f"{nd['cross'][0]}" + ("" if "i" in nd else "  — none found"), fontsize=9)
                ax.yaxis.tick_right()
                ax.tick_params(labelsize=6)
                ax.grid(alpha=.25)
                import matplotlib.dates as mdates
                ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
            for ax in list(axs.flat)[len(hn[g:g + 4]):]:
                ax.axis("off")
            fig.tight_layout()
            pdf_h.savefig(fig)
            plt.close(fig)
        out[sym] = [{k_: v for k_, v in n.items() if k_ not in ("i", "j", "c0", "c1")} for n in nodes]
        nd_, nh = sum(n["tf"] == "1d" for n in nodes), sum(n["tf"] == "1h" and "i" in n for n in nodes)
        print(sym, len(bo), "zones:", nd_, "daily,", nh, "1h,", len(nodes) - nd_ - nh, "none")
    pdf_d.close()
    pdf_h.close()
    (OUT / "zone_nodes2.json").write_text(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
