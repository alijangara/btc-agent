"""Paper (demo) trading agent for the v3 point-in-time strategy.

Runs hourly in GitHub Actions. Each run re-runs the tested v3 code (lines from the past only, all v2 rules) on every
instrument in the current monthly universe, with signals starting at GO_LIVE. The truncation test showed that adding
data never changes earlier records, so each run reproduces the same history plus new events.

Paper account: GBP 1,000, risk 1% of realised equity per trade, fills/costs exactly as v3 (limit entry by trade-through,
1-minute stop fills, single costs, funding on shorts). No new entries on Saturday/Sunday (UTC), as the user asked;
open trades keep being managed. No real orders are sent anywhere.

python -m ml.paper.live [--telegram] [--workers 4]
Cache (actions/cache): /tmp/paper_cache/{sym}_1h.parquet (full history), {sym}_5m.parquet (from 30 days before go-live).
Outputs (committed): data/paper/{state.json, trades.csv, equity.csv, universe_YYYY-MM.csv, status.md}
"""
import argparse
import json
import pickle
import subprocess
import os
import time
import traceback
import contextlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

# Filters of the paper account (user, 2026-12-18): 1h trend filter and 1.5R room filter switched OFF.
# The code of both stays in ml/v3/engine.py; set these to "1" to switch them back on.
os.environ["USE_TREND"] = os.environ.get("PAPER_USE_TREND", "0")
os.environ["USE_ROOM"] = os.environ.get("PAPER_USE_ROOM", "0")
# Market: "crypto" (Binance, default) or "fx" (gold and 28 forex pairs from Dukascopy; separate account, user 2026-12-20)
MARKET = os.environ.get("PAPER_MARKET", "crypto")
FX = MARKET == "fx"
FILTERS_OFF_AT = pd.Timestamp("2026-12-18T20:30:00Z") if not FX else pd.Timestamp("2000-01-01", tz="UTC")  # trades re-activated from before this time are not re-announced one by one

from ml.v3 import data as D

D.DATA_END = pd.Timestamp("2100-01-01", tz="UTC")  # live: no data cut
from ml.v3 import engine as EN  # noqa: E402
from ml.v3 import run as RN  # noqa: E402
from ml.v3.post import recompute  # noqa: E402
from ml.v3 import lines as LN  # noqa: E402
from ml.v3.mains import third_lines  # noqa: E402
if FX:
    from ml.fx import data as FXD  # noqa: E402

GO_LIVE = pd.Timestamp(os.environ.get("PAPER_GO_LIVE", "2026-12-20T22:00:00Z" if FX else "2026-12-16T14:00:00Z"))  # first breakout candle closing at/after this time
M5_FROM = GO_LIVE - pd.Timedelta(days=30)
RN.SIG_START = GO_LIVE - pd.Timedelta("1h")  # breakout candle closing at or after GO_LIVE
START_GBP, RISK = 1000.0, 0.01
# Holidays with no new entries, like weekends (user, 2026-12-19): UK bank holidays over Christmas / New Year
# (26 Dec 2026 is a Saturday, so its substitute day is Monday 28 Dec). Open trades keep being managed.
NO_TRADE_DAYS = {"2026-12-25", "2026-12-28", "2027-01-01"}
# Max open trades at the same time (user, 2026-12-20), risk stays 1% each; applies to fills from CAP_FROM on,
# so earlier results stay as they were.
# New rules (user, 2026-12-23), crypto account: purple band halved (+-4xATR5m = about +-1xATR1h); target 1 = one full
# band width from the entry (= the stop distance, +1R): half is closed there and the rest runs on the trailing stop
# with no final target. Trades filled before SWITCH keep the old band and targets until they close; orders still
# waiting at SWITCH are cancelled and rebuilt with the new band.
SWITCH = None if FX else pd.Timestamp("2026-12-23T05:20:00Z")
# Since 31 Dec 2026, 21:30 UTC (user; no trade was open or booked since the restart): the band is 60% of the last one, the
# target PRICE stays where target 1 was (line + 3 x the former half band = entry + 2R now) and the whole trade closes there.
BAND_OLD, BAND_NEW, FULL_R = 8.0, 4.0 * 0.6, 2.0
BAND_FROM = pd.Timestamp("2026-12-31T21:10:00Z")  # entries the new band would have had before this moment are not booked
# One return per line and direction (user, 2026-12-23): see EN.first_use. The line is used up once price has come back
# into the zone between the entry and 0.5 x ATR(1h) beyond it and turned away. Trades filled before ONCE_FROM stay.
ONCE_MODE, ONCE_FROM = "dir", pd.Timestamp("2026-12-23T06:35:00Z")
ONCE_FIX = pd.Timestamp("2026-12-23T09:25:00Z")  # see EN.ONCE_FIX_FROM
ONCE_BACK, ONCE_BACK_FROM = 0, pd.Timestamp("2026-12-23T10:50:00Z")  # also the chart before the line was recognised
# Real breakouts only (user, 2026-12-23): see EN.EST. Trades filled before EST_FROM stay; waiting orders are rebuilt.
EST_FROM = pd.Timestamp("2026-12-23T11:10:00Z")
# A breakout is confirmed only after price moved one step of the coin away from the line (user, 2026-12-23): EN.CONF_STEP
STEP_FROM = pd.Timestamp("2026-12-23T12:30:00Z")
# The user closed every open trade and cleared the cancelled list at this time; history is kept (2026-12-23).
CLOSE_ALL = pd.Timestamp("2026-12-23T13:15:00Z")
# Fresh start for the corrected rules (user, 2026-12-23): the account counts only trades filled from here, from
# START_GBP again. Everything before is archived in data/paper_archive/2026-12-23.
# Second restart (user, 31 Dec 2026): GBP 1,000 again, only trades filled from here count; the account before it is archived
# in data/paper_archive/2026-12-31. From here on also: only the 53 old coins (on Binance since 2020 or earlier, all of them in
# the December list), and the softer confirmation (EN.CONF_LOOSE = "line") for breakout candles closing after it.
RESET_AT = pd.Timestamp("2026-12-31T17:15:00Z")
FIXED = [s + "USDT" for s in (
    "BTC ETH ZEC SOL XRP NEAR BNB DOGE UNI AVAX TRX ADA LINK LTC AAVE XLM HBAR FET INJ BCH FIL DASH DOT LSK "
    "ONE VTHO SAND CRV ZEN ALGO RUNE RLC ATOM ETC JST IOST COTI STX AVA OGN BAT NMR AXS RSR KAVA VET TRB ZIL "
    "CHZ GRT XTZ COMP SKL ").split()]
# Single trades closed by hand at the market price on the user's request: {key without "|b1": time}
MANUAL = {"INJUSDT|5.1|1|2026-12-24T08:00:00+00:00": pd.Timestamp("2026-12-25T20:10:00Z")}
# Trades the user cancelled as "second return" (price had come close to the entry and turned away before): {key: time}
SECOND = {"ZECUSDT|687|1|2026-12-22T20:00:00+00:00|b1": pd.Timestamp("2026-12-23T14:55:00Z")}
# A signal lives only while price is between the two green lines around its red line; coins without a green line on one
# side of the signal are not traded (user, 2026-12-24): EN.ZONE
ZONE_FROM = pd.Timestamp("2026-12-24T14:20:00Z")
ZONE_AGE_FROM = pd.Timestamp("2026-12-24T15:00:00Z")  # from here only coins with under 2 years of history need both lines (user)
SHORT = "not confirmed: moved less than one step"
MAX_OPEN, CAP_FROM = 20, (GO_LIVE if FX else pd.Timestamp("2026-12-20T09:30:00Z"))
CACHE = Path(os.environ.get("PAPER_CACHE", "/tmp/fx_cache" if FX else "/tmp/paper_cache"))
OUT = Path(os.environ.get("PAPER_OUT", "data/paper_fx" if FX else "data/paper"))
PREFIX = "🥇 طلا/فارکس — " if FX else ""
AGG = {"open": "first", "high": "max", "low": "min", "close": "last"}
BY_USER = "closed by user"
DONE = ("stop", "trail", "be+0.3", "target", "delisted close", BY_USER)
NAME = {"stop": "استاپ", "trail": "تریلینگ استاپ", "be+0.3": "استاپ +0.3R", "target": "هدف", "delisted close": "حذف از صرافی", BY_USER: "به صورت دستی بسته شده"}


