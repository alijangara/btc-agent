"""روش «گره داخل کندل شکست» (کاربر، ۴ دسامبر ۲۰۲۶).
۱) کندل شکست 4h (تعریف ml/breakout.py).
۲) گره = مکث داخل همان کندل روی 15m: طولانی‌ترین پنجرهٔ ≥ ۳ کندل 15m داخل ۴ ساعت کندل شکست که پیشروی خالصش
   ≤ ۲۵٪ بدنهٔ کندل شکست و دامنه‌اش ≤ ۴۰٪ آن است؛ کل پنجره با سایه‌ها. (بالا، وسط یا پایین کندل فرقی نمی‌کند.)
۳) ورود = لبهٔ نزدیک گره (limit، اولین برخورد بعد از بسته‌شدن کندل شکست، حداکثر ۷ روز). حد ضرر = لبهٔ دور − ۰٫۱ ATR(1h).
۴) مانع = نزدیک‌ترین کف/سقف ۱۴ روزهٔ گذشته آن‌طرف سقف/کف کندل شکست؛ room < 1R → معامله نمی‌شود.
۵) خروج: ۵۰٪ در 1R، حد ضرر به ورود، بقیه در min(مانع، 2R).
python -m ml.xrp_bonode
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
from .xrp_method import simulate  # noqa: E402
from .zones_bo4h import OUT  # noqa: E402

SYM = os.environ.get("SYMBOL", "XRPUSDT")


def node_in_candle(m15, bt, sign, body):
    c = m15.loc[bt: bt + pd.Timedelta("3h45min")]
    hi, lo, op, cl = c.high.values, c.low.values, c.open.values, c.close.values
    best = None
    for i in range(len(c)):
        for j in range(i + 2, len(c)):
            top, bot = hi[i:j + 1].max(), lo[i:j + 1].min()
            if top - bot > 0.40 * body:
                break
            if sign * (cl[j] - op[i]) > 0.25 * body:
                continue
            key = (j - i + 1, -(top - bot))
            if best is None or key > best[0]:
                best = (key, i, j, bot, top)
    if best is None:
        return None
    _, i, j, bot, top = best
    return {"t_from": c.index[i], "t_to": c.index[j] + pd.Timedelta("15min"), "lo": float(bot), "hi": float(top)}


def obstacle(h4, bt, sign, beyond, E):
    p = h4.loc[bt - pd.Timedelta(days=100): bt - pd.Timedelta("4h")]
    v = (p.high if sign == 1 else p.low).values
    K = 84
    obs = [v[i] for i in range(len(p) - K)
           if (sign == 1 and v[i] == v[max(0, i - K): i + K + 1].max() and v[i] > beyond) or
           (sign == -1 and v[i] == v[max(0, i - K): i + K + 1].min() and v[i] < beyond)]
    return (min(obs) if sign == 1 else max(obs)) if obs else None


def main():
    d = OUT / "coin"
    h1 = pd.read_csv(d / f"{SYM}_1h.csv.gz", index_col=0, parse_dates=True)
    m15 = pd.read_csv(d / f"{SYM}_15m.csv.gz", index_col=0, parse_dates=True)
    a1 = atr(h1)
    h4 = h1.resample("4h").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    bos = [x for x in dedup(breakouts(h4)) if 200 < x["b"] < len(h4) - 2]
    rows = []
    with PdfPages(OUT / f"{SYM.lower()}_bonode.pdf") as pdf:
        for n, x in enumerate(bos, 1):
            bt, sign = x["time"], x["dir"]
            b4 = h4.loc[bt]
            body = abs(b4.close - b4.open)
            nd = node_in_candle(m15, bt, sign, body)
            row = {"n": n, "breakout": str(bt), "dir": "long" if sign == 1 else "short"}
            if nd is None:
                row["decision"] = "no node inside candle"
            else:
                E = nd["hi"] if sign == 1 else nd["lo"]
                S = (nd["lo"] if sign == 1 else nd["hi"]) - sign * 0.1 * a1.asof(bt)
                R = abs(E - S)
                beyond = b4.high if sign == 1 else b4.low
                ob = obstacle(h4, bt, sign, beyond, E)
                room = abs(ob - E) / R if ob is not None else np.inf
                tgt = E + sign * 2 * R if room >= 2 else (ob if ob is not None else E + sign * 2 * R)
                row.update({"node": [nd["lo"], nd["hi"]], "node_pos_in_candle": round(((nd["lo"] + nd["hi"]) / 2 - b4.low) / (b4.high - b4.low), 2),
                            "entry": float(E), "stop": float(S), "risk_pct": round(R / E * 100, 2),
                            "obstacle": None if ob is None else float(ob), "room_R": round(room, 2) if np.isfinite(room) else "open",
                            "target": float(tgt)})
                if room < 1:
                    row["decision"] = "NO: room < 1R"
                else:
                    row["decision"] = "TRADE"
                    row.update({k: (str(v) if isinstance(v, pd.Timestamp) else v)
                                for k, v in simulate(m15, bt + pd.Timedelta("4h"), sign, E, S, tgt).items()})
            rows.append(row)
            for tf, dd, w, a, b in (("1h", h1, 0.03, bt - pd.Timedelta(hours=72), None), ("15m", m15, 0.0075, bt - pd.Timedelta(hours=12), None)):
                end = (pd.Timestamp(row["exit"]) + pd.Timedelta(hours=6)) if row.get("exit") else bt + pd.Timedelta(days=2)
                if tf == "15m":
                    end = min(end, bt + pd.Timedelta(hours=36))
                fig, ax = plt.subplots(figsize=(11.7, 8.3))
                draw(ax, dd.loc[a:end], w)
                ax.axvspan(bt, bt + pd.Timedelta("4h"), color="royalblue", alpha=.08)
                if nd:
                    ax.add_patch(Rectangle((nd["t_from"], nd["lo"]), nd["t_to"] - nd["t_from"], nd["hi"] - nd["lo"], color="gold", alpha=.5))
                    for y, c in ((row["entry"], "black"), (row["stop"], "red"), (row["entry"] + sign * abs(row["entry"] - row["stop"]), "green"), (row["target"], "darkgreen")):
                        ax.hlines(y, bt + pd.Timedelta("4h"), end, color=c, ls="--", lw=1)
                    if row.get("obstacle"):
                        ax.axhline(row["obstacle"], color="purple", ls=":", lw=1)
                    if row.get("fill"):
                        ax.plot([pd.Timestamp(row["fill"])], [row["entry"]], "k^" if sign == 1 else "kv", ms=9)
                ax.set_title(f"[{tf}] {SYM} #{n} {row['dir'].upper()} breakout candle {bt:%Y-%m-%d %H:%M} (blue band) | node = gold | {row['decision']}"
                             + (f" | {row.get('result')} {row.get('r'):+}R" if row.get("decision") == "TRADE" else ""), fontsize=8.5)
                ax.yaxis.set_major_locator(MaxNLocator(nbins=22))
                ax.yaxis.tick_right()
                ax.grid(alpha=.25)
                fig.autofmt_xdate()
                pdf.savefig(fig)
                plt.close(fig)
    (OUT / f"{SYM.lower()}_bonode.json").write_text(json.dumps(rows, indent=1, default=str))
    for r in rows:
        print(r["n"], r["breakout"][:16], r["dir"], r["decision"], r.get("node_pos_in_candle"), r.get("risk_pct"), r.get("room_R"), r.get("result", ""), r.get("r", ""))
    F = [r for r in rows if r["decision"] == "TRADE" and r.get("result") != "not filled"]
    print(f"trades {sum(r['decision'] == 'TRADE' for r in rows)}, filled {len(F)}, total {sum(r['r'] for r in F):+.2f}R; "
          f"wins {sum(r['r'] > 0 for r in F)}, stops {sum(r['r'] < 0 for r in F)}")


if __name__ == "__main__":
    main()
