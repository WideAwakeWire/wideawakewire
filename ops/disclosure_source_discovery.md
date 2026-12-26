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
