import csv
import tempfile
import unittest
from pathlib import Path

from madden27_spider_web_engine import read_source


class LeagueStationStructuredCaptureTests(unittest.TestCase):
    def _write_capture(self, rows):
        temp = tempfile.NamedTemporaryFile(mode="w", newline="", suffix=".csv", delete=False, encoding="utf-8")
        with temp:
            writer = csv.DictWriter(
                temp,
                fieldnames=[
                    "Player", "Position", "OVR", "Player ID",
                    "source_reported_player_count", "iteration",
                ],
            )
            writer.writeheader()
            writer.writerows(rows)
        self.addCleanup(Path(temp.name).unlink, missing_ok=True)
        return temp.name

    def test_csv_capture_preserves_supplied_count_and_week_snapshot(self):
        path = self._write_capture([
            {
                "Player": "Test Player One", "Position": "QB", "OVR": 80,
                "Player ID": "1001", "source_reported_player_count": 2,
                "iteration": "week_13_2026_12_11",
            },
            {
                "Player": "Test Player Two", "Position": "WR", "OVR": 79,
                "Player ID": "1002", "source_reported_player_count": 2,
                "iteration": "week_13_2026_12_11",
            },
        ])
        result = read_source("league_station_team_BUF", path)
        self.assertEqual(len(result.frame), 2)
        self.assertEqual(set(result.frame["team_short"]), {"BUF"})
        self.assertEqual(set(result.frame["iteration"]), {"week_13_2026_12_11"})
        self.assertEqual(set(result.frame["source_reported_player_count"]), {2})
        self.assertEqual(set(result.frame["player_id"].astype(str)), {"1001", "1002"})

    def test_structured_capture_rejects_mismatched_reported_count(self):
        path = self._write_capture([
            {
                "Player": "Test Player One", "Position": "QB", "OVR": 80,
                "Player ID": "1001", "source_reported_player_count": 3,
                "iteration": "week_13_2026_12_11",
            },
            {
                "Player": "Test Player Two", "Position": "WR", "OVR": 79,
                "Player ID": "1002", "source_reported_player_count": 3,
                "iteration": "week_13_2026_12_11",
            },
        ])
        with self.assertRaisesRegex(ValueError, "extracted 2 player rows.*reports 3"):
            read_source("league_station_team_BUF", path)


if __name__ == "__main__":
    unittest.main()
