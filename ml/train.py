"""آموزش و بک‌تست walk-forward مدل رنج و مدل جهت.

python -m ml.train            دانلود داده، ساخت دیتاست، بک‌تست، و ذخیرهٔ مدل نهایی
python -m ml.train --cache    همان، با ذخیره/استفاده از دادهٔ دانلودشده در ml_cache/
python -m ml.train --synthetic  تست کد با دادهٔ ساختگی (بدون اینترنت)

بک‌تست walk-forward: برای هر سال آزمون Y، مدل فقط با داده‌های قبل از Y آموزش می‌بیند و روی Y سنجیده
می‌شود؛ یعنی دقیقاً مثل اینکه در گذشته زندگی می‌کردیم و آینده را نمی‌دانستیم.

خروجی‌ها در data/ml/:
  backtest.md     گزارش خوانا
  backtest.json   همهٔ عددها
  models.pkl      مدل‌های نهایی (آموزش روی همهٔ داده‌ها) + ثابت‌های کالیبراسیون
  dataset.csv.gz  دیتاست ساخته‌شده
"""
import argparse
import json
import logging
import pickle
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from btc_agent.config import DATA_DIR

from . import dataset as D

log = logging.getLogger("ml")
OUT = DATA_DIR / "ml"
COVERAGES = [0.5, 0.68, 0.8, 0.9]
HALF_LIFE_DAYS = 730          # وزن داده‌ها با هر ۲ سال قدیمی‌تر شدن نصف می‌شود
FIRST_TEST_YEAR = 2021
CONF_BAND = 0.05              # «مطمئن» یعنی احتمال بیرون از ۴۵٪ تا ۵۵٪


def usable(df, feats, min_share=0.05):
    """ویژگی‌هایی که در این بازهٔ آموزش واقعاً داده دارند (مثلاً فاندینگ قبل از ۲۰۲۳ خالی است)."""
    return [f for f in feats if df[f].notna().mean() >= min_share and df[f].nunique() > 1]


def recency_weights(idx, ref=None):
    ref = ref or idx.max()
    age = (ref - idx).days.values
    return 0.5 ** (age / HALF_LIFE_DAYS)


def gbr():
    return HistGradientBoostingRegressor(max_depth=3, learning_rate=0.03, max_iter=300,
                                         min_samples_leaf=40, l2_regularization=1.0, random_state=0)


def gbc():
    return HistGradientBoostingClassifier(max_depth=3, learning_rate=0.03, max_iter=250,
                                          min_samples_leaf=50, l2_regularization=1.0, random_state=0)


def logit():
    return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                         LogisticRegression(C=0.05, max_iter=2000))


# ============================================================ مدل رنج
class RangeModel:
    """پیش‌بینی log(بزرگ‌ترین فاصلهٔ قیمت از مرجع در ۲۴ ساعت). رنج متقارن ±w با پوشش دلخواه:
    w = exp(پیش‌بینی + چندکِ خطاها روی بخش کالیبراسیون)."""

    def __init__(self, features):
        self.features = features

    def fit(self, df):
        n = len(df)
        cut = int(n * 0.8)
        fit_df, cal_df = df.iloc[:cut], df.iloc[cut:]
        self.features = usable(fit_df, self.features)
        z = np.log(fit_df.y_exc.clip(lower=1e-4))
        self.m = gbr().fit(fit_df[self.features], z, sample_weight=recency_weights(fit_df.index))
        resid = np.log(cal_df.y_exc.clip(lower=1e-4)) - self.m.predict(cal_df[self.features])
        self.q = {c: float(np.quantile(resid, c)) for c in COVERAGES}
        return self

    def width(self, df, cov):
        return np.exp(self.m.predict(df[self.features]) + self.q[cov])


class SigmaBaseline:
    """فرمول فعلی ایجنت (DVOL+ATR): w = k·σ، که k روی همان بخش کالیبراسیون تنظیم می‌شود."""

    def fit(self, df):
        cal = df.iloc[int(len(df) * 0.8):]
        ratio = cal.y_exc / cal.sigma_current
        self.k = {c: float(np.quantile(ratio.dropna(), c)) for c in COVERAGES}
        return self

    def width(self, df, cov):
        return self.k[cov] * df.sigma_current.values


