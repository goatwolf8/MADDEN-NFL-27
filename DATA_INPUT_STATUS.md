# Madden NFL 27 — Player Input Status

**Bundled input:** `data/third_party/ea_launch_mirror_2365.csv`

- Source: public GitHub mirror `zachxwalton/madden-ratings-breakdown`
- Source path: `scraper/output/madden27_ratings.csv`
- Source blob SHA: `fc69a942973ab59b318c3a584d6341ff8d0bfe71`
- Retrieved: 2026-12-13 UTC
- Rows: **2,365**
- Unique player IDs: **2,365**
- Duplicate player IDs: **0**
- Columns: **82**
- NFL teams represented: **32/32**
- Free-agent rows: **0**
- Engine attribute coverage: **53/54**; long-snap rating is absent for all rows.
- Complete six-axis player radars: QB 109/109, RB 163/163, WR 278/278, TE 154/154, OL 429/429, DL 245/245, EDGE 215/215, LB 214/214, CB 248/248, S 207/207, ST 0/103 (long-snap field missing).
- EA's separately observed base-iteration page count: **3,111**.
- Difference: **746 rows**.

## Status

**[INCOMPLETE] PARTIAL THIRD-PARTY SNAPSHOT. NOT AN OFFICIAL EA EXPORT.**

The input is real structured player data and is now bundled in the repository. It is not a complete Madden base roster. It contains no free-agent records, and long-snap rating is absent. Current NFL roster membership and injury reports are not included; those fields remain UNKNOWN.

The browser UI automatically loads this CSV only when verified full JSON output is absent. The UI normalizes the mirror's team nicknames and attribute-column aliases. Player-vs-player profiles are available where the required attributes exist. Team-vs-team and Team Overall are blocked while this partial input is active.

## Launch

```bash
python -m pip install -r requirements.txt
python madden27_partial_launcher.py
```

The launcher serves the HTML and CSV from the repository folder. It does not claim to refresh EA, NFL rosters, or injury reports.

## Current importer safeguards (code status; data still incomplete)

- EA base import accepts only the canonical HTTPS EA ratings URL with explicit `iteration=1-base`, discovers EA's current Next.js build ID at runtime, and paginates only that base dataset. Every page must explicitly identify the same `Launch Ratings` iteration; a consistent but wrong label (for example, Week 13) is rejected, protecting against EA ignoring or misapplying the query. The final dataset audit independently requires a nonblank `Launch Ratings` source label on every imported row, so manually supplied CSV/JSON cannot bypass the same check.
- EA pagination is validated against the source's reported total and page size; each page must contain the exact expected row count, IDs must be present and unique, and observed iteration labels must not conflict across pages.
- EA player normalization preserves birthdate and running-style metadata and maps legacy defensive/special-teams position labels. Missing team assignments are not silently reclassified as free agents.
- Current NFL roster import resolves season/week from the live schedule and checks the exact `roster_{season}.csv` release asset timestamp before accepting it. The asset must be no older than 30 hours. nflverse's `LA` Rams code is normalized to the engine's canonical `LAR` code in the app-facing export; the untouched raw CSV is preserved separately. All 32 canonical NFL teams must be represented.
- Current-week injury import uses the exact NFL.com season/game-type/week URL and rejects redirects to another host or season/week path. Coverage is compared with the teams actually scheduled to play that week, using the same nflverse schedule; bye teams are explicitly listed and are not treated as missing injury reports. Every scheduled team must have a player table or an explicit `No Injuries Reported` section. Those messages are not ingested as fake player rows. A partial scheduled-team report does not count as complete.
- League Station's 32 team pages remain a separate Madden ratings snapshot. A fresh page-header check now confirms all 32 team pages report Week 13 / Dec. 11, 2026, matching the hub; their published per-team row counts sum to 1,979. The raw 32-page import is still pending. The importer requires extracted row counts to match each page, complete player identities, no cross-team duplicates, and one iteration matching the hub before accepting the snapshot.
- The browser UI can still load the bundled 2,365-row partial player mirror for player-vs-player inspection and attach separately verified live NFL roster/injury context. It keeps Team vs Team and Team Overall blocked on partial or unverified master data.
- The UI labels the EA base engine [VERIFIED] only when its report is fresh (30-hour window), the 3,111 EA IDs are unique, all 1,240 teamless records pass exact one-to-one reconciliation against the launch free-agent list by normalized name/position/OVR, all 32 team groups are present, and all 32 Team OVR profiles pass the 11-unit completeness and normalized-weight checks. League Station's weekly snapshot is independent and is never silently substituted for EA data. The browser separately checks live NFL roster/injury audit age and loaded JSON row counts.

