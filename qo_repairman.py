#!/usr/bin/env python3
"""QO-repairman: bounded WAW operations watchdog and safe self-repair."""
import json, re, subprocess, sys, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
ROOT = Path(__file__).resolve().parent
HTML = ROOT / "docs" / "index.html"
NEWS_URL = "https://wideawakewire.github.io/wideawakewire/news.json"
SITE_URL = "https://wideawakewire.github.io/wideawakewire/"
KNOWN_BAD = r'/^[\\\\w]+\\\\/\\\\d+$/'
KNOWN_GOOD = r'/^[\\w]+\\/\\d+$/'
def run(cmd):
    return subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
def js_check():
    page = HTML.read_text(encoding="utf-8")
    m = re.search(r"<script>(.*?)</script>", page, re.S)
    if not m: raise RuntimeError("Inline application script not found")
    js = ROOT / ".qo-inline-check.js"
    js.write_text(m.group(1), encoding="utf-8")
    try:
        p = run(["node", "--check", str(js)])
        if p.returncode: raise RuntimeError((p.stderr or p.stdout).strip())
    finally: js.unlink(missing_ok=True)
def safe_repair():
    page = HTML.read_text(encoding="utf-8")
    if KNOWN_BAD not in page: return False
    fixed = page.replace(KNOWN_BAD, KNOWN_GOOD, 1)
    if fixed == page: return False
    HTML.write_text(fixed, encoding="utf-8")
    js_check()
    print("AUTO_REPAIR: corrected known Telegram URL regex; Node syntax validation passed")
    return True
def fetch(url):
    req = Request(url, headers={"User-Agent":"WAW-QO-Repairman/1.0","Cache-Control":"no-cache"})
    with urlopen(req, timeout=20) as r: return r.status, r.read()
def main():
    started = time.monotonic()
    stamp = datetime.now(timezone.utc).isoformat()
    repaired = False
    checks = []
    try:
        p = run([sys.executable, "-m", "py_compile", "fetch_news.py", "telegram_publish.py"])
        if p.returncode: raise RuntimeError("Python compile failed: "+p.stderr)
        checks.append("Python syntax: PASS")
        for name in ("feeds.json","my_summaries.json","rv_daily_summary.json","docs/news.json"):
            json.loads((ROOT/name).read_text(encoding="utf-8"))
        checks.append("JSON data files: PASS")
        try: js_check()
        except Exception as e:
            if "Invalid regular expression flags" in str(e) and safe_repair(): repaired = True
            else: raise
        checks.append("Website JavaScript syntax: PASS")
        status, body = fetch(NEWS_URL)
        data = json.loads(body.decode("utf-8-sig"))
        if status != 200 or not isinstance(data.get("sections"), list):
            raise RuntimeError("Published news JSON failed validation")
        checks.append("Live news.json HTTP and structure: PASS")
        status, body = fetch(SITE_URL)
        if status != 200: raise RuntimeError(f"Live site returned HTTP {status}")
        checks.append("Live homepage HTTP: PASS")
        print(json.dumps({"agent":"QO-repairman","timestamp_utc":stamp,"result":"HEALTHY","repaired":repaired,"checks":checks,"duration_seconds":round(time.monotonic()-started,2)}))
    except Exception as e:
        print(json.dumps({"agent":"QO-repairman","timestamp_utc":stamp,"result":"BLOCKED","repaired":repaired,"checks":checks,"error":str(e),"duration_seconds":round(time.monotonic()-started,2)}))
        sys.exit(1)
if __name__ == "__main__": main()
