#!/usr/bin/env python3
"""Transactional QO playbooks with durable, append-only incident history."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
HTML = ROOT / "docs" / "index.html"
NEWS = ROOT / "docs" / "news.json"
OPS = ROOT / "ops"
HISTORY = OPS / "repair_history.jsonl"
LATEST = OPS / "qo_latest_report.json"
KNOWN_BAD = r'/^[\\\\w]+\\\\/\\\\d+$/'
KNOWN_GOOD = r'/^[\\w]+\\/\\d+$/'

def run(cmd):
    return subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, timeout=180)

def validate_js():
    page = HTML.read_text(encoding="utf-8")
    match = re.search(r"<script>(.*?)</script>", page, re.S)
    if not match:
        raise RuntimeError("Inline application script not found")
    with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as stream:
        stream.write(match.group(1))
        name = stream.name
    try:
        result = run(["node", "--check", name])
        if result.returncode:
            raise RuntimeError((result.stderr or result.stdout).strip())
    finally:
        Path(name).unlink(missing_ok=True)

def validate_news():
    data = json.loads(NEWS.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("sections"), list):
        raise RuntimeError("Generated news JSON has no sections array")
    for section in data["sections"]:
        if not isinstance(section, dict) or not isinstance(section.get("groups", []), list):
            raise RuntimeError("News section has invalid groups structure")
    return data

def transaction(paths, operation, verify):
    backups = {path: (path.read_bytes() if path.exists() else None) for path in paths}
    try:
        changed = operation()
        if not changed:
            return False
        verify()
        return True
    except Exception:
        for path, original in backups.items():
            if original is None:
                path.unlink(missing_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(original)
        raise

def repair_known_js_regex():
    if not HTML.exists():
        return False
    page = HTML.read_text(encoding="utf-8")
    if KNOWN_BAD not in page:
        return False
    fixed = page.replace(KNOWN_BAD, KNOWN_GOOD, 1)
    def apply():
        HTML.write_text(fixed, encoding="utf-8")
        return True
    changed = transaction([HTML], apply, validate_js)
    if changed:
        print("PLAYBOOK_APPLIED: known Telegram URL regex corrected and verified")
    return changed

def regenerate_news():
    try:
        validate_news()
        return False
    except Exception:
        pass
    # fetch_news.py writes multiple derived assets, not only news.json.
    # Snapshot the complete published docs tree so a failed rebuild cannot
    # leave mixed-generation HTML, RSS, sitemap or department pages.
    with tempfile.TemporaryDirectory(prefix="waw-qo-backup-") as temporary:
        backup = Path(temporary) / "docs"
        shutil.copytree(ROOT / "docs", backup)
        try:
            result = run([sys.executable, "fetch_news.py"])
            if result.returncode:
                raise RuntimeError("Feed rebuild failed: " + (result.stderr or result.stdout)[-1200:])
            validate_news()
            validate_js()
        except Exception:
            shutil.rmtree(ROOT / "docs", ignore_errors=True)
            shutil.copytree(backup, ROOT / "docs")
            raise
    print("PLAYBOOK_APPLIED: complete generated docs tree rebuilt and verified")
    return True

def persist_report(results, status):
    OPS.mkdir(parents=True, exist_ok=True)
    now = datetime.now(ZoneInfo("America/New_York"))
    run_id = os.environ.get("GITHUB_RUN_ID", "local")
    record = {
        "timestamp_et": now.isoformat(),
        "workflow_run_id": run_id,
        "workflow_run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "commit": os.environ.get("GITHUB_SHA"),
        "agent": "QO",
        "status": status,
        "results": results
    }
    # One append per workflow run; reruns have a distinct attempt number.
    existing = []
    if HISTORY.exists():
        existing = [line for line in HISTORY.read_text(encoding="utf-8").splitlines() if line.strip()]
    identity = (run_id, str(record["workflow_run_attempt"]))
    for line in existing:
        try:
            old = json.loads(line)
            if (str(old.get("workflow_run_id")), str(old.get("workflow_run_attempt"))) == identity:
                break
        except ValueError:
            continue
    else:
        with HISTORY.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    temp = LATEST.with_suffix(".tmp")
    temp.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(LATEST)

def main():
    results = []
    status = "FAILED"
    try:
        for name, playbook in (
            ("known_js_regex", repair_known_js_regex),
            ("generated_news_json", regenerate_news),
        ):
            try:
                results.append({"playbook": name, "result": "REPAIRED" if playbook() else "NOT_NEEDED"})
            except Exception as error:
                results.append({
                    "playbook": name,
                    "result": "FAILED_OR_ROLLED_BACK",
                    "error": f"{type(error).__name__}: {error}"
                })
                raise
        validate_js()
        validate_news()
        results.append({"final_verification": "PASS"})
        status = "HEALTHY"
        return_code = 0
    except Exception as error:
        results.append({"final_verification": "FAIL", "error": f"{type(error).__name__}: {error}"})
        return_code = 1
    finally:
        persist_report(results, status)
        print(json.dumps({"agent": "QO", "status": status, "results": results}, indent=2))
    return return_code

if __name__ == "__main__":
    sys.exit(main())