# ---------------------------------------------------------------- gold / forex helpers
def fx_scale(sym, h):
    """Line-distance scale for one instrument, fixed from the 3 years before go-live (past data only)."""
    f = CACHE / "fx_scale.json"
    try:
        sc = json.loads(f.read_text())
    except Exception:
        sc = {}
    if sym not in sc:
        sc[sym] = FXD.vol_scale(h, GO_LIVE)
        CACHE.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(sc))
    return sc[sym]


def fx_recompute(t):
    """R after costs for gold/forex: half the typical spread on every fill (entry, partial, exit), plus half a pip
    of slippage on stop exits; no swap."""
    s = t.dir.astype(int).values
    E, S = t.E.astype(float).values, t.S.astype(float).values
    R = np.abs(E - S)
    half = t.half_i.notna().values
    stopx = t.status.isin(("stop", "trail", "be+0.3")).values
    fill1 = pd.to_numeric(t.get("stop_fill_1m"), errors="coerce").values
    lvl = pd.to_numeric(t.get("stop_level"), errors="coerce").values
    px = t.exit_px.astype(float).values
    px = np.where(stopx & ~np.isnan(fill1), fill1, np.where(stopx & ~np.isnan(lvl), lvl, px))
    gross = np.where(half, 0.5 + 0.5 * s * (px - E) / R, s * (px - E) / R)
    hs = np.array([FXD.spread(x) / 2 for x in t.base_sym])
    slip = np.array([FXD.pip(x) / 2 for x in t.base_sym])
    ex = hs + np.where(stopx, slip, 0.0)
    cost = (hs + np.where(half, 0.5 * hs + 0.5 * ex, ex)) / R
    return gross - cost


# ---------------------------------------------------------------- universe
def month_universe(month):
    if FX:
        return pd.DataFrame({"sym": FXD.INSTRUMENTS, "vol90": 0.0})
    if os.environ.get("PAPER_ALL_COINS") != "1":  # studies set it to see the monthly list
        return pd.DataFrame({"sym": FIXED, "vol90": 0.0})
    return _month_universe(month)


def _month_universe(month):
    """Same rule as v3: USDT spot pair, not stable/leveraged, listed >= 365 days before the month,
    average daily quote volume over the 90 days before the month >= USD 1M."""
    f = OUT / f"universe_{month}.csv"
    if f.exists():
        return pd.read_csv(f)
    u = pd.read_csv(D.OUTD / "universe.csv")
    if month in set(u.month):
        x = u[(u.month == month) & u["in"] & (u.inst == u.sym)][["sym", "vol90"]]
    else:
        m = pd.Timestamp(month + "-01", tz="UTC")
        info = D.get(f"{D.API}/exchangeInfo").json()["symbols"]
        rows = []
        for s in info:
            if s.get("quoteAsset") != "USDT" or s.get("status") != "TRADING" or D.excluded(s.get("baseAsset", "")):
                continue
            sym = s["symbol"]
            first = D.get(f"{D.API}/klines", {"symbol": sym, "interval": "1d", "startTime": 0, "limit": 1}).json()
            if not first or pd.Timestamp(first[0][0], unit="ms", tz="UTC") > m - pd.Timedelta(days=365):
                continue
            k = D.get(f"{D.API}/klines", {"symbol": sym, "interval": "1d",
                                          "startTime": int((m - pd.Timedelta(days=90)).timestamp() * 1000),
                                          "endTime": int(m.timestamp() * 1000) - 1, "limit": 100}).json()
            vol90 = sum(float(r[7]) for r in k) / 90.0
            if vol90 >= 1e6:
                rows.append({"sym": sym, "vol90": vol90})
        x = pd.DataFrame(rows)
    x = x.sort_values("vol90", ascending=False)
    OUT.mkdir(parents=True, exist_ok=True)
    x.to_csv(f, index=False)
    return x


# ---------------------------------------------------------------- data
def _fetch(sym, interval, start):
    end = int(time.time() * 1000)
    df = D.api_klines(sym, interval, int(start.timestamp() * 1000), end)
    if len(df):
        step = pd.Timedelta(interval.replace("m", "min"))
        df = df[df.index + step <= pd.Timestamp.now(tz="UTC")]  # complete bars only
    return df[["open", "high", "low", "close"]] if len(df) else df


def update_cache(sym, sy):
    """Returns (m5, h) with complete bars only."""
    CACHE.mkdir(parents=True, exist_ok=True)
    f1, f5 = CACHE / f"{sym}_1h.parquet", CACHE / f"{sym}_5m.parquet"
    if not f1.exists() or not f5.exists():
        src = None
        try:
            src = D.rel_get(f"{sym}_5m.parquet", "/tmp/paper_seed")
            full = pd.read_parquet(src)
            full["t"] = pd.to_datetime(full.t, utc=True)
            full = full.set_index("t").sort_index()[["open", "high", "low", "close"]]
        except Exception:
            full = D.archive_series(sym, "5m")[["open", "high", "low", "close"]]
        if src is not None:
            Path(src).unlink(missing_ok=True)
        start = full.index[-1] + pd.Timedelta("5min") if len(full) else pd.Timestamp("2017-01-01", tz="UTC")
        new = _fetch(sym, "5m", start)
        full = pd.concat([full, new]) if len(new) else full
        full = full[~full.index.duplicated(keep="last")].sort_index()
        h = full.resample("1h").agg(AGG).dropna()
        m5 = full[full.index >= M5_FROM]
    else:
        h = pd.read_parquet(f1)
        m5 = pd.read_parquet(f5)
        new = _fetch(sym, "5m", m5.index[-1] + pd.Timedelta("5min"))
        if len(new):
            m5 = pd.concat([m5, new])
            m5 = m5[~m5.index.duplicated(keep="last")].sort_index()
            hn = m5[m5.index >= h.index[-1]].resample("1h").agg(AGG).dropna()
            h = pd.concat([h[h.index < hn.index[0]], hn]) if len(hn) else h
    # drop an incomplete last hour
    if len(h) and len(m5) and m5.index[-1] < h.index[-1] + pd.Timedelta("55min"):
        h = h.iloc[:-1]
    h.to_parquet(f1)
    m5.to_parquet(f5)
    return m5, h


