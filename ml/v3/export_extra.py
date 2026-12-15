"""Step 7 extras: skipped signals export, skip-reason counts, line diagnostics, v2-green match rate.
python -m ml.v3.export_extra  -> data/ml/v3/out/report/{skipped_signals_v3_*.csv, skip_reasons.csv, line_diag.csv, green_match.csv}
"""
import glob
from pathlib import Path

import pandas as pd

OUT = Path("data/ml/v3/out")
REP = OUT / "report"
DONE = ("stop", "trail", "be+0.3", "target", "delisted close", "open")


def load(name):
    fs = sorted(glob.glob(str(OUT / f"{name}_full_*.parquet")))
    return pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True) if fs else pd.DataFrame()


def main():
    reasons = []
    for v in ("primary", "secondary"):
        rec = load(f"v3_rec_{v}")
        sk = rec[~rec.status.isin(DONE)]
        sk.to_csv(REP / f"skipped_signals_v3_{v}.csv", index=False)
        for (side, st), n in rec.groupby([rec.dir.map({1: "long", -1: "short"}), "status"]).size().items():
            reasons.append({"version": v, "side": side, "status": st, "n": int(n)})
    pd.DataFrame(reasons).to_csv(REP / "skip_reasons.csv", index=False)
    dg = load("v3_diag")
    if len(dg):
        dg["open_zone_share"] = dg.hours_open_zone / dg.hours
        dg["green_change_share"] = dg.days_changed / dg.days
        dg.to_csv(REP / "line_diag.csv", index=False)
        print(dg[["open_zone_share", "green_change_share"]].describe().round(3).to_string())
    m = load("v3_match")
    if len(m):
        g = m.groupby("inst")[["v2_lines", "matched"]].sum()
        g["rate"] = g.matched / g.v2_lines
        g.to_csv(REP / "green_match.csv")
        print("overall v2-green match rate", round(m.matched.sum() / m.v2_lines.sum(), 3), "instruments", len(g))
    lines = load("v3_lines")
    if len(lines):
        print("red lines activated:", len(lines), "columns:", list(lines.columns)[:12])
    print(pd.DataFrame(reasons).pivot_table(index="status", columns=["version", "side"], values="n").to_string())


if __name__ == "__main__":
    main()
