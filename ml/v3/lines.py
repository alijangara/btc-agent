"""v3 point-in-time lines (pre-registered 2026-12-14).

Green lines (daily): rebuilt after every UTC daily close from confirmed pivots (pivot on day i known at close of i+10).
Red lines (1-hour): activated hourly from confirmed pivots (bar i known at close of bar i+24) in the trailing 3 years,
inside each zone of the green set in force; price fixed at activation.

Also v2-mode builders that reproduce v2's full-period lines exactly (used by the regression test).
"""
import numpy as np
import pandas as pd

from ..swing_levels import levels, pivots

G_N, G_TOL, G_GAP, G_MIN = 10, 0.015, 0.15, 2
R_N, R_TOL, R_GAP, R_MIN = 24, 0.005, 0.025, 3
STEADY_MARGIN = 2
RED_WINDOW = pd.Timedelta(days=3 * 365)


# ---------------------------------------------------------------- clustering helpers
def candidates(px, kind, tol):
    """All clusters 'around each pivot' as in v2 levels(): (score, median, count, mixed, order).
    px, kind: arrays in pivot (time) order."""
    if len(px) == 0:
        return []
    order = np.argsort(px, kind="stable")
    sp, sk = px[order], kind[order]
    hi_cum = np.concatenate([[0], np.cumsum(sk == 1)])
    lo_cum = np.concatenate([[0], np.cumsum(sk == -1)])
    out = []
    for j, c in enumerate(px):
        a = np.searchsorted(sp, c * (1 - tol) - 1e-12 * abs(c), "left")
        b = np.searchsorted(sp, c * (1 + tol) + 1e-12 * abs(c), "right")
        # exact v2 membership test |p/c - 1| <= tol on the boundary candidates
        while a < b and abs(sp[a] / c - 1) > tol:
            a += 1
        while b > a and abs(sp[b - 1] / c - 1) > tol:
            b -= 1
        while a > 0 and abs(sp[a - 1] / c - 1) <= tol:
            a -= 1
        while b < len(sp) and abs(sp[b] / c - 1) <= tol:
            b += 1
        n = b - a
        mixed = (hi_cum[b] - hi_cum[a]) > 0 and (lo_cum[b] - lo_cum[a]) > 0
        out.append((n + (1 if mixed else 0), float(np.median(sp[a:b])), n, mixed, j))
    out.sort(key=lambda x: -x[0])  # stable: ties keep pivot order, as v2
    return out


def score_at(px, kind, price, tol):
    if len(px) == 0:
        return 0
    m = np.abs(px / price - 1) <= tol
    n = int(m.sum())
    mixed = bool((kind[m] == 1).any() and (kind[m] == -1).any())
    return n + (1 if mixed else 0)


# ---------------------------------------------------------------- green lines
def green_pit(d, steady=True):
    """d: daily bars (UTC) from listing. Returns (sets, history):
    sets[D] = tuple of green prices in force after the close of day D (index into d);
    history = list of dicts {price, appeared (date), dropped (date or None)}."""
    piv = pivots(d, G_N)
    conf = sorted(((i + G_N, i, p, k) for i, p, k in piv), key=lambda x: x[0])
    n = len(d)
    sets, cur, hist, open_h = [], [], [], {}
    px_l, kd_l = [], []
    ci = 0
    prev_key = None
    for D in range(n):
        changed_pivots = False
        while ci < len(conf) and conf[ci][0] <= D:
            _, i, p, k = conf[ci]
            px_l.append(p)
            kd_l.append(k)
            ci += 1
            changed_pivots = True
        if changed_pivots or D == 0:
            px, kd = np.array(px_l, float), np.array(kd_l, int)
            cands = [c for c in candidates(px, kd, G_TOL) if c[2] >= G_MIN]
            if not steady:
                kept = []
                for sc, lv, cnt, mixed, _ in cands:
                    if all(abs(lv / c - 1) > G_GAP for c in kept):
                        kept.append(lv)
                new = sorted(kept)
            else:
                old = list(cur)
                old_score = {g: score_at(px, kd, g, G_TOL) for g in old}
                kept = list(old)
                added = []
                for sc, lv, cnt, mixed, _ in cands:
                    near = [g for g in kept if abs(lv / g - 1) <= G_GAP]
                    if not near:
                        kept.append(lv)
                        added.append(lv)
                        continue
                    if any(g in added for g in near):
                        continue
                    if all(sc >= old_score[g] + STEADY_MARGIN for g in near):
                        for g in near:
                            kept.remove(g)
                        kept.append(lv)
                        added.append(lv)
                new = sorted(kept)
            cur = new
        key = tuple(cur)
        if key != prev_key:
            day = d.index[D]
            for g in set(prev_key or ()) - set(key):
                hist[open_h.pop(g)]["dropped"] = day
            for g in set(key) - set(prev_key or ()):
                open_h[g] = len(hist)
                hist.append({"price": g, "appeared": day, "dropped": None})
            prev_key = key
        sets.append(key)
    return sets, hist


def zones_of(greens):
    g = sorted(greens)
    if not g:
        return [(0.0, float("inf"))]
    return [(0.0, g[0])] + list(zip(g[:-1], g[1:])) + [(g[-1], float("inf"))]


