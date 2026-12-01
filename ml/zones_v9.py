"""نسخهٔ ۹ — گرهٔ اصلی ۱ ساعته + «گرهٔ خروج» در تایم‌فریم پایین‌تر + تارگت در مانع بعدی (از معاملات زندهٔ کاربر، ۱ دسامبر ۲۰۲۶).

تعریف (قبل از دیدن نتایج ثابت شده):
  leg و گرهٔ اصلی: مثل نسخهٔ ۸ (zigzag ۱h روی بسته‌شدن، پایان leg با اصلاح > ۳۳٪ و ≥ ۱٫۵ ATR؛ گره = کندل(های)
       خلاف جهت داخل leg، کل کندل با سایه). اصلاح: کندل خلاف جهتی که سایه‌اش اکستریم جدید ساخته هم حساب می‌شود.
       تأیید = leg از اکستریمِ لحظهٔ پایان گروه عبور کند. leg ≥ ۳ ATR.
  گرهٔ خروج (15m و 5m جدا): آخرین جعبهٔ ≥۴ کندلی (ارتفاع ≤ ۲ ATR همان تایم‌فریم) که وسطش داخل گرهٔ اصلی است،
       از شروع گره تا لحظه‌ای که قیمت (بسته‌شدن) در جهت leg از گرهٔ اصلی خارج شد.
  معامله: اولین برخورد بعد از تأیید با لبهٔ نزدیک گرهٔ خروج (limit). حد ضرر = دقیقاً لبهٔ دور گرهٔ اصلی.
       تارگت = نزدیک‌ترین مانع: اکستریم leg تا لحظهٔ ورود، یا لبهٔ نزدیک گرهٔ بعدیِ همان leg (بالاتر برای خرید).
       فقط اگر تارگت ≥ 1R. مقایسه: همان ورود با تارگت 1R ثابت و با half1R_be_2R. و «ورود روی لبهٔ گرهٔ اصلی» (بدون گرهٔ خروج).
  ۴۸ ساعت، شبیه‌سازی ۱ دقیقه‌ای، کارمزد واقعی. پایه: کندل‌های هم‌جهت.

python -m ml.zones_v9 [--cache | --synthetic]
"""
import argparse
import logging
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from btc_agent.config import DATA_DIR

from .zones import MAKER, SELECTION_END, atr_1h, stats
from .zones_v6 import load_1m, ohlc
from .zones_v8 import MIN_LEG_ATR, MIN_REV_ATR, RETR, simulate_target

log = logging.getLogger("ml")
OUT = DATA_DIR / "ml"
TIME_STOP = pd.Timedelta(hours=48)
LTFS = ["15min", "5min"]


def main_nodes(h, counter=True):
    o, hi, lo, c = (h[k].values for k in ("open", "high", "low", "close"))
    atr = atr_1h(h)
    d, start_px, ext = 1, lo[0], hi[0]
    leg_id, group, pending, out = 0, None, [], []
    for i in range(1, len(c)):
        if d == 1:
            ext = max(ext, hi[i])
            leg = ext - start_px
            if leg > 0 and (ext - c[i]) > max(RETR * leg, MIN_REV_ATR * atr[i]):
                d, start_px, ext, group, pending, leg_id = -1, ext, lo[i], None, [], leg_id + 1
                continue
        else:
            ext = min(ext, lo[i])
            leg = start_px - ext
            if leg > 0 and (c[i] - ext) > max(RETR * leg, MIN_REV_ATR * atr[i]):
                d, start_px, ext, group, pending, leg_id = 1, ext, hi[i], None, [], leg_id + 1
                continue
        still = []
        for z in pending:
            if (d == 1 and hi[i] > z["ext_at_end"]) or (d == -1 and lo[i] < z["ext_at_end"]):
                if abs(ext - start_px) >= MIN_LEG_ATR * atr[i]:
                    out.append({**z, "confirmed_i": i})
            else:
                still.append(z)
        pending = still
        is_counter = (c[i] < o[i]) if d == 1 else (c[i] > o[i])
        if (is_counter if counter else not is_counter):
            if group is None:
                group = {"hi": hi[i], "lo": lo[i], "first_i": i, "dir": d, "start_px": start_px, "leg_id": leg_id}
            else:
                group["hi"], group["lo"] = max(group["hi"], hi[i]), min(group["lo"], lo[i])
            group["last_i"] = i
        elif group is not None:
            group["ext_at_end"] = ext
            pending.append(group)
            group = None
    return out


