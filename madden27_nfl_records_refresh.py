#!/usr/bin/env python3
"""Refresh the separate real-NFL standings/latest-game overlay.

Primary standings source: NFL.com division + conference standings.
Latest completed games: nflverse published schedule/results CSV.
Writes only after 32-team, rank, percentage, score, and latest-game checks pass.
The output is context-only and must never be used as a Madden rating input.
"""
from __future__ import annotations
import argparse, csv, json, re, sys, tempfile
from datetime import datetime, timezone, date
from pathlib import Path
from typing import Any
import requests
from bs4 import BeautifulSoup

DIVISION_URL = 'https://www.nfl.com/standings/division/{season}/reg'
CONFERENCE_URL = 'https://www.nfl.com/standings/conference/{season}/reg'
SCHEDULE_URL = 'https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv'
NFL_COM_SCORES_URL = 'https://www.nfl.com/schedules/{season}/by-week/week-{week}'
HEADERS = {'User-Agent':'Mozilla/5.0 (compatible; Madden27RecordsRefresh/1.0)','Accept':'text/html,application/json,text/csv,*/*'}
TEAM_ALIASES = {
 'ARI':['arizona cardinals','cardinals'],'ATL':['atlanta falcons','falcons'],'BAL':['baltimore ravens','ravens'],
 'BUF':['buffalo bills','bills'],'CAR':['carolina panthers','panthers'],'CHI':['chicago bears','bears'],
 'CIN':['cincinnati bengals','bengals'],'CLE':['cleveland browns','browns'],'DAL':['dallas cowboys','cowboys'],
 'DEN':['denver broncos','broncos'],'DET':['detroit lions','lions'],'GB':['green bay packers','packers'],
 'HOU':['houston texans','texans'],'IND':['indianapolis colts','colts'],'JAX':['jacksonville jaguars','jaguars'],
 'KC':['kansas city chiefs','chiefs'],'LV':['las vegas raiders','raiders'],'LAC':['los angeles chargers','chargers'],
 'LAR':['los angeles rams','rams'],'MIA':['miami dolphins','dolphins'],'MIN':['minnesota vikings','vikings'],
 'NE':['new england patriots','patriots'],'NO':['new orleans saints','saints'],'NYG':['new york giants','giants'],
 'NYJ':['new york jets','jets'],'PHI':['philadelphia eagles','eagles'],'PIT':['pittsburgh steelers','steelers'],
 'SF':['san francisco 49ers','49ers'],'SEA':['seattle seahawks','seahawks'],'TB':['tampa bay buccaneers','buccaneers'],
 'TEN':['tennessee titans','titans'],'WAS':['washington commanders','commanders']}
TEAM_NAMES = {k:v[0].title() for k,v in TEAM_ALIASES.items()}
SCHEDULE_TEAM_ALIASES = {'LA':'LAR','JAC':'JAX','OAK':'LV','SD':'LAC','STL':'LAR','WSH':'WAS'}
DIVISIONS = {
 ('AFC','East'):{'BUF','NE','NYJ','MIA'},('AFC','North'):{'PIT','CIN','CLE','BAL'},
 ('AFC','South'):{'JAX','HOU','IND','TEN'},('AFC','West'):{'DEN','KC','LV','LAC'},
 ('NFC','East'):{'NYG','WAS','DAL','PHI'},('NFC','North'):{'CHI','MIN','DET','GB'},
 ('NFC','South'):{'CAR','TB','ATL','NO'},('NFC','West'):{'SF','SEA','LAR','ARI'}}

def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()

def team_code(text: str) -> str | None:
    s=re.sub(r'\s+',' ',(text or '').lower()).strip()
    for code,aliases in TEAM_ALIASES.items():
        if any(alias in s for alias in aliases): return code
    return None

def fetch(url: str, timeout: int) -> str:
    response=requests.get(url,headers=HEADERS,timeout=timeout)
    response.raise_for_status()
    return response.text

def norm_header(s: str) -> str:
    return re.sub(r'[^a-z0-9]+',' ',s.lower()).strip()

