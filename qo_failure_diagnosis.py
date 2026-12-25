#!/usr/bin/env python3
"""QO failure investigator: evidence-led classification and bounded recovery."""
import io
import json
import os
import re
import sys
import zipfile
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

API = "https://api.github.com"
REPO = os.environ["GITHUB_REPOSITORY"]
TOKEN = os.environ["GH_TOKEN"]
EVENT_FILE = os.environ.get("GITHUB_EVENT_PATH")
ROOT = Path.cwd()
HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "WAW-QO-Agent/2.0",
}

def request(path, method="GET"):
    req = Request(API + path, headers=HEADERS, method=method)
    try:
        with urlopen(req, timeout=30) as response:
            return response.status, response.read()
    except HTTPError as exc:
        return exc.code, exc.read()

def get_logs(run_id):
    req = Request(API + f"/repos/{REPO}/actions/runs/{run_id}/logs",
                  headers=HEADERS)
    with urlopen(req, timeout=60) as response:
        payload = response.read()
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        parts = []
        for name in archive.namelist():
            if name.endswith(".txt"):
                parts.append(archive.read(name).decode("utf-8", "replace"))
        return "\n".join(parts)

def main():
    if not EVENT_FILE or not Path(EVENT_FILE).exists():
        print("QO_AGENT: no workflow event; scheduled health-check mode.")
        return 0

    event = json.loads(Path(EVENT_FILE).read_text(encoding="utf-8"))
    run = event.get("workflow_run", {})
    if run.get("name") != "Update news" or run.get("conclusion") != "failure":
        print("QO_AGENT: event is not a failed Update news run; no recovery action.")
        return 0

    run_id = int(run["id"])
    attempt = int(run.get("run_attempt", 1))
    jobs_status, jobs_raw = request(f"/repos/{REPO}/actions/runs/{run_id}/jobs?per_page=100")
    if jobs_status != 200:
        raise RuntimeError(f"Could not retrieve failed jobs (HTTP {jobs_status})")
    jobs_data = json.loads(jobs_raw)
    failed_jobs = [j for j in jobs_data.get("jobs", []) if j.get("conclusion") == "failure"]
    # Replaying a job that has reached Telegram publication can duplicate a post.
    publish_was_attempted = any(
        "publish" in str(step.get("name", "")).lower()
        and step.get("conclusion") in ("success", "failure")
        for job in jobs_data.get("jobs", []) for step in job.get("steps", [])
    )
    safe_retry = run.get("name") == "Update news" and not publish_was_attempted
    failed_steps = [
        {"job": j.get("name"), "step": s.get("name")}
        for j in failed_jobs for s in j.get("steps", [])
        if s.get("conclusion") == "failure"
    ]

    logs = get_logs(run_id)
    evidence = [
        line[-600:] for line in logs.splitlines()
        if re.search(r"(error|exception|traceback|syntaxerror|failed|failure|exit code|timed out|connection reset)", line, re.I)
    ][-100:]

    diagnosis = "UNCLASSIFIED_FAILURE"
    action = "No code or account changes made. Evidence recorded for agent escalation."
    outcome = "ESCALATED"
    retry_reason = None

    # Retry only failures that are plausibly transient and safe to replay.
    transient_patterns = [
        r"connection reset", r"connection aborted", r"remote end closed",
        r"temporary failure in name resolution", r"name or service not known",
        r"timed out", r"timeout", r"http(?:error)? 5\d\d",
        r"502 bad gateway", r"503 service unavailable", r"504 gateway timeout",
        r"tls.*(eof|connection)", r"network is unreachable"
    ]
    if any(re.search(p, logs, re.I) for p in transient_patterns):
        diagnosis = "TRANSIENT_NETWORK_OR_UPSTREAM_FAILURE"
        retry_reason = "Transient network/upstream signature in failed job logs."
    elif re.search(r"(telegram).*(401|403|unauthorized|forbidden)|(401|403).*(telegram)", logs, re.I):
        diagnosis = "TELEGRAM_AUTH_OR_PERMISSION"
        action = "Escalated: credentials and permissions are approval-gated; agent did not alter them."
    elif re.search(r"(429|rate limit|secondary rate limit)", logs, re.I):
        diagnosis = "RATE_LIMIT"
        action = "Escalated with rate-limit evidence; no retry storm or credential changes."
    elif re.search(r"(JSONDecodeError|Expecting value|Invalid JSON)", logs, re.I):
        diagnosis = "JSON_DATA_FAILURE"
        action = "Escalated: exact malformed source and line need diagnosis; no guessed data rewrite."
    elif re.search(r"(SyntaxError|Invalid regular expression flags|ReferenceError|TypeError)", logs, re.I):
        diagnosis = "APPLICATION_CODE_FAILURE"
        action = "Escalated to code-repair playbooks; no unreviewed source rewrite."
    elif failed_steps:
        diagnosis = "FAILED_STEP_REQUIRES_PLAYBOOK"
        action = "Failed job and step identified; no matching safe repair playbook is enabled."

    # A single failed-job retry is permitted only for transient infrastructure faults.
    # run_attempt prevents workflow_run events caused by the retry from looping.
    if retry_reason and attempt < 2 and safe_retry:
        status, body = request(f"/repos/{REPO}/actions/runs/{run_id}/rerun-failed-jobs", "POST")
        if status in (201, 202):
            outcome = "RETRY_REQUESTED"
            action = "Requested one retry of failed jobs for a transient failure. No source, credentials, or publishing settings changed."
        else:
            action = f"Transient failure identified, but safe retry request was rejected (HTTP {status}); escalated. {body.decode('utf-8', 'replace')[:300]}"
    elif retry_reason:
        action = "Transient failure identified, but replay is unsafe because publication may have been attempted, the workflow is not allowlisted, or the one-retry limit is used. Escalated; no retry loop."

    report = {
        "agent": "QO Failure Investigator",
        "workflow": run.get("name"),
        "run_id": run_id,
        "run_attempt": attempt,
        "failed_workflow_url": run.get("html_url"),
        "failed_jobs": [{"name": j.get("name"), "conclusion": j.get("conclusion")} for j in failed_jobs],
        "failed_steps": failed_steps,
        "diagnosis": diagnosis,
        "recovery_action": action,
        "result": outcome,
        "evidence": evidence,
        "safety": {
            "max_automatic_retries_per_run": 1,
            "no_secret_or_permission_changes": True,
            "no_editorial_or_source_fact_changes": True,
            "no_social_publishing_or_monetization": True
        }
    }
    report_dir = ROOT / "ops"
    report_dir.mkdir(parents=True, exist_ok=True)
    Path(report_dir / "qo_failure_report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2))
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"QO_AGENT_FATAL: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)
