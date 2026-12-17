#!/usr/bin/env python3
"""Reads feeds.json, collects headlines, groups matching stories, writes docs/news.json.
Needs nothing installed. Stores only headline + source + time + link (no copied articles)."""
import json, re, html, urllib.request
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET

KEEP = timedelta(hours=36)
MAX_GROUPS = 150
BIG = 3
UA = {"User-Agent": "Mozilla/5.0 (compatible; WideAwakeWireBot/1.0)"}
STOP = set("the and for with from after over says amid into new has have will that this its are was not but".split())

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
        return r.read().decode("utf-8", "replace")

def clean(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t or ""))).strip()

def lines(text, n=3, cap=300):
    """First n sentences of a text, shortened. Used for the 2-3 line highlights."""
    parts = [x for x in re.split(r"(?<=[.!?])\s+", text.strip()) if x]
    out = " ".join(parts[:n]).strip()
    return out if len(out) <= cap else out[:cap].rsplit(" ", 1)[0] + "…"

def find_image(block):
    """Telegram puts photos, video thumbnails and link-preview pictures in a CSS background-image.
    Small emoji pictures inside the text are skipped."""
    for u in re.findall(r"background-image:url\('([^']+)'\)", block):
        u = html.unescape(u)
        if "emoji" in u: continue
        return "https:" + u if u.startswith("//") else u
    return ""

def find_media(block):
    """Telegram shows small videos and voice/audio clips with a direct file address."""
    m = re.search(r'<video[^>]+src="([^"]+)"', block)
    if m: return {"type": "video", "src": html.unescape(m.group(1))}
    m = re.search(r'<audio[^>]+src="([^"]+)"', block)
    if m: return {"type": "audio", "src": html.unescape(m.group(1))}
    return None

def embed_for(link):
    """Rumble and X posts can be played in the page through their own embed players."""
    m = re.search(r"rumble\.com/(v[a-z0-9]+)-", link)
    if m: return {"type": "rumble", "id": m.group(1)}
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
                item["summary"] = lines(clean(raw)) if clean(raw) != title else ""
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

def norm(t):
    return html.unescape(t).lower().replace("\u2019", "'").replace("\u2018", "'")

