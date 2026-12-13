# Madden NFL 27 — League Station Week 13 Source Audit

**Checked:** 2026-12-12  
**Source:** League Station Madden 27 team ratings pages  
**Scope:** Separate the current hub snapshot from the team-page snapshot, verify searchable league count, team-page structure, and importer compatibility. This is a source audit only; it does not claim a 32-team payload was downloaded or imported.

## Findings

- [VERIFIED] League Station's Madden ratings hub now identifies the current snapshot as **Week 13, December 11, 2026**.
- [VERIFIED] The hub reports **2,117 searchable players**. Its visible league-wide table is explicitly only the 50 highest-rated players; it must not be ingested as the complete dataset.
- [VERIFIED] The hub states that each team's full roster is on its own team page and links all 32 team pages.
- [VERIFIED] The repository already contains 32 team-specific URLs in `LEAGUE_STATION_TEAM_URLS`, and the launcher passes `--use-league-station-32-team-rosters`.
- [VERIFIED] The currently linked Cincinnati team page reports **58 players** and identifies its table as Week 12, Dec. 4, 2026. The Kansas City and Los Angeles Rams team-page search results also explicitly show Week 12, Dec. 4. Team-page results must not be labelled Week 13 merely because the hub has advanced.
- [VERIFIED] The 49 visible attribute headers remain consistent with the previously audited schema mapping. The source does not expose the five engine fields `injury_rating`, `kick_return_rating`, `long_snap_rating`, `kick_power_rating`, and `kick_accuracy_rating`; those must remain NULL for this source.
- [INCOMPLETE] 29 of 32 team-page counts have been surfaced from indexed pages, but the indexed pages do not all establish the same update week/date. The 29 observed counts total **1,787** arithmetically, but that subtotal is not a valid unified snapshot total. Three team counts remain unverified. Do not use the subtotal as a Week 13 total or extrapolate the 32-team total.
- [UNKNOWN] Full 32-page Week 13 row extraction, duplicate/player-ID reconciliation, exact 32-team row total, and successful import into the project database.
- [UNKNOWN] Whether all 2,117 searchable hub players are represented in the 32 team pages; the hub's count is a search-index count, not a completed import audit.

## Independently surfaced team-page counts (mixed/individually dated; not a reconciled snapshot)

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
| Baltimore Ravens | 63 |\n| Green Bay Packers | 62 |\n| Minnesota Vikings | 60 |\n| New Orleans Saints | 60 |\n| Tennessee Titans | 62 |\n| **29-page arithmetic subtotal (not snapshot-validated)** | **1,787** |

## Engineering implications

1. Use the 32 team-specific pages, not the hub's top-50 table, for the weekly League Station snapshot.
2. Treat Week 13 / Dec. 11, 2026 as a separate snapshot iteration; do not merge its ratings into EA base.
3. Keep the five absent attributes NULL and block any radar axis requiring them.
4. Accept the weekly snapshot only after all 32 pages are read, each page's extracted count matches its reported count, IDs/names are deduplicated under a defensible identity key, and all pages share one iteration label.
5. This audit does not establish that the weekly data has been imported. The actual payload import and 32-team reconciliation remain pending.

## Source pages

- League Station Madden 27 hub: https://www.leaguestation.com/madden/ratings?week=launch
- Cincinnati Bengals team page (indexed result showed Week 12 / Dec. 4): https://www.leaguestation.com/madden/ratings/madden-27/cincinnati-bengals\n- Kansas City Chiefs team page (indexed result showed Week 12 / Dec. 4): https://www.leaguestation.com/madden/ratings/madden-27/kansas-city-chiefs\n- Los Angeles Rams team page (indexed result showed Week 12 / Dec. 4): https://www.leaguestation.com/madden/ratings/madden-27/los-angeles-rams
- Repository team-page URL map: `madden27_spider_web_engine.py` / `LEAGUE_STATION_TEAM_URLS`

## Recheck — December 13, 2026

The public hub still identifies the current update as **Week 13, Dec 11, 2026**:
- Hub: https://www.leaguestation.com/madden/ratings?week=launch

A fresh source check still finds team pages on mixed iterations:
- Kansas City Chiefs: **Week 12, Dec 4, 2026** — https://www.leaguestation.com/madden/ratings/madden-27/kansas-city-chiefs
- Los Angeles Rams: **Week 12, Dec 4, 2026** — https://www.leaguestation.com/madden/ratings/madden-27/los-angeles-rams
- Los Angeles Chargers: **Week 12, Dec 4, 2026** — https://www.leaguestation.com/madden/ratings/madden-27/los-angeles-chargers
- Cincinnati Bengals: **Week 13, Dec 11, 2026** — https://www.leaguestation.com/madden/ratings/madden-27/cincinnati-bengals
- Philadelphia Eagles: **Week 13, Dec 11, 2026** — https://www.leaguestation.com/madden/ratings/madden-27/philadelphia-eagles

