"""کندل‌های 1h چند ارز از ۲۰۱۸ (یا از شروع معاملات) برای کار محلی: data/ml/coin/<SYM>_1h.csv.gz
python -m ml.dump_h1 BTCUSDT ETHUSDT SOLUSDT XRPUSDT
"""
import sys
from datetime import datetime, timezone

from .history import btc_hourly
from .zones_bo4h import OUT


def main():
    d = OUT / "coin"
    d.mkdir(parents=True, exist_ok=True)
    for sym in sys.argv[1:] or ["BTCUSDT"]:
        h1 = btc_hourly(datetime(2018, 1, 1, tzinfo=timezone.utc), "1h", sym)
        h1[["open", "high", "low", "close", "volume"]].to_csv(d / f"{sym}_1h.csv.gz", compression="gzip")
        print(sym, len(h1), h1.index[0], h1.index[-1])


if __name__ == "__main__":
    main()
