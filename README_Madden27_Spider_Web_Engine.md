# MADDEN NFL 27 — 32-TEAM SPIDER WEB ENGINE

Independent Madden project. It is not WOLFDEN SPORTS, WOLFPakX8, GODWOLF/M8TRIX8, or SPARI EDGE.

## Files
- `Madden27_Spider_Web_Engine.html` — browser UI for importing player data, comparing teams/units, comparing same-unit players with six-axis Spider Webs, and exporting imported records.
- `madden27_spider_web_engine.py` — data ingestion/reconstruction engine. Reads structured CSV, JSON, or HTML tables; preserves missing values; records provenance/conflicts; generates player CSV/JSON, SQLite, validation report, and 32-team Team OVR files.
- `madden27_source_register.json` — original 13 source links and candidate League Station public pages. Candidate destinations are not asserted as mappings to original short links.

The EA ingestion path discovers the current public page build identifier, reads EA's public paginated ratings JSON, uses the reported total/page count, deduplicates by EA player ID, and maps the 54 EA stat keys into the canonical attribute schema. This approach follows the publicly documented structure of the EA ratings page and a public third-party scraper; it does not bypass authentication or access controls. If EA changes its page structure, the source failure is reported instead of inventing records.

## Run the data engine

Install dependencies:

```bash
python -m pip install requests pandas numpy matplotlib beautifulsoup4 lxml
```

Run with verified downloadable data exports:

```bash
python madden27_spider_web_engine.py \
  --source ea_base=ea_base.csv \
  --source league_station=league_station.csv \
  --outdir madden27_output
```

Or attempt public sources (some sites may block automated extraction or provide no static table):

```bash
python madden27_spider_web_engine.py --use-default-sources --outdir madden27_output
```

Do not bypass logins, paywalls, CAPTCHAs, or site restrictions. A failed source is logged; it is not represented as imported.

## Madden player dataset snapshot separation

The canonical base target remains EA `iteration=1-base` (3,111 results on the current official page). Third-party launch and weekly datasets are registered separately: Recharge.com reports the same 3,111 launch count; Madden.tools reports 3,150 for its Week 13 latest-iteration view; League Station and Madden Ratings Hub report different Week 12 counts; the GitHub mirror is partial at 2,365. Do not combine these counts or merge their rows as if they were one roster snapshot.

The EA importer canonicalizes the explicit `iteration=1-base` query to `iteration="base"` for engine calculations while retaining the EA display label in `source_iteration_label`. Team OVR is now calculated within one selected iteration only; a Ratings Snapshot selector prevents base and weekly records from being combined. The launcher also imports all 32 League Station team pages as a separate Week 12 snapshot and verifies each extracted row count against the page-reported count. The visible League Station table headers map 49 of the engine’s 54 attributes; five missing fields remain NULL. The third-party CSV adapter maps known header and team-nickname variants but does not promote the 2,365-row mirror to the canonical base. See `MADDEN27_PLAYER_DATASET_SOURCE_RECONCILIATION.md` and `MADDEN27_PLAYER_DATASET_INGESTION_PATCH_REPORT.md`.

## Live NFL records refresh

`madden27_nfl_records_refresh.py` refreshes the separate real-NFL records overlay on every launcher run. NFL.com is the standings authority for division records and conference ranks. For each team's latest completed game, the refresher tries the nflverse schedule/results feed first; if that source is blocked, unavailable, malformed, or fails 32-team coverage, it automatically falls back to NFL.com weekly schedule pages (`/schedules/{season}/by-week/week-{week}`) for Weeks 1–18. The fallback accepts only explicitly `FINAL` games and ignores scheduled future games. It validates 32 teams, 8 divisions, 16 ranks per conference, win percentages, point totals, and latest-game coverage before atomically replacing `madden27_nfl_records_live.json`. Previous live snapshots are archived under `records_archive/`.

If both results sources are unavailable or any parser returns incomplete coverage, the refresh exits nonzero and the launcher refuses to open the engine on stale live records. Opening the HTML outside the launcher may display the separately labeled historical Week 13 snapshot as a fallback; it does not pretend that snapshot is current.

The refresh parser is covered by fixture-based tests in `tests/test_nfl_records_refresh.py` and `tests/test_nflcom_fallback.py`. The official NFL.com schedule page was checked and its final-score entry format is confirmed. Direct runtime fetches from this build environment still fail DNS resolution for both `www.nfl.com` and `raw.githubusercontent.com`, so a full live 32-team runtime refresh remains [INCOMPLETE] until executed in a network-enabled launcher environment.

## Open the UI
Open `Madden27_Spider_Web_Engine.html` in a modern browser. Import `madden27_master.json` or `madden27_master.csv` generated by the Python engine. Optionally import `madden27_team_overalls.json` for the explicit Team OVR calculation audit.

## Team Overall method — v6 (strict 0–100 scale)

