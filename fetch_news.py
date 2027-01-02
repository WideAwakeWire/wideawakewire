#!/usr/bin/env python3
"""Reads feeds.json, collects headlines, groups matching stories, writes docs/news.json.
Needs nothing installed. Stores only headline + source + time + link (no copied articles)."""
import json, re, html, os, shutil, subprocess, urllib.request, urllib.parse, concurrent.futures, hashlib
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET
from source_health import load_health, should_skip, record_success, record_failure, save_health

KEEP = timedelta(hours=36)
MAX_GROUPS = 150
BIG = 3
UA = {"User-Agent": "Mozilla/5.0 (compatible; WideAwakeWireBot/1.0)"}
_TELEGRAM_PAGE_CACHE = {}
STOP = set("the and for with from after over says amid into new has have will that this its are was not but".split())

def get(url, browser=False):
    # The WAW channel is scanned by more than one desk. Reuse identical public
    # Telegram preview pages within this run instead of downloading the same
    # 30-page history twice; the cache is process-local and resets each run.
    cacheable = url.startswith("https://t.me/s/")
    if cacheable and url in _TELEGRAM_PAGE_CACHE:
        return _TELEGRAM_PAGE_CACHE[url]
    h = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"} if browser else UA
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=20) as r:
        body = r.read().decode("utf-8", "replace")
    if cacheable:
        _TELEGRAM_PAGE_CACHE[url] = body
    return body

def clean(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t or ""))).strip()

def lines(text, n=3, cap=300):
    """First n sentences of a text, shortened. Used for the 2-3 line highlights."""
    parts = [x for x in re.split(r"(?<=[.!?])\s+", text.strip()) if x]
    out = " ".join(parts[:n]).strip()
    return out if len(out) <= cap else out[:cap].rsplit(" ", 1)[0] + "…"

def safe_summary(text):
    """Return readable preview text or disclose when the publisher exposes no description."""
    summary = lines(clean(text), 2, 240)
    return summary or ("The public preview provides a title but no written description. "
                       "Open the original source to review it; WAW has not inferred its contents.")


def find_image(block):
    """Telegram puts photos, video thumbnails and link-preview pictures in a CSS background-image.
    Small emoji pictures inside the text are skipped."""
    for u in re.findall(r"background-image:url\('([^']+)'\)", block):
        u = html.unescape(u)
        if "emoji" in u: continue
        return "https:" + u if u.startswith("//") else u
    return ""

def x_status_preview(url):
    """Resolve public X text and media metadata; fail closed when unavailable."""
    match = re.search(r"(?:x|twitter)\.com/([^/?]+)/status/(\d+)", url, re.I)
    if not match: return {}
    handle, status_id = match.group(1), match.group(2)
    endpoint = "https://cdn.syndication.twimg.com/tweet-result?id=" + status_id + "&lang=en"
    try:
        request = urllib.request.Request(endpoint, headers=UA)
        with urllib.request.urlopen(request, timeout=10) as response:
            data = json.loads(response.read().decode("utf-8", "replace"))
        user = data.get("user") or {}
        images = []
        for media in data.get("mediaDetails") or []:
            image = media.get("media_url_https") or media.get("media_url") or media.get("poster")
            if image and image not in images: images.append(image)
        return {"text": clean(data.get("text") or ""), "author": user.get("screen_name") or handle,
                "image": images[0] if images else ""}
    except Exception as error:
        print("X preview unavailable:", status_id, type(error).__name__)
        return {}


def find_media(block):
    """Telegram shows small videos and voice/audio clips with a direct file address."""
    # Never extract or re-host publisher media files.
    return None

def embed_for(link):
    """Rumble and X posts can be played in the page through their own embed players."""
    m = re.search(r"rumble\.com/(?:shorts/)?(v[a-z0-9]+)(?:-|[/?#]|$)", link)
    if m: return {"type": "rumble", "id": m.group(1)}
    m = re.search(r"\.(mp4|webm|m4v)(?:[?#]|$)", link, re.I)
    m = re.search(r"\.(mp3|m4a|aac|ogg|opus|wav)(?:[?#]|$)", link, re.I)
    m = re.search(r"tiktok\.com/@[\w.]+/video/(\d+)", link)
    if m: return {"type": "tiktok", "id": m.group(1)}
    m = re.search(r"bitchute\.com/video/([\w-]+)", link)
    if m: return {"type": "bitchute", "id": m.group(1)}
    m = re.search(r"brighteon\.com/(?:embed/)?([0-9a-f]{8}-[0-9a-f-]{27})", link)
    if m: return {"type": "brighteon", "id": m.group(1)}
    m = re.search(r"(?:youtube\.com/(?:watch\?v=|shorts/|embed/)|youtu\.be/)([\w-]{11})", link)
    if m: return {"type": "yt", "id": m.group(1)}
    if re.search(r"//(?:www\.)?(?:x|twitter)\.com/[^/]+/status/\d+", link): return {"type": "x", "url": link}
    return None

def to_dt(s):
    if not s: return None
    try: d = parsedate_to_datetime(s)
    except Exception:
        try: d = datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
        except Exception: return None
    if d.tzinfo is None: d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc)

def read_feed(name, url, kind="alt", details=False, fetch_audio=False, channel=None):
    out = []
    for it in ET.fromstring(get(url)).iter():
        if it.tag.split("}")[-1] not in ("item", "entry"): continue
        f = {c.tag.split("}")[-1]: c for c in it}
        def txt(*keys):
            for k in keys:
                if k in f and (f[k].text or "").strip(): return f[k].text.strip()
            return ""
        title = clean(txt("title")).removesuffix(" - " + name)
        link = (f["link"].get("href") or f["link"].text or "").strip() if "link" in f else ""
        when = to_dt(txt("pubDate", "published", "updated", "date"))
        if title and link and when:
            item = {"title": title, "source": name, "link": link, "time": when, "kind": kind}
            if details:
                raw = " ".join((f[k].text or "") for k in ("description", "summary", "encoded", "content") if k in f)
                item["summary"] = lines(clean(raw), 2, 240)  # Short source description; never copy full article text.
                img = next((f[k].get("url") for k in ("enclosure", "content", "thumbnail") if k in f and f[k].get("url")), "")
                m = re.search(r'<img[^>]+src="([^"]+)"', raw)
                item["image"] = img or (html.unescape(m.group(1)) if m else "")
            if channel: item["tg"] = channel
            out.append(item)
    if fetch_audio:                                # open the newest posts and pick up the audio file
        for it in sorted(out, key=lambda x: x["time"], reverse=True)[:3]:
            try:
                m = re.search(r"https?://[^\"'\s<>]+?\.mp3", get(it["link"]))
                if m: it["media"] = {"type": "audio", "src": html.unescape(m.group(0))}
            except Exception as e:
                print("  no audio for", it["link"], e)
    return out

