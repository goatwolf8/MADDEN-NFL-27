"""Reconstruction add-on adapter for the Madden NFL 27 Spider Web Engine.

Additive only: this module normalizes externally supplied player records and
reports provenance/conflicts. It does NOT own a player database, Team OVR
formulas, or radar axis definitions -- the existing Spider Web Engine does.
Corrections vs the uploaded reconstruction utility:
  * season is 2026 (not 2027); source + snapshot must be explicit
    (no Week 12 / generic-current default is ever assumed);
  * blank/unrecognized team -> team=None, team_status="UNKNOWN"
    (never inferred free agent; FA only when the source states it);
  * missing ratings stay None (NULL), never 0;
  * a radar axis is reported only when every required attribute is present;
  * records from different sources/snapshots are never merged; conflicts
    are reported with both values traceable to their source.
"""
from __future__ import annotations
import csv, io, json, re
from collections import Counter, defaultdict

SEASON = 2026
TARGET_SNAPSHOT = "week_15_2026_12_24"  # current target; still must be passed explicitly
TEAMS = {  # 32-team architecture (abbreviation -> name)
 "ARI":"Arizona Cardinals","ATL":"Atlanta Falcons","BAL":"Baltimore Ravens",
 "BUF":"Buffalo Bills","CAR":"Carolina Panthers","CHI":"Chicago Bears",
 "CIN":"Cincinnati Bengals","CLE":"Cleveland Browns","DAL":"Dallas Cowboys",
 "DEN":"Denver Broncos","DET":"Detroit Lions","GB":"Green Bay Packers",
 "HOU":"Houston Texans","IND":"Indianapolis Colts","JAX":"Jacksonville Jaguars",
 "KC":"Kansas City Chiefs","LV":"Las Vegas Raiders","LAC":"Los Angeles Chargers",
 "LAR":"Los Angeles Rams","MIA":"Miami Dolphins","MIN":"Minnesota Vikings",
 "NE":"New England Patriots","NO":"New Orleans Saints","NYG":"New York Giants",
 "NYJ":"New York Jets","PHI":"Philadelphia Eagles","PIT":"Pittsburgh Steelers",
 "SF":"San Francisco 49ers","SEA":"Seattle Seahawks","TB":"Tampa Bay Buccaneers",
 "TEN":"Tennessee Titans","WAS":"Washington Commanders"}
_TEAM_ALIASES = {v.lower(): k for k, v in TEAMS.items()}
_TEAM_ALIASES.update({k.lower(): k for k in TEAMS})
_TEAM_ALIASES.update({"green bay":"GB","kansas city":"KC","las vegas":"LV",
 "la chargers":"LAC","la rams":"LAR","new england":"NE","new orleans":"NO",
 "ny giants":"NYG","ny jets":"NYJ","san francisco":"SF","tampa bay":"TB",
 "washington":"WAS","jacksonville":"JAX","arizona":"ARI"})
ATTRIBUTE_ALIASES = {"spd":"speed_rating","acc":"acceleration_rating",
 "agi":"agility_rating","str":"strength_rating","awr":"awareness_rating",
 "ovr":"overall_rating","inj":"injury_rating","kr":"kick_return_rating",
 "ls":"long_snap_rating","kp":"kick_power_rating","ka":"kick_accuracy_rating",
 "cth":"catching_rating","car":"carrying_rating","thp":"throw_power_rating",
 "tac":"tackle_rating","jmp":"jumping_rating","sta":"stamina_rating",
 "tgh":"toughness_rating"}
# Default six-axis shape only; engine axis definitions remain authoritative
# and can be passed in. An axis with any missing attribute is invalid.
DEFAULT_RADAR_AXES = {
 "speed":["speed_rating","acceleration_rating","agility_rating"],
 "strength":["strength_rating","toughness_rating"],
 "awareness":["awareness_rating"],
 "durability":["injury_rating","stamina_rating"],
 "hands":["catching_rating","carrying_rating"],
 "special_teams":["kick_power_rating","kick_accuracy_rating","kick_return_rating","long_snap_rating"]}

def _norm_name(n): return re.sub(r"[^a-z0-9 ]","",str(n or "").lower()).strip()
def resolve_team(raw):
    """Return (abbr|None, status). FA only if source explicitly says so."""
    s = str(raw or "").strip().lower()
    if s in ("fa","free agent","free_agent"): return None, "FREE_AGENT_SOURCE_STATED"
    if s in _TEAM_ALIASES: return _TEAM_ALIASES[s], "ASSIGNED"
    return None, "UNKNOWN"  # blank/unrecognized: never inferred FA

