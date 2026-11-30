"""مرحلهٔ ۲: بک‌تست ستاپ‌های مشخص معاملاتی.

برای هر روز کاری، در لحظهٔ T (۰۸:۳۰ نیویورک) فقط با داده‌های موجود تا T، ستاپ‌ها سفارش می‌سازند:
جهت، نوع سفارش (market / limit / stop)، ورود، حد ضرر. تارگت‌ها به‌صورت ضریبی از ریسک (R) سنجیده
می‌شوند: 1R، 1.5R، 2R و 3R. سفارش تا ۱۶:۰۰ نیویورک معتبر است؛ معاملهٔ باز در پایان افق (۲۴ ساعت
بعد از باز شدن نیویورک) با قیمت بازار بسته می‌شود.

شبیه‌سازی محافظه‌کارانه با کندل ۱ ساعته:
- اگر در یک کندل هم حد ضرر و هم تارگت لمس شود، ضرر حساب می‌شود.
- در کندل ورود فقط حد ضرر بررسی می‌شود (تارگت از کندل بعد).
- کارمزد رفت‌وبرگشت ۰٫۱٪ از هر معامله کم می‌شود (به R تبدیل می‌شود).

python -m ml.setups [--cache | --synthetic]
"""
import argparse
import json
import logging
from datetime import datetime, time as dtime, timezone

import numpy as np
import pandas as pd

from btc_agent.config import DATA_DIR

from . import dataset as D

log = logging.getLogger("ml")
OUT = DATA_DIR / "ml"
TARGETS_R = [1.0, 1.5, 2.0, 3.0]
COST_PCT = 0.001                 # کارمزد + لغزش رفت‌وبرگشت
SELECTION_END = pd.Timestamp("2022-12-31")
NY, LON = D.NY, D.LON


# ============================================================ شبیه‌ساز
def simulate(c, sign, etype, entry, stop, valid_until):
    """c: کندل‌های ساعتی از T تا پایان افق. خروجی: None اگر فعال نشد، وگرنه R برای هر تارگت."""
    hi, lo, cl, idx = c.high.values, c.low.values, c.close.values, c.index
    fill = None
    for i in range(len(c)):
        if idx[i] >= valid_until:
            break
        if etype == "market":
            fill = i
        elif etype == "limit":
            fill = i if (lo[i] <= entry if sign == 1 else hi[i] >= entry) else None
        else:
            fill = i if (hi[i] >= entry if sign == 1 else lo[i] <= entry) else None
        if fill is not None:
            break
    if fill is None:
        return None
    risk = (entry - stop) * sign
    cost_r = COST_PCT * entry / risk
    out = {}
    for tr in TARGETS_R:
        tgt = entry + sign * tr * risk
        r = None
        for j in range(fill, len(c)):
            stop_hit = lo[j] <= stop if sign == 1 else hi[j] >= stop
            tgt_hit = (hi[j] >= tgt if sign == 1 else lo[j] <= tgt) and j > fill
            if stop_hit:
                r = -1.0
                break
            if tgt_hit:
                r = tr
                break
        if r is None:
            r = (cl[-1] - entry) * sign / risk        # بسته شدن در پایان افق
        out[f"r_{tr}"] = r - cost_r
    out["fill_hour"] = int(fill)
    out["risk_pct"] = risk / entry * 100
    return out


# ============================================================ ستاپ‌ها
def _ok(risk, S):
    return 0.3 * S <= risk <= 2.0 * S


