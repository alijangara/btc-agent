"""v3 data: symbol list, daily screening data, monthly universe, 5-minute candles back to listing.
Stored on the orphan branch "v3-data" of alijangara/btc-agent (folder v3/); small tables in data/ml/v3/out/.

python -m ml.v3.data symbols            -> out/symbols.csv
python -m ml.v3.data daily               (sharded by SHARD/NSHARDS) -> v3-data branch: v3/daily_<k>.parquet
python -m ml.v3.data universe            -> out/universe.csv (needs all daily_<k>.parquet)
python -m ml.v3.data fetch5m             (sharded) -> v3-data branch: v3/<SYM>_5m.parquet, out/coverage_<k>.csv
"""
import io
import os
import re
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import requests

OUTD = Path("data/ml/v3/out")
TMP = Path("/tmp/v3data")
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
ARCH = "https://data.binance.vision/"
API = "https://data-api.binance.vision/api/v3"
DATA_END = pd.Timestamp("2026-12-13T00:00:00Z")
REL = "v3-data"
STABLE = set("USDC BUSD TUSD USDP PAX USDS USDSB SUSD UST USTC DAI FDUSD EUR AEUR GBP AUD TRY BRL RUB BIDR IDRT BKRW "
             "NGN UAH ZAR PLN RON ARS JPY MXN COP CZK USDE XUSD BFUSD RLUSD USD1 EURI PYUSD PAXG WBTC WBETH BETH "
             "BNSOL".split())
LEV = set("BTC ETH BNB ADA XRP DOT LINK LTC XLM EOS TRX XTZ SXP FIL YFI SUSHI UNI AAVE 1INCH BCH".split())
COLS = ["t", "open", "high", "low", "close", "volume", "close_t", "qvol", "n", "tb", "tq", "ig"]
sess = requests.Session()


def excluded(base):
    if base in STABLE or base in ("BULL", "BEAR") or base.endswith(("BULL", "BEAR")):
        return True
    if base.endswith("UP") and base[:-2] in LEV:
        return True
    if base.endswith("DOWN") and base[:-4] in LEV:
        return True
    return False


def get(url, params=None, tries=8):
    for k in range(tries):
        try:
            r = sess.get(url, params=params, timeout=60)
            if r.status_code in (200, 404, 400):
                return r
        except requests.RequestException:
            pass
        time.sleep(min(30, 2 * (k + 1)))
    raise RuntimeError(f"failed {url} {params}")


def s3_list(prefix, delim=True):
    keys, prefs, marker = [], [], ""
    while True:
        p = {"prefix": prefix, "marker": marker}
        if delim:
            p["delimiter"] = "/"
        t = get(S3, p).text
        k = re.findall(r"<Key>([^<]+)</Key>", t)
        pr = [x for x in re.findall(r"<Prefix>([^<]+)</Prefix>", t) if x != prefix]
        keys += k
        prefs += pr
        if "<IsTruncated>true</IsTruncated>" not in t:
            break
        marker = (k or pr)[-1]
    return keys, prefs


def parse_csv(raw):
    lines = [ln for ln in raw.decode().splitlines() if ln and ln[0].isdigit()]
    if not lines:
        return pd.DataFrame(columns=COLS)
    df = pd.read_csv(io.StringIO("\n".join(lines)), header=None, names=COLS)
    return df


