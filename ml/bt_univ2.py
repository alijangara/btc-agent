"""آزمون مدیریت خروج و تعداد معامله روی همهٔ ۱۱۵ ارز (کاربر ۲۰۲۶-۱۲-۱۳).
F0 پایه v2 | F1 حداقل جا 1R | F2 برگشت دوم | F3 هر دو.
روی معاملات F0 مدیریت‌های M0..M7 دوباره شبیه‌سازی می‌شود (ستون‌های r_M*).
python -m ml.bt_univ2 K N  → data/ml/bt_univ2_<K>.csv
"""
import sys
import time
import traceback
from datetime import datetime, timezone

import pandas as pd

from . import bt_strategy as S
from . import bt_zones_all as B
from .history import btc_hourly
from .zones_bo4h import OUT

FV = {"F0": (1, 1.5), "F1": (1, 1.0), "F2": (2, 1.5), "F3": (2, 1.0)}
MV = {"M0": (1.0, 0.5, 0.3, 0.7), "M1": (1.0, 0.0, 0.3, 0.7), "M2": (1.0, 0.5, 0.3, 1.0), "M3": (1.0, 0.5, 0.3, 0.5),
      "M4": (1.5, 0.5, 0.3, 0.7), "M5": (1.0, 0.0, 0.3, 1.0), "M6": (1.0, 0.0, 0.3, 1.5), "M7": (1.0, 0.0, 0.3, 1e9)}


def main():
    k, n = int(sys.argv[1]), int(sys.argv[2])
    u = pd.read_csv(OUT / "bt_univ_list.csv")
    syms = u[u.ok].sym.tolist()[k::n]
    d = OUT / "coin"
    out, t0 = [], time.time()
    for sym in syms:
        got = []
        try:
            if not (d / f"{sym}_5m.csv.gz").exists():
                h1 = btc_hourly(datetime(2023, 6, 1, tzinfo=timezone.utc), "1h", sym)
                h1[["open", "high", "low", "close", "volume"]].to_csv(d / f"{sym}_1h.csv.gz", compression="gzip")
                m5 = btc_hourly(datetime(2023, 9, 20, tzinfo=timezone.utc), "5m", sym)
                m5[["open", "high", "low", "close"]].round(8).to_csv(d / f"{sym}_5m.csv.gz", compression="gzip")
                got = [d / f"{sym}_1h.csv.gz", d / f"{sym}_5m.csv.gz"]
            for fv, (rm, mr) in FV.items():
                B.RET_MAX, B.MIN_ROOM = rm, mr
                df, _, _, m5 = B.run_coin(sym)
                df = df.drop(columns=["others"], errors="ignore")
                df["sym"], df["var"] = sym, fv
                if fv == "F0" and "r" in df:
                    for mv, (pr, pf, be, tr) in MV.items():
                        S.PART_R, S.PART_FRAC, S.BE_R, S.TRAIL_R = pr, pf, be, tr
                        col = []
                        for _, t in df.iterrows():
                            if pd.isna(t.get("r")):
                                col.append(None)
                                continue
                            col.append(S.simulate(m5, int(t.fill_i), int(t.dir), t.E, t.S,
                                                  None if pd.isna(t["T"]) else t["T"], {}, set())[0])
                        df[f"r_{mv}"] = col
                    S.PART_R, S.PART_FRAC, S.BE_R, S.TRAIL_R = MV["M0"]
                out.append(df)
            print(sym, f"{time.time() - t0:.0f}s", flush=True)
        except Exception:
            print(sym, "ERROR", traceback.format_exc().splitlines()[-1], flush=True)
        finally:
            for f in got:
                f.unlink(missing_ok=True)
        if out:
            pd.concat(out).to_csv(OUT / f"bt_univ2_{k}.csv", index=False)


if __name__ == "__main__":
    main()