def normalize_record(row, *, source, snapshot, season=SEASON):
    if not source or not snapshot:
        raise ValueError("source and snapshot must be explicit; no default iteration")
    if int(season) != SEASON:
        raise ValueError(f"season must be {SEASON}, got {season}")
    attrs = {}
    for k, v in row.items():
        key = ATTRIBUTE_ALIASES.get(str(k).strip().lower(), str(k).strip().lower())
        if key.endswith("_rating"):
            attrs[key] = None if v in (None,"","NULL","null") else float(v)
    team, status = resolve_team(row.get("team") or row.get("team_abbr"))
    pid = row.get("player_id") or row.get("id")
    name, pos = str(row.get("name") or row.get("player") or "").strip(), str(row.get("position") or "").strip().upper()
    identity = f"{source}:{pid}" if pid else f"{source}:{_norm_name(name)}|{pos}"
    return {"player_id": pid, "name": name, "position": pos, "team": team,
            "team_status": status, "attributes": attrs, "source": source,
            "snapshot": snapshot, "season": SEASON, "identity_key": identity}

def _check_meta(source, snapshot, season):
    if not source or not snapshot: raise ValueError("source and snapshot must be explicit; no default iteration")
    if int(season) != SEASON: raise ValueError(f"season must be {SEASON}, got {season}")
def ingest_csv_text(text, *, source, snapshot, season=SEASON):
    _check_meta(source, snapshot, season)
    return [normalize_record(r, source=source, snapshot=snapshot, season=season)
            for r in csv.DictReader(io.StringIO(text))]
def ingest_json_text(text, *, source, snapshot, season=SEASON):
    _check_meta(source, snapshot, season)
    data = json.loads(text)
    rows = data if isinstance(data, list) else data.get("players", [])
    return [normalize_record(r, source=source, snapshot=snapshot, season=season) for r in rows]

def radar_profile(record, axes=None):
    """Axis value only if ALL required attributes present; else None+missing."""
    out = {}
    for axis, req in (axes or DEFAULT_RADAR_AXES).items():
        vals = [record["attributes"].get(a) for a in req]
        missing = [a for a, v in zip(req, vals) if v is None]
        out[axis] = {"value": (sum(vals)/len(vals) if not missing else None),
                     "complete": not missing, "missing": missing}
    return out

def validate(records):
    keys = Counter(r["identity_key"] for r in records)
    teams = Counter(r["team"] for r in records if r["team"])
    return {"records": len(records),
      "sources": sorted({r["source"] for r in records}),
      "snapshots": sorted({r["snapshot"] for r in records}),
      "team_counts": {t: teams.get(t, 0) for t in TEAMS},
      "teams_present": sum(1 for t in TEAMS if teams.get(t)),
      "unknown_team": sum(1 for r in records if r["team_status"]=="UNKNOWN"),
      "source_stated_free_agents": sum(1 for r in records if r["team_status"]=="FREE_AGENT_SOURCE_STATED"),
      "duplicates": sorted(k for k, c in keys.items() if c > 1),
      "missing_attribute_records": sum(1 for r in records if any(v is None for v in r["attributes"].values()))}

def conflicts(records):
    """Same player (name+position) across sources/snapshots: report, never merge."""
    groups = defaultdict(list)
    for r in records: groups[(_norm_name(r["name"]), r["position"])].append(r)
    out = []
    for key, rs in groups.items():
        if len({(r["source"], r["snapshot"]) for r in rs}) < 2: continue
        attrs = sorted({a for r in rs for a in r["attributes"]})
        diffs = {a: {f'{r["source"]}/{r["snapshot"]}': r["attributes"].get(a) for r in rs}
                 for a in attrs if len({r["attributes"].get(a) for r in rs}) > 1}
        if diffs: out.append({"player": key[0], "position": key[1], "differences": diffs})
    return out

def team_ovr_ready(unit_ratings, required_units=11):
    """Completeness gate only; engine owns the 0-100 Team OVR formula."""
    present = [u for u in unit_ratings if u is not None]
    return {"ready": len(present) == required_units,
            "units_present": len(present), "units_required": required_units}
