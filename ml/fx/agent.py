"""Gold & forex agent on the OANDA demo account (real demo orders, practice server only).

Strategy: v3 (lines from the past only, volatility-scaled for each instrument), 1h-trend and 1.5R-room filters off.
Signal rules since 23 Dec 2026 (same as the crypto agent, see rules()): purple band halved, only real breakouts,
confirmation by one step of the instrument, one return per breakout, target 1 = one band width, no final target. Every 5 minutes the engine is re-run on OANDA's mid candles: each signal that is
confirmed and waiting for price to come back to the entry becomes two half-size LIMIT orders at the entry with the
stop on fill:
  A: take profit at target 1 = +1R = one band width              -> "close half at +1R"
  B: no take profit, managed by the stop only
Every minute: once A has closed at its take profit, B's stop moves to +0.3R and a 0.7R trailing stop is added
("stop to +0.3R, then trail 0.7R"). Risk: 0.25% of the account's NAV per signal. Max 20 signals open at once. No new
entries on weekends and on 25 Dec, 28 Dec and 1 Jan (entry orders are taken off then and put back afterwards if price
has not returned meanwhile; the same when all places are taken).

python -m ml.fx.agent --loop-minutes 330 [--telegram]
State and app data: data/paper_fx/ (the Gold & FX app reads app_data.json and bars/*.json).
"""
import argparse
import hashlib
import json
import os
import pickle
import time
import traceback
import contextlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

os.environ["USE_TREND"] = "0"
os.environ["USE_ROOM"] = "0"
from ml.v3.mains import third_lines  # noqa: E402
from ml.v3 import engine as EN  # noqa: E402
from ml.v3 import lines as LN  # noqa: E402
from ml.v3 import run as RN  # noqa: E402
from ml.fx import data as FXD  # noqa: E402
from ml.fx.oanda import PRACTICE, Client, oname, sname  # noqa: E402

GO_LIVE = pd.Timestamp(os.environ.get("OANDA_GO_LIVE", "2026-12-21T21:00:00Z"))
RN.SIG_START = GO_LIVE - pd.Timedelta("1h")
RISK, MAX_OPEN = 0.0025, 20  # 0.25% of NAV (user 2026-12-21: more trades within OANDA margin)
NO_TRADE_DAYS = {"2026-12-25", "2026-12-28", "2027-01-01"}
M5_FROM = GO_LIVE - pd.Timedelta(days=30)  # fixed, so that bands and breakouts of the past never change
RULE = "b1"  # suffix of the keys of signals made by the rules of 23 Dec 2026
HIST_FROM = pd.Timestamp("2012-01-01", tz="UTC")
CACHE = Path(os.environ.get("OANDA_CACHE", "/tmp/oanda_cache"))
OUT = Path(os.environ.get("OANDA_OUT", "data/paper_fx"))
AGG = {"open": "first", "high": "max", "low": "min", "close": "last"}
INSTR = FXD.INSTRUMENTS + FXD.INDICES
TWINS = {"NAS100USD", "SPX500USD"}  # move almost as one (0.94): one open trade per direction for the two (user, 29 Dec 2026)
EXIT = {"TAKE_PROFIT_ORDER": "target", "STOP_LOSS_ORDER": "stop", "TRAILING_STOP_LOSS_ORDER": "trail",
        "MARKET_ORDER_TRADE_CLOSE": "closed", "MARGIN_CLOSEOUT": "margin closeout"}


STEP_LINES = True  # trade the step lines of empty areas too (user, 29 Dec 2026, demo; the 2026 replay was negative)
CONF_LOOSE = "line"  # before the step is reached only a 1h close back across the line ends a breakout, not a touch of
# the entry (user, 30 Dec 2026)
CONF_FRAC = 0.8  # a breakout is confirmed after 80% of one step (user, 29 Dec 2026; before: a full step)


def rules(sc, new=True):
    """Signal rules of the crypto agent (user, 23 Dec 2026); sc = volatility scale of the instrument."""
    EN.BAND_K, EN.USE_TARGET = (4.0, False) if new else (8.0, True)
    EN.EST = EN.CONF_STEP = EN.NEAR_WICK = EN.NEAR_LIM = new
    EN.STEP_DEFAULT = 0.037 * sc
    EN.CONF_FRAC = CONF_FRAC
    EN.CONF_LOOSE = CONF_LOOSE
    RN.STEP_LINES = STEP_LINES


def log(*a):
    print(pd.Timestamp.now(tz="UTC").strftime("%H:%M:%S"), *a, flush=True)


def kid(key):
    return "v3" + hashlib.sha1(key.encode()).hexdigest()[:10]


# ---------------------------------------------------------------- telegram
CTRL = None


def CTRL_ID(key):
    from ml.paper.control import tid
    return tid(key)


