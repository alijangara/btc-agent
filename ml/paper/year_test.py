"""Read-only backtest agreed on 31 Dec 2026, fixed before it was run: 53 coins, entries 1 Dec 2025 - 30 Nov 2026 14:00 UTC (the month
after that produced the idea). Red lines within 0.1 step of a dashed blue line (1/3, 2/3 of the green zone as it was before the
entry). Current method against band 60% + full close at today's target 1 price; with and without the two conditions (BTC 4h <= 0.5%
in our direction, entry outside the 1h cloud). Pass: average after fees > 0, better than the other red lines, most quarters > 0."""
import os
import traceback
from concurrent.futures import ProcessPoolExecutor

os.environ["PAPER_CACHE"] = "/tmp/year_cache"
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import ml.paper.live as L  # noqa: E402
from ml.paper.exit_test import ichi, variants  # noqa: E402

EN, RN = L.EN, L.RN
_p = os.environ.get("SYM", "")  # "2023-12-01:2025-12-01" = another period (first day : day after the last)
GO, END = (pd.Timestamp(v, tz="UTC") for v in (_p.split(":") if ":" in _p else ("2025-12-01", "2100-01-01")))
L.NO_TRADE_DAYS = set(L.NO_TRADE_DAYS) | {f"{y}-{d}" for y in range(2023, 2027) for d in ("12-25", "12-26", "01-01")} - {"2026-12-26"}


def setup():
    L.GO_LIVE, L.M5_FROM, RN.SIG_START = GO, GO - pd.Timedelta("45D"), GO - pd.Timedelta("1h")
    EN.USE_TREND = EN.USE_ROOM = EN.USE_TARGET = False
    EN.BAND_K, EN.ONCE, EN.EST, EN.EST_H, EN.EST_ATR, EN.CONF_STEP = 4.0, "dir", True, 12, 2.0, True
    EN.NEAR_WICK, EN.NEAR_LIM, EN.ZONE, EN.ZONE_AGE, EN.CONF_LOOSE = True, True, True, 730, "line"


def load(sym, sy=None):
    """Bars up to 40 days after END (so that the last trades can finish)."""
    f1, f5 = (L.CACHE / f"{sym}_{x}.parquet" for x in ("1h", "5m"))
    if not f1.exists():
        m5, h = L.update_cache(sym, sy)
        stop = END + pd.Timedelta("40D")
        m5, h = m5[m5.index < stop], h[h.index < stop]
        m5.to_parquet(f5)
        h.to_parquet(f1)
    return pd.read_parquet(f5), pd.read_parquet(f1)


def one(sym):
    try:
        setup()
        sy = pd.read_csv(L.D.OUTD / "symbols.csv").set_index("sym")
        m5, h = L.update_cache(sym, sy)
        d = h.resample("1D").agg(L.AGG).dropna().iloc[:-1]
        months = pd.period_range("2025-11", "2027-01", freq="M").strftime("%Y-%m")
        recs, sets, _, reds, dpos = RN.run_version(sym, sym, m5, h, d, True, {(m, sym) for m in months}, RN.tick_of(sym, sy, m5), EN.prep(h, m5), n_complete=len(h))
        btc = pd.read_parquet(L.CACHE / "BTCUSDT_5m.parquet").close
        out = []
        for x in recs:
            if x.get("status") not in L.DONE:
                continue
            ft, s, p = pd.Timestamp(x["fill_t"]), int(x["dir"]), float(x["line"])
            if ft.dayofweek >= 5 or f"{ft:%Y-%m-%d}" in L.NO_TRADE_DAYS:
                continue
            j = dpos[int(h.index.searchsorted(ft.floor("h"))) - 1]
            g = sorted(sets[j]) if j >= 0 else []
            lo, hi = max([v for v in g if v <= p], default=np.nan), min([v for v in g if v > p], default=np.nan)
            near = min(abs(np.log(p / (lo + (hi - lo) * f))) for f in (1 / 3, 2 / 3)) / np.log(1 + float(x["step"]))
            bi = int(btc.index.searchsorted(ft))
            v = variants(x | {"base_sym": sym}, m5)
            out.append({"sym": sym, "dir": s, "line": p, "fill": f"{ft:%Y-%m-%d %H:%M}", "stop_pct": abs(x["E"] - x["S"]) / x["E"] * 100, "near": near,
                        "pos": (p - lo) / (hi - lo), "btc4": s * (btc.values[bi - 1] / btc.values[bi - 49] - 1) * 100,
                        "cloud": ichi(m5, ft, x["E"], s, "1h")["cloud"], "cur": v["tr100"], "cur_s": v["ts100"], "b60": v["fr60"], "b60_s": v["fs60"],
                        "f60": f"{v['ft60']:%Y-%m-%d %H:%M}" if v["ft60"] is not None else ""})
        return sym, out, f"{h.index[0]:%Y-%m-%d} {m5.index[0]:%Y-%m-%d} bars {len(m5)} records {len(recs)} trades {len(out)}"
    except Exception:
        return sym, [], "FAILED " + traceback.format_exc()[-300:].replace("\n", " | ")


def main():
    setup()
    L.update_cache("BTCUSDT", None)
    head = False
    with ProcessPoolExecutor(4) as ex:
        for sym, out, note in ex.map(one, L.FIXED):
            print("RES", sym, note, flush=True)
            for r in out:
                if not head:
                    print("CSV," + ",".join(r))
                    head = True
                print("CSV," + ",".join(f"{v:.6g}" if isinstance(v, float) else str(v) for v in r.values()), flush=True)


if __name__ == "__main__":
    main()
