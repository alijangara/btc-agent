"""نسخهٔ ۲ گره‌ها: قوانین از قبل ثابت‌شده، روی همان معاملات شبیه‌سازی‌شده (data/ml/zone_trades.csv.gz).
۱) فیلتر روند: تقاضا فقط بالای EMA ۵۰ روزه (۱۲۰۰ ساعته)، عرضه فقط زیر آن  → trend_1200 > 0
۲) خروج قوی: حرکت خروج ≥ ۲ برابر ارتفاع گره → config m2 (شامل گره‌های m3 هم می‌شود)
۳) حد ضرر ≥ ۰٫۸٪ تا کارمزد زیر 0.1R بماند
python -m ml.zones_v2
"""
import numpy as np
import pandas as pd

from btc_agent.config import DATA_DIR

from .zones import SELECTION_END, TARGET_NAMES, stats

OUT = DATA_DIR / "ml"


def main():
    t = pd.read_csv(OUT / "zone_trades.csv.gz", parse_dates=["fill_time", "zone_formed"])
    sel_end = SELECTION_END.tz_localize(None) if t.fill_time.dt.tz is None else SELECTION_END
    L = ["# Zones v2 — pre-registered rules", "",
         "Rules fixed BEFORE looking: trend filter (long above / short below 50-day EMA), departure ≥ 2× zone height, "
         "stop distance ≥ 0.8%. Realistic costs. Selection = up to 2022, confirmation = 2023+.", ""]
    for edge in ("wick", "body"):
        g = t[(t.config == f"{edge}|m2") & (t.trend_1200 > 0) & (t.risk_pct >= 0.8)]
        L += [f"## {edge} edges (n = {len(g)})", "",
              "| side | target | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. win% | conf. PF | years + |",
              "|---|---|---|---|---|---|---|---|---|"]
        for side, gs in (("both", g), ("long", g[g.dir == 1]), ("short", g[g.dir == -1])):
            for tn in TARGET_NAMES:
                col = f"r_{tn}"
                se, co = stats(gs[gs.fill_time <= sel_end][col]), stats(gs[gs.fill_time > sel_end][col])
                yearly = gs.groupby(gs.fill_time.dt.year)[col].mean()
                L.append(f"| {side} | {tn} | {se.get('n', 0)} | {se.get('avg_r', float('nan')):+.3f} ({se.get('t_stat')}) | "
                         f"{co.get('n', 0)} | {co.get('avg_r', float('nan')):+.3f} ({co.get('t_stat')}) | {co.get('win_pct')} | "
                         f"{co.get('profit_factor')} | {int((yearly > 0).sum())}/{int(yearly.notna().sum())} |")
        both = g.sort_values("fill_time")
        L += ["", "By year (both sides, 2R): " + "; ".join(
            f"{y}: n={len(x)}, {x['r_2R'].mean():+.2f}R" for y, x in both.groupby(both.fill_time.dt.year)), ""]
    md = "\n".join(L)
    (OUT / "zones_v2.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
