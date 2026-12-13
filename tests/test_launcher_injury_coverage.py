import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import madden27_launcher as launcher


class LauncherInjuryCoverageTests(unittest.TestCase):
    def write_json(self, path, value):
        Path(path).write_text(json.dumps(value), encoding="utf-8")

    def fixture_payloads(self, root):
        root = Path(root)
        records_audit = root / "records_audit.json"
        records_file = root / "records.json"
        live_audit = root / "live_audit.json"
        madden_audit = root / "madden_audit.json"
        self.write_json(records_audit, {"status": "PASS", "standings_rows": 32, "latest_games": 32})
        self.write_json(records_file, {"records": [{} for _ in range(32)], "snapshot_scope": "live_current_standings"})
        self.write_json(live_audit, {
            "season": 2026, "game_type": "REG", "week": 14,
            "sources": {"nfl_official_weekly_injuries": {
                "url": "https://www.nfl.com/injuries/league/2026/reg14",
                "final_url_matches_requested": True
            }},
            "hard_status": {
                "roster_32_team_coverage": True,
                "roster_asset_freshness_confirmed": True,
                "weekly_report_expected": True,
                "official_current_week_injury_imported": True,
                "official_injury_report_expected_team_coverage": True,
                "official_injury_report_32_team_coverage": True,
                "official_injury_report_bye_teams": [],
                "official_injury_report_missing_teams": [],
                "refresh_acceptable_for_open": True,
            },
        })
        self.write_json(madden_audit, {
            "ea_base_source_present": True, "ea_base_rows_extracted": 3111,
            "actual_ea_base_roster_count": 3111, "ea_base_dataset_status": "VERIFIED_COMPLETE",
            "teams_with_player_records": 32, "league_station_team_pages_read": 32,
            "league_station_team_page_count_matches": 32,
            "league_station_team_page_total_matches_reported": True,
            "league_station_team_pages_duplicate_free": True,
            "league_station_team_pages_player_ids_complete": True,
            "league_station_team_pages_single_iteration": True,
            "league_station_team_pages_same_iteration": True,
            "league_station_team_pages_match_hub_snapshot": True,
            "league_station_attribute_fields_with_data_count": 49,
        })
        return records_audit, records_file, live_audit, madden_audit

    def validate_with(self, paths):
        with patch.object(launcher, "RECORDS_AUDIT", paths[0]), \
             patch.object(launcher, "RECORDS_FILE", paths[1]), \
             patch.object(launcher, "LIVE_AUDIT", paths[2]), \
             patch.object(launcher, "MADDEN_AUDIT", paths[3]):
            launcher.validate_refreshes()

    def test_launch_validation_rejects_stale_roster_asset(self):
        with tempfile.TemporaryDirectory() as td:
            paths = self.fixture_payloads(td)
            live = json.loads(Path(paths[2]).read_text(encoding="utf-8"))
            live["hard_status"]["roster_asset_freshness_confirmed"] = False
            Path(paths[2]).write_text(json.dumps(live), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "roster asset is stale"):
                self.validate_with(paths)

    def test_launch_validation_rejects_missing_official_team_report_table(self):
        with tempfile.TemporaryDirectory() as td:
            paths = self.fixture_payloads(td)
            live = json.loads(Path(paths[2]).read_text(encoding="utf-8"))
            live["hard_status"]["official_injury_report_expected_team_coverage"] = False
            live["hard_status"]["official_injury_report_missing_teams"] = ["BUF"]
            Path(paths[2]).write_text(json.dumps(live), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "coverage is incomplete"):
                self.validate_with(paths)

    def test_launch_validation_accepts_complete_scheduled_team_coverage_with_byes(self):
        with tempfile.TemporaryDirectory() as td:
            paths = self.fixture_payloads(td)
            live = json.loads(Path(paths[2]).read_text(encoding="utf-8"))
            live["hard_status"]["official_injury_report_expected_team_coverage"] = True
            live["hard_status"]["official_injury_report_32_team_coverage"] = False
            live["hard_status"]["official_injury_report_bye_teams"] = ["ARI", "DAL"]
            live["hard_status"]["official_injury_report_missing_teams"] = []
            Path(paths[2]).write_text(json.dumps(live), encoding="utf-8")
            self.validate_with(paths)

    def test_launch_validation_rejects_nfl_com_redirect_mismatch(self):
        with tempfile.TemporaryDirectory() as td:
            paths = self.fixture_payloads(td)
            live = json.loads(Path(paths[2]).read_text(encoding="utf-8"))
            live["sources"]["nfl_official_weekly_injuries"]["final_url_matches_requested"] = False
            Path(paths[2]).write_text(json.dumps(live), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "redirected away"):
                self.validate_with(paths)

    def test_launch_validation_rejects_wrong_season_week_injury_url(self):
        with tempfile.TemporaryDirectory() as td:
            paths = self.fixture_payloads(td)
            live = json.loads(Path(paths[2]).read_text(encoding="utf-8"))
            live["sources"]["nfl_official_weekly_injuries"]["url"] = (
                "https://www.nfl.com/injuries/league/2025/reg14"
            )
            Path(paths[2]).write_text(json.dumps(live), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "does not match the resolved"):
                self.validate_with(paths)

    def test_complete_matching_refresh_audits_pass(self):
        with tempfile.TemporaryDirectory() as td:
            self.validate_with(self.fixture_payloads(td))


if __name__ == "__main__":
    unittest.main()
