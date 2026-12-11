"""نامزدهای گره ۱ساعته: مکث کوتاه (MIN_H..MAX_H کندل، ارتفاع ≤ HGT_ATR × ATR) وسط حرکت تند
(قبلش ≥ PRE_ATR × ATR در PRE_H کندل به سمت گره، بعدش ≥ POST_ATR × ATR در همان جهت در POST_H کندل).
فقط برای اینکه با چشم از بینشان انتخاب کنم — تصمیم نهایی دستی است.
python -m ml.h1_cands BNBUSDT  → data/ml/h1_<coin>_cands.json + /tmp/h1c_<coin>/wNN.png
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from .daily_nodes import OUT, atr  # noqa: E402
from .h1_nodes import draw, setup, windows  # noqa: E402

MIN_H, MAX_H, HGT_ATR, PRE_H, PRE_ATR, POST_H, POST_ATR = 5, 24, 3.0, 24, 3.0, 24, 3.0


def cands(h, a, lo_band, hi_band):
    H, L, C = h.high.values, h.low.values, h.close.values
    n = len(h)
    out = []
    for i in range(PRE_H, n - 1):
        A = a.iat[i]
        best = None
        for j in range(i + MIN_H - 1, min(n - 1, i + MAX_H)):
            lo, hi = L[i:j + 1].min(), H[i:j + 1].max()
            if hi - lo > HGT_ATR * A:
                break
            best = (j, lo, hi)
        if best is None:
            continue
        j, lo, hi = best
        if hi < lo_band or lo > hi_band:
            continue
        pre_lo, pre_hi = L[i - PRE_H:i].min(), H[i - PRE_H:i].max()
        post = slice(j + 1, min(n, j + 1 + POST_H))
        for sign in (1, -1):
            pre = (lo - pre_lo) if sign == 1 else (pre_hi - hi)
            if pre < PRE_ATR * A:
                continue
            if j + 1 >= n:
                continue
            ext = H[post].max() - hi if sign == 1 else lo - L[post].min()
            if ext < POST_ATR * A:
                continue
            out.append((i, j, float(lo), float(hi), sign))
    # بدون هم‌پوشانی: بلندترها اول
    sel = []
    for c in sorted(out, key=lambda c: -(c[1] - c[0])):
        if any(not (c[1] < s[0] or c[0] > s[1]) for s in sel):
            continue
        sel.append(c)
    return sorted(sel)


def main():
    sym = sys.argv[1]
    coin = sym[:-4].lower()
    h, R, S, M = setup(sym)
    a = atr(h)
    cs = cands(h, a, S["lo"], R["hi"])
    t = h.index
    js = [{"id": f"c{k + 1}", "from": str(t[i])[:16], "to": str(t[j])[:16], "lo": lo, "hi": hi,
           "dir": "up" if s == 1 else "down"} for k, (i, j, lo, hi, s) in enumerate(cs)]
    (OUT / f"h1_{coin}_cands.json").write_text(json.dumps(js, indent=1))
    out = Path(f"/tmp/h1c_{coin}")
    out.mkdir(exist_ok=True)
    for f in out.glob("*.png"):
        f.unlink()
    for k, (a0, b0) in enumerate(windows(h, R, S), 1):
        fig, ax = plt.subplots(figsize=(16.5, 8.3))
        draw(ax, h, M, R, S, a0, b0, f"{sym} 1h W{k} {a0.date()}..{b0.date()} | numbered = candidate short pauses")
        for c, (i, j, lo, hi, s) in zip(js, cs):
            if t[j] < a0 or t[i] > b0:
                continue
            ax.add_patch(Rectangle((t[i], lo), t[j] - t[i] + pd.Timedelta("1h"), hi - lo, fill=False,
                                   ec="purple", lw=1.2, zorder=4))
            ax.annotate(c["id"], (t[i], hi), fontsize=7, color="purple", xytext=(0, 2), textcoords="offset points")
        fig.tight_layout()
        fig.savefig(out / f"w{k:02d}.png", dpi=90)
        plt.close(fig)
    # بازیابی حلقه‌های کاربر
    u = json.loads((OUT / f"h1_{coin}_user.json").read_text())["loops"]
    hit = 0
    for lp in u:
        f, to = pd.Timestamp(lp["from"], tz="UTC"), pd.Timestamp(lp["to"], tz="UTC")
        if any(not (t[j] < f or t[i] > to) and lo <= lp["hi"] and hi >= lp["lo"] for i, j, lo, hi, s in cs):
            hit += 1
    print(sym, len(cs), "candidates; user loops covered", hit, "/", len(u))


if __name__ == "__main__":
    main()
