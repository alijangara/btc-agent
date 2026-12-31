"""v3 trading engine: v2 trade rules over time-varying lines.

mode="v2": v2 fills (first touch), static same-zone red targets, lines usable from their known bar.
mode="pit": trade-through entry fill, lines known at the fill, universe gate, retirement, signal start.
Stop fills from 1-minute bars, funding and cost variants are applied afterwards (ml.v3.post).
"""
import os
import numpy as np
import pandas as pd

from ..bt_strategy import simulate
from ..daily_nodes import atr
from .lines import zone_containing

BAND_K, CONF_ATR, TREND_LB, MIN_ROOM = 8.0, 1.0, 24, 1.5
THRU = 0.0002
# Filter switches (paper agent can turn them off; backtests keep both on). Off = the check is skipped, code kept.
USE_TREND = os.environ.get("USE_TREND", "1") != "0"
USE_ROOM = os.environ.get("USE_ROOM", "1") != "0"
FULL_R = None  # number: the whole trade closes at entry + FULL_R x R (fixed stop, no partial close, no trailing)
USE_TARGET = True  # False: no final target; half off at +1R, the rest only by the trailing stop


# "One return per line" rule (off by default). After a confirmed breakout the line is used up for that direction once
# price has come back into the zone [entry edge, entry edge + ONCE_ZONE x ATR(1h) at the breakout] and turned away:
# either the entry edge itself was touched, or a 1h close came 1 x ATR(1h) beyond the zone again without touching it.
ONCE = ""  # "" off, "dir" per direction, "any" one use for both directions
ONCE_ZONE = 0.5  # 0 = only a touch of the entry edge uses the line
ONCE_FROM = None  # live use: trades filled before this time are left alone
# Fix of 2026-12-23 (IOST): a breakout that dipped back before its confirmation gave no order, but if price then still
# moved 1 x ATR(1h) away, its next return uses the line up as well. Trades filled before ONCE_FIX_FROM keep the first form.
ONCE_FIX_FROM = None
ONCE_BACK = 0  # days of history before the line was recognised that also count (0 = none)
ONCE_BACK_FROM = None  # live use: trades filled before this time are judged without that older history
ATR_5M_1H = 0.25  # typical ATR(5m) / ATR(1h): band width for old hours that have no stored 5-minute bars


# Real breakouts only (off by default). A close beyond the band is a breakout only if price was settled on the other
# side before: at least EST_H hours there, and a 1h close at least EST_ATR x ATR(1h) beyond the band. A short poke
# through the band and back is then not a breakout of the line.
EST = False
EST_H, EST_ATR = 12, 2.0
EST_LOOK = 90  # days before a line was recognised, used to know on which side price was settled


# Confirmation by one step (off by default): after the breakout price must travel at least one "step" of the coin from
# the line before it returns to the entry. Step = usual distance between neighbouring red lines known at that moment.
CONF_STEP = False
CONF_FRAC = 1.0  # share of that step which is enough (0.8 for gold/forex, user 29 Dec 2026)
CONF_LOOSE = False  # study only: a touch of the entry before the step is reached does not end the breakout
CONF_LOOSE_FROM = None  # only for breakout candles closing at or after this time (None: all)
STEP_DEFAULT = 0.037  # median over the coins (23 Dec 2026), for coins with fewer than 4 active red lines


def step_of(prices):
    x = np.diff(np.log(sorted(prices)))
    if len(x) < 3:
        return STEP_DEFAULT
    return float(np.exp(np.median(x[x <= 2.5 * np.median(x)])) - 1)


# Green-zone rule (off by default): a signal lives only while price is in the zone between the two green lines around
# its red line. It ends for good at the first 1h close more than ZONE_OUT x the daily step beyond one of the two, or when
# there is no green line on one side of a coin with less than ZONE_AGE days of history at the breakout. An older coin
# (at its lowest or highest prices) is simply open on that side. Daily step = usual distance between neighbouring green lines of the coin.
ZONE = False
ZONE_OUT = 0.3
ZONE_FROM = None  # live use: trades filled before this time are left alone
ZONE_AGE = 730
ZONE_AGE_FROM = None  # live use: until this time every coin needed both green lines