# ---------------------------------------------------------------- per symbol
def chart(sym, h, rec, greens, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    x = h[h.index >= pd.Timestamp(rec["fill_t"]) - pd.Timedelta(days=6)]
    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=110)
    w = 0.03
    for t0, o in x.iterrows():
        c = "#26a69a" if o.close >= o.open else "#ef5350"
        ax.vlines(t0, o.low, o.high, color=c, lw=0.7)
        ax.add_patch(plt.Rectangle((matplotlib.dates.date2num(t0) - w / 2, min(o.open, o.close)), w,
                                   abs(o.close - o.open) or 1e-12, color=c))
    lo, hi = min(x.low.min(), rec["S"]), max(x.high.max(), rec["E"])
    if rec.get("T") and not pd.isna(rec["T"]):
        hi, lo = max(hi, rec["T"]), min(lo, rec["T"])
    pad = (hi - lo) * 0.08
    for g in greens:
        if lo - pad < g < hi + pad:
            ax.axhline(g, color="#2e7d32", lw=2)
    ax.axhline(rec["line"], color="#d32f2f", lw=1.4)
    for y, c, lab in ((rec["E"], "#1565c0", "entry"), (rec["S"], "k", "stop"), (rec.get("T"), "#2e7d32", "target")):
        if y is not None and not pd.isna(y):
            ax.axhline(y, color=c, lw=0.9, ls="--")
            ax.text(x.index[0], y, f" {lab} {y:.6g}", fontsize=8, va="bottom", color=c)
    ax.axvline(pd.Timestamp(rec["fill_t"]), color="k", ls=":", lw=1)
    ax.set_ylim(lo - pad, hi + pad)
    ax.set_title(f"{sym} {'LONG' if rec['dir'] == 1 else 'SHORT'} (paper)  fill {str(rec['fill_t'])[:16]} UTC",
                 fontsize=10)
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def key_of(x):
    return f"{x['base_sym']}|{x['line']:.10g}|{x['dir']}|{pd.Timestamp(x['break_t']).isoformat()}"


def stop_now(x, m5):
    """Current stop of an open trade: initial stop, or after target 1 the trailing stop."""
    if x.get("half_i") is None:
        return float(x["S"])
    s, E, R = x["dir"], x["E"], abs(x["E"] - x["S"])
    b = m5.iloc[int(x["half_i"]):]
    best = max(E + R, b.high.max()) if s == 1 else min(E - R, b.low.min())
    a, c = E + s * 0.3 * R, best - s * 0.7 * R
    return float(max(a, c) if s == 1 else min(a, c))


def join_rule(v1, v2, t0, label):
    """v1 (earlier signal rule) for everything filled before t0, v2 (new rule) after it; v1 orders still waiting at t0
    that v2 does not have are cancelled with this label."""
    sig = lambda x: (x["line"], x["dir"], str(x["break_t"]))  # noqa: E731
    ts = pd.Timestamp
    out = []
    for x in v2:
        ft = x.get("fill_t")
        if ft is not None and ts(ft) < t0 or x.get("used_t") is not None and ts(x["used_t"]) < t0:
            continue
        out.append(x)
    have = {sig(x) for x in out}
    for x in v1:
        ft = x.get("fill_t")
        if ft is not None and ts(ft) < t0:
            out.append(x)
        elif sig(x) in have or ts(x["conf_t"]) + pd.Timedelta("1h") > t0:
            continue
        elif x["status"] in ("line already used", "not a real breakout") or x.get("used_t") is not None and ts(x["used_t"]) < t0:
            out.append(x)
        else:  # was waiting when the rule changed
            y = {k: x.get(k) for k in ("sym", "line", "dir", "break_t", "conf_t", "E", "S")}
            out.append(y | {"status": label})
    return out


HAND = {}  # closings confirmed in Telegram, kept in manual.json: {key: {"at": iso time, "px": price, "half": bool}}
CTRL = None


def close_hand(recs, m5):
    """Trades the user closed through Telegram: they end at that moment, at the live price of that moment."""
    for x in recs:
        o = HAND.get(key_of({"base_sym": x["sym"], **x}) + "|b1")
        if o is None or x.get("status") not in DONE + ("open",):
            continue
        at = pd.Timestamp(o["at"])
        bar = at.floor("5min")
        if x["status"] != "open" and pd.Timestamp(x["exit_t"]) < bar:
            continue  # stop or target came first
        hi = x.get("half_i")
        if hi is not None and not pd.isna(hi) and (m5.index[int(hi)] > bar or m5.index[int(hi)] == bar and not o.get("half")):
            x["half_i"] = None
        x.update(status=BY_USER, exit_t=at, exit_px=float(o["px"]))


def live_price(sym):
    import requests
    for b in ("https://data-api.binance.vision", "https://api.binance.com"):
        try:
            return float(requests.get(f"{b}/api/v3/ticker/price", params={"symbol": sym}, timeout=10).json()["price"])
        except Exception:
            continue
    raise RuntimeError("no live price")


def _cid(key):
    from ml.paper.control import tid
    return tid(key)


def start_control():
    """Telegram control for closing open trades by hand (see ml/paper/control.py)."""
    global CTRL
    from ml.paper.control import Control, tid
    f, snap = OUT / "manual.json", {"p": []}
    try:
        d = json.loads(f.read_text())
    except Exception:
        d = {}
    HAND.update(d.get("close", {}))

    def positions():
        try:
            snap["p"] = [p | {"S0": p["S"]} for p in json.loads((OUT / "app_data.json").read_text())["positions"]]
        except Exception:
            pass  # file is being written: use the last copy
        return snap["p"]

    def others():
        try:
            return {tid(p["key"]) for p in json.loads(Path("data/paper_fx/app_data.json").read_text())["positions"]}
        except Exception:
            return set()
    CTRL = Control(PREFIX, positions, lambda p: live_price(p["base_sym"]), last=d.get("last"), others=others, lead=True).start()


def hand_over():
    """Before each check: closings confirmed since the last one go to HAND and to manual.json."""
    if CTRL is None:
        return
    for o in CTRL.take():
        HAND[o["key"]] = {"at": pd.Timestamp(int(o["at"]), unit="s", tz="UTC").isoformat(), "px": o["px"], "half": o["half"]}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "manual.json").write_text(json.dumps({"last": CTRL.last, "close": HAND}, indent=0))


def close_manual(recs, m5):
    for k, at in MANUAL.items():
        q = [x for x in recs if key_of({"base_sym": x["sym"], **x}) == k]
        if q:
            close_all(q, m5, at)


def close_all(recs, m5, at=None):
    """Trades still running at CLOSE_ALL (or `at`) end there at the market price (last complete 5m close)."""
    CLOSE_ALL = at if at is not None else globals()["CLOSE_ALL"]
    if m5.index[-1] + pd.Timedelta("5min") < CLOSE_ALL:
        return
    px = float(m5.close.values[m5.index.searchsorted(CLOSE_ALL - pd.Timedelta("5min"), "right") - 1])
    for x in recs:
        if x.get("status") not in DONE + ("open",) or pd.Timestamp(x["fill_t"]) >= CLOSE_ALL:
            continue
        if x["status"] != "open" and pd.Timestamp(x["exit_t"]) < CLOSE_ALL:
            continue
        x.update(status=BY_USER, exit_t=CLOSE_ALL, exit_px=px)
        hi = x.get("half_i")
        if hi is not None and not pd.isna(hi) and m5.index[int(hi)] >= CLOSE_ALL:
            x["half_i"] = None


def tier(x):
    """Which signal rule opened this trade."""
    t = pd.Timestamp(x["fill_t"])
    return 0 if x.get("rule") == "band2" else 1 + (t >= EST_FROM) + (t >= STEP_FROM)


