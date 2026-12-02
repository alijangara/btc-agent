"""PDF: ادامهٔ ۴۲ چارت (بعد از کندل شکست) با ناحیه‌های خود کاربر و نتیجهٔ معامله روی هر ناحیه.
خط عمودی خاکستری = جایی که چارت خام قطع شده بود. جعبهٔ قرمز = ناحیهٔ کاربر.
python -m ml.user_zones_pdf
"""
import json
from datetime import timedelta

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

from .bo4h_pdf import draw  # noqa: E402
from .history import btc_hourly  # noqa: E402
from .zones_bo4h import OUT  # noqa: E402


def main():
    K = {k["n"]: k for k in json.load(open(OUT / "bo4h_clean_key.json"))}
    S = pd.read_csv(OUT / "bo4h_user_zones_sim.csv", parse_dates=["breakout_time", "fill_time", "exit_time"])
    first = min(pd.Timestamp(k["chart_from"]) for k in K.values())
    h1 = btc_hourly((first - timedelta(days=1)).to_pydatetime(), "1h")
    with PdfPages(OUT / "bo4h_user_zones_results.pdf") as pdf:
        for n in range(1, 43):
            k, rows = K[n], S[S.n == n]
            t0, cut = pd.Timestamp(k["chart_from"]), pd.Timestamp(k["chart_to"])
            ends = [x for x in rows.exit_time.dropna()]
            t1 = (max(ends) + pd.Timedelta(hours=24)) if ends else cut + pd.Timedelta(days=7)
            d = h1.loc[t0:t1]
            fig, ax = plt.subplots(figsize=(11.7, 8.3))
            draw(ax, d, 0.03)
            ax.axvline(cut, color="gray", ls="--", lw=1)
            titles = []
            for _, r in rows[rows.marked].iterrows():
                tf = pd.Timestamp(r.t_from, tz="UTC")
                ax.add_patch(Rectangle((tf, r.lo), cut - tf, r.hi - r.lo, fill=False, ec="#db3425", lw=1.5))
                if pd.notna(r.fill_time):
                    sign, risk = r.dir, abs(r.fill - r.stop)
                    for y, c, lab in ((r.fill, "black", "entry"), (r.stop, "red", "stop"),
                                      (r.fill + sign * risk, "green", "1R"), (r.fill + sign * 2 * risk, "darkgreen", "2R")):
                        ax.hlines(y, r.fill_time, r.exit_time, color=c, lw=1.1, ls="--")
                        ax.text(r.exit_time, y, f" {lab} {y:.0f}", color=c, fontsize=8, va="center")
                    ax.plot([r.fill_time], [r.fill], marker="^" if sign == 1 else "v", color="black", ms=9)
                    ax.plot([r.exit_time], [r.fill + sign * risk * {"target": 2, "stop": -1}.get(r.result, 0)],
                            marker="x", color="black", ms=9)
                res = {"target": "TARGET (+1.5R)", "stop": "STOP (-1R)", "half_then_be": "1R then BE (+0.5R)",
                       "not filled": "not filled"}.get(r.result, r.result)
                titles.append(f"zone {int(r.box)}: {res}")
            if not titles:
                titles = ["no zone marked"]
            ax.set_title(f"{n}   {'LONG' if k['dir'] == 1 else 'SHORT'}   " + "   |   ".join(titles), fontsize=11)
            ax.yaxis.set_major_locator(MaxNLocator(nbins=20))
            ax.yaxis.tick_right()
            ax.grid(alpha=0.25)
            fig.autofmt_xdate()
            pdf.savefig(fig)
            plt.close(fig)
    print("done")


if __name__ == "__main__":
    main()
