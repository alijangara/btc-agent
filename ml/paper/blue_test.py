"""Read-only: red lines on a dashed blue line, direction from the green break, outside the Ichimoku cloud (user, 1 Jan 2027).
Fixed before the run: blue <= 0.1 step (distance of the red line to 1/3 or 2/3 of its green zone, as known before the entry);
brk = 1 (last daily break of a green line, <= 30 days old, points in the trade direction); cloud != 0 (entry outside the 1h cloud
9/26/52; 1 = right side, -1 = wrong side). Entries: R0 limit at the first return, Rf after a 1h pivot, RBf at FTC, T4/T12 rule C2 on
4h/12h bars. Target 2R, whole trade, after fees. Dec 2023 - Nov 2025 and Dec 2025 - Dec 2026 are shown apart."""
from concurrent.futures import ProcessPoolExecutor

import ml.paper.bridge_test as B
from ml.paper.near_test import ichi

np, pd, EN, L, I = B.np, B.pd, B.EN, B.L, B.I
B.TFS, B.OWN = (4, 12), ()
KEEP = ("R0", "Rf", "RBf", "T4", "T12")


def one(sym):
    _, out, note = B.one(sym)
    try:
        out = [r for r in out if r["v"] in KEEP]
        if not out:
            return sym, [], note
        S = B.STASH
        d, h, m5, reds, green = S["d"], S["h"], S["m5"], S["reds"], S["green"]
        for r in out:
            t, p = pd.Timestamp(r["fill"], tz="UTC"), r["line"]
            g = green[int(d.index.searchsorted(t.normalize())) - 1]
            k = int(h.index.searchsorted(t.floor("h"))) - 1
            lo, hi = max([v for v in g if v <= p], default=np.nan), min([v for v in g if v > p], default=np.nan)
            st = EN.step_of([q["p"] for q in reds if q["act"] <= k and (q["ret"] is None or q["ret"] > k)])
            x = [abs(np.log(p / (lo + (hi - lo) * f))) / np.log(1 + st) for f in (1 / 3, 2 / 3)]
            r["blue"] = 99.0 if np.isnan(x[0]) else min(x)
            a = int(m5.index.searchsorted(t))
            r["cloud"] = ichi(m5.iloc[max(0, a - 288 * 12):a + 1], t, r["E"], r["dir"], "1h")["cloud"]
        return sym, out, note + f" kept {len(out)}"
    except Exception as e:
        return sym, [], f"FAILED {type(e).__name__} {e}"


def main():
    I.setup()
    head = False
    with ProcessPoolExecutor(4) as ex:
        for sym, out, note in ex.map(one, L.FIXED):
            print("RES", sym, note, flush=True)
            for r in out:
                if not head:
                    print("CSV," + ",".join(r))
                    cols = list(r)
                    head = True
                print("CSV," + ",".join(f"{r[c]:.6g}" if isinstance(r[c], float) else str(r[c]) for c in cols), flush=True)


if __name__ == "__main__":
    main()
