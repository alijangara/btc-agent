"""Opens the results of the second eye test and applies eye2_rules_2027-01-01.md."""
import base64
import json
import os
import zlib

import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
key = json.loads(zlib.decompress(base64.b64decode(open(here + "/eye2_key.b64").read())))
ans = {r["q"]: r for r in map(json.loads, open(here + "/eye2_answers.jsonl"))}
assert len(ans) == len(key) == 40
for r in sorted(key, key=lambda r: r["q"]):
    print(f"{r['q']:2d} {ans[r['q']]['answer']:4s} {r['sym']:12s} {'BUY' if r['dir'] == 1 else 'SELL':4s} {r['fill']} {r['st']:7s} {r['r']:+.2f}R | {ans[r['q']]['reason'][:60]}")
t = np.array([r["r"] for r in key if ans[r["q"]]["answer"] == "take"])
s = np.array([r["r"] for r in key if ans[r["q"]]["answer"] == "skip"])
d = t.mean() - s.mean()
x, rng = np.r_[t, s], np.random.default_rng(1)
p = np.mean([(y := rng.permutation(x))[:len(t)].mean() - y[len(t):].mean() >= d - 1e-12 for _ in range(20000)])
b = [rng.choice(t, len(t)).mean() - rng.choice(s, len(s)).mean() for _ in range(20000)]
for n, v in (("take", t), ("skip", s), ("all", x)):
    print(f"{n}: {len(v)} trades, {(v > 0).sum()} wins ({100 * (v > 0).mean():.0f}%), sum {v.sum():+.2f}R, average {v.mean():+.3f}R")
print(f"difference {d:+.3f}R, 95% {np.quantile(b, .025):+.2f}..{np.quantile(b, .975):+.2f}, permutation p {p:.3f}")
print("PASS" if len(t) >= 12 and len(s) >= 12 and t.mean() > 0 and d >= .3 and p < .1 else "FAIL")
