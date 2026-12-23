"""Data for the study 'does the news/brief score relate to the trades?' (read-only). Prints gzip+base64 JSON."""
import argparse
import base64
import gzip
import json
import subprocess
from pathlib import Path

import pandas as pd

import ml.paper.live as L

L.SWITCH = None  # study of the rules before 23 Dec 2026
from ml import history as HI

DUMP = {}


def main():
    out = {}
    subprocess.run(["gh", "run", "download", "51074078321", "-D", "/tmp/brief22"], check=False)
    for f in Path("/tmp/brief22").rglob("last_*"):
        out["b22_" + f.name] = f.read_text()
    for n, fn in (("macro", HI.yahoo_daily), ("fng", HI.fear_greed), ("funding", HI.hl_funding)):
        try:
            d = fn()
            if n == "funding":
                d = d.rolling(24, min_periods=12).mean().iloc[::6] * 24 * 365 * 100
            d = d[d.index >= "2020-06-01"].reset_index()
            d.columns = ["t", *d.columns[1:]]
            d["t"] = d.t.astype(str)
            out[n] = json.loads(d.to_json(orient="split"))
        except Exception as e:
            print("source failed", n, e)
    b = HI.btc_hourly(pd.Timestamp("2026-11-01", tz="UTC").to_pydatetime())
    out["btc"] = [[str(i), *map(float, v)] for i, v in zip(b.index, b[["open", "high", "low", "close"]].values)]
    L.chart = L.send = lambda *a, **k: None
    L.write_app_data = lambda now, r, t, *a: DUMP.update(r=r, t=t)
    start = pd.Timestamp("2026-11-30T14:00Z")
    L.GO_LIVE, L.RN.SIG_START, L.MAX_OPEN = start, start - pd.Timedelta("1h"), 10**6
    L.OUT = Path("/tmp/ns")
    L.OUT.mkdir(parents=True, exist_ok=True)
    for f in Path("data/paper").glob("universe_*.csv"):
        import shutil
        shutil.copy(f, L.OUT)
    L.cycle(argparse.Namespace(syms="", workers=4))
    t = DUMP["t"]
    keep = [c for c in ("key", "base_sym", "dir", "line", "break_t", "conf_t", "fill_t", "E", "S", "T", "trend", "room_R",
                        "status", "exit_t", "r1", "r_open") if c in t]
    out["trades"] = json.loads(t[keep].to_json(orient="records", date_format="iso"))
    print("trades", len(t), t.status.value_counts().to_dict(), {k: len(v) for k, v in out.items()})
    s = base64.b64encode(gzip.compress(json.dumps(out).encode())).decode()
    for i in range(0, len(s), 4000):
        print(f"B64,{i // 4000},{s[i:i + 4000]}")
    print("B64END", len(s))


if __name__ == "__main__":
    main()
