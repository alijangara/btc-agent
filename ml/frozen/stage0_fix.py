"""Stage 0: result before and after the corrected holiday list, all coins."""
from concurrent.futures import ProcessPoolExecutor

from ml.frozen import stage0 as S

B, I, L, pd = S.B, S.I, S.L, S.pd


def one(sym):
    I.setup()
    m5, h = I.load(sym, pd.read_csv(L.D.OUTD / "symbols.csv").set_index("sym"))
    d = B.daily(h)
    return sym, [S.netted(B.trades(d, m5, B.levels_green(d), S.START, S.END, c)) for c in (I.closed_day, S.closed)]


def main():
    I.setup()
    a, b = [], []
    with ProcessPoolExecutor(4) as ex:
        for sym, (x, y) in ex.map(one, S.COINS):
            a += x
            b += y
            k = lambda q: {(t["dir"], t["fill"], round(t["r"], 4)) for t in q}
            if k(x) != k(y):
                print("RES", sym, "removed", k(x) - k(y), "added", k(y) - k(x), flush=True)
    for n, q in (("before", a), ("after", b)):
        r = pd.Series([t["r"] for t in q])
        print("RES", n, len(r), f"win {(r > 0).mean():.4f} avg {r.mean():+.4f} total {r.sum():+.2f}")


if __name__ == "__main__":
    main()