def discover_feed(site):
    """Find a site's RSS address from its home page (or common paths) when we don't know it."""
    base = site if site.startswith("http") else "https://" + site
    try:
        for tag in re.findall(r"<link[^>]+>", get(base), re.I):
            if re.search(r'type=["\']application/(?:rss|atom)\+xml', tag, re.I):
                h = re.search(r'href=["\']([^"\']+)', tag)
                if h: return urllib.parse.urljoin(base, html.unescape(h.group(1)))
    except Exception: pass
    for path in ("/feed/", "/feed", "/rss.xml", "/rss", "/feed.xml"):
        try:
            u = urllib.parse.urljoin(base, path); ET.fromstring(get(u)); return u
        except Exception: continue
    raise RuntimeError("no feed found for " + site)

def feed_job(f):
    def go(url):
        items = read_feed(f["name"], url, f.get("kind", "alt"), f.get("details", True), f.get("fetch_audio", False), f.get("channel"))
        if f.get("title_match"):
            items = [i for i in items if any(k.lower() in i["title"].lower() for k in f["title_match"])]
        if f.get("always_disclosure"):
            for item in items:
                item["explicit_section_label"] = True
        return items
    if f.get("url"):
        try:
            return go(f["url"])
        except Exception as feed_error:
            if not f.get("site"):
                raise RuntimeError(f"configured feed {f['url']} failed: {type(feed_error).__name__}: {feed_error}") from feed_error
            try:
                discovered = discover_feed(f["site"])
                return go(discovered)
            except Exception as fallback_error:
                raise RuntimeError(
                    f"configured feed {f['url']} failed ({type(feed_error).__name__}: {feed_error}); "
                    f"site fallback {f['site']} also failed ({type(fallback_error).__name__}: {fallback_error})"
                ) from fallback_error
    try:
        discovered = discover_feed(f["site"])
        return go(discovered)
    except Exception as fallback_error:
        raise RuntimeError(f"site feed discovery failed for {f['site']}: {type(fallback_error).__name__}: {fallback_error}") from fallback_error

def norm(t):
    return html.unescape(t).lower().replace("\u2019", "'").replace("\u2018", "'")

MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july",
          "august", "september", "october", "november", "december"], 1)}

def pretty_day(d):
    suf = "th" if 11 <= d.day % 100 <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(d.day % 10, "th")
    return d.strftime("%A %B ") + str(d.day) + suf

def call_date(text, when):
    """Which Tuesday/Thursday call a post is about: the date written in it, else the latest call before it."""
    m = re.search(r"\b(%s)\s+(\d{1,2})" % "|".join(MONTHS), text, re.I)
    if m:
        try:
            d = datetime(when.year, MONTHS[m.group(1).lower()], int(m.group(2))).date()
            return d if (d - when.date()).days < 200 else d.replace(year=d.year - 1)
        except ValueError: pass
    d = (when - timedelta(hours=12)).date()          # calls end late evening US time, recaps come hours later
    for _ in range(7):
        if d.weekday() in (1, 3): return d           # Tuesday or Thursday
        d -= timedelta(days=1)
    return d

def pick_topic(hay, topics, text=None):
    """First topic that fits a post: its words, or accounts (X / TikTok) with RV keywords, or RV keywords alone."""
    text = text if text is not None else hay
    kwhit = lambda kw: any(re.search(r"\b%s\b" % re.escape(norm(k)), text) for k in kw)
    for t in topics:
        if any(norm(x) in text for x in t.get("match", [])): return t
        accts, kw = t.get("accounts"), t.get("keywords")
        if accts:
            if any(re.search(r"(?:(?:x|twitter)\.com/%s/status|tiktok\.com/@%s/video)" % ((re.escape(a.lower()),) * 2), hay) for a in accts):
                if not kw or kwhit(kw): return t
        elif kw and not t.get("match") and kwhit(kw): return t
    return None

TG_MEDIA = ("tgme_widget_message_document", "tgme_widget_message_voice", "tgme_widget_message_video",
            "tgme_widget_message_roundvideo", "tgme_widget_message_audio")

def build_item(topic, body, hay, when, source, link, image, media, tg):
    body = re.sub(r"@\w+", " ", body); body = re.sub(r"https?://\S+", " ", body)
    body = re.sub(r"\s+", " ", body).strip()
    sents = [x for x in re.split(r"(?<=[.!?])\s+", body) if x]
    title = (sents[0] if sents else "")[:160].strip()
    summary = lines(" ".join(sents[1:]) if len(sents) > 1 else body, 2, 240)
    # Regression guard: social previews may expose only a permalink, not post text.
    # Never publish a bare URL, generic placeholder, or empty description as a headline.
    # Public social previews sometimes expose the post link but not its text.
    if not title or re.fullmatch(r"https?://\S+", title, re.I) or title.lower() in {"new post", "video or audio post"}:
        title = f"{topic.get('title', topic.get('name', 'RV'))}: source update"
        summary = ("The public preview did not contain readable post text. Open the original source to review it; "
                   "no claim is inferred from the link alone.")
    elif not summary or summary.lower() == title.lower():
        summary = "The public preview contains a single short statement. Open the original source for its full wording and context."
    item = {"title": title, "source": source, "link": link, "time": when, "kind": "alt",
            "summary": summary, "image": image, "media": media, "tg": tg}
    if topic.get("per_call"):                          # one card per call, whoever posted it
        d = call_date(body, when)
        item["title"] = f"{topic.get('title', topic['name'])}: {pretty_day(d)}"
        item["summary"] = ("Audio recap from Storm's Happy Hour, posted after the call." if "storm's happy hour" in hay
                           else lines(body, 6, 600))
        item["key"] = f"call:{topic['name']}:{d}"; item["call_date"] = d
    else:
        pre = topic.get("prefix", "")
        if pre and pre.strip(" :").lower() not in title[:30].lower(): item["title"] = (pre + title)[:160]
        if re.search(r"(?:x|twitter|rumble|tiktok)\.com", link): item["key"] = "link:" + link.split("?")[0]
    return item

def read_bruce_archive(url, cutoff):
    """Read the official Big Call Universe replay archive and index recent original replay links."""
    page = get(url, browser=True)
    out = []
    for m in re.finditer(r'<a\b[^>]*href=["\']([^"\']*fccdl\.in[^"\']*)["\'][^>]*>(.*?)</a>', page, re.I | re.S):
        before = clean(page[max(0, m.start() - 220):m.start()])
        context = before[-100:] + " " + clean(m.group(2))
        d = re.search(r'\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(\d{1,2})\s+(20\d{2})\s+Replay\b', context, re.I)
        if not d:
            continue
        try:
            call_day = datetime.strptime(d.group(1)[:3] + " " + d.group(2) + " " + d.group(3), "%b %d %Y")
            when = datetime(call_day.year, call_day.month, call_day.day, 21, 0,
                            tzinfo=timezone(timedelta(hours=-5))).astimezone(timezone.utc)
        except ValueError:
            continue
        if when < cutoff:
            continue
        link = urllib.parse.urljoin(url, html.unescape(m.group(1)))
        out.append({"title": "Bruce's Big Call Replay — " + pretty_day(when),
                    "source": "Big Call Universe — official replay archive",
                    "link": link, "time": when, "kind": "alt",
                    "summary": "Original replay link listed in Bruce's official Call Archive. See the WAW call summary for attributed RV-related claims and verification status.",
                    "media": embed_for(link), "image": "", "tg": ""})
    return out

