"""آزمون بهترین حالت (کاربر ۲۰۲۶-۱۲-۱۲: «بهترین حالت را حفظ کن و روی مناطق و ارزهای دیگر تست بگیر»).
برای هر ارز و هر منطقه بین دو خط سبز روزانهٔ مجاور (ml.swing_levels، از ۲۰۲۳-۱۰-۰۱):
  خطوط قرمز ۱ ساعته داخل منطقه (قله/دره ۲۴ کندل، ۰٫۵٪، حداقل ۳، فاصله ۲٫۵٪)، شناخته‌شده ۲۴ کندل بعد از سومین قله/دره؛
  مرز بنفش = ± ۲ ATR پنج‌دقیقه (میانگین ۲۴ ساعت)؛ شکست = بسته‌شدن ۱ ساعته بیرون مرز + ۱ ATR ساعتی دور شدن؛
  ورود اولین برگشت به مرز نزدیک، استاپ مرز دور؛ هدف لبهٔ نزدیک خط بعدی (قرمز یا سبز)، اگر < 1R معامله نمی‌شود؛
  روند = خط ۱۰۸ ساعتی: قیمت بالای خط و خط بالاتر از ۲۴ ساعت قبل → فقط خرید (و برعکس)؛ وگرنه معامله نمی‌شود؛
  مدیریت: نصف در 1R، استاپ ورود + 0.3R، استاپ متحرک 0.7R؛ شبیه‌سازی روی ۵ دقیقه با هزینه.
منطقهٔ BTC ۵۹٬۳۶۵–۷۳٬۹۱۴ در فوریه تا اوت ۲۰۲۶ همان جایی است که روش انتخاب شد → جدا گزارش می‌شود.
python -m ml.bt_zones_all [SYM ...]
"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

from .bt_strategy import load, simulate  # noqa: E402
from .daily_nodes import OUT, atr, candles  # noqa: E402
from .swing_levels import fmt, levels, pivots  # noqa: E402

START = "2023-10-01"
N, TOL, GAP, MT = 24, 0.005, 0.025, 3
SYMS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "ADAUSDT", "LINKUSDT", "SOLUSDT", "XRPUSDT"]
BAND_K = 8.0  # مرز بنفش = ± BAND_K × ATR پنج‌دقیقه (انتخاب‌شده روی ۷ ارز؛ ثابت قبل از تست DOGE/AVAX/DOT)
CONF_ATR, TREND_LB, MIN_ROOM, EXPIRY_H, TREND = 1.0, 24, 1.5, None, "h1_108"  # MIN_ROOM ۱٫۵R (کاربر ۲۰۲۶-۱۲-۱۲)
TUNE = ("BTCUSDT", 59365, 73914, "2026-02-01", "2026-08-26")


def run_coin(sym):
    h, d = load(sym)
    m5 = pd.read_csv(OUT / "coin" / f"{sym}_5m.csv.gz", index_col=0, parse_dates=True)
    h = h[: m5.index[-1]]
    i0d = d.index.searchsorted(pd.Timestamp(START, tz="UTC"))
    green = sorted(p for p, _, _ in levels(pivots(d.iloc[i0d:], 10), 0.015, 0.15, 2))
    w = h[START:]
    off = h.index.get_loc(w.index[0])
    a1h = atr(h)
    b5 = BAND_K * atr(m5).resample("1h").mean().rolling(24, min_periods=1).mean().reindex(h.index).ffill()
    M1 = (h.high.rolling(108).max() + h.low.rolling(108).min()) / 2
    h1t = np.where((h.close > M1) & (M1 >= M1.shift(TREND_LB)), 1,
                   np.where((h.close < M1) & (M1 <= M1.shift(TREND_LB)), -1, 0))
    tstr = ((h.close - M1) / atr(h)).values  # فاصلهٔ قیمت از خط ۱۰۸ ساعتی بر حسب ATR
    C, H, L = h.close.values, h.high.values, h.low.values
    end = len(h) - 1
    allpiv = pivots(w, N)
    trades, zones = [], []
    for lo, hi in zip(green[:-1], green[1:]):
        piv = [x for x in allpiv if lo <= x[1] <= hi]
        lines = []
        for p, c, _ in levels(piv, TOL, GAP, MT):
            if not lo < p < hi:
                continue
            idx = sorted(i for i, q, _ in piv if abs(q / p - 1) <= TOL)
            lines.append({"p": p, "known": off + idx[min(MT, len(idx)) - 1] + N, "touches": c})
        zones.append({"lo": lo, "hi": hi, "lines": [x["p"] for x in lines]})
        for ln in lines:
            p = ln["p"]
            last_out, k = 0, ln["known"]
            while k <= end:
                b = b5.iat[k]
                s = 1 if C[k] > p + b else -1 if C[k] < p - b else 0
                if s == 0 or s == last_out or last_out == 0:
                    last_out = s or last_out
                    k += 1
                    continue
                last_out = s
                edge = p + s * b
                conf = None
                for j in range(k + 1, end + 1):
                    if (L[j] <= edge) if s == 1 else (H[j] >= edge):
                        break
                    if s * ((H[j] if s == 1 else L[j]) - edge) >= CONF_ATR * a1h.iat[k]:
                        conf = j
                        break
                if conf is None:
                    k += 1
                    continue
                E, S = edge, p - s * b
                seg = m5[h.index[conf] + pd.Timedelta("1h"):]
                hit = seg.index[(seg.low <= E) if s == 1 else (seg.high >= E)]
                rec = {"sym": sym, "zone": f"{fmt(lo)}-{fmt(hi)}", "zlo": lo, "zhi": hi,
                       "others": [x["p"] for x in lines if x["p"] != p], "line": p, "dir": s, "break_t": h.index[k],
                       "E": E, "S": S, "band": b}
                if not len(hit):
                    rec["status"] = "no return yet"
                    trades.append(rec)
                    break
                ft = hit[0]
                fi = m5.index.get_loc(ft)
                hk = h.index.get_loc(ft.floor("h"))
                tr = int(h1t[hk - 1]) if TREND == "h1_108" else s
                ext = (H[conf:hk].max() - edge) if s == 1 else (edge - L[conf:hk].min()) if hk > conf else 0
                R_ = abs(E - S)
                rec.update(wait_h=hk - k, ext_R=ext / R_, band_pct=2 * b / p * 100, tr_str=s * tstr[hk - 1],
                           touches=ln.get("touches", 0), hour=ft.hour, line_age_d=(hk - ln["known"]) / 24,
                           zone_pos=(p - lo) / (hi - lo), brk_close_R=s * (C[k] - edge) / R_)
                known = [x["p"] for x in lines if x["known"] <= hk and x["p"] != p] + green
                ahead = [q for q in known if s * (q - E) > 0]
                T = None
                if ahead:
                    q = min(ahead) if s == 1 else max(ahead)
                    T = q - s * b5.iat[hk]
                rec.update(fill_t=ft, trend=tr, T=T)
                if T is not None:
                    rec["room_R"] = s * (T - E) / abs(E - S)
                if EXPIRY_H is not None and hk - conf > EXPIRY_H:
                    rec["status"] = "expired"
                elif tr != s:
                    rec["status"] = "against 1h trend"
                elif T is not None and s * (T - E) < MIN_ROOM * abs(E - S):
                    rec["status"] = "no room (<1R)"
                else:
                    r, st, ie, ev = simulate(m5, fi, s, E, S, T, {}, set())
                    rec.update(r=r, status=st, exit_t=m5.index[ie], fill_i=int(fi), exit_i=int(ie),
                               half_i=ev["half_i"], exit_px=ev.get("exit_px"))
                trades.append(rec)
                k, last_out = hk + 1, 0
    df = pd.DataFrame(trades)
    if len(df):
        df["tune"] = (df.sym == TUNE[0]) & (df.line > TUNE[1]) & (df.line < TUNE[2]) & \
            (df.fill_t >= pd.Timestamp(TUNE[3], tz="UTC")) & (df.fill_t <= pd.Timestamp(TUNE[4], tz="UTC"))
    return df, zones, h, m5


def stats(x):
    if not len(x):
        return [0, "-", 0, 0, 0, "-"]
    w, l_ = x[x.r > 0].r.sum(), -x[x.r <= 0].r.sum()
    eq = x.sort_values("fill_t").r.cumsum()
    return [len(x), f"{(x.r > 0).mean():.0%}", round(x.r.sum(), 1), round(x.r.mean(), 2),
            round((eq.cummax().clip(lower=0) - eq).max(), 1), f"{w / l_:.2f}" if l_ > 0 else "inf"]


def main():
    syms = sys.argv[1:] or SYMS
    res = []
    pp = PdfPages(OUT / "bt_zones_all_trades.pdf")
    NT = [0]
    for sym in syms:
        df, zones, h, m5 = run_coin(sym)
        res.append(df)
        print(sym, len(zones), "zones", sum(len(z["lines"]) for z in zones), "red lines",
              int(df.r.notna().sum()) if "r" in df else 0, "trades", flush=True)
        done = df[df.r.notna()].sort_values("fill_t") if "r" in df else df.iloc[0:0]
        for _, r in done.iterrows():
            NT[0] += 1
            fi, ie = int(r.fill_i), int(r.exit_i)
            t0, t1 = m5.index[fi] - pd.Timedelta("48h"), m5.index[ie] + pd.Timedelta("24h")
            x = h[t0:t1]
            fig, ax = plt.subplots(figsize=(16, 8.2))
            candles(ax, x, 0.7 / 24)
            yl0, yl1 = x.low.min(), x.high.max()
            for q in [r.zlo, r.zhi]:
                if yl0 * .97 < q < yl1 * 1.03:
                    ax.axhline(q, color="#00897b", lw=2.2)
            for q in r.others:
                if yl0 * .97 < q < yl1 * 1.03:
                    ax.axhline(q, color="#d32f2f", lw=.8, alpha=.5)
            ax.axhline(r.line, color="#d32f2f", lw=1.6)
            ax.axhspan(r.line - r.band, r.line + r.band, color="#8e24aa", alpha=.12)
            ax.axvline(r.break_t, color="#888", ls=":", lw=1)
            xs = [m5.index[fi], m5.index[ie]]
            R = abs(r.E - r.S)
            ax.hlines(r.E, *xs, color="k", ls="--", label=f"entry {fmt(r.E)}")
            ax.hlines(r.S, *xs, color="red", label=f"stop {fmt(r.S)}")
            ax.hlines(r.E + r.dir * R, *xs, color="#2e7d32", ls=":", label="1R")
            if pd.notna(r["T"]):
                ax.hlines(r["T"], *xs, color="#1565c0", lw=1.5, label=f"target {fmt(r['T'])}")
            ax.plot(m5.index[fi], r.E, marker="^" if r.dir == 1 else "v", ms=14, color="k")
            ex = r.exit_px if pd.notna(r.exit_px) else r.S
            ax.plot(m5.index[ie], ex, marker="X", ms=13, color="#2e7d32" if r.r > 0 else "#c62828")
            ax.legend(loc="upper left", fontsize=8)
            ax.set_title(f"T{NT[0]} {sym} {'LONG' if r.dir == 1 else 'SHORT'} | zone {r.zone} | red line {fmt(r.line)} | break "
                         f"{str(r.break_t)[:16]} | fill {str(r.fill_t)[:16]} | {r.status} {r.r:+.2f}R"
                         + (" | (tuning period)" if r.tune else ""), fontsize=10)
            ax.yaxis.tick_right()
            ax.grid(alpha=.25)
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
            fig.tight_layout()
            pp.savefig(fig)
            plt.close(fig)
    pp.close()
    df = pd.concat(res, ignore_index=True)
    df.to_csv(OUT / "bt_zones_all.csv", index=False)
    done = df[df.r.notna()].copy()
    done["year"] = pd.to_datetime(done.fill_t, utc=True).dt.year
    cols = ["trades", "win", "total R", "avg R", "max DD R", "PF"]
    rows = [["all", *stats(done)], ["all except tuning zone", *stats(done[~done.tune])],
            ["tuning zone only", *stats(done[done.tune])]]
    rows += [[s, *stats(done[done.sym == s])] for s in syms]
    rows += [[str(y), *stats(done[done.year == y])] for y in sorted(done.year.unique())]
    rows += [["long", *stats(done[done.dir == 1])], ["short", *stats(done[done.dir == -1])]]
    tab = pd.DataFrame(rows, columns=["set", *cols])
    tab.to_csv(OUT / "bt_zones_all_summary.csv", index=False)
    print(tab.to_string(index=False))
    print(df.groupby("status").size().to_string())


if __name__ == "__main__":
    main()
