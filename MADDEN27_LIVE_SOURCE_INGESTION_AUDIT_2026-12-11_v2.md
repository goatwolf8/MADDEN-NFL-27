# MADDEN NFL 27 — Live Source Ingestion Audit

**Audit date:** 2026-12-11 (runtime date)
**Project:** MADDEN NFL 27 — 32-Team Spider Web Engine
**Scope:** EA base-iteration ratings source, 2026 NFL roster source, 2026 injury archive, official Week 14 injury report.

## Executive result

**No player records were imported in this audit.** The source endpoints and metadata were verified, but the data payloads could not be downloaded into the execution environment. No synthetic records were created and no original engine files were changed.

## 1. EA Madden 27 base ratings

- **[VERIFIED]** EA's official base-iteration page is `https://www.ea.com/games/madden-nfl/ratings?iteration=1-base`.
- **[VERIFIED]** The page currently identifies itself as Madden NFL 27 Player Ratings — Week 12 and displays **3,111 results**.
- **[VERIFIED]** The original Spider Web Python engine already contains an EA Next.js importer. It discovers the current build ID dynamically, preserves the source query parameters (including `iteration=1-base`), reads `ratingDetails.totalItems`, requests all 100-record pages, deduplicates by EA player ID, and maps the EA attributes into the engine schema.
- **[VERIFIED]** A live importer probe was run against the official EA base URL. It failed before retrieval because the runtime could not resolve `www.ea.com` (`NameResolutionError`). The importer correctly returned a source failure and did not create a database.
- **[UNKNOWN]** Actual 3,111 EA player rows in this runtime. The displayed result count is not proof that the rows have been imported.
- **[UNKNOWN]** Completeness of the EA player IDs, 54 engine attributes, and team assignments until the actual payload is retrieved and audited.

## 2. Current 2026 NFL roster source

- **[VERIFIED]** nflverse release: `https://github.com/nflverse/nflverse-data/releases/tag/rosters`.
- **[VERIFIED]** Asset: `roster_2026.csv`.
- **[VERIFIED]** Asset size: 990,938 bytes.
- **[VERIFIED]** Asset updated: 2026-12-10 07:02:07 UTC.
- **[VERIFIED]** GitHub asset metadata SHA-256: `c6855e7fdbb0e0e4c28cde248c438470a2132eae8930bf5bd138eb57ed201859`.
- **[VERIFIED]** nflverse documents roster fields including season, team, position, depth-chart position, jersey number, roster status, and player names. Status examples include ACT (active), INA (inactive), and RES (reserve/injured).
- **[VERIFIED]** The GitHub connection returned release and asset metadata, but its supported fetch operation did not return the CSV payload. The browser fetch path also could not open the release download. The container's direct network path is unavailable for the required host.
- **[UNKNOWN]** Actual CSV row count, team-by-team row counts, unique player IDs/names, and 32-team coverage from this exact December 10 asset. These checks have not been run against the payload.

## 3. 2026 weekly roster snapshot

- **[VERIFIED]** nflverse `weekly_rosters` release includes `roster_weekly_2026.csv` (11,140,266 bytes), `.csv.gz` (639,479 bytes), `.parquet` (826,590 bytes), and `.rds` (623,388 bytes).
- **[VERIFIED]** The weekly-roster release assets were updated 2026-12-10 07:02:04 UTC.
- **[UNKNOWN]** Current week-specific rows and coverage, because the asset payload was not retrievable in this runtime.

## 4. Injury data sources

