"""گره‌های عرضه و تقاضای ۱ ساعته (طبق تعریف کاربر) و معامله در اولین برگشت.

تعریف گره:
  - دست‌کم ۴ کندل ۱ ساعتهٔ پشت سر هم که بدنه‌هایشان هم‌پوشانی دارند (یک ناحیهٔ مشترک بین همهٔ بدنه‌ها).
  - حد بالا و پایین گره = سقف و کف این کندل‌ها. دو نسخه: با سایه (wick) یا فقط بدنه (body).
  - خروج: ظرف حداکثر ۳ کندل بعد، قیمت از گره خارج شود و به فاصلهٔ m برابر ارتفاع گره برسد (m = 1، 2، 3)،
    بدون برگشت به داخل گره در حین خروج. خروج رو به بالا = تقاضا (خرید)، رو به پایین = عرضه (فروش).

معامله:
  - فقط اولین برگشت به گره، حداکثر تا ۵ روز بعد از خروج.
  - سفارش limit روی لبهٔ نزدیک گره؛ حد ضرر پشت لبهٔ دور + ۰٫۱ ATR.
  - تارگت‌ها: 1R، 2R، 3R، و سقف/کفِ حرکت بعد از خروج (ext). بستن اجباری بعد از ۴۸ ساعت.
  - شبیه‌سازی با کندل ۱۵ دقیقه‌ای. محافظه‌کارانه: اگر در کندل ورود حد ضرر هم لمس شود، ضرر.
  - کارمزد واقعی: ورود و تارگت با limit (۰٫۰۲٪)، حد ضرر/بستن اجباری با market (۰٫۰۵٪ + ۰٫۰۲٪ لغزش).
    نسخهٔ سخت‌گیرانه هم با ۰٫۱٪ رفت‌وبرگشت گزارش می‌شود.

python -m ml.zones [--cache | --synthetic]
"""
import argparse
import json
import logging
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from btc_agent.config import DATA_DIR

log = logging.getLogger("ml")
OUT = DATA_DIR / "ml"
MIN_BASE, MAX_BASE = 4, 48
DEP_CANDLES = 3
EXPIRY_H = 120
TIME_STOP_H = 48
BUFFER_ATR = 0.1
TARGETS_R = [1.0, 2.0, 3.0]
MAKER, TAKER, SLIP, CONSERVATIVE = 0.0002, 0.0005, 0.0002, 0.001
SELECTION_END = pd.Timestamp("2022-12-31", tz="UTC")
CONFIGS = [(edge, m) for edge in ("wick", "body") for m in (1, 2, 3)]


# ============================================================ تشخیص گره
def find_bases(h):
    o, c = h.open.values, h.close.values
    bl, bh = np.minimum(o, c), np.maximum(o, c)
    n, i, bases = len(h), 0, []
    while i < n - MIN_BASE:
        lo_, hi_, e, j = bl[i], bh[i], i, i + 1
        while j < n and j - i < MAX_BASE:
            nlo, nhi = max(lo_, bl[j]), min(hi_, bh[j])
            if nlo > nhi:
                break
            lo_, hi_, e, j = nlo, nhi, j, j + 1
        if e - i + 1 >= MIN_BASE:
            bases.append((i, e))
            i = e + 1
        else:
            i += 1
    return bases


def departure(h_hi, h_lo, h_cl, e, zh, zl, m):
    """خروج معتبر؟ خروجی: (جهت، اندیس کندلی که خروج کامل شد) یا None."""
    H = zh - zl
    n = len(h_hi)
    for sign in (1, -1):
        broke = None
        for k in range(e + 1, min(e + 1 + DEP_CANDLES, n)):
            if broke is None:
                if (h_cl[k] > zh) if sign == 1 else (h_cl[k] < zl):
                    broke = k
            elif (h_lo[k] <= zh) if sign == 1 else (h_hi[k] >= zl):
                break                                   # در حین خروج به گره برگشت
            if broke is not None:
                reached = (h_hi[k] >= zh + m * H) if sign == 1 else (h_lo[k] <= zl - m * H)
                if reached:
                    return sign, k
    return None