def read_telegram(chan, must_contain=None, pages=1, label=None, prefix="", cutoff=None, rename=None):
    """Plain channel: every post with text becomes a headline (as before).
    With must_contain: only posts mentioning one of those words are kept, the headline is
    taken from the link preview, and the card links to the shared X post (where the video plays)."""
    out, url, terms = [], f"https://t.me/s/{chan}", [norm(t) for t in (must_contain or [])]
    for _ in range(max(1, pages)):
        ids, oldest = [], None
        for block in get(url).split("tgme_widget_message_wrap")[1:]:
            post = re.search(r'data-post="([^"]+)"', block)
            when = re.search(r'<time[^>]*datetime="([^"]+)"', block)
            if not (post and when): continue
            ids.append(int(post.group(1).split("/")[-1])); dt = to_dt(when.group(1))
            oldest = dt if oldest is None or (dt and dt < oldest) else oldest
            msg = re.search(r'tgme_widget_message_text[^>]*>(.*?)</div>', block, re.S)
            if not terms:
                if msg and clean(msg.group(1)):
                    body = clean(msg.group(1)); first = body[:160]
                    out.append({"title": first, "source": "Telegram: " + chan,
                                "link": "https://t.me/" + post.group(1), "time": dt, "kind": "alt",
                                "summary": lines(body[len(first):]), "image": find_image(block),
                                "media": find_media(block), "tg": "https://t.me/" + post.group(1)})
                continue
            hay = norm(block)
            if not any(t in hay for t in terms): continue
            pv = re.search(r'tgme_widget_message_link_preview[^>]*href="([^"]+)"', block)
            purl = html.unescape(pv.group(1)) if pv else ""
            desc = re.search(r'link_preview_description[^>]*>(.*?)</div>', block, re.S)
            ptitle = re.search(r'link_preview_title[^>]*>(.*?)</div>', block, re.S)
            is_x = bool(re.search(r"//(?:www\.)?(?:x|twitter)\.com/", purl))
            # drop promo / payment lines that creators add under their videos
            dtext = re.split(r"Subscribe to|PAYPAL|CashApp|To book a reading", clean(desc.group(1)) if desc else "", flags=re.I)[0].strip()
            if ptitle and not is_x:                    # video or website link: its own title is the headline
                title, summary = clean(ptitle.group(1)), lines(dtext)
            else:                                      # X post or plain text: first sentence is the headline
                body = dtext or (clean(msg.group(1)) if msg else "")
                body = re.sub(r"@\w+", " ", body); body = re.sub(r"https?://\S+", " ", body)
                sents = [x for x in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", body).strip()) if x]
                title, summary = (sents[0] if sents else "New post"), lines(" ".join(sents[1:]), 6, 600)
            renamed = None
            for r in (rename or []):          # e.g. Storm's Happy Hour audio posts are Bruce's Big Call
                if norm(r["if"]) in hay:
                    day = re.sub(r"(\d)(St|Nd|Rd|Th)\b", lambda m: m.group(1) + m.group(2).lower(), title.rstrip(". ").title())
                    title = r["title"] + (": " + day if day and day != "New Post" else "")
                    summary = r.get("note", summary); renamed = r
                    break
            title = title[:160]
            x = re.search(r'href="(https?://(?:x|twitter)\.com/[^"]+/status/\d+)', block)
            link = (purl if purl and "t.me" not in purl else (html.unescape(x.group(1)) if x else "https://t.me/" + post.group(1)))
            link = link.split("?")[0] if is_x or "rumble.com" in link else link
            pre = "" if renamed or title.lower().startswith(prefix.strip(" :").lower()) else prefix
            src = (renamed or {}).get("label") or label or "Telegram: " + chan
            out.append({"title": (pre + title)[:160], "source": src,
                        "link": link, "time": dt, "kind": "alt",
                        "summary": summary, "image": "" if renamed else find_image(block),
                        "media": find_media(block) or embed_for(link), "tg": "https://t.me/" + post.group(1)})
        if not ids or (cutoff and oldest and oldest < cutoff): break
        url = f"https://t.me/s/{chan}?before={min(ids)}"
    return out

MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july",
          "august", "september", "october", "november", "december"], 1)}

def note_points(url):
    """The short written summary of a call = the 1-2 sentence description in the notes page header."""
    page = get(url)
    m = (re.search(r'<meta[^>]+name=["\']description["\'][^>]*content=["\']([^"\']+)', page)
         or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]*name=["\']description["\']', page)
         or re.search(r'<meta[^>]+property=["\']og:description["\'][^>]*content=["\']([^"\']+)', page))
    if not m: return []
    return [x for x in re.split(r"(?<=[.!?])\s+", html.unescape(m.group(1)).strip()) if x][:4]

def add_bruce_notes(items, cfg):
    """Give each Bruce's Big Call audio card the short summary written for that call's date."""
    notes = {}
    for n in read_feed("notes", cfg["feed"]):
        d = re.search(r"(\d{1,2})-(\d{1,2})-(\d{2})\b", n["title"])
        if d and "intel notes" in n["title"].lower(): notes[(int(d.group(1)), int(d.group(2)))] = n["link"]
    for it in items:
        if not it["title"].startswith(cfg["match_title"]): continue
        m = re.search(r"(%s)\s+(\d{1,2})" % "|".join(MONTHS), it["title"], re.I)
        url = notes.get((MONTHS[m.group(1).lower()], int(m.group(2)))) if m else None
        if url:
            pts = note_points(url)
            if pts: it["bullets"] = pts + ["Summary source: WiserNow Intel Notes"]

def words(t): return {w for w in re.findall(r"[a-z0-9']+", t.lower()) if len(w) > 2 and w not in STOP}

