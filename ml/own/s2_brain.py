"""Stage 2: the brain (rules_stage2.md). MODE=health: made-up results only. MODE=exam: the exam, once. DATA: folder with s2_data.locked."""
import glob
import io
import os
import time

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from torch import nn

from ml.bt_strategy import FEE_LIM, FEE_STOP
from ml.own.s2_data import NAMES
from ml.own.vault import lock, unlock

MODE, SMOKE = os.environ.get("MODE", "health"), os.environ.get("SMOKE") == "1"
NEED, MINN = .10, 300
DAY = 86400 * 10**9
FIRST, LAST = pd.Timestamp("2023-06-01", tz="UTC"), pd.Timestamp("2027-01-01", tz="UTC")
HALF = pd.Timestamp("2025-03-15", tz="UTC").value


class Brain(nn.Module):
    def __init__(self, nf, ne, nq, use):
        super().__init__()
        self.use = use
        if "e" in use:
            self.e = nn.Sequential(nn.Dropout(.3), nn.Linear(ne, 32), nn.ReLU(), nn.Dropout(.3))
            self.q = nn.Sequential(nn.Dropout(.5), nn.Linear(nq, 32), nn.ReLU(), nn.Dropout(.3))
        if "f" in use:
            self.f = nn.Sequential(nn.Dropout(.1), nn.Linear(nf, 48), nn.ReLU(), nn.Dropout(.3))
        self.o = nn.Sequential(nn.Linear(64 * ("e" in use) + 48 * ("f" in use), 32), nn.ReLU(), nn.Dropout(.2), nn.Linear(32, 1))

    def forward(self, f, e, q):
        z = ([self.e(e), self.q(q)] if "e" in self.use else []) + ([self.f(f)] if "f" in self.use else [])
        return self.o(torch.cat(z, 1))[:, 0]


def learn(X, y, tr, va, te, use, seed):
    """Chance (logit) for va and te rows. Learning stops at the best score on va."""
    torch.manual_seed(seed)
    net = Brain(*(v.shape[1] for v in X), use)
    opt = torch.optim.AdamW(net.parameters(), 1e-3, weight_decay=.05)
    with torch.no_grad():
        net.o[-1].bias.fill_(float(torch.logit(y[tr].mean().clamp(.05, .95))))
    best, keep, bad = 1e9, None, 0
    for _ in range(40):
        net.train()
        for i in tr[torch.randperm(len(tr))].split(256):
            if len(i) < 8:
                continue
            loss = F.binary_cross_entropy_with_logits(net(*(v[i] for v in X)), y[i])
            opt.zero_grad()
            loss.backward()
            opt.step()
        net.eval()
        with torch.no_grad():
            s = float(F.binary_cross_entropy_with_logits(net(*(v[va] for v in X)), y[va]))
        if s < best - 1e-5:
            best, keep, bad = s, {k: v.clone() for k, v in net.state_dict().items()}, 0
        else:
            bad += 1
            if bad >= 5:
                break
    net.load_state_dict(keep)
    net.eval()
    with torch.no_grad():
        return net(*(v[va] for v in X)), net(*(v[te] for v in X)), net


def steady(z, y):
    """Confidence of the answers from va: p = sigmoid(a * z + b), 0 <= a <= 1.5."""
    a, b = torch.tensor(.5, requires_grad=True), torch.tensor(0., requires_grad=True)
    m = z.mean()
    opt = torch.optim.LBFGS([a, b], max_iter=100)

    def f():
        opt.zero_grad()
        loss = F.binary_cross_entropy_with_logits(a * (z - m) + b, y)
        loss.backward()
        return loss
    opt.step(f)
    a = float(a.detach().clamp(0, 1.5))
    b = torch.tensor(0., requires_grad=True)
    opt = torch.optim.LBFGS([b], max_iter=100)

    def g():
        opt.zero_grad()
        loss = F.binary_cross_entropy_with_logits(a * (z - m) + b, y)
        loss.backward()
        return loss
    opt.step(g)
    return lambda q: torch.sigmoid(a * (q - m) + float(b.detach()))