def read_telegram(chan, label, pages, topics, cutoff, route_unmatched=False, required_labels=None, include_authored=False, section_id=None):
    """Read configured Telegram sources. Every WAW intake post requires its
    section label, either at the start of the post or as the immediately
    preceding label-only Telegram message. WAW distribution copies are excluded.
    """
    out, url = [], f"https://t.me/s/{chan}"
    mine = chan.lower() in {"breaking911_911", "breaking911911", "wideawakewire"}
    mark = (r"^[\W_]*(?:" + "|".join(re.escape(x) for x in required_labels) + r")\b[\s:：.,!！\-–—]*") if required_labels else ""
    notes = {}   # post number -> time of a note that holds only the sorting word
    if mine and required_labels and include_authored:
        # Scan the same history window as the intake pass. A label-only post
        # can be several Telegram preview pages behind the newest messages;
        # collecting notes from page one alone silently drops those forwards.
        note_url = url
        for _ in range(max(1, pages)):
            note_ids, note_oldest = [], None
            for b in get(note_url).split("tgme_widget_message_wrap")[1:]:
                n = re.search(r'data-post="[^"]+/(\d+)"', b)
                w = re.search(r'<time[^>]*datetime="([^"]+)"', b)
                m = re.search(r'tgme_widget_message_text[^>]*>(.*?)</div>', b, re.S)
                if not (n and w):
                    continue
                note_ids.append(int(n.group(1)))
                note_dt = to_dt(w.group(1))
                note_oldest = note_dt if note_oldest is None or (note_dt and note_dt < note_oldest) else note_oldest
                t = clean(m.group(1)) if m else ""
                if re.match(mark, t, re.I) and not re.sub(mark, "", t, flags=re.I).strip():
                    notes[int(n.group(1))] = note_dt
            if not note_ids or (cutoff and note_oldest and note_oldest < cutoff):
                break
            note_url = f"https://t.me/s/{chan}?before={min(note_ids)}"
    for _ in range(max(1, pages)):
        ids, oldest = [], None
        for block in get(url).split("tgme_widget_message_wrap")[1:]:
            post = re.search(r'data-post="([^"]+)"', block)
            when = re.search(r'<time[^>]*datetime="([^"]+)"', block)
            if not (post and when): continue
            ids.append(int(post.group(1).split("/")[-1])); dt = to_dt(when.group(1))
            oldest = dt if oldest is None or (dt and dt < oldest) else oldest
            msg = re.search(r'tgme_widget_message_text[^>]*>(.*?)</div>', block, re.S)
            tg = "https://t.me/" + post.group(1)
            # Never re-read the site's own automatic posts (they would loop).
            if mine and "━━━" in block and "Wide Awake Wire</i>" in block:
                continue
            # The WAW channel is both a destination and a manual intake point.
            # Only explicitly labelled manual intake posts are eligible.
            # Agent-authored WAW distribution copies are excluded by the
            # signature check above; unlabelled posts are not imported.
            forwarded = bool(re.search(r"tgme_widget_message_forwarded_from", block))
            # A manual desk label is the authority for intake. Telegram's public
            # preview does not consistently expose forwarded_from metadata for
            # every forwarded/copied post, so do not require that HTML marker.
            # Accept a label at the start of the message or a label-only post
            # immediately before it. No elapsed-time limit: adjacency is the rule.
            manual_label = bool(required_labels and msg and re.match(mark, clean(msg.group(1)), re.I))
            number = int(post.group(1).split("/")[-1])
            adjacent_label = bool(required_labels and number - 1 in notes)
            if mine and chan.lower() == "wideawakewire" and not (manual_label or adjacent_label):
                continue
            if not topics or required_labels:            # plain channel or explicitly labeled intake: include text, video and audio posts
                body = clean(msg.group(1)) if msg else ""
                pv = re.search(r'tgme_widget_message_link_preview[^>]*href="([^"]+)"', block)
                purl = html.unescape(pv.group(1)) if pv else ""
                playable = next((html.unescape(h) for h in re.findall(r'href="(https?://[^"]+)"', block)
                                 if embed_for(html.unescape(h))), "")
                media = find_media(block)
                if not media and any(k in block for k in TG_MEDIA):
                    media = {"type": "tg", "post": post.group(1)}
                if not media and (playable or purl):
                    media = embed_for(playable or purl)
                if required_labels:
                    # Sort only by the word typed at the start, never by a title we invent.
                    noted = adjacent_label
                    if re.match(mark, body, re.I):
                        body = re.sub(mark, "", body, flags=re.I).strip()
                    elif not noted:
                        continue
                    if mine:
                        body = re.sub(r"https?://\S+", " ", body).strip()
                        preview_title_match = re.search(r'link_preview_title[^>]*>(.*?)</div>', block, re.S)
                        preview_desc_match = re.search(r'link_preview_description[^>]*>(.*?)</div>', block, re.S)
                        preview_title = clean(preview_title_match.group(1)) if preview_title_match else ""
                        preview_desc = clean(preview_desc_match.group(1)) if preview_desc_match else ""
                        # TNT is a registered priority RV source. Check the whole
                        # Telegram preview (including its destination URL) before falling
                        # back to a generic media description.
                        tnt_clue = bool(re.search(r"\bTNT\b|THE_TNT_TEAM|TNTRAYREN98|TNT Tony",
                                                  block + " " + purl + " " + preview_title + " " + preview_desc, re.I))
                        if not body and tnt_clue and section_id == "rv":
                            detail = preview_title or preview_desc
                            body = "TNT / TNT Tony — RV update" + (". " + detail if detail else
                                   ". The Telegram preview identifies TNT, but exposes no readable caption or transcript.")
                        elif not body and preview_title:
                            body = preview_title + (". " + preview_desc if preview_desc else "")
                        elif not body and preview_desc:
                            body = preview_desc
                if not body and media:
                    body = ("RV media update — source details unavailable. Open the original Telegram post for review."
                            if mine and section_id == "rv" else
                            "Media update from " + label + " — source details unavailable.")
                if body or media:
                    # This exact WAW intake post is Bruce's December 29 Big Call
                    # replay. Use the original audio filename, not the Telegram
                    # forwarding caption supplied by Storm's Happy Hour.
                    if mine and post.group(1) == "wideawakewire/74" and section_id == "rv":
                        first = "BRUCE'S BIG CALL (1).mp3"
                        summary = ("Bruce's Big Call recording for Tuesday, December 29, 2026. "
                                   "The matching published transcript discusses the scheduled New Year's Eve call time, "
                                   "Bruce's views on political and tax changes, and his expectation of possible currency "
                                   "exchanges in early January. These are the speaker's opinions and forecasts, not "
                                   "independently verified announcements or evidence of an Iraqi dinar revaluation. "
                                   "Transcript/source reference: https://dinardetectives.com/bruces-big-call-dinar-intel-tuesday-night-12-29-26/")
                        media = {"type": "audio", "src": "https://rs0002.freeconferencecall.com/storage/sgetHD/HsCgW/Or7y.mp3"}
                    else:
                        first = body[:160] if body else "Media update — source details unavailable"
                        summary = lines(body[len(first):])
                        if not summary:
                            if re.search(r"\\bskin cancer|\\bbiopsy-confirmed|\\bDMSO\\b", body, re.I):
                                summary = ("This post makes a medical claim about topical vitamin C in DMSO and skin cancer. "
                                           "WAW has not independently verified the study, treatment, or reported outcome. "
                                           "Do not treat this post as medical advice.")
                            else:
                                summary = safe_summary(body)
                    out.append({"title": first, "source": "Telegram: " + chan, "link": tg, "time": dt, "kind": "alt",
                                "summary": summary, "image": find_image(block),
                                "media": media, "tg": tg,
                                "explicit_section_label": bool(mine and required_labels)})
                continue
            hay = norm(block)
            post_text = norm(re.sub(r"<[^>]+>", " ", block))
            # Do not let the channel name ("Daily RV & XRP") make every post look RV-related.
            # Classify using the actual post/preview content, excluding channel branding.
            classification_text = post_text.replace(norm(label), " ").replace(norm(chan), " ")
            # User explicitly removed Texas Snake from WAW coverage. Exclude references,
            # reposts and clips about that source rather than routing them into another desk.
            if re.search(r"texas\s*snake|texassnake", classification_text + " " + hay):
                continue
            topic = pick_topic(hay, topics, classification_text)
            # An explicit RV desk label on the authorized WAW intake is sufficient
            # routing authority; do not discard it just because the post omits RV keywords.
            if not topic and mine and section_id == "rv" and (manual_label or adjacent_label):
                topic = {"name": "RV update"}
            if not topic:
                # General posts from mixed-topic RV channels belong in USA Breaking, not RV.
                if route_unmatched:
                    body = clean(msg.group(1)) if msg else ""
                    if not body:
                        preview_title = re.search(r'link_preview_title[^>]*>(.*?)</div>', block, re.S)
                        preview_desc = re.search(r'link_preview_description[^>]*>(.*?)</div>', block, re.S)
                        body = " ".join(x for x in (
                            clean(preview_title.group(1)) if preview_title else "",
                            clean(preview_desc.group(1)) if preview_desc else ""
                        ) if x)
                    if body:
                        first = body[:160]
                        out.append({"title": first, "source": "Telegram: " + chan,
                                    "link": "https://t.me/" + post.group(1), "time": dt, "kind": "alt",
                                    "summary": lines(body[len(first):]), "image": find_image(block),
                                    "media": find_media(block), "tg": "https://t.me/" + post.group(1),
                                    "route_section": "usa"})
                continue
            pv = re.search(r'tgme_widget_message_link_preview[^>]*href="([^"]+)"', block)
            purl = html.unescape(pv.group(1)) if pv else ""
            desc = re.search(r'link_preview_description[^>]*>(.*?)</div>', block, re.S)
            ptitle = re.search(r'link_preview_title[^>]*>(.*?)</div>', block, re.S)
            is_x = bool(re.search(r"//(?:www\.)?(?:x|twitter)\.com/", purl))
            dtext = re.split(r"Subscribe to|PAYPAL|CashApp|To book a reading", clean(desc.group(1)) if desc else "", flags=re.I)[0].strip()
            x_preview = x_status_preview(purl) if is_x else {}
            if is_x and x_preview.get("text"):
                body = x_preview["text"]
            elif ptitle and purl and not is_x:
                body = clean(ptitle.group(1)) + ". " + dtext if dtext else clean(ptitle.group(1))
            else:
                body = dtext or (clean(msg.group(1)) if msg else "")
            playable = next((h for h in (html.unescape(u) for u in re.findall(r'href="(https?://[^"]+)"', block)) if embed_for(h)), "")
            link = purl if purl and "t.me" not in purl else (playable or tg)
            link = link.split("?")[0] if re.search(r"(?:x|twitter|rumble|tiktok)\.com", link) else link
            handle = re.search(r"(?:x|twitter)\.com/([^/]+)/status", link)
            tk = re.search(r"tiktok\.com/(@[^/]+)/video", link)
            src = f"X @{handle.group(1)} via {label}" if handle else (f"TikTok {tk.group(1)} via {label}" if tk else label)
            media = find_media(block) or embed_for(link) or (
                {"type": "tg", "post": post.group(1)} if any(k in block for k in TG_MEDIA) else None)
            image = find_image(block) or x_preview.get("image", "")
            it = build_item(topic, body, hay, dt, src, link, image, media, tg)
            if is_x and x_preview.get("text") and (not it.get("summary") or it["summary"].startswith("The public preview contains")):
                it["summary"] = "X post by @" + x_preview.get("author", "original author") + ": " + lines(x_preview["text"], 2, 240)
            if ptitle and purl and not is_x and not topic.get("per_call"):
                t, pre = clean(ptitle.group(1)), topic.get("prefix", "")
                it["title"] = ((pre if pre.strip(" :").lower() not in t[:30].lower() else "") + t)[:160]
                it["summary"] = safe_summary(dtext)
            out.append(it)
        if not ids or (cutoff and oldest and oldest < cutoff): break
        url = f"https://t.me/s/{chan}?before={min(ids)}"
    return out