def group(items):
    groups = []
    for it in sorted(items, key=lambda x: x["time"]):
        w = words(it["title"])
        for g in groups:
            if w and len(w & g["w"]) / len(w | g["w"]) >= 0.5:
                g["items"].append(it); g["w"] |= w; break
        else:
            groups.append({"w": w, "items": [it]})
    res = []
    for g in groups:
        its = g["items"]
        res.append({"headline": its[0]["title"], "time": its[0]["time"].isoformat(),
                    "latest": its[-1]["time"].isoformat(),
                    "sources": [{"name": i["source"], "link": i["link"], "time": i["time"].isoformat(), "title": i["title"], "kind": i["kind"],
                     "summary": i.get("summary", ""), "image": i.get("image", ""), "bullets": i.get("bullets", []),
                     "media": i.get("media"), "tg": i.get("tg", "")} for i in its]})
    for g in res:
        g["summary"] = next((x["summary"] for x in g["sources"] if x["summary"]), "")
        g["image"] = next((x["image"] for x in g["sources"] if x["image"]), "")
        g["bullets"] = next((x["bullets"] for x in g["sources"] if x["bullets"]), [])
        g["media"] = next((x["media"] for x in g["sources"] if x["media"]), None)
        g["tg"] = next((x["tg"] for x in g["sources"] if x["tg"]), "")
    for g in res:
        g["big"] = len({x["name"] for x in g["sources"] if x["kind"] == "mainstream"}) >= BIG
    res = [g for g in res if g["big"] or any(x["kind"] == "alt" for x in g["sources"])]
    return sorted(res, key=lambda g: g["latest"], reverse=True)[:MAX_GROUPS]

def main():
    global BIG
    cfg = json.load(open("feeds.json", encoding="utf-8"))
    now = datetime.now(timezone.utc)
    BIG = cfg.get("settings", {}).get("big_news_min_mainstream", 3)
    try: manual = json.load(open("my_summaries.json", encoding="utf-8"))
    except Exception: manual = []
    sections = []
    for s in cfg["sections"]:
        items = []
        keep = timedelta(hours=s.get("keep_hours", 36))
        jobs = [(f["name"], lambda f=f: read_feed(f["name"], f["url"], f.get("kind", "alt"), f.get("details", False), f.get("fetch_audio", False), f.get("channel"))) for f in s["feeds"]]
        for c in s["telegram"]:
            c = {"name": c} if isinstance(c, str) else c
            jobs.append((c["name"], lambda c=c: read_telegram(
                c["name"], c.get("must_contain"), c.get("pages", 1), c.get("label"),
                c.get("title_prefix", ""), now - keep, c.get("rename"))))
        for label, job in jobs:
            try:
                got = [i for i in job() if now - keep < i["time"] <= now + timedelta(minutes=5)]
                items += got; print(f"ok   {s['id']}/{label}: {len(got)}")
            except Exception as e:
                print(f"FAIL {s['id']}/{label}: {e}")
        if s.get("bruce_notes"):
            try: add_bruce_notes(items, s["bruce_notes"])
            except Exception as e: print("FAIL notes:", e)
        mine = []   # hand-written summary cards (my_summaries.json) sit beside the automatic ones
        for m in manual:
            when = to_dt(m["date"])
            if m.get("section") != s["id"] or not when or now - when > timedelta(days=m.get("keep_days", 14)): continue
            mine.append({"headline": m["title"], "time": when.isoformat(), "latest": when.isoformat(), "big": False,
                         "summary": "", "image": m.get("image", ""), "bullets": m.get("bullets", []),
                         "media": None, "tg": m.get("tg", ""),
                         "sources": [{"name": m.get("source", "Summary"), "link": m["link"], "time": when.isoformat(),
                                      "title": m["title"], "kind": "alt", "summary": "", "image": m.get("image", ""),
                                      "bullets": m.get("bullets", []), "media": None, "tg": m.get("tg", "")}]})
        groups = sorted(group(items) + mine, key=lambda g: g["latest"], reverse=True)[:MAX_GROUPS]
        sections.append({"id": s["id"], "name": s["name"], "enabled": s["enabled"], "groups": groups})
    json.dump({"updated": now.isoformat(), "sections": sections},
              open("docs/news.json", "w", encoding="utf-8"), ensure_ascii=False)

if __name__ == "__main__":
    main()
