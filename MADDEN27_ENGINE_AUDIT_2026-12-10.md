# MADDEN NFL 27 — 32-Team Spider Web Engine
## Build integrity audit — 2026-12-10

### Scope lock
This audit is for MADDEN NFL 27 — 32-Team Spider Web Engine only. It does not merge WOLFDEN SPORTS, WOLFPakX8, GODWOLF/M8TRIX8, or SPARI EDGE.

### Original build files preserved
The existing `Madden27_Spider_Web_Engine_Package.zip` was integrity-checked. Its ZIP test returned no corrupt member. It contains the original browser UI, Python reconstruction engine, README, source register, roster/injury sync module, roster/injury source config, and live-data-pull module.

No original source file was modified in this audit.

### Automated QA performed
- Python reconstruction engine imports successfully.
- Python syntax validation passed for the reconstruction engine and live-data-pull module.
- Browser UI JavaScript syntax validation passed with `node --check`.
- Canonical attribute schema: 54 unique attributes.
- NFL team slots: 32.
- Position groups: 11 (QB, RB, WR, TE, OL, DL, EDGE, LB, CB, S, ST).
- Spider Web definition: 6 axes per position group.
- Synthetic QA-only radar calculation: passed (complete six-axis profile).
- Synthetic QA-only Team Overall calculation: passed for all 32 team slots.
- Historical raw Team Overall weights sum to 102; raw weights are retained and present-unit normalization is explicit.

Synthetic QA records were used only to validate calculations. They are not player records and were not added to production data.

### Original interactive UI features confirmed in source
- Import player JSON or CSV and optional Team OVR JSON.
- Team vs Team comparison.
- Player vs Player comparison.
- Team and unit selectors for all 32 teams.
- Six-axis position-specific player radar overlays.
- Comparison scores, attribute-axis differences, and calculation audit table.
- JSON and CSV export of imported records.
- Missing values remain missing; the UI does not create demo players.

### Current source evidence
- EA's public Madden NFL 27 ratings page currently labels its data Week 13 and displays 1,979 results.
- EA's separate `?iteration=1-base` ratings view reports **3,111 results**. This verifies the 3,111 count as the EA base-iteration result count; it does not mean those rows have already been downloaded into the engine. The base iteration and Week 13 snapshot must remain separate.
- League Station's Madden hub says Madden 27 ratings cover 2,103 players and were updated December 4; its player ratings page labels its displayed table as the top 50 and includes a search field for all 2,103 players. This is a distinct snapshot and must not silently overwrite EA's Week 13 or base-iteration snapshots.
- MaddenRatings.com currently exposes Madden NFL 27 Week 12, team pages, free agents, player lists, X-Factor/Superstar lists, best-by-position, best-by-attribute, and best-by-archetype indexes. Treat as a secondary comparison source, not the EA authority.
- NFL/Savant exposes current-season player indexes and advanced statistical leaderboards (for example EPA, receiving, and pass-rush measures). It is an NFL performance-statistics layer, not a Madden ratings source; keep it separate from Madden attributes.
- The eight public League Station sections in the source register were individually checked as live pages: Madden hub, ratings, team matchups, player-vs-player, 99 Club, Madden history, speed inflation, and ratings guide. The exact mapping from each original `share.google` short link to those direct pages remains UNKNOWN; the short links themselves were not accessible to the web retrieval service.
- Original source #11 remains UNKNOWN pending confirmation of its publisher/destination.

### Current NFL roster and injury layer
- Official NFL Week 14, 2026 injury report page is available as of December 10, 2026.
- Thursday Vikings report: Blake Cashman — Questionable; Myles Price, Isaiah Rodgers, Andrew Van Ginkel — Out.
- Thursday Patriots report: Drake Maye — Out.
- Those are the game designations shown on the official NFL page. Practice participation is a separate field and must remain separate.
- The previous live-data pull audit records that its roster and injury downloads failed because the runtime could not resolve external hostnames. Therefore no complete 32-team real-world roster or full Week 14 injury dataset is claimed as imported.
- Missing injury rows are UNKNOWN, not healthy. Madden ratings roster snapshots remain separate from real-world NFL roster membership.

### Not yet complete
- No verified full Madden player dataset has been imported into the interactive UI.
- The EA `iteration=1-base` page reports 3,111 results, but a complete 3,111-row import and validation have not yet been completed.
- No complete 32-team real-world NFL roster import is verified.
- No complete Week 14 injury CSV import is verified.
- The 13 original source links remain preserved in their original order; exact redirect mappings and source #11 remain unresolved.

### Next build action
Continue from the existing engine and source scripts. Resolve source access and import real source records into the existing schema, keeping EA base/weekly iterations, third-party snapshots, real NFL roster membership, and weekly injuries as separate versioned layers. Then load the resulting verified player export into the unchanged browser UI.

----------------------------------------------------------------------------------------------------
