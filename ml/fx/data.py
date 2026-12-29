"""Gold and forex prices from Dukascopy's free datafeed (BID side), for the gold/FX paper account.

History of 1-hour bars: monthly files  {sym}/{Y}/{M-1:02d}/BID_candles_hour_1.bi5
Recent 1-minute bars:   daily files    {sym}/{Y}/{M-1:02d}/{D:02d}/BID_candles_min_1.bi5   (complete days)
Today:                  hourly ticks   {sym}/{Y}/{M-1:02d}/{D:02d}/{H:02d}h_ticks.bi5         (complete hours)
Dukascopy publishes a file after its period ends, so the newest data is up to about an hour old.

python -m ml.fx.data probe
"""
import json
import lzma
import random
import struct
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import requests

BASE = "https://datafeed.dukascopy.com/datafeed"
MAJORS = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF", "NZDUSD"]
CROSSES = ["EURGBP", "EURJPY", "EURCHF", "EURAUD", "EURCAD", "EURNZD", "GBPJPY", "GBPCHF", "GBPAUD", "GBPCAD",
           "GBPNZD", "AUDJPY", "AUDCHF", "AUDCAD", "AUDNZD", "CADJPY", "CADCHF", "CHFJPY", "NZDJPY", "NZDCHF",
           "NZDCAD"]
INSTRUMENTS = ["XAUUSD"] + MAJORS + CROSSES
INDICES = ["NAS100USD", "US30USD", "SPX500USD"]  # only for the OANDA agent (user, 29 Dec 2026)
HIST_FROM = date(2012, 1, 1)
RECENT_DAYS = 35
AGG = {"open": "first", "high": "max", "low": "min", "close": "last"}

# typical retail spread in pips (gold: in dollars); pip = 0.01 for JPY pairs, 0.0001 otherwise
SPREAD_PIPS = {"EURUSD": 1.0, "GBPUSD": 1.4, "USDJPY": 1.2, "AUDUSD": 1.2, "USDCAD": 1.6, "USDCHF": 1.5,
               "NZDUSD": 1.7, "EURGBP": 1.4, "EURJPY": 1.8, "EURCHF": 2.0, "EURAUD": 2.4, "EURCAD": 2.5,
               "EURNZD": 3.5, "GBPJPY": 2.8, "GBPCHF": 3.0, "GBPAUD": 3.2, "GBPCAD": 3.4, "GBPNZD": 4.5,
               "AUDJPY": 2.0, "AUDCHF": 2.5, "AUDCAD": 2.4, "AUDNZD": 2.8, "CADJPY": 2.4, "CADCHF": 2.8,
               "CHFJPY": 2.8, "NZDJPY": 2.6, "NZDCHF": 3.0, "NZDCAD": 3.0}
GOLD_SPREAD = 0.35
INDEX_SPREAD = {"NAS100USD": 2.6, "US30USD": 3.5, "SPX500USD": 0.4}  # median on OANDA, Dec 2026


def point(sym):
    if sym in INDICES:
        return 10
    return 1000 if (sym.endswith("JPY") or sym.startswith("XAU")) else 100000


def pip(sym):
    if sym in INDICES:
        return INDEX_SPREAD[sym]
    return 0.01 if sym.endswith("JPY") else (0.1 if sym.startswith("XAU") else 0.0001)


def spread(sym):
    if sym in INDICES:
        return INDEX_SPREAD[sym]
    return GOLD_SPREAD if sym.startswith("XAU") else SPREAD_PIPS[sym] * pip(sym)


_tl = threading.local()


STATS = {"req": 0, "retry": 0, "fail": 0, "codes": {}}
PAUSE = 0.25  # seconds between requests: Dukascopy answers 503 to bursts


def _get(url):
    if not hasattr(_tl, "s"):
        _tl.s = requests.Session()
        _tl.s.headers["User-Agent"] = "Mozilla/5.0"
    for k in range(3):
        STATS["req"] += 1
        try:
            time.sleep(PAUSE)
            r = _tl.s.get(url, timeout=12)
            if r.status_code == 404:
                return b""  # no file (weekend, holiday, not published yet)
            if r.ok:
                return r.content
            STATS["codes"][r.status_code] = STATS["codes"].get(r.status_code, 0) + 1
        except requests.RequestException as e:
            STATS["codes"][type(e).__name__] = STATS["codes"].get(type(e).__name__, 0) + 1
        STATS["retry"] += 1
        time.sleep(1.5 * (k + 1) + random.random())
    STATS["fail"] += 1
    return None  # failed: try again next run


