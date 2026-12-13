# MADDEN-NFL-27

Madden NFL 27 — 32-Team Spider Web Engine.

## Full engine launch

Run the refresh-and-launch workflow:

\`\`\`bash
python -m pip install -r requirements.txt
python madden27_launcher.py
\`\`\`

The launcher refreshes the current-season NFL roster, the exact current-week NFL.com injury report, live 32-team standings/latest-game records, and the official EA \`iteration=1-base\` Madden ratings. It then reconciles EA's teamless launch records against Player Ratings Pro using a one-to-one composite identity of normalized player name, position, and launch OVR. Only a successful exact match can set the derived free-agent flags.

The launcher rebuilds the canonical EA dataset from that audited classification and requires:
- 3,111 unique EA player IDs with the \`Launch Ratings\` base iteration.
- All 32 NFL team groups.
- All 1,240 teamless records reconciled as launch free agents; no unexplained teamless records.
- 32 complete Team OVR profiles, each covering all 11 units.
- 53 of 54 modeled Madden attributes are populated across the 3,111-player EA base; `long_snap_rating` is [UNKNOWN] in the EA source and remains NULL rather than being fabricated.
- Current-season 32-team NFL roster coverage and current-week official injury coverage for all scheduled teams.

If any required gate fails, the launcher refuses to open on stale or incomplete data.

## Separate League Station weekly snapshot

League Station's Week 13 / Dec. 11, 2026 pages are a separate Madden ratings snapshot, not part of EA's launch/base roster. The automated runner has received HTTP 403 from the hub and team pages. The project preserves the 32 source URLs and keeps this weekly snapshot marked **[INCOMPLETE]/[INACCESSIBLE]** until its raw rows can be imported and reconciled. It is not silently substituted for EA data and is not a prerequisite for the verified EA-base engine.

## Bundled partial fallback

The repository also preserves a real, structured **2,365-row third-party Launch Ratings mirror** under \`data/third_party/\`. It remains explicitly **[INCOMPLETE]**: EA's base-iteration page separately reports 3,111 records, the mirror has no free-agent rows, and long-snap rating is absent.

To inspect only that fallback:

\`\`\`bash
python madden27_partial_launcher.py
\`\`\`

The fallback is not labeled official EA data. See [DATA_INPUT_STATUS.md](DATA_INPUT_STATUS.md) for the input and source audit.


## Latest refresh — December 13, 2026

The latest full validation passed, including the injury-status parser regression tests. The NFL Week 14 feed contains 329 official rows for all 30 scheduled teams, with ARI and DAL on bye. The current official-versus-secondary audit retains 824 field-level differences for review. All 32 League Station public team-page headers were browser-verified at Week 13 / Dec. 11, with a combined header count of 1,979; the hub search scope is 2,117, leaving 138 records unreconciled. The raw rows remain **[NOT_IMPORTED]/[INACCESSIBLE]** to the runner (HTTP 403); the count manifest is stored separately and is not treated as a player-data import.
