import json
import os
import urllib.request
import urllib.parse
import hashlib

NEWS_FILE = "docs/news.json"
STATE_FILE = "telegram_sent.json"

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def send_message(text):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    data = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": text,
        "disable_web_page_preview": "false"
    }).encode()

    request = urllib.request.Request(url, data=data)

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read())

    if not result.get("ok"):
        raise RuntimeError("Telegram rejected the message")


def main():
    news = load_json(NEWS_FILE, {})
    sent = load_json(STATE_FILE, None)

    stories = []

    for section in news.get("sections", []):
        if not section.get("enabled", True):
            continue

        category = section.get("name", "News")

        for group in section.get("groups", []):
            headline = group.get("headline", "").strip()
            sources = group.get("sources", [])

            if not headline or not sources:
                continue

            link = sources[0].get("link", "")
            source_names = list(dict.fromkeys(
                s.get("name", "") for s in sources if s.get("name")
            ))

            if not link:
                continue

            key = hashlib.sha256(
                link.encode("utf-8")
            ).hexdigest()

            stories.append({
                "key": key,
                "headline": headline,
                "category": category,
                "source": ", ".join(source_names[:3]),
                "link": link
            })

    # First run: establish a baseline without flooding the channel.
    if sent is None:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(
                [story["key"] for story in stories],
                f,
                indent=2
            )
        print("Initial baseline saved. No old stories published.")
        return

    sent = set(sent)
    new_stories = [
        story for story in stories
        if story["key"] not in sent
    ]

    for story in reversed(new_stories):
        message = (
            f"🔴 {story['category']}\n\n"
            f"{story['headline']}\n\n"
            f"Source: {story['source']}\n"
            f"Read more: {story['link']}"
        )

        send_message(message)
        sent.add(story["key"])
        print("Published:", story["headline"])

    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(sent), f, indent=2)

    print(f"Published {len(new_stories)} new stories.")


if __name__ == "__main__":
    main()
