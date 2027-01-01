"""1h bars before and after the entry of the charts the user took in the second eye test (results already open)."""
import base64
import json
import os
import zlib

os.environ["SYM"] = "2021-12-01:2027-01-01"
import ml.paper.ideas_test as I  # noqa: E402

np, pd = I.np, I.pd
here = os.path.dirname(os.path.abspath(__file__)) + "/"
I.setup()
a = {r["q"]: r["answer"] for r in map(json.loads, open(here + "eye2_answers.jsonl"))}
sy = pd.read_csv(I.L.D.OUTD / "symbols.csv").set_index("sym")
out = {}
for r in json.loads(zlib.decompress(base64.b64decode(open(here + "eye2_key.b64").read()))):
    if a[r["q"]] != "take":
        continue
    m5, h = I.load(r["sym"], sy)
    s, E, p = r["dir"], r["E"], r["line"]
    R = abs(E - p) * 2
    t = pd.Timestamp(r["fill"], tz="UTC")
    i = int(m5.index.searchsorted(t))
    x = m5.iloc[i:]
    st = np.flatnonzero((x.low <= E - R).values if s == 1 else (x.high >= E + R).values)
    tg = np.flatnonzero((x.high >= E + 2 * R).values if s == 1 else (x.low <= E - 2 * R).values)
    j = min([v[0] for v in (st, tg[tg > 0]) if len(v)])
    te = x.index[j]
    k, e = int(h.index.searchsorted(t.floor("h"))), int(h.index.searchsorted(te.floor("h")))
    b = h.iloc[max(0, k - 168):min(len(h), e + max(36, (e - k) // 3))]
    out[r["q"]] = {"sym": r["sym"], "dir": s, "fill": r["fill"], "exit": f"{te:%Y-%m-%d %H:%M}", "st": r["st"], "r": r["r"], "line": p, "E": E, "k": k - max(0, k - 168), "x": e - max(0, k - 168), "t0": f"{b.index[0]:%Y-%m-%d %H:%M}",
                   "bars": [[float(f"{v:.7g}") for v in z] for z in b[["open", "high", "low", "close"]].values.tolist()]}
s = base64.b64encode(zlib.compress(json.dumps(out).encode())).decode()
for i in range(0, len(s), 3000):
    print(f"AFT,{i // 3000},{s[i:i + 3000]}", flush=True)
