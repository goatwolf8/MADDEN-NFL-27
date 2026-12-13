# Madden NFL 27 — Player Dataset Ingestion Patch Report

**Date:** 2026-12-11  
**Scope:** EA base-iteration classification and partial third-party CSV compatibility. No production player records were fabricated or added.

## Source evidence

- [VERIFIED] EA's official `iteration=1-base` ratings page currently displays 3,111 results and is labeled Madden NFL 27 Player Ratings — Week 13.
- [VERIFIED] The public `zachxwalton/madden-ratings-breakdown` README reports 2,365 players and 82 columns for its CSV. That is 746 fewer rows than EA's current 3,111-result count.
- [VERIFIED] Recharge.com independently reports 3,111 launch players, 1,240 free agents and 54 attributes (captured 2026-09-14); its full player payload is not exposed by the page extraction.
- [VERIFIED] Madden.tools currently reports 3,150 Week 13 players, including 1,178 free agents; its 32 published team counts sum to 1,972 team-assigned players. This is a current weekly snapshot, not the launch/base snapshot.
- [VERIFIED] League Station exposes a 2,103-player Week 12 snapshot. The extracted table headers map 49 of the engine’s 54 attributes; five fields are not visible in the header list. Madden Ratings Hub reports 1,971 Week 12 rows. These remain separate weekly sources.
- [VERIFIED] A sample from the mirror CSV uses the iteration label `Launch Ratings`, team nicknames in `team_short` (for example `Bengals`), and noncanonical attribute header names (for example `block_shed_rating`, `carry_rating`, `catch_rating`, and `route_run_deep_rating`).
- [INCOMPLETE] The complete 2,365-row CSV has not been downloaded into this runtime. It is not imported into the production dataset.

## Code changes

1. The EA importer now treats the explicit `iteration=1-base` query as the canonical base-iteration selector. It writes `iteration="base"` for rank grouping and completeness counting, while preserving EA's returned display label separately as `source_iteration_label`.
2. The raw source iteration label remains in source-record provenance and is included in player JSON/CSV outputs.
3. The normalizer now recognizes the mirror's noncanonical attribute headers and maps its 32 team nicknames to canonical team abbreviations.
4. The mirror is registered as a partial third-party source. It is explicitly not a substitute for the official 3,111-row EA base roster.
4a. The launcher now requests all 32 League Station team pages as a separate weekly iteration and checks each page’s extracted row count against its published player count. The visible table maps 49/54 attributes; the remaining five fields stay NULL.
5. Team OVR calculations are now isolated by Madden iteration. Base is the default when present; separate weekly Team OVR reports are written, and the browser requires one selected snapshot. Multiple non-base snapshots without a selection block Team OVR.

## Tests

- [VERIFIED] EA `iteration=1-base` query canonicalizes to `base` while preserving `Launch Ratings` as the raw source label.
- [VERIFIED] A non-base query is not rewritten.
- [VERIFIED] Raw iteration label survives normal normalization.
- [VERIFIED] Mirror CSV field aliases and nickname team mapping normalize correctly in a representative sample.
- [VERIFIED] Python Team OVR output is generated separately per iteration; the base and Week 13 synthetic test snapshots produce different independent scores with no mixing.
- [VERIFIED] Browser iteration selector filters player profiles, player comparisons, and Team OVR to the selected snapshot.
- [VERIFIED] Existing Python Team OVR tests and browser Team OVR tests remain passing.

## Hard blocker

- [UNKNOWN] Actual 3,111 EA player payload in the local runtime.
- [UNKNOWN] Actual row-level completeness, free-agent count, per-team/per-position counts, duplicates, missing attributes, and roster assignments until the complete payload is downloaded.
- [INCOMPLETE] The build environment cannot resolve `www.ea.com` or `raw.githubusercontent.com` for direct payload download. No partial mirror has been falsely promoted to the official base roster.

## Sources

- EA official base query: https://www.ea.com/games/madden-nfl/ratings?iteration=1-base
- Third-party mirror README: https://github.com/zachxwalton/madden-ratings-breakdown/blob/main/README.md
- Third-party mirror CSV: https://github.com/zachxwalton/madden-ratings-breakdown/blob/main/scraper/output/madden27_ratings.csv

----------------------------------------------------------------------------------------------------
