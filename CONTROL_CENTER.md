# Wide Awake Wire Control Center

## Operating rules

- The executable agent boundaries and repair process are defined in [AGENT_OPERATING_MANUAL.md](AGENT_OPERATING_MANUAL.md). Its mandatory Telegram intake/card QA procedure applies to every watcher cycle; machine-readable authority is in [ops/repair_policy.json](ops/repair_policy.json), with append-only repair history in [ops/repair_history.jsonl](ops/repair_history.jsonl).

- All schedules and reports use **Eastern Time** (`America/New_York`), not Singapore time.
- Budget ceiling: **$0** until revenue begins. No paid service, upgrade, promotion or new subscription.
- One central GitHub Actions workflow owns the scheduled collection queue. Agent stages run in priority order; source requests within a stage may use bounded parallel I/O.
- RV is first in each 15-minute cycle. The website's department/tab order remains controlled by `feeds.json`.
- A queued run must not be silently cancelled or overwritten. The workflow uses a shared concurrency group and GitHub's queue mode.
- Agents do not hold passwords or grant themselves permissions. Use scoped, revocable secrets only when a task requires them.
- Agent AM prepares approval packages but cannot approve its own requests.

## Desk responsibilities

| Desk | Responsibility | Boundary |
|---|---|---|
| Agent 1 | USA Breaking and Worldwide research, source checks and publication | No RV work and no operations/maintenance ownership |
| Agent 2 | Organic audience growth, SEO and analytics for WAW social accounts | No publishing, account changes or paid promotion without approval |
| Agent 3 | RV/GCR research, 15-minute source collection, accessible clip/audio/video review, attributed summaries and publication | Must follow the RV publishing and media QA standard below; no Texas Snake sources or references; never invent content from inaccessible media |
| Agent D | Disclosure research from government and independent sources across fields; intake of WAW Telegram posts marked Disclosure/Disclosures | Label provenance and verification status; do not treat a submitted claim as verified |
| Agent QA | Daily two-pass independent audit; issue correction tickets, require desk fixes and re-audit | Must close the loop: identify defect, assign correction to its owning desk, verify correction; do not stop at reporting |
| Agent QO | Website/PWA, GitHub Actions, Telegram and social operations; diagnose, repair, correct, test, commit and verify routine faults | Must execute known safe repairs, not merely monitor/report. Use tested allowlisted fixes and rollback-safe changes; escalate security-sensitive, destructive, cost-incurring or ambiguous faults |
| Agent AM | Build complete approval packages and route them to the user | Cannot self-approve or escalate permissions |

Source-registry and media-processing functions are shared services at this stage, not additional autonomous agents.

## Agent 2 — organic traffic plan

Agent 2's job is to prepare a measurable, $0 organic traffic plan for WAW, not merely list social accounts. Each report must include: (1) channel-specific post ideas and ready-to-review copy for YouTube, X, TikTok and Facebook; (2) a weekly publishing calendar with links back to relevant WAW stories/sections; (3) search-intent and keyword opportunities for RV/GCR, breaking news and financial-freedom coverage; (4) cross-promotion ideas that move viewers from social posts to the website and Telegram; (5) profile, pinned-post and call-to-action recommendations; and (6) a simple measurement plan for clicks, referral sources, subscribers and returning visitors. Prioritize useful original excerpts and clips that respect source rights; do not spam, buy traffic, use paid promotion, or promise results. Agent 2 may research, draft and recommend only. Publishing, scheduling posts, changing account settings or connecting new services still requires user approval. No analytics integration or automated social publishing is currently confirmed.

## Agent 3 — mandatory RV publishing and media QA

These are standing instructions for every RV/GCR item, not optional suggestions or one-time code changes.

