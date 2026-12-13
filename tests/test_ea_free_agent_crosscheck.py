import tempfile
import unittest
from pathlib import Path

import pandas as pd

from audit_ea_free_agent_crosscheck import (
    compare_ea_teamless_rows,
    normalize_player_name,
    parse_free_agent_page,
)


class EABaseFreeAgentCrosscheckTests(unittest.TestCase):
    def test_page_parser_reads_explicit_launch_count_and_player_names(self):
        html = """<!doctype html><html><body>
        <h1>Madden NFL 27 free agents</h1>
        <p>2 players listed as free agents at launch</p>
        <table><thead><tr><th>#</th><th>Player</th><th>OVR</th><th>Pos</th></tr></thead>
        <tbody>
        <tr><td>1</td><td><a>Bobby Wagner</a></td><td>89</td><td>MIKE</td></tr>
        <tr><td>2</td><td><a>Tyreek Hill</a></td><td>88</td><td>WR</td></tr>
        </tbody></table></body></html>"""
        expected, names = parse_free_agent_page(html)
        self.assertEqual(expected, 2)
        self.assertEqual(names, ["Bobby Wagner", "Tyreek Hill"])

    def test_name_normalization_handles_punctuation_and_unicode(self):
        self.assertEqual(normalize_player_name("A.J. Brown"), "aj brown")
        self.assertEqual(normalize_player_name("Trey'Davious White"), "trey davious white")
        self.assertEqual(normalize_player_name("  JOSÉ   RAMÍREZ "), "jose ramirez")

    def test_exact_one_to_one_match_authorizes_explicit_crosscheck(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "ea.csv"
            pd.DataFrame([
                {"player_id": 1, "full_name": "Bobby Wagner", "team_short": ""},
                {"player_id": 2, "full_name": "Tyreek Hill", "team_short": None},
                {"player_id": 3, "full_name": "Ja'Marr Chase", "team_short": "CIN"},
            ]).to_csv(path, index=False)
            report = compare_ea_teamless_rows(path, ["Bobby Wagner", "Tyreek Hill"], 2)
        self.assertTrue(report["exact_one_to_one_match"])
        self.assertTrue(report["classification_authorized"])
        self.assertEqual(report["matched_name_count"], 2)

    def test_count_match_without_name_match_does_not_authorize_classification(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "ea.csv"
            pd.DataFrame([
                {"player_id": 1, "full_name": "Bobby Wagner", "team_short": ""},
                {"player_id": 2, "full_name": "Unknown Player", "team_short": ""},
            ]).to_csv(path, index=False)
            report = compare_ea_teamless_rows(path, ["Bobby Wagner", "Tyreek Hill"], 2)
        self.assertFalse(report["exact_one_to_one_match"])
        self.assertFalse(report["classification_authorized"])
        self.assertEqual(report["unmatched_ea_teamless_count"], 1)
        self.assertEqual(report["unmatched_source_free_agent_count"], 1)

    def test_duplicate_names_block_exact_reconciliation(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "ea.csv"
            pd.DataFrame([
                {"player_id": 1, "full_name": "Bobby Wagner", "team_short": ""},
                {"player_id": 2, "full_name": "Bobby Wagner", "team_short": ""},
            ]).to_csv(path, index=False)
            report = compare_ea_teamless_rows(path, ["Bobby Wagner", "Tyreek Hill"], 2)
        self.assertFalse(report["exact_one_to_one_match"])
        self.assertGreater(report["ea_duplicate_normalized_names"], 0)


if __name__ == "__main__":
    unittest.main()
