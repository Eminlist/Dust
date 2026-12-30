#!/usr/bin/env python3
"""
Nar eSIM number scraper (same output layout as Bakcell/bakcell.py).

Output (folder DB/Nar/), files hold only numbers, the price is in the file name:
  Prestige3_500.json, Prestige4_300.json, ...   -> priced levels (read from the API, so new levels appear by themselves)
  Simple_3/070_63.json ...                       -> "General" numbers, one folder per exact price (Simple_<price>),
                                                    name = prefix + first two digits of the 7 digit part.
                                                    The API gives General a price of 0, the site sells them for 3 AZN,
                                                    so 0 is written as GENERAL_PRICE (3).
  Dublikat.json                                  -> numbers found in two categories (cheapest one is kept)
Every run fully replaces the files it owns, so numbers that are no longer on the site disappear.

The API does not give a total and its plain paging repeats numbers (about 30 % are missed), so the number space is
split by prefix ("3******" -> "33*****" ...) until a pattern holds < 50 numbers; one page of such a pattern is complete.
Correctness checks: every item must match its pattern and level, the priced levels are crawled twice and compared,
General is cross-checked with independent wildcard patterns, and a list that shrinks by 50 %+ is never written.

MODE: premium | sade | all.   SHARD: digits of the first msisdn digit to crawl for sade (empty = all ten).
Progress of the General crawl is saved in state/ every few minutes. When the run nears the 6 hour GitHub limit or
the API keeps failing, the script stops with an error after saving it, and the workflow starts the shard again from
where it stopped (RESUME=true). A shard that holds no numbers on the site (and held none before) is not an error.
"""

import base64
import concurrent.futures as cf
import gzip
import hashlib
import json
import os
import random
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Optional

import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import ipkey  # noqa: E402  (ScraperAPI fallback, only after a direct request failed)

API_URL = "https://esim.nar.az/api/number-discovery/stock"
HEADERS = {
    "provider-id": "1",
    "referrer": "2",
    "Referer": "https://www.nar.az/",
    "Accept": "application/json",
    "Accept-Language": "az-AZ",
    "Accept-Encoding": "gzip",
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36",
}
PAGE_SIZE = 50  # the API refuses more ("Msisdn list size overturned")
NUMBER_LEN = 7  # digits of the msisdn that the "number" pattern covers
GENERAL_NAME = "General"
GENERAL_PRICE = float(os.getenv("GENERAL_PRICE", "3"))  # what nar.az shows for a General number (API says 0)
OUT_DIR = os.getenv("OUT_DIR", "DB/Nar")
STATE_DIR = os.getenv("STATE_DIR", "state")
RESUME = os.getenv("RESUME", "false").strip().lower() == "true"
CHECKPOINT_SEC = int(os.getenv("CHECKPOINT_MIN", "10")) * 60
STATE_VERSION = 1
MODE = os.getenv("MODE", "premium").strip().lower()
SHARD = re.sub(r"[^0-9]", "", os.getenv("SHARD", ""))
WORKERS = max(1, int(os.getenv("WORKERS", "4")))
# Short random pause before every request to the site, so the traffic looks like a person browsing.
PAUSE_MIN, PAUSE_MAX = float(os.getenv("REQ_PAUSE_MIN", "0.3")), float(os.getenv("REQ_PAUSE_MAX", "1.0"))
MAX_RUNTIME = int(os.getenv("MAX_RUNTIME_MIN", "330")) * 60
VERIFY_SAMPLES = int(os.getenv("VERIFY_SAMPLES", "300"))
DUP_FILE = "Dublikat.json"
START = time.time()
STATS = {"requests": 0, "retries": 0}


def log(msg: str) -> None:
    print(msg, flush=True)


def human_pause() -> None:
    time.sleep(random.uniform(PAUSE_MIN, max(PAUSE_MIN, PAUSE_MAX)))


# ------------------------------------------------------------------ API ---------
def http_json(query: dict):
    url = f"{API_URL}?{urllib.parse.urlencode(query)}"
    human_pause()
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=40) as r:
        raw = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
    return json.loads(raw.decode("utf-8"))


def api_ok(data) -> bool:
    return isinstance(data, dict) and data.get("code") == 200 and isinstance(data.get("data"), list)


