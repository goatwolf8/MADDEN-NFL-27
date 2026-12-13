import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import madden27_nfl_roster_injury_sync as sync

FIXTURE = """<!doctype html><html><body>
<h1>Team Roster</h1>
<table>
<thead><tr><th>Player</th><th>Pos</th><th>Injury</th><th>Practice</th><th>Game Status</th></tr></thead>
<tbody><tr><td>Fixture Player</td><td>QB</td><td>Shoulder</td><td>Full</td><td>Questionable</td></tr></tbody>
</table>
</body></html>"""


class RosterInjurySyncScheduleTests(unittest.TestCase):
    def test_season_week_and_output_names_follow_live_schedule(self):
        context = {
            "season": 2027,
            "game_type": "REG",
            "week": 2,
            "weekly_report_expected": True,
            "status": "ACTIVE_NFL_WEEK",
        }
        with tempfile.TemporaryDirectory() as td:
            with patch.object(sync, "resolve_schedule_context", return_value=context), \
                 patch.object(sync, "get", return_value=FIXTURE), \
                 patch.object(sync.time, "sleep"), \
                 patch.object(sys, "argv", ["sync", "--outdir", td]):
                result = sync.main()

            self.assertEqual(result, 0)
            root = Path(td)
            self.assertTrue((root / "current_nfl_rosters_2027.csv").exists())
            self.assertTrue((root / "nfl_reg_week2_injuries_2027.csv").exists())
            audit = json.loads((root / "sync_audit.json").read_text(encoding="utf-8"))
            self.assertEqual(audit["season"], 2027)
            self.assertEqual(audit["week"], 2)
            self.assertEqual(audit["game_type"], "REG")
            self.assertEqual(audit["team_roster_pages_retrieved"], 32)
            self.assertTrue(audit["official_injury_report_retrieved"])


if __name__ == "__main__":
    unittest.main()
