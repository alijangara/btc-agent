"""مدل کامل گره (از برچسب‌های کاربر، ۲ دسامبر ۲۰۲۶):
  ۱) لگ ضربه‌ای (1h): از اوج/کف ۲۴ ساعت آخر به عقب، بلندترین شروعی که سرعت میانگین ≥ V ATR(1h) در ساعت،
     اصلاح داخلی ≤ RETR و اندازه ≥ MIN_ATR × ATR باشد. اگر چنین لگی نیست → «نه» (حرکت آرام/طولانی).
  ۲) گره (15m): طولانی‌ترین تراکم (پهنا ≤ W15 × ATR15m، دست‌کم M15 کندل) که وسطش بین ۰٫۳ و ۰٫۷ لگ باشد؛
     اگر نبود → یک‌سوم میانی لگ.
ارزیابی روی ۳۰ چارت دور دوم + PDF (قرمز = کاربر، آبی = مدل).
python -m ml.node_model
"""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

from .bo4h_pdf import draw  # noqa: E402
from .breakout import atr  # noqa: E402
from .history import btc_hourly  # noqa: E402
from .learn2 import impulse_leg  # noqa: E402
from .learn_zones import candidates, final_leg, iou  # noqa: E402
from .zones_bo4h import OUT  # noqa: E402

V, RETR, W15, M15, FR = 0.8, 0.35, 5.0, 4, (0.3, 0.7)


def detect(d1, d15, a1v, a15v, sign):
    st, pk = impulse_leg(d1, sign, a1v, V, RETR)
    if st is None:
        return {"trade": False}
    t_s, t_e = d1.index[st], d1.index[pk]
    p_s = d1.low.iloc[st] if sign == 1 else d1.high.iloc[st]
    p_e = d1.high.iloc[pk] if sign == 1 else d1.low.iloc[pk]
    seg = d15.loc[t_s: t_e + pd.Timedelta("45min")]
    aa = a15v[d15.index.get_indexer(seg.index)]
    pool = []
    for c in candidates(seg, aa, W15, False):
        if c["L"] < M15:
            continue
        fr = ((c["lo"] + c["hi"]) / 2 - p_s) / (p_e - p_s)
        if FR[0] <= fr <= FR[1]:
            pool.append(c)
    if pool:
        b = max(pool, key=lambda c: c["L"])
        node = {"lo": b["lo"], "hi": b["hi"], "t_from": seg.index[b["s"]], "t_to": seg.index[b["e"]], "how": "15m box"}
    else:
        lo, hi = sorted([p_s + (p_e - p_s) / 3, p_s + 2 * (p_e - p_s) / 3])
        node = {"lo": lo, "hi": hi, "t_from": t_s, "t_to": t_e, "how": "middle third"}
    return {"trade": True, "leg": (t_s, p_s, t_e, p_e), "node": node,
            "speed": abs(p_e - p_s) / a1v[st] / max(pk - st, 1), "leg_atr": abs(p_e - p_s) / a1v[st]}


