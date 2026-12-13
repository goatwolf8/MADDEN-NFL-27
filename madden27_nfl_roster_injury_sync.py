#!/usr/bin/env python3
"""Madden NFL 27 companion sync: current NFL rosters + official injury status.

This module deliberately keeps three layers separate:
  1) Madden 27 ratings roster snapshots (EA iteration/week)
  2) Current real-world NFL roster membership (active / practice squad / reserve)
  3) Current NFL weekly injury report (practice participation + game designation)

It never rewrites a Madden player's Madden team or rating using an NFL roster feed.
It never treats a missing injury row as healthy, and never converts unknown status to active.

Install: pip install requests beautifulsoup4 pandas lxml
Run:     python madden27_nfl_roster_injury_sync.py --outdir madden27_status
"""
from __future__ import annotations
import argparse, json, re, sys, time
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
from typing import Any
import requests
import pandas as pd
from bs4 import BeautifulSoup
from madden27_live_data_pull import resolve_schedule_context

SEASON = None
WEEK = None
GAME_TYPE = None
NFL_INJURY_URL = None
ATOZ_HUB = "https://atozsports.com/nfl-roster-builder/"
TEAMS = [
 ("ARI","cardinals","Arizona Cardinals"),("ATL","falcons","Atlanta Falcons"),
 ("BAL","ravens","Baltimore Ravens"),("BUF","bills","Buffalo Bills"),
 ("CAR","panthers","Carolina Panthers"),("CHI","bears","Chicago Bears"),
 ("CIN","bengals","Cincinnati Bengals"),("CLE","browns","Cleveland Browns"),
 ("DAL","cowboys","Dallas Cowboys"),("DEN","broncos","Denver Broncos"),
 ("DET","lions","Detroit Lions"),("GB","packers","Green Bay Packers"),
 ("HOU","texans","Houston Texans"),("IND","colts","Indianapolis Colts"),
 ("JAX","jaguars","Jacksonville Jaguars"),("KC","chiefs","Kansas City Chiefs"),
 ("LV","raiders","Las Vegas Raiders"),("LAC","chargers","Los Angeles Chargers"),
 ("LAR","rams","Los Angeles Rams"),("MIA","dolphins","Miami Dolphins"),
 ("MIN","vikings","Minnesota Vikings"),("NE","patriots","New England Patriots"),
 ("NO","saints","New Orleans Saints"),("NYG","giants","New York Giants"),
 ("NYJ","jets","New York Jets"),("PHI","eagles","Philadelphia Eagles"),
 ("PIT","steelers","Pittsburgh Steelers"),("SF","49ers","San Francisco 49ers"),
 ("SEA","seahawks","Seattle Seahawks"),("TB","buccaneers","Tampa Bay Buccaneers"),
 ("TEN","titans","Tennessee Titans"),("WAS","commanders","Washington Commanders"),
]
HEADERS={"User-Agent":"Mozilla/5.0 (compatible; Madden27RosterInjurySync/1.0)","Accept":"text/html,application/xhtml+xml"}

def now(): return datetime.now(timezone.utc).isoformat()
def norm(s: Any) -> str:
    return re.sub(r"\s+"," ",re.sub(r"[^a-z0-9 ]","",str(s or "").lower())).strip()
def get(url, timeout=35):
    r=requests.get(url,headers=HEADERS,timeout=timeout); r.raise_for_status(); return r.text

def tables(html):
    try: return pd.read_html(StringIO(html))
    except ValueError: return []