def fetch_items(level: int, pattern: str) -> list:
    """Page 0 of a pattern for one level. Direct first; after a failed direct try the IP_KEY fallback is asked.
    Retries with growing pauses, raises when both keep failing."""
    query = {"page": 0, "size": PAGE_SIZE, "levels": level, "number": pattern}
    url = f"{API_URL}?{urllib.parse.urlencode(query)}"
    last = ""
    for attempt in range(8):
        STATS["requests"] += 1
        try:
            data = http_json(query)
            items = data.get("data") if isinstance(data, dict) else None
            if isinstance(data, dict) and data.get("code") == 200 and isinstance(items, list):
                return items
            last = f"code={data.get('code') if isinstance(data, dict) else '?'} {str(data)[:120]}"
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
        except Exception as e:  # network error, bad JSON ...
            last = str(e)[:120]
        data = ipkey.get_json(url, HEADERS, api_ok)
        if data is not None:
            return data["data"]
        STATS["retries"] += 1
        time.sleep(min(60, 2 * (attempt + 1) ** 2) + random.random())
    raise RuntimeError(f"level={level} pattern={pattern}: {last}")


def fetch_levels() -> dict:
    """{levelId: name} from the site's own level list."""
    for attempt in range(5):
        try:
            human_pause()
            req = urllib.request.Request(f"{API_URL}/levels", headers=HEADERS)
            with urllib.request.urlopen(req, timeout=40) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
            data = json.loads(raw.decode("utf-8"))
            levels = {int(x["levelId"]): str(x["name"]) for x in data["data"]}
            if levels:
                return levels
        except Exception as e:
            log(f"  levels alınmadı ({e}), təkrar...")
        data = ipkey.get_json(f"{API_URL}/levels", HEADERS, lambda d: isinstance(d, dict) and isinstance(d.get("data"), list))
        try:
            levels = {int(x["levelId"]): str(x["name"]) for x in data["data"]} if data else {}
        except (KeyError, TypeError, ValueError):
            levels = {}
        if levels:
            return levels
        time.sleep(5 * (attempt + 1))
    raise SystemExit("XƏTA: Nar səviyyə siyahısı alınmadı — heç nə dəyişmədi.")


def find_hidden_levels(levels: dict) -> dict:
    """The site's price filter also offers 1000 and 2000 AZN, but /levels lists only the levels that have stock
    (in Dec 2026: ids 4-8 and 10). Ask the unlisted ids 1-12 directly, so such a level is collected as soon as
    numbers appear in it, under the name the API gives it."""
    extra: dict = {}
    for lid in range(1, 13):
        if lid in levels:
            continue
        try:
            items = fetch_items(lid, "*" * NUMBER_LEN)
        except RuntimeError as e:
            log(f"  level {lid} yoxlanmadı ({e})")
            continue
        names = {str(i.get("levelName") or "") for i in items if i.get("levelId") == lid}
        if names:
            extra[lid] = sorted(names)[0] or f"Level{lid}"
            log(f"  Siyahıda olmayan səviyyə tapıldı: {lid} = {extra[lid]}")
    return extra


def format_number(prefix: str, msisdn: str) -> str:
    digits = re.sub(r"\D", "", f"{prefix}{msisdn}").lstrip("0")
    if len(digits) == 9:
        return f"0{digits[0:2]} {digits[2:5]} {digits[5:7]} {digits[7:9]}"
    return f"0{digits[:2]} {digits[2:]}"


def clean_price(price: float):
    return int(price) if price == int(price) else price


def num_to_int(number: str) -> int:
    return int(number.replace(" ", ""))


def int_to_num(i: int) -> str:
    d = f"{i:09d}"
    return f"0{d[0:2]} {d[2:5]} {d[5:7]} {d[7:9]}"


def pattern_regex(pattern: str) -> "re.Pattern":
    return re.compile("".join("[0-9]" if c == "*" else re.escape(c) for c in pattern))


# ---------------------------------------------------------------- crawl ---------
def state_file(name: str) -> str:
    return os.path.join(STATE_DIR, f"{name}.json.gz")


def save_crawl_state(name: str, level: int, roots: list, queue: list, found: dict, stats: dict) -> None:
    """Snapshot of a crawl: patterns still to read and numbers found so far (as integers, grouped by price)."""
    os.makedirs(STATE_DIR, exist_ok=True)
    by_price: dict = {}
    for number, price in found.items():
        by_price.setdefault(str(price), []).append(num_to_int(number))
    data = {"v": STATE_VERSION, "level": level, "roots": roots, "queue": list(queue), "found": by_price,
            "stats": dict(stats)}
    tmp = state_file(name) + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(data, f, separators=(",", ":"))
    os.replace(tmp, state_file(name))