def send(text):
    import requests
    text = "🥇 طلا/فارکس (OANDA دمو) — " + text
    log("TG>", text.replace("\n", " | "))
    tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if tok and chat:
        try:
            requests.post(f"https://api.telegram.org/bot{tok}/sendMessage", data={"chat_id": chat, "text": text},
                          timeout=30)
        except Exception as e:
            log("telegram", e)


# ---------------------------------------------------------------- data (OANDA mid candles)
def update_data(c, sym):
    CACHE.mkdir(parents=True, exist_ok=True)
    fh, f5 = CACHE / f"{sym}_H1.parquet", CACHE / f"{sym}_M5.parquet"
    h = pd.read_parquet(fh) if fh.exists() else None
    h_new = c.history(sym, "H1", HIST_FROM if h is None else h.index[-1] + pd.Timedelta("1s"))
    h = h_new if h is None else pd.concat([h, h_new])
    h = h[~h.index.duplicated(keep="last")].sort_index()
    m5 = pd.read_parquet(f5) if f5.exists() else None
    if m5 is not None and (not len(m5) or m5.index[0] > M5_FROM + pd.Timedelta(days=4)):
        m5 = None  # cache starts too late: load again
    start = M5_FROM if m5 is None else m5.index[-1] + pd.Timedelta("1s")
    m_new = c.history(sym, "M5", start)
    m5 = m_new if m5 is None else pd.concat([m5, m_new])
    m5 = m5[~m5.index.duplicated(keep="last")].sort_index()
    m5 = m5[m5.index >= M5_FROM]
    h.to_parquet(fh)
    m5.to_parquet(f5)


def scale_of(sym, h):
    f = CACHE / "scale.json"
    try:
        sc = json.loads(f.read_text())
    except Exception:
        sc = {}
    if sym not in sc:
        sc[sym] = FXD.vol_scale(h, GO_LIVE)
        f.write_text(json.dumps(sc))
    return sc[sym]


def analyse(sym, new=True, raw=False):
    """Engine replay on the cached candles. Returns signal records with lines, last price and chart bars."""
    try:
        RN.SIG_START = GO_LIVE - pd.Timedelta("1h")  # only signals whose breakout closes after go-live
        hc = pd.read_parquet(CACHE / f"{sym}_H1.parquet")
        m5 = pd.read_parquet(CACHE / f"{sym}_M5.parquet")
        op = m5[m5.index >= hc.index[-1] + pd.Timedelta("1h")]
        h = pd.concat([hc, op.resample("1h").agg(AGG).dropna()]) if len(op) else hc
        d = hc.resample("1D").agg(AGG).dropna()
        if len(d) and d.index[-1] + pd.Timedelta("1D") > hc.index[-1] + pd.Timedelta("1h"):
            d = d.iloc[:-1]
        sc = scale_of(sym, hc)
        LN.G_TOL, LN.G_GAP, LN.R_TOL, LN.R_GAP = 0.015 * sc, 0.15 * sc, 0.005 * sc, 0.025 * sc
        rules(sc, new)
        EN.THRU = FXD.spread(sym) / 2 / float(hc.close.values[-1])  # mid must pass the entry by half a spread
        tick = 1.0 / FXD.point(sym)
        pre = EN.prep(h, m5)
        months = pd.period_range(GO_LIVE.strftime("%Y-%m"), pd.Timestamp.now(tz="UTC").strftime("%Y-%m"),
                                 freq="M").strftime("%Y-%m")
        uni = {(m, sym) for m in months}
        lf, lkey = CACHE / f"{sym}_lines.pkl", str(hc.index[-1])
        lc, rs = None, None
        if lf.exists():
            try:
                cch = pickle.loads(lf.read_bytes())
                if cch.get("key") == lkey:
                    lc = cch["v"]
                elif cch.get("n") is not None and cch["n"] < len(hc) and str(hc.index[cch["n"] - 1]) == cch["key"]:
                    rs = (cch["n"] - 1, cch["v"][2])
            except Exception:
                pass
        recs, sets, hist, reds, dpos = RN.run_version(sym, sym, m5, h, d, True, uni, tick, pre,
                                                      n_complete=len(hc), lines_cache=lc, red_state=rs)
        if lc is None:
            lf.write_bytes(pickle.dumps({"key": lkey, "n": len(hc), "v": (sets, hist, reds)}))
        if raw:
            return recs, h, m5
        px = float(m5.close.values[-1])
        syn = sorted(x["p"] for x in RN.LAST_SYN if x["ret"] is None) if RN.STEP_LINES else []
        was_syn = {x["p"] for x in RN.LAST_SYN} if RN.STEP_LINES else set()
        j = dpos[-1]
        greens = [float(g) for g in (sets[j] if j >= 0 else ())]
        lk = len(h) - 1
        reda = sorted({float(r["p"]) for r in reds if r["act"] <= lk and (r["ret"] is None or r["ret"] > lk)})
        redl = [r for r in reda if abs(r / px - 1) < 0.05]
        out = []
        for x in recs:
            key = f"{sym}|{x['line']:.10g}|{x['dir']}|{pd.Timestamp(x['break_t']).isoformat()}|{RULE}"
            out.append({"key": key, "sym": sym, "dir": int(x["dir"]), "line": float(x["line"]), "E": float(x["E"]),
                        "S": float(x["S"]), "T_conf": None, "step": x.get("step"), "syn": x["line"] in was_syn,
                        "status": x["status"], "conf_t": str(x.get("conf_t")), "break_t": str(x["break_t"])})
        enc = lambda df: [[int(i.timestamp()), *[float(f"{v:.6g}") for v in r]] for i, r in
                          zip(df.index, df[["open", "high", "low", "close"]].values)]
        bars = {"h1": enc(h.tail(900)), "m5": enc(m5.tail(300)),
                "d1": enc(h.tail(24 * 420).resample("1D").agg(AGG).dropna())}
        return sym, out, {"greens": greens, "reds": redl, "reds_all": reda, "syn": syn, "mains": third_lines(greens, reds + (RN.LAST_SYN if RN.STEP_LINES else []), len(hc) - 1), "px": px, "bars": bars, "last": str(hc.index[-1])}
    except Exception:
        traceback.print_exc()
        return sym, [], None


