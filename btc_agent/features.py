"""انبار داده (feature store): هر روز یک ردیف عددی برای آموزش مدل یادگیری ماشین در آینده،
به‌علاوهٔ آرشیو کامل همان روز (اخبار امتیازدهی‌شده، داده‌های خام، خروجی LLM و متن گزارش).

- data/features.jsonl     هر خط = یک روز (کلید: تاریخ نیویورکِ باز شدن بازار). اجرای دوباره در همان روز جایگزین می‌شود.
- data/archive/YYYY-MM-DD.json   همه‌چیزِ آن روز، برای مرور یا بازسازی ویژگی‌ها در آینده.

این داده‌ها مخصوصاً برای چیزهایی مهم‌اند که سابقهٔ تاریخی رایگان ندارند: امتیاز اخبار، اوپن اینترست،
پرمیوم کوین‌بیس، Put/Call و Max Pain آپشن‌ها."""
import json
from collections import defaultdict

from .config import DATA_DIR

FEATURES_FILE = DATA_DIR / "features.jsonl"
ARCHIVE_DIR = DATA_DIR / "archive"

CATEGORIES = ["etf_flows", "macro_fed", "regulation", "whales_onchain", "exchange_hack", "adoption",
              "derivatives", "mining", "geopolitics", "altcoins", "other"]


def news_features(scored):
    """تبدیل فهرست خبرهای امتیازدهی‌شده به چند عدد ثابت."""
    f = {"news_n": len(scored), "news_n_important": 0, "news_pos": 0, "news_neg": 0,
         "news_weighted": 0.0, "news_weighted_fresh": 0.0, "news_max_importance": 0,
         "news_priced_in_share": None}
    cat_score, cat_n = defaultdict(float), defaultdict(int)
    priced = 0
    for n in scored:
        s, imp = float(n.get("sentiment") or 0), float(n.get("importance") or 0)
        pin = bool(n.get("priced_in"))
        f["news_n_important"] += imp >= 4
        f["news_pos"] += s > 0
        f["news_neg"] += s < 0
        f["news_weighted"] += s * imp
        if not pin:
            f["news_weighted_fresh"] += s * imp
        f["news_max_importance"] = max(f["news_max_importance"], imp)
        priced += pin
        cat = n.get("category") if n.get("category") in CATEGORIES else "other"
        cat_score[cat] += s * imp
        cat_n[cat] += 1
    if scored:
        f["news_priced_in_share"] = round(priced / len(scored), 3)
    f["news_weighted"] = round(f["news_weighted"], 2)
    f["news_weighted_fresh"] = round(f["news_weighted_fresh"], 2)
    for c in CATEGORIES:
        f[f"news_{c}_n"] = cat_n[c]
        f[f"news_{c}_score"] = round(cat_score[c], 2)
    return f


def _g(d, *keys):
    for k in keys:
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d


def flat_row(facts, news_feats):
    """یک ردیف عددی تخت از داده‌های آن روز."""
    ind, dv, mac = facts["indicators"], facts["derivatives"], facts.get("macro") or {}
    row = {
        "ny_date": facts["window"]["ny_open_utc"][:10],
        "generated_utc": facts["generated_utc"],
        **{f"ind_{k}": v for k, v in ind.items()},
        "funding_ann_avg": dv.get("funding_annualized_pct_avg"),
        "funding_ann_hl": _g(dv, "hyperliquid", "funding_annualized_pct"),
        "funding_ann_deribit": _g(dv, "deribit_perp", "funding_annualized_pct"),
        "oi_hl_btc": _g(dv, "hyperliquid", "open_interest_btc"),
        "oi_deribit_usd": _g(dv, "deribit_perp", "open_interest_usd"),
        "dvol": _g(dv, "dvol", "dvol"), "dvol_24h_chg": _g(dv, "dvol", "dvol_24h_change"),
        "opt_put_call": _g(dv, "options", "put_call_oi_ratio"), "opt_max_pain": _g(dv, "options", "max_pain"),
        "opt_key_expiry": _g(dv, "options", "key_expiry"),
        "cb_premium_now": _g(facts, "coinbase_premium", "premium_now_pct"),
        "cb_premium_24h": _g(facts, "coinbase_premium", "premium_24h_avg_pct"),
        "fng": _g(facts, "fear_greed", "value"),
        "calendar_high_n": sum(1 for c in facts.get("calendar") or [] if c.get("impact") == "High"),
        "composite": facts.get("composite_score"),
        "sigma_pct": facts["range"]["sigma_pct"],
        **{f"sess_{k}": v for k, v in (facts.get("sessions") or {}).items() if isinstance(v, (int, float))},
        **{f"sig_{k}": v["score"] for k, v in (facts.get("signals") or {}).items()},
        **news_feats,
    }
    for name, m in mac.items():
        if isinstance(m, dict):
            for k in ("chg_1d_pct", "chg_5d_pct", "corr_30d_with_btc"):
                row[f"macro_{name}_{k}"] = m.get(k)
    return row


def save(facts, news_scored, news_feats, rep, text):
    row = flat_row(facts, news_feats)
    rows = []
    if FEATURES_FILE.exists():
        rows = [json.loads(l) for l in FEATURES_FILE.read_text().splitlines() if l.strip()]
        rows = [r for r in rows if r.get("ny_date") != row["ny_date"]]
    rows.append(row)
    FEATURES_FILE.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")

    ARCHIVE_DIR.mkdir(exist_ok=True)
    archived = {k: v for k, v in facts.items() if k != "news_scored"}
    (ARCHIVE_DIR / f"{row['ny_date']}.json").write_text(json.dumps(
        {"facts": archived, "news_all_scored": news_scored, "news_features": news_feats,
         "llm_output": rep, "report_text": text}, ensure_ascii=False, indent=1, default=str))
