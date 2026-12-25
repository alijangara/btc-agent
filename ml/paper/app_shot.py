"""Screenshot of the app's charts with real data (check only): prints JPEGs as base64 to the log."""
import base64
import os

from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 390, "height": 844}, service_workers="block")
    pg.on("console", lambda m: print("CONSOLE", m.type, m.text) if m.type in ("error", "warning") else None)
    pg.on("pageerror", lambda e: print("PAGEERROR", e))
    pg.goto("http://localhost:8099/" + ("fx/" if os.environ.get("APP") == "fx" else "") + "index.html")
    pg.wait_for_selector("#open .card, #open .empty", timeout=30000)
    n = 0

    def shot():
        global n
        s = base64.b64encode(pg.screenshot(type="jpeg", quality=55)).decode()
        for i in range(0, len(s), 4000):
            print(f"IMG,{n},{i // 4000},{s[i:i + 4000]}")
        n += 1

    if os.environ.get("APP") == "coins":
        pg.click("nav button[data-t=coins]")
        pg.wait_for_selector("#clist [data-k]", timeout=30000)
        pg.wait_for_timeout(2500)
        print("COINS", pg.inner_text("#qn"))
        shot()
        for q, tf in (("doge", "1h"), ("BTC", "4h"), ("ena", "1d")):
            pg.fill("#q", q)
            pg.wait_for_timeout(300)
            print("SEARCH", q, pg.inner_text("#qn"))
            pg.click("#clist [data-k]")
            pg.click(f".tf button[data-tf='{tf}']")
            pg.wait_for_timeout(4000)
            shot()
            pg.click("#close")
            pg.wait_for_timeout(600)
        b.close()
        raise SystemExit
    for tab, tf in (("open", "1h"), ("open", "5m"), ("open", "4h"), ("open", "1d"), ("hist", "1h")):
        if not pg.query_selector(f"#{tab} [data-k]"):
            continue
        pg.click(f"nav button[data-t={tab}]")
        pg.click(f"#{tab} [data-k]")
        pg.click(f".tf button[data-tf='{tf}']")
        pg.wait_for_timeout(4000)
        s = base64.b64encode(pg.screenshot(type="jpeg", quality=55)).decode()
        for i in range(0, len(s), 4000):
            print(f"IMG,{n},{i // 4000},{s[i:i + 4000]}")
        n += 1
        pg.click("#close")
        pg.wait_for_timeout(600)
    b.close()
