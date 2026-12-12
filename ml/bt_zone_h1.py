"""معامله روی خطوط قرمز ۱ ساعته داخل یک منطقهٔ روزانه (کاربر ۲۰۲۶-۱۲-۱۲).
خط قرمز = خطوط قله/درهٔ ۱ ساعته (ml.zone_h1_levels)؛ مرز بنفش = خط ± ۲ ATR پنج‌دقیقه (میانگین ۲۴ ساعت).
خط فقط بعد از شناخته‌شدن معامله می‌شود: ۲۴ کندل بعد از سومین قله/دره‌اش.
شکست: بسته‌شدن ۱ ساعته بیرون مرز بنفش (آخرین بسته‌شدن بیرون از نوار، سمت دیگر بوده) و بعد قیمت دست‌کم
  ۱ ATR ساعتی از مرز دورتر برود، پیش از برگشت به مرز. وگرنه شکست حساب نمی‌شود.
ورود: اولین برگشت به مرز نزدیک (خرید روی مرز بالا بعد از شکست رو به بالا)؛ استاپ: مرز دور (پایین).
روند: فقط هم‌جهت روند روزانه (جهت خروج از آخرین گره روزانهٔ شناخته‌شده؛ گره‌های تأییدشدهٔ BTC).
هدف: لبهٔ نزدیک خط بعدی (قرمز یا سبز) در جهت معامله؛ اگر کمتر از 1R → معامله نمی‌شود.
مدیریت (مثل قبل): نصف در 1R، استاپ به ورود + 0.3R، بعد استاپ متحرک 0.7R پشت بهترین قیمت؛ بقیه در هدف.
شبیه‌سازی روی کندل ۵ دقیقه؛ هزینه‌ها مثل قبل.
python -m ml.bt_zone_h1 BTCUSDT 59365.46 73913.5 2026-02-01 2026-08-25
"""
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

from .bt_strategy import daily_nodes, simulate, trend_votes  # noqa: E402
from .bt_strategy import load  # noqa: E402
from .daily_nodes import OUT, atr, candles  # noqa: E402
from .swing_levels import fmt, levels, pivots  # noqa: E402

N, TOL, GAP, MT = 24, 0.005, 0.025, 3