def two_rules(sym, m5, h, d, uni, tick, n, lines, old):
    """Records under the old rules up to SWITCH plus records under the new rules after it."""
    out = []
    for x in old:
        x["rule"] = "band2"
        ft = x.get("fill_t")
        if ft is not None and pd.Timestamp(ft) < SWITCH:
            out.append(x)
        elif pd.Timestamp(x["conf_t"]) + pd.Timedelta("1h") <= SWITCH:  # was waiting when the rules changed
            y = {k: x.get(k) for k in ("sym", "line", "dir", "break_t", "conf_t", "E", "S", "rule")}
            out.append(y | {"status": "replaced: purple band halved"})
    EN.BAND_K, EN.USE_TARGET, EN.ONCE, EN.ONCE_FROM = BAND_NEW, False, ONCE_MODE, ONCE_FROM
    EN.ONCE_FIX_FROM, EN.ONCE_BACK, EN.ONCE_BACK_FROM = ONCE_FIX, ONCE_BACK, ONCE_BACK_FROM
    EN.FULL_R = FULL_R
    try:
        pre = EN.prep(h, m5)
        v1, *_ = RN.run_version(sym, sym, m5, h, d, True, uni, tick, pre, n_complete=n, lines_cache=lines)
        EN.EST = True
        v2, *_ = RN.run_version(sym, sym, m5, h, d, True, uni, tick, pre, n_complete=n, lines_cache=lines)
        EN.CONF_STEP, EN.NEAR_WICK, EN.NEAR_LIM = True, True, True
        EN.CONF_LOOSE, EN.CONF_LOOSE_FROM = "line", RESET_AT
        EN.ZONE, EN.ZONE_FROM, EN.ZONE_AGE_FROM = True, ZONE_FROM, ZONE_AGE_FROM
        v3, *_ = RN.run_version(sym, sym, m5, h, d, True, uni, tick, pre, n_complete=n, lines_cache=lines)
    finally:
        EN.BAND_K, EN.USE_TARGET, EN.ONCE, EN.ONCE_FROM = BAND_OLD, True, "", None
        EN.ONCE_FIX_FROM, EN.ONCE_BACK, EN.ONCE_BACK_FROM, EN.EST, EN.CONF_STEP, EN.NEAR_WICK = None, 0, None, False, False, False
        EN.NEAR_LIM, EN.ZONE, EN.ZONE_FROM, EN.ZONE_AGE_FROM = False, False, None, None
        EN.CONF_LOOSE, EN.CONF_LOOSE_FROM, EN.FULL_R = False, None, None
    new = join_rule(join_rule(v1, v2, EST_FROM, "not a real breakout"), v3, STEP_FROM, SHORT)
    close_all(out + new, m5)
    close_manual(new, m5)
    close_hand(new, m5)
    live = [x for x in out + new if x.get("status") in DONE + ("open",) and
            (x.get("rule") == "band2" or pd.Timestamp(x["fill_t"]) >= SWITCH)]
    for x in new:
        ft = x.get("fill_t")
        if ft is not None and pd.Timestamp(ft) < SWITCH:
            continue
        x["rule"], x["T1"] = "band1", x["E"] + x["dir"] * FULL_R * abs(x["E"] - x["S"])
        if x["status"] == "no return yet":
            x["T_conf"] = None
        if ft is not None and x["status"] in DONE + ("open",) and any(
                tier(y) < tier(x) and y["line"] == x["line"] and y["dir"] == x["dir"] and
                (y["status"] == "open" or pd.Timestamp(y["exit_t"]) > pd.Timestamp(ft)) for y in live):
            x["status"] = "already open on this line"
        out.append(x)
    return out


def coin_lines(sym, hc, px, sets, reds, dpos, mains=()):
    """Lines in force now, for the Coins tab of the app (one small file per coin; collected by write_coins)."""
    try:
        k = len(hc) - 1
        j = dpos[min(k, len(dpos) - 1)]
        r6 = lambda v: float(f"{float(v):.6g}")  # noqa: E731
        g = sorted(r6(v) for v in (sets[j] if j >= 0 else ()))
        red = sorted({r6(r["p"]) for r in reds if r["act"] <= k and (r["ret"] is None or r["ret"] > k)
                      and abs(r["p"] / px - 1) < 0.6})
        young = hc.index[-1] - hc.index[0] < pd.Timedelta(days=EN.ZONE_AGE)
        one_side = not g or px <= g[0] or px >= g[-1]
        CACHE.mkdir(parents=True, exist_ok=True)
        (CACHE / f"{sym}_coin.json").write_text(json.dumps({"s": sym, "px": r6(px), "g": g, "r": red,
                                                            "m": [r6(v) for v in mains],
                                                            "off": 1 if young and one_side else 0}))
    except Exception:
        traceback.print_exc()


def write_coins(now, syms):
    """data/paper/coins.json: this month's coins with their lines. Written only when a line or a status changed."""
    out = []
    for s in sorted(syms):
        try:
            out.append(json.loads((CACHE / f"{s}_coin.json").read_text()))
        except Exception:
            out.append({"s": s, "px": None, "g": [], "r": [], "off": 2})  # no lines yet
    f, key = OUT / "coins.json", lambda c: [(x["s"], x["g"], x["r"], x.get("m"), x["off"]) for x in c]  # noqa: E731
    try:
        if key(json.loads(f.read_text())["coins"]) == key(out):
            return
    except Exception:
        pass
    f.write_text(json.dumps({"updated": now.isoformat(), "coins": out}, separators=(",", ":")))