def zone_end(green_hour, C, p, s, k, last, old=False):
    """(bar, reason) at which the signal of the breakout at bar k ends under the green-zone rule, or None."""
    q, seen, lim = p * (1 + s * 1e-9), None, None
    for j in range(k, last + 1):
        g = green_hour(j)
        if g is not seen:
            seen = g
            z = zone_containing(g, q)
            if z is None or not g or not old and (z[0] not in g or z[1] not in g):  # the outermost zones are open
                return j, "zone: no green line on one side"
            gap = np.diff(np.log(sorted(g)))
            st = float(np.exp(np.median(gap[gap <= 2.5 * np.median(gap)])) - 1) if len(gap) else 0.2
            lim = z[0] * (1 - ZONE_OUT * st), z[1] * (1 + ZONE_OUT * st)
        if not lim[0] <= C[j] <= lim[1]:
            return j, "zone: price left the green zone"
    return None


def breakouts(C, H, L, p, b5, a1h, k0, send):
    """Bars (and directions) of real breakouts from k0 on. Every real breakout has one return. Once price has moved
    1 x ATR(1h) away after a breakout, that breakout is spent: the next one in the same direction needs price to settle
    on the other side again first."""
    side = np.where(C[k0: send + 1] > p + b5[k0: send + 1], 1, np.where(C[k0: send + 1] < p - b5[k0: send + 1], -1, 0))
    est = run = start = 0
    far, goal, out = 0.0, None, []  # goal: price that spends the last breakout
    for i in range(len(side)):
        s, k = int(side[i]), i + k0
        if s != 0 and s != run:
            goal = None  # crossed back before moving away: that breakout is not spent
        if goal is not None and goal[0] * ((H[k] if goal[0] == 1 else L[k]) - goal[1]) >= 0:
            if est == -goal[0]:
                est = 0
            goal = None
        if s == 0:
            continue
        if s != run:
            run, start, far = s, k, 0.0
            if est == -s:
                out.append((k, s))
                goal = (s, p + s * (b5[k] + CONF_ATR * a1h[k]))
        if est != s:
            if a1h[k] > 0:
                far = max(far, (s * (C[k] - p) - b5[k]) / a1h[k])
            if k - start >= EST_H and far >= EST_ATR:
                est, goal = s, None
    return out


NEAR_WICK, NEAR_BACK = False, 1.0  # turned away: judged by a 1h close (False) or by any price (True), in ATR(1h) beyond the zone


NEAR_LIM = False  # True (OANDA agent): the first return ends at the real fill level, not at a mere touch of the entry


def second_return(lo, hi, start, s, edge, a, lim=None):
    """First 5m bar at which price, having come within ONCE_ZONE x ATR(1h) of the entry without touching it, was
    NEAR_BACK x ATR(1h) away from that zone again: the first return is over, a later touch would be the second."""
    x, f, e = (lo[start:], hi[start:], edge) if s == 1 else (-hi[start:], -lo[start:], -edge)
    t = np.flatnonzero(x <= (e if lim is None else s * lim))
    t = int(t[0]) if t.size else len(x)
    z = e + ONCE_ZONE * a
    i = np.flatnonzero(x[:t] <= z)
    if not i.size:
        return None
    j = np.flatnonzero(f[i[0] + 1: t] >= z + NEAR_BACK * a)
    return start + int(i[0]) + 1 + int(j[0]) if j.size else None


def near_miss(C, H, L, p, b, a, s, k, send, goal=None):
    """First bar at which price had come back into the zone next to the entry and turned away without touching it."""
    e = s * (p + s * b)
    x, f, c = (L if s == 1 else -H)[k + 1: send + 1], (H if s == 1 else -L)[k + 1: send + 1], s * C[k + 1: send + 1]
    t = np.flatnonzero(x <= e)
    t = int(t[0]) if t.size else len(x)
    z, i = e + ONCE_ZONE * a, 0
    for cond, step in ((f >= (e + CONF_ATR * a if goal is None else s * goal), 0), (c > z, 1), (x <= z, 0), ((f if NEAR_WICK else c) >= z + NEAR_BACK * a, 0)):
        w = np.flatnonzero(cond[i:t])
        if not w.size:
            return None
        i += int(w[0]) + step
    return k + 1 + i


