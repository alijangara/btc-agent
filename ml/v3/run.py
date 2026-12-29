"""v3 point-in-time run (pre-registered 2026-12-14).
python -m ml.v3.run [--cut 2025-06-30] [--syms A,B,...] [--versions primary,secondary]   (sharded by SHARD/NSHARDS)
Outputs (data/ml/v3/out/): v3_rec_<tag>_<k>.parquet (every signal record), v3_lines_<tag>_<k>.parquet (red lines),
v3_green_<tag>_<k>.parquet (green line history), v3_diag_<tag>_<k>.parquet (per-instrument diagnostics),
v3_match_<tag>_<k>.parquet (v2 green match rate by date).
In --cut mode the per-trade R is removed from the output (acceptance test compares trade lists only).
"""
import argparse
import io
import os
import time
import traceback
import zipfile
import zlib

import numpy as np
import pandas as pd

from ..bt_strategy import FEE_LIM, FEE_STOP, PART_FRAC, PART_R
from . import engine as EN
from .data import API, ARCH, DATA_END, OUTD, TMP, get, rel_get
from . import lines as LN_
from .lines import G_TOL, green_pit, red_pit, v2_lines

AGG = {"open": "first", "high": "max", "low": "min", "close": "last"}
SIG_START = pd.Timestamp("2020-12-31T23:00Z")  # breakout candle closing at or after 2021-01-01 00:00
STOPS = ("stop", "trail", "be+0.3")


def load_inst(sym, seg_start, seg_end, cut=None):
    f = TMP / f"{sym}_5m.parquet"
    if not f.exists():
        rel_get(f"{sym}_5m.parquet", TMP)
    m5 = pd.read_parquet(f)
    m5["t"] = pd.to_datetime(m5.t, utc=True)
    m5 = m5.set_index("t").sort_index()
    m5 = m5[(m5.index >= pd.Timestamp(seg_start, tz="UTC")) & (m5.index < pd.Timestamp(seg_end, tz="UTC") + pd.Timedelta("1D"))]
    m5 = m5[m5.index < (cut or DATA_END)]
    h = m5.resample("1h").agg(AGG).dropna()
    d = h.resample("1D").agg(AGG).dropna()
    if len(d) and d.index[-1] + pd.Timedelta("1D") > h.index[-1] + pd.Timedelta("1h"):
        d = d.iloc[:-1]
    return m5[["open", "high", "low", "close"]], h, d


def tick_of(sym, sy, m5):
    t = sy.tick.get(sym)
    if t is not None and not pd.isna(t) and t > 0:
        return float(t)
    u = np.unique(np.round(m5.close.values[-5000:], 12))
    dd = np.diff(u)
    dd = dd[dd > 0]
    return float(dd.min()) if len(dd) else 0.0


