"""The eye: one small convolutional network per window, random starting weights."""
import torch
from torch import nn

from ml.own.views import ROWS, W


def render(cols, rows, flip):
    """cols [B, n, 5], rows [B, ROWS] uint8 -> picture [B, 6, ROWS, n]: wick, body up, body down, green, blue, red + band. flip: upside down."""
    y = torch.arange(ROWS, dtype=torch.int16)[None, :, None]
    c = cols.to(torch.int16)
    on = c[:, None, :, 4] > 0
    wick = (y >= c[:, None, :, 0]) & (y <= c[:, None, :, 1]) & on
    body = (y >= c[:, None, :, 2]) & (y <= c[:, None, :, 3])
    up, dn = body & (c[:, None, :, 4] == 1), body & (c[:, None, :, 4] == 2)
    ln = lambda bit: ((rows & bit) > 0)[:, :, None].expand(-1, -1, cols.shape[1])  # noqa: E731
    x = torch.stack([wick, up, dn, ln(1), ln(2), ln(4)], 1).float()
    x[:, 5] += .3 * ln(8)
    f = x.flip(2)[:, [0, 2, 1, 3, 4, 5]]
    return torch.where(flip[:, None, None, None], f, x)


class Eye(nn.Module):
    def __init__(self, n, out=96):
        super().__init__()
        ch, lay = (6, 12, 24, 48, 32), []
        for i in range(4):
            lay += [nn.Conv2d(ch[i], ch[i + 1], 5 if i == 0 else 3, 2, 2 if i == 0 else 1, bias=False), nn.BatchNorm2d(ch[i + 1]), nn.ReLU()]
        self.c = nn.Sequential(*lay)
        with torch.no_grad():
            k = self.c(torch.zeros(2, 6, ROWS, n)).flatten(1).shape[1]
        self.f = nn.Sequential(nn.Dropout(.1), nn.Linear(k, out), nn.ReLU())

    def forward(self, x):
        return self.f(self.c(x).flatten(1))


class Reader(nn.Module):
    def __init__(self):
        super().__init__()
        self.eyes = nn.ModuleDict({k: Eye(n) for k, n in W.items()})
        self.b = nn.Sequential(nn.Linear(96 * 4, 192), nn.ReLU(), nn.Dropout(.1))
        self.h = nn.ModuleDict({"r10": nn.Linear(192, 3), "r60": nn.Linear(192, 3), "reg": nn.Linear(192, 3)})
        self.t = nn.Sequential(nn.Linear(96, 64), nn.ReLU(), nn.Linear(64, 2))  # trend: from the daily window alone
        self.m = nn.Sequential(nn.Linear(96 * 4, 96), nn.ReLU(), nn.Linear(96, 1))

    def see(self, v):
        return [self.eyes[k](v[k]) for k in W]

    def forward(self, v, drill=None):
        """drill: extra daily pictures; their trend answers come back as "drill"."""
        n = len(v["d"])
        if drill is not None:
            v = v | {"d": torch.cat([v["d"], drill])}
        e = self.see(v)
        t, e[0] = self.t(e[0]), e[0][:n]
        b = self.b(torch.cat(e, 1))
        return {k: f(b) for k, f in self.h.items()} | {"trend": t[:n], "drill": t[n:]}, e

    def match(self, e, perm):
        """Logit: the 1h and 5m windows belong to the daily and 4h windows."""
        return self.m(torch.cat([e[0], e[1], e[2][perm], e[3][perm]], 1))[:, 0]
