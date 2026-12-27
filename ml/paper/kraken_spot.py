"""Read-only: which coins of the crypto agent could be traded on Kraken SPOT with GBP 1,000 and 1% risk per trade?
Market data of Kraken (public API), stop size of the current rules, order minimums, spread/depth, fees; and the replay
since 30 Nov 2026 with the current rules, buy side only, Kraken fees and only the cash that is there."""
import argparse
import shutil
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

import ml.paper.live as L

K = "https://api.kraken.com/0/public/"
FEES = {"tier1": (.0040, .0080), "tier2": (.0030, .0060), "tier3": (.0022, .0038), "tier4": (.0020, .0035)}
CASH, RISK_GBP = 1000.0, 10.0
S = requests.Session()


def get(m, **p):
    for i in range(6):
        try:
            j = S.get(K + m, params=p, timeout=30).json()
            if not j.get("error"):
                time.sleep(.55)
                return j["result"]
            err = j["error"]
        except Exception as e:
            err = type(e).__name__
        time.sleep(3 + 4 * i)
    print("RES kraken failed", m, p, err)
    return None


def replay():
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
    E.BAND_K, E.EST, E.EST_H, E.EST_ATR, L.OUT = 4.0, True, 12, 2.0, Path("/tmp/ks")
    L.OUT.mkdir(parents=True, exist_ok=True)
    for f in Path("data/paper").glob("universe_*.csv"):
        shutil.copy(f, L.OUT)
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
    return f.sort_values(["fill_t", "key"])


def money(f, fee, volume_tiers=False):
    """1% of equity at risk, buys only, a trade is taken only if the free cash covers the whole position."""
    eq, live, n, miss, turn, res = CASH, [], 0, 0, [], []
    for x in f.itertuples():
        for y in sorted([y for y in live if y[0] <= x.fill_t]):
            eq += y[2]
            live.remove(y)
        size = .01 * eq / x.stop
        if size > eq - sum(y[1] for y in live):
            miss += 1
            continue
        if volume_tiers:
            v = sum(a for t, a in turn if t > x.fill_t - pd.Timedelta(days=30)) * 1.34
            fee = "tier4" if v >= 25000 else "tier3" if v >= 10000 else "tier2" if v >= 2500 else "tier1"
        r = getattr(x, fee)
        turn.append((x.fill_t, 2 * size))
        live.append((x.exit_t, size, r * .01 * eq))
        res.append(r)
        n += 1
    eq += sum(y[2] for y in live)
    return f"taken {n} missed for cash {miss} avg {np.mean(res) if res else 0:+.3f}R win {np.mean(np.array(res) > 0) if res else 0:.2f} end £{eq:.0f} turnover £{sum(a for _, a in turn):.0f}"