def walk(D, win, use, seeds=5, save=None):
    """Chance of 2R for every exam trade, learned only from trades closed before its quarter. NaN = not in the exam."""
    fill, end = D["fill"], D["exit"]
    p = np.full(len(fill), np.nan)
    y = torch.from_numpy(win.astype(np.float32))
    for a in pd.date_range(FIRST, LAST, freq="3MS"):
        b = min(a + pd.DateOffset(months=3), LAST)
        te, kn = np.flatnonzero((fill >= a.value) & (fill < b.value)), np.flatnonzero(end < a.value)
        if not len(te) or len(kn) < 200:
            continue
        kn = kn[np.argsort(fill[kn], kind="stable")]
        c = int(len(kn) * .85)
        va, tr = kn[c:], kn[:c]
        tr = tr[end[tr] < fill[va[0]]]
        X = []
        for v in (D["f"], D["E"], D["Q"]):
            mu, sd = v[tr].mean(0), v[tr].std(0) + 1e-3
            X.append(((v - mu) / sd).clamp(-5, 5))
        va, tr, te = (torch.from_numpy(v) for v in (va, tr, te))
        zv, zt = 0, 0
        for s in range(seeds):
            v, t, net = learn(X, y, tr, va, te, use, s)
            zv, zt = zv + v / seeds, zt + t / seeds
            if save is not None:
                save[f"{a:%Y-%m}_{s}"] = {k: q.half() for k, q in net.state_dict().items()}
        p[te.numpy()] = steady(zv, y[va])(zt).numpy()
    return p


def stats(r, week, n=4000):
    """Average and 95% bounds, whole weeks resampled."""
    if len(r) < 2:
        return (float(r.mean()) if len(r) else float("nan")), float("nan"), float("nan")
    g = pd.DataFrame({"w": week, "r": r}).groupby("w").r.agg(["sum", "count"]).values
    i = np.random.default_rng(1).integers(0, len(g), (n, len(g)))
    m = g[i, 0].sum(1) / g[i, 1].sum(1)
    return float(r.mean()), float(np.quantile(m, .025)), float(np.quantile(m, .975))


def auc(p, w):
    k = pd.Series(p).rank().values
    n = w.sum()
    return (k[w].sum() - n * (n + 1) / 2) / max(n * (len(w) - n), 1)


