# Madden NFL 27 — Player Dataset Source Reconciliation

**Checked:** 2026-12-11  
**Purpose:** Keep launch/base ratings separate from current weekly Madden ratings and from real NFL roster membership.

| Source | Snapshot | Reported player count | Free agents | Attribute coverage | Status / use |
|---|---|---:|---:|---|---|
| EA official `iteration=1-base` | Base query; EA page currently titled Week 13 | 3,111 | Not shown in page text | Official rating database; engine expects 54 | Canonical base source; direct payload not retrieved in this runtime |
| Recharge.com | Launch, captured 2026-09-14 | 3,111 | 1,240 | 54 ratings | Independent count/completeness cross-check; page says one iteration only; full payload not exposed in web extraction |
| Madden.tools | Latest iteration, Week 13 | 3,150 | 1,178 | Player ratings/profile database; exact full 54-field payload not confirmed | Current snapshot cross-check; not base roster |
| League Station | Week 12 update, Dec. 4, 2026 | 2,103 | Not established | 49 of the engine’s 54 attributes map from the extracted table headers; five fields are not present in the visible header list | Current-week comparison source; distinct snapshot |
| Madden Ratings Hub | Week 12 | 1,971 | Not established | CSV/JSON/Excel controls shown | Distinct weekly archive; downloadable payload not retrieved |
| GitHub `madden-ratings-breakdown` | Launch Ratings label; capture date not established | 2,365 | Not established | 82 columns; 54 ratings | Partial mirror; 746 below EA's 3,111 count; never mark complete |

## Attribute-field coverage note

The League Station Week 12 header text maps 49/54 engine attribute fields (plus OVR). The five fields not found in the extracted header list are `injury_rating`, `kick_return_rating`, `long_snap_rating`, `kick_power_rating`, and `kick_accuracy_rating`. The importer preserves these as NULL; it does not fill them from another iteration. This means some individual Spider Web axes—especially the ST axes—will remain incomplete on that snapshot. The live HTML parse must confirm this header coverage before the snapshot is accepted.

## Reconciled arithmetic

- EA base / Recharge launch count: 3,111.
- Recharge reported free agents: 1,240; implied team-assigned rows: 1,871.
- Madden.tools Week 13: 3,150 total = 1,178 free agents + 1,972 team-assigned rows. Its 32 displayed team counts sum to 1,972.
- Madden.tools therefore reports 39 more total rows than the EA/Recharge launch count, 101 more team-assigned rows, and 62 fewer free agents. These are different snapshots; this is not treated as an error or a direct row reconciliation.
- GitHub mirror: 2,365 rows, 746 below the EA base target.
- League Station and Madden Ratings Hub counts are also weekly snapshots and must not be added to base counts.

## Engineering decision

1. EA `iteration=1-base` remains the canonical base dataset target.
2. The importer now sets canonical `iteration="base"` from that explicit query while retaining the EA display label in `source_iteration_label`.
3. The partial GitHub CSV adapter now maps its field-name variants and team nicknames into the engine's canonical 54-attribute schema. Its `Launch Ratings` label remains distinct when read as a third-party file. The League Station adapter maps the visible 49/54 attribute headers; the five absent fields remain NULL.
4. Madden.tools, League Station and Madden Ratings Hub are current/weekly cross-check sources, not replacements for the base roster.
5. Recharge.com is a launch-count cross-check, not an official EA source and not an imported payload.
6. No player rows are merged across these snapshots merely because names match. The source iteration remains part of the player identity key; retrieval dates are retained as provenance and are not substituted for the iteration.

## Current blocker

[UNKNOWN] Full row-level 3,111-player EA base payload and complete Madden.tools/Recharge payloads are not present in the project runtime. The current environment cannot retrieve the raw payload endpoints. No fake or partial player database has been created.

## Sources

- EA base query: https://www.ea.com/games/madden-nfl/ratings?iteration=1-base
- Recharge launch database: https://www.recharge.com/blog/en-gb/madden-27-ratings-database?p=52110
- Madden.tools Week 13: https://madden.tools/players
- League Station Week 12: https://www.leaguestation.com/madden/ratings?week=launch
- Madden Ratings Hub Week 12: https://madden-ratings-data.vercel.app/
- GitHub partial CSV README: https://github.com/zachxwalton/madden-ratings-breakdown/blob/main/README.md
- GitHub partial CSV: https://github.com/zachxwalton/madden-ratings-breakdown/blob/main/scraper/output/madden27_ratings.csv

----------------------------------------------------------------------------------------------------