def read_x(handle, topics):
    """Best effort: X's public embedded-timeline data. If X refuses, this source is skipped."""
    page = get(f"https://syndication.twitter.com/srv/timeline-profile/screen-name/{handle}?showReplies=false", browser=True)
    data = json.loads(re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S).group(1))
    out = []
    for e in data["props"]["pageProps"]["timeline"]["entries"]:
        t = (e.get("content") or {}).get("tweet")
        if not t: continue
        t = t.get("retweeted_status") or t
        user = (t.get("user") or {}).get("screen_name", handle)
        text, link = html.unescape(t.get("full_text") or t.get("text") or ""), f"https://x.com/{user}/status/{t.get('id_str')}"
        when = datetime.strptime(t["created_at"], "%a %b %d %H:%M:%S %z %Y").astimezone(timezone.utc)
        hay = norm(text + " " + link)
        if re.search(r"texas\s*snake|texassnake", hay):
            continue
        topic = pick_topic(hay, topics) if topics else None
        if topics and not topic: continue
        media, image = embed_for(link), ""
        out.append(build_item(topic or {}, text, hay, when, f"X @{user}", link, image, media, ""))
    return out

# X has rate-limited multiple WAW sources. Each account is checked only twice
# daily, in Eastern Time, and X requests are executed one account at a time.
# Posts are kept in docs/x_cache.json so they stay on the site between checks.
X_CACHE = os.path.join("docs", "x_cache.json")