# ---------------------------------------------------------------- state
def load_state():
    f = OUT / "oanda_state.json"
    try:
        return json.loads(f.read_text())
    except Exception:
        return {"keys": {}, "trades": {}, "last_tid": None, "skips": [], "started": str(pd.Timestamp.now(tz="UTC"))}


def save_state(st):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "oanda_state.json").write_text(json.dumps(st, indent=0, default=str))


def no_trade_now(now):
    return now.dayofweek == 5 or (now.dayofweek == 6 and now.hour < 22) or (now.dayofweek == 4 and now.hour >= 21) \
        or now.strftime("%Y-%m-%d") in NO_TRADE_DAYS


# ---------------------------------------------------------------- trading cycle
def twin_taken(st, open_keys, sym, sd, key):
    return sym in TWINS and any(q != key and st["keys"][q]["sym"] in TWINS and st["keys"][q]["dir"] == sd
                                for q in open_keys if q in st["keys"])


def twin_guard(c, st, now):
    """Every minute: once one of the two index twins has a trade, waiting orders in the same direction are taken off.
    They come back when that trade is closed, if the signal is still waiting."""
    keys = [q for q, k in st["keys"].items() if k["sym"] in TWINS and k.get("status") == "pending"]
    if not keys:
        return
    open_keys = {t.get("clientExtensions", {}).get("comment", "") for t in c.open_trades()}
    hit = [q for q in keys if q not in open_keys and twin_taken(st, open_keys, st["keys"][q]["sym"], st["keys"][q]["dir"], q)]
    if not hit:
        return
    left = set()
    for o in c.pending_orders():
        q = o.get("clientExtensions", {}).get("comment", "")
        if o.get("type") == "LIMIT" and q in hit:
            code, _ = c.cancel(o["id"])
            log("index twin has a trade: cancel", q, o["id"], code)
            if code != 200:
                left.add(q)  # try again next minute
    for q in hit:
        if q not in left:
            st["keys"][q].update(status="paused: index twin has a trade", ended=str(now))