def zone_containing(greens, p):
    for lo, hi in zones_of(greens):
        if lo < p < hi:
            return lo, hi
    return None


# ---------------------------------------------------------------- red lines
def red_pit(h, green_hour, start_bar=0, state=None):
    """h: 1-hour bars from listing; green_hour(k) -> tuple of greens in force at bar k.
    Returns list of active lines: {p, act (first bar it can trigger), ret (bar or None), zlo, zhi, touches, born_t}.
    state (live, incremental): (last_bar, lines) returned by an earlier call on the same history up to last_bar.
    Events up to last_bar are not processed again; the result is identical to a full run (pivots and greens up to
    last_bar never change when bars are added)."""
    piv = pivots(h, R_N)
    idx = h.index
    end = len(h) - 1
    P_i = np.array([i for i, _, _ in piv], int)
    P_p = np.array([p for _, p, _ in piv], float)
    P_k = np.array([k for _, _, k in piv], int)
    P_known = P_i + R_N  # known from the close of bar i+24
    P_t = idx.values[P_i]
    order_known = np.argsort(P_known, kind="stable")
    # events: pivot becomes known, pivot leaves window, greens change
    win = RED_WINDOW.to_timedelta64()
    ev = set(int(x) for x in P_known if x <= end)
    leave_t = P_t + win
    leave_bar = np.searchsorted(idx.values, leave_t, "right")
    ev |= set(int(x) for x in leave_bar if x <= end)
    last_g = None
    gchange = []
    # greens change only at day boundaries: scan first bar of each day
    day_first = np.flatnonzero(np.r_[True, idx.normalize()[1:] != idx.normalize()[:-1]])
    for k in day_first:
        g = green_hour(int(k))
        if g != last_g:
            gchange.append(int(k))
            last_g = g
    ev |= set(gchange)
    gset = set(gchange)
    known_at = {}
    for j in range(len(P_i)):
        known_at.setdefault(int(P_known[j]), []).append(j)
    leave_at = {}
    for j in range(len(P_i)):
        leave_at.setdefault(int(leave_bar[j]), []).append(j)
    if state is not None:
        import copy
        done_bar, active = state[0], copy.deepcopy(state[1])
        ev = sorted(e for e in ev if e > done_bar and e >= start_bar)
    else:
        ev = sorted(e for e in ev if e >= start_bar)
        active = []  # dicts
    for k in ev:
        g = green_hour(k)
        tnow = idx.values[k]
        if k in gset:
            for ln in active:
                if ln["ret"] is None and zone_containing(g, ln["p"]) is None:
                    ln["ret"] = k
        zs = zones_of(g)
        if k in gset:
            todo = zs
        else:
            ch = [P_p[j] for j in known_at.get(k, []) + leave_at.get(k, [])]
            todo = [z for z in zs if any(z[0] < x < z[1] for x in ch)]
        if not todo:
            continue
        m = (P_known <= k) & (P_t >= tnow - win)
        if not m.any():
            continue
        live = [ln["p"] for ln in active if ln["ret"] is None]
        qual = []
        for lo, hi in todo:
            mz = m & (P_p > lo) & (P_p < hi)
            if mz.sum() < R_MIN:
                continue
            sel = np.flatnonzero(mz)
            for sc, lv, cnt, mixed, j in candidates(P_p[sel], P_k[sel], R_TOL):
                if cnt < R_MIN or not lo < lv < hi:
                    continue
                qual.append((sc, int(sel[j]), lv, cnt, lo, hi))
        if not qual:
            continue
        qual.sort(key=lambda x: (-x[0], x[1]))
        for sc, pj, lv, cnt, lo, hi in qual:
            if all(abs(lv / a - 1) > R_GAP for a in live):
                active.append({"p": lv, "act": k, "ret": None, "zlo": lo, "zhi": hi, "touches": cnt,
                               "born_t": idx[k]})
                live.append(lv)
    return active


# ---------------------------------------------------------------- v2 full-period lines (regression switch)
def v2_lines(h, d, start="2023-10-01"):
    """Exactly ml.bt_zones_all.run_coin's green and red lines."""
    i0d = d.index.searchsorted(pd.Timestamp(start, tz="UTC"))
    green = sorted(p for p, _, _ in levels(pivots(d.iloc[i0d:], 10), 0.015, 0.15, 2))
    w = h[start:]
    off = h.index.get_loc(w.index[0])
    allpiv = pivots(w, R_N)
    reds = []
    for lo, hi in zip(green[:-1], green[1:]):
        piv = [x for x in allpiv if lo <= x[1] <= hi]
        for p, c, _ in levels(piv, R_TOL, R_GAP, R_MIN):
            if not lo < p < hi:
                continue
            ix = sorted(i for i, q, _ in piv if abs(q / p - 1) <= R_TOL)
            reds.append({"p": p, "act": off + ix[min(R_MIN, len(ix)) - 1] + R_N, "ret": None, "zlo": lo, "zhi": hi,
                         "touches": c, "born_t": None})
    return tuple(green), reds