def load_crawl_state(name: str, level: int, roots: list):
    path = state_file(name)
    if not (RESUME and os.path.exists(path)):
        return None
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            data = json.load(f)
        if data.get("v") != STATE_VERSION or data.get("level") != level or data.get("roots") != roots:
            log("   Saxlanmış irəliləyiş başqa iş üçündür — sıfırdan başlanır.")
            return None
        found = {int_to_num(n): float(p) for p, nums in data["found"].items() for n in nums}
        log(f"   Davam edilir: nömrə={len(found)}, növbə={len(data['queue'])}")
        return data["queue"], found, data.get("stats", {})
    except (OSError, ValueError, KeyError) as e:
        log(f"   Saxlanmış irəliləyiş oxunmadı ({e}) — sıfırdan başlanır.")
        return None


def clear_crawl_state(name: str) -> None:
    for path in (state_file(name), state_file(name) + ".tmp"):
        if os.path.exists(path):
            os.remove(path)


def crawl(level: int, roots: list, stats: dict, state_name: Optional[str] = None) -> dict:
    """Walks the number space under `roots`. Returns {"0PP NNN NN NN": price}. Raises on a stuck run or API errors.
    With state_name, progress is saved to state/ (every CHECKPOINT_SEC, at the time limit, on an API failure and at
    the end) and a resumed run continues from it."""
    found: dict = {}
    queue = list(roots)
    if state_name:
        saved = load_crawl_state(state_name, level, roots)
        if saved:
            queue, found, old_stats = saved
            stats.update(old_stats)

    def snapshot():
        if state_name:
            save_crawl_state(state_name, level, roots, queue, found, stats)

    last_log = last_save = time.time()
    with cf.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        while queue:
            if time.time() - START > MAX_RUNTIME:
                snapshot()
                if state_name:
                    raise SystemExit("DAVAM: 6 saatlıq limit yaxınlaşır — irəliləyiş saxlanıldı, "
                                     "workflow bu hissəni qaldığı yerdən avtomatik davam etdirəcək.")
                raise SystemExit("XƏTA: vaxt limiti bitdi — heç nə yazılmadı (köhnə fayllar qaldı).")
            if state_name and time.time() - last_save > CHECKPOINT_SEC:
                snapshot()
                last_save = time.time()
            batch = [queue.pop() for _ in range(min(WORKERS * 8, len(queue)))]
            try:
                results = list(pool.map(lambda p: fetch_items(level, p), batch))
            except Exception:
                queue.extend(batch)  # nothing of this batch was used: keep it for the next run
                snapshot()
                raise
            for pattern, items in zip(batch, results):
                fixed = pattern.rstrip("*")
                depth = len(fixed)
                stats["nodes"] = stats.get("nodes", 0) + 1
                if len(items) >= PAGE_SIZE and depth < NUMBER_LEN:
                    queue.extend(fixed + d + "*" * (NUMBER_LEN - depth - 1) for d in "0123456789")
                    continue
                if len(items) >= PAGE_SIZE:
                    stats["incomplete"] = stats.get("incomplete", 0) + 1
                stats["leaves"] = stats.get("leaves", 0) + 1
                for item in items:
                    msisdn = str(item.get("msisdn", "")).strip()
                    prefix = str(item.get("prefix", "")).strip()
                    try:
                        price = float(item.get("price"))
                    except (TypeError, ValueError):
                        stats["bad"] = stats.get("bad", 0) + 1
                        continue
                    if not msisdn.startswith(fixed) or len(msisdn) != NUMBER_LEN or not prefix \
                            or item.get("levelId") != level:
                        stats["bad"] = stats.get("bad", 0) + 1  # item does not belong to this pattern/level
                        continue
                    prefix = prefix if prefix.startswith("0") else "0" + prefix
                    number = format_number(prefix, msisdn)
                    if number in found and found[number] != price:
                        stats["price_conflict"] = stats.get("price_conflict", 0) + 1
                    found[number] = price
            if time.time() - last_log > 120:
                last_log = time.time()
                log(f"   level {level}: nömrə={len(found)} növbə={len(queue)} sorğu={STATS['requests']} "
                    f"təkrar={STATS['retries']} | IP_KEY sorğu: {ipkey.STATS['calls']} | "
                    f"{(time.time() - START) / 60:.0f} dəq")
    snapshot()  # finished crawl: a failed check after this does not need the crawl again
    return found