def eval_range(test, widths):
    out = {}
    for name, fn in widths.items():
        out[name] = {}
        for c in COVERAGES:
            w = fn(test, c)
            out[name][str(c)] = {"coverage": round(float(np.mean(test.y_exc.values <= w)), 3),
                                 "avg_width_pct": round(float(np.mean(w) * 100), 3)}
    # ادعای فعلی: ±۱σ = «۶۸٪» — واقعاً چند درصد روزها داخلش ماند؟
    out["current_claim_1sigma_coverage"] = round(float(np.mean(test.y_exc <= test.sigma_current)), 3)
    out["current_claim_2sigma_coverage"] = round(float(np.mean(test.y_exc <= 2 * test.sigma_current)), 3)
    return out


# ============================================================ مدل جهت
def rule_score(df):
    """نسخهٔ ساده‌شدهٔ امتیاز سیگنال‌های ایجنت فعلی (فقط بخش‌هایی که سابقهٔ تاریخی دارند)."""
    s = np.zeros(len(df))
    s += 1.5 * (np.sign(df.dist_ema20d) + np.sign(df.dist_ema50d) + np.sign(df.dist_ema200d)) / 3
    s += np.where(df.rsi_4h_equiv > 75, -1, np.where(df.rsi_4h_equiv < 25, 1, (df.rsi_4h_equiv - 50) / 20))
    if "fng" in df:
        s += 0.5 * np.where(df.fng < 20, 1, np.where(df.fng > 80, -1, 0))
    if "DXY_chg_1d" in df:
        s += 0.75 * np.clip(-df.DXY_chg_1d.fillna(0) * 100 / 0.3, -2, 2)
    if "Nasdaq100_fut_chg_1d" in df:
        s += 0.75 * np.clip(df.Nasdaq100_fut_chg_1d.fillna(0) * 100, -2, 2)
    if "funding_ann_24h" in df:
        f = df.funding_ann_24h
        s += np.where(f > 30, -1.5, np.where(f > 15, -0.75, np.where(f < -10, 1, 0)))
    return s


def dir_metrics(y, p, ret):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    conf = np.abs(p - 0.5) > CONF_BAND
    sign = np.where(p > 0.5, 1, -1)
    m = {"n": int(len(y)), "accuracy": round(float(np.mean((p > 0.5) == y)), 4),
         "log_loss": round(float(log_loss(y, p, labels=[0, 1])), 4),
         "brier": round(float(brier_score_loss(y, p)), 4),
         "avg_ret_if_followed_bps": round(float(np.mean(sign * ret) * 1e4), 1),
         "confident_share": round(float(conf.mean()), 3)}
    try:
        m["auc"] = round(float(roc_auc_score(y, p)), 4)
    except ValueError:
        m["auc"] = None
    if conf.sum() >= 10:
        m["confident_accuracy"] = round(float(np.mean((p[conf] > 0.5) == y[conf])), 4)
        m["confident_avg_ret_bps"] = round(float(np.mean(sign[conf] * ret[conf]) * 1e4), 1)
    return m


