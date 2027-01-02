"""Stage 2 data: every trade in the trend direction with what the eyes see and the numbers of the lessons. Prints counts only, no results.
SMOKE=1: three coins."""
import io
import os
import time
import traceback
from concurrent.futures import ProcessPoolExecutor

from ml.own import data as DD  # first: sets the period
from ml.own import views as V
from ml.paper import pivot_conf as PC

np, pd, L = DD.np, DD.pd, DD.L
SMOKE = os.environ.get("SMOKE") == "1"
NAMES = ["trend_age", "green_behind_R", "blue_confirm_depth", "green_width", "day_ret", "week_ret", "month_ret", "speed3d", "speed3d_rank", "speed_back24", "speed_back2",
         "line_major", "line_green", "major_behind_R", "major_ahead_R", "green_ahead_R", "state10", "state60", "touch10", "touch60", "since_far", "far_atr", "cross10", "cross30", "inside10",
         "atr_pct", "risk_pct", "vol_rank", "btc_trend", "btc_day", "btc_week", "btc_vol", "hour", "price_vs_year"]


def btc_info():
    x = DD.Coin("BTCUSDT")
    c = tuple(x.d[k].values for k in ("open", "high", "low", "close"))
    st = np.zeros(len(x.d), np.int8)
    for i in range(60, len(x.d)):
        st[i] = V.states(*(v[max(0, i - 359):i + 1] for v in c), x.sets[i])[-1]
    lc = np.log(x.h.close)
    return pd.DataFrame({"t": st[np.maximum(x.dpos, 0)], "d": lc.diff(24), "w": lc.diff(168), "v": lc.diff().rolling(168).std()}, index=x.h.index)


def one(a):
    sym, btc = a
    try:
        from ml.own.trend_eye import sample
        _, out, note = PC.one(sym)
        if "FAILED" in note:
            return sym, None, note
        R0 = [r for r in out if r["v"] == "R0" and r["st"] != "open"]
        x = DD.Coin(sym)
        ix, b5, a1 = x.h.index, x.pre["b5"], x.pre["a1h"]
        C, H, Lo = x.h.close.values, x.h.high.values, x.h.low.values
        lc = np.log(C)
        r72 = pd.Series(np.abs(lc - np.roll(lc, 72)))
        r72[:72] = np.nan
        rank = r72.rolling(24 * 90, min_periods=24 * 20).rank(pct=True).values
        vr = pd.Series(a1 / C).rolling(24 * 90, min_periods=24 * 20).rank(pct=True).values
        day, st = tuple(x.d[k].values for k in ("open", "high", "low", "close")), {}
        rows, n_wait, n_against, n_short = [], 0, 0, 0
        for r in R0:
            k = int(ix.searchsorted(pd.Timestamp(r["fill"], tz="UTC").floor("h"))) - 1
            j, p, s, E = int(x.dpos[k]), r["line"], r["dir"], r["E"]
            if j < 90 or k < 24 * 90 or not x.sets[j]:
                n_short += 1
                continue
            w = tuple(v[max(0, j + 1 - 360):j + 1] for v in day)
            g = np.array(sorted(x.sets[j]), float)
            if j not in st:
                st[j] = V.states(*w, g)
            t = int(st[j][-1])
            if t != s:
                n_wait, n_against = n_wait + (t == 0), n_against + (t == -s)
                continue
            z = x.windows(k, p)
            if z is None:
                n_short += 1
                continue
            R, A, cl = abs(E - p) * 2, a1[k], C[k]
            major = np.sort(np.r_[g, [u + (v - u) * f for u, v in zip(g, g[1:]) for f in (1 / 3, 2 / 3)]])
            up = lambda q: s * (q - E) / R  # noqa: E731  in R, positive = towards the target
            ahead = lambda q: min([v for v in up(q) if v > .05], default=20.)  # noqa: E731
            behind = lambda q: min([-v for v in up(q) if v < -.05], default=20.)  # noqa: E731
            f = up(H if s == 1 else Lo)[:0]
            q10, q60 = slice(k - 239, k + 1), slice(k - 1439, k + 1)
            touch = lambda q: int((np.diff(((s * ((Lo if s == 1 else H)[q] - p)) <= b5[k]).astype(int)) == 1).sum())  # noqa: E731
            hi = s * ((H if s == 1 else Lo)[k - 119:k + 1])
            far = int(119 - np.argmax(hi))
            eh = z[1]["h4"]
            r4 = np.mean(np.log(x.A["h4"][1][eh - 360:eh] / x.A["h4"][2][eh - 360:eh]))
            e5 = z[1]["m5"]
            c5 = x.A["m5"][3]
            b = btc.iloc[max(0, int(btc.index.searchsorted(ix[k], "right")) - 1)]
            run = st[j]
            age = int(len(run) - 1 - (np.flatnonzero(run != t)[-1] if (run != t).any() else -1))
            gb = g[g <= w[3][-1]].max() if s == 1 and (g <= w[3][-1]).any() else g[g >= w[3][-1]].min() if s == -1 and (g >= w[3][-1]).any() else w[3][-1]
            step = float(np.median(np.diff(np.log(g)))) if len(g) > 1 else .2
            f = [age, behind(g), s * np.log(w[3][-1] / gb) / step, step, s * (lc[k] - lc[k - 24]), s * (lc[k] - lc[k - 168]), s * (lc[k] - lc[k - 720]),
                 abs(lc[k] - lc[k - 72]) / r4, rank[k], s * (lc[k] - lc[k - 24]) / (A / cl), s * np.log(c5[e5 - 1] / c5[e5 - 25]) / (A / cl),
                 np.abs(major - p).min() / b5[k], np.abs(g - p).min() / b5[k], behind(major), ahead(major), ahead(g), x.ret(k, p, s, 10), x.ret(k, p, s, 60), touch(q10), touch(q60),
                 far, (hi.max() - s * E) / A, V.crossings(C[q10], p), V.crossings(C[k - 719:k + 1], p), float((np.abs(C[q10] - p) <= b5[k]).mean()),
                 A / cl, r["risk"], vr[k], s * b.t, s * b.d, s * b.w, b.v, ix[k].hour, s * (np.log(cl) - np.log(w[3]).mean())]
            T = sample(w, g)
            rows.append(([v for n in V.W for v in z[0][n]], [T[0], T[1], T[3], T[4]], f, (s, pd.Timestamp(r["fill"], tz="UTC").value, r["days"], r["r"], r["risk"], far)))
        note += f" R0 {len(R0)} with trend {len(rows)} wait {n_wait} against {n_against} short {n_short}"
        if not rows:
            return sym, None, note
        P = [np.stack([q[0][i] for q in rows]) for i in range(8)]
        T = [np.stack([q[1][i] for q in rows]) for i in range(4)]
        return sym, (P, T, np.array([q[2] for q in rows], np.float32), np.array([q[3] for q in rows], np.float64)), note
    except Exception:
        return sym, None, "FAILED " + traceback.format_exc()[-600:].replace("\n", " | ")