DISCLOSURE_SIGNAL = re.compile(
    r"\b(?:declassified|previously classified|newly unsealed|unsealed records|"
    r"newly released (?:records|documents|files)|previously undisclosed|"
    r"hidden (?:files|records|documents|information)|concealed (?:records|information|evidence)|"
    r"suppressed (?:records|documents|evidence)|secret (?:files|records|documents)|"
    r"foia (?:release|records|documents)|records reveal|documents reveal|files reveal|"
    r"archive (?:release|releases|released)|classified (?:records|documents|files))\b",
    re.I
)
DISCLOSURE_ROUTINE_LEGAL = re.compile(
    r"\b(?:lawsuit|sued|indict(?:ed|ment)|settlement|court filing|charges|charged|"
    r"arrested|press release|routine investigation|hearing|testimony)\b", re.I
)
DISCLOSURE_EXPLICIT_REVEAL = re.compile(
    r"\b(?:declassified|previously classified|newly unsealed|unsealed records|"
    r"newly released (?:records|documents|files)|previously undisclosed|"
    r"hidden (?:files|records|documents|information)|concealed (?:records|information|evidence)|"
    r"suppressed (?:records|documents|evidence)|secret (?:files|records|documents)|"
    r"foia (?:release|records|documents)|classified (?:records|documents|files))\b", re.I
)

def is_disclosure_story(item):
    """Disclosure is concealed/previously unavailable information later revealed,
    not ordinary litigation, enforcement, or government announcements.
    Explicit manual DISCLOSURE labels always take precedence.
    """
    if item.get("explicit_section_label") or item.get("disclosure_classified"):
        return True
    text = " ".join(str(item.get(k, "")) for k in ("title", "summary"))
    if not DISCLOSURE_SIGNAL.search(text):
        return False
    if DISCLOSURE_ROUTINE_LEGAL.search(text) and not DISCLOSURE_EXPLICIT_REVEAL.search(text):
        return False
    return True


def x_due(checked, now, account_key):
    from zoneinfo import ZoneInfo
    local = now.astimezone(ZoneInfo("America/New_York"))
    # Assign each account one 15-minute slot in the first 12 hours and repeat
    # exactly 12 hours later. A stable hash spreads accounts across the day.
    slot_index = int(hashlib.sha256(account_key.encode("utf-8")).hexdigest()[:8], 16) % 48
    first_slot = local.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(minutes=slot_index * 15)
    today_slots = [first_slot, first_slot + timedelta(hours=12)]
    if not checked:
        # New accounts wait for their own assigned slot instead of all firing
        # together on the first workflow run.
        return any(slot <= local < slot + timedelta(minutes=15) for slot in today_slots)
    slots = [slot - timedelta(days=1) for slot in today_slots] + today_slots
    due_slot = max((slot for slot in slots if slot <= local), default=None)
    last_checked = to_dt(checked)
    return due_slot is not None and (last_checked is None or last_checked < due_slot)

def load_x_cache():
    try:
        with open(X_CACHE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}

def x_cached(cache, key):
    return [dict(i, time=to_dt(i["time"])) for i in cache.get(key, {}).get("items", [])]

def x_store(cache, key, items, now):
    cache[key] = {"checked": now.isoformat(), "items": [dict(i, time=i["time"].isoformat()) for i in items]}
    os.makedirs("docs", exist_ok=True)
    with open(X_CACHE, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False)

def note_points(url):
    """The short written summary of a call = the 1-2 sentence description in the notes page header."""
    page = get(url)
    m = (re.search(r'<meta[^>]+name=["\']description["\'][^>]*content=["\']([^"\']+)', page)
         or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]*name=["\']description["\']', page)
         or re.search(r'<meta[^>]+property=["\']og:description["\'][^>]*content=["\']([^"\']+)', page))
    if not m: return []
    return [x for x in re.split(r"(?<=[.!?])\s+", html.unescape(m.group(1)).strip()) if x][:4]

def add_bruce_notes(items, cfg):
    """Give each call card the short written summary published for that call's date."""
    notes = {}
    for n in read_feed("notes", cfg["feed"]):
        d = re.search(r"(\d{1,2})-(\d{1,2})-(\d{2})\b", n["title"])
        if d and "intel notes" in n["title"].lower(): notes[(int(d.group(1)), int(d.group(2)))] = n["link"]
    done = {}
    for it in items:
        cd = it.get("call_date")
        if not cd: continue
        if cd not in done:
            url = notes.get((cd.month, cd.day)); pts = note_points(url) if url else []
            done[cd] = pts + ["Summary source: WiserNow Intel Notes"] if pts else []
        if done[cd]: it["bullets"] = done[cd]

def words(t): return {w for w in re.findall(r"[a-z0-9']+", t.lower()) if len(w) > 2 and w not in STOP}

RANK = {"audio": 0, "video": 0, "yt": 1, "rumble": 1, "x": 2, "tg": 3}