def sync_orders(c, st, sigs, nav, conv, now, ok_syms):
    """Place entry orders for waiting signals, cancel those no longer valid."""
    pend = [o for o in c.pending_orders() if o.get("type") == "LIMIT" and
            o.get("clientExtensions", {}).get("tag") == "v3"]
    by_key = {}
    for o in pend:
        by_key.setdefault(o["clientExtensions"].get("comment", ""), []).append(o)
    trades = c.open_trades()
    open_keys = {st["trades"].get(t["id"], {}).get("key") for t in trades} - {None}
    open_dir = {}
    for t in trades:
        open_dir.setdefault(sname(t["instrument"]), set()).add(1 if float(t["currentUnits"]) > 0 else -1)
    for key, k in st["keys"].items():  # our entry orders that OANDA removed without a fill (e.g. not enough margin)
        if k.get("status") == "pending" and key not in by_key and key not in open_keys:
            k["status"] = "cancelled by OANDA (e.g. not enough margin)"
            log("gone", key)
    waiting = {s["key"]: s for s in sigs if s["status"] == "no return yet"}
    status = {s["key"]: s["status"] for s in sigs}
    blocked = no_trade_now(now)
    full = len(open_keys) >= MAX_OPEN
    # cancel: signal not waiting any more (unless the engine already counts it as filled and it may still fill),
    # weekend/holiday, or the open-trade cap is reached
    for key, orders in by_key.items():
        if key.split("|")[0] not in ok_syms and not blocked and not full:
            continue  # this instrument could not be analysed now: leave its orders as they are
        keep = (key in waiting or status.get(key) == "open") and not blocked and not full
        if not keep:
            for o in orders:
                code, _ = c.cancel(o["id"])
                log("cancel", key, o["id"], code)
            if key in st["keys"] and st["keys"][key].get("status") == "pending":
                was = str(status.get(key, "-"))
                st["keys"][key]["status"] = (
                    "cancelled: replaced by the new breakout rules" if not key.endswith("|" + RULE) else
                    "second return" if was.startswith("line used") else f"cancelled: signal ended ({was})"
                    if key not in waiting and key.split("|")[0] in ok_syms else "paused: no new trades now" if blocked else "paused: max open trades")
                st["keys"][key]["ended"] = str(now)
    # orders taken off for a weekend, holiday or full account: over once price has returned meanwhile
    for key, k in st["keys"].items():
        if str(k.get("status", "")).startswith("paused") and k["sym"] in ok_syms and key not in waiting:
            k.update(status="second return" if str(status.get(key)).startswith("line used") else
                     "cancelled: price returned while no new trades were allowed", ended=str(now))
    if blocked or full:
        return
    n_new = 0
    for key, s in waiting.items():
        old = st["keys"].get(key)
        if key in by_key or (old and not str(old.get("status", "")).startswith("paused")):
            continue
        sym, sd, E, S = s["sym"], s["dir"], s["E"], s["S"]
        rec = {"sym": sym, "dir": sd, "E": E, "S": S, "R": abs(E - S), "line": s["line"], "created": str(now),
               "conf_t": s["conf_t"], "status": "pending", "syn": bool(s.get("syn"))}
        if len(open_keys) + n_new >= MAX_OPEN:
            break
        if any(st["keys"][q]["sym"] == sym and st["keys"][q]["dir"] == sd and
               abs(st["keys"][q]["line"] / s["line"] - 1) < 1e-9 for q in open_keys if q in st["keys"]):
            st["keys"][key] = rec | {"status": "skipped: already open on this line"}
            continue
        if twin_taken(st, open_keys, sym, sd, key):
            continue  # looked at again at the next check
        if -sd in open_dir.get(sym, set()):
            st["skips"].append({"key": key, "sym": sym, "dir": sd, "E": E, "S": S, "when": str(now),
                                "status": "opposite position open"})
            st["keys"][key] = rec | {"status": "skipped: opposite position open"}
            continue
        R = abs(E - S)
        one = E + sd * R
        T = s["T_conf"]
        T = None if T is None or sd * (T - E) <= 0 else T
        TA, TB = (T, T) if T is not None and sd * (T - one) <= 0 else (one, T)
        quote = sym[-3:]
        per_unit = R * (conv.get(quote, 1.0) if quote != "GBP" else 1.0)
        risk = RISK * nav
        units = c.units_round(sym, risk / per_unit)
        ua = c.units_round(sym, units / 2)
        ub = c.units_round(sym, units - ua)
        if ua <= 0 or ub <= 0:
            continue
        n_try = (old or {}).get("tries", 0) + 1
        cid = kid(key) + (f"r{n_try}" if n_try > 1 else "")
        res = []
        for part, u, tp in (("A", ua, TA), ("B", ub, TB)):
            code, j = c.limit_order(sym, sd * u, E, S, tp, cid + part, key)
            res.append((part, code, j.get("orderCreateTransaction", {}).get("id"),
                        j.get("orderRejectTransaction", {}).get("rejectReason") or j.get("errorMessage")))
        log("order", key, res)
        ok = all(code == 201 for _, code, _, _ in res)
        rec.update({"risk": risk, "units": units, "TA": TA, "TB": TB, "T": T, "cid": cid, "rule": "band1", "tries": n_try,
                    "status": "pending" if ok else "rejected: " + str([r[3] for r in res if r[1] != 201])})
        if not ok:  # do not leave half an entry
            for part, code, oid, _ in res:
                if code == 201 and oid:
                    c.cancel(oid)
        st["keys"][key] = rec
        n_new += ok


