"""حساسیت نتیجه به هر متغیر (یکی‌یکی از حالت پایه). python -m ml.bt_sweep <i>/<n>"""
import json
import sys

import pandas as pd

from . import bt_strategy as B
from . import bt_zones_all as Z
from .daily_nodes import OUT

COINS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "ADAUSDT", "LINKUSDT", "SOLUSDT", "XRPUSDT",
         "DOGEUSDT", "AVAXUSDT", "DOTUSDT"]
SETTINGS = [("base", {}),
            ("conf 0.5 ATR1h", {"Z.CONF_ATR": 0.5}), ("conf 2 ATR1h", {"Z.CONF_ATR": 2.0}),
            ("trend lookback 12h", {"Z.TREND_LB": 12}), ("trend lookback 48h", {"Z.TREND_LB": 48}),
            ("no trend filter", {"Z.TREND": "none"}),
            ("min room 0.5R", {"Z.MIN_ROOM": 0.5}), ("min room 1.5R", {"Z.MIN_ROOM": 1.5}),
            ("min room 2R", {"Z.MIN_ROOM": 2.0}),
            ("expiry 24h", {"Z.EXPIRY_H": 24}), ("expiry 72h", {"Z.EXPIRY_H": 72}),
            ("expiry 7d", {"Z.EXPIRY_H": 168}),
            ("partial at 1.5R", {"B.PART_R": 1.5}), ("no partial", {"B.PART_FRAC": 0.0}),
            ("stop to entry+0 at 1R", {"B.BE_R": 0.0}), ("trail 0.5R", {"B.TRAIL_R": 0.5}),
            ("trail 1R", {"B.TRAIL_R": 1.0}),
            ("line min 2 touches", {"Z.MT": 2}), ("line min 4 touches", {"Z.MT": 4}),
            ("pivot 12h", {"Z.N": 12}), ("pivot 48h", {"Z.N": 48}),
            ("band 6 ATR5m", {"Z.BAND_K": 6.0}), ("band 10 ATR5m", {"Z.BAND_K": 10.0})]
BASE = {"Z.CONF_ATR": 1.0, "Z.TREND_LB": 24, "Z.TREND": "h1_108", "Z.MIN_ROOM": 1.0, "Z.EXPIRY_H": None,
        "B.PART_R": 1.0, "B.PART_FRAC": 0.5, "B.BE_R": 0.3, "B.TRAIL_R": 0.7, "Z.MT": 3, "Z.N": 24,
        "Z.BAND_K": 8.0}


def setp(k, v):
    mod, name = k.split(".")
    setattr({"Z": Z, "B": B}[mod], name, v)


def main():
    i, n = [int(x) for x in sys.argv[1].split("/")]
    for name, ch in SETTINGS[i::n]:
        for k, v in {**BASE, **ch}.items():
            setp(k, v)
        dfs = [Z.run_coin(c)[0] for c in COINS]
        df = pd.concat(dfs, ignore_index=True)
        df["setting"] = name
        df.to_csv(OUT / "band_sweep" / f"var_{name.replace(' ', '_')}.csv", index=False)
        x = df[df.r.notna()]
        print(json.dumps({"setting": name, "n": len(x), "R": round(x.r.sum(), 1), "avg": round(x.r.mean(), 3)}),
              flush=True)


if __name__ == "__main__":
    main()
