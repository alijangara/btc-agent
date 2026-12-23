"""Dry run of the live agent on a copy of its files: which trades does the frozen ledger book, and does it stay put?"""
import argparse
import shutil
from pathlib import Path

import pandas as pd

import ml.paper.live as L

L.chart = L.send = lambda *a, **k: None
src, dst = Path("data/paper"), Path("/tmp/lt")
shutil.copytree(src, dst, dirs_exist_ok=True)
L.OUT = dst
old = pd.read_csv(src / "trades.csv")
frame, k = pd.DataFrame, 0


def run():
    L.cycle(argparse.Namespace(syms="", workers=4))
    a = L.json.loads((dst / "app_data.json").read_text())
    print("RES run", a["errors"], len(a["positions"]), a["closed"], a["equity"], [p["base_sym"] for p in a["pending"]], [(c["key"], c["status"], c["when"]) for c in a["cancelled"]], flush=True)
    return pd.read_csv(dst / "trades.csv")


a = run()
cap0 = L.cap_open
L.cap_open = lambda f: cap0(f.sample(frac=1, random_state=5))
b = run()
m = old.merge(a, on="key", how="outer", suffixes=("_o", "_n"), indicator="side")
print("RES pend", [p["base_sym"] for p in __import__("json").loads((dst / "app_data.json").read_text())["pending"]], [(c["key"], c["status"], c["when"]) for c in __import__("json").loads((dst / "app_data.json").read_text())["cancelled"]])
for x in m[m.side != "both"].itertuples():
    print("RES", x.side, x.key, x.fill_t_o, x.fill_t_n, x.status_o, x.status_n, x.pnl_gbp_o, x.pnl_gbp_n)
c = a[a.status != "open"]
print("RES", a[a.status == "closed by user"][["key", "exit_t", "exit_px", "r1", "pnl_gbp"]].to_string().replace("\n", "\nZ RES "))
d = __import__("json").loads((dst / "app_data.json").read_text())
print("RES app", len(d["positions"]), len(d["pending"]), len(d["cancelled"]), len(d["history"]), d["equity"], d["errors"])
print(f"RES new: closed {len(c)} wins {(c.r1 > 0).sum()} pnl {c.pnl_gbp.sum():.2f} open {(a.status == 'open').sum()} dup {a.key.duplicated().sum()}; "
      f"second run same trades: {set(a.key) == set(b.key)}")
t, e = pd.to_datetime(a.fill_t, utc=True), pd.to_datetime(a.exit_t, utc=True).where(a.status != "open")
n = [((t <= q) & (e.isna() | (e > q))).sum() for q in t[t >= L.CAP_FROM]]
print("RES most open at once", max(n))
