import tempfile
import unittest
from pathlib import Path

import pandas as pd

from audit_ea_free_agent_crosscheck import (
    compare_ea_teamless_rows,
    normalize_player_name,
    parse_free_agent_page,
    write_classified_ea_csv,
)


class EABaseFreeAgentCrosscheckTests(unittest.TestCase):
    def test_page_parser_reads_count_name_overall_and_position(self):
        html = """<!doctype html><html><body>
        <h1>Madden NFL 27 free agents</h1>
        <p>2 players listed as free agents at launch</p>
        <table><thead><tr><th>#</th><th>Player</th><th>OVR</th><th>Wk 12</th><th>Pos</th><th>Last team</th></tr></thead>
        <tbody>
        <tr><td>1</td><td><a>Bobby Wagner</a></td><td>89</td><td>–</td><td>MIKE</td><td>Washington Commanders</td></tr>
        <tr><td>2</td><td><a>Tyreek Hill</a></td><td>88</td><td>–</td><td>WR</td><td>Miami Dolphins</td></tr>
        </tbody></table></body></html>"""
        expected, records = parse_free_agent_page(html)
        self.assertEqual(expected, 2)
        self.assertEqual(records[0]["full_name"], "Bobby Wagner")
        self.assertEqual(records[0]["overall"], 89)
        self.assertEqual(records[0]["position"], "MIKE")
        self.assertEqual(records[1]["position"], "WR")

    def test_name_normalization_handles_punctuation_and_unicode(self):
        self.assertEqual(normalize_player_name("A.J. Brown"), "aj brown")
        self.assertEqual(normalize_player_name("Trey'Davious White"), "trey davious white")
        self.assertEqual(normalize_player_name("  JOSÉ   RAMÍREZ "), "jose ramirez")

    def test_composite_identity_resolves_duplicate_names(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "ea.csv"
            pd.DataFrame([
                {"player_id": 1, "full_name": "Jaylon Jones", "position": "CB", "overall": 73, "team_short": ""},
                {"player_id": 2, "full_name": "Jaylon Jones", "position": "CB", "overall": 69, "team_short": ""},
                {"player_id": 3, "full_name": "Jonah Williams", "position": "RT", "overall": 73, "team_short": ""},
                {"player_id": 4, "full_name": "Jonah Williams", "position": "DT", "overall": 68, "team_short": ""},
                {"player_id": 5, "full_name": "Brandon Smith", "position": "MIKE", "overall": 66, "team_short": ""},
                {"player_id": 6, "full_name": "Brandon Smith", "position": "WR", "overall": 62, "team_short": ""},
            ]).to_csv(path, index=False)
            source = [
                {"full_name": "Jaylon Jones", "position": "CB", "overall": 73},
                {"full_name": "Jaylon Jones", "position": "CB", "overall": 69},
                {"full_name": "Jonah Williams", "position": "RT", "overall": 73},
                {"full_name": "Jonah Williams", "position": "DT", "overall": 68},
                {"full_name": "Brandon Smith", "position": "MIKE", "overall": 66},
                {"full_name": "Brandon Smith", "position": "WR", "overall": 62},
            ]
            report = compare_ea_teamless_rows(path, source, 6)
        self.assertTrue(report["exact_one_to_one_match"])
        self.assertTrue(report["classification_authorized"])
        self.assertEqual(report["ea_duplicate_normalized_names"], 3)
        self.assertEqual(report["ea_duplicate_identity_keys"], 0)

    def test_rating_or_position_mismatch_blocks_classification(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "ea.csv"
            pd.DataFrame([
                {"player_id": 1, "full_name": "Bobby Wagner", "position": "MIKE", "overall": 89, "team_short": ""},
                {"player_id": 2, "full_name": "Tyreek Hill", "position": "WR", "overall": 88, "team_short": ""},
            ]).to_csv(path, index=False)
            source = [
                {"full_name": "Bobby Wagner", "position": "MIKE", "overall": 89},
                {"full_name": "Tyreek Hill", "position": "WR", "overall": 87},
            ]
            report = compare_ea_teamless_rows(path, source, 2)
        self.assertFalse(report["exact_one_to_one_match"])
        self.assertFalse(report["classification_authorized"])
        self.assertEqual(report["unmatched_ea_teamless_count"], 1)
        self.assertEqual(report["unmatched_source_free_agent_count"], 1)

    def test_duplicate_composite_identity_blocks_classification(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "ea.csv"
            pd.DataFrame([
                {"player_id": 1, "full_name": "Bobby Wagner", "position": "MIKE", "overall": 89, "team_short": ""},
                {"player_id": 2, "full_name": "Bobby Wagner", "position": "MIKE", "overall": 89, "team_short": ""},
            ]).to_csv(path, index=False)
            source = [
                {"full_name": "Bobby Wagner", "position": "MIKE", "overall": 89},
                {"full_name": "Bobby Wagner", "position": "MIKE", "overall": 89},
            ]
            report = compare_ea_teamless_rows(path, source, 2)
        self.assertFalse(report["exact_one_to_one_match"])
        self.assertGreater(report["ea_duplicate_identity_keys"], 0)

    def test_classified_csv_only_written_after_authorized_match(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "ea.csv"
            output = root / "classified.csv"
            pd.DataFrame([
                {"player_id": 1, "full_name": "Bobby Wagner", "position": "MIKE", "overall": 89, "team_short": ""},
                {"player_id": 2, "full_name": "Ja'Marr Chase", "position": "WR", "overall": 99, "team_short": "CIN"},
            ]).to_csv(source, index=False)
            report = compare_ea_teamless_rows(source, [{"full_name": "Bobby Wagner", "position": "MIKE", "overall": 89}], 1)
            write_classified_ea_csv(source, output, report)
            result = pd.read_csv(output)
        self.assertEqual(int(result.loc[result.player_id == 1, "is_free_agent"].iloc[0]), 1)
        self.assertEqual(int(result.loc[result.player_id == 2, "is_free_agent"].iloc[0]), 0)


if __name__ == "__main__":
    unittest.main()