def work(args):
    sym, months, sy, known_fills = args
    try:
        m1 = None
        t_w = time.time()
        if FX:
            m5, hc, m1 = FXD.update(sym, CACHE, fetch=False)  # downloaded beforehand, one file at a time
            sc = fx_scale(sym, hc)
            LN.G_TOL, LN.G_GAP, LN.R_TOL, LN.R_GAP = 0.015 * sc, 0.15 * sc, 0.005 * sc, 0.025 * sc
            EN.THRU = FXD.spread(sym) / float(hc.close.values[-1])  # a limit order needs price through by the spread
        else:
            m5, hc = update_cache(sym, sy)  # all complete 5m bars; complete hours
        if len(hc) < 24 * 60:
            return sym, [], None
        live_px = float(m5.close.values[-1])
        # Lines, breakouts and confirmations use complete hours only (as in the backtest). The still-open hour is
        # appended from its complete 5m bars so that fills, partial closes and exits are seen within 5 minutes.
        op = m5[m5.index >= hc.index[-1] + pd.Timedelta("1h")]
        h = pd.concat([hc, op.resample("1h").agg(AGG).dropna()]) if len(op) else hc
        d = hc.resample("1D").agg(AGG).dropna()
        if len(d) and d.index[-1] + pd.Timedelta("1D") > hc.index[-1] + pd.Timedelta("1h"):
            d = d.iloc[:-1]
        tick = 1.0 / FXD.point(sym) if FX else RN.tick_of(sym, sy, m5)
        pre = EN.prep(h, m5)
        uni = {(m, sym) for m in months}
        lf, lkey = CACHE / f"{sym}_lines.pkl", str(hc.index[-1])
        lc, rs = None, None
        if lf.exists():
            try:
                with open(lf, "rb") as fh:
                    c = pickle.load(fh)
                if c.get("key") == lkey:
                    lc = c["v"]  # same complete hours: reuse the lines as they are
                elif c.get("n") is not None and c["n"] < len(hc) and str(hc.index[c["n"] - 1]) == c["key"]:
                    rs = (c["n"] - 1, c["v"][2])  # earlier hours: update the red lines incrementally
            except Exception:
                lc, rs = None, None
        recs, sets, hist, reds, dpos = RN.run_version(sym, sym, m5, h, d, True, uni, tick, pre,
                                                      n_complete=len(hc), lines_cache=lc, red_state=rs)
        if lc is None:
            CACHE.mkdir(parents=True, exist_ok=True)
            with open(lf, "wb") as fh:
                pickle.dump({"key": lkey, "n": len(hc), "v": (sets, hist, reds)}, fh)
        if SWITCH is not None:
            recs = two_rules(sym, m5, h, d, uni, tick, len(hc), (sets, hist, reds), recs)
        if FX and recs:  # recent bars for the app's charts (no live gold/forex feed in the browser)
            bd = OUT / "bars"
            bd.mkdir(parents=True, exist_ok=True)
            enc = lambda df: [[int(i.timestamp()), *[float(f"{v:.6g}") for v in r]] for i, r in
                              zip(df.index, df[["open", "high", "low", "close"]].values)]
            (bd / f"{sym}.json").write_text(json.dumps({"h1": enc(h.tail(900)), "m5": enc(m5.tail(300))},
                                                       separators=(",", ":")))
        if not FX:
            green_at = lambda k: sets[dpos[k]] if dpos[k] >= 0 else ()  # noqa: E731
            mains_now = third_lines(green_at(len(hc) - 1), reds, len(hc) - 1)
            coin_lines(sym, hc, live_px, sets, reds, dpos, mains_now)
        else:
            mains_now = []
        out = []
        for x in recs:
            x["base_sym"], x["tick"] = sym, tick
            if x.get("half_i") is not None:
                x["partial_t"] = m5.index[int(x["half_i"])]
            if x.get("fill_t") is not None and pd.Timestamp(x["fill_t"]).day_of_week >= 5:
                x["status"] = "weekend: not taken"
            elif x.get("fill_t") is not None and pd.Timestamp(x["fill_t"]).strftime("%Y-%m-%d") in NO_TRADE_DAYS:
                x["status"] = "holiday: not taken"
            x["key"] = key_of(x) + ("|b1" if x.get("rule") == "band1" else "")
            if SWITCH is not None and x["key"] in SECOND:
                x.update(status="line used: turned back near the entry", used_t=SECOND[x["key"]], fill_t=None, by_fix="user")
            if x.get("status") in ("stop", "trail", "be+0.3"):
                level = x["S"] if (x["status"] == "stop" and x.get("half_i") is None) else x.get("exit_px")
                bars = FXD.minute_bars(m1, pd.Timestamp(x["exit_t"])) if FX else \
                    RN.one_minute(sym, "TRADING", pd.Timestamp(x["exit_t"]))
                x["stop_level"] = level
                x["stop_fill_1m"] = RN.stop_fill(bars, x["dir"], level) if bars else None
            if x.get("status") == "open":
                x["last_px"] = live_px
                x["stop_now"] = stop_now(x, m5)
            if x.get("fill_t") is not None and x.get("status") in DONE + ("open",) and x["key"] not in known_fills:
                hk = int(h.index.searchsorted(pd.Timestamp(x["fill_t"]).floor("h")))
                j = dpos[min(hk, len(dpos) - 1)]
                p = OUT / "charts" / (x["key"].replace("|", "_").replace(":", "") + ".png")
                p.parent.mkdir(parents=True, exist_ok=True)
                try:
                    chart(sym, h, x, sets[j] if j >= 0 else (), p)
                    x["chart"] = str(p)
                except Exception:
                    traceback.print_exc()
            if True:  # lines for the app's chart: in force now, or for a closed trade at the time of its exit
                closed_ = x.get("status") in DONE
                px = float(x["E"]) if closed_ else live_px
                last_k = len(h) - 1
                if closed_:
                    last_k = min(last_k, int(h.index.searchsorted(pd.Timestamp(x["exit_t"]).floor("h"))))
                j = dpos[min(last_k, len(dpos) - 1)]
                x["greens"] = [float(g) for g in (sets[j] if j >= 0 else ())]
                x["reds"] = sorted({float(r["p"]) for r in reds if r["act"] <= last_k
                                    and (r["ret"] is None or r["ret"] > last_k) and abs(r["p"] / px - 1) < 0.3})
                # main lines (display only): now, or for a closed trade as they were just before its entry
                x["mains"] = mains_now
                if closed_ and not FX:
                    k0 = int(hc.index.searchsorted(pd.Timestamp(x["fill_t"]).floor("h"))) - 1
                    x["mains"] = third_lines(green_at(k0), reds, k0)
                if not closed_:
                    x["last_px"] = px
            out.append(x)
        return sym, out, str(h.index[-1])
    except Exception as e:
        traceback.print_exc()
        return sym, [], f"error: {e}"


# ---------------------------------------------------------------- account
def account(trades):
    """Risk 1% of realised equity at fill time; P&L = r1 x risk."""
    t = trades.sort_values("fill_t").reset_index(drop=True)
    closed = t[t.status.isin(DONE)]
    t["risk_gbp"] = np.nan
    t["pnl_gbp"] = np.nan
    for i, x in t.iterrows():
        prior = t[(t.status.isin(DONE)) & (pd.to_datetime(t.exit_t, utc=True) <= x.fill_t) & t.pnl_gbp.notna()]
        eq = START_GBP + prior.pnl_gbp.sum()
        t.at[i, "risk_gbp"] = RISK * eq
        if x.status in DONE:
            t.at[i, "pnl_gbp"] = x.r1 * RISK * eq
    del closed
    return t


LEDGER = {}  # decisions already made: {"taken": {key: 1}, "refused": {key: 1}}; kept in state.json


def cap_open(f):
    """Max MAX_OPEN trades open at the same time (from CAP_FROM). Trades are taken in fill order; a fill that finds
    MAX_OPEN trades already open is not taken. A decision is made once and never changed (LEDGER): before 23 Dec 12:50
    fills of the same minute competed again at every check, so trades could swap. Returns the labels not taken."""
    taken, refused = LEDGER.setdefault("taken", {}), LEDGER.setdefault("refused", {})
    seen = {}
    if not taken and (OUT / "first_seen.json").exists():  # first run: same-minute fills in the order they were first booked
        seen = json.loads((OUT / "first_seen.json").read_text())
    f = f.assign(o_=[seen.get(k, 10**9) for k in f.key], t_=pd.to_datetime(f.fill_t, utc=True),
                 e_=pd.to_datetime(f.exit_t, utc=True, errors="coerce")).sort_values(["t_", "o_", "key"], kind="stable")
    book = [(x.t_, x.e_, x.status == "open") for x in f.itertuples() if x.key in taken]
    out = []
    for x in f.itertuples():
        if x.key in taken:
            continue
        if x.key in refused:
            out.append(x.Index)
            continue
        if x.t_ >= CAP_FROM and sum(1 for t, e, o in book if t <= x.t_ and (o or e > x.t_)) >= MAX_OPEN:
            refused[x.key] = 1
            out.append(x.Index)
            continue
        taken[x.key] = 1
        book.append((x.t_, x.e_, x.status == "open"))
    return out


def carry_over(f, prev):
    """Booked trades that have no record in this check (a coin failed to load, or it left the monthly list) stay as
    they were at the last check, so that balance, history and places do not change."""
    if not len(prev) or "key" not in prev:
        return f
    p = prev[prev.key.isin(set(LEDGER.get("taken", {})) - set(f.key))].copy()
    if not len(p):
        return f
    for c in ("fill_t", "exit_t", "partial_t"):
        p[c] = pd.to_datetime(p[c], utc=True, format="mixed") if c in p else pd.NaT
    p["half_i"] = np.where(p.partial_t.notna(), 0.0, np.nan)
    p["carried"] = True
    p.index = range(-len(p), 0)
    print("carried over from the last check:", list(p.key), flush=True)
    return pd.concat([f, p]) if len(f) else p


