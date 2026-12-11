"""علامت‌های کاربر روی ichi_nodes2.pdf را عددی می‌کند: حلقه‌ها (گره کاربر)، تیک و ضربدر (درست/غلط برای جعبهٔ مدل).
ورودی: پوشهٔ تصاویر لایهٔ علامت (pdfimages -png) و ichi_nodes2_pages.json؛ خروجی: data/ml/ichi2_user.json
python -m ml.digitize_ichi2 <overlay_dir>
"""
import json
import sys
from pathlib import Path

import numpy as np
from matplotlib.dates import num2date
from PIL import Image
from scipy import ndimage as ndi
from skimage.morphology import skeletonize

from .daily_nodes import OUT

W, H = 1800, 905


def to_data(meta, px, py):
    fx, fy = px / W, 1 - py / H
    x0, y0, x1, y1 = meta["pos"]
    xd = meta["xlim"][0] + (fx - x0) / (x1 - x0) * (meta["xlim"][1] - meta["xlim"][0])
    yd = meta["ylim"][0] + (fy - y0) / (y1 - y0) * (meta["ylim"][1] - meta["ylim"][0])
    return xd, yd


def to_px(meta, xd, yd):
    x0, y0, x1, y1 = meta["pos"]
    fx = x0 + (xd - meta["xlim"][0]) / (meta["xlim"][1] - meta["xlim"][0]) * (x1 - x0)
    fy = y0 + (yd - meta["ylim"][0]) / (meta["ylim"][1] - meta["ylim"][0]) * (y1 - y0)
    return fx * W, (1 - fy) * H


def junctions(sk):
    k = ndi.convolve(sk.astype(int), np.ones((3, 3), int), mode="constant") - 1
    return int(((k >= 3) & sk).sum())


def main():
    src = Path(sys.argv[1])
    metas = {m["page"]: m for m in json.loads((OUT / "ichi_nodes2_pages.json").read_text())}
    model = json.loads((OUT / "ichi_nodes2.json").read_text())
    from matplotlib.dates import date2num
    import pandas as pd
    out = {"loops": [], "marks": [], "legs": []}
    for page, meta in metas.items():
        a = np.asarray(Image.open(src / f"x-{2 * (page - 2) + 1:03d}.png")) > 60
        if not a.any():
            continue
        dil = ndi.binary_dilation(a, iterations=4)
        filled = ndi.binary_fill_holes(dil)
        holes, nh = ndi.label(filled & ~dil)
        for h in range(1, nh + 1):
            ys, xs = np.nonzero(holes == h)
            if len(xs) < 1500:
                continue
            (t0, p_hi), (t1, p_lo) = to_data(meta, xs.min(), ys.min()), to_data(meta, xs.max(), ys.max())
            out["loops"].append({"page": page, "sym": meta["sym"], "from": str(num2date(t0).date()),
                                 "to": str(num2date(t1).date()), "lo": p_lo, "hi": p_hi,
                                 "px": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]})
        # تکه‌های یک حلقه که خط لگ از وسطش رد شده را یکی کن
        bxs = []
        for h in range(1, nh + 1):
            ys, xs = np.nonzero(holes == h)
            if len(xs) >= 1500:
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
        out["loops"] = [lp for lp in out["loops"] if lp["page"] != page]
        for x0, y0, x1, y1 in bxs:
            (t0, p_hi), (t1, p_lo) = to_data(meta, x0, y0), to_data(meta, x1, y1)
            out["loops"].append({"page": page, "sym": meta["sym"], "from": str(num2date(t0).date()),
                                 "to": str(num2date(t1).date()), "lo": p_lo, "hi": p_hi,
                                 "px": [int(x0), int(y0), int(x1), int(y1)]})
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
            if hole > 0.25:
                kind = "loop"
            elif max(bw, bh) > 330 or L > 520:
                kind = "leg"
            elif junctions(sk) >= 1 and L < 520:
                kind = "X"
            else:
                kind = "check"
            cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
            rec = {"page": page, "sym": meta["sym"], "kind": kind, "px": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]}
            if kind == "leg":
                # دو سر خط: نقطه‌های بالاترین و پایین‌ترین
                top = (xs[ys.argmin()], ys.min())
                bot = (xs[ys.argmax()], ys.max())
                (ta, pa), (tb, pb) = to_data(meta, *top), to_data(meta, *bot)
                rec.update({"a": [str(num2date(ta).date()), pa], "b": [str(num2date(tb).date()), pb]})
                out["legs"].append(rec)
            elif kind in ("X", "check"):
                # نزدیک‌ترین جعبهٔ مدل در همین صفحه
                best = None
                for nd in model[meta["sym"]]:
                    x0p, y0p = to_px(meta, date2num(pd.Timestamp(nd["from"])), nd["hi"])
                    x1p, y1p = to_px(meta, date2num(pd.Timestamp(nd["to"]) + pd.Timedelta("1D")), nd["lo"])
                    x0p, x1p = max(x0p, meta["pos"][0] * W), min(x1p, meta["pos"][2] * W)
                    if x1p < meta["pos"][0] * W or x0p > meta["pos"][2] * W:
                        continue
                    dx = max(x0p - cx, 0, cx - x1p)
                    dy = max(y0p - cy, 0, cy - y1p)
                    dist = (dx * dx + dy * dy) ** .5
                    if best is None or dist < best[0]:
                        best = (dist, nd["node"])
                rec.update({"node": best[1] if best else None, "dist_px": round(best[0]) if best else None})
                out["marks"].append(rec)
    # اصلاح دستی پس از بازبینی چشمی: علامت صفحهٔ 64 کنار XRP-10 تیک است نه ضربدر
    for m in out["marks"]:
        if m["page"] == 64 and m["node"] == "XRP-10":
            m["kind"] = "check"
    (OUT / "ichi2_user.json").write_text(json.dumps(out, indent=1))
    print(len(out["loops"]), "loops", len(out["legs"]), "legs",
          sum(m["kind"] == "X" for m in out["marks"]), "X", sum(m["kind"] == "check" for m in out["marks"]), "checks")


if __name__ == "__main__":
    main()
