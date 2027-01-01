"""Read-only: the FTC trades on flipped red lines with the two confirmation conditions at the entry (user, 1 Jan 2027):
btc4 = BTC move of the last 4h in the trade direction, in % (ok: <= 0.5); cloud = 1 right side, 0 inside, -1 wrong side of the 1h cloud."""
from concurrent.futures import ProcessPoolExecutor

import ml.paper.ftc_test as F
from ml.paper.near_test import ichi

np, pd, L, I = F.np, F.pd, F.L, F.I


def one(sym):
    s, out, note, _ = F.one(sym)
    try:
        out = [r for r in out if r["v"][0] == "R"]
        m5 = pd.read_parquet(L.CACHE / f"{sym}_5m.parquet")
        btc = pd.read_parquet(L.CACHE / "BTCUSDT_5m.parquet").close
        for r in out:
            t = pd.Timestamp(r["fill"], tz="UTC")
            i = int(btc.index.searchsorted(t))
            r["btc4"] = r["dir"] * (btc.values[i - 1] / btc.values[i - 49] - 1) * 100
            a = int(m5.index.searchsorted(t))
            r["cloud"] = ichi(m5.iloc[max(0, a - 288 * 12):a + 1], t, r["E"], r["dir"], "1h")["cloud"]
        return sym, out, note + f" kept {len(out)}"
    except Exception as e:
        return sym, [], f"FAILED {type(e).__name__} {e}"


def main():
    I.setup()
    I.load("BTCUSDT")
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
