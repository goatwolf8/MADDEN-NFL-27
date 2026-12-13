import unittest
import pandas as pd

from madden27_live_data_pull import resolve_injury_team_affiliations


class LiveInjuryTeamResolutionTests(unittest.TestCase):
    def test_only_unique_current_roster_name_match_gets_team(self):
        roster = pd.DataFrame([
            {"full_name": "Alex Example", "team": "BUF"},
            {"full_name": "Jordan Ambiguous", "team": "KC"},
            {"full_name": "Jordan Ambiguous", "team": "LV"},
            {"full_name": "Official Header Player", "team": "MIA"},
        ])
        injuries = [
            {"player": "Alex Example", "team": ""},
            {"player": "Jordan Ambiguous", "team": ""},
            {"player": "Not On Roster", "team": ""},
            {"player": "Official Header Player", "team": "MIA"},
        ]

        result = resolve_injury_team_affiliations(injuries, roster)

        self.assertEqual(result[0]["team"], "BUF")
        self.assertEqual(result[0]["team_resolution"], "MATCHED_TO_CURRENT_NFL_ROSTER")
        self.assertEqual(result[1]["team"], "")
        self.assertEqual(result[1]["team_resolution"], "AMBIGUOUS_NAME_MATCH")
        self.assertEqual(result[2]["team"], "")
        self.assertEqual(result[2]["team_resolution"], "UNMATCHED_TO_CURRENT_NFL_ROSTER")
        self.assertEqual(result[3]["team"], "MIA")
        self.assertEqual(result[3]["team_resolution"], "OFFICIAL_REPORT_TEAM_HEADER")


if __name__ == "__main__":
    unittest.main()
