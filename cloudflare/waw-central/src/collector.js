const MAX_SOURCES_PER_TICK = 8;
const MAX_ITEMS_PER_SOURCE = 8;
const DEFAULT_POLL_MINUTES = 15;

function decodeEntities(value) {
  return String(value || "").replace(/&(#x[0-9a-f]+|#\d+|amp|lt|gt|quot|apos|nbsp);/gi, (all, code) => {
    const name = code.toLowerCase();
    if (name === "amp") return "&";
    if (name === "lt") return "<";
    if (name === "gt") return ">";
    if (name === "quot") return '"';
    if (name === "apos") return "'";
    if (name === "nbsp") return " ";
    const n = name.startsWith("#x") ? parseInt(name.slice(2), 16) : parseInt(name.slice(1), 10);
    return Number.isFinite(n) && n > 0 && n <= 0x10ffff ? String.fromCodePoint(n) : all;
  });
}
function clean(value) {
  return decodeEntities(String(value || "").replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, " ")
    .replace(/<style\b[^>]*>[\s\S]*?<\/style>/gi, " ").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim());
}
function tag(block, names) {
  for (const name of names) {
    const pattern = "<(?:[A-Za-z0-9_-]+:)?" + name + "\\b[^>]*>([\\s\\S]*?)<\\/(?:[A-Za-z0-9_-]+:)?" + name + "\\s*>";
    const match = block.match(new RegExp(pattern, "i"));
    if (match) return match[1].replace(/^<!\[CDATA\[/i, "").replace(/\]\]>$/, "").trim();
  }
  return "";
}
function linkOf(block) {
  const href = block.match(/<link\b[^>]*\bhref=["']([^"']+)["'][^>]*>/i);
  if (href) return decodeEntities(href[1].trim());
  return decodeEntities(tag(block, ["link"]).trim());
}
function parseRss(xml, source, now) {
  const config = source.config || JSON.parse(source.config_json || "{}");
  const chunks = [...xml.matchAll(/<(?:item|entry)\b[^>]*>[\s\S]*?<\/(?:item|entry)\s*>/gi)];
  const items = [];
  for (const match of chunks) {
    const block = match[0];
    const title = clean(tag(block, ["title"]));
    const link = linkOf(block);
    const timestamp = Date.parse(tag(block, ["pubDate", "published", "updated", "date"]));
    if (!title || !link || !Number.isFinite(timestamp) || timestamp > now.getTime() + 300000) continue;
    const summary = config.details === false ? "" : clean(tag(block, ["description", "summary", "encoded", "content"])).slice(0, 240);
    const media = block.match(/<(?:enclosure|media:content|media:thumbnail)\b[^>]*\burl=["']([^"']+)["'][^>]*>/i);
    const image = block.match(/<img\b[^>]*\bsrc=["']([^"']+)["'][^>]*>/i);
    if ((config.title_match || []).length && !config.title_match.some(term=>title.toLowerCase().includes(String(term).toLowerCase()))) continue;
    const item = {
      title, source: source.source_name, link, time: new Date(timestamp).toISOString(),
      kind: config.kind || "alt", summary,
      image: media ? decodeEntities(media[1]) : (image ? decodeEntities(image[1]) : ""),
      media: null, tg: config.channel || ""
    };
    if (config.always_disclosure === true) item.explicit_section_label = true;
    items.push(item);
  }
  return items.sort((a, b) => b.time.localeCompare(a.time)).slice(0, MAX_ITEMS_PER_SOURCE);
}
async function sha256(value) {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value));
  return [...new Uint8Array(digest)].map(x => x.toString(16).padStart(2, "0")).join("");
}
function sourceDescriptors(config) {
  const sources = [];
  for (const section of config.sections || []) {
    const enabled = section.enabled === true;
    const keep = Number(section.keep_hours || 36);
    for (const feed of section.feeds || []) {
      if ((!feed.url && !feed.site) || !feed.name) continue;
      sources.push({
        source_key: section.id + "/" + feed.name, section_id: section.id, source_name: feed.name,
        source_type: "rss", source_url: feed.url || "", enabled,
        poll_minutes: Math.max(DEFAULT_POLL_MINUTES, Number(feed.poll_interval_hours || 0) * 60 || DEFAULT_POLL_MINUTES),
        config: { kind: feed.kind || "alt", keep_hours: keep, topics: section.topics || [], site: feed.site || "",
          details: feed.details !== false, title_match: feed.title_match || [], channel: feed.channel || "",
          always_disclosure: feed.always_disclosure === true }
      });
    }
    for (const raw of section.telegram || []) {
      const channel = typeof raw === "string" ? { name: raw } : raw;
      if (!channel.name) continue;
      sources.push({
        source_key: section.id + "/" + channel.name, section_id: section.id, source_name: channel.name,
        source_type: "telegram", source_url: "https://t.me/s/" + channel.name, enabled, poll_minutes: 15,
        config: { keep_hours: keep, topics: section.topics || [], pages: channel.pages || 1,
          label: channel.label || channel.name, extra_topics: channel.extra_topics || [],
          required_labels: channel.required_labels || [], include_authored: channel.include_authored === true,
          route_unmatched: section.id === "rv" && channel.name === "DailyRvXrpMain",
          backfill_hours: Number(channel.backfill_hours || 0), backfill_poll_minutes: Number(channel.backfill_poll_minutes || 1) }
      });
    }
    for (const handle of section.x_accounts || []) {
      sources.push({
        source_key: section.id + "/X @" + handle, section_id: section.id, source_name: "X @" + handle,
        source_type: "x", source_url: "https://syndication.twitter.com/srv/timeline-profile/screen-name/" + handle + "?showReplies=false",
        enabled, poll_minutes: 720, config: { keep_hours: keep, topics: section.topics || [] }
      });
    }
    if (section.bruce_archive) sources.push({
      source_key: section.id + "/Big Call Universe official archive", section_id: section.id,
      source_name: "Big Call Universe official archive", source_type: "archive", source_url: section.bruce_archive,
      enabled, poll_minutes: 60, config: { keep_hours: keep }
    });
  }
  return sources;
}
async function syncSources(env, configText, config, now) {
  const hash = await sha256(configText);
  const previous = await env.DB.prepare("SELECT value_json FROM runtime_meta WHERE key='feed_config_hash'").first();
  if (previous && previous.value_json === JSON.stringify(hash)) return;
  const sourceList = sourceDescriptors(config);
  const rows = sourceList.map(source => env.DB.prepare(
    "INSERT INTO source_state(source_key,section_id,source_name,source_type,source_url,config_json,status,updated_at) VALUES(?,?,?,?,?,?,?,?) " +
    "ON CONFLICT(source_key) DO UPDATE SET section_id=excluded.section_id,source_name=excluded.source_name,source_type=excluded.source_type,source_url=excluded.source_url,config_json=excluded.config_json,next_check_at=CASE WHEN source_state.config_json!=excluded.config_json THEN excluded.updated_at ELSE source_state.next_check_at END,status=CASE WHEN excluded.status='PAUSED' THEN 'PAUSED' WHEN source_state.status='PAUSED' THEN 'HEALTHY' ELSE source_state.status END,updated_at=excluded.updated_at"
  ).bind(source.source_key, source.section_id, source.source_name, source.source_type, source.source_url,
    JSON.stringify({ ...source.config, enabled: source.enabled, poll_minutes: source.poll_minutes }),
    source.enabled ? "HEALTHY" : "PAUSED", now));
  for (let i = 0; i < rows.length; i += 50) await env.DB.batch(rows.slice(i, i + 50));
  for (const section of config.sections.filter(item => item.telegram_only === true)) {
    const allowed = sourceList.filter(source => source.section_id === section.id).map(source => source.source_key);
    if (!allowed.length) throw new Error("Telegram-only section has no configured Telegram source: " + section.id);
    const placeholders = allowed.map(() => "?").join(",");
    await env.DB.prepare("UPDATE source_state SET status='PAUSED',next_check_at=NULL,updated_at=? WHERE section_id=? AND source_key NOT IN (" + placeholders + ") AND status!='PAUSED'")
      .bind(now, section.id, ...allowed).run();
  }
  await env.DB.prepare("INSERT INTO runtime_meta(key,value_json,updated_at) VALUES('feed_config_hash',?,?) ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json,updated_at=excluded.updated_at")
    .bind(JSON.stringify(hash), now).run();
}

