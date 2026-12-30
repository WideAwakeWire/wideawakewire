# Cloudflare migration status

## Target

Move the public WAW website and its operating services to the free Cloudflare account at `waw-central.ckris-mobile.workers.dev`. Keep the existing GitHub repository as the version-control source and preserve the existing site until Cloudflare is deployed and verified.

## Inventory

- Static website files and generated department pages live in `docs/`.
- `fetch_news.py` collects RSS, Telegram, X, and other configured source data. It uses Python concurrency and optional `yt-dlp` subprocess work.
- `source_health.py` maintains feed health and cooldown state.
- `telegram_publish.py` publishes the generated news with sent, uncertain, and discarded delivery ledgers.
- `.github/workflows/update.yml` runs the collection and Telegram publishing pipeline every 15 minutes.
- `.github/workflows/freshness-watchdog.yml` checks freshness and dispatches recovery.
- `.github/workflows/qo-repairman.yml` runs health checks, bounded repairs, and writes repair history.
- Telegram credentials are stored as GitHub Actions secrets today. The free D1 runtime database has been created and its schema applied. No WAW Worker has been deployed, and no custom domain is configured.

## Prepared in this branch

- Cloudflare Worker static assets point at `docs/`.
- The Worker serves the home site and a read-only operations dashboard at `/central`.
- Live news JSON, RSS/XML, department pages, and the sitemap are proxied through Cloudflare from public repository files, with a 60-second edge cache. The existing 15-minute data updates remain fresh without redeploying the Worker for every feed run.
- The dashboard reads source-health, execution-queue, and latest QO report summaries.
- The D1 binding and `/api/runtime/status` endpoint are prepared. The Worker ports RSS, Telegram public previews, X syndication, and the configured archive source into D1. Cron collection runs in shadow mode; the public site still reads the existing GitHub-generated feed during validation.
- Canonical links and generated feed links target the chosen workers.dev address.
- A gated GitHub Actions deployment workflow is prepared. It requires a `CLOUDFLARE_API_TOKEN` repository secret and runs route checks after deployment.

## Remaining migration work

1. Deploy the site shell and Worker, verify all routes and mobile/PWA behavior, and keep GitHub Pages available during the cutover. The Worker is not deployed yet.
2. Created the free D1 database `waw-central-runtime` and applied the initial schema. The Wrangler binding and repeatable migration are prepared in this branch; the live Worker does not use D1 yet.
3. Finish the Cloudflare collection port. The D1 collector and grouping output are present behind `/api/runtime/news.json`. Canonical `/news.json`, XML feeds, department pages, and sitemap still use GitHub-generated assets pending parity review and cutover. The existing Python collector uses subprocess-based `yt-dlp` and thread-based concurrency, so those paths need Worker-compatible replacements.
4. Port freshness recovery and bounded repair workflows to Cloudflare Cron/Workers.
5. A resumable D1 importer now copies the sent, uncertain, and discarded ledgers in 100-row chunks. Telegram sending is guarded by the completed-baseline marker and is off by default. Import and send modes must be enabled only after deployment and reviewed.
6. Replace GitHub Pages health checks with live Cloudflare checks; then confirm the site, RSS, sitemap, PWA, update cadence, recovery, and Telegram behavior.
7. Keep GitHub as the code repository and run CI there. Retire the old scheduled runtime only after Cloudflare has passed the verification period.

## Access and cost boundaries

- The free D1 database `waw-central-runtime` exists and the initial schema has been applied. The Worker has not been deployed.
- No domain is connected; the selected free workers.dev hostname is used.
- A Worker project is defined in the repository but has not been deployed.
- The deployment workflow needs a Cloudflare API token stored as a GitHub Actions secret. Never commit the token or paste it into chat.
- Do not add paid services or enable billing. Stop if Cloudflare requires a paid plan for a needed feature.
- The existing GitHub Actions and Telegram credentials stay in place until their replacements are configured and verified.


## D1 persistence contract prepared

`cloudflare/schema.sql` defines the persistent records the Worker migration must preserve:

- Per-source health, cooldown, polling schedule, and last successful item count.
- Telegram delivery states include `SENDING`, `SENT`, `UNCERTAIN`, `DISCARDED`, and `FAILED`; the sender never replays an ambiguous send.
- Raw source items with section, source, time, summary, media, and Telegram references.
- Telegram delivery outcomes with separate `SENT`, `UNCERTAIN`, and `DISCARDED` states. Uncertain sends remain held from automatic replay.
- Bounded execution queue and append-only repair history.
- Runtime metadata for migration baselines and scheduled collection cursors.

The initial schema has been applied in Cloudflare. The repository adds a second migration for `SENDING` and `FAILED` delivery states while preserving existing ledger rows. Collection and delivery code is prepared, but Worker deployment, ledger import, canonical feed/page parity, recovery/repair workflow parity, and live verification remain outstanding. The repository migration repeats the `CREATE IF NOT EXISTS` statements so the first Wrangler migration can safely register the schema that was applied in the dashboard.
