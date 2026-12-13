import unittest
import pandas as pd
from madden27_spider_web_engine import calculate_team_overalls, TEAM_OVR_STARTER_SLOTS

class TeamOVRIterationIsolationTests(unittest.TestCase):
    def setUp(self):
        rows=[]
        for iteration,rating in [('base',50),('week_13_2026_12_04',80)]:
            for unit,count in TEAM_OVR_STARTER_SLOTS.items():
                for i in range(count):
                    rows.append({'iteration':iteration,'team_short':'BUF','position_group':unit,
                                 'overall':rating,'is_free_agent':0})
        self.frame=pd.DataFrame(rows)

    def test_default_selects_base_and_does_not_mix_weekly_rows(self):
        result=calculate_team_overalls(self.frame)
        team=next(x for x in result['teams'] if x['team_short']=='BUF')
        self.assertEqual(result['iteration_scope'],'base')
        self.assertEqual(team['team_overall'],50.0)

    def test_explicit_weekly_scope_is_separate(self):
        result=calculate_team_overalls(self.frame,iteration_scope='week_13_2026_12_04')
        team=next(x for x in result['teams'] if x['team_short']=='BUF')
        self.assertEqual(result['iteration_scope'],'week_13_2026_12_04')
        self.assertEqual(team['team_overall'],80.0)

    def test_multiple_non_base_snapshots_block_implicit_team_ovr(self):
        frame=self.frame[self.frame['iteration']!='base']
        frame=pd.concat([frame,frame.assign(iteration='week_12_2026_11_27',overall=60)],ignore_index=True)
        result=calculate_team_overalls(frame)
        team=next(x for x in result['teams'] if x['team_short']=='BUF')
        self.assertTrue(result['snapshot_selection_required'])
        self.assertIsNone(team['team_overall'])
        self.assertEqual(team['team_overall_status'],'SNAPSHOT_SELECTION_REQUIRED')

if __name__=='__main__': unittest.main()

----------------------------------------------------------------------------------------------------
