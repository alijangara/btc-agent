"""نسخهٔ ۸ — تعریف کاربر (۱ دسامبر ۲۰۲۶): گره = کندل(های) خلاف جهت داخل leg ۱ ساعته.

تعریف (قبل از دیدن نتایج ثابت شده):
  leg (۱h): zigzag روی قیمت بسته‌شدن. leg صعودی ادامه دارد تا وقتی اصلاح (از سقف leg) بیشتر از ۳۳٪ طول leg نشده؛
       اصلاح بیشتر → leg تمام و leg نزولی از سقف شروع می‌شود (و برعکس). برای جلوگیری از نویز، برگشت باید دست‌کم
       ۱٫۵ ATR هم باشد. leg معتبر برای گره: طول ≥ ۳ ATR(1h).
  گره: کندل قرمز ۱ ساعته (یا چند قرمز پشت سر هم) داخل leg صعودی؛ کندل سبز داخل leg نزولی.
       محدوده = کل کندل(ها)، سقف تا کف با سایه. تأیید = leg بعد از آن سقف/کف جدید بسازد (همه نقطه‌ای در زمان).
  معامله: فقط اولین برخورد بعد از تأیید؛ limit روی لبهٔ نزدیک؛ حد ضرر = لبهٔ دور ± b×ATR(1h)، b = ۰٫۲ (اصلی) یا ۰٫۵.
       room to run: فاصلهٔ ورود تا سقف/کف leg (تا لحظهٔ ورود) ≥ 1R؛ وگرنه معامله نمی‌شود.
  خروج: plain_2R، half1R_be_2R، و leg_extreme (تارگت = سقف/کف leg در لحظهٔ ورود). ۴۸ ساعت. شبیه‌سازی ۱ دقیقه‌ای.
  پایه: کندل‌های هم‌جهت داخل leg (سبز در leg صعودی) با همان قوانین.

python -m ml.zones_v8 [--cache | --synthetic]
"""
import argparse
import logging
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from btc_agent.config import DATA_DIR

from .zones import MAKER, SELECTION_END, SLIP, TAKER, atr_1h, stats
from .zones_v6 import load_1m, ohlc

log = logging.getLogger("ml")
OUT = DATA_DIR / "ml"
RETR = 0.33
MIN_REV_ATR = 1.5
MIN_LEG_ATR = 3.0
BUFFERS = [0.2, 0.5]
TIME_STOP = pd.Timedelta(hours=48)


def nodes_from_legs(h, counter=True):
    """zigzag آنلاین + گره‌ها. counter=True: کندل‌های خلاف جهت (تعریف کاربر)؛ False: کندل‌های هم‌جهت (پایه)."""
    o, hi, lo, c = (h[k].values for k in ("open", "high", "low", "close"))
    atr = atr_1h(h)
    n = len(c)
    d, start_px, ext, ext_i = 1, lo[0], hi[0], 0
    group = None                    # گروه کندل‌های در حال تشکیل
    pending = []                    # گره‌های منتظر تأیید: (hi, lo, leg_ext_before, formed_i, dir, start_px)
    out = []
    for i in range(1, n):
        # ادامه/پایان leg
        if d == 1:
            if hi[i] > ext:
                ext, ext_i = hi[i], i
            leg = ext - start_px
            if leg > 0 and (ext - c[i]) > max(RETR * leg, MIN_REV_ATR * atr[i]):
                d, start_px, ext, ext_i, group, pending = -1, ext, lo[i], i, None, []
                continue
        else:
            if lo[i] < ext:
                ext, ext_i = lo[i], i
            leg = start_px - ext
            if leg > 0 and (c[i] - ext) > max(RETR * leg, MIN_REV_ATR * atr[i]):
                d, start_px, ext, ext_i, group, pending = 1, ext, hi[i], i, None, []
                continue
        # تأیید گره‌های قبلی: leg اکستریم جدید ساخت
        still = []
        for z in pending:
            if (d == 1 and hi[i] > z["ext_before"]) or (d == -1 and lo[i] < z["ext_before"]):
                if abs(ext - start_px) >= MIN_LEG_ATR * atr[i]:
                    out.append({**z, "confirmed_i": i})
            else:
                still.append(z)
        pending = still
        # گروه کندل‌ها
        is_counter = (c[i] < o[i]) if d == 1 else (c[i] > o[i])
        pick = is_counter if counter else not is_counter
        if pick and i != ext_i:
            if group is None:
                group = {"hi": hi[i], "lo": lo[i], "first_i": i, "ext_before": ext,   # اکستریم leg قبل از گروه
                         "dir": d, "start_px": start_px}
            else:
                group["hi"], group["lo"] = max(group["hi"], hi[i]), min(group["lo"], lo[i])
            group["last_i"] = i
        elif group is not None:
            pending.append(group)
            group = None
    return out