def manage(c, st, now):
    """After half A closed at its take profit: move B's stop to +0.3R and add a 0.7R trailing stop."""
    trades = c.open_trades()
    for t in trades:
        cid = t.get("clientExtensions", {}).get("id", "")
        key = t.get("clientExtensions", {}).get("comment", "")
        if not cid.startswith("v3") or key not in st["keys"]:
            continue
        st["trades"].setdefault(t["id"], {"key": key, "part": cid[-1]})
        k = st["keys"][key]
        if cid.endswith("B") and k.get("partial") and not k.get("managed"):
            sd, E, R = k["dir"], k["E"], k["R"]
            code, j = c.trade_orders(t["id"], sl=E + sd * 0.3 * R, trailing=0.7 * R, sym=k["sym"])
            log("manage", key, code, j.get("errorMessage", ""))
            if code == 200:
                k["managed"] = str(now)
                continue
            px = c.pricing([k["sym"]])[0].get(k["sym"], {})
            px = px.get("bid" if sd == 1 else "ask")
            if px is not None and sd * (px - (E + sd * 0.3 * R)) <= 0:  # already back beyond +0.3R: the stop is hit
                code, j = c.close_trade(t["id"])
                log("close rest at +0.3R stop", key, code, j.get("errorMessage", ""))
                if code == 200:
                    k["managed"] = str(now)


def close_by_hand(c, st, ctrl, now):
    """Trades the user closed through Telegram (see ml/paper/control.py): both halves at the market."""
    n = 0
    for o in ctrl.take():
        key = o["key"]
        k = st["keys"].get(key)
        if not k:
            ctrl.drop(key)
            continue
        try:
            ours = [t for t in c.open_trades() if t.get("clientExtensions", {}).get("comment", "") == key]
        except Exception as e:  # OANDA not reachable: try again at the next check
            log("close by hand: retry", type(e).__name__)
            o["given"] = False
            continue
        k["by_user"] = True
        bad, left, unsure = "", 0, False
        for t in ours:
            try:
                code, j = c.close_trade(t["id"])
            except Exception as e:
                code, j, unsure = type(e).__name__, {}, True  # no answer: it may still have been closed
            if code != 200 or not j.get("orderFillTransaction"):
                left += 1
                bad = str(j.get("errorMessage") or (j.get("orderCancelTransaction") or {}).get("reason") or code)
        log("close by hand", key, len(ours), "trades", bad)
        if left:
            if left == len(ours) and not unsure:
                k.pop("by_user")
            send(f"⚠️ {k['sym']} بسته نشد" + ("، چون بازار بسته است. وقتی باز شد دوباره امتحان کنید." if "HALT" in bad.upper() else f": {bad}"))
            ctrl.drop(key)
        else:  # a half whose entry order never filled must not keep the trade open
            for q in c.pending_orders():
                if (q.get("tradeClientExtensions") or q.get("clientExtensions") or {}).get("comment", "") == key and q.get("type") == "LIMIT":
                    c.cancel(q["id"])
            have = {t.get("clientExtensions", {}).get("id", "?")[-1] for t in ours} | set(k.get("closed_parts", []))
            k.setdefault("closed_parts", []).extend(sorted({"A", "B"} - have))
        n += 1
    return n


def read_transactions(c, st):
    """Fills and closes from OANDA's own record: realised P&L, exits, messages."""
    if st["last_tid"] is None:
        st["last_tid"] = c.last_transaction_id()
        return
    j = c.transactions_since(st["last_tid"])
    for tx in j.get("transactions", []):
        st["last_tid"] = tx["id"]
        if tx.get("type") != "ORDER_FILL":
            continue
        reason = tx.get("reason", "")
        op = tx.get("tradeOpened")
        if op:
            ce = op.get("clientExtensions", {})
            key = ce.get("comment", "")
            if ce.get("tag") == "v3" and key in st["keys"]:
                k = st["keys"][key]
                st["trades"][op["tradeID"]] = {"key": key, "part": ce.get("id", "")[-1]}
                k.setdefault("fills", []).append(float(tx["price"]))
                if k["status"] == "pending":
                    k.update(status="open", fill_t=tx["time"], fill_px=float(tx["price"]))
                    side = "خرید" if k["dir"] == 1 else "فروش"
                    send(f"🟢 معامله باز شد: {k['sym']} {side}\nورود {tx['price']} | استاپ {k['S']:.6g} | "
                         f"تارگت ۱: {'—' if k.get('TA') is None else format(k['TA'], '.6g')}\n"
                         f"ریسک £{k["risk"]:,.0f} (۰٫۲۵٪ حساب)")
        for cl in (tx.get("tradesClosed") or []) + ([tx["tradeReduced"]] if tx.get("tradeReduced") else []):
            tr = st["trades"].get(cl["tradeID"])
            if not tr:
                continue
            k = st["keys"][tr["key"]]
            k["pl"] = k.get("pl", 0.0) + float(cl.get("realizedPL", 0)) + float(cl.get("financing", 0) or 0)
            k.setdefault("closed_parts", []).append(tr["part"])
            if tr["part"] == "A" and reason == "TAKE_PROFIT_ORDER" and k.get("TA") != k.get("TB"):
                k["partial"] = tx["time"]
                send(f"🟡 {k['sym']}: نصف حجم در +1R بسته شد؛ استاپ بقیه به +0.3R می‌رود و تریلینگ 0.7R فعال می‌شود.")
            if set(k["closed_parts"]) >= {"A", "B"} and k["status"] == "open":
                k.update(status="closed by user" if k.get("by_user") and reason == "MARKET_ORDER_TRADE_CLOSE" else EXIT.get(reason, reason.lower()), exit_t=tx["time"], exit_px=float(tx["price"]),
                         r=k["pl"] / k["risk"] if k.get("risk") else None)
                send(f"🔴 معامله بسته شد: {k['sym']} {'خرید' if k['dir'] == 1 else 'فروش'}\n"
                     f"خروج: {'به صورت دستی بسته شد' if k['status'] == 'closed by user' else k['status']}\nنتیجه {k['r']:+.2f}R = £{k['pl']:+,.2f}")


