#!/usr/bin/env python3
"""Reliable WAW Telegram publisher.

A send is attempted once. Network timeouts are delivery-uncertain: blind retries
can duplicate a message because Telegram sendMessage has no client idempotency key.
Only an explicit HTTP 429 rejection is retried once.
"""
import hashlib
import html
import json
import os
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

NEWS_FILE = Path("docs/news.json")
STATE_FILE = Path("telegram_sent.json")
UNCERTAIN_FILE = Path("telegram_uncertain.json")
DISCARDED_FILE = Path("telegram_discarded.json")
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
DESTINATION_CHAT_ID = "@breaking911_911"  # WAW Telegram publication destination; never use the chat/community group.
CHAT_ID = DESTINATION_CHAT_ID  # Backward-compatible name used by the publisher tests.
ICONS = {"usa":"🇺🇸","worldwide":"🌎","rv":"🚐","wealth":"🏦","disclosure":"🔎","investigations":"📂"}

class DeliveryUncertain(RuntimeError):
    """The remote side may have accepted a send; automatic replay is unsafe."""


def load_json(path, default):
    try:
        with path.open(encoding="utf-8") as stream:
            return json.load(stream)
    except FileNotFoundError:
        return default

def atomic_write_json(path, value):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)

def parse_time(value):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
    except (AttributeError, TypeError, ValueError):
        return None

def validate_news(news):
    if not isinstance(news, dict) or not isinstance(news.get("sections"), list):
        raise ValueError("news.json must contain a sections array")
    for section in news["sections"]:
        if not isinstance(section, dict) or not isinstance(section.get("groups", []), list):
            raise ValueError("Each news section must contain a groups array")
    return news

def send_message(message, opener=None, sleeper=time.sleep):
    """Send once; retry only an explicit Telegram rate-limit rejection."""
    if not BOT_TOKEN:
        raise RuntimeError("Telegram bot token is not configured")
    opener = opener or urllib.request.urlopen
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    data = urllib.parse.urlencode({
        "chat_id": CHAT_ID, "text": message, "parse_mode": "HTML",
        "disable_web_page_preview": "false"
    }).encode("utf-8")
    for attempt in range(2):
        request = urllib.request.Request(url, data=data)
        try:
            with opener(request, timeout=30) as response:
                result = json.loads(response.read())
            if not result.get("ok"):
                raise RuntimeError("Telegram returned an unsuccessful response")
            return result.get("result", {}).get("message_id")
        except urllib.error.HTTPError as error:
            if error.code == 429 and attempt == 0:
                try:
                    payload = json.loads(error.read().decode("utf-8", "replace"))
                    delay = int(payload.get("parameters", {}).get("retry_after", 5))
                except (ValueError, TypeError, AttributeError):
                    delay = 5
                sleeper(min(max(delay, 1), 60))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, socket.timeout) as error:
            raise DeliveryUncertain(f"Telegram delivery is UNCERTAIN ({type(error).__name__}: {str(error)[:160]}); do not auto-retry this story") from error
    raise RuntimeError("Telegram rate limit persisted after one safe retry")

def build_stories(news):
    # Deliberately publish only ordinary section stories. The separate news["top5"]
    # roundup is for social-media drafts only and must never create Telegram duplicates.
    stories = []
    for section in news["sections"]:
        if section.get("enabled") is not True:
            continue
        section_id = section.get("id", "")
        category = section.get("name", "News")
        icon = ICONS.get(section_id, "📰")
        for group in section.get("groups", []):
            headline = str(group.get("headline", "")).strip()
            sources = group.get("sources", [])
            if not headline or not isinstance(sources, list) or not sources:
                continue
            link = str(sources[0].get("link", "")).strip()
            if not link:
                continue
            source_names = list(dict.fromkeys(
                str(source.get("name", "")).strip()
                for source in sources if source.get("name")
            ))
            key = hashlib.sha256(link.encode("utf-8")).hexdigest()
            stories.append({
                "key":key,"category":category,"icon":icon,"headline":headline,
                "source":", ".join(source_names[:3]),"link":link,
                "summary":str(group.get("summary", "")),"sources":sources[:4]
            })
    return stories

def render_message(story):
    source_links = "\n".join(
        f"🔗 <a href=\"{html.escape(str(source.get('link', '')), quote=True)}\">"
        f"{html.escape(str(source.get('name', 'Source')))}</a>"
        for source in story["sources"][:4] if source.get("link")
    )
    return (
        f"{story['icon']} <b>{html.escape(story['category'].upper())}</b>\n"
        f"━━━━━━━━━━━━━━\n\n"
        f"<b>{html.escape(story['headline'])}</b>\n\n"
        f"{html.escape(story['summary'][:850])}\n\n"
        f"📰 Source: {html.escape(story['source'])}\n"
        f"{source_links}\n\n<i>Wide Awake Wire</i>"
    )

def record_uncertain(uncertain, story, error):
    uncertain[story["key"]] = {
        "headline": story["headline"], "link": story["link"],
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "status": "UNCERTAIN", "reason": str(error)[:240]
    }
    atomic_write_json(UNCERTAIN_FILE, uncertain)


def main():
    if not BOT_TOKEN:
        print("Telegram publishing skipped: bot token secret is not configured.")
        return 0
    news = validate_news(load_json(NEWS_FILE, {}))
    sent = load_json(STATE_FILE, None)
    first_run = sent is None
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=30)
    if isinstance(sent, list):
        sent = {key: now.isoformat() for key in sent}
    elif not isinstance(sent, dict):
        sent = {}
    sent = {key:stamp for key,stamp in sent.items() if parse_time(stamp) and parse_time(stamp) >= cutoff}
    stories = build_stories(news)
    if first_run:
        atomic_write_json(STATE_FILE, {story["key"]:now.isoformat() for story in stories})
        print("Initial baseline saved.")
        return 0
    uncertain = load_json(UNCERTAIN_FILE, {})
    discarded = load_json(DISCARDED_FILE, {})
    if not isinstance(discarded, dict):
        raise ValueError("telegram_discarded.json must contain an object")
    if not isinstance(uncertain, dict):
        raise ValueError("telegram_uncertain.json must contain an object")
    sent_keys = set(sent)
    uncertain_keys = set(uncertain)
    discarded_keys = set(discarded)
    new_stories = [story for story in stories if story["key"] not in sent_keys and story["key"] not in uncertain_keys and story["key"] not in discarded_keys]
    if uncertain_keys:
        print(f"Telegram has {len(uncertain_keys)} unresolved delivery outcome(s); these stories are held to prevent duplicates.")
    failed = []
    delivered = 0
    for story in reversed(new_stories):
        try:
            message_id = send_message(render_message(story))
        except DeliveryUncertain as error:
            record_uncertain(uncertain, story, error)
            print("Telegram delivery UNCERTAIN; story held from automatic resend:", story["headline"], "| transport detail:", str(error)[:240])
            failed.append(story["headline"])
            break
        except Exception as error:
            print("Telegram delivery rejected or failed:", story["headline"], str(error)[:180])
            failed.append(story["headline"])
            break
        sent[story["key"]] = datetime.now(timezone.utc).isoformat()
        atomic_write_json(STATE_FILE, sent)
        delivered += 1
        print("Published:", story["headline"], "message_id:", message_id)
    print(f"Published {delivered} of {len(new_stories)} new stories.")
    if failed:
        raise RuntimeError("Telegram delivery failed or is uncertain for: " + "; ".join(failed[:5]))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
