"""Print recent candles of one coin to the log (read-only)."""
import base64
import gzip
import os

import pandas as pd

import ml.paper.live as L

sym = os.environ.get("SYM") or "DOGEUSDT"
for iv, days in (("1h", 200), ("5m", 12)):
    d = L._fetch(sym, iv, pd.Timestamp.now(tz="UTC").floor("1h") - pd.Timedelta(days=days))
    b = base64.b64encode(gzip.compress(d.to_csv().encode())).decode()
    for i in range(0, len(b), 4000):
        print(f"B64,{iv},{i // 4000},{b[i:i + 4000]}", flush=True)
