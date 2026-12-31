"""Read-only band test (user, 31 Dec 2026): band 100%, 80%, 62%; the whole trade closes at the target 1 PRICE of today's method,
stop fixed at the far edge; against the current method (half at target 1, rest trails). 1m candles, same signals, 1R = the same
money. Sample A: the closed trades of the account without the last 6. Sample B: the replay from 30 Nov to 23 Dec.
A smaller band means a later entry: not filled = 0R. After the entry of today's band is touched the second-return rule and the
days without new entries still apply to the order."""
import argparse
import shutil
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

import ml.paper.live as L
from ml.bt_strategy import FEE_LIM, FEE_STOP

FEES = {}
SKIP = 6
AS_OF = pd.Timestamp("2026-12-31T16:33Z")
F = (1.0, .8, .62)


def replay(frac):
    got, cap0 = {}, L.cap_open
    L.SWITCH = None
    L.chart = L.send = lambda *a, **k: None
    L.write_app_data = lambda *a, **k: None

    def cap(f):
        got["f"] = f.copy()
        return cap0(f)
    L.cap_open = cap
    s, E = pd.Timestamp("2026-11-30T14:00Z"), L.EN
    L.GO_LIVE, L.RN.SIG_START, L.CAP_FROM, E.USE_TARGET, E.ONCE = s, s - pd.Timedelta("1h"), s, False, "dir"
    E.ZONE, E.ZONE_AGE, E.CONF_STEP, E.NEAR_WICK, E.NEAR_LIM = True, 730, True, True, True
    E.BAND_K, E.EST, E.EST_H, E.EST_ATR, L.OUT = 4.0, True, 12, 2.0, Path(f"/tmp/ct{frac}")
    L.OUT.mkdir(parents=True, exist_ok=True)
    for f in Path("data/paper").glob("universe_*.csv"):
        shutil.copy(f, L.OUT)
    E.CONF_LOOSE = frac
    L.cycle(argparse.Namespace(syms="", workers=4))
    f = got["f"]
    f = f[f.status.isin(L.DONE)].copy()
    q = L.recompute(f)
    f["fut"] = q["r1"].values
    f["px"] = np.asarray(q["exit_px_v3"], float)
    f["R"] = (f.E - f.S).abs()
    f["stop"] = f.R / f.E
    f["half"] = f.half_i.notna()
    g = f.dir * (f.px - f.E) / f.R
    f["gross"] = np.where(f.half, .5 + .5 * g, g)
    for k, (m, t) in FEES.items():
        f[k] = f.gross - (m + np.where(f.half, .5 * m + .5 * t, t)) / f.stop
    f["fill_t"], f["exit_t"] = pd.to_datetime(f.fill_t, utc=True), pd.to_datetime(f.exit_t, utc=True)
    L.cap_open = cap0
    return f.sort_values(["fill_t", "key"])


def closed_day(t):
    return t.dayofweek >= 5 or f"{t:%Y-%m-%d}" in L.NO_TRADE_DAYS


def full(m, s, E, S, T, i0):
    """Everything out at price T, stop fixed. Within a 1m bar the stop counts first; a gap fills at the open."""
    R, c = abs(E - S), E / abs(E - S)
    fav, adv = (m.high.values, m.low.values) if s == 1 else (-m.low.values, -m.high.values)
    st, tg = np.flatnonzero(adv[i0:] <= s * S), np.flatnonzero(fav[i0 + 1:] >= s * T)
    a, b = (st[0] if len(st) else 10**9), (tg[0] + 1 if len(tg) else 10**9)
    if a == b == 10**9:
        return "open", s * (m.close.values[-1] - E) / R
    if a <= b:
        px = min(s * S, s * m.open.values[i0 + a]) if a else s * S
        return "stop", (px - s * E) / R - c * (FEE_LIM + FEE_STOP)
    return "target", s * (T - E) / R - 2 * c * FEE_LIM


def trail(m, s, E, S, i0):
    """Today's method."""
    R, c = abs(E - S), E / abs(E - S)
    fav, adv, op = (m.high.values, m.low.values, m.open.values) if s == 1 else (-m.low.values, -m.high.values, -m.open.values)
    e, stop, half, best = s * E, s * S, False, 0.0
    for i in range(i0, len(m)):
        if adv[i] <= stop:
            g = ((min(stop, op[i]) if i > i0 else stop) - e) / R
            return ("trail" if half else "stop"), .5 + .5 * g - c * (1.5 * FEE_LIM + .5 * FEE_STOP) if half else g - c * (FEE_LIM + FEE_STOP)
        if i > i0:
            if not half and fav[i] >= e + R:
                half, best, stop = True, fav[i], e + .3 * R
            if half:
                best = max(best, fav[i])
                stop = max(stop, best - .7 * R)
    g = (s * m.close.values[-1] - e) / R
    return "open", .5 + .5 * g if half else g


