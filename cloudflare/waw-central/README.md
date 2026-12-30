# WAW Central Application (Cloudflare Worker)

This is a deliberately small, read-only first milestone for a single WAW operations view.

## What it does
- Serves the WAW website from `docs/` and the central status page at `/central`.
- Checks the public WAW `docs/news.json` feed.
- Reads the latest public GitHub Actions run for `WideAwakeWire/wideawakewire`.
- Exposes the same read-only data as JSON at `/api/status`.
- Summarizes public source-health records, the execution queue, and the latest QO health report.

## What it does not do
- It does not create Cloudflare resources or deploy itself.
- It does not configure billing, purchase services, or require paid features.
- It does not read or store credentials, GitHub tokens, Telegram tokens, or social account data.
- It does not trigger workflows, repair files, publish to Telegram/social platforms, or modify production.
- It does not replace the existing GitHub Actions scheduler or WAW website.

## Free-tier and approval boundary
The Worker uses only basic request handling and outbound fetches. The configuration has no D1, KV, R2, Durable Objects, paid add-ons, custom domain, route, cron trigger, or secret binding. Cloudflare plan limits and current account eligibility must be checked in the dashboard before deployment. Deployment is intentionally not performed by this change.

## Local preview
With a current Wrangler installation:
```sh
npx wrangler dev
```
This command is not run automatically by the repository. Do not deploy until the owner explicitly approves after reviewing the Cloudflare plan and settings.

## Current data sources
The Worker serves the static site from its Cloudflare asset bundle. Frequently updated news pages, RSS/XML feeds, and sitemap are proxied through Cloudflare from public repository files on `main`, so current news does not require a Worker redeploy every 15 minutes. The status API reads public GitHub Actions and operations JSON. The news collector, repair workflows, and Telegram publisher still run in GitHub Actions; those backend jobs have not yet moved to Cloudflare.

## Remaining implementation
Repair-history browsing and the approval inbox are not implemented yet. Keep all state-changing actions behind explicit owner approval and retain the existing WAW operating policy.


## D1 persistence
A free D1 database named `waw-central-runtime` has been created and the initial schema is applied. `wrangler.toml` binds it as `DB`; the deployment workflow applies the checked-in idempotent migration before deploying. The Worker exposes `/api/runtime/status` from D1 and includes a scheduled collection pilot behind the `WAW_RUNTIME_MODE` flag. The flag is `off` by default; set it to `shadow` to run collection without publishing so the pilot does not duplicate the active GitHub collector. Telegram, X, archive ingestion, story grouping, page/RSS generation, Telegram delivery, repair automation, and legacy ledger import are not ported yet.

## Deployment
The repository includes a Cloudflare deployment workflow. It deploys only after a push to `main` that changes the Worker or stable site shell, or when manually dispatched. Add a repository secret named `CLOUDFLARE_API_TOKEN` before enabling the first deployment. Do not commit the token or paste it into chat. The Worker uses the free `waw-central.ckris-mobile.workers.dev` address; no domain or paid binding is configured.