# ============================================================ walk-forward
def walk_forward(df, feats):
    years = sorted({d.year for d in df.index if d.year >= FIRST_TEST_YEAR})
    res = {"range": {}, "direction": {}}
    preds = []
    for y in years:
        train = df[df.index < pd.Timestamp(f"{y}-01-01")]
        test = df[(df.index >= pd.Timestamp(f"{y}-01-01")) & (df.index < pd.Timestamp(f"{y + 1}-01-01"))]
        if len(train) < 300 or len(test) < 20:
            continue
        f = usable(train, feats)
        log.info("fold %d: train %d days, test %d days, %d usable features", y, len(train), len(test), len(f))
        rm, sb = RangeModel(f).fit(train), SigmaBaseline().fit(train)
        res["range"][str(y)] = eval_range(test, {"model": rm.width, "current_formula_recalibrated": sb.width})

        ytr, yte = (train.y_ret > 0).astype(int), (test.y_ret > 0).astype(int)
        w = recency_weights(train.index)
        g = gbc().fit(train[f], ytr, sample_weight=w)
        lgt = logit().fit(train[f], ytr, logisticregression__sample_weight=w)
        base = np.full(len(test), float(np.average(ytr, weights=w)))
        rs = rule_score(test)
        p = {"gbm": g.predict_proba(test[f])[:, 1], "logistic": lgt.predict_proba(test[f])[:, 1],
             "base_rate": base, "momentum_24h": np.where(test.ret_24h > 0, 0.52, 0.48),
             "current_rules": np.clip(0.5 + rs / 20, 0.05, 0.95)}
        res["direction"][str(y)] = {k: dir_metrics(yte.values, v, test.y_ret.values) for k, v in p.items()}
        preds.append(pd.DataFrame({"y": yte, "ret": test.y_ret, **{k: v for k, v in p.items()},
                                   "w_model_68": rm.width(test, 0.68), "w_cur_68": sb.width(test, 0.68),
                                   "y_exc": test.y_exc}, index=test.index))
    allp = pd.concat(preds)
    overall_dir = {k: dir_metrics(allp.y.values, allp[k].values, allp.ret.values)
                   for k in ("gbm", "logistic", "base_rate", "momentum_24h", "current_rules")}
    last12 = allp[allp.index >= allp.index.max() - pd.Timedelta(days=365)]
    last12_dir = {k: dir_metrics(last12.y.values, last12[k].values, last12.ret.values)
                  for k in ("gbm", "logistic", "base_rate", "current_rules")}
    rng = lambda d: {"model_cov": round(float(np.mean(d.y_exc <= d.w_model_68)), 3),  # noqa: E731
                     "model_width_pct": round(float(d.w_model_68.mean() * 100), 3),
                     "current_cov": round(float(np.mean(d.y_exc <= d.w_cur_68)), 3),
                     "current_width_pct": round(float(d.w_cur_68.mean() * 100), 3)}
    res["overall"] = {"direction": overall_dir, "direction_last12m": last12_dir,
                      "range68_all": rng(allp), "range68_last12m": rng(last12),
                      "test_days": int(len(allp)), "test_from": str(allp.index.min().date()),
                      "test_to": str(allp.index.max().date())}
    return res, allp


def importances(df, feats):
    """کدام ویژگی‌ها واقعاً مهم‌اند؟ (permutation importance روی آخرین سال)."""
    cut = df.index.max() - pd.Timedelta(days=365)
    tr, te = df[df.index < cut], df[df.index >= cut]
    feats = usable(tr, feats)
    out = {}
    rm = RangeModel(feats).fit(tr)
    pi = permutation_importance(rm.m, te[feats], np.log(te.y_exc.clip(lower=1e-4)), n_repeats=5, random_state=0)
    out["range"] = sorted(zip(feats, pi.importances_mean.round(4)), key=lambda x: -x[1])[:15]
    g = gbc().fit(tr[feats], (tr.y_ret > 0).astype(int), sample_weight=recency_weights(tr.index))
    pi = permutation_importance(g, te[feats], (te.y_ret > 0).astype(int), n_repeats=5, random_state=0,
                                scoring="neg_log_loss")
    out["direction"] = sorted(zip(feats, pi.importances_mean.round(5)), key=lambda x: -x[1])[:15]
    return out


def fit_final(df, feats, chosen_dir):
    feats = usable(df, feats)
    rm = RangeModel(feats).fit(df)
    w = recency_weights(df.index)
    y = (df.y_ret > 0).astype(int)
    dm = gbc().fit(df[feats], y, sample_weight=w) if chosen_dir == "gbm" else \
        logit().fit(df[feats], y, logisticregression__sample_weight=w)
    return {"features": feats, "range_model": rm, "direction_model": dm, "direction_kind": chosen_dir,
            "trained_utc": datetime.now(timezone.utc).isoformat(timespec="minutes"),
            "train_from": str(df.index.min().date()), "train_to": str(df.index.max().date()),
            "n_days": int(len(df))}