def parse_standings_table(html: str, kind: str) -> dict[str,dict[str,Any]]:
    """Parse NFL.com server-rendered standings tables without assuming team order globally."""
    soup=BeautifulSoup(html,'html.parser')
    out={}
    for table in soup.find_all('table'):
        rows=table.find_all('tr')
        if len(rows)<2: continue
        header_row=None; headers=[]
        for tr in rows[:4]:
            th=tr.find_all(['th','td'],recursive=False)
            vals=[x.get_text(' ',strip=True) for x in th]
            joined=' '.join(norm_header(x) for x in vals)
            if ('w' in [norm_header(x) for x in vals] or 'wins' in joined) and ('l' in [norm_header(x) for x in vals] or 'losses' in joined):
                header_row=tr; headers=[norm_header(x) for x in vals]; break
        if header_row is None: continue
        def idx(*names):
            for i,h in enumerate(headers):
                if h in names: return i
            return None
        wi=idx('w','wins'); li=idx('l','losses'); ti=idx('t','ties'); pi=idx('pct','win pct','winning pct')
        pfi=idx('pf','points for'); pai=idx('pa','points against'); strki=idx('strk','streak')
        ranki=idx('rank') if kind=='conference' else None
        if None in (wi,li,ti,pi,pfi,pai): continue
        division=None
        if kind=='division':
            # NFL.com division pages place a heading immediately before each division table.
            prev=table.find_previous(['h2','h3','h4','caption'])
            label=prev.get_text(' ',strip=True).upper() if prev else ''
            m=re.search(r'(AFC|NFC)\s+(EAST|NORTH|SOUTH|WEST)',label)
            if not m:
                # Some templates put the division name in the first table header cell.
                alltxt=' '.join(x.get_text(' ',strip=True) for x in rows[:2]).upper()
                m=re.search(r'(AFC|NFC)\s+(EAST|NORTH|SOUTH|WEST)',alltxt)
            if m: division=(m.group(1),m.group(2).title())
        pos=0
        for tr in rows[rows.index(header_row)+1:]:
            cells=tr.find_all(['td','th'],recursive=False)
            if len(cells)<=max(wi,li,ti,pi,pfi,pai): continue
            first=cells[0].get_text(' ',strip=True)
            links=' '.join(a.get_text(' ',strip=True) for a in cells[0].find_all('a'))
            code=team_code(first+' '+links)
            if not code: continue
            if code in out: raise ValueError(f'Duplicate team in NFL.com {kind} standings: {code}')
            vals=[c.get_text(' ',strip=True) for c in cells]
            def number(i, cast=int):
                raw=re.sub(r'[^0-9.\-]','',vals[i])
                return cast(float(raw)) if cast is float else cast(raw)
            item={'team_short':code,'team_name':TEAM_NAMES[code],
                  'wins':number(wi),'losses':number(li),'ties':number(ti),
                  'win_pct':number(pi,float),'points_for':number(pfi),'points_against':number(pai)}
            if strki is not None: item['current_streak']=vals[strki]
            if kind=='division':
                pos+=1
                item['division_rank']=pos
                if division: item['conference'],item['division']=division
            else:
                if ranki is None: raise ValueError('NFL.com conference table has no RANK column')
                item['conference_rank']=number(ranki)
            out[code]=item
    return out

