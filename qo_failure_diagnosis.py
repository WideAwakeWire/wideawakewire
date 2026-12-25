#!/usr/bin/env python3
"""QO failure investigator: collect failed Update news evidence and apply only tested repairs."""
import json, os, re, sys, zipfile, io
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

API = "https://api.github.com"
REPO = os.environ["GITHUB_REPOSITORY"]
TOKEN = os.environ["GH_TOKEN"]
EVENT_FILE = os.environ.get("GITHUB_EVENT_PATH")
ROOT = Path.cwd()

def api(path, accept="application/vnd.github+json"):
    req = Request(API + path, headers={"Authorization": f"Bearer {TOKEN}",
        "Accept": accept, "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "WAW-QO-Diagnostics"})
    with urlopen(req, timeout=30) as response:
        return response.read()

def main():
    if not EVENT_FILE or not Path(EVENT_FILE).exists():
        print("QO_DIAGNOSTIC: no event payload; routine health-check mode.")
        return 0
    event = json.loads(Path(EVENT_FILE).read_text())
    wr = event.get("workflow_run", {})
    if wr.get("name") != "Update news" or wr.get("conclusion") != "failure":
        print("QO_DIAGNOSTIC: no failed Update news run to investigate.")
        return 0
    run_id = int(wr["id"])
    jobs = json.loads(api(f"/repos/{REPO}/actions/runs/{run_id}/jobs?per_page=100"))
    failed = [j for j in jobs.get("jobs", []) if j.get("conclusion") == "failure"]
    evidence = []
    for job in failed:
        for step in job.get("steps", []):
            if step.get("conclusion") == "failure":
                evidence.append(f"Failed step: {step.get('name')}")
    raw = api(f"/repos/{REPO}/actions/runs/{run_id}/logs", "application/vnd.github+json")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        logs = "\n".join(archive.read(n).decode("utf-8", "replace") for n in archive.namelist() if n.endswith(".txt"))
    evidence.extend(line[-500:] for line in logs.splitlines()
                    if re.search(r"(Error|Exception|Traceback|SyntaxError|failed|failure|exit code)", line, re.I))
    diagnosis = "UNCLASSIFIED"
    repair = "No automatic change made. Preserve evidence and escalate."
    # Known, narrowly scoped repair: invalid Telegram embed path regex.
    page_path = ROOT / "docs/index.html"
    page = page_path.read_text(encoding="utf-8")
    if "Invalid regular expression flags" in logs and r"/^[\\w]+\\/\\d+$/" in page:
        page_path.write_text(page.replace(r"/^[\\w]+\\/\\d+$/", r"/^[\w]+\/\d+$/", 1), encoding="utf-8")
        diagnosis = "KNOWN_JS_REGEX_ESCAPING"
        repair = "Applied exact Telegram embed regex repair; JavaScript syntax test is required before commit."
        js = re.search(r"<script>(.*?)</script>", page_path.read_text(encoding="utf-8"), re.S)
        if not js:
            raise RuntimeError("Repair rejected: inline JavaScript block missing")
        Path("/tmp/qo-inline.js").write_text(js.group(1), encoding="utf-8")
        import subprocess
        test = subprocess.run(["node", "--check", "/tmp/qo-inline.js"], capture_output=True, text=True)
        if test.returncode:
            raise RuntimeError("Repair rejected by node --check: " + test.stderr[-1500:])
        repair += " Node syntax check passed."
    elif "Invalid regular expression flags" in logs:
        diagnosis = "JAVASCRIPT_REGEX_FAILURE"
        repair = "Regex failure detected but no exact allowlisted signature matched; escalated without editing."
    elif re.search(r"(TELEGRAM|telegram).*(401|403|unauthorized|forbidden)", logs, re.I):
        diagnosis = "TELEGRAM_AUTH_OR_PERMISSION"
        repair = "Telegram authorization failure detected; credentials/permissions are approval-gated and were not changed."
    elif re.search(r"(429|rate limit)", logs, re.I):
        diagnosis = "SOURCE_RATE_LIMIT"
        repair = "Rate limiting detected; no retry storm initiated. Source backoff is required."
    elif re.search(r"(JSONDecodeError|Expecting value)", logs):
        diagnosis = "JSON_DATA_FAILURE"
        repair = "Malformed JSON detected; no guessed data rewrite. Exact file and line must be reviewed."
    report = {
        "agent": "QO Failure Investigator", "run_id": run_id,
        "failed_workflow_url": wr.get("html_url"), "diagnosis": diagnosis,
        "repair_action": repair, "evidence": evidence[-80:],
        "automatic_repair_scope": "allowlisted deterministic changes only",
        "result": "REPAIR_PREPARED" if diagnosis == "KNOWN_JS_REGEX_ESCAPING" else "DIAGNOSED_ESCALATION"
    }
    Path("qo_failure_report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"QO_DIAGNOSTIC_ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)
