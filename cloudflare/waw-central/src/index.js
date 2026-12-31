import { collectDueSources, runtimeNews, runtimeStatus } from "./collector.js";
import { deliverTelegramDigest, importLegacyLedgersChunk } from "./telegram.js";

const SITE_NEWS = "https://raw.githubusercontent.com/WideAwakeWire/wideawakewire/main/docs/news.json";
const RUNS_API = "https://api.github.com/repos/WideAwakeWire/wideawakewire/actions/runs?per_page=1";
const SOURCE_HEALTH = "https://raw.githubusercontent.com/WideAwakeWire/wideawakewire/main/source_health.json";
const EXECUTION_QUEUE = "https://raw.githubusercontent.com/WideAwakeWire/wideawakewire/main/ops/continuous_execution_queue.json";
const LATEST_HEALTH = "https://raw.githubusercontent.com/WideAwakeWire/wideawakewire/main/ops/qo_health_report.json";
const DYNAMIC_ASSETS = {
  "/news.json": "docs/news.json",
  "/rss.xml": "docs/rss.xml", "/rv.xml": "docs/rv.xml", "/usa.xml": "docs/usa.xml",
  "/world.xml": "docs/world.xml", "/wealth.xml": "docs/wealth.xml",
  "/disclosure.xml": "docs/disclosure.xml", "/investigations.xml": "docs/investigations.xml",
  "/sitemap.xml": "docs/sitemap.xml",
  "/rv": "docs/rv/index.html", "/rv/": "docs/rv/index.html", "/rv/index.html": "docs/rv/index.html",
  "/usa": "docs/usa/index.html", "/usa/": "docs/usa/index.html", "/usa/index.html": "docs/usa/index.html",
  "/world": "docs/world/index.html", "/world/": "docs/world/index.html", "/world/index.html": "docs/world/index.html",
  "/wealth": "docs/wealth/index.html", "/wealth/": "docs/wealth/index.html", "/wealth/index.html": "docs/wealth/index.html",
  "/disclosure": "docs/disclosure/index.html", "/disclosure/": "docs/disclosure/index.html", "/disclosure/index.html": "docs/disclosure/index.html",
  "/investigations": "docs/investigations/index.html", "/investigations/": "docs/investigations/index.html", "/investigations/index.html": "docs/investigations/index.html"
};

