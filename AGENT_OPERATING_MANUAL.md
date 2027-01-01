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
| Agent 3 — RV | Research RV sources, create attributed summaries from accessible source material, label official fact/commentary/speculation/unverified claims. Telegram desk assignment is determined only by the explicit label rules below, never by topic/content guessing. | No unsupported claims of confirmed exchange/revaluation; no copyright bypass or full podcast repost. |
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


## Mandatory Telegram intake and website-card QA — Agent 1 / Agent D / Agent QA / Agent QO

This procedure is required on every Telegram watcher cycle. A successful fetch, a source link in JSON, or a green workflow check is **not** proof that a story was correctly published.

### A. Identify the desk from the label — never guess
1. Read only the configured intake channel `@wideawakewire` for website intake.
2. A story is eligible only if it has one of these explicit labels at the start of its own message, or a label-only message is immediately before that story:
   - `Disclosure` or `Disclosures` → `disclosure`
   - `RV` → `rv`
   - `USA Breaking` or `US Breaking` → `usa`
   - `Worldwide` or `World Wide` → `world`
3. The preceding label-only message applies to the immediately following story only. Do not impose an arbitrary time limit; adjacency is the rule.
4. Do not infer a desk from keywords, subject matter, sender, media type, or prior posts. Do not let a content classifier override an explicit label.
5. If no recognized label exists, do not import the post. Record it as skipped/unlabelled for QA; do not guess.
6. Disclosure website content must come only from this intake channel. The separate Government Records & Disclosures / investigations section is not this Disclosure desk.

### B. Preserve one Telegram post as one website card
1. Treat every Telegram message ID/permalink as a distinct source item.
2. Never merge different Telegram message IDs merely because they have the same placeholder title, empty caption, generic media description, thumbnail, or similar text.
3. Similarity grouping is allowed only for genuinely matching stories with independent evidence of the same event. It must never collapse separate generic media-only Telegram posts into one card.
4. A source permalink may appear only once across the WAW sections. If the same permalink appears in more than one section, fail QA and correct routing.
5. If a card contains multiple source links, confirm each is a genuinely related corroborating source. Otherwise split the card.
6. Do not discard a post just because its caption is empty or media text is inaccessible. Keep a separate card with a neutral title and a clear note that the original Telegram post must be opened to inspect its contents. Do not invent a summary.

### C. Required pre-publish automated checks
For every watcher run:
1. Validate JSON schema/syntax and required fields.
2. Build a map of every eligible Telegram permalink to exactly one target section and exactly one card.
3. Fail the run if an eligible permalink is missing, duplicated, placed in the wrong section, or grouped with an unrelated Telegram message.
4. Fail the run if two distinct generic media-only posts from `@wideawakewire` occur in the same card.
5. Confirm each card has a stable source permalink and a readable neutral headline. Empty captions must not become fabricated headlines or fabricated summaries.
6. Recalculate the Top 5 only after section data passes validation. The Top 5 must not be sent to Telegram.

### D. Required post-publish verification
1. After the commit, wait for the Pages deployment and confirm the deployed revision matches the committed `docs/news.json`.
2. Fetch the live `news.json` without relying on cached content.
3. Confirm each expected permalink is in its assigned section and appears in one distinct card.
4. Confirm the visible page renders those cards in the correct section; data presence alone is insufficient.
5. For any media-only post, verify it has its own visible card and a working original-source link. Do not claim the media itself was reviewed unless playback/access was actually tested.
6. If a post cannot be verified on the live site, mark the run **FAILED / NOT VERIFIED**, preserve evidence, and open a repair ticket. Never report success based only on the workflow exit code.

### E. Exact run report
Every cycle must report:
- intake channel and scan timestamp (America/New_York);
- count of labelled posts by desk and count skipped for missing labels;
- permalink → assigned section → card identifier for each changed/new post;
- duplicate/missing/wrong-section/grouping check results;
- commit SHA, watcher run ID, Pages deployment run ID and deployed SHA;
- live JSON and rendered-page verification result;
- unresolved errors and the next corrective action.

**Completion rule:** Only report **VERIFIED** when label routing, one-post/one-card integrity, section placement, live deployment and rendered visibility all pass. Otherwise report **FAILED** or **PENDING**, with the exact failed check. Never turn a partial check into a success claim.


### RV source attribution and title recovery — Agent 3 (mandatory)

- TNT / TNT Tony is a priority RV information source, not an unknown or incidental source. The registered X account is **@THE_TNT_TEAM**; route its posts under the TNT / TNT Tony source identity and include it in the RV news source account list.
- For every forwarded @wideawakewire RV item, inspect all available evidence before creating the headline: Telegram caption/text, forwarded-from/source attribution, link-preview title and description, destination domain/site name, embedded X author/account, media filename/type, and any accessible transcript or source-page metadata.
- Build a concise factual headline from the strongest available identifying information. If the material identifies TNT or @THE_TNT_TEAM but has no caption, use a source-attributed title such as **“TNT / TNT Tony — RV update”** (or a more specific headline when the preview/source metadata supports it). Do not use “Video or audio post”, “Media post”, a blank title, or a made-up claim.
- The description must say what is actually known and identify the source. Example when only source identity and media are known: “A media update attributed to TNT / TNT Tony. The Telegram post does not expose a readable caption or transcript; open the original post to review the recording.” Do not imply the recording was listened to if it was not.
- A domain or site label such as “TNT site” is a source clue, not a complete description. Resolve it against the registered TNT source identity and inspect the source page/preview for its actual title and details. Preserve the original link and attribution.
- If the source identity cannot be established, use a neutral source-specific headline only when the source is actually known; otherwise hold the item for editorial review rather than publishing a generic placeholder. Never invent transcript text, claims, dates, rates, or outcomes.
- Before publication, ensure headline and 1–3 sentence description are both non-empty, factual, and attributed. Add a regression test for TNT posts with missing captions but identifiable source metadata.