def candidates(row, lv, S, rng):
    """همهٔ ستاپ‌های این روز. row = ویژگی‌های دیتاست، lv = سطوح قیمتی، S = سیگمای روزانه به دلار."""
    ref = row.ref_price
    ah, al, lh, ll, ph, pl = lv["ah"], lv["al"], lv["lh"], lv["ll"], lv["ph"], lv["pl"]
    out = []

    def add(name, sign, etype, entry, stop):
        if _ok((entry - stop) * sign, S):
            out.append((name, sign, etype, entry, stop))

    # ۱. Sweep سشن آسیا در لندن و برگشت به داخل رنج (فیک‌اوت لندن)
    if lh > ah and ref < ah:
        add("london_sweep_reversal", -1, "market", ref, lh + 0.1 * S)
    if ll < al and ref > al:
        add("london_sweep_reversal", 1, "market", ref, ll - 0.1 * S)
    # ۲. شکست رنج لندن در جهت روند
    mid = (lh + ll) / 2
    if row.dist_ema50d > 0 and lh > ref:
        e = lh + 0.05 * S
        add("london_breakout_trend", 1, "stop", e, min(mid, e - 0.3 * S))
    if row.dist_ema50d < 0 and ll < ref:
        e = ll - 0.05 * S
        add("london_breakout_trend", -1, "stop", e, max(mid, e + 0.3 * S))
    # ۳. برگشت از سقف/کف روز قبل (limit)
    if pl < ref and ref - pl < 1.5 * S:
        add("prev_day_fade", 1, "limit", pl, pl - 0.5 * S)
    if ph > ref and ph - ref < 1.5 * S:
        add("prev_day_fade", -1, "limit", ph, ph + 0.5 * S)
    # ۴. شکست سقف/کف روز قبل (stop)
    if ph > ref and ph - ref < 1.5 * S:
        add("prev_day_breakout", 1, "stop", ph, ph - 0.75 * S)
    if pl < ref and ref - pl < 1.5 * S:
        add("prev_day_breakout", -1, "stop", pl, pl + 0.75 * S)
    # ۵. برگشت به میانگین بعد از حرکت شدید ۲۴ ساعته
    sp = S / ref
    if row.ret_24h < -1.5 * sp:
        add("mean_reversion_24h", 1, "market", ref, ref - S)
    if row.ret_24h > 1.5 * sp:
        add("mean_reversion_24h", -1, "market", ref, ref + S)
    # ۶. ادامهٔ مومنتوم
    if row.ret_24h > 1.0 * sp:
        add("momentum_24h", 1, "market", ref, ref - S)
    if row.ret_24h < -1.0 * sp:
        add("momentum_24h", -1, "market", ref, ref + S)
    # ۷. پولبک در روند به کف/سقف سشن لندن
    if row.dist_ema20d > 0 and row.dist_ema50d > 0 and 0.2 * S <= ref - ll <= 1.5 * S:
        add("trend_pullback_london", 1, "limit", ll, ll - 0.5 * S)
    if row.dist_ema20d < 0 and row.dist_ema50d < 0 and 0.2 * S <= lh - ref <= 1.5 * S:
        add("trend_pullback_london", -1, "limit", lh, lh + 0.5 * S)
    # ۸. پایه: ورود تصادفی (برای مقایسه؛ باید حدوداً منفیِ کارمزد بدهد)
    sign = 1 if rng.random() < 0.5 else -1
    add("random_baseline", sign, "market", ref, ref - sign * 0.75 * S)
    return out