def simulate_target(hi, lo, cl, f, end, sign, fill, stop, target_r, half, entry_cost):
    risk = (fill - stop) * sign
    c = lambda p: p * fill / risk  # noqa: E731
    bad = TAKER + SLIP
    t1, tg = fill + sign * risk, fill + sign * target_r * risk
    got_half, got1 = False, False
    for j in range(f, end):
        if not got_half and ((lo[j] <= stop) if sign == 1 else (hi[j] >= stop)):
            return -1 - c(entry_cost + bad), got1, "stop"
        if got_half and ((lo[j] <= fill) if sign == 1 else (hi[j] >= fill)):
            return 0.5 - c(entry_cost + 0.5 * MAKER + 0.5 * bad), True, "half_then_be"
        if j > f:
            if (hi[j] >= t1) if sign == 1 else (lo[j] <= t1):
                got1 = True
                if half:
                    got_half = True
            if (hi[j] >= tg) if sign == 1 else (lo[j] <= tg):
                r = (0.5 + 0.5 * target_r) if half else target_r
                return r - c(entry_cost + MAKER), True, "target"
    last = (cl[end - 1] - fill) * sign / risk
    if got_half:
        return 0.5 + 0.5 * last - c(entry_cost + 0.5 * MAKER + 0.5 * bad), True, "half_then_time"
    return last - c(entry_cost + bad), got1, "time"


def run(h, m1, counter):
    hh, hl = h.high.values, h.low.values
    atr = atr_1h(h)
    mi = m1.index
    mh, ml, mo, mc = (m1[k].values for k in ("high", "low", "open", "close"))
    hidx = h.index
    rows = []
    for z in nodes_from_legs(h, counter):
        sign, zi = z["dir"], z["confirmed_i"]
        near, far = (z["hi"], z["lo"]) if sign == 1 else (z["lo"], z["hi"])
        if zi + 1 >= len(hh):
            continue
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
        leg_ext = hh[z["first_i"]:th].max() if sign == 1 else hl[z["first_i"]:th].min()
        end = min(mi.searchsorted(mi[f] + TIME_STOP), len(mi))
        if end <= f + 1:
            continue
        pos = ((z["hi"] + z["lo"]) / 2 - z["start_px"]) / (leg_ext - z["start_px"]) if leg_ext != z["start_px"] else np.nan
        for b in BUFFERS:
            stop = far - sign * b * atr[z["last_i"]]
            risk = (fill - stop) * sign
            if risk <= 0:
                continue
            room = (leg_ext - fill) * sign / risk
            if room < 1.0:
                continue
            base = {"set": "counter" if counter else "with_trend", "dir": sign, "buffer": b,
                    "zone_lo": z["lo"], "zone_hi": z["hi"], "n_candles": z["last_i"] - z["first_i"] + 1,
                    "pos_in_leg": pos, "room_R": room, "formed": hidx[z["first_i"]], "fill_time": mi[f],
                    "hours_to_touch": (mi[f] - hidx[zi]).total_seconds() / 3600, "risk_pct": risk / fill * 100}
            for name, tr, half in (("plain_2R", 2.0, False), ("half1R_be_2R", 2.0, True), ("leg_extreme", room, False)):
                r, g1, how = simulate_target(mh, ml, mc, f, end, sign, fill, stop, tr, half, MAKER)
                rows.append({**base, "mgmt": name, "r": r, "reached_1R": g1, "exit": how})
    return pd.DataFrame(rows)


HDR = ["| group | sel. n | sel. avg R (t) | conf. n | conf. avg R (t) | conf. profit% | conf. 1R% | median risk |",
       "|---|---|---|---|---|---|---|---|"]