def exit_node(lt, lt_atr, z, t_from, t_to):
    """آخرین جعبهٔ ≥۴ کندلی داخل گرهٔ اصلی، قبل از خروج قیمت از گره."""
    i0, i1 = lt.index.searchsorted(t_from), lt.index.searchsorted(t_to)
    hi, lo, cl = lt.high.values, lt.low.values, lt.close.values
    sign = z["dir"]
    # لحظهٔ خروج: اولین بسته‌شدن بیرون گره در جهت leg
    ex = None
    for j in range(i0, i1):
        if (cl[j] > z["hi"]) if sign == 1 else (cl[j] < z["lo"]):
            ex = j
            break
    if ex is None:
        return None, None
    best, i = None, i0
    while i < ex - 3:
        top, bot, e, j = hi[i], lo[i], i, i + 1
        lim = 2.0 * lt_atr[i]
        while j < ex and j - i < 48:
            nt, nb = max(top, hi[j]), min(bot, lo[j])
            if nt - nb > lim:
                break
            top, bot, e, j = nt, nb, j, j + 1
        if e - i + 1 >= 4 and z["lo"] <= (top + bot) / 2 <= z["hi"]:
            best = {"top": min(top, z["hi"]), "bot": max(bot, z["lo"]), "end": e}
            i = e + 1
        else:
            i += 1
    return best, ex


def run(h, m1, counter):
    hh, hl = h.high.values, h.low.values
    mi = m1.index
    mh, ml, mo, mc = (m1[k].values for k in ("high", "low", "open", "close"))
    hidx = h.index
    nodes = main_nodes(h, counter)
    lts = {lt: ohlc(m1, lt) for lt in LTFS}
    lt_atr = {lt: atr_1h(v) for lt, v in lts.items()}
    rows = []
    for k, z in enumerate(nodes):
        sign, zi = z["dir"], z["confirmed_i"]
        if zi + 1 >= len(hh):
            continue
        t_from = hidx[z["first_i"]]
        t_to = hidx[zi] + pd.Timedelta(hours=1)
        far = z["lo"] if sign == 1 else z["hi"]
        entries = {"main_edge": z["hi"] if sign == 1 else z["lo"]}
        for lt in LTFS:
            en, _ = exit_node(lts[lt], lt_atr[lt], z, t_from, t_to)
            if en:
                entries[f"exit_{lt}"] = en["top"] if sign == 1 else en["bot"]
        # گره‌های بعدی همان leg (مانع)
        later = [w for w in nodes[k + 1:k + 30] if w["leg_id"] == z["leg_id"] and w["dir"] == sign]
        for name, near in entries.items():
            touch = (hl[zi + 1:] <= near) if sign == 1 else (hh[zi + 1:] >= near)
            if not touch.any():
                continue
            th = zi + 1 + int(np.argmax(touch))
            q0, q1 = mi.searchsorted(hidx[th]), mi.searchsorted(hidx[th] + pd.Timedelta(hours=1))
            segm = (ml[q0:q1] <= near) if sign == 1 else (mh[q0:q1] >= near)
            if not segm.any():
                continue
            f = q0 + int(np.argmax(segm))
            fill = min(near, mo[f]) if sign == 1 else max(near, mo[f])
            risk = (fill - far) * sign
            if risk <= 0:
                continue
            leg_ext = hh[z["first_i"]:th].max() if sign == 1 else hl[z["first_i"]:th].min()
            obst = [leg_ext] + [(w["lo"] if sign == 1 else w["hi"]) for w in later
                                if w["confirmed_i"] < th and (w["lo"] - fill if sign == 1 else fill - w["hi"]) > 0]
            target_px = min(obst) if sign == 1 else max(obst)
            room = (target_px - fill) * sign / risk
            if room < 1.0:
                continue
            end = min(mi.searchsorted(mi[f] + TIME_STOP), len(mi))
            if end <= f + 1:
                continue
            pos = ((z["hi"] + z["lo"]) / 2 - z["start_px"]) / (leg_ext - z["start_px"]) if leg_ext != z["start_px"] else np.nan
            base = {"set": "counter" if counter else "with_trend", "entry": name, "dir": sign, "fill_time": mi[f],
                    "zone_lo": z["lo"], "zone_hi": z["hi"], "entry_px": fill, "room_R": room, "pos_in_leg": pos,
                    "risk_pct": risk / fill * 100}
            for mg, tr, half in (("obstacle", room, False), ("fixed_1R", 1.0, False), ("half1R_be_2R", 2.0, True)):
                r, g1, how = simulate_target(mh, ml, mc, f, end, sign, fill, far, tr, half, MAKER)
                rows.append({**base, "mgmt": mg, "r": r, "reached_1R": g1, "exit": how})
    return pd.DataFrame(rows)


HDR = ["| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. win% | median risk | median target R |",
       "|---|---|---|---|---|---|---|---|"]


