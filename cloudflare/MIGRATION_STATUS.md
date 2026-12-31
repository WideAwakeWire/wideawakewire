# Cloudflare migration status

## Current deployment

- The Worker and static site are deployed at `waw-central.ckris-mobile.workers.dev`.
- The free D1 database `waw-central-runtime` is bound to the Worker and its schema migrations are applied.
- Worker route checks passed after deployment.
- A one-minute Cron trigger collects RSS, Telegram public previews, X syndication, and the configured archive source.
- The Telegram sent/uncertain/discarded ledger import completed. The runtime status reported `telegram_baseline_complete=true` and import offset `6000`.
- Telegram delivery remains off in the Cloudflare Worker while its publishing path is reviewed.
- No custom domain is configured; the free `workers.dev` hostname is the live target.

## Public feed cutover

The Cloudflare Worker now serves canonical `/news.json`, `/rss.xml`, and the department RSS/XML feeds from D1. Before the cutover, the runtime and public feed summaries had the same 10 sections and similar coverage (389 D1 groups and 394 current public groups); the newest timestamps aligned across sections. Public feed mode is enabled for these Worker routes.

The home page and department pages remain static site assets served by the Worker. They consume the canonical `/news.json` feed. The sitemap and historical department-page files remain static assets.

## Remaining work

1. Verify the live JSON, aggregate RSS, department RSS, mobile/PWA behavior, sitemap, caching, and update cadence after the cutover.
2. Continue checking source health and the D1 feed for collection gaps and inaccessible upstream sources.
3. Port freshness recovery and bounded repair workflows to Cloudflare scheduled services, then verify their recovery behavior.
4. Review Telegram publishing parity and delivery safety before enabling Cloudflare sends.
5. Keep GitHub as the source repository and CI system. Retire the existing GitHub scheduled runtime only after Cloudflare collection, recovery, and publishing have passed a verification period.

## Existing runtime inventory

- `fetch_news.py` collects configured sources using Python concurrency and optional `yt-dlp` subprocess work.
- `source_health.py` maintains source health and cooldown state.
- `telegram_publish.py` publishes generated news and maintains delivery ledgers.
- `.github/workflows/update.yml` still runs the existing collection and Telegram publishing pipeline.
- `.github/workflows/freshness-watchdog.yml` checks freshness and dispatches recovery.
- `.github/workflows/qo-repairman.yml` runs health checks, bounded repairs, and writes repair history.

The Worker collector provides the Cloudflare path for RSS, Telegram public previews, X syndication, and the configured archive source. Full Python collector parity, including subprocess-based media work, is not yet complete.

## Access and cost boundaries

- Use only the existing free Cloudflare resources. Do not add paid services or enable billing.
- Never commit or paste the Cloudflare API token.
- Keep the existing GitHub Actions and Telegram credentials until each replacement path is configured and verified.

## D1 persistence contract

`cloudflare/schema.sql` defines persistent source health, raw source items, Telegram delivery states, execution queue records, repair history, and runtime migration metadata. Telegram delivery states include `SENDING`, `SENT`, `UNCERTAIN`, `DISCARDED`, and `FAILED`; ambiguous sends remain held from automatic replay. The second schema migration adds `SENDING` and `FAILED` while preserving existing ledger rows.
