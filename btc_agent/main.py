"""اجرای کامل: جمع‌آوری ← محاسبه ← تفسیر LLM ← ارسال ← ثبت برای داور.

python -m btc_agent.main             اجرای واقعی و ارسال به تلگرام
python -m btc_agent.main --dry-run   اجرا بدون ارسال؛ گزارش در خروجی چاپ می‌شود
python -m btc_agent.main --offline   تست با دادهٔ ساختگی بدون اینترنت
"""
import argparse
import json
import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from . import analysis as A
from . import collectors as C
from . import evaluator, features, llm, report, signals
from .config import LAST_REPORT_FILE, LONDON_TZ, NY_TZ, REPORT_STYLE, STATE_FILE
from .http import safe

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("btc_agent")


def run(dry_run=False, offline=False):
    if offline:
        from . import offline_data
        offline_data.patch(C)
    status = {}
    now = datetime.now(timezone.utc)
    win_start, win_end, trade_until = A.ny_window(now)
    lon, ny = ZoneInfo(LONDON_TZ), ZoneInfo(NY_TZ)
    monday = win_start.astimezone(ny).weekday() == 0

    # ---------- ۱. جمع‌آوری
    h1 = safe("binance_1h", C.binance_klines, status, "1h", 1440)
    if h1 is None:
        h1 = safe("coinbase_1h", C.coinbase_candles, status, 3600, 300)
    daily = safe("binance_1d", C.binance_klines, status, "1d", 400)
    if h1 is None or daily is None:
        raise SystemExit("قیمت‌ها دریافت نشد؛ بدون کندل گزارش ساخته نمی‌شود.")
    h4 = A.resample(h1, "4h")

    track = evaluator.evaluate(h1)  # داور، قبل از پیش‌بینی جدید

    premium = safe("coinbase_premium", C.coinbase_premium, status, h1)
    hl = safe("hyperliquid", C.hyperliquid_btc, status)
    dp = safe("deribit_perp", C.deribit_perp, status)
    dvol = safe("deribit_dvol", C.deribit_dvol, status)
    opts = safe("deribit_options", C.deribit_options, status)
    mac = safe("macro_yahoo", C.macro, status, daily)
    fng = safe("fear_greed", C.fear_greed, status)
    cal = safe("calendar", C.economic_calendar, status) or []
    news_items = safe("news", C.news, status, 72 if monday else 24) or []
    news_score, news_scored = llm.score_news(news_items)
    news_feats = features.news_features(news_scored)
    status["news_llm"] = "ok" if news_score is not None else ("skipped" if not news_items else "failed/no key")

    # ---------- ۲. محاسبات
    ind = A.indicators(daily, h4)
    price = ind["price"]
    fundings = [x["funding_annualized_pct"] for x in (hl, dp) if x and x.get("funding_annualized_pct") is not None]
    deriv = {"hyperliquid": hl, "deribit_perp": dp, "options": opts, "dvol": dvol,
             "funding_annualized_pct_avg": round(sum(fundings) / len(fundings), 2) if fundings else None,
             "hl_oi_btc": hl["open_interest_btc"] if hl else None}
    prev_state = json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else {}
    sig, composite = signals.score_all(ind, deriv, prev_state, mac, fng, premium, news_score)
    event_risk = any(c["impact"] == "High" for c in cal)
    rng = A.expected_range(price, ind["atr14_d"], dvol["dvol"] if dvol else None,
                           event_risk, win_start.astimezone(ny).weekday())

    facts = {
        "generated_utc": now.isoformat(timespec="minutes"),
        "window": {"ny_open_utc": win_start.isoformat(), "start_utc": win_start.isoformat(),
                   "end_utc": win_end.isoformat(), "trade_valid_until_utc": trade_until.isoformat(),
                   "ny_open_london_time": win_start.astimezone(lon).strftime("%a %d %b %H:%M"),
                   "ny_close_london_time": trade_until.astimezone(lon).strftime("%H:%M"),
                   "now_london_time": now.astimezone(lon).strftime("%H:%M"),
                   "is_monday": monday},
        "indicators": ind,
        "sessions": A.sessions(h1, win_start),
        "levels": A.swing_levels(h4, price),
        "zones": A.supply_demand_zones(h4, price),
        "volume_profile": A.volume_profile(h1),
        "derivatives": deriv,
        "coinbase_premium": premium,
        "macro": mac,
        "fear_greed": fng,
        "calendar": cal,
        "signals": sig,
        "composite_score": composite,
        "bias": signals.bias_label(composite),
        "range": rng,
        "news_scored": [{k: n.get(k) for k in ("title", "source", "published", "sentiment",
                                                "importance", "priced_in", "category", "reason_fa")}
                        for n in news_scored[:15]],
        "news_features": {k: v for k, v in news_feats.items() if v},
        "track_record": track,
        "data_status": status,
    }

    # ---------- ۳. تفسیر
    rep = llm.write_report(facts)
    rep = llm.validate(rep, facts) if isinstance(rep, dict) else llm.rule_based_report(facts)

    # ---------- ۴. ارسال و ثبت
    fmt = report.format_short if REPORT_STYLE == "short" else report.format_report
    text = fmt(rep, facts, track)
    LAST_REPORT_FILE.write_text(text)
    (STATE_FILE.parent / "last_facts.json").write_text(json.dumps(facts, ensure_ascii=False, indent=1, default=str))
    if dry_run or offline:
        print(text)
    else:
        report.send_telegram(text)
    if not offline:
        evaluator.record(facts, rep)
        try:
            features.save(facts, news_scored, news_feats, rep, text)
        except Exception as e:  # noqa: BLE001  ذخیره نباید گزارش را خراب کند
            log.warning("feature store failed: %s", e)
        state = {"hl_oi_btc": deriv["hl_oi_btc"], "price": price, "at": now.isoformat()}
        if not dry_run:   # دروازهٔ زمانی با این می‌فهمد امروز گزارش رفته
            state["last_brief_ny_date"] = now.astimezone(ny).date().isoformat()
        elif prev_state.get("last_brief_ny_date"):
            state["last_brief_ny_date"] = prev_state["last_brief_ny_date"]
        STATE_FILE.write_text(json.dumps(state))
    return text


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--offline", action="store_true")
    a = ap.parse_args()
    run(dry_run=a.dry_run, offline=a.offline)
