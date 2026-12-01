"""بازی «ناحیهٔ خودت»: چارت ۲ هفته‌ای ۱h (و ۲ روز ۱۵m) قطع‌شده در لحظه‌ای تصادفی، بدون تاریخ، قیمت شاخص (آخرین = ۱۰۰).
کاربر ناحیه/ورود/حد ضرر/تارگت را می‌گوید؛ نتیجه با کندل ۱ دقیقه‌ای ۷ روز بعد حساب می‌شود.

python -m ml.zone_game make --n 20      (روی گیت‌هاب: دانلود داده و ساخت چارت‌ها)
python -m ml.zone_game score ID DIR LO HI [--entry E] [--stop S] [--target T]   (محلی، بدون اینترنت)
"""
import argparse
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import MultipleLocator  # noqa: E402

from btc_agent.config import DATA_DIR  # noqa: E402

OUT = DATA_DIR / "ml" / "zgame"
MAKER, TAKER, SLIP = 0.0002, 0.0005, 0.0002


def candles(ax, d, w):
    up = d.close >= d.open
    x = np.arange(len(d))
    ax.vlines(x, d.low, d.high, color=np.where(up, "#26a69a", "#ef5350"), linewidth=0.8)
    ax.bar(x[up], (d.close - d.open)[up], w, bottom=d.open[up], color="#26a69a")
    ax.bar(x[~up], (d.open - d.close)[~up], w, bottom=d.close[~up], color="#ef5350")


def style(ax, span):
    ax.yaxis.tick_right()
    step = 1.0 if span > 12 else 0.5
    ax.yaxis.set_major_locator(MultipleLocator(step))
    ax.yaxis.set_minor_locator(MultipleLocator(step / 5))
    ax.grid(which="major", alpha=0.35)
    ax.grid(which="minor", alpha=0.1)
    ax.tick_params(axis="y", labelsize=9)