def parse_schedule_csv(text: str, today: date) -> tuple[int,dict[str,dict[str,Any]]]:
    reader=csv.DictReader(text.splitlines())
    required={'season','game_type','week','gameday','home_team','away_team','home_score','away_score'}
    missing=required-set(reader.fieldnames or [])
    if missing: raise ValueError(f'nflverse schedule missing columns: {sorted(missing)}')
    games=[]
    for row in reader:
        if str(row.get('game_type','')).upper()!='REG': continue
        try:
            gd=date.fromisoformat(str(row.get('gameday',''))[:10]); season=int(row['season']); week=int(float(row['week']))
            hs=float(row['home_score']); aws=float(row['away_score'])
        except (ValueError,TypeError): continue
        if gd>today or hs!=hs or aws!=aws: continue
        row['home_team']=SCHEDULE_TEAM_ALIASES.get(row.get('home_team'),row.get('home_team'))
        row['away_team']=SCHEDULE_TEAM_ALIASES.get(row.get('away_team'),row.get('away_team'))
        if row.get('home_team') not in TEAM_ALIASES or row.get('away_team') not in TEAM_ALIASES: continue
        games.append((season,week,gd,row, int(hs),int(aws)))
    if not games: raise ValueError('No completed regular-season games found in nflverse schedule')
    season=max(x[0] for x in games)
    latest={}
    for s,w,gd,row,hs,aws in games:
        if s!=season: continue
        home=row['home_team']; away=row['away_team']
        for code,score,opp,oppscore,venue in [(home,hs,away,aws,'home'),(away,aws,home,hs,'away')]:
            old=latest.get(code)
            if old and (old['_date'],old['week'])>(gd,w): continue
            result='W' if score>oppscore else 'L' if score<oppscore else 'T'
            latest[code]={'week':w,'date':gd.isoformat(),'opponent':opp,'opponent_name':TEAM_NAMES[opp],
                          'team_score':score,'opponent_score':oppscore,'result':result,'venue':venue,
                          'status':'FINAL','source_url':SCHEDULE_URL,'_date':gd}
    for row in latest.values(): row.pop('_date',None)
    return season,latest


def _team_alias_pattern() -> str:
    aliases=[]
    for vals in TEAM_ALIASES.values(): aliases.extend(vals)
    aliases=sorted(set(aliases),key=len,reverse=True)
    return r'(?:'+'|'.join(re.escape(x) for x in aliases)+r')'

def parse_nflcom_scores_pages(season: int, pages: dict[int,str], today: date) -> dict[str,dict[str,Any]]:
    """Fallback schedule parser using NFL.com weekly scores pages; FINAL games only."""
    alias_pat=_team_alias_pattern()
    game_re=re.compile(
        r'(?P<home>'+alias_pat+r')\s+(?P<hs>\d{1,2})\s*,\s*'
        r'(?P<away>'+alias_pat+r')\s+(?P<as>\d{1,2})\s*,\s*FINAL\s*,\s*'
        r'(?P<weekday>Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\s*,\s*'
        r'(?P<month>January|February|March|April|May|June|July|August|September|October|November|December)\s+'
        r'(?P<day>\d{1,2})(?:st|nd|rd|th)?', re.I)
    latest={}; found=set()
    for week,html in pages.items():
        txt=re.sub(r'\s+',' ',BeautifulSoup(html,'html.parser').get_text(' ',strip=True))
        for m in game_re.finditer(txt):
            home=team_code(m.group('home')); away=team_code(m.group('away'))
            if not home or not away or home==away: continue
            month=datetime.strptime(m.group('month'),'%B').month
            gd=date(season+1 if month<=2 else season,month,int(m.group('day')))
            if gd>today: continue
            hs=int(m.group('hs')); aws=int(m.group('as'))
            key=(week,gd.isoformat(),home,away,hs,aws)
            if key in found: continue
            found.add(key)
            for code,score,opp,oppscore,venue in ((home,hs,away,aws,'home'),(away,aws,home,hs,'away')):
                old=latest.get(code)
                if old and (old['_date'],old['week'])>(gd,week): continue
                result='W' if score>oppscore else 'L' if score<oppscore else 'T'
                latest[code]={'week':week,'date':gd.isoformat(),'opponent':opp,'opponent_name':TEAM_NAMES[opp],
                    'team_score':score,'opponent_score':oppscore,'result':result,'venue':venue,'status':'FINAL',
                    'source_url':NFL_COM_SCORES_URL.format(season=season,week=week),'_date':gd}
    for row in latest.values(): row.pop('_date',None)
    return latest

def fetch_nflcom_schedule_fallback(season: int, timeout: int, today: date) -> tuple[int,dict[str,dict[str,Any]],dict[str,Any]]:
    pages={}; errors=[]
    for week in range(1,19):
        url=NFL_COM_SCORES_URL.format(season=season,week=week)
        try: pages[week]=fetch(url,timeout)
        except Exception as exc: errors.append({'week':week,'url':url,'error':str(exc)})
    latest=parse_nflcom_scores_pages(season,pages,today)
    if len(latest)!=32:
        raise ValueError(f'NFL.com fallback scores resolved {len(latest)}/32 teams; fetched {len(pages)}/18 weekly pages; page errors={len(errors)}')
    return season,latest,{'provider':'NFL.com scores pages','urls':[NFL_COM_SCORES_URL.format(season=season,week=w) for w in sorted(pages)],'page_count':len(pages),'page_errors':errors}

