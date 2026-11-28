"""تنظیمات اصلی ایجنت. بیشتر چیزها را می‌شود با متغیر محیطی (Secrets گیت‌هاب) عوض کرد."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)

PREDICTIONS_FILE = DATA_DIR / "predictions.jsonl"
STATE_FILE = DATA_DIR / "state.json"          # snapshot روز قبل (مثلاً OI) برای محاسبهٔ تغییرات
SIGNAL_STATS_FILE = DATA_DIR / "signal_stats.json"
LAST_REPORT_FILE = DATA_DIR / "last_report.txt"

# --- کلیدها ---
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()  # فاصله/خط اضافهٔ کپی‌شده حذف شود
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()  # فاصله/خط اضافهٔ کپی‌شده حذف شود
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()  # فاصله/خط اضافهٔ کپی‌شده حذف شود

# --- مدل‌ها (قابل تغییر بدون دست‌زدن به کد) ---
NEWS_MODEL = os.getenv("NEWS_MODEL", "claude-haiku-5-5")      # امتیازدهی اخبار: سریع و ارزان
REPORT_MODEL = os.getenv("REPORT_MODEL", "claude-sonnet-5-5")  # گزارش نهایی: دقیق‌تر

# --- سبک گزارش: "short" (کوتاه، مناسب موبایل) یا "long" (کامل) ---
REPORT_STYLE = os.getenv("REPORT_STYLE", "short").strip().lower() or "short"

# --- زبان گزارش: "en" (انگلیسی) یا "fa" (فارسی) ---
REPORT_LANG = os.getenv("REPORT_LANG", "en").strip().lower() or "en"

# --- بازار ---
LONDON_TZ = "Europe/London"
LONDON_OPEN_HOUR = 8            # ساعت باز شدن لندن به وقت محلی لندن
FORECAST_HOURS = 24             # افق پیش‌بینی از لحظهٔ باز شدن لندن

# --- منابع خبری (RSS رایگان) ---
NEWS_FEEDS = [
    "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "https://cointelegraph.com/rss",
    "https://decrypt.co/feed",
    "https://bitcoinmagazine.com/.rss/full/",
    "https://www.theblock.co/rss.xml",
    "https://feeds.content.dowjones.io/public/rss/mw_topstories",  # MarketWatch (ماکرو)
]
MAX_NEWS_ITEMS = 40

# --- دارایی‌های مرتبط (Yahoo Finance) ---
MACRO_TICKERS = {
    "DXY": "DX-Y.NYB",
    "Nasdaq100_fut": "NQ=F",
    "SP500_fut": "ES=F",
    "Gold": "GC=F",
    "US10Y": "^TNX",
    "USDJPY": "JPY=X",
}

# --- وزن سیگنال‌ها در امتیاز کلی (بعداً بر اساس آمار داور تنظیم کن) ---
SIGNAL_WEIGHTS = {
    "trend": 1.5,
    "momentum": 1.0,
    "funding": 1.0,
    "open_interest": 0.75,
    "fear_greed": 0.5,
    "dxy": 0.75,
    "nasdaq": 0.75,
    "coinbase_premium": 1.0,
    "news": 1.0,
}

HTTP_TIMEOUT = 20
USER_AGENT = "Mozilla/5.0 (btc-london-agent; +https://github.com)"