def main():
    f = replay()
    syms = L.month_universe("2026-12").sym.tolist()
    pairs = get("AssetPairs")
    alt = {"XBT": "BTC", "XDG": "DOGE"}
    book = {}
    for k, p in pairs.items():
        if "/" in p.get("wsname", ""):
            b, q = p["wsname"].split("/")
            book.setdefault(alt.get(b, b), {})[q] = dict(p, id=k)
    fx = {q: float(get("Ticker", pair=p)[k]["c"][0]) for q, p, k in (("GBP", "GBPUSD", "ZGBPZUSD"), ("EUR", "EURUSD", "ZEURZUSD"))}
    fx["USD"] = 1.0
    print("RES fx", fx, "coins", len(syms))
    rows, none, odd = [], [], []
    for s in syms:
        b = s[:-4]
        mk = {q: p for q, p in book.get(b, {}).items() if q in ("USD", "GBP", "EUR")}
        if not mk:
            none.append(b)
            continue
        try:
            m5 = pd.read_parquet(L.CACHE / f"{s}_5m.parquet")
        except Exception:
            odd.append((b, "no candles"))
            continue
        bpx = float(m5.close.iloc[-1])
        a = L.EN.atr(m5.tail(288 * 33)).rolling(288).mean().tail(288 * 30)
        stop = float((8 * a / m5.close.reindex(a.index)).median())
        size = RISK_GBP / stop
        for q, p in mk.items():
            o, d = get("OHLC", pair=p["id"], interval=1440), get("Depth", pair=p["id"], count=200)
            if o is None or d is None:
                continue
            o = [v for k, v in o.items() if k != "last"][0]
            d = next(iter(d.values()))
            day = np.array([float(r[5]) * float(r[6]) for r in o[-31:-1]]) * fx[q]
            asks, bids = ([(float(r[0]), float(r[1])) for r in d[z]] for z in ("asks", "bids"))
            if not asks or not bids:
                odd.append((b, q, "empty book"))
                continue
            mid = (asks[0][0] + bids[0][0]) / 2
            want, left, got = size * fx["GBP"] / fx[q], None, 0.0
            left = want / mid
            tot = left
            for px, v in bids:
                w = min(v, left)
                got, left = got + w * px, left - w
                if left <= 0:
                    break
            slip = np.nan if left > 1e-12 else 1 - got / tot / mid
            rows.append(dict(coin=b, q=q, status=p["status"], gap=mid * fx[q] / bpx - 1, vol=np.median(day) if len(day) else 0, days=len(o),
                             spread=asks[0][0] / bids[0][0] - 1, slip=slip, stop=stop, size=size,
                             minsize=max(float(p.get("ordermin", 0)) * mid, float(p.get("costmin", 0))) * fx[q] / fx["GBP"]))
    t = pd.DataFrame(rows)
    t.to_csv("/tmp/ks.csv", index=False)
    for x in t.itertuples():
        print(f"CSV,{x.coin},{x.q},{x.status},{x.gap:.4f},{x.vol:.0f},{x.days},{x.spread:.5f},{x.slip:.5f},{x.stop:.5f},{x.size:.0f},{x.minsize:.2f}")
    print("RES not on kraken", len(none), none)
    print("RES problems", odd)
    f["coin"] = f.base_sym.str[:-4]
    u = t[(t.status == "online") & (t.gap.abs() < .03)]
    good = u[(u.vol >= 250000) & (u.spread <= .003) & (u.slip <= .003) & (u.minsize * 2 <= u["size"]) & (u.stop >= .012)]
    print("RES on kraken", u.coin.nunique(), {q: g.coin.nunique() for q, g in u.groupby("q")}, "| good", {q: sorted(g.coin) for q, g in good.groupby("q")})
    for n, z in (("all, both sides", f), ("all, buys", f[f.dir == 1]), ("on kraken, buys", f[(f.dir == 1) & f.coin.isin(u.coin)]),
                 ("good coins, buys", f[(f.dir == 1) & f.coin.isin(good.coin)]), ("good coins, sells", f[(f.dir == -1) & f.coin.isin(good.coin)])):
        if len(z):
            print(f"RES {n}: {len(z)} trades, stop median {z.stop.median() * 100:.2f}%, before fees {z.gross.mean():+.3f}R, now {z.fut.mean():+.3f}, " +
                  ", ".join(f"{k} {z[k].mean():+.3f}" for k in FEES))
    for n, z in (("on kraken", f[(f.dir == 1) & f.coin.isin(u.coin)]), ("good coins", f[(f.dir == 1) & f.coin.isin(good.coin)])):
        for k in ("fut", "gross", "tier1", "tier3"):
            print("RES cash", n, k, money(z, k))
        print("RES cash", n, "tiers by volume", money(z, "tier1", True))
    z = f[(f.dir == 1) & f.coin.isin(u.coin)]
    for x in z.itertuples():
        print(f"TRD,{x.coin},{x.fill_t:%m-%d %H:%M},{x.exit_t:%m-%d %H:%M},{x.status},{x.stop:.4f},{x.gross:.3f},{x.fut:.3f},{x.tier1:.3f},{x.tier3:.3f}")


if __name__ == "__main__":
    main()
