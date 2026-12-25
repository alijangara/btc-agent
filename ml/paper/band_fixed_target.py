"""Read-only: smaller band, but the whole trade closes at the ORIGINAL target 1 price; stop at the far edge, never moved."""
import numpy as np
import pandas as pd

import ml.paper.live as L
from ml.bt_strategy import FEE_LIM, FEE_STOP
from ml.paper.band_sweep import KEEP


def one(m, s, E, S, T):
    hit = np.flatnonzero((m.low.values <= E * 0.9998) if s == 1 else (m.high.values >= E * 1.0002))
    if not len(hit):
        return "none", 0.0, None
    i, R = int(hit[0]), abs(E - S)
    fav, adv = (m.high.values, m.low.values) if s == 1 else (-m.low.values, -m.high.values)
    st = np.flatnonzero(adv[i:] <= s * S)
    tg = np.flatnonzero(fav[i + 1:] >= s * T)
    a, b = (st[0] if len(st) else 10**9), (tg[0] + 1 if len(tg) else 10**9)
    if a == b == 10**9:
        return "open", s * (m.close.values[-1] - E) / R, None
    if a <= b:
        return "STOP", -1 - E / R * (FEE_LIM + FEE_STOP), m.index[i + a]
    return "TARGET", s * (T - E) / R - 2 * E / R * FEE_LIM, m.index[i + b]


def main():
    t = pd.read_csv("data/paper/trades.csv").sort_values("fill_t")
    t = t[(t.status != "open")]
    t = t[pd.to_datetime(t.exit_t, utc=True) < KEEP]
    data, lim = [], {}
    for x in t.itertuples():
        s, line, b = int(x.dir), float(x.line), abs(x.E - x.S) / 2
        m = L._fetch(x.base_sym, "1m", pd.Timestamp(x.conf_t) + pd.Timedelta("1h"))
        f_ = lambda f: one(m, s, line + s * b * f, line - s * b * f, float(x.T1))  # noqa: E731,B023
        res = {round(f, 2): f_(round(f, 2)) for f in np.arange(1.0, 0.195, -0.01)}
        k = "WIN" if x.r1 > 0 else "LOSS"
        low = None
        for f, r in res.items():
            if r[0] != "TARGET":
                break
            low = f
        works = [f for f, r in res.items() if r[0] == "TARGET"]
        nxt = res.get(round(low - 0.01, 2), ("-",))[0] if low else "-"
        name = f"{x.base_sym}{'+' if s == 1 else '-'}"
        print(f"RES {k} {name} real {x.r1:+.2f} smallest {low} then {nxt} works {len(works)} {min(works) if works else None}-{max(works) if works else None} R at smallest {res[low][1] if low else np.nan:+.2f}")
        data.append((k, name, res))
        if k == "WIN" and x.base_sym != "TRBUSDT":
            lim[name] = low
    v = [z for z in lim.values() if z]
    avg = float(np.mean(v))
    print(f"RES AVERAGE smallest of {len(v)}: {avg:.3f} median {np.median(v):.3f} max {max(v)}")
    for f in sorted({1.0, .9, .85, .8, .75, .7, .65, .6, .55, .5, .45, .4, round(avg, 2), max(v)}, reverse=True):
        for k in ("WIN", "LOSS"):
            q = [(n, r[f]) for kk, n, r in data if kk == k and n != "TRBUSDT+"]
            print(f"RES f {f} {k} target {sum(r[0] == 'TARGET' for _, r in q)} stop {sum(r[0] == 'STOP' for _, r in q)} none {sum(r[0] == 'none' for _, r in q)} open {sum(r[0] == 'open' for _, r in q)} "
                  f"total {sum(r[1] for _, r in q):+.2f} | " + " ".join(f"{n}:{r[0]}{r[1]:+.2f}" for n, r in q))


if __name__ == "__main__":
    main()
