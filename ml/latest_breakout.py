"""تازه‌ترین کندل شکست ۱۵ دقیقه‌ای + گرهٔ پیشنهادی روی ۵ دقیقه، برای بررسی با کاربر.

تعریف کندل شکست (۱۵m): بسته‌شدن بیرون بالاترین/پایین‌ترین قیمت ۲۴ ساعت قبل (۹۶ کندل) با فاصلهٔ ≥ ۰٫۲ ATR؛
بدنه ≥ ۱٫۵ × میانگین بدنهٔ ۲۰ کندل قبل؛ بسته‌شدن در ۲۵٪ انتهایی کندل. معیارهای تکمیلی فقط گزارش می‌شوند.
گره: جعبهٔ ≥۴ کندلی روی ۵m (ارتفاع ≤ ۲ ATR) بین شروع حرکت و بسته‌شدن کندل شکست، وسطش در ۲۵ تا ۷۵٪ حرکت.

خروجی: data/ml/review/latest.png و latest.txt
python -m ml.latest_breakout [--synthetic] [--n 3]
"""
import argparse
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from btc_agent.config import DATA_DIR  # noqa: E402

from .zones import atr_1h  # noqa: E402
from .zones_v6 import find_node  # noqa: E402

OUT = DATA_DIR / "ml" / "review"
LON = ZoneInfo("Europe/London")
LOOK = 96


def breakouts15(m):
    o, hi, lo, c, v = (m[k].values for k in ("open", "high", "low", "close", "volume"))
    atr = atr_1h(m)
    body, rng = np.abs(c - o), hi - lo
    avg_body = pd.Series(body).shift(1).rolling(20).mean().values
    avg_vol = pd.Series(v).shift(1).rolling(20).mean().values
    hh = pd.Series(hi).shift(1).rolling(LOOK).max().values
    ll = pd.Series(lo).shift(1).rolling(LOOK).min().values
    out = []
    for b in range(LOOK + 21, len(c)):
        if rng[b] <= 0:
            continue
        for sign, lvl in ((1, hh[b]), (-1, ll[b])):
            if sign * (c[b] - lvl) <= 0.2 * atr[b] or body[b] < 1.5 * avg_body[b] or sign * (c[b] - o[b]) <= 0:
                continue
            loc = (c[b] - lo[b]) / rng[b] if sign == 1 else (hi[b] - c[b]) / rng[b]
            if loc < 0.75:
                continue
            out.append({"b": b, "dir": sign, "level": lvl, "body_x": body[b] / avg_body[b],
                        "close_loc": loc, "vol_x": v[b] / avg_vol[b], "body_pct": body[b] / rng[b],
                        "follow": (sign * (c[b + 1] - lvl) > 0) if b + 1 < len(c) else None})
    return out


def candles(ax, d, width):
    up = d.close >= d.open
    ax.vlines(d.index, d.low, d.high, color=np.where(up, "#26a69a", "#ef5350"), linewidth=0.8)
    ax.bar(d.index[up], (d.close - d.open)[up], width, bottom=d.open[up], color="#26a69a")
    ax.bar(d.index[~up], (d.open - d.close)[~up], width, bottom=d.close[~up], color="#ef5350")


def analyse(m15, m5, bo):
    b, sign = bo["b"], bo["dir"]
    seg = slice(b - LOOK, b + 1)
    k = int(np.argmin(m15.low.values[seg])) if sign == 1 else int(np.argmax(m15.high.values[seg]))
    t_start = m15.index[b - LOOK + k]
    start_px = m15.low.values[b - LOOK + k] if sign == 1 else m15.high.values[b - LOOK + k]
    t_close = m15.index[b] + pd.Timedelta(minutes=15)
    node = find_node(m5, atr_1h(m5), t_start, t_close, sign, start_px, m15.close.values[b])
    info = {"t_start": t_start, "start_px": start_px, "t_close": t_close, "node": node, "retest": None}
    if node:
        near = node["top"] if sign == 1 else node["bot"]
        after = m5[m5.index >= t_close]
        hit = after[(after.low <= near) if sign == 1 else (after.high >= near)]
        if len(hit):
            info["retest"] = hit.index[0]
        node["t0"] = m5.index[max(node["end"] - 3, 0)]
        # شروع جعبه: عقب برو تا جایی که هنوز داخل جعبه است
        s = node["end"]
        while s > 0 and m5.high.values[s - 1] <= node["top"] and m5.low.values[s - 1] >= node["bot"]:
            s -= 1
        node["t0"], node["t1"] = m5.index[s], m5.index[node["end"]]
    return info