def crawl_checked(level: int, roots: list, what: str, state_name: Optional[str] = None) -> dict:
    stats: dict = {}
    found = crawl(level, roots, stats, state_name)
    log(f"   {what}: nömrə={len(found)} yarpaq={stats.get('leaves', 0)} düyün={stats.get('nodes', 0)} "
        f"tam alınmayan={stats.get('incomplete', 0)} yad element={stats.get('bad', 0)} "
        f"qiymət ziddiyyəti={stats.get('price_conflict', 0)}")
    if stats.get("incomplete") or stats.get("bad") or stats.get("price_conflict"):
        raise SystemExit(f"XƏTA: {what} üçün yoxlama keçmədi (tam alınmayan/yad element/qiymət) — heç nə yazılmadı.")
    return found


def verify_wildcards(level: int, roots: list, found: dict, what: str) -> None:
    """Independent check: one wildcard in a random middle position, compare with what the crawl collected."""
    rnd = random.Random(time.time())
    by_msisdn: dict = {}
    for number in found:
        by_msisdn.setdefault(number.replace(" ", "")[3:], set()).add(number)
    patterns = []
    for _ in range(VERIFY_SAMPLES):
        root = rnd.choice(roots).rstrip("*")
        digits = list(root + "".join(rnd.choice("0123456789") for _ in range(NUMBER_LEN - len(root))))
        digits[rnd.randrange(len(root), NUMBER_LEN)] = "*"
        patterns.append("".join(digits))
    missing = extra = seen = 0
    with cf.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for pattern, items in zip(patterns, pool.map(lambda p: fetch_items(level, p), patterns)):
            if len(items) >= PAGE_SIZE:
                continue  # too wide for one page, not a complete answer
            rx = pattern_regex(pattern)
            api = {format_number(str(i["prefix"]) if str(i["prefix"]).startswith("0") else "0" + str(i["prefix"]),
                                 str(i["msisdn"])) for i in items if rx.fullmatch(str(i["msisdn"]))}
            ours = {n for m, ns in by_msisdn.items() if rx.fullmatch(m) for n in ns}
            seen += len(api)
            missing += len(api - ours)
            extra += len(ours - api)
    log(f"   {what} çarpaz yoxlama: saytdan {seen} nömrə, bizdə çatışmayan={missing}, artıq={extra}")
    # sales during the crawl can explain a few differences; a systematic gap cannot
    if missing > max(5, seen * 0.005):
        raise SystemExit(f"XƏTA: {what} çarpaz yoxlaması uğursuz (çatışmayan {missing}/{seen}) — heç nə yazılmadı.")


# --------------------------------------------------------------- GitHub ---------
def github_request(method: str, url: str, token: str, payload: Optional[dict] = None):
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "nar-number-scraper",
    }
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    for attempt in range(8):
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                text = resp.read().decode("utf-8")
                return json.loads(text) if text else {}
        except urllib.error.HTTPError as e:
            if e.code == 404 and method == "GET":
                return None
            if e.code in (409, 500, 502, 503, 504) and attempt < 7:  # 409: another run committed at the same moment
                time.sleep(3 * (attempt + 1) + random.random() * 3)
                continue
            raise RuntimeError(f"GitHub API xətası ({e.code}): {e.read().decode('utf-8', errors='replace')}") from e
        except (urllib.error.URLError, TimeoutError):
            if attempt == 7:
                raise
            time.sleep(5 * (attempt + 1))


def git_blob_sha(text) -> str:
    data = text if isinstance(text, bytes) else text.encode("utf-8")
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


