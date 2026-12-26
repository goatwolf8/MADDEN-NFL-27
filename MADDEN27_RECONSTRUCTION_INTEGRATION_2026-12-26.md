# Reconstruction module integration — 2026-12-26

Additive adapter only. The Spider Web Engine remains source of truth for its
32 teams, 11 position groups, 54 attributes, six radar axes, comparisons,
import/export, validation, and 11-unit Team OVR (0-100). No competing
database or second Team OVR formula was created; engine files unchanged.

Added: `madden27_reconstruction_adapter.py`,
`tests/test_reconstruction_adapter.py` (synthetic fixtures only), this report.

Corrections applied: season 2026 (2027 rejected); source+snapshot explicit
(no Week 12/generic-current default; current target
`week_15_2026_12_24` must still be passed explicitly); blank/unrecognized
team = UNKNOWN, never inferred free agent; missing ratings stay NULL;
radar axis valid only when all required attributes present; identity key is
source-scoped (player id, else normalized name+position) with duplicate
detection; cross-source/snapshot conflicts reported, never merged; EA,
League Station, third-party and MUT data stay distinct by source label.

Provenance/blocker: the uploaded `madden27_reconstruction.py` was not found
in the repository or workspace at inspection time, so no code was copied
from it; useful capabilities were reimplemented as the adapter above.
League Station Week 15 player-level data remains [BLOCKED] on a permitted
complete dataset (paid package/written permission); nothing was substituted
or fabricated, and no synthetic record enters production data.

Testing: adapter unit tests run locally (synthetic). Existing repository
test suite / runtime launch NOT run — repository code was not executed
under the standing security restriction; static/API inspection only.
