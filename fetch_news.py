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

def to_dt(s):
    if not s: return None
    try: d = parsedate_to_datetime(s)
    except Exception:
        try: d = datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
        except Exception: return None
    if d.tzinfo is None: d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc)

def read_feed(name, url, kind="alt"):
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
        if title and link and when: out.append({"title": title, "source": name, "link": link, "time": when, "kind": kind})
    return out

def read_telegram(chan):
    out = []
    for block in get(f"https://t.me/s/{chan}").split("tgme_widget_message_wrap")[1:]:
        post = re.search(r'data-post="([^"]+)"', block)
        when = re.search(r'<time[^>]*datetime="([^"]+)"', block)
        text = re.search(r'tgme_widget_message_text[^>]*>(.*?)</div>', block, re.S)
        if post and when and text and clean(text.group(1)):
            out.append({"title": clean(text.group(1))[:160], "source": "Telegram: " + chan,
                        "link": "https://t.me/" + post.group(1), "time": to_dt(when.group(1)), "kind": "alt"})
    return out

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
                    "sources": [{"name": i["source"], "link": i["link"], "time": i["time"].isoformat(), "title": i["title"], "kind": i["kind"]} for i in its]})
    for g in res:
        g["big"] = len({x["name"] for x in g["sources"] if x["kind"] == "mainstream"}) >= BIG
    res = [g for g in res if g["big"] or any(x["kind"] == "alt" for x in g["sources"])]
    return sorted(res, key=lambda g: g["latest"], reverse=True)[:MAX_GROUPS]

def main():
    global BIG
    cfg = json.load(open("feeds.json", encoding="utf-8"))
    now = datetime.now(timezone.utc)
    BIG = cfg.get("settings", {}).get("big_news_min_mainstream", 3)
    sections = []
    for s in cfg["sections"]:
        items = []
        jobs = [(f["name"], lambda f=f: read_feed(f["name"], f["url"], f.get("kind", "alt"))) for f in s["feeds"]]
        jobs += [(c, lambda c=c: read_telegram(c)) for c in s["telegram"]]
        for label, job in jobs:
            try:
                got = [i for i in job() if now - KEEP < i["time"] <= now + timedelta(minutes=5)]
                items += got; print(f"ok   {s['id']}/{label}: {len(got)}")
            except Exception as e:
                print(f"FAIL {s['id']}/{label}: {e}")
        sections.append({"id": s["id"], "name": s["name"], "enabled": s["enabled"], "groups": group(items)})
    json.dump({"updated": now.isoformat(), "sections": sections},
              open("docs/news.json", "w", encoding="utf-8"), ensure_ascii=False)

main()
