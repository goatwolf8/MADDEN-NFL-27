#!/usr/bin/env python3
"""Madden NFL 27 live roster + injury data pull.

Primary roster feed: season-specific nflverse roster release, resolved from the live NFL schedule.
Primary weekly injury feed: exact NFL.com season/game-type/week report URL.
Secondary weekly injury cross-check: Sharp Football Analysis, never a replacement for NFL.com.

The NFL injury page is authoritative for current practice/game designations.
The season-specific nflverse injury archive is downloaded separately and NEVER
silently substituted for the current weekly report (its release can lag the live week).

Run: python madden27_live_data_pull.py --outdir madden27_live_data
Requires: requests pandas beautifulsoup4 lxml
"""
from __future__ import annotations
import argparse, json, re, sys
from datetime import datetime, timezone
from pathlib import Path
from io import StringIO
from urllib.parse import urlparse
import requests
import pandas as pd
from bs4 import BeautifulSoup

# Season/week are resolved from the live nflverse schedule at each run.
SEASON = None
WEEK = None
GAME_TYPE = None
SCHEDULE_URL = 'https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv'
NFL_TEAMS = {
    'ARI':'Arizona Cardinals','ATL':'Atlanta Falcons','BAL':'Baltimore Ravens','BUF':'Buffalo Bills',
    'CAR':'Carolina Panthers','CHI':'Chicago Bears','CIN':'Cincinnati Bengals','CLE':'Cleveland Browns',
    'DAL':'Dallas Cowboys','DEN':'Denver Broncos','DET':'Detroit Lions','GB':'Green Bay Packers',
    'HOU':'Houston Texans','IND':'Indianapolis Colts','JAX':'Jacksonville Jaguars','KC':'Kansas City Chiefs',
    'LV':'Las Vegas Raiders','LAC':'Los Angeles Chargers','LAR':'Los Angeles Rams','MIA':'Miami Dolphins',
    'MIN':'Minnesota Vikings','NE':'New England Patriots','NO':'New Orleans Saints','NYG':'New York Giants',
    'NYJ':'New York Jets','PHI':'Philadelphia Eagles','PIT':'Pittsburgh Steelers','SF':'San Francisco 49ers',
    'SEA':'Seattle Seahawks','TB':'Tampa Bay Buccaneers','TEN':'Tennessee Titans','WAS':'Washington Commanders'
}
ROSTER_URL = None
INJURY_ARCHIVE_URL = None
NFL_INJURY_URL = None
SHARP_URL = 'https://www.sharpfootballanalysis.com/betting/nfl-injury-report-this-week-all-32-teams/'
ROTOWIRE_URL = 'https://web9.rotowire.com/football/nfl-depth-charts/'
HEADERS = {'User-Agent':'Mozilla/5.0 (compatible; Madden27DataAudit/2.0)','Accept':'text/html,application/json,text/csv,*/*'}

TEAM_ALIASES = {
 'Cardinals':'ARI','Arizona Cardinals':'ARI','Falcons':'ATL','Atlanta Falcons':'ATL',
 'Ravens':'BAL','Baltimore Ravens':'BAL','Bills':'BUF','Buffalo Bills':'BUF',
 'Panthers':'CAR','Carolina Panthers':'CAR','Bears':'CHI','Chicago Bears':'CHI',
 'Bengals':'CIN','Cincinnati Bengals':'CIN','Browns':'CLE','Cleveland Browns':'CLE',
 'Cowboys':'DAL','Dallas Cowboys':'DAL','Broncos':'DEN','Denver Broncos':'DEN',
 'Lions':'DET','Detroit Lions':'DET','Packers':'GB','Green Bay Packers':'GB',
 'Texans':'HOU','Houston Texans':'HOU','Colts':'IND','Indianapolis Colts':'IND',
 'Jaguars':'JAX','Jacksonville Jaguars':'JAX','Chiefs':'KC','Kansas City Chiefs':'KC',
 'Raiders':'LV','Las Vegas Raiders':'LV','Chargers':'LAC','Los Angeles Chargers':'LAC',
 'Rams':'LAR','Los Angeles Rams':'LAR','Dolphins':'MIA','Miami Dolphins':'MIA',
 'Vikings':'MIN','Minnesota Vikings':'MIN','Patriots':'NE','New England Patriots':'NE',
 'Saints':'NO','New Orleans Saints':'NO','Giants':'NYG','New York Giants':'NYG',
 'Jets':'NYJ','New York Jets':'NYJ','Eagles':'PHI','Philadelphia Eagles':'PHI',
 'Steelers':'PIT','Pittsburgh Steelers':'PIT','49ers':'SF','San Francisco 49ers':'SF',
 'Seahawks':'SEA','Seattle Seahawks':'SEA','Buccaneers':'TB','Tampa Bay Buccaneers':'TB',
 'Titans':'TEN','Tennessee Titans':'TEN','Commanders':'WAS','Washington Commanders':'WAS'
}

