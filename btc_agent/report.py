"""قالب‌بندی گزارش (فارسی یا انگلیسی) و ارسال به تلگرام."""
import html
import logging

from . import http
from .config import REPORT_LANG, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID

log = logging.getLogger("btc_agent")

TEXT = {
    "fa": {
        "bias": {"bullish": "🟢 صعودی", "bearish": "🔴 نزولی", "neutral": "⚪️ خنثی"},
        "conf": {"low": "کم", "medium": "متوسط", "high": "زیاد"},
        "title": "₿ گزارش بیت‌کوین — قبل از باز شدن نیویورک", "window": "باز شدن نیویورک",
        "london_time": "وقت لندن", "horizon": "افق ۲۴ ساعت", "price": "قیمت فعلی", "direction": "جهت کلی", "confidence": "اطمینان",
        "score": "امتیاز سیگنال‌ها", "base": "سناریوی اصلی", "bull": "صعودی", "bear": "نزولی",
        "trigger": "تریگر", "invalid": "ابطال", "london": "باز شدن نیویورک", "stat_range": "محدودهٔ آماری",
        "levels": "سطوح کلیدی", "drivers": "محرک‌ها", "news": "اخبار مهم", "warnings": "هشدارها",
        "track": "کارنامهٔ ایجنت", "days": "روز اخیر", "range_held": "محدوده حفظ شد",
        "close_in": "بسته‌شدن داخل محدوده", "bias_ok": "جهت درست", "failed": "منابع ناموفق",
        "disclaimer": "این تحلیل احتمالاتی است و توصیهٔ مالی نیست.",
        "short_disclaimer": "تحلیل احتمالاتی؛ توصیهٔ مالی نیست.", "hours": "۲۴ ساعت",
        "main_range": "رنج اصلی", "above": "بالای", "below": "زیر", "daily_sigma": "σ روزانه",
        "range95": "رنج ۹۵٪", "london_s": "نیویورک",
        "trade": "پیشنهاد معامله", "no_trade": "امروز معامله‌ای پیشنهاد نمی‌شود", "entry": "ورود", "stop": "حد ضرر",
        "targets": "تارگت", "valid": "معتبر تا ۱۶:۰۰ نیویورک", "risk": "ریسک", "long": "🟢 خرید (Long)",
        "short": "🔴 فروش (Short)", "etype": {"limit": "سفارش limit", "stop": "سفارش stop (شکست)", "market": "ورود در قیمت بازار"},
        "trades": "معاملات", "win": "برد", "avg_r": "میانگین R", "levels_s": "سطوح", "range_s": "رنج", "dir_s": "جهت",
        "pct": "٪",
    },
    "en": {
        "bias": {"bullish": "🟢 Bullish", "bearish": "🔴 Bearish", "neutral": "⚪️ Neutral"},
        "conf": {"low": "low", "medium": "medium", "high": "high"},
        "title": "₿ Bitcoin Brief — NY Open", "window": "NY open",
        "london_time": "London time", "horizon": "24h horizon", "price": "Price", "direction": "Bias", "confidence": "Confidence",
        "score": "Signal score", "base": "Base case", "bull": "Bull case", "bear": "Bear case",
        "trigger": "trigger", "invalid": "invalidation", "london": "NY open", "stat_range": "Statistical range",
        "levels": "Key levels", "drivers": "Drivers", "news": "Top news", "warnings": "Warnings",
        "track": "Track record", "days": "recent days", "range_held": "range held",
        "close_in": "closed in range", "bias_ok": "bias correct", "failed": "Failed sources",
        "disclaimer": "Probabilistic analysis, not financial advice.",
        "short_disclaimer": "Probabilistic analysis, not financial advice.", "hours": "24h",
        "main_range": "Base range", "above": "Above", "below": "Below", "daily_sigma": "Daily σ",
        "range95": "95% range", "london_s": "NY open",
        "trade": "Trade idea", "no_trade": "No trade today", "entry": "Entry", "stop": "Stop",
        "targets": "Targets", "valid": "valid until 16:00 NY", "risk": "risk", "long": "🟢 LONG",
        "short": "🔴 SHORT", "etype": {"limit": "limit order", "stop": "stop order (breakout)", "market": "market entry"},
        "trades": "trades", "win": "win", "avg_r": "avg R", "levels_s": "Levels", "range_s": "range", "dir_s": "bias",
        "pct": "%",
    },
}
T = TEXT.get(REPORT_LANG, TEXT["en"])


