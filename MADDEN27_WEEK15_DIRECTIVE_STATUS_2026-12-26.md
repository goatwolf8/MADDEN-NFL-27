# Madden NFL 27 — Week 15 Directive Status (2026-12-26)

Status: BLOCKED — permitted complete Week 15 player-level dataset not obtained. No import claimed.

## Target change
- Week 13 / 2026-12-11 is RETIRED as active target (2026-12-26 directive).
- Active target: League Station, Madden NFL 27, Week 15, update 2026-12-24.
- Canonical iteration: `week_15_2026_12_24`.
- Historical Week 13 audit files remain historical evidence only; they are not the active target and do not prove player-row retrieval.

## Verified 2026-12-26
- GitHub API only; no repository code executed, checked out, imported, built, or tested at runtime.
- `main`: `9d7f973ec2ae68304db5784c7a3e81d7a651f5c0` (untouched).
- Working branch `work/league-station-week13-import`: `87e939bb328b38153c7773a290510c19b04717e4` before this status file.
- League Station ratings page states Week 15 ratings update, Dec 24, 2026.
- League Station Terms: paid data packages are downloadable Excel files with weekly-updates add-on; purchased data is personal/non-commercial, no resale/redistribution/public sharing without written permission; automated scrape/crawl/copy is prohibited.
- No free League Station CSV/JSON/export for the complete Week 15 dataset was found.
- Alternate archive `madden-ratings-data.vercel.app` showed Week 14 CSV/RAW JSON (crawl 2026-12-21), provenance/authorization UNVERIFIED; not used, not Week 15, not labeled League Station.
- EA Week 15 ratings exist as EA data; not substituted for League Station and not labeled League Station.

## Not done / UNKNOWN
- Complete 32-team Week 15 player rows: UNKNOWN / not retrieved.
- Per-team source counts, duplicate audit, normalized CSV/JSON, raw capture, manifest: not produced, because no permitted complete dataset was obtained.
- Engine integration, Team OVR, radar validation, runtime tests: not performed on Week 15 data.
- Five League Station-absent attributes from prior audit remain NULL if/when data is obtained; partial radar axes must remain invalid.

## Exact blocker
A permitted complete League Station Week 15 dataset: purchased Excel/weekly package file supplied by the account holder, or written permission/export access from League Station. Do not scrape in violation of terms; do not substitute EA, Week 14, or Week 13.
