"""Runs first_rules_2027-01-01.md. Prints group averages only, plus FIRST / used for charts 1-20 (no results of charts)."""
import base64
import json
import os
import zlib
from concurrent.futures import ProcessPoolExecutor

os.environ["SYM"] = "2021-12-01:2027-01-01"
import ml.paper.ideas_test as I  # noqa: E402
import ml.paper.pivot_conf as PC  # noqa: E402
from ml.frozen import first_ret as F  # noqa: E402

np, pd, EN, LX = I.np, I.pd, I.EN, I.L


def one(sym):
    _, out, note = PC.one(sym)
    rows = [r for r in out if r["v"] == "R0" and r["st"] != "open"]
    I.setup()
    EN.EST_H, EN.EST_ATR = 12, 2.0
    _, h = I.load(sym, pd.read_csv(LX.D.OUTD / "symbols.csv").set_index("sym"))
    m5, _ = I.load(sym, pd.read_csv(LX.D.OUTD / "symbols.csv").set_index("sym"))
    pre = EN.prep(h, m5)
    C, H, L = h.close.values, h.high.values, h.low.values
    for r in rows:
        k = int(h.index.searchsorted(pd.Timestamp(r["fill"], tz="UTC").floor("h"))) - 1
        b, u = F.state(C, H, L, r["line"], pre["b5"], pre["a1h"], r["dir"], max(k - 24 * 90, 1), k, 0.5, r["E"])
        r["cls"] = "nobreak" if b is None else "FIRST" if u is None else "used"
        r["age"] = np.nan if b is None else (k - b) / 24
    return sym, rows, note


def show(name, x):
    if not len(x):
        print("RES", name, "none")
        return
    w = x.fill.dt.strftime("%G%V")
    g = x.groupby(w).r.agg(["sum", "count"]).values
    rng = np.random.default_rng(1)
    i = rng.integers(0, len(g), (4000, len(g)))
    m = g[i, 0].sum(1) / g[i, 1].sum(1)
    print(f"RES {name:26s} n {len(x):6d} win {100 * (x.gross > 0).mean():.1f}% net {x.r.mean():+.4f}R [{np.quantile(m, .025):+.3f},{np.quantile(m, .975):+.3f}] gross {x.gross.mean():+.4f}R coins+ {(x.groupby('sym').r.mean() > 0).sum()}/{x.sym.nunique()}", flush=True)


def main():
    I.setup()
    al = []
    with ProcessPoolExecutor(4) as ex:
        for sym, rows, note in ex.map(one, LX.FIXED):
            print("RES", sym, note, flush=True)
            al += rows
    x = pd.DataFrame(al)
    here = os.path.dirname(os.path.abspath(__file__))
    for r in json.loads(zlib.decompress(base64.b64decode(open(here + "/eye_key.b64").read()))):
        if r["q"] <= 20:
            m = x[(x.sym == r["sym"]) & (x.fill == r["fill"]) & ((x.line / r["line"] - 1).abs() < 1e-9) & (x.dir == r["dir"])]
            print("RES chart", r["q"], m.cls.tolist())
    x["fill"] = pd.to_datetime(x.fill)
    show("all", x)
    f = x[x.cls == "FIRST"]
    show("FIRST", f)
    show("not first", x[x.cls != "FIRST"])
    show("  used", x[x.cls == "used"])
    show("  no real break", x[x.cls == "nobreak"])
    show("FIRST before Jun 2024", f[f.fill < "2024-06-01"])
    show("FIRST after Jun 2024", f[f.fill >= "2024-06-01"])
    for y, g in f.groupby(f.fill.dt.year):
        show(f"FIRST {y}", g)


if __name__ == "__main__":
    main()
