"""Picks the 60 moments of eye_rules_2027-01-01.md and prints bars and lines for the charts. Results go into an encoded line only."""
import base64
import json
import os
import random
import zlib
from concurrent.futures import ProcessPoolExecutor

os.environ["SYM"] = "2021-12-01:2027-01-01"
import ml.paper.ideas_test as I  # noqa: E402
import ml.paper.pivot_conf as PC  # noqa: E402

L, LN, pd, EN = I.L, I.LN, I.pd, I.EN


def sigs(sym):
    _, out, note = PC.one(sym)
    return sym, [r for r in out if r["v"] == "R0" and r["st"] != "open"], note


def detail(a):
    sym, rows = a
    I.setup()
    m5, h = I.load(sym, pd.read_csv(L.D.OUTD / "symbols.csv").set_index("sym"))
    d = h.resample("1D").agg(L.AGG).dropna().iloc[:-1]
    sets, _ = LN.green_pit(d)
    dpos = d.index.searchsorted(h.index.normalize(), "left") - 1
    reds = LN.red_pit(h, lambda k: sets[dpos[k]] if dpos[k] >= 0 else ())
    out = []
    for r in rows:
        k = int(h.index.searchsorted(pd.Timestamp(r["fill"], tz="UTC").floor("h"))) - 1
        x = h.iloc[max(0, k - 239):k + 1]
        big = h.iloc[max(0, k + 1 - 24 * 90):k + 1]
        n = len(big) // 6 * 6
        big = big.iloc[-n:]
        g6 = pd.Series(range(n), index=big.index) // 6
        b4 = big.groupby(g6.values).agg(L.AGG)
        p = r["line"]
        f = lambda q: [[round(v / p * 100, 4) for v in z] for z in q[["open", "high", "low", "close"]].values.tolist()]  # noqa: E731
        rl = [round(q["p"] / p * 100, 4) for q in reds if q["act"] <= k and (q["ret"] is None or q["ret"] > k) and .4 < q["p"] / p < 2.5]
        gl = [round(v / p * 100, 4) for v in (sets[dpos[k]] or ()) if .2 < v / p < 5]
        out.append({"q": r["q"], "dir": r["dir"], "E": round(r["E"] / p * 100, 4), "S": round(r["S"] / p * 100, 4) if "S" in r else None, "risk": r["risk"], "h1": f(x), "h6": f(b4), "red": rl, "green": gl})
    return out


def main():
    I.setup()
    al = []
    with ProcessPoolExecutor(4) as ex:
        for sym, out, note in ex.map(sigs, L.FIXED):
            print("RES", sym, note, flush=True)
            al += out
        al.sort(key=lambda r: (r["fill"], r["sym"], r["line"]))
        rnd = random.Random(20270101)
        rnd.shuffle(al)
        wk, pick = set(), []
        for r in al:
            w = pd.Timestamp(r["fill"]).strftime("%G%V")
            if w not in wk:
                wk.add(w)
                pick.append(r | {"q": len(pick) + 1})
            if len(pick) == 60:
                break
        by = {}
        for r in pick:
            by.setdefault(r["sym"], []).append(r)
        for out in ex.map(detail, by.items()):
            for o in out:
                s = base64.b64encode(zlib.compress(json.dumps(o).encode())).decode()
                for i in range(0, len(s), 3000):
                    print(f"CH,{o['q']},{i // 3000},{s[i:i + 3000]}", flush=True)
    key = [{k: r[k] for k in ("q", "sym", "dir", "line", "fill", "E", "risk", "st", "r")} for r in pick]
    s = base64.b64encode(zlib.compress(json.dumps(key).encode())).decode()
    for i in range(0, len(s), 3000):
        print(f"KEY,{i // 3000},{s[i:i + 3000]}")
    print("RES signals", len(al), "picked", len(pick))


if __name__ == "__main__":
    main()
