"""تحلیلگر: امتیازدهی اخبار (Haiku) و نوشتن گزارش سه‌سناریویی (Sonnet) با Claude API."""
import json
import logging
import re

from .config import ANTHROPIC_API_KEY, MIN_RR, NEWS_MODEL, REPORT_LANG, REPORT_MODEL, REPORT_STYLE

LANG_NAME = "Persian" if REPORT_LANG == "fa" else "English"

log = logging.getLogger("btc_agent")


def _client():
    import anthropic  # فقط وقتی کلید هست لازم می‌شود
    return anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)


def _ask_json(model, system, user, max_tokens=4000):
    """خروجی را از طریق tool use می‌گیرد تا JSON همیشه معتبر باشد (گیومه در متن فارسی مشکلی نسازد).
    خروجی در فیلد data قرار می‌گیرد. یک بار دوباره تلاش می‌کند."""
    tool = {"name": "submit", "description": "Submit the final answer as structured JSON in `data`.",
            "input_schema": {"type": "object", "properties": {"data": {}}, "required": ["data"]}}
    last = None
    choice = {"type": "tool", "name": "submit"}
    for _ in range(3):
        try:
            msg = _client().messages.create(
                model=model, max_tokens=max_tokens, system=system + "\n\nSubmit your answer via the `submit` tool, in its `data` field.",
                messages=[{"role": "user", "content": user}],
                tools=[tool], tool_choice=choice)
            texts = []
            for b in msg.content:
                if getattr(b, "type", "") == "text":
                    texts.append(b.text)
                if getattr(b, "type", "") == "tool_use":
                    data = b.input.get("data")
                    if isinstance(data, str):          # گاهی مدل JSON را به‌صورت رشته می‌دهد
                        data = json.loads(re.search(r"[\[{].*[\]}]", data, re.S).group(0))
                    if data is not None:
                        return data
            m = re.search(r"[\[{].*[\]}]", "".join(texts), re.S)  # اگر مدل ابزار را صدا نزد
            if m:
                return json.loads(m.group(0))
            raise ValueError("no tool output")
        except Exception as e:  # noqa: BLE001
            last = e
            if "tool_choice" in str(e):     # بعضی مدل‌ها اجبار به ابزار را پشتیبانی نمی‌کنند
                choice = {"type": "auto"}
            log.info("LLM attempt failed: %s", e)
    raise last


# ---------------------------------------------------------------- اخبار
NEWS_SYSTEM = """You are a crypto-macro news analyst. For each headline, judge its likely effect on the
BTC price over the NEXT 24 HOURS. Return a JSON array (in `data`), one object per headline:
{"id": int, "sentiment": -2..2 (negative=bearish), "importance": 1..5,
 "priced_in": true if the market has very likely already reacted (old news, follow-up, widely expected),
 "category": one of ["etf_flows","macro_fed","regulation","whales_onchain","exchange_hack","adoption",
                     "derivatives","mining","geopolitics","altcoins","other"],
 "reason_fa": short reason in {LANG}, max 12 words}
Ignore pure price-recap articles (importance 1). Be skeptical of hype and promotional content."""


def score_news(items):
    if not items or not ANTHROPIC_API_KEY:
        return None, []
    payload = [{"id": i["id"], "title": i["title"], "summary": i["summary"][:200],
                "source": i["source"], "published_utc": i["published"]} for i in items]
    try:
        scored = _ask_json(NEWS_MODEL, NEWS_SYSTEM.replace("{LANG}", LANG_NAME), json.dumps(payload, ensure_ascii=False))
    except Exception as e:  # noqa: BLE001
        log.warning("news scoring failed: %s", e)
        return None, []
    by_id = {i["id"]: i for i in items}
    num = den = 0.0
    out = []
    for s in scored:
        it = by_id.get(s.get("id"))
        if not it:
            continue
        w = float(s.get("importance", 1)) * (0.4 if s.get("priced_in") else 1.0)
        num += float(s.get("sentiment", 0)) * w
        den += w
        out.append({**it, **s})
    out.sort(key=lambda x: (-x.get("importance", 0), -abs(x.get("sentiment", 0))))
    # امتیاز کل بین ۲- و ۲+؛ با den+5 تا وقتی خبر مهمی نیست نمره به صفر میل کند
    return round(num / (den + 5), 3) if out else None, out


