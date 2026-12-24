import json
import os
import urllib.request
import urllib.parse
import hashlib
import html
from datetime import datetime, timezone, timedelta

NEWS_FILE = "docs/news.json"
STATE_FILE = "telegram_sent.json"

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")

ICONS = {
    "usa": "🇺🇸",
    "worldwide": "🌎",
    "rv": "🚐",
    "wealth": "🏦",
    "disclosure": "🔎",
    "investigations": "📂"
}


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def send_message(message):
    import time
from datetime import datetime, timezone, timedelta

def _parse_time(value):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
    except (AttributeError, TypeError, ValueError):
        return None
    import socket

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    data = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": "false"
    }).encode()

    for attempt in range(5):
        try:
            request = urllib.request.Request(url, data=data)

            with urllib.request.urlopen(request, timeout=90) as response:
                result = json.loads(response.read())

            if not result.get("ok"):
                raise RuntimeError(str(result))

            print("Telegram message delivered.")
            return

        except (urllib.error.URLError, TimeoutError, socket.timeout) as error:
            print(f"Connection attempt {attempt + 1}: {error}")

            if attempt == 4:
                raise

            time.sleep(10 * (attempt + 1))


def main():
    if not BOT_TOKEN or not CHAT_ID:
        print("Telegram publishing skipped: bot token or chat ID secret is not configured.")
        return

    news = load_json(NEWS_FILE, {})
    sent = load_json(STATE_FILE, None)
    first_run = sent is None
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=30)
    if isinstance(sent, list):
        sent = {key: now.isoformat() for key in sent}
    elif not isinstance(sent, dict):
        sent = {}
    sent = {key: stamp for key, stamp in sent.items()
            if _parse_time(stamp) and _parse_time(stamp) >= cutoff}

    stories = []

    for section in news.get("sections", []):

        if section.get("enabled") is not True:
            continue

        section_id = section.get("id", "")
        category = section.get("name", "News")
        icon = ICONS.get(section_id, "📰")

        for group in section.get("groups", []):

            headline = group.get("headline", "").strip()
            sources = group.get("sources", [])

            if not headline or not sources:
                continue

            link = sources[0].get("link", "")

            if not link:
                continue

            source_names = list(dict.fromkeys(
                s.get("name", "")
                for s in sources if s.get("name")
            ))

            key = hashlib.sha256(
                link.encode("utf-8")
            ).hexdigest()

            stories.append({
                "key": key,
                "category": category,
                "icon": icon,
                "headline": headline,
                "source": ", ".join(source_names[:3]),
                "link": link,
                "summary": group.get("summary", ""),
                "sources": sources[:4]
            })

    if first_run:
        sent = {story["key"]: now.isoformat() for story in stories}
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(sent, f, indent=2)
        print("Initial baseline saved.")
        return

    sent_keys = set(sent)

    new_stories = [
        s for s in stories if s["key"] not in sent_keys
    ]

    failed = []

    for story in reversed(new_stories):

        message = (
            f"{story['icon']} <b>{html.escape(story['category'].upper())}</b>\n"
            f"━━━━━━━━━━━━━━\n\n"
            f"<b>{html.escape(story['headline'])}</b>\n\n"
            f"{html.escape(story.get('summary', '')[:850])}\n\n"
            f"📰 Source: {html.escape(story['source'])}\n"
            + "\n".join(
                f"🔗 <a href=\"{html.escape(s.get('link', ''), quote=True)}\">{html.escape(s.get('name', 'Source'))}</a>"
                for s in story.get('sources', [])[:4] if s.get('link')
            )
            + f"\n\n<i>Wide Awake Wire</i>"
        )

        try:
            send_message(message)
        except Exception as error:
            print("Telegram delivery failed:", story["headline"], str(error)[:180])
            failed.append(story["headline"])
            continue
        sent[story["key"]] = datetime.now(timezone.utc).isoformat()
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(sent, f, indent=2)

        print("Published:", story["headline"])

    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(sent, f, indent=2)

    print(f"Published {len(new_stories) - len(failed)} of {len(new_stories)} new stories.")
    if failed:
        raise RuntimeError(f"Telegram delivery failed for {len(failed)} story/stories: " + "; ".join(failed[:5]))


if __name__ == "__main__":
    main()