def line(label, g):
    se, co = g[g.fill_time <= SELECTION_END], g[g.fill_time > SELECTION_END]
    a, b = stats(se.r), stats(co.r)
    if a.get("n", 0) < 3 or b.get("n", 0) < 3:
        return f"| {label} | {a.get('n', 0)} | – | {b.get('n', 0)} | – | – | – | – |"
    return (f"| {label} | {a['n']} | {a['avg_r']:+.3f} ({a['t_stat']}) | {b['n']} | {b['avg_r']:+.3f} ({b['t_stat']}) | "
            f"{np.mean(co.r > 0) * 100:.0f}% | {g.risk_pct.median():.2f}% | {g.room_R.median():.2f} |")


def report(t, recent):
    L = [f"# Zones v9 — main 1h node + lower-TF exit node + target at next obstacle ({datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC})", "",
         "Main node = counter-colour 1h candle(s) inside a leg (v8, incl. wick-extreme candles). Exit node = last ≥4-candle "
         "box (15m or 5m) inside the main node before price closed out of it. Entry = limit at the exit node's near edge on "
         "first touch; stop = main node far edge (no buffer); target = nearest obstacle (leg extreme or next node of the "
         "same leg), only if ≥1R. 48h, 1-minute simulation, realistic costs. Selection ≤ 2022, confirmation 2023+.", ""]
    for mg in ("obstacle", "fixed_1R", "half1R_be_2R"):
        g = t[t.mgmt == mg]
        L += [f"## Exit: {mg}", ""] + HDR
        for en in ["exit_15min", "exit_5min", "main_edge"]:
            c = g[(g["set"] == "counter") & (g.entry == en)]
            w = g[(g["set"] == "with_trend") & (g.entry == en)]
            L.append(line(f"{en} — your nodes", c))
            L.append(line(f"{en} — your nodes, middle third of leg", c[(c.pos_in_leg >= 1 / 3) & (c.pos_in_leg <= 2 / 3)]))
            L.append(line(f"{en} — control (same colour)", w))
        L += [""]
    L += ["## Main nodes in the last 3 days (compare with your chart)", "",
          "| formed (UTC) | leg | node low | node high | 15m exit-node entry | 5m exit-node entry |", "|---|---|---|---|---|---|"]
    L += recent
    L += ["", "Real edge = positive in BOTH periods and better than the control. t below ~2 = not proven."]
    return "\n".join(L)


def main(use_cache=False, synthetic=False):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if synthetic:
        rng = np.random.default_rng(3)
        n = 400_000
        idx = pd.date_range(pd.Timestamp.now(tz="UTC").floor("h") - pd.Timedelta(minutes=n), periods=n, freq="1min")
        vol = 0.0007 * np.exp(np.convolve(rng.normal(0, 0.15, n), np.ones(240) / 15, "same"))
        cl = 60000 * np.exp(np.cumsum(vol * rng.standard_normal(n)))
        op = np.r_[cl[0], cl[:-1]]
        wig = np.abs(rng.normal(0, 1, n)) * vol * cl * 0.5
        m1 = pd.DataFrame({"open": op, "high": np.maximum(op, cl) + wig, "low": np.minimum(op, cl) - wig,
                           "close": cl, "volume": rng.uniform(5, 50, n)}, index=idx)
    else:
        m1 = load_1m(use_cache)
    h = ohlc(m1, "1h")
    t = pd.concat([run(h, m1, True), run(h, m1, False)], ignore_index=True)
    log.info("v9 rows: %d", len(t))
    # گره‌های اخیر برای مقایسه با چارت کاربر
    lts = {lt: ohlc(m1[m1.index >= m1.index[-1] - pd.Timedelta(days=6)], lt) for lt in LTFS}
    recent = []
    for z in main_nodes(h, True):
        if h.index[z["first_i"]] < h.index[-1] - pd.Timedelta(days=3):
            continue
        t_from, t_to = h.index[z["first_i"]], h.index[z["confirmed_i"]] + pd.Timedelta(hours=1)
        ent = []
        for lt in LTFS:
            en, _ = exit_node(lts[lt], atr_1h(lts[lt]), z, t_from, t_to)
            ent.append(f"{(en['top'] if z['dir'] == 1 else en['bot']):.0f}" if en else "–")
        recent.append(f"| {t_from:%d %b %H:%M} | {'up' if z['dir'] == 1 else 'down'} | {z['lo']:.0f} | {z['hi']:.0f} | {ent[0]} | {ent[1]} |")
    OUT.mkdir(parents=True, exist_ok=True)
    t.to_csv(OUT / "zones_v9_trades.csv.gz", compression="gzip", index=False)
    md = report(t, recent)
    (OUT / "zones_v9.md").write_text(md)
    print(md)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", action="store_true")
    ap.add_argument("--synthetic", action="store_true")
    a = ap.parse_args()
    main(a.cache, a.synthetic)
