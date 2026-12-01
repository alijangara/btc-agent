"""ژورنال زنده: معاملات ثبت‌شده را با کندل ۱ دقیقه‌ای پیگیری می‌کند (فعال شد؟ حد ضرر یا تارگت؟).
هر ساعت در workflow بررسی تلگرامی اجرا می‌شود؛ اگر وضعیت معامله‌ای عوض شد، یک پیام کوتاه به تلگرام می‌رود.
فقط معاملات با status=pending یا open پیگیری می‌شوند. حداکثر ۷ روز انتظار برای فعال شدن.
"""
import json
from datetime import datetime, timezone

import pandas as pd

from btc_agent.config import DATA_DIR

J = DATA_DIR / "journal" / "trades.jsonl"


def update():
    if not J.exists():
        return []
    trades = [json.loads(l) for l in J.read_text().splitlines() if l.strip()]
    active = [t for t in trades if t.get("status") in ("pending", "open")]
    if not active:
        return []
    from .history import btc_hourly
    since = min(pd.Timestamp(t["created_utc"]) for t in active)
    m1 = btc_hourly(since.to_pydatetime(), "1m")
    changes = []
    for t in active:
        sign = 1 if t["dir"] == "long" else -1
        m = m1[m1.index >= pd.Timestamp(t.get("filled_utc") or t["created_utc"])]
        if t["status"] == "pending":
            hit = m[(m.low <= t["entry"]) if sign == 1 else (m.high >= t["entry"])]
            if len(hit):
                t["status"], t["filled_utc"] = "open", str(hit.index[0])
                changes.append(f"{t['id']}: فعال شد در {t['entry']} ({hit.index[0]:%d %b %H:%M} UTC)")
                m = m1[m1.index >= hit.index[0]]
            elif (m1.index[-1] - pd.Timestamp(t["created_utc"])).days >= 7:
                t["status"] = "expired"
                changes.append(f"{t['id']}: بعد از ۷ روز فعال نشد و کنار گذاشته شد")
        if t["status"] == "open":
            for ts, row in m.iterrows():
                stop_hit = (row.low <= t["stop"]) if sign == 1 else (row.high >= t["stop"])
                tgt_hit = (row.high >= t["target"]) if sign == 1 else (row.low <= t["target"])
                if stop_hit:          # محافظه‌کارانه: اگر هر دو در یک دقیقه، حد ضرر
                    t["status"], t["closed_utc"], t["result_r"] = "closed_loss", str(ts), -1.0
                    break
                if tgt_hit and str(ts) != t["filled_utc"]:
                    t["status"], t["closed_utc"], t["result_r"] = "closed_profit", str(ts), t["rr"]
                    break
            if t["status"].startswith("closed"):
                changes.append(f"{t['id']}: {'تارگت خورد' if t['status'] == 'closed_profit' else 'حد ضرر خورد'} "
                               f"({pd.Timestamp(t['closed_utc']):%d %b %H:%M} UTC), نتیجه {t['result_r']:+.2f}R")
    J.write_text("\n".join(json.dumps(t, ensure_ascii=False) for t in trades) + "\n")
    return changes


if __name__ == "__main__":
    print(update())