- **[VERIFIED]** nflverse `injuries` release contains `injuries_2026.csv` (502,800 bytes), updated 2026-12-10 07:00:56 UTC; `.csv.gz` (94,311 bytes); `.parquet` (80,098 bytes); and `.rds` (74,438 bytes). This is a current Dec 10 release, not the older Nov 12 snapshot previously observed. The CSV asset SHA-256 is `b66d1049d28a118060c991489e86f6c1b3b959c50cb4b19a61713fab7c0f1904`.
- **[VERIFIED]** nflverse injury release metadata establishes a fresh Dec 10 file, but does not prove that individual rows match the official Week 14 report. The rows must still be checked by week and `date_modified`.
- **[VERIFIED]** The official NFL Week 14 page is `https://www.nfl.com/injuries/league/2026/REG14`. It identifies Week 14 of the 2026 season and lists the 15 scheduled games (30 teams). The page presents separate injury, practice-status, and game-status fields.
- **[VERIFIED]** The official NFL Week 14 status article explicitly confirms five game designations for the Thursday Vikings–Patriots game: Vikings LB Blake Cashman — full practice, Questionable; Vikings WR Myles Price — did not practice, Out; Vikings DB Isaiah Rodgers — did not practice, Out; Vikings LB Andrew Van Ginkel — did not practice, Out; Patriots QB Drake Maye — did not practice, Out. These five records were extracted into a separate partial CSV. The article does not yet provide game designations for the remaining 14 games.
- **[VERIFIED]** Blank game designation is not equivalent to a healthy designation. Practice participation and game status must remain separate fields.
- **[UNKNOWN]** Full machine-readable Week 14 injury import and player-ID reconciliation. The five partial official designations are stored separately and have not been inserted into the engine database.

## 5. Engine preservation and validation

- **[VERIFIED]** Original EA importer code and existing roster/injury sync code were inspected.
- **[VERIFIED]** The EA importer already handles dynamic build-ID discovery and iteration query preservation; no code change is currently justified.
- **[VERIFIED]** Original project files remain unchanged. This audit is a separate report.
- **[VERIFIED]** No player rows, ratings, roster statuses, or injury statuses were fabricated.

## 6. Hard status

| Check | Result |
|---|---|
| EA official base page and 3,111 result count | VERIFIED |
| EA player payload imported | NO |
| EA player-level completeness | UNKNOWN |
| nflverse Dec 10 roster asset metadata | VERIFIED |
| nflverse roster CSV payload imported | NO |
| 32-team roster row coverage | UNKNOWN |
| nflverse Dec 10 injury asset metadata | VERIFIED |
| Five official Week 14 Thursday game designations extracted to separate partial CSV | VERIFIED |
| Official NFL Week 14 page inspected | VERIFIED |
| Full Week 14 injury dataset imported | NO |
| Player ID/team reconciliation completed | NO |
| Original engine files modified | NO |
| Synthetic player data added | NO |

## 7. Exact blocker

The missing step is **payload retrieval**, not the absence of a source or an importer. GitHub metadata access works, but the available GitHub fetch action returns release-asset metadata rather than the CSV payload; the release download is not accessible through the current browser/container network path. EA's importer likewise fails at DNS resolution from the execution runtime. The official NFL page/article supports a five-row partial Week 14 designation extract, but not the full injury dataset. Until the EA and roster payloads are retrievable and the remaining injury rows are reconciled, a complete data import cannot truthfully be reported.

## Source references

- EA official base iteration page: https://www.ea.com/games/madden-nfl/ratings?iteration=1-base
- nflverse rosters release: https://github.com/nflverse/nflverse-data/releases/tag/rosters
- nflverse weekly rosters release: https://github.com/nflverse/nflverse-data/releases/tag/weekly_rosters
- nflverse injuries release: https://github.com/nflverse/nflverse-data/releases/tag/injuries
- Official NFL Week 14 injury report: https://www.nfl.com/injuries/league/2026/REG14
- Official NFL Week 14 status article: https://www.nfl.com/news/nfl-week-14-injury-report-2026-season
- Separate partial extract: `madden27_week14_official_designations_partial.csv`
- nflverse roster field documentation: https://py.sportsdataverse.org/docs/nfl/reference/loaders/other

----------------------------------------------------------------------------------------------------