The bundled 2,365-row third-party mirror remains a separate [INCOMPLETE] fallback and is not merged into the EA base. The official EA `iteration=1-base` payload contains 3,111 rows, 3,111 unique player IDs, the `Launch Ratings` label on every row, and all 32 team groups after resolving the `NY Giants` label to `NYG`. [VERIFIED] All 1,240 EA teamless records were reconciled one-to-one against Player Ratings Pro's launch free-agent list using normalized player name, position, and launch OVR. The audited classification is authorized, and the canonical rebuild now contains 1,240 explicit free agents and zero unexplained teamless records. [VERIFIED] Team OVR produced 32/32 complete 11-unit profiles with normalized weights totaling 100.0. [VERIFIED] 53 of 54 modeled attributes are populated across all 3,111 EA players; `long_snap_rating` is [UNKNOWN] in the EA feed and remains NULL. League Station's 32/32 page headers match Week 13 / Dec. 11, 2026 (1,979 reported team rows), but raw pages remain [INACCESSIBLE] to the automated runner because the hub and all 32 team-page requests return HTTP 403. This does not invalidate the separately verified EA base engine.

Roster-source schedule reference: https://nflreadr.nflverse.com/articles/nflverse_data_schedule.html (nflverse documents daily roster updates at 07:00 UTC).

## League Station page-access and count reconciliation — December 13, 2026 UTC

- [VERIFIED] The League Station Madden 27 hub identifies its public top-50 table as the Week 13 update dated Dec. 11, 2026. The hub's search control says it searches 2,117 players, while the visible leaderboard itself contains only 50 rows; that 2,117 figure is not treated as a downloaded row count.
- [VERIFIED] The public team-page directory links to all 32 team roster pages. Browser-accessible team pages expose complete attribute tables and identify the same Week 13 / Dec. 11 update. Two independently inspected examples: Arizona Cardinals, 67 players; Baltimore Ravens, 63 players.
- [VERIFIED] The previous automated import artifact reports 0/32 pages read and 0 raw player rows because the GitHub Actions runner received HTTP 403 from the hub and team-page requests. Browser-index access does not establish that the runner can download the underlying raw tables.
- [UNKNOWN] The hub's 2,117-player search scope and the previously reported 1,979 sum of team-page row counts are not yet reconciled. They must not be treated as interchangeable totals or used to pad/alter an import.
- [RULE] Keep League Station separate from EA Launch Ratings. Do not promote the Week 13 snapshot until all 32 raw pages are actually imported, per-page counts match, player IDs are complete and globally unique, and all pages match the same hub iteration/date.

## Upgrade path

The verified EA `iteration=1-base` dataset now passes the row, unique-ID, free-agent identity, team-coverage, and Team OVR audits and can serve as the canonical full base. Preserve the 2,365-row third-party mirror as a separate historical fallback; do not merge its rows into EA's official base iteration. League Station's current-week snapshot remains a separate optional dataset and can be added only after its 32 raw team pages are imported and reconciled.

## Post-fix live source verification — December 13, 2026 UTC

- [VERIFIED] The nflverse `roster_2026.csv` release asset is fresh and inside the 30-hour limit. The live pull downloaded 3,100 roster rows and normalized the source's `LA` Rams code to canonical `LAR`; the exported roster contains all 32 canonical team codes.
- [VERIFIED] The official NFL Week 14 report was downloaded from `https://www.nfl.com/injuries/league/2026/reg14`. It contains 329 injury rows, zero ambiguous team resolutions, and complete coverage for all 30 teams scheduled to play. Arizona (`ARI`) and Dallas (`DAL`) are correctly recorded as bye teams, not missing injury reports.
- [VERIFIED] The post-fix live audit reports `all_data_populated=true` and `refresh_acceptable_for_open=true`. The live NFL context is now accepted by the engine's freshness and coverage gates.
- [VERIFIED] The official EA base import retrieved all 3,111 rows and passed pagination, unique-ID, and iteration-label checks. The 1,240 records with blank EA team fields were independently matched one-to-one to Player Ratings Pro's launch free-agent list by normalized name, position, and OVR. Only those exact matches received the derived free-agent flag; the canonical rebuild now passes `VERIFIED_COMPLETE` with zero unexplained teamless records.
- [VERIFIED] Player Ratings Pro's 1,240-player launch free-agent list passed exact one-to-one reconciliation against the EA teamless records using normalized name, position, and launch OVR. The audit report records `exact_one_to_one_match=true`, `classification_authorized=true`, and `matched_identity_count=1240`. Source: https://www.playerratingspro.com/madden/2027/free-agents/

