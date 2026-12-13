import json
from pathlib import Path

base=Path(__file__).resolve().parent
p=base/'madden27_nfl_records_2026_through_week13.json'
d=json.loads(p.read_text())
# Official NFL schedule results. Each tuple: week, date, away abbr, away name, away score, home abbr, home name, home score.
games=[
(13,'2026-12-03','KC','Kansas City Chiefs',17,'LAR','Los Angeles Rams',10),
(13,'2026-12-06','DET','Detroit Lions',20,'ATL','Atlanta Falcons',12),
(13,'2026-12-06','JAX','Jacksonville Jaguars',9,'CHI','Chicago Bears',27),
(13,'2026-12-06','CIN','Cincinnati Bengals',10,'CLE','Cleveland Browns',27),
(13,'2026-12-06','GB','Green Bay Packers',33,'NO','New Orleans Saints',20),
(13,'2026-12-06','SF','San Francisco 49ers',33,'NYG','New York Giants',23),
(13,'2026-12-06','LAC','Los Angeles Chargers',12,'TB','Tampa Bay Buccaneers',20),
(13,'2026-12-06','WAS','Washington Commanders',20,'TEN','Tennessee Titans',27),
(13,'2026-12-06','PHI','Philadelphia Eagles',38,'ARI','Arizona Cardinals',39),
(13,'2026-12-06','MIA','Miami Dolphins',10,'DEN','Denver Broncos',41),
(13,'2026-12-06','CAR','Carolina Panthers',17,'MIN','Minnesota Vikings',30),
(13,'2026-12-06','BUF','Buffalo Bills',24,'NE','New England Patriots',26),
(13,'2026-12-06','HOU','Houston Texans',10,'PIT','Pittsburgh Steelers',13),
(13,'2026-12-07','DAL','Dallas Cowboys',10,'SEA','Seattle Seahawks',36),
# Week 13 byes: last completed games were the official Week 12 games below.
(12,'2026-11-29','BAL','Baltimore Ravens',23,'HOU','Houston Texans',26),
(12,'2026-11-29','NYG','New York Giants',34,'IND','Indianapolis Colts',30),
(12,'2026-11-29','NYJ','New York Jets',23,'MIA','Miami Dolphins',12),
(12,'2026-11-29','LV','Las Vegas Raiders',16,'CLE','Cleveland Browns',13),
]
last={}
for week,date,away,away_name,away_score,home,home_name,home_score in games:
    sides=[
        (away,away_name,away_score,home,home_name,home_score,'away'),
        (home,home_name,home_score,away,away_name,away_score,'home')
    ]
    # Week 12 rows are used only for the four Week 13 bye teams; their opponents
    # have a more recent Week 13 game and must not be overwritten.
    for abbr,name,score,opp,opp_name,opp_score,venue in sides:
        if week == 12 and abbr not in {'BAL','IND','NYJ','LV'}:
            continue
        result='W' if score>opp_score else 'L' if score<opp_score else 'T'
        last[abbr]={
            'week':week,'date':date,'opponent':opp,'opponent_name':opp_name,
            'team_score':score,'opponent_score':opp_score,'result':result,
            'venue':venue,'status':'FINAL',
            'source_url':f'https://www.nfl.com/schedules/2026/by-week/week-{week}'
        }
assert len(last)==32, (len(last), sorted(last))
assert set(last)=={r['team_short'] for r in d['records']}
for r in d['records']:
    r['last_completed_game']=last[r['team_short']]
    r['last_completed_game_status']='VERIFIED_OFFICIAL_NFL_SCHEDULE'
    # The standings endpoint was crawled after the Dec. 10 Week 14 game.
    # Roll back the two affected teams to the explicitly requested Week 13 cutoff.
    if r['team_short']=='NE':
        r.update({'wins':7,'losses':5,'ties':0,'win_pct':0.583,'conference_rank':7,
                  'points_for':282,'points_against':276,'point_differential':6,'current_streak':'2W'})
    elif r['team_short']=='CLE':
        r['conference_rank']=8
    elif r['team_short']=='MIN':
        r.update({'wins':9,'losses':3,'ties':0,'win_pct':0.750,
                  'points_for':244,'points_against':192,'point_differential':52,'current_streak':'2W'})

