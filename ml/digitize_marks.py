"""علامت‌های دستی کاربر روی یک PDF خروجی ما را عددی می‌کند (لایهٔ تصویری قلم که روی صفحه گذاشته شده).
حلقه = گره کاربر (جعبهٔ داخل حلقه به تاریخ و قیمت)، ضربدر/تیک = غلط/درست برای نزدیک‌ترین جعبهٔ مدل.
python -m ml.digitize_marks <pdf> <pages.json> <model.json> <out.json>
model.json: فهرست گره‌ها با name/from/to/lo/hi (یا دیکشنری sym -> فهرست با node/...)
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.dates import date2num, num2date
from PIL import Image
from scipy import ndimage as ndi
from skimage.morphology import skeletonize

from .digitize_ichi2 import W, H, junctions, to_data, to_px

MIN_HOLE = int(__import__('os').environ.get('MIN_HOLE', 1500))


def overlays(pdf):
    tmp = Path(tempfile.mkdtemp())
    subprocess.run(["pdfimages", "-png", pdf, str(tmp / "x")], check=True)
    lst = subprocess.run(["pdfimages", "-list", pdf], capture_output=True, text=True).stdout.splitlines()[2:]
    out = {}
    for k, line in enumerate(lst):
        f = line.split()
        if f[2] == "smask":
            out[int(f[0])] = tmp / f"x-{k:03d}.png"
    return out


def main():
    pdf, pages_json, model_json, out_json = sys.argv[1:5]
    metas = {m["page"]: m for m in json.loads(Path(pages_json).read_text())}
    model = json.loads(Path(model_json).read_text())
    if isinstance(model, dict):
        model = [dict(n, sym=s) for s, v in model.items() for n in v]
    for n in model:
        n.setdefault("name", n.get("node"))
    res = {"loops": [], "marks": []}
    for page, path in sorted(overlays(pdf).items()):
        meta = metas.get(page)
        if meta is None:
            continue
        a = np.asarray(Image.open(path)) > 60
        if not a.any():
            continue
        dil = ndi.binary_dilation(a, iterations=4)
        holes, nh = ndi.label(ndi.binary_fill_holes(dil) & ~dil)
        bxs = []
        for h in range(1, nh + 1):
            ys, xs = np.nonzero(holes == h)
            if len(xs) >= MIN_HOLE:
                bxs.append([xs.min(), ys.min(), xs.max(), ys.max()])
        merged = True
        while merged:
            merged = False
            for i in range(len(bxs)):
                for j in range(i + 1, len(bxs)):
                    A, B = bxs[i], bxs[j]
                    if A[0] - 14 <= B[2] and B[0] - 14 <= A[2] and A[1] - 14 <= B[3] and B[1] - 14 <= A[3]:
                        bxs[i] = [min(A[0], B[0]), min(A[1], B[1]), max(A[2], B[2]), max(A[3], B[3])]
                        del bxs[j]
                        merged = True
                        break
                if merged:
                    break
        for x0, y0, x1, y1 in bxs:
            (t0, p_hi), (t1, p_lo) = to_data(meta, x0, y0), to_data(meta, x1, y1)
            res["loops"].append({"page": page, "sym": meta["sym"], "from": num2date(t0).strftime("%Y-%m-%d %H:%M"),
                                 "to": num2date(t1).strftime("%Y-%m-%d %H:%M"), "lo": p_lo, "hi": p_hi})
        lab, n = ndi.label(dil)
        for c in range(1, n + 1):
            comp = lab == c
            ys, xs = np.nonzero(comp & a)
            if len(xs) < 30:
                continue
            bw, bh = xs.max() - xs.min(), ys.max() - ys.min()
            hole = (ndi.binary_fill_holes(comp).sum() - comp.sum()) / max(1, bw * bh)
            sk = skeletonize(comp)
            L = int(sk.sum())
            if hole > 0.25 or max(bw, bh) > 330 or L > 520:
                continue
            kind = "X" if junctions(sk) >= 1 else "check"
            cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
            best = None
            for nd in model:
                if nd.get("sym", meta["sym"]) != meta["sym"]:
                    continue
                x0p, y0p = to_px(meta, date2num(pd.Timestamp(nd["from"])), nd["hi"])
                x1p, y1p = to_px(meta, date2num(pd.Timestamp(nd["to"]) + pd.Timedelta("1D")), nd["lo"])
                if x1p < meta["pos"][0] * W or x0p > meta["pos"][2] * W:
                    continue
                dist = (max(x0p - cx, 0, cx - x1p) ** 2 + max(y0p - cy, 0, cy - y1p) ** 2) ** .5
                if best is None or dist < best[0]:
                    best = (dist, nd["name"])
            res["marks"].append({"page": page, "kind": kind, "node": best[1] if best else None,
                                 "dist_px": round(best[0]) if best else None})
    Path(out_json).write_text(json.dumps(res, indent=1))
    print(len(res["loops"]), "loops;", [(m["kind"], m["node"], m["dist_px"]) for m in res["marks"]])
    for lp in res["loops"]:
        print(lp["page"], lp["from"], lp["to"], f"{lp['lo']:.4g}-{lp['hi']:.4g}")


if __name__ == "__main__":
    main()