def open_r(x):
    s, E, S = x["dir"], x["E"], x["S"]
    R = abs(E - S)
    u = s * (x["last_px"] - E) / R
    return 0.5 * 1.0 + 0.5 * u if x.get("half_i") is not None and not pd.isna(x.get("half_i")) else u


def tgt(x):
    v = x.get("T1") if x.get("rule") == "band1" else x.get("T")
    return "—" if v is None or pd.isna(v) else f"{v:.6g}"


def tg(method, **kw):
    import requests
    tok = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not tok:
        return None
    try:
        return requests.post(f"https://api.telegram.org/bot{tok}/{method}", timeout=30, **kw).json()
    except Exception as e:
        print("telegram", e)


def send(text, photo=None):
    text = PREFIX + text
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    print("TG>", text.replace("\n", " | "))
    if not chat:
        return
    if photo and Path(photo).exists():
        with open(photo, "rb") as fh:
            tg("sendPhoto", data={"chat_id": chat, "caption": text[:1000]}, files={"photo": fh})
    else:
        tg("sendMessage", data={"chat_id": chat, "text": text})


def _j(v):
    if v is None or v is pd.NaT or (isinstance(v, float) and np.isnan(v)):
        return None
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(v, (pd.Timestamp,)):
        return v.isoformat()
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating,)):
        return None if np.isnan(v) else float(v)
    return v


def _lst(v):
    """Lines of a record as a list (records without lines carry NaN)."""
    return [float(z) for z in v] if isinstance(v, (list, tuple, np.ndarray)) else []


def _t1(x):
    """Target shown in the app: target 1 under the new rules (nothing left once it is reached), else the old target."""
    if x.get("rule") == "band1":
        return None if x.get("status") == "open" and not pd.isna(x.get("partial_t")) else _j(x.get("T1"))
    return _j(x.get("T"))


def write_app_data(now, r, trades, closed, opn, eq, unreal, wins, nsyms, errs):
    """Everything the phone app needs, in one file (data/paper/app_data.json)."""
    risk_now = RISK * eq
    pos = []
    if len(opn):
        lines = r.set_index("key")
        for _, x in opn.iterrows():
            lx = lines.loc[x.key] if x.key in lines.index else {}
            pos.append({k: _j(x.get(k)) for k in ("key", "base_sym", "dir", "line", "E", "S", "T", "T_src", "fill_t",
                                                   "partial_t", "risk_gbp", "last_px", "rule", "stop_now")} | {"T": _t1(x), "id": _cid(x.key)}
                       | {"greens": _lst(lx.get("greens")), "reds": _lst(lx.get("reds")), "mains": _lst(lx.get("mains"))})
    pend, early = [], []
    if len(r) and "status" in r:
        for _, x in r[r.status == "no return yet"].iterrows():
            Tc = x.get("T_conf")
            Tc = None if Tc is None or (isinstance(Tc, float) and np.isnan(Tc)) else float(Tc)
            d = {k: _j(x.get(k)) for k in ("key", "base_sym", "dir", "line", "E", "S", "break_t", "conf_t", "last_px")} \
                | {"T": _t1(x) if x.get("rule") == "band1" else Tc, "T_src": _j(x.get("T_src_conf")),
                   "T_line": _j(x.get("T_line_conf")), "T_est": x.get("rule") != "band1", "rule": _j(x.get("rule")),
                   "greens": _lst(x.get("greens")), "reds": _lst(x.get("reds")), "mains": _lst(x.get("mains")), "risk_gbp": risk_now}
            if EN.USE_ROOM and Tc is not None and x["dir"] * (Tc - x["E"]) < EN.MIN_ROOM * abs(x["E"] - x["S"]):
                early.append(d | {"status": "no room: next line too close", "when": _j(x.get("conf_t"))})
            else:
                pend.append(d)
    canc = []
    if len(r) and "status" in r:
        c = r[~r.status.isin(DONE + ("open", "no return yet"))].copy()
        c["when"] = pd.to_datetime(c.get("fill_t"), utc=True).fillna(pd.to_datetime(c.break_t, utc=True))
        if SWITCH is not None:
            c.loc[c.status.astype(str).str.startswith("replaced"), "when"] = SWITCH
            c.loc[c.status == "not a real breakout", "when"] = EST_FROM
            c.loc[c.status == SHORT, "when"] = STEP_FROM
            u = c.status.astype(str).str.startswith(("line already used", "line used", "zone:"))
            if u.any():
                w = pd.to_datetime(c["used_t"], utc=True) if "used_t" in c else pd.Series(pd.NaT, index=c.index)
                c.loc[u, "when"] = w[u].fillna(pd.to_datetime(c.conf_t[u], utc=True)).clip(lower=ONCE_FROM)
                for tag, t0_ in (("fix", ONCE_FIX), ("history", ONCE_BACK_FROM)):
                    m_ = u & (c["by_fix"].eq(tag) if "by_fix" in c else False)
                    c.loc[m_, "when"] = c.when[m_].clip(lower=t0_)
        if SWITCH is not None and now >= RESET_AT:
            c = c[c.when >= RESET_AT]
        for _, x in c.sort_values("when", ascending=False).head(100).iterrows():
            canc.append({k: _j(x.get(k)) for k in ("key", "base_sym", "dir", "line", "E", "S", "T", "T_line", "break_t", "conf_t",
                                                   "status", "when", "last_px")}
                        | {"greens": _lst(x.get("greens")), "reds": _lst(x.get("reds")), "mains": _lst(x.get("mains"))})
    canc = sorted(early + canc, key=lambda c: c.get("when") or "", reverse=True)[:100]
    hist = []
    if len(closed):
        for _, x in closed.sort_values("exit_t", ascending=False).head(300).iterrows():
            hist.append({k: _j(x.get(k)) for k in ("key", "base_sym", "dir", "line", "E", "S", "T", "fill_t", "exit_t",
                                                   "status", "r1", "pnl_gbp", "partial_t", "rule")} | {"T": _t1(x)}
                        | {"greens": _lst(x.get("greens")), "reds": _lst(x.get("reds")), "mains": _lst(x.get("mains"))})
    ef = OUT / "equity.csv"
    eqs = pd.read_csv(ef, dtype={"t": str}).tail(24 * 60) if ef.exists() else pd.DataFrame()
    data = {"updated": now.isoformat(), "go_live": (RESET_AT if SWITCH is not None else GO_LIVE).isoformat(), "start_gbp": START_GBP, "risk": RISK,
            "market": MARKET,
            "rules": {"band": "1 ATR", "target1": "one band width (+1R), half off, rest trailing",
                      "one_return_per_line": ONCE_MODE,
                      "confirm": "one step of the coin away from the line before returning",
                      "zone": f"price between the two green lines; out = 1h close {EN.ZONE_OUT:.0%} of the daily step beyond",
                      "breakout": f"price settled {EN.EST_H}h and {EN.EST_ATR:g} ATR on the other side first; one return each",
                      "used_zone": f"entry to {EN.ONCE_ZONE} ATR(1h) beyond",
                      "since": SWITCH.isoformat()} if SWITCH is not None else None,
            "filters": {"trend_1h": EN.USE_TREND, "room_1p5R": EN.USE_ROOM},
            "equity": round(eq, 2), "unrealised": round(unreal, 2), "closed": len(closed), "wins": wins,
            "avg_r": _j(float(closed.r1.mean())) if len(closed) else None, "symbols": nsyms, "errors": errs[:20],
            "bot": CTRL.bot if CTRL is not None else None,
            "positions": pos, "pending": pend, "cancelled": canc, "history": hist,
            "equity_series": eqs[["t", "equity_realised", "equity_with_open"]].to_dict("records") if len(eqs) else []}
    (OUT / "app_data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"), default=str))


