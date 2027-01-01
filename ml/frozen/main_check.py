"""Agreement of the user's three rules in code with his 60 answers. Uses no result of any chart. A = distance (ATR) price must move away
after the breakout, Z = near zone (ATR), W = largest distance red line - major line in half bands, room: no green line between entry and target."""
import base64
import json
import os
import zlib
from concurrent.futures import ProcessPoolExecutor

os.environ["SYM"] = "2021-12-01:2027-01-01"
import ml.paper.ideas_test as I  # noqa: E402
from ml.frozen import first_ret as F  # noqa: E402

pd, EN = I.pd, I.EN
here = os.path.dirname(os.path.abspath(__file__)) + "/"
GRID = [(A, Z) for A in (0.25, 0.5, 1.0) for Z in (0.5, 0.75, 1.0)]


def geo(c):
    s, b, g = c["dir"], abs(c["E"] - 100), sorted(c["green"])
    m = g + [p + (w - p) * f for p, w in zip(g, g[1:]) for f in (1 / 3, 2 / 3)]
    return min((abs(v - 100) / b for v in m), default=99), not any(0 < s * (v - c["E"]) < 4 * b for v in g)


def coin(rs):
    """All charts of one coin in one process (two processes must not write the same cache file)."""
    return [one(r) for r in rs]


def one(r):
    I.setup()
    EN.EST_H, EN.EST_ATR = 12, 2.0
    m5, h = I.load(r["sym"], pd.read_csv(I.L.D.OUTD / "symbols.csv").set_index("sym"))
    pre = EN.prep(h, m5)
    C, H, L = h.close.values, h.high.values, h.low.values
    k = int(h.index.searchsorted(pd.Timestamp(r["fill"], tz="UTC").floor("h"))) - 1
    o = []
    for A, Z in GRID:
        b, u = F.state(C, H, L, r["line"], pre["b5"], pre["a1h"], r["dir"], max(k - 2160, 1), k, Z, r["E"], A)
        o.append(int(b is not None and u is None))
    return o


if __name__ == "__main__":
    job = []
    for n, key, ch, an in ((1, "eye_key.b64", "eye_charts.json", "eye_answers.jsonl"), (2, "eye2_key.b64", "eye2_charts.json", "eye2_answers.jsonl")):
        a = {r["q"]: r["answer"] for r in map(json.loads, open(here + an))}
        c = json.load(open(here + ch))
        for r in json.loads(zlib.decompress(base64.b64decode(open(here + key).read()))):
            if r["q"] in a:
                job.append((n, r["q"], a[r["q"]] == "take", geo(c[str(r["q"])]), {k: r[k] for k in ("sym", "fill", "line", "dir", "E")}))
    with ProcessPoolExecutor(4) as ex:
        job.sort(key=lambda j: j[4]["sym"])
        by = {}
        for j in job:
            by.setdefault(j[4]["sym"], []).append(j[4])
        st = [o for x in ex.map(coin, by.values()) for o in x]
    for j, o in zip(job, st):
        print("CHK", j[0], j[1], "take" if j[2] else "skip", o, f"W {j[3][0]:.1f} room {j[3][1]}")
    for i, (A, Z) in enumerate(GRID):
        for W in (1.0, 1.2, 1.5, 2.0, 99):
            for room in (0, 1):
                p = [bool(o[i]) and j[3][0] <= W and (j[3][1] or not room) for j, o in zip(job, st)]
                tt = sum(x and j[2] for x, j in zip(p, job))
                ts = sum(x and not j[2] for x, j in zip(p, job))
                print(f"AGR A {A} Z {Z} W {W} room {room}: agree {sum(x == j[2] for x, j in zip(p, job))}/60, his yes caught {tt}/19, his no taken {ts}/41")
