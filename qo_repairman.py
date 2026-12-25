#!/usr/bin/env python3
"""QO-repairman: bounded WAW operations watchdog and safe self-repair."""
import json, os, re, subprocess, sys, time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
ROOT = Path(__file__).resolve().parent
HTML = ROOT / "docs" / "index.html"
NEWS_URL = "https://wideawakewire.github.io/wideawakewire/news.json"
SITE_URL = "https://wideawakewire.github.io/wideawakewire/"
KNOWN_BAD = r'/^[\w]+/\d+$/'
KNOWN_GOOD = r'/^[\w]+\/\d+$/'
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
def freshness_age_seconds(updated, now=None):
    if not isinstance(updated, str) or not updated.strip():
        raise RuntimeError("Published news.json has no valid updated timestamp")
    value = updated.strip()
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    published = datetime.fromisoformat(value)
    if published.tzinfo is None:
        published = published.replace(tzinfo=timezone.utc)
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    return max(0, int((current.astimezone(timezone.utc) - published.astimezone(timezone.utc)).total_seconds()))

def is_news_stale(age_seconds, max_age_seconds=2700):
    return int(age_seconds) > int(max_age_seconds)

def github_api(path, method="GET", payload=None):
    token = os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN")
    if not token:
        raise RuntimeError("GitHub token is unavailable to the QO repair job")
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = Request(
        "https://api.github.com" + path,
        data=data,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
            "User-Agent": "WAW-QO-Repairman/2.0",
        },
        method=method,
    )
    try:
        with urlopen(req, timeout=30) as response:
            return response.status, response.read()
    except HTTPError as exc:
        return exc.code, exc.read()

def recover_stale_news(age_seconds):
    repo = os.getenv("GITHUB_REPOSITORY")
    if not repo:
        raise RuntimeError("GITHUB_REPOSITORY is unavailable; cannot dispatch recovery")
    status, body = github_api(f"/repos/{repo}/actions/workflows/update.yml/runs?per_page=25")
    if status != 200:
        raise RuntimeError(f"Cannot inspect Update news runs (HTTP {status})")
    runs = json.loads(body.decode("utf-8")).get("workflow_runs", [])
    active = [
        item for item in runs
        if item.get("name") == "Update news" and item.get("status") in ("queued", "in_progress")
    ]
    if active:
        ids = [item.get("id") for item in active]
        return {"action": "UPDATE_ALREADY_ACTIVE", "active_run_ids": ids}

    ops = ROOT / "ops"
    ops.mkdir(parents=True, exist_ok=True)
    state_path = ops / "update_recovery_state.json"
    state = {}
    if state_path.exists():
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            state = {}
    now = datetime.now(timezone.utc)
    last = state.get("last_dispatch_at")
    if last:
        try:
            last_dt = datetime.fromisoformat(last.replace("Z", "+00:00"))
            if last_dt.tzinfo is None:
                last_dt = last_dt.replace(tzinfo=timezone.utc)
            elapsed = (now - last_dt.astimezone(timezone.utc)).total_seconds()
            if elapsed < 900:
                return {
                    "action": "RECOVERY_COOLDOWN",
                    "seconds_until_retry": max(0, int(900 - elapsed)),
                    "last_dispatch_at": last,
                }
        except (TypeError, ValueError):
            pass

    status, body = github_api(
        f"/repos/{repo}/actions/workflows/update.yml/dispatches",
        method="POST",
        payload={"ref": "main"},
    )
    if status != 204:
        raise RuntimeError(f"Update news recovery dispatch failed (HTTP {status}): {body.decode('utf-8', 'replace')[:300]}")
    state = {
        "last_dispatch_at": now.isoformat(),
        "dispatched_for_age_seconds": int(age_seconds),
        "workflow": "Update news",
        "ref": "main",
    }
    temporary = state_path.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    temporary.replace(state_path)
    return {"action": "DISPATCHED", "last_dispatch_at": state["last_dispatch_at"]}

