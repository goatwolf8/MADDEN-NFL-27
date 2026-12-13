#!/usr/bin/env python3
"""Launch the Madden NFL 27 Spider Web engine after fresh source pulls.

Every launch refreshes:
  1) Current NFL roster membership + the exact current-week NFL.com injury report.
  2) The official EA Madden 27 ratings roster.

The UI is served locally and auto-loads only the files produced by this run.
If a required refresh fails or coverage checks fail, the launcher refuses to
serve the app rather than silently opening stale data.
"""
from __future__ import annotations
import argparse
import json
import subprocess
import sys
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LIVE_DIR = ROOT / "madden27_live_data"
MADDEN_DIR = ROOT / "madden27_output"
LIVE_AUDIT = LIVE_DIR / "live_data_pull_audit.json"
MADDEN_AUDIT = MADDEN_DIR / "madden27_validation_report.json"
RECORDS_AUDIT = ROOT / "madden27_nfl_records_refresh_audit.json"
RECORDS_FILE = ROOT / "madden27_nfl_records_live.json"
APP_FILE = "Madden27_Spider_Web_Engine.html"
EA_URL = "https://www.ea.com/games/madden-nfl/ratings?iteration=1-base"
EXPECTED_EA_RECORDS = 3111


def run_step(label: str, command: list[str]) -> None:
    print(f"\n=== {label} ===", flush=True)
    result = subprocess.run(command, cwd=ROOT)
    if result.returncode != 0:
        raise RuntimeError(f"{label} failed with exit code {result.returncode}; app will not open on stale data.")


