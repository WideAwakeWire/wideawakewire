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
