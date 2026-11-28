"""درخواست‌های اینترنتی با تکرار خودکار، و ابزاری که خطای یک منبع کل برنامه را متوقف نکند."""
import logging
import time

import requests

from .config import HTTP_TIMEOUT, USER_AGENT

log = logging.getLogger("btc_agent")

_session = requests.Session()
_session.headers.update({"User-Agent": USER_AGENT, "Accept": "*/*"})


def get(url, params=None, retries=3, **kw):
    return _request("GET", url, params=params, retries=retries, **kw)


def post(url, json=None, retries=3, **kw):
    return _request("POST", url, json=json, retries=retries, **kw)


def _request(method, url, retries=3, **kw):
    last = None
    for attempt in range(retries):
        try:
            r = _session.request(method, url, timeout=HTTP_TIMEOUT, **kw)
            if r.status_code == 429:
                time.sleep(2 * (attempt + 1))
                continue
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            last = e
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"{method} {url} failed: {last}")


def safe(name, fn, status, *args, **kwargs):
    """fn را اجرا می‌کند؛ اگر خطا داد None برمی‌گرداند و وضعیت منبع را ثبت می‌کند."""
    try:
        out = fn(*args, **kwargs)
        status[name] = "ok"
        return out
    except Exception as e:  # noqa: BLE001
        log.warning("source %s failed: %s", name, e)
        status[name] = f"failed: {str(e)[:120]}"
        return None
