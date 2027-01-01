"""Test 1 of rules_2027-01-01.md: version A (green line) against version B (28-day high/low), with funding, without a risk limit."""
import io
import zipfile
from concurrent.futures import ProcessPoolExecutor

from ml.frozen import stage0 as S

B, D, I, L, np, pd = S.B, S.D, S.I, S.L, S.np, S.pd
GAP = pd.Timedelta("8h10min")


class Funding:
    """Rates from the public archive of USDT-margined futures, month by month, only the months that are needed."""

    def __init__(self, sym):
        _, self.fut, self.a, self.b = S.funding_months(sym)
        if self.fut == "error":
            raise RuntimeError("funding list " + sym)
        self.m = {}

    def month(self, k):
        if k not in self.m:
            x = None
            if self.fut != "none" and self.a <= k <= self.b:
                r = D.get(f"{D.ARCH}data/futures/um/monthly/fundingRate/{self.fut}/{self.fut}-fundingRate-{k}.zip")
                if r.status_code == 200:
                    z = zipfile.ZipFile(io.BytesIO(r.content))
                    q = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])))
                    x = pd.Series(q["last_funding_rate"].astype(float).values, index=pd.to_datetime(q["calc_time"], unit="ms", utc=True)).sort_index()
                elif r.status_code != 404:
                    raise RuntimeError(f"funding {self.fut} {k} {r.status_code}")
            self.m[k] = x
        return self.m[k]

    def between(self, a, b):
        """Rates after a and up to b, or None when they are not complete."""
        ks = pd.period_range(a.tz_localize(None), b.tz_localize(None), freq="M").strftime("%Y-%m")
        x = [self.month(k) for k in ks]
        x = [v for v in x if v is not None]
        if not x:
            return None
        x = pd.concat(x)
        x = x[(x.index > a) & (x.index <= b)]
        t = [a, *x.index, b]
        return None if max(q - p for p, q in zip(t[:-1], t[1:])) > GAP else x


def one(sym):
    I.setup()
    m5, h = I.load(sym, pd.read_csv(L.D.OUTD / "symbols.csv").set_index("sym"))
    d, f, out = B.daily(h), Funding(sym), []
    for v, lev in (("A", B.levels_green(d)), ("B", B.levels_28(d))):
        for x in B.trades(d, m5, lev, S.START, S.END, S.closed):
            g, fee = B.gross_fee(x)
            fr = f.between(x["fill"], x["exit"])
            cost = np.nan
            if fr is not None:
                px = m5.close.values[np.maximum(m5.index.searchsorted(fr.index, "right") - 1, 0)]
                cost = x["dir"] * float((fr.values * px).sum()) / abs(x["E"] - x["S"])
            out.append({"v": v, "sym": sym} | x | {"gross": g, "fee": fee, "fund": cost, "nf": -1 if fr is None else len(fr)})
    return sym, out


def main():
    I.setup()
    f53, head = set(L.FIXED), False
    with ProcessPoolExecutor(4) as ex:
        for sym, out in ex.map(one, S.COINS):
            print("RES", sym, len(out), flush=True)
            for x in out:
                x = {"g53": int(sym in f53)} | x
                if not head:
                    cols = list(x)
                    print("CSV," + ",".join(cols))
                    head = True
                print("CSV," + ",".join(f"{x[c]:.8g}" if isinstance(x[c], float) else f"{x[c]:%Y-%m-%d %H:%M}" if isinstance(x[c], pd.Timestamp) else str(x[c]) for c in cols), flush=True)


if __name__ == "__main__":
    main()
