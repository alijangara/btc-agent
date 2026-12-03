"""دور سوم برچسب‌گذاری: ۳۰ کندل شکست ۴ ساعته که کاربر هیچ‌وقت ندیده (اول ۲۰۲۳+ که در دور ۲ نبود؛
اگر کم بود، از ۲۰۱۷–۲۰۲۲ به جز ۴۲ چارت دور ۱). همان قالب دور ۲ (1h + 15m، بدون علامت).
جواب مدل (node_model) قبل از برچسب‌گذاری کاربر در label3_model.json ذخیره می‌شود (امتحان واقعی).
python -m ml.label_batch3
"""
import json
from datetime import datetime, timezone

import matplotlib
matplotlib.use("Agg")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

from .breakout import atr, breakouts  # noqa: E402
from .history import btc_hourly  # noqa: E402
from .label_batch2 import page  # noqa: E402
from .learn_zones import final_leg  # noqa: E402
from .node_model import detect  # noqa: E402
from .zones_bo4h import OUT  # noqa: E402
from .zones_v6 import ohlc  # noqa: E402

N, SEED, MOVE_H_MAX = 30, 33, 32


def dedup(bo):
    keep, last = [], None
    for x in bo:
        if last is None or x["time"] - last > pd.Timedelta(hours=24):
            keep.append(x)
        last = x["time"]
    return keep


def main():
    seen = {pd.Timestamp(k["breakout_time"]) for k in json.load(open(OUT / "label2_key.json"))}
    seen |= {pd.Timestamp(k["breakout_time"]) for k in json.load(open(OUT / "bo4h_clean_key.json"))}
    h1 = btc_hourly(datetime(2017, 8, 17, tzinfo=timezone.utc), "1h")
    m15 = btc_hourly(datetime(2017, 8, 17, tzinfo=timezone.utc), "15m")
    a1, a15 = atr(h1), atr(m15)
    h4 = ohlc(h1, "4h")
    allbo = [x for x in dedup(breakouts(h4)) if x["b"] < len(h4) - 2 and x["time"] not in seen]
    new = [x for x in allbo if x["time"] >= pd.Timestamp("2023-01-01", tz="UTC")]
    old = [x for x in allbo if x["time"] < pd.Timestamp("2023-01-01", tz="UTC")]
    rng = np.random.default_rng(SEED)
    pick = new if len(new) <= N else [new[i] for i in rng.choice(len(new), N, replace=False)]
    if len(pick) < N and old:
        pick += [old[i] for i in rng.choice(len(old), min(N - len(pick), len(old)), replace=False)]
    pick = sorted(pick, key=lambda x: x["time"])
    key, model = [], []
    with PdfPages(OUT / "label3.pdf") as pdf:
        for n, x in enumerate(pick, 1):
            b, sign, bt = x["b"], x["dir"], x["time"]
            seg = slice(b - 24, b + 1)
            k = int(np.argmin(h4.low.values[seg])) if sign == 1 else int(np.argmax(h4.high.values[seg]))
            t_start = h4.index[b - 24 + k]
            t0, t1 = t_start - pd.Timedelta(hours=48), bt + pd.Timedelta(hours=8)
            d1 = h1.loc[t0:t1 - pd.Timedelta("1h")]
            d15all = m15.loc[t0:t1 - pd.Timedelta("15min")]
            st, pk = final_leg(d1, sign)
            f0 = max(d1.index[st] - pd.Timedelta(hours=6), t1 - pd.Timedelta(hours=110))
            d15 = d15all.loc[f0:]
            i1 = page(pdf, d1, 0.03, f"{n}")
            i2 = page(pdf, d15, 0.0075, f"{n}  (15m)")
            key.append({"n": n, "dir": int(sign), "breakout_time": str(bt), "level": float(x["level"]),
                        "chart_from": str(t0), "chart_to": str(t1), "m15_from": str(d15.index[0]),
                        "page_1h": i1, "page_15m": i2})
            # --- پیش‌بینی مدل، قبل از دیدن برچسب کاربر
            r = detect(d1, d15all, a1.loc[d1.index].values, a15.loc[d15all.index].values, sign)
            s2, p2 = final_leg(d1, sign, 0.2)
            move_h = int(p2 - s2)
            rec = {"n": n, "raw_trade": r["trade"], "move_h_0.2": move_h,
                   "trade": bool(r["trade"] and move_h <= MOVE_H_MAX)}
            if r["trade"]:
                ts_, ps_, te_, pe_ = r["leg"]
                rec.update({"leg": [str(ts_), float(ps_), str(te_), float(pe_)],
                            "node": {kk: (str(v) if isinstance(v, pd.Timestamp) else v) for kk, v in r["node"].items()}})
            model.append(rec)
    (OUT / "label3_key.json").write_text(json.dumps(key, indent=1))
    (OUT / "label3_model.json").write_text(json.dumps(model, indent=1, default=float))
    print(f"unseen breakouts: 2023+ {len(new)}, 2017-22 {len(old)}; picked {len(pick)} "
          f"({sum(x['time'].year >= 2023 for x in pick)} from 2023+). model says TRADE on {sum(m['trade'] for m in model)}")


if __name__ == "__main__":
    main()
