"""Read-only: zone_test (reversal part) and C2 on the coins that are not among the 53 (criteria in notes/year_search_2026-12-31.md)."""
from concurrent.futures import ProcessPoolExecutor

import ml.paper.green_check as G
import ml.paper.zone_test as Z

L = Z.L


def main():
    u = Z.pd.read_csv("data/paper/universe_2026-12.csv").sym
    L.FIXED = [s for s in u if s not in set(L.FIXED)]
    print("RES coins", len(L.FIXED), flush=True)
    Z.main()
    head = False
    with ProcessPoolExecutor(4) as ex:
        for z, sym, (_, out, note) in ex.map(G.job, [(s, z) for s in L.FIXED for z in (0.0, -.07, .07)]):
            for r in out:
                if r["v"] != "C2":
                    continue
                r = {"shift": z} | r
                if not head:
                    print("C2V," + ",".join(r))
                    head = True
                print("C2V," + ",".join(f"{v:.6g}" if isinstance(v, float) else str(v) for v in r.values()), flush=True)


if __name__ == "__main__":
    main()