def rv_written_excerpt(item):
    """Build an attributed RV-only digest from captions, transcripts, podcast notes or source descriptions."""
    def is_hls_manifest(value):
        # Playlist text can leak through media descriptions or malformed caption tracks.
        return bool(re.search(r"#EXTM3U|#EXTINF|#EXT-X-(?:VERSION|TARGETDURATION|MEDIA-SEQUENCE|PLAYLIST-TYPE)", value or "", re.I))
    url = item.get("link", "")
    if not url.startswith(("https://", "http://")): return
    existing = item.get("summary", "")
    media = item.get("media") or {}
    # Do not invoke yt-dlp on X status pages or Telegram post pages. Those are
    # discovery/source links, not directly extractable media, and can stall every
    # 15-minute collection cycle behind login/bot checks. Keep normal article-page
    # extraction enabled; skip only unsupported social post wrappers without a file URL.
    url_embed = embed_for(url)
    if media.get("type") in {"x", "tg", "tiktok"} and not media.get("src"):
        return
    if url_embed and url_embed.get("type") in {"x", "tiktok"} and not (media.get("src") or media.get("type") in {"video", "audio"}):
        return
    media_url = media.get("src", "") if media.get("type") in ("video", "audio") else ""
    scan_url = media_url if media_url.startswith(("https://", "http://")) else url
    try:
        from html.parser import HTMLParser
        class Article(HTMLParser):
            def __init__(self):
                super().__init__()
                self.skip = 0; self.p = False; self.parts = []; self.buf = []; self.meta = ""; self.media_urls = []
            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                prop = (a.get("property") or a.get("name") or "").lower()
                candidate = a.get("src") or (a.get("content") if tag == "meta" and prop in ("og:video", "og:video:url", "twitter:player:stream") else "")
                if candidate and (tag in ("video", "audio", "source", "iframe") or prop in ("og:video", "og:video:url", "twitter:player:stream")):
                    self.media_urls.append(urllib.parse.urljoin(url, html.unescape(candidate)))
                if tag in ("script", "style", "nav", "footer", "header"): self.skip += 1
                if self.skip: return
                if tag == "p": self.p = True; self.buf = []
                if tag == "meta":
                    if prop in ("description", "og:description", "twitter:description"):
                        self.meta = self.meta or clean(a.get("content", ""))
            def handle_endtag(self, tag):
                if tag in ("script", "style", "nav", "footer", "header"):
                    self.skip = max(0, self.skip-1); return
                if tag == "p" and self.p:
                    self.parts.append(clean(" ".join(self.buf))); self.p = False
            def handle_data(self, data):
                if self.p and not self.skip: self.buf.append(data)

        parser = Article()
        parser.feed(get(url))
        page_media = next((u for u in parser.media_urls
                           if embed_for(u) or re.search(r"\.(mp4|webm|m4v|mp3|m4a|aac|ogg|opus|wav)(?:[?#]|$)", u, re.I)), "")
        if not media_url.startswith(("https://", "http://")) and page_media:
            scan_url = page_media

        content = ""
        # First try captions/transcripts from attached clips or media embedded on the source page.
        if item.get("media") or embed_for(url) or page_media:
            try:
                import yt_dlp
                opts = {"quiet": True, "no_warnings": True, "skip_download": True,
                        "socket_timeout": 15, "retries": 1, "extractor_retries": 1}
                with yt_dlp.YoutubeDL(opts) as y:
                    info = y.extract_info(scan_url, download=False) or {}
                    # Long-form podcast episodes remain source links, never embedded players.
                    if (info.get("duration") or 0) > 20 * 60:
                        item["media"] = None
                    tracks = info.get("subtitles") or {}
                    auto = info.get("automatic_captions") or {}
                    all_tracks = tracks or auto
                    lang = next((k for k in all_tracks if k == "en" or k.startswith("en-")), None)
                    if lang:
                        track = next((t for t in all_tracks[lang] if t.get("ext") in ("vtt", "srv3", "json3")), None)
                        if track and track.get("url"):
                            raw = get(track["url"], browser=True)
                            # Some social-video extractors expose an HLS playlist as a fake caption URL.
                            # Never publish playlist directives as a written summary.
                            if not is_hls_manifest(raw) and "-->" in raw:
                                caption_lines = [line for line in raw.splitlines()
                                                 if line.strip() and "-->" not in line and
                                                 not re.search(r"^(WEBVTT|Kind:|Language:|NOTE|\d+)$", line.strip())]
                                content = clean(" ".join(caption_lines))
                    if not content:
                        description = clean(info.get("description") or info.get("title") or "")
                        if description and not is_hls_manifest(description):
                            content = description
            except Exception as e:
                print("RV media transcript:", item.get("source"), str(e)[:140])

        # Fall back to the post/article/podcast page, including its meta description.
        if not content:
            paras = [p for p in parser.parts if len(p) > 45 and not is_hls_manifest(p) and
                     not re.search(r"cookie|subscribe|privacy policy|all rights reserved", p, re.I)]
            content = " ".join(paras[:20]) or (parser.meta if not is_hls_manifest(parser.meta) else "")

        if not content or is_hls_manifest(content):
            if existing and not is_hls_manifest(existing): item["summary"] = existing
            else: item["summary"] = ""
            return

        sentences = [x.strip() for x in re.split(r"(?<=[.!?])\s+", content) if x.strip()]
        rv_terms = r"\b(rv|revaluation|currency|dinar|dong|gcr|nesara|gesara|qfs|exchange|reset|redemption|bond|iraq|iqd|vnd|zim|bank|rate)\b"
        relevant = [x for x in sentences if re.search(rv_terms, x, re.I)]
        # Do not fill an RV card with unrelated chatter when the accessible transcript has no RV content.
        if not relevant:
            if existing: item["summary"] = existing
            return
        excerpt = lines(" ".join(relevant[:5]), 5, 750)
        if excerpt and excerpt.lower() != item.get("title", "").lower():
            prefix = "RV-focused source summary"
            if relevant: prefix = "RV-related points from the available clip/podcast text"
            item["summary"] = prefix + ": " + excerpt
        elif existing:
            item["summary"] = existing
    except Exception as e:
        print("RV source scan:", item.get("source"), str(e)[:140])
        if existing: item["summary"] = existing

def group(items):
    groups = []
    for it in sorted(items, key=lambda x: x["time"]):
        w, k = words(it["title"]), it.get("key", "")
        # Generic media placeholders are not headlines. Keep each Telegram post
        # as its own card instead of merging unrelated videos/audio into one story.
        generic_media_titles = {"video or audio post", "media post", "video post", "audio post"}
        generic_media = it["title"].strip().lower() in generic_media_titles
        for g in groups:
            group_generic_media = any(x["title"].strip().lower() in generic_media_titles for x in g["items"])
            if k and k in g["keys"]:                                        # same call / same post
                g["items"].append(it); break
            if not generic_media and not group_generic_media and not k.startswith("call:") and not any(x.startswith("call:") for x in g["keys"]) \
               and w and len(w & g["w"]) / len(w | g["w"]) >= 0.5:         # similar headline
                g["items"].append(it); g["w"] |= w; g["keys"] |= {k} if k else set(); break
        else:
            groups.append({"w": w, "keys": {k} if k else set(), "items": [it]})
        if k:
            for g in groups:
                if it in g["items"]: g["keys"].add(k)
    res = []
    for g in groups:
        its = g["items"]
        res.append({"headline": its[0]["title"], "time": its[0]["time"].isoformat(),
                    "latest": its[-1]["time"].isoformat(),
                    "sources": [{"name": i["source"], "link": i["link"], "time": i["time"].isoformat(), "title": i["title"], "kind": i["kind"],
                     "summary": i.get("summary", ""), "image": i.get("image", ""), "bullets": i.get("bullets", []),
                     "media": i.get("media"), "tg": i.get("tg", "")} for i in its]})
    for g in res:
        seen, uniq = set(), []                         # the same post reposted twice is listed once
        for x in g["sources"]:
            if (x["name"], x["link"]) not in seen: seen.add((x["name"], x["link"])); uniq.append(x)
        g["sources"] = src = uniq
        g["summary"] = next((x["summary"] for x in src if x["summary"]), "")
        g["image"] = next((x["image"] for x in src if x["image"]), "")
        g["bullets"] = next((x["bullets"] for x in src if x["bullets"]), [])
        meds = [x["media"] for x in src if x["media"]]
        g["media"] = min(meds, key=lambda m: RANK.get(m["type"], 9)) if meds else None
        g["tg"] = next((x["tg"] for x in src if x["tg"]), "")
        g["big"] = len({x["name"] for x in src if x["kind"] == "mainstream"}) >= BIG
    res = [g for g in res if g["big"] or any(x["kind"] == "alt" for x in g["sources"])]
    return sorted(res, key=lambda g: g["latest"], reverse=True)[:MAX_GROUPS]