def read_json(path: Path) -> dict:
    if not path.is_file():
        raise RuntimeError(f"Required refresh audit is missing: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise RuntimeError(f"Cannot read refresh audit {path}: {exc}") from exc


def validate_refreshes() -> None:
    records_audit = read_json(RECORDS_AUDIT)
    if records_audit.get("status") != "PASS" or records_audit.get("standings_rows") != 32 or records_audit.get("latest_games") != 32:
        raise RuntimeError("Live NFL standings/latest-game refresh did not verify 32 teams. The app will not open on a partial records snapshot.")
    records_data = read_json(RECORDS_FILE)
    if len(records_data.get("records", [])) != 32 or records_data.get("snapshot_scope") != "live_current_standings":
        raise RuntimeError("Live NFL records file is missing, stale, or incomplete. The app will not open.")
    live = read_json(LIVE_AUDIT)
    live_status = live.get("hard_status", {})
    if not live_status.get("roster_asset_freshness_confirmed"):
        raise RuntimeError("Current-season nflverse roster asset is stale or its update timestamp is unverified. The app will not open.")
    if not live_status.get("roster_32_team_coverage"):
        raise RuntimeError("Current NFL roster refresh did not verify all 32 teams. The app will not open.")
    if live_status.get("weekly_report_expected") and not live_status.get("official_current_week_injury_imported"):
        raise RuntimeError("The exact current-week NFL.com injury report was not imported. Injury status is UNKNOWN; the app will not open.")
    if live_status.get("weekly_report_expected"):
        expected_injury_url = (
            f"https://www.nfl.com/injuries/league/{live.get('season')}/"
            f"{str(live.get('game_type')).lower()}{live.get('week')}"
        )
        official_source = live.get("sources", {}).get("nfl_official_weekly_injuries", {})
        if official_source.get("url") != expected_injury_url:
            raise RuntimeError("NFL.com injury report URL does not match the resolved season/game-type/week.")
        if official_source.get("final_url_matches_requested") is not True:
            raise RuntimeError("NFL.com redirected away from the exact requested season/game-type/week injury report.")
        expected_coverage = live_status.get(
            "official_injury_report_expected_team_coverage",
            live_status.get("official_injury_report_32_team_coverage", False),
        )
        if not expected_coverage:
            missing = live_status.get("official_injury_report_missing_teams", [])
            bye = live_status.get("official_injury_report_bye_teams", [])
            raise RuntimeError(
                f"Official NFL.com injury report coverage is incomplete for scheduled teams; "
                f"missing team tables: {missing}; bye teams excluded from this week's report: {bye}. "
                "Injury status remains UNKNOWN for uncovered scheduled teams."
            )
    if not live_status.get("refresh_acceptable_for_open"):
        raise RuntimeError("NFL live-data refresh did not pass its launch acceptance check.")

    madden = read_json(MADDEN_AUDIT)
    if not madden.get("ea_base_source_present"):
        raise RuntimeError("Official EA Madden ratings source was not imported.")
    if madden.get("ea_base_rows_extracted") != EXPECTED_EA_RECORDS:
        raise RuntimeError(
            f"EA extraction returned {madden.get('ea_base_rows_extracted')} rows; expected {EXPECTED_EA_RECORDS}. "
            "The source count must be reviewed before launch."
        )
    if madden.get("actual_ea_base_roster_count") != EXPECTED_EA_RECORDS:
        raise RuntimeError(
            f"EA merged roster contains {madden.get('actual_ea_base_roster_count')} records; "
            f"expected {EXPECTED_EA_RECORDS}."
        )
    if madden.get("ea_base_dataset_status") != "VERIFIED_COMPLETE":
        raise RuntimeError("EA base dataset failed its rowset audit (IDs, names, team assignments, team coverage, or position mapping incomplete).")
    if madden.get("teams_with_player_records") != 32:
        raise RuntimeError(f"EA base roster covers {madden.get('teams_with_player_records')}/32 teams; the app will not open.")
    if madden.get("league_station_team_pages_read") != 32:
        raise RuntimeError(f"League Station weekly roster import covers {madden.get('league_station_team_pages_read')}/32 team pages; the app will not open on a partial weekly snapshot.")
    if madden.get("league_station_team_page_count_matches") != 32 or madden.get("league_station_team_page_total_matches_reported") is not True:
        raise RuntimeError("League Station page row counts do not reconcile with the published team counts; the app will not open on unverified weekly data.")
    if madden.get("league_station_team_pages_duplicate_free") is not True or madden.get("league_station_team_pages_player_ids_complete") is not True or madden.get("league_station_team_pages_single_iteration") is not True or madden.get("league_station_team_pages_same_iteration") is not True or madden.get("league_station_team_pages_match_hub_snapshot") is not True:
        raise RuntimeError("League Station weekly team pages contain missing/duplicate player identities or do not match the hub's current week/date snapshot; the app will not open on stale or unreconciled weekly data.")
    if madden.get("league_station_attribute_fields_with_data_count", 0) < 49:
        raise RuntimeError("League Station weekly snapshot returned fewer than 49 mapped attribute fields; weekly player data coverage is incomplete.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Refresh and launch Madden NFL 27 Spider Web Engine")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--timeout", type=int, default=45)
    args = parser.parse_args()

    if not (ROOT / APP_FILE).is_file():
        print(f"Missing engine interface: {ROOT / APP_FILE}", file=sys.stderr)
        return 2

    try:
        run_step("Refresh current NFL rosters and official injury report", [
            sys.executable, str(ROOT / "madden27_live_data_pull.py"),
            "--outdir", str(LIVE_DIR), "--timeout", str(args.timeout)
        ])
        run_step("Refresh live NFL standings and each team’s latest completed game", [
            sys.executable, str(ROOT / "madden27_nfl_records_refresh.py"),
            "--out", str(RECORDS_FILE), "--audit", str(RECORDS_AUDIT), "--timeout", str(args.timeout)
        ])
        run_step("Refresh EA base ratings plus all 32 League Station weekly team rosters", [
            sys.executable, str(ROOT / "madden27_spider_web_engine.py"),
            "--source", f"ea_base={EA_URL}",
            "--outdir", str(MADDEN_DIR),
            "--expected-count", str(EXPECTED_EA_RECORDS),
            "--use-league-station-32-team-rosters",
            "--timeout", str(args.timeout)
        ])
        validate_refreshes()
    except Exception as exc:
        print(f"\nLAUNCH BLOCKED: {exc}", file=sys.stderr)
        return 2

    class NoCacheHandler(SimpleHTTPRequestHandler):
        def end_headers(self):
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
            super().end_headers()

    handler = partial(NoCacheHandler, directory=str(ROOT))
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    url = f"http://127.0.0.1:{args.port}/{APP_FILE}"
    print("\n[VERIFIED] All required live refreshes passed the launch checks.", flush=True)
    print(f"Madden ratings JSON: {MADDEN_DIR / 'madden27_master.json'}", flush=True)
    print(f"NFL roster/injury audit: {LIVE_AUDIT}", flush=True)
    print(f"Live NFL records: {RECORDS_FILE}", flush=True)
    print(f"Open the engine: {url}", flush=True)
    if not args.no_browser:
        webbrowser.open_new_tab(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nMadden engine server stopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
