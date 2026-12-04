"""روش کامل کاربر (۴ دسامبر ۲۰۲۶) روی همهٔ کندل‌های شکست 4h یک ارز — XRPUSDT ۲۰۲۴+.

۱) لگ (1h): پایان = کف/سقف از کندل شکست تا ۸ ساعت بعد. شروع = بزرگ‌ترین لگی که شروعش ≤ ۷۲ ساعت قبل از شکست است
   و هیچ برگشتی داخلش بیش از ۳۳٪ کل لگ نیست.
۲) گره = ناحیهٔ کند شدن: طولانی‌ترین پنجرهٔ ≥ ۶ ساعته داخل لگ که درست قبل از ضربهٔ شکست تمام می‌شود (۴ ساعت قبل تا ۳ ساعت بعد از شروع کندل شکست) که دامنه‌اش ≤ ۴۵٪ لگ و پیشروی خالصش ≤ ۳۰٪ لگ است؛
   وسطش بین ۲۵ و ۷۵ درصد لگ؛ کل پنجره با سایه‌ها.
۳) ورود = لبهٔ نزدیک گره (limit)، اولین برخورد، حداکثر ۷ روز. حد ضرر = لبهٔ دور + ۰٫۱ ATR(1h).
۴) مانع = کف/سقف گذشته (قبل از شروع لگ، ۱۰۰ روز) که پایین‌ترین/بالاترین قیمت ۱۴ روز قبل و بعد از خودش است.
   اگر نزدیک‌ترین مانع < 1R از ورود → معامله نمی‌شود (room to run).
۵) خروج: ۵۰٪ در 1R، حد ضرر به ورود، بقیه در min(مانع، 2R).
python -m ml.xrp_method
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

from .bo4h_pdf import draw  # noqa: E402
from .breakout import atr, breakouts  # noqa: E402
from .label_batch3 import dedup  # noqa: E402
from .zones_bo4h import OUT  # noqa: E402

SYM = os.environ.get("SYMBOL", "XRPUSDT")
RETR, MAXH, MIN_W, MAX_RANGE, MAX_PROG = 0.33, 72, 6, 0.45, 0.30


def find_leg(h1, bt, sign):
    end_w = h1.loc[bt: bt + pd.Timedelta("7h")]
    e_t = end_w.low.idxmin() if sign == -1 else end_w.high.idxmax()
    d = h1.loc[bt - pd.Timedelta(hours=MAXH): e_t]
    hi, lo = d.high.values, d.low.values
    x_hi, x_lo = (hi, lo) if sign == 1 else (-lo, -hi)     # «بالا» = جهت حرکت
    pk = len(d) - 1
    best, best_size = None, 0
    for st in range(pk - 2, -1, -1):
        if x_lo[st] > x_lo[st:pk + 1].min():
            continue
        size = x_hi[pk] - x_lo[st]
        if x_hi[st + 1:pk].size and x_hi[st + 1:pk].max() > x_hi[pk]:
            continue
        pm = np.maximum.accumulate(x_hi[st:pk + 1])[:-1]
        if (pm - x_lo[st + 1:pk + 1]).max() <= RETR * size and size > best_size:
            best, best_size = st, size
    if best is None:
        return None
    return d.index[best], (lo[best] if sign == 1 else hi[best]), e_t, (hi[pk] if sign == 1 else lo[pk]), d


def find_node(d, t_s, t_e, p_s, p_e, sign, bt):
    seg = d.loc[t_s:t_e]
    hi, lo, op, cl = seg.high.values, seg.low.values, seg.open.values, seg.close.values
    size = abs(p_e - p_s)
    best = None
    for i in range(1, len(seg) - 1):
        for j in range(i + MIN_W - 1, len(seg) - 1):
            top, bot = hi[i:j + 1].max(), lo[i:j + 1].min()
            if top - bot > MAX_RANGE * size:
                break
            if abs(cl[j] - op[i]) > MAX_PROG * size:
                continue
            if not (bt - pd.Timedelta("4h") <= seg.index[j] <= bt + pd.Timedelta("3h")):
                continue          # گره همان ناحیه‌ای است که ضربهٔ شکست از آن بیرون آمده
            frac = ((top + bot) / 2 - p_s) / (p_e - p_s)
            if not 0.25 <= frac <= 0.75:
                continue
            key = (j - i + 1, -abs(frac - 0.5))
            if best is None or key > best[0]:
                best = (key, i, j, bot, top)
    if best is None:
        return None
    _, i, j, bot, top = best
    return {"t_from": seg.index[i], "t_to": seg.index[j] + pd.Timedelta("1h"), "lo": bot, "hi": top}


def obstacles(h4, t_leg, sign, ref):
    p = h4.loc[t_leg - pd.Timedelta(days=100): t_leg]
    K = 84      # ۱۴ روز در هر طرف (۷ روز کف‌های کوچکی را می‌گرفت که کاربر مانع نمی‌داند)
    v = p.low.values if sign == -1 else p.high.values
    out = []
    for i in range(len(p) - K):          # کامل ۷ روز بعدش هم باید قبل از شروع لگ باشد
        w = v[max(0, i - K): i + K + 1]
        if (sign == -1 and v[i] == w.min() and v[i] < ref) or (sign == 1 and v[i] == w.max() and v[i] > ref):
            out.append((p.index[i], v[i]))
    return sorted(out, key=lambda x: abs(x[1] - ref))


def simulate(m15, t0, sign, E, S, tgt):
    R = abs(S - E)
    y = m15.loc[t0: t0 + pd.Timedelta(days=7)]
    hit = y[(y.high >= E) if sign == -1 else (y.low <= E)]
    if not len(hit):
        return {"result": "not filled", "r": 0.0}
    f = hit.index[0]
    z = m15.loc[f: f + pd.Timedelta(days=30)]
    stop, half = S, False
    r1 = E + sign * R
    for t, r in z.iterrows():
        adverse = (r.high >= stop) if sign == -1 else (r.low <= stop)
        if adverse:
            return {"result": "BE after 1R" if half else "stop", "r": 0.5 if half else -1.0, "fill": f, "exit": t}
        fav = r.low if sign == -1 else r.high
        if not half and ((fav <= r1) if sign == -1 else (fav >= r1)):
            half, stop = True, E
        if half and ((fav <= tgt) if sign == -1 else (fav >= tgt)):
            rr = abs(tgt - E) / R
            return {"result": "target", "r": round(0.5 + 0.5 * rr, 2), "fill": f, "exit": t}
    return {"result": "open after 30d", "r": 0.5 if half else 0.0, "fill": f, "exit": z.index[-1]}


def main():
    d = OUT / "coin"
    h1 = pd.read_csv(d / f"{SYM}_1h.csv.gz", index_col=0, parse_dates=True)
    m15 = pd.read_csv(d / f"{SYM}_15m.csv.gz", index_col=0, parse_dates=True)
    a1 = atr(h1)
    h4 = h1.resample("4h").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    bos = [x for x in dedup(breakouts(h4)) if x["b"] > 200 and x["b"] < len(h4) - 2]
    rows = []
    with PdfPages(OUT / f"{SYM.lower()}_method.pdf") as pdf:
        for n, x in enumerate(bos, 1):
            bt, sign = x["time"], x["dir"]
            chart_end = bt + pd.Timedelta(hours=8)
            row = {"n": n, "breakout": str(bt), "dir": "long" if sign == 1 else "short"}
            leg = find_leg(h1, bt, sign)
            node = None
            if leg:
                t_s, p_s, t_e, p_e, dleg = leg
                node = find_node(h1, t_s, t_e, p_s, p_e, sign, bt)
            if not leg or not node:
                row.update({"decision": "no leg/node found"})
            else:
                near = node["lo"] if sign == -1 else node["hi"]
                far = node["hi"] if sign == -1 else node["lo"]
                A = a1.asof(bt)
                E, S = near, far - sign * 0.1 * A
                R = abs(S - E)
                obs = obstacles(h4, t_s, sign, E)
                ob = obs[0] if obs else None
                room = abs(E - ob[1]) / R if ob else np.inf
                tgt = E + sign * 2 * R if room >= 2 else (ob[1] if ob else E + sign * 2 * R)
                row.update({"leg": [str(t_s), float(p_s), str(t_e), float(p_e)], "node": [float(node["lo"]), float(node["hi"])],
                            "entry": float(E), "stop": float(S), "risk_pct": round(R / E * 100, 2),
                            "obstacle": None if ob is None else [str(ob[0]), float(ob[1])],
                            "room_R": None if ob is None else round(float(room), 2), "target": float(tgt)})
                if room < 1:
                    row["decision"] = "NO: room to run < 1R"
                    row.update({"result": "-", "r": 0.0})
                else:
                    row["decision"] = "TRADE"
                    row.update(simulate(m15, chart_end, sign, E, S, tgt))
            rows.append(row)
            # --- چارت
            fig, axs = plt.subplots(2, 1, figsize=(11.7, 16.5), gridspec_kw={"height_ratios": [3, 2]})
            ax = axs[0]
            t0 = (pd.Timestamp(row["leg"][0]) - pd.Timedelta(hours=24)) if "leg" in row else bt - pd.Timedelta(days=4)
            t1 = (pd.Timestamp(row["exit"]) + pd.Timedelta(hours=12)) if row.get("exit") is not None else chart_end + pd.Timedelta(days=3)
            draw(ax, h1.loc[t0:t1], 0.03)
            ax.axvline(chart_end, color="gray", ls=":")
            if "leg" in row:
                ax.plot([pd.Timestamp(row["leg"][0]), pd.Timestamp(row["leg"][2])], [row["leg"][1], row["leg"][3]], color="royalblue", lw=2.5)
                ax.add_patch(Rectangle((node["t_from"], node["lo"]), node["t_to"] - node["t_from"], node["hi"] - node["lo"],
                                       color="gold", alpha=.35))
                for y, c, l in ((row["entry"], "black", "entry"), (row["stop"], "red", "stop"),
                                (row["entry"] + sign * abs(row["stop"] - row["entry"]), "green", "1R"), (row["target"], "darkgreen", "target")):
                    ax.hlines(y, chart_end, t1, color=c, ls="--", lw=1)
                    ax.text(t1, y, f" {l} {y:.4f}", color=c, fontsize=8, va="center")
                if row.get("obstacle"):
                    ax.axhline(row["obstacle"][1], color="purple", ls=":", lw=1)
                if row.get("fill") is not None:
                    ax.plot([row["fill"]], [row["entry"]], "kv" if sign == -1 else "k^", ms=9)
                    ax.plot([row["exit"]], [row["entry"]], "x", color="k", ms=10, mew=2.5)
            ax.set_title(f"{SYM} #{n}  {row['dir'].upper()}  breakout {bt:%Y-%m-%d %H:%M}  |  {row['decision']}"
                         + (f"  |  {row.get('result')} {row.get('r'):+}R" if row.get("decision") == "TRADE" else "")
                         + (f"  |  room {row['room_R']}R" if row.get("room_R") is not None else "  |  no obstacle"), fontsize=9)
            ax.yaxis.set_major_locator(MaxNLocator(nbins=22))
            ax.yaxis.tick_right()
            ax.grid(alpha=.25)
            ax2 = axs[1]
            p = h4.loc[bt - pd.Timedelta(days=100): chart_end]
            draw(ax2, p, 0.12)
            if "leg" in row:
                for y, c in ((row["entry"], "black"), (row["stop"], "red"), (row["entry"] + sign * abs(row["stop"] - row["entry"]), "green")):
                    ax2.axhline(y, color=c, ls="--", lw=.8)
                if row.get("obstacle"):
                    ax2.plot([pd.Timestamp(row["obstacle"][0])], [row["obstacle"][1]], "o", ms=12, mfc="none", mec="purple", mew=2)
                    ax2.axhline(row["obstacle"][1], color="purple", ls=":", lw=1)
            ax2.set_title("4h, 100 days: purple = nearest obstacle (14-day extreme)", fontsize=9)
            ax2.yaxis.set_major_locator(MaxNLocator(nbins=18))
            ax2.yaxis.tick_right()
            ax2.grid(alpha=.25)
            fig.autofmt_xdate()
            pdf.savefig(fig)
            plt.close(fig)
    (OUT / f"{SYM.lower()}_method.json").write_text(json.dumps(rows, indent=1, default=str))
    for r in rows:
        print(r["n"], r["breakout"][:16], r["dir"], r["decision"], r.get("node"), r.get("room_R"), r.get("result"), r.get("r"))
    T = [r for r in rows if r.get("decision") == "TRADE"]
    F = [r for r in T if r.get("result") not in ("not filled",)]
    print(f"breakouts {len(rows)}, trades {len(T)}, filled {len(F)}, total {sum(r['r'] for r in F):+.2f}R")


if __name__ == "__main__":
    main()
