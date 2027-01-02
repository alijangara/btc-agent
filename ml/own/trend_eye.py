"""Third training of stage 1: the trend eye (rules_stage1c.md). SMOKE=1 tests the code only."""
import io
import math
import os
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from torch import nn

from ml.own import views as V
from ml.paper import live as L
from ml.v3 import data as D
from ml.v3 import lines as LN

SMOKE = os.environ.get("SMOKE") == "1"
MINUTES, LIMIT, START = (3 if SMOKE else 270), 300, time.time()
R, N1, N2 = 192, 360, 110
CUT, EXAM = pd.Timestamp("2025-06-15", tz="UTC"), pd.Timestamp("2025-07-01", tz="UTC")
LINE = 1e-9


def sets():
    allc = sorted(set(pd.read_csv("data/paper/universe_2026-12.csv").sym) | set(L.FIXED))
    new = sorted(set(allc) - set(L.FIXED))
    old = set(np.random.default_rng(8).choice(new, 15, replace=False))
    held = sorted(np.random.default_rng(9).choice([c for c in new if c not in old], 15, replace=False))
    return [c for c in allc if c not in held], held


def coin(sym):
    try:
        h = D.archive_series(sym, "1h")[["open", "high", "low", "close"]]
        h = h[~h.index.duplicated(keep="last")].sort_index()
        d, h4 = h.resample("1D").agg(L.AGG).dropna().iloc[:-1], h.resample("4h").agg(L.AGG).dropna().iloc[:-1]
        return sym, {"d": d, "h4": h4, "h1": h, "sets": LN.green_pit(d)[0]}, f"{len(d)} days {d.index[0]:%Y-%m-%d} {d.index[-1]:%Y-%m-%d}"
    except Exception:
        return sym, None, "FAILED " + traceback.format_exc()[-400:].replace("\n", " | ")


def sample(x, g):
    """Two pictures of one window and the state after every candle. The red line of the other eyes is not drawn."""
    st = V.states(*x, g)
    out = []
    for n in (N1, N2):
        q = tuple(v[-n:] for v in x)
        mid = float(np.sqrt(q[1].max() * q[2].min()))
        c, r = V.view(*q, n, g, mid, mid * LINE, R)
        y = np.zeros(n, np.int8) - 9
        y[-len(q[0]):] = st[-len(q[0]):]
        out += [c, r & 3, y]
    return out


class Drills(torch.utils.data.IterableDataset):
    def __init__(self, coins):
        self.c = [{k: np.stack([x[k][x[k].index < CUT][q].values for q in ("open", "high", "low", "close")]) for k in ("d", "h4", "h1")} | {"sets": x["sets"]} for x in coins]
        self.c = [x for x in self.c if x["h1"].shape[1] > 24 * 120]

    def __iter__(self):
        w = torch.utils.data.get_worker_info()
        rng = np.random.default_rng(1000 + (w.id if w else 0))
        while True:
            x = self.c[rng.integers(len(self.c))]
            real = rng.random() < .35
            tf = "d" if real else ("d", "h4", "h1")[rng.integers(3)]
            a, m = x[tf], int(rng.integers(150, N1 + 1)) if rng.random() < .5 else N1
            if a.shape[1] < m + 2:
                m = a.shape[1] - 2
                if m < 90:
                    continue
            e = int(rng.integers(m, a.shape[1]))
            q = a[:, e - m:e]
            if real:
                g = x["sets"][e - 1]
                if not g:
                    continue
                g = np.array(g, float)
            else:
                lo, hi = np.log(q[2].min()), np.log(q[1].max())
                s = (hi - lo) * np.exp(rng.uniform(np.log(.1), np.log(1.1)))
                g = [lo - rng.uniform(0, 1.5) * s]
                while g[-1] < hi + s:
                    g.append(g[-1] + s * rng.uniform(.7, 1.6))
                g = np.exp(g)
            if rng.random() < .5:  # upside down
                k = q[3][-1] ** 2
                q, g = k / q[[0, 2, 1, 3]], np.sort(k / g)
            yield [torch.from_numpy(v) for v in sample(tuple(q), g)]


def picture(c, r, wide):
    """[B, 5, R, n * wide]: wick, body up, body down, green, blue."""
    y = torch.arange(R, dtype=torch.int16)[None, :, None]
    c = c.to(torch.int16)
    on = c[:, None, :, 4] > 0
    wick = (y >= c[:, None, :, 0]) & (y <= c[:, None, :, 1]) & on
    body = (y >= c[:, None, :, 2]) & (y <= c[:, None, :, 3])
    ln = [((r & b) > 0)[:, :, None].expand(-1, -1, c.shape[1]) for b in (1, 2)]
    x = torch.stack([wick, body & (c[:, None, :, 4] == 1), body & (c[:, None, :, 4] == 2), *ln], 1).float()
    return x.repeat_interleave(wide, 3) if wide > 1 else x


class Look(nn.Module):
    """Convolutions, then one vector for every 4 picture columns, read from left to right."""

    def __init__(self):
        super().__init__()
        ch, st, lay = (5, 12, 24, 48, 32), ((2, 2), (2, 1), (2, 2), (2, 1)), []
        for i in range(4):
            lay += [nn.Conv2d(ch[i], ch[i + 1], 5 if i == 0 else 3, st[i], 2 if i == 0 else 1, bias=False), nn.BatchNorm2d(ch[i + 1]), nn.ReLU()]
        self.c = nn.Sequential(*lay)
        self.f = nn.Sequential(nn.Linear(32 * 12, 96), nn.ReLU(), nn.Dropout(.1))
        self.g = nn.GRU(96, 96, batch_first=True)
        self.o = nn.Linear(96, 3)

    def forward(self, x):
        z = self.c(x)
        z, _ = self.g(self.f(z.flatten(1, 2).transpose(1, 2)))
        return self.o(z), z[:, -1]