def parse_roster(code, slug, team_name, html):
    found=[]; soup=BeautifulSoup(html,"html.parser"); page_text=soup.get_text("\n",strip=True)
    for tab in tables(html):
        cols={str(c).strip().lower():c for c in tab.columns}
        if "player" in cols and "pos" in cols:
            for _,r in tab.iterrows():
                player=str(r.get(cols["player"],"")).strip()
                if not player or player.lower()=="nan": continue
                found.append({"team":code,"team_name":team_name,"player":player,
                  "position":str(r.get(cols["pos"],"")).strip(),
                  "age":r.get(cols.get("age"),None) if "age" in cols else None,
                  "college":str(r.get(cols.get("college"),"")) if "college" in cols else "",
                  "acquired":str(r.get(cols.get("how acquired"),"")) if "how acquired" in cols else "",
                  "roster_status":"active","source_url":f"https://atozsports.com/nfl-roster-builder/teams/{slug}/roster/"})
    # AtoZ publishes practice-squad and reserve membership in its FAQ text.
    # Parse explicit FAQ labels only; if not found, leave these categories absent.
    for label,status in [("Who is on the ","practice_squad"),("Which ","reserve")]:
        for p in soup.find_all(["p","div","li"]):
            txt=p.get_text(" ",strip=True)
            low=txt.lower()
            if status=="practice_squad" and "practice squad" in low and "," in txt:
                names=txt.split("?",1)[-1]
                for name in re.split(r",\s*|\s+and\s+",names):
                    name=name.strip(" .")
                    if len(name)>3 and name.lower() not in {"practice squad","who is on the"}:
                        found.append({"team":code,"team_name":team_name,"player":name,"position":"","age":None,"college":"","acquired":"","roster_status":"practice_squad","source_url":f"https://atozsports.com/nfl-roster-builder/teams/{slug}/roster/"})
                break
            if status=="reserve" and ("injured reserve" in low or "reserve lists" in low) and "," in txt:
                names=txt.split("?",1)[-1]
                for name in re.split(r",\s*|\s+and\s+",names):
                    name=name.strip(" .")
                    if len(name)>3:
                        found.append({"team":code,"team_name":team_name,"player":name,"position":"","age":None,"college":"","acquired":"","roster_status":"reserve_unclassified","source_url":f"https://atozsports.com/nfl-roster-builder/teams/{slug}/roster/"})
                break
    return found, page_text

def parse_injuries_from_tables(code, team_name, url, html):
    rows=[]
    for tab in tables(html):
        cols={str(c).strip().lower():c for c in tab.columns}
        player_col=next((cols[k] for k in cols if "player" in k),None)
        if not player_col: continue
        for _,r in tab.iterrows():
            player=str(r.get(player_col,"")).strip()
            if not player or player.lower()=="nan": continue
            def pick(keys):
                c=next((cols[k] for k in cols if any(x in k for x in keys)),None)
                return str(r.get(c,"")) if c is not None else ""
            rows.append({"team":code,"team_name":team_name,"player":player,
              "position":pick(["pos","position"]),"injury":pick(["injury"]),
              "practice_status":pick(["practice"]),"game_status":pick(["game status","status"]),
              "week":WEEK,"season":SEASON,"source_url":url})
    return rows