**Result:** [VERIFIED] At least three team pages are stale relative to the hub. The 32-team League Station import must remain blocked; do not combine Week 12 pages with the Week 13 snapshot. This is source-page evidence, not a claim that all 32 pages were rechecked individually.

## Latest indexed-source spot-check — December 12, 2026

The hub still advertises the Week 13 / Dec. 11, 2026 snapshot. A fresh targeted check of team pages confirms that the mixed-iteration problem remains:

- [VERIFIED] Philadelphia Eagles: Week 13, Dec. 11, 2026 — https://www.leaguestation.com/madden/ratings/madden-27/philadelphia-eagles
- [VERIFIED] Kansas City Chiefs: Week 12, Dec. 4, 2026 — https://www.leaguestation.com/madden/ratings/madden-27/kansas-city-chiefs
- [VERIFIED] Los Angeles Rams: Week 12, Dec. 4, 2026 — https://www.leaguestation.com/madden/ratings/madden-27/los-angeles-rams
- [VERIFIED] Los Angeles Chargers: Week 12, Dec. 4, 2026 — https://www.leaguestation.com/madden/ratings/madden-27/los-angeles-chargers
- [VERIFIED] New York Jets: Week 12, Dec. 4, 2026 — https://www.leaguestation.com/madden/ratings/madden-27/new-york-jets
- [VERIFIED] Cincinnati Bengals: the current indexed page content is surfaced, but the result excerpt used in this check did not expose its update-week header; do not count it as Week 13 without parsing the page header.

**Updated conclusion:** at least four specifically checked team pages (KC, LAR, LAC, NYJ) are confirmed Week 12 while the hub is Week 13. Eagles is confirmed Week 13. This remains a spot-check, not a full 32-page audit. The importer must continue to reject the full League Station snapshot until all 32 pages are fetched and each page's parsed iteration exactly matches the hub iteration.

## Full 32-team page-header recheck — December 12, 2026

[VERIFIED] The hub currently publishes **Week 13, Dec. 11, 2026**. I followed the hub's own team links and checked the update header on every one of the 32 team pages. All 32 now report the same Week 13 / Dec. 11 snapshot. This supersedes the stale-page spot-checks above; those pages have since refreshed.

| Team | Reported players | Team | Reported players |
|---|---:|---|---:|
| Arizona Cardinals | 67 | Atlanta Falcons | 64 |
| Baltimore Ravens | 63 | Buffalo Bills | 56 |
| Carolina Panthers | 63 | Chicago Bears | 64 |
| Cincinnati Bengals | 58 | Cleveland Browns | 62 |
| Dallas Cowboys | 59 | Denver Broncos | 60 |
| Detroit Lions | 67 | Green Bay Packers | 62 |
| Houston Texans | 65 | Indianapolis Colts | 60 |
| Jacksonville Jaguars | 64 | Kansas City Chiefs | 62 |
| Las Vegas Raiders | 58 | Los Angeles Chargers | 65 |
| Los Angeles Rams | 65 | Miami Dolphins | 63 |
| Minnesota Vikings | 60 | New England Patriots | 61 |
| New Orleans Saints | 60 | New York Giants | 64 |
| New York Jets | 60 | Philadelphia Eagles | 56 |
| Pittsburgh Steelers | 61 | San Francisco 49ers | 66 |
| Seattle Seahawks | 65 | Tampa Bay Buccaneers | 55 |
| Tennessee Titans | 62 | Washington Commanders | 62 |

**Reported-count arithmetic:** 32/32 team pages; **1,979 total player rows** across the published team-page counts. Every page header checked reads `Updated after the Week 13 ratings update, Dec 11, 2026`.

**Important boundary:** this verifies the current public page headers and each page's reported player count. It does **not** yet prove the importer extracted every row, that each extracted count matches its page header, or that player IDs/keys are complete and globally unique. The 32-team snapshot is now eligible for a full import attempt; it is not yet an imported/validated dataset. Keep the launcher gate in place until the raw page import passes row-count, identity, duplicate, and schema audits.

Hub: https://www.leaguestation.com/madden/ratings?week=launch
Canonical team page URLs remain defined in `LEAGUE_STATION_TEAM_URLS` in `madden27_spider_web_engine.py`.