def main():
    K = {k["n"]: k for k in json.load(open(OUT / "label2_key.json"))}
    U = {r["n"]: r for r in json.load(open(OUT / "label2_user.json"))}
    LG = pd.read_csv(OUT / "learn2_legs.csv", parse_dates=["start", "end"])
    t0 = min(pd.Timestamp(k["chart_from"]) for k in K.values()) - pd.Timedelta(days=3)
    h1 = btc_hourly(t0.to_pydatetime(), "1h")
    m15 = btc_hourly(t0.to_pydatetime(), "15m")
    a1, a15 = atr(h1), atr(m15)
    rows = []
    with PdfPages(OUT / "node_model.pdf") as pdf:
        for n in sorted(K):
            k, u = K[n], U[n]
            sign = k["dir"]
            c_from, c_to = pd.Timestamp(k["chart_from"]), pd.Timestamp(k["chart_to"])
            d1 = h1.loc[c_from: c_to - pd.Timedelta("1h")]
            d15 = m15.loc[c_from: c_to - pd.Timedelta("15min")]
            r = detect(d1, d15, a1.loc[d1.index].values, a15.loc[d15.index].values, sign)
            ul = LG[LG.n == n].sort_values("end")
            row = {"n": n, "user_trade": u["trade"], "model_trade": r["trade"],
                   "imp_speed": r.get("speed", 0.0), "imp_atr": r.get("leg_atr", 0.0)}
            for rr in (0.15, 0.2, 0.25):
                st2, pk2 = final_leg(d1, sign, rr)
                row[f"move_h_{rr}"] = pk2 - st2
                a_ = a1.loc[d1.index].values[st2]
                row[f"move_speed_{rr}"] = abs(d1.high.iloc[pk2] - d1.low.iloc[st2] if sign == 1 else d1.high.iloc[st2] - d1.low.iloc[pk2]) / a_ / max(pk2 - st2, 1)
            if u["trade"] and r["trade"] and len(ul):
                last = ul.iloc[-1]
                row["leg_start_err_h"] = abs((r["leg"][0] - last.start).total_seconds()) / 3600
                row["node_iou"] = max(iou((r["node"]["lo"], r["node"]["hi"]), (nd["lo"], nd["hi"])) for nd in u["nodes"]) \
                    if u["nodes"] else np.nan
            rows.append(row)
            # --- صفحهٔ 1h: لگ‌ها
            fig, ax = plt.subplots(figsize=(11.7, 8.3))
            draw(ax, d1, 0.03)
            for _, lr in ul.iterrows():
                seg = h1.loc[lr.start:lr.end]
                ps = seg.low.iloc[0] if sign == 1 else seg.high.iloc[0]
                pe = seg.high.max() if sign == 1 else seg.low.min()
                ax.plot([lr.start, lr.end], [ps, pe], color="#db3425", lw=2.5, alpha=0.8)
            if r["trade"]:
                ts_, ps_, te_, pe_ = r["leg"]
                ax.plot([ts_, te_], [ps_, pe_], color="royalblue", lw=2.5, ls="--")
            verdict = f"you: {'TRADE' if u['trade'] else 'NO'}   model: {'TRADE' if r['trade'] else 'NO'}"
            ax.set_title(f"{n}  (1h)   red = your leg   blue = model leg   |   {verdict}", fontsize=10)
            ax.yaxis.set_major_locator(MaxNLocator(nbins=20))
            ax.yaxis.tick_right()
            ax.grid(alpha=0.25)
            fig.autofmt_xdate()
            pdf.savefig(fig)
            plt.close(fig)
            # --- صفحهٔ 15m: گره‌ها
            f0 = min([d15.index[-1] - pd.Timedelta(hours=110)] +
                     ([r["leg"][0] - pd.Timedelta(hours=6)] if r["trade"] else []) +
                     [pd.Timestamp(nd["t_from"], tz="UTC") - pd.Timedelta(hours=3) for nd in u["nodes"]])
            dd = d15.loc[max(f0, d15.index[0]):]
            fig, ax = plt.subplots(figsize=(11.7, 8.3))
            draw(ax, dd, 0.0075)
            for nd in u["nodes"]:
                a_, b_ = pd.Timestamp(nd["t_from"], tz="UTC"), pd.Timestamp(nd["t_to"], tz="UTC")
                ax.add_patch(Rectangle((a_, nd["lo"]), b_ - a_, nd["hi"] - nd["lo"], fill=False, ec="#db3425", lw=2))
            if r["trade"]:
                nd = r["node"]
                ax.add_patch(Rectangle((nd["t_from"], nd["lo"]), nd["t_to"] - nd["t_from"], nd["hi"] - nd["lo"],
                                       color="royalblue", alpha=0.25))
            extra = f"   node IoU {row['node_iou']:.2f}" if pd.notna(row.get("node_iou", np.nan)) else ""
            ax.set_title(f"{n}  (15m)   red = your node   blue = model node{extra}", fontsize=10)
            ax.yaxis.set_major_locator(MaxNLocator(nbins=20))
            ax.yaxis.tick_right()
            ax.grid(alpha=0.25)
            fig.autofmt_xdate()
            pdf.savefig(fig)
            plt.close(fig)
    R = pd.DataFrame(rows)
    # --- فیلتر «نه»: آستانه روی یک ویژگی (حرکت آخر کوتاه/سریع)، با leave-one-out
    feats = [c for c in R.columns if c.startswith(("move_h", "move_speed", "imp_"))]
    def fit(D):
        best = None
        for f in feats:
            for thr in sorted(D[f].unique()):
                for side in (1, -1):
                    pred = D.model_trade & ((D[f] <= thr) if side == 1 else (D[f] >= thr))
                    acc = (pred == D.user_trade).mean()
                    if best is None or acc > best[0]:
                        best = (acc, f, thr, side)
        return best
    acc, f, thr, side = fit(R)
    loo = []
    for i in range(len(R)):
        _, f2, t2, s2 = fit(R.drop(index=i))
        x = R.iloc[i]
        p_ = bool(x.model_trade and ((x[f2] <= t2) if s2 == 1 else (x[f2] >= t2)))
        loo.append(p_ == x.user_trade)
    R["filtered_trade"] = R.model_trade & ((R[f] <= thr) if side == 1 else (R[f] >= thr))
    filt_line = (f"- trade filter learned: {f} {'<=' if side == 1 else '>='} {thr:.2f} -> agreement {acc * 100:.0f}% "
                 f"(leave-one-out {np.mean(loo) * 100:.0f}%); you NO but model TRADE now: "
                 f"{int((~R.user_trade & R.filtered_trade).sum())}, you TRADE but model NO: {int((R.user_trade & ~R.filtered_trade).sum())}")
    med = R.groupby("user_trade")[feats].median().T.round(2).to_string()
    both = R[R.user_trade & R.model_trade]
    agree = (R.user_trade == R.model_trade).mean()
    L = ["# Full node model on round-2 charts", "",
         f"- trade / no agreement: {agree * 100:.0f}% of 30 charts",
         f"  - you TRADE, model TRADE: {int((R.user_trade & R.model_trade).sum())}; you TRADE, model NO: "
         f"{int((R.user_trade & ~R.model_trade).sum())}; you NO, model TRADE: {int((~R.user_trade & R.model_trade).sum())}; "
         f"both NO: {int((~R.user_trade & ~R.model_trade).sum())}",
         f"- leg start error (charts both trade): median {both.leg_start_err_h.median():.1f} h, within 3h "
         f"{(both.leg_start_err_h <= 3).mean() * 100:.0f}%",
         f"- node IoU (charts both trade): mean {both.node_iou.mean():.2f}, >=0.5 on {(both.node_iou >= 0.5).mean() * 100:.0f}%",
         filt_line, "", "medians (False = your NO, True = your TRADE):", "```", med, "```", "",
         "| chart | you | model | model+filter | leg start err h | node IoU |", "|---|---|---|---|---|---|"]
    for _, x in R.iterrows():
        L.append(f"| {x.n} | {'trade' if x.user_trade else 'no'} | {'trade' if x.model_trade else 'no'} | "
                 f"{'trade' if x.filtered_trade else 'no'} | "
                 f"{x.get('leg_start_err_h', np.nan):.1f} | {x.get('node_iou', np.nan):.2f} |")
    md = "\n".join(L)
    (OUT / "node_model.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