def run_setups(data, df):
    h = data["btc_1h"]
    rng = np.random.default_rng(42)
    trades = []
    for date, row in df.iterrows():
        if pd.isna(row.get("y_exc")) or pd.isna(row.sigma_current) or pd.isna(row.dist_ema50d):
            continue
        d = date.date()
        T = pd.Timestamp(datetime.combine(d, dtime(8, 30), NY)).tz_convert("UTC")
        open_ = pd.Timestamp(datetime.combine(d, dtime(9, 30), NY)).tz_convert("UTC")
        close_ = pd.Timestamp(datetime.combine(d, dtime(16, 0), NY)).tz_convert("UTC")
        end = open_ + pd.Timedelta(hours=24)
        d0 = pd.Timestamp(datetime.combine(d, dtime(0, 0), LON)).tz_convert("UTC")
        d8 = pd.Timestamp(datetime.combine(d, dtime(8, 0), LON)).tz_convert("UTC")
        last_closed = T.floor("h") - D.H
        asia = h[(h.index >= d0) & (h.index < d8)]
        lon = h[(h.index >= d8) & (h.index <= last_closed)]
        prev = h[(h.index >= d0 - pd.Timedelta(days=1)) & (h.index < d0)]
        if not (len(asia) and len(lon) and len(prev)):
            continue
        lv = {"ah": asia.high.max(), "al": asia.low.min(), "lh": lon.high.max(), "ll": lon.low.min(),
              "ph": prev.high.max(), "pl": prev.low.min()}
        S = row.sigma_current * row.ref_price
        c = h[(h.index >= T.ceil("h")) & (h.index < end)]
        if len(c) < 20:
            continue
        for name, sign, etype, entry, stop in candidates(row, lv, S, rng):
            res = simulate(c, sign, etype, entry, stop, close_)
            trades.append({"date": date, "setup": name, "dir": sign, "type": etype, "entry": entry,
                           "stop": stop, "filled": res is not None, **(res or {})})
    return pd.DataFrame(trades)


# ============================================================ آمار
def stats(r):
    r = np.asarray(r, dtype=float)
    if len(r) == 0:
        return {"n": 0}
    eq = np.cumsum(r)
    dd = float(np.max(np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq]))
    gains, losses = r[r > 0].sum(), -r[r < 0].sum()
    return {"n": int(len(r)), "win_pct": round(float(np.mean(r > 0) * 100), 1),
            "avg_r": round(float(r.mean()), 3), "total_r": round(float(r.sum()), 1),
            "profit_factor": round(float(gains / losses), 2) if losses > 0 else None,
            "t_stat": round(float(r.mean() / (r.std(ddof=1) / np.sqrt(len(r)))), 2) if len(r) > 2 else None,
            "max_dd_r": round(dd, 1)}


def summarize(tr):
    out = {}
    f = tr[tr.filled]
    for (setup, d), g in tr.groupby(["setup", "dir"]):
        key = f"{setup}|{'long' if d == 1 else 'short'}"
        fg = f[(f.setup == setup) & (f.dir == d)]
        out[key] = {"signals": int(len(g)), "fill_rate": round(float(g.filled.mean()), 2)}
        for t in TARGETS_R:
            col = f"r_{t}"
            sel = fg[fg.date <= SELECTION_END][col]
            conf = fg[fg.date > SELECTION_END][col]
            yearly = fg.groupby(fg.date.dt.year)[col].mean()
            out[key][f"{t}R"] = {"all": stats(fg[col]), "selection_2018_22": stats(sel),
                                 "confirmation_2023_26": stats(conf),
                                 "years_positive": f"{int((yearly > 0).sum())}/{len(yearly)}",
                                 "by_year_avg_r": {int(y): round(float(v), 3) for y, v in yearly.items()}}
    return out


def robust(summary, min_n=40):
    """ستاپ‌هایی که در هر دو دوره مثبت بوده‌اند و در دورهٔ تأیید هم نمونهٔ کافی دارند."""
    rows = []
    for key, s in summary.items():
        for t in TARGETS_R:
            b = s[f"{t}R"]
            se, co = b["selection_2018_22"], b["confirmation_2023_26"]
            if se.get("n", 0) >= min_n and co.get("n", 0) >= min_n:
                rows.append({"setup": key, "target": f"{t}R", "sel_avg_r": se["avg_r"], "sel_t": se["t_stat"],
                             "conf_avg_r": co["avg_r"], "conf_t": co["t_stat"], "conf_n": co["n"],
                             "conf_win": co["win_pct"], "years_pos": b["years_positive"],
                             "robust": se["avg_r"] > 0 and co["avg_r"] > 0,
                             "proven": se["avg_r"] > 0 and (se["t_stat"] or 0) >= 1 and (co["t_stat"] or 0) >= 2})
    return sorted(rows, key=lambda x: -x["conf_avg_r"])