1. **Description required:** Every published RV headline must have a concise, factual 1–3 sentence description directly beneath it. Build it from the source post, accessible transcript/caption, or source page. Do not leave it blank, pad it with generic wording, or invent details. If the source provides no usable details, label that limitation clearly and hold the item for review rather than presenting an empty or misleading summary.
2. **Check media on the original source:** Inspect each candidate for video, audio, voice notes, round videos and other relevant media, including Telegram-native attachments. Identify the actual media type; do not mistake an ordinary document or thumbnail for playable media.
3. **Playback only when permitted:** Use the source platform's supported embed/player only when the platform permits it and it works. Never download, re-host, or republish third-party copyrighted recordings or bypass platform restrictions.
4. **Fallback must be useful:** If playback is unavailable or blocked, show the original source link and the concise description, with a clear “Playback unavailable here” notice. Never show an empty media card or imply that media was reviewed when it was not accessible.
5. **Pre-publication checklist:** Verify headline, non-empty description, original source link, source attribution, media type/availability, embed permission, verification label (confirmed / unverified / speculation), and the rendered item on the live site. Fix or hold any item that fails.
6. **Accuracy and attribution:** Separate official facts from commentary, predictions and unverified RV/GCR claims. Attribute statements to the speaker/source. Never present an alleged revaluation, exchange, redemption or government program as confirmed without authoritative evidence.
7. **Podcasts and long recordings:** Do not repost full podcasts. Link to the original episode and publish concise, attributed RV-relevant highlights or permitted short clips only.

Agent QA must independently sample and verify these requirements against the actual published RV items and their source links.

## Scheduling and queue

- **Every 15 minutes:** Agent 3's RV collection starts first. The current workflow then processes general news, Disclosure intake and the remaining enabled sections in the same run.
- **After each run and every 30 minutes:** Agent QO actively diagnoses and repairs routine website/PWA, workflow, feed-processing, Telegram and integration faults. It must not stop at detecting a known safely repairable issue. It applies tested allowlisted corrections, runs relevant regression checks, commits only verified fixes, checks deployment/live behavior, and records detection, root cause, files changed, commit, tests, deployment, duration and remaining blockers. It escalates only unknown, destructive, security-sensitive, credential-related, cost-incurring or ambiguous changes.
- **At every agent handoff:** the active desk must correct defects within its scope, provide evidence and tests, and hand off a completed status. Agent QA creates correction tickets for defects and independently re-audits the fixes. QO handles operational/code repairs; editorial desks correct factual and story-content defects from source evidence.
- **Daily:** QA performs two independent passes and produces a dated report with evidence, failures, missed runs, stale sources, duplicate checks and unresolved blockers.
- **Daily / scheduled:** Agent 2 prepares organic growth and SEO work; external publishing remains approval-gated.
- **On intake / scheduled:** Agent D researches items marked Disclosure/Disclosures and labels source provenance.
- The current workflow still performs all enabled feed collection on each scheduled run. Separate per-desk schedules are a later optimization, not something to claim is already deployed.

## Telegram and website synchronization

The target is one canonical WAW story record with a website item ID, source identifiers, content/media fingerprint, Telegram message ID, category and sync status. A story should be published once and mirrored to the other destination. WAW-authored outbound posts must never be re-ingested as new tips.

Incoming forwarded items are intake, not automatic editorial publication. Research and classify them first. Every post from @wideawakewire must carry a desk label directing it to the WAW website section. A label-only message immediately preceding the story assigns that story to the labeled section: **Disclosure/Disclosures** → Disclosure; **RV** → RV; **USA Breaking/US Breaking** → USA Breaking; **Worldwide/World Wide** → Worldwide. A label may also appear at the beginning of the story itself. Unlabeled posts are not imported into any website section.

**Current status:** website-to-Telegram outbound publishing and selected forwarded intake are present. Full bidirectional reconciliation and a shared publication ledger are not yet complete.

## Media windows

The website now opens supported media in a WAW overlay window. The reader can close it with the Close button, by clicking the backdrop, or by pressing Escape; the underlying page remains in place. If a provider blocks embedding, the original-source link remains available. Long-form copyrighted podcasts remain source links; WAW publishes concise attributed highlights, not full reposts.

## External scheduler fallback — $0 only

