"""Compares definitions of "first return" with the user's answers to charts 1-20. Prints no coin, date or result."""
import base64
import json
import os
import zlib

os.environ["SYM"] = "2021-12-01:2027-01-01"
import ml.paper.ideas_test as I  # noqa: E402
from ml.frozen import first_ret as F  # noqa: E402

pd, EN = I.pd, I.EN
I.setup()
here = os.path.dirname(os.path.abspath(__file__))
key = [r for r in json.loads(zlib.decompress(base64.b64decode(open(here + "/eye_key.b64").read()))) if r["q"] <= 20]
ans = {r["q"]: r for r in map(json.loads, open(here + "/eye_answers.jsonl"))}
sy = pd.read_csv(I.L.D.OUTD / "symbols.csv").set_index("sym")
for r in key:
    m5, h = I.load(r["sym"], sy)
    pre = EN.prep(h, m5)
    C, H, L = h.close.values, h.high.values, h.low.values
    k = int(h.index.searchsorted(pd.Timestamp(r["fill"], tz="UTC").floor("h"))) - 1
    a = ans[r["q"]]
    for eh, ea in ((12, 2.0), (12, 1.0), (24, 2.0)):
        EN.EST_H, EN.EST_ATR = eh, ea
        o = []
        for Z in (0.5, 0.75, 1.0, 1.5):
            b, u = F.state(C, H, L, r["line"], pre["b5"], pre["a1h"], r["dir"], max(k - 24 * 90, 1), k, Z)
            o.append("no break" if b is None else f"{(k - b) / 24:.1f}d " + ("FIRST" if u is None else f"used {(k - u[0]) / 24:.1f}d {u[1]}"))
        print("CHK", r["q"], a["answer"], a["reason"][:13], f"| est {eh}h {ea} |", " ; ".join(o), flush=True)
