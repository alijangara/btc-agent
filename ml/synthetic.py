"""دادهٔ ساختگی با همان شکل دادهٔ واقعی، فقط برای تست کد (نتایجش معنای بازاری ندارد)."""
import numpy as np
import pandas as pd


def make(seed=0):
    rng = np.random.default_rng(seed)
    end = pd.Timestamp.now(tz="UTC").floor("h") - pd.Timedelta(hours=1)
    idx = pd.date_range(pd.Timestamp("2018-01-01", tz="UTC"), end, freq="1h")
    n = len(idx)
    vol = np.empty(n)
    vol[0] = 0.006
    shocks = rng.standard_normal(n)
    for i in range(1, n):                       # نوسان خوشه‌ای ساده (شبیه GARCH)
        vol[i] = np.sqrt(0.000002 + 0.05 * (vol[i - 1] * shocks[i - 1]) ** 2 + 0.93 * vol[i - 1] ** 2)
    r = vol * shocks
    close = 15000 * np.exp(np.cumsum(r))
    open_ = np.r_[close[0], close[:-1]]
    wig = np.abs(rng.normal(0, 1, n)) * vol * close * 0.7
    h = pd.DataFrame({"open": open_, "high": np.maximum(open_, close) + wig, "low": np.minimum(open_, close) - wig,
                      "close": close, "volume": rng.uniform(500, 3000, n)}, index=idx)
    h["quote_volume"] = h.volume * h.close
    dv_idx = idx[idx >= "2021-03-24"]
    dvol = pd.DataFrame({"dvol": pd.Series(vol, index=idx).rolling(720, min_periods=1).mean().loc[dv_idx].values
                         * np.sqrt(24 * 365) * 100 * rng.uniform(0.9, 1.2, len(dv_idx))}, index=dv_idx)
    f_idx = idx[idx >= "2023-05-01"]
    funding = pd.DataFrame({"funding": rng.normal(0.00001, 0.00002, len(f_idx))}, index=f_idx)
    d_idx = pd.date_range(pd.Timestamp("2018-02-01", tz="UTC"), idx[-1].normalize(), freq="1D")
    fng = pd.DataFrame({"fng": np.clip(50 + np.cumsum(rng.normal(0, 4, len(d_idx))) % 80, 5, 95)}, index=d_idx)
    b_idx = pd.bdate_range(pd.Timestamp("2016-01-01", tz="UTC"), idx[-1].normalize())
    macro = pd.DataFrame({k: base * np.exp(np.cumsum(rng.normal(0, s, len(b_idx))))
                          for k, base, s in (("DXY", 95, 0.004), ("Nasdaq100_fut", 5000, 0.012),
                                             ("SP500_fut", 2000, 0.01), ("Gold", 1200, 0.008),
                                             ("US10Y", 2.0, 0.02), ("USDJPY", 110, 0.004))}, index=b_idx)
    return {"btc_1h": h, "dvol": dvol, "funding": funding, "fng": fng, "macro": macro}


def make_15m(h1_unused=None, seed=1):
    """مسیر ۱۵ دقیقه‌ای ساختگی؛ کندل ۱ ساعته از همین ساخته می‌شود تا با هم سازگار باشند."""
    rng = np.random.default_rng(seed)
    end = pd.Timestamp.now(tz="UTC").floor("h") - pd.Timedelta(hours=1)
    idx = pd.date_range(pd.Timestamp("2018-01-01", tz="UTC"), end, freq="15min")
    n = len(idx)
    shocks = rng.standard_normal(n)
    vol = np.empty(n)
    vol[0] = 0.003
    for i in range(1, n):
        vol[i] = np.sqrt(0.0000005 + 0.05 * (vol[i - 1] * shocks[i - 1]) ** 2 + 0.93 * vol[i - 1] ** 2)
    close = 15000 * np.exp(np.cumsum(vol * shocks))
    open_ = np.r_[close[0], close[:-1]]
    wig = np.abs(rng.normal(0, 1, n)) * vol * close * 0.5
    m = pd.DataFrame({"open": open_, "high": np.maximum(open_, close) + wig, "low": np.minimum(open_, close) - wig,
                      "close": close, "volume": rng.uniform(100, 800, n)}, index=idx)
    return m


def hourly_from_15m(m):
    h = m.resample("1h").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
    h["quote_volume"] = h.volume * h.close
    return h
