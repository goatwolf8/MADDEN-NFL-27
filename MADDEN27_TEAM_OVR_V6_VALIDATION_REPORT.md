# Madden NFL 27 — Team OVR v6 rebuild validation

## Correct calculation

The original relative weights are preserved (raw total 102). Team Overall is calculated as:

`Team OVR = sum(unit OVR × original raw weight) / 102`

This is a weighted average, equivalent to effective shares totaling exactly 100%. Rounded display percentages are not used to calculate the rating. Every unit OVR must be 0–100, all 11 units must be complete, and the final Team OVR is range-checked to 0–100. Missing units block the total; they are not set to zero and the remaining weights are not renormalized.

The UI and data export expose raw weights, effective shares, and each unit's actual contribution to the Team OVR calculation.

## Executed tests

- Python engine syntax compilation: PASS.
- Browser JavaScript syntax check (`node --check`): PASS.
- Python calculation across all 32 synthetic team fixtures: PASS.
- All unit ratings 100 -> Team OVR 100: PASS.
- All unit ratings 0 -> Team OVR 0: PASS.
- All unit ratings 50 -> Team OVR 50: PASS.
- Non-uniform weighted-average reconciliation: PASS (see test suite).
- Sum of per-unit contributions reconciles to Team OVR: PASS.
- Missing OL unit blocks only that team's Team OVR: PASS.
- Source OVR 101 is excluded and causes incomplete unit / no Team OVR: PASS.
- Browser calculation boundary and missing/invalid tests: PASS.

All generated player fixtures exist only inside test code and are not part of the production roster dataset.

## Project limitations not solved by this Team OVR rebuild

- A verified complete Madden 27 player dataset is still not present in the recovered package.
- Full 32-team roster/unit completeness remains incomplete until real records are imported and audited.
- The original dynamic weekly player-versus-player matchup scoring/tally rules remain incomplete; the weekly schedule selector alone is not that formula.
- No GitHub commit or push is included.

----------------------------------------------------------------------------------------------------