def first_use(C, H, L, p, b5, a1h, k0, send, strict=False):
    """{direction: (bar at which the line was used up, "touch" or "near")}; whole history since the line is known."""
    side = np.where(C[: send + 1] > p + b5[: send + 1], 1, np.where(C[: send + 1] < p - b5[: send + 1], -1, 0))
    nz = np.flatnonzero(side != 0)
    nz = nz[nz >= k0]
    out, last = {}, 0
    for n_, k in enumerate(nz):
        if len(out) == 2:
            break
        s = int(side[k])
        if last == 0 or s == last:
            last = s
            continue
        last = s
        if s in out:
            continue
        edge, a = p + s * b5[k], a1h[k]
        x = (L if s == 1 else -H)[k + 1: send + 1]  # adverse extreme, direction-adjusted
        f = (H if s == 1 else -L)[k + 1: send + 1]
        c = s * C[k + 1: send + 1]
        e = s * edge
        if strict:
            t = np.flatnonzero(x <= e)
            t = int(t[0]) if t.size else len(x)
            g = np.flatnonzero(f[:t] >= e + CONF_ATR * a)
        else:  # until a close on the other side of the band: did price ever move away, and when did it come back?
            opp = nz[n_ + 1:][side[nz[n_ + 1:]] == -s]
            stop = int(opp[0]) - k if opp.size else len(x)
            g = np.flatnonzero(f[:stop] >= e + CONF_ATR * a)
            if g.size:
                t = np.flatnonzero(x[g[0] + 1:] <= e)
                t = int(g[0]) + 1 + int(t[0]) if t.size else len(x)
        if not g.size:
            continue  # price never moved away: not a real breakout, the line is still fresh
        if ONCE_ZONE > 0:
            z = e + ONCE_ZONE * a
            i = int(g[0])
            away = np.flatnonzero(c[i:t] > z)
            if away.size:
                i += int(away[0]) + 1
                inz = np.flatnonzero(x[i:t] <= z)
                if inz.size:
                    i += int(inz[0])
                    back = np.flatnonzero(c[i:t] >= z + a)
                    if back.size:
                        out[s] = (int(k + 1 + i + back[0]), "near")
                        continue
        if t < len(x):
            out[s] = (int(k + 1 + t), "touch")
    return out


def prep(h, m5):
    a1h = atr(h)
    b5 = BAND_K * atr(m5).resample("1h").mean().rolling(24, min_periods=1).mean().reindex(h.index).ffill()
    M1 = (h.high.rolling(108).max() + h.low.rolling(108).min()) / 2
    h1t = np.where((h.close > M1) & (M1 >= M1.shift(TREND_LB)), 1,
                   np.where((h.close < M1) & (M1 <= M1.shift(TREND_LB)), -1, 0))
    return {"a1h": a1h.values, "b5": b5.values, "h1t": h1t}


def first_fill(lo, hi, start, s, lim, stop_at=None):
    n = len(lo) if stop_at is None else min(len(lo), stop_at)
    i, step = start, 4096
    while i < n:
        j = min(n, i + step)
        nz = np.flatnonzero(lo[i:j] <= lim) if s == 1 else np.flatnonzero(hi[i:j] >= lim)
        if nz.size:
            return i + int(nz[0])
        i, step = j, step * 2
    return None


