"""کندل‌های ۵ دقیقه‌ای یک ارز برای یک بازه: data/ml/coin/<SYM>_5m.csv.gz
python -m ml.dump_m5 BTCUSDT 2026-01-25 2026-09-01
"""
import sys
from datetime import datetime, timezone

from .history import btc_hourly
from .zones_bo4h import OUT


def main():
    sym, a, b = sys.argv[1], sys.argv[2], sys.argv[3]
    m5 = btc_hourly(datetime.fromisoformat(a).replace(tzinfo=timezone.utc), "5m", sym)
    m5 = m5[:b]
    m5[["open", "high", "low", "close", "volume"]].to_csv(OUT / "coin" / f"{sym}_5m.csv.gz", compression="gzip")
    print(sym, len(m5), m5.index[0], m5.index[-1])


if __name__ == "__main__":
    main()