def line(label, g):
    se, co = g[g.fill_time <= SELECTION_END], g[g.fill_time > SELECTION_END]
    a, b = stats(se.r), stats(co.r)
    if a.get("n", 0) < 3 or b.get("n", 0) < 3:
        return f"| {label} | {a.get('n', 0)} | – | {b.get('n', 0)} | – | – | – | – |"
    return (f"| {label} | {a['n']} | {a['avg_r']:+.3f} ({a['t_stat']}) | {b['n']} | {b['avg_r']:+.3f} ({b['t_stat']}) | "
            f"{np.mean(co.r > 0) * 100:.0f}% | {co.reached_1R.mean() * 100:.0f}% | {g.risk_pct.median():.2f}% |")


def report(t):
    L = [f"# Zones v8 — counter-colour candles inside 1h legs ({datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC})", "",
         "Leg = 1h zigzag on closes, ends when the pullback exceeds 33% of the leg (and ≥1.5 ATR). Node = the whole "
         "red 1h candle(s) inside an up-leg (green inside a down-leg), confirmed when the leg makes a new extreme. "
         "First touch only, limit at near edge, stop far edge ± b·ATR(1h), room to the leg extreme ≥ 1R. "
         "48h time stop, 1-minute simulation, realistic costs. Selection ≤ 2022, confirmation 2023+. "
         "'with_trend' = same rules on same-colour candles (control).", ""]
    for b in BUFFERS:
        for mg in ("half1R_be_2R", "plain_2R", "leg_extreme"):
            g = t[(t.buffer == b) & (t.mgmt == mg)]
            c, w = g[g["set"] == "counter"], g[g["set"] == "with_trend"]
            L += [f"## Stop buffer {b} ATR — exit {mg}", ""] + HDR
            L.append(line("COUNTER candles (your nodes)", c))
            L.append(line("  long (red in up-leg)", c[c.dir == 1]))
            L.append(line("  short (green in down-leg)", c[c.dir == -1]))
            L.append(line("  node in lower third of leg", c[c.pos_in_leg < 1 / 3]))
            L.append(line("  node in middle third", c[(c.pos_in_leg >= 1 / 3) & (c.pos_in_leg <= 2 / 3)]))
            L.append(line("  node in upper third", c[c.pos_in_leg > 2 / 3]))
            L.append(line("  1 candle", c[c.n_candles == 1]))
            L.append(line("  2+ candles", c[c.n_candles >= 2]))
            L.append(line("  room ≥ 2R", c[c.room_R >= 2]))
            L.append(line("  touched within 12h", c[c.hours_to_touch <= 12]))
            L.append(line("  touched after 12h", c[c.hours_to_touch > 12]))
            L.append(line("CONTROL same-colour candles", w))
            L += [""]
    L += ["Real edge = positive in BOTH periods and clearly better than the control. t below ~2 = not proven."]
    return "\n".join(L)


def main(use_cache=False, synthetic=False):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if synthetic:
        rng = np.random.default_rng(2)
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
    log.info("v8 rows: %d", len(t))
    OUT.mkdir(parents=True, exist_ok=True)
    t.to_csv(OUT / "zones_v8_trades.csv.gz", compression="gzip", index=False)
    md = report(t)
    recent = [z for z in nodes_from_legs(h, True) if h.index[z["first_i"]] >= h.index[-1] - pd.Timedelta(days=5)]
    md += "\n\n## Nodes found in the last 5 days (for comparison with the user's chart)\n\n"
    md += "| formed (UTC) | leg | node low | node high | candles | confirmed (UTC) |\n|---|---|---|---|---|---|\n"
    for z in recent:
        md += (f"| {h.index[z['first_i']]:%d %b %H:%M} | {'up' if z['dir'] == 1 else 'down'} | {z['lo']:.0f} | {z['hi']:.0f} | "
               f"{z['last_i'] - z['first_i'] + 1} | {h.index[z['confirmed_i']]:%d %b %H:%M} |\n")
    (OUT / "zones_v8.md").write_text(md)
    print(md)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", action="store_true")
    ap.add_argument("--synthetic", action="store_true")
    a = ap.parse_args()
    main(a.cache, a.synthetic)