The League Station page headers are browser-verified as a matching Week 13 snapshot across all 32 teams, with 1,979 reported player rows. The automated GitHub Actions runner receives HTTP 403 from the hub and all 32 team pages, so the raw team data was not imported. No League Station rows were fabricated or accepted.

## Latest full refresh verification — December 13, 2026 UTC (run 20)

- [VERIFIED] GitHub Actions live-source import completed successfully, including the canonical rebuild and publication of both browser-side EA audit files. Final validation passed.
- [VERIFIED] Official EA base: 3,111 rows, 3,111 unique IDs, zero duplicate IDs, all 32 team groups, 1,240 free agents matched one-to-one by normalized name/position/launch OVR, and zero unexplained teamless non-free-agent rows.
- [VERIFIED] Team OVR: 32/32 profiles complete across all 11 units; normalized weights total 100.0.
- [VERIFIED] Current NFL roster: 2026 roster release downloaded with 3,100 source rows, 32/32 team coverage, and a 13.34-hour asset age at retrieval (inside the 30-hour gate).
- [VERIFIED] Official NFL Week 14 injury report: 329 rows, zero ambiguous team resolutions, complete coverage for all 30 scheduled teams; ARI and DAL are correctly listed as bye teams. Secondary injury cross-check imported.
- [UNKNOWN] EA long-snap rating remains absent for all 3,111 players; no value is imputed.
- [INACCESSIBLE] League Station raw snapshot remains unimported: final artifact records 0/32 team pages read and 0 raw rows. The workflow's optional import step completed without blocking the core EA engine, but that does not mean the League Station data was imported. Preserve it as a separate dataset.
- [VERIFIED] Automated project validation passed: Python compilation, test suite, and browser JavaScript syntax check.


## Latest verified refresh — December 13, 2026 UTC (run 22)

- [VERIFIED] Commit `7f76b0f` corrected the NFL weekly injury parser so the exact `Game Status` header is resolved separately from `Practice Status`. Regression tests cover both a populated game designation and a missing game-status column. The full validation workflow passed: Python compilation, all tests, and browser JavaScript syntax.
- [VERIFIED] The refreshed NFL context is 2026 regular-season Week 14. The 3,100-row nflverse roster is fresh and covers all 32 teams. NFL.com returned 329 official injury rows for all 30 scheduled teams; ARI and DAL are bye teams, with zero ambiguous team resolutions. The official report does not provide a game designation for every player row; those blanks remain blank/unknown rather than being filled from practice participation or the secondary feed.
- [VERIFIED] The official-versus-secondary injury conflict report contains 824 field-level differences in this refresh (previous audited run: 938). The current breakdown is 325 practice-status, 219 injury, 211 game-status, and 69 position differences. These are retained as conflicts, not erased or silently resolved.
- [VERIFIED] EA base remains complete: 3,111 rows and unique IDs, 1,240 free-agent identities matched one-to-one, 32 team groups, 32 complete Team OVR profiles, and 53/54 modeled attributes populated. Long-snap rating remains [UNKNOWN]/NULL.
- [INACCESSIBLE] League Station remains a separate, unimported Week 13 snapshot: 0/32 raw team pages and 0 player rows in the latest artifact. The GitHub runner received HTTP 403 from the hub and all team pages. The workflow summary correctly labels this `NOT_IMPORTED`; a successful core-engine workflow does not mean League Station succeeded.


## League Station public-page audit — December 13, 2026 UTC