def build_snapshot(season: int, division_html: str, conference_html: str, schedule_csv: str | None, retrieved_at: str, today: date, fallback_latest: dict[str,dict[str,Any]] | None = None, schedule_source: dict[str,Any] | None = None) -> dict:
    division=parse_standings_table(division_html,'division')
    conference=parse_standings_table(conference_html,'conference')
    if len(division)!=32: raise ValueError(f'NFL.com division parser found {len(division)}/32 teams')
    if len(conference)!=32: raise ValueError(f'NFL.com conference parser found {len(conference)}/32 teams')
    if fallback_latest is not None:
        schedule_season,last_games=season,fallback_latest
    else:
        if schedule_csv is None: raise ValueError('No schedule source payload supplied')
        schedule_season,last_games=parse_schedule_csv(schedule_csv,today)
    if schedule_season!=season: raise ValueError(f'Standings season {season} does not match latest completed schedule season {schedule_season}')
    if len(last_games)!=32: raise ValueError(f'Latest-game schedule contains {len(last_games)}/32 teams')
    records=[]
    for code in sorted(TEAM_ALIASES):
        div=division[code]; conf=conference[code]
        if 'conference' not in div or 'division' not in div: raise ValueError(f'NFL.com division group could not be resolved for {code}')
        if code not in last_games: raise ValueError(f'No latest completed game for {code}')
        if div['conference']!=conf.get('conference',div['conference']): raise ValueError(f'Conference mismatch for {code}')
        n=div['wins']+div['losses']+div['ties']
        if n<=0 or round((div['wins']+.5*div['ties'])/n,3)!=round(div['win_pct'],3):
            raise ValueError(f'Win percentage validation failed for {code}')
        div.update({'conference_rank':conf['conference_rank'],'last_completed_game':last_games[code],
                    'last_completed_game_status':('VERIFIED_NFL_COM_FALLBACK' if fallback_latest is not None else 'VERIFIED_NFLVERSE_SCHEDULE')})
        div['point_differential']=div['points_for']-div['points_against']
        records.append(div)
    # Every division must contain its four expected teams with ranks 1-4.
    for (conf,div),expected in DIVISIONS.items():
        group=[r for r in records if r['conference']==conf and r['division']==div]
        if {r['team_short'] for r in group}!=expected or sorted(r['division_rank'] for r in group)!=[1,2,3,4]:
            raise ValueError(f'Division validation failed for {conf} {div}')
    for conf in ('AFC','NFC'):
        ranks=sorted(r['conference_rank'] for r in records if r['conference']==conf)
        if ranks!=list(range(1,17)): raise ValueError(f'{conf} conference ranks are incomplete or duplicated: {ranks}')
    source_urls=[DIVISION_URL.format(season=season),CONFERENCE_URL.format(season=season)]
    if schedule_source and schedule_source.get('urls'): source_urls.extend(schedule_source['urls'])
    elif schedule_source and schedule_source.get('url'): source_urls.append(schedule_source['url'])
    else: source_urls.append(SCHEDULE_URL)
    return {'project':'MADDEN NFL 27 — 32-TEAM SPIDER WEB ENGINE','dataset':'real_nfl_team_records',
            'season':season,'snapshot_scope':'live_current_standings','snapshot_date':today.isoformat(),
            'retrieved_at':retrieved_at,'source_authority':'NFL.com standings; nflverse first for game results, NFL.com weekly schedule/results fallback',
            'source_urls':source_urls,
            'source_note':'Live standings and ranks are read from NFL.com. nflverse is attempted first for latest completed games; if unavailable, NFL.com weekly scores pages are the fallback. This real-NFL overlay is isolated from Madden ratings and Spider Web calculations.',
            'data_integrity':{'team_count':32,'all_32_team_records_present':True,'division_rank_source':'NFL.com division table order',
                'conference_rank_source':'NFL.com conference RANK field','latest_completed_game_verified_count':32,
                'latest_completed_game_unknown_count':0,'real_nfl_records_must_not_feed_madden_ratings_or_spider_web_scores':True,
                'refresh_status':'PASS','refreshed_at':retrieved_at},'records':records}