d['source_urls'] += [
 'https://www.nfl.com/schedules/2026/by-week/week-13',
 'https://www.nfl.com/schedules/2026/by-week/week-12'
]
d['source_note'] += ' Last completed games for all 32 teams are mapped to official NFL.com Week 13 schedule results; the four Week 13 bye teams use their latest Week 12 result.'
d['data_integrity']['last_completed_game']='Verified for all 32 teams from official NFL.com Week 13/Week 12 schedules; 28 teams Week 13, 4 bye teams Week 12.'
d['data_integrity']['last_completed_game_verified_count']=32
d['data_integrity']['last_completed_game_unknown_count']=0
d['data_integrity']['week13_records_corrected_for_week14_game']=True
# Important snapshot integrity issue discovered while reconciling: current NFL standings page has already incorporated the Dec 10 Week 14 game.
# The intended data scope is through Week 13. Keep the existing standings values visible but explicitly flag the two confirmed post-Week-13 rows.
d['data_integrity']['week13_record_snapshot_audit']={
 'status':'WEEK13_CUTOFF_CORRECTED_FOR_THURSDAY_GAME',
 'note':'The live NFL division standings page retrieved Dec 11 includes the Dec 10 Week 14 Vikings-Patriots game. The Week 13 schedule and official Week 14 capsules confirm pregame records: Patriots 7-5, Vikings 9-3. The Week 14 final was MIN 10-9 NE; postgame standings values were rolled back by subtracting that game. NE conference rank is set to 7 and CLE to 8 based on the conference ordering after restoring NE to 7-5. Other Week 13 standings fields remain sourced from the live division/conference tables and require a separate historical-rank audit.',
 'affected_teams':['NE','MIN','CLE'],
 'week13_schedule_source':'https://www.nfl.com/schedules/2026/by-week/week-13',
 'current_live_standings_source':'https://www.nfl.com/standings/division/2026/reg'
}
p.write_text(json.dumps(d,indent=2)+'\n')

# Patch browser rendering to show the reconciled game rather than a hard-coded UNKNOWN.
html=base/'Madden27_Spider_Web_Engine.html'
s=html.read_text()
old="<td>[UNKNOWN]</td></tr>`;}).join('');}"
new="<td>${r.last_completed_game?`${esc(r.last_completed_game.date)} · Wk ${r.last_completed_game.week} · ${esc(r.last_completed_game.result)} ${r.last_completed_game.team_score}-${r.last_completed_game.opponent_score} vs ${esc(r.last_completed_game.opponent_name)} (${esc(r.last_completed_game.venue)})`:'[UNKNOWN]'}</td></tr>`;}).join('');}"
if old not in s:
    raise SystemExit('Could not find exact last-game cell template')
s=s.replace(old,new,1)
old_status="Last completed game remains [UNKNOWN] pending game-log reconciliation. This overlay is isolated from Madden ratings and Spider Web calculations."
new_status="[VERIFIED] Last completed game reconciled for 32/32 teams from NFL.com Week 13 results; four Week 13 bye teams use Week 12 results. [INCOMPLETE] Standings snapshot audit found Patriots and Vikings rows include their Dec. 10 Week 14 game and must be rolled back to the Week 13 cutoff. This overlay is isolated from Madden ratings and Spider Web calculations."
if old_status not in s:
    raise SystemExit('Could not find exact status text')
s=s.replace(old_status,new_status,1)
html.write_text(s)
print('Updated JSON with 32 verified last games; patched HTML display and integrity warning.')

----------------------------------------------------------------------------------------------------
