"""همهٔ کندل‌های شکست 4h (BTC, ETH, SOL, XRP) با روش «گره داخل کندل شکست» — فعال‌شده و نشده.
هر کندل شکست = یک صفحه با چهار چارت: روزانه، 4h، 1h، 15m. یک PDF برای هر ارز + جدول CSV همه.
وضعیت‌ها: no node in candle / NO: room < 1R / not filled (7 days) / stop / BE after 1R / target.
python -m ml.bonode_all_pdf
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

from .bo4h_pdf import draw  # noqa: E402
from .bonode_trend import AGG, COST, SYMS  # noqa: E402
from .breakout import atr, breakouts  # noqa: E402
from .history import btc_hourly  # noqa: E402
from .label_batch3 import dedup  # noqa: E402
from .xrp_bonode import node_in_candle, obstacle  # noqa: E402
from .xrp_method import simulate  # noqa: E402
from .zones_bo4h import OUT  # noqa: E402


def panel(ax, d, w, title, r, sign, bt, a, b):
    x = d.loc[a:b]
    if not len(x):
        return
    draw(ax, x, w)
    ax.axvspan(bt, bt + pd.Timedelta("4h"), color="royalblue", alpha=.10)
    if r.get("node"):
        lo, hi = r["node"]
        ax.add_patch(Rectangle((r["node_t"][0], lo), r["node_t"][1] - r["node_t"][0], hi - lo, color="gold", alpha=.6, zorder=3))
        R = abs(r["entry"] - r["stop"])
        x0 = bt + pd.Timedelta("4h")
        for y, c in ((r["entry"], "black"), (r["stop"], "red"), (r["entry"] + sign * R, "green"), (r["target"], "darkgreen")):
            ax.hlines(y, x0, b, color=c, ls="--", lw=.9)
        if r.get("obstacle"):
            ax.axhline(r["obstacle"], color="purple", ls=":", lw=1)
        if r.get("fill") is not None and a <= r["fill"] <= b:
            ax.plot([r["fill"]], [r["entry"]], "k^" if sign == 1 else "kv", ms=7, zorder=4)
        if r.get("exit") is not None and a <= r["exit"] <= b:
            ax.axvline(r["exit"], color="gray", lw=.8)
    ax.set_title(title, fontsize=8)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=12))
    ax.yaxis.tick_right()
    ax.tick_params(labelsize=6)
    ax.grid(alpha=.2)
    for lab in ax.get_xticklabels():
        lab.set_rotation(25)
        lab.set_ha("right")


def main():
    allrows = []
    for sym, start in SYMS.items():
        h1 = btc_hourly(start, "1h", sym)
        m15 = btc_hourly(start, "15m", sym)
        a1 = atr(h1)
        h4 = h1.resample("4h").agg(AGG).dropna()
        d1 = h1.resample("1D").agg(AGG).dropna()
        s50d = d1.close.rolling(50).mean()
        n = 0
        with PdfPages(OUT / f"bonode_all_{sym[:-4].lower()}.pdf") as pdf:
            for x in dedup(breakouts(h4)):
                if not 600 < x["b"] < len(h4) - 2:
                    continue
                n += 1
                bt, sign = x["time"], x["dir"]
                b4 = h4.loc[bt]
                dd = d1[d1.index + pd.Timedelta("1D") <= bt]
                sd = s50d.loc[dd.index]
                trend = int(np.sign(sd.iloc[-1] - sd.iloc[-11]))
                r = {"sym": sym, "n": n, "breakout": bt, "dir": "long" if sign == 1 else "short",
                     "trend_d_sma50_slope": "with" if trend == sign else "against"}
                nd = node_in_candle(m15, bt, sign, abs(b4.close - b4.open))
                if nd is None:
                    r["status"] = "no node in candle"
                else:
                    E = nd["hi"] if sign == 1 else nd["lo"]
                    S = (nd["lo"] if sign == 1 else nd["hi"]) - sign * 0.1 * a1.asof(bt)
                    R = abs(E - S)
                    ob = obstacle(h4, bt, sign, b4.high if sign == 1 else b4.low, E)
                    room = abs(ob - E) / R if ob is not None else np.inf
                    tgt = E + sign * 2 * R if room >= 2 else (ob if ob is not None else E + sign * 2 * R)
                    r.update({"node": [nd["lo"], nd["hi"]], "node_t": [nd["t_from"], nd["t_to"]], "entry": E, "stop": S,
                              "risk_pct": round(R / E * 100, 2), "obstacle": ob,
                              "room_R": round(room, 2) if np.isfinite(room) else None, "target": tgt})
                    if room < 1:
                        r["status"] = "NO: room < 1R"
                    else:
                        res = simulate(m15, bt + pd.Timedelta("4h"), sign, E, S, tgt)
                        r["status"] = res["result"]
                        r["fill"], r["exit"] = res.get("fill"), res.get("exit")
                        if res["result"] != "not filled":
                            r["r"] = round(res["r"] - COST * E / R, 3)
                end = (r["exit"] + pd.Timedelta(hours=12)) if r.get("exit") is not None else bt + pd.Timedelta(days=3)
                fig, axs = plt.subplots(2, 2, figsize=(16.5, 11.7))
                head = (f"{sym} #{n}  {r['dir'].upper()}  breakout {bt:%Y-%m-%d %H:%M}  |  {r['status']}"
                        + (f"  {r['r']:+.2f}R" if "r" in r else "") + f"  |  daily trend: {r['trend_d_sma50_slope']}"
                        + (f"  |  risk {r['risk_pct']}%  room " + (f"{r['room_R']}R" if r.get("room_R") is not None else "open") if r.get("node") else ""))
                fig.suptitle(head, fontsize=11)
                panel(axs[0, 0], d1, 0.7, "Daily", r, sign, bt, bt - pd.Timedelta(days=150), max(end, bt + pd.Timedelta(days=20)))
                panel(axs[0, 1], h4, 0.12, "4h", r, sign, bt, bt - pd.Timedelta(days=30), max(end, bt + pd.Timedelta(days=3)))
                panel(axs[1, 0], h1, 0.03, "1h", r, sign, bt, bt - pd.Timedelta(hours=72), min(end, bt + pd.Timedelta(days=10)))
                panel(axs[1, 1], m15, 0.0075, "15m", r, sign, bt, bt - pd.Timedelta(hours=12), min(end, bt + pd.Timedelta(hours=36)))
                fig.tight_layout(rect=(0, 0, 1, 0.96))
                pdf.savefig(fig)
                plt.close(fig)
                allrows.append(r)
        print(sym, n, flush=True)
    D = pd.DataFrame(allrows).drop(columns=["node_t"], errors="ignore")
    D.to_csv(OUT / "bonode_all.csv", index=False)
    print(D.groupby(["sym", "status"]).size().to_string())
    F = D[D.r.notna()]
    print("filled", len(F), "total R", round(F.r.sum(), 1))


if __name__ == "__main__":
    main()
