"""کندل‌های ۵ دقیقه‌ای یک ارز برای یک بازه: data/ml/coin/<SYM>_5m.csv.gz
python -m ml.dump_m5 BTCUSDT,ETHUSDT 2023-09-20 2026-12-31
"""
import sys
from datetime import datetime, timezone

from .history import btc_hourly
from .zones_bo4h import OUT


def main():
    syms, a, b = sys.argv[1].split(","), sys.argv[2], sys.argv[3]
    for sym in syms:
        m5 = btc_hourly(datetime.fromisoformat(a).replace(tzinfo=timezone.utc), "5m", sym)
        m5 = m5[:b]
        m5[["open", "high", "low", "close"]].round(6).to_csv(OUT / "coin" / f"{sym}_5m.csv.gz", compression="gzip")
        print(sym, len(m5), m5.index[0], m5.index[-1], flush=True)


if __name__ == "__main__":
    main()