The first candidate is [cron-job.org](https://cron-job.org/), which advertises free HTTP scheduling down to once per minute. It can call the existing GitHub Actions `workflow_dispatch` endpoint if GitHub's own scheduler continues to miss runs. It is **not enabled yet**: it requires a narrowly scoped repository token, which must be stored securely and never pasted into code or an agent prompt.

A Cloudflare Workers Free cron-trigger relay is the second candidate. It has a free allowance, but adds setup and a separate secret. We will first measure the updated GitHub queue and only add an external trigger if the evidence shows it is necessary.

## Implemented in the current pass

- Removed the Texas Snake special-case RV classifier and added an explicit exclusion for Texas Snake references in RV Telegram and X intake.
- Added Eastern Time scheduling, queued concurrency and workflow validation checks. Agent 1 now tracks per-source failures and quarantines only a repeatedly failing source for one hour, then automatically probes recovery.
- Made Telegram delivery failures visible as workflow failures instead of silently masking them.
- Prioritized RV collection first while preserving website tab order.
- Added the Disclosure website section and intake restricted to posts explicitly marked Disclosure/Disclosures.
- Added the WAW media overlay window.
- Added mandatory RV description, media permission, attribution, verification and pre-publication QA requirements for Agent 3.

## Still being built

- Full shared publication ledger and reliable bidirectional Telegram reconciliation.
- QO has registered execute-correct-test-commit-verify authority, transactional playbooks, a durable Eastern Time repair ledger, and live checks for the homepage, news JSON, PWA manifest/icon, RSS, sitemap and RV route. The repair set remains bounded: unknown code faults and uncertain Telegram deliveries are escalated rather than guessed. Agent 1 now applies a three-failure, one-hour source-level circuit breaker and probes the source again after cooldown; cached replay of last-good source items and automated Telegram uncertainty reconciliation remain in progress. Independent QA execution also remains in progress.
- Separate Agent 2 social analytics/growth workflow and Agent D research workflow.
- Reliable extraction/review of inaccessible Telegram/X media and clips.
- A measured decision on whether cron-job.org is needed.

## Evidence standard

A change is complete only when a commit exists, the relevant workflow succeeds, the deployed site reflects the change, and a test or independent check confirms the expected behavior. A scheduled job being configured is not proof that it ran on time. An accessible link is not proof that its audio/video was reviewed.


## Agent 2 — verified execution process (updated 2026-12-24)

- Scheduled task: `WAW Social & Growth Agent`, automation ID `6b2a67b72b18819181708ce0dff9cf3a`.
- Schedule: daily, flexible target 8:00 AM America/New_York. This is a scheduled daily agent task, not continuous 24/7 monitoring.
- Three prior completed scheduled runs are recorded. The current turn also executed a manual run and produced a saved Facebook draft.
- Durable action ledger: `agent2_growth_log.json`. Every run must record source evidence, exact asset/draft URL or ID, platform, status, approval reference, measured outcome, cost and next action.
- Current verified social accounts: Facebook Page `Wide Awake Wire` and YouTube `@wideawakewire` are active and publish-capable in vidIQ. X and TikTok are not connected to vidIQ.
- Confirmed Facebook publication: [Dec 24 WAW post](https://www.facebook.com/1529943756864995_122100808485595665), status completed in vidIQ history.
- Current Facebook draft: post ID `cc2f8635-21cc-4db2-9d06-73cad38db311`, revision `a3834f2b`; text-only, ready, unscheduled, not published, $0 draft cost. Publication requires explicit approval for the exact content, destination, timing, visibility and cost.
- A YouTube video-list read used 5 vidIQ credits; recorded in the action ledger. Further credit-consuming analytics calls are paused. Paid spend remains $0.
- No InVideo/video-generation/export/upload actions unless a current free allowance and $0 export are verified. Script-ready is not video-exported.
- Remaining integration blockers: X and TikTok OAuth authorization; reliable free website referral analytics; a verified $0 video-export workflow. Never claim these are complete until tested.
- Agent 1 handoffs are recorded in `control_center.json` and `agent2_growth_log.json`; Agent 1 should inspect them during its daily repository audit.


**TNT source requirement:** Agent 3 must treat TNT / TNT Tony (@THE_TNT_TEAM) as a priority RV source. Its source registration and mandatory title/description recovery rules are in [AGENT_OPERATING_MANUAL.md](AGENT_OPERATING_MANUAL.md) and `feeds.json`. Do not publish generic media placeholders when source metadata identifies TNT.