class Output:
    """Writes a folder locally and (when repo/token are set) to GitHub. Unchanged files are skipped."""

    def __init__(self):
        self.repo = os.getenv("GITHUB_REPO", "")
        self.token = os.getenv("GITHUB_TOKEN", "")
        self.branch = os.getenv("GITHUB_BRANCH", "main")
        self.remote = bool(self.repo and self.token)

    def _url(self, path: str) -> str:
        return f"https://api.github.com/repos/{self.repo}/contents/{urllib.parse.quote(path)}"

    def _listing(self, folder: str) -> dict:
        entries = github_request("GET", f"{self._url(folder)}?ref={urllib.parse.quote(self.branch)}", self.token)
        if not isinstance(entries, list):
            return {}
        return {e["name"]: e["sha"] for e in entries if e.get("type") == "file"}

    def sync_folder(self, folder: str, files: dict, purge) -> None:
        """files: {name: text}. purge(name) -> True if an existing file not in `files` must be deleted."""
        os.makedirs(folder, exist_ok=True)
        for name, text in files.items():
            with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
                f.write(text)
        for name in os.listdir(folder):
            if name.endswith(".json") and name not in files and purge(name):
                os.remove(os.path.join(folder, name))
        if not self.remote:
            return
        existing = self._listing(folder)
        for name, text in files.items():
            if existing.get(name) == git_blob_sha(text):
                continue
            body = {
                "message": f"Sync {folder}/{name}",
                "content": base64.b64encode(text.encode("utf-8")).decode("ascii"),
                "branch": self.branch,
            }
            if name in existing:
                body["sha"] = existing[name]
            github_request("PUT", self._url(f"{folder}/{name}"), self.token, body)
        for name, sha in existing.items():
            if name.endswith(".json") and name not in files and purge(name):
                github_request("DELETE", self._url(f"{folder}/{name}"), self.token,
                               {"message": f"Remove stale {folder}/{name}", "sha": sha, "branch": self.branch})
                log(f"  ✗ köhnə fayl silindi: {folder}/{name}")


# ------------------------------------------------------------- local read -------
def existing_count(folder: str, name_ok) -> int:
    """How many numbers the checked-out files (that `name_ok` accepts) hold."""
    total = 0
    if not os.path.isdir(folder):
        return 0
    for name in os.listdir(folder):
        if name.endswith(".json") and name != DUP_FILE and name_ok(name):
            try:
                with open(os.path.join(folder, name), encoding="utf-8") as f:
                    total += len(json.load(f))
            except (OSError, ValueError):
                pass
    return total


def guard_shrink(old: int, new: int, what: str) -> None:
    if old and new < old * 0.5:
        raise SystemExit(f"XƏTA: {what} siyahısı 50%-dən çox azalır ({old} → {new}) — şübhəli, heç nə silinmədi.")


# ------------------------------------------------------------------ jobs --------
def run_premium(levels: dict, out: Output, general_groups: Optional[dict]) -> None:
    prem = {lid: name for lid, name in sorted(levels.items()) if name != GENERAL_NAME}
    log(f"Priced levels: {prem}")
    done: dict = {}
    for lid, name in prem.items():
        first = crawl_checked(lid, ["*" * NUMBER_LEN], f"{name} (1-ci yığım)")
        second = crawl_checked(lid, ["*" * NUMBER_LEN], f"{name} (2-ci yığım)")
        diff = set(first) ^ set(second)
        log(f"   {name}: iki yığım arasında fərq = {len(diff)}")
        if len(diff) > max(3, len(first) * 0.02):
            raise SystemExit(f"XƏTA: {name} iki yığımda fərqli çıxdı ({len(diff)}) — heç nə yazılmadı.")
        done[name] = second  # the later pass is the fresher one (a number sold in between is gone)
    total = sum(len(v) for v in done.values())
    guard_shrink(existing_count(OUT_DIR, lambda n: True), total, "Premium")
    if total == 0:
        raise SystemExit("XƏTA: heç bir premium nömrə görünmədi — API xətası ola bilər, heç nə silinmədi.")

    best: dict = {}
    seen: dict = {}
    for name, nums in done.items():
        for number, price in nums.items():
            seen.setdefault(number, []).append((name, price))
            if number not in best or price < best[number][0]:
                best[number] = (price, name)
    for price, nums in (general_groups or {}).items():
        for number in list(best):
            if num_to_int(number) in nums:
                seen[number].append((GENERAL_NAME, price))
                if price < best[number][0]:
                    best[number] = (price, GENERAL_NAME)
    dups = []
    for number, where in sorted(seen.items()):
        if len(where) > 1:
            price, kept = best[number]
            prices = [p for _, p in where]
            dups.append({
                "number": number, "kept": kept, "price": clean_price(price),
                "also": [{"category": c, "price": clean_price(p)} for c, p in where if c != kept],
                "diff": clean_price(max(prices) - min(prices)),
            })
    by_file: dict = {}
    for number, (price, name) in best.items():
        if name != GENERAL_NAME:
            by_file.setdefault(f"{name}_{clean_price(price)}.json", []).append(number)
    files = {name: json.dumps(sorted(nums), ensure_ascii=False, indent=1) for name, nums in by_file.items()}
    files[DUP_FILE] = json.dumps(dups, ensure_ascii=False, indent=1)
    log(f"\n  Premium fayllar: {len(by_file)} | təkrar nömrə: {len(dups)}")
    for name in sorted(by_file):
        log(f"    {name} → {len(by_file[name])}")
    out.sync_folder(OUT_DIR, files, purge=lambda n: True)  # also drops files of renamed or removed levels


