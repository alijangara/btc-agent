"""Builds trades.csv, skipped_signals.csv, weekly_R.csv and the Part C / Part D tables from review_export_*.csv.
python -m ml.review_analysis  -> data/ml/review/out/*
"""
import glob

import numpy as np
import pandas as pd

from .zones_bo4h import OUT

O = OUT / "review" / "out"
O.mkdir(parents=True, exist_ok=True)
DEV7 = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "ADAUSDT", "LINKUSDT", "SOLUSDT", "XRPUSDT"]
ROUND1 = ["DOGEUSDT", "AVAXUSDT", "DOTUSDT"]
HOLD = ["LTCUSDT", "ETCUSDT", "BCHUSDT", "TRXUSDT", "XLMUSDT", "ATOMUSDT", "UNIUSDT", "FILUSDT", "NEARUSDT", "AAVEUSDT"]
SPLIT = pd.Timestamp("2025-07-01", tz="UTC")
TS = ["break_t", "fill_t", "exit_t", "conf_t", "line_known_t", "partial_t"]


def cset(s):
    return "development" if s in DEV7 else "first round" if s in ROUND1 else "first holdout" if s in HOLD else "new"


def load():
    x = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(str(OUT / "review_export_*.csv")))], ignore_index=True)
    for c in TS:
        if c in x:
            x[c] = pd.to_datetime(x[c], utc=True, format="mixed")
    u = pd.read_csv(OUT / "bt_univ_list.csv").set_index("sym")
    x["coin_set"] = x.sym.map(cset)
    x["first_trading_date"] = pd.to_datetime(x.sym.map(u.listed))
    x["established"] = x.first_trading_date.dt.year <= 2020
    return x, u


def tstat(r):
    r = pd.Series(r).dropna()
    return r.mean() / r.std(ddof=1) * np.sqrt(len(r)) if len(r) > 1 else np.nan


def nw_t(x, lags=4):
    x = np.asarray(x, float)
    T, m = len(x), x.mean()
    e = x - m
    g = [e[j:] @ e[:T - j] / T for j in range(lags + 1)]
    v = g[0] + 2 * sum((1 - j / (lags + 1)) * g[j] for j in range(1, lags + 1))
    return m / np.sqrt(v / T)


def summ(t):
    r = t.r
    st = t.status
    return {"trades": len(t), "win_rate": round((r > 0).mean(), 4) if len(t) else np.nan,
            "avg_R": round(r.mean(), 4) if len(t) else np.nan, "total_R": round(r.sum(), 4), "t": round(tstat(r), 2),
            "trail": int((st == "trail").sum()), "stop": int((st == "stop").sum()), "target": int((st == "target").sum()),
            "other_exit": int((~st.isin(["trail", "stop", "target"])).sum())}


def btc_trend():
    h = pd.read_csv(OUT / "coin" / "BTCUSDT_1h.csv.gz", index_col=0, parse_dates=True)
    M = (h.high.rolling(108).max() + h.low.rolling(108).min()) / 2
    t = np.where((h.close > M) & (M >= M.shift(24)), 1, np.where((h.close < M) & (M <= M.shift(24)), -1, 0))
    return pd.Series(t, h.index)


def build():
    x, u = load()
    b = x[x["var"] == "base"].copy()
    t = b[b.r.notna()].copy().sort_values("fill_t").reset_index(drop=True)
    t["half"] = np.where(t.fill_t < SPLIT, "first", "second")
    # context
    fills, exits = t.fill_t.values, t.exit_t.values
    t["n_other_open"] = [int(((fills < f) & (exits > f)).sum()) for f in fills]
    bt = btc_trend()
    key = t.fill_t.dt.floor("h") - pd.Timedelta("1h")
    t["btc_trend_at_fill"] = key.map(bt).map({1: "up", -1: "down", 0: "neutral"})
    t["on_green_within_band"] = [min(abs(a - l), abs(c - l)) < bd for a, c, l, bd in zip(t.zlo, t.zhi, t.line, t.band)]
    t["held_over_weekend"] = [bool((pd.date_range(f.normalize(), e.normalize()).dayofweek >= 5).any())
                              for f, e in zip(t.fill_t, t.exit_t)]
    t["fill_dow"] = t.fill_t.dt.day_name()
    t["coin_age_y"] = (t.fill_t.dt.tz_localize(None) - t.first_trading_date).dt.days / 365.25
    out = pd.DataFrame({
        "coin": t.sym, "side": np.where(t.dir == 1, "long", "short"), "coin_set": t.coin_set,
        "group": np.where(t.established, "established", "newer"), "first_trading_date": t.first_trading_date.dt.date,
        "vol90_usd_at_fill": t.vol90_usd.round(0),
        "red_line": t.line, "red_line_known_t": t.line_known_t, "red_line_pivots": t.line_touches,
        "on_green_within_band": t.on_green_within_band, "atr1h_at_breakout": t.a1h_brk,
        "band_half_width": t.band, "band_upper": t.line + t.band, "band_lower": t.line - t.band,
        "breakout_close_t": t.break_t + pd.Timedelta("1h"), "confirmation_bar_close_t": t.conf_t + pd.Timedelta("1h"),
        "fill_t": t.fill_t, "fill_dow": t.fill_dow, "held_over_weekend": t.held_over_weekend,
        "entry": t.E, "stop": t.S, "target": t["T"], "target_source": t.T_src.fillna("none"),
        "target_R": t.room_R, "partial_t": t.partial_t, "partial_px": t.partial_px,
        "exit_t": t.exit_t, "exit_px": t.exit_px_final, "exit_reason": t.status, "r_net": t.r, "cost_R": t.cost_R,
        "worst_pre_partial_R": t.worst_pre_partial_R, "worst_pre_partial_h": t.worst_pre_partial_h,
        "worst_all_R": t.worst_all_R, "worst_all_h": t.worst_all_h, "best_all_R": t.best_all_R,
        "best_all_h": t.best_all_h, "beyond_entry_fillbar_pct": t.beyond_fillbar_pct,
        "beyond_entry_first_hour_pct": t.beyond_1h_pct, "n_other_open": t.n_other_open,
        "btc_trend_at_fill": t.btc_trend_at_fill})
    out.to_csv(O / "trades.csv", index=False)
    sk = b[b.r.isna()].copy()
    reason = sk.status.map({"against 1h trend": "trend filter", "no room (<1R)": "room rule",
                            "no return yet": "price never returned", "open": "filled, still open at data end (excluded from totals)"}).fillna("other: " + sk.status.astype(str))
    pd.DataFrame({"coin": sk.sym, "side": np.where(sk.dir == 1, "long", "short"),
                  "group": np.where(sk.established, "established", "newer"),
                  "red_line": sk.line, "breakout_close_t": sk.break_t + pd.Timedelta("1h"),
                  "confirmation_bar_close_t": sk.conf_t + pd.Timedelta("1h"), "return_t": sk.fill_t,
                  "reason": reason, "room_R": sk.room_R,
                  "blocking_level": np.where(reason == "room rule", sk.T_src, "")}).sort_values(
        "breakout_close_t").to_csv(O / "skipped_signals.csv", index=False)
    return x, t, sk
