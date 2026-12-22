import unittest

import pandas as pd

from madden27_spider_web_engine import ATTRIBUTES, EA_STAT_MAP, POSITION_GROUP_MAP, _ea_player_record, normalize_frame


class EAPlayerMetadataTests(unittest.TestCase):
    def test_four_digit_birth_year_and_running_style_are_preserved(self):
        player = {
            "id": 42,
            "firstName": "Test",
            "lastName": "Player",
            "birthdate": "03/14/1998",
            "team": {"label": "Buffalo Bills"},
            "position": {"id": "QB"},
            "stats": {"runningStyle": {"value": "Traditional"}},
        }
        record = _ea_player_record(player)
        self.assertEqual(record["birth_month"], 3)
        self.assertEqual(record["birth_day"], 14)
        self.assertEqual(record["birth_year"], 1998)
        self.assertEqual(record["running_style"], "Traditional")
        self.assertEqual(record["team_short"], "BUF")

    def test_alternate_public_name_field_preserves_player_record(self):
        player = {
            "id": 99,
            "firstName": "",
            "lastName": "",
            "displayName": "Recovered Public Name",
            "team": {"label": "Buffalo Bills"},
            "position": {"id": "LS"},
            "stats": {},
        }
        record = _ea_player_record(player)
        self.assertEqual(record["full_name"], "Recovered Public Name")
        self.assertEqual(record["player_id"], 99)
        self.assertEqual(record["team_short"], "BUF")

    def test_same_name_same_position_players_on_different_teams_get_distinct_keys(self):
        rows = [
            {"player_id": 23032, "full_name": "Jaylon Jones", "position": "CB", "team_short": "TEN",
             "birth_month": 6, "birth_day": 4, "birth_year": 1998, "season": 2026,
             "iteration": "week_13_2026_12_11"},
            {"player_id": 22530, "full_name": "Jaylon Jones", "position": "CB", "team_short": "JAX",
             "birth_month": 6, "birth_day": 4, "birth_year": 1998, "season": 2026,
             "iteration": "week_13_2026_12_11"},
        ]
        normalized = normalize_frame(pd.DataFrame(rows), "ea_week13", "https://www.ea.com/games/madden-nfl/ratings")
        self.assertEqual(len(normalized), 2)
        self.assertEqual(normalized["player_key"].nunique(), 2)

    def test_same_player_key_matches_across_sources_when_team_identity_matches(self):
        row = {"player_id": 23032, "full_name": "Jaylon Jones", "position": "CB", "team_short": "TEN",
               "birth_month": 6, "birth_day": 4, "birth_year": 1998, "season": 2026,
               "iteration": "week_13_2026_12_11"}
        ea = normalize_frame(pd.DataFrame([row]), "ea_week13", "https://www.ea.com/games/madden-nfl/ratings")
        ls = normalize_frame(pd.DataFrame([row]), "league_station_team_TEN", "https://www.leaguestation.com/example")
        self.assertEqual(ea.iloc[0]["player_key"], ls.iloc[0]["player_key"])

    def test_two_digit_birth_year_uses_documented_source_cutoff(self):
        player = {"birthdate": "03/14/07", "stats": {}}
        record = _ea_player_record(player)
        self.assertEqual(record["birth_year"], 2007)

    def test_invalid_birthdate_is_left_unknown(self):
        player = {"birthdate": "02/31/1998", "stats": {}}
        record = _ea_player_record(player)
        self.assertIsNone(record["birth_day"])
        self.assertIsNone(record["birth_month"])
        self.assertIsNone(record["birth_year"])

    def test_official_ea_stat_map_covers_all_54_canonical_attributes(self):
        self.assertEqual(set(ATTRIBUTES) - set(EA_STAT_MAP.values()), set())
        mapped_attributes = [value for value in EA_STAT_MAP.values() if value in set(ATTRIBUTES)]
        self.assertEqual(len(mapped_attributes), len(set(mapped_attributes)))

    def test_legacy_and_special_teams_positions_are_classified(self):
        self.assertEqual(POSITION_GROUP_MAP["NT"], "DL")
        self.assertEqual(POSITION_GROUP_MAP["DL"], "DL")
        self.assertEqual(POSITION_GROUP_MAP["RB"], "RB")
        self.assertEqual(POSITION_GROUP_MAP["LB"], "LB")
        self.assertEqual(POSITION_GROUP_MAP["OLB"], "LB")
        self.assertEqual(POSITION_GROUP_MAP["LILB"], "LB")
        self.assertEqual(POSITION_GROUP_MAP["RILB"], "LB")
        self.assertEqual(POSITION_GROUP_MAP["LS"], "ST")


if __name__ == "__main__":
    unittest.main()
