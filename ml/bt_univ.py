"""بک‌تست v2 (بدون تغییر) روی یک دسته از فهرست بازارها، داخل GitHub Actions؛ دادهٔ خام بعد از تست پاک می‌شود
و فقط نتیجه ذخیره می‌شود: data/ml/bt_univ_<k>.csv
python -m ml.bt_univ K N    (دستهٔ K از N دسته؛ فقط بازارهای ok و جدید)
"""
import sys
import time
import traceback
from datetime import datetime, timezone

import pandas as pd

from . import bt_zones_all as B
from .history import btc_hourly
from .zones_bo4h import OUT


def main():
    k, n = int(sys.argv[1]), int(sys.argv[2])
    u = pd.read_csv(OUT / "bt_univ_list.csv")
    syms = u[u.ok & ~u.done].sym.tolist()[k::n]
    out, t0 = [], time.time()
    d = OUT / "coin"
    for sym in syms:
        try:
            h1 = btc_hourly(datetime(2023, 6, 1, tzinfo=timezone.utc), "1h", sym)
            h1[["open", "high", "low", "close", "volume"]].to_csv(d / f"{sym}_1h.csv.gz", compression="gzip")
            m5 = btc_hourly(datetime(2023, 9, 20, tzinfo=timezone.utc), "5m", sym)
            m5[["open", "high", "low", "close"]].round(8).to_csv(d / f"{sym}_5m.csv.gz", compression="gzip")
            df = B.run_coin(sym)[0]
            df["sym"] = sym
            out.append(df)
            x = df[df.r.notna()] if "r" in df else df.iloc[0:0]
            print(sym, len(x), round(x.r.sum(), 1) if len(x) else 0, f"{time.time() - t0:.0f}s", flush=True)
        except Exception:
            print(sym, "ERROR", traceback.format_exc().splitlines()[-1], flush=True)
        finally:
            for f in (d / f"{sym}_1h.csv.gz", d / f"{sym}_5m.csv.gz"):
                f.unlink(missing_ok=True)
        if out:
            pd.concat(out).drop(columns=["others"], errors="ignore").to_csv(OUT / f"bt_univ_{k}.csv", index=False)


if __name__ == "__main__":
    main()
