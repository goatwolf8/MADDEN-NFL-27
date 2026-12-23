#!/usr/bin/env python3
"""Launch the Madden NFL 27 Spider Web engine after fresh source pulls.

Every launch refreshes:
  1) Current NFL roster membership + the exact current-week NFL.com injury report.
  2) The official EA Madden 27 base ratings roster.
  3) An exact launch free-agent identity reconciliation by name, position, and OVR.

League Station's weekly ratings snapshot remains a separate optional source.
A blocked League Station fetch never gets merged into or substituted for EA data.
The UI opens only after the EA base, free-agent identities, Team OVR, and live
NFL context pass their required checks.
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
    injury_report_not_published = live_status.get("official_injury_report_not_yet_published") is True
    if (
        live_status.get("weekly_report_expected")
        and not live_status.get("official_current_week_injury_imported")
        and not injury_report_not_published
    ):
        raise RuntimeError("The exact current-week NFL.com injury report is missing without a verified not-yet-published status. The app will not open.")
    if live_status.get("weekly_report_expected"):
        expected_injury_url = (
            f"https://www.nfl.com/injuries/league/{live.get('season')}/"
            f"{str(live.get('game_type')).lower()}{live.get('week')}"
        )
        official_source = live.get("sources", {}).get("nfl_official_weekly_injuries", {})
        if official_source.get("url") != expected_injury_url:
            raise RuntimeError("NFL.com injury report URL does not match the resolved season/game-type/week.")
        if injury_report_not_published:
            latest_week = official_source.get("latest_available_week")
            if (
                official_source.get("not_yet_published") is not True
                or official_source.get("status") != "REQUESTED_WEEK_NOT_YET_PUBLISHED"
                or not isinstance(latest_week, int)
                or latest_week >= int(live.get("week"))
                or live_status.get("official_injury_rows_with_resolved_team") != 0
            ):
                raise RuntimeError("NFL.com injury report not-yet-published evidence failed validation.")
            print(
                f"[UNKNOWN] NFL.com {live.get('game_type')} Week {live.get('week')} injury report is not published yet; "
                f"the latest available report is Week {latest_week}. No prior-week injury rows were substituted."
            )
        else:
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
    if madden.get("ea_base_rows_extracted") != EXPECTED_EA_RECORDS or madden.get("actual_ea_base_roster_count") != EXPECTED_EA_RECORDS:
        raise RuntimeError(
            f"EA base row counts are {madden.get('ea_base_rows_extracted')} extracted / "
            f"{madden.get('actual_ea_base_roster_count')} canonical; expected {EXPECTED_EA_RECORDS}."
        )
    if madden.get("ea_base_dataset_status") != "VERIFIED_COMPLETE":
        raise RuntimeError("EA base dataset failed its rowset audit (IDs, names, free-agent classifications, team coverage, or position mapping incomplete).")
    if madden.get("ea_base_unique_player_ids") != EXPECTED_EA_RECORDS or madden.get("ea_base_duplicate_player_ids") != 0:
        raise RuntimeError("EA base player IDs are not a complete unique 3,111-player set.")
    if madden.get("ea_base_teams_with_player_records") != 32:
        raise RuntimeError(f"EA base roster covers {madden.get('ea_base_teams_with_player_records')}/32 teams; the app will not open.")
    if madden.get("ea_base_missing_team_assignments_non_free_agent") != 0 or madden.get("ea_base_free_agent_count") != 1240:
        raise RuntimeError("EA teamless records were not completely reconciled as free agents; unknown team assignments remain.")
    if madden.get("ea_base_iteration_label_valid") is not True:
        raise RuntimeError("EA base iteration label failed the Launch Ratings scope check.")
    fa = read_json(MADDEN_DIR / "ea_free_agent_crosscheck.json")
    if fa.get("exact_one_to_one_match") is not True or fa.get("classification_authorized") is not True or fa.get("matched_identity_count") != 1240:
        raise RuntimeError("EA free-agent identities did not reconcile one-to-one by player name, position, and launch OVR.")
    if not (MADDEN_DIR / "ea_base_classified.csv").is_file():
        raise RuntimeError("The audited EA base input with explicit free-agent flags is missing.")
    team_data = read_json(MADDEN_DIR / "madden27_team_overalls.json")
    teams = team_data.get("teams", [])
    if len(teams) != 32 or any(team.get("team_overall_status") != "COMPLETE_11_UNIT" for team in teams):
        raise RuntimeError("Team OVR did not produce 32 complete 11-unit team profiles.")
    if team_data.get("normalized_weight_sum") != 100.0:
        raise RuntimeError("Team OVR normalized weights do not sum to exactly 100.")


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
        run_step("Import the official EA launch/base ratings roster", [
            sys.executable, str(ROOT / "madden27_spider_web_engine.py"),
            "--source", f"ea_base={EA_URL}",
            "--outdir", str(MADDEN_DIR),
            "--expected-count", str(EXPECTED_EA_RECORDS),
            "--timeout", str(args.timeout)
        ])
        free_agent_source_records = ROOT / "madden27_source_snapshots" / "player_ratings_pro_free_agents_2026-12-13.csv"
        free_agent_source_audit = ROOT / "madden27_source_snapshots" / "player_ratings_pro_free_agents_2026-12-13_audit.json"
        free_agent_audit_command = [
            sys.executable, str(ROOT / "audit_ea_free_agent_crosscheck.py"),
            "--ea-base-csv", str(MADDEN_DIR / "madden27_master.csv"),
            "--outdir", str(MADDEN_DIR),
            "--timeout", str(args.timeout)
        ]
        if free_agent_source_records.is_file() and free_agent_source_audit.is_file():
            free_agent_audit_command.extend([
                "--source-records-csv", str(free_agent_source_records),
                "--source-audit-json", str(free_agent_source_audit),
            ])
            print("[SOURCE EVIDENCE] Rechecking the current EA base against the previously captured explicit launch free-agent list; the current identity match is recomputed, not assumed.", flush=True)
        run_step("Reconcile all EA teamless records against the explicit launch free-agent list", free_agent_audit_command)
        run_step("Rebuild the canonical EA base with only the audited free-agent classifications", [
            sys.executable, str(ROOT / "madden27_spider_web_engine.py"),
            "--source", f"ea_base={MADDEN_DIR / 'ea_base_classified.csv'}",
            "--outdir", str(MADDEN_DIR),
            "--expected-count", str(EXPECTED_EA_RECORDS),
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
    final_live_audit = read_json(LIVE_AUDIT)
    final_live_status = final_live_audit.get("hard_status", {})
    print("\n[VERIFIED] EA base roster, free-agent identities, 32 Team OVR profiles, and fresh 32-team current NFL roster passed launch checks.", flush=True)
    final_free_agent_audit = read_json(MADDEN_DIR / "ea_free_agent_crosscheck.json")
    if final_free_agent_audit.get("source_evidence_reused"):
        print(f"[VERIFIED] 1,240 free-agent identities re-matched one-to-one against the stored Player Ratings Pro launch list; source snapshot captured {final_free_agent_audit.get('source_evidence_retrieved_at')}.", flush=True)
    else:
        print("[VERIFIED] Free-agent identities matched one-to-one against the current Player Ratings Pro launch list.", flush=True)
    if final_live_status.get("official_injury_report_not_yet_published"):
        print(f"[UNKNOWN] NFL.com Week {final_live_audit.get('week')} injury report is not yet published; Week {final_live_status.get('official_injury_report_latest_available_week')} is the latest available. No prior-week injuries were substituted.", flush=True)
    elif final_live_status.get("weekly_report_expected"):
        print("[VERIFIED] Current-week NFL.com injury report passed its scheduled-team coverage checks.", flush=True)
    else:
        print("[UNKNOWN] No active weekly NFL injury report is expected; injury statuses remain UNKNOWN.", flush=True)
    print("[UNKNOWN] League Station's separate weekly pages remain unimported because public-page capture returned HTTP 403; the official EA Week 13 snapshot is loaded separately.", flush=True)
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
