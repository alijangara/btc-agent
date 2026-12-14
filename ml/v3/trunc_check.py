"""Acceptance test (b): compare point-in-time trade lists with data cut at 2025-06-30 against full data.
Every signal record whose fill is before the cut must exist in the full run with identical entry, stop and target;
every trade that exited before the cut must have the same exit time, status and exit price. Red lines activated
before the cut must be identical. No profit figures are read.
python -m ml.v3.trunc_check   (reads v3_rec_*_cut_*.parquet and v3_rec_*_full16_*.parquet)
"""
import glob

import numpy as np
import pandas as pd

CUT = pd.Timestamp("2025-06-30T00:00Z")
OUT = "data/ml/v3/out/"


def load(pat):
    fs = sorted(glob.glob(OUT + pat))
    return pd.concat([pd.read_parquet(f) for f in fs]) if fs else pd.DataFrame()


def main():
    rep = []
    for v in ("primary", "secondary"):
        a, b = load(f"v3_rec_{v}_cut_*.parquet"), load(f"v3_rec_{v}_full16_*.parquet")
        for df in (a, b):
            for c in ("fill_t", "exit_t", "break_t"):
                df[c] = pd.to_datetime(df[c], utc=True, format="mixed", errors="coerce")
        key = ["sym", "line", "dir", "break_t"]
        a1 = a[a.fill_t < CUT]
        m = a1.merge(b, on=key, how="left", suffixes=("_cut", "_full"), indicator=True)
        missing = int((m._merge != "both").sum())
        both = m[m._merge == "both"]
        diffs = {}
        for c in ("fill_t", "E", "S", "T"):
            x, y = both[c + "_cut"], both[c + "_full"]
            if c == "fill_t":
                bad = ~(x == y)
            else:
                bad = ~((x.isna() & y.isna()) | np.isclose(x.astype(float), y.astype(float), rtol=1e-12, atol=0))
            diffs[c] = int(bad.sum())
        ex = both[both.exit_t_cut.notna() & (both.exit_t_cut < CUT) & (both.status_cut != "open")]
        diffs["exit_t"] = int((ex.exit_t_cut != ex.exit_t_full).sum())
        diffs["status"] = int((ex.status_cut != ex.status_full).sum())
        diffs["exit_px"] = int((~((ex.exit_px_cut.isna() & ex.exit_px_full.isna()) |
                                  np.isclose(ex.exit_px_cut.astype(float), ex.exit_px_full.astype(float)))).sum())
        sk = both[both.status_cut.isin(["against 1h trend", "no room (<1R)", "not in universe"])]
        diffs["skip_status"] = int((sk.status_cut != sk.status_full).sum())
        # full-run records filling before the cut that the cut run lacks
        b1 = b[b.fill_t < CUT].merge(a, on=key, how="left", indicator=True)
        extra = int((b1._merge != "both").sum())
        la, lb = load(f"v3_lines_cut_*.parquet"), load(f"v3_lines_full16_*.parquet")
        la, lb = la[la.version == v], lb[lb.version == v]
        la["act_t"] = pd.to_datetime(la.act_t, utc=True)
        lb["act_t"] = pd.to_datetime(lb.act_t, utc=True)
        la1 = la[la.act_t < CUT][["inst", "p", "act_t"]]
        lb1 = lb[lb.act_t < CUT][["inst", "p", "act_t"]]
        ml = la1.merge(lb1, on=["inst", "p", "act_t"], how="outer", indicator=True)
        rep.append({"version": v, "records_before_cut": len(a1), "missing_in_full": missing,
                    "extra_in_full": extra, **{f"diff_{k}": x for k, x in diffs.items()},
                    "exits_before_cut": len(ex), "red_lines_before_cut_cut": len(la1),
                    "red_lines_before_cut_full": len(lb1), "red_line_mismatch": int((ml._merge != "both").sum()),
                    "instruments": a.inst.nunique() if "inst" in a else None})
    r = pd.DataFrame(rep)
    r.to_csv(OUT + "acceptance_truncation.csv", index=False)
    print(r.T.to_string())


if __name__ == "__main__":
    main()
