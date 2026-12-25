"""Read-only: the closed trades of the account again with the purple band halved once more (same signals), on 1m candles."""
import numpy as np
import pandas as pd

import ml.paper.live as L
from ml.bt_strategy import FEE_LIM, FEE_STOP


def sim(m, s, E, S, i0):
    """Entry at bar i0; target 1 = 1R (half off), stop to +0.3R, trail 0.7R. Within a 1m bar the stop counts first."""
    R = abs(E - S)
    fav, adv = (m.high.values, m.low.values) if s == 1 else (-m.low.values, -m.high.values)
    op = s * m.open.values
    e, stop, half, best, mae, mfe = s * E, s * S, False, 0.0, 0.0, 0.0
    c = E / R
    for i in range(i0, len(m)):
        mae = min(mae, (adv[i] - e) / R)
        if adv[i] <= stop and not (i == i0 and half):
            px = min(stop, op[i]) if i > i0 else stop
            g = (px - e) / R
            r = 0.5 + 0.5 * g - c * (1.5 * FEE_LIM + 0.5 * FEE_STOP) if half else g - c * (FEE_LIM + FEE_STOP)
            return ("trail" if half else "STOP"), m.index[i], r, half, mfe
        if i > i0:
            mfe = max(mfe, (fav[i] - e) / R)
            if not half and fav[i] >= e + R:
                half, best, stop = True, fav[i], e + 0.3 * R
            if half:
                best = max(best, fav[i])
                stop = max(stop, best - 0.7 * R)
    g = (s * m.close.values[-1] - e) / R
    return "still open", m.index[-1], (0.5 + 0.5 * g if half else g), half, mfe


def main():
    t = pd.read_csv("data/paper/trades.csv").sort_values("fill_t")
    t = t[t.status != "open"]
    tot = {}
    for x in t.itertuples():
        s, line, b = int(x.dir), float(x.line), abs(x.E - x.S) / 2
        conf = pd.Timestamp(x.conf_t) + pd.Timedelta("1h")
        m = L._fetch(x.base_sym, "1m", conf)
        h = L._fetch(x.base_sym, "1h", pd.Timestamp(x.break_t) - pd.Timedelta("3D"))
        c = h.close.shift()
        a = pd.concat([h.high - h.low, (h.high - c).abs(), (h.low - c).abs()], axis=1).max(axis=1).rolling(14).mean()[pd.Timestamp(x.break_t)]
        i_old = int(m.index.searchsorted(pd.Timestamp(x.fill_t)))
        res0 = None
        E0 = float(x.E)
        w = np.flatnonzero((m.low.values <= E0 * 0.9998) if s == 1 else (m.high.values >= E0 * 1.0002))
        w = w[w >= i_old]
        if len(w):
            res0 = sim(m, s, E0, float(x.S), int(w[0]))
        E, S = line + s * b / 2, line - s * b / 2
        hit = np.flatnonzero((m.low.values <= E * 0.9998) if s == 1 else (m.high.values >= E * 1.0002))
        kind = "WIN " if x.r1 > 0 else "LOSS"
        head = f"RES {kind} {x.base_sym} {'buy' if s == 1 else 'sell'} real {x.r1:+.2f} check {res0[2] if res0 else np.nan:+.2f} | E {E0:.6g}->{E:.6g} S {x.S:.6g}->{S:.6g} stop {2 * b / E0 * 100:.2f}%->{b / E * 100:.2f}%"
        upto = m.iloc[i_old:]
        deep = float(upto.low.min() if s == 1 else upto.high.max())
        if not len(hit):
            miss = abs(deep / E - 1) * 100
            print(head, f"| NOT FILLED closest {deep:.6g} ({miss:.2f}% away)", flush=True)
            tot.setdefault(kind, []).append(0.0)
            continue
        i = int(hit[0])
        z = s * E + 0.5 * a
        fav, adv = (m.high.values, m.low.values) if s == 1 else (-m.low.values, -m.high.values)
        near = np.flatnonzero(adv[:i] <= z)
        near = near[near >= 0]
        turned = len(near) and (fav[near[0] + 1: i] >= z + a).any()
        r = sim(m, s, E, S, i)
        tf = m.index[i]
        tot.setdefault(kind, []).append(r[2])
        print(head, f"| FILLED {tf:%d %b %H:%M} (+{(tf - pd.Timestamp(x.fill_t)).total_seconds() / 60:.0f} min) {r[0]} {r[1]:%d %b %H:%M} R {r[2]:+.2f} "
              f"target1 {r[3]} best {r[4]:.2f}R | second-return rule would cancel: {bool(turned)} | holiday {tf >= pd.Timestamp('2026-12-25', tz='UTC')}", flush=True)
    for k, v in tot.items():
        print("RES TOTAL", k, len(v), f"{sum(v):+.2f}R")


if __name__ == "__main__":
    main()