class TrendEye(nn.Module):
    def __init__(self):
        super().__init__()
        self.far, self.near = Look(), Look()
        self.h = nn.Sequential(nn.Linear(192, 64), nn.ReLU(), nn.Linear(64, 3))

    def forward(self, b):
        (p1, z1), (p2, z2) = self.far(picture(b[0], b[1], 1)), self.near(picture(b[3], b[4], 3))
        return self.h(torch.cat([z1, z2], 1)), p1, p2


def along(p, y, wide):
    """Loss of the states named along the way: every vector against the last candle it has fully seen."""
    n = y.shape[1]
    i = (((torch.arange(p.shape[1]) + 1) * 4 // wide) - 1).clamp(0, n - 1)
    return F.cross_entropy(p.flatten(0, 1), torch.where(y[:, i] < -5, -100, y[:, i].long() + 1).flatten())


def main():
    torch.manual_seed(9)
    torch.set_num_threads(os.cpu_count())
    learn, held = sets()
    if SMOKE:
        learn, held = learn[20:26], held[:2]
    X = {}
    with ThreadPoolExecutor(4) as ex:
        for s, x, note in ex.map(coin, learn + held):
            print("RES", s, "exam" if s in held else "learn", note, flush=True)
            if x:
                X[s] = x
    ds = Drills([X[s] for s in learn if s in X])
    te, age = [], []
    for s in held:
        x = X.get(s)
        if not x:
            continue
        a = tuple(x["d"][k].values for k in ("open", "high", "low", "close"))
        for i in range(90, len(x["d"])):
            if x["d"].index[i] >= EXAM and x["sets"][i]:
                te.append(sample(tuple(v[max(0, i + 1 - N1):i + 1] for v in a), np.array(x["sets"][i], float)))
                age.append(s)
    te = [torch.from_numpy(np.stack([t[j] for t in te])) for j in range(6)]
    yt = te[2][:, -1].long() + 1
    print("RES exam days", len(yt), "coins", len(set(age)), "down/wait/up", [round(float((yt == k).float().mean()), 3) for k in range(3)], "minutes so far", round((time.time() - START) / 60, 1), flush=True)
    B = 96
    it = iter(torch.utils.data.DataLoader(ds, batch_size=B, num_workers=1 if SMOKE else 2, prefetch_factor=6))
    net = TrendEye()
    print("RES weights", sum(p.numel() for p in net.parameters()), flush=True)
    opt = torch.optim.AdamW(net.parameters(), 1e-3, weight_decay=1e-3)
    minutes = min(MINUTES, LIMIT - (time.time() - START) / 60)

    def score(name, X):
        net.eval()
        with torch.no_grad():
            p = torch.cat([net([v[i:i + 128] for v in X])[0].argmax(1) for i in range(0, len(X[0]), 128)])
        net.train()
        y = X[2][:, -1].long() + 1
        rec = [float((p[y == k] == k).float().mean()) if (y == k).any() else float("nan") for k in range(3)]
        m = y != 1
        print("RES", name, f"average {np.nanmean(rec):.3f} down {rec[0]:.3f} wait {rec[1]:.3f} up {rec[2]:.3f} | all days {float((p == y).float().mean()):.3f} | up/down swapped {float((p[m] == 2 - y[m]).float().mean()):.3f}", flush=True)
        return float(np.nanmean(rec)), p

    t0, done, tot, run = time.time(), 0, None, []
    pool = []
    while True:
        b = next(it)
        if len(pool) < 12:
            pool.append(b)  # the first fresh drills are kept as a check and never learned
            continue
        if done == 20:
            tot = int(minutes * 60 / ((time.time() - t0) / 20))
            print("RES steps", tot, "drills", tot * B, flush=True)
        if tot and (done >= tot or time.time() - t0 > (minutes + 20) * 60):
            break
        T = tot or 10**6
        for q in opt.param_groups:
            q["lr"] = 2e-3 * min(1, (done + 1) / 200) * .5 * (1 + math.cos(math.pi * done / T)) + 1e-6
        o, p1, p2 = net(b)
        loss = F.cross_entropy(o, b[2][:, -1].long() + 1) + along(p1, b[2], 1) + along(p2, b[5], 3)
        opt.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 3.)
        opt.step()
        run.append(float(loss.detach()))
        done += 1
        if tot and done % max(1, tot // 12) == 0:
            print(f"RES step {done} minutes {(time.time() - t0) / 60:.0f} loss {np.mean(run[-200:]):.3f}", flush=True)
            score("fresh drills", [torch.cat([b[j] for b in pool]) for j in range(6)])
    from ml.own.vault import lock
    buf = io.BytesIO()
    torch.save({"net": {k: v.half() if v.is_floating_point() else v for k, v in net.state_dict().items()}, "rules": "stage1c", "exam": held}, buf)
    os.makedirs("out", exist_ok=True)
    with open("out/trend_eye.locked", "wb") as f:
        f.write(lock(buf.getvalue()))
    a, p = score("EXAM real lines, new coins", te)
    age = np.array(age)
    print("RES by coin", {s: round(float((p == yt).numpy()[age == s].mean()), 2) for s in sorted(set(age))})
    print(f"RES MARK trend, three states {a:.3f} needed 0.85 {'pass' if a >= .85 else 'FAIL'}")


if __name__ == "__main__":
    main()
