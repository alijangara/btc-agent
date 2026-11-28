"""دادهٔ ساختگی برای تست بدون اینترنت (فقط برای اطمینان از سالم بودن کد، نه تحلیل واقعی)."""
from datetime import datetime, timezone

import numpy as np
import pandas as pd


def _candles(freq, n, seed):
    rng = np.random.default_rng(seed)
    end = pd.Timestamp(datetime.now(timezone.utc)).floor("h")
    idx = pd.date_range(end=end, periods=n, freq=freq, tz="UTC")
    step = 0.006 if freq == "1h" else 0.03
    close = 90000 * np.exp(np.cumsum(rng.normal(0, step, n)))
    open_ = np.r_[close[0], close[:-1]]
    wig = np.abs(rng.normal(0, step / 2, n)) * close
    return pd.DataFrame({"open": open_, "high": np.maximum(open_, close) + wig,
                         "low": np.minimum(open_, close) - wig, "close": close,
                         "volume": rng.uniform(500, 3000, n)}, index=idx)


def patch(C):
    C.binance_klines = lambda interval="1h", total=1440: _candles("1h" if interval == "1h" else "1D", total, 1 if interval == "1h" else 2)
    C.coinbase_premium = lambda h1: {"premium_now_pct": 0.03, "premium_24h_avg_pct": 0.02}
    C.hyperliquid_btc = lambda: {"funding_annualized_pct": 12.5, "open_interest_btc": 30000.0, "mark_price": 90000}
    C.deribit_perp = lambda: {"funding_annualized_pct": 9.1, "open_interest_usd": 1.0e9}
    C.deribit_dvol = lambda: {"dvol": 48.0, "dvol_7d_avg": 46.0, "dvol_24h_change": 1.2}
    C.deribit_options = lambda: {"put_call_oi_ratio": 0.62, "key_expiry": "2026-12-04", "max_pain": 92000}
    C.macro = lambda d: {"DXY": {"chg_1d_pct": 0.2, "corr_30d_with_btc": -0.3},
                         "Nasdaq100_fut": {"chg_1d_pct": 0.6, "corr_30d_with_btc": 0.45}}
    C.fear_greed = lambda: {"value": 28, "label": "Fear", "week_ago": 22}
    C.economic_calendar = lambda hours_ahead=36: [{"time_utc": "Mon 15:00", "event": "ISM Manufacturing PMI",
                                                   "impact": "High", "forecast": "48.5", "previous": "48.7"}]
    C.news = lambda since_hours=24: []
