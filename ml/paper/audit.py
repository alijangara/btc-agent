"""Independent audit of the paper account (written separately from the engine on purpose).

1. Market check: for every trade, Binance 1-minute bars from the fill to the exit (or now) are fetched and the trade is
   re-simulated with the written rules (stop S; at +1R close half and move the stop to +0.3R; then trail 0.7R behind
   the best price; target T if any; on the fill bar only the stop is checked; stop exits fill at the stop or at the
   bar's open if price gapped through it).
2. Money check: R after costs (entry 0.02%, limit exit 0.02%, stop exit 0.07%, shorts 0.01% per 8h), then
   P&L = R x 1% of realised equity at the fill, equity = GBP 1,000 + sum of P&L, open trades at the last price.
python -m ml.paper.audit  -> data/ml/v3/out/paper_audit.csv, paper_audit.md
"""
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

P = Path("data/paper")
OUT = Path("data/ml/v3/out")
API = ["https://data-api.binance.vision/api/v3/klines", "https://api.binance.com/api/v3/klines"]
FEE_L, FEE_S, FUND8 = 0.0002, 0.0007, 0.0001


def klines(sym, start, end):
    rows, t = [], int(start.timestamp() * 1000)
    end_ms = int(end.timestamp() * 1000)
    while t < end_ms:
        for u in API:
            try:
                r = requests.get(u, params={"symbol": sym, "interval": "1m", "startTime": t, "endTime": end_ms,
                                            "limit": 1000}, timeout=30)
                if r.ok:
                    k = r.json()
                    break
            except Exception:
                pass
        else:
            raise RuntimeError("no data " + sym)
        if not k:
            break
        rows += k
        t = k[-1][0] + 60_000
        time.sleep(0.05)
    df = pd.DataFrame([[pd.Timestamp(x[0], unit="ms", tz="UTC"), *map(float, x[1:5])] for x in rows],
                      columns=["t", "o", "h", "l", "c"])
    return df[df.t + pd.Timedelta("1min") <= pd.Timestamp.now(tz="UTC")]


def sim(s, E, S, T, bars):
    R = abs(E - S)
    one = E + s * R
    stop, half, best, part_t = S, False, None, None
    for i, b in enumerate(bars.itertuples()):
        fav, adv = (b.h, b.l) if s == 1 else (b.l, b.h)
        hit = adv <= stop if s == 1 else adv >= stop
        if hit:
            px = min(stop, b.o) if s == 1 else max(stop, b.o)
            st = "stop" if not half else ("trail" if s * (stop - E) > 0.3 * R + 1e-9 * R else "be+0.3")
            return st, b.t, px, part_t
        if i == 0:
            continue
        reach_t = T is not None and (fav >= T if s == 1 else fav <= T)
        reach_1 = not half and (fav >= one if s == 1 else fav <= one)
        if not half and reach_t and not reach_1:
            return "target", b.t, T, None
        if reach_1:
            half, best, part_t = True, one, b.t
            stop = E + s * 0.3 * R
        if half:
            best = max(best, b.h) if s == 1 else min(best, b.l)
            if reach_t:
                return "target", b.t, T, part_t
            tr = best - s * 0.7 * R
            stop = max(stop, tr) if s == 1 else min(stop, tr)
    return "open", None, None, part_t


def r_after_costs(s, E, S, st, px, ft, et, pt):
    R = abs(E - S)
    half = pt is not None and not pd.isna(pt)
    leg = s * (px - E) / R
    gross = 0.5 * 1.0 + 0.5 * leg if half else leg
    ex = FEE_S if st in ("stop", "trail", "be+0.3") else FEE_L
    cost = FEE_L * E / R + ((0.5 * FEE_L + 0.5 * ex) if half else ex) * E / R
    fund = 0.0
    if s == -1:
        h1 = ((pt if half else et) - ft).total_seconds() / 3600
        h2 = (et - pt).total_seconds() / 3600 if half else 0
        fund = FUND8 * (h1 + 0.5 * h2) / 8 * E / R
    return gross - cost - fund