def build_top5(sections):
    """Select five distinct, complete recent stories for the daily Top 5 box.

    This is a separate presentation/social asset, not a news section. Telegram
    publication deliberately reads only sections, so this roundup is not sent
    as a second copy to @breaking911_911.
    """
    candidates = []
    for section in sections:
        if section.get("enabled") is not True:
            continue
        for story in section.get("groups", []):
            headline = str(story.get("headline", "")).strip()
            summary = str(story.get("summary", "")).strip()
            sources = story.get("sources", [])
            if not headline or not summary or not isinstance(sources, list) or not sources:
                continue
            if headline.lower() in {"video or audio post", "telegram post", "media post"}:
                continue
            source = next((item for item in sources if item.get("link")), None)
            if not source:
                continue
            candidates.append({
                "section_id": section.get("id", ""),
                "section_name": section.get("name", "News"),
                "headline": headline,
                "summary": summary,
                "latest": story.get("latest") or story.get("time") or "",
                "source_name": source.get("name", "Original source"),
                "source_link": source.get("link", ""),
            })
    candidates.sort(key=lambda item: item["latest"], reverse=True)
    selected, seen_links, seen_headlines = [], set(), set()
    for item in candidates:
        link = item["source_link"].strip()
        title_key = item["headline"].casefold()
        if link in seen_links or title_key in seen_headlines:
            continue
        selected.append(item)
        seen_links.add(link)
        seen_headlines.add(title_key)
        if len(selected) == 5:
            break
    return selected


def main():
    global BIG
    cfg = json.load(open("feeds.json", encoding="utf-8"))
    now = datetime.now(timezone.utc)
    BIG = cfg.get("settings", {}).get("big_news_min_mainstream", 3)
    try: manual = json.load(open("my_summaries.json", encoding="utf-8"))
    except Exception: manual = []
    sections = []
    routed_to_usa = []
    source_health = load_health()
    section_order = {section["id"]: index for index, section in enumerate(cfg["sections"])}
    try:
        control = json.load(open("control_center.json", encoding="utf-8"))
    except (OSError, ValueError):
        control = {}
    priority_ids = control.get("scheduler", {}).get("priority_sections", ["rv"])
    priority_rank = {section_id: index for index, section_id in enumerate(priority_ids)}
    # Run desk stages in Control Center priority order; preserve the public website tab order afterward.
    run_order = sorted(cfg["sections"], key=lambda section: (priority_rank.get(section.get("id"), len(priority_rank)), section_order.get(section.get("id"), 999)))
    for s in run_order:
        items = []
        keep = timedelta(hours=s.get("keep_hours", 36))
        topics = s.get("topics", [])
        jobs = [(f["name"], lambda f=f: feed_job(f)) for f in s["feeds"]]
        if s.get("bruce_archive"):
            jobs.append(("Big Call Universe official archive", lambda u=s["bruce_archive"]: read_bruce_archive(u, now - keep)))
        for c in s["telegram"]:
            c = {"name": c} if isinstance(c, str) else c
            is_mixed_rv_channel = s["id"] == "rv" and c["name"] == "DailyRvXrpMain"
            jobs.append((c["name"], lambda c=c, mixed=is_mixed_rv_channel: read_telegram(
                         c["name"], c.get("label", c["name"]), c.get("pages", 1),
                         (topics + c.get("extra_topics", [])) if topics or c.get("extra_topics") else [],
                         now - keep, route_unmatched=mixed,
                         required_labels=c.get("required_labels"), include_authored=c.get("include_authored", False),
                         section_id=s["id"])))
        for h in s.get("x_accounts", []):
            jobs.append(("X @" + h, lambda h=h: read_x(h, topics)))
        active_jobs = []
        x_cache, x_saved = load_x_cache(), []
        for label, job in jobs:
            health_key = f"{s['id']}/{label}"
            if label.startswith("X @"):
                if should_skip(source_health, health_key, now) or not x_due(x_cache.get(health_key, {}).get("checked"), now, health_key):
                    x_saved += [i for i in x_cached(x_cache, health_key) if now - keep < i["time"]]
                    continue
            if should_skip(source_health, health_key, now):
                print(f"QUARANTINED {health_key}: cooldown active; source remains configured")
                continue
            active_jobs.append((label, job, health_key))

        def run_source_job(pair):
            label, job, health_key = pair
            try:
                return label, health_key, job(), None
            except Exception as error:
                return label, health_key, [], error

        # Ordinary feeds may run concurrently. X is deliberately serialized:
        # only one account request is ever in flight, reducing burst pressure.
        non_x_jobs = [pair for pair in active_jobs if not pair[0].startswith("X @")]
        x_jobs = [pair for pair in active_jobs if pair[0].startswith("X @")]
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
            job_results = list(executor.map(run_source_job, non_x_jobs))
        for pair in x_jobs:
            job_results.append(run_source_job(pair))
        for label, health_key, raw_items, error in job_results:
                if error:
                    entry = record_failure(source_health, health_key, error, now)
                    save_health(source_health)
                    x_saved += [i for i in x_cached(x_cache, health_key) if now - keep < i["time"]]
                    print(f"FAIL {health_key}: {error} (consecutive={entry['consecutive_failures']}, state={entry['status']})")
                    continue
                got = [i for i in raw_items if now - keep < i["time"] <= now + timedelta(minutes=5)]
                record_success(source_health, health_key, len(got), now)
                if label.startswith("X @"):
                    x_store(x_cache, health_key, got, now)
                save_health(source_health)
                if s["id"] == "rv":
                    routed_to_usa.extend(i for i in got if i.get("route_section") == "usa")
                    got = [i for i in got if i.get("route_section") != "usa"]
                items += got
                print(f"ok   {health_key}: {len(got)}")
        if s["id"] == "rv":
            routed_to_usa.extend(i for i in x_saved if i.get("route_section") == "usa")
            x_saved = [i for i in x_saved if i.get("route_section") != "usa"]
        items += x_saved
        # Keep publisher-authored long-form notes linked, not copied into WAW.
        mine = []   # hand-written summary cards (my_summaries.json) sit beside the automatic ones
        for m in ([] if s.get("telegram_only") else manual):
            when = to_dt(m["date"])
            if m.get("section") != s["id"] or not when or now - when > timedelta(days=m.get("keep_days", 14)): continue
            manual_sources = m.get("sources") or [{"name": m.get("source", "Summary"), "link": m["link"]}]
            mine.append({"headline": m["title"], "time": when.isoformat(), "latest": when.isoformat(), "big": False,
                         "summary": m.get("summary", ""), "image": m.get("image", ""), "bullets": m.get("bullets", []),
                         "media": None, "tg": m.get("tg", ""),
                         "sources": [{"name": src.get("name", "Summary"), "link": src.get("link", m["link"]), "time": when.isoformat(),
                                      "title": m["title"], "kind": "alt", "summary": m.get("summary", ""), "image": m.get("image", ""),
                                      "bullets": m.get("bullets", []), "media": None, "tg": m.get("tg", "")} for src in manual_sources]})
        groups = sorted(group(items) + mine, key=lambda g: g["latest"], reverse=True)[:MAX_GROUPS]
        sections.append({"id": s["id"], "name": s["name"], "enabled": s["enabled"], "groups": groups})
    # Mixed-topic overflow is attached to USA after the RV-first collection pass.
    if routed_to_usa:
        usa_section = next((x for x in sections if x["id"] == "usa"), None)
        if usa_section:
            usa_section["groups"] = sorted(usa_section["groups"] + group(routed_to_usa),
                                           key=lambda g: g["latest"], reverse=True)[:MAX_GROUPS]
    # Keep the public department navigation in the same order as feeds.json.
    sections.sort(key=lambda section: section_order.get(section["id"], len(section_order)))
    # Editorial RV brief is maintained separately from automatic headlines.
    # Its own timestamp reflects editorial review, not the feed refresh time.
    try:
        with open("rv_daily_summary.json", encoding="utf-8") as brief_file:
            rv_brief = json.load(brief_file)
    except (OSError, ValueError):
        rv_brief = None
    json.dump({"updated": now.isoformat(), "sections": sections, "top5": build_top5(sections), "rv_brief": rv_brief},
              open("docs/news.json", "w", encoding="utf-8"), ensure_ascii=False)
    publish_page()
    publish_rss({"updated": now, "sections": sections})

