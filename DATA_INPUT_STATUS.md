# Madden NFL 27 — Player Input Status

**Bundled input:** `data/third_party/ea_launch_mirror_2365.csv`

- Source: public GitHub mirror `zachxwalton/madden-ratings-breakdown`
- Source path: `scraper/output/madden27_ratings.csv`
- Source blob SHA: `fc69a942973ab59b318c3a584d6341ff8d0bfe71`
- Retrieved: 2026-12-13 UTC
- Rows: **2,365**
- Unique player IDs: **2,365**
- Duplicate player IDs: **0**
- Columns: **82**
- NFL teams represented: **32/32**
- Free-agent rows: **0**
- Engine attribute coverage: **53/54**; long-snap rating is absent for all rows.\n- Complete six-axis player radars: QB 109/109, RB 163/163, WR 278/278, TE 154/154, OL 429/429, DL 245/245, EDGE 215/215, LB 214/214, CB 248/248, S 207/207, ST 0/103 (long-snap field missing).
- EA's separately observed base-iteration page count: **3,111**.
- Difference: **746 rows**.

## Status

**[INCOMPLETE] PARTIAL THIRD-PARTY SNAPSHOT. NOT AN OFFICIAL EA EXPORT.**

The input is real structured player data and is now bundled in the repository. It is not a complete Madden base roster. It contains no free-agent records, and long-snap rating is absent. Current NFL roster membership and injury reports are not included; those fields remain UNKNOWN.

The browser UI automatically loads this CSV only when verified full JSON output is absent. The UI normalizes the mirror's team nicknames and attribute-column aliases. Player-vs-player profiles are available where the required attributes exist. Team-vs-team and Team Overall are blocked while this partial input is active.

## Launch

```bash
python -m pip install -r requirements.txt
python madden27_partial_launcher.py
```

The launcher serves the HTML and CSV from the repository folder. It does not claim to refresh EA, NFL rosters, or injury reports.

## Upgrade path

Replace this fallback only after the full EA `iteration=1-base` payload is retrieved, imported, and audited. Preserve this third-party snapshot as a separate historical input; do not merge its rows into EA's official base iteration.