def plot(m15, m5, bo, info, path):
    b, sign = bo["b"], bo["dir"]
    t0 = info["t_start"] - pd.Timedelta(hours=4)
    t_end = m15.index[-1] + pd.Timedelta(minutes=15)
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(12, 13), dpi=100, gridspec_kw={"height_ratios": [1, 1]})
    d15 = m15[m15.index >= t0]
    candles(a1, d15, pd.Timedelta(minutes=15) * 0.7)
    tb = m15.index[b]
    a1.axvspan(tb - pd.Timedelta(minutes=8), tb + pd.Timedelta(minutes=8), color="#f9a825", alpha=0.3)
    a1.axhline(bo["level"], color="#555", linestyle="--", linewidth=1)
    a1.text(d15.index[0], bo["level"], " broken level (24h " + ("high" if sign == 1 else "low") + ")",
            va="bottom", fontsize=10, color="#555")
    a1.scatter([info["t_start"]], [info["start_px"]], s=60, color="#5e35b1", zorder=5)
    a1.text(info["t_start"], info["start_px"], "  move start", fontsize=10, color="#5e35b1",
            va="top" if sign == 1 else "bottom")
    node = info["node"]
    for ax in (a1, a2):
        if node:
            col = "#2e7d32" if sign == 1 else "#c62828"
            x1 = info["retest"] or t_end
            ax.add_patch(Rectangle((node["t0"], node["bot"]), x1 - node["t0"], node["top"] - node["bot"],
                                   facecolor=col, alpha=0.18, edgecolor=col, linewidth=1.2))
    tl = tb.tz_convert(LON)
    a1.set_title(f"15m — latest breakout candle (yellow) {tl:%a %d %b %H:%M} London, "
                 f"{'UP' if sign == 1 else 'DOWN'}. Box = code's node (5m)", fontsize=12)
    z0 = info["t_start"] - pd.Timedelta(minutes=30)
    z1 = min(t_end, max(info["t_close"] + pd.Timedelta(hours=6), (info["retest"] or t_end) + pd.Timedelta(hours=1)))
    d5 = m5[(m5.index >= z0) & (m5.index <= z1)]
    candles(a2, d5, pd.Timedelta(minutes=5) * 0.7)
    a2.axvspan(tb, tb + pd.Timedelta(minutes=15), color="#f9a825", alpha=0.25)
    a2.axhline(bo["level"], color="#555", linestyle="--", linewidth=1)
    if node:
        a2.text(node["t0"], node["top"] if sign == -1 else node["bot"],
                f" node {node['bot']:.0f}–{node['top']:.0f} ({node['frac'] * 100:.0f}% of move)",
                fontsize=10, va="bottom" if sign == -1 else "top")
        if info["retest"] is not None:
            a2.axvline(info["retest"], color="#1565c0", linewidth=1, linestyle=":")
    a2.set_title("5m zoom — node and first retest (blue dotted line)", fontsize=12)
    for ax in (a1, a2):
        ax.grid(alpha=0.25)
        ax.yaxis.tick_right()
        ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d %H:%M", tz=LON))
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def describe(m15, bo, info):
    tl = m15.index[bo["b"]].tz_convert(LON)
    sign = bo["dir"]
    L = [f"Breakout {'UP' if sign == 1 else 'DOWN'} at {tl:%a %d %b %H:%M} London (15m candle)",
         f"  broken level (24h {'high' if sign == 1 else 'low'}): {bo['level']:.0f}; close {m15.close.values[bo['b']]:.0f}",
         f"  body {bo['body_x']:.1f}x average; close in outer {100 - bo['close_loc'] * 100:.0f}%; body {bo['body_pct'] * 100:.0f}% of candle; "
         f"volume {bo['vol_x']:.1f}x average; next candle confirms: {bo['follow']}",
         f"  move start: {info['t_start'].tz_convert(LON):%d %H:%M} at {info['start_px']:.0f}"]
    n = info["node"]
    if n:
        near = n["top"] if sign == 1 else n["bot"]
        far = n["bot"] if sign == 1 else n["top"]
        L.append(f"  code's node (5m): {n['bot']:.0f}–{n['top']:.0f}, {n['frac'] * 100:.0f}% of the move; "
                 f"entry would be {near:.0f}, stop beyond {far:.0f}")
        L.append(f"  first retest: {info['retest'].tz_convert(LON):%d %H:%M} London" if info["retest"] is not None
                 else "  first retest: not yet")
    else:
        L.append("  code found no valid mid-move node on 5m")
    return "\n".join(L)