def _n(x):
    try:
        return f"{float(x):,.0f}"
    except (TypeError, ValueError):
        return str(x)


def e(x):
    return html.escape(str(x or ""))


def _targets(c, k=None):
    return " / ".join(_n(t) for t in c.get("targets", [])[:k])


def _failed(facts):
    failed = [k for k, v in facts["data_status"].items() if v not in ("ok", "skipped")]
    return [f"<i>{T['failed']}: {', '.join(failed)}</i>"] if failed else []


def _trade(rep, facts):
    t = rep.get("trade") or {"action": "none"}
    if t.get("action") not in ("long", "short"):
        why = e(t.get("rationale_fa"))
        return [f"💼 <b>{T['no_trade']}</b>" + (f" — <i>{why}</i>" if why else "")]
    tg = " / ".join(f"{_n(x)} ({r}R)" for x, r in zip(t["targets"], t["rr"]))
    return [
        f"💼 <b>{T['trade']}: {T[t['action']]}</b> · {T['etype'].get(t['entry_type'], t['entry_type'])}",
        f"{T['entry']} <b>{_n(t['entry'])}</b> | {T['stop']} <b>{_n(t['stop'])}</b> ({T['risk']} {t['risk_pct']}{T['pct']})",
        f"{T['targets']}: {tg}",
        f"<i>{e(t.get('rationale_fa'))}</i>",
        f"⏱ {T['valid']} ({facts['window']['ny_close_london_time']} {T['london_time']})",
    ]


def _track(track):
    if not track or not track.get("trades"):
        return ""
    tr = track["trades"]
    return f" | {tr['n']} {T['trades']}: {T['win']} {tr['win_pct']}{T['pct']}, {T['avg_r']} {tr['avg_r']:+.2f}"


def format_report(rep, facts, track):
    ws, ind, r, p = facts["window"], facts["indicators"], facts["range"], T["pct"]
    bc, bu, be = rep.get("base_case", {}), rep.get("bull_case", {}), rep.get("bear_case", {})
    lines = [
        f"<b>{T['title']}</b>",
        f"{T['window']}: {ws['ny_open_london_time']} ({T['london_time']}) · {T['horizon']}",
        f"{T['price']}: <b>{_n(ind['price'])}</b> | 24h: {ind['chg_24h_pct']:+.2f}{p} | 7d: {ind['chg_7d_pct']:+.2f}{p}",
        "",
        f"<b>{T['direction']}:</b> {T['bias'].get(rep.get('bias'), rep.get('bias'))} | {T['confidence']}: "
        f"{T['conf'].get(rep.get('confidence'), '?')} | {T['score']}: {facts['composite_score']:+.2f}",
        f"<i>{e(rep.get('headline_fa'))}</i>",
        "",
        f"<b>📊 {T['base']} (~{bc.get('probability_pct', '?')}{p}):</b> {_n(bc.get('low'))} – {_n(bc.get('high'))}",
        e(bc.get("text_fa")),
        "",
        f"<b>📈 {T['bull']} (~{bu.get('probability_pct', '?')}{p}):</b> {T['trigger']} {_n(bu.get('trigger'))} → "
        f"{_targets(bu)} | {T['invalid']} {_n(bu.get('invalidation'))}",
        e(bu.get("text_fa")),
        "",
        f"<b>📉 {T['bear']} (~{be.get('probability_pct', '?')}{p}):</b> {T['trigger']} {_n(be.get('trigger'))} → "
        f"{_targets(be)} | {T['invalid']} {_n(be.get('invalidation'))}",
        e(be.get("text_fa")),
        "",
        *_trade(rep, facts),
        "",
        f"<b>🕗 {T['london']}:</b>",
        e(rep.get("open_playbook_fa")),
        "",
        f"<b>{T['stat_range']}:</b> 68{p}: {_n(r['range_68'][0])}–{_n(r['range_68'][1])} | "
        f"95{p}: {_n(r['range_95'][0])}–{_n(r['range_95'][1])} (σ={r['sigma_pct']}{p})",
    ]
    if rep.get("key_levels"):
        lines += ["", f"<b>🎯 {T['levels']}:</b>"]
        for lv in sorted(rep["key_levels"], key=lambda x: -float(x.get("price", 0)))[:10]:
            lines.append(f"• {_n(lv.get('price'))} — {e(lv.get('type'))}: {e(lv.get('note_fa'))}")
    if rep.get("drivers_fa"):
        lines += ["", f"<b>🔑 {T['drivers']}:</b>"] + [f"• {e(d)}" for d in rep["drivers_fa"]]
    top_news = [n for n in facts.get("news_scored", []) if (n.get("importance") or 0) >= 4][:4]
    if top_news:
        lines += ["", f"<b>📰 {T['news']}:</b>"]
        for n in top_news:
            s = n.get("sentiment") or 0
            arrow = "↑" if s > 0 else "↓" if s < 0 else "→"
            lines.append(f"{arrow} {e(n['title'])} <i>({e(n.get('reason_fa'))})</i>")
    if rep.get("warnings_fa"):
        lines += ["", f"<b>⚠️ {T['warnings']}:</b>"] + [f"• {e(w)}" for w in rep["warnings_fa"]]
    if track:
        lines += ["", f"<b>📒 {T['track']} ({track['n']} {T['days']}):</b> {T['range_held']} {track['range_hit_pct']}{p} | "
                      f"{T['close_in']} {track['close_in_range_pct']}{p} | {T['bias_ok']} {track['bias_hit_pct']}{p}{_track(track)}"]
    lines += _failed(facts) + ["", f"<i>{T['disclaimer']}</i>"]
    return "\n".join(lines)