def main():
    t0 = time.time()
    torch.set_num_threads(os.cpu_count())
    z = np.load(io.BytesIO(unlock(open(glob.glob(os.environ.get("DATA", "/tmp/art") + "/**/s2_data.locked", recursive=True)[0], "rb").read())))
    m = z["m"]
    fill = m[:, 1].astype(np.int64)
    o = np.argsort(fill, kind="stable")
    m, fill = m[o], fill[o]
    D = {"fill": fill, "exit": (fill + m[:, 2] * DAY).astype(np.int64), **{k: torch.from_numpy(z[k][o].astype(np.float32)) for k in ("f", "E", "Q")}}
    week = pd.to_datetime(fill, utc=True).strftime("%G%V").values
    c = 100 / m[:, 4]
    gain, loss = 2 - c * 2 * FEE_LIM, 1 + c * (FEE_LIM + FEE_STOP)
    ex = fill >= FIRST.value
    print("RES trades", len(fill), "in the exam period", int(ex.sum()), "numbers", D["f"].shape[1], flush=True)
    take = lambda p: np.nan_to_num(p * gain - (1 - p) * loss, nan=-9) >= NEED  # noqa: E731
    runs = (("both", "ef"), ("eyes", "e"), ("numbers", "f"))
    seeds = 2 if SMOKE else 5

    def line(name, p, r, win, pat=None):
        t = take(p)
        a, lo, hi = stats(r[t], week[t])
        s = np.isfinite(p)
        extra = f" | with the pattern {pat[t].mean():.2f} (of all {pat[ex].mean():.2f})" if pat is not None and t.any() else ""
        print(f"RES {name}: takes {t.sum()} of {s.sum()} win {100 * win[t].mean() if t.any() else 0:.1f}% average {a:+.3f}R [{lo:+.3f},{hi:+.3f}] order score {auc(p[s], win[s]):.3f}{extra} | {(time.time() - t0) / 60:.0f} min", flush=True)
        return t, a, lo

    if MODE == "health":
        rng, res = np.random.default_rng(3), []
        sp, nr = (D["f"][:, NAMES.index(k)].numpy() for k in ("speed3d", "line_major"))
        for name, pat in (("V visible", m[:, 5] >= 80), ("N numbers", (sp < np.median(sp)) & (nr < np.median(nr)))):
            win = rng.random(len(fill)) < np.where(pat, .45, .33)
            r = np.where(win, gain, -loss)
            for k, u in runs:
                t, a, lo = line(f"{name}, {k}", walk(D, win, u, seeds), r, win, pat)
                if k == "both":
                    res.append((name, t.sum() >= MINN and pat[t].mean() >= .7 and lo > 0))
        bad, base = 0, m[:, 3] > 0
        for i in range(2 if SMOKE else 10):
            q = rng.permutation(len(fill))
            win = base[q]
            t, a, lo = line(f"S shuffled {i + 1}", walk(D, win, "ef", 2), np.where(win, gain, -loss), win)
            bad += bool(t.sum() >= MINN and lo > 0)
        res.append((f"S shuffled ({bad} false profits)", bad <= 1))
        for n, ok in res:
            print("RES HEALTH", n, "pass" if ok else "FAIL")
        return
    if MODE != "exam":
        raise SystemExit("unknown MODE")
    r, win, save, T = m[:, 3], m[:, 3] > 0, {}, {}
    for k, u in runs:
        p = walk(D, win, u, seeds, save if k == "both" else None)
        t, a, lo = line(k, p, r, win)
        T[k] = (t, a, lo, p)
    os.makedirs("out", exist_ok=True)
    b = io.BytesIO()
    torch.save({"brains": save, "p": {k: v[3] for k, v in T.items()}, "fill": fill, "sym": z["sym"][o]}, b)
    with open("out/brain_stage2.locked", "wb") as g:
        g.write(lock(b.getvalue()))
    allt = np.isfinite(T["both"][3])
    a0, l0, h0 = stats(r[allt], week[allt])
    print(f"RES all trades in the trend direction: {allt.sum()} win {100 * win[allt].mean():.1f}% average {a0:+.3f}R [{l0:+.3f},{h0:+.3f}]")
    t, a, lo, p = T["both"]
    h1, h2 = r[t & (fill < HALF)], r[t & (fill >= HALF)]
    print(f"RES halves: {len(h1)} {h1.mean() if len(h1) else 0:+.3f}R, {len(h2)} {h2.mean() if len(h2) else 0:+.3f}R")
    yr = pd.to_datetime(fill, utc=True).year
    for y in range(2023, 2027):
        q = t & (yr == y)
        print(f"RES year {y}: {q.sum()} {r[q].mean() if q.any() else 0:+.3f}R")
    f5 = pd.qcut(p[allt], 5, labels=False, duplicates="drop")
    print("RES real average by the model's own ranking, worst to best fifth:", [f"{r[allt][f5 == i].mean():+.3f}" for i in range(int(f5.max()) + 1)])
    marks = [(">= 300 trades", t.sum() >= MINN), ("lower bound above 0", lo > 0), ("both halves positive", len(h1) > 0 and len(h2) > 0 and h1.mean() > 0 and h2.mean() > 0), ("better than all trend trades", a > a0)]
    for n, ok in marks:
        print("RES MARK", n, "pass" if ok else "FAIL")
    print("RES EXAM", "PASSED" if all(x[1] for x in marks) else "FAILED")


if __name__ == "__main__":
    main()
