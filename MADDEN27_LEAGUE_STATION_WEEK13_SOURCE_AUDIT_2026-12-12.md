# Madden NFL 27 — League Station Week 13 Source Audit

**Checked:** 2026-12-12  
**Source:** League Station Madden 27 team ratings pages  
**Scope:** Confirm current snapshot date, searchable league count, team-page structure, and importer compatibility. This is a source audit only; it does not claim a 32-team payload was downloaded or imported.

## Findings

- [VERIFIED] League Station's Madden ratings hub now identifies the current snapshot as **Week 13, December 11, 2026**.
- [VERIFIED] The hub reports **2,117 searchable players**. Its visible league-wide table is explicitly only the 50 highest-rated players; it must not be ingested as the complete dataset.
- [VERIFIED] The hub states that each team's full roster is on its own team page and links all 32 team pages.
- [VERIFIED] The repository already contains 32 team-specific URLs in `LEAGUE_STATION_TEAM_URLS`, and the launcher passes `--use-league-station-32-team-rosters`.
- [VERIFIED] A team page (Cincinnati) reports **58 players**, says it was updated after Week 13 on Dec. 11, and presents the full team table. The parser's date pattern accepts this displayed format and normalizes it to `week_13_2026_12_11`.
- [VERIFIED] The 49 visible attribute headers remain consistent with the previously audited schema mapping. The source does not expose the five engine fields `injury_rating`, `kick_return_rating`, `long_snap_rating`, `kick_power_rating`, and `kick_accuracy_rating`; those must remain NULL for this source.
- [INCOMPLETE] 29 of 32 team pages now have their reported counts independently surfaced in web checks. The original 24-team subtotal was 1,480; five additional verified counts (Baltimore 63, Green Bay 62, Minnesota 60, New Orleans 60, Tennessee 62) bring the 29-team subtotal to **1,787**. Three team counts remain unverified here; do not extrapolate the 32-team total.
- [UNKNOWN] Full 32-page Week 13 row extraction, duplicate/player-ID reconciliation, exact 32-team row total, and successful import into the project database.
- [UNKNOWN] Whether all 2,117 searchable hub players are represented in the 32 team pages; the hub's count is a search-index count, not a completed import audit.

## Independently surfaced team-page counts

| Team | Players reported |
|---|---:|
| Arizona Cardinals | 67 |
| Atlanta Falcons | 64 |
| Buffalo Bills | 56 |
| Carolina Panthers | 63 |
| Chicago Bears | 64 |
| Cincinnati Bengals | 58 |
| Cleveland Browns | 62 |
| Dallas Cowboys | 59 |
| Denver Broncos | 60 |
| Detroit Lions | 67 |
| Houston Texans | 65 |
| Indianapolis Colts | 60 |
| Jacksonville Jaguars | 64 |
| Las Vegas Raiders | 58 |
| Los Angeles Chargers | 65 |
| Miami Dolphins | 63 |
| New York Giants | 64 |
| New York Jets | 60 |
| New England Patriots | 61 |
| Philadelphia Eagles | 56 |
| Pittsburgh Steelers | 61 |
| San Francisco 49ers | 66 |
| Tampa Bay Buccaneers | 55 |
| Washington Commanders | 62 |
| Baltimore Ravens | 63 |\n| Green Bay Packers | 62 |\n| Minnesota Vikings | 60 |\n| New Orleans Saints | 60 |\n| Tennessee Titans | 62 |\n| **29-team subtotal** | **1,787** |

## Engineering implications

1. Use the 32 team-specific pages, not the hub's top-50 table, for the weekly League Station snapshot.
2. Treat Week 13 / Dec. 11, 2026 as a separate snapshot iteration; do not merge its ratings into EA base.
3. Keep the five absent attributes NULL and block any radar axis requiring them.
4. Accept the weekly snapshot only after all 32 pages are read, each page's extracted count matches its reported count, IDs/names are deduplicated under a defensible identity key, and all pages share one iteration label.
5. This audit does not establish that the weekly data has been imported. The actual payload import and 32-team reconciliation remain pending.

## Source pages

- League Station Madden 27 hub: https://www.leaguestation.com/madden/ratings?week=launch
- Cincinnati Bengals team page: https://www.leaguestation.com/madden/ratings/madden-27/cincinnati-bengals
- Repository team-page URL map: `madden27_spider_web_engine.py` / `LEAGUE_STATION_TEAM_URLS`