def utcnow(): return datetime.now(timezone.utc).isoformat()
def norm(x): return re.sub(r'\s+',' ',str(x or '').strip()).lower()

NFLVERSE_TEAM_CODE_ALIASES = {'LA': 'LAR'}


def normalize_nfl_team_code(value):
    """Normalize nflverse's current LA Rams alias to the engine's canonical LAR code."""
    code = str(value or '').strip().upper()
    return NFLVERSE_TEAM_CODE_ALIASES.get(code, code)


def load_schedule_games(timeout=30):
    response = requests.get(SCHEDULE_URL, headers=HEADERS, timeout=timeout)
    response.raise_for_status()
    games = pd.read_csv(StringIO(response.text), low_memory=False)
    required = {'season', 'game_type', 'week', 'gameday', 'home_team', 'away_team'}
    missing = required - set(games.columns)
    if missing:
        raise ValueError(f'nflverse schedule missing required columns: {sorted(missing)}')
    games['season'] = pd.to_numeric(games['season'], errors='coerce')
    games['week'] = pd.to_numeric(games['week'], errors='coerce')
    games['gameday_parsed'] = pd.to_datetime(games['gameday'], errors='coerce').dt.date
    games['game_type'] = games['game_type'].astype(str).str.upper()
    return games[games['game_type'].isin(['REG', 'POST']) & games['gameday_parsed'].notna()].copy()


def scheduled_team_scope_from_games(games, season, game_type, week):
    """Return teams with a scheduled game and bye teams for the exact NFL week."""
    selected = games[
        (games['season'] == int(season))
        & (games['game_type'].astype(str).str.upper() == str(game_type).upper())
        & (games['week'] == int(week))
    ]
    if selected.empty:
        raise ValueError(f'nflverse schedule has no games for {season} {game_type} week {week}.')
    scheduled = set()
    for column in ('home_team', 'away_team'):
        scheduled.update(
            normalize_nfl_team_code(value)
            for value in selected[column].dropna().astype(str)
            if normalize_nfl_team_code(value)
        )
    unknown = scheduled - set(NFL_TEAMS)
    if unknown:
        raise ValueError(f'Schedule contains unrecognized team codes for {season} {game_type} week {week}: {sorted(unknown)}')
    if not scheduled:
        raise ValueError(f'Schedule contains no recognized teams for {season} {game_type} week {week}.')
    return {
        'scheduled_teams': sorted(scheduled),
        'scheduled_team_count': len(scheduled),
        'bye_teams': sorted(set(NFL_TEAMS) - scheduled),
    }


def resolve_schedule_context(today=None, timeout=30):
    """Resolve the active NFL season/week and its scheduled-team scope; never guess."""
    today = today or datetime.now(timezone.utc).date()
    games = load_schedule_games(timeout=timeout)
    if games.empty:
        raise ValueError('nflverse schedule contains no dated regular-season or postseason games.')
    future = games[games['gameday_parsed'] >= today].sort_values(['gameday_parsed', 'season', 'week'])
    if not future.empty:
        first = future.iloc[0]
        season = int(first['season'])
        days_until = (first['gameday_parsed'] - today).days
        if days_until <= 45:
            game_type = str(first['game_type']).upper()
            week = int(first['week'])
            scope = scheduled_team_scope_from_games(games, season, game_type, week)
            return {'season': season, 'game_type': game_type, 'week': week,
                    'weekly_report_expected': True, 'status': 'ACTIVE_NFL_WEEK',
                    'next_game_date': first['gameday_parsed'].isoformat(), 'days_until_next_game': days_until,
                    'schedule_url': SCHEDULE_URL, **scope}
        return {'season': season, 'game_type': None, 'week': None,
                'weekly_report_expected': False, 'status': 'OFFSEASON_NO_WEEKLY_REPORT_EXPECTED',
                'next_game_date': first['gameday_parsed'].isoformat(), 'days_until_next_game': days_until,
                'schedule_url': SCHEDULE_URL, 'scheduled_teams': [], 'scheduled_team_count': 0,
                'bye_teams': sorted(NFL_TEAMS)}
    latest = games.sort_values(['gameday_parsed', 'season', 'week']).iloc[-1]
    return {'season': int(latest['season']), 'game_type': None, 'week': None,
            'weekly_report_expected': False, 'status': 'NO_FUTURE_REGULAR_OR_POSTSEASON_GAMES',
            'next_game_date': None, 'days_until_next_game': None, 'schedule_url': SCHEDULE_URL,
            'scheduled_teams': [], 'scheduled_team_count': 0, 'bye_teams': sorted(NFL_TEAMS)}
