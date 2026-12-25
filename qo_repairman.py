#!/usr/bin/env python3
"""QO-repairman: bounded WAW operations watchdog and safe self-repair."""
import json, os, re, subprocess, sys, time
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from urllib.request import Request, urlopen
ROOT = Path(__file__).resolve().parent
HTML = ROOT / "docs" / "index.html"
NEWS_URL = "https://wideawakewire.github.io/wideawakewire/news.json"
SITE_URL = "https://wideawakewire.github.io/wideawakewire/"
KNOWN_BAD = r'/^[\\w]+/\\d+$/'
KNOWN_GOOD = r'/^[\\w]+\\/\\d+$/'
def run(cmd):
    return subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, timeout=180)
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
def write_html_verified(page):
    original = HTML.read_bytes()
    try:
        HTML.write_text(page, encoding="utf-8")
        js_check()
    except Exception:
        HTML.write_bytes(original)
        raise

def repair_ticker():
    page = HTML.read_text(encoding="utf-8")
    old = '''const tickerMessage=g=>{const candidates=[g.headline,g.summary,...(g.sources||[]).map(x=>x.summary),...(g.sources||[]).map(x=>x.title)];const message=candidates.find(v=>v&& !/^https?:\\/\\//i.test(String(v).trim()) && String(v).trim().length>12);return message?String(message).trim():\x60Latest update from \x24{(g.sources&&g.sources[0]&&g.sources[0].name)||"Wide Awake Wire"}\x60};
 const line=all.map(g=>\x60<a href="\x24{esc((g.sources[0]&&g.sources[0].link)||"#")}" target="_blank" rel="noopener"><strong>⚡ \x24{esc(tickerMessage(g))}</strong></a>\x60).join("");'''
    new = '''const tickerMessage=g=>{const candidates=[g.headline,g.summary,...(g.sources||[]).map(x=>x.summary),...(g.sources||[]).map(x=>x.title)];const message=candidates.find(v=>v&& !/^https?:\\/\\//i.test(String(v).trim()) && String(v).trim().length>12);return message?String(message).trim():""};
 const line=all.map(g=>{const message=tickerMessage(g);return message?\x60<a href="\x24{esc((g.sources[0]&&g.sources[0].link)||"#")}" target="_blank" rel="noopener"><strong>⚡ \x24{esc(message)}</strong></a>\x60:""}).filter(Boolean).join("");'''
    if old not in page: return False
    write_html_verified(page.replace(old, new, 1))
    print("AUTO_REPAIR: removed URL/generic fallback from latest ticker; only readable messages are shown")
    return True

def safe_repair():
    page = HTML.read_text(encoding="utf-8")
    if KNOWN_BAD not in page: return False
    fixed = page.replace(KNOWN_BAD, KNOWN_GOOD, 1)
    if fixed == page: return False
    write_html_verified(fixed)
    print("AUTO_REPAIR: corrected known Telegram URL regex; Node syntax validation passed")
    return True
def fetch(url):
    req = Request(url, headers={"User-Agent":"WAW-QO-Repairman/1.0","Cache-Control":"no-cache"})
    with urlopen(req, timeout=20) as r: return r.status, r.read()
def save_health_report(payload):
    ops = ROOT / "ops"
    ops.mkdir(parents=True, exist_ok=True)
    target = ops / "qo_health_report.json"
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(target)

def main():
    started = time.monotonic()
    stamp = datetime.now(ZoneInfo("America/New_York")).isoformat()
    repaired = False
    checks = []
    try:
        p = run([sys.executable, "-m", "py_compile", "fetch_news.py", "telegram_publish.py"])
        if p.returncode: raise RuntimeError("Python compile failed: "+p.stderr)
        checks.append("Python syntax: PASS")
        for name in ("feeds.json","my_summaries.json","rv_daily_summary.json","docs/news.json","source_health.json"):
            json.loads((ROOT/name).read_text(encoding="utf-8"))
        checks.append("JSON data files: PASS")
        if repair_ticker(): repaired = True
        try: js_check()
        except Exception as e:
            if "Invalid regular expression flags" in str(e) and safe_repair(): repaired = True
            else: raise
        page = HTML.read_text(encoding="utf-8")
        if "Latest update from" in page and "const tickerMessage" in page:
            raise RuntimeError("Latest ticker still contains generic fallback text")
        checks.append("Website JavaScript syntax and ticker fallback regression check: PASS")
        status, body = fetch(NEWS_URL)
        data = json.loads(body.decode("utf-8-sig"))
        if status != 200 or not isinstance(data.get("sections"), list):
            raise RuntimeError("Published news JSON failed validation")
        checks.append("Live news.json HTTP and structure: PASS")
        status, body = fetch(SITE_URL)
        if status != 200 or b"Wide Awake Wire" not in body:
            raise RuntimeError(f"Live homepage failed content check (HTTP {status})")
        checks.append("Live homepage HTTP and content: PASS")
        for label, url in (
            ("PWA manifest", "https://wideawakewire.github.io/wideawakewire/manifest.webmanifest"),
            ("PWA icon", "https://wideawakewire.github.io/wideawakewire/icon-192.png"),
            ("RV department", "https://wideawakewire.github.io/wideawakewire/rv/"),
            ("RSS feed", "https://wideawakewire.github.io/wideawakewire/rss.xml"),
            ("sitemap", "https://wideawakewire.github.io/wideawakewire/sitemap.xml"),
        ):
            status, body = fetch(url)
            if status != 200 or not body:
                raise RuntimeError(f"Live {label} check failed (HTTP {status})")
            checks.append(f"Live {label}: PASS")
        uncertain_path = ROOT / "telegram_uncertain.json"
        uncertain = json.loads(uncertain_path.read_text(encoding="utf-8")) if uncertain_path.exists() else {}
        if not isinstance(uncertain, dict):
            raise RuntimeError("Telegram uncertain-delivery ledger is invalid")
        checks.append(f"Telegram delivery uncertainty holds: {len(uncertain)}")
        source_health = json.loads((ROOT / "source_health.json").read_text(encoding="utf-8"))
        if not isinstance(source_health, dict):
            raise RuntimeError("Source health state is invalid")
        source_faults = [key for key, value in source_health.items() if value.get("status") in ("FAILING", "QUARANTINED")]
        checks.append(f"Source circuit breaker: {len(source_faults)} source(s) failing or quarantined")
        report = {"agent":"QO-repairman","timestamp_et":stamp,"result":"DEGRADED" if uncertain or source_faults else "HEALTHY","repaired":repaired,"checks":checks,"duration_seconds":round(time.monotonic()-started,2),"commit":os.environ.get("GITHUB_SHA")}
        save_health_report(report)
        print(json.dumps(report))
    except Exception as e:
        report = {"agent":"QO-repairman","timestamp_et":stamp,"result":"BLOCKED","repaired":repaired,"checks":checks,"error":str(e),"duration_seconds":round(time.monotonic()-started,2),"commit":os.environ.get("GITHUB_SHA")}
        save_health_report(report)
        print(json.dumps(report))
        sys.exit(1)
if __name__ == "__main__": main()
