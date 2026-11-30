"""داور: پیش‌بینی‌های گذشته را با قیمت واقعی مقایسه و نمره می‌دهد."""
import json
from datetime import datetime, timezone

import pandas as pd

from .config import PREDICTIONS_FILE, SIGNAL_STATS_FILE


def load():
    if not PREDICTIONS_FILE.exists():
        return []
    return [json.loads(l) for l in PREDICTIONS_FILE.read_text().splitlines() if l.strip()]


def save_all(preds):
    PREDICTIONS_FILE.write_text("\n".join(json.dumps(p, ensure_ascii=False) for p in preds) + "\n")


def evaluate(h1):
    """پیش‌بینی‌هایی که افقشان تمام شده و هنوز نمره نگرفته‌اند را ارزیابی می‌کند."""
    preds = load()
    now = datetime.now(timezone.utc)
    changed = False
    for p in preds:
        if p.get("result"):
            continue
        start, end = pd.Timestamp(p["window_start"]), pd.Timestamp(p["window_end"])
        if end > now:
            continue
        w = h1[(h1.index >= start) & (h1.index < end)]
        if len(w) < 12:
            continue
        hi, lo = float(w.high.max()), float(w.low.min())
        open_, close = float(w.open.iloc[0]), float(w.close.iloc[-1])
        ret = (close / open_ - 1) * 100
        b_lo, b_hi = p["base_low"], p["base_high"]
        actual_dir = "bullish" if ret > 0.3 else "bearish" if ret < -0.3 else "neutral"
        p["result"] = {
            "high": round(hi), "low": round(lo), "open": round(open_), "close": round(close),
            "return_pct": round(ret, 2),
            "range_held": lo >= b_lo and hi <= b_hi,
            "close_in_range": b_lo <= close <= b_hi,
            "in_95": p["range_95"][0] <= lo and hi <= p["range_95"][1],
            "bias_correct": p["bias"] == actual_dir,
            "signal_hits": {k: (v > 0) == (ret > 0) for k, v in p.get("signals", {}).items() if abs(v) >= 0.25},
        }
        if (p.get("trade") or {}).get("action") in ("long", "short"):
            p["result"]["trade"] = simulate_trade(p["trade"], h1, pd.Timestamp(p["made_at"]),
                                                  pd.Timestamp(p["trade_valid_until"]), end)
        changed = True
    if changed:
        save_all(preds)
        _update_signal_stats(preds)
    return track_record(preds)


def simulate_trade(t, h1, made_at, valid_until, end):
    """با کندل‌های ۱ ساعته: آیا ورود فعال شد؟ اول حد ضرر خورد یا تارگت ۱؟ نتیجه به R.
    محافظه‌کارانه: اگر در یک کندل هم حد ضرر و هم تارگت لمس شده باشد، ضرر حساب می‌شود.
    اگر تا پایان افق (۲۴ ساعت بعد از باز شدن نیویورک) هیچ‌کدام نخورد، با قیمت آخر بسته می‌شود."""
    sign = 1 if t["action"] == "long" else -1
    entry, stop, t1 = t["entry"], t["stop"], t["targets"][0]
    t2 = t["targets"][1] if len(t["targets"]) > 1 else None
    risk = (entry - stop) * sign
    c = h1[(h1.index >= made_at.ceil("h")) & (h1.index < end)]
    filled_at = None
    for ts, row in c.iterrows():
        if ts >= valid_until:
            break
        if t["entry_type"] == "market":
            hit = True
        elif t["entry_type"] == "limit":
            hit = row.low <= entry if sign == 1 else row.high >= entry
        else:  # stop / breakout
            hit = row.high >= entry if sign == 1 else row.low <= entry
        if hit:
            filled_at = ts
            break
    if filled_at is None:
        return {"filled": False}
    after = c[c.index >= filled_at]
    for i, (ts, row) in enumerate(after.iterrows()):
        stop_hit = row.low <= stop if sign == 1 else row.high >= stop
        t1_hit = (row.high >= t1 if sign == 1 else row.low <= t1) and i > 0   # تارگت از کندل بعدی
        if stop_hit:
            return {"filled": True, "filled_at": str(filled_at), "outcome": "stop", "r": -1.0, "exit_at": str(ts)}
        if t1_hit:
            rest = after.iloc[i:]
            t2_hit = bool(t2 and ((rest.high >= t2).any() if sign == 1 else (rest.low <= t2).any()))
            return {"filled": True, "filled_at": str(filled_at), "outcome": "target1", "r": round((t1 - entry) * sign / risk, 2),
                    "t2_reached": t2_hit, "exit_at": str(ts)}
    last = float(after.close.iloc[-1])
    return {"filled": True, "outcome": "open_at_end", "r": round((last - entry) * sign / risk, 2)}


def _update_signal_stats(preds):
    stats = {}
    for p in preds:
        for k, hit in (p.get("result") or {}).get("signal_hits", {}).items():
            s = stats.setdefault(k, {"n": 0, "hits": 0})
            s["n"] += 1
            s["hits"] += int(hit)
    for s in stats.values():
        s["hit_rate_pct"] = round(100 * s["hits"] / s["n"], 1)
    SIGNAL_STATS_FILE.write_text(json.dumps(stats, indent=2, ensure_ascii=False))


def track_record(preds, last=20):
    done = [p for p in preds if p.get("result")][-last:]
    if not done:
        return None
    n = len(done)
    pct = lambda key: round(100 * sum(p["result"][key] for p in done) / n)  # noqa: E731
    out = {"n": n, "range_hit_pct": pct("range_held"), "close_in_range_pct": pct("close_in_range"),
           "in_95_pct": pct("in_95"), "bias_hit_pct": pct("bias_correct")}
    trades = [p["result"]["trade"] for p in done if (p["result"].get("trade") or {}).get("filled")]
    proposed = sum(1 for p in done if "trade" in p["result"])
    if trades:
        rs = [x["r"] for x in trades]
        out["trades"] = {"proposed": proposed, "n": len(trades),
                         "win_pct": round(100 * sum(r > 0 for r in rs) / len(rs)),
                         "avg_r": round(sum(rs) / len(rs), 2), "total_r": round(sum(rs), 2)}
    return out


def record(facts, rep):
    preds = load()
    preds = [p for p in preds if p["window_start"] != facts["window"]["start_utc"]]  # اجرای دوباره همان روز
    preds.append({
        "made_at": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "window_start": facts["window"]["start_utc"], "window_end": facts["window"]["end_utc"],
        "spot": facts["indicators"]["price"],
        "base_low": float(rep["base_case"]["low"]), "base_high": float(rep["base_case"]["high"]),
        "range_68": facts["range"]["range_68"], "range_95": facts["range"]["range_95"],
        "bias": rep.get("bias", facts["bias"]), "composite": facts["composite_score"],
        "signals": {k: v["score"] for k, v in facts["signals"].items()},
        "trade": rep.get("trade"),
        "trade_valid_until": facts["window"]["trade_valid_until_utc"],
    })
    save_all(preds)
