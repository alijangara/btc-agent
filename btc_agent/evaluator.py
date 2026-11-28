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
        changed = True
    if changed:
        save_all(preds)
        _update_signal_stats(preds)
    return track_record(preds)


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
    return {"n": n, "range_hit_pct": pct("range_held"), "close_in_range_pct": pct("close_in_range"),
            "in_95_pct": pct("in_95"), "bias_hit_pct": pct("bias_correct")}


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
    })
    save_all(preds)