def publish_rss(payload):
    """Write RSS feeds and crawlable department pages from the current headlines."""
    from xml.etree.ElementTree import Element, SubElement, ElementTree, register_namespace
    from email.utils import format_datetime
    base = "https://waw-central.ckris-mobile.workers.dev/"
    os.makedirs("docs", exist_ok=True)
    enabled = [s for s in payload["sections"] if s.get("enabled")]

    def write_feed(filename, title, description, sections):
        root = Element("rss", {"version": "2.0"})
        channel = SubElement(root, "channel")
        SubElement(channel, "title").text = title
        SubElement(channel, "link").text = base
        SubElement(channel, "description").text = description
        SubElement(channel, "language").text = "en-us"
        SubElement(channel, "lastBuildDate").text = format_datetime(payload["updated"])
        rows = []
        for section in sections:
            for story in section.get("groups", []):
                rows.append((story.get("latest", story.get("time", "")), section, story))
        for _, section, story in sorted(rows, key=lambda x: x[0], reverse=True)[:100]:
            sources = story.get("sources", [])
            original = sources[0].get("link", "") if sources else ""
            names = ", ".join(dict.fromkeys(x.get("name", "") for x in sources if x.get("name")))
            desc = story.get("summary") or ""
            if names: desc += (" | " if desc else "") + "Source: " + names
            if original: desc += (" | " if desc else "") + "Original report: " + original
            item = SubElement(channel, "item")
            SubElement(item, "title").text = story.get("headline", "News update")
            SubElement(item, "link").text = base + "?section=" + section["id"]
            SubElement(item, "description").text = desc
            SubElement(item, "guid", {"isPermaLink": "false"}).text = original or (section["id"] + ":" + story.get("time", ""))
            dt = to_dt(story.get("latest", story.get("time", "")))
            if dt: SubElement(item, "pubDate").text = format_datetime(dt)
            SubElement(item, "category").text = section.get("name", section["id"])
        ElementTree(root).write(os.path.join("docs", filename), encoding="utf-8", xml_declaration=True)

    page_urls = [base]
    for section in enabled:
        sid, name = section["id"], section["name"]
        write_feed(sid + ".xml", "Wide Awake Wire — " + name, "Latest " + name + " headlines from Wide Awake Wire.", [section])
        page_dir = os.path.join("docs", sid)
        os.makedirs(page_dir, exist_ok=True)
        page_url = base + sid + "/"
        page_urls.append(page_url)
        stories = sorted(section.get("groups", []), key=lambda x: x.get("latest", ""), reverse=True)[:100]
        cards = []
        for story in stories:
            sources = story.get("sources", [])
            links = " · ".join('<a href="' + html.escape(x.get("link", ""), quote=True) + '">' + html.escape(x.get("name", "Source")) + '</a>' for x in sources[:5] if x.get("link"))
            summary = '<p>' + html.escape(story.get("summary", "")) + '</p>' if story.get("summary") else ""
            cards.append('<article><h2>' + html.escape(story.get("headline", "News update")) + '</h2>' + summary + '<p class="source">Source: ' + (links or "Original publisher") + '</p></article>')
        description = "Latest " + name + " headlines and short summaries, refreshed every 15 minutes with links to original sources."
        page = '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>' + html.escape(name) + ' | Wide Awake Wire</title><meta name="description" content="' + html.escape(description, quote=True) + '"><meta name="robots" content="index,follow"><link rel="canonical" href="' + page_url + '"><link rel="alternate" type="application/rss+xml" href="../' + sid + '.xml" title="' + html.escape(name, quote=True) + ' RSS"><style>body{max-width:850px;margin:32px auto;padding:0 18px;font:16px/1.6 system-ui,sans-serif;color:#172536}header,footer{padding:14px 0}article{padding:14px 0;border-bottom:1px solid #d8e0e8}h1{font-size:30px}h2{font-size:20px;margin:0}p{margin:6px 0}.source{font-size:13px;color:#526273}a{color:#2457e6}</style></head><body><header><a href="' + base + '">← Wide Awake Wire home</a><h1>' + html.escape(name) + '</h1><p>' + html.escape(description) + '</p><p><a href="../' + sid + '.xml">Subscribe to this department via RSS</a></p></header><main>' + "".join(cards) + '</main><footer><p>Headlines and summaries are provided for discovery. Read the original publisher for full reporting. <a href="' + base + '?section=' + sid + '">Open the live ' + html.escape(name) + ' department</a>.</p></footer></body></html>'
        with open(os.path.join(page_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(page)

    write_feed("rss.xml", "Wide Awake Wire — Latest News", "Latest headlines from all active Wide Awake Wire departments.", enabled)
    register_namespace("", "http://www.sitemaps.org/schemas/sitemap/0.9")
    sm = Element("{http://www.sitemaps.org/schemas/sitemap/0.9}urlset")
    for url in page_urls:
        node = SubElement(sm, "{http://www.sitemaps.org/schemas/sitemap/0.9}url")
        SubElement(node, "{http://www.sitemaps.org/schemas/sitemap/0.9}loc").text = url
        SubElement(node, "{http://www.sitemaps.org/schemas/sitemap/0.9}changefreq").text = "hourly"
        SubElement(node, "{http://www.sitemaps.org/schemas/sitemap/0.9}priority").text = "1.0" if url == base else "0.8"
    ElementTree(sm).write(os.path.join("docs", "sitemap.xml"), encoding="utf-8", xml_declaration=True)

def publish_page():
    """The page you upload to the main folder (index.html) is copied into docs/, where the website is served from."""
    if not os.path.exists("index.html"): return
    shutil.copyfile("index.html", "docs/index.html")
    try: subprocess.run(["git", "add", "docs/index.html"], check=False, capture_output=True)   # saved by the workflow's commit step
    except Exception: pass

if __name__ == "__main__":
    main()
