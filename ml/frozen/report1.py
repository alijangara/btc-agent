"""Figures of test 1 from its CSV. Written before the result was seen."""
import sys

import numpy as np
import pandas as pd


def drawdown(g):
    c = np.r_[0, g.sort_values("exit").r.cumsum().values]
    return (np.maximum.accumulate(c) - c).max()


def boot(x, months, n=10000, seed=1):
    """Monthly sums and counts -> n draws of months -> averages."""
    q = x.groupby(x.fill.dt.to_period("M")).r.agg(["sum", "count"]).reindex(months).fillna(0).values
    i = np.random.default_rng(seed).integers(0, len(months), (n, len(months)))
    with np.errstate(invalid="ignore"):
        return q[i, 0].sum(1) / q[i, 1].sum(1)


def line(name, g, months):
    b = np.nanpercentile(boot(g, months), [2.5, 97.5])
    print(f"{name:20s} n {len(g):5d} win {(g.r > 0).mean():.3f} avg {g.r.mean():+.3f} 95% {b[0]:+.3f} {b[1]:+.3f} worst fall {drawdown(g):.1f}R")


def main(path):
    d = pd.read_csv(path, parse_dates=["fill", "exit", "brk"])
    months = pd.period_range("2021-12", "2026-12", freq="M")
    miss = d.nf < 0
    d["r"] = d.gross - d.fee - d.fund.fillna(0)
    print("open", d[d.st == "open"].groupby("v").size().to_dict(), "without funding", d[miss].groupby("v").size().to_dict(), "coins", d[miss].sym.nunique())
    for v in "AB":
        g = d[miss & (d.v == v)]
        print("   without funding", v, len(g), f"avg {g.r.mean():+.3f} (funding not counted)")
    d = d[~miss]
    x = {v: d[d.v == v] for v in "AB"}
    for v in "AB":
        line("version " + v, x[v], months)
        print(f"      before costs {x[v].gross.mean():+.3f} fee {x[v].fee.mean():.4f} funding cost {x[v].fund.mean():+.4f} buys {x[v].fund[x[v].dir == 1].mean():+.4f} sells {x[v].fund[x[v].dir == -1].mean():+.4f}")
    diff = {n: x["A"][a].r.mean() - x["B"][b].r.mean() for n, a, b in (("all", x["A"].sym != "", x["B"].sym != ""), ("53", x["A"].g53 == 1, x["B"].g53 == 1), ("134", x["A"].g53 == 0, x["B"].g53 == 0))}
    z = np.nanpercentile(boot(x["A"], months) - boot(x["B"], months), [2.5, 97.5])
    print("difference A - B", {k: round(v, 4) for k, v in diff.items()}, "95%", z.round(3))
    print("LINE", "PASSED" if diff["all"] >= .10 and diff["53"] > 0 and diff["134"] > 0 else "FAILED")
    print("--- for information only")
    for n, f in (("53", lambda g: g.g53 == 1), ("134", lambda g: g.g53 == 0), ("buy", lambda g: g.dir == 1), ("sell", lambda g: g.dir == -1), *((str(y), lambda g, y=y: g.fill.dt.year == y) for y in range(2021, 2027))):
        for v in "AB":
            g = x[v][f(x[v])]
            line(f"{n} {v}", g, months) if len(g) > 1 else print(n, v, len(g))


if __name__ == "__main__":
    main(sys.argv[1])