def simple_name_ok(shard: str):
    rx = re.compile(r"^0[0-9]{2}_([0-9])[0-9]\.json$")

    def ok(name: str) -> bool:
        m = rx.match(name)
        return bool(m) and (not shard or m.group(1) in shard)
    return ok


SIMPLE_DIR = re.compile(r"^Simple_([0-9]+(?:\.[0-9]+)?)$")


def simple_dir(price) -> str:
    return os.path.join(OUT_DIR, f"Simple_{clean_price(float(price))}")


def simple_dirs() -> list:
    """Checked-out DB/Nar/Simple_<price> folders."""
    if not os.path.isdir(OUT_DIR):
        return []
    return [os.path.join(OUT_DIR, n) for n in sorted(os.listdir(OUT_DIR))
            if SIMPLE_DIR.match(n) and os.path.isdir(os.path.join(OUT_DIR, n))]


def site_price(price: float) -> float:
    return GENERAL_PRICE if price == 0 else price


def run_general(levels: dict, out: Output):
    gid = next((lid for lid, name in levels.items() if name == GENERAL_NAME), None)
    if gid is None:
        raise SystemExit("XƏTA: General səviyyəsi API-da tapılmadı — heç nə dəyişmədi.")
    digits = SHARD or "0123456789"
    roots = [f"{d}" + "*" * (NUMBER_LEN - 1) for d in digits]
    log(f"General (level {gid}): msisdn ilk rəqəmlər = {digits}, paralel = {WORKERS}")
    state_name = f"general_{SHARD or 'all'}"
    found = crawl_checked(gid, roots, "General", state_name)
    verify_wildcards(gid, roots, found, "General")
    found = {number: site_price(price) for number, price in found.items()}
    ok = simple_name_ok(SHARD)
    old = sum(existing_count(folder, ok) for folder in simple_dirs())
    guard_shrink(old, len(found), "General")
    if not found:
        if old or not SHARD:
            raise SystemExit("XƏTA: General üçün 0 nömrə göründü — API xətası ola bilər, heç nə silinmədi.")
        # e.g. no msisdn starts with this digit: the site has none and the base never had any
        log(f"\n  General: msisdn {SHARD} ilə başlayan nömrə saytda yoxdur (əvvəl də yox idi) — dəyişən heç nə yoxdur.")
        clear_crawl_state(state_name)
        return None
    by_price: dict = {}
    for number in sorted(found, key=num_to_int):
        d = f"{num_to_int(number):09d}"
        by_price.setdefault(found[number], {}).setdefault(f"0{d[0:2]}_{d[2:4]}", []).append(number)
    written = set()
    for price, buckets in sorted(by_price.items()):
        files = {f"{key}.json": json.dumps(lst, ensure_ascii=False, separators=(",", ":"))
                 for key, lst in buckets.items()}
        log(f"\n  General {clean_price(price)} ₼: {sum(len(v) for v in buckets.values())} nömrə → {len(files)} fayl")
        out.sync_folder(simple_dir(price), files, purge=ok)
        written.add(simple_dir(price))
    for folder in simple_dirs():  # this shard's files at a price the site no longer uses
        if folder not in written:
            out.sync_folder(folder, {}, purge=ok)
    clear_crawl_state(state_name)
    if SHARD:
        return None  # one shard cannot be compared with the priced levels
    return {p: {num_to_int(n) for n, q in found.items() if q == p} for p in set(found.values())}


def main():
    if MODE not in ("premium", "sade", "all"):
        raise SystemExit("MODE premium, sade və ya all olmalıdır")
    out = Output()
    levels = fetch_levels()
    if MODE in ("premium", "all"):
        levels.update(find_hidden_levels(levels))
    log(f"Rejim: {MODE} | shard: {SHARD or 'hamısı'} | səviyyələr: {levels}")
    groups = None
    if MODE in ("sade", "all"):
        groups = run_general(levels, out)
    if MODE in ("premium", "all"):
        run_premium(levels, out, groups)
    log(f"\nBitdi: {(time.time() - START) / 60:.1f} dəq, sorğu={STATS['requests']}, təkrar cəhd={STATS['retries']}")


if __name__ == "__main__":
    main()
