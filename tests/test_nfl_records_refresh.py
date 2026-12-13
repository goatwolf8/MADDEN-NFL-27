import csv
import io
import unittest
from datetime import date

from madden27_nfl_records_refresh import (
    DIVISIONS, TEAM_NAMES, build_snapshot, parse_standings_table,
)

DIVISION_ORDER = {
    ('AFC','East'): ['BUF','NE','NYJ','MIA'],
    ('AFC','North'): ['PIT','CIN','CLE','BAL'],
    ('AFC','South'): ['JAX','HOU','IND','TEN'],
    ('AFC','West'): ['DEN','KC','LV','LAC'],
    ('NFC','East'): ['NYG','WAS','DAL','PHI'],
    ('NFC','North'): ['CHI','MIN','DET','GB'],
    ('NFC','South'): ['CAR','TB','ATL','NO'],
    ('NFC','West'): ['SF','SEA','LAR','ARI'],
}
CONF_ORDER = {
    'AFC':['BUF','DEN','JAX','PIT','KC','CIN','NE','CLE','HOU','LV','NYJ','BAL','IND','TEN','LAC','MIA'],
    'NFC':['SF','CHI','NYG','CAR','MIN','DET','GB','SEA','LAR','WAS','DAL','TB','PHI','ARI','ATL','NO'],
}

def standings_fixtures():
    div_parts=[]
    for (conf,div), teams in DIVISION_ORDER.items():
        rows=[f'<table><tr><th>{conf} {div.upper()}</th><th>W</th><th>L</th><th>T</th><th>PCT</th><th>PF</th><th>PA</th><th>Strk</th></tr>']
        for team in teams:
            rows.append(f'<tr><td><a>{TEAM_NAMES[team]}</a></td><td>1</td><td>0</td><td>0</td><td>1.000</td><td>20</td><td>10</td><td>1W</td></tr>')
        rows.append('</table>')
        div_parts.append(''.join(rows))
    conf_parts=[]
    for conf,teams in CONF_ORDER.items():
        rows=['<table><tr><th>Team</th><th>W</th><th>L</th><th>T</th><th>RANK</th><th>PCT</th><th>PF</th><th>PA</th></tr>']
        for rank,team in enumerate(teams,1):
            rows.append(f'<tr><td><a>{TEAM_NAMES[team]}</a></td><td>1</td><td>0</td><td>0</td><td>{rank}</td><td>1.000</td><td>20</td><td>10</td></tr>')
        rows.append('</table>')
        conf_parts.append(''.join(rows))
    return ''.join(div_parts), ''.join(conf_parts)

def schedule_fixture():
    out=io.StringIO(); w=csv.DictWriter(out,fieldnames=['season','game_type','week','gameday','home_team','away_team','home_score','away_score'])
    w.writeheader()
    teams=list(TEAM_NAMES)
    for i in range(0,32,2):
        w.writerow({'season':2026,'game_type':'REG','week':13,'gameday':'2026-12-06','home_team':teams[i],
                    'away_team':teams[i+1],'home_score':20,'away_score':10})
    return out.getvalue()

class RecordsRefreshTests(unittest.TestCase):
    def test_full_snapshot_builds_32_teams(self):
        div_html,conf_html=standings_fixtures()
        data=build_snapshot(2026,div_html,conf_html,schedule_fixture(),'2026-12-11T00:00:00+00:00',date(2026,12,11))
        self.assertEqual(len(data['records']),32)
        self.assertEqual(data['data_integrity']['latest_completed_game_verified_count'],32)
        self.assertEqual({r['team_short'] for r in data['records']},set(TEAM_NAMES))

    def test_duplicate_team_is_rejected(self):
        div_html,conf_html=standings_fixtures()
        duplicate=div_html.replace('</table>','<tr><td><a>Buffalo Bills</a></td><td>1</td><td>0</td><td>0</td><td>1.000</td><td>20</td><td>10</td><td>1W</td></tr></table>',1)
        with self.assertRaises(ValueError):
            parse_standings_table(duplicate,'division')

    def test_incomplete_schedule_is_rejected(self):
        div_html,conf_html=standings_fixtures()
        with self.assertRaises(ValueError):
            build_snapshot(2026,div_html,conf_html,'season,game_type,week,gameday,home_team,away_team,home_score,away_score\n',
                           '2026-12-11T00:00:00+00:00',date(2026,12,11))

if __name__=='__main__': unittest.main()

----------------------------------------------------------------------------------------------------
