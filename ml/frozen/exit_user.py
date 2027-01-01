"""Exit asked by the user (1 Jan 2027): at +0.7R stop to +0.2R, at +0.9R half closed, rest closed at +1.9R. Compared with 2R.
On the 40 charts of the second eye test and on all real first returns. Fixed before the run, one variant.
5m bars; the stop counts first inside a bar; a moved stop works from the next bar; nothing but the stop counts in the entry bar; fees as elsewhere."""
import base64
import json
import os
import zlib
from concurrent.futures import ProcessPoolExecutor

from ml.frozen import main_test as M  # first: sets the period

from ml.bt_strategy import FEE_LIM, FEE_STOP

T, I, LX, pd, np = M.T, M.I, M.LX, M.pd, M.T.np
here = os.path.dirname(os.path.abspath(__file__)) + "/"


def run(o, h, l, i, s, E, R, n):
    """(net R, gross R, path) of the user's exit."""
    c, stop, half, moved, got, fee = E / R, -1.0, False, False, 0.0, FEE_LIM
    for j in range(i, n):
        hi, lo, op = (s * ((h if s == 1 else l)[j] - E) / R, s * ((l if s == 1 else h)[j] - E) / R, s * (o[j] - E) / R)
        q = .5 if half else 1.0
        if lo <= stop:
            g = got + q * (stop if j == i else min(stop, op))
            return g - c * (fee + q * FEE_STOP), g, ("half+" if half else "") + ("stop0.2" if moved else "stop")
        if j == i:
            continue
        if not half and hi >= .9:
            half, got, fee, q = True, .45, fee + .5 * FEE_LIM, .5
        if half and hi >= 1.9:
            g = got + .95
            return g - c * (fee + .5 * FEE_LIM), g, "full"
        if hi >= .7:
            stop, moved = .2, True
    return np.nan, np.nan, "open"


def one(sym):
    _, rows, note = M.one(sym)
    m5, _ = I.load(sym, pd.read_csv(LX.D.OUTD / "symbols.csv").set_index("sym"))
    o, h, l, n = m5.open.values, m5.high.values, m5.low.values, len(m5)
    rows = [r for r in rows if r["cls"] == "FIRST"]
    for r in rows:
        i = int(m5.index.searchsorted(pd.Timestamp(r["fill"], tz="UTC")))
        r["r2"], r["g2"] = r["r"], r["gross"]
        r["rx"], r["gx"], r["path"] = run(o, h, l, i, r["dir"], r["E"], r["risk"] / 100 * r["E"], n)
    return sym, rows, note


def main():
    I.setup()
    al = []
    with ProcessPoolExecutor(4) as ex:
        for sym, rows, note in ex.map(one, LX.FIXED):
            print("RES", sym, note, flush=True)
            al += rows
    x = pd.DataFrame(al)
    a = {r["q"]: r["answer"] for r in map(json.loads, open(here + "eye2_answers.jsonl"))}
    key = json.loads(zlib.decompress(base64.b64decode(open(here + "eye2_key.b64").read())))
    g = []
    for r in key:
        m = x[(x.sym == r["sym"]) & (x.fill == r["fill"]) & (x.dir == r["dir"]) & ((x.line / r["line"] - 1).abs() < 1e-9)].iloc[0]
        g.append((r["q"], a[r["q"]], m.r2, m.rx, m.path))
        print(f"ONE {r['q']} {a[r['q']]} 2R {m.r2:+.2f} user {m.rx:+.2f} {m.path}")
    for k in ("take", "skip"):
        v = [z for z in g if z[1] == k]
        print(f"SUM {k} {len(v)}: 2R {sum(z[2] for z in v):+.2f}R, user exit {sum(z[3] for z in v):+.2f}R")
    x = x[x.rx.notna()].copy()
    x["fill"] = pd.to_datetime(x.fill)
    u = (x.W <= 1.2) & x.room
    for nm, f in (("all first returns", x.W > -1), ("with the user's rules", u)):
        for e in ("2", "x"):
            T.show(f"{nm} exit {e}", x[f].assign(r=x["r" + e], gross=x["g" + e]))
    print("SUM paths", x.path.value_counts(normalize=True).round(3).to_dict())


if __name__ == "__main__":
    main()