def one(x):
    try:
        s, line, b = int(x["dir"]), float(x["line"]), abs(x["E"] - x["S"]) / 2
        fill = pd.Timestamp(x["fill_t"])
        m = L._fetch(x["base_sym"], "1m", fill)
        m = m[m.index < fill + pd.Timedelta("12D")]
        h = L._fetch(x["base_sym"], "1h", pd.Timestamp(x["break_t"]) - pd.Timedelta("3D"))
        c = h.close.shift()
        a = pd.concat([h.high - h.low, (h.high - c).abs(), (h.low - c).abs()], axis=1).max(axis=1).rolling(14).mean()[pd.Timestamp(x["break_t"])]
        lo = m.low.values if s == 1 else -m.high.values
        hi = m.high.values if s == 1 else -m.low.values
        T, out = line + s * 3 * b, {}
        for f in F:
            E, S = line + s * b * f, line - s * b * f
            w = np.flatnonzero(lo <= s * E - 1e-12 - abs(E) * (0.0002 if f < 1 else 0))
            if not len(w):
                out[f] = ("none", 0.0, "none", 0.0)
                continue
            i = int(w[0])
            zone = s * E + .5 * a  # second return for the deeper entry
            near = np.flatnonzero(lo[:i] <= zone)
            if f < 1 and (len(near) and (hi[near[0] + 1:i] >= zone + a).any() or closed_day(m.index[i])):
                out[f] = ("none", 0.0, "none", 0.0)
                continue
            out[f] = full(m, s, E, S, T, i) + trail(m, s, E, S, i)
        return x | {"o": out}
    except Exception:
        traceback.print_exc()
        return None


def report(name, d):
    if not len(d):
        return
    base = np.array([o[1.0][3] for o in d.o])
    print(f"RES {name}: {len(d)} trades, real {d.real.mean():+.3f}R, current method simulated {base.mean():+.3f}R total {base.sum():+.1f} win {(base > 0).mean():.2f}")
    for f in F:
        for n, k in (("full close", 0), ("half+trail", 2)):
            v, st = np.array([o[f][k + 1] for o in d.o]), pd.Series([o[f][k] for o in d.o]).value_counts().to_dict()
            z = v - base
            fl = v[[o[f][k] != "none" for o in d.o]]
            print(f"RES    {name} band {f:.0%} {n}: total {v.sum():+.1f}R per signal {v.mean():+.3f} per filled {fl.mean():+.3f} win {(fl > 0).mean():.2f} {st} | against current {z.sum():+.1f}R t {z.mean() / (z.std(ddof=1) / len(z) ** .5) if z.std() > 0 else 0:+.2f}")


def main():
    t = pd.read_csv("data/paper/trades.csv")
    t = t[t.status != "open"].copy()
    t["exit_t"] = pd.to_datetime(t.exit_t, format="mixed", utc=True)
    t = t[t.exit_t < AS_OF].sort_values("exit_t")
    print("RES left out:", t.base_sym.tail(SKIP).tolist(), "all", len(t))
    t["real"], t["last6"] = t.r1.astype(float), [False] * (len(t) - SKIP) + [True] * SKIP
    f = replay(False)
    f = f[(f.fill_t < pd.Timestamp("2026-12-23T13:15Z"))].copy()
    f["real"] = f.fut
    cols = ["base_sym", "dir", "line", "break_t", "fill_t", "E", "S", "real"]
    with ThreadPoolExecutor(6) as ex:
        A = pd.DataFrame([r for r in ex.map(one, t[cols + ["last6", "exit_t"]].to_dict("records")) if r])
        B = pd.DataFrame([r for r in ex.map(one, f[cols].to_dict("records")) if r])
    A = A.sort_values("exit_t")
    X = A[~A.last6]
    report("A: 41 trades", X)
    report("A first 13", X.head(13))
    report("A later", X.iloc[13:])
    report("A with the last 6", A)
    report("B: replay 30 Nov-23 Dec", B)
    B = B.sort_values("fill_t")
    report("B first half", B.head(len(B) // 2))
    report("B second half", B.iloc[len(B) // 2:])
    for x in A.itertuples():
        print(f"TRD {x.base_sym} {x.dir} {'skip' if x.last6 else ''} real {x.real:+.2f} | " + " | ".join(f"{k:.0%} {o[0]} {o[1]:+.2f} / {o[2]} {o[3]:+.2f}" for k, o in x.o.items()))


if __name__ == "__main__":
    main()
