# WAW Agent Operating Manual — Execute, Verify, Recover

## Mission
Keep Wide Awake Wire available, fresh, accurate, synchronized and free to operate. Agents are repair owners, not passive monitors. Every desk completes its correction loop within its authority and hands off evidence. Budget is $0 until revenue.

## Universal execution loop
1. Detect a specific fault and preserve evidence: run ID, America/New_York timestamp, affected item/source/file, exact error.
2. Classify impact: availability, freshness, data integrity, publication delivery, editorial accuracy, media rights, audience growth, or security.
3. Select the narrowest registered playbook. Never improvise destructive or credential-changing actions.
4. Snapshot every file/state object the repair can touch.
5. Apply the smallest change. Isolate a failing source rather than disabling a department.
6. Run unit tests and relevant integration/contract checks. Syntax checks alone are insufficient.
7. If any check fails, restore the snapshot and verify rollback.
8. Verify the destination: live website, generated feed, or Telegram acknowledgement. Workflow success alone does not prove publication.
9. Append an incident record: detection, diagnosis, action, files, tests, rollback, commit, deployment and final state.
10. Verify on the next cycle. Reopen an incident if the defect returns.

## Agent authority and ownership
| Desk | Automatic authority | Escalation boundary |
|---|---|---|
| Agent 1 — USA/Worldwide | Bounded retries for read-only source fetches; normalize malformed feed items; quarantine one repeatedly failing feed for a cooldown while retaining its registry entry; allow the feed to be probed again after cooldown; rebuild derived data; correct metadata when primary evidence is explicit. | No source deletion or unsupported editorial changes. |
| Agent 2 — Growth | Research keywords, inspect permitted analytics, draft assets, prepare calendars and measurement plans, validate links. | Social publishing/scheduling, account changes, paid promotion and new connections require approval. |
| Agent 3 — RV | Content-based RV routing; remove title-only false positives; create attributed summaries from accessible source material; label official fact, commentary, speculation and unverified claims; repair internal routing. | No unsupported claims of confirmed exchange/revaluation; no copyright bypass or full podcast repost. |
| Agent D — Disclosure | Intake items explicitly marked Disclosure/Disclosures; research primary sources; label provenance and verification. | Never present allegations as facts. |
| Agent QA | Independent audits; create exact correction tickets; assign to owner; re-test and close only on evidence. | Cannot self-certify without independent verification. |
| Agent QO — Operations | Repair registered application/workflow/data defects; rebuild derived artifacts; retry safe read-only work; recover deployments; roll back failed repairs; check website, PWA, feeds and delivery. | No secret/permission changes, billing, external account changes, social publishing, destructive bulk edits or uncertain Telegram resend. |
| Agent AM — Approval | Prepare exact decision packages and route approvals. | Cannot self-approve or bypass approval. |

## Recovery rules
- Source failures: isolate one source, not its whole section. Retain configuration and last-good record. Use exponential backoff with jitter and cooldown; probe recovery.
- Generated data: build into staging, validate schema and freshness, then atomically replace. Preserve and restore last-known-good output on failure.
- Website/PWA: check homepage, manifest, core JavaScript, news JSON, RSS, sitemap and department routes; verify HTTP success and expected content.
- GitHub Actions: one bounded retry for clearly transient, idempotent work only. Never retry after an external side effect may have happened. Prevent self-trigger loops and concurrent writes.
- Telegram: sendMessage has no client idempotency key. A timeout after transmission is uncertain. Do not resend automatically. Mark uncertain and reconcile channel history before any approved resend. Retry only explicit HTTP 429 rejection using retry_after.
- Deployment: distinguish source commit, Pages build and live deployment. Confirm deployed SHA and probe the live site.
- Security: least privilege; use existing GitHub secrets; never print secrets; no new services or broader permissions as a repair shortcut.

## Completion definition
A repair is complete only when the change is committed, relevant tests pass, generated data is valid and fresh, deployment succeeds, live behavior is confirmed, and the incident ledger contains evidence. Otherwise report unresolved or uncertain.


## WAW Telegram outbound destination restriction

- The only permitted outbound destination for WAW website stories and configured source content is `@breaking911_911` (`https://t.me/breaking911_911`).
- Never send, forward, or publish WAW content to `@Breaking_999`; it is a chat/community group, not a distribution channel.
- The GitHub and Cloudflare publishers pin the allowed destination in code. Do not restore a configurable chat destination or use a `TELEGRAM_CHAT_ID` secret.
