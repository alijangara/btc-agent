"""دستهٔ سولانا: ۳۰ کندل شکست ۴ ساعته SOLUSDT (از ۲۰۲۰-۰۸) با جواب کامل مدل روی چارت.
مدل (learn4):
  لگ/گره: اگر پایهٔ تراکم 1h (≥۸ کندل، پهنا ≤ ۲ ATR) شامل open کندل شکست هست → لگ از کف/سقف ۲۴ ساعت قبل از
          پایه، گره = پایه؛ وگرنه لگ = ضربهٔ شکست (کف/سقف ۱۲ ساعت قبل) و گره = تراکم 15m وسط لگ.
  تصمیم: NO-FAST اگر بدنهٔ کندل شکست > ۴٫۹۵ ATR(4h) یا بزرگ‌ترین کندل 1h > ۰٫۴۹ لگ؛
         NO-SLOW اگر روند ۴۸ ساعت قبل از لگ > ۵٫۰۶ ATR(1h)؛ وگرنه TRADE.
python -m ml.sol_batch
"""
import json
from datetime import datetime, timezone

import matplotlib
matplotlib.use("Agg")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

from .breakout import atr, breakouts  # noqa: E402
from .eth_batch import page  # noqa: E402
from .history import btc_hourly  # noqa: E402
from .label_batch3 import dedup  # noqa: E402
from .learn3 import anchored_leg  # noqa: E402
from .learn4 import base_box, base_leg  # noqa: E402
from .learn_zones import candidates  # noqa: E402
from .zones_bo4h import OUT  # noqa: E402
from .zones_v6 import ohlc  # noqa: E402

SYM, N, SEED = "SOLUSDT", 30, 11
FAST_BODY, FAST_SPIKE, SLOW_PRE = 4.95, 0.49, 5.06


def model(d1, a1v, d15, a15v, h4, a4, sign, bt):
    b = base_box(d1, a1v, bt, 2.0, 8)
    if b is not None:
        st, pk = base_leg(d1, sign, b, 24)
        node = {"lo": b["lo"], "hi": b["hi"], "t_from": d1.index[b["s"]], "t_to": d1.index[b["e"]] + pd.Timedelta("1h"),
                "how": "base"}
    else:
        st, pk = anchored_leg(d1, sign, bt, 12)
        p_s = d1.low.iloc[st] if sign == 1 else d1.high.iloc[st]
        p_e = d1.high.iloc[pk] if sign == 1 else d1.low.iloc[pk]
        seg = d15.loc[d1.index[st]: d1.index[pk] + pd.Timedelta("45min")]
        aa = a15v[d15.index.get_indexer(seg.index)]
        pool = [x for x in candidates(seg, aa, 3.0, False) if x["L"] >= 4 and
                0.3 <= ((x["lo"] + x["hi"]) / 2 - p_s) / (p_e - p_s) <= 0.7]
        if pool:
            x = max(pool, key=lambda x: x["L"])
            node = {"lo": x["lo"], "hi": x["hi"], "t_from": seg.index[x["s"]],
                    "t_to": seg.index[x["e"]] + pd.Timedelta("15min"), "how": "15m box"}
        else:
            lo, hi = sorted([p_s + 0.25 * (p_e - p_s), p_s + 0.6 * (p_e - p_s)])
            node = {"lo": lo, "hi": hi, "t_from": d1.index[st], "t_to": d1.index[pk], "how": "band"}
    p_s = d1.low.iloc[st] if sign == 1 else d1.high.iloc[st]
    p_e = d1.high.iloc[pk] if sign == 1 else d1.low.iloc[pk]
    # تصمیم (ویژگی‌ها روی ضربهٔ شکست، مثل learn4)
    s2, k2 = anchored_leg(d1, sign, bt, 12)
    size = abs((d1.high.iloc[k2] - d1.low.iloc[s2]) if sign == 1 else (d1.high.iloc[s2] - d1.low.iloc[k2]))
    seg = d1.iloc[s2:k2 + 1]
    spike = (seg.close - seg.open).abs().max() / size if size else 0
    b4 = h4.loc[bt]
    body4 = abs(b4.close - b4.open) / a4.asof(bt - pd.Timedelta("4h"))
    pre = d1.iloc[max(0, s2 - 48):s2 + 1]
    pre_trend = sign * (pre.close.iloc[-1] - pre.close.iloc[0]) / a1v[s2] if len(pre) > 1 else 0
    if body4 > FAST_BODY or spike > FAST_SPIKE:
        dec = "NO - FAST"
    elif pre_trend > SLOW_PRE:
        dec = "NO - SLOW"
    else:
        dec = "TRADE"
    feats = {"body4_atr": round(float(body4), 2), "spike": round(float(spike), 2), "pre_trend": round(float(pre_trend), 2)}
    return (d1.index[st], p_s, d1.index[pk], p_e), node, dec, feats


def main():
    start = datetime(2020, 8, 1, tzinfo=timezone.utc)
    h1 = btc_hourly(start, "1h", SYM)
    m15 = btc_hourly(start, "15m", SYM)
    a1, a15 = atr(h1), atr(m15)
    h4 = ohlc(h1, "4h")
    a4 = atr(h4)
    bo = [x for x in dedup(breakouts(h4)) if x["b"] < len(h4) - 2 and x["b"] > 60]
    rng = np.random.default_rng(SEED)
    pick = sorted([bo[i] for i in rng.choice(len(bo), min(N, len(bo)), replace=False)], key=lambda x: x["time"])
    key = []
    with PdfPages(OUT / "sol1.pdf") as pdf:
        for n, x in enumerate(pick, 1):
            b, sign, bt = x["b"], x["dir"], x["time"]
            seg = slice(b - 24, b + 1)
            k = int(np.argmin(h4.low.values[seg])) if sign == 1 else int(np.argmax(h4.high.values[seg]))
            t0, t1 = h4.index[b - 24 + k] - pd.Timedelta(hours=48), bt + pd.Timedelta(hours=8)
            d1 = h1.loc[t0:t1 - pd.Timedelta("1h")]
            d15all = m15.loc[t0:t1 - pd.Timedelta("15min")]
            leg, node, dec, feats = model(d1, a1.loc[d1.index].values, d15all, a15.loc[d15all.index].values, h4, a4, sign, bt)
            d15 = d15all.loc[max(min(leg[0], node["t_from"]) - pd.Timedelta(hours=12), t1 - pd.Timedelta(hours=110)):]
            i1 = page(pdf, d1, 0.03, f"S{n}     model: {dec}", leg=leg)
            i2 = page(pdf, d15, 0.0075, f"S{n}  (15m)", leg=leg, node=node)
            key.append({"n": n, "symbol": SYM, "dir": int(sign), "breakout_time": str(bt), "chart_from": str(t0),
                        "chart_to": str(t1), "model_leg": [str(leg[0]), float(leg[1]), str(leg[2]), float(leg[3])],
                        "model_node": {k_: (str(v) if isinstance(v, pd.Timestamp) else v) for k_, v in node.items()},
                        "model_decision": dec, "features": feats, "page_1h": i1, "page_15m": i2})
    (OUT / "sol1_key.json").write_text(json.dumps(key, indent=1, default=float))
    from collections import Counter
    print("SOL 4h breakouts (dedup):", len(bo), "picked", len(pick), Counter(k["model_decision"] for k in key),
          Counter(k["model_node"]["how"] for k in key))


if __name__ == "__main__":
    main()