- [VERIFIED] All 32 individual League Station Madden 27 team pages were opened from the site's 32-team directory. Every page header identifies the Week 13 update dated Dec. 11, 2026.
- [VERIFIED] The sum of the 32 team-page header counts is exactly 1,979 players. The per-team counts and URLs are preserved in `madden27_league_station_import/public_page_manifest_2026-12-13.json`.
- [VERIFIED] EA's official Week 13 ratings database independently reports 1,979 results, exactly matching the 32 League Station team-page header counts. This independently validates the aggregate 32-team roster count, not the underlying League Station player identities/attributes. The League Station search placeholder's additional 138 records remain unclassified; do not assume they are free agents.
- [VERIFIED] The main ratings hub says its search box searches 2,117 players. That is a search scope, not a team-page row count. The difference is 138; [UNKNOWN] whether those records are free agents, historical/stale players, or another scope difference. Do not classify them without player-level reconciliation.
- [CORRECTION] A separate League Station Madden landing-page search result showed 2,103 players with a Dec. 4 update. That was not the current Week 13 ratings hub count and must not be used as the Week 13 team-page total.
- [INACCESSIBLE] The GitHub Actions runner still receives HTTP 403 from the hub/team-page requests. Browser-visible page headers and counts are now verified, but the raw attribute rows have not been imported into the engine. Latest raw import remains 0/32 pages and 0 player rows.
- [RULE] Keep League Station separate from EA until all raw player rows and attributes are imported and reconciled, including the 138-player hub/team-count difference.

- [VERIFIED] League Station's own Data Sources page states Madden NFL player ratings displayed on its site are EA's property. Treat League Station as a separate published weekly presentation/snapshot to audit against EA, not as an independent creator or authority for the underlying Madden ratings. Source: https://www.leaguestation.com/data-sources (page last updated Dec. 8, 2026).
- [VERIFIED] Public League Station team pages render the full player attribute table in browser-readable page content (example: Baltimore page, 63 players, Week 13 / Dec. 11). The engine's existing HTML-table parser can process a supplied local HTML snapshot, but the automated runner's direct requests still return HTTP 403; no bypass or undocumented endpoint is being used.


## League Station extraction handoff and structured-capture importer — December 13, 2026 UTC

- [USER-REPORTED] A browser-assisted `open_page` extraction path succeeds against the League Station team pages despite Cloudflare blocking the browser's ordinary navigation/simple HTTP clients. The first six AFC East/AFC North pages reported by the user are complete: BUF 56, MIA 63, NE 61, NYJ 60, BAL 63, CIN 58. Each reportedly matches its expected page count and the Week 13 / Dec. 11, 2026 snapshot.
- [NOT YET IN REPOSITORY] The six-team extracted row payloads have not been supplied to this repository; therefore the engine still has 0 imported League Station player rows until actual capture files are committed or provided. Do not count a reported extraction as an engine import.
- [CODE CHANGE] The League Station team importer now preserves supplied `source_reported_player_count` and `iteration` metadata when the source is a structured CSV/JSON capture, while still checking the extracted row count and enforcing a single verified Week 13/date iteration. It continues to reject missing or mismatched count/snapshot metadata rather than inventing values.
- [TEST] Added `tests/test_league_station_structured_capture.py` covering a valid structured CSV team capture and rejection of a mismatched reported count. GitHub Actions validation run 227 completed successfully, including Python compilation, the full test suite, and browser JavaScript syntax validation.
- [NEXT] Continue collecting all 32 team captures. Preserve exact source attribute headers and player IDs; include per-row team abbreviation, `source_reported_player_count`, and `iteration=week_13_2026_12_11`. Keep League Station separate from EA launch/base ratings. The 1,979 total remains a validation target, not permission to pad or delete rows.


- [CODE CHANGE] The engine also accepts a single combined `league_station` CSV/JSON capture and splits it into 32-team audit records. The combined file must carry each row's team assignment, per-team `source_reported_player_count`, and exact `iteration=week_13_2026_12_11`; every team's row count and snapshot are checked before that team is accepted. Partial batches are allowed for incremental capture, but the final 32-team audit still requires complete coverage.
- [IMPORT COMMAND] Once the combined file is available locally: `python madden27_spider_web_engine.py --source league_station=league_station_madden27_week13_2026-12-11.csv --outdir madden27_output`. The combined CSV/JSON must preserve the source's full attribute columns and player IDs. The League Station iteration remains separate from EA's `base` iteration.