# ---------------------------------------------------------------- گزارش
REPORT_SYSTEM = """You are a disciplined Bitcoin market analyst writing a pre-market brief for a trader,
about ONE HOUR BEFORE the New York stock market opens (09:30 New York). You receive a JSON of FACTS
computed by code. FACTS.sessions has today's Asia and London session high/low (London still running).

HARD RULES:
- Use ONLY numbers that appear in FACTS. Never invent prices, levels, flows or events.
- The base-case range must lie inside FACTS.range.range_95; prefer edges near real levels
  (supply/demand zones, swing levels, POC/VAH/VAL, Asia/London session high/low) from FACTS.
- Every scenario needs a concrete trigger level and an invalidation level.
- If data sources failed (FACTS.data_status), say what is missing and lower confidence.
- If a high-impact US event is in FACTS.calendar, warn and give its UTC time. Many US releases (CPI, NFP,
  jobless claims) come out at 08:30 New York, i.e. right around when this brief arrives: say so clearly.
- Write all *_fa text fields in {LANG}{LANG_NOTE}.
- Probabilistic language only. No position sizing.
- A 2021-2026 backtest found that directional bias from these signals has NO proven edge (about 50% accuracy),
  while volatility/range IS predictable. So keep confidence "low" or "medium" unless several independent
  signals and levels line up, and never present the bias as likely.

TRADE IDEA (one at most):
- Propose ONE trade consistent with your bias and scenarios. Prefer conditional orders at real FACTS levels:
  "limit" = buy a pullback into support/demand (long) or sell a rally into resistance/supply (short);
  "stop" = enter on a breakout through a trigger level. Use "market" only with a strong reason.
- Stop distance must be between 0.3 and 2.0 x daily sigma (FACTS.range.sigma_pct of price): a typical day
  moves ~1.2 sigma, so tighter stops get hit by noise.
- Stop goes just beyond the level that proves the idea wrong (beyond the zone/swing/session extreme,
  with a small buffer), never an arbitrary distance.
- Targets = the next real FACTS levels in the trade direction. Target 1 must give reward:risk >= {MIN_RR}.
- Valid only for today's New York session: if the entry is not hit by 16:00 New York, the idea is void.
- Use action "none" ONLY if no setup with reward:risk >= {MIN_RR} exists at real levels; then explain why.
- Low confidence -> prefer a conditional order far from current price over a market entry.

Return this JSON object (in `data`):
{"bias": "bullish|bearish|neutral",
 "confidence": "low|medium|high",
 "headline_fa": "one-line summary",
 "base_case": {"low": number, "high": number, "probability_pct": number, "text_fa": "..."},
 "bull_case": {"trigger": number, "targets": [number], "invalidation": number, "probability_pct": number, "text_fa": "..."},
 "bear_case": {"trigger": number, "targets": [number], "invalidation": number, "probability_pct": number, "text_fa": "..."},
 "open_playbook_fa": "what to watch around the New York open (sweeps of London/Asia highs and lows, data at 08:30 NY, etc.)",
 "trade": {"action": "long|short|none", "entry_type": "limit|stop|market", "entry": number,
           "stop": number, "targets": [number, number], "rationale_fa": "why this trade, one or two lines"},
 "key_levels": [{"price": number, "type": "support|resistance|demand|supply|poc|other", "note_fa": "..."}],
 "drivers_fa": ["top 3-5 drivers, each one line"],
 "warnings_fa": ["event risk, data gaps, crowded positioning..."]}
Probabilities of the three cases should sum to ~100."""


SHORT_RULES = """
BREVITY MODE (mobile): every text_fa field max ONE short sentence; open_playbook_fa max 2 short
sentences; trade.rationale_fa max ONE sentence; key_levels max 6 (note_fa max 4 words); drivers_fa max 3 items; warnings_fa max 2 items,
each under 12 words. Do not add a financial-advice disclaimer (the app adds one)."""


def write_report(facts):
    if not ANTHROPIC_API_KEY:
        return None
    note = ", keeping trading terms in English (e.g. supply zone, POC, funding)" if REPORT_LANG == "fa" else ""
    system = (REPORT_SYSTEM.replace("{LANG}", LANG_NAME).replace("{LANG_NOTE}", note)
              .replace("{MIN_RR}", str(MIN_RR)))
    system += SHORT_RULES if REPORT_STYLE == "short" else ""
    try:
        return _ask_json(REPORT_MODEL, system,
                         "FACTS:\n" + json.dumps(facts, ensure_ascii=False, default=str), max_tokens=8000)
    except Exception as e:  # noqa: BLE001
        log.warning("report LLM failed: %s", e)
        return None


def validate(report, facts):
    """جلوی عددسازی را می‌گیرد: محدودهٔ اصلی باید داخل محدودهٔ ۹۵٪ آماری باشد."""
    lo95, hi95 = facts["range"]["range_95"]
    bc = report.get("base_case", {})
    try:
        lo, hi = float(bc["low"]), float(bc["high"])
        if not (lo95 <= lo < hi <= hi95):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        bc["low"], bc["high"] = facts["range"]["range_68"]
        report.setdefault("warnings_fa", []).append(_t("Model range was invalid; replaced with the 68% statistical range.", "محدودهٔ پیشنهادی مدل نامعتبر بود؛ محدودهٔ آماری ۶۸٪ جایگزین شد."))
    report["base_case"] = bc
    report["trade"] = validate_trade(report.get("trade"), facts, report)
    return report


