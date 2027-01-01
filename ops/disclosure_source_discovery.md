# Agent D — Disclosure Source Discovery & Intake

Run: 2026-12-25 08:44:45 America/New_York

## Baseline
- Disclosure is enabled with DOJ, FBI National Press Releases and NARA feeds.
- DOJ: last successful collector fetch 2026-12-25 10:45 UTC, 21 entries; 15 DOJ-origin items visible in the pre-update Disclosure snapshot.
- FBI National Press Releases: successful fetch but zero qualifying items in the configured 168-hour window although the official press-release index lists Dec 22 entries.
- NARA: successful fetch but zero qualifying items in the configured 168-hour window; current alternative not verified.
- Investigations feeds are separate and are not counted as Disclosure coverage.

## Candidates evaluated
1. FBI Top Stories — https://www.fbi.gov/feeds/fbi-top-stories/rss.xml — official FBI feed directory confirms RSS 2.0; registered in feeds.json, ingestion pending.
2. House Oversight press releases — https://oversight.house.gov/release/ — official public index inspected; Dec 22, 2026 staff report ingested manually. No RSS/API verified.
3. CIA FOIA Reading Room — https://www.cia.gov/readingroom/ — official declassified-record index inspected; JavaScript required for full display; no feed/API verified.
4. NARA News RSS — https://www.archives.gov/news/rss.php — existing source; collector success with zero parsed items. Historical official documentation confirms its former RSS role, but current contents not confirmed.

## New Disclosure item
House Oversight and Science Committees publish staff report on National Academies climate-report process (Dec 22, 2026). Official committee release inspected. Claims about predetermined conclusions, peer review and litigation influence are attributed to the committees, not independently validated by WAW. The release links the full report.

## Gaps
- FBI National Press Releases and NARA show zero parsed items despite successful requests; diagnose feed-format/content behavior.
- Disclosure contains noisy forwarded Telegram items; the collector excludes non-forwarded WAW posts but forwarded material remains distinct from official disclosures.
- House Oversight and CIA FOIA HTML indexes need source-specific parsers; not guessed as RSS.
- FOIA.gov API requires an API key; no credentials or account created.

## Outcome
- Candidates evaluated: 4.
- Newly registered feed: 1 (FBI Top Stories).
- Official HTML indexes verified: 2 (House Oversight, CIA FOIA).
- New Disclosure record manually ingested: 1.
- Workflow/live page verification: pending.
- Cost: $0.

## Latest collector evidence — December 25, 2026, 08:48 ET

- Run: https://github.com/WideAwakeWire/wideawakewire/actions/runs/51794444117 — completed successfully.
- Source scan log at 08:48:16 ET: DOJ 14 qualifying items; FBI National Press Releases 0; NARA News 0; WAW Telegram Disclosure intake 32 forwarded items.
- The run's checked-out revision predates the newly added FBI Top Stories feed and the manual House Oversight summary, so neither appears in the generated Disclosure snapshot from this run.
- Validation: source/data checks passed; 25 unit tests passed; Fetch news, Telegram publish, Telegram-state persistence and Save updates all succeeded.
- Output commit: 3b1a0071787b602c4cf8661888bfd807176db9fb.
- The Pages build associated with that commit was cancelled amid repeated deployment triggers. A later build remains pending/in progress; live publication of the newest Disclosure item is not confirmed.
- Telegram messages sent by this run: https://t.me/breaking911_911/6033 through https://t.me/breaking911_911/6042 (10 items). Website-first/live-deployment ordering was not independently verified.


## 2026-12-26 08:06 ET — Agent D run

- Candidates reviewed: 4; validated as useful public sources: 3; newly registered: 1; new Disclosure records ingested by this run: 0 (the collector run is pending).
- Added official FBI all-news feed to Disclosure: https://www.fbi.gov/news/rss.xml. The endpoint opened as syndicated XML and contains FBI news, press releases, speeches and testimony. Commit: 8e364ff30682756b3b72c034ee439f469098e417 (feeds.json change).
- Additional candidates: FBI Congressional Testimony feed index https://www.fbi.gov/feeds/congressional-testimony (official syndication formats are listed, but exact feed URL was not verified); House Oversight press-release archive https://oversight.house.gov/release/ (official HTML index, Dec 22 2026 report confirmed, no RSS/API validated); CIA FOIA Reading Room https://www.cia.gov/readingroom/ (official records repository, no RSS/API validated).
- Baseline: DOJ RSS currently has HTTP 401 in source-health at 2026-12-26 13:00:41Z; keep configured, no verified alternate feed. FBI National Press Releases official page confirms feed formats, direct Atom endpoint not fetched by this browser. NARA RSS direct open unavailable; official News page last visible item Apr 27 2026 and historic official documentation confirms RSS function, so retain and monitor rather than replace.
- Disclosure output currently contains three WAW Telegram intake items in addition to the House Oversight release. These are not official records; source routing needs review. No media access claims made.
- Deployment and collector ingestion are pending; no claim of live visibility. $0 spent.


## 2026-12-27 08:51 ET — Agent D run