BARS_AT = 0.0


def write_pairs(info, now, done):
    """Pairs tab of the app: every instrument with the lines in force (pairs.json) and its candles (every 15 minutes;
    instruments with a trade or an order get theirs at every check, see export)."""
    global BARS_AT
    r6 = lambda v: float(f"{v:.6g}")  # noqa: E731
    f = OUT / "pairs.json"
    try:
        old = {c["s"]: c for c in json.loads(f.read_text())["pairs"]}
    except Exception:
        old = {}
    out = []
    for s in INSTR:
        v = info.get(s)
        out.append({"s": s, "px": r6(v["px"]), "g": sorted(map(r6, v["greens"])), "r": [r6(x) for x in v["reds_all"]],
                    "y": [r6(x) for x in v["syn"]], "m": [r6(x) for x in v["mains"]]} if v
                   else old.get(s, {"s": s, "px": None, "g": [], "r": []}))
    f.write_text(json.dumps({"updated": now.isoformat(), "pairs": out}, separators=(",", ":")))
    if time.time() - BARS_AT < 14 * 60:
        return
    BARS_AT = time.time()
    for s in INSTR:
        if info.get(s) and s not in done:
            (OUT / "bars" / f"{s}.json").write_text(json.dumps(info[s]["bars"], separators=(",", ":")))