def validate_trade(t, facts, report):
    """قوانین سخت برای معامله، با کد: جهت درست حد ضرر و تارگت، فاصلهٔ منطقی، و حداقل R:R."""
    if not isinstance(t, dict) or t.get("action") not in ("long", "short"):
        return {"action": "none", "rationale_fa": (t or {}).get("rationale_fa", "")}
    price = facts["indicators"]["price"]
    sigma = facts["range"]["sigma_pct"] / 100 * price
    try:
        entry = price if t.get("entry_type") == "market" else float(t["entry"])
        stop = float(t["stop"])
        targets = [float(x) for x in t.get("targets", []) if x is not None][:3]
        if not targets:
            raise ValueError("no targets")
        sign = 1 if t["action"] == "long" else -1
        risk = (entry - stop) * sign
        if risk <= 0 or any((tg - entry) * sign <= 0 for tg in targets):
            raise ValueError("stop/targets on the wrong side of entry")
        if abs(entry - price) > 1.5 * sigma:
            raise ValueError("entry too far from current price")
        if not (0.3 * sigma <= risk <= 2.0 * sigma):
            raise ValueError(f"stop distance {risk:.0f} is unrealistic vs daily sigma {sigma:.0f}")
        etype = t.get("entry_type", "limit")
        if etype == "limit" and (entry - price) * sign > 0:
            etype = "stop"     # خرید بالاتر از قیمت فعلی در واقع سفارش stop است
        if etype == "stop" and (entry - price) * sign < 0:
            etype = "limit"
        rr = [round((tg - entry) * sign / risk, 2) for tg in targets]
        if rr[0] < MIN_RR:
            raise ValueError(f"R:R to target 1 is {rr[0]} (< {MIN_RR})")
    except (KeyError, TypeError, ValueError) as e:
        report.setdefault("warnings_fa", []).append(
            _t(f"Trade idea rejected by risk checks: {e}.", f"پیشنهاد معامله در کنترل ریسک رد شد: {e}."))
        return {"action": "none", "rationale_fa": t.get("rationale_fa", "")}
    return {"action": t["action"], "entry_type": etype, "entry": round(entry), "stop": round(stop),
            "targets": [round(x) for x in targets], "rr": rr, "risk_pct": round(risk / entry * 100, 2),
            "rationale_fa": t.get("rationale_fa", "")}


def _t(en, fa):
    return fa if REPORT_LANG == "fa" else en


def rule_based_report(facts):
    """اگر کلید Claude نباشد یا خطا بدهد، گزارش ساده بدون LLM."""
    r = facts["range"]
    lv = facts["levels"]
    res = lv["resistances"][0]["price"] if lv["resistances"] else r["range_68"][1]
    sup = lv["supports"][0]["price"] if lv["supports"] else r["range_68"][0]
    return {
        "bias": facts["bias"], "confidence": "low",
        "headline_fa": _t("Automatic report without LLM (calculations only)", "گزارش خودکار بدون LLM (فقط محاسبات)"),
        "base_case": {"low": r["range_68"][0], "high": r["range_68"][1], "probability_pct": 68,
                      "text_fa": _t("±1σ statistical range from DVOL and ATR.", "محدودهٔ آماری ±۱σ بر اساس DVOL و ATR.")},
        "bull_case": {"trigger": res, "targets": [r["range_95"][1]], "invalidation": sup,
                      "probability_pct": 16, "text_fa": _t("Hold above the first resistance.", "تثبیت بالای اولین مقاومت.")},
        "bear_case": {"trigger": sup, "targets": [r["range_95"][0]], "invalidation": res,
                      "probability_pct": 16, "text_fa": _t("Break of the first support.", "شکست اولین حمایت.")},
        "open_playbook_fa": _t("Watch the reaction to the London session high/low at the New York open.",
                                "در باز شدن نیویورک به واکنش قیمت به سقف و کف سشن لندن دقت کن."),
        "trade": {"action": "none", "rationale_fa": _t("No trade without the LLM analysis.", "بدون تحلیل LLM معامله‌ای پیشنهاد نمی‌شود.")},
        "key_levels": [], "drivers_fa": [f"{k}: {v['why']}" for k, v in facts["signals"].items()],
        "warnings_fa": [_t("Claude API key missing or failed.", "کلید Claude API تنظیم نشده یا خطا داده است.")],
    }
