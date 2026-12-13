import json
from pathlib import Path

# Transcribed from NFL.com 2026 division and conference standings pages.
# Snapshot is the post-Week-13 regular-season table: 2026-12-10 retrieval.
# Last completed game is deliberately null until a per-team game-log source is attached.
rows = [
# AFC East
('BUF','Buffalo Bills','AFC','East',1,1,10,2,0,.833,350,244,'1L'),
('NE','New England Patriots','AFC','East',2,8,7,6,0,.538,291,286,'1L'),
('NYJ','New York Jets','AFC','East',3,11,4,8,0,.333,244,290,'2W'),
('MIA','Miami Dolphins','AFC','East',4,16,1,11,0,.083,179,314,'6L'),
# AFC North
('PIT','Pittsburgh Steelers','AFC','North',1,4,8,4,0,.667,254,216,'2W'),
('CIN','Cincinnati Bengals','AFC','North',2,6,8,4,0,.667,327,251,'1L'),
('CLE','Cleveland Browns','AFC','North',3,7,7,5,0,.583,228,246,'1W'),
('BAL','Baltimore Ravens','AFC','North',4,12,4,8,0,.333,265,320,'7L'),
# AFC South
('JAX','Jacksonville Jaguars','AFC','South',1,3,8,4,0,.667,333,214,'1L'),
('HOU','Houston Texans','AFC','South',2,9,5,7,0,.417,295,258,'1L'),
('IND','Indianapolis Colts','AFC','South',3,13,3,9,0,.250,241,331,'2L'),
('TEN','Tennessee Titans','AFC','South',4,14,2,10,0,.167,244,347,'1W'),
# AFC West
('DEN','Denver Broncos','AFC','West',1,2,9,3,0,.750,282,247,'1W'),
('KC','Kansas City Chiefs','AFC','West',2,5,9,3,0,.750,298,186,'1W'),
('LV','Las Vegas Raiders','AFC','West',3,10,5,7,0,.417,291,340,'1W'),('LAC','Los Angeles Chargers','AFC','West',4,15,1,11,0,.083,190,321,'3L'),
# NFC East
('NYG','New York Giants','NFC','East',1,3,7,4,1,.625,283,277,'1L'),
('WAS','Washington Commanders','NFC','East',2,10,5,6,1,.458,265,287,'1L'),
('DAL','Dallas Cowboys','NFC','East',3,11,5,8,0,.385,385,387,'2L'),
('PHI','Philadelphia Eagles','NFC','East',4,13,4,8,0,.333,244,314,'1L'),
# NFC North
('CHI','Chicago Bears','NFC','North',1,2,10,2,0,.833,328,241,'7W'),
('MIN','Minnesota Vikings','NFC','North',2,5,10,3,0,.769,254,201,'3W'),
('DET','Detroit Lions','NFC','North',3,6,9,3,0,.750,343,271,'1W'),
('GB','Green Bay Packers','NFC','North',4,7,7,5,0,.583,272,267,'1W'),
# NFC South
('CAR','Carolina Panthers','NFC','South',1,4,6,6,0,.500,309,319,'1L'),
('TB','Tampa Bay Buccaneers','NFC','South',2,12,4,8,0,.333,263,259,'1W'),
('ATL','Atlanta Falcons','NFC','South',3,15,3,9,0,.250,227,306,'5L'),
('NO','New Orleans Saints','NFC','South',4,16,3,9,0,.250,244,309,'4L'),
# NFC West
('SF','San Francisco 49ers','NFC','West',1,1,11,1,0,.917,369,246,'5W'),
('SEA','Seattle Seahawks','NFC','West',2,8,7,5,0,.583,276,205,'1W'),
('LAR','Los Angeles Rams','NFC','West',3,9,7,5,0,.583,284,217,'1L'),
('ARI','Arizona Cardinals','NFC','West',4,14,4,9,0,.308,247,388,'1W'),
]
records=[]
for abbr,name,conf,div,div_rank,conf_rank,w,l,t,pct,pf,pa,streak in rows:
    records.append({
        'team_short':abbr,'team_name':name,'conference':conf,'division':div,
        'wins':w,'losses':l,'ties':t,'win_pct':pct,
        'division_rank':div_rank,'conference_rank':conf_rank,
        'points_for':pf,'points_against':pa,'point_differential':pf-pa,
        'current_streak':streak,'last_completed_game':None,
        'last_completed_game_status':'UNKNOWN_NOT_YET_RECONCILED'
    })
assert len(records)==32 and len({r['team_short'] for r in records})==32
assert all(r['wins']+r['losses']+r['ties']<=13 for r in records)
assert {r['conference'] for r in records}=={'AFC','NFC'}
assert all(sum(1 for r in records if r['conference']==c)==16 for c in ('AFC','NFC'))
assert all(sorted(r['conference_rank'] for r in records if r['conference']==c)==list(range(1,17)) for c in ('AFC','NFC'))
assert all(sorted(r['division_rank'] for r in records if r['conference']==c and r['division']==d)==[1,2,3,4] for c in ('AFC','NFC') for d in ('East','North','South','West'))
obj={
 'project':'MADDEN NFL 27 — 32-TEAM SPIDER WEB ENGINE',
 'dataset':'real_nfl_team_records',
 'season':2026,'snapshot_scope':'regular_season_through_week_13',
 'snapshot_date':'2026-12-10','retrieved_at':'2026-12-10',
 'source_authority':'NFL.com official standings',
 'source_urls':[
  'https://www.nfl.com/standings/division/2026/reg',
  'https://www.nfl.com/standings/conference/2026/reg',
  'https://www.nfl.com/news/2026-nfl-season-week-13-what-we-learned-from-sunday-s-games'
 ],
 'source_note':'Division ranks and W-L-T/PCT/PF/PA/streak transcribed from NFL.com division standings; conference ranks transcribed from NFL.com conference standings. Week 13 result recap cross-checks the completed-week boundary.',
 'data_integrity':{
  'team_count':32,'all_32_team_records_present':True,
  'division_rank_source':'NFL.com division table order',
  'conference_rank_source':'NFL.com conference table RANK field',
  'last_completed_game':'UNKNOWN for all teams; no per-team game-log reconciliation in this snapshot',
  'real_nfl_records_must_not_feed_madden_ratings_or_spider_web_scores':True
 },
 'records':records
}
Path('madden27_nfl_records_2026_through_week13.json').write_text(json.dumps(obj,indent=2)+'\n')
print('Wrote',len(records),'team records')

----------------------------------------------------------------------------------------------------