def export(c, st, info, sigs, now):
    a = c.summary()
    nav, bal, upl = float(a["NAV"]), float(a["balance"]), float(a["unrealizedPL"])
    trades = c.open_trades()
    by_key = {}
    for t in trades:
        key = t.get("clientExtensions", {}).get("comment", "")
        if key in st["keys"]:
            by_key.setdefault(key, []).append(t)
    pos = []
    for key, ts in by_key.items():
        k = st["keys"][key]
        sl = [float(t["stopLossOrder"]["price"]) for t in ts if t.get("stopLossOrder")]
        tp = [float(t["takeProfitOrder"]["price"]) for t in ts if t.get("takeProfitOrder")]
        inf = info.get(k["sym"]) or {}
        pos.append({"key": key, "id": CTRL_ID(key), "base_sym": k["sym"], "dir": k["dir"], "syn": bool(k.get("syn")), "line": k["line"],
                    "E": k.get("fill_px", k["E"]), "S": max(sl) if k["dir"] == 1 and sl else (min(sl) if sl else k["S"]),
                    "R": k["R"], "T": max(tp) if k["dir"] == 1 and tp else (min(tp) if tp else None),
                    "fill_t": k.get("fill_t"), "partial_t": k.get("partial"), "risk_gbp": k.get("risk"),
                    "last_px": inf.get("px"), "rule": k.get("rule"), "upl": sum(float(t.get("unrealizedPL", 0)) for t in ts),
                    "greens": inf.get("greens", []), "reds": inf.get("reds", []), "mains": inf.get("mains", [])})
    pend = []
    for key, k in st["keys"].items():
        if k.get("status") == "pending":
            inf = info.get(k["sym"]) or {}
            if "mains" in inf:
                k["mains"] = inf["mains"]  # kept from the last check before the entry, for the history
            pend.append({"key": key, "base_sym": k["sym"], "dir": k["dir"], "syn": bool(k.get("syn")), "line": k["line"], "E": k["E"],
                         "S": k["S"], "T": k.get("TA") if k.get("rule") else k.get("T"), "rule": k.get("rule"), "conf_t": k.get("conf_t"), "last_px": inf.get("px"),
                         "risk_gbp": k.get("risk"), "greens": inf.get("greens", []), "reds": inf.get("reds", []), "mains": inf.get("mains", [])})
    canc = []
    for key, k in st["keys"].items():
        s = str(k.get("status", ""))
        if s.startswith(("cancelled", "rejected", "skipped", "paused", "second return")):
            inf = info.get(k["sym"]) or {}
            canc.append({"key": key, "base_sym": k["sym"], "dir": k["dir"], "syn": bool(k.get("syn")), "E": k["E"], "S": k["S"],
                         "T": k.get("TA") if k.get("rule") else k.get("T"), "status": s, "rule": k.get("rule"),
                         "when": k.get("ended") or k.get("created"), "last_px": inf.get("px"),
                         "greens": inf.get("greens", []), "reds": inf.get("reds", []), "mains": inf.get("mains", [])})
    hist = [{"key": key, "base_sym": k["sym"], "dir": k["dir"], "syn": bool(k.get("syn")), "E": k.get("fill_px", k["E"]), "S": k["S"],
             "T": k.get("TA") if k.get("rule") else k.get("T"), "rule": k.get("rule"), "fill_t": k.get("fill_t"), "exit_t": k.get("exit_t"), "status": k["status"],
             "r1": k.get("r"), "pnl_gbp": k.get("pl"), "partial_t": k.get("partial"), "line": k.get("line"),
             "greens": (info.get(k["sym"]) or {}).get("greens", []), "reds": (info.get(k["sym"]) or {}).get("reds", []),
             "mains": k.get("mains", [])}
            for key, k in st["keys"].items() if k.get("exit_t")]
    hist.sort(key=lambda x: x["exit_t"], reverse=True)
    closed = [h for h in hist if h["r1"] is not None]
    ef = OUT / "equity.csv"
    row = {"t": now.floor("5min").strftime("%Y-%m-%d %H:%M"), "equity_realised": round(bal, 2),
           "equity_with_open": round(nav, 2)}
    eqs = pd.concat([pd.read_csv(ef, dtype={"t": str}) if ef.exists() else pd.DataFrame(), pd.DataFrame([row])])
    eqs = eqs.drop_duplicates("t", keep="last").tail(24 * 12 * 14)
    eqs.to_csv(ef, index=False)
    lasts = [v.get("last") for v in info.values() if v]
    data = {"updated": now.isoformat(), "go_live": GO_LIVE.isoformat(), "market": "oanda", "start_gbp":
            float(st.setdefault("start_nav", nav)), "risk": RISK, "filters": {"trend_1h": False, "room_1p5R": False},
            "rules": {"band_atr1h": "about 1", "target1": "1 band width", "final_target": False, "confirm": "80% of one step",
                      "breakout": "price settled 12h and 2 ATR on the other side first; one return each"},
            "equity": round(bal, 2), "unrealised": round(upl, 2), "nav": round(nav, 2),
            "closed": len(closed), "wins": sum(1 for h in closed if h["r1"] > 0),
            "avg_r": (sum(h["r1"] for h in closed) / len(closed)) if closed else None,
            "symbols": len(INSTR), "errors": [s for s, v in info.items() if v is None],
            "data_until": min(lasts) if lasts else None,
            "bot": CTRL.bot if CTRL is not None else None, "positions": pos, "pending": pend, "cancelled": sorted(canc, key=lambda x: x["when"] or "",
                                                                   reverse=True)[:100],
            "history": hist[:300], "equity_series": eqs.to_dict("records")}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "app_data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"), default=str))
    bd = OUT / "bars"
    bd.mkdir(exist_ok=True)
    want = {p["base_sym"] for p in pos + pend + canc[:30] + hist[:30]}
    for sym in want:
        if info.get(sym):
            (bd / f"{sym}.json").write_text(json.dumps(info[sym]["bars"], separators=(",", ":")))
    try:
        write_pairs(info, now, want)
    except Exception:  # display only: must never stop the agent
        traceback.print_exc()
    (OUT / "status.md").write_text(
        f"# Gold & FX on OANDA demo (v3, filters off, real demo orders)\n\nUpdated {now:%Y-%m-%d %H:%M} UTC. "
        f"Go-live {GO_LIVE:%Y-%m-%d %H:%M} UTC.\n\n- NAV £{nav:,.2f} (balance £{bal:,.2f}, open P&L £{upl:,.2f})\n"
        f"- Open: {len(pos)}, waiting orders: {len(pend)}, closed: {len(closed)}\n"
        f"- Instruments: {len(INSTR)}, analysis errors: {data['errors']}, data up to {data['data_until']}\n")