The original relative unit weights are preserved exactly as recovered. Their raw values total 102. The engine does **not** add those raw values to produce a rating and does **not** use the rounded display percentages as the calculation. It computes a weighted average by dividing the weighted sum by the sum of the raw weights (102). This is mathematically equivalent to effective weights totaling exactly 100%.

| Unit | Original raw weight | Effective share |
|---|---:|---:|
| QB | 15 | 14.705882% |
| OL | 14 | 13.725490% |
| WR | 11 | 10.784314% |
| EDGE | 11 | 10.784314% |
| CB | 11 | 10.784314% |
| DL | 10 | 9.803922% |
| RB | 8 | 7.843137% |
| S | 6 | 5.882353% |
| LB | 6 | 5.882353% |
| TE | 6 | 5.882353% |
| ST | 4 | 3.921568% |
| **Total** | **102** | **100.000000%** |

Exact calculation:

`Team OVR = Σ(unit OVR × original raw weight) ÷ 102`

Each unit OVR is the mean Madden OVR of the highest-rated configured starter slots. Every source unit rating must be within 0–100. All 11 unit scores are required. If any unit is missing or incomplete, Team OVR is `null` / `[INCOMPLETE]`; missing data is never substituted with zero, and the other units are not renormalized around it. A range guard rejects any final result outside 0–100.

The audit exposes the original raw weight, effective share, each team's actual per-unit contribution to Team OVR, and the final calculation. The CSV and JSON exports retain those values.

Starter-slot counts (QB1, RB2, WR3, TE1, OL5, DL2, EDGE2, LB2, CB2, S2, ST2) remain explicit model assumptions and should be validated before treating Team OVR as final.

A team unit is unavailable unless the imported roster contains at least the configured number of rated players in that unit. Team records still exist for all 32 NFL teams; missing data remains null and status is PARTIAL or NO_RATINGS.

## Important data rules
- Madden game version and real NFL performance data are separate concepts.
- The default roster season is 2026; actual source season/iteration metadata must be preserved when supplied.
- No invented player ratings or roster records.
- Unknown source iteration is marked `current_unverified`; no fabricated week label.
- MUT card data stays separate from Play Now roster data.
- Missing ratings remain null, not zero.
- Player Spider Web axes are unit-specific. A chart is withheld if required axes are incomplete.
- Radar axes are derived means of source attributes; they do not overwrite original Madden attributes or OVR.
- Source #11 remains unidentified until independently established.
- The 13 original share.google URLs are retained exactly. The eight candidate League Station pages are listed separately and are not falsely mapped to individual short links.

## Known scope boundary
This is a current recovered build of the data engine and browser comparison interface. It does not contain a full 3,111-player roster because no verified complete Madden 27 roster export was available to populate it. It does not claim that all 32 Team OVRs are complete. Load verified player data to populate the engine.

## External implementation reference
The EA ratings pagination pattern was cross-checked against the public `zachxwalton/madden-ratings-breakdown` repository scraper. The engine independently maps the EA stat keys into its own canonical schema and records the original EA source URL.

## Current NFL roster + injury-report layer (2026 Week 14)

The project now has a separate companion sync module:

- `madden27_nfl_roster_injury_sync.py`
- `madden27_roster_injury_sources.json`

It deliberately keeps three datasets separate:

1. EA Madden 27 ratings roster snapshots (base and weekly iterations).
2. Current real-world NFL roster membership (active roster, practice squad, and reserve lists).
3. The current official NFL weekly injury report (injury, practice participation, and game status).

Current NFL roster source: A to Z Sports' 32-team 2026 roster builder, hub updated December 9, 2026. The source exposes an individual roster page for each club and separates active roster, practice squad, and reserve lists. The roster pages are not Madden ratings pages.

Primary injury source: NFL.com official Week 14, 2026 injury report, retrieved/verified December 10, 2026. Do not use older team-level injury pages as the current weekly report; some pages can lag the week. The sync module intentionally uses the NFL official weekly report as the primary injury feed.

Run the companion sync on a machine with internet access:

```bash
python -m pip install requests beautifulsoup4 pandas lxml
python madden27_nfl_roster_injury_sync.py --outdir madden27_status
```

It writes `current_nfl_rosters_2026.csv`, `nfl_week14_injuries_2026.csv`, and `sync_audit.json`. The audit reports the number of team pages actually retrieved and parsed. Do not label the live roster complete unless all 32 team roster pages were retrieved. Do not interpret a missing injury row as healthy. Injury rows that cannot be reconciled to a unique current roster player remain unresolved rather than being assigned to a guessed team.

**Important execution status:** the sources and sync module are configured, but the live download has not been run in this environment because its container has no outbound DNS/network access. Therefore no claim is made that the current 32-team player records or Week 14 injury rows have already been imported into the database.

## Live-data pull v2 — nflverse + official weekly report

A second, more direct pull path has been added:

- `madden27_live_data_pull.py`
- Primary structured roster download: `https://github.com/nflverse/nflverse-data/releases/download/rosters/roster_2026.csv`
- Official current-week injury report: `https://www.nfl.com/injuries/league/2026/REG14`
- Secondary injury cross-check: Sharp Football Analysis Week 14 all-team report.
- Supplemental archive: `https://github.com/nflverse/nflverse-data/releases/download/injuries/injuries_2026.csv` (must be freshness-checked using `date_modified`; it is not automatically treated as current Week 14).
- Depth-chart cross-check: RotoWire 2026 all-32-team depth charts.

Run:

```bash
python -m pip install requests pandas beautifulsoup4 lxml
python madden27_live_data_pull.py --outdir madden27_live_data
```

Expected outputs when the network requests succeed:

- `nflverse_roster_2026_raw.csv` — preserved source download.
- `current_nfl_rosters_2026.csv` — normalized source roster export (original columns retained).
- `nflverse_injuries_2026_archive.csv` — separate historical/weekly injury archive.
- `nfl_week14_injuries_2026_official.csv` — current official weekly injury report.
- `nfl_week14_injuries_2026_secondary.csv` — Sharp Football cross-check.
- `injury_source_conflicts_week14_2026.csv` — disagreements, if any.
- `live_data_pull_audit.json` — retrieval, source coverage, errors, and hard status flags.

**Execution result in this ChatGPT container:** the script compiled and was run, but all direct HTTPS requests failed because this container cannot resolve external hosts. The audit correctly reports `roster_imported=false`, `official_current_week_injury_imported=false`, and `all_data_populated=false`. No fabricated rows or empty-as-healthy assumptions were added. This is a network restriction of this execution environment, not evidence that the source datasets do not exist.

The nflverse dictionaries confirm the roster fields include team, position, status, full_name, player IDs, and depth-chart position; the injury dictionary includes team, week, player, practice/game status, and `date_modified`. The nflverse update schedule says roster and injury data update daily during the season. Check the source timestamp on every run.


## Player and team Spider Web UI update — build 1.1

The browser engine now has four distinct Spider Web views:

1. **Individual Player Skill Spider Web** — select one imported player and render that player's six position-specific Madden skill axes without selecting a second player.
2. **Full Team Spider Web** — 11 unit-OVR spokes: QB, RB, WR, TE, OL, DL, EDGE, LB, CB, S, and ST.
3. **Offense Spider Web** — five unit-OVR spokes: QB, RB, WR, TE, and OL.
4. **Defense Spider Web** — five unit-OVR spokes: DL, EDGE, LB, CB, and S.

The offense and defense charts explicitly include **OL** and **DL** as their own unit spokes. Team charts compare the selected Team A and Team B. Each unit score is the mean Madden OVR of the highest-rated configured starter slots; this is a calculated unit measure, not an EA-published team radar or Team Overall. The full-team chart includes ST as its eleventh spoke.

The individual six-axis table lists source Madden attributes and flags unavailable axes as INCOMPLETE. Missing values are never converted to zero. A missing axis blocks the individual radar rather than drawing an invalid polygon. The cached-axis reader also validates missing/null axis values before rendering.

### Current-week schedule and matchup selector

The live pull now extracts the exact `season + game_type + week` slate from the nflverse schedule and writes:
- `weekly_matchups_<season>_<game_type>_week<week>.json`
- `weekly_matchups_<season>_<game_type>_week<week>.csv`

The browser UI reads the matching JSON file from the live-data output folder. Selecting a listed game sets away/home teams and runs the team Spider Web comparison for those opponents. The audit records `weekly_matchups_imported` and `weekly_matchup_count`. If the exact-week file cannot be retrieved or parsed, the selector reports UNKNOWN; it does not manufacture games.

**Scope boundary:** This schedule selector wires the weekly slate into team comparisons; it does not yet calculate the original player-by-player cross-position matchup tally. That separate scoring logic must refresh with each week's schedule and verified Madden player data. The exact original weekly matchup tally rules are not fully recovered, so this build does not claim that the weekly matchup engine is complete or substitute a guessed permanent matrix.

## Real NFL team records overlay (v7)

`madden27_nfl_records_2026_through_week13.json` contains the 2026 regular-season records and standings for all 32 NFL teams through Week 13, sourced from NFL.com division and conference standings. The browser UI prefers `madden27_nfl_records_live.json`, refreshed on every launcher run, and falls back only to the clearly labeled historical Week 13 snapshot if opened outside the strict launcher. The launcher blocks if the live refresh does not validate 32 teams and 32 latest-game rows. The browser UI displays the selected Team A / Team B records in a separate panel. Real NFL records are context only and are not inputs to Madden ratings, unit scores, Team OVR, player Spider Webs, or matchup calculations. Latest completed games are reconciled for all 32 teams from NFL.com Week 13/Week 12 schedules, with Minnesota and New England updated to the Dec. 10 Week 14 final. The Week 13 historical standings snapshot has a separate 32-team audit; see `MADDEN27_NFL_WEEK13_STANDINGS_AUDIT_REPORT.md`.

----------------------------------------------------------------------------------------------------