# ============================================================ فیلتر یادگیری ماشین (meta-labeling)
def ml_filter(tr, df, target=2.0, ev_min=0.15):
    """مدلی که یاد می‌گیرد کدام معامله‌ها (از کدام ستاپ، در چه شرایطی) احتمال برد بیشتری دارند.
    walk-forward: برای هر سال فقط با معاملات سال‌های قبل آموزش می‌بیند.
    سیاست «یک معامله در روز»: از بین ستاپ‌های آن روز، معامله‌ای با بیشترین ارزش انتظاری (EV) و EV > ev_min."""
    from sklearn.ensemble import HistGradientBoostingClassifier
    from .train import recency_weights, usable

    col = f"r_{target}"
    f = tr[tr.filled & (tr.setup != "random_baseline")].copy()
    feats = D.feature_columns(df)
    X = f[["date"]].join(df[feats], on="date")
    for s in sorted(f.setup.unique()):
        X[f"setup_{s}"] = (f.setup == s).astype(float)
    X["dir"] = f.dir.astype(float)
    X["is_limit"] = (f.type == "limit").astype(float)
    X["is_stop"] = (f.type == "stop").astype(float)
    X["risk_pct"] = f.risk_pct
    X["dir_x_trend"] = f.dir * df.loc[f.date, "dist_ema50d"].values
    X["dir_x_ret24"] = f.dir * df.loc[f.date, "ret_24h"].values
    cols = [c for c in X.columns if c != "date"]
    y = (f[col] > 0).astype(int)
    f["p"] = np.nan
    for yr in sorted({d.year for d in f.date if d.year >= 2021}):
        trn = f.date < pd.Timestamp(f"{yr}-01-01")
        tst = (f.date >= pd.Timestamp(f"{yr}-01-01")) & (f.date < pd.Timestamp(f"{yr + 1}-01-01"))
        if trn.sum() < 300 or tst.sum() == 0:
            continue
        uc = usable(X[trn], cols)
        m = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.03, max_iter=250, min_samples_leaf=60,
                                           l2_regularization=1.0, random_state=0)
        m.fit(X.loc[trn, uc], y[trn], sample_weight=recency_weights(pd.DatetimeIndex(f.date[trn])))
        f.loc[tst, "p"] = m.predict_proba(X.loc[tst, uc])[:, 1]
    f = f[f.p.notna()]
    f["ev"] = f.p * target - (1 - f.p)
    test_all = f[col]
    chosen = f[f.ev > ev_min]
    one_per_day = chosen.sort_values("ev").groupby("date").tail(1)
    res = {"target": f"{target}R", "ev_min": ev_min, "test_from": str(f.date.min().date()),
           "unfiltered_all_setups": stats(test_all), "filtered_all": stats(chosen[col]),
           "one_trade_per_day": stats(one_per_day[col]),
           "one_per_day_by_year": {int(y): stats(g[col]) for y, g in one_per_day.groupby(one_per_day.date.dt.year)},
           "filtered_by_setup": {s: stats(g[col]) for s, g in chosen.groupby("setup")},
           "calibration": []}
    for lo_, hi_ in ((0, .3), (.3, .35), (.35, .4), (.4, .5), (.5, 1)):
        g = f[(f.p >= lo_) & (f.p < hi_)]
        if len(g) >= 20:
            res["calibration"].append({"p_range": f"{lo_:.2f}-{hi_:.2f}", "n": int(len(g)),
                                       "actual_win_pct": round(float((g[col] > 0).mean() * 100), 1),
                                       "avg_r": round(float(g[col].mean()), 3)})
    return res, one_per_day