def _candles(raw, t0, sym):
    if raw is None:
        return None
    if not raw:
        return []
    b = lzma.decompress(raw)
    pt = point(sym)
    return [(t0 + pd.Timedelta(seconds=t), o / pt, h / pt, l_ / pt, c / pt, v)
            for t, o, c, l_, h, v in struct.iter_unpack(">iiiiif", b)]


def month_hours(sym, y, m):
    raw = _get(f"{BASE}/{sym}/{y}/{m - 1:02d}/BID_candles_hour_1.bi5")
    return _candles(raw, pd.Timestamp(y, m, 1, tz="UTC"), sym)


def day_minutes(sym, d):
    raw = _get(f"{BASE}/{sym}/{d.year}/{d.month - 1:02d}/{d.day:02d}/BID_candles_min_1.bi5")
    return _candles(raw, pd.Timestamp(d, tz="UTC"), sym)


def hour_ticks_1m(sym, d, hh):
    raw = _get(f"{BASE}/{sym}/{d.year}/{d.month - 1:02d}/{d.day:02d}/{hh:02d}h_ticks.bi5")
    if not raw:
        return [] if raw is not None else None
    b = lzma.decompress(raw)
    if not b:
        return []
    a = np.frombuffer(b, dtype=">u4").reshape(-1, 5)
    ms = a[:, 0].astype(np.int64)
    bid = a[:, 2].astype(np.float64) / point(sym)
    t0 = pd.Timestamp(d, tz="UTC") + pd.Timedelta(hours=hh)
    s = pd.Series(bid, index=t0 + pd.to_timedelta(ms, unit="ms"))
    m = s.resample("1min").ohlc().dropna()
    return [(t, r.open, r.high, r.low, r.close, 1.0) for t, r in m.iterrows()]


def _frame(rows):
    if not rows:
        return pd.DataFrame(columns=["open", "high", "low", "close"])
    df = pd.DataFrame(rows, columns=["t", "open", "high", "low", "close", "v"]).set_index("t").sort_index()
    df = df[df.v > 0][["open", "high", "low", "close"]]
    return df[~df.index.duplicated(keep="last")]


def update(sym, cache, now=None, fetch=True):
    """Returns (m5, h): complete 5-minute bars of the last ~35 days and complete 1-hour bars since 2012.
    Cache: {sym}_1h_hist.parquet (monthly files, complete months), {sym}_1m.parquet (recent minutes)."""
    now = now or pd.Timestamp.now(tz="UTC")
    cache.mkdir(parents=True, exist_ok=True)
    fh, fm = cache / f"{sym}_1h_hist.parquet", cache / f"{sym}_1m.parquet"
    month0 = pd.Timestamp(now.year, now.month, 1, tz="UTC")
    hist = pd.read_parquet(fh) if fh.exists() else pd.DataFrame(columns=["open", "high", "low", "close"])
    # complete months not yet in the history file (the newest month file can appear a little after month end)
    fmj = cache / f"{sym}_months.json"
    try:
        mchecked = set(json.loads(fmj.read_text()))
    except Exception:
        mchecked = set()
    have = (set(hist.index.to_period("M").astype(str)) if len(hist) else set()) | mchecked
    months = pd.period_range(HIST_FROM.strftime("%Y-%m"), (month0 - pd.Timedelta("1D")).strftime("%Y-%m"), freq="M")
    todo = [p for p in months if str(p) not in have] if fetch else []
    if todo:
        with ThreadPoolExecutor(2) as ex:
            parts = list(ex.map(lambda p: month_hours(sym, p.year, p.month), todo))
        fmj.write_text(json.dumps(sorted(mchecked | {str(p) for p, part in zip(todo, parts) if part})))
        new = _frame([r for part in parts if part for r in part])
        hist = pd.concat([hist, new]).sort_index()
        hist = hist[~hist.index.duplicated(keep="last")]
        hist.to_parquet(fh)
    # recent minutes: complete days from daily files, today from hourly tick files
    m1 = pd.read_parquet(fm) if fm.exists() else pd.DataFrame(columns=["open", "high", "low", "close"])
    today = now.normalize()
    first = (today - pd.Timedelta(days=RECENT_DAYS)).date()
    fd = cache / f"{sym}_days.json"
    try:
        checked = set(json.loads(fd.read_text()))
    except Exception:
        checked = set()
    have_days = {date.fromisoformat(x) for x in checked}  # days whose complete day file has been read
    days = [first + timedelta(days=i) for i in range((today.date() - first).days)]
    days = [d for d in days if d not in have_days] if fetch else []
    with ThreadPoolExecutor(1) as ex:
        dparts = list(ex.map(lambda d: day_minutes(sym, d), days))
    # hours of today and yesterday not yet covered by a day file: tick files (missing ones, and the last 2 hours again)
    have_h = set(m1.index.floor("h")) if len(m1) else set()
    hrs = [today - pd.Timedelta(hours=k) for k in range(1, 25) if (today - pd.Timedelta("1D")).date() not in have_days]
    hrs += [today + pd.Timedelta(hours=h) for h in range(24)]
    hours = [t for t in hrs if t + pd.Timedelta("1h") <= now and (t not in have_h or t + pd.Timedelta("3h") > now)]
    hours = hours if fetch else []
    with ThreadPoolExecutor(1) as ex:
        tparts = list(ex.map(lambda t: hour_ticks_1m(sym, t.date(), t.hour), hours))
    ok_days = [d for d, part in zip(days, dparts)
               if part is not None and now >= pd.Timestamp(d, tz="UTC") + pd.Timedelta("26h")]
    fd.write_text(json.dumps(sorted({x for x in checked if x >= str(first)} | {str(d) for d in ok_days})))
    new = _frame([r for part in dparts + tparts if part for r in part])
    m1 = pd.concat([m1, new]).sort_index() if len(m1) else new  # new data added; nothing already fetched is dropped
    m1 = m1[~m1.index.duplicated(keep="last")]
    m1 = m1[m1.index >= pd.Timestamp(first, tz="UTC")]
    if fetch:
        m1.to_parquet(fm)
    # bars: history hours + hours built from minutes after it; only complete hours/5-minute bars
    last_full = m1.index[-1] + pd.Timedelta("1min") if len(m1) else month0
    h_recent = m1.resample("1h").agg(AGG).dropna()
    h_recent = h_recent[h_recent.index + pd.Timedelta("1h") <= last_full]
    h = pd.concat([hist[hist.index < (h_recent.index[0] if len(h_recent) else month0)], h_recent])
    m5 = m1.resample("5min").agg(AGG).dropna()
    m5 = m5[m5.index + pd.Timedelta("5min") <= last_full]
    return m5, h, m1


