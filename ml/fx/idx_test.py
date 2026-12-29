"""Read-only: could NAS100, US30 and SPX500 join the gold/forex agent? Availability, spread, margin, replay. No orders."""
import numpy as np
import pandas as pd

import ml.fx.agent as A
import ml.fx.oanda as O
import ml.paper.live as PL
from ml.fx import data as FXD

IDX = {"NAS100USD": "NAS100_USD", "US30USD": "US30_USD", "SPX500USD": "SPX500_USD"}
HC = {}
REF = ["XAUUSD", "EURUSD", "USDJPY", "GBPJPY"]


def main():
    PL.FXD = FXD
    on, sp, po, pi = O.oname, FXD.spread, FXD.point, FXD.pip
    O.oname = A.oname = lambda s: IDX.get(s) or on(s)
    c = O.Client()
    ins = c.instruments()
    a = c.summary()
    print("RES account", a["currency"], a["NAV"], "margin used", a["marginUsed"])
    print("RES index CFDs offered:", sorted(k for k, v in ins.items() if v["type"] == "CFD")[:80])
    have = [s for s in IDX if IDX[s] in ins]
    print("RES available", have)
    px, conv = c.pricing(have + ["EURUSD"])
    spr = {}
    for s in have:
        i = ins[IDX[s]]
        b, k = c.candles(s, "M5", count=2000, price="B"), c.candles(s, "M5", count=2000, price="A")
        w = (k.close - b.close).dropna()
        spr[s] = float(w.median())
        print("RES", s, {q: i.get(q) for q in ("displayPrecision", "tradeUnitsPrecision", "minimumTradeSize", "marginRate", "minimumTrailingStopDistance")},
              px[s], f"spread median {spr[s]:.2f} by UK hour {w.groupby(w.index.hour).median().round(1).to_dict()}")
    FXD.spread = lambda s: spr[s] if s in spr else sp(s)
    FXD.point = lambda s: 10 ** ins[IDX[s]]["displayPrecision"] if s in IDX else po(s)
    FXD.pip = lambda s: spr[s] if s in spr else pi(s)  # stop slippage: half a spread
    al = []
    for s in have + REF:
        A.update_data(c, s)
        recs, h, m5 = A.analyse(s, True, True)
        if m5 is None:
            print("RES failed", s)
            continue
        t = pd.DataFrame(recs)
        sc = A.scale_of(s, h)
        P = float(m5.close.iloc[-1])
        _, _, inf = A.analyse(s)
        r6 = lambda v: [round(x, 5) for x in v]  # noqa: E731
        lo = [g for g in inf["greens"] if g <= P][-2:], [g for g in inf["greens"] if g > P][:2]
        R = float((t.E - t.S).abs().median())
        mr = float(ins[O.oname(s)]["marginRate"])
        print(f"RES {s} H1 from {h.index[0]:%Y-%m} n {len(h)} scale {sc:.2f} px {P} greens near {r6(lo[0])} {r6(lo[1])} reds within 5%: {len(inf['reds'])} step {t.step.iloc[-1] * 100:.2f}% stop {R / P * 100:.2f}% spread/R {FXD.spread(s) / R:.3f} margin per trade {0.0025 / (R / P) * mr * 100:.1f}% NAV signals {len(t)} {t.status.value_counts().to_dict()}")
        d = t[t.status.isin(("stop", "trail", "be+0.3", "target"))].copy()
        for k in ("half_i", "exit_px", "stop_fill_1m", "stop_level"):
            if k not in d:
                d[k] = np.nan
        d.loc[d.status == "stop", "exit_px"] = d.S[d.status == "stop"]
        d["base_sym"] = s
        d["r1"] = PL.fx_recompute(d)
        d = d[~d.fill_t.map(A.no_trade_now)].sort_values("fill_t")
        n = len(d) // 2
        g = d.fill_t.dt.tz_convert("America/New_York")
        us = (g.dt.hour * 60 + g.dt.minute).between(570, 959)
        print(f"RES {s} closed {len(d)} win {(d.r1 > 0).mean():.2f} avg {d.r1.mean():+.3f}R total {d.r1.sum():+.1f}R halves {d.r1[:n].mean():+.3f} {d.r1[n:].mean():+.3f} | US session {us.sum()} {d.r1[us].mean():+.3f} other {d.r1[~us].mean():+.3f}", flush=True)
        al.append(d.assign(idx=s in IDX))
        if s in IDX:
            HC[s] = h.close
            for x in d.itertuples():
                print(f"RES TRD {s} {'buy' if x.dir == 1 else 'sell'} line {x.line:.1f} fill {x.fill_t:%m-%d %H:%M} exit {pd.Timestamp(x.exit_t):%m-%d %H:%M} {x.status} {x.r1:+.2f}")
    q = pd.DataFrame(HC).dropna()
    q = q[q.index >= "2026-01-05"]
    print("RES change this year %", ((q.iloc[-1] / q.iloc[0] - 1) * 100).round(1).to_dict())
    for n, r in (("1h", q.pct_change()), ("1d", q.resample("1D").last().dropna().pct_change())):
        print("RES corr", n, r.corr().round(2).values.tolist())
    d = pd.concat(al)
    z = d[d.idx]
    for s in have:
        o, w = z[z.base_sym == s], z[z.base_sym != s]
        k = [((w.dir == x.dir) & ((w.fill_t - x.fill_t).abs() < pd.Timedelta("48h"))).any() for x in o.itertuples()]
        print("RES", s, "trades with a same-direction trade on another index within 48h:", sum(k), "of", len(o), "sd", round(o.r1.std(), 2))
    for k, x in d.groupby("idx"):
        print(f"RES {'indices' if k else 'reference'} {len(x)} avg {x.r1.mean():+.3f} se {x.r1.std() / len(x) ** .5:.3f} buys {x.r1[x.dir == 1].mean():+.3f} ({(x.dir == 1).sum()}) sells {x.r1[x.dir == -1].mean():+.3f}")


if __name__ == "__main__":
    main()
