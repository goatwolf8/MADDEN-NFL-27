# Madden NFL 27 — Team OVR Iteration Isolation Report

**Date:** 2026-12-11

## Defect found

The prior Team OVR path grouped all merged player rows by team without first restricting them to one Madden ratings iteration. If base and weekly snapshots were both imported, the same player could appear more than once and ratings from different snapshots could contaminate the unit averages and Team OVR.

## Fix implemented

- Python Team OVR now accepts an explicit `iteration_scope` and filters rows before unit calculations.
- The default calculation selects `base` when available; otherwise it selects the sole available iteration. If multiple non-base iterations exist and no selection is available, Team OVR is blocked with `SNAPSHOT_SELECTION_REQUIRED`.
- `madden27_team_overalls_by_iteration.json` now contains separate Team OVR reports for every imported iteration.
- `madden27_team_overalls.json` and CSV identify the exact `iteration_scope` used.
- The browser UI now has a Ratings Snapshot selector. Player comparisons, player profiles, Team OVR, and unit ranks use only the selected snapshot.
- A Team OVR override is applied only when its `iteration_scope` matches the selected browser snapshot.
- The original Madden player ratings are not modified. No records are merged across different iteration keys.

## Tests

- [VERIFIED] Synthetic test-only base rows produce Team OVR 50.00 while separate Week 13 rows produce 80.00; no cross-snapshot averaging occurs.
- [VERIFIED] Multiple non-base snapshots with no selection produce `SNAPSHOT_SELECTION_REQUIRED` and no Team OVR.
- [VERIFIED] `build_outputs` writes separate Team OVR results for base and Week 13, with base selected as the default.
- [VERIFIED] Browser iteration filter tests confirm that base, Week 13, and Week 12 rows remain isolated and empty selection returns no rows.
- [VERIFIED] Existing Team OVR formula tests remain passing.

## Remaining limitation

[INCOMPLETE] The real 3,111-player EA base payload is still not present in the project runtime. These tests use synthetic records only to validate isolation behavior; no synthetic players were added to production data.

----------------------------------------------------------------------------------------------------
