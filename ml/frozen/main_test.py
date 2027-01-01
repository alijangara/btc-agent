"""Runs main_rules_2027-01-01.md once."""
import base64
import json
import os
import zlib
from concurrent.futures import ProcessPoolExecutor

from ml.frozen import first_test as T  # first: sets the period
from ml.frozen.main_check import geo

I, LX, pd, LN = T.I, T.LX, T.pd, T.I.LN


def one(sym):
    _, rows, note = T.one(sym)
    _, h = I.load(sym, pd.read_csv(LX.D.OUTD / "symbols.csv").set_index("sym"))
    d = h.resample("1D").agg(LX.AGG).dropna().iloc[:-1]
    sets, _ = LN.green_pit(d)
    dpos = d.index.searchsorted(h.index.normalize(), "left") - 1
    for r in rows:
        k = int(h.index.searchsorted(pd.Timestamp(r["fill"], tz="UTC").floor("h"))) - 1
        p = r["line"]
        g = [v / p * 100 for v in (sets[dpos[k]] or ()) if .2 < v / p < 5] if dpos[k] >= 0 else []
        r["W"], r["room"] = geo({"dir": r["dir"], "E": r["E"] / p * 100, "green": g})
    return sym, rows, note


def main():
    I.setup()
    al = []
    with ProcessPoolExecutor(4) as ex:
        for sym, rows, note in ex.map(one, LX.FIXED):
            print("RES", sym, note, flush=True)
            al += rows
    x = pd.DataFrame(al)
    here = os.path.dirname(os.path.abspath(__file__))
    seen = {(r["sym"], r["fill"]) for f in ("/eye_key.b64", "/eye2_key.b64") for r in json.loads(zlib.decompress(base64.b64decode(open(here + f).read()))) if f == "/eye2_key.b64" or r["q"] <= 20}
    x = x[[(a, b) not in seen for a, b in zip(x.sym, x.fill)]].copy()
    x["fill"] = pd.to_datetime(x.fill)
    f = x.cls == "FIRST"
    u = f & (x.W <= 1.2) & x.room
    T.show("USER", x[u])
    T.show("other first returns", x[f & ~u])
    T.show("USER before Jun 2024", x[u & (x.fill < "2024-06-01")])
    T.show("USER after Jun 2024", x[u & (x.fill >= "2024-06-01")])
    for y, g in x[u].groupby(x[u].fill.dt.year):
        T.show(f"USER {y}", g)
    T.show("USER buys", x[u & (x.dir == 1)])
    T.show("USER sells", x[u & (x.dir == -1)])


if __name__ == "__main__":
    main()
