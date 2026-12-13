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
- Engine attribute coverage: **53/54**; long-snap rating is absent for all rows.\n- Complete six-axis player radars: QB 109/109, RB 163/163, WR 278/278, TE 154/154, OL 429/429, DL 245/245, EDGE 215/215, LB 214/214, CB 248/248, S 207/207, ST 0/103 (long-snap field missing).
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
- The UI only labels a master dataset verified when its validation report is fresh (30-hour window), the EA base count matches the expected count, and all 32 League Station pages pass identity, row-count, single-iteration, and hub-snapshot checks. The browser independently checks the live NFL roster/injury audit age and loaded JSON row counts before displaying [VERIFIED].

These are validation gates, not evidence that the full master dataset is complete. The bundled 2,365-row third-party mirror remains a separate partial fallback. The official EA `iteration=1-base` payload has now been retrieved: 3,111 rows, 3,111 unique player IDs, no missing or duplicate IDs, the `Launch Ratings` label on every row, and all 32 team groups represented after resolving the `NY Giants` label to `NYG`. However, 1,240 records have no team ID, no team label, and no explicit free-agent flag. They remain UNKNOWN and the EA base dataset is INCOMPLETE. Player Ratings Pro independently lists 1,240 launch free agents, and the top-listed names overlap with EA's teamless records, but a complete one-to-one identity reconciliation has not been completed; this count is not used to relabel the EA records. League Station's 32/32 page headers match Week 13 (1,979 reported team rows), but its raw pages have not been imported because the automated runner receives HTTP 403.

Roster-source schedule reference: https://nflreadr.nflverse.com/articles/nflverse_data_schedule.html (nflverse documents daily roster updates at 07:00 UTC).

## Upgrade path

Replace this fallback only after the official EA `iteration=1-base` dataset passes the full row, identity, team-assignment, and free-agent classification audit, and the matching League Station snapshot is imported. Preserve this third-party snapshot as a separate historical input; do not merge its rows into EA's official base iteration.

## Post-fix live source verification — December 13, 2026 UTC

- [VERIFIED] The nflverse `roster_2026.csv` release asset is fresh and inside the 30-hour limit. The live pull downloaded 3,100 roster rows and normalized the source's `LA` Rams code to canonical `LAR`; the exported roster contains all 32 canonical team codes.
- [VERIFIED] The official NFL Week 14 report was downloaded from `https://www.nfl.com/injuries/league/2026/reg14`. It contains 329 injury rows, zero ambiguous team resolutions, and complete coverage for all 30 teams scheduled to play. Arizona (`ARI`) and Dallas (`DAL`) are correctly recorded as bye teams, not missing injury reports.
- [VERIFIED] The post-fix live audit reports `all_data_populated=true` and `refresh_acceptable_for_open=true`. The live NFL context is now accepted by the engine's freshness and coverage gates.
- [VERIFIED] The official EA base import retrieved all 3,111 rows and passed pagination, unique-ID, and iteration-label checks. The dataset remains `INCOMPLETE` solely because 1,240 records have null team ID/label and no explicit free-agent flag. The source's blank team fields are not converted to free-agent status.
- [UNKNOWN] Player Ratings Pro's page states that 1,240 players were free agents at launch and the first names match the EA teamless set, but the full 1,240-name/ID one-to-one reconciliation is not complete. Source: https://www.playerratingspro.com/madden/2027/free-agents/

The League Station page headers are browser-verified as a matching Week 13 snapshot across all 32 teams, with 1,979 reported player rows. The automated GitHub Actions runner receives HTTP 403 from the hub and all 32 team pages, so the raw team data was not imported. No League Station rows were fabricated or accepted.