def update_agent1_handoff(issues, timestamp_et):
    path = ROOT / "ops" / "agent1_newsroom_handoff.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    if issues:
        existing = {}
        if path.exists():
            try:
                existing = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                existing = {}
        if existing.get("status") == "OPEN" and existing.get("issues") == issues:
            return {"status": "OPEN", "issue_count": len(issues), "changed": False}
        payload = {
            "owner": "Agent 1 — WAW Newsroom & Site Operations",
            "status": "OPEN",
            "created_at_et": timestamp_et,
            "issue_count": len(issues),
            "instructions": [
                "Review every listed source and its exact error.",
                "For HTTP 429, respect the rate limit; do not retry aggressively or bypass access controls. Adjust cadence/backoff or use a legitimate alternate public source.",
                "For HTTP 403, do not bypass access controls; verify whether another official/public endpoint exists.",
                "For HTTP 404, find and validate a current official endpoint before changing the registry.",
                "For missing feeds or invalid XML, locate a valid feed or repair the parser only after testing the endpoint.",
                "Preserve every user-provided source; do not delete a source silently.",
                "After each repair, run tests and verify a successful fetch before closing the item."
            ],
            "issues": issues,
        }
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(path)
        return {"status": "OPEN", "issue_count": len(issues), "changed": True}

    if path.exists():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            existing = {}
        if existing.get("status") == "OPEN":
            existing["status"] = "CLOSED"
            existing["closed_at_et"] = timestamp_et
            existing["issue_count"] = 0
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps(existing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            temporary.replace(path)
            return {"status": "CLOSED", "issue_count": 0, "changed": True}
    return {"status": "NONE", "issue_count": 0, "changed": False}

def sync_final_qo_status(report, handoff):
    ops = ROOT / "ops"
    latest_path = ops / "qo_latest_report.json"
    if latest_path.exists():
        try:
            latest = json.loads(latest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            latest = {}
        latest["status"] = report.get("result", "BLOCKED")
        latest["live_health_verification"] = {
            "status": report.get("result"),
            "timestamp_et": report.get("timestamp_et"),
            "freshness": report.get("freshness"),
            "recovery": report.get("recovery"),
            "source_fault_count": len(report.get("source_faults", [])),
            "agent1_handoff": handoff,
        }
        latest.setdefault("results", []).append({
            "stage": "live_health_verification",
            "status": report.get("result"),
            "source_fault_count": len(report.get("source_faults", [])),
            "agent1_handoff": handoff.get("status"),
        })
        temporary = latest_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(latest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(latest_path)

    run_id = os.getenv("GITHUB_RUN_ID", "local")
    attempt = os.getenv("GITHUB_RUN_ATTEMPT", "1")
    history_path = ops / "repair_history.jsonl"
    identity = (run_id, attempt, "live_health_verification")
    existing = []
    if history_path.exists():
        existing = history_path.read_text(encoding="utf-8").splitlines()
    already_recorded = False
    for line in existing:
        try:
            item = json.loads(line)
            if (str(item.get("workflow_run_id")), str(item.get("workflow_run_attempt")), item.get("phase")) == identity:
                already_recorded = True
                break
        except ValueError:
            continue
    if not already_recorded:
        record = {
            "timestamp_et": report.get("timestamp_et"),
            "workflow_run_id": run_id,
            "workflow_run_attempt": attempt,
            "commit": os.getenv("GITHUB_SHA"),
            "agent": "Agent 2 — Operations / QO",
            "phase": "live_health_verification",
            "status": report.get("result"),
            "freshness": report.get("freshness"),
            "recovery": report.get("recovery"),
            "source_fault_count": len(report.get("source_faults", [])),
            "agent1_handoff": handoff,
        }
        with history_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")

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
    freshness = None
    recovery = {"action": "NOT_NEEDED"}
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
        age_seconds = freshness_age_seconds(data.get("updated"))
        freshness = {
            "updated": data.get("updated"),
            "age_seconds": age_seconds,
            "max_age_seconds": 2700,
            "stale": is_news_stale(age_seconds, 2700),
        }
        checks.append(f"Live news.json HTTP and structure: PASS; age={age_seconds}s; stale={freshness['stale']}")
        if freshness["stale"]:
            recovery = recover_stale_news(age_seconds)
            checks.append("Stale-news recovery: " + str(recovery.get("action")))
        else:
            checks.append("Freshness threshold (45 minutes): PASS")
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
        source_fault_details = [
            {
                "source": key,
                "status": value.get("status"),
                "consecutive_failures": value.get("consecutive_failures", 0),
                "last_error": value.get("last_error"),
                "last_failure": value.get("last_failure"),
                "disabled_until": value.get("disabled_until"),
            }
            for key, value in source_health.items()
            if isinstance(value, dict) and value.get("status") in ("FAILING", "QUARANTINED")
        ]
        source_faults = [item["source"] for item in source_fault_details]
        checks.append(f"Source circuit breaker: {len(source_faults)} source(s) failing or quarantined")
        handoff = update_agent1_handoff(source_fault_details, stamp)
        checks.append(f"Agent 1 newsroom repair handoff: {handoff['status']} ({handoff['issue_count']} source issue(s))")
        if freshness and freshness["stale"]:
            result = "RECOVERY_DISPATCHED" if recovery.get("action") == "DISPATCHED" else "RECOVERY_PENDING"
        else:
            result = "DEGRADED" if uncertain or source_faults else "HEALTHY"
        report = {"agent":"QO-repairman","timestamp_et":stamp,"result":result,"repaired":repaired,"checks":checks,"freshness":freshness,"recovery":recovery,"source_faults":source_fault_details,"duration_seconds":round(time.monotonic()-started,2),"commit":os.environ.get("GITHUB_SHA")}
        save_health_report(report)
        sync_final_qo_status(report, handoff)
        print(json.dumps(report))
    except Exception as e:
        report = {"agent":"QO-repairman","timestamp_et":stamp,"result":"BLOCKED","repaired":repaired,"checks":checks,"freshness":freshness,"recovery":recovery,"error":str(e),"duration_seconds":round(time.monotonic()-started,2),"commit":os.environ.get("GITHUB_SHA")}
        save_health_report(report)
        sync_final_qo_status(report, {"status": "UNRESOLVED", "issue_count": 0})
        print(json.dumps(report))
        sys.exit(1)
if __name__ == "__main__": main()
