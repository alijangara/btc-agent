"""Read-only: every trade of the current crypto rules from 1 Dec 2025 (53 coins) with what was known at the entry, its result with
several exits, and the plain price drift after the entry. Search on Dec 2025 - Jul 2026, one test on Aug - Nov 2026. CSV in the log."""
import traceback
from concurrent.futures import ProcessPoolExecutor

from ml.paper.year_test import EN, L, RN, setup  # first: sets the cache folder
import numpy as np
import pandas as pd

from ml.paper import band_test as BT
from ml.paper.near_test import feat, ichi
from ml.v3 import parent as P


def rsi(c, n=14):
    d = c.diff()
    u, v = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean(), (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + u / v)


def one(sym):
    try:
        setup()
        P.install()
        sy = pd.read_csv(L.D.OUTD / "symbols.csv").set_index("sym")
        m5, h = L.update_cache(sym, sy)
        d = h.resample("1D").agg(L.AGG).dropna().iloc[:-1]
        months = pd.period_range("2025-11", "2027-01", freq="M").strftime("%Y-%m")
        recs, sets, _, reds, dpos = RN.run_version(sym, sym, m5, h, d, True, {(m, sym) for m in months}, RN.tick_of(sym, sy, m5), EN.prep(h, m5), n_complete=len(h))
        btc = pd.read_parquet(L.CACHE / "BTCUSDT_5m.parquet").close
        bh = pd.read_parquet(L.CACHE / "BTCUSDT_1h.parquet").close
        C = h.close
        tr = pd.concat([h.high - h.low, (h.high - C.shift()).abs(), (h.low - C.shift()).abs()], axis=1).max(axis=1).rolling(14).mean() / C
        trm = tr.rolling(720).median()
        r4 = rsi(C.resample("4h").last().dropna())
        rd = rsi(C.resample("1D").last().dropna())
        bv = bh.pct_change().rolling(168).std() * 100
        out = []
        for x in recs:
            if x.get("status") not in L.DONE:
                continue
            ft, s, p = pd.Timestamp(x["fill_t"]), int(x["dir"]), float(x["line"])
            if ft.dayofweek >= 5 or f"{ft:%Y-%m-%d}" in L.NO_TRADE_DAYS:
                continue
            k = int(h.index.searchsorted(ft.floor("h"))) - 1  # last complete hour before the entry
            g = list(sets[dpos[k]]) if dpos[k] >= 0 else []
            rr = [q["p"] for q in reds if q["act"] <= k and (q["ret"] is None or q["ret"] > k) and abs(q["p"] / p - 1) < .6]
            o = feat(x | {"base_sym": sym, "greens": g, "reds": rr, "fut": 0.0, "half": 0}, btc)
            E, R = float(x["E"]), abs(x["E"] - x["S"])
            t0, bk = ft.floor("h"), int(bh.index.searchsorted(ft.floor("h"))) - 1
            ma = lambda c, i, n: s * (c.values[i] / c.values[max(0, i - n * 24 + 1):i + 1].mean() - 1) * 100  # noqa: E731
            q90 = h.iloc[max(0, k - 2160):k + 1]
            hi, lo = q90.high.max(), q90.low.min()
            o |= dict(btc50=ma(bh, bk, 50), btc200=ma(bh, bk, 200), coin50=ma(C, k, 50), coin200=ma(C, k, 200), coin30d=s * (C.values[k] / C.values[max(0, k - 720)] - 1) * 100,
                      atr_x=float(tr.values[k] / trm.values[k]), btcvol=float(bv.values[bk]), pos90=(E - lo) / (hi - lo) if s == 1 else (hi - E) / (hi - lo),
                      touches=float(x["line_touches"] or 0), age_d=(ft - pd.Timestamp(x["line_known_t"])).total_seconds() / 86400,
                      cloud=ichi(m5, ft, E, s, "1h")["cloud"], n_reds=len(rr))
            for nm, z, w in (("rsi4", r4, "4h"), ("rsiD", rd, "1D")):
                v = z[z.index + pd.Timedelta(w) <= t0]
                o[nm] = float(v.iloc[-1]) if s == 1 else 100 - float(v.iloc[-1])
            n = m5[m5.index >= ft]
            o["cur"] = BT.trail(n, s, E, float(x["S"]), 0)[1]
            for f in (1, 1.5, 2, 3):
                o[f"x{f}"] = BT.full(n, s, E, float(x["S"]), E + s * f * R, 0)[1]
            for t in (1, 4, 12, 24, 72):
                o[f"d{t}"] = s * (n.close.values[min(len(n) - 1, t * 12)] - E) / R
            o["fees"] = E / R * .0009
            for c in ("r", "half", "x_mae_before", "x_t1_h"):
                o.pop(c, None)
            out.append(o)
        return sym, out, f"trades {len(out)}"
    except Exception:
        return sym, [], "FAILED " + traceback.format_exc()[-500:].replace("\n", " | ")


def main():
    setup()
    L.update_cache("BTCUSDT", None)
    head = False
    with ProcessPoolExecutor(4) as ex:
        for sym, out, note in ex.map(one, L.FIXED):
            print("RES", sym, note, flush=True)
            for r in out:
                if not head:
                    print("CSV," + ",".join(r))
                    head = True
                print("CSV," + ",".join(f"{v:.6g}" if isinstance(v, float) else str(v) for v in r.values()), flush=True)


if __name__ == "__main__":
    main()