def diag(syms):
    """Read-only replay from OANDA_GO_LIVE for a few instruments: lines and signal counts (no orders)."""
    import collections
    c = Client()
    for sym in syms:
        update_data(c, sym)
        s, out, inf = analyse(sym)
        hc = pd.read_parquet(CACHE / f"{sym}_H1.parquet")
        print(sym, "scale", round(json.loads((CACHE / "scale.json").read_text())[sym], 3), "| H1 bars", len(hc),
              hc.index[0].date(), "->", hc.index[-1], "| greens", len(inf["greens"]) if inf else None,
              "near reds", len(inf["reds"]) if inf else None, "| px", inf and inf["px"],
              "| records", len(out), dict(collections.Counter(x["status"] for x in out)), flush=True)
        if inf:
            g = sorted(inf["greens"])
            print("   greens around price:", [round(x, 5) for x in g if abs(x / inf["px"] - 1) < 0.05],
                  "reds:", [round(x, 5) for x in inf["reds"]][:12])


def main():
    import sys
    if len(sys.argv) > 2 and sys.argv[1] == "--diag":
        return diag(sys.argv[2].split(","))
    ap = argparse.ArgumentParser()
    ap.add_argument("--loop-minutes", type=float, default=0)
    ap.add_argument("--telegram", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    if not a.telegram:
        os.environ.pop("TELEGRAM_CHAT_ID", None)
    c = Client()
    assert c.host == PRACTICE, "this agent only trades on the OANDA practice (demo) server"
    from ml.paper.live import commit, sync
    if os.environ.get("PAPER_COMMIT") == "1":
        sync()
    import ml.paper.live as PL
    PL.OUT = OUT
    RN.SIG_START = GO_LIVE - pd.Timedelta("1h")  # importing the crypto module set its own start; ours wins
    st = load_state()
    t_end = time.time() + 60 * a.loop_minutes
    info, sigs, fails, last_full = {}, [], 0, 0.0
    global CTRL
    if a.loop_minutes > 0 and os.environ.get("TELEGRAM_CHAT_ID"):
        from ml.paper.control import Control
        snap, c2 = {"p": []}, Client()  # own connection: prices are read in the control thread

        def positions():
            try:
                snap["p"] = [p | {"S0": p["E"] - p["dir"] * p["R"]} for p in json.loads((OUT / "app_data.json").read_text())["positions"]]
            except Exception:
                pass  # file is being written: use the last copy
            return snap["p"]

        def price(p):
            return float(c2.pricing([p["base_sym"]])[0][p["base_sym"]]["bid" if p["dir"] == 1 else "ask"])
        CTRL = Control("🥇 طلا/فارکس — ", positions, price, last=st.get("tg_last")).start()
    while True:
        now = pd.Timestamp.now(tz="UTC")
        try:
            n_ev = len(json.dumps(st["keys"], default=str))
            if CTRL is not None:
                if close_by_hand(c, st, CTRL, now):
                    last_full = 0.0  # refresh the app at once
                st["tg_last"] = CTRL.last
            read_transactions(c, st)
            manage(c, st, now)
            twin_guard(c, st, now)
            dirty = len(json.dumps(st["keys"], default=str)) != n_ev  # a fill or exit: save it now
            did_full = False
            if time.time() - last_full >= 290 or not info:
                did_full = True
                last_full = time.time()
                t0 = time.time()
                for sym in INSTR:
                    try:
                        update_data(c, sym)
                    except Exception as e:
                        log("data", sym, e)
                with ProcessPoolExecutor(a.workers) as ex:
                    with CTRL.io if CTRL is not None else contextlib.nullcontext():  # no fork in the middle of a Telegram call
                        res = ex.map(analyse, INSTR)
                    res = list(res)
                info = {s: inf for s, _, inf in res}
                sigs = [x for _, out, _ in res for x in out]
                summ = c.summary()
                _, conv = c.pricing(INSTR)  # home conversion factors for every quote currency
                sync_orders(c, st, sigs, float(summ["NAV"]), conv, now, {s for s, v in info.items() if v})
                export(c, st, info, sigs, now)
                log(f"full check {time.time() - t0:.0f}s: {len(sigs)} signal records, "
                    f"{sum(1 for s in sigs if s['status'] == 'no return yet')} waiting")
            save_state(st)
            if os.environ.get("PAPER_COMMIT") == "1" and (did_full or dirty):
                commit()
            fails = 0
        except Exception:
            traceback.print_exc()
            fails += 1
            if fails == 3:
                send("⚠️ سه بررسی پشت سر هم ناموفق بود؛ در حال تلاش دوباره است.")
        if a.loop_minutes <= 0 or time.time() + 90 > t_end:
            save_state(st)
            return
        if CTRL is None:
            time.sleep(max(5, 60 - (time.time() % 60) + 10))
        else:
            CTRL.forget({CTRL_ID(p["key"]) for p in CTRL.positions()})
            CTRL.wake.wait(max(5, 60 - (time.time() % 60) + 10))


if __name__ == "__main__":
    main()