const PAGE = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>WAW Central</title><style>
:root{color-scheme:dark;--bg:#0b1420;--panel:#142235;--line:#2b4058;--ink:#edf3fa;--muted:#9fb1c5;--blue:#76a7ff;--green:#53d49a;--amber:#f5c66b;--red:#ff7777}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,sans-serif}
header{padding:24px max(20px,calc((100vw - 1080px)/2));border-bottom:1px solid var(--line);background:#101d2d}
h1{margin:0;font-size:27px;letter-spacing:.02em}header p{margin:5px 0 0;color:var(--muted)}
main{max-width:1080px;margin:26px auto;padding:0 20px}.notice{padding:12px 14px;border:1px solid #806a37;background:#302a1b;border-radius:10px;color:#f4d99b;margin-bottom:18px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px}.card{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:17px;min-height:130px}
.label{font-size:12px;text-transform:uppercase;letter-spacing:.1em;color:var(--muted)}.value{font-size:21px;font-weight:700;margin:8px 0}.detail{color:var(--muted);font-size:13px;overflow-wrap:anywhere}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--amber);margin-right:8px}.ok{background:var(--green)}.bad{background:var(--red)}
section{margin-top:25px}h2{font-size:17px}a{color:var(--blue)}.links{display:flex;gap:18px;flex-wrap:wrap}
footer{max-width:1080px;margin:30px auto;padding:0 20px 28px;color:var(--muted);font-size:12px}
button{background:#203b5b;color:var(--ink);border:1px solid #45658a;border-radius:8px;padding:9px 13px;font:inherit;cursor:pointer}
</style></head><body><header><h1>WIDE AWAKE WIRE · CENTRAL</h1><p>One operations view for the WAW newsroom and publishing system</p></header>
<main><div class="notice"><strong>Read-only preview.</strong> This view reads public service and operations summaries only. It does not trigger jobs, publish posts, change accounts, or access secrets.</div>
<div class="grid">
<article class="card"><div class="label">Website news feed</div><div class="value" id="site">Checking…</div><div class="detail" id="siteDetail">Reading the public WAW news feed</div></article>
<article class="card"><div class="label">GitHub automation</div><div class="value" id="workflow">Checking…</div><div class="detail" id="workflowDetail">Reading the latest public Actions run</div></article>
<article class="card"><div class="label">Source health</div><div class="value" id="sources">Checking…</div><div class="detail" id="sourcesDetail">Reading public source-health summary</div></article>
<article class="card"><div class="label">Execution queue</div><div class="value" id="queue">Checking…</div><div class="detail" id="queueDetail">Reading public operations queue</div></article>
<article class="card"><div class="label">Latest operations check</div><div class="value" id="ops">Checking…</div><div class="detail" id="opsDetail">Reading the latest public health report</div></article>
<article class="card"><div class="label">Last news update</div><div class="value" id="updated">—</div><div class="detail" id="age">Awaiting feed response</div></article>
<article class="card"><div class="label">Operating boundary</div><div class="value">$0 · Read-only</div><div class="detail">No billing, credentials, social publishing, or deployment actions</div></article>
</div>
<section><h2>WAW destinations</h2><div class="links"><a href="/" target="_blank" rel="noopener">Live website</a><a href="https://github.com/WideAwakeWire/wideawakewire/actions" target="_blank" rel="noopener">GitHub Actions</a><a href="https://github.com/WideAwakeWire/wideawakewire" target="_blank" rel="noopener">Source repository</a></div></section>
<section><button id="refresh">Refresh status</button> <span class="detail" id="checked"></span></section>
</main><footer>WAW Central preview · Read-only monitoring · All operational changes remain approval-gated.</footer>
<script>
const el=id=>document.getElementById(id);
function mark(id,good){el(id).innerHTML='<span class="dot '+(good?'ok':'bad')+'"></span>'+ (good?'Operational':'Needs attention');}
async function load(){
 el('site').textContent='Checking…';el('workflow').textContent='Checking…';
 try{
  const r=await fetch('/api/status',{cache:'no-store'});if(!r.ok)throw new Error('Status endpoint '+r.status);
  const d=await r.json();
  mark('site',d.website.ok);el('siteDetail').textContent=d.website.detail;
  mark('workflow',d.github.ok);el('workflowDetail').textContent=d.github.detail;
  const sh=d.operations.source_health;
  el('sources').textContent=sh.available?(sh.issues+' issues / '+sh.total+' sources'):'Unavailable';
  el('sourcesDetail').textContent=sh.available?(sh.healthy+' healthy'+(sh.updated?' · latest success '+sh.updated:'') ):sh.detail;
  const q=d.operations.queue;
  el('queue').textContent=q.available?(q.active+' active / '+q.total+' items'):'Unavailable';
  el('queueDetail').textContent=q.available?(q.updated?'Updated '+q.updated:'Queue summary loaded'):q.detail;
  const op=d.operations.latest_report;
  el('ops').textContent=op.available?(op.result||'Available'):'Unavailable';
  el('opsDetail').textContent=op.available?(op.timestamp||'Latest report loaded')+(op.source_faults===null?'':' · '+op.source_faults+' source faults'):op.detail;
  el('updated').textContent=d.news.updated||'Unavailable';el('age').textContent=d.news.age_minutes===null?'No timestamp available':d.news.age_minutes+' minutes since last update';
  el('checked').textContent='Checked '+new Date(d.checked_at).toLocaleString();
 }catch(e){el('site').textContent='Unavailable';el('workflow').textContent='Unavailable';el('sources').textContent='Unavailable';el('queue').textContent='Unavailable';el('ops').textContent='Unavailable';el('siteDetail').textContent=e.message;el('workflowDetail').textContent='Could not load status';el('sourcesDetail').textContent='Could not load status';el('queueDetail').textContent='Could not load status';el('opsDetail').textContent='Could not load status';}
}
el('refresh').addEventListener('click',load);load();
</script></body></html>`;

function json(data, status = 200) {
  return new Response(JSON.stringify(data, null, 2), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", "x-content-type-options": "nosniff" }
  });
}

const PUBLIC_XML_SECTIONS = new Map([["/rv.xml","rv"],["/usa.xml","usa"],["/world.xml","world"],["/wealth.xml","wealth"],["/disclosure.xml","disclosure"],["/investigations.xml","investigations"]]);
function xmlText(value) { return String(value || "").replace(/[&<>"']/g, char => ({ "&":"&amp;", "<":"&lt;", ">":"&gt;", "\"":"&quot;", "'":"&apos;" }[char])); }
function runtimeRss(news, sectionId) {
  const sections = (news.sections || []).filter(section => !sectionId || section.id === sectionId);
  const groups = sections.flatMap(section => (section.groups || []).map(group => ({ section, group }))).slice(0, 300);
  const title = sectionId ? (sections[0]?.name || sectionId) + " — Wide Awake Wire" : "Wide Awake Wire — Latest News";
  const items = groups.map(({ section, group }) => {
    const source = (group.sources || [])[0] || {};
    const url = source.link || "https://waw-central.ckris-mobile.workers.dev/?section=" + encodeURIComponent(section.id);
    const summary = [group.summary, (group.sources || []).map(item => item.source || item.name).filter(Boolean).join(", ") ? "Sources: " + (group.sources || []).map(item => item.source || item.name).filter(Boolean).join(", ") : ""].filter(Boolean).join(" | ");
    const published = new Date(group.latest || group.time || news.updated);
    return "<item><title>" + xmlText(group.headline) + "</title><link>" + xmlText(url) + "</link><description>" + xmlText(summary) + "</description><guid isPermaLink=\"false\">" + xmlText(url) + "</guid>" + (Number.isFinite(published.getTime()) ? "<pubDate>" + published.toUTCString() + "</pubDate>" : "") + "<category>" + xmlText(section.name) + "</category></item>";
  }).join("");
  const updated = new Date(news.updated || Date.now());
  return "<?xml version=\"1.0\" encoding=\"utf-8\"?><rss version=\"2.0\"><channel><title>" + xmlText(title) + "</title><link>https://waw-central.ckris-mobile.workers.dev/</link><description>Live headlines from Wide Awake Wire.</description><language>en-us</language><lastBuildDate>" + updated.toUTCString() + "</lastBuildDate>" + items + "</channel></rss>";
}
async function publicFeedResponse(request, env, pathname) {
  const news = await runtimeNews(env);
  if (pathname === "/news.json") return json(news);
  const sectionId = PUBLIC_XML_SECTIONS.get(pathname);
  const xml = runtimeRss(news, sectionId);
  return new Response(request.method === "HEAD" ? null : xml, { headers: { "content-type": "application/rss+xml; charset=utf-8", "cache-control": "public, max-age=60", "x-content-type-options": "nosniff" } });
}

async function checkedFetch(url, headers = {}) {
  try {
    const response = await fetch(url, { headers, cf: { cacheTtl: 0, cacheEverything: false } });
    if (!response.ok) return { ok: false, detail: "HTTP " + response.status };
    return { ok: true, response };
  } catch (error) {
    return { ok: false, detail: String(error).slice(0, 180) };
  }
}

async function status() {
  const [siteResult, githubResult, sourceResult, queueResult, healthResult] = await Promise.all([
    checkedFetch(SITE_NEWS),
    checkedFetch(RUNS_API, { "accept": "application/vnd.github+json", "user-agent": "WAW-Central-ReadOnly" }),
    checkedFetch(SOURCE_HEALTH),
    checkedFetch(EXECUTION_QUEUE),
    checkedFetch(LATEST_HEALTH)
  ]);
  let news = { updated: null, age_minutes: null };
  let website = { ok: false, detail: siteResult.detail || "Feed unavailable" };
  if (siteResult.ok) {
    try {
      const payload = await siteResult.response.json();
      const updated = payload.updated || payload.generated_at || payload.timestamp || null;
      let age = null;
      if (updated) {
        const parsed = Date.parse(updated);
        if (Number.isFinite(parsed)) age = Math.max(0, Math.round((Date.now() - parsed) / 60000));
      }
      news = { updated, age_minutes: age };
      website = { ok: true, detail: "Public news.json responds successfully" };
    } catch {
      website = { ok: false, detail: "Feed responded but was not valid JSON" };
    }
  }
  let github = { ok: false, detail: githubResult.detail || "Actions status unavailable" };
  if (githubResult.ok) {
    try {
      const payload = await githubResult.response.json();
      const run = payload.workflow_runs && payload.workflow_runs[0];
      github = run
        ? { ok: run.conclusion === "success" || run.status === "in_progress" || run.status === "queued",
            detail: run.name + " · " + run.status + (run.conclusion ? " / " + run.conclusion : "") }
        : { ok: false, detail: "No public workflow runs returned" };
    } catch {
      github = { ok: false, detail: "GitHub response could not be parsed" };
    }
  }
  const operations = {
    source_health: { available: false, total: 0, healthy: 0, issues: 0, updated: null, detail: sourceResult.detail || "Source-health data unavailable" },
    queue: { available: false, total: 0, active: 0, updated: null, detail: queueResult.detail || "Execution queue unavailable" },
    latest_report: { available: false, result: null, timestamp: null, source_faults: null, detail: healthResult.detail || "Operations report unavailable" }
  };
  if (sourceResult.ok) {
    try {
      const sources = await sourceResult.response.json();
      const records = Object.values(sources).filter(value => value && typeof value === "object");
      const healthy = records.filter(value => String(value.status || "").toUpperCase() === "HEALTHY").length;
      const timestamps = records.map(value => Date.parse(value.last_success || "")).filter(Number.isFinite);
      operations.source_health = {
        available: true, total: records.length, healthy, issues: records.length - healthy,
        updated: timestamps.length ? new Date(Math.max(...timestamps)).toISOString() : null, detail: null
      };
    } catch { operations.source_health.detail = "Source-health data could not be parsed"; }
  }
  if (queueResult.ok) {
    try {
      const payload = await queueResult.response.json();
      const items = Array.isArray(payload.items) ? payload.items : [];
      const terminal = new Set(["complete", "completed", "closed", "done"]);
      operations.queue = {
        available: true, total: items.length,
        active: items.filter(item => !terminal.has(String(item.status || "").toLowerCase())).length,
        updated: payload.updated_at_et || payload.updated_at || null, detail: null
      };
    } catch { operations.queue.detail = "Execution queue could not be parsed"; }
  }
  if (healthResult.ok) {
    try {
      const report = await healthResult.response.json();
      operations.latest_report = {
        available: true, result: report.result || null,
        timestamp: report.timestamp_et || null,
        source_faults: Array.isArray(report.source_faults) ? report.source_faults.length : null, detail: null
      };
    } catch { operations.latest_report.detail = "Operations report could not be parsed"; }
  }
  return { checked_at: new Date().toISOString(), website, github, news, operations };
}

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil((async () => {
      if (env.WAW_RUNTIME_MODE === "shadow") await collectDueSources(env, event.scheduledTime);
      if (env.WAW_LEDGER_IMPORT_MODE === "enabled") await importLegacyLedgersChunk(env);
      if (env.WAW_TELEGRAM_PUBLISH_MODE === "enabled") await deliverTelegramDigest(env);
    })());
  },
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method !== "GET" && request.method !== "HEAD") return new Response("Method not allowed", { status: 405 });
    if (env.WAW_PUBLIC_FEED_MODE === "enabled" && (url.pathname === "/news.json" || url.pathname === "/rss.xml" || PUBLIC_XML_SECTIONS.has(url.pathname))) return publicFeedResponse(request, env, url.pathname);
    if (url.pathname === "/api/status") return json(await status());
    if (url.pathname === "/api/runtime/status") return json(await runtimeStatus(env));
    if (url.pathname === "/api/runtime/news.json") return json(await runtimeNews(env));
    if (url.pathname === "/central" || url.pathname.startsWith("/central/")) return new Response(PAGE, {
      headers: {
        "content-type": "text/html; charset=utf-8",
        "cache-control": "no-store",
        "x-content-type-options": "nosniff",
        "referrer-policy": "no-referrer",
        "content-security-policy": "default-src 'self'; connect-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'"
      }
    });
    const assetPath = DYNAMIC_ASSETS[url.pathname];
    if (assetPath) {
      const upstream = await fetch("https://raw.githubusercontent.com/WideAwakeWire/wideawakewire/main/" + assetPath, {
        method: request.method,
        headers: { "user-agent": "WAW-Central-ReadOnly" },
        cf: { cacheEverything: true, cacheTtl: 60 }
      });
      const headers = new Headers(upstream.headers);
      const contentType = assetPath.endsWith(".html") ? "text/html; charset=utf-8" : (assetPath.endsWith(".xml") ? "application/xml; charset=utf-8" : null);
      if (contentType) headers.set("content-type", contentType);
      headers.set("cache-control", "public, max-age=60");
      headers.set("x-content-type-options", "nosniff");
      headers.delete("content-length");
      headers.delete("content-encoding");
      const body = await upstream.text();
      const publicBody = body.replaceAll(
        "https://wideawakewire.github.io/wideawakewire",
        "https://waw-central.ckris-mobile.workers.dev"
      );
      return new Response(publicBody, { status: upstream.status, headers });
    }
    return env.ASSETS.fetch(request);
  }
};
