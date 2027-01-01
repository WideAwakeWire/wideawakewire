"""Dedicated fast watcher for the user's own WAW Telegram intake channel.

Every website post from @wideawakewire must be assigned by an explicit desk
label: a label-only Telegram message immediately before the story, or a label
at the start of the story itself. It never publishes to Telegram.
"""
import json
import os
import tempfile
from datetime import datetime, timedelta, timezone

import fetch_news
from source_health import load_health, record_failure, record_success, save_health

CHANNEL = "wideawakewire"
DESKS = ("usa", "world", "rv", "disclosure")


def _desk_config(cfg, section_id):
    section = next((s for s in cfg["sections"] if s["id"] == section_id), None)
    if not section:
        raise RuntimeError(f"Missing WAW section configuration: {section_id}")
    channel = next((c for c in section.get("telegram", [])
                    if (c if isinstance(c, str) else c.get("name")) == CHANNEL), None)
    if channel is None:
        raise RuntimeError(f"Missing @{CHANNEL} Telegram intake for {section_id}")
    return section, ({"name": channel} if isinstance(channel, str) else channel)


def merge_section_groups(existing, incoming, source_name="Telegram: wideawakewire"):
    """Replace only this channel's prior cards; retain all other source cards."""
    retained = []
    for old in existing:
        sources = [s for s in old.get("sources", []) if s.get("name") != source_name]
        if not sources:
            continue
        story = dict(old)
        story["sources"] = sources
        story["summary"] = next((s.get("summary", "") for s in sources if s.get("summary")), "")
        story["image"] = next((s.get("image", "") for s in sources if s.get("image")), "")
        story["bullets"] = next((s.get("bullets", []) for s in sources if s.get("bullets")), [])
        story["tg"] = next((s.get("tg", "") for s in sources if s.get("tg")), "")
        retained.append(story)

    seen = {s.get("link") for story in retained for s in story.get("sources", []) if s.get("link")}
    for story in incoming:
        story = dict(story)
        sources = [s for s in story.get("sources", [])
                   if s.get("name") != source_name or s.get("link") not in seen]
        links = [s.get("link") for s in sources if s.get("name") == source_name]
        if not links:
            continue
        story["sources"] = sources
        story["summary"] = next((s.get("summary", "") for s in sources if s.get("summary")), "")
        story["image"] = next((s.get("image", "") for s in sources if s.get("image")), "")
        story["bullets"] = next((s.get("bullets", []) for s in sources if s.get("bullets")), [])
        story["tg"] = next((s.get("tg", "") for s in sources if s.get("tg")), "")
        retained.append(story)
        seen.update(link for link in links if link)

    return sorted(retained, key=lambda g: g.get("latest", g.get("time", "")), reverse=True)[:fetch_news.MAX_GROUPS]



GENERIC_MEDIA_TITLES = {"video or audio post", "media post", "video post", "audio post"}


def validate_media_card_separation(groups):
    """Fail the watcher if distinct generic Telegram media posts share one card."""
    counts = {}
    for group in groups:
        media_links = []
        for source in group.get("sources", []):
            title = (source.get("title") or "").strip().lower()
            link = source.get("link", "")
            if title in GENERIC_MEDIA_TITLES and link.startswith("https://t.me/wideawakewire/"):
                media_links.append(link)
                counts[link] = counts.get(link, 0) + 1
        if len(set(media_links)) > 1:
            raise RuntimeError("QA: distinct generic Telegram media posts were merged into one card: " + ", ".join(sorted(set(media_links))))
    duplicates = [link for link, count in counts.items() if count != 1]
    if duplicates:
        raise RuntimeError("QA: Telegram media post does not map to exactly one card: " + ", ".join(sorted(duplicates)))
    return len(counts)

def atomic_json(path, data):
    directory = os.path.dirname(path) or "."
    os.makedirs(directory, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".waw-telegram-", suffix=".tmp", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False)
            handle.write("\n")
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main():
    cfg = json.load(open("feeds.json", encoding="utf-8"))
    news_path = "docs/news.json"
    news = json.load(open(news_path, encoding="utf-8"))
    now = datetime.now(timezone.utc)
    fetch_news.BIG = cfg.get("settings", {}).get("big_news_min_mainstream", 3)
    health = load_health()
    changed = False
    successes = 0
    failures = []

    for section_id in DESKS:
        section_cfg, channel_cfg = _desk_config(cfg, section_id)
        key = f"{section_id}/{CHANNEL}"
        keep = timedelta(hours=section_cfg.get("keep_hours", 36))
        topics = section_cfg.get("topics", [])
        try:
            posts = fetch_news.read_telegram(
                CHANNEL,
                channel_cfg.get("label", "Wide Awake Wire Telegram"),
                channel_cfg.get("pages", 30),
                topics,
                now - keep,
                required_labels=channel_cfg.get("required_labels"),
                include_authored=channel_cfg.get("include_authored", True),
                section_id=section_id,
            )
            fresh = [p for p in posts if p.get("time") and now - keep < p["time"] <= now + timedelta(minutes=5)]
            incoming = fetch_news.group(fresh)
            media_cards = validate_media_card_separation(incoming)
            print(f\"QA PASS {section_id}: {media_cards} generic media posts each have their own card\")
            target = next((s for s in news["sections"] if s["id"] == section_id), None)
            if target is None:
                raise RuntimeError(f"Missing generated news section: {section_id}")
            merged = merge_section_groups(target.get("groups", []), incoming)
            if merged != target.get("groups", []):
                target["groups"] = merged
                changed = True
            record_success(health, key, len(fresh), now)
            successes += 1
            print(f"OK {section_id}: scanned {len(posts)} posts; {len(fresh)} in retention window; {len(incoming)} cards")
        except Exception as error:
            entry = record_failure(health, key, error, now)
            failures.append(section_id)
            print(f"ERROR {section_id}: {error} (consecutive={entry['consecutive_failures']}, status={entry['status']})")

    if changed:
        news["updated"] = now.isoformat()
        news["top5"] = fetch_news.build_top5(news["sections"])
        atomic_json(news_path, news)
        print("UPDATED docs/news.json from @wideawakewire")
    else:
        print("No new or changed WAW Telegram stories; website data left untouched.")

    if changed or failures:
        save_health(health)

    if failures and successes == 0:
        raise SystemExit("All four WAW Telegram desk checks failed.")
    if failures:
        raise SystemExit("Partial Telegram watcher failure: " + ", ".join(failures))


if __name__ == "__main__":
    main()