def atomic_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    tmp.replace(path)

def main() -> int:
    ap=argparse.ArgumentParser(description='Refresh 32-team real NFL standings/latest-game overlay')
    ap.add_argument('--season',type=int,default=None); ap.add_argument('--out',default='madden27_nfl_records_live.json')
    ap.add_argument('--audit',default='madden27_nfl_records_refresh_audit.json'); ap.add_argument('--timeout',type=int,default=35)
    args=ap.parse_args(); today=datetime.now(timezone.utc).date(); retrieved=utcnow()
    audit={'started_at':retrieved,'status':'INCOMPLETE','errors':[],'sources':{}}
    try:
        # NFL.com is authoritative for standings. Try nflverse for game logs first,
        # then use NFL.com weekly scores pages if nflverse is blocked or incomplete.
        schedule=None; fallback_latest=None; schedule_source=None; nflverse_error=None
        if args.season is not None: season=args.season
        else: season=datetime.now(timezone.utc).year
        try:
            schedule=fetch(SCHEDULE_URL,args.timeout)
            if args.season is None:
                seasons=[]
                for row in csv.DictReader(schedule.splitlines()):
                    try:
                        if row.get('game_type','').upper()=='REG' and date.fromisoformat(row['gameday'][:10])<=today: seasons.append(int(row['season']))
                    except Exception: pass
                if not seasons: raise ValueError('Could not infer current NFL season from nflverse schedule')
                season=max(seasons)
            sched_season,latest_test=parse_schedule_csv(schedule,today)
            if sched_season!=season or len(latest_test)!=32: raise ValueError(f'nflverse schedule coverage/season mismatch: {sched_season}, {len(latest_test)}/32')
            schedule_source={'provider':'nflverse','url':SCHEDULE_URL}
        except Exception as exc:
            nflverse_error=str(exc)
            schedule_season,fallback_latest,schedule_source=fetch_nflcom_schedule_fallback(season,args.timeout,today)
            schedule_source['nflverse_fallback_reason']=nflverse_error
        div_url=DIVISION_URL.format(season=season); conf_url=CONFERENCE_URL.format(season=season)
        div_html=fetch(div_url,args.timeout); conf_html=fetch(conf_url,args.timeout)
        data=build_snapshot(season,div_html,conf_html,schedule,retrieved,today,
                            fallback_latest=fallback_latest,schedule_source=schedule_source)
        data['data_integrity']['standings_row_count']=len(data['records'])
        out=Path(args.out); audit_path=Path(args.audit)
        # Archive the exact previous output before replacing it; failed refreshes never overwrite it.
        if out.exists():
            archive=out.parent/'records_archive'; archive.mkdir(exist_ok=True)
            stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
            (archive/f'{out.stem}_{stamp}{out.suffix}').write_bytes(out.read_bytes())
        atomic_json(out,data)
        audit.update({'status':'PASS','completed_at':utcnow(),'season':season,'standings_rows':len(data['records']),
                      'latest_games':data['data_integrity']['latest_completed_game_verified_count'],
                      'output':str(out.resolve()),'sources':{'nflcom_division':{'url':div_url,'retrieved':True},
                      'nflcom_conference':{'url':conf_url,'retrieved':True},'game_results_provider':schedule_source}})
        atomic_json(audit_path,audit)
        print(json.dumps(audit,indent=2)); return 0
    except Exception as exc:
        audit['errors'].append(str(exc)); audit['completed_at']=utcnow()
        atomic_json(Path(args.audit),audit)
        print(json.dumps(audit,indent=2),file=sys.stderr); return 2

if __name__=='__main__': raise SystemExit(main())

----------------------------------------------------------------------------------------------------
