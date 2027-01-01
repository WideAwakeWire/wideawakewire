"""Agent 1 source-health circuit breaker. Retains source definitions and last-good output."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

STATE_FILE = Path("source_health.json")
FAILURE_THRESHOLD = 3
COOLDOWN = timedelta(hours=1)
RATE_LIMIT_COOLDOWN = timedelta(hours=6)
MAX_RATE_LIMIT_COOLDOWN = timedelta(hours=24)
ACCESS_DENIED_COOLDOWN = timedelta(hours=24)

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
    if entry.get("status") == "PAUSED" or entry.get("paused") is True:
        return True
    until = _parse(entry.get("disabled_until"))
    next_check = _parse(entry.get("next_check_at"))
    return bool((until and until > now) or (next_check and next_check > now))

def _retry_after_deadline(error, now):
    """Honor an upstream Retry-After header when one is supplied."""
    headers = getattr(error, "headers", None)
    value = headers.get("Retry-After") if headers is not None else None
    if not value:
        return None
    try:
        return now + timedelta(seconds=max(0, int(value)))
    except (TypeError, ValueError):
        try:
            from email.utils import parsedate_to_datetime
            deadline = parsedate_to_datetime(value)
            if deadline.tzinfo is None:
                deadline = deadline.replace(tzinfo=timezone.utc)
            return max(now, deadline.astimezone(timezone.utc))
        except Exception:
            return None


def record_failure(state, key, error, now=None):
    now = now or datetime.now(timezone.utc)
    entry = state.setdefault(key, {})
    failures = int(entry.get("consecutive_failures", 0)) + 1
    entry.update({
        "last_checked": now.isoformat(),
        "consecutive_failures": failures,
        "last_failure": now.isoformat(),
        "last_error": str(error)[:500],
        "status": "FAILING"
    })
    entry.pop("manual_retry_pending", None)
    entry.pop("manual_retry_note", None)
    message = str(error).lower()
    code = getattr(error, "code", None)

    # Rate-limited sources get progressively longer rests: 6h, 12h, then
    # 24h maximum. Never hammer an upstream service after a 429.
    if code == 429 or "429" in message or "too many requests" in message or "rate limit" in message:
        cooldown = min(RATE_LIMIT_COOLDOWN * (2 ** min(max(failures - 1, 0), 2)),
                       MAX_RATE_LIMIT_COOLDOWN)
        retry_after = _retry_after_deadline(error, now)
        deadline = max(now + cooldown, retry_after) if retry_after else now + cooldown
        entry["disabled_until"] = deadline.isoformat()
        entry["status"] = "QUARANTINED"
        entry["quarantine_reason"] = "RATE_LIMIT"
    elif code in (403, 404) or "http error 403" in message or "http error 404" in message:
        # Access denial and missing endpoints are not transient; probe at most daily.
        entry["disabled_until"] = (now + ACCESS_DENIED_COOLDOWN).isoformat()
        entry["status"] = "QUARANTINED"
        entry["quarantine_reason"] = "ACCESS_OR_ENDPOINT"
    elif failures >= FAILURE_THRESHOLD:
        # Other repeated failures back off 1h, 2h, 4h, then 6h maximum.
        hours = min(2 ** max(failures - FAILURE_THRESHOLD, 0), 6)
        entry["disabled_until"] = (now + timedelta(hours=hours)).isoformat()
        entry["status"] = "QUARANTINED"
        entry["quarantine_reason"] = "REPEATED_FAILURE"
    # Sources with a configured polling interval are never checked more often
    # than their interval, even after a successful response. On failure, preserve
    # the longer upstream cooldown / Retry-After deadline.
    interval = entry.get("poll_interval_hours")
    if interval:
        interval_deadline = now + timedelta(hours=float(interval))
        disabled = _parse(entry.get("disabled_until"))
        entry["next_check_at"] = max(interval_deadline, disabled).isoformat() if disabled else interval_deadline.isoformat()
    return entry

def record_success(state, key, item_count, now=None):
    now = now or datetime.now(timezone.utc)
    entry = state.setdefault(key, {})
    previous_success = _parse(entry.get("last_success"))
    recovering = entry.get("status") != "HEALTHY" or int(entry.get("consecutive_failures", 0)) > 0
    refresh_due = previous_success is None or now - previous_success >= timedelta(hours=24)
    entry["last_checked"] = now.isoformat()
    entry["last_item_count"] = int(item_count)
    if recovering or refresh_due:
        entry["last_success"] = now.isoformat()
    entry.update({
        "consecutive_failures": 0,
        "status": "HEALTHY",
        "disabled_until": None,
        "last_error": None
    })
    entry.pop("quarantine_reason", None)
    interval = entry.get("poll_interval_hours")
    if interval:
        entry["next_check_at"] = (now + timedelta(hours=float(interval))).isoformat()
    entry.pop("manual_retry_pending", None)
    entry.pop("manual_retry_note", None)
    return entry

def save_health(state, path=STATE_FILE):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)
