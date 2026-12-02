"""قانون یادگرفته‌شده از برچسب‌های کاربر: «برخورد اول» = اولین پیوت 1h (k=3) بعد از شکست که عمق پولبکش
≥ ۳۰٪ کل حرکت باشد. معامله معتبر است اگر ورود قبل از تأیید این پیوت باشد (یعنی خود همین پولبک به ناحیه رسیده).
روی ناحیه‌های کاربر و گره‌های کد (۴۲ چارت ≤۲۰۲۲).
python -m ml.apply_pivot30
"""
import json
from datetime import timedelta

import pandas as pd

from .fit_pivot_rule import pivots
from .history import btc_hourly
from .zones_bo4h import OUT

K_, FR = 3, 0.30


def first_deep_pivot_confirm(h1, bt, sign, start):
    for t, j, dep in pivots(h1, K_, bt, sign):
        seg = (h1.high if sign == 1 else h1.low).loc[bt:t]
        top = seg.max() if sign == 1 else seg.min()
        if dep / max(abs(top - start), 1e-9) >= FR:
            return h1.index[j + K_] + pd.Timedelta("1h")
    return pd.Timestamp.max.tz_localize("UTC")


def main():
    U = pd.read_csv(OUT / "bo4h_user_zones_sim.csv", parse_dates=["breakout_time", "fill_time"])
    C = pd.read_csv(OUT / "bo4h_sel_trades.csv", parse_dates=["breakout_time", "fill_time"])
    h1 = btc_hourly((C.breakout_time.min() - timedelta(days=2)).to_pydatetime(), "1h")
    conf = {i + 1: first_deep_pivot_confirm(h1, r.breakout_time, r.dir, r.start_px) for i, r in C.iterrows()}
    C["n"] = range(1, len(C) + 1)
    C["valid"] = [r.fill_time < conf[r.n] for _, r in C.iterrows()]
    U = U[U.fill_time.notna()].copy()
    U["valid"] = [r.fill_time < conf[r.n] for _, r in U.iterrows()]
    L = [f"# First-touch rule learned from your labels (1h pivot, k={K_}, pullback >= {FR:.0%} of the move)", ""]
    for name, d in (("your zones", U), ("code nodes", C)):
        for lab, g in (("all filled", d), ("FIRST TOUCH (valid)", d[d.valid]), ("not first touch", d[~d.valid])):
            L.append(f"- {name}, {lab}: n={len(g)}, total {g.r.sum():+.2f}R, avg {g.r.mean():+.2f}R, "
                     f"wins {(g.r > 0).mean() * 100:.0f}%  charts {sorted(g.n.tolist())}")
        L.append("")
    md = "\n".join(L)
    (OUT / "pivot_fit_apply.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
