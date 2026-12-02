"""PDF: ناحیهٔ کاربر (قرمز) و ناحیهٔ مدل (آبی) روی همان چارت‌های خام. python -m ml.learn_zones_pdf"""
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
    Z = {z["n"]: z for z in json.load(open(OUT / "bo4h_user_zones.json"))}
    P = json.load(open(OUT / "learn_zones_picks.json"))
    first = min(pd.Timestamp(k["chart_from"]) for k in K.values())
    h1 = btc_hourly((first - timedelta(days=1)).to_pydatetime(), "1h")
    with PdfPages(OUT / "learn_zones.pdf") as pdf:
        for n in sorted(int(x) for x in P):
            k = K[n]
            t0, t1 = pd.Timestamp(k["chart_from"]), pd.Timestamp(k["chart_to"])
            d = h1.loc[t0:t1 - pd.Timedelta("1h")]
            fig, ax = plt.subplots(figsize=(11.7, 8.3))
            draw(ax, d, 0.03)
            for b in Z[n]["boxes"]:
                tf = pd.Timestamp(b["t_from"], tz="UTC")
                ax.add_patch(Rectangle((tf, b["lo"]), t1 - tf, b["hi"] - b["lo"], fill=False, ec="#db3425", lw=2))
            p = P[str(n)]
            ts = pd.Timestamp(p["t_from"])
            ax.add_patch(Rectangle((ts, p["lo"]), t1 - ts, p["hi"] - p["lo"], color="royalblue", alpha=0.25))
            ax.set_title(f"{n}   red = your zone   blue = model zone", fontsize=11)
            ax.yaxis.set_major_locator(MaxNLocator(nbins=20))
            ax.yaxis.tick_right()
            ax.grid(alpha=0.25)
            fig.autofmt_xdate()
            pdf.savefig(fig)
            plt.close(fig)


if __name__ == "__main__":
    main()
