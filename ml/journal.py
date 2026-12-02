"""ژورنال زنده: معاملات ثبت‌شده را با کندل ۱ دقیقه‌ای پیگیری می‌کند (فعال شد؟ حد ضرر یا تارگت؟).
هر ساعت در workflow بررسی تلگرامی اجرا می‌شود؛ اگر وضعیت معامله‌ای عوض شد، یک پیام کوتاه به تلگرام می‌رود.
فقط معاملات با status=pending / open / partial پیگیری می‌شوند. حداکثر ۷ روز انتظار برای فعال شدن.
مدیریت (روش کاربر): ۵۰٪ در 1R بسته می‌شود و حد ضرر به نقطهٔ ورود می‌آید، بقیه تا تارگت.
قانون میانگین ۱۰۸ (از تست ma_align): انحراف قیمت از SMA108 ساعته در لحظهٔ ثبت/فعال شدن ثبت می‌شود؛
اگر فاصله بیش از FAR_PCT و معامله خلاف جهت باشد → هشدار «خلاف روند قوی».
"""
import json
from datetime import datetime, timezone

import pandas as pd

from btc_agent.config import DATA_DIR

J = DATA_DIR / "journal" / "trades.jsonl"
FAR_PCT = 7.0   # آستانهٔ «دور از میانگین» (۲۰٪ بالایی |انحراف| در دورهٔ ≤۲۰۲۲)


def ma108_tag(h1, ts, sign):
    """انحراف از SMA108 ساعته با آخرین کندل بسته‌شده قبل از ts."""
    sma = h1.close.rolling(108).mean()
    closed = h1[h1.index + pd.Timedelta("1h") <= pd.Timestamp(ts)]
    if len(closed) < 108:
        return {}
    i = closed.index[-1]
    dev = (h1.close[i] / sma[i] - 1) * 100
    align = "with" if (dev > 0) == (sign == 1) else "against"
    rule = ("AVOID: far against trend" if abs(dev) >= FAR_PCT and align == "against"
            else "far, with trend" if abs(dev) >= FAR_PCT else "near MA: no filter")
    return {"ma108_dev_pct": round(float(dev), 2), "ma108_align": align, "ma108_rule": rule}


def _ma_msg(t):
    if "ma108_dev_pct" not in t:
        return ""
    fa = {"AVOID: far against trend": "⚠️ خلاف روند قوی (قانون ۱۰۸: نگیر)",
          "far, with trend": "✅ در جهت روند قوی", "near MA: no filter": "نزدیک میانگین، فیلتر بی‌اثر"}
    return f" | ۱۰۸: {t['ma108_dev_pct']:+.1f}٪، {fa[t['ma108_rule']]}"


def update():
    if not J.exists():
        return []
    trades = [json.loads(l) for l in J.read_text().splitlines() if l.strip()]
    active = [t for t in trades if t.get("status") in ("pending", "open", "partial")]
    if not active:
        return []
    from .history import btc_hourly
    since = min(pd.Timestamp(t["created_utc"]) for t in active)
    m1 = btc_hourly(since.to_pydatetime(), "1m")
    h1 = btc_hourly((since - pd.Timedelta(days=8)).to_pydatetime(), "1h")
    changes = []
    for t in active:
        sign = 1 if t["dir"] == "long" else -1
        if "ma108_dev_pct" not in t:
            t.update(ma108_tag(h1, t.get("filled_utc") or t["created_utc"], sign))
            if t["status"] == "pending" and "ma108_dev_pct" in t:
                changes.append(f"{t['id']}: ثبت شد{_ma_msg(t)}")
        t.setdefault("orig_stop", t["stop"])
        risk = abs(t["entry"] - t["orig_stop"])
        tp1 = t["entry"] + sign * risk
        m = m1[m1.index >= pd.Timestamp(t.get("filled_utc") or t["created_utc"])]
        if t["status"] == "pending":
            hit = m[(m.low <= t["entry"]) if sign == 1 else (m.high >= t["entry"])]
            if len(hit):
                t["status"], t["filled_utc"] = "open", str(hit.index[0])
                changes.append(f"{t['id']}: فعال شد در {t['entry']} ({hit.index[0]:%d %b %H:%M} UTC){_ma_msg(t)}")
                m = m1[m1.index >= hit.index[0]]
            elif (m1.index[-1] - pd.Timestamp(t["created_utc"])).days >= 7:
                t["status"] = "expired"
                changes.append(f"{t['id']}: بعد از ۷ روز فعال نشد و کنار گذاشته شد")
        if t["status"] in ("open", "partial"):
            if t["status"] == "partial":
                m = m1[m1.index > pd.Timestamp(t["tp1_utc"])]
            for ts, row in m.iterrows():
                stop_now = t["entry"] if t["status"] == "partial" else t["orig_stop"]
                stop_hit = (row.low <= stop_now) if sign == 1 else (row.high >= stop_now)
                if t["status"] == "open":
                    if stop_hit:      # محافظه‌کارانه: اگر هم‌زمان، حد ضرر
                        t["status"], t["closed_utc"], t["result_r"] = "closed_loss", str(ts), -1.0
                        break
                    if ((row.high >= tp1) if sign == 1 else (row.low <= tp1)) and str(ts) != t["filled_utc"]:
                        t["status"], t["tp1_utc"], t["stop"] = "partial", str(ts), t["entry"]
                        changes.append(f"{t['id']}: تارگت اول (1R = {tp1:.1f}) خورد ({ts:%d %b %H:%M} UTC)؛ "
                                       f"۵۰٪ بسته (+0.5R)، حد ضرر به نقطهٔ ورود")
                        continue
                else:
                    rest = (t["target"] - t["entry"]) * sign / risk
                    if stop_hit:
                        t["status"], t["closed_utc"], t["result_r"] = "closed_be", str(ts), 0.5
                        break
                    if (row.high >= t["target"]) if sign == 1 else (row.low <= t["target"]):
                        t["status"], t["closed_utc"] = "closed_profit", str(ts)
                        t["result_r"] = round(0.5 + 0.5 * rest, 2)
                        break
            if t["status"].startswith("closed"):
                word = {"closed_profit": "تارگت نهایی خورد", "closed_loss": "حد ضرر خورد",
                        "closed_be": "بقیه روی نقطهٔ ورود بسته شد"}[t["status"]]
                changes.append(f"{t['id']}: {word} ({pd.Timestamp(t['closed_utc']):%d %b %H:%M} UTC)، "
                               f"نتیجه {t['result_r']:+.2f}R{_ma_msg(t)}")
    J.write_text("\n".join(json.dumps(t, ensure_ascii=False) for t in trades) + "\n")
    return changes


if __name__ == "__main__":
    print(update())