def atr_1h(h, n=14):
    pc = h.close.shift()
    tr = pd.concat([h.high - h.low, (h.high - pc).abs(), (h.low - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean().values


# ============================================================ اولین برگشت و معامله
def first_retest_trade(m15, t_start, sign, zh, zl, buf):
    """کندل‌های ۱۵ دقیقه‌ای از t_start؛ اولین لمس لبهٔ نزدیک و نتیجهٔ معامله."""
    i0 = m15.index.searchsorted(t_start)
    i1 = m15.index.searchsorted(t_start + pd.Timedelta(hours=EXPIRY_H))
    hi, lo, op, cl = (m15[k].values for k in ("high", "low", "open", "close"))
    near = zh if sign == 1 else zl
    stop = (zl - buf) if sign == 1 else (zh + buf)
    seg_touch = lo[i0:i1] <= near if sign == 1 else hi[i0:i1] >= near
    if not seg_touch.any():
        return None
    f = i0 + int(np.argmax(seg_touch))
    ext = hi[i0:f].max() if (sign == 1 and f > i0) else (lo[i0:f].min() if f > i0 else near)
    fill = min(near, op[f]) if sign == 1 else max(near, op[f])
    risk = (fill - stop) * sign
    if risk <= 0:
        return None
    end = m15.index.searchsorted(m15.index[f] + pd.Timedelta(hours=TIME_STOP_H))
    tgts = {f"{t:g}R": fill + sign * t * risk for t in TARGETS_R}
    if (ext - fill) * sign >= 0.5 * risk:
        tgts["ext"] = ext
    res = {"fill_time": m15.index[f], "fill": fill, "stop": stop, "risk_pct": risk / fill * 100,
           "ext_R": (ext - fill) * sign / risk, "hours_to_retest": (m15.index[f] - t_start).total_seconds() / 3600}
    for name, tg in tgts.items():
        r, how = None, "time"
        for j in range(f, min(end, len(m15))):
            if (lo[j] <= stop) if sign == 1 else (hi[j] >= stop):
                r, how = -1.0, "stop"
                break
            if j > f and ((hi[j] >= tg) if sign == 1 else (lo[j] <= tg)):
                r, how = (tg - fill) * sign / risk, "target"
                break
        if r is None:
            last = cl[min(end, len(m15)) - 1]
            r = (last - fill) * sign / risk
        exit_cost = MAKER if how == "target" else TAKER + SLIP
        res[f"r_{name}"] = r - (MAKER + exit_cost) * fill / risk
        res[f"rc_{name}"] = r - CONSERVATIVE * fill / risk
    return res


def build_trades(h, m15, placebo=False, seed=7):
    hh, hl, hc, hv = h.high.values, h.low.values, h.close.values, h.volume.values
    o, c = h.open.values, h.close.values
    atr = atr_1h(h)
    ema480 = h.close.ewm(span=480, adjust=False).mean().values
    ema1200 = h.close.ewm(span=1200, adjust=False).mean().values
    lr = np.log(h.close).diff()
    rv24 = (lr.rolling(24).std() * np.sqrt(24)).values
    vol48 = pd.Series(hv).rolling(48).mean().values
    if placebo:   # پنجره‌های تصادفی ۴ تا ۸ کندلی، بدون شرط هم‌پوشانی بدنه
        rng = np.random.default_rng(seed)
        starts = np.sort(rng.choice(np.arange(1300, len(h) - 60), size=len(h) // 3, replace=False))
        bases = [(s, s + int(rng.integers(3, 8))) for s in starts]
    else:
        bases = find_bases(h)
    rows = []
    for s, e in bases:
        if e < 1300 or e + DEP_CANDLES + 1 >= len(h):      # ۱۳۰۰ کندل اول برای گرم شدن EMAها
            continue
        for edge, m in (CONFIGS if not placebo else [("wick", 1)]):
            if edge == "wick":
                zh, zl = hh[s:e + 1].max(), hl[s:e + 1].min()
            else:
                zh, zl = np.maximum(o[s:e + 1], c[s:e + 1]).max(), np.minimum(o[s:e + 1], c[s:e + 1]).min()
            H = zh - zl
            if H <= 0:
                continue
            dep = departure(hh, hl, hc, e, zh, zl, m)
            if dep is None:
                continue
            sign, k = dep
            t_start = h.index[k] + pd.Timedelta(hours=1)
            tr = first_retest_trade(m15, t_start, sign, zh, zl, BUFFER_ATR * atr[e])
            if tr is None:
                continue
            fi = max(h.index.searchsorted(tr["fill_time"]) - 1, 0)   # آخرین کندل ساعتی بسته‌شده قبل از ورود
            mid = (zh + zl) / 2
            rows.append({
                "config": f"{edge}|m{m}" if not placebo else "placebo", "dir": sign,
                "zone_formed": h.index[e], "zone_high": zh, "zone_low": zl,
                "base_len": e - s + 1, "height_atr": H / atr[e], "height_pct": H / mid * 100,
                "dep_candles": k - e, "dep_move_H": ((hh[e + 1:k + 1].max() - zh) if sign == 1 else (zl - hl[e + 1:k + 1].min())) / H,
                "base_vol_ratio": hv[s:e + 1].mean() / vol48[s] if vol48[s] > 0 else np.nan,
                "dep_vol_ratio": hv[e + 1:k + 1].mean() / hv[s:e + 1].mean() if hv[s:e + 1].mean() > 0 else np.nan,
                "trend_480": sign * np.log(hc[fi] / ema480[fi]), "trend_1200": sign * np.log(hc[fi] / ema1200[fi]),
                "rv24": rv24[fi], "atr_pct": atr[fi] / hc[fi] * 100,
                "retest_hour": tr["fill_time"].hour, "retest_dow": tr["fill_time"].dayofweek,
                "round_dist_atr": abs(mid - round(mid / 1000) * 1000) / atr[e],
                **tr})
    return pd.DataFrame(rows)


# ============================================================ آمار و فیلتر
def stats(r):
    r = np.asarray(r, dtype=float)
    r = r[~np.isnan(r)]
    if len(r) < 3:
        return {"n": int(len(r))}
    eq = np.r_[0, np.cumsum(r)]
    gains, losses = r[r > 0].sum(), -r[r < 0].sum()
    return {"n": int(len(r)), "win_pct": round(float(np.mean(r > 0) * 100), 1), "avg_r": round(float(r.mean()), 3),
            "total_r": round(float(r.sum()), 1), "profit_factor": round(float(gains / losses), 2) if losses else None,
            "t_stat": round(float(r.mean() / (r.std(ddof=1) / np.sqrt(len(r)))), 2),
            "max_dd_r": round(float(np.max(np.maximum.accumulate(eq) - eq)), 1)}


TARGET_NAMES = [f"{t:g}R" for t in TARGETS_R] + ["ext"]


def summarize(tr):
    out = {}
    for (cfg, d), g in tr.groupby(["config", "dir"]):
        key = f"{cfg}|{'long' if d == 1 else 'short'}"
        out[key] = {"n": int(len(g)), "median_risk_pct": round(float(g.risk_pct.median()), 3)}
        sel, conf = g[g.fill_time <= SELECTION_END], g[g.fill_time > SELECTION_END]
        for t in TARGET_NAMES:
            yearly = g.groupby(g.fill_time.dt.year)[f"r_{t}"].mean()
            out[key][t] = {"selection": stats(sel[f"r_{t}"]), "confirmation": stats(conf[f"r_{t}"]),
                           "confirmation_conservative_costs": stats(conf[f"rc_{t}"]),
                           "years_positive": f"{int((yearly > 0).sum())}/{int(yearly.notna().sum())}"}
    return out


FEATS = ["dir", "base_len", "height_atr", "height_pct", "dep_candles", "dep_move_H", "base_vol_ratio",
         "dep_vol_ratio", "trend_480", "trend_1200", "rv24", "atr_pct", "retest_hour", "retest_dow",
         "round_dist_atr", "risk_pct", "ext_R", "hours_to_retest"]


def ml_filter(tr, target="2R"):
    """walk-forward: یاد می‌گیرد کدام گره‌ها در اولین برگشت جواب می‌دهند. فقط معامله‌هایی با EV مثبت گرفته می‌شوند."""
    from sklearn.ensemble import HistGradientBoostingClassifier
    col = f"r_{target}"
    t = tr.dropna(subset=[col]).copy()
    t["year"] = t.fill_time.dt.year
    tmult = {"1R": 1, "2R": 2, "3R": 3}.get(target, 2)
    t["p"] = np.nan
    for y in sorted(t.year.unique()):
        if y < 2021:
            continue
        trn, tst = t.year < y, t.year == y
        if trn.sum() < 300:
            continue
        m = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.03, max_iter=250, min_samples_leaf=60,
                                           l2_regularization=1.0, random_state=0)
        m.fit(t.loc[trn, FEATS], (t.loc[trn, col] > 0).astype(int))
        t.loc[tst, "p"] = m.predict_proba(t.loc[tst, FEATS])[:, 1]
    t = t[t.p.notna()]
    if len(t) < 30:
        return None
    t["ev"] = t.p * tmult - (1 - t.p)
    out = {"target": target, "test_from": str(t.fill_time.min().date()), "all": stats(t[col])}
    for thr in (0.0, 0.1, 0.2, 0.3):
        g = t[t.ev > thr]
        out[f"ev>{thr}"] = stats(g[col])
        out[f"ev>{thr}_by_year"] = {int(y): stats(gg[col]) for y, gg in g.groupby("year")}
    out["calibration"] = []
    for lo_, hi_ in ((0, .25), (.25, .3), (.3, .35), (.35, .4), (.4, .5), (.5, 1)):
        g = t[(t.p >= lo_) & (t.p < hi_)]
        if len(g) >= 20:
            out["calibration"].append({"p": f"{lo_:.2f}-{hi_:.2f}", "n": int(len(g)),
                                       "win_pct": round(float((g[col] > 0).mean() * 100), 1),
                                       "avg_r": round(float(g[col].mean()), 3)})
    return out


def to_markdown(summary, placebo, mlf, meta):
    L = [f"# 1h supply/demand zones — first retest backtest ({meta['generated']})", "",
         f"Data {meta['from']} → {meta['to']}. Zones: ≥4 1h candles with overlapping bodies, departure within "
         f"{DEP_CANDLES} candles reaching m × zone height. Limit at near edge on FIRST retest (≤{EXPIRY_H}h), stop beyond far "
         f"edge + {BUFFER_ATR} ATR, {TIME_STOP_H}h time stop. Simulated on 15m candles, stop wins ties in the entry candle.", "",
         "Costs: realistic = maker 0.02% entry/target, taker 0.05% + 0.02% slippage on stop. 'cons.' = 0.1% round trip.",
         "Selection = fills up to 2022, confirmation = 2023 onwards.", "",
         "| config | dir | target | n (conf.) | median risk | sel. avg R (t) | conf. avg R (t) | conf. win% | conf. avg R cons. | years + |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    rows = []
    for key, s in summary.items():
        cfg, d = key.rsplit("|", 1)
        for t in TARGET_NAMES:
            b = s[t]
            if b["confirmation"].get("n", 0) >= 30:
                rows.append((b["confirmation"]["avg_r"], cfg, d, t, b, s["median_risk_pct"]))
    for _, cfg, d, t, b, risk in sorted(rows, key=lambda x: -x[0]):
        se, co, cc = b["selection"], b["confirmation"], b["confirmation_conservative_costs"]
        L.append(f"| {cfg} | {d} | {t} | {co['n']} | {risk}% | {se.get('avg_r', 0):+.3f} ({se.get('t_stat')}) | "
                 f"{co['avg_r']:+.3f} ({co['t_stat']}) | {co['win_pct']} | {cc.get('avg_r', 0):+.3f} | {b['years_positive']} |")
    L += ["", "## Placebo (random 4–8 candle windows, same trade rules) — the definition should beat this", "",
          "| dir | target | n | avg R | win% |", "|---|---|---|---|---|"]
    for key, s in placebo.items():
        for t in TARGET_NAMES:
            a = s[t]["confirmation"]
            if a.get("n", 0) >= 30:
                L.append(f"| {key.rsplit('|', 1)[1]} | {t} | {a['n']} | {a['avg_r']:+.3f} | {a['win_pct']} |")
    for cfg, res in mlf.items():
        L += ["", f"## ML zone filter — {cfg}, target {res['target']} (walk-forward from {res['test_from']})", "",
              "| take trades with | n | win% | avg R | total R | PF | t | max DD R |", "|---|---|---|---|---|---|---|---|"]
        for k in ("all", "ev>0.0", "ev>0.1", "ev>0.2", "ev>0.3"):
            s = res[k]
            if s.get("n", 0) >= 3:
                L.append(f"| {k} | {s['n']} | {s['win_pct']} | {s['avg_r']:+.3f} | {s['total_r']} | {s['profit_factor']} | {s['t_stat']} | {s['max_dd_r']} |")
        yb = res["ev>0.1_by_year"]
        L.append("")
        L.append("EV>0.1 by year: " + "; ".join(f"{y}: n={s['n']}, {s.get('avg_r', 0):+.3f}R" for y, s in yb.items()))
        L.append("Calibration: " + "; ".join(f"p {c['p']}: n={c['n']}, win {c['win_pct']}%" for c in res["calibration"]))
    L += ["", "Breakeven win rate: 50% at 1R, 33% at 2R, 25% at 3R (plus costs). t below ~2 = not proven."]
    return "\n".join(L)


def main(use_cache=False, synthetic=False):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if synthetic:
        from .synthetic import hourly_from_15m, make_15m
        m = make_15m()
        data = {"btc_15m": m, "btc_1h": hourly_from_15m(m)}
    else:
        from .history import load_all
        data = load_all(use_cache)
    h, m15 = data["btc_1h"], data["btc_15m"]
    tr = build_trades(h, m15)
    pl = build_trades(h, m15, placebo=True)
    log.info("zone trades: %d, placebo trades: %d", len(tr), len(pl))
    summary, placebo = summarize(tr), summarize(pl)
    mlf = {}
    for cfg in tr.config.unique():
        res = ml_filter(tr[tr.config == cfg], "2R")
        if res:
            mlf[cfg] = res
    meta = {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            "from": str(h.index.min().date()), "to": str(h.index.max().date())}
    OUT.mkdir(parents=True, exist_ok=True)
    tr.to_csv(OUT / "zone_trades.csv.gz", compression="gzip", index=False)
    (OUT / "zones.json").write_text(json.dumps({"meta": meta, "summary": summary, "placebo": placebo, "ml": mlf},
                                               indent=1, default=str))
    md = to_markdown(summary, placebo, mlf, meta)
    (OUT / "zones.md").write_text(md)
    print(md)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", action="store_true")
    ap.add_argument("--synthetic", action="store_true")
    a = ap.parse_args()
    main(a.cache, a.synthetic)
