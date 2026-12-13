import tempfile
import unittest
import pandas as pd
from pathlib import Path
from madden27_spider_web_engine import SourceResult, normalize_ea_iteration_scope, normalize_frame, build_outputs, ea_base_iteration_labels_valid

class EABaseDatasetAuditTests(unittest.TestCase):
    def test_base_iteration_label_must_be_present_and_exact(self):
        self.assertTrue(ea_base_iteration_labels_valid(pd.DataFrame({
            "source_iteration_label": ["Launch Ratings", " launch   ratings "]
        })))
        self.assertFalse(ea_base_iteration_labels_valid(pd.DataFrame({
            "source_iteration_label": ["Week 13", "Week 13"]
        })))
        self.assertFalse(ea_base_iteration_labels_valid(pd.DataFrame({
            "source_iteration_label": ["Launch Ratings", None]
        })))
        self.assertFalse(ea_base_iteration_labels_valid(pd.DataFrame({
            "iteration": ["base", "base"]
        })))

    def test_missing_team_assignment_is_not_counted_as_free_agent(self):
        uri='https://www.ea.com/games/madden-nfl/ratings?iteration=1-base'
        raw=pd.DataFrame([{'player_id':123,'first_name':'Unknown','last_name':'Team','full_name':'Unknown Team',
                           'position':'QB','team_short':'','team_name':'Unknown Club','iteration':'Launch Ratings','overall':80}])
        frame=normalize_frame(normalize_ea_iteration_scope(raw,uri),'ea_base',uri)
        result=SourceResult('ea_base',uri,'fixture',frame,'2026-12-11T00:00:00Z')
        with tempfile.TemporaryDirectory() as td:
            report=build_outputs([result],Path(td),expected_count=1)
            self.assertEqual(report['ea_base_free_agent_count'],0)
            self.assertEqual(report['ea_base_missing_team_assignments_non_free_agent'],1)
            self.assertEqual(report['ea_base_dataset_status'],'INCOMPLETE')

    def test_partial_ea_base_is_explicitly_incomplete(self):
        uri='https://www.ea.com/games/madden-nfl/ratings?iteration=1-base'
        raw=pd.DataFrame([{'player_id':123,'first_name':'Test','last_name':'Quarterback','full_name':'Test Quarterback',
                           'position':'QB','team_short':'BUF','iteration':'Launch Ratings','overall':80,'speed_rating':70}])
        frame=normalize_frame(normalize_ea_iteration_scope(raw,uri),'ea_base',uri)
        result=SourceResult('ea_base',uri,'fixture',frame,'2026-12-11T00:00:00Z')
        with tempfile.TemporaryDirectory() as td:
            report=build_outputs([result],Path(td),expected_count=3111)
            self.assertEqual(report['actual_ea_base_roster_count'],1)
            self.assertEqual(report['ea_base_dataset_status'],'INCOMPLETE')
            self.assertEqual(report['ea_base_teams_with_player_records'],1)
            self.assertEqual(report['ea_base_source_iteration_labels'],['Launch Ratings'])
            self.assertEqual(report['team_overall_iteration_scope'],'base')
            self.assertTrue((Path(td)/'madden27_team_overalls_by_iteration.json').exists())

if __name__=='__main__': unittest.main()
