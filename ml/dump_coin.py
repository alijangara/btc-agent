"""دادهٔ یک ارز تازه برای بررسی دستی: کندل‌های 1h و 15m و فهرست کندل‌های شکست 4h.
python -m ml.dump_coin   (SYMBOL پیش‌فرض XRPUSDT، از ۲۰۲۴)
"""
import os
from datetime import datetime, timezone

from .breakout import breakouts
from .history import btc_hourly
from .label_batch3 import dedup
from .zones_bo4h import OUT
from .zones_v6 import ohlc

SYM = os.environ.get("SYMBOL", "XRPUSDT")


def main():
    start = datetime(2024, 1, 1, tzinfo=timezone.utc)
    h1 = btc_hourly(start, "1h", SYM)
    m15 = btc_hourly(start, "15m", SYM)
    d = OUT / "coin"
    d.mkdir(parents=True, exist_ok=True)
    h1.to_csv(d / f"{SYM}_1h.csv.gz", compression="gzip")
    m15.to_csv(d / f"{SYM}_15m.csv.gz", compression="gzip")
    bo = dedup(breakouts(ohlc(h1, "4h")))
    with open(d / f"{SYM}_breakouts.txt", "w") as f:
        for x in bo:
            f.write(f"{x['time']} {'up' if x['dir'] == 1 else 'down'} level {x['level']:.4f} dist {x['dist_atr']:.1f}ATR\n")
    print(SYM, len(h1), len(m15), "breakouts", len(bo))


if __name__ == "__main__":
    main()