def norm(df):
    t = df.t.astype("int64")
    t = np.where(t > 10**14, t // 1000, t)  # archive files from 2025 use microseconds
    out = pd.DataFrame({"open": df.open.astype(float).values, "high": df.high.astype(float).values,
                        "low": df.low.astype(float).values, "close": df.close.astype(float).values,
                        "qvol": df.qvol.astype(float).values},
                       index=pd.to_datetime(t, unit="ms", utc=True))
    out = out[~out.index.duplicated(keep="last")].sort_index()
    return out[out.index < DATA_END]


def api_klines(sym, interval, start_ms, end_ms=None):
    rows, cur = [], start_ms
    end_ms = end_ms or int(DATA_END.timestamp() * 1000)
    while cur < end_ms:
        r = get(f"{API}/klines", {"symbol": sym, "interval": interval, "startTime": cur, "endTime": end_ms - 1,
                                  "limit": 1000})
        if r.status_code != 200:
            break
        k = r.json()
        if not k:
            break
        rows += k
        cur = k[-1][0] + 1
        if len(k) < 1000:
            break
    if not rows:
        return pd.DataFrame(columns=["open", "high", "low", "close", "qvol"])
    return norm(pd.DataFrame([x[:12] for x in rows], columns=COLS))


def arch_zip(path):
    r = get(ARCH + path)
    if r.status_code != 200:
        return None
    z = zipfile.ZipFile(io.BytesIO(r.content))
    return parse_csv(z.read(z.namelist()[0]))


def archive_series(sym, interval):
    """Monthly files, then daily files for days after the last monthly file, up to DATA_END."""
    mk, _ = s3_list(f"data/spot/monthly/klines/{sym}/{interval}/")
    months = sorted(re.search(r"-(\d{4}-\d{2})\.zip$", k).group(1) for k in mk if k.endswith(".zip"))
    parts = []
    for m in months:
        if pd.Timestamp(m + "-01", tz="UTC") >= DATA_END:
            continue
        df = arch_zip(f"data/spot/monthly/klines/{sym}/{interval}/{sym}-{interval}-{m}.zip")
        if df is not None and len(df):
            parts.append(norm(df))
    after = (pd.Timestamp(months[-1] + "-01", tz="UTC") + pd.offsets.MonthBegin(1)) if months else None
    dk, _ = s3_list(f"data/spot/daily/klines/{sym}/{interval}/")
    days = sorted(re.search(r"-(\d{4}-\d{2}-\d{2})\.zip$", k).group(1) for k in dk if k.endswith(".zip"))
    for dday in days:
        ts = pd.Timestamp(dday, tz="UTC")
        if ts >= DATA_END or (after is not None and ts < after):
            continue
        df = arch_zip(f"data/spot/daily/klines/{sym}/{interval}/{sym}-{interval}-{dday}.zip")
        if df is not None and len(df):
            parts.append(norm(df))
    if not parts:
        return pd.DataFrame(columns=["open", "high", "low", "close", "qvol"])
    out = pd.concat(parts)
    return out[~out.index.duplicated(keep="last")].sort_index()


REPO = "alijangara/btc-agent"
BRANCH = "v3-data"
STORE = Path("/tmp/v3store")


def _git(*a, cwd=None, check=True):
    return subprocess.run(["git", *a], cwd=cwd or STORE, check=check, capture_output=True, text=True)


def rel_upload(paths):
    """Store files on the orphan branch v3-data (blobless fetch, commit, push with retries)."""
    paths = [Path(p) for p in (paths if isinstance(paths, (list, tuple)) else [paths])]
    tok = os.environ["GH_TOKEN"]
    url = f"https://x-access-token:{tok}@github.com/{REPO}.git"
    import random
    for attempt in range(80):
        if STORE.exists():
            subprocess.run(["rm", "-rf", str(STORE)], check=True)
        STORE.mkdir(parents=True)
        _git("init", "-q")
        _git("config", "user.name", "btc-agent")
        _git("config", "user.email", "btc-agent@users.noreply.github.com")
        _git("remote", "add", "origin", url)
        f = _git("fetch", "-q", "--filter=blob:none", "--depth=1", "origin", BRANCH, check=False)
        if f.returncode == 0:
            # index-only: no checkout, so no blob downloads of earlier files
            _git("update-ref", f"refs/heads/{BRANCH}", "FETCH_HEAD")
            _git("symbolic-ref", "HEAD", f"refs/heads/{BRANCH}")
            if _git("read-tree", "FETCH_HEAD", check=False).returncode != 0:
                time.sleep(random.uniform(2, 10))
                continue
        else:
            _git("checkout", "-q", "--orphan", BRANCH)
        for p in paths:
            dest = STORE / "v3" / p.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["cp", str(p), str(dest)], check=True)
            _git("add", "-f", str(dest.relative_to(STORE)))
        _git("commit", "-q", "-m", f"v3 data: {', '.join(p.name for p in paths)[:200]}", check=False)
        if _git("push", "-q", "origin", BRANCH, check=False).returncode == 0:
            return
        time.sleep(random.uniform(2, 10) + min(60, attempt))
    raise RuntimeError("push to v3-data failed")


