const API = "https://api.telegram.org";
const DESTINATION_CHAT_ID = "@breaking911_911"; // Sole WAW outbound channel; never send to the community chat.

function escapeHtml(value) {
  return String(value || "").replace(/[&<>"]/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[ch]));
}
function htmlFor(group) {
  const lines = ["<b>" + escapeHtml(group.headline) + "</b>"];
  const summary = String(group.summary || "").trim().slice(0, 850);
  if (summary) lines.push(escapeHtml(summary));
  const sources = (group.sources || []).slice(0, 4);
  if (sources.length) lines.push(sources.map(s => '<a href="' + escapeHtml(s.link) + '">' + escapeHtml(s.name || "Source") + "</a>").join(" · "));
  return lines.join("\n\n");
}
async function storyKey(link) {
  const bytes = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(String(link || "")));
  return [...new Uint8Array(bytes)].map(n => n.toString(16).padStart(2, "0")).join("");
}
async function claim(db, group, now) {
  const firstLink = group.sources?.[0]?.link || "";
  if (!firstLink) return null;
  const key = await storyKey(firstLink);
  const result = await db.prepare(
    "INSERT OR IGNORE INTO telegram_deliveries(story_key,status,headline,link,first_seen_at,last_attempt_at) VALUES(?,'SENDING',?,?,?,?)"
  ).bind(key, group.headline, firstLink, now, now).run();
  return result.meta?.changes ? key : null;
}
async function finish(db, key, status, reason = "", messageId = null) {
  await db.prepare("UPDATE telegram_deliveries SET status=?,reason=?,message_id=?,resolved_at=? WHERE story_key=? AND status='SENDING'")
    .bind(status, reason.slice(0, 500), messageId, new Date().toISOString(), key).run();
}

export async function importLegacyLedgersChunk(env) {
  const marker = await env.DB.prepare("SELECT value_json FROM runtime_meta WHERE key='telegram_baseline_complete'").first();
  if (marker?.value_json === "true") return { done: true, imported: 0 };
  const offsetRow = await env.DB.prepare("SELECT value_json FROM runtime_meta WHERE key='telegram_import_offset'").first();
  const offset = Number(offsetRow?.value_json || 0);
  const base = "https://raw.githubusercontent.com/WideAwakeWire/wideawakewire/main/";
  const [sentRes, uncertainRes, discardedRes] = await Promise.all([
    fetch(base + "telegram_sent.json"), fetch(base + "telegram_uncertain.json"), fetch(base + "telegram_discarded.json")
  ]);
  if (!sentRes.ok || !uncertainRes.ok || !discardedRes.ok) throw new Error("Legacy Telegram ledger fetch failed");
  const [sent, uncertain, discarded] = await Promise.all([sentRes.json(), uncertainRes.json(), discardedRes.json()]);
  const rows = [
    ...Object.entries(sent).map(([key, date]) => ({key,status:"SENT",headline:"Legacy sent story",link:"",first:date,last:date,resolved:date,reason:"Imported from telegram_sent.json"})),
    ...Object.entries(uncertain).map(([key, item]) => ({key,status:"UNCERTAIN",headline:item.headline||"Legacy uncertain story",link:item.link||"",first:item.recorded_at||new Date().toISOString(),last:item.recorded_at||null,resolved:item.recorded_at||null,reason:item.reason||"Imported from telegram_uncertain.json"})),
    ...Object.entries(discarded).map(([key, item]) => ({key,status:"DISCARDED",headline:item.headline||"Legacy discarded story",link:item.link||"",first:item.discarded_at||new Date().toISOString(),last:item.discarded_at||null,resolved:item.discarded_at||null,reason:item.reason||"Imported from telegram_discarded.json"}))
  ];
  const chunk = rows.slice(offset, offset + 100);
  if (chunk.length) {
    const stmts = chunk.map(row => env.DB.prepare(
      "INSERT OR IGNORE INTO telegram_deliveries(story_key,status,headline,link,first_seen_at,last_attempt_at,resolved_at,reason) VALUES(?,?,?,?,?,?,?,?)"
    ).bind(row.key,row.status,row.headline,row.link,row.first,row.last,row.resolved,String(row.reason||"").slice(0,500)));
    await env.DB.batch(stmts);
  }
  const next = offset + chunk.length;
  const done = next >= rows.length;
  if (done) {
    await env.DB.prepare("INSERT INTO runtime_meta(key,value_json,updated_at) VALUES('telegram_baseline_complete','true',?) ON CONFLICT(key) DO UPDATE SET value_json='true',updated_at=excluded.updated_at").bind(new Date().toISOString()).run();
  } else {
    await env.DB.prepare("INSERT INTO runtime_meta(key,value_json,updated_at) VALUES('telegram_import_offset',?,?) ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json,updated_at=excluded.updated_at").bind(String(next),new Date().toISOString()).run();
  }
  return { done, imported: chunk.length, total: rows.length, next_offset: next };
}

export async function deliverTelegramDigest(env) {
  if (!env.TELEGRAM_BOT_TOKEN) return { sent: false, reason: "Telegram bot token secret missing" };
  const baseline = await env.DB.prepare("SELECT value_json FROM runtime_meta WHERE key='telegram_baseline_complete'").first();
  if (baseline?.value_json !== "true") return { sent: false, reason: "legacy ledger import not confirmed" };

  const payload = await (await import("./collector.js")).runtimeNews(env);
  const groups = (payload.sections || []).flatMap(section => section.groups || [])
    .filter(group => group.sources?.length && group.headline)
    .sort((a, b) => String(a.latest || a.time).localeCompare(String(b.latest || b.time)));
  for (const group of groups.slice(-80)) {
    const now = new Date().toISOString();
    const key = await claim(env.DB, group, now);
    if (!key) continue;
    try {
      const response = await fetch(API + "/bot" + env.TELEGRAM_BOT_TOKEN + "/sendMessage", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ chat_id: DESTINATION_CHAT_ID, text: htmlFor(group), parse_mode: "HTML", disable_web_page_preview: false }),
        signal: AbortSignal.timeout(12000)
      });
      let result = null;
      try { result = await response.json(); } catch {}
      if (response.ok && result?.ok) {
        await finish(env.DB, key, "SENT", "", String(result.result?.message_id || ""));
        return { sent: true, headline: group.headline };
      }
      const status = response.status === 429 ? "FAILED" : "FAILED";
      await finish(env.DB, key, status, "Telegram HTTP " + response.status + ": " + JSON.stringify(result || {}).slice(0, 400));
      return { sent: false, reason: "telegram rejected message", status: response.status };
    } catch (error) {
      await finish(env.DB, key, "UNCERTAIN", "Network outcome unknown: " + String(error));
      return { sent: false, reason: "ambiguous delivery; held to prevent duplicate" };
    }
  }
  return { sent: false, reason: "no unprocessed eligible stories" };
}