def run(sym, h, m5, green_hour, reds, mode="v2", sig_start_bar=0, in_universe=None, tick=0.0, green_known=None,
        pre=None, sig_end_bar=None):
    """sig_end_bar (live use): last complete hour. Breakouts and confirmations are only read up to it, so a still-open
    hour can never create or confirm a signal; fills and exits still use every complete 5-minute bar."""
    pre = pre or prep(h, m5)
    a1h, b5, h1t = pre["a1h"], pre["b5"], pre["h1t"]
    C, H, L = h.close.values, h.high.values, h.low.values
    hidx, midx = h.index, m5.index
    mlo, mhi = m5.low.values, m5.high.values
    end = len(h) - 1
    send = end if sig_end_bar is None else min(end, sig_end_bar)
    pit = mode == "pit"
    recs = []
    b5x = b5
    if EST or (ONCE and ONCE_BACK):
        b5x = np.where(np.isnan(b5), BAND_K * ATR_5M_1H * pd.Series(a1h).rolling(24, min_periods=1).mean().values, b5)

    def target(s, E, hk, line):
        g = green_hour(hk)
        if pit:
            z = zone_containing(g, line["p"])
            lo, hi = z if z else (line["p"], line["p"])
            cand = [(x["p"], x["p"] - s * b5[hk], "red", x) for x in reds
                    if x is not line and x["act"] <= hk and (x["ret"] is None or x["ret"] > hk) and lo < x["p"] < hi]
        else:
            cand = [(x["p"], x["p"] - s * b5[hk], "red", x) for x in reds
                    if x is not line and x["zlo"] == line["zlo"] and x["zhi"] == line["zhi"] and x["act"] <= hk
                    and x["p"] != line["p"]]
        cand += [(q, q - s * b5[hk], "green", None) for q in g]
        ahead = [c for c in cand if s * (c[0] - E) > 0]
        if not ahead:
            return None, None, None, None
        best = min(ahead, key=lambda c: (c[0], c[1])) if s == 1 else max(ahead, key=lambda c: (c[0], c[1]))
        q, t_, src, x = best
        known = (hidx[min(x["act"], end)] if x is not None else (green_known(q, hk) if green_known else None))
        return t_, src, q, known

    for line in reds:
        p = line["p"]
        k0 = line["act"] + (1 if pit else 0)
        k0 = max(k0, sig_start_bar)
        kend = send if line["ret"] is None else min(send, line["ret"] - 1)
        if k0 > kend:
            continue
        if EST:
            e0 = int(hidx.searchsorted(hidx[min(line["act"], end)] - pd.Timedelta(days=EST_LOOK)))
            ev = breakouts(C, H, L, p, b5x, a1h, e0, send)
        used = used_b = used_s = {}
        if ONCE and not EST:
            u0 = line["act"] + (1 if pit else 0)
            used = used_b = first_use(C, H, L, p, b5, a1h, u0, send)
            used_s = first_use(C, H, L, p, b5, a1h, u0, send, True) if ONCE_FIX_FROM is not None else used
            if ONCE_BACK:  # breakouts and returns from before the line was recognised count as well
                u1 = int(hidx.searchsorted(hidx[min(line["act"], end)] - pd.Timedelta(days=ONCE_BACK)))
                used_b = first_use(C, H, L, p, b5x, a1h, min(u1, u0), send)
        side = np.where(C > p + b5, 1, np.where(C < p - b5, -1, 0))
        nzi = np.flatnonzero(side[: kend + 1] != 0)
        if EST:
            nzi = np.array([k for k, _ in ev if k <= kend], int)
        pos = int(np.searchsorted(nzi, k0))
        last_out = 0
        while pos < len(nzi):
            k = int(nzi[pos])
            s = int(side[k])
            if not EST and (last_out == 0 or s == last_out):
                last_out = s
                pos += 1
                continue
            last_out = s
            b = b5[k]
            edge = p + s * b
            conf, goal, stp = None, edge + s * CONF_ATR * a1h[k], None
            loose = CONF_LOOSE if CONF_LOOSE_FROM is None or hidx[k] + pd.Timedelta("1h") >= CONF_LOOSE_FROM else False
            if CONF_STEP:
                stp = step_of([x["p"] for x in reds if not x.get("syn") and x["act"] <= k and (x["ret"] is None or x["ret"] > k)])
                goal = max(goal, p * (1 + CONF_FRAC * stp)) if s == 1 else min(goal, p / (1 + CONF_FRAC * stp))
            for j in range(k + 1, send + 1):
                if loose:  # "line": ended by a 1h close back across the line; True: by one beyond the whole band
                    if s * (C[j] - p) < (0 if loose == "line" else -b5[j]):
                        break
                elif (L[j] <= edge) if s == 1 else (H[j] >= edge):
                    break
                if s * ((H[j] if s == 1 else L[j]) - goal) >= 0:
                    conf = j
                    break
            if conf is None:
                pos += 1
                continue
            E, S = edge, p - s * b
            rec = {"sym": sym, "line": p, "dir": s, "break_t": hidx[k], "conf_t": hidx[conf], "E": E, "S": S,
                   "band": b, "a1h_brk": a1h[k], "step": stp, "line_known_t": hidx[min(line["act"], end)],
                   "line_touches": line.get("touches"), "zlo_line": line["zlo"], "zhi_line": line["zhi"]}
            start = int(midx.searchsorted(hidx[conf] + pd.Timedelta("1h")))
            thr = max(THRU * E, tick) if pit else 0.0
            lim = E - s * thr
            stop_at = None
            if pit and line["ret"] is not None:
                stop_at = int(midx.searchsorted(hidx[line["ret"]]))
            fi = first_fill(mlo, mhi, start, s, lim, stop_at)
            if EST and ONCE_ZONE > 0:
                if NEAR_WICK:
                    # price must first have left the zone: a 1h close beyond it after the confirmation
                    away = np.flatnonzero(s * C[conf: send + 1] > s * edge + ONCE_ZONE * a1h[k])
                    n5 = second_return(mlo, mhi, int(midx.searchsorted(hidx[conf + int(away[0])] + pd.Timedelta("1h"))),
                                       s, edge, a1h[k], lim if NEAR_LIM else None) if away.size else None
                    if n5 is not None and (fi is None or fi > n5):
                        recs.append(rec | {"status": "line used: turned back near the entry", "used_t": midx[n5]})
                        pos += 1
                        continue
                nb = None if NEAR_WICK else near_miss(C, H, L, p, b, a1h[k], s, k if not loose else conf - 1, send, goal)
                if nb is not None and (fi is None or midx[fi] >= hidx[nb] + pd.Timedelta("1h")):
                    recs.append(rec | {"status": "line used: turned back near the entry", "used_t": hidx[nb]})
                    pos += 1
                    continue
            if ZONE and (fi is None or ZONE_FROM is None or midx[fi] >= ZONE_FROM):
                zx = zone_end(green_hour, C, p, s, k, send if fi is None else min(send, int(hidx.get_loc(midx[fi].floor("h"))) - 1),
                              hidx[k] - hidx[0] >= pd.Timedelta(days=ZONE_AGE) and
                              (fi is None or ZONE_AGE_FROM is None or midx[fi] >= ZONE_AGE_FROM))
                if zx is not None:
                    t_ = hidx[zx[0]] + pd.Timedelta("1h")
                    recs.append(rec | {"status": zx[1], "used_t": t_ if ZONE_FROM is None else max(t_, ZONE_FROM)})
                    pos += 1
                    continue
            if ONCE and not EST and (fi is None or ONCE_FROM is None or midx[fi] >= ONCE_FROM):
                since = lambda t: fi is None or t is None or midx[fi] >= t  # noqa: E731
                ud = used_b if since(ONCE_BACK_FROM) else used if since(ONCE_FIX_FROM) else used_s
                us = [ud[q] for q in ((1, -1) if ONCE == "any" else (s,)) if q in ud]
                late = "history" if not (s in used and used[s][0] < k) else "" if s in used_s and used_s[s][0] < k else "fix"
                if any(u[0] < k for u in us):
                    recs.append(rec | {"status": "line already used", "by_fix": late})
                    pos += 1
                    continue
                nb = [u[0] for u in us if u[1] == "near" and u is ud.get(s)]
                if nb and (fi is None or midx[fi] >= hidx[nb[0]] + pd.Timedelta("1h")):
                    recs.append(rec | {"status": "line used: turned back near the entry", "used_t": hidx[nb[0]]})
                    pos += 1
                    continue
            if fi is None:
                rec["status"] = "cancelled: line retired" if stop_at is not None and stop_at < len(mlo) else "no return yet"
                # information only (paper app): target as it stands at confirmation; the trade decision is still
                # taken at the fill with the target of that hour, exactly as before
                Tc, srcc, qc, _ = target(s, E, conf, line)
                rec.update(T_conf=Tc, T_src_conf=srcc, T_line_conf=qc)
                recs.append(rec)
                break
            ft = midx[fi]
            hk = int(hidx.get_loc(ft.floor("h")))
            tr = int(h1t[hk - 1])
            g = green_hour(hk)
            z = zone_containing(g, p) if pit else (line["zlo"], line["zhi"])
            T, T_src, T_line, T_known = target(s, E, hk, line)
            rec.update(fill_t=ft, trend=tr, T=T, T_src=T_src, T_line=T_line, T_line_known_t=T_known,
                       zlo=(z[0] if z else np.nan), zhi=(z[1] if z else np.nan), wait_h=hk - k)
            R_ = abs(E - S)
            if T is not None:
                rec["room_R"] = s * (T - E) / R_
            if pit and in_universe is not None and not in_universe(ft):
                rec["status"] = "not in universe"
            elif USE_TREND and tr != s:
                rec["status"] = "against 1h trend"
            elif USE_ROOM and T is not None and s * (T - E) < MIN_ROOM * R_:
                rec["status"] = "no room (<1R)"
            else:
                if not USE_ROOM and T is not None and s * (T - E) <= 0:
                    # room check off and the target sits at/behind the entry: no usable target, trail-only management
                    T = None
                    rec.update(T=None, T_src="none (target behind entry)")
                if not USE_TARGET:
                    T = None
                    rec.update(T=None, T_src="none (trailing stop only)")
                if FULL_R is not None:
                    T = E + s * FULL_R * R_
                    rec.update(T=T, T_src="fixed target")
                r, st, ie, ev = simulate(m5, fi, s, E, S, T, {}, set(), part=FULL_R is None)
                rec.update(r=r, status=st, exit_t=midx[ie], fill_i=int(fi), exit_i=int(ie), half_i=ev["half_i"],
                           exit_px=ev.get("exit_px"))
            recs.append(rec)
            last_out = 0
            pos = int(np.searchsorted(nzi, hk + 1))
    return recs
