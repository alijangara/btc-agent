from datetime import datetime, timezone
import pandas as pd
from ml.history import btc_hourly
m=btc_hourly(datetime(2026,12,1,22,tzinfo=timezone.utc),"1m")
print(m.loc["2026-12-02 02:30":"2026-12-02 03:30"].low.nsmallest(5))
print(m.loc["2026-12-02 02:30":"2026-12-02 03:00"].high.max(), m.high.max(), m.index[-1])