ROSTER_RELEASE_API = 'https://api.github.com/repos/nflverse/nflverse-data/releases/tags/rosters'
ROSTER_MAX_AGE_HOURS = 30


def audit_roster_release_asset(release_payload, season, now=None, max_age_hours=ROSTER_MAX_AGE_HOURS):
    """Verify the exact season roster CSV asset was refreshed recently."""
    asset_name = f'roster_{int(season)}.csv'
    asset = next((item for item in release_payload.get('assets', []) if item.get('name') == asset_name), None)
    if asset is None:
        raise ValueError(f'nflverse roster release has no {asset_name} asset.')
    updated_text = asset.get('updated_at')
    if not updated_text:
        raise ValueError(f'nflverse {asset_name} asset has no update timestamp.')
    updated_at = datetime.fromisoformat(str(updated_text).replace('Z', '+00:00'))
    if updated_at.tzinfo is None:
        raise ValueError(f'nflverse {asset_name} asset update timestamp has no timezone.')
    now = now or datetime.now(timezone.utc)
    age_hours = (now - updated_at.astimezone(timezone.utc)).total_seconds() / 3600
    fresh = 0 <= age_hours <= max_age_hours
    return {
        'release_tag': release_payload.get('tag_name'),
        'release_updated_at': release_payload.get('updated_at'),
        'asset_name': asset_name,
        'asset_updated_at': updated_at.astimezone(timezone.utc).isoformat(),
        'asset_age_hours': round(age_hours, 2),
        'max_age_hours': max_age_hours,
        'freshness_confirmed': fresh,
        'asset_url': asset.get('browser_download_url'),
    }


def fetch_roster_release_asset_audit(season, timeout=35):
    response = requests.get(ROSTER_RELEASE_API, headers=HEADERS, timeout=timeout)
    response.raise_for_status()
    return audit_roster_release_asset(response.json(), season)


def nfl_injury_url_matches(requested_url, final_url):
    requested = urlparse(str(requested_url or ''))
    final = urlparse(str(final_url or ''))
    return bool(
        requested.scheme == 'https'
        and requested.netloc.lower() == 'www.nfl.com'
        and final.scheme == requested.scheme
        and final.netloc.lower() == requested.netloc.lower()
        and final.path.rstrip('/') == requested.path.rstrip('/')
    )


def nfl_injury_redirect_is_prior_week(requested_url, final_url):
    """True only when NFL.com redirects the exact requested season/type to an earlier week."""
    requested = urlparse(str(requested_url or ""))
    final = urlparse(str(final_url or ""))
    requested_match = re.search(r"/(reg|post)(\d+)$", requested.path.rstrip("/"), re.IGNORECASE)
    final_match = re.search(r"/(reg|post)(\d+)$", final.path.rstrip("/"), re.IGNORECASE)
    if not (
        requested.scheme == "https"
        and requested.netloc.lower() == "www.nfl.com"
        and final.scheme == requested.scheme
        and final.netloc.lower() == requested.netloc.lower()
        and requested_match
        and final_match
        and requested.path.split("/")[-2] == final.path.split("/")[-2]
        and requested_match.group(1).lower() == final_match.group(1).lower()
    ):
        return False
    return int(final_match.group(2)) < int(requested_match.group(2))


def get_response(url, timeout=45):
    response = requests.get(url, headers=HEADERS, timeout=timeout)
    response.raise_for_status()
    return response


def get_bytes(url, timeout=45):
    return get_response(url, timeout=timeout).content

def download_csv(url, dest):
    b=get_bytes(url); dest.write_bytes(b)
    return pd.read_csv(dest, low_memory=False)

def team_code_from_heading(s):
    s=re.sub(r'\s+',' ',str(s or '')).strip()
    s=re.sub(r'\s*\([^)]*\)\s*','',s)
    if s in TEAM_ALIASES: return TEAM_ALIASES[s]
    for alias,code in TEAM_ALIASES.items():
        if alias.lower() in s.lower(): return code
    return ''

def find_team_for_table(table):
    # Team title is normally the closest prior heading/strong label in the DOM.
    for node in table.find_all_previous(['h1','h2','h3','h4','h5','strong','b'], limit=18):
        code=team_code_from_heading(node.get_text(' ',strip=True))
        if code: return code
    # Fallback: inspect a bounded chunk immediately before the table.
    prev=table.find_previous(string=re.compile(r'(Cardinals|Falcons|Ravens|Bills|Panthers|Bears|Bengals|Browns|Cowboys|Broncos|Lions|Packers|Texans|Colts|Jaguars|Chiefs|Raiders|Chargers|Rams|Dolphins|Vikings|Patriots|Saints|Giants|Jets|Eagles|Steelers|49ers|Seahawks|Buccaneers|Titans|Commanders)'))
    return team_code_from_heading(str(prev)) if prev else ''