function isDisclosureStory(item) {
  if (item.explicit_section_label) return true;
  const text=norm(String(item.title||"")+" "+String(item.summary||""));
  const explicit=/\b(declassified|previously classified|newly unsealed|unsealed records|newly released (?:records|documents|files)|previously undisclosed|hidden (?:files|records|documents|information)|concealed (?:records|information|evidence)|suppressed (?:records|documents|evidence)|secret (?:files|records|documents)|foia (?:release|records|documents)|classified (?:records|documents|files))\b/i.test(text);
  const signal=explicit||/\b(records reveal|documents reveal|files reveal|archive (?:release|releases|released))\b/i.test(text);
  const routine=/\b(lawsuit|sued|indict(?:ed|ment)|settlement|court filing|charges|charged|arrested|press release|routine investigation|hearing|testimony)\b/i.test(text);
  return signal&&(!routine||explicit);
}
function norm(value) { return String(value || "").toLowerCase().replace(/[’‘]/g, "'"); }
function safeLines(value, count=2, cap=240) {
  const parts = String(value || "").trim().split(/(?<=[.!?])\s+/).filter(Boolean);
  const out = parts.slice(0,count).join(" ").trim();
  return out.length <= cap ? out : out.slice(0,cap).replace(/\s+\S*$/, "") + "…";
}
function chooseTopic(hay, topics, textValue) {
  const body = norm(textValue === undefined ? hay : textValue);
  for (const topic of topics || []) {
    if ((topic.match || []).some(x => body.includes(norm(x)))) return topic;
    const keywords = topic.keywords || [];
    const matches = keywords.some(x => body.includes(norm(x)));
    if (topic.accounts && topic.accounts.length) {
      const lowerHay=norm(hay);
      const accountHit=topic.accounts.some(a=>lowerHay.includes("x.com/"+norm(a)+"/status")||lowerHay.includes("twitter.com/"+norm(a)+"/status")||lowerHay.includes("tiktok.com/@"+norm(a)+"/video"));
      if (accountHit && (!keywords.length || matches)) return topic;
    } else if (keywords.length && matches && !(topic.match || []).length) return topic;
  }
  return null;
}
function labelHit(value, labels) {
  const body=norm(clean(value).replace(/^[\W_]+/,""));
  for (const label of labels || []) {
    const l=norm(label);
    if (body.startsWith(l) && (!body[l.length] || /[\s:：.,!！\-–—]/.test(body[l.length]))) return label;
  }
  return null;
}
function embedFor(url) {
  try {
    const u = new URL(url);
    if (u.hostname.includes("youtube.com") || u.hostname === "youtu.be") return {type:"youtube",src:url};
    if (u.hostname.includes("rumble.com")) return {type:"rumble",src:url};
    if (u.hostname.includes("tiktok.com")) return {type:"tiktok",src:url};
    if (u.hostname.includes("bitchute.com")) return {type:"bitchute",src:url};
    if (u.hostname.includes("brighteon.com")) return {type:"brighteon",src:url};
    if (u.hostname === "x.com" || u.hostname === "twitter.com") return {type:"x",src:url};
  } catch {}
  return null;
}
function imageFrom(block) {
  const bg=block.match(/background-image:\s*url\(['"]?([^'")]+)['"]?\)/i);
  const img=block.match(/<img\b[^>]*\bsrc=["']([^"']+)["']/i);
  return decodeEntities(bg ? bg[1] : (img ? img[1] : ""));
}
function mediaFrom(block, post) {
  const photo=block.match(/tgme_widget_message_photo_wrap[^>]*style=["'][^"']*background-image:\s*url\(['"]?([^'")]+)['"]?/i);
  if (block.includes("tgme_widget_message_voice") || block.includes("tgme_widget_message_audio") || block.includes("tgme_widget_message_video") || block.includes("tgme_widget_message_roundvideo") || block.includes("tgme_widget_message_document")) return {type:"tg",post};
  const links=[...block.matchAll(/href=["'](https?:\/\/[^"']+)["']/gi)].map(m=>decodeEntities(m[1]));
  return links.map(embedFor).find(Boolean) || null;
}
function callDay(body, when) {
  const months={january:1,february:2,march:3,april:4,may:5,june:6,july:7,august:8,september:9,october:10,november:11,december:12};
  const match=String(body||"").match(/\b(january|february|march|april|may|june|july|august|september|october|november|december)\s+(\d{1,2})/i);
  if (match) {
    let date=new Date(Date.UTC(when.getUTCFullYear(),months[match[1].toLowerCase()]-1,Number(match[2])));
    if (date.getTime()-when.getTime()>200*86400000) date=new Date(Date.UTC(date.getUTCFullYear()-1,date.getUTCMonth(),date.getUTCDate()));
    if (Number.isFinite(date.getTime())) return date;
  }
  const d=new Date(when.getTime()-12*3600000);
  for (let i=0;i<7;i++) { if (d.getUTCDay()===2||d.getUTCDay()===4) return new Date(Date.UTC(d.getUTCFullYear(),d.getUTCMonth(),d.getUTCDate())); d.setUTCDate(d.getUTCDate()-1); }
  return new Date(Date.UTC(when.getUTCFullYear(),when.getUTCMonth(),when.getUTCDate()));
}
function prettyDate(date) { return date.toLocaleDateString("en-US",{timeZone:"UTC",month:"long",day:"numeric",year:"numeric"}); }
function makeItem(topic, body, when, source, link, image, media, tg) {
  const text=String(body||"").replace(/@\w+/g," ").replace(/https?:\/\/\S+/g," ").replace(/\s+/g," ").trim();
  const parts=text.split(/(?<=[.!?])\s+/).filter(Boolean);
  let title=(parts[0]||"").slice(0,160).trim();
  let summary=safeLines(parts.slice(1).join(" ") || text,2,240);
  if (!title || /^https?:\/\//i.test(title) || ["new post","video or audio post"].includes(title.toLowerCase())) {
    title=(topic?.title || topic?.name || "Source")+" source update";
    summary="The public preview did not contain readable post text. Open the original source to review it; no claim is inferred from the link alone.";
  } else if (!summary || summary.toLowerCase()===title.toLowerCase()) {
    summary="The public preview contains a single short statement. Open the original source for its full wording and context.";
  }
  const item={title,source,link,time:when.toISOString(),kind:"alt",summary,image:image||"",media:media||null,tg:tg||""};
  if (topic?.per_call) {
    const day=callDay(text,when);
    item.title=(topic.title||topic.name)+": "+prettyDate(day);
    item.summary=/storm's happy hour/i.test(text)?"Audio recap from Storm's Happy Hour, posted after the call.":safeLines(text,6,600);
    item.key="call:"+topic.name+":"+day.toISOString().slice(0,10);
  } else {
    if (topic?.prefix && !title.slice(0,30).toLowerCase().includes(topic.prefix.trim().toLowerCase())) item.title=(topic.prefix+title).slice(0,160);
    if (/(?:x|twitter|rumble|tiktok)\.com/i.test(link)) item.key="link:"+link.split("?")[0];
  }
  return item;
}
async function fetchTelegram(env, source, now) {
  const config=JSON.parse(source.config_json||"{}"), chan=source.source_name, pages=Math.max(1,Math.min(30,Number(config.pages||1)));
  const backfillHours=Math.max(0,Number(config.backfill_hours||0)), backfillKey="telegram_backfill/"+source.source_key;
  let progress=null;
  if (backfillHours>0) {
    const row=await env.DB.prepare("SELECT value_json FROM runtime_meta WHERE key=?").bind(backfillKey).first();
    try { progress=row?JSON.parse(row.value_json):null; } catch { progress=null; }
  }
  const backfilling=backfillHours>0&&progress?.complete!==true;
  const startBefore=backfilling&&progress?.before?Number(progress.before):null;
  let url="https://t.me/s/"+chan+(startBefore?("?before="+startBefore):""), blocks=[], oldest=null, cursorBefore=null, backfillDone=!backfilling;
  const keepCutoff=now.getTime()-Number(config.keep_hours||36)*3600000;
  const backfillCutoff=now.getTime()-backfillHours*3600000;
  for (let page=0;page<pages;page++) {
    const res=await fetch(url,{headers:{"user-agent":"Mozilla/5.0 (compatible; WideAwakeWireBot/1.0)"},signal:AbortSignal.timeout(12000)});
    if (!res.ok) { const e=new Error("Telegram HTTP "+res.status);e.status=res.status;e.retryAfter=res.headers.get("retry-after");throw e; }
    const html=await res.text(), pageBlocks=html.split("tgme_widget_message_wrap").slice(1), pageIds=[];
    let pageOldest=null;
    for (const block of pageBlocks) {
      const post=block.match(/data-post=["']([^"']+)["']/), tm=block.match(/<time[^>]*datetime=["']([^"']+)["']/i);
      if (!post||!tm) continue;
      const id=Number(post[1].split("/").pop()), stamp=Date.parse(tm[1]);
      if (!Number.isFinite(id)||!Number.isFinite(stamp)) continue;
      pageIds.push(id); pageOldest=pageOldest===null?stamp:Math.min(pageOldest,stamp); oldest=oldest===null?stamp:Math.min(oldest,stamp);
      blocks.push({html:block,post:post[1],id,time:new Date(stamp),body:(block.match(/tgme_widget_message_text[^>]*>([\s\S]*?)<\/div>/i)||[])[1]||""});
    }
    if (!pageIds.length) { if (backfilling) backfillDone=true; break; }
    cursorBefore=Math.min(...pageIds);
    if (backfilling&&pageOldest<=backfillCutoff) { backfillDone=true; break; }
    if (oldest<keepCutoff) { if (backfilling) backfillDone=true; break; }
    url="https://t.me/s/"+chan+"?before="+cursorBefore;
  }
  if (backfilling) {
    const complete=backfillDone||!cursorBefore;
    source.telegram_backfill_pending=!complete;
    const value={complete,before:complete?null:cursorBefore,updated_at:now.toISOString()};
    await env.DB.prepare("INSERT INTO runtime_meta(key,value_json,updated_at) VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json,updated_at=excluded.updated_at")
      .bind(backfillKey,JSON.stringify(value),now.toISOString()).run();
  } else source.telegram_backfill_pending=false;
  const labels=config.required_labels||[], notes=new Map();
  for (const p of blocks) if (labels.length && config.include_authored) {
    const hit=labelHit(p.body,labels), cleaned=clean(p.body);
    const normalized=norm(cleaned).replace(/^[\\W_]+/,"");
    if (hit && normalized.slice(String(hit).length).trim()==="") notes.set(p.id,p.time);
  }
  const out=[], mine=["breaking911_911","breaking911911"].includes(chan.toLowerCase());
  for (const p of blocks) {
    const b=p.html, tg="https://t.me/"+p.post, body=clean(p.body);
    if (mine && b.includes("━━━") && b.includes("Wide Awake Wire</i>")) continue;
    const label=labelHit(body,labels), adjacent=!!(labels.length&&notes.has(p.id-1)&&Math.abs(p.time-notes.get(p.id-1))<=120000);
    if (mine && !(label||adjacent)) continue;
    let content=body;
    if (label) content=clean(body.slice(String(label).length)).replace(/^[\s:：.,!！\-–—]+/,"");
    const pvm=b.match(/tgme_widget_message_link_preview[^>]*href=["']([^"']+)["']/i), preview=decodeEntities(pvm?pvm[1]:"");
    const desc=clean((b.match(/link_preview_description[^>]*>([\s\S]*?)<\/div>/i)||[])[1]||"");
    const ptitle=clean((b.match(/link_preview_title[^>]*>([\s\S]*?)<\/div>/i)||[])[1]||"");
    const image=imageFrom(b), media=mediaFrom(b,p.post);
    if (!(config.topics||[]).length || labels.length) {
      if (!content && !media) continue;
      const first=content.slice(0,160)||"Video or audio post";
      out.push({title:first,source:"Telegram: "+chan,link:tg,time:p.time.toISOString(),kind:"alt",summary:safeLines(content.slice(first.length),2,240),image,media,tg,explicit_section_label:mine&&labels.length>0});
      continue;
    }
    const hay=norm(b), postText=norm(b.replace(/<[^>]+>/g," "));
    const classification=postText.replace(norm(config.label||chan)," ").replace(norm(chan)," ");
    if (/texas\s*snake|texassnake/i.test(classification+" "+hay)) continue;
    const topic=chooseTopic(hay,config.topics,classification)||chooseTopic(hay,config.extra_topics,classification);
    if (!topic) {
      if (config.route_unmatched&&content) out.push({title:content.slice(0,160),source:"Telegram: "+chan,link:tg,time:p.time.toISOString(),kind:"alt",summary:safeLines(content.slice(160)),image,media,tg,route_section:"usa"});
      continue;
    }
    const social=/(?:x|twitter|tiktok)\.com/i.test(preview);
    const itemBody=ptitle&&preview&&!social?ptitle+(desc?". "+desc:""):(desc||content);
    let articleLink=preview&&!/t\.me/i.test(preview)?preview:tg;
    if (/(?:x|twitter|rumble|tiktok)\.com/i.test(articleLink)) articleLink=articleLink.split("?")[0];
    const xuser=articleLink.match(/(?:x|twitter)\.com\/([^/]+)\/status/i), tk=articleLink.match(/tiktok\.com\/(@[^/]+)\/video/i);
    const src=xuser?"X @"+xuser[1]+" via "+(config.label||chan):(tk?"TikTok "+tk[1]+" via "+(config.label||chan):(config.label||chan));
    const item=makeItem(topic,itemBody,p.time,src,articleLink,image,media||embedFor(articleLink),tg);
    if (ptitle&&preview&&!social&&!topic.per_call) { const prefix=topic.prefix||""; item.title=(prefix&& !ptitle.slice(0,30).toLowerCase().includes(prefix.trim().toLowerCase())?prefix:"")+ptitle;item.summary=safeLines(desc); }
    out.push(item);
  }
  return out;
}
async function fetchX(source) {
  const response=await fetch(source.source_url,{headers:{"user-agent":"Mozilla/5.0 (compatible; WideAwakeWireBot/1.0)"},signal:AbortSignal.timeout(12000)});
  if (!response.ok) { const e=new Error("X syndication HTTP "+response.status);e.status=response.status;e.retryAfter=response.headers.get("retry-after");throw e; }
  const page=await response.text(), match=page.match(/<script id=["']__NEXT_DATA__["'][^>]*>([\s\S]*?)<\/script>/i);
  if (!match) throw new Error("X public timeline data was not present");
  const data=JSON.parse(match[1]), entries=data?.props?.pageProps?.timeline?.entries||[];
  const config=JSON.parse(source.config_json||"{}"), topics=config.topics||[], handle=source.source_name.replace(/^X @/,""), out=[];
  for (const entry of entries) {
    let tweet=entry?.content?.tweet; if (!tweet) continue; tweet=tweet.retweeted_status||tweet;
    const user=tweet.user?.screen_name||handle, body=decodeEntities(tweet.full_text||tweet.text||"");
    const link="https://x.com/"+user+"/status/"+tweet.id_str, parsed=Date.parse(tweet.created_at);
    if (!Number.isFinite(parsed)||/texas\s*snake|texassnake/i.test(norm(body+" "+link))) continue;
    const topic=topics.length?chooseTopic(norm(body+" "+link),topics):null;
    if (topics.length&&!topic) continue;
    out.push(makeItem(topic||{},body,new Date(parsed),"X @"+user,link,"",embedFor(link),""));
  }
  return out;
}
async function fetchArchive(source, now) {
  const config=JSON.parse(source.config_json||"{}");
  const response=await fetch(source.source_url,{headers:{"user-agent":"Mozilla/5.0 (compatible; WideAwakeWireBot/1.0)"},signal:AbortSignal.timeout(12000)});
  if (!response.ok) { const e=new Error("Archive HTTP "+response.status);e.status=response.status;e.retryAfter=response.headers.get("retry-after");throw e; }
  const page=await response.text(), out=[];
  for (const match of page.matchAll(/<a\b[^>]*href=["']([^"']*fccdl\.in[^"']*)["'][^>]*>(.*?)<\/a>/gi)) {
    const before=clean(page.slice(Math.max(0,match.index-220),match.index)), context=before.slice(-100)+" "+clean(match[2]);
    const date=context.match(/\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(\d{1,2})\s+(20\d{2})\s+Replay\b/i);
    if (!date) continue;
    const parsed=Date.parse(date[1]+" "+date[2]+", "+date[3]+" 21:00:00 GMT-0500");
    if (!Number.isFinite(parsed)||parsed<now.getTime()-Number(config.keep_hours||96)*3600000) continue;
    const link=new URL(decodeEntities(match[1]),source.source_url).href;
    out.push({title:"Bruce's Big Call Replay — "+new Date(parsed).toISOString().slice(0,10),source:"Big Call Universe — official replay archive",link,time:new Date(parsed).toISOString(),kind:"alt",summary:"Original replay link listed in Bruce's official Call Archive. See the WAW call summary for attributed RV-related claims and verification status.",image:"",media:embedFor(link),tg:""});
  }
  return out;
}


async function fetchFeedXml(url) {
  const response=await fetch(url,{headers:{"user-agent":"WideAwakeWire Cloudflare Collector/1.0","accept":"application/rss+xml, application/atom+xml, application/xml, text/xml, */*"},signal:AbortSignal.timeout(12000)});
  if (!response.ok) { const error=new Error("HTTP "+response.status+" from configured feed");error.status=response.status;error.retryAfter=response.headers.get("retry-after");throw error; }
  return response.text();
}
async function discoverFeed(site) {
  const base=/^https?:\/\//i.test(site)?site:"https://"+site;
  try {
    const response=await fetch(base,{headers:{"user-agent":"WideAwakeWire Cloudflare Collector/1.0"},signal:AbortSignal.timeout(10000)});
    if (response.ok) {
      const html=await response.text();
      for (const link of html.match(/<link[^>]+>/gi)||[]) {
        if (!/type=["']application\/(?:rss|atom)\+xml/i.test(link)) continue;
        const href=link.match(/href=["']([^"']+)/i);
        if (href) return new URL(decodeEntities(href[1]),base).href;
      }
    }
  } catch {}
  for (const path of ["/feed/","/feed","/rss.xml","/rss","/feed.xml"]) {
    const url=new URL(path,base).href;
    try { const xml=await fetchFeedXml(url); if (/<(?:rss|feed|rdf:RDF)\b/i.test(xml)) return url; } catch {}
  }
  throw new Error("No feed found for configured site");
}

async function fetchSource(env,source) {
  if (source.source_type === "telegram") return fetchTelegram(env,source,new Date());
  if (source.source_type === "x") return fetchX(source);
  if (source.source_type === "archive") return fetchArchive(source,new Date());
  const config=JSON.parse(source.config_json||"{}");
  let url=source.source_url, lastError=null;
  if (url) {
    try { return parseRss(await fetchFeedXml(url),source,new Date()); }
    catch (error) { lastError=error; if (!config.site) throw error; }
  }
  if (config.site) return parseRss(await fetchFeedXml(await discoverFeed(config.site)),source,new Date());
  throw lastError || new Error("No configured RSS URL");
}
async function recordFailure(env, source, error, now) {
  const count = Number(source.consecutive_failures || 0) + 1;
  const code = Number(error.status || 0);
  const quarantine = code === 429 || code === 403 || code === 404 || count >= 3;
  let minutes = count >= 3 ? Math.min(360, 60 * Math.pow(2, Math.min(count - 3, 3))) : DEFAULT_POLL_MINUTES;
  if (code === 429) minutes = Math.max(360, Math.ceil(Number(error.retryAfter || 360) / 60));
  if (code === 403 || code === 404) minutes = 1440;
  const next = new Date(now.getTime() + minutes * 60000).toISOString();
  const reason = code === 429 ? "RATE_LIMIT" : ((code === 403 || code === 404) ? "ACCESS_OR_ENDPOINT" : (quarantine ? "REPEATED_FAILURE" : null));
  await env.DB.prepare("UPDATE source_state SET consecutive_failures=?,last_failure_at=?,last_error=?,status=?,quarantine_reason=?,disabled_until=?,next_check_at=?,updated_at=? WHERE source_key=?")
    .bind(count, now.toISOString(), String(error.message || error).slice(0, 500), quarantine ? "QUARANTINED" : "FAILING",
      reason, quarantine ? next : null, next, now.toISOString(), source.source_key).run();
}
async function recordSuccess(env, source, items, now) {
  const config = JSON.parse(source.config_json || "{}");
  const keep = Math.max(1, Number(config.keep_hours || 36));
  const pollMinutes=source.telegram_backfill_pending===true?Math.max(1,Number(config.backfill_poll_minutes||1)):Number(config.poll_minutes||DEFAULT_POLL_MINUTES);
  const statements = [];
  for (const item of items) {
    const itemKey = await sha256(source.source_key + "\n" + item.link);
    statements.push(env.DB.prepare(
      "INSERT OR IGNORE INTO news_items(item_key,source_key,section_id,title,link,published_at,kind,summary,image_url,media_json,telegram_post_url,route_section,payload_json,inserted_at,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"
    ).bind(itemKey, source.source_key, item.route_section || source.section_id, item.title, item.link, item.time, item.kind, item.summary,
      item.image, item.media ? JSON.stringify(item.media) : null, item.tg || "", item.route_section || null, JSON.stringify(item), now.toISOString(),
      new Date(now.getTime() + keep * 3600000).toISOString()));
  }
  statements.push(env.DB.prepare("UPDATE source_state SET consecutive_failures=0,last_success_at=?,last_failure_at=NULL,last_error=NULL,quarantine_reason=NULL,disabled_until=NULL,last_item_count=?,next_check_at=?,status='HEALTHY',updated_at=? WHERE source_key=?")
    .bind(now.toISOString(), items.length, new Date(now.getTime() + pollMinutes * 60000).toISOString(),
      now.toISOString(), source.source_key));
  await env.DB.batch(statements);
}
async function hydrateLegacySourceHealth(env, now, config) {
  const marker = await env.DB.prepare("SELECT value_json FROM runtime_meta WHERE key='legacy_source_health_imported'").first();
  if (marker) return;
  const response = await fetch("https://raw.githubusercontent.com/WideAwakeWire/wideawakewire/main/source_health.json", {
    headers: { "user-agent": "WAW-Central-Runtime/1.0" }, signal: AbortSignal.timeout(12000)
  });
  if (!response.ok) throw new Error("Unable to load the latest source-health baseline");
  const state = await response.json();
  const pollByKey = new Map(sourceDescriptors(config).map(source => [source.source_key, source.poll_minutes]));
  const statements = [];
  for (const [key, old] of Object.entries(state || {})) {
    const success = old.last_success || null;
    const disabled = old.disabled_until || null;
    const failures = Number(old.consecutive_failures || 0);
    const status = old.status === "PAUSED" ? "PAUSED" : (old.status === "QUARANTINED" ? "QUARANTINED" : (failures ? "FAILING" : "HEALTHY"));
    let due = disabled;
    if (!due && success) {
      const poll = Number(pollByKey.get(key) || DEFAULT_POLL_MINUTES);
      const at = Date.parse(success);
      due = Number.isFinite(at) ? new Date(Math.max(now.getTime(), at + poll * 60000)).toISOString() : null;
    }
    statements.push(env.DB.prepare("UPDATE source_state SET status=?,consecutive_failures=?,last_success_at=?,last_failure_at=?,last_error=?,disabled_until=?,next_check_at=?,last_item_count=?,quarantine_reason=?,updated_at=? WHERE source_key=?")
      .bind(status, failures, success, old.last_failure || null, old.last_error || null, disabled, due,
        Number(old.last_item_count || 0), old.quarantine_reason || null, now.toISOString(), key));
  }
  for (let i = 0; i < statements.length; i += 50) await env.DB.batch(statements.slice(i, i + 50));
  await env.DB.prepare("INSERT INTO runtime_meta(key,value_json,updated_at) VALUES('legacy_source_health_imported','true',?)").bind(now.toISOString()).run();
}
export async function collectDueSources(env, scheduledAt) {
  if (!env.DB || !env.ASSETS) throw new Error("D1 and ASSETS bindings are required");
  const response = await fetch("https://raw.githubusercontent.com/WideAwakeWire/wideawakewire/main/feeds.json", {
    headers: { "user-agent": "WAW-Central-Runtime/1.0" }, signal: AbortSignal.timeout(12000)
  });
  if (!response.ok) throw new Error("Unable to read feeds.json from the version-control source");
  const configText = await response.text();
  const config = JSON.parse(configText);
  const now = new Date(scheduledAt || Date.now()).toISOString();
  await syncSources(env, configText, config, now);
  await hydrateLegacySourceHealth(env, new Date(now), config);
  const groups=await Promise.all([
    env.DB.prepare("SELECT * FROM source_state WHERE source_type='rss' AND status!='PAUSED' AND (next_check_at IS NULL OR next_check_at<=?) ORDER BY COALESCE(next_check_at,'') LIMIT ?").bind(now,MAX_SOURCES_PER_TICK).all(),
    env.DB.prepare("SELECT * FROM source_state WHERE source_type='telegram' AND status!='PAUSED' AND (next_check_at IS NULL OR next_check_at<=?) ORDER BY COALESCE(next_check_at,'') LIMIT 1").bind(now).all(),
    env.DB.prepare("SELECT * FROM source_state WHERE source_type='x' AND status!='PAUSED' AND (next_check_at IS NULL OR next_check_at<=?) ORDER BY COALESCE(next_check_at,'') LIMIT 1").bind(now).all(),
    env.DB.prepare("SELECT * FROM source_state WHERE source_type='archive' AND status!='PAUSED' AND (next_check_at IS NULL OR next_check_at<=?) ORDER BY COALESCE(next_check_at,'') LIMIT 1").bind(now).all()
  ]);
  const due=[...(groups[0].results||[]),...(groups[1].results||[]),...(groups[2].results||[]),...(groups[3].results||[])];
  let processed=0;
  await Promise.all(due.map(async source=>{
    try {
      const items=await fetchSource(env,source);
      const keep=Number(JSON.parse(source.config_json||"{}").keep_hours||36);
      const filtered=items.filter(item=>Date.parse(item.time)>Date.parse(now)-keep*3600000);
      if (source.section_id === "disclosure") for (const item of filtered) {
        if (!item.explicit_section_label && !isDisclosureStory(item)) item.route_section = "usa";
      }
      await recordSuccess(env,source,filtered,new Date(now));
      processed++;
    } catch (error) { await recordFailure(env,source,error,new Date(now)); }
  }));
  await env.DB.prepare("DELETE FROM news_items WHERE expires_at<?").bind(now).run();
  return {checked:due.length,processed,at:now};
}

const STOP_WORDS=new Set("the and for with from after over says amid into new has have will that this its are was not but".split(" "));
function titleWords(value) {
  return new Set((String(value||"").toLowerCase().match(/[a-z0-9']+/g)||[]).filter(w=>w.length>2&&!STOP_WORDS.has(w)));
}
function groupItems(items,bigThreshold) {
  const groups=[];
  for (const item of [...items].sort((a,b)=>a.time.localeCompare(b.time))) {
    const words=titleWords(item.title), key=item.key||"";
    let target=null;
    for (const group of groups) {
      if (key&&group.keys.has(key)) { target=group; break; }
      if (!key.startsWith("call:")&&! [...group.keys].some(k=>k.startsWith("call:"))&&words.size) {
        const intersection=[...words].filter(w=>group.words.has(w)).length;
        const union=new Set([...words,...group.words]).size;
        if (union&&intersection/union>=0.5) { target=group; break; }
      }
    }
    if (!target) { target={words:new Set(words),keys:new Set(key?[key]:[]),items:[]};groups.push(target); }
    target.items.push(item);
    for (const word of words) target.words.add(word);
    if (key) target.keys.add(key);
  }
  const out=[];
  for (const group of groups) {
    const seen=new Set(), sources=[];
    for (const item of group.items) {
      const sig=item.source+"\\n"+item.link;
      if (seen.has(sig)) continue;
      seen.add(sig);
      sources.push({name:item.source,link:item.link,time:item.time,title:item.title,kind:item.kind||"alt",summary:item.summary||"",image:item.image||"",bullets:item.bullets||[],media:item.media||null,tg:item.tg||""});
    }
    const latest=group.items[group.items.length-1].time;
    const mainstream=new Set(sources.filter(s=>s.kind==="mainstream").map(s=>s.name)).size;
    const hasAlt=sources.some(s=>s.kind==="alt");
    if (!hasAlt&&mainstream<bigThreshold) continue;
    const mediaRank={audio:0,video:0,yt:1,youtube:1,rumble:1,x:2,tg:3};
    const media=sources.map(s=>s.media).filter(Boolean).sort((a,b)=>(mediaRank[a.type]??9)-(mediaRank[b.type]??9))[0]||null;
    out.push({headline:group.items[0].title,time:group.items[0].time,latest,sources,
      summary:sources.find(s=>s.summary)?.summary||"",image:sources.find(s=>s.image)?.image||"",
      bullets:sources.find(s=>s.bullets?.length)?.bullets||[],media,tg:sources.find(s=>s.tg)?.tg||"",big:mainstream>=bigThreshold});
  }
  return out.sort((a,b)=>b.latest.localeCompare(a.latest)).slice(0,150);
}
async function publicJson(path, fallback) {
  try {
    const response=await fetch("https://raw.githubusercontent.com/WideAwakeWire/wideawakewire/main/"+path,
      {headers:{"user-agent":"WAW-Central-Runtime/1.0"},cf:{cacheEverything:true,cacheTtl:300},signal:AbortSignal.timeout(10000)});
    if (!response.ok) return fallback;
    return await response.json();
  } catch { return fallback; }
}
function makeManualGroup(m) {
  const date=m.date, sourceList=m.sources||[{name:m.source||"Summary",link:m.link}];
  const sources=sourceList.map(src=>({name:src.name||"Summary",link:src.link||m.link,time:date,title:m.title,kind:"alt",summary:m.summary||"",image:m.image||"",bullets:m.bullets||[],media:null,tg:m.tg||""}));
  return {headline:m.title,time:date,latest:date,big:false,summary:m.summary||"",image:m.image||"",bullets:m.bullets||[],media:null,tg:m.tg||"",sources};
}
export async function runtimeNews(env) {
  const config=await publicJson("feeds.json",null);
  if (!config?.sections) throw new Error("feeds.json is unavailable");
  const now=new Date(), rows=await env.DB.prepare("SELECT payload_json,section_id,source_key FROM news_items WHERE expires_at>? ORDER BY published_at DESC LIMIT 3000").bind(now.toISOString()).all();
  const telegramOnly = new Set(config.sections.filter(section => section.telegram_only === true).map(section => section.id));
  const allowedSources = new Map();
  for (const source of sourceDescriptors(config)) {
    if (!telegramOnly.has(source.section_id)) continue;
    if (!allowedSources.has(source.section_id)) allowedSources.set(source.section_id, new Set());
    allowedSources.get(source.section_id).add(source.source_key);
  }
  const items=(rows.results||[]).map(row=>{try{return {...JSON.parse(row.payload_json),section_id:row.section_id,source_key:row.source_key}}catch{return null}})
    .filter(item=>item&&(!telegramOnly.has(item.section_id)||allowedSources.get(item.section_id)?.has(item.source_key)));
  const manual=await publicJson("my_summaries.json",[]);
  const brief=await publicJson("rv_daily_summary.json",null);
  const threshold=Number(config.settings?.big_news_min_mainstream||3);
  const sections=config.sections.map(section=>{
    const sectionItems=items.filter(item=>(item.route_section||item.section_id||"")===section.id);
    const groups=groupItems(sectionItems,threshold);
    const custom=section.telegram_only?[]:(manual||[]).filter(m=>m.section===section.id&&m.date&&Date.parse(m.date)<=now.getTime()&&now.getTime()-Date.parse(m.date)<=Number(m.keep_days||14)*86400000).map(makeManualGroup);
    return {id:section.id,name:section.name,enabled:section.enabled===true,groups:[...groups,...custom].sort((a,b)=>b.latest.localeCompare(a.latest)).slice(0,150)};
  });
  return {updated:now.toISOString(),sections,rv_brief:brief};
}

export async function runtimeStatus(env) {
  const [counts, sources, items, meta] = await Promise.all([
    env.DB.prepare("SELECT status,COUNT(*) AS count FROM source_state GROUP BY status").all(),
    env.DB.prepare("SELECT source_key,source_name,source_type,status,consecutive_failures,last_success_at,last_error,last_item_count,next_check_at FROM source_state ORDER BY section_id,source_name").all(),
    env.DB.prepare("SELECT MAX(inserted_at) AS last_item_at,COUNT(*) AS item_count FROM news_items").first(),
    env.DB.prepare("SELECT key,value_json FROM runtime_meta WHERE key IN ('telegram_baseline_complete','telegram_import_offset')").all()
  ]);
  const sourceCounts = {};
  for (const row of counts.results || []) sourceCounts[row.status] = row.count;
  return { checked_at: new Date().toISOString(), source_counts: sourceCounts, sources: sources.results || [], items: items || {}, ledger_import: Object.fromEntries((meta.results || []).map(row => [row.key,row.value_json])) };
}