- Disclosure feed audit: Disclosure is enabled. Existing DOJ press-release and NARA feeds remain configured; their direct endpoints were not fetchable through this run's web inspection. The official DOJ press-release index is live and lists December 22–23 releases. NARA's historic RSS URL is documented by NARA but its current endpoint could not be opened; retained without guessing a replacement.
- FBI National Press Releases: official syndication index confirms RSS 1.0, RSS 2.0 and Atom options. The exact RSS 2.0 endpoint is `https://www.fbi.gov/feeds/national-press-releases/rss.xml`; direct fetch was blocked in the web inspection environment. Existing collector health must determine actual ingestion.
- New FBI candidate 1: `https://www.fbi.gov/feeds/congressional-testimony/rss.xml` — official RSS 2.0 link from FBI's Congressional Testimony syndication page. Registered in `feeds.json`; collector fetch/ingestion pending.
- New FBI candidate 2: `https://www.fbi.gov/news/rss.xml` — public FBI all-news RSS endpoint opened and inspected. Corrected the existing Disclosure entry that had duplicated the national press releases URL. Collector fetch/ingestion pending.
- FBI feed evidence: `https://www.fbi.gov/feeds/congressional-testimony` lists RSS 1.0, RSS 2.0 and Atom; `https://www.fbi.gov/news/rss.xml` exposes FBI news/blog material. DOJ primary press-release index: `https://www.justice.gov/news/press-releases`. FOIA.gov's request API requires an API key, so no API integration was attempted.
- Actual new Disclosure records from this run: not confirmed. No claim of successful ingestion or live deployment. Commit IDs: feeds registry `4b889fda1d6c093fc63d8bc977a835935723e143`; source-discovery ledger commit follows. $0 spent.


## 2026-12-28 08:54 ET — Agent D run

- Candidates reviewed: 4. Three validated as useful public discovery targets; none newly registered because the official HTML/repository candidates are not feeds and the FBI Congressional Testimony feed is already in the registry.
- House Oversight official press-release archive: https://oversight.house.gov/release/ — opened and current entries inspected, including Dec 22, 2026 joint staff report; Dec 16 historical-record hearing wrap-up; Dec 15 SBA fraud hearing and GOOD Act release. Qualified for HTML-index monitoring; no RSS/API endpoint verified.
- CIA FOIA Electronic Reading Room: https://www.cia.gov/readingroom/ — official public declassified-record repository confirmed; qualified for repository monitoring, no feed/API validated.
- GovInfo RSS catalogue: https://www.govinfo.gov/feeds — official GPO catalogue confirms collection feeds for Federal Register, congressional hearings/reports/documents, bills/statutes, presidential materials and court publications. Exact collection/search feed must be selected/generated; no guessed URL registered.
- FBI Congressional Testimony: https://www.fbi.gov/feeds/congressional-testimony/rss.xml — FBI feed directory confirms the Congressional Testimony feed and syndication formats, but direct endpoint was inaccessible through this web inspection. Already configured; no duplicate registration.
- Baseline DOJ/FBI/NARA endpoints: no direct successful fetch evidence from web inspection in this run; keep existing configuration. Collector-side verification remains necessary.
- Routing: Disclosure is enabled and has DOJ, FBI National Press Releases, NARA, FBI Top Stories, FBI All News and FBI Congressional Testimony feeds. Investigations feeds remain separate. WAW Telegram intake code explicitly excludes WAW-authored non-forwarded outbound posts; no intake change made.
- New Disclosure records ingested by this run: 0 confirmed. Latest live generated Disclosure output and collector counts still require verification.
- $0 spent. No source newly added, so no source-discovery email sent.

## 2026-12-31 08:11 ET — Agent D routing repair

**DETECTED → ROOT CAUSE:** The current feeds.json Disclosure section had an empty feeds array and telegram_only=true. Commit ecfe8a63d19fa4137eb96f970a80917c70d171f5 had removed all eight official DOJ/FBI/NARA/GAO feeds and the House Oversight manual summary, and changed the runtime to suppress external sources and manual summaries. The old source_health.json entries were stale historical records, not proof of current configuration.

**CHANGE MADE:** Restored the eight official feeds from the last known populated configuration at dc3539f647b868481f16fdacb7e672401ef8a3a9, removed telegram_only, restored the existing EBSAlertNetwork X source entry, and restored the previously inspected House Oversight committee release. The existing WAW Telegram intake source was preserved.

- Feed config commit: e75eed204401d39887ae68dfe01ca6bf8178d87e
- Manual Disclosure item commit: b0ee33a29757680b1627ecb0ce7b6b9af7009a23
- Update news run: https://github.com/WideAwakeWire/wideawakewire/actions/runs/52970477848 (in progress at last check).
- Pages run: https://github.com/WideAwakeWire/wideawakewire/actions/runs/52970483131 (pending at last check).

**DISCOVERY:** GovInfo's official RSS directory confirms collection feeds. Three candidates were identified: Congressional Hearings https://www.govinfo.gov/rss/chrg.xml, Congressional Reports https://www.govinfo.gov/rss/crpt.xml, and Federal Register https://www.govinfo.gov/rss/fr.xml. The directory links to these exact endpoints, but direct endpoint inspection failed in the web inspection environment. They are candidates only and were not registered.

