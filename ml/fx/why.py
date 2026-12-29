"""Read-only: why is there (no) signal on one instrument? Breakouts of the last days on every red line, step, distance."""
import os

import pandas as pd

import ml.fx.agent as A
from ml.fx.oanda import Client


def main():
    sym = os.environ.get("SYM", "EURUSD")
    A.update_data(Client(), sym)
    ev, steps, b0, s0 = [], [], A.EN.breakouts, A.EN.step_of

    def bk(C, H, L, p, b5, a1h, k0, send):
        r = b0(C, H, L, p, b5, a1h, k0, send)
        ev.extend((p, k, s, b5[k], a1h[k], send) for k, s in r if k > send - 60)
        return r

    def st(pr):
        v = s0(pr)
        steps.append(v)
        return v
    A.EN.breakouts, A.EN.step_of = bk, st
    recs, h, m5 = A.analyse(sym, True, True)
    print("RES now", m5.index[-1], m5.close.iloc[-1], "steps", sorted({round(v, 7) for v in steps[-5:]}))
    syn = {x["p"]: x for x in A.RN.LAST_SYN}
    print("RES step lines", [(round(q, 5), str(h.index[x["act"]])[:16]) for q, x in sorted(syn.items()) if x["ret"] is None and abs(q / m5.close.iloc[-1] - 1) < .05])
    for p, k, s, b, a, send in sorted(set(ev)):
        w = h.iloc[k + 1:]
        x = (w.low.min() if s == -1 else w.high.max()) if len(w) else None
        v = steps[-1]
        print(f"RES {'STEP' if p in syn else 'red'} line {p:.6f} dir {s} break {h.index[k]} close {h.close.iloc[k]:.5f} edge {p + s * b:.6f} atr1h {a:.6f} goal step {p * (1 + A.CONF_FRAC * v) if s == 1 else p / (1 + A.CONF_FRAC * v):.6f} goal atr {p + s * (b + a):.6f} furthest {x} last complete {h.index[send]}")
    for x in recs:
        if pd.Timestamp(x["break_t"]) > h.index[-1] - pd.Timedelta("4D"):
            print("RES signal", {k: str(x.get(k)) for k in ("line", "dir", "break_t", "conf_t", "E", "S", "step", "status", "used_t", "fill_t")})
    print(h.tail(8).to_string())


if __name__ == "__main__":
    main()
