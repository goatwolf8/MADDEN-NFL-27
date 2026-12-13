# MADDEN NFL 27 — Spider Web UI Build 1.1 Test Report

Date: 2026-12-11

## Implemented in this build
- Separate individual-player six-axis Spider Web panel.
- Full-team 11-unit Spider Web: QB, RB, WR, TE, OL, DL, EDGE, LB, CB, S, ST.
- Offense five-unit Spider Web: QB, RB, WR, TE, OL.
- Defense five-unit Spider Web: DL, EDGE, LB, CB, S.
- Explicit missing/cached-axis handling: null or absent values do not become zero or invalid SVG coordinates.
- Unknown player position does not falsely report a complete six-axis radar.
- Current-week schedule selector reads an exact-week schedule export only when the latest live-data audit confirms that the refresh succeeded; stale files are not accepted after a failed refresh.
- Reset restores the individual-player panel title and metadata instead of leaving stale player details visible.

## Tests run
| Test | Result | Evidence |
|---|---|---|
| Browser JavaScript syntax | PASS | `node --check` on extracted application script |
| Python engine syntax | PASS | `python -m py_compile` on engine, live pull, roster/injury sync, launcher |
| Synthetic complete roster render | PASS | Temporary 48-player fixture across 11 unit groups; all 4 radar SVGs rendered |
| Team chart coverage | PASS | Full Team 11 spokes; Offense 5 spokes; Defense 5 spokes |
| OL/DL inclusion | PASS | OL appears in Offense and Full Team; DL appears in Defense and Full Team |
| Missing individual attribute | PASS | Player radar withheld; status `[INCOMPLETE] 1 of 6 axes unavailable` |
| Missing-value handling | PASS | No zero substitution for missing axis |
| Cached null-axis handling | PASS | Explicit cached null remains INCOMPLETE and radar is withheld |
| Exact-week schedule filter | PASS | Temporary multi-season/multi-week fixture returned only the requested season/type/week |
| Weekly matchup UI | PASS | Selected BUF-at-KC fixture set Team A/Team B and rendered all team charts |
| Stale schedule rejection | PASS | Loader requires the latest audit to mark exact-week schedule retrieval successful before reading the JSON file |
| HTML IDs | PASS | No duplicate IDs; all four chart containers occur exactly once |

Synthetic test records were held in `/tmp` test harnesses only and were not added to project data or packaged.

## Not complete / not claimed
- No verified full Madden player database is present in the recovered project files; the prior 3,111/1,240 figures remain unreconciled.
- No complete 32-team player/unit completeness claim.
- Team Overall remains blocked: preserved raw weights total 102 and no approved 100-point allocation exists.
- The exact-week schedule selector is implemented, but dynamic player-by-player cross-position matchup scoring and the original matchup tally rules are not complete. This build does not replace them with an invented permanent matchup matrix.
- No GitHub commit or push was made.

----------------------------------------------------------------------------------------------------
