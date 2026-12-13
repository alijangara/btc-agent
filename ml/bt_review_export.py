"""Reviewer request (2026-12-13): rerun frozen v2 with logging only, plus two pre-registered runs (Part D).
For each coin of the universe (bt_univ_list ok):
  * data: repo files for the 20 original coins; for the others a fresh download (closed candles only), then cut to the
    data end of the original run. That end is found by trying the candle cut-offs around the time the original batch
    printed the coin (data/ml/review_caps.json) and keeping the one that reproduces every original row exactly.
  * runs: base (v2, logging fields), D1 GREEN_TARGETS=False, D2 GREEN_END=2025-06-30.
  * per-trade extras from 5m bars: excursions, partial, exit price, costs, fill quality, 90-day $ volume at fill.
python -m ml.bt_review_export K N  ->  data/ml/review_export_<K>.csv, data/ml/review_caps_<K>.csv
"""
import json
import sys
import time
import traceback
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from . import bt_strategy as S
from . import bt_zones_all as B
from .history import btc_hourly
from .zones_bo4h import OUT

D = OUT / "coin"
KEY = ["line", "dir", "break_t", "fill_t", "status", "r"]


def norm(df):
    x = df.copy()
    for c in KEY:
        if c not in x:
            x[c] = np.nan
    x["dir"] = x["dir"].astype(float)
    for c in ("break_t", "fill_t"):
        x[c] = pd.to_datetime(x[c], utc=True, format="mixed").astype(str)
    x["r"] = x["r"].round(10)
    x["line"] = x["line"].round(10)
    return x[KEY].fillna("NA").astype(str).reset_index(drop=True)


def run_variant(sym, **flags):
    old = {k: getattr(B, k) for k in flags}
    for k, v in flags.items():
        setattr(B, k, v)
    try:
        df, _, h, m5 = B.run_coin(sym)
    finally:
        for k, v in old.items():
            setattr(B, k, v)
    return df.drop(columns=["others"], errors="ignore"), h, m5


def enrich(df, m5, h1):
    if "r" not in df:
        return df
    dv = (h1.volume * h1.close).resample("1D").sum()
    vol90 = dv.rolling(90, min_periods=30).mean().shift(1)  # days before the fill day
    hi, lo, idx = m5.high.values, m5.low.values, m5.index
    out = []
    for _, t in df.iterrows():
        e = {}
        e["vol90_usd"] = vol90.reindex([t.fill_t.floor("D")]).iat[0] if pd.notna(t.get("fill_t")) else np.nan
        if pd.isna(t.get("r")):
            out.append(e)
            continue
        s, E, S_ = int(t.dir), t.E, t.S
        R = abs(E - S_)
        fi, ie = int(t.fill_i), int(t.exit_i)
        hf = None if pd.isna(t.half_i) else int(t.half_i)

        def ext(a, b, fav):
            seg_hi, seg_lo = hi[a:b + 1], lo[a:b + 1]
            if (s == 1) == fav:
                j = int(np.argmax(seg_hi)); px = seg_hi[j]
            else:
                j = int(np.argmin(seg_lo)); px = seg_lo[j]
            return s * (px - E) / R, (idx[a + j] - idx[fi]).total_seconds() / 3600

        e["worst_pre_partial_R"], e["worst_pre_partial_h"] = ext(fi, hf if hf is not None else ie, False)
        e["worst_all_R"], e["worst_all_h"] = ext(fi, ie, False)
        e["best_all_R"], e["best_all_h"] = ext(fi, ie, True)
        adv1 = lo[fi] if s == 1 else hi[fi]
        advh = lo[fi:fi + 12].min() if s == 1 else hi[fi:fi + 12].max()
        e["beyond_fillbar_pct"] = s * (E - adv1) / E * 100
        e["beyond_1h_pct"] = s * (E - advh) / E * 100
        if hf is not None:
            e["partial_t"], e["partial_px"] = idx[hf], E + s * S.PART_R * R
        xp = t.get("exit_px")
        if t.status == "stop" and hf is None:
            xp = S_
        if t.status == "open":
            xp = np.nan
        e["exit_px_final"] = xp
        if pd.notna(xp):
            gross = (S.PART_FRAC * S.PART_R + (1 - S.PART_FRAC) * s * (xp - E) / R) if hf is not None \
                else s * (xp - E) / R
            e["gross_R"], e["cost_R"] = gross, gross - t.r
            if hf is not None:
                e["trail_half_exit_R"] = s * (xp - E) / R
        out.append(e)
    return pd.concat([df.reset_index(drop=True), pd.DataFrame(out)], axis=1)