def one_minute(sym, status, bar_t):
    ms = int(bar_t.timestamp() * 1000)
    if status != "archive only":
        r = get(f"{API}/klines", {"symbol": sym, "interval": "1m", "startTime": ms, "endTime": ms + 5 * 60000 - 1,
                                  "limit": 10})
        if r.status_code == 200 and r.json():
            return [(x[0], float(x[1]), float(x[2]), float(x[3]), float(x[4])) for x in r.json()]
    day = bar_t.strftime("%Y-%m-%d")
    r = get(f"{ARCH}data/spot/daily/klines/{sym}/1m/{sym}-1m-{day}.zip")
    if r.status_code != 200:
        return []
    z = zipfile.ZipFile(io.BytesIO(r.content))
    df = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), header=None)
    t = df[0].astype("int64")
    t = np.where(t > 10 ** 14, t // 1000, t)
    m = (t >= ms) & (t < ms + 5 * 60000)
    return [(int(a), float(b), float(c), float(d_), float(e)) for a, b, c, d_, e in
            zip(t[m], df[1][m], df[2][m], df[3][m], df[4][m])]


def stop_fill(bars, s, level):
    """First 1-minute bar that trades through the stop level: its open if already through, else the worse of the
    level and the bar's close."""
    for _, o, hi, lo, c in bars:
        hit = lo <= level if s == 1 else hi >= level
        if hit:
            if (o <= level) if s == 1 else (o >= level):
                return o
            return min(level, c) if s == 1 else max(level, c)
    return None


LAST_SYN = []
STEP_LINES = False  # signals also on step lines in empty areas (ml.v3.lines.step_lines)


def run_version(inst, sym, m5, h, d, steady, uni_in, tick, pre, n_complete=None, lines_cache=None, red_state=None):
    """n_complete (live): number of complete hours in h (h may end with one still-open hour).
    lines_cache (live): (sets, hist, reds) computed earlier for the same complete hours, reused if given.
    red_state (live): (last_bar, reds) from an earlier hour; red lines are then updated incrementally (same result)."""
    if lines_cache is not None:
        sets, hist, reds = lines_cache
    else:
        sets, hist = green_pit(d, steady=steady)
    dpos = d.index.searchsorted(h.index.normalize(), "left") - 1
    empty = ()

    def green_hour(k):
        j = dpos[k]
        return sets[j] if j >= 0 else empty

    app = {}
    for x in hist:
        app.setdefault(x["price"], []).append(x["appeared"])

    def green_known(q, hk):
        t = h.index[hk].normalize()
        c = [a for a in app.get(q, []) if a < t]
        return max(c) if c else None

    if lines_cache is None:
        reds = red_pit(h if n_complete is None else h.iloc[:n_complete], green_hour, state=red_state)
    sig = int(h.index.searchsorted(SIG_START))
    use = reds
    if STEP_LINES:
        hc = h if n_complete is None else h.iloc[:n_complete]
        LAST_SYN[:] = LN_.step_lines(hc, green_hour, reds, EN.step_of)
        use = reds + LAST_SYN
    recs = EN.run(inst, h, m5, green_hour, use, mode="pit", sig_start_bar=sig,
                  in_universe=lambda ft: (ft.strftime("%Y-%m"), inst) in uni_in, tick=tick, green_known=green_known,
                  pre=pre, sig_end_bar=None if n_complete is None else n_complete - 1)
    return recs, sets, hist, reds, dpos


def placebo_lines(reds, sets, dpos, rng):
    """Each red line moved to a uniform random price inside its zone at activation (open zones bounded at the outer
    green x/÷ 1.5; no greens: median x/÷ 1.25), at least 2.5% from every real red line; activation unchanged."""
    real = np.array([x["p"] for x in reds])
    out, dropped = [], 0
    for x in reds:
        lo, hi = x["zlo"], x["zhi"]
        if lo <= 0 and np.isinf(hi):
            lo, hi = x["p"] / 1.25, x["p"] * 1.25
        elif lo <= 0:
            lo = hi / 1.5
        elif np.isinf(hi):
            hi = lo * 1.5
        for _ in range(1000):
            q = rng.uniform(lo, hi)
            if lo < q < hi and np.all(np.abs(q / real - 1) > 0.025):
                y = dict(x)
                y["p"] = float(q)
                out.append(y)
                break
        else:
            dropped += 1
    return out, dropped


def diag(inst, h, d, sets, dpos, v2g):
    k0 = int(h.index.searchsorted(SIG_START))
    hh = h.iloc[k0:]
    n_open = 0
    for k in range(k0, len(h)):
        j = dpos[k]
        g = sets[j] if j >= 0 else ()
        c = h.close.values[k]
        if not g or c > max(g) or c < min(g):
            n_open += 1
    days = [i for i in range(len(d)) if d.index[i] >= pd.Timestamp("2021-01-01", tz="UTC")]
    ch = sum(1 for i in days if i > 0 and sets[i] != sets[i - 1])
    row = {"inst": inst, "hours": len(hh), "hours_open_zone": n_open, "days": len(days), "days_changed": ch}
    match = []
    if v2g:
        for i in range(len(d)):
            if d.index[i] < pd.Timestamp("2023-10-01", tz="UTC"):
                continue
            g = sets[i - 1] if i > 0 else ()
            hit = sum(1 for v in v2g if any(abs(x / v - 1) <= G_TOL for x in g))
            match.append({"inst": inst, "date": d.index[i], "v2_lines": len(v2g), "matched": hit})
    return row, match


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cut")
    ap.add_argument("--syms")
    ap.add_argument("--versions", default="primary,secondary")
    ap.add_argument("--tag", default="")
    ap.add_argument("--lists", action="store_true", help="trade lists only: no 1-minute fetch, R removed")
    ap.add_argument("--placebo", type=int, default=0, help="placebo repetitions (primary, long-only)")
    a = ap.parse_args()
    k, n = int(os.environ.get("SHARD", 0)), int(os.environ.get("NSHARDS", 1))
    cut = pd.Timestamp(a.cut, tz="UTC") if a.cut else None
    lists = a.lists or cut is not None
    u = pd.read_csv(OUTD / "universe.csv")
    uni_in = set(zip(u[u["in"]].month, u[u["in"]].inst))
    insts = u[u["in"]].drop_duplicates("inst")[["inst", "sym", "seg_start", "seg_end"]]
    if a.syms:
        insts = insts[insts.sym.isin(a.syms.split(","))]
    insts = insts.sort_values("inst").iloc[k::n]
    sy = pd.read_csv(OUTD / "symbols.csv").set_index("sym")
    v2set = set(pd.read_csv("data/ml/bt_univ_list.csv").query("ok").sym)
    tag = a.tag or ("cut" if cut else "full")
    out = {v: [] for v in a.versions.split(",")}
    lines_out, green_out, diag_out, match_out, placebo_out = [], [], [], [], []
    t0 = time.time()
    for _, r in insts.iterrows():
        inst, sym = r.inst, r.sym
        try:
            m5, h, d = load_inst(sym, r.seg_start, r.seg_end, cut)
            if len(d) < 30:
                continue
            tick = tick_of(sym, sy, m5)
            pre = EN.prep(h, m5)
            delisted = (not cut) and m5.index[-1] < DATA_END - pd.Timedelta("1D")
            v2g = None
            if not cut and inst == sym and sym in v2set:
                v2g = list(v2_lines(h, d)[0])
            if a.placebo:
                sets, hist = green_pit(d, steady=True)
                dpos = d.index.searchsorted(h.index.normalize(), "left") - 1
                gh = (lambda kk: sets[dpos[kk]] if dpos[kk] >= 0 else ())
                reds = red_pit(h, gh)
                sig = int(h.index.searchsorted(SIG_START))
                rng = np.random.default_rng(zlib.crc32(inst.encode()))
                for rep in range(a.placebo):
                    pl, dropped = placebo_lines(reds, sets, dpos, rng)
                    rr = EN.run(inst, h, m5, gh, pl, mode="pit", sig_start_bar=sig,
                                in_universe=lambda ft: (ft.strftime("%Y-%m"), inst) in uni_in, tick=tick, pre=pre)
                    n_, s2 = 0, 0.0
                    for x in rr:
                        if x.get("dir") != 1:
                            continue
                        st = x.get("status")
                        if st == "open" and delisted:
                            R = abs(x["E"] - x["S"])
                            px = m5.close.values[-1]
                            hf = x.get("half_i")
                            g_ = (PART_FRAC * PART_R + (1 - PART_FRAC) * (px - x["E"]) / R) if hf is not None else (px - x["E"]) / R
                            c_ = FEE_LIM * x["E"] / R + ((PART_FRAC * FEE_LIM + (1 - PART_FRAC) * FEE_STOP) if hf is not None else FEE_STOP) * x["E"] / R
                            x["r"], st = g_ - c_, "delisted close"
                            x["_c"] = c_
                        if st in ("stop", "trail", "be+0.3", "target", "delisted close") and x.get("r") is not None:
                            R = abs(x["E"] - x["S"])
                            hf = x.get("half_i") is not None
                            stopx = st in ("stop", "trail", "be+0.3", "delisted close")
                            exf = FEE_STOP if stopx else FEE_LIM
                            c_ = FEE_LIM * x["E"] / R + ((PART_FRAC * FEE_LIM + (1 - PART_FRAC) * exf) if hf else exf) * x["E"] / R
                            n_ += 1
                            s2 += x["r"] - c_
                    placebo_out.append({"inst": inst, "rep": rep, "long_trades": n_, "sum_R_double": s2,
                                        "lines": len(pl), "dropped": dropped})
                print(inst, "placebo", a.placebo, f"{time.time() - t0:.0f}s", flush=True)
                continue
            for v in out:
                recs, sets, hist, reds, dpos = run_version(inst, sym, m5, h, d, v == "primary", uni_in, tick, pre)
                for x in recs:
                    x["version"], x["base_sym"], x["tick"] = v, sym, tick
                    if x.get("half_i") is not None:
                        x["partial_t"] = m5.index[int(x["half_i"])]
                    if x.get("status") == "open" and delisted:
                        E, S = x["E"], x["S"]
                        s = x["dir"]
                        R = abs(E - S)
                        px = m5.close.values[-1]
                        hf = x.get("half_i")
                        g = (PART_FRAC * PART_R + (1 - PART_FRAC) * s * (px - E) / R) if hf is not None else s * (px - E) / R
                        c = FEE_LIM * E / R + ((PART_FRAC * FEE_LIM + (1 - PART_FRAC) * FEE_STOP) if hf is not None else FEE_STOP) * E / R
                        x.update(r=g - c, status="delisted close", exit_t=m5.index[-1], exit_px=px)
                    if not lists and x.get("status") in STOPS:
                        level = x["S"] if (x["status"] == "stop" and x.get("half_i") is None) else x.get("exit_px")
                        bars = one_minute(sym, sy.status.get(sym), x["exit_t"])
                        x["stop_level"] = level
                        x["stop_fill_1m"] = stop_fill(bars, x["dir"], level) if bars else None
                        x["n_1m_bars"] = len(bars)
                    if lists:
                        x.pop("r", None)
                out[v] += recs
                for ln in reds:
                    lines_out.append({"inst": inst, "version": v, "p": ln["p"], "act_t": h.index[ln["act"]],
                                      "ret_t": h.index[ln["ret"]] if ln["ret"] is not None else None,
                                      "touches": ln["touches"], "zlo": ln["zlo"], "zhi": ln["zhi"]})
                for x in hist:
                    green_out.append({"inst": inst, "version": v, **x})
                if v == "primary" or len(out) == 1:
                    dr, mt = diag(inst, h, d, sets, dpos, v2g)
                    dr.update(version=v, delisted=delisted, first=m5.index[0], last=m5.index[-1])
                    diag_out.append(dr)
                    match_out += mt
            print(inst, {v: len(out[v]) for v in out}, f"{time.time() - t0:.0f}s", flush=True)
        except Exception:
            print(inst, "ERROR", traceback.format_exc().splitlines()[-3:], flush=True)
        finally:
            f = TMP / f"{sym}_5m.parquet"
            if f.exists():
                f.unlink()
    OUTD.mkdir(parents=True, exist_ok=True)

    def save(rows, name):
        if rows:
            df = pd.DataFrame(rows)
            for c in df.columns:
                if df[c].dtype == object:
                    df[c] = df[c].astype(str).where(df[c].notna(), None)
            df.to_parquet(OUTD / f"{name}_{tag}_{k}.parquet", compression="zstd")

    for v, rows in out.items():
        save(rows, f"v3_rec_{v}")
    save(lines_out, "v3_lines")
    save(green_out, "v3_green")
    save(diag_out, "v3_diag")
    save(match_out, "v3_match")
    save(placebo_out, "v3_placebo")


if __name__ == "__main__":
    main()
