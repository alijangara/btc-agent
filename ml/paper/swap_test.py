"""Read-only: why does the first return work on green lines and not on red ones? (user, 31 Dec 2026)
red_daily: exactly rule C2 (daily close, 50-day average, target 2R) on the red lines; green_hourly: the hourly first return (B1f)
on the green lines. Only lines known at that moment. `near`: distance of a red line to the nearest green one, in %."""
from concurrent.futures import ProcessPoolExecutor

import ml.paper.ideas_test as I
from ml.paper.green_check import pre
from ml.v3 import lines as LN

np, pd = I.np, I.pd
_g, _r = LN.green_pit, LN.red_pit


def job(a):
    sym, mode = a
    keep = {}

    def green(d, steady=True):
        s, hist = _g(d)
        keep.update(d=d, s=[tuple(x or ()) for x in s], real=[tuple(x or ()) for x in s])
        return keep["s"], hist

    def red(h, gh):
        d, s = keep["d"], keep["s"]
        if mode == "red_daily":
            reds = _r(h, gh)
            for j in range(len(d)):
                k = int(h.index.searchsorted(d.index[j] + I.D1)) - 1
                s[j] = tuple(x["p"] for x in reds if x["act"] <= k and (x["ret"] is None or x["ret"] > k))
            return []
        out, on = [], {}
        for j in range(len(d)):
            k = int(h.index.searchsorted(d.index[j] + I.D1))
            for p in [p for p in on if p not in s[j]]:
                out.append({"p": p, "act": on.pop(p), "ret": k})
            for p in s[j]:
                on.setdefault(p, k)
        out += [{"p": p, "act": k, "ret": None} for p, k in on.items()]
        return [x for x in out if x["ret"] is None or x["ret"] > x["act"]]
    LN.green_pit, LN.red_pit = green, red
    try:
        _, out, note = I.one(sym)
    finally:
        LN.green_pit, LN.red_pit = _g, _r
    for r in out:
        j = int(keep["d"].index.searchsorted(pd.Timestamp(r["fill"], tz="UTC").normalize())) - 1
        g = keep["real"][j] if j >= 0 else ()
        r["near"] = min((abs(p / r["line"] - 1) * 100 for p in g), default=99.0)
    return mode, sym, out, note


def main():
    I.setup()
    head = False
    with ProcessPoolExecutor(4) as ex:
        list(ex.map(pre, I.L.FIXED))
        for mode, sym, out, note in ex.map(job, [(s, m) for s in I.L.FIXED for m in ("red_daily", "green_hourly")]):
            print("RES", mode, sym, note, flush=True)
            for r in out:
                if mode == "green_hourly" and r["v"][0] == "C":
                    continue
                r = {"mode": mode} | r
                if not head:
                    print("CSV," + ",".join(r))
                    head = True
                print("CSV," + ",".join(f"{v:.6g}" if isinstance(v, float) else str(v) for v in r.values()), flush=True)


if __name__ == "__main__":
    main()
