"""Stage 1 of the user's own model (rules_stage1b.md; the first training is in the git history). SMOKE=1: a few coins and two short rounds, to test the code only."""
import io
import math
import os
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from ml.own import data as D
from ml.own.views import W

SMOKE = os.environ.get("SMOKE") == "1"
N, ND, MINUTES = (400, 100, 2) if SMOKE else (600, 350, 200)
START = time.time()
LIMIT = 325  # minutes for everything
EPOCHS = 12


def main():
    import torch
    import torch.nn.functional as F

    from ml.own.net import Reader, render
    torch.manual_seed(7)
    torch.set_num_threads(os.cpu_count())
    allc = pd.read_csv("data/paper/universe_2026-12.csv").sym.tolist()
    new = sorted(set(allc) - set(D.L.FIXED))
    held = set(np.random.default_rng(8).choice(new, 15, replace=False))
    coins = sorted(set(allc) | set(D.L.FIXED))
    if SMOKE:
        coins = sorted(held)[:1] + [c for c in D.L.FIXED if c not in held][:3]
    D.I.setup()
    got, dr = {}, []
    with ProcessPoolExecutor(4) as ex:
        for sym, z, q, note in ex.map(D.moments, [(c, N, 100 + i, 0 if c in held else ND, pd.Timestamp("2025-06-15", tz="UTC")) for i, c in enumerate(coins)]):
            print("RES", sym, "exam" if sym in held else "learn", note, flush=True)
            if q and sym not in held:
                dr.append(q)
            if z:
                t = pd.to_datetime(z[0], utc=True)
                m = (t >= "2025-07-01") if sym in held else (t < "2025-06-15")
                got.setdefault(sym in held, []).append([v[np.asarray(m)] for v in z[1:]])
    S = {k: [torch.from_numpy(np.concatenate([g[i] for g in v])) for i in range(len(v[0]))] for k, v in got.items()}
    tr, te = S[False], S[True]
    DR = [torch.from_numpy(np.concatenate([q[i] for q in dr])) for i in range(3)]
    print("RES drills", len(DR[2]), "up", round(float((DR[2] > 0).float().mean()), 3), "minutes so far", round((time.time() - START) / 60), flush=True)
    minutes = min(MINUTES, LIMIT - (time.time() - START) / 60)
    Y, Yt = tr[-1], te[-1]
    mu, sd = Y[:, 3:].mean(0), Y[:, 3:].std(0)
    print("RES learn", len(Y), "exam", len(Yt), "r10 shares", [round(float((Y[:, 1] == i).float().mean()), 3) for i in range(3)], "r60", [round(float((Y[:, 2] == i).float().mean()), 3) for i in range(3)], flush=True)
    wt = {j: (1 / (3 * torch.stack([(Y[:, j] == i).float().mean().clamp(min=.01) for i in range(3)]))) for j in (1, 2)}
    net = Reader()
    print("RES weights in the model", sum(p.numel() for p in net.parameters()))
    B = 128
    steps = len(Y) // B
    opt = torch.optim.AdamW(net.parameters(), 1e-3, weight_decay=1e-3)
    t0, total = time.time(), None
    done = 0

    def batch(X, i, flip):
        return {k: render(X[2 * j][i], X[2 * j + 1][i], flip) for j, k in enumerate(W)}

    def exam(name, X, lim=6000):
        net.eval()
        g = torch.Generator().manual_seed(1)
        idx, P, M = torch.randperm(len(X[-1]), generator=g)[:lim], [], []
        with torch.no_grad():
            for i in idx.split(256):
                if len(i) < 2:
                    continue
                o, e = net(batch(X, i, torch.zeros(len(i), dtype=torch.bool)))
                P.append((i, o))
                n = torch.arange(len(i))
                M += [(net.match(e, n) > 0).float(), (net.match(e, n.roll(1)) <= 0).float()]
        net.train()
        i = torch.cat([p[0] for p in P])
        y, r = X[-1][i], {}
        t = torch.cat([p[1]["trend"] for p in P]).argmax(1)
        m = y[:, 0] != 0
        hit = (t == (y[:, 0] > 0).long())
        r["trend"] = float(np.mean([hit[m & (y[:, 0] == q)].float().mean() for q in (-1, 1)]))
        for j, k in ((1, "r10"), (2, "r60")):
            q = torch.cat([p[1][k] for p in P]).argmax(1)
            rec = [float((q[y[:, j] == c] == c).float().mean()) for c in range(3) if (y[:, j] == c).any()]
            r["return" + k[1:]] = float(np.mean(rec))
            r["detail" + k[1:]] = [round(v, 3) for v in rec]
        v, z = torch.cat([p[1]["reg"] for p in P]), (y[:, 3:] - mu) / sd
        for j, k in enumerate(("noise", "speed", "approach")):
            r[k] = float(1 - ((v[:, j] - z[:, j]) ** 2).mean() / z[:, j].var())
        r["match"] = float(torch.cat(M).mean())
        print("RES", name, {k: round(v, 3) if isinstance(v, float) else v for k, v in r.items()}, flush=True)
        return r

    for ep in range(EPOCHS):
        ls = 0
        for i in torch.randperm(len(Y))[:steps * B].split(B):
            if total is None and done == 30:  # length of the whole training from the measured speed
                total = int(min(EPOCHS * steps, minutes * 60 / ((time.time() - t0) / 30)))
                print("RES steps", total, "of", EPOCHS * steps, flush=True)
            T = total or EPOCHS * steps
            if done >= T:
                break
            for q in opt.param_groups:
                q["lr"] = 2e-3 * min(1, done / 200) * .5 * (1 + math.cos(math.pi * done / T)) + 1e-6
            f = torch.rand(len(i)) < .5
            y = Y[i]
            q, fq = torch.randint(len(DR[2]), (B,)), torch.rand(B) < .5
            o, e = net(batch(tr, i, f), render(DR[0][q], DR[1][q], fq))
            td = (y[:, 0] > 0) ^ f
            z = (y[:, 3:] - mu) / sd
            app = torch.where(f, -y[:, 5] - mu[2], y[:, 5] - mu[2]) / sd[2]
            z = torch.stack([z[:, 0], z[:, 1], app], 1)
            m = (y[:, 0] != 0).float()
            loss = (F.cross_entropy(o["trend"], td.long(), reduction="none") * m).sum() / m.sum().clamp(min=1) + F.cross_entropy(o["drill"], ((DR[2][q] > 0) ^ fq).long())
            loss = loss + F.cross_entropy(o["r10"], y[:, 1].long(), wt[1]) + F.cross_entropy(o["r60"], y[:, 2].long(), wt[2]) + F.smooth_l1_loss(o["reg"], z) * 3
            same = f == f.roll(1)  # a wrong pair must not be recognisable by the upside-down picture
            n = torch.arange(len(i))
            neg = net.match(e, n.roll(1))[same]
            pos = net.match(e, n)
            loss = loss + .5 * (F.softplus(-pos).mean() + F.softplus(neg).mean())
            opt.zero_grad()
            loss.backward()
            nn_ = torch.nn.utils.clip_grad_norm_(net.parameters(), 5.)
            opt.step()
            ls += float(loss) if math.isfinite(float(nn_)) else 0
            done += 1
        print(f"RES round {ep + 1} steps {done} minutes {(time.time() - t0) / 60:.0f} loss {ls / max(steps, 1):.3f}", flush=True)
        exam("learned coins", tr, 2000)
        if total and done >= total:
            break
    from ml.own.vault import lock
    buf = io.BytesIO()
    torch.save({"net": {k: v.half() if v.is_floating_point() else v for k, v in net.state_dict().items()}, "mu": mu, "sd": sd, "rules": "stage1b", "exam": sorted(held)}, buf)
    os.makedirs("out", exist_ok=True)
    with open("out/own_eye.locked", "wb") as f:
        f.write(lock(buf.getvalue()))
    print("RES model file saved, locked, MB", round(os.path.getsize("out/own_eye.locked") / 1e6, 1), flush=True)
    r = exam("EXAM other coins, later months", te, 20000)
    ok = {"trend": .85, "return10": .80, "noise": .70, "speed": .70, "match": .85}
    for k, v in ok.items():
        print(f"RES MARK {k} {r[k]:.3f} needed {v} {'pass' if r[k] >= v else 'FAIL'}")


if __name__ == "__main__":
    main()