def make(n, seed):
    from .blind_batch import klines
    rng = np.random.default_rng(seed)
    OUT.mkdir(parents=True, exist_ok=True)
    start, end = pd.Timestamp("2019-01-15", tz="UTC"), pd.Timestamp("2025-12-20", tz="UTC")
    meta = []
    for k in range(1, n + 1):
        cut = start + pd.Timedelta(hours=int(rng.integers(0, int((end - start).total_seconds() // 3600))))
        h = klines("1h", cut - pd.Timedelta(days=14), cut - pd.Timedelta(seconds=1))
        m = klines("15m", cut - pd.Timedelta(hours=48), cut - pd.Timedelta(seconds=1))
        ref = float(h.close.iloc[-1])
        sc = lambda df: df.assign(**{c: df[c] / ref * 100 for c in ("open", "high", "low", "close")})  # noqa: E731
        hs, ms = sc(h), sc(m)
        fig, (a1, a2) = plt.subplots(2, 1, figsize=(11, 13), dpi=95, gridspec_kw={"height_ratios": [1.3, 1]})
        candles(a1, hs, 0.7)
        candles(a2, ms, 0.7)
        for ax, d, per_day in ((a1, hs, 24), (a2, ms, 96)):
            style(ax, d.high.max() - d.low.min())
            n_ = len(d)
            ticks = list(range(n_ - 1, -1, -per_day))[::-1]
            ax.set_xticks(ticks)
            ax.set_xticklabels([f"-{(n_ - 1 - t) // per_day}d" if t != n_ - 1 else "now" for t in ticks], fontsize=9)
            ax.axhline(100, color="#1565c0", linewidth=0.8, linestyle=":")
            ax.set_xlim(-1, n_ + 3)
        a1.set_title(f"#{k}  BTC 1h — last 14 days (dates hidden). Price index: last price = 100", fontsize=11)
        a2.set_title("15m — last 48 hours", fontsize=11)
        fig.tight_layout()
        fig.savefig(OUT / f"z{k:02d}.png")
        plt.close(fig)
        fut = klines_1m(cut, cut + pd.Timedelta(days=7))
        fut.to_csv(OUT / f"future_{k:02d}.csv.gz", compression="gzip")
        h.to_csv(OUT / f"past_{k:02d}.csv.gz", compression="gzip")
        meta.append({"id": k, "cut": str(cut), "ref": ref})
    (OUT / "meta.json").write_text(json.dumps(meta, indent=1))
    print(f"made {n} charts")


def klines_1m(start, end):
    from btc_agent import http
    rows, t, e = [], int(start.timestamp() * 1000), int(end.timestamp() * 1000)
    while t < e:
        b = http.get("https://data-api.binance.vision/api/v3/klines",
                     params={"symbol": "BTCUSDT", "interval": "1m", "startTime": t, "endTime": e, "limit": 1000}).json()
        if not b:
            break
        rows += b
        t = b[-1][0] + 60_000
    df = pd.DataFrame(rows).iloc[:, :5]
    df.columns = ["t", "open", "high", "low", "close"]
    df.index = pd.to_datetime(df.pop("t"), unit="ms", utc=True)
    return df.astype(float)


def score(cid, direction, lo, hi, entry=None, stop=None, target=None):
    meta = {x["id"]: x for x in json.loads((OUT / "meta.json").read_text())}[cid]
    ref = meta["ref"]
    f = pd.read_csv(OUT / f"future_{cid:02d}.csv.gz", index_col=0, parse_dates=True)
    past = pd.read_csv(OUT / f"past_{cid:02d}.csv.gz", index_col=0, parse_dates=True)
    sign = 1 if direction.lower().startswith(("l", "b")) else -1
    lo, hi = min(lo, hi), max(lo, hi)
    entry = entry if entry is not None else (hi if sign == 1 else lo)
    stop = stop if stop is not None else (lo if sign == 1 else hi)
    P = lambda x: x * ref / 100  # noqa: E731
    e_p, s_p = P(entry), P(stop)
    risk = (e_p - s_p) * sign
    if risk <= 0:
        return {"error": "stop is on the wrong side of entry"}
    t_p = P(target) if target is not None else e_p + sign * 2 * risk
    rr = (t_p - e_p) * sign / risk
    hi_, lo_, op = f.high.values, f.low.values, f.open.values
    res = {"id": cid, "dir": "long" if sign == 1 else "short", "entry": entry, "stop": stop,
           "target": round(target if target is not None else entry + sign * 2 * (entry - stop) * sign, 2),
           "rr": round(rr, 2)}
    # اگر قیمت فعلی همین حالا آن‌طرف ورود است (مثلاً خرید بالای قیمت)، ورود در اولین عبور
    first = None
    for i in range(len(f)):
        if (lo_[i] <= e_p) if sign == 1 else (hi_[i] >= e_p):
            first = i
            break
    if first is None:
        res.update({"result": "not filled in 7 days", "r": 0.0})
        return res, f, past, None, None
    exit_i, r, how = None, None, None
    for j in range(first, len(f)):
        if (lo_[j] <= s_p) if sign == 1 else (hi_[j] >= s_p):
            exit_i, r, how = j, -1.0, "stop"
            break
        if j > first and ((hi_[j] >= t_p) if sign == 1 else (lo_[j] <= t_p)):
            exit_i, r, how = j, rr, "target"
            break
    if exit_i is None:
        exit_i, how = len(f) - 1, "open after 7 days"
        r = (f.close.values[-1] - e_p) * sign / risk
    cost = (MAKER + (MAKER if how == "target" else TAKER + SLIP)) * e_p / risk
    res.update({"result": how, "r": round(r - cost, 2),
                "filled_after_h": round((f.index[first] - f.index[0]).total_seconds() / 3600, 1),
                "closed_after_h": round((f.index[exit_i] - f.index[0]).total_seconds() / 3600, 1),
                "best_R_in_7d": round(((hi_[first:].max() - e_p) if sign == 1 else (e_p - lo_[first:].min())) / risk, 2)})
    return res, f, past, first, exit_i


def reveal_chart(cid, res, f, past, first, exit_i, path):
    ref = {x["id"]: x for x in json.loads((OUT / "meta.json").read_text())}[cid]["ref"]
    fh = f.resample("1h").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    d = pd.concat([past.iloc[-120:], fh])
    for c in ("open", "high", "low", "close"):
        d[c] = d[c] / ref * 100
    fig, ax = plt.subplots(figsize=(11, 7), dpi=95)
    candles(ax, d, 0.7)
    cut_x = 119.5
    ax.axvline(cut_x, color="#555", linestyle=":", linewidth=1)
    ax.axhline(res["entry"], color="#1565c0", linewidth=1)
    ax.axhline(res["stop"], color="#c62828", linewidth=1, linestyle="--")
    ax.axhline(res["target"], color="#2e7d32", linewidth=1, linestyle="--")
    if first is not None:
        ax.axvline(cut_x + (f.index[first] - f.index[0]).total_seconds() / 3600, color="#1565c0", linestyle=":")
    if exit_i is not None:
        ax.axvline(cut_x + (f.index[exit_i] - f.index[0]).total_seconds() / 3600,
                   color="#2e7d32" if res["r"] > 0 else "#c62828", linestyle=":")
    style(ax, d.high.max() - d.low.min())
    ax.set_xticks([])
    ax.set_title(f"#{cid} reveal — left of dotted line = what you saw (last 5 days), right = next 7 days. "
                 f"Result: {res['result']} {res['r']:+.2f}R", fontsize=10)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd")
    mk = sub.add_parser("make")
    mk.add_argument("--n", type=int, default=20)
    mk.add_argument("--seed", type=int, default=7)
    sc_ = sub.add_parser("score")
    sc_.add_argument("id", type=int)
    sc_.add_argument("dir")
    sc_.add_argument("lo", type=float)
    sc_.add_argument("hi", type=float)
    sc_.add_argument("--entry", type=float)
    sc_.add_argument("--stop", type=float)
    sc_.add_argument("--target", type=float)
    a = ap.parse_args()
    if a.cmd == "make":
        make(a.n, a.seed)
    else:
        out = score(a.id, a.dir, a.lo, a.hi, a.entry, a.stop, a.target)
        if isinstance(out, dict):
            print(out)
        else:
            res, f, past, first, exit_i = out
            reveal_chart(a.id, res, f, past, first, exit_i, OUT / f"reveal_{a.id:02d}.png")
            print(json.dumps(res))


def score_half(cid, direction, entry, stop, rem_target_r=2.0, near_tol_r=0.3):
    """روش خروج کاربر: ۵۰٪ در 1R، حد ضرر به نقطهٔ ورود، بقیه تا rem_target_r."""
    meta = {x["id"]: x for x in json.loads((OUT / "meta.json").read_text())}[cid]
    ref = meta["ref"]
    f = pd.read_csv(OUT / f"future_{cid:02d}.csv.gz", index_col=0, parse_dates=True)
    past = pd.read_csv(OUT / f"past_{cid:02d}.csv.gz", index_col=0, parse_dates=True)
    sign = 1 if direction.lower().startswith(("l", "b")) else -1
    P = lambda x: x * ref / 100  # noqa: E731
    e_p, s_p = P(entry), P(stop)
    risk = (e_p - s_p) * sign
    t1, t2 = e_p + sign * risk, e_p + sign * rem_target_r * risk
    hi, lo, cl = f.high.values, f.low.values, f.close.values
    res = {"id": cid, "dir": "long" if sign == 1 else "short", "entry": entry, "stop": stop,
           "target": round(entry + sign * rem_target_r * abs(entry - stop), 2), "rr": rem_target_r}
    # قانون کاربر: اگر قیمت تا نزدیکی سطح بیاید (≤ near_tol_r × ریسک از ورود) و بدون پر شدن «برگردد»
    # (یعنی بعدش دست‌کم 1R از ورود دور شود)، آن برخورد حساب می‌شود و سفارش لغو می‌شود.
    near_p = e_p + sign * near_tol_r * risk
    away_p = e_p + sign * 1.0 * risk
    first, approached = None, False
    for i in range(len(f)):
        if (lo[i] <= e_p) if sign == 1 else (hi[i] >= e_p):
            first = i
            break
        if (lo[i] <= near_p) if sign == 1 else (hi[i] >= near_p):
            approached = True
        if approached and ((hi[i] >= away_p) if sign == 1 else (lo[i] <= away_p)):
            res.update({"result": f"cancelled: price came within {near_tol_r}R of entry and turned away (counts as the touch)",
                        "r": 0.0, "cancelled_after_h": round((f.index[i] - f.index[0]).total_seconds() / 3600, 1)})
            return res, f, past, None, None
    if first is None:
        res.update({"result": "not filled in 7 days", "r": 0.0})
        return res, f, past, None, None
    half, exit_i, r, how = False, None, None, None
    for j in range(first, len(f)):
        if not half and ((lo[j] <= s_p) if sign == 1 else (hi[j] >= s_p)):
            exit_i, r, how = j, -1.0 - (MAKER + TAKER + SLIP) * e_p / risk, "stop"
            break
        if half and ((lo[j] <= e_p) if sign == 1 else (hi[j] >= e_p)):
            exit_i, r, how = j, 0.5 - (MAKER + 0.5 * MAKER + 0.5 * (TAKER + SLIP)) * e_p / risk, "50% at 1R, rest at break-even"
            break
        if j > first and not half and ((hi[j] >= t1) if sign == 1 else (lo[j] <= t1)):
            half = True
        if j > first and half and ((hi[j] >= t2) if sign == 1 else (lo[j] <= t2)):
            exit_i, r, how = j, 0.5 + 0.5 * rem_target_r - 2 * MAKER * e_p / risk, f"50% at 1R, rest at {rem_target_r}R"
            break
    if exit_i is None:
        exit_i = len(f) - 1
        last = (cl[-1] - e_p) * sign / risk
        r = (0.5 + 0.5 * last) if half else last
        how = "still open after 7 days"
    res.update({"result": how, "r": round(r, 2),
                "filled_after_h": round((f.index[first] - f.index[0]).total_seconds() / 3600, 1),
                "closed_after_h": round((f.index[exit_i] - f.index[0]).total_seconds() / 3600, 1),
                "best_R_in_7d": round(((hi[first:].max() - e_p) if sign == 1 else (e_p - lo[first:].min())) / risk, 2)})
    return res, f, past, first, exit_i
