"""قالب‌بندی گزارش و ارسال به تلگرام."""
import html
import logging

from . import http
from .config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID

log = logging.getLogger("btc_agent")

BIAS_FA = {"bullish": "🟢 صعودی", "bearish": "🔴 نزولی", "neutral": "⚪️ خنثی"}
CONF_FA = {"low": "کم", "medium": "متوسط", "high": "زیاد"}


def _n(x):
    try:
        return f"{float(x):,.0f}"
    except (TypeError, ValueError):
        return str(x)


def e(x):
    return html.escape(str(x or ""))


def format_report(rep, facts, track):
    ws = facts["window"]
    ind = facts["indicators"]
    lines = [
        f"<b>₿ گزارش بیت‌کوین — قبل از باز شدن لندن</b>",
        f"بازه: {ws['start_london']} تا {ws['end_london']} (وقت لندن)",
        f"قیمت فعلی: <b>{_n(ind['price'])}</b> | ۲۴h: {ind['chg_24h_pct']:+.2f}٪ | ۷d: {ind['chg_7d_pct']:+.2f}٪",
        "",
        f"<b>جهت کلی:</b> {BIAS_FA.get(rep.get('bias'), rep.get('bias'))} | اطمینان: {CONF_FA.get(rep.get('confidence'), '?')} "
        f"| امتیاز سیگنال‌ها: {facts['composite_score']:+.2f}",
        f"<i>{e(rep.get('headline_fa'))}</i>",
        "",
    ]
    bc, bu, be = rep.get("base_case", {}), rep.get("bull_case", {}), rep.get("bear_case", {})
    lines += [
        f"<b>📊 سناریوی اصلی (~{bc.get('probability_pct', '?')}٪):</b> {_n(bc.get('low'))} – {_n(bc.get('high'))}",
        e(bc.get("text_fa")),
        "",
        f"<b>📈 صعودی (~{bu.get('probability_pct', '?')}٪):</b> تریگر {_n(bu.get('trigger'))} → "
        f"{' / '.join(_n(t) for t in bu.get('targets', []))} | ابطال {_n(bu.get('invalidation'))}",
        e(bu.get("text_fa")),
        "",
        f"<b>📉 نزولی (~{be.get('probability_pct', '?')}٪):</b> تریگر {_n(be.get('trigger'))} → "
        f"{' / '.join(_n(t) for t in be.get('targets', []))} | ابطال {_n(be.get('invalidation'))}",
        e(be.get("text_fa")),
        "",
        "<b>🕗 باز شدن لندن:</b>",
        e(rep.get("london_open_playbook_fa")),
        "",
    ]
    r = facts["range"]
    lines.append(f"<b>محدودهٔ آماری:</b> ۶۸٪: {_n(r['range_68'][0])}–{_n(r['range_68'][1])} | "
                 f"۹۵٪: {_n(r['range_95'][0])}–{_n(r['range_95'][1])} (σ={r['sigma_pct']}٪)")
    if rep.get("key_levels"):
        lines += ["", "<b>🎯 سطوح کلیدی:</b>"]
        for lv in sorted(rep["key_levels"], key=lambda x: -float(x.get("price", 0)))[:10]:
            lines.append(f"• {_n(lv.get('price'))} — {e(lv.get('type'))}: {e(lv.get('note_fa'))}")
    if rep.get("drivers_fa"):
        lines += ["", "<b>🔑 محرک‌ها:</b>"] + [f"• {e(d)}" for d in rep["drivers_fa"]]
    top_news = [n for n in facts.get("news_scored", []) if n.get("importance", 0) >= 4][:4]
    if top_news:
        lines += ["", "<b>📰 اخبار مهم:</b>"]
        for n in top_news:
            arrow = "↑" if n.get("sentiment", 0) > 0 else "↓" if n.get("sentiment", 0) < 0 else "→"
            lines.append(f"{arrow} {e(n['title'])} <i>({e(n.get('reason_fa'))})</i>")
    if rep.get("warnings_fa"):
        lines += ["", "<b>⚠️ هشدارها:</b>"] + [f"• {e(w)}" for w in rep["warnings_fa"]]
    if track:
        lines += ["", f"<b>📒 کارنامهٔ ایجنت ({track['n']} روز اخیر):</b> محدوده حفظ شد {track['range_hit_pct']}٪ | "
                      f"بسته‌شدن داخل محدوده {track['close_in_range_pct']}٪ | جهت درست {track['bias_hit_pct']}٪"]
    failed = [k for k, v in facts["data_status"].items() if v not in ("ok", "skipped")]
    if failed:
        lines.append(f"<i>منابع ناموفق: {', '.join(failed)}</i>")
    lines += ["", "<i>این تحلیل احتمالاتی است و توصیهٔ مالی نیست.</i>"]
    return "\n".join(lines)


def format_short(rep, facts, track):
    ind, r = facts["indicators"], facts["range"]
    ws = facts["window"]
    bc, bu, be = rep.get("base_case", {}), rep.get("bull_case", {}), rep.get("bear_case", {})
    tg = lambda c: " / ".join(_n(t) for t in c.get("targets", [])[:2])  # noqa: E731
    lines = [
        f"<b>₿ {_n(ind['price'])}</b> ({ind['chg_24h_pct']:+.1f}٪) | {BIAS_FA.get(rep.get('bias'), rep.get('bias'))} "
        f"| اطمینان {CONF_FA.get(rep.get('confidence'), '?')}",
        f"<i>{e(rep.get('headline_fa'))}</i>",
        f"<code>{ws['start_london']}</code> → ۲۴ ساعت",
        "",
        f"📊 <b>رنج اصلی ({bc.get('probability_pct', '?')}٪):</b> {_n(bc.get('low'))} – {_n(bc.get('high'))}",
        f"📈 <b>بالای {_n(bu.get('trigger'))}</b> → {tg(bu)} <i>(ابطال {_n(bu.get('invalidation'))})</i>",
        f"📉 <b>زیر {_n(be.get('trigger'))}</b> → {tg(be)} <i>(ابطال {_n(be.get('invalidation'))})</i>",
        f"σ روزانه {r['sigma_pct']}٪ | رنج ۹۵٪: {_n(r['range_95'][0])}–{_n(r['range_95'][1])}",
        "",
        f"🕗 <b>لندن:</b> {e(rep.get('london_open_playbook_fa'))}",
    ]
    lv = sorted(rep.get("key_levels", []), key=lambda x: -float(x.get("price", 0)))[:6]
    if lv:
        lines += ["", "🎯 <b>سطوح:</b>"] + [f"{_n(x.get('price'))} · {e(x.get('note_fa') or x.get('type'))}" for x in lv]
    if rep.get("warnings_fa"):
        lines += [""] + [f"⚠️ {e(w)}" for w in rep["warnings_fa"][:2]]
    if track:
        lines.append(f"📒 کارنامه ({track['n']} روز): رنج {track['range_hit_pct']}٪ | جهت {track['bias_hit_pct']}٪")
    failed = [k for k, v in facts["data_status"].items() if v not in ("ok", "skipped")]
    if failed:
        lines.append(f"<i>منابع ناموفق: {', '.join(failed)}</i>")
    lines.append("<i>تحلیل احتمالاتی؛ توصیهٔ مالی نیست.</i>")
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
