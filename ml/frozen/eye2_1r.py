"""Question of the user (1 Jan 2027): how many of his "yes" charts reached 1:1 before the stop? Description only, no new rule."""
import base64
import json
import os
import zlib
from concurrent.futures import ProcessPoolExecutor

os.environ["SYM"] = "2021-12-01:2027-01-01"
import ml.paper.ideas_test as I  # noqa: E402

np, pd = I.np, I.pd
here = os.path.dirname(os.path.abspath(__file__)) + "/"


def coin(rs):
    I.setup()
    m5, _ = I.load(rs[0]["sym"], pd.read_csv(I.L.D.OUTD / "symbols.csv").set_index("sym"))
    out = []
    for r in rs:
        s, E = r["dir"], r["E"]
        R = abs(E - r["line"]) * 2
        i = int(m5.index.searchsorted(pd.Timestamp(r["fill"], tz="UTC")))
        x = m5.iloc[i:i + 288 * 90]
        fav = s * ((x.high if s == 1 else x.low).values - E) / R
        adv = s * ((x.low if s == 1 else x.high).values - E) / R
        st = np.flatnonzero(adv <= -1)
        st = int(st[0]) if st.size else len(x)
        st0 = 0 if st == 0 else st
        best = float(fav[1:st0].max()) if st0 > 1 else 0.0  # fill bar and stop bar not counted: order inside them unknown
        out.append((r["q"], best, float(fav[1:st0 + 1].max()) if st0 else 0.0, st0))
    return out


if __name__ == "__main__":
    a = {r["q"]: r["answer"] for r in map(json.loads, open(here + "eye2_answers.jsonl"))}
    by = {}
    for r in json.loads(zlib.decompress(base64.b64decode(open(here + "eye2_key.b64").read()))):
        by.setdefault(r["sym"], []).append(r)
    st = {r["q"]: r["st"] for v in by.values() for r in v}
    with ProcessPoolExecutor(4) as ex:
        res = sorted(o for x in ex.map(coin, by.values()) for o in x)
    for q, b, b2, n in res:
        print(f"ONE {q} {a[q]} {st[q]} best before stop {b:.2f}R (with stop bar {b2:.2f}R) after {n * 5 / 60:.1f}h")
    for k in ("take", "skip"):
        v = [b for q, b, _, _ in res if a[q] == k]
        print("SUM", k, len(v), {t: sum(x >= t for x in v) for t in (.5, 1, 1.5, 2)})
