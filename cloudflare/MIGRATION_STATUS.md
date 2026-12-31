# Cloudflare migration status

## Target

Move the WAW website runtime to the free Cloudflare account at `waw-central.ckris-mobile.workers.dev`, keeping GitHub as the source repository and avoiding paid services.

## Current deployment

- The Worker and static site are deployed at the selected `workers.dev` hostname.
- The free D1 database `waw-central-runtime` is bound to the Worker and its schema migrations are applied.
- Worker routes, health endpoints, and the D1-backed runtime news endpoint have passed deployment route checks.
- A one-minute Cron trigger is collecting RSS, Telegram previews, X syndication, and the configured archive source in shadow mode.
- Telegram sent/uncertain/discarded ledger import is running in resumable chunks. Telegram delivery is off until the import baseline is complete and reviewed.
- The Cloudflare API token is stored as a GitHub Actions secret and is not stored in this repository.
- No custom domain is configured; the free `workers.dev` address is the live target.

## Public feed cutover

The public site still serves its canonical `/news.json`, RSS/XML feeds, department pages, and sitemap from GitHub-generated assets proxied through the Worker. The Worker branch now includes a gated D1-backed handler for `/news.json`, `/rss.xml`, and the department XML feeds. Its default `WAW_PUBLIC_FEED_MODE` is `shadow`, so the current public routes remain unchanged until D1 content parity is checked. Department pages and their assets continue to use the static site bundle; those pages can consume the D1 feed after the gate is enabled.

Before enabling the public feed gate, confirm that the Telegram ledger import has completed, compare the D1-backed output with the current public feed, and check RSS validity and section coverage. The sitemap and historical department-page files remain static assets.

## Remaining work

1. Complete and verify the D1 Telegram ledger import.
2. Compare D1 news content, section coverage, retention, summaries, source links, and grouping against the current public feed.
3. Verify the D1-backed JSON and RSS/XML routes, then enable `WAW_PUBLIC_FEED_MODE` when parity is acceptable.
4. Port the freshness watchdog and bounded repair workflows to Cloudflare scheduled services, with recovery behavior verified.
5. Verify mobile/PWA behavior, sitemap coverage, route caching, and update cadence on the live Worker.
6. Keep GitHub as the source repository and CI system. Retire the old scheduled runtime only after Cloudflare has passed the verification period.

## Existing runtime inventory

- `fetch_news.py` collects configured sources using Python concurrency and optional `yt-dlp` subprocess work.
- `source_health.py` maintains source health and cooldown state.
- `telegram_publish.py` publishes generated news and maintains delivery ledgers.
- `.github/workflows/update.yml` currently runs the existing collection and Telegram publishing pipeline.
- `.github/workflows/freshness-watchdog.yml` checks freshness and dispatches recovery.
- `.github/workflows/qo-repairman.yml` runs health checks, bounded repairs, and writes repair history.

The Worker collector provides a Worker-compatible path for RSS, Telegram public previews, X syndication, and the configured archive source. Full Python collector parity, including subprocess-based media work, is not yet complete.

## Access and cost boundaries

- Use only the existing free Cloudflare resources. Do not add paid services or enable billing.
- Never commit or paste the Cloudflare API token.
- Keep the existing GitHub Actions and Telegram credentials until each replacement path is configured and verified.

## D1 persistence contract

`cloudflare/schema.sql` defines persistent source health, raw source items, Telegram delivery states, execution queue records, repair history, and runtime migration metadata. Telegram delivery states include `SENDING`, `SENT`, `UNCERTAIN`, `DISCARDED`, and `FAILED`; ambiguous sends remain held from automatic replay. The second schema migration adds `SENDING` and `FAILED` while preserving existing ledger rows.