def format_short(rep, facts, track):
    ws, ind, r, p = facts["window"], facts["indicators"], facts["range"], T["pct"]
    bc, bu, be = rep.get("base_case", {}), rep.get("bull_case", {}), rep.get("bear_case", {})
    lines = [
        f"<b>₿ {_n(ind['price'])}</b> ({ind['chg_24h_pct']:+.1f}{p}) | {T['bias'].get(rep.get('bias'), rep.get('bias'))} "
        f"| {T['confidence']} {T['conf'].get(rep.get('confidence'), '?')}",
        f"<i>{e(rep.get('headline_fa'))}</i>",
        f"<code>{T['window']}: {ws['ny_open_london_time']} {T['london_time']}</code>",
        "",
        f"📊 <b>{T['main_range']} ({bc.get('probability_pct', '?')}{p}):</b> {_n(bc.get('low'))} – {_n(bc.get('high'))}",
        f"📈 <b>{T['above']} {_n(bu.get('trigger'))}</b> → {_targets(bu, 2)} <i>({T['invalid']} {_n(bu.get('invalidation'))})</i>",
        f"📉 <b>{T['below']} {_n(be.get('trigger'))}</b> → {_targets(be, 2)} <i>({T['invalid']} {_n(be.get('invalidation'))})</i>",
        f"{T['daily_sigma']} {r['sigma_pct']}{p} | {T['range95']}: {_n(r['range_95'][0])}–{_n(r['range_95'][1])}",
        "",
        *_trade(rep, facts),
        "",
        f"🕗 <b>{T['london_s']}:</b> {e(rep.get('open_playbook_fa'))}",
    ]
    lv = sorted(rep.get("key_levels", []), key=lambda x: -float(x.get("price", 0)))[:6]
    if lv:
        lines += ["", f"🎯 <b>{T['levels_s']}:</b>"] + [f"{_n(x.get('price'))} · {e(x.get('note_fa') or x.get('type'))}" for x in lv]
    if rep.get("warnings_fa"):
        lines += [""] + [f"⚠️ {e(w)}" for w in rep["warnings_fa"][:2]]
    if track:
        lines.append(f"📒 {T['track']} ({track['n']}d): {T['range_s']} {track['range_hit_pct']}{p} | "
                     f"{T['dir_s']} {track['bias_hit_pct']}{p}{_track(track)}")
    lines += _failed(facts) + [f"<i>{T['short_disclaimer']}</i>"]
    return "\n".join(lines)


def send_telegram(text):
    if not (TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID):
        log.info("Telegram not configured; skipping send")
        return False
    chunks, cur = [], ""
    for line in text.split("\n"):
        if len(cur) + len(line) > 3800:
            chunks.append(cur)
            cur = ""
        cur += line + "\n"
    chunks.append(cur)
    for c in chunks:
        http.post(f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
                  json={"chat_id": TELEGRAM_CHAT_ID, "text": c, "parse_mode": "HTML",
                        "disable_web_page_preview": True})
    return True