def parse_weekly_injury_page(html, url, source_name):
    soup=BeautifulSoup(html,'html.parser'); out=[]
    for table in soup.find_all('table'):
        team=find_team_for_table(table)
        try: frames=pd.read_html(StringIO(str(table)))
        except ValueError: continue
        if not frames: continue
        df=frames[0]
        cols={str(c).strip().lower():c for c in df.columns}
        pc=next((cols[k] for k in cols if 'player' in k),None)
        if pc is None: continue
        def col(keys):
            # Prefer exact headers before aliases. In particular, a generic
            # "status" substring must never select "Practice Status" when
            # resolving the separate "Game Status" field.
            for key in keys:
                if key in cols:
                    return cols[key]
            return next(
                (cols[k] for k in cols if any(x != 'status' and x in k for x in keys)),
                None,
            )
        for _,r in df.iterrows():
            player=str(r.get(pc,'')).strip()
            if not player or player.lower()=='nan': continue
            if re.sub(r'\s+', ' ', player).strip().casefold() in {
                'no injuries reported', 'no injury reported', 'no players reported',
                'no players to report', 'none reported',
            }:
                continue
            out.append({
              'season':SEASON,'week':WEEK,'team':team,'team_name':NFL_TEAMS.get(team,''),
              'player':player,'position':str(r.get(col(['position','pos']),'')) if col(['position','pos']) else '',
              'injury':str(r.get(col(['injur']),'')) if col(['injur']) else '',
              'practice_status':str(r.get(col(['practice']),'')) if col(['practice']) else '',
              'game_status':str(r.get(col(['game status','status']),'')) if col(['game status','status']) else '',
              'source':source_name,'source_url':url,'retrieved_at':utcnow()
            })
    return out

def audit_weekly_injury_page_coverage(html, expected_team_codes=None):
    """Count official team reports against the teams scheduled in this exact NFL week."""
    expected = set(expected_team_codes) if expected_team_codes is not None else set(NFL_TEAMS)
    unknown_expected = expected - set(NFL_TEAMS)
    if not expected or unknown_expected:
        raise ValueError(f'Expected injury-report team scope is invalid: {sorted(unknown_expected)}')
    soup = BeautifulSoup(html, 'html.parser')
    teams = set()
    teams_with_player_tables = set()
    teams_with_no_injuries = set()
    for table in soup.find_all('table'):
        team = find_team_for_table(table)
        if not team:
            continue
        try:
            frames = pd.read_html(StringIO(str(table)))
        except ValueError:
            continue
        if not frames:
            continue
        columns = [str(c).strip().lower() for c in frames[0].columns]
        if any('player' in column for column in columns) and len(frames[0]) > 0:
            teams.add(team)
            teams_with_player_tables.add(team)

    # NFL.com sometimes renders a team's explicit "No Injuries Reported"
    # status as text instead of a player table. Count that as a valid team report.
    team_text_pattern = re.compile(
        r'(Cardinals|Falcons|Ravens|Bills|Panthers|Bears|Bengals|Browns|Cowboys|Broncos|'
        r'Lions|Packers|Texans|Colts|Jaguars|Chiefs|Raiders|Chargers|Rams|Dolphins|'
        r'Vikings|Patriots|Saints|Giants|Jets|Eagles|Steelers|49ers|Seahawks|'
        r'Buccaneers|Titans|Commanders)',
        re.IGNORECASE,
    )
    for no_injury_text in soup.find_all(string=re.compile(r'No\s+Injuries\s+Reported', re.IGNORECASE)):
        team_heading = no_injury_text.parent.find_previous(
            ['h1', 'h2', 'h3', 'h4', 'h5', 'strong', 'b']
        )
        team = team_code_from_heading(team_heading.get_text(' ', strip=True)) if team_heading else ''
        if not team:
            previous_team_text = no_injury_text.parent.find_previous(string=team_text_pattern)
            team = team_code_from_heading(str(previous_team_text)) if previous_team_text else ''
        if team:
            teams.add(team)
            teams_with_no_injuries.add(team)

    all_teams = set(NFL_TEAMS)
    missing = expected - teams
    unexpected = teams - expected
    return {
        'team_table_count': len(teams),
        'teams_with_tables': sorted(teams),
        'teams_with_player_tables': sorted(teams_with_player_tables),
        'teams_with_no_injuries_reported': sorted(teams_with_no_injuries),
        'expected_teams': sorted(expected),
        'expected_team_count': len(expected),
        'bye_teams': sorted(all_teams - expected),
        'missing_teams': sorted(missing),
        'unexpected_teams': sorted(unexpected),
        'all_expected_team_reports_present': teams == expected,
        'all_32_team_tables_present': teams == all_teams,
    }