# ============================================================ گزارش
def to_markdown(res, imp, meta):
    o = res["overall"]
    L = [f"# Backtest — {meta['generated']}", "",
         f"Data: {meta['data_from']} → {meta['data_to']} ({meta['n_days']} weekdays). "
         f"Walk-forward test: {o['test_from']} → {o['test_to']} ({o['test_days']} days).", "",
         "## Range (symmetric ±w around the price at 08:30 NY, next ~24h)", "",
         "Target coverage 68%: a good model hits ~68% with the NARROWEST width.", "",
         "| period | model coverage | model width | current formula coverage | current width |", "|---|---|---|---|---|"]
    for tag, r in (("all test years", o["range68_all"]), ("last 12 months", o["range68_last12m"])):
        L.append(f"| {tag} | {r['model_cov']:.0%} | ±{r['model_width_pct']:.2f}% | {r['current_cov']:.0%} | ±{r['current_width_pct']:.2f}% |")
    L += ["", "How often the CURRENT report's ±1σ ('68%') and ±2σ ('95%') ranges actually held, by year:", "",
          "| year | ±1σ held | ±2σ held |", "|---|---|---|"]
    for y, r in res["range"].items():
        L.append(f"| {y} | {r['current_claim_1sigma_coverage']:.0%} | {r['current_claim_2sigma_coverage']:.0%} |")
    L += ["", "## Direction (up or down from 08:30 NY to ~24h after NY open)", "",
          "| model | accuracy | AUC | log loss | avg ret if followed | confident share | confident accuracy |",
          "|---|---|---|---|---|---|---|"]
    for tag, block in (("all", o["direction"]), ("last 12m", o["direction_last12m"])):
        for k, m in block.items():
            L.append(f"| {k} ({tag}) | {m['accuracy']:.1%} | {m['auc']} | {m['log_loss']} | {m['avg_ret_if_followed_bps']} bps | "
                     f"{m['confident_share']:.0%} | {m.get('confident_accuracy', '-')} |")
    L += ["", "Log loss: lower is better; base_rate ≈ 0.693 means no skill. AUC 0.5 = coin flip.", "",
          "## Most important features (last 12 months, permutation importance)", "",
          "Range: " + ", ".join(f"{f} ({v})" for f, v in imp["range"][:10]), "",
          "Direction: " + ", ".join(f"{f} ({v})" for f, v in imp["direction"][:10]), "",
          f"Chosen direction model for the final fit: **{meta['chosen_dir']}**"]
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
    feats = D.feature_columns(df)
    log.info("dataset: %d days, %d features (%s → %s)", len(df), len(feats), df.index.min().date(), df.index.max().date())
    res, allp = walk_forward(df, feats)
    imp = importances(df, feats)
    o = res["overall"]
    # مدل جهت: بهترین log loss روی کل دورهٔ آزمون؛ اگر از نرخ پایه بهتر نبود، صادقانه اعلام می‌شود
    chosen = min(("gbm", "logistic"), key=lambda k: o["direction"][k]["log_loss"])
    res["direction_has_skill"] = o["direction"][chosen]["log_loss"] < o["direction"]["base_rate"]["log_loss"]
    meta = {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "n_days": len(df),
            "data_from": str(df.index.min().date()), "data_to": str(df.index.max().date()), "chosen_dir": chosen}
    OUT.mkdir(parents=True, exist_ok=True)
    final = fit_final(df, feats, chosen)
    final["range_calibration"] = final["range_model"].q
    with open(OUT / "models.pkl", "wb") as f:
        pickle.dump(final, f)
    (OUT / "backtest.json").write_text(json.dumps({"meta": meta, "results": res, "importances": imp},
                                                  indent=1, default=str))
    md = to_markdown(res, imp, meta)
    (OUT / "backtest.md").write_text(md)
    df.to_csv(OUT / "dataset.csv.gz", compression="gzip")
    print(md)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", action="store_true")
    ap.add_argument("--synthetic", action="store_true")
    a = ap.parse_args()
    main(a.cache, a.synthetic)
