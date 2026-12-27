"""Closing open trades by hand, through the Telegram bot (user, 27 Dec 2026).

App button "Close trade" -> t.me/<bot>?start=close_<id> -> the bot asks "close it?" -> Yes. Also: /trades lists the open
trades with a button each. Only messages from the owner's chat (TELEGRAM_CHAT_ID) are read; everything else is ignored.
A background thread answers within seconds; the agent's main loop does the closing. The crypto agent and the gold/FX agent
use the same bot: updates are read without confirming them, and each agent answers only for its own trades."""
import hashlib
import json
import os
import threading
import time

import requests


def tid(key):
    return hashlib.sha1(key.encode()).hexdigest()[:12]


class Control:
    def __init__(self, prefix, positions, price, last=None, others=None, lead=False, http=requests, now=time.time):
        """positions() -> list of {key, base_sym, dir, E, S, R0, risk_gbp, partial_t}; price(pos) -> float;
        others() -> ids of the other agent's trades; lead: this agent answers for unknown ids and gives the help text."""
        self.prefix, self.positions, self.price, self.last = prefix, positions, price, last
        self.others, self.lead, self.http, self.now = others or (lambda: set()), lead, http, now
        self.chat, self.token = os.environ.get("TELEGRAM_CHAT_ID", "").strip(), os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
        self.wake, self.lock, self.orders, self.bot = threading.Event(), threading.Lock(), {}, None
        self.io = threading.Lock()  # held while this thread works; the agent takes it while it starts worker processes
        self.on = bool(self.chat and self.token)

    def api(self, method, **data):
        r = self.http.post(f"https://api.telegram.org/bot{self.token}/{method}", json=data, timeout=20).json()
        if not r.get("ok"):
            raise RuntimeError(f"{method}: {r.get('error_code')} {str(r.get('description'))[:120]}")
        return r["result"]

    def say(self, text, buttons=None):
        d = {"chat_id": self.chat, "text": self.prefix + text}
        if buttons:
            d["reply_markup"] = {"inline_keyboard": buttons}
        self.api("sendMessage", **d)

    def start(self):
        if self.on:
            try:
                self.bot = self.api("getMe")["username"]
                print("control: on; private chat:", not self.chat.startswith("-"), flush=True)
            except Exception as e:
                print("control: getMe failed", type(e).__name__, flush=True)
            threading.Thread(target=self.loop, daemon=True).start()
        return self

    def loop(self):
        bad = 0
        while True:
            try:
                with self.io:
                    self.poll()
                bad = 0
            except Exception as e:  # never show the request itself: its address holds the token
                bad += 1
                if bad in (1, 20, 200):
                    print("control:", type(e).__name__, str(e)[:120] if isinstance(e, RuntimeError) else "", flush=True)
            time.sleep(6)

    def poll(self):
        up = self.api("getUpdates", offset=-50, timeout=0, allowed_updates=["message", "callback_query"])
        if self.last is None:  # first start ever: old messages are not commands
            self.last = max([u["update_id"] for u in up], default=0)
            return
        for u in up:
            if u["update_id"] <= self.last:
                continue
            self.handle(u)
            self.last = u["update_id"]

    def mine(self, i):
        return next((p for p in self.positions() if tid(p["key"]) == i), None)

    def line(self, p):
        px = self.price(p)
        R = abs(p["E"] - p["S0"])
        u = p["dir"] * (px - p["E"]) / R
        r = 0.5 + 0.5 * u if p.get("partial_t") else u
        return px, f"{p['base_sym']} {'خرید' if p['dir'] == 1 else 'فروش'}\nقیمت الان: {px:.6g}\nسود/زیان: {r:+.2f}R = £{r * p['risk_gbp']:+,.2f}"

    def ask(self, i):
        p = self.mine(i)
        if p is None:
            if self.lead and i not in self.others():
                self.say("این معامله دیگر باز نیست.")
            return
        if i in self.orders:
            return self.say(f"{p['base_sym']} در حال بسته شدن است.")
        self.say("این معامله بسته شود؟\n" + self.line(p)[1],
                 [[{"text": "✅ بله، ببند", "callback_data": f"y:{i}:{int(self.now())}"}, {"text": "❌ نه", "callback_data": f"n:{i}"}]])

    def handle(self, u):
        m, q = u.get("message"), u.get("callback_query")
        chat = str(((m or (q or {}).get("message") or {}).get("chat") or {}).get("id", ""))
        who = str(((m or q or {}).get("from") or {}).get("id", ""))
        if chat != self.chat or (not self.chat.startswith("-") and who != self.chat):
            return
        if m:
            t = (m.get("text") or "").strip()
            if self.now() - m.get("date", 0) > 900:
                return
            if t.startswith("/start close_"):
                self.ask(t.split("close_", 1)[1][:12])
            elif t.split("@")[0].lower() in ("/trades", "/close", "/start"):
                ps = self.positions()
                self.say("معامله‌های باز. برای بستن، روی نام بزنید:" if ps else "الان معاملهٔ بازی نیست.",
                         [[{"text": f"{p['base_sym']} {'خرید' if p['dir'] == 1 else 'فروش'}", "callback_data": f"a:{tid(p['key'])}"}] for p in ps])
            return
        a, i, *rest = (q.get("data") or "").split(":") + [""]
        p = self.mine(i)
        if p is None and not (self.lead and i not in self.others()):
            return  # the other agent answers
        try:
            self.api("answerCallbackQuery", callback_query_id=q["id"])
        except Exception:
            pass
        if a == "a":
            return self.ask(i)
        if a in "yn" and q.get("message"):
            try:  # take the buttons away
                self.api("editMessageReplyMarkup", chat_id=self.chat, message_id=q["message"]["message_id"])
            except Exception:
                pass
        if a == "n":
            return self.say("باشد، معامله باز می‌ماند.")
        if a != "y":
            return
        if p is None:
            return self.say("این معامله دیگر باز نیست.")
        if not rest[0].isdigit() or self.now() - int(rest[0]) > 300:
            return self.say("این پرسش قدیمی شده و قیمت عوض شده است. لطفاً دوباره از اپ یا با /trades شروع کنید.")
        if i in self.orders:
            return
        px = self.price(p)
        with self.lock:
            self.orders[i] = {"key": p["key"], "at": self.now(), "px": px, "half": bool(p.get("partial_t"))}
        self.say(f"⏳ {p['base_sym']} در حال بسته شدن است. تا چند دقیقهٔ دیگر نتیجه را می‌فرستم.")
        self.wake.set()

    def take(self):
        """Confirmed closings not handed over yet (called by the main loop)."""
        self.wake.clear()
        with self.lock:
            return [o for o in self.orders.values() if not o.get("given") and not o.update(given=True)]

    def forget(self, open_ids):
        """Closings that are finished: the trade is not open any more."""
        with self.lock:
            for i in [i for i, o in self.orders.items() if o.get("given") and i not in open_ids]:
                self.orders.pop(i)

    def drop(self, key):
        with self.lock:
            self.orders.pop(tid(key), None)
