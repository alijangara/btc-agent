"""Picks the 40 moments of eye2_rules_2027-01-01.md and prints bars and lines; results only in an encoded line."""
import base64
import json
import os
import random
import zlib
from concurrent.futures import ProcessPoolExecutor

from ml.frozen import first_test as T  # first: sets the period
from ml.frozen.eye import detail

I, LX, pd = T.I, T.LX, T.pd


def enc(tag, obj):
    s = base64.b64encode(zlib.compress(json.dumps(obj).encode())).decode()
    for i in range(0, len(s), 3000):
        print(f"{tag},{i // 3000},{s[i:i + 3000]}", flush=True)


def main():
    I.setup()
    al = []
    here = os.path.dirname(os.path.abspath(__file__))
    old = {(r["sym"], r["fill"]) for r in json.loads(zlib.decompress(base64.b64decode(open(here + "/eye_key.b64").read())))}
    with ProcessPoolExecutor(4) as ex:
        for sym, rows, note in ex.map(T.one, LX.FIXED):
            print("RES", sym, note, flush=True)
            al += [r for r in rows if r["cls"] == "FIRST" and (sym, r["fill"]) not in old]
        al.sort(key=lambda r: (r["fill"], r["sym"], r["line"]))
        n = len(al)
        random.Random(20270102).shuffle(al)
        wk, pick, by = set(), [], {}
        for r in al:
            w = pd.Timestamp(r["fill"]).strftime("%G%V")
            if w not in wk and len(pick) < 40:
                wk.add(w)
                pick.append(r | {"q": len(pick) + 1})
        for r in pick:
            by.setdefault(r["sym"], []).append(r)
        for out in ex.map(detail, by.items()):
            for o in out:
                enc(f"CH,{o['q']}", o)
    enc("KEY", [{k: r[k] for k in ("q", "sym", "dir", "line", "fill", "E", "risk", "st", "r")} for r in pick])
    print("RES signals", n, "picked", len(pick))


if __name__ == "__main__":
    main()