**TEST / VERIFIED OUTCOME:** Re-fetched feeds.json and confirmed eight official feeds plus EBSAlertNetwork are restored; re-fetched my_summaries.json and confirmed the House Oversight item is present. Collector ingestion and live Disclosure publication remain pending; no new Disclosure records or newly discovered sources are claimed in this run. Cost: $0.

**Next:** Inspect the collector run and source-health results, verify new official records route into docs/disclosure.xml and the live Disclosure page, then close the handoff only after a successful collector and Pages verification.

## 2027-01-01 08:51 ET — Agent D run

- **Detected and repaired a routing/configuration regression:** current main-branch `feeds.json` had Disclosure enabled but `feeds: []` and `telegram_only: true`. This meant official Disclosure feeds were not configured, despite older source-health records and prior repair notes. The regression is confirmed by the live main-branch config at blob `5391b0d1380c1f5393ed5a26ef182bae699a0d95`.
- Restored the eight official DOJ/FBI/NARA/GAO feed entries from known-good commit `dc3539f647b868481f16fdacb7e672401ef8a3a9`, while retaining the current user-directed Disclosure intake from `wideawakewire` only and the existing `EBSAlertNetwork` X account. Did not restore the older `breaking911_911` Telegram intake. Commit: `4d1a5ee255a0b14c121e2cf5235caeb57ec7119f`.
- Validation before collector run: JSON parsed successfully in the editing runtime; actual collector ingestion and live-page output are pending the workflow triggered by the feed commit. Existing source-health records showed DOJ successful with 25 items (2026-12-31 15:00:43Z), GAO Reports & Testimonies successful with 25 items (2027-01-01 04:15:22Z), FBI National Press Releases successful with zero qualifying items, NARA successful with zero qualifying items, FBI Top Stories successful with zero qualifying items, FBI Congressional Testimony successful with zero qualifying items. FBI All News is quarantined after an XML declaration parse error.
- New candidate discovery: GovInfo Congressional Hearings RSS `https://www.govinfo.gov/rss/chrg.xml`; GovInfo GAO Reports RSS `https://www.govinfo.gov/rss/gaoreports.xml`; GovInfo Federal Register RSS `https://www.govinfo.gov/rss/fr.xml`. The official GovInfo RSS directory lists these exact links. The endpoints could not be opened by the browser route in this run; they are logged as candidates, not registered/claimed healthy, pending collector-side fetch validation.
- Official discovery pages also reviewed: NARA FOIA / Electronic Reading Room and FBI FOIPA / The Vault. These are official public record indexes, but no stable RSS/API endpoint was validated in this run.
- Live WAW homepage and Disclosure page remain inaccessible through the available browser inspection route; no claim of live page verification. Cost: $0.


### Collector verification update — 2027-01-01 08:51 ET

- Update news push run: https://github.com/WideAwakeWire/wideawakewire/actions/runs/53147793429. Source validation, fetch and website-data save steps passed. Live revision verification was still running at the last check; Telegram publication had not yet begun and remains gated behind the live revision check.
- Generated Disclosure RSS now contains 42 items, including identifiable official government record entries (GAO report titles). The current generated XML blob is `bdc2c5069fec315e92bc91826e7811c69bbe7c46`. This is collector output evidence, not yet live-page evidence.
- Current source-health: DOJ last success Dec 31 15:00:43Z (25 items); FBI National Press Releases success Jan 1 13:52:49Z (0 qualifying items); NARA success Jan 1 13:52:49Z (0 qualifying items); GAO Reports & Testimonies success Jan 1 04:15:22Z (25 items); GAO Press Releases success Jan 1 04:15:22Z (0 items); FBI All News remains quarantined due an XML declaration parse error. Zero qualifying items is not reported as a fetch failure.
- Browser tool still cannot open the live GitHub Pages homepage or Disclosure URL, so live page rendering remains unverified. Cost: $0.


### Final run result — 2027-01-01 08:55 ET

- Update news run 53147793429 completed **SUCCESS** at 13:54:34Z. Validation, fetch, website-data save, live `news.json` revision verification, Telegram publication and delivery-state persistence all passed. Run: https://github.com/WideAwakeWire/wideawakewire/actions/runs/53147793429.
- Telegram published 1 new story to the only authorized WAW news channel, `@breaking911_911`: “State Prosecutors Drop Charges Against Man Who Attacked Ilhan Omar with Apple Cider Vinegar”, message ID 9947, https://t.me/breaking911_911/9947. This was not a Disclosure-specific story.
- The collector generated a Disclosure page with 25 identifiable official GAO record entries plus the previously recorded House Oversight staff-report summary. The separate live Disclosure page has not been browser-verified. Latest Pages deployment was queued at last check: https://github.com/WideAwakeWire/wideawakewire/actions/runs/53148020766.
- Telegram has 31 unresolved delivery outcomes held to prevent duplicates; none were resent in this run.
- No newly discovered RV or Disclosure source was registered this run; therefore no source-addition email was sent.
