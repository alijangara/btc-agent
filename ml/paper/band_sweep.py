"""Read-only: how small could the band have been for the first closed trades? Same signals, 1m candles."""
import numpy as np
import pandas as pd

import ml.paper.live as L
from ml.paper.half_test import sim

KEEP = pd.Timestamp("2026-12-25T11:30Z")  # trades closed before the question


def main():
    t = pd.read_csv("data/paper/trades.csv").sort_values("fill_t")
    t = t[(t.status != "open")]
    t = t[pd.to_datetime(t.exit_t, utc=True) < KEEP]
    F = [round(1 - 0.05 * i, 2) for i in range(15)]
    tab = {}
    for x in t.itertuples():
        s, line, b = int(x.dir), float(x.line), abs(x.E - x.S) / 2
        m = L._fetch(x.base_sym, "1m", pd.Timestamp(x.conf_t) + pd.Timedelta("1h"))
        row, fine = [], []
        for f in F + [round(1 - 0.01 * i, 2) for i in range(71)]:
            E, S = line + s * b * f, line - s * b * f
            hit = np.flatnonzero((m.low.values <= E * 0.9998) if s == 1 else (m.high.values >= E * 1.0002))
            r = None if not len(hit) else sim(m, s, E, S, int(hit[0]))
            v = "none" if r is None else ("T1" if r[3] else r[0]), 0.0 if r is None else r[2]
            (row if len(row) < len(F) else fine).append((f, *v))
        k = "WIN" if x.r1 > 0 else "LOSS"
        tab[(k, x.base_sym, s, x.fill_t)] = row
        ok = [f for f, a, _ in fine if a == "T1"]
        low = 1.0
        for f, a, _ in fine:
            if a != "T1":
                break
            low = f
        print(f"RES {k} {x.base_sym} {s} real {x.r1:+.2f} | unbroken down to {low} | works at {min(ok) if ok else None}..{max(ok) if ok else None} n{len(ok)} | "
              + " ".join(f"{f}:{a}{v:+.2f}" for f, a, v in row), flush=True)
    for k in ("WIN", "LOSS"):
        rows = [v for q, v in tab.items() if q[0] == k]
        for i, f in enumerate(F):
            c = [r[i][1] for r in rows]
            print(f"RES SUM {k} {f} T1 {c.count('T1')} stop {c.count('STOP')} none {c.count('none')} open {c.count('still open')} total {sum(r[i][2] for r in rows):+.2f}")


if __name__ == "__main__":
    main()
