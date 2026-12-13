import unittest

import pandas as pd

from madden27_spider_web_engine import SourceResult, _ea_player_record, clean_col, merge_sources, normalize_frame


class FreeAgentClassificationTests(unittest.TestCase):
    def normalize(self, team_short, team_name=None, is_free_agent=None):
        row = {
            "player_id": 17,
            "full_name": "Test Player",
            "position": "QB",
            "team_short": team_short,
            "team_name": team_name,
        }
        if is_free_agent is not None:
            row["is_free_agent"] = is_free_agent
        return normalize_frame(
            pd.DataFrame([row]),
            "ea_base",
            "https://www.ea.com/games/madden-nfl/ratings?iteration=1-base",
        ).iloc[0]

    def test_missing_team_is_not_silently_classified_as_free_agent(self):
        row = self.normalize("", "Unknown Club")
        self.assertEqual(row["is_free_agent"], 0)
        self.assertEqual(row["team_short"], "")
        self.assertEqual(row["team_name"], "Unknown Club")

    def test_missing_team_stays_unknown_after_source_merge(self):
        frame = normalize_frame(
            pd.DataFrame([{
                "player_id": 18, "full_name": "Unknown Team Player", "position": "QB",
                "team_short": "", "team_name": "Unknown Club",
            }]),
            "ea_base",
            "https://www.ea.com/games/madden-nfl/ratings?iteration=1-base",
        )
        result = SourceResult(
            "ea_base", "https://www.ea.com/games/madden-nfl/ratings?iteration=1-base",
            "test", frame, "2026-12-13T00:00:00+00:00",
        )
        merged, _, _ = merge_sources([result])
        self.assertEqual(int(merged.iloc[0]["is_free_agent"]), 0)
        self.assertEqual(merged.iloc[0]["team_short"], "")

    def test_explicit_free_agent_marker_survives_source_merge(self):
        frame = normalize_frame(
            pd.DataFrame([{
                "player_id": 19, "full_name": "Explicit Free Agent", "position": "QB",
                "team_short": "FA", "team_name": "Free Agent",
            }]),
            "ea_base",
            "https://www.ea.com/games/madden-nfl/ratings?iteration=1-base",
        )
        result = SourceResult(
            "ea_base", "https://www.ea.com/games/madden-nfl/ratings?iteration=1-base",
            "test", frame, "2026-12-13T00:00:00+00:00",
        )
        merged, _, _ = merge_sources([result])
        self.assertEqual(int(merged.iloc[0]["is_free_agent"]), 1)

    def test_ny_giants_ea_team_label_maps_to_canonical_nyg(self):
        row = self.normalize("", "NY Giants")
        self.assertEqual(row["team_short"], "NYG")
        self.assertEqual(row["is_free_agent"], 0)

    def test_ea_team_source_diagnostics_preserve_ny_giants_identity(self):
        record = _ea_player_record({
            "id": 20,
            "firstName": "Test",
            "lastName": "Giant",
            "team": {"id": "NYG", "label": "NY Giants", "abbreviation": "NYG"},
            "position": {"id": "WR"},
            "stats": {},
            "isFreeAgent": False,
        })
        self.assertEqual(record["team_short"], "NYG")
        self.assertEqual(record["ea_source_team_id"], "NYG")
        self.assertEqual(record["ea_source_team_label"], "NY Giants")
        self.assertEqual(clean_col("ea_source_team_id"), "ea_source_team_id")

    def test_unrecognized_team_code_is_not_free_agent(self):
        row = self.normalize("XYZ", "Unrecognized Club")
        self.assertEqual(row["is_free_agent"], 0)
        self.assertEqual(row["team_short"], "XYZ")

    def test_explicit_free_agent_team_marker_is_recognized(self):
        row = self.normalize("FA", "Free Agent")
        self.assertEqual(row["is_free_agent"], 1)

    def test_free_agent_marker_in_team_name_is_recognized(self):
        row = self.normalize("", "Free Agents")
        self.assertEqual(row["is_free_agent"], 1)

    def test_free_agent_team_name_overrides_placeholder_team_code(self):
        row = self.normalize("NONE", "Free Agent")
        self.assertEqual(row["is_free_agent"], 1)

    def test_explicit_source_flag_is_preserved(self):
        row = self.normalize("", "Unknown Club", True)
        self.assertEqual(row["is_free_agent"], 1)


if __name__ == "__main__":
    unittest.main()
