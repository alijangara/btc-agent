"""دروازهٔ زمانی: workflow چند بار در روز روشن می‌شود (چون گیت‌هاب گاهی تا یک ساعت دیر می‌کند
و ساعت تابستانی آمریکا و انگلیس با هم فرق دارد). این فایل تصمیم می‌گیرد کدام اجرا گزارش بفرستد:
فقط وقتی به «یک ساعت قبل از باز شدن نیویورک» رسیده‌ایم و امروز هنوز گزارشی فرستاده نشده.
فقط از کتابخانهٔ استاندارد پایتون استفاده می‌کند تا قبل از نصب پکیج‌ها اجرا شود."""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
OPEN = (9, 30)
LEAD_MIN = 60
EARLY_MIN = 35      # تا این مقدار زودتر از زمان هدف هم قبول است
LATE_MIN = 50       # تا این مقدار دیرتر هم قبول است (اگر گیت‌هاب دیر کرد)
STATE = Path(__file__).resolve().parent.parent / "data" / "state.json"


def decide(now=None):
    now = now or datetime.now(timezone.utc)
    ny = now.astimezone(NY)
    if ny.weekday() >= 5:
        return False, "weekend"
    target = ny.replace(hour=OPEN[0], minute=OPEN[1], second=0, microsecond=0) - timedelta(minutes=LEAD_MIN)
    delta = (ny - target).total_seconds() / 60
    if not (-EARLY_MIN <= delta <= LATE_MIN):
        return False, f"outside window ({delta:+.0f} min from target {target:%H:%M} NY)"
    try:
        last = json.loads(STATE.read_text()).get("last_brief_ny_date")
    except (OSError, ValueError):
        last = None
    if last == ny.date().isoformat():
        return False, "already sent today"
    return True, f"{delta:+.0f} min from target"


if __name__ == "__main__":
    ok, why = decide()
    print(f"should_run={str(ok).lower()} ({why})", file=sys.stderr)
    out = os.getenv("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(f"should_run={str(ok).lower()}\n")
