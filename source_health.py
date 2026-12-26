"""Agent 1 source-health circuit breaker. Retains source definitions and last-good output."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

STATE_FILE = Path("source_health.json")
FAILURE_THRESHOLD = 3
COOLDOWN = timedelta(hours=1)
RATE_LIMIT_COOLDOWN = timedelta(hours=2)

def _add_owner_posts():
    try:
        import owner_posts
        owner_posts.install(sys.modules.get("__main__"))
    except Exception as error:
        print("owner posts not loaded:", error)

def load_health(path=STATE_FILE):
    _add_owner_posts()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}

def _parse(value):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
    except (AttributeError, TypeError, ValueError):
        return None

def should_skip(state, key, now=None):
    now = now or datetime.now(timezone.utc)
    entry = state.get(key, {})
    until = _parse(entry.get("disabled_until"))
    return bool(until and until > now)

def record_failure(state, key, error, now=None):
    now = now or datetime.now(timezone.utc)
    entry = state.setdefault(key, {})
    failures = int(entry.get("consecutive_failures", 0)) + 1
    entry.update({
        "consecutive_failures": failures,
        "last_failure": now.isoformat(),
        "last_error": str(error)[:500],
        "status": "FAILING"
    })
    entry.pop("manual_retry_pending", None)
    entry.pop("manual_retry_note", None)
    message = str(error).lower()
    # Respect upstream rate limits immediately. Repeating a 429 every 15 minutes
    # worsens the problem and creates no useful new evidence.
    if "429" in message or "too many requests" in message or "rate limit" in message:
        entry["disabled_until"] = (now + RATE_LIMIT_COOLDOWN).isoformat()
        entry["status"] = "QUARANTINED"
        entry["quarantine_reason"] = "RATE_LIMIT"
    elif failures >= FAILURE_THRESHOLD:
        entry["disabled_until"] = (now + COOLDOWN).isoformat()
        entry["status"] = "QUARANTINED"
        entry["quarantine_reason"] = "REPEATED_FAILURE"
    return entry

def record_success(state, key, item_count, now=None):
    now = now or datetime.now(timezone.utc)
    entry = state.setdefault(key, {})
    previous_success = _parse(entry.get("last_success"))
    recovering = entry.get("status") != "HEALTHY" or int(entry.get("consecutive_failures", 0)) > 0
    refresh_due = previous_success is None or now - previous_success >= timedelta(hours=24)
    if recovering or refresh_due:
        entry["last_success"] = now.isoformat()
        entry["last_item_count"] = int(item_count)
    entry.update({
        "consecutive_failures": 0,
        "status": "HEALTHY",
        "disabled_until": None,
        "last_error": None
    })
    entry.pop("quarantine_reason", None)
    entry.pop("manual_retry_pending", None)
    entry.pop("manual_retry_note", None)
    return entry

def save_health(state, path=STATE_FILE):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)