def _git(*a):
    return subprocess.run(["git", *a], capture_output=True, text=True)


def sync():
    """Bring the account files up to date with the repository (start of a looping job)."""
    if _git("fetch", "-q", "origin", "main").returncode == 0:
        _git("rebase", "--abort")
        _git("reset", "-q", "--hard", "origin/main")


def commit():
    """Save the account files. This job is the only writer of data/paper, so its files always win: back them up,
    move to the newest remote commit, put them back, commit and push (no merges, so no conflicts)."""
    files = {f: f.read_bytes() for f in OUT.rglob("*") if f.is_file() and "charts" not in f.parts}
    for _ in range(6):
        try:
            _git("rebase", "--abort")
            _git("merge", "--abort")
            if _git("fetch", "-q", "origin", "main").returncode != 0:
                raise RuntimeError("fetch failed")
            _git("reset", "-q", "--hard", "origin/main")
            for f, b in files.items():
                f.write_bytes(b)
            _git("add", "-A", str(OUT))
            if _git("diff", "--cached", "--quiet").returncode == 0:
                return True
            _git("commit", "-q", "-m", "paper: update")
            if _git("push", "-q", "origin", "HEAD:main").returncode == 0:
                return True
        except Exception as e:
            print("commit retry:", e)
        time.sleep(5)
    print("commit failed")
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--telegram", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--syms", default="")
    ap.add_argument("--loop-minutes", type=float, default=0, help="keep checking until this many minutes have passed")
    ap.add_argument("--every", type=float, default=5, help="minutes between checks when looping")
    a = ap.parse_args()
    if not a.telegram:
        os.environ.pop("TELEGRAM_CHAT_ID", None)
    t_end = time.time() + 60 * a.loop_minutes
    if os.environ.get("PAPER_COMMIT") == "1":
        sync()
    fails, warned = 0, False
    if not FX and a.loop_minutes > 0 and os.environ.get("TELEGRAM_CHAT_ID"):
        start_control()
    while True:
        t0 = time.time()
        try:
            hand_over()
            cycle(a)
            if CTRL is not None:
                from ml.paper.control import tid
                CTRL.forget({tid(p["key"]) for p in CTRL.positions()})
            ok = True
        except Exception:
            traceback.print_exc()
            ok = False
        if a.loop_minutes <= 0:
            return
        if os.environ.get("PAPER_COMMIT") == "1":
            ok = commit() and ok
        if ok and not FX and os.environ.get("ADVISERS") == "1":  # opinions on new orders: shown in the app, never used
            from ml.paper import advisers
            if advisers.run(OUT, CACHE) and os.environ.get("PAPER_COMMIT") == "1":
                commit()
        if not FX and os.environ.get("PAPER_COMMIT") == "1":  # daily brief on time, warning if the Anthropic key fails
            from ml.paper import watch
            watch.brief()
            watch.key(OUT, send)
        fails = 0 if ok else fails + 1
        if fails >= 3 and not warned:
            send("⚠️ ایجنت دمو: سه بررسی پشت سر هم ناموفق بود. در حال تلاش دوباره است؛ اگر ادامه داشت خبر بدهید.")
            warned = True
        if ok:
            warned = False
        # next check at the next 5-minute mark (+40 s so the 5m candle is published), if time is left
        nxt = (int(time.time() // (60 * a.every)) + 1) * 60 * a.every + 40
        if nxt + 6 * 60 > t_end and not (CTRL is not None and CTRL.wake.is_set()):  # a confirmed closing is done first
            print(f"loop done after {(time.time() - t_end) / 60 + a.loop_minutes:.0f} min")
            return
        print(f"check took {time.time() - t0:.0f}s; next at {pd.Timestamp(nxt, unit='s', tz='UTC'):%H:%M:%S}")
        if CTRL is None:
            time.sleep(max(0, nxt - time.time()))
        else:
            CTRL.wake.wait(max(0, nxt - time.time()))  # a closing confirmed in Telegram starts the next check at once


def cycle(a):
    now = pd.Timestamp.now(tz="UTC")
    OUT.mkdir(parents=True, exist_ok=True)
    sf = OUT / "state.json"
    try:
        state = json.loads(sf.read_text()) if sf.exists() else {"events": {}, "last_daily": "", "started": str(now)}
    except ValueError:  # damaged file: take the last good copy from the repository
        state = json.loads(_git("show", f"origin/main:{sf}").stdout)
    LEDGER.clear()
    LEDGER.update(state.setdefault("ledger", {}))
    for k in SECOND:
        LEDGER.get("taken", {}).pop(k, None)
    months = pd.period_range(GO_LIVE.strftime("%Y-%m"), now.strftime("%Y-%m"), freq="M").strftime("%Y-%m").tolist()
    uni = month_universe(now.strftime("%Y-%m"))
    syms = a.syms.split(",") if a.syms else uni.sym.tolist()
    # open trades/pending signals of symbols that left the universe keep being managed
    prev = pd.read_csv(OUT / "trades.csv") if (OUT / "trades.csv").exists() else pd.DataFrame()
    if len(prev) and not a.syms:
        syms += sorted(set(prev.base_sym) - set(syms))  # closed ones too: they are part of the account
    sy = pd.read_csv(D.OUTD / "symbols.csv").set_index("sym")
    known = {k for k, v in state["events"].items() if "fill" in v}
    in_month = {m: set(month_universe(m).sym) for m in months}
    jobs = [(s, [m for m in months if s in in_month[m]], sy, known) for s in syms]
    if FX:  # gentle download (Dukascopy rate-limits bursts): one instrument and one file at a time
        t_d = time.time()
        k0 = now.hour % len(syms)  # rotate the order so a slow hour never starves the same instruments
        for s in syms[k0:] + syms[:k0]:
            if time.time() - t_d > 12 * 60:  # time budget; the rest is fetched next hour (results catch up)
                print("download budget used, skipped", s)
                continue
            try:
                FXD.update(s, CACHE)
            except Exception as e:
                print("download", s, e)
        print(f"FX download {time.time() - t_d:.0f}s {FXD.STATS}", flush=True)
    t0 = time.time()
    recs, errs, last = [], [], {}
    with ProcessPoolExecutor(a.workers) as ex:
        with CTRL.io if CTRL is not None else contextlib.nullcontext():  # no fork in the middle of a Telegram call
            done = ex.map(work, jobs)
        for sym, out, lt in done:
            recs += out
            if lt and lt.startswith("error"):
                errs.append(sym)
            else:
                last[sym] = lt
    if not FX and not a.syms:
        write_coins(now, uni.sym.tolist())
    print(f"{len(syms)} symbols, {len(recs)} records, {len(errs)} errors, {time.time() - t0:.0f}s")
    r = pd.DataFrame(recs)
    trades = pd.DataFrame()
    if len(r) and "fill_t" in r:
        r["fill_t"] = pd.to_datetime(r.fill_t, utc=True)
        f = r[r.fill_t.notna() & r.status.isin(DONE + ("open",))].copy()
        if SWITCH is not None:
            f = f[f.fill_t >= max(RESET_AT, BAND_FROM)]
            f = carry_over(f, prev)
        if len(f):
            capped = cap_open(f)
            state["ledger"] = {k: dict(v) for k, v in LEDGER.items()}
            lost = sorted(set(LEDGER["taken"]) - set(f.key))
            if lost:
                print("LEDGER: booked trades without a record:", lost, flush=True)
                errs += [f"ledger: {k}" for k in lost]
            if len(capped):
                r.loc[[k_ for k_ in capped if k_ in r.index], "status"] = f"cap: {MAX_OPEN} open trades"
                f = f.drop(index=capped)
            for c in ("half_i", "exit_px", "exit_t", "partial_t", "stop_level", "stop_fill_1m", "last_px"):
                if c not in f:
                    f[c] = np.nan
            old = f["carried"].eq(True) if "carried" in f else pd.Series(False, index=f.index)
            closed = f[f.status.isin(DONE) & ~old]
            if len(closed):
                f.loc[closed.index, "r1"] = (fx_recompute(closed) if FX else recompute(closed)["r1"].values)
            f["r_open"] = [x["r_open"] if x.get("carried") is True else open_r(x) if x["status"] == "open" else np.nan for _, x in f.iterrows()]
            trades = account(f)
    # ---- notifications
    ev = state["events"]
    revived = []
    by_user = []
    if len(trades):
        for _, x in trades.sort_values("fill_t").iterrows():
            k, e = x.key, ev.setdefault(x.key, [])
            if x.fill_t < FILTERS_OFF_AT and "fill" not in e:
                # taken only because the filters are now off: record silently, one summary message below
                e += ["fill"] + (["partial"] if not pd.isna(x.half_i) else []) + (["exit"] if x.status in DONE else [])
                revived.append(x)
                continue
            side = "خرید" if x.dir == 1 else "فروش"
            if "fill" not in e:
                send(f"🟢 معامله دمو باز شد: {x.base_sym} {side}\nورود {x.E:.6g} | استاپ {x.S:.6g} | تارگت "
                     f"{tgt(x)}\nریسک £{x.risk_gbp:.2f} (۱٪ حساب)",
                     x.get("chart") if isinstance(x.get("chart"), str) else None)
                e.append("fill")
            if not pd.isna(x.half_i) and "partial" not in e:
                send(f"🟡 {x.base_sym} {side}: نصف حجم در +1R بسته شد، استاپ به +0.3R منتقل شد.")
                e.append("partial")
            if x.status == BY_USER and "exit" not in e:
                e += [k_ for k_ in ("fill", "exit") if k_ not in e]
                by_user.append(x)
                continue
            if x.status in DONE and "exit" not in e:
                send(f"🔴 معامله دمو بسته شد: {x.base_sym} {side}\nخروج: {NAME.get(x.status, x.status)}\n"
                     f"نتیجه {x.r1:+.2f}R  =  £{x.pnl_gbp:+.2f}")
                e.append("exit")
    if by_user:
        send(f"⚪️ {len(by_user)} معامله به صورت دستی به قیمت بازار بسته شد: "
             f"{', '.join(x.base_sym for x in by_user)}\n"
             f"نتیجه: {sum(x.r1 for x in by_user):+.2f}R  =  £{sum(x.pnl_gbp for x in by_user):+.2f}")
    if revived:
        rv = pd.DataFrame(revived)
        cl = rv[rv.status.isin(DONE)]
        send(f"⚙️ فیلترهای روند یک‌ساعته و فضای ۱٫۵R خاموش شدند.\n{len(rv)} معامله‌ای که به‌خاطر این فیلترها لغو شده بودند "
             f"از زمان خودشان فعال شدند: {len(rv) - len(cl)} باز، {len(cl)} بسته‌شده "
             f"({(cl.r1.sum() if len(cl) else 0):+.2f}R، £{(cl.pnl_gbp.sum() if len(cl) else 0):+.2f}).\nجزئیات در اپ.")
    # ---- equity / status
    closed = trades[trades.status.isin(DONE)] if len(trades) else pd.DataFrame()
    realised = float(closed.pnl_gbp.sum()) if len(closed) else 0.0
    opn = trades[trades.status == "open"] if len(trades) else pd.DataFrame()
    unreal = float((opn.r_open * opn.risk_gbp).sum()) if len(opn) else 0.0
    eq = START_GBP + realised
    row = {"t": now.floor("h").strftime("%Y-%m-%d %H:%M"), "equity_realised": round(eq, 2), "equity_with_open": round(eq + unreal, 2),
           "closed": len(closed), "open": len(opn), "symbols": len(syms), "errors": len(errs)}
    ef = OUT / "equity.csv"
    pd.concat([pd.read_csv(ef, dtype={"t": str}) if ef.exists() else pd.DataFrame(), pd.DataFrame([row])]).drop_duplicates(
        "t", keep="last").to_csv(ef, index=False)
    if len(trades):
        keep = ["key", "base_sym", "dir", "line", "break_t", "conf_t", "fill_t", "E", "S", "T", "T1", "T_src", "status", "rule",
                "partial_t", "exit_t", "exit_px", "stop_fill_1m", "last_px", "r1", "r_open", "risk_gbp", "pnl_gbp"]
        trades[[c for c in keep if c in trades]].to_csv(OUT / "trades.csv", index=False)
    elif (OUT / "trades.csv").exists():  # no trades any more: keep only the header
        pd.read_csv(OUT / "trades.csv").head(0).to_csv(OUT / "trades.csv", index=False)
    wins = int((closed.r1 > 0).sum()) if len(closed) else 0
    write_app_data(now, r, trades, closed, opn, eq, unreal, wins, len(syms), errs)
    status = (f"# Paper account (v3 strategy, demo only)\n\nFilters: 1h trend {'on' if EN.USE_TREND else 'OFF'}, 1.5R room {'on' if EN.USE_ROOM else 'OFF'}. Max open trades: {MAX_OPEN} (from {CAP_FROM:%d %b %H:%M} UTC).\n\nUpdated {now:%Y-%m-%d %H:%M} UTC. Counting trades from {(RESET_AT if SWITCH is not None else GO_LIVE):%Y-%m-%d %H:%M} UTC.\n\n"
              f"- Equity (realised): £{eq:,.2f}  | with open trades: £{eq + unreal:,.2f}\n"
              f"- Closed trades: {len(closed)} (wins {wins}), open: {len(opn)}\n"
              f"- Average R per closed trade: {closed.r1.mean() if len(closed) else float('nan'):+.3f}\n"
              f"- Symbols scanned: {len(syms)}, errors: {len(errs)} {errs[:10]}\n"
              + (f"- Price data up to (last complete hour): oldest {min(last.values())}, newest {max(last.values())}; "
                 f"behind by 2h+: {sorted(k for k, v in last.items() if v and pd.Timestamp(v) < now - pd.Timedelta('3h'))}\n"
                 if FX and last else ""))
    (OUT / "status.md").write_text(status)
    # daily summary at the 20:00 UTC run
    today = now.strftime("%Y-%m-%d")
    if now.hour >= 20 and state.get("last_daily") != today:
        td = closed[pd.to_datetime(closed.exit_t, utc=True).dt.strftime("%Y-%m-%d") == today] if len(closed) else closed
        send(f"📊 گزارش روزانه حساب دمو\nموجودی: £{eq:,.2f} (با معاملات باز £{eq + unreal:,.2f})\n"
             f"امروز بسته شده: {len(td)} معامله، {(float(td.pnl_gbp.sum()) if len(td) else 0):+.2f}£\n"
             f"باز: {len(opn)} | کل بسته‌شده از شروع: {len(closed)} (برد {wins})")
        state["last_daily"] = today
    if errs:
        print("errors:", errs)
    state["last_run"] = str(now)
    sf.write_text(json.dumps(state, indent=0))


if __name__ == "__main__":
    main()