def main():
    import torch
    import torch.nn.functional as F

    from ml.own import trend_eye as TE
    from ml.own.net import Reader, render
    from ml.own.vault import lock, unlock
    t0 = time.time()
    DD.I.setup()
    coins = sorted(set(pd.read_csv("data/paper/universe_2026-12.csv").sym) | set(L.FIXED))
    if SMOKE:
        coins = ["ETHUSDT", "RSRUSDT", "SYNUSDT"]
    btc = btc_info()
    print("RES BTC ready", len(btc), flush=True)

    def eye(name, net):
        d = torch.load(io.BytesIO(unlock(open(f"ml/own/model/{name}.locked", "rb").read())), weights_only=False)
        net.load_state_dict({k: v.float() if v.is_floating_point() else v for k, v in d["net"].items()})
        return net.eval()
    rd, te = eye("eye_stage1b", Reader()), eye("trend_eye_stage1c", TE.TrendEye())
    got = []
    with ProcessPoolExecutor(4) as ex, torch.no_grad():
        for sym, z, note in ex.map(one, [(c, btc) for c in coins]):
            print("RES", sym, note, flush=True)
            if z is None:
                continue
            P, T, f, m = z
            P, T, fl = [torch.from_numpy(v) for v in P], [torch.from_numpy(v) for v in T], torch.from_numpy(m[:, 0] == -1)
            E, Q, S = [], [], []
            for i in range(0, len(f), 64):
                u, e, q = fl[i:i + 64], [], []
                for j, n in enumerate(V.W):
                    c = rd.eyes[n].c(render(P[2 * j][i:i + 64], P[2 * j + 1][i:i + 64], u))
                    e.append(rd.eyes[n].f(c.flatten(1)))
                    q.append(F.adaptive_avg_pool2d(c, (2, 8)).flatten(1))
                turn = lambda x: torch.where(u[:, None, None, None], x.flip(2)[:, [0, 2, 1, 3, 4]], x)  # noqa: E731
                _, z1 = te.far(turn(TE.picture(T[0][i:i + 64], T[1][i:i + 64], 1)))
                _, z2 = te.near(turn(TE.picture(T[2][i:i + 64], T[3][i:i + 64], 3)))
                zz = torch.cat([z1, z2], 1)
                S.append(te.h(zz).argmax(1))
                E.append(torch.cat([*e, zz], 1))
                Q.append(torch.cat(q, 1))
            got.append((np.full(len(f), sym), f, torch.cat(E).half().numpy(), torch.cat(Q).half().numpy(), torch.cat(S).numpy(), m))
    sym, f, E, Q, S, m = (np.concatenate([g[i] for g in got]) for i in range(6))
    ok = (S == 2) & np.isfinite(f).all(1)
    print("RES with the trend by calculation", len(ok), "eye agrees", int((S == 2).sum()), "eye says wait", int((S == 1).sum()), "eye says against", int((S == 0).sum()), "kept", int(ok.sum()), flush=True)
    t = pd.to_datetime(m[:, 1].astype(np.int64), utc=True)
    print("RES kept per year", pd.Series(t[ok].year).value_counts().sort_index().to_dict(), "sells", round(float((m[ok, 0] == -1).mean()), 3))
    far, sl, nr = m[ok, 5] >= 80, f[ok, NAMES.index("speed3d")] < np.median(f[ok, NAMES.index("speed3d")]), f[ok, NAMES.index("line_major")] < np.median(f[ok, NAMES.index("line_major")])
    print("RES pattern shares: visible", round(float(far.mean()), 3), "numbers", round(float((sl & nr).mean()), 3))
    buf = io.BytesIO()
    np.savez(buf, sym=sym[ok], f=f[ok], E=E[ok], Q=Q[ok], m=m[ok])
    os.makedirs("out", exist_ok=True)
    with open("out/s2_data.locked", "wb") as g:
        g.write(lock(buf.getvalue()))
    print("RES saved MB", round(os.path.getsize("out/s2_data.locked") / 1e6, 1), "minutes", round((time.time() - t0) / 60))


if __name__ == "__main__":
    main()