def to_markdown(summary, rob, mlf, meta):
    L = [f"# Setup backtest — {meta['generated']}", "",
         f"{meta['n_days']} weekdays, {meta['from']} → {meta['to']}. Decision at 08:30 NY, orders valid until 16:00 NY, "
         f"exit at stop/target or 24h after NY open. Costs {COST_PCT * 100:.1f}% round trip included. "
         "Conservative: stop wins ties inside a candle.", "",
         "Selection period = 2018–2022, confirmation period = 2023–2026 (never used to pick anything).", "",
         "## Setups ranked by confirmation-period average R (min 40 trades in each period)", "",
         "✅ = positive in both periods. ⭐ = also statistically meaningful (t ≥ 1 in selection, t ≥ 2 in confirmation).", "",
         "| setup | target | sel. avg R (t) | conf. avg R (t) | conf. n | conf. win% | years + | robust |",
         "|---|---|---|---|---|---|---|---|"]
    for r in rob[:20]:
        L.append(f"| {r['setup']} | {r['target']} | {r['sel_avg_r']:+.3f} ({r['sel_t']}) | {r['conf_avg_r']:+.3f} ({r['conf_t']}) | "
                 f"{r['conf_n']} | {r['conf_win']} | {r['years_pos']} | {'⭐' if r['proven'] else '✅' if r['robust'] else ''} |")
    rb = [k for k in summary if k.startswith("random_baseline")]
    L += ["", "Random baseline (should be ≈ minus costs): " +
          "; ".join(f"{k} 2R avg {summary[k]['2.0R']['all'].get('avg_r')}" for k in rb), "",
          f"## ML filter (walk-forward from {mlf['test_from']}, target {mlf['target']}, take EV > {mlf['ev_min']}R)", "",
          "| policy | n | win% | avg R | total R | PF | t | max DD (R) |", "|---|---|---|---|---|---|---|---|"]
    for k in ("unfiltered_all_setups", "filtered_all", "one_trade_per_day"):
        s = mlf[k]
        if s.get("n"):
            L.append(f"| {k} | {s['n']} | {s['win_pct']} | {s['avg_r']:+.3f} | {s['total_r']} | {s['profit_factor']} | {s['t_stat']} | {s['max_dd_r']} |")
    L += ["", "One trade per day, by year:", "", "| year | n | win% | avg R | total R |", "|---|---|---|---|---|"]
    for y, s in mlf["one_per_day_by_year"].items():
        L.append(f"| {y} | {s['n']} | {s['win_pct']} | {s['avg_r']:+.3f} | {s['total_r']} |")
    L += ["", "Calibration (does predicted win probability match reality?):", "",
          "| predicted p | n | actual win% | avg R |", "|---|---|---|---|"]
    for c in mlf["calibration"]:
        L.append(f"| {c['p_range']} | {c['n']} | {c['actual_win_pct']} | {c['avg_r']:+.3f} |")
    L += ["", "Breakeven win rate at 2R ≈ 33% plus costs. Treat any t-stat below ~2 as not proven."]
    return "\n".join(L)


def main(use_cache=False, synthetic=False):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if synthetic:
        from .synthetic import make
        data = make()
    else:
        from .history import load_all
        data = load_all(use_cache)
    df = D.build(data)
    tr = run_setups(data, df)
    log.info("simulated %d candidate orders (%d filled)", len(tr), int(tr.filled.sum()))
    summary = summarize(tr)
    rob = robust(summary)
    mlf, chosen = ml_filter(tr, df)
    meta = {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "n_days": len(df),
            "from": str(df.index.min().date()), "to": str(df.index.max().date())}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "setups.json").write_text(json.dumps({"meta": meta, "summary": summary, "robust": rob, "ml_filter": mlf},
                                                indent=1, default=str))
    tr.to_csv(OUT / "setup_trades.csv.gz", compression="gzip", index=False)
    md = to_markdown(summary, rob, mlf, meta)
    (OUT / "setups.md").write_text(md)
    print(md)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", action="store_true")
    ap.add_argument("--synthetic", action="store_true")
    a = ap.parse_args()
    main(a.cache, a.synthetic)
