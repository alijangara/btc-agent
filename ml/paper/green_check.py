"""Read-only check of idea C2 (first return to a broken green line, target 2R): real lines against the same rule on lines moved
by a fixed share of the price (they are nobody's level). Only the green part of ideas_test runs. Period from SYM."""
from concurrent.futures import ProcessPoolExecutor

import ml.paper.ideas_test as I
from ml.v3 import lines as LN

_g = LN.green_pit
SHIFT = (0.0, -.10, -.07, -.04, .04, .07, .10)


def job(a):
    sym, z = a
    LN.red_pit = lambda *a, **k: []
    LN.green_pit = lambda d, steady=True: ([tuple(p * (1 + z) for p in s or ()) for s in _g(d)[0]], None)
    return z, sym, I.one(sym)


def main():
    I.setup()
    head = False
    with ProcessPoolExecutor(4) as ex:
        for s, ok in ex.map(pre, I.L.FIXED):
            if not ok:
                print("RES failed", s)
        for z, sym, (_, out, note) in ex.map(job, [(s, z) for s in I.L.FIXED for z in SHIFT]):
            if z == 0 or "FAILED" in note:
                print("RES", sym, note, flush=True)
            for r in out:
                r = {"shift": z} | r
                if not head:
                    print("CSV," + ",".join(r))
                    head = True
                print("CSV," + ",".join(f"{v:.6g}" if isinstance(v, float) else str(v) for v in r.values()), flush=True)


def pre(s):
    try:
        I.setup()
        I.load(s, I.pd.read_csv(I.L.D.OUTD / "symbols.csv").set_index("sym"))
        return s, True
    except Exception:
        return s, False


if __name__ == "__main__":
    main()
