"""Fallback for the number scrapers: a request that failed directly is sent again through ScraperAPI.

Direct requests stay the default: the API is asked only after a direct request failed. The key comes from the
secret IP_KEY and is never printed (it is only part of the request URL, which is never logged).
The key is switched off for the rest of the run when ScraperAPI answers 401 (wrong key) or 403 (credits used up),
or after IP_KEY_MAX_FAILS (default 20) failed API requests in a row, so a dead API cannot stall the run.
"""
import atexit
import gzip
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

KEY = os.getenv("IP_KEY", "").strip()
ENDPOINT = "https://api.scraperapi.com/"
MAX_FAILS = int(os.getenv("IP_KEY_MAX_FAILS", "20"))
STATS = {"calls": 0, "ok": 0, "fail": 0}
_lock = threading.Lock()
_state = {"off": False, "streak": 0, "first": True}
_DROP = {"accept-encoding", "host", "connection", "content-length"}


def enabled() -> bool:
    return bool(KEY) and not _state["off"]


def get_json(url: str, headers=None, valid=None):
    """GET `url` through ScraperAPI and return the parsed JSON, or None (no key, key off, or it failed too).
    `valid(data)` rejects an answer of the wrong shape (an error page must never count as an empty result)."""
    if not enabled():
        return None
    hdrs = {k: v for k, v in (headers or {}).items() if not k.startswith(":") and k.lower() not in _DROP}
    params = {"api_key": KEY, "url": url}
    if hdrs:
        params["keep_headers"] = "true"  # Nar needs its provider-id/referrer headers on the target request
    api_url = ENDPOINT + "?" + urllib.parse.urlencode(params)
    with _lock:
        first = _state["first"]
        _state["first"] = False
    if first:
        print("  >> Birbaşa sorğu alınmadı -> IP_KEY (ScraperAPI) işə düşdü", flush=True)
    busy = 0
    tries = 0
    while tries < 3:
        if not enabled():
            return None
        with _lock:
            STATS["calls"] += 1
        try:
            req = urllib.request.Request(api_url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
            try:
                data = json.loads(raw.decode("utf-8"))
            except ValueError:
                data = None
            if data is not None and (valid is None or valid(data)):
                with _lock:
                    STATS["ok"] += 1
                    _state["streak"] = 0
                return data
            break  # a paid answer of the wrong shape (block page): do not pay for the same again
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                with _lock:
                    was_on = not _state["off"]
                    _state["off"] = True
                    STATS["fail"] += 1
                if was_on:
                    print(f"  >> IP_KEY: ScraperAPI {e.code} cavab verdi (açar səhvdir və ya kredit bitib) — "
                        f"bu run-da açar daha işlənmir.", flush=True)
                return None
            if e.code == 429 and busy < 6:  # more parallel requests than the plan allows: wait, not a failure
                busy += 1
                time.sleep(5 * busy)
                continue
        except Exception:
            pass  # never print the error: it could carry the request URL (with the key)
        tries += 1
        time.sleep(2 * tries)
    with _lock:
        STATS["fail"] += 1
        _state["streak"] += 1
        stop = _state["streak"] >= MAX_FAILS and not _state["off"]
        if stop:
            _state["off"] = True
    if stop:
        print(f"  >> IP_KEY: {MAX_FAILS} API sorğusu ardıcıl alınmadı — bu run-da açar daha işlənmir.", flush=True)
    return None


def summary() -> str:
    if not KEY:
        return "IP_KEY yoxdur — yalnız birbaşa sorğu."
    s = (f"IP_KEY (ScraperAPI): {STATS['calls']} sorğu, {STATS['ok']} alındı, {STATS['fail']} alınmadı")
    if _state["off"]:
        s += " | açar bu run-da söndürüldü"
    return s


@atexit.register
def _report() -> None:
    if not KEY:
        return
    line = summary()
    print("\n" + line, flush=True)
    path = os.getenv("GITHUB_STEP_SUMMARY")
    if path:
        try:
            with open(path, "a", encoding="utf-8") as f:
                f.write(f"- {line}\n")
        except OSError:
            pass