def official_injury_report_is_imported(rows, coverage):
    """Accept only a complete report for every team scheduled to play this week."""
    return bool((coverage or {}).get('all_expected_team_reports_present'))


def resolve_injury_team_affiliations(live_injuries, roster_df):
    """Attach a team only from an official report header or one unique current-roster name match."""
    if not live_injuries or roster_df is None:
        return live_injuries
    roster_cols={str(c).lower():c for c in roster_df.columns}
    name_col=next((roster_cols[k] for k in ('full_name','player_name') if k in roster_cols),None)
    team_col=roster_cols.get('team')
    roster_teams_by_name={}
    if name_col is not None and team_col is not None:
        for _,rr in roster_df[[name_col,team_col]].dropna().iterrows():
            nm=norm(rr[name_col]); tm=str(rr[team_col]).upper().strip()
            if nm and tm in NFL_TEAMS:
                roster_teams_by_name.setdefault(nm,set()).add(tm)
    for injury in live_injuries:
        if injury.get('team'):
            injury['team_resolution']='OFFICIAL_REPORT_TEAM_HEADER'
            continue
        matches=roster_teams_by_name.get(norm(injury.get('player')),set())
        if len(matches)==1:
            injury['team']=next(iter(matches))
            injury['team_name']=NFL_TEAMS.get(injury['team'],'')
            injury['team_resolution']='MATCHED_TO_CURRENT_NFL_ROSTER'
        elif len(matches)>1:
            injury['team_resolution']='AMBIGUOUS_NAME_MATCH'
        else:
            injury['team_resolution']='UNMATCHED_TO_CURRENT_NFL_ROSTER'
    return live_injuries


