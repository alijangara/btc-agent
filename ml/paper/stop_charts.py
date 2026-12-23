"""Data for 1h charts comparing the 2xATR and 1xATR band on the paper account's closed trades (read-only).
Prints one gzip+base64 JSON to the log in chunks."""
import argparse
import base64
import gzip
import json
import shutil
from pathlib import Path

import pandas as pd

import ml.paper.live as L

L.SWITCH = None  # study of the rules before 23 Dec 2026

DUMP = {}
C = ["key", "base_sym", "line", "dir", "break_t", "conf_t", "fill_t", "E", "S", "T", "status", "exit_t", "partial_t",
     "exit_px", "r1", "r_open", "band"]


def main():
    L.chart = L.send = lambda *a, **k: None
    L.write_app_data = lambda now, r, trades, *a: DUMP.update(r=r, t=trades)
    out = {}
    start = L.RN.SIG_START
    for name, k, back in (("atr2", 8, 0), ("atr1", 4, 0), ("atr1_early", 4, 12)):
        L.EN.BAND_K, L.MAX_OPEN = float(k), (20 if k == 8 else 10**6)
        L.RN.SIG_START = start - pd.Timedelta(days=back)
        L.OUT = Path("/tmp/sc") / name
        L.OUT.mkdir(parents=True, exist_ok=True)
        for f in Path("data/paper").glob("universe_*.csv"):
            shutil.copy(f, L.OUT)
        L.cycle(argparse.Namespace(syms="", workers=4))
        L.update_cache = lambda s, sy: (pd.read_parquet(L.CACHE / f"{s}_5m.parquet"),
                                        pd.read_parquet(L.CACHE / f"{s}_1h.parquet"))
        r = DUMP["r"].drop(columns=[c for c in ("r1", "r_open") if c in DUMP["r"]])
        r = r.merge(DUMP["t"][["key", "r1", "r_open"]], on="key", how="left")
        out[name] = json.loads(r[[c for c in C if c in r]].to_json(orient="records", date_format="iso"))
    syms = sorted({x["base_sym"] for x in out["atr2"] if x["status"] in L.DONE})
    a = pd.Timestamp("2026-12-13", tz="UTC")
    out["bars"] = {}
    for s in syms:
        h = pd.read_parquet(L.CACHE / f"{s}_1h.parquet")
        h = h[h.index >= a]
        out["bars"][s] = [[int(i.timestamp()), *map(float, v)] for i, v in
                          zip(h.index, h[["open", "high", "low", "close"]].values)]
    b = base64.b64encode(gzip.compress(json.dumps(out).encode())).decode()
    for i in range(0, len(b), 4000):
        print(f"B64,{i // 4000},{b[i:i + 4000]}")
    print("B64END", len(b))


if __name__ == "__main__":
    main()