def main():
    t = pd.read_csv(P / "trades.csv")
    app = json.loads((P / "app_data.json").read_text())
    for c in ("fill_t", "exit_t", "partial_t"):
        t[c] = pd.to_datetime(t[c], utc=True, errors="coerce")
    rows = []
    for x in t.itertuples():
        T = None if pd.isna(x.T) else float(x.T)
        R = abs(x.E - x.S)
        if T is not None and x.dir * (T - x.E) <= 0:
            T = None
        end = (x.exit_t + pd.Timedelta("10min")) if x.status != "open" else pd.Timestamp.now(tz="UTC")
        bars = klines(x.base_sym, x.fill_t.floor("min"), end)
        thr = max(0.0002 * x.E, 0.0)
        fb = bars[bars.t >= x.fill_t.floor("5min")].head(5)
        entry_ok = bool(((fb.l <= x.E - thr) if x.dir == 1 else (fb.h >= x.E + thr)).any())
        b = bars[bars.t >= x.fill_t.floor("5min")]
        # start at the first 1m bar that trades through the entry
        hitE = (b.l <= x.E) if x.dir == 1 else (b.h >= x.E)
        b = b[hitE.cumsum() > 0]
        st, et, px, pt = sim(int(x.dir), x.E, x.S, T, b)
        r_me = r_after_costs(int(x.dir), x.E, x.S, st, px, x.fill_t, et, pt) if st != "open" else np.nan
        last = float(bars.c.iloc[-1]) if len(bars) else np.nan
        rows.append({"sym": x.base_sym, "dir": x.dir, "fill_t": x.fill_t, "entry_traded": entry_ok,
                     "agent_status": x.status, "audit_status": st, "agent_exit_t": x.exit_t, "audit_exit_t": et,
                     "agent_exit_px": x.stop_fill_1m if x.status in ("stop", "trail", "be+0.3") and
                     not pd.isna(x.stop_fill_1m) else (x.exit_px if not pd.isna(x.exit_px) else np.nan),
                     "audit_exit_px": px, "agent_partial": x.partial_t, "audit_partial": pt,
                     "agent_r": x.r1, "audit_r": r_me, "agent_r_open": x.r_open,
                     "audit_r_open": (0.5 + 0.5 * x.dir * (last - x.E) / R if pt is not None else
                                      x.dir * (last - x.E) / R) if st == "open" else np.nan,
                     "risk_gbp": x.risk_gbp, "pnl_gbp": x.pnl_gbp})
    a = pd.DataFrame(rows)
    # money, recomputed from the agent's R (and separately from the audit's R)
    a = a.sort_values("fill_t").reset_index(drop=True)

    def account(col):
        pnl = pd.Series(np.nan, index=a.index)
        risk = pd.Series(np.nan, index=a.index)
        for i, x in a.iterrows():
            done = a.index[(a.agent_status != "open") & (a.agent_exit_t <= x.fill_t) & pnl.notna()]
            eq = 1000 + pnl[done].sum()
            risk[i] = 0.01 * eq
            if x.agent_status != "open":
                pnl[i] = x[col] * 0.01 * eq
        return pnl, risk

    a["pnl_from_agent_r"], a["risk_recalc"] = account("agent_r")
    a["pnl_from_audit_r"], _ = account("audit_r")
    OUT.mkdir(parents=True, exist_ok=True)
    a.to_csv(OUT / "paper_audit.csv", index=False)
    closed = a[a.agent_status != "open"]
    same_st = (closed.agent_status == closed.audit_status).mean()
    dr = (closed.agent_r - closed.audit_r)
    eq_agent = 1000 + a.pnl_gbp.sum(skipna=True)
    eq_recalc = 1000 + a.pnl_from_agent_r.sum(skipna=True)
    eq_audit = 1000 + a.pnl_from_audit_r.sum(skipna=True)
    op = a[a.agent_status == "open"]
    md = [
        "# Paper account audit", "",
        f"Trades: {len(a)} ({len(closed)} closed, {len(op)} open). Entry price actually traded through: "
        f"{int(a.entry_traded.sum())}/{len(a)}.",
        f"Exit type same as independent 1m re-simulation: {same_st:.0%} ({int((closed.agent_status == closed.audit_status).sum())}/{len(closed)}).",
        f"R per closed trade: agent {closed.agent_r.mean():+.3f}, audit {closed.audit_r.mean():+.3f}; "
        f"median |difference| {dr.abs().median():.3f}R, largest {dr.abs().max():.3f}R.",
        f"Total R: agent {closed.agent_r.sum():+.2f}, audit {closed.audit_r.sum():+.2f}.",
        f"Equity (realised): app {app['equity']:.2f}; agent's P&L summed {eq_agent:.2f}; recomputed from agent R "
        f"{eq_recalc:.2f}; from audit R {eq_audit:.2f}.",
        f"Wins: app {app['wins']}, recount {int((closed.agent_r > 0).sum())}. Closed: app {app['closed']}, recount {len(closed)}.",
        f"Open trades R now: agent {op.agent_r_open.sum():+.2f} (at last scan), audit {op.audit_r_open.sum():+.2f} (latest 1m close).",
        "", "Differences in exit type:", ""]
    diff = closed[closed.agent_status != closed.audit_status]
    md += [f"- {r.sym} {r.dir:+d} fill {r.fill_t:%d %b %H:%M}: agent {r.agent_status} {r.agent_r:+.2f}R at "
           f"{r.agent_exit_t:%d %b %H:%M}; audit {r.audit_status} {r.audit_r:+.2f}R at "
           f"{(r.audit_exit_t.strftime('%d %b %H:%M') if not pd.isna(r.audit_exit_t) else '-')}" for r in diff.itertuples()]
    (OUT / "paper_audit.md").write_text("\n".join(md))
    print("\n".join(md))
    print(closed[["sym", "dir", "agent_status", "audit_status", "agent_r", "audit_r", "agent_exit_px",
                  "audit_exit_px"]].round(4).to_string())


if __name__ == "__main__":
    main()
