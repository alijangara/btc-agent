"""گام حرکتی (کاربر ۲۰۲۶-۱۲-۱۳): در حرکت‌های تند قله/درهٔ کافی ساخته نمی‌شود و بین خطوط سبز جای خالی می‌ماند.
گام هر ارز = میانهٔ فاصلهٔ لگاریتمی خطوط کنار هم (فاصله‌های خیلی بزرگ کنار گذاشته می‌شوند).
جای خالی ≥ ۱٫۵ گام: از خطی که حرکت تند از آن شروع شد، گام‌به‌گام در جهت حرکت خط اضافه می‌شود؛
اگر نزدیک خط جدید (± ربع گام) قله/درهٔ واقعی (فرکتال ۵ روزه) باشد، خط روی همان می‌نشیند.
بالای بالاترین خط و پایین پایین‌ترین خط هم تا سقف/کف قیمت دوره ادامه داده می‌شود.
python -m ml.step_levels   →  data/ml/step_levels_all.pdf
"""
import sys

import numpy as np
import pandas as pd

from .bt_strategy import load
from .swing_levels import fmt, levels, pivots
from .zones_bo4h import OUT

STEP_FILL, STEP_SNAP, STEP_EDGE = 1.5, 0.25, True


def step_of(green):
    lr = np.diff(np.log(sorted(green)))
    if len(lr) == 0:
        return None
    s = np.median(lr)
    for _ in range(3):
        keep = lr[lr <= 1.6 * s]
        if len(keep):
            s = np.median(keep)
    return float(s)


def first_cross(d, lo, hi):
    """جهت اولین عبور کامل قیمت از کل فاصلهٔ lo..hi: +1 رو به بالا، −1 رو به پایین، 0 بدون عبور."""
    side = 0
    for c in d.close.values:
        s = 1 if c >= hi else -1 if c <= lo else 0
        if s and side and s != side:
            return s
        side = s or side
    return 0


def add_steps(d, green, piv=None):
    """خطوط سبز + خطوط گام. خروجی: (لیست همه، لیست خطوط اضافه‌شده، گام)."""
    g = sorted(green)
    st = step_of(g)
    if st is None:
        return g, [], None
    if piv is None:
        piv = pivots(d, 5)
    pp = np.array([p for _, p, _ in piv])
    added = []

    def snap(x):
        if len(pp):
            j = np.argmin(np.abs(np.log(pp / x)))
            if abs(np.log(pp[j] / x)) <= STEP_SNAP * st:
                return float(pp[j])
        return float(x)

    def fill(a, b, direction):  # بین a و b (a<b)
        n = int(round(np.log(b / a) / st)) - 1
        out = []
        if np.log(b / a) < STEP_FILL * st or n < 1:
            return out
        start = a if direction >= 0 else b
        for k in range(1, n + 1):
            x = start * np.exp(direction * k * st) if direction else a * np.exp(k * np.log(b / a) / (n + 1))
            x = snap(x)
            if a * np.exp(0.5 * st) <= x <= b * np.exp(-0.5 * st):
                out.append(x)
        return out

    for a, b in zip(g[:-1], g[1:]):
        added += fill(a, b, first_cross(d, a, b) or 1)
    if STEP_EDGE:
        top, bot = d.close.max(), d.close.min()  # بسته‌شدن، نه سایه (سایه‌های کرش اکتبر ۲۰۲۵)
        for sgn, lim, x in ((1, top, g[-1]), (-1, bot, g[0])):
            while sgn * (np.log(x) + sgn * st - np.log(lim)) <= 0:
                y = x * np.exp(sgn * st)
                z = snap(y)
                x = z if sgn * np.log(z / x) >= 0.5 * st else y
                added.append(x)
    return sorted(g + added), sorted(added), st


def green_of(sym, start):
    h, d = load(sym)
    dd = d[start:]
    return dd, sorted(p for p, _, _ in levels(pivots(dd, 10), 0.015, 0.15, 2))


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.ticker import FuncFormatter, LogLocator

    syms = sys.argv[1:] or ["XAUUSD", "BTCUSDT", "ETHUSDT", "BNBUSDT", "ADAUSDT", "LINKUSDT", "SOLUSDT", "XRPUSDT",
                            "DOGEUSDT", "AVAXUSDT", "DOTUSDT", "LTCUSDT", "ETCUSDT", "BCHUSDT", "TRXUSDT", "XLMUSDT",
                            "ATOMUSDT", "UNIUSDT", "FILUSDT", "NEARUSDT", "AAVEUSDT"]
    rows = []
    with PdfPages(OUT / "step_levels_all.pdf") as pdf:
        for sym in syms:
            start = "2015-06-01" if sym == "XAUUSD" else "2023-10-01"
            dd, g = green_of(sym, start)
            allv, add, st = add_steps(dd, g)
            rows.append({"sym": sym, "step_pct": round((np.exp(st) - 1) * 100, 1), "green": [fmt(x) for x in g],
                         "added": [fmt(x) for x in add]})
            fig, ax = plt.subplots(figsize=(16, 9))
            ax.plot(dd.index, dd.close, color="#222", lw=1)
            for p in g:
                ax.axhline(p, color="#2e7d32", lw=1.6)
                ax.text(dd.index[-1], p, " " + fmt(p), color="#2e7d32", va="bottom", fontsize=9)
            for p in add:
                ax.axhline(p, color="#1565c0", lw=1.6, ls="--")
                ax.text(dd.index[-1], p, " " + fmt(p), color="#1565c0", va="bottom", fontsize=9)
            ax.set_yscale("log")
            ax.yaxis.set_major_locator(LogLocator(subs=(1, 1.5, 2, 3, 4, 5, 6, 7, 8, 9)))
            ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: fmt(v)))
            ax.yaxis.set_minor_formatter(FuncFormatter(lambda v, _: ""))
            ax.grid(alpha=.25)
            ax.set_xlim(dd.index[0], dd.index[-1] + pd.Timedelta(f"{max(30, len(dd) // 12)}D"))
            ax.set_title(f"{sym} daily | green = peak/trough lines | blue dashed = added by step "
                         f"({(np.exp(st) - 1) * 100:.1f}%)", fontsize=12)
            fig.tight_layout()
            pdf.savefig(fig)
            plt.close(fig)
            print(sym, f"step {(np.exp(st) - 1) * 100:.1f}%", "green", len(g), "added", [fmt(x) for x in add])
    pd.DataFrame(rows).to_json(OUT / "step_levels_all.json", orient="records", indent=1, force_ascii=False)


if __name__ == "__main__":
    main()