def main():
    global SEASON, WEEK, GAME_TYPE, NFL_INJURY_URL
    ap=argparse.ArgumentParser()
    ap.add_argument('--outdir',default='madden27_status')
    ap.add_argument('--delay',type=float,default=0.35)
    args=ap.parse_args()
    out=Path(args.outdir); out.mkdir(parents=True,exist_ok=True)
    try:
        schedule_context=resolve_schedule_context()
        SEASON=int(schedule_context['season'])
        WEEK=schedule_context['week']
        GAME_TYPE=schedule_context['game_type']
        weekly_report_expected=bool(schedule_context['weekly_report_expected'])
        NFL_INJURY_URL=(f"https://www.nfl.com/injuries/league/{SEASON}/{GAME_TYPE}{WEEK}" if weekly_report_expected else None)
    except Exception as e:
        audit={"generated_at":now(),"schedule_context_status":"FAILED","errors":[{"kind":"schedule_resolution","error":str(e)}]}
        (out/'sync_audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
        print(json.dumps(audit,indent=2))
        return 2

    roster=[]; injuries=[]; team_audit=[]; errors=[]
    for i,(code,slug,name) in enumerate(TEAMS):
        ru=f"https://atozsports.com/nfl-roster-builder/teams/{slug}/roster/"
        try:
            html=get(ru); recs,txt=parse_roster(code,slug,name,html); roster.extend(recs)
            active=sum(x['roster_status']=='active' for x in recs)
            ps=sum(x['roster_status']=='practice_squad' for x in recs)
            reserve=sum(x['roster_status']=='reserve_unclassified' for x in recs)
            team_audit.append({"team":code,"team_name":name,"roster_url":ru,"roster_page_retrieved":True,"active_rows_parsed":active,"practice_squad_names_parsed":ps,"reserve_names_parsed":reserve,"retrieved_at":now()})
        except Exception as e:
            errors.append({"team":code,"kind":"roster","url":ru,"error":str(e)})
            team_audit.append({"team":code,"team_name":name,"roster_url":ru,"roster_page_retrieved":False,"error":str(e)})
        if i<len(TEAMS)-1: time.sleep(args.delay)

    official_ok=False; official_count=0
    if weekly_report_expected:
        try:
            oh=get(NFL_INJURY_URL)
            for tab in tables(oh):
                cols={str(c).strip().lower():c for c in tab.columns}
                pc=next((cols[k] for k in cols if 'player' in k),None)
                if not pc: continue
                for _,r in tab.iterrows():
                    player=str(r.get(pc,'')).strip()
                    if not player or player.lower()=='nan': continue
                    def pick(keys):
                        c=next((cols[k] for k in cols if any(x in k for x in keys)),None)
                        return str(r.get(c,'')) if c is not None else ''
                    injuries.append({"team":"","team_name":"","player":player,"position":pick(['position','pos']),"injury":pick(['injur']),"practice_status":pick(['practice']),"game_status":pick(['game status']),"week":WEEK,"season":SEASON,"source_url":NFL_INJURY_URL,"source_authority":"NFL_OFFICIAL"})
                    official_count+=1
            official_ok=official_count>0
            if not official_ok: errors.append({"kind":"official_nfl_injury_report","url":NFL_INJURY_URL,"error":"No parseable official injury rows returned."})
        except Exception as e:
            errors.append({"kind":"official_nfl_injury_report","url":NFL_INJURY_URL,"error":str(e)})

    roster_team_by_name={}
    for rec in roster:
        k=norm(rec.get('player'))
        if k: roster_team_by_name.setdefault(k,set()).add((rec.get('team'),rec.get('team_name')))
    for rec in injuries:
        matches=roster_team_by_name.get(norm(rec.get('player')),set())
        if len(matches)==1: rec['team'],rec['team_name']=next(iter(matches))
        elif len(matches)>1: rec['team_resolution']='AMBIGUOUS_NAME_MATCH'
        else: rec['team_resolution']='UNMATCHED_TO_CURRENT_ROSTER'

    rdf=pd.DataFrame(roster).drop_duplicates(subset=['team','player','roster_status']) if roster else pd.DataFrame()
    idf=pd.DataFrame(injuries).drop_duplicates(subset=['team','player','week','season','source_url']) if injuries else pd.DataFrame()
    if not rdf.empty: rdf.to_csv(out/f'current_nfl_rosters_{SEASON}.csv',index=False)
    if not idf.empty:
        injury_label=f"{GAME_TYPE.lower()}_week{WEEK}" if weekly_report_expected else "offseason"
        idf.to_csv(out/f'nfl_{injury_label}_injuries_{SEASON}.csv',index=False)

    audit={"season":SEASON,"week":WEEK,"game_type":GAME_TYPE,"schedule_context":schedule_context,
      "generated_at":now(),"roster_source":"A to Z Sports current team roster pages (active roster, practice squad and reserve FAQ lists)",
      "roster_hub":ATOZ_HUB,"injury_primary_source":"NFL.com official weekly injury report" if weekly_report_expected else None,
      "injury_url":NFL_INJURY_URL,"weekly_report_expected":weekly_report_expected,"team_count_expected":32,
      "team_roster_pages_retrieved":sum(bool(x.get('roster_page_retrieved')) for x in team_audit),
      "roster_pages_complete":sum(bool(x.get('roster_page_retrieved')) for x in team_audit)==32,
      "teams":team_audit,"roster_rows_parsed":len(rdf),
      "roster_team_coverage":sorted(rdf.team.unique().tolist()) if not rdf.empty else [],
      "injury_rows_parsed":len(idf),"official_injury_report_retrieved":official_ok,
      "official_injury_rows_parsed":official_count,
      "injury_team_resolution_coverage":sorted([x for x in idf.team.dropna().unique().tolist() if x]) if not idf.empty and 'team' in idf else [],
      "errors":errors,"warnings":[
        "Do not treat missing injury rows as healthy.",
        "Weekly injury designations are UNKNOWN when no current weekly report is expected or the official report cannot be parsed.",
        "A to Z roster pages are separate from Madden ratings snapshots.",
        "Reserve names without a precise reserve designation are classified reserve_unclassified.",
        "Unmatched official injury rows remain team-unknown until independently reconciled.",
        "Verify source update timestamps before each game use."
      ]}
    (out/'sync_audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
    print(json.dumps({k:audit[k] for k in ['season','week','game_type','team_roster_pages_retrieved','roster_rows_parsed','injury_rows_parsed','official_injury_report_retrieved','official_injury_rows_parsed','errors']},indent=2))
    return 0 if audit['team_roster_pages_retrieved']==32 and (official_ok if weekly_report_expected else True) else 2

if __name__=='__main__': raise SystemExit(main())