def main(synthetic=False, n=3):
    OUT.mkdir(parents=True, exist_ok=True)
    if synthetic:
        from .synthetic import make_15m
        m15 = make_15m().iloc[-2000:]
        m5 = m15.resample("5min").ffill()
    else:
        from .history import btc_hourly
        start = datetime.now(timezone.utc) - pd.Timedelta(days=6)
        m15, m5 = btc_hourly(start, "15m"), btc_hourly(start, "5m")
    bos = breakouts15(m15)
    if not bos:
        (OUT / "latest.txt").write_text("no breakout candle in the last days")
        print("none")
        return
    texts = []
    for i, bo in enumerate(reversed(bos[-n:])):
        info = analyse(m15, m5, bo)
        name = "latest" if i == 0 else f"previous_{i}"
        plot(m15, m5, bo, info, OUT / f"{name}.png")
        texts.append(f"[{name}] " + describe(m15, bo, info))
    txt = f"generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}\n\n" + "\n\n".join(texts)
    (OUT / "latest.txt").write_text(txt)
    print(txt)



# ============================================================ بررسی خودکار در تلگرام
def _tg(method, **kw):
    import requests
    from btc_agent.config import TELEGRAM_BOT_TOKEN
    return requests.post(f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/{method}", timeout=30, **kw).json()


def collect_labels(state):
    """پیام‌های کاربر (متن یا عکس چارت) از آخرین بار را ذخیره می‌کند؛ هر پیام به آخرین کندل ارسال‌شده نسبت داده می‌شود."""
    import json
    import requests
    from btc_agent.config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
    res = _tg("getUpdates", data={"offset": state.get("offset", 0), "timeout": 0})
    labels = OUT / "labels.jsonl"
    imgs = OUT / "label_images"
    n = 0
    for u in res.get("result", []):
        state["offset"] = u["update_id"] + 1
        msg = u.get("message") or {}
        if str(msg.get("chat", {}).get("id")) != str(TELEGRAM_CHAT_ID):
            continue
        rec = {"received_utc": datetime.fromtimestamp(msg.get("date", 0), timezone.utc).isoformat(),
               "about_breakout": state.get("last_sent"), "text": msg.get("text") or msg.get("caption") or ""}
        if msg.get("photo"):
            fid = msg["photo"][-1]["file_id"]
            fp = _tg("getFile", data={"file_id": fid}).get("result", {}).get("file_path")
            if fp:
                imgs.mkdir(parents=True, exist_ok=True)
                name = f"{msg['date']}_{fid[-8:]}.jpg"
                img = requests.get(f"https://api.telegram.org/file/bot{TELEGRAM_BOT_TOKEN}/{fp}", timeout=60).content
                (imgs / name).write_bytes(img)
                rec["image"] = f"label_images/{name}"
        with open(labels, "a") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        n += 1
    return n


SEND_BREAKOUTS = False   # به درخواست کاربر (۱ دسامبر ۲۰۲۶) ارسال کندل‌های شکست ۱۵ دقیقه‌ای متوقف شد؛ ژورنال ادامه دارد


def telegram_cycle():
    import json
    from btc_agent.config import TELEGRAM_CHAT_ID
    OUT.mkdir(parents=True, exist_ok=True)
    sp = OUT / "state.json"
    state = json.loads(sp.read_text()) if sp.exists() else {}
    got = collect_labels(state)
    if not SEND_BREAKOUTS:
        bos = []
    else:
        bos = None
    from .history import btc_hourly
    if bos is None:
        start = datetime.now(timezone.utc) - pd.Timedelta(days=6)
        m15, m5 = btc_hourly(start, "15m"), btc_hourly(start, "5m")
        bos = [b for b in breakouts15(m15) if b["b"] < len(m15) - 1]     # کندل بعد هم بسته شده باشد
    if bos:
        bo = bos[-1]
        key = str(m15.index[bo["b"]])
        if key != state.get("last_sent"):
            info = analyse(m15, m5, bo)
            plot(m15, m5, bo, info, OUT / "latest.png")
            cap = (describe(m15, bo, info)[:850] +
                   "\n\nنظرت؟ جواب بده: ok / node پایین بالا (مثلاً node 58850 59050) / یا عکس چارت خودت")
            with open(OUT / "latest.png", "rb") as fh:
                _tg("sendPhoto", data={"chat_id": TELEGRAM_CHAT_ID, "caption": cap}, files={"photo": fh})
            state["last_sent"] = key
            (OUT / "latest.txt").write_text(describe(m15, bo, info))
    sp.write_text(json.dumps(state))
    # پیگیری ژورنال زنده و خبر دادن تغییر وضعیت معاملات
    try:
        from .journal import update
        for ch in update():
            _tg("sendMessage", data={"chat_id": TELEGRAM_CHAT_ID, "text": "📒 ژورنال: " + ch})
    except Exception as e:  # noqa: BLE001
        print("journal update failed:", e)
    print(f"labels collected: {got}; last_sent: {state.get('last_sent')}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--telegram", action="store_true")
    a = ap.parse_args()
    if a.telegram:
        telegram_cycle()
    else:
        main(a.synthetic, a.n)
