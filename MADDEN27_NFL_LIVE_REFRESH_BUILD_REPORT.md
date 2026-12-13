# Madden NFL 27 — Live NFL Records Refresh Build Report

**Build date:** 2026-12-11  
**Scope:** Automatic refresh of the separate real-NFL standings/latest-game overlay; no Madden rating or Spider Web formula changes.

## Source order now implemented

1. **NFL.com division standings** — authoritative W-L-T, win percentage, PF/PA, division ordering and streak fields.
2. **NFL.com conference standings** — authoritative conference ranks.
3. **nflverse schedule/results CSV first** for latest completed game per team.
4. **NFL.com weekly schedule/results pages as automatic fallback** if nflverse is blocked, unavailable, malformed, or fails 32-team coverage.

The fallback reads the NFL.com `/schedules/{season}/by-week/week-{week}` pages for Weeks 1–18. It accepts only rows explicitly marked `FINAL`, parses the final score/date/team names, and selects each team's chronologically latest completed game. Scheduled games without a FINAL marker are ignored. Source URLs and the nflverse failure reason are retained in the refresh audit.

## Validation behavior

- Require exactly 32 unique teams and 32 latest-game rows.
- Require all eight divisions, four teams each, with rank positions 1–4.
- Require AFC and NFC conference ranks 1–16 with no gaps or duplicates.
- Recalculate win percentage and reject mismatches.
- Select latest game by date/week; do not use a scheduled future game.
- Write atomically only after validation; archive the prior output before replacement.
- Keep real NFL records isolated from Madden player ratings, official Madden OVR, unit OVR, Team OVR, Spider Web axes and matchup scores.

## Tests

- [VERIFIED] Python syntax compilation passes.
- [VERIFIED] Existing NFL records refresh tests pass: full 32-team fixture, duplicate-team rejection, incomplete schedule rejection.
- [VERIFIED] New NFL.com fallback parser fixture passes: 32-team coverage, Week 14 Vikings–Patriots latest-game precedence, and exclusion of scheduled games without FINAL.
- [VERIFIED] NFL.com schedule page structure was checked against the official page; it exposes a completed game as `Vikings 10, Patriots 9, FINAL, Thursday, December 10th`.

## Live network limitation

- [INCOMPLETE] A direct runtime fetch attempt to both `www.nfl.com` and `raw.githubusercontent.com` failed DNS resolution in this build environment. The fallback parser is fixture-tested, and the official NFL.com page structure is verified through web retrieval, but a full live 32-team refresh from the runtime has not been executed here. The launcher will still block rather than silently claim a live refresh succeeded if the runtime cannot reach either provider.

## Official source reference

- NFL.com schedule: https://www.nfl.com/schedules
- NFL.com 2026 weekly schedule example: https://www.nfl.com/schedules/2026/by-week/week-14
- NFL.com standings: https://www.nfl.com/standings/division/2026/reg and https://www.nfl.com/standings/conference/2026/reg
- nflverse schedule CSV: https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv

----------------------------------------------------------------------------------------------------
