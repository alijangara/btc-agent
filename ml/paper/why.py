"""Read-only: why is there (no) signal on one coin? Recent breakouts on every red line, with the crypto agent's rules."""
import os

import numpy as np
import pandas as pd

import ml.paper.live as L
from ml.v3 import data as D
from ml.v3 import engine as EN


def main():
    sym = os.environ.get("SYM") or "PYTHUSDT"
    sy = pd.read_csv(D.OUTD / "symbols.csv").set_index("sym")
    seen, b0 = [], EN.breakouts

    def bk(C, H, Lo, p, b5, a1h, k0, send):
        r = b0(C, H, Lo, p, b5, a1h, k0, send)
        if EN.CONF_STEP:
            seen.append((p, r, b5[send], a1h[send], send, b5, a1h))
        return r
    EN.breakouts = bk
    st, s0 = [], EN.step_of

    def step(pr):
        st.append(s0(pr))
        return st[-1]
    EN.step_of = step
    _, recs, _ = L.work((sym, [pd.Timestamp.now(tz="UTC").strftime("%Y-%m")], sy, set()))
    m5, hc = L.update_cache(sym, sy)
    px, v = float(m5.close.iloc[-1]), st[-1] if st else np.nan
    C = hc.close.values
    print("RES", sym, "now", m5.index[-1], px, "step %", round(v * 100, 2))
    for p, r, b, a, send, b5, a1h in sorted(seen, key=lambda z: z[0]):
        if abs(p / px - 1) > .09:
            continue
        print(f"RES line {p:.6g} band now {b:.3g} atr1h {a:.3g} up edge {p + b:.6g} down edge {p - b:.6g} up goal {max(p * (1 + v), p + b + a):.6g} down goal {min(p / (1 + v), p - b - a):.6g}")
        for k, s in r[-3:]:
            w = m5[m5.index >= hc.index[k] + pd.Timedelta("1h")]
            print(f"RES    breakout {'up' if s == 1 else 'down'} {hc.index[k]} close {C[k]:.6g} entry {p + s * b5[k]:.6g} goal {max(p * (1 + v), p + b5[k] + a1h[k]) if s == 1 else min(p / (1 + v), p - b5[k] - a1h[k]):.6g} since: high {w.high.max():.6g} low {w.low.min():.6g}")
        g = np.where(C > p + b5[:len(C)], 1, np.where(C < p - b5[:len(C)], -1, 0))[-96:]
        print("RES    last 96h side of closes:", "".join({1: "+", 0: ".", -1: "-"}[int(x)] for x in g))
    for x in recs:
        if pd.Timestamp(x["break_t"]) > hc.index[-1] - pd.Timedelta("6D"):
            print("RES signal", {k: str(x.get(k)) for k in ("line", "dir", "break_t", "conf_t", "E", "S", "status", "used_t", "fill_t", "exit_t")})
    print(hc.tail(16).to_string())
    import json
    op = m5[m5.index >= hc.index[-1] + pd.Timedelta("1h")]
    h = pd.concat([hc, op.resample("1h").agg(L.AGG).dropna()]) if len(op) else hc
    print("BARS " + json.dumps([[int(t.timestamp()), *(float(f"{q:.7g}") for q in r)] for t, r in zip(h.tail(360).index, h.tail(360)[["open", "high", "low", "close"]].values)], separators=(",", ":")))


if __name__ == "__main__":
    main()