def main():
    global SEASON, WEEK, GAME_TYPE, ROSTER_URL, INJURY_ARCHIVE_URL, NFL_INJURY_URL
    ap=argparse.ArgumentParser(); ap.add_argument('--outdir',default='madden27_live_data')
    ap.add_argument('--season',type=int,default=None,help='Optional explicit NFL season override; must be paired with --week.')
    ap.add_argument('--week',type=int,default=None,help='Optional explicit NFL week override; must be paired with --season.')
    ap.add_argument('--game-type',choices=['REG','POST'],default='REG')
    ap.add_argument('--timeout',type=int,default=35)
    args=ap.parse_args()
    out=Path(args.outdir); out.mkdir(parents=True,exist_ok=True)
    audit={'project':'MADDEN NFL 27 — 32-TEAM SPIDER WEB ENGINE','started_at':utcnow(),'sources':{},'errors':[],'warnings':[]}
    try:
        schedule_context=resolve_schedule_context(timeout=args.timeout)
        if (args.season is None) != (args.week is None):
            raise ValueError('Provide both --season and --week for a manual override, or neither for live schedule resolution.')
        if args.season is not None:
            schedule_context.update({'season':args.season,'week':args.week,'game_type':args.game_type,
                                     'weekly_report_expected':True,'status':'MANUAL_SEASON_WEEK_OVERRIDE'})
            manual_games = load_schedule_games(timeout=args.timeout)
            schedule_context.update(scheduled_team_scope_from_games(manual_games,args.season,args.game_type,args.week))
        SEASON=int(schedule_context['season']); WEEK=schedule_context['week']; GAME_TYPE=schedule_context['game_type']
        ROSTER_URL=f'https://github.com/nflverse/nflverse-data/releases/download/rosters/roster_{SEASON}.csv'
        INJURY_ARCHIVE_URL=f'https://github.com/nflverse/nflverse-data/releases/download/injuries/injuries_{SEASON}.csv'
        NFL_INJURY_URL=(f'https://www.nfl.com/injuries/league/{SEASON}/{GAME_TYPE.lower()}{WEEK}' if schedule_context['weekly_report_expected'] else None)
        audit.update({'season':SEASON,'week':WEEK,'game_type':GAME_TYPE,'schedule_context':schedule_context})
        audit['sources']['nflverse_schedule']={'url':SCHEDULE_URL,'retrieved':True,'retrieved_at':utcnow(),'status':schedule_context['status']}
    except Exception as e:
        audit['errors'].append({'source':'nflverse_schedule','url':SCHEDULE_URL,'error':str(e)})
        audit['completed_at']=utcnow()
        (out/'live_data_pull_audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
        print(json.dumps(audit,indent=2)); return 2
    roster_df=None; injury_archive=None; live_injuries=[]; secondary_injuries=[]

    # Current roster release from nflverse; raw file is preserved.
    try:
        roster_asset_audit=fetch_roster_release_asset_audit(SEASON,args.timeout)
        if not roster_asset_audit['freshness_confirmed']:
            raise ValueError(
                f"nflverse {roster_asset_audit['asset_name']} is stale "
                f"({roster_asset_audit['asset_age_hours']}h; limit {roster_asset_audit['max_age_hours']}h)."
            )
        roster_df=download_csv(ROSTER_URL,out/f'nflverse_roster_{SEASON}_raw.csv')
        audit['sources']['nflverse_rosters']={'url':ROSTER_URL,'retrieved':True,'rows':len(roster_df),'columns':list(roster_df.columns),'retrieved_at':utcnow(),'asset_freshness':roster_asset_audit}
        low={str(c).lower():c for c in roster_df.columns}
        if 'team' not in low or not any(x in low for x in ['full_name','player_name']):
            raise ValueError(f'Unexpected roster schema: {list(roster_df.columns)}')
        # Keep the original release untouched; normalize the app-facing team code.
        raw_team_codes = sorted(roster_df[low['team']].dropna().astype(str).str.upper().unique().tolist())
        roster_df[low['team']] = roster_df[low['team']].map(normalize_nfl_team_code)
        roster_df.to_csv(out/f'current_nfl_rosters_{SEASON}.csv',index=False)
        roster_df.to_json(out/f'current_nfl_rosters_{SEASON}.json',orient='records',date_format='iso')
        teams=set(roster_df[low['team']].dropna().astype(str).str.upper())
        audit['sources']['nflverse_rosters']['source_team_codes']=raw_team_codes
        audit['sources']['nflverse_rosters']['team_code_aliases_applied']={
            code: normalize_nfl_team_code(code) for code in raw_team_codes if normalize_nfl_team_code(code) != code
        }
        audit['sources']['nflverse_rosters']['team_coverage']=sorted(teams)
        audit['sources']['nflverse_rosters']['team_count']=len(teams)
        audit['sources']['nflverse_rosters']['all_32_teams_present']=teams == set(NFL_TEAMS)
    except Exception as e:
        audit['errors'].append({'source':'nflverse_rosters','url':ROSTER_URL,'error':str(e)})

    # Archive is retained separately and freshness explicitly audited.
    try:
        injury_archive=download_csv(INJURY_ARCHIVE_URL,out/f'nflverse_injuries_{SEASON}_archive.csv')
        dcol=next((c for c in injury_archive.columns if str(c).lower()=='date_modified'),None)
        max_date=str(injury_archive[dcol].max()) if dcol else ''
        audit['sources']['nflverse_injury_archive']={'url':INJURY_ARCHIVE_URL,'retrieved':True,'rows':len(injury_archive),'max_date_modified':max_date,'retrieved_at':utcnow()}
        # Do not label it current unless its own latest update is on the report date.
        audit['sources']['nflverse_injury_archive']['current_date_freshness_confirmed']=(datetime.now(timezone.utc).date().isoformat() in max_date)
    except Exception as e:
        audit['errors'].append({'source':'nflverse_injury_archive','url':INJURY_ARCHIVE_URL,'error':str(e)})

    # Official current-week page first, general official page second. In the
    # offseason no weekly report is expected; player injury status remains UNKNOWN.
    if schedule_context['weekly_report_expected']:
        final_injury_url = None
        try:
            injury_response=get_response(NFL_INJURY_URL,args.timeout)
            final_injury_url=injury_response.url
            if not nfl_injury_url_matches(NFL_INJURY_URL,final_injury_url):
                raise ValueError(
                    f"NFL.com redirected the requested season/week injury URL to a different location: {final_injury_url}"
                )
            html=injury_response.text
            rows=parse_weekly_injury_page(html,NFL_INJURY_URL,'NFL.com_OFFICIAL')
            coverage=audit_weekly_injury_page_coverage(html,schedule_context.get('scheduled_teams'))
            if rows:
                live_injuries=rows
                audit['sources']['nfl_official_weekly_injuries']={
                    'url':NFL_INJURY_URL,'final_url':final_injury_url,'final_url_matches_requested':True,'retrieved':True,'rows':len(rows),
                    'teams_with_rows':sorted({x['team'] for x in rows if x['team']}),
                    'team_table_coverage':coverage,'retrieved_at':utcnow()
                }
            else:
                no_injury_report_complete=bool(coverage.get('all_expected_team_reports_present'))
                audit['sources']['nfl_official_weekly_injuries']={
                    'url':NFL_INJURY_URL,'final_url':final_injury_url,'final_url_matches_requested':True,
                    'retrieved':no_injury_report_complete,'rows':0,
                    'status':'ALL_SCHEDULED_TEAMS_EXPLICITLY_REPORTED_NO_INJURIES' if no_injury_report_complete else 'NO_PARSEABLE_INJURY_ROWS',
                    'team_table_coverage':coverage,'retrieved_at':utcnow()
                }
        except Exception as e:
            if final_injury_url and nfl_injury_redirect_is_prior_week(NFL_INJURY_URL, final_injury_url):
                requested_match = re.search(r"/(reg|post)(\d+)$", urlparse(NFL_INJURY_URL).path.rstrip("/"), re.IGNORECASE)
                final_match = re.search(r"/(reg|post)(\d+)$", urlparse(final_injury_url).path.rstrip("/"), re.IGNORECASE)
                latest_available_week = int(final_match.group(2)) if final_match else None
                coverage = {
                    'expected_team_count': len(schedule_context.get('scheduled_teams', [])),
                    'expected_teams': schedule_context.get('scheduled_teams', []),
                    'missing_teams': schedule_context.get('scheduled_teams', []),
                    'bye_teams': schedule_context.get('bye_teams', []),
                    'all_expected_team_reports_present': False,
                    'teams_with_no_injuries_reported': [],
                }
                audit['sources']['nfl_official_weekly_injuries'] = {
                    'url': NFL_INJURY_URL,
                    'final_url': final_injury_url,
                    'final_url_matches_requested': False,
                    'retrieved': False,
                    'status': 'REQUESTED_WEEK_NOT_YET_PUBLISHED',
                    'not_yet_published': True,
                    'requested_week': WEEK,
                    'latest_available_week': latest_available_week,
                    'requested_game_type': GAME_TYPE,
                    'rows': 0,
                    'team_table_coverage': coverage,
                    'retrieved_at': utcnow(),
                }
                audit['warnings'].append(
                    f"NFL.com has not published {GAME_TYPE} Week {WEEK} injury reports yet; "
                    f"the requested URL redirects to Week {latest_available_week}. No prior-week injury rows were imported; current injury statuses remain UNKNOWN."
                )
            else:
                audit['errors'].append({'source':'nfl_official_weekly_injuries','url':NFL_INJURY_URL,'error':str(e)})

        # Secondary cross-check only; never overwrite official rows.
        try:
            html=get_bytes(SHARP_URL).decode('utf-8','replace')
            secondary_injuries=parse_weekly_injury_page(html,SHARP_URL,'Sharp_Football_Analysis_secondary')
            audit['sources']['sharp_weekly_injuries']={'url':SHARP_URL,'retrieved':True,'rows':len(secondary_injuries),'teams_with_rows':sorted({x['team'] for x in secondary_injuries if x['team']}),'retrieved_at':utcnow()}
        except Exception as e: audit['errors'].append({'source':'sharp_weekly_injuries','url':SHARP_URL,'error':str(e)})

    else:
        audit['sources']['nfl_official_weekly_injuries']={'url':None,'retrieved':False,'status':'NO_CURRENT_WEEKLY_REPORT_EXPECTED','retrieved_at':utcnow()}
        audit['warnings'].append('No active regular/postseason week is scheduled soon; current weekly injury designations are UNKNOWN, not healthy.')

    live_injuries=resolve_injury_team_affiliations(live_injuries,roster_df)

    official_json_path = out/f'nfl_{GAME_TYPE.lower() if GAME_TYPE else "offseason"}_week{WEEK if WEEK is not None else "unknown"}_injuries_{SEASON}_official.json'
    official_csv_path = out/f'nfl_{GAME_TYPE.lower() if GAME_TYPE else "offseason"}_week{WEEK if WEEK is not None else "unknown"}_injuries_{SEASON}_official.csv'
    if live_injuries:
        official_df=pd.DataFrame(live_injuries)
        official_df.to_csv(official_csv_path,index=False)
        official_df.to_json(official_json_path,orient='records',date_format='iso')
    elif schedule_context['weekly_report_expected']:
        # Write an explicit empty current-week file so the UI reports UNKNOWN
        # rather than a missing-file 404. Empty does not mean healthy.
        pd.DataFrame(columns=['player','position','injury','practice_status','game_status','team','source_url','season','week','game_type','team_resolution']).to_csv(official_csv_path,index=False)
        official_json_path.write_text('[]',encoding='utf-8')
    if secondary_injuries:
        pd.DataFrame(secondary_injuries).to_csv(out/f'nfl_{GAME_TYPE.lower() if GAME_TYPE else "offseason"}_week{WEEK if WEEK is not None else "unknown"}_injuries_{SEASON}_secondary.csv',index=False)
    # Source disagreement report is a separate audit artifact.
    if live_injuries and secondary_injuries:
        a=pd.DataFrame(live_injuries); b=pd.DataFrame(secondary_injuries)
        key=lambda d: d.assign(_key=d['team'].fillna('')+'|'+d['player'].map(norm))
        aa=key(a).set_index('_key'); bb=key(b).set_index('_key')
        common=aa.index.intersection(bb.index)
        diffs=[]
        for k in common:
            for field in ['position','injury','practice_status','game_status']:
                av=str(aa.loc[k].get(field,'')); bv=str(bb.loc[k].get(field,''))
                if av!=bv: diffs.append({'team_player_key':k,'field':field,'nfl_official':av,'secondary':bv})
        pd.DataFrame(diffs).to_csv(out/f'injury_source_conflicts_{GAME_TYPE}_{WEEK}_{SEASON}.csv',index=False)
        audit['injury_source_conflicts']=len(diffs)

    official_injury_source=audit.get('sources',{}).get('nfl_official_weekly_injuries',{})
    official_injury_coverage=official_injury_source.get('team_table_coverage',{})
    official_injury_report_imported=official_injury_report_is_imported(live_injuries,official_injury_coverage)
    official_injury_report_not_yet_published=bool(official_injury_source.get('not_yet_published',False))
    injury_launch_gate_pass=bool(
        (official_injury_report_imported and official_injury_coverage.get('all_expected_team_reports_present',False))
        or official_injury_report_not_yet_published
    )
    audit['completed_at']=utcnow()
    audit['hard_status']={
      'roster_imported':bool(roster_df is not None),
      'roster_asset_freshness_confirmed':bool(audit.get('sources',{}).get('nflverse_rosters',{}).get('asset_freshness',{}).get('freshness_confirmed',False)),
      'roster_32_team_coverage':bool(audit.get('sources',{}).get('nflverse_rosters',{}).get('all_32_teams_present',False)),
      'official_current_week_injury_imported':official_injury_report_imported,
      'official_injury_report_not_yet_published':official_injury_report_not_yet_published,
      'official_injury_report_latest_available_week':official_injury_source.get('latest_available_week'),
      'official_injury_report_expected_team_coverage':bool(audit.get('sources',{}).get('nfl_official_weekly_injuries',{}).get('team_table_coverage',{}).get('all_expected_team_reports_present',False)),
      'official_injury_report_32_team_coverage':bool(audit.get('sources',{}).get('nfl_official_weekly_injuries',{}).get('team_table_coverage',{}).get('all_32_team_tables_present',False)),
      'official_injury_report_missing_teams':audit.get('sources',{}).get('nfl_official_weekly_injuries',{}).get('team_table_coverage',{}).get('missing_teams',schedule_context.get('scheduled_teams',sorted(NFL_TEAMS))),
      'official_injury_report_bye_teams':audit.get('sources',{}).get('nfl_official_weekly_injuries',{}).get('team_table_coverage',{}).get('bye_teams',schedule_context.get('bye_teams',[])),
      'official_injury_rows_with_resolved_team':sum(1 for x in live_injuries if x.get('team')),
      'official_injury_rows_team_ambiguous':sum(1 for x in live_injuries if x.get('team_resolution')=='AMBIGUOUS_NAME_MATCH'),
      'secondary_injury_crosscheck_imported':bool(secondary_injuries),
      'all_data_populated':bool(
          roster_df is not None
          and audit.get('sources',{}).get('nflverse_rosters',{}).get('asset_freshness',{}).get('freshness_confirmed',False)
          and set(roster_df.get('team',pd.Series(dtype=str)).dropna().astype(str).str.upper()) == set(NFL_TEAMS)
          and (
              official_injury_report_imported
              and official_injury_coverage.get('all_expected_team_reports_present',False)
              if schedule_context['weekly_report_expected'] else True
          )
      ),
      'weekly_report_expected':bool(schedule_context['weekly_report_expected']),
      'refresh_acceptable_for_open':bool(
          roster_df is not None
          and audit.get('sources',{}).get('nflverse_rosters',{}).get('asset_freshness',{}).get('freshness_confirmed',False)
          and set(roster_df.get('team',pd.Series(dtype=str)).dropna().astype(str).str.upper()) == set(NFL_TEAMS)
          and (
              injury_launch_gate_pass
              if schedule_context['weekly_report_expected'] else True
          )
      )
    }
    audit['warnings'] += [
      'Madden ratings roster snapshots remain separate from real-world NFL roster membership.',
      'Missing injury rows mean UNKNOWN, not healthy.',
      'nflverse injury archive is a historical/secondary feed unless date_modified confirms freshness for the resolved current date and week.',
      'NFL.com weekly report is primary for practice participation and game designation; Sharp is secondary cross-check only.',
      'RotoWire depth charts are a depth-chart/status cross-check, not the authoritative roster membership source.',
      'A source fetch failure is recorded; no synthetic player rows are created.'
    ]
    (out/'live_data_pull_audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
    print(json.dumps({'output_dir':str(out),'hard_status':audit['hard_status'],'sources':audit['sources'],'errors':audit['errors']},indent=2))
    return 0 if audit['hard_status']['refresh_acceptable_for_open'] else 2

if __name__=='__main__': raise SystemExit(main())