def minute_bars(m1, t):
    """1-minute bars of the 5-minute bar starting at t, in the format of ml.v3.run.stop_fill."""
    x = m1[(m1.index >= t) & (m1.index < t + pd.Timedelta("5min"))]
    return [(int(i.timestamp() * 1000), r.open, r.high, r.low, r.close) for i, r in x.iterrows()]


def vol_scale(h, until, ref=5.83):
    """Volatility scale of the line distances (as in v2's VOL_SCALE, the version chosen for gold): median daily
    range % over the 3 years before `until`, divided by the crypto reference 5.83 %. Past data only."""
    x = h[(h.index < until) & (h.index >= until - pd.Timedelta(days=3 * 365))]
    d = x.resample("1D").agg(AGG).dropna()
    return float(((d.high / d.low - 1) * 100).median() / ref)


def probe():
    now = pd.Timestamp.now(tz="UTC")
    for sym in ("XAUUSD", "EURUSD", "GBPJPY"):
        t0 = time.time()
        mh = month_hours(sym, 2024, 3)
        dm = day_minutes(sym, (now - pd.Timedelta("1D")).date() if now.dayofweek not in (0, 6) else
                         (now - pd.Timedelta("3D")).date())
        hh = max(0, now.hour - 2)
        tk = hour_ticks_1m(sym, (now - pd.Timedelta("2h")).date(), (now - pd.Timedelta("2h")).hour)
        cur = month_hours(sym, now.year, now.month - 1 if now.month > 1 else 12)
        print(sym, f"{time.time() - t0:.1f}s", "| month 2024-03 hours:", len(mh), mh[:1], "| yesterday minutes:",
              len(dm), dm[-1:] if dm else None, "| ticks 2h ago:", len(tk), tk[-1:] if tk else None,
              "| last month file:", len(cur), "| hh", hh)


def ticks_check():
    now = pd.Timestamp.now(tz="UTC")
    for sym in ("EURUSD", "USDJPY", "XAUUSD"):
        for back in (1, 2):
            t = (now - pd.Timedelta(hours=back)).floor("h")
            b = hour_ticks_1m(sym, t.date(), t.hour)
            print(sym, t, "bars:", None if b is None else len(b), (b[0][:5], b[-1][:5]) if b else "")
    m5, h, m1 = update("EURUSD", Path("/tmp/tc"))
    print("EURUSD last 5m:", m5.tail(3).to_string(), "\nlast 1h:", h.tail(3).to_string())


if __name__ == "__main__":
    {"probe": probe, "ticks": ticks_check}[sys.argv[1]]()