def main():
    sym, lo, hi, a0, a1 = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4], sys.argv[5]
    coin = sym[:-4].lower()
    h, d = load(sym)
    m5 = pd.read_csv(OUT / "coin" / f"{sym}_5m.csv.gz", index_col=0, parse_dates=True)
    w = h[a0:a1]
    off = h.index.get_loc(w.index[0])
    piv = [x for x in pivots(w, N) if lo <= x[1] <= hi]
    lines = []
    for p, c, _ in levels(piv, TOL, GAP, MT):
        if not lo < p < hi:
            continue
        idx = sorted(i for i, q, _ in piv if abs(q / p - 1) <= TOL)
        lines.append({"p": p, "known": off + idx[MT - 1] + N, "touches": c})
    green = [lo, hi]
    a1h = atr(h)
    b5 = 2 * atr(m5).resample("1h").mean().rolling(24, min_periods=1).mean().reindex(h.index).ffill()
    dn = daily_nodes(d, coin)
    tvd = trend_votes(d, dn)
    M1 = (h.high.rolling(108).max() + h.low.rolling(108).min()) / 2
    h1t = np.where((h.close > M1) & (M1 >= M1.shift(24)), 1, np.where((h.close < M1) & (M1 <= M1.shift(24)), -1, 0))
    day_of = d.index.get_indexer(h.index.floor("D"), method="ffill") - 1
    C, H, L = h.close.values, h.high.values, h.low.values
    end = h.index.get_loc(w.index[-1])
    trades = []
    for ln in lines:
        p = ln["p"]
        last_out = 0
        k = max(ln["known"], off)
        while k <= end:
            b = b5.iat[k]
            s = 1 if C[k] > p + b else -1 if C[k] < p - b else 0
            if s == 0 or s == last_out or last_out == 0:
                last_out = s or last_out
                k += 1
                continue
            last_out = s
            # شکست در k؛ تأیید: دور شدن ۱ ATR ساعتی از مرز پیش از برگشت به مرز
            edge = p + s * b
            conf = None
            for j in range(k + 1, end + 1):
                if (L[j] <= edge) if s == 1 else (H[j] >= edge):
                    break
                if s * ((H[j] if s == 1 else L[j]) - edge) >= a1h.iat[k]:
                    conf = j
                    break
            if conf is None:
                k += 1
                continue
            E, S = edge, p - s * b
            # اولین برگشت به مرز نزدیک (روی ۵ دقیقه)
            t_from = h.index[conf] + pd.Timedelta("1h")
            seg = m5[t_from:w.index[-1] + pd.Timedelta("1h")]
            hit = seg.index[(seg.low <= E) if s == 1 else (seg.high >= E)]
            rec = {"line": p, "dir": s, "break_t": str(h.index[k])[:16], "conf_t": str(h.index[conf])[:16],
                   "E": E, "S": S, "band": b}
            nxt = k + 1
            if not len(hit):
                rec["status"] = "no return yet"
                trades.append(rec)
                break
            ft = hit[0]
            fi = m5.index.get_loc(ft)
            hk = h.index.get_loc(ft.floor("h"))
            nxt = hk + 1
            di = day_of[hk]
            trs = {v: int(tvd[v].iat[di]) for v in ("leg", "line", "node", "2of3")}
            trs["h1_108"] = int(h1t[hk - 1])  # کندل ۱ ساعتهٔ بسته‌شدهٔ قبل از ورود
            rec.update(fill_t=str(ft)[:16], **{f"tr_{k_}": v for k_, v in trs.items()})
            known = [x["p"] for x in lines if x["known"] <= hk and x["p"] != p] + green
            ahead = [q for q in known if s * (q - E) > 0]
            T = None
            if ahead:
                q = min(ahead) if s == 1 else max(ahead)
                T = q - s * b5.iat[hk]
            rec["T"] = T
            R = abs(E - S)
            if T is not None and s * (T - E) < R:
                rec["status"] = "no room (<1R)"
            else:
                r, st, ie, ev = simulate(m5, fi, s, E, S, T, {}, set())
                rec.update(r=r, status=st, exit_t=str(m5.index[ie])[:16], exit_i=int(ie), fill_i=int(fi),
                           half_i=ev["half_i"], exit_px=ev.get("exit_px"))
            trades.append(rec)
            # بعد از برگشت، دنبال شکست بعدی
            k = max(nxt, k + 1)
            last_out = 0
    trades.sort(key=lambda x: x["break_t"])
    df = pd.DataFrame(trades)
    df.to_csv(OUT / f"bt_zone_h1_{coin}.csv", index=False)
    done = df[df.r.notna()].copy()
    print(f"lines {[round(x['p']) for x in lines]}")
    print(df.groupby("status").size().to_string())
    rows = []
    for v in ["none", "node", "leg", "line", "2of3", "h1_108"]:
        x = done if v == "none" else done[done[f"tr_{v}"] == done.dir]
        rows.append((v, len(x), f"{(x.r > 0).mean():.0%}" if len(x) else "-", round(x.r.sum(), 2),
                     round(x.r.mean(), 2) if len(x) else 0, int((x.dir == 1).sum()), int((x.dir == -1).sum())))
    tab = pd.DataFrame(rows, columns=["trend", "trades", "win", "total R", "avg R", "long", "short"])
    tab.to_csv(OUT / f"bt_zone_h1_{coin}_trend.csv", index=False)
    print(tab.to_string(index=False))
    print(done[["line", "dir", "fill_t", "status", "r", "tr_node", "tr_leg", "tr_line", "tr_h1_108"]].round(2).to_string())
    # PDF
    with PdfPages(OUT / f"bt_zone_h1_{coin}.pdf") as pp:
        fig, ax = plt.subplots(figsize=(18, 8.5))
        ax.plot(w.index, w.close, color="#2962ff", lw=1)
        for p in green:
            ax.axhline(p, color="#00897b", lw=2.4)
        for ln in lines:
            ax.axhline(ln["p"], color="#d32f2f", lw=1.6)
            ax.axvline(h.index[min(ln["known"], len(h) - 1)], ymin=0, ymax=.03, color="#d32f2f")
        for _, r in done.iterrows():
            t0 = pd.Timestamp(r.fill_t, tz="UTC")
            ax.plot(t0, r.E, marker="^" if r.dir == 1 else "v", ms=12, color="#2e7d32" if r.r > 0 else "#c62828")
            ax.annotate(f"{r.r:+.1f}R", (t0, r.E), xytext=(4, 8 * r.dir), textcoords="offset points", fontsize=9,
                        fontweight="bold")
        ax.set_title(f"{sym} 1h {a0}→{a1} | all trades (▲ long ▼ short, green = win) | total {done.r.sum():+.2f}R "
                     f"in {len(done)} trades (no trend filter)", fontsize=11)
        ax.yaxis.tick_right()
        ax.grid(alpha=.25)
        fig.tight_layout()
        pp.savefig(fig)
        plt.close(fig)
        for n, (_, r) in enumerate(done.iterrows(), 1):
            fi, ie = int(r.fill_i), int(r.exit_i)
            t0, t1 = m5.index[fi] - pd.Timedelta("48h"), m5.index[ie] + pd.Timedelta("24h")
            x = h[t0:t1]
            fig, ax = plt.subplots(figsize=(16, 8.2))
            candles(ax, x, 0.7 / 24)
            ax.axhline(r.line, color="#d32f2f", lw=1.6, label=f"red line {fmt(r.line)}")
            ax.axhspan(r.line - r.band, r.line + r.band, color="#8e24aa", alpha=.12, label="purple borders ±2 ATR 5m")
            ax.axvline(pd.Timestamp(r.break_t, tz="UTC"), color="#888", ls=":", lw=1)
            ax.axvline(pd.Timestamp(r.conf_t, tz="UTC"), color="#888", ls="--", lw=1)
            xs = [m5.index[fi], m5.index[ie]]
            R = abs(r.E - r.S)
            ax.hlines(r.E, *xs, color="k", ls="--", label=f"entry {fmt(r.E)}")
            ax.hlines(r.S, *xs, color="red", label=f"stop {fmt(r.S)}")
            ax.hlines(r.E + r.dir * R, *xs, color="#2e7d32", ls=":", label="1R (close half)")
            if pd.notna(r["T"]):
                ax.hlines(r["T"], *xs, color="#1565c0", lw=1.5, label=f"target {fmt(r['T'])}")
            ax.plot(m5.index[fi], r.E, marker="^" if r.dir == 1 else "v", ms=14, color="k")
            ex = r.exit_px if pd.notna(r.exit_px) else r.S
            ax.plot(m5.index[ie], ex, marker="X", ms=13, color="#2e7d32" if r.r > 0 else "#c62828")
            ax.legend(loc="upper left", fontsize=8)
            agree = ",".join(v for v in ("node", "leg", "line", "h1_108") if r[f"tr_{v}"] == r.dir) or "none"
            ax.set_title(f"T{n} {sym} {'LONG' if r.dir == 1 else 'SHORT'} | trend agrees: {agree} | line {fmt(r.line)} | break "
                         f"{r.break_t} (dotted), confirmed {r.conf_t} (dashed) | fill {r.fill_t} | exit {r.exit_t} "
                         f"{r.status} {r.r:+.2f}R", fontsize=10)
            ax.yaxis.tick_right()
            ax.grid(alpha=.25)
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d %Hh"))
            fig.tight_layout()
            pp.savefig(fig)
            plt.close(fig)


if __name__ == "__main__":
    main()
