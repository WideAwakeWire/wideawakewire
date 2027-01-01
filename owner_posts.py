"""Owner's own Telegram posts: a first word of RV or Disclosure picks the section."""
import html, re

CHANNEL = "breaking911_911"
LABEL = re.compile(r"^\s*#?(rv|disclosures?)\b[\s:.,\-–—]*", re.I)


def _section(word):
    return "rv" if word.lower() == "rv" else "disclosure"


def parse_page(fn, page):
    """Return (section, item) pairs for posts the owner labelled."""
    found, note = [], None
    for block in page.split("tgme_widget_message_wrap")[1:]:
        post = re.search(r'data-post="([^"]+)"', block)
        when = re.search(r'<time[^>]*datetime="([^"]+)"', block)
        if not (post and when):
            continue
        number, dt = int(post.group(1).split("/")[-1]), fn.to_dt(when.group(1))
        msg = re.search(r'tgme_widget_message_text[^>]*>(.*?)</div>', block, re.S)
        text = fn.clean(msg.group(1)) if msg else ""
        forwarded = "tgme_widget_message_forwarded_from" in block
        label = None if forwarded else LABEL.match(text)
        links = [html.unescape(u) for u in re.findall(r'href="(https?://[^"]+)"', block)]
        links = [u for u in links if not re.match(r"https?://t\.me/", u)]
        # A short note sent together with a forward labels the post right after it.
        noted = (note and forwarded and number == note[1] + 1 and dt and note[2]
                 and abs((dt - note[2]).total_seconds()) <= 120)
        if label:
            section, body = _section(label.group(1)), text[label.end():]
            if not links and len(body) < 80:
                note = (section, number, dt)
                continue
        elif noted:
            section, body = note[0], text
        else:
            note = None
            continue
        note = None
        link = next((u for u in links if fn.embed_for(u)), links[0] if links else "")
        link = link or "https://t.me/" + post.group(1)
        desc = re.search(r'link_preview_description[^>]*>(.*?)</div>', block, re.S)
        body = re.sub(r"https?://\S+", " ", body).strip()
        head = re.search(r'link_preview_title[^>]*>(.*?)</div>', block, re.S)
        body = body or (fn.clean(head.group(1)) if head else "") or (fn.clean(desc.group(1)) if desc else "")
        # Never show the sorting word: describe the post instead.
        origin = re.search(r'tgme_widget_message_forwarded_from_name[^>]*>(.*?)</(?:a|span)>', block, re.S)
        if not body:
            site = re.match(r"https?://(?:www\.)?([^/]+)", link)
            body = ("Post from " + fn.clean(origin.group(1)) if origin
                    else "Video post" if "video" in block and "tgme_widget_message_video" in block
                    else "Link from " + site.group(1) if site and site.group(1) != "t.me"
                    else "Shared post")
        media = fn.embed_for(link)
        if not media and any(k in block for k in fn.TG_MEDIA):
            media = {"type": "tg", "post": post.group(1)}
        found.append((section, {
            "title": body[:160], "source": "Telegram: " + CHANNEL,
            "link": link, "time": dt, "kind": "alt", "summary": fn.lines(body, 2, 240),
            "image": fn.find_image(block), "media": media, "tg": "https://t.me/" + post.group(1),
            "key": "link:" + link}))
    return found


def install(fn):
    """Add the owner's labelled posts to the site's Telegram reader."""
    if not hasattr(fn, "read_telegram") or getattr(fn, "_owner_posts", False):
        return
    original = fn.read_telegram

    def read_telegram(chan, label, pages, topics, cutoff, route_unmatched=False, required_labels=None, include_authored=False, section_id=None):
        items = original(chan, label, pages, topics, cutoff, route_unmatched, required_labels, include_authored, section_id=section_id)
        if chan.lower() != CHANNEL or include_authored:
            return items
        try:
            mine = parse_page(fn, fn.get(f"https://t.me/s/{chan}"))
        except Exception as error:
            print("owner posts skipped:", error)
            return items
        wanted = "disclosure" if required_labels else "rv"
        claimed = {item["tg"] for _, item in mine}
        return [i for i in items if i.get("tg") not in claimed] + [i for s, i in mine if s == wanted]

    fn.read_telegram = read_telegram
    fn._owner_posts = True