def rel_get(name, dest):
    """Download one stored file (raw contents API, up to 100 MB)."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    out = dest / name
    for attempt in range(8):
        r = subprocess.run(["gh", "api", f"repos/{REPO}/contents/v3/{name}?ref={BRANCH}", "-H",
                            "Accept: application/vnd.github.raw"], capture_output=True)
        if r.returncode == 0 and r.stdout:
            out.write_bytes(r.stdout)
            return out
        time.sleep(3 + 2 * attempt)
    raise RuntimeError(f"download {name} failed: {r.stderr[:200]}")


def rel_list():
    r = subprocess.run(["gh", "api", f"repos/{REPO}/git/trees/{BRANCH}?recursive=1", "--paginate", "-q",
                        ".tree[].path"], capture_output=True, text=True, check=True)
    return [x.split("/")[-1] for x in r.stdout.split() if x.startswith("v3/")]


def shard_list(items):
    k, n = int(os.environ.get("SHARD", 0)), int(os.environ.get("NSHARDS", 1))
    return k, items[k::n]


# ---------------------------------------------------------------- commands
def cmd_symbols():
    _, prefs = s3_list("data/spot/monthly/klines/")
    arch = {p.rstrip("/").split("/")[-1] for p in prefs}
    info = get(f"{API}/exchangeInfo").json()["symbols"]
    ex = {s["symbol"]: s for s in info}
    rows = []
    for sym in sorted({s for s in arch if s.endswith("USDT")} | {s for s, v in ex.items() if v["quoteAsset"] == "USDT"}):
        v = ex.get(sym)
        base = v["baseAsset"] if v else sym[:-4]
        tick = None
        if v:
            for f in v.get("filters", []):
                if f["filterType"] == "PRICE_FILTER":
                    tick = float(f["tickSize"])
        rows.append({"sym": sym, "base": base, "status": v["status"] if v else "archive only", "in_archive": sym in arch,
                     "tick": tick, "excluded": excluded(base)})
    OUTD.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(OUTD / "symbols.csv", index=False)
    print(len(rows), "USDT symbols;", sum(not r["excluded"] for r in rows), "not excluded")


def cmd_daily():
    sy = pd.read_csv(OUTD / "symbols.csv")
    sy = sy[~sy.excluded]
    k, syms = shard_list(sy.sym.tolist())
    parts = []
    for sym in syms:
        st = sy.set_index("sym").status[sym]
        df = api_klines(sym, "1d", 0) if st != "archive only" else pd.DataFrame()
        if df is None or not len(df):
            df = archive_series(sym, "1d")
        if len(df):
            df = df[["close", "qvol"]].copy()
            df["sym"] = sym
            parts.append(df)
        print(sym, len(df), flush=True)
    TMP.mkdir(parents=True, exist_ok=True)
    out = pd.concat(parts)
    out.index.name = "t"
    f = TMP / f"daily_{k}.parquet"
    out.reset_index().to_parquet(f, compression="zstd")
    rel_upload(f)


def segments(idx, gap=pd.Timedelta(days=7)):
    """Split points of a time index at gaps longer than 7 days -> list of (start, end) timestamps."""
    if len(idx) == 0:
        return []
    d = np.diff(idx.values)
    cut = np.flatnonzero(d > gap.to_timedelta64())
    starts = [idx[0]] + [idx[c + 1] for c in cut]
    ends = [idx[c] for c in cut] + [idx[-1]]
    return list(zip(starts, ends))


def cmd_universe():
    for name in [x for x in rel_list() if x.startswith("daily_")]:
        rel_get(name, TMP)
    d = pd.concat([pd.read_parquet(f) for f in sorted(TMP.glob("daily_*.parquet"))])
    d["t"] = pd.to_datetime(d.t, utc=True)
    months = pd.date_range("2021-01-01", "2026-12-01", freq="MS", tz="UTC")
    rows = []
    for sym, g in d.groupby("sym"):
        g = g.set_index("t").sort_index()
        for si, (a, b) in enumerate(segments(g.index)):
            gs = g[a:b]
            inst = sym if si == len(segments(g.index)) - 1 else f"{sym}#{si}"
            for m in months:
                if m < a + pd.Timedelta(days=365) or m > b + pd.Timedelta(days=1):
                    continue
                w = gs[(gs.index >= m - pd.Timedelta(days=90)) & (gs.index < m)]
                vol90 = w.qvol.sum() / 90.0
                rows.append({"month": m.strftime("%Y-%m"), "inst": inst, "sym": sym, "seg_start": a.date(),
                             "seg_end": b.date(), "vol90": vol90, "in": vol90 >= 1e6})
    u = pd.DataFrame(rows)
    u["rank"] = u[u["in"]].groupby("month").vol90.rank(ascending=False, method="first")
    u.to_csv(OUTD / "universe.csv", index=False)
    print("months", u.month.nunique(), "instruments ever in", u[u["in"]].inst.nunique(),
          "per month min/median/max", u[u["in"]].groupby("month").size().agg(["min", "median", "max"]).to_dict())


def cmd_fetch5m():
    u = pd.read_csv(OUTD / "universe.csv")
    syms = sorted(u[u["in"]].sym.unique())
    sy = pd.read_csv(OUTD / "symbols.csv").set_index("sym")
    have = set(rel_list())
    syms = [x for x in syms if f"{x}_5m.parquet" not in have]
    k, mine = shard_list(syms)
    TMP.mkdir(parents=True, exist_ok=True)
    cov, pending = [], []
    for sym in mine:
        t0 = time.time()
        df = archive_series(sym, "5m")
        src = "archive"
        if len(df):
            # fill any month missing from the archive with the API (listed and BREAK symbols)
            exp = pd.date_range(df.index[0].floor("D"), min(df.index[-1], DATA_END - pd.Timedelta("5min")), freq="D")
            have = set(df.index.floor("D"))
            miss = [x for x in exp if x not in have]
            if miss and sy.status.get(sym) != "archive only":
                extra = []
                for dd in miss:
                    e = api_klines(sym, "5m", int(dd.timestamp() * 1000), int((dd + pd.Timedelta("1D")).timestamp() * 1000))
                    if len(e):
                        extra.append(e)
                if extra:
                    df = pd.concat([df] + extra)
                    df = df[~df.index.duplicated(keep="last")].sort_index()
                    src = "archive+api"
        f = TMP / f"{sym}_5m.parquet"
        df.index.name = "t"
        df.reset_index().to_parquet(f, compression="zstd")
        mb = round(f.stat().st_size / 1e6, 2)
        pending.append(f)
        if len(pending) >= 12:
            rel_upload(pending)
            for x in pending:
                x.unlink()
            pending.clear()
        gaps = segments(df.index, pd.Timedelta(hours=6)) if len(df) else []
        cov.append({"sym": sym, "bars": len(df), "first": df.index[0] if len(df) else None,
                    "last": df.index[-1] if len(df) else None, "src": src,
                    "gaps_over_6h": max(0, len(gaps) - 1), "mb": mb})
        print(sym, len(df), src, f"{time.time() - t0:.0f}s", flush=True)
    if pending:
        rel_upload(pending)
    OUTD.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(cov).to_csv(OUTD / f"coverage_{k}.csv", index=False)


if __name__ == "__main__":
    {"symbols": cmd_symbols, "daily": cmd_daily, "universe": cmd_universe, "fetch5m": cmd_fetch5m}[sys.argv[1]]()