def main():
    k, n = int(sys.argv[1]), int(sys.argv[2])
    u = pd.read_csv(OUT / "bt_univ_list.csv")
    syms = u[u.ok].sym.tolist()[k::n]
    caps = json.loads((OUT / "review_caps.json").read_text())
    orig = pd.concat([pd.read_csv(OUT / f"bt_univ_{i}.csv") for i in range(4)])
    outs, caplog, t0 = [], [], time.time()
    for sym in syms:
        got = []
        try:
            cap = {"sym": sym}
            if not (D / f"{sym}_5m.csv.gz").exists():
                h1 = btc_hourly(datetime(2023, 6, 1, tzinfo=timezone.utc), "1h", sym)
                m5 = btc_hourly(datetime(2023, 9, 20, tzinfo=timezone.utc), "5m", sym)
                got = [D / f"{sym}_1h.csv.gz", D / f"{sym}_5m.csv.gz"]
                P = pd.Timestamp(caps[sym], tz="UTC")
                o = orig[orig.sym == sym]
                c5 = sorted({(P - pd.Timedelta(seconds=d)).floor("5min") - pd.Timedelta("5min") for d in (0, 30, 60, 90, 120, 180, 240)})
                ch = sorted({(P - pd.Timedelta(seconds=d)).floor("h") - pd.Timedelta("1h") for d in (0, 60, 120, 240, 360)})
                best = None
                for e5 in c5:
                    for eh in ch:
                        h1[["open", "high", "low", "close", "volume"]][:eh].to_csv(got[0], compression="gzip")
                        m5[["open", "high", "low", "close"]][:e5].round(8).to_csv(got[1], compression="gzip")
                        df, _, _ = run_variant(sym)
                        a, b = norm(o), norm(df)
                        ok = len(a) == len(b) and bool((a == b).all().all())
                        score = (a == b).all(axis=1).sum() if len(a) == len(b) else -abs(len(a) - len(b))
                        if best is None or score > best[0]:
                            best = (score, e5, eh, ok)
                        if ok:
                            break
                    if best[3]:
                        break
                _, e5, eh, ok = best
                h1[["open", "high", "low", "close", "volume"]][:eh].to_csv(got[0], compression="gzip")
                m5[["open", "high", "low", "close"]][:e5].round(8).to_csv(got[1], compression="gzip")
                cap.update(m5_end=e5, h1_end=eh, exact=ok, orig_rows=len(o))
            else:
                cap.update(m5_end="repo file", h1_end="repo file", exact=None)
            base, h, m5c = run_variant(sym)
            h1full = pd.read_csv(D / f"{sym}_1h.csv.gz", index_col=0, parse_dates=True)
            base = enrich(base, m5c, h1full)
            base["var"] = "base"
            d1, _, _ = run_variant(sym, GREEN_TARGETS=False)
            d1["var"] = "D1_no_green_targets"
            d2, _, _ = run_variant(sym, GREEN_END="2025-06-30")
            d2["var"] = "D2_green_frozen_2025-06-30"
            outs += [base, d1, d2]
            caplog.append(cap)
            nb = base.r.notna().sum() if "r" in base else 0
            print(sym, "exact" if cap.get("exact") else cap.get("exact"), "trades", nb, f"{time.time() - t0:.0f}s", flush=True)
        except Exception:
            print(sym, "ERROR", traceback.format_exc().splitlines()[-1], flush=True)
        finally:
            for f in got:
                f.unlink(missing_ok=True)
        if outs:
            pd.concat(outs).to_csv(OUT / f"review_export_{k}.csv", index=False)
            pd.DataFrame(caplog).to_csv(OUT / f"review_caps_{k}.csv", index=False)


if __name__ == "__main__":
    main()
