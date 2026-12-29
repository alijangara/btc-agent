"""Two side jobs of the crypto agent, which is always running (user, 30 Dec 2026):
1. start the daily BTC brief at 08:30 New York (13:30 London) - the schedule of GitHub is often too early or too late;
2. warn in Telegram when the Anthropic key stops working (judge and brief need it).
Neither touches the trades. Nothing here raises."""
import json
import os
import subprocess
from pathlib import Path

import pandas as pd

NY = "America/New_York"
KEY_EVERY = 3600
_mem = {"tries": {}, "last": 0.0, "key": 0.0}


def _dispatch():
    r = subprocess.run(["gh", "api", f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/workflows/daily.yml/dispatches",
                        "-f", "ref=main", "-f", "inputs[gate]=true"], capture_output=True, text=True, timeout=60)
    print("brief: started" if r.returncode == 0 else f"brief: could not start: {r.stderr[:200]}", flush=True)
    return r.returncode == 0


def brief(now=None, state=Path("data/state.json"), start=_dispatch):
    """In the 45 minutes after 08:30 New York on weekdays: start the brief if today's was not sent yet. The workflow asks
    btc_agent/gate.py again, so a scheduled run and this one can never both send."""
    try:
        ny = (now or pd.Timestamp.now(tz="UTC")).tz_convert(NY)
        m = ny.hour * 60 + ny.minute - (8 * 60 + 30)
        day = f"{ny:%Y-%m-%d}"
        if ny.weekday() >= 5 or not 0 <= m < 45 or _mem["tries"].get(day, 0) >= 3:
            return False
        try:
            if json.loads(state.read_text()).get("last_brief_ny_date") == day:
                return False
        except (OSError, ValueError):
            pass
        t = ny.timestamp()
        if t - _mem["last"] < 14 * 60:  # give the last start time to finish
            return False
        _mem["last"] = t
        _mem["tries"][day] = _mem["tries"].get(day, 0) + 1
        return start()
    except Exception as e:
        print("brief: skipped", type(e).__name__, flush=True)
        return False


def key_problem(text):
    """Which key trouble an API error text means, or None (busy server, timeout and so on are no key trouble)."""
    t = str(text).lower()
    if "credit balance" in t or "billing" in t:
        return "credit"
    if "authentication" in t or "invalid x-api-key" in t or "permissiondenied" in t:
        return "key"
    return None


def _ask():
    """None if the key works, else the error text. Listing the models is free."""
    import anthropic
    try:
        anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"].strip(), timeout=30, max_retries=1).models.list(limit=1)
        return None
    except Exception as e:
        return f"{type(e).__name__}: {str(e)[:200]}"


def key(out, send, ask=_ask, now=None):
    """Every hour. One message when the trouble starts, one a day while it lasts, one when it is over."""
    try:
        now = now or pd.Timestamp.now(tz="UTC")
        if now.timestamp() - _mem["key"] < KEY_EVERY or not os.environ.get("ANTHROPIC_API_KEY", "").strip():
            return
        _mem["key"] = now.timestamp()
        f = out / "key_state.json"
        try:
            st = json.loads(f.read_text())
        except (OSError, ValueError):
            st = {}
        err = ask()
        bad = key_problem(err) if err else None
        if err and not bad:
            return  # not known: leave it as it is
        if not bad:  # the free check does not see an empty balance: ask the last opinions of the judge
            try:
                fl = json.loads((out / "advice.json").read_text())
                bad = "credit" if fl.get("key_error") == "credit" else None
            except (OSError, ValueError):
                pass
        if bad and st.get("told") != f"{now:%Y-%m-%d}":
            why = "اعتبار حساب Anthropic تمام شده است" if bad == "credit" else "کلید Anthropic قبول نمی‌شود"
            do = ("در console.anthropic.com اعتبار اضافه کنید." if bad == "credit" else
                  "در console.anthropic.com کلید تازه بسازید و در GitHub در Settings ← Secrets and variables ← Actions "
                  "به‌جای ANTHROPIC_API_KEY بگذارید. بعد از آن تا حداکثر ۶ ساعت خودکار فعال می‌شود.")
            send(f"⚠️ {why}.\nامتیاز داور و خبر روزانه کار نمی‌کنند. معامله‌ها عادی ادامه دارند.\n{do}")
            st = {"bad": bad, "since": st.get("since") or f"{now:%Y-%m-%dT%H:%MZ}", "told": f"{now:%Y-%m-%d}"}
            f.write_text(json.dumps(st))
        elif not bad and st.get("bad"):
            send("✅ کلید Anthropic دوباره کار می‌کند.")
            f.write_text("{}")
    except Exception as e:
        print("key check: skipped", type(e).__name__, flush=True)
