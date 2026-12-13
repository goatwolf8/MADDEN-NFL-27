import tempfile
import unittest
from pathlib import Path
import pandas as pd
from madden27_spider_web_engine import (
    TEAM_OVR_STARTER_SLOTS, SourceResult, normalize_frame, normalize_ea_iteration_scope, build_outputs
)

POSITIONS={
 'QB':['QB'],'RB':['HB','FB'],'WR':['WR','WR','WR'],'TE':['TE'],
 'OL':['LT','LG','C','RG','RT'],'DL':['LE','RE'],'EDGE':['LEDG','REDG'],
 'LB':['LOLB','MLB'],'CB':['CB','CB'],'S':['FS','SS'],'ST':['K','P']}

class TeamOVROutputByIterationTests(unittest.TestCase):
    def test_build_outputs_writes_separate_team_overalls_per_iteration(self):
        def make_frame(iteration, rating):
            rows=[]; n=0
            for unit,positions in POSITIONS.items():
                for pos in positions:
                    n+=1
                    rows.append({'player_id':n,'first_name':f'Player{n}','last_name':'Test','full_name':f'Player{n} Test',
                                 'position':pos,'team_short':'BUF','overall':rating,'iteration':iteration})
            frame=pd.DataFrame(rows)
            uri='https://www.ea.com/games/madden-nfl/ratings?iteration=1-base' if iteration=='Launch Ratings' else 'https://www.leaguestation.com/madden/ratings?week=13'
            if iteration=='Launch Ratings': frame=normalize_ea_iteration_scope(frame,uri)
            return normalize_frame(frame,'ea_base' if iteration=='Launch Ratings' else 'league_station',uri),uri
        base,base_uri=make_frame('Launch Ratings',50)
        week,week_uri=make_frame('week_13_2026_12_04',80)
        results=[SourceResult('ea_base',base_uri,'fixture',base,'2026-12-11T00:00:00Z'),
                 SourceResult('league_station',week_uri,'fixture',week,'2026-12-11T00:00:00Z')]
        with tempfile.TemporaryDirectory() as td:
            report=build_outputs(results,Path(td),expected_count=3111)
            import json
            payload=json.loads((Path(td)/'madden27_team_overalls_by_iteration.json').read_text())
            self.assertEqual(payload['default_iteration_scope'],'base')
            self.assertEqual(set(payload['available_iterations']),{'base','week_13_2026_12_04'})
            base_team=next(t for t in payload['reports']['base']['teams'] if t['team_short']=='BUF')
            week_team=next(t for t in payload['reports']['week_13_2026_12_04']['teams'] if t['team_short']=='BUF')
            self.assertEqual(base_team['team_overall'],50.0)
            self.assertEqual(week_team['team_overall'],80.0)
            self.assertEqual(report['team_overall_iteration_scope'],'base')

if __name__=='__main__': unittest.main()

----------------------------------------------------------------------------------------------------
