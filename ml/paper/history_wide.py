"""Read-only: the trades of history_test with a wider band (user's drawing on ATOM, 1 Jan 2027): 2, 3 and 4.3 x the agent's band."""
from concurrent.futures import ProcessPoolExecutor

import ml.paper.history_test as T


def job(a):
    T.MULT = a[1]
    return a[1], T.one(a[0])


def main():
    T.I.setup()
    print("CSV,mult,sym,line,dir,bar,flip,fill,r,gross,risk,blue,res")
    with ProcessPoolExecutor(4) as ex:
        for m, (sym, out, note) in ex.map(job, [(s, m) for s in T.L.FIXED for m in (1.0, 2.0, 3.0, 4.3)]):
            if m == 1 or "FAILED" in note:
                print("RES", sym, note, flush=True)
            for r in out:
                if r["fill"] or (sym == "ATOMUSDT" and abs(r["line"] - 5.286) < 1e-6):
                    print(f"CSV,{m},{sym},{r['line']:.8g},{r['dir']},{r['bar']},{r['flip']},{r['fill']},{r['r']:.5g},{r['gross']:.5g},{r['risk']:.5g},{r['blue']:.4g},{r['res']}", flush=True)


if __name__ == "__main__":
    main()
