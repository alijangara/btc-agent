"""Stage 0 of rules_2027-01-01.md: rebuild the old result, compare with the new code, look for knowledge of the future, count unclear bars."""
import os
import traceback
from concurrent.futures import ProcessPoolExecutor

os.environ["SYM"] = "2021-12-01:2027-01-01"
import ml.paper.ideas_test as I  # noqa: E402
from ml.frozen import base as B  # noqa: E402
from ml.v3 import data as D  # noqa: E402

np, pd, L, LN = I.np, I.pd, I.L, I.LN
START, END = pd.Timestamp("2021-12-01", tz="UTC"), pd.Timestamp("2027-01-01", tz="UTC")
_red = LN.red_pit
COINS = pd.read_csv("data/paper/universe_2026-12.csv").sym.tolist()


def closed(t):
    """Weekend, 25 and 26 December and 1 January of EVERY year, and 28 December 2026 as in the agent. The old list began in 2023."""
    return I.closed_day(t) or f"{t:%m-%d}" in ("12-25", "12-26", "01-01")


def key(x):
    return x["dir"], f"{pd.Timestamp(x['fill']):%Y-%m-%d %H:%M}", round(float(x["r"]), 4)


def netted(out):
    for x in out:
        g, f = B.gross_fee(x)
        x["r"] = g - f
    return out


def one(sym):
    res = {"sym": sym}
    try:
        I.setup()
        LN.red_pit = lambda *a, **k: []
        sy = pd.read_csv(L.D.OUTD / "symbols.csv").set_index("sym")
        m5, h = I.load(sym, sy)
        old = [r for r in I.one(sym)[1] if r["v"] == "C2"]
        d = B.daily(h)
        new = netted(B.trades(d, m5, B.levels_green(d), START, END, I.closed_day))
        a, b = {key(x) for x in old}, {key(x) for x in new}
        # only the past: cut the data at two random moments; every trade finished before must be the same
        rng, bad, cuts = np.random.default_rng(abs(hash(sym)) % 2**32 if False else sum(map(ord, sym))), [], 0
        t0 = max(START, h.index[0] + pd.Timedelta("200D"))
        for _ in range(3):
            if t0 >= h.index[-1]:
                break
            cut = t0 + (h.index[-1] - t0) * rng.random()
            hc, mc = h[h.index < cut.floor("h")], m5[m5.index < cut.floor("h")]
            dc = B.daily(hc)
            z = B.trades(dc, mc, B.levels_green(dc), START, END, I.closed_day)
            lim = dc.index[-1]
            f = lambda xs: {(x["dir"], x["fill"], x["exit"], round(x["E"], 10), x["st"]) for x in xs if x["exit"] < lim and x["st"] != "open"}
            bad += list(f(new) ^ f(z))
            cuts += 1
        # unclear bars, settled with 1m bars
        for x in new:
            if not x["amb"]:
                continue
            bar = x["exit"] if x["amb"] == "both" else x["fill"]
            x["m1"] = settle(sym, str(sy.status.get(sym, "")), bar, x)
        jump = (d.open / d.close.shift() - 1).abs()
        gaps = [(f"{t:%Y-%m-%d}", round(float(v), 2)) for t, v in jump[jump > .25].items() if t >= START]
        res |= {"old": len(old), "new": len(new), "only_old": len(a - b), "only_new": len(b - a), "cuts": cuts, "future": len(bad), "gaps": gaps, "first": f"{h.index[0]:%Y-%m-%d}", "last": f"{h.index[-1]:%Y-%m-%d %H}"}
        return res, new, old
    except Exception:
        return res | {"error": traceback.format_exc()[-400:].replace("\n", " | ")}, [], []


def settle(sym, status, bar, x):
    """Order of stop and target inside a 5m bar from 1m bars -> 'stop' | 'target' | 'neither' | 'unclear' | 'no data'."""
    bars = I.RN.one_minute(sym, status, bar) if hasattr(I, "RN") else L.RN.one_minute(sym, status, bar)
    if not bars:
        return "no data"
    s, inn = x["dir"], x["amb"] == "both"
    for _, o, hi, lo, c in bars:
        if not inn:
            if (lo <= x["E"] * (1 - B.THRU)) if s == 1 else (hi >= x["E"] * (1 + B.THRU)):
                inn = True
                if (lo <= x["S"]) if s == 1 else (hi >= x["S"]):
                    return "stop"
                if (hi >= x["T"]) if s == 1 else (lo <= x["T"]):
                    return "unclear"
            continue
        st, tg = ((lo <= x["S"]), (hi >= x["T"])) if s == 1 else ((hi >= x["S"]), (lo <= x["T"]))
        if st and tg:
            return "unclear"
        if st or tg:
            return "stop" if st else "target"
    return "neither"


def funding_months(sym):
    """Which futures funding files exist for a coin (no prices, no results)."""
    base = sym[:-4]
    for f in (sym, f"1000{sym}", f"1000000{sym}", f"1M{sym}", f"{base.replace('1000', '', 1)}USDT"):
        try:
            k, _ = D.s3_list(f"data/futures/um/monthly/fundingRate/{f}/")
        except Exception as e:
            return sym, "error", type(e).__name__, ""
        m = sorted(x.split("-fundingRate-")[1][:7] for x in k if x.endswith(".zip"))
        if m:
            return sym, f, m[0], m[-1]
    return sym, "none", "", ""


def main():
    I.setup()
    f53 = set(L.FIXED)
    head = False
    with ProcessPoolExecutor(4) as ex:
        for res, new, old in ex.map(one, COINS):
            print("RES", res, flush=True)
            for x in new:
                x = {"sym": res["sym"], "g53": int(res["sym"] in f53), "m1": ""} | x
                if not head:
                    cols = list(x)
                    print("CSV," + ",".join(cols))
                    head = True
                print("CSV," + ",".join(f"{x[c]:.8g}" if isinstance(x[c], float) else f"{x[c]:%Y-%m-%d %H:%M}" if isinstance(x[c], pd.Timestamp) else str(x[c]) for c in cols), flush=True)
            for x in old:
                print(f"OLD,{res['sym']},{x['dir']},{x['fill']},{x['r']:.5g},{x['st']}")
        for r in ex.map(funding_months, COINS):
            print("FUND," + ",".join(r), flush=True)


if __name__ == "__main__":
    main()
