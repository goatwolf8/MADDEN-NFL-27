#!/usr/bin/env python3
"""
MADDEN NFL 27 — 32-TEAM SPIDER WEB ENGINE
Version: 1.0.0

Purpose
-------
Build a provenance-aware Madden player database from structured exports or
public HTML tables supplied by these sources:

  1. EA official Madden 27 base roster (canonical roster/ratings authority)
  2. League Station
  3. Madden 27 Ratings (maddenratings.com)
  4. MUT.GG (kept in a separate MUT-card table; NEVER merged into Play Now)
  5. Madden Prodigy (attempted only if it exposes a structured table/export)

Important:
- This program does NOT invent API endpoints or pretend a page was extracted.
- A source is accepted only if it yields structured player records.
- Missing ratings remain NULL. They are never converted to zero.
- Different Madden iterations / roster snapshots are kept separate.
- Conflicting values are recorded in source_conflicts.
- Radar scores are derived summaries; original ratings remain untouched.
- The expected 3,111-player count is a validation target, not a fabricated
  completion guarantee. The report states the actual count and shortfall.

Install:
    python -m pip install requests pandas numpy matplotlib beautifulsoup4 lxml

Run with URLs (HTML tables) and/or downloaded CSV/JSON files:
    python madden27_reconstruction.py \
      --source ea_base=https://www.ea.com/games/madden-nfl/ratings?iteration=1-base \
      --source league_station=https://www.leaguestation.com/madden/ratings \
      --source madden_ratings=https://www.maddenratings.com/ \
      --source madden_prodigy=https://www.maddenprodigy.com/madden-27-player-ratings/ \
      --source mut_gg=https://www.mut.gg/players/ \
      --outdir madden27_output

You can also use:
    --source ea_base=ea_base.csv
    --source league_station=league_station.json

If a site blocks automated access or renders its data only in JavaScript,
download its permitted CSV/JSON export and pass that file as the source.
Do not bypass logins, paywalls, CAPTCHAs, or site restrictions.

Source note:
The current EA page can show different counts for different iterations.
Use iteration=1-base for the base roster when that is the intended target.
Weekly/current snapshots are distinct datasets and must not overwrite it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import re
import sqlite3
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import urlparse, parse_qsl, urlencode

import numpy as np
import pandas as pd
import requests
from bs4 import BeautifulSoup

try:
    import matplotlib.pyplot as plt
except Exception:
    plt = None


LOG = logging.getLogger("madden27_reconstruction")
EXPECTED_BASE_ROSTER = 3111
SEASON_DEFAULT = 2026
ITERATION_DEFAULT = "base"
SOURCE_ITERATION_DEFAULTS = {
    "ea_base": "base",
    "league_station": "current_unverified",
    "madden_ratings": "current_unverified",
    "madden_prodigy": "current_unverified",
    "mut_gg": "mut_current",
}

# Canonical 54-rating schema supplied in the original specification.
ATTRIBUTES: List[str] = [
    # Athleticism / core (10)
    "speed_rating", "accel_rating", "agility_rating",
    "change_of_direction_rating", "strength_rating", "jumping_rating",
    "stamina_rating", "injury_rating", "toughness_rating", "awareness_rating",
    # Passing (8)
    "throw_power_rating", "throw_acc_short_rating", "throw_acc_mid_rating",
    "throw_acc_deep_rating", "throw_on_run_rating",
    "throw_under_pressure_rating", "play_action_rating", "break_sack_rating",
    # Rushing / ball carrier (8)
    "carrying_rating", "truck_rating", "stiff_arm_rating", "spin_move_rating",
    "juke_move_rating", "break_tackle_rating", "bcv_rating",
    "kick_return_rating",
    # Receiving (7)
    "catching_rating", "catch_in_traffic_rating", "spec_catch_rating",
    "short_route_running_rating", "med_route_running_rating",
    "deep_route_running_rating", "release_rating",
    # Blocking (8)
    "run_block_rating", "run_block_power_rating", "run_block_finesse_rating",
    "pass_block_rating", "pass_block_power_rating", "pass_block_finesse_rating",
    "lead_block_rating", "impact_blocking_rating",
    # Defense (11)
    "tackle_rating", "hit_power_rating", "power_moves_rating",
    "finesse_moves_rating", "block_shedding_rating", "pursuit_rating",
    "play_recognition_rating", "man_cover_rating", "zone_cover_rating",
    "press_rating", "long_snap_rating",
    # Special teams (2)
    "kick_power_rating", "kick_accuracy_rating",
]
assert len(ATTRIBUTES) == 54, f"Canonical attribute list is {len(ATTRIBUTES)}, not 54."

METADATA = [
    "player_id", "season", "iteration", "first_name", "last_name",
    "full_name", "position", "team_name", "team_short", "is_free_agent",
    "age", "height_inches", "weight_lbs", "college", "years_pro",
    "jersey_num", "birth_day", "birth_month", "birth_year", "handedness",
    "overall", "archetype", "running_style",
]
ABILITY_FIELDS = ["x_factor"] + [f"ability_{i}" for i in range(1, 7)]
CANONICAL_COLUMN_NAMES = set(METADATA + ABILITY_FIELDS + ATTRIBUTES + [
    "player_key", "position_group", "season", "iteration", "canonical_source",
    "canonical_source_uri", "retrieved_at", "source_reported_player_count",
])

# Aliases cover common long names, EA abbreviations, and site abbreviations.
ALIASES: Dict[str, str] = {
    "id": "player_id", "playerid": "player_id", "primarykey": "player_id",
    "firstname": "first_name", "lastname": "last_name",
    "fullname": "full_name", "player": "full_name", "name": "full_name",
    "pos": "position", "position_name": "position",
    "team": "team_short", "team_abbreviation": "team_short",
    "teamabbr": "team_short", "teamshort": "team_short",
    "team_label": "team_name", "club": "team_name",
    "ovr": "overall", "overall_rating": "overall", "overallrating": "overall",
    "spd": "speed_rating", "speed": "speed_rating",
    "acc": "accel_rating", "acceleration": "accel_rating",
    "agi": "agility_rating", "agility": "agility_rating",
    "cod": "change_of_direction_rating", "changeofdirection": "change_of_direction_rating",
    "str": "strength_rating", "strength": "strength_rating",
    "jmp": "jumping_rating", "jump": "jumping_rating",
    "sta": "stamina_rating", "stamina": "stamina_rating",
    "inj": "injury_rating", "injury": "injury_rating",
    "tgh": "toughness_rating", "toughness": "toughness_rating",
    "awr": "awareness_rating", "awareness": "awareness_rating",
    "thp": "throw_power_rating", "throwpower": "throw_power_rating",
    "tas": "throw_acc_short_rating", "sac": "throw_acc_short_rating",
    "tam": "throw_acc_mid_rating", "mac": "throw_acc_mid_rating",
    "tad": "throw_acc_deep_rating", "dac": "throw_acc_deep_rating",
    "tor": "throw_on_run_rating", "run": "throw_on_run_rating",
    "tup": "throw_under_pressure_rating",
    "pla": "play_action_rating", "pac": "play_action_rating",
    "bsk": "break_sack_rating",
    "car": "carrying_rating", "trucking": "truck_rating", "trk": "truck_rating",
    "sfa": "stiff_arm_rating", "spm": "spin_move_rating",
    "jkm": "juke_move_rating", "btk": "break_tackle_rating",
    "bcv": "bcv_rating", "ret": "kick_return_rating",
    "cth": "catching_rating", "catch": "catching_rating",
    "cit": "catch_in_traffic_rating", "spc": "spec_catch_rating",
    "srr": "short_route_running_rating", "mrr": "med_route_running_rating",
    "drr": "deep_route_running_rating", "rel": "release_rating",
    "rbk": "run_block_rating", "runblocking": "run_block_rating",
    "rbp": "run_block_power_rating", "rbf": "run_block_finesse_rating",
    "pbk": "pass_block_rating", "pbf": "pass_block_finesse_rating",
    "pbp": "pass_block_power_rating", "lbk": "lead_block_rating",
    "ibl": "impact_blocking_rating", "imp": "impact_blocking_rating", "impactblocking": "impact_blocking_rating",
    "tkl": "tackle_rating", "tak": "tackle_rating", "tackle": "tackle_rating",
    "pow": "hit_power_rating", "htp": "hit_power_rating",
    "pmv": "power_moves_rating", "fmv": "finesse_moves_rating",
    "bsh": "block_shedding_rating", "pur": "pursuit_rating",
    "prk": "play_recognition_rating", "prc": "play_recognition_rating",
    "man": "man_cover_rating", "mcv": "man_cover_rating",
    "zon": "zone_cover_rating", "zcv": "zone_cover_rating",
    "prs": "press_rating", "kpow": "kick_power_rating",
    "kpw": "kick_power_rating", "kac": "kick_accuracy_rating",
    "ls": "long_snap_rating",
    "xfactor": "x_factor", "x_factor_name": "x_factor",
    "height": "height_inches", "weight": "weight_lbs",
    "yearspro": "years_pro", "jerseynum": "jersey_num",
    "isfreeagent": "is_free_agent",
    # Public third-party Madden 27 CSV mirror header variants.
    "block_shed_rating": "block_shedding_rating",
    "carry_rating": "carrying_rating",
    "catch_rating": "catching_rating",
    "cit_rating": "catch_in_traffic_rating",
    "impact_block_rating": "impact_blocking_rating",
    "jump_rating": "jumping_rating",
    "kick_acc_rating": "kick_accuracy_rating",
    "kick_ret_rating": "kick_return_rating",
    "play_rec_rating": "play_recognition_rating",
    "route_run_deep_rating": "deep_route_running_rating",
    "route_run_med_rating": "med_route_running_rating",
    "route_run_short_rating": "short_route_running_rating",
    "tough_rating": "toughness_rating",
}

POSITION_GROUP_MAP = {
    "QB": "QB", "HB": "RB", "FB": "RB", "RB": "RB",
    "WR": "WR", "TE": "TE",
    "LT": "OL", "LG": "OL", "C": "OL", "RG": "OL", "RT": "OL", "OL": "OL",
    "LE": "DL", "RE": "DL", "DT": "DL", "NT": "DL", "DL": "DL",
    "LEDG": "EDGE", "REDG": "EDGE", "EDGE": "EDGE",
    "LB": "LB", "LOLB": "LB", "MLB": "LB", "OLB": "LB", "LILB": "LB", "RILB": "LB",
    "MIKE": "LB", "SAM": "LB", "WILL": "LB", "ROLB": "LB",
    "CB": "CB", "FS": "S", "SS": "S", "S": "S",
    "K": "ST", "P": "ST", "LS": "ST",
}

# Six position-specific radar axes per unit. Every component attribute must be
# present for an axis to be scored; missing values are never treated as zero or dropped.
RADAR_AXES: Dict[str, Dict[str, List[str]]] = {
    "QB": {
        "Arm_Power": ["throw_power_rating", "throw_acc_deep_rating"],
        "Short_Mid_Acc": ["throw_acc_short_rating", "throw_acc_mid_rating"],
        "Pocket_Poise": ["throw_under_pressure_rating", "break_sack_rating", "awareness_rating"],
        "Off_Platform_PA": ["throw_on_run_rating", "play_action_rating"],
        "Athleticism": ["speed_rating", "accel_rating", "agility_rating", "change_of_direction_rating"],
        "Ball_Security_Durability": ["carrying_rating", "toughness_rating", "injury_rating"],
    },
    "RB": {
        "Speed_Burst": ["speed_rating", "accel_rating"],
        "Elusiveness": ["agility_rating", "change_of_direction_rating", "juke_move_rating", "spin_move_rating"],
        "Power_Contact": ["truck_rating", "stiff_arm_rating", "break_tackle_rating", "strength_rating"],
        "Vision_Security": ["bcv_rating", "awareness_rating", "carrying_rating"],
        "Receiving_Threat": ["catching_rating", "short_route_running_rating", "catch_in_traffic_rating"],
        "Pass_Protection": ["pass_block_rating", "lead_block_rating", "impact_blocking_rating"],
    },
    "WR": {
        "Speed_Burst": ["speed_rating", "accel_rating"],
        "Route_Craft": ["short_route_running_rating", "med_route_running_rating", "deep_route_running_rating"],
        "Release_Agility": ["release_rating", "agility_rating", "change_of_direction_rating"],
        "Hands_Traffic": ["catching_rating", "catch_in_traffic_rating"],
        "Contested_Catch": ["spec_catch_rating", "jumping_rating"],
        "YAC": ["break_tackle_rating", "carrying_rating", "juke_move_rating"],
    },
    "TE": {
        "Receiving": ["catching_rating", "catch_in_traffic_rating", "spec_catch_rating"],
        "Route_Craft": ["short_route_running_rating", "med_route_running_rating", "deep_route_running_rating"],
        "Release_Athleticism": ["release_rating", "speed_rating", "agility_rating"],
        "Contested_Catch": ["jumping_rating", "strength_rating"],
        "Run_Block": ["run_block_rating", "run_block_power_rating", "run_block_finesse_rating"],
        "Pass_Block": ["pass_block_rating", "pass_block_power_rating", "pass_block_finesse_rating"],
    },
    "OL": {
        "Pass_Anchor": ["pass_block_rating", "pass_block_power_rating"],
        "Pass_Mirror": ["pass_block_finesse_rating", "agility_rating", "accel_rating"],
        "Run_Drive": ["run_block_rating", "run_block_power_rating", "strength_rating"],
        "Zone_Reach": ["run_block_finesse_rating", "lead_block_rating"],
        "Impact_Finish": ["impact_blocking_rating"],
        "IQ_Durability": ["awareness_rating", "stamina_rating", "toughness_rating"],
    },
    "DL": {
        "Power_Bull": ["power_moves_rating", "strength_rating"],
        "Finesse_Rush": ["finesse_moves_rating", "agility_rating"],
        "Run_Anchor": ["block_shedding_rating", "tackle_rating"],
        "Pursuit_Motor": ["pursuit_rating", "stamina_rating", "hit_power_rating"],
        "Instincts": ["play_recognition_rating", "awareness_rating"],
        "Athleticism": ["speed_rating", "accel_rating"],
    },
    "EDGE": {
        "Get_Off": ["speed_rating", "accel_rating", "agility_rating"],
        "Power_Rush": ["power_moves_rating", "strength_rating"],
        "Finesse_Bend": ["finesse_moves_rating", "change_of_direction_rating"],
        "Run_Defense": ["block_shedding_rating", "tackle_rating"],
        "Pursuit": ["pursuit_rating", "stamina_rating", "hit_power_rating"],
        "Recognition": ["play_recognition_rating", "awareness_rating"],
    },
    "LB": {
        "Range_Speed": ["speed_rating", "accel_rating", "pursuit_rating"],
        "Tackling_Hit": ["tackle_rating", "hit_power_rating", "strength_rating"],
        "Block_Shed": ["block_shedding_rating"],
        "Zone_IQ": ["zone_cover_rating", "play_recognition_rating", "awareness_rating"],
        "Man_Matchup": ["man_cover_rating", "agility_rating", "change_of_direction_rating"],
        "Ball_Skills": ["catching_rating", "jumping_rating"],
    },
    "CB": {
        "Top_Speed_Burst": ["speed_rating", "accel_rating"],
        "Man_Mirror": ["man_cover_rating", "agility_rating", "change_of_direction_rating"],
        "Zone_Instincts": ["zone_cover_rating", "play_recognition_rating", "awareness_rating"],
        "Press_Physical": ["press_rating", "strength_rating"],
        "Ball_Hawking": ["catching_rating", "jumping_rating", "spec_catch_rating"],
        "Run_Support": ["tackle_rating", "hit_power_rating", "pursuit_rating"],
    },
    "S": {
        "Range_Speed": ["speed_rating", "accel_rating"],
        "Zone_Instincts": ["zone_cover_rating", "play_recognition_rating", "awareness_rating"],
        "Man_Coverage": ["man_cover_rating", "agility_rating", "change_of_direction_rating"],
        "Tackling": ["tackle_rating", "hit_power_rating", "strength_rating"],
        "Ball_Skills": ["catching_rating", "jumping_rating", "spec_catch_rating"],
        "Pursuit": ["pursuit_rating", "block_shedding_rating"],
    },
    "ST": {
        "Leg_Power": ["kick_power_rating", "strength_rating"],
        "Precision_Snap": ["kick_accuracy_rating", "long_snap_rating", "awareness_rating"],
        "Athleticism": ["speed_rating", "accel_rating", "agility_rating"],
        "Return_Skill": ["kick_return_rating", "carrying_rating", "juke_move_rating"],
        "Coverage_Tackle": ["tackle_rating", "pursuit_rating"],
        "Durability": ["stamina_rating", "toughness_rating", "injury_rating"],
    },
}

# Preserve the original relative unit weights, then proportionally normalize
# them to a 100-point Team OVR scale. The user explicitly authorized this fix.
# Raw weights remain visible for audit; effective weights sum to exactly 100.
TEAM_OVR_WEIGHTS_RAW = {
    "QB": 15, "OL": 14, "WR": 11, "EDGE": 11, "CB": 11,
    "DL": 10, "RB": 8, "S": 6, "LB": 6, "TE": 6, "ST": 4,
}
TEAM_OVR_WEIGHT_TOTAL = sum(TEAM_OVR_WEIGHTS_RAW.values())
TEAM_OVR_WEIGHTS_NORMALIZED = {
    unit: round(weight / TEAM_OVR_WEIGHT_TOTAL * 100, 6)
    for unit, weight in TEAM_OVR_WEIGHTS_RAW.items()
}
# Assign display-rounding residue to the final unit so displayed weights total 100.000000.
_last_weight_unit = next(reversed(TEAM_OVR_WEIGHTS_NORMALIZED))
TEAM_OVR_WEIGHTS_NORMALIZED[_last_weight_unit] = round(
    TEAM_OVR_WEIGHTS_NORMALIZED[_last_weight_unit]
    + 100.0 - sum(TEAM_OVR_WEIGHTS_NORMALIZED.values()), 6
)
TEAM_OVR_WEIGHTS_APPROVED = True  # proportional normalization authorized by user
TEAM_OVR_STARTER_SLOTS = {
    "QB": 1, "RB": 2, "WR": 3, "TE": 1, "OL": 5,
    "DL": 2, "EDGE": 2, "LB": 2, "CB": 2, "S": 2, "ST": 2,
}
NFL_TEAMS = [
    ("ARI", "Arizona Cardinals"), ("ATL", "Atlanta Falcons"), ("BAL", "Baltimore Ravens"),
    ("BUF", "Buffalo Bills"), ("CAR", "Carolina Panthers"), ("CHI", "Chicago Bears"),
    ("CIN", "Cincinnati Bengals"), ("CLE", "Cleveland Browns"), ("DAL", "Dallas Cowboys"),
    ("DEN", "Denver Broncos"), ("DET", "Detroit Lions"), ("GB", "Green Bay Packers"),
    ("HOU", "Houston Texans"), ("IND", "Indianapolis Colts"), ("JAX", "Jacksonville Jaguars"),
    ("KC", "Kansas City Chiefs"), ("LV", "Las Vegas Raiders"), ("LAC", "Los Angeles Chargers"),
    ("LAR", "Los Angeles Rams"), ("MIA", "Miami Dolphins"), ("MIN", "Minnesota Vikings"),
    ("NE", "New England Patriots"), ("NO", "New Orleans Saints"), ("NYG", "New York Giants"),
    ("NYJ", "New York Jets"), ("PHI", "Philadelphia Eagles"), ("PIT", "Pittsburgh Steelers"),
    ("SF", "San Francisco 49ers"), ("SEA", "Seattle Seahawks"), ("TB", "Tampa Bay Buccaneers"),
    ("TEN", "Tennessee Titans"), ("WAS", "Washington Commanders"),
]
TEAM_NAME_TO_ABBR = {name.upper(): abbr for abbr, name in NFL_TEAMS}
TEAM_NAME_TO_ABBR.update({abbr: abbr for abbr, _ in NFL_TEAMS})
TEAM_NAME_TO_ABBR.update({"JAC": "JAX", "OAK": "LV", "SD": "LAC", "STL": "LAR", "WSH": "WAS", "GNB": "GB", "KAN": "KC", "NWE": "NE", "NOR": "NO", "TAM": "TB", "NY JETS": "NYJ", "NY GIANTS": "NYG", "LA CHARGERS": "LAC", "LA RAMS": "LAR"})
TEAM_NAME_TO_ABBR.update({
    "CARDINALS": "ARI", "FALCONS": "ATL", "RAVENS": "BAL", "BILLS": "BUF",
    "PANTHERS": "CAR", "BEARS": "CHI", "BENGALS": "CIN", "BROWNS": "CLE",
    "COWBOYS": "DAL", "BRONCOS": "DEN", "LIONS": "DET", "PACKERS": "GB",
    "TEXANS": "HOU", "COLTS": "IND", "JAGUARS": "JAX", "CHIEFS": "KC",
    "RAIDERS": "LV", "CHARGERS": "LAC", "RAMS": "LAR", "DOLPHINS": "MIA",
    "VIKINGS": "MIN", "PATRIOTS": "NE", "SAINTS": "NO", "GIANTS": "NYG",
    "JETS": "NYJ", "EAGLES": "PHI", "STEELERS": "PIT", "49ERS": "SF",
    "SEAHAWKS": "SEA", "BUCCANEERS": "TB", "TITANS": "TEN", "COMMANDERS": "WAS",
})


# Canonical source URLs. MUT.GG is intentionally isolated from Play Now ratings.
DEFAULT_SOURCES = {
    "ea_base": "https://www.ea.com/games/madden-nfl/ratings?iteration=1-base",
    "league_station": "https://www.leaguestation.com/madden/ratings",
    "madden_ratings": "https://www.maddenratings.com/",
    "mut_gg": "https://www.mut.gg/players/",
    "madden_prodigy": "https://www.maddenprodigy.com/madden-27-player-ratings/",
}
SOURCE_PRIORITY = {
    "ea_base": 100,
    "league_station": 80,
    "madden_ratings": 70,
    "madden_prodigy": 60,
    "mut_gg": 10,
}

# 32 separate team roster pages linked from League Station's Madden 27 hub.
# Team pages can lag the hub; the importer verifies each page against the hub's
# explicitly published current week/date before the launcher will accept them.
LEAGUE_STATION_TEAM_URLS = {
    "ARI": "https://www.leaguestation.com/madden/ratings/madden-27/arizona-cardinals",
    "ATL": "https://www.leaguestation.com/madden/ratings/madden-27/atlanta-falcons",
    "BAL": "https://www.leaguestation.com/madden/ratings/madden-27/baltimore-ravens",
    "BUF": "https://www.leaguestation.com/madden/ratings/madden-27/buffalo-bills",
    "CAR": "https://www.leaguestation.com/madden/ratings/madden-27/carolina-panthers",
    "CHI": "https://www.leaguestation.com/madden/ratings/madden-27/chicago-bears",
    "CIN": "https://www.leaguestation.com/madden/ratings/madden-27/cincinnati-bengals",
    "CLE": "https://www.leaguestation.com/madden/ratings/madden-27/cleveland-browns",
    "DAL": "https://www.leaguestation.com/madden/ratings/madden-27/dallas-cowboys",
    "DEN": "https://www.leaguestation.com/madden/ratings/madden-27/denver-broncos",
    "DET": "https://www.leaguestation.com/madden/ratings/madden-27/detroit-lions",
    "GB": "https://www.leaguestation.com/madden/ratings/madden-27/green-bay-packers",
    "HOU": "https://www.leaguestation.com/madden/ratings/madden-27/houston-texans",
    "IND": "https://www.leaguestation.com/madden/ratings/madden-27/indianapolis-colts",
    "JAX": "https://www.leaguestation.com/madden/ratings/madden-27/jacksonville-jaguars",
    "KC": "https://www.leaguestation.com/madden/ratings/madden-27/kansas-city-chiefs",
    "LV": "https://www.leaguestation.com/madden/ratings/madden-27/las-vegas-raiders",
    "LAC": "https://www.leaguestation.com/madden/ratings/madden-27/los-angeles-chargers",
    "LAR": "https://www.leaguestation.com/madden/ratings/madden-27/los-angeles-rams",
    "MIA": "https://www.leaguestation.com/madden/ratings/madden-27/miami-dolphins",
    "MIN": "https://www.leaguestation.com/madden/ratings/madden-27/minnesota-vikings",
    "NE": "https://www.leaguestation.com/madden/ratings/madden-27/new-england-patriots",
    "NO": "https://www.leaguestation.com/madden/ratings/madden-27/new-orleans-saints",
    "NYG": "https://www.leaguestation.com/madden/ratings/madden-27/new-york-giants",
    "NYJ": "https://www.leaguestation.com/madden/ratings/madden-27/new-york-jets",
    "PHI": "https://www.leaguestation.com/madden/ratings/madden-27/philadelphia-eagles",
    "PIT": "https://www.leaguestation.com/madden/ratings/madden-27/pittsburgh-steelers",
    "SF": "https://www.leaguestation.com/madden/ratings/madden-27/san-francisco-49ers",
    "SEA": "https://www.leaguestation.com/madden/ratings/madden-27/seattle-seahawks",
    "TB": "https://www.leaguestation.com/madden/ratings/madden-27/tampa-bay-buccaneers",
    "TEN": "https://www.leaguestation.com/madden/ratings/madden-27/tennessee-titans",
    "WAS": "https://www.leaguestation.com/madden/ratings/madden-27/washington-commanders",
}
assert set(LEAGUE_STATION_TEAM_URLS) == {abbr for abbr, _ in NFL_TEAMS}
DEFAULT_SOURCES.update({f"league_station_team_{abbr}": url for abbr, url in LEAGUE_STATION_TEAM_URLS.items()})



SOURCE_PACKAGE_13 = [
    {"number": 1, "group": "League Station", "url": "https://share.google/sk9EsWs1poeFROrYt"},
    {"number": 2, "group": "League Station", "url": "https://share.google/GZJPWd3em1BiVQu8X"},
    {"number": 3, "group": "League Station", "url": "https://share.google/Sa0Gq6GdEOoZrILEz"},
    {"number": 4, "group": "League Station", "url": "https://share.google/h7u4O4jSBwBV1gXgx"},
    {"number": 5, "group": "League Station", "url": "https://share.google/gomG9rOZ4PTulWgxw"},
    {"number": 6, "group": "League Station", "url": "https://share.google/NqbE6gr1RlSPxGXVH"},
    {"number": 7, "group": "League Station", "url": "https://share.google/RWF7GGBclTcRuZdsm"},
    {"number": 8, "group": "League Station", "url": "https://share.google/asMaAWPCqj1i0lKyU"},
    {"number": 9, "group": "Madden 27 Ratings", "url": "https://share.google/pXBF4KEtYHRfxTkM2"},
    {"number": 10, "group": "EA", "url": "https://share.google/HDUn72Ec5vbhUxP5T"},
    {"number": 11, "group": "Unidentified additional source", "url": "https://share.google/x18TVPZmEP2N4EEJ3"},
    {"number": 12, "group": "NFL Savant", "url": "https://share.google/17dI2hktQ0KdDae1M"},
    {"number": 13, "group": "Madden Prodigy", "url": "https://share.google/ZxMq772upJUYN1A1u"},
]

@dataclass
class SourceResult:
    source_name: str
    source_uri: str
    source_kind: str
    frame: pd.DataFrame
    retrieved_at: str


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def clean_col(value: Any) -> str:
    text = str(value).strip().lower()
    text = re.sub(r"\[[^\]]*\]", "", text)
    text = re.sub(r"[^a-z0-9]+", "_", text).strip("_")
    # Preserve canonical schema fields before applying abbreviation-prefix
    # handling. Without this guard, team_name collapsed to team_short and
    # position_group collapsed to position.
    if text in CANONICAL_COLUMN_NAMES:
        return text
    compact = text.replace("_", "")
    if text in ALIASES:
        return ALIASES[text]
    if compact in ALIASES:
        return ALIASES[compact]
    # Some tables label columns as "SPD (Speed)" or "OVR (Overall)".
    # Prefer the leading Madden abbreviation when it is recognized.
    first_token = text.split("_", 1)[0]
    if not text.endswith("_rating") and first_token in ALIASES:
        return ALIASES[first_token]
    return text


def first_nonempty(row: pd.Series, keys: Sequence[str], default: Any = None) -> Any:
    for key in keys:
        if key in row.index:
            value = row[key]
            if pd.notna(value) and str(value).strip() not in ("", "nan", "None", "null"):
                return value
    return default


def normalize_frame(frame: pd.DataFrame, source_name: str, source_uri: str) -> pd.DataFrame:
    """Normalize a single structured source table without manufacturing ratings."""
    df = frame.copy()
    df.columns = [clean_col(c) for c in df.columns]

    # Flatten common nested JSON keys after punctuation normalization.
    rename = {}
    for col in df.columns:
        if col.startswith("stats_") and col.endswith("_value"):
            attr = col[len("stats_"):-len("_value")]
            rename[col] = clean_col(attr) + ("" if clean_col(attr).endswith("_rating") else "_rating")
        elif col.startswith("attributes_"):
            attr = col[len("attributes_"):]
            rename[col] = clean_col(attr) + ("" if clean_col(attr).endswith("_rating") else "_rating")
    df = df.rename(columns=rename)

    # Re-map normalized headers through aliases a second time.
    df = df.rename(columns={c: ALIASES.get(c, ALIASES.get(c.replace("_", ""), c)) for c in df.columns})

    if "full_name" not in df.columns:
        df["full_name"] = ""
    df["full_name"] = df["full_name"].fillna("").astype(str).str.strip()
    first_for_name = df["first_name"].fillna("").astype(str) if "first_name" in df else pd.Series([""] * len(df), index=df.index)
    last_for_name = df["last_name"].fillna("").astype(str) if "last_name" in df else pd.Series([""] * len(df), index=df.index)
    missing_full = df["full_name"].eq("")
    df.loc[missing_full, "full_name"] = (first_for_name + " " + last_for_name).str.strip()[missing_full]

    for col in METADATA + ABILITY_FIELDS + ATTRIBUTES:
        if col not in df.columns:
            df[col] = np.nan

    # Split full_name only where first/last are not supplied.
    df["first_name"] = df["first_name"].astype("object")
    df["last_name"] = df["last_name"].astype("object")
    missing_first = df["first_name"].isna() | (df["first_name"].astype(str).str.strip() == "")
    for idx in df.index[missing_first]:
        raw_name = df.at[idx, "full_name"]
        name = "" if pd.isna(raw_name) else str(raw_name).strip()
        parts = name.split()
        if parts:
            df.at[idx, "first_name"] = parts[0]
            df.at[idx, "last_name"] = " ".join(parts[1:]) if len(parts) > 1 else ""

    for col in ATTRIBUTES + ["overall", "age", "height_inches", "weight_lbs",
                             "years_pro", "jersey_num", "season"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df["position"] = df["position"].fillna("").astype(str).str.upper().str.strip()
    raw_team = df["team_short"].fillna("").astype(str).str.upper().str.strip()
    df["team_short"] = raw_team.map(lambda v: TEAM_NAME_TO_ABBR.get(v, v))
    if "team_name" not in df.columns:
        df["team_name"] = np.nan
    df["team_name"] = df.apply(
        lambda r: r.get("team_name") if pd.notna(r.get("team_name")) and str(r.get("team_name")).strip()
        else next((name for abbr, name in NFL_TEAMS if abbr == r.get("team_short")), None), axis=1
    )
    # Some EA labels use the short display name "NY Giants" rather than the
    # canonical full team name; resolve a known name only, never guess unknown clubs.
    team_name_codes = df["team_name"].fillna("").astype(str).str.upper().map(TEAM_NAME_TO_ABBR)
    missing_team_short = df["team_short"].fillna("").astype(str).str.strip().eq("")
    df.loc[missing_team_short, "team_short"] = team_name_codes[missing_team_short].fillna("")
    # A missing/unrecognized team is NOT proof that a player is a free agent.
    # Only an explicit free-agent marker (or an explicit source flag) qualifies;
    # otherwise missing team assignment must remain visible to the dataset audit.
    team_name_markers = df["team_name"].fillna("").astype(str).str.upper()
    raw_team_markers = raw_team.str.replace(r"[^A-Z0-9]+", " ", regex=True).str.strip()
    team_name_markers = team_name_markers.str.replace(r"[^A-Z0-9]+", " ", regex=True).str.strip()
    free_agent_markers = {"FA", "FREE AGENT", "FREE AGENTS"}
    explicit_free_agent = raw_team_markers.isin(free_agent_markers) | team_name_markers.isin(free_agent_markers)
    if "ea_source_team_id" in df.columns:
        source_team_ids = df["ea_source_team_id"].fillna("").astype(str).str.upper().str.strip()
        source_team_ids = source_team_ids.str.replace(r"[^A-Z0-9]+", " ", regex=True).str.strip()
        explicit_free_agent = explicit_free_agent | source_team_ids.isin(free_agent_markers)
    for flag_column in ("is_free_agent", "source_is_free_agent"):
        if flag_column in df.columns:
            raw_source_flag = df[flag_column]
            numeric_source_flag = pd.to_numeric(raw_source_flag, errors="coerce").fillna(0).gt(0)
            text_source_flag = raw_source_flag.astype("object").where(
                raw_source_flag.notna(), ""
            ).astype(str).str.strip().str.lower().isin({"true", "yes", "y"})
            explicit_free_agent = explicit_free_agent | numeric_source_flag | text_source_flag
    df["is_free_agent"] = explicit_free_agent.astype(int)

    # Do not assume an unknown position is a DB. Leave it unclassified.
    df["position_group"] = df["position"].map(POSITION_GROUP_MAP)

    df["season"] = df["season"].fillna(SEASON_DEFAULT).astype(int)
    source_iteration = SOURCE_ITERATION_DEFAULTS.get(source_name, ITERATION_DEFAULT)
    df["iteration"] = df["iteration"].astype("object").fillna(source_iteration).astype(str)
    df["source_name"] = source_name
    df["source_uri"] = source_uri
    df["retrieved_at"] = utc_now()

    # Stable player key is independent of site-specific numeric IDs.
    keys = []
    for _, row in df.iterrows():
        pid = row.get("player_id")
        raw_full_name = row.get("full_name")
        name = "" if pd.isna(raw_full_name) else re.sub(r"\s+", " ", str(raw_full_name).strip().lower())
        pos = str(row.get("position") or "").strip().upper()
        season = str(row.get("season") or SEASON_DEFAULT)
        iteration = str(row.get("iteration") or ITERATION_DEFAULT)
        birth = "|".join(str(row.get(k) or "") for k in ("birth_month", "birth_day", "birth_year"))
        team = str(row.get("team_short") or row.get("team_name") or "").strip().upper()
        # Team is part of the fallback identity: two different players can
        # share the same full name, position, and birthdate on different clubs.
        # The team-independent numeric source ID is still excluded so that
        # matching rows from separate providers can reconcile.
        basis = f"{name}|{pos}|{birth}|{team}|{season}|{iteration}"
        if not name or name.lower() in {"nan", "none", "null"}:
            basis = f"sourceid|{pid}|{source_name}|{season}|{iteration}"
        keys.append(hashlib.sha256(basis.encode("utf-8")).hexdigest()[:24])
    df["player_key"] = keys

    return df


EA_STAT_MAP = {
    "acceleration": "accel_rating", "agility": "agility_rating", "awareness": "awareness_rating",
    "bCVision": "bcv_rating", "blockShedding": "block_shedding_rating", "breakSack": "break_sack_rating",
    "breakTackle": "break_tackle_rating", "carrying": "carrying_rating", "catching": "catching_rating",
    "changeOfDirection": "change_of_direction_rating", "catchInTraffic": "catch_in_traffic_rating",
    "finesseMoves": "finesse_moves_rating", "hitPower": "hit_power_rating", "impactBlocking": "impact_blocking_rating",
    "injury": "injury_rating", "jukeMove": "juke_move_rating", "jumping": "jumping_rating",
    "kickAccuracy": "kick_accuracy_rating", "kickPower": "kick_power_rating", "kickReturn": "kick_return_rating",
    "leadBlock": "lead_block_rating", "manCoverage": "man_cover_rating", "passBlockFinesse": "pass_block_finesse_rating",
    "passBlockPower": "pass_block_power_rating", "passBlock": "pass_block_rating", "playAction": "play_action_rating",
    "playRecognition": "play_recognition_rating", "powerMoves": "power_moves_rating", "press": "press_rating",
    "pursuit": "pursuit_rating", "release": "release_rating", "deepRouteRunning": "deep_route_running_rating",
    "mediumRouteRunning": "med_route_running_rating", "shortRouteRunning": "short_route_running_rating",
    "runBlockFinesse": "run_block_finesse_rating", "runBlockPower": "run_block_power_rating",
    "runBlock": "run_block_rating", "spectacularCatch": "spec_catch_rating", "speed": "speed_rating",
    "spinMove": "spin_move_rating", "stamina": "stamina_rating", "stiffArm": "stiff_arm_rating",
    "strength": "strength_rating", "tackle": "tackle_rating", "throwAccuracyDeep": "throw_acc_deep_rating",
    "throwAccuracyMid": "throw_acc_mid_rating", "throwAccuracyShort": "throw_acc_short_rating",
    "throwOnTheRun": "throw_on_run_rating", "throwPower": "throw_power_rating",
    "throwUnderPressure": "throw_under_pressure_rating", "toughness": "toughness_rating",
    "trucking": "truck_rating", "zoneCoverage": "zone_cover_rating", "longSnap": "long_snap_rating",
    "runningStyle": "running_style",
}


def _ea_player_record(player: Dict[str, Any]) -> Dict[str, Any]:
    team_obj = player.get("team") or {}
    team_name = team_obj.get("label", "") if isinstance(team_obj, dict) else str(team_obj)
    team_short = TEAM_NAME_TO_ABBR.get(str(team_name).upper(), "")
    ea_source_team_id = team_obj.get("id") if isinstance(team_obj, dict) else None
    ea_source_team_abbreviation = (
        team_obj.get("abbreviation") or team_obj.get("shortName") or team_obj.get("code")
        if isinstance(team_obj, dict) else None
    )
    source_is_free_agent = player.get("isFreeAgent", player.get("is_free_agent"))
    pos_obj = player.get("position") or {}
    position = pos_obj.get("id", "") if isinstance(pos_obj, dict) else str(pos_obj)
    abilities = {f"ability_{i}": "" for i in range(1, 7)}
    x_factor = ""
    superstar = []
    for ability in player.get("playerAbilities") or []:
        kind = (ability.get("type") or {}).get("id", "")
        label = ability.get("label", "")
        if kind == "xFactor":
            x_factor = label
        elif kind == "superstarAbility":
            superstar.append(label)
    for i, label in enumerate(superstar[:6], start=1):
        abilities[f"ability_{i}"] = label
    stats = player.get("stats") or {}
    birth_day = birth_month = birth_year = None
    raw_birthdate = str(player.get("birthdate") or "").strip()
    birth_parts = raw_birthdate.split("/")
    if len(birth_parts) == 3 and all(part.strip().isdigit() for part in birth_parts):
        month_text, day_text, year_text = (part.strip() for part in birth_parts)
        month, day = int(month_text), int(day_text)
        if len(year_text) == 4:
            parsed_year = int(year_text)
        elif len(year_text) == 2:
            short_year = int(year_text)
            parsed_year = 2000 + short_year if short_year <= 30 else 1900 + short_year
        else:
            parsed_year = None
        if parsed_year is not None:
            try:
                datetime(parsed_year, month, day)
                birth_month, birth_day, birth_year = month, day, parsed_year
            except ValueError:
                pass
    first_name = str(player.get("firstName") or player.get("first_name") or "").strip()
    last_name = str(player.get("lastName") or player.get("last_name") or "").strip()
    full_name = " ".join(value for value in (first_name, last_name) if value).strip()
    if not full_name:
        for name_field in ("fullName", "full_name", "displayName", "playerName", "name", "label"):
            candidate = str(player.get(name_field) or "").strip()
            if candidate:
                full_name = candidate
                break

    record = {
        "player_id": player.get("id"), "first_name": first_name,
        "last_name": last_name, "full_name": full_name,
        "position": position, "team_name": team_name, "team_short": team_short,
        "ea_source_team_id": ea_source_team_id, "ea_source_team_abbreviation": ea_source_team_abbreviation,
        "ea_source_team_label": team_name,
        "source_is_free_agent": source_is_free_agent, "is_free_agent": source_is_free_agent,
        "age": player.get("age"), "height_inches": player.get("height"),
        "weight_lbs": player.get("weight"), "college": player.get("college"),
        "years_pro": player.get("yearsPro"), "jersey_num": player.get("jerseyNum"),
        "birth_day": birth_day, "birth_month": birth_month, "birth_year": birth_year,
        "running_style": None,
        "overall": player.get("overallRating"),
        "archetype": (player.get("archetype") or {}).get("label") if isinstance(player.get("archetype"), dict) else player.get("archetype"),
        "iteration": (player.get("iteration") or {}).get("label") if isinstance(player.get("iteration"), dict) else player.get("iteration"),
        "handedness": player.get("handedness"), "x_factor": x_factor,
        **abilities,
    }
    for ea_key, canonical in EA_STAT_MAP.items():
        entry = stats.get(ea_key)
        record[canonical] = entry.get("value") if isinstance(entry, dict) else entry
    return record


def normalize_ea_iteration_scope(frame: pd.DataFrame, source_uri: str) -> pd.DataFrame:
    """Canonicalize the EA base iteration from the explicit URL query.

    EA's display label (for example, "Launch Ratings") is retained verbatim in
    source_iteration_label. The query parameter, not that marketing label,
    determines the canonical dataset scope used for iteration-specific ranks.
    """
    out = frame.copy()
    query = dict(parse_qsl(urlparse(source_uri).query, keep_blank_values=True))
    if query.get("iteration") == "1-base":
        if "iteration" in out.columns:
            out["source_iteration_label"] = out["iteration"].fillna("").astype(str)
        elif "source_iteration_label" not in out.columns:
            out["source_iteration_label"] = ""
        out["iteration"] = "base"
    return out


def collect_ea_rating_pages(
    first_payload: Dict[str, Any],
    fetch_page: Any,
    page_size: int = 100,
    expected_iteration_label: str = "Launch Ratings",
) -> Tuple[List[Dict[str, Any]], int]:
    """Collect every EA page and reject short, drifting, duplicate, or unidentified rows."""
    def page_details(payload: Dict[str, Any], page_number: int) -> Dict[str, Any]:
        details = payload.get("pageProps", {}).get("ratingDetails", {})
        if not isinstance(details, dict):
            raise RuntimeError(f"EA page {page_number} did not contain ratingDetails.")
        return details

    first_details = page_details(first_payload, 1)
    total = int(first_details.get("totalItems") or 0)
    if total <= 0:
        raise RuntimeError("EA ratings response did not provide ratingDetails.totalItems.")
    first_items = first_details.get("items")
    if not isinstance(first_items, list) or not first_items:
        raise RuntimeError("EA page 1 did not return a non-empty player items list.")
    reported_page_size = first_details.get("pageSize") or first_details.get("itemsPerPage")
    if reported_page_size is not None:
        page_size = int(reported_page_size)
    else:
        # Derive pagination from the actual first response instead of assuming
        # EA will always keep the same endpoint page size.
        page_size = len(first_items)
    if page_size <= 0:
        raise RuntimeError(f"EA returned invalid page size: {page_size}.")
    if len(first_items) > page_size:
        raise RuntimeError(
            f"EA page 1 returned {len(first_items)} rows, exceeding reported page size {page_size}."
        )

    all_items: List[Dict[str, Any]] = []
    pages = (total + page_size - 1) // page_size
    for page_number in range(1, pages + 1):
        payload = first_payload if page_number == 1 else fetch_page(page_number)
        details = page_details(payload, page_number)
        page_total = int(details.get("totalItems") or 0)
        if page_total != total:
            raise RuntimeError(
                f"EA totalItems changed on page {page_number}: expected {total}, received {page_total}."
            )
        reported_page_size = details.get("pageSize") or details.get("itemsPerPage")
        if reported_page_size is not None and int(reported_page_size) != page_size:
            raise RuntimeError(
                f"EA page size changed on page {page_number}: expected {page_size}, received {reported_page_size}."
            )
        items = details.get("items")
        if not isinstance(items, list):
            raise RuntimeError(f"EA page {page_number} did not return a player items list.")
        expected_on_page = min(page_size, total - (page_number - 1) * page_size)
        if len(items) != expected_on_page:
            raise RuntimeError(
                f"EA page {page_number} returned {len(items)} rows; expected {expected_on_page}. "
                "Refusing to treat a partial pagination response as a complete roster."
            )
        all_items.extend(items)

    if len(all_items) != total:
        raise RuntimeError(f"EA returned {len(all_items)} rows across pages; metadata reports {total}.")
    ids = [str(item.get("id") or "").strip() for item in all_items]
    if any(not player_id for player_id in ids):
        raise RuntimeError("EA base payload contains player rows with missing IDs.")
    if len(set(ids)) != len(ids):
        raise RuntimeError("EA base payload contains duplicate player IDs across pages.")
    iteration_labels = []
    for item in all_items:
        iteration = item.get("iteration")
        label = iteration.get("label") if isinstance(iteration, dict) else iteration
        iteration_labels.append(str(label or "").strip())
    observed_iteration_labels = {label for label in iteration_labels if label}
    if not observed_iteration_labels:
        raise RuntimeError("EA base payload did not expose any iteration labels to verify the requested snapshot.")
    if len(observed_iteration_labels) != 1:
        raise RuntimeError(
            "EA iteration label changed across pages: "
            + ", ".join(sorted(observed_iteration_labels))
            + ". Refusing to combine different Madden snapshots."
        )
    observed_label = next(iter(observed_iteration_labels))
    normalize_label = lambda value: re.sub(r"\s+", " ", str(value or "")).strip().casefold()
    if normalize_label(observed_label) != normalize_label(expected_iteration_label):
        raise RuntimeError(
            f"EA returned iteration label {observed_label!r}; expected "
            f"{expected_iteration_label!r} for the requested base roster. "
            "The source may have ignored iteration=1-base; refusing the wrong snapshot."
        )
    return all_items, total


def ea_base_iteration_labels_valid(frame: pd.DataFrame) -> bool:
    """Require every imported EA base row to retain the explicit Launch Ratings label."""
    if frame.empty or "source_iteration_label" not in frame.columns:
        return False
    labels = frame["source_iteration_label"]
    if labels.isna().any() or len(labels) != len(frame):
        return False
    normalized = {
        re.sub(r"\s+", " ", str(value or "")).strip().casefold()
        for value in labels.astype(str).tolist()
    }
    return normalized == {"launch ratings"}


def validate_ea_base_source_uri(source_uri: str) -> None:
    """Require EA's canonical HTTPS ratings URL and explicit base iteration."""
    parsed = urlparse(source_uri)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    if (parsed.scheme != "https" or parsed.netloc.lower() != "www.ea.com"
            or parsed.path.rstrip("/") != "/games/madden-nfl/ratings"):
        raise ValueError(
            "EA base source URL must use the canonical HTTPS ratings URL https://www.ea.com/games/madden-nfl/ratings."
        )
    if query.get("iteration") != "1-base":
        raise ValueError(
            "EA base source URL must explicitly include iteration=1-base; "
            "the default/current-week ratings page is not the base roster."
        )


def read_ea_public_ratings(source_uri: str, timeout: int = 30, source_name: str = "ea_base") -> SourceResult:
    """Read EA's public ratings page through its current public Next.js data pages.

    The build identifier is discovered from the public page at runtime. Page
    count is read from EA's response; page size is read from the payload when
    available and otherwise defaults to the observed endpoint's 100-row page.
    Every page is checked for stable totals, exact row coverage, and unique IDs.
    No authentication or access-control bypass is attempted.
    """
    if source_name == "ea_base":
        validate_ea_base_source_uri(source_uri)
        expected_label = "Launch Ratings"
        canonical_iteration = None
    elif source_name == "ea_week13":
        parsed = urlparse(source_uri)
        if parsed.scheme != "https" or parsed.netloc.lower() != "www.ea.com" or parsed.path.rstrip("/") != "/games/madden-nfl/ratings":
            raise ValueError("EA Week 13 source must use the canonical HTTPS Madden ratings URL.")
        query = dict(parse_qsl(parsed.query, keep_blank_values=True))
        if query.get("iteration") != "madden-ratings-week-13":
            raise ValueError("EA Week 13 source must explicitly select iteration=madden-ratings-week-13; the default page is the current week.")
        expected_label = "Week 13 Ratings"
        canonical_iteration = "week_13_2026_12_11"
    else:
        raise ValueError(f"Unsupported EA ratings source name: {source_name}")
    home = "https://www.ea.com/games/madden-nfl/ratings"
    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (compatible; Madden27SpiderWebEngine/1.0)",
        "Accept": "text/html,application/json,*/*",
    })
    page = session.get(home, timeout=timeout)
    page.raise_for_status()
    match = re.search(r"/_next/static/([^/]+)/_buildManifest\.js", page.text)
    if not match:
        raise RuntimeError("EA ratings page did not expose a readable Next.js build ID; use a permitted EA CSV/JSON export.")
    build_id = match.group(1)
    parsed_query = urlparse(source_uri).query
    query_pairs = [(k, v) for k, v in parse_qsl(parsed_query, keep_blank_values=True) if k != "page"]
    query_tail = urlencode(query_pairs)
    template = f"https://www.ea.com/_next/data/{build_id}/games/madden-nfl/ratings.json?page={{page}}"
    if query_tail:
        template += "&" + query_tail
    first = session.get(template.format(page=1), timeout=timeout)
    first.raise_for_status()

    def fetch_page(page_number: int) -> Dict[str, Any]:
        time.sleep(1)
        response = session.get(template.format(page=page_number), timeout=timeout)
        response.raise_for_status()
        return response.json()

    items, total = collect_ea_rating_pages(first.json(), fetch_page, expected_iteration_label=expected_label)
    records = [_ea_player_record(player) for player in items]
    unnamed = [
        {"player_id": raw.get("id"), "raw_keys": sorted(raw.keys()), "raw_record": raw}
        for raw, normalized in zip(items, records)
        if not str(normalized.get("full_name") or "").strip()
    ]
    if unnamed:
        raise RuntimeError(
            f"EA returned {len(unnamed)} player rows without a recoverable name; "
            f"first raw row: {json.dumps(unnamed[0], ensure_ascii=False, default=str)}"
        )
    frame = pd.DataFrame(records)
    if canonical_iteration:
        raw_labels = frame["iteration"].apply(
            lambda value: value.get("label") if isinstance(value, dict) else value
        ) if "iteration" in frame else pd.Series([expected_label] * len(frame), index=frame.index)
        frame["source_iteration_label"] = raw_labels.astype(str)
        frame["iteration"] = canonical_iteration
    else:
        frame = normalize_ea_iteration_scope(frame, source_uri)
    frame = normalize_frame(frame, source_name, source_uri)
    if len(frame) != total:
        raise RuntimeError(
            f"EA reported {total} players but normalization produced {len(frame)} records."
        )
    return SourceResult(source_name, source_uri, "ea_next_data_json", frame, utc_now())

def parse_league_station_hub_snapshot(page_text: str) -> Dict[str, str]:
    """Extract the hub's explicitly published current Madden update iteration."""
    match = re.search(
        r"after the (Week \d+) ratings update, ([A-Za-z]+ \d{1,2}, \d{4})",
        page_text,
        flags=re.IGNORECASE,
    )
    if not match:
        raise ValueError("League Station hub did not expose one unambiguous current week/date snapshot.")
    week = re.sub(r"[^a-z0-9]+", "_", match.group(1).lower()).strip("_")
    parsed_date = None
    for date_format in ("%B %d, %Y", "%b %d, %Y"):
        try:
            parsed_date = datetime.strptime(match.group(2), date_format).strftime("%Y_%m_%d")
            break
        except ValueError:
            continue
    if parsed_date is None:
        raise ValueError(f"Unrecognized League Station hub snapshot date: {match.group(2)}")
    return {"iteration": f"{week}_{parsed_date}", "week": match.group(1), "date": match.group(2)}


def league_station_pages_match_hub_snapshot(hub_iteration: Optional[str], page_audit: Dict[str, Any]) -> bool:
    """Only accept the exact 32 NFL team pages when each matches the hub iteration."""
    expected_pages = {f"league_station_team_{abbr}" for abbr in LEAGUE_STATION_TEAM_URLS}
    if not hub_iteration or set(page_audit) != expected_pages:
        return False
    return all(item.get("iteration_values") == [hub_iteration] for item in page_audit.values())


def extract_league_station_player_ids(html: str) -> Dict[str, str]:
    """Map public League Station player profile links to player IDs by name."""
    soup = BeautifulSoup(html, "html.parser")
    found: Dict[str, str] = {}
    for anchor in soup.select('a[href*="/players/"]'):
        match = re.search(r"/players/(\d+)/", anchor.get("href", ""))
        name = re.sub(r"\s+", " ", anchor.get_text(" ", strip=True)).strip().lower()
        if match and name:
            found[name] = match.group(1)
    return found


def read_source(source_name: str, source_uri: str, timeout: int = 30) -> SourceResult:
    """Read CSV, JSON, or structured HTML tables. Fail loudly on unstructured pages."""
    retrieved = utc_now()
    parsed = urlparse(source_uri)

    if source_name in {"ea_base", "ea_week13"} and parsed.scheme in ("http", "https") and parsed.netloc == "www.ea.com" and parsed.path.rstrip("/") == "/games/madden-nfl/ratings":
        return read_ea_public_ratings(source_uri, timeout=timeout, source_name=source_name)

    if parsed.scheme in ("http", "https"):
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; Madden27SpiderWebEngine/1.0)",
            "Accept": "text/html,application/json,text/csv,*/*",
        }
        response = requests.get(source_uri, headers=headers, timeout=timeout)
        response.raise_for_status()
        content_type = response.headers.get("content-type", "").lower()
        text = response.text

        if "json" in content_type or text.lstrip().startswith(("{", "[")):
            raw = response.json()
            if isinstance(raw, dict):
                for candidate in ("players", "docs", "items", "results", "data"):
                    if isinstance(raw.get(candidate), list):
                        raw = raw[candidate]
                        break
            if not isinstance(raw, list):
                raise ValueError(f"{source_name}: JSON response did not contain a player list.")
            frame = pd.json_normalize(raw)
            kind = "json"
        elif "csv" in content_type or parsed.path.lower().endswith(".csv"):
            frame = pd.read_csv(StringIO(text), low_memory=False)
            kind = "csv"
        else:
            try:
                tables = pd.read_html(StringIO(text))
            except ValueError as exc:
                raise ValueError(
                    f"{source_name}: page returned no readable HTML tables. "
                    "Use a permitted CSV/JSON export or a documented public endpoint."
                ) from exc
            candidates = []
            for table in tables:
                normalized_cols = [clean_col(c) for c in table.columns]
                has_name = any(c in normalized_cols for c in ("player", "full_name", "name"))
                has_rating = any(c in normalized_cols for c in ("overall", "ovr", "speed_rating", "spd"))
                if has_name and has_rating:
                    candidates.append(table)
            if not candidates:
                raise ValueError(
                    f"{source_name}: HTML loaded but no player-and-rating table was detected."
                )
            frame = max(candidates, key=len)
            kind = "html_table"
            if source_name.startswith("league_station_team_"):
                id_by_name = extract_league_station_player_ids(text)
                player_col = next((c for c in frame.columns if clean_col(c) == "full_name"), None)
                if player_col is not None:
                    frame["player_id"] = frame[player_col].astype(str).str.strip().str.lower().map(id_by_name)
    else:
        path = Path(source_uri).expanduser()
        if not path.exists():
            raise FileNotFoundError(f"{source_name}: file not found: {path}")
        suffix = path.suffix.lower()
        if suffix == ".csv":
            frame = pd.read_csv(path, low_memory=False)
            kind = "csv"
        elif suffix in (".json", ".jsonl"):
            raw_text = path.read_text(encoding="utf-8")
            raw = json.loads(raw_text) if suffix == ".json" else [
                json.loads(line) for line in raw_text.splitlines() if line.strip()
            ]
            if isinstance(raw, dict):
                for candidate in ("players", "docs", "items", "results", "data"):
                    if isinstance(raw.get(candidate), list):
                        raw = raw[candidate]
                        break
            if not isinstance(raw, list):
                raise ValueError(f"{source_name}: JSON file did not contain a player list.")
            frame = pd.json_normalize(raw)
            kind = "json"
        elif suffix in (".html", ".htm"):
            text = path.read_text(encoding="utf-8")
            tables = pd.read_html(StringIO(text))
            if not tables:
                raise ValueError(f"{source_name}: no HTML tables in {path}")
            frame = max(tables, key=len)
            kind = "html_table"
        else:
            raise ValueError(f"{source_name}: unsupported file type {suffix}")

    # Each League Station club page contains a team-scoped table and therefore
    # omits the team column. Bind the team from the exact source key and preserve
    # the page's explicit Madden snapshot date/week as the iteration identifier.
    if source_name.startswith("league_station_team_"):
        team_abbr = source_name.rsplit("_", 1)[-1].upper()
        if team_abbr not in {abbr for abbr, _ in NFL_TEAMS}:
            raise ValueError(f"Unknown League Station team source key: {source_name}")
        frame["team_short"] = team_abbr
        frame["season"] = SEASON_DEFAULT
        page_text = text if "text" in locals() else ""
        reported_count = re.search(r"(\d+) players rated", page_text)
        page_reported_count = int(reported_count.group(1)) if reported_count else None
        if "source_reported_player_count" not in frame:
            frame["source_reported_player_count"] = page_reported_count if page_reported_count is not None else np.nan
        elif page_reported_count is not None:
            supplied_counts = pd.to_numeric(frame["source_reported_player_count"], errors="coerce").dropna().unique()
            if len(supplied_counts) and (len(supplied_counts) != 1 or int(supplied_counts[0]) != page_reported_count):
                raise ValueError(f"{source_name}: supplied row metadata conflicts with the page-reported player count.")

        snapshot = re.search(r"Updated after the (Week \d+) ratings update, ([A-Za-z]+ \d{1,2}, \d{4})", page_text)
        page_iteration = None
        if snapshot:
            snapshot_week = re.sub(r"[^a-z0-9]+", "_", snapshot.group(1).lower()).strip("_")
            snapshot_date = None
            for date_format in ("%B %d, %Y", "%b %d, %Y"):
                try:
                    snapshot_date = datetime.strptime(snapshot.group(2), date_format).strftime("%Y_%m_%d")
                    break
                except ValueError:
                    continue
            if snapshot_date is None:
                raise ValueError(f"Unrecognized League Station snapshot date: {snapshot.group(2)}")
            page_iteration = f"{snapshot_week}_{snapshot_date}"

        # Browser-assisted extraction may arrive as CSV/JSON rather than raw
        # HTML. Preserve supplied per-row count/iteration metadata; never
        # invent either value when the source capture does not include it.
        if "iteration" not in frame:
            frame["iteration"] = page_iteration or "league_station_snapshot_unverified"
        elif page_iteration:
            supplied_iterations = frame["iteration"].dropna().astype(str).str.strip().unique()
            if len(supplied_iterations) and (len(supplied_iterations) != 1 or supplied_iterations[0] != page_iteration):
                raise ValueError(f"{source_name}: supplied iteration conflicts with the page snapshot.")

        # Preserve exact profile IDs when present; team pages may render some
        # player names as plain text, so unmatched IDs remain NULL.
        id_by_name = extract_league_station_player_ids(page_text)
        player_col = next((c for c in frame.columns if clean_col(c) == "full_name"), None)
        if id_by_name and player_col is not None:
            mapped_ids = frame[player_col].astype(str).str.strip().str.lower().map(id_by_name)
            if "player_id" in frame:
                frame["player_id"] = frame["player_id"].fillna(mapped_ids)
            else:
                frame["player_id"] = mapped_ids

    frame = normalize_frame(frame, source_name, source_uri)
    if source_name.startswith("league_station_team_"):
        reported_values = pd.to_numeric(frame["source_reported_player_count"], errors="coerce").dropna().unique()
        if len(reported_values) != 1:
            raise ValueError(
                f"{source_name}: League Station page did not expose one unambiguous "
                "'players rated' count; refusing to accept a possibly truncated table."
            )
        reported_count = int(reported_values[0])
        if len(frame) != reported_count:
            raise ValueError(
                f"{source_name}: extracted {len(frame)} player rows but the page reports "
                f"{reported_count} players rated; refusing to accept a partial/truncated table."
            )
        if not frame["iteration"].astype(str).str.match(r"^week_\d+_\d{4}_\d{2}_\d{2}$").all():
            raise ValueError(
                f"{source_name}: League Station page snapshot week/date is unverified; "
                "refusing to mix an undated snapshot into the weekly roster."
            )
    return SourceResult(source_name, source_uri, kind, frame, retrieved)



def expand_league_station_combined_capture(result: SourceResult) -> List[SourceResult]:
    """Split a combined browser-extracted League Station CSV/JSON into audited team pages."""
    if result.source_name != "league_station":
        return [result]
    frame = result.frame.copy()
    if "team_short" not in frame:
        raise ValueError("Combined League Station capture must include a team/team abbreviation column.")
    teams_in_capture = sorted(frame["team_short"].fillna("").astype(str).str.upper().str.strip().unique())
    valid_teams = {abbr for abbr, _ in NFL_TEAMS}
    unknown = sorted(set(teams_in_capture) - valid_teams - {""})
    if unknown or "" in teams_in_capture:
        raise ValueError(f"Combined League Station capture has missing or unknown team assignments: {unknown or ['blank']}")
    if "source_reported_player_count" not in frame or "iteration" not in frame:
        raise ValueError("Combined League Station capture must include per-row source_reported_player_count and iteration metadata.")
    expanded: List[SourceResult] = []
    for abbr in teams_in_capture:
        team_frame = frame.loc[frame["team_short"].astype(str).str.upper().str.strip() == abbr].copy()
        reported = pd.to_numeric(team_frame["source_reported_player_count"], errors="coerce").dropna().unique()
        iterations = team_frame["iteration"].dropna().astype(str).str.strip().unique()
        if len(reported) != 1 or int(reported[0]) != len(team_frame):
            raise ValueError(
                f"League Station {abbr}: extracted {len(team_frame)} rows but per-row page count "
                f"metadata is missing, ambiguous, or does not match."
            )
        if len(iterations) != 1 or iterations[0] != "week_13_2026_12_11":
            raise ValueError(f"League Station {abbr}: expected one Week 13 / 2026-12-11 snapshot, found {iterations.tolist()}.")
        source_name = f"league_station_team_{abbr}"
        team_frame["source_name"] = source_name
        expanded.append(SourceResult(source_name, result.source_uri, result.source_kind, team_frame, result.retrieved_at))
    return expanded


def radar_profile(row: pd.Series) -> Dict[str, Any]:
    group = row.get("position_group")
    if not isinstance(group, str) or group not in RADAR_AXES:
        return {
            "position_group": None, "axes": {}, "radar_mean": None,
            "radar_spread": None, "coverage": 0.0,
            "excel_zones": {}, "default_zones": {},
            "status": "UNCLASSIFIED_POSITION",
        }

    axes_spec = RADAR_AXES[group]
    axes: Dict[str, Optional[float]] = {}
    used_attrs: Dict[str, int] = {}

    for axis_name, attrs in axes_spec.items():
        values = []
        complete_axis = True
        for attr in attrs:
            value = row.get(attr)
            if pd.isna(value):
                complete_axis = False
                continue
            numeric = float(value)
            values.append(numeric)
            used_attrs[attr] = int(round(numeric))
        # An axis is only comparable when every defined Madden attribute is
        # present. Partial means would silently change the axis definition.
        axes[axis_name] = (
            round(float(np.mean(values)), 2)
            if complete_axis and len(values) == len(attrs) else None
        )

    valid_axes = [v for v in axes.values() if v is not None]
    coverage = round(len(valid_axes) / 6.0, 4)
    mean = round(float(np.mean(valid_axes)), 2) if valid_axes else None
    spread = round(float(max(valid_axes) - min(valid_axes)), 2) if len(valid_axes) >= 2 else None

    sorted_axes = sorted(
        [(k, v) for k, v in axes.items() if v is not None],
        key=lambda item: item[1],
        reverse=True,
    )
    sorted_attrs = sorted(used_attrs.items(), key=lambda item: item[1], reverse=True)
    all_attrs = {
        attr: int(round(float(row[attr])))
        for attr in ATTRIBUTES if pd.notna(row.get(attr))
    }
    elite = [
        {"attribute": key, "rating": value}
        for key, value in sorted(all_attrs.items(), key=lambda item: item[1], reverse=True)
        if value >= 90
    ]

    excel_zones = {
        "peak_radar_axes": [
            {"axis": k, "score": v, "delta_vs_player_mean": round(v - mean, 2)}
            for k, v in sorted_axes[:2]
        ] if mean is not None else [],
        "peak_position_attributes": [
            {"attribute": k, "rating": v} for k, v in sorted_attrs[:5]
        ],
        "elite_90_plus_attributes": elite,
        "archetype": row.get("archetype") if pd.notna(row.get("archetype")) else None,
        "equipped_skills": [
            str(row.get(c)).strip() for c in ABILITY_FIELDS
            if pd.notna(row.get(c)) and str(row.get(c)).strip()
        ],
    }
    weakest = sorted(
        [(k, v) for k, v in axes.items() if v is not None],
        key=lambda item: item[1],
    )
    default_zones = {
        "weak_radar_axes": [
            {"axis": k, "score": v, "delta_vs_player_mean": round(v - mean, 2)}
            for k, v in weakest[:2]
        ] if mean is not None else [],
        "weak_position_attributes": [
            {"attribute": k, "rating": v} for k, v in sorted_attrs[-5:]
        ],
        "sub_70_position_liabilities": [
            {"attribute": k, "rating": v} for k, v in sorted_attrs if v < 70
        ],
    }
    status = "COMPLETE_6_AXIS" if coverage == 1.0 else (
        "PARTIAL_RADAR" if valid_axes else "NO_RADAR_DATA"
    )
    return {
        "position_group": group, "axes": axes, "radar_mean": mean,
        "radar_spread": spread, "coverage": coverage,
        "excel_zones": excel_zones, "default_zones": default_zones,
        "status": status,
    }



def calculate_team_overalls(merged: pd.DataFrame, iteration_scope: Optional[str] = None) -> Dict[str, Any]:
    """Calculate 0-100 unit and Team OVR scores from actual Madden OVRs.

    Unit scores are the mean OVR of the highest-rated configured starter slots.
    Team OVR requires all 11 unit scores. Original relative weights are preserved
    and proportionally normalized by the original sum (102) to an exact 100-point
    allocation. Missing units never become zero and are never renormalized away.
    """
    available_iterations = sorted(merged["iteration"].dropna().astype(str).unique().tolist()) if not merged.empty and "iteration" in merged else []
    selection_required = False
    if iteration_scope is None:
        if "base" in available_iterations:
            iteration_scope = "base"
        elif len(available_iterations) == 1:
            iteration_scope = available_iterations[0]
        elif len(available_iterations) > 1:
            selection_required = True
    scoped = merged
    if iteration_scope is not None and not merged.empty:
        scoped = merged[merged["iteration"].astype(str) == str(iteration_scope)]
    elif selection_required:
        scoped = merged.iloc[0:0]
    team_rows = []
    for abbr, team_name in NFL_TEAMS:
        team = scoped[(scoped["team_short"] == abbr) & (scoped["is_free_agent"].fillna(0) == 0)] if not scoped.empty else scoped
        unit_scores = {}
        unit_counts = {}
        for unit, slots in TEAM_OVR_STARTER_SLOTS.items():
            vals = pd.to_numeric(team.loc[team["position_group"] == unit, "overall"], errors="coerce").dropna().sort_values(ascending=False)
            # Madden OVR is a 0-100 rating. Out-of-range source values are not scored.
            vals = vals[(vals >= 0) & (vals <= 100)]
            unit_counts[unit] = int(len(vals))
            if len(vals) >= slots:
                unit_scores[unit] = round(float(vals.head(slots).mean()), 2)
            else:
                unit_scores[unit] = None
        present = [u for u, score in unit_scores.items() if score is not None]
        present_raw_weight_sum = sum(TEAM_OVR_WEIGHTS_RAW[u] for u in present)
        all_units_present = len(present) == len(TEAM_OVR_WEIGHTS_RAW)
        normalized = dict(TEAM_OVR_WEIGHTS_NORMALIZED)
        # Compute directly from the original positive weights. This is the
        # exact weighted-average form: sum(score * raw_weight) / 102.
        # It avoids using rounded display percentages in the calculation.
        unit_contributions = (
            {u: round(unit_scores[u] * TEAM_OVR_WEIGHTS_RAW[u] / TEAM_OVR_WEIGHT_TOTAL, 6)
             for u in TEAM_OVR_WEIGHTS_RAW}
            if all_units_present else {u: None for u in TEAM_OVR_WEIGHTS_RAW}
        )
        team_ovr = (
            round(sum(unit_scores[u] * TEAM_OVR_WEIGHTS_RAW[u] for u in TEAM_OVR_WEIGHTS_RAW) / TEAM_OVR_WEIGHT_TOTAL, 2)
            if all_units_present else None
        )
        if team_ovr is not None and not (0 <= team_ovr <= 100):
            raise ValueError(f"Calculated Team OVR outside 0-100 for {abbr}: {team_ovr}")
        status = "COMPLETE_11_UNIT" if all_units_present else ("PARTIAL_UNITS" if present else ("SNAPSHOT_SELECTION_REQUIRED" if selection_required else "NO_RATINGS"))
        team_rows.append({            "team_short": abbr, "team_name": team_name, "season": SEASON_DEFAULT,
            "team_overall": team_ovr, "team_overall_status": status,
            "unit_scores": unit_scores, "unit_player_counts": unit_counts,
            "unit_contributions": unit_contributions,
            "raw_weights": dict(TEAM_OVR_WEIGHTS_RAW), "raw_weight_sum": TEAM_OVR_WEIGHT_TOTAL,
            "normalized_weights_present_units": normalized,
            "present_weight_denominator": TEAM_OVR_WEIGHT_TOTAL if all_units_present else None,
            "present_raw_weight_sum": present_raw_weight_sum,
            "normalization_applied": True,
            "calculation_method": "mean of top configured starter-slot Madden OVRs per unit; Team OVR = sum(unit OVR × original raw weight) / 102; all 11 units required; inputs and output constrained to 0-100",
            "starter_slot_assumptions": dict(TEAM_OVR_STARTER_SLOTS),
        })
    # Rank unit scores only against the same unit across NFL teams.
    for unit in TEAM_OVR_STARTER_SLOTS:
        valid = [t for t in team_rows if t["unit_scores"].get(unit) is not None]
        for team in team_rows:
            score = team["unit_scores"].get(unit)
            team.setdefault("unit_ranks", {})[unit] = (
                1 + sum(1 for other in valid if other["unit_scores"][unit] > score)
                if score is not None else None
            )
            team.setdefault("unit_rank_populations", {})[unit] = len(valid)
    return {
        "teams": team_rows,
        "iteration_scope": iteration_scope,
        "available_iterations": available_iterations,
        "snapshot_selection_required": selection_required,
        "raw_weights": dict(TEAM_OVR_WEIGHTS_RAW),
        "raw_weight_sum": TEAM_OVR_WEIGHT_TOTAL,
        "normalized_weights": dict(TEAM_OVR_WEIGHTS_NORMALIZED),
        "normalized_weight_sum": round(sum(TEAM_OVR_WEIGHTS_NORMALIZED.values()), 6),
        "normalization_method": "proportional: raw unit weight / 102 × 100",
        "starter_slot_assumptions": dict(TEAM_OVR_STARTER_SLOTS),
    }


def json_safe(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return None if np.isnan(value) else float(value)
    if pd.isna(value) if not isinstance(value, (dict, list, tuple)) else False:
        return None
    if isinstance(value, (dict, list, tuple)):
        return value
    return value


DDL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS source_runs (
    source_run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_name TEXT NOT NULL,
    source_uri TEXT NOT NULL,
    source_kind TEXT NOT NULL,
    retrieved_at TEXT NOT NULL,
    rows_read INTEGER NOT NULL,
    rows_with_names INTEGER NOT NULL,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS players (
    player_key TEXT PRIMARY KEY,
    player_id TEXT,
    season INTEGER NOT NULL,
    iteration TEXT NOT NULL,
    first_name TEXT,
    last_name TEXT,
    full_name TEXT NOT NULL,
    position TEXT,
    position_group TEXT,
    team_name TEXT,
    team_short TEXT,
    is_free_agent INTEGER,
    age REAL,
    height_inches REAL,
    weight_lbs REAL,
    college TEXT,
    years_pro REAL,
    jersey_num REAL,
    birth_day REAL,
    birth_month REAL,
    birth_year REAL,
    handedness TEXT,
    overall REAL,
    archetype TEXT,
    running_style TEXT,
    canonical_source TEXT,
    canonical_source_uri TEXT,
    retrieved_at TEXT
);

CREATE TABLE IF NOT EXISTS player_attributes (
    player_key TEXT PRIMARY KEY REFERENCES players(player_key) ON DELETE CASCADE,
    """ + ",\n    ".join(f"{a} REAL" for a in ATTRIBUTES) + """
);

CREATE TABLE IF NOT EXISTS player_attribute_ranks (
    player_key TEXT NOT NULL REFERENCES players(player_key) ON DELETE CASCADE,
    attribute_name TEXT NOT NULL,
    position_group TEXT NOT NULL,
    iteration TEXT NOT NULL,
    attribute_rank INTEGER NOT NULL,
    rank_population INTEGER NOT NULL,
    rank_method TEXT NOT NULL,
    PRIMARY KEY (player_key, attribute_name)
);

CREATE TABLE IF NOT EXISTS player_abilities (
    player_key TEXT PRIMARY KEY REFERENCES players(player_key) ON DELETE CASCADE,
    x_factor TEXT,
    ability_1 TEXT, ability_2 TEXT, ability_3 TEXT,
    ability_4 TEXT, ability_5 TEXT, ability_6 TEXT
);

CREATE TABLE IF NOT EXISTS player_radar_profiles (
    player_key TEXT PRIMARY KEY REFERENCES players(player_key) ON DELETE CASCADE,
    position_group TEXT,
    axes_json TEXT NOT NULL,
    radar_mean REAL,
    radar_spread REAL,
    coverage REAL NOT NULL,
    status TEXT NOT NULL,
    excel_zones_json TEXT NOT NULL,
    default_zones_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS source_records (
    source_record_id INTEGER PRIMARY KEY AUTOINCREMENT,
    player_key TEXT NOT NULL,
    source_name TEXT NOT NULL,
    source_uri TEXT NOT NULL,
    retrieved_at TEXT NOT NULL,
    record_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS source_conflicts (
    conflict_id INTEGER PRIMARY KEY AUTOINCREMENT,
    player_key TEXT NOT NULL,
    field_name TEXT NOT NULL,
    chosen_source TEXT NOT NULL,
    chosen_value TEXT,
    other_source TEXT NOT NULL,
    other_value TEXT,
    detected_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS mut_cards (
    mut_card_key TEXT PRIMARY KEY,
    player_name TEXT,
    position TEXT,
    team TEXT,
    card_overall REAL,
    archetype TEXT,
    program TEXT,
    source_name TEXT NOT NULL,
    source_uri TEXT NOT NULL,
    retrieved_at TEXT NOT NULL,
    raw_json TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_players_position ON players(position);
CREATE INDEX IF NOT EXISTS idx_players_team ON players(team_short);
CREATE INDEX IF NOT EXISTS idx_players_overall ON players(overall DESC);
CREATE INDEX IF NOT EXISTS idx_players_free_agent ON players(is_free_agent);
CREATE INDEX IF NOT EXISTS idx_source_records_player ON source_records(player_key);
"""


def row_record(row: pd.Series) -> Dict[str, Any]:
    return {str(k): json_safe(v) for k, v in row.to_dict().items()}


def merge_sources(results: Sequence[SourceResult]) -> Tuple[pd.DataFrame, List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Merge sources by stable player identity. Highest-priority source supplies
    canonical values; lower-priority sources fill blanks only. Disagreements
    are retained in a conflict ledger. MUT.GG rows are not merged here.
    """
    standard = [r for r in results if r.source_name != "mut_gg"]
    mut = [r for r in results if r.source_name == "mut_gg"]

    rows_by_key: Dict[str, Dict[str, Any]] = {}
    conflicts: List[Dict[str, Any]] = []
    raw_records: List[Dict[str, Any]] = []

    for result in sorted(standard, key=lambda r: SOURCE_PRIORITY.get(r.source_name, 80 if r.source_name.startswith("league_station_team_") else 0), reverse=True):
        for _, series in result.frame.iterrows():
            row = row_record(series)
            key = str(row["player_key"])
            full_name = row.get("full_name")
            if pd.isna(full_name) or str(full_name).strip().lower() in ("", "nan", "none", "null"):
                continue
            raw_records.append({
                "player_key": key, "source_name": result.source_name,
                "source_uri": result.source_uri, "retrieved_at": result.retrieved_at,
                "record_json": row,
            })
            if key not in rows_by_key:
                rows_by_key[key] = row
                rows_by_key[key]["canonical_source"] = result.source_name
                rows_by_key[key]["canonical_source_uri"] = result.source_uri
                continue

            chosen = rows_by_key[key]
            for field in METADATA + ABILITY_FIELDS + ATTRIBUTES:
                incoming = row.get(field)
                existing = chosen.get(field)
                if incoming is None or (isinstance(incoming, float) and np.isnan(incoming)):
                    continue
                if existing is None or (isinstance(existing, float) and np.isnan(existing)):
                    chosen[field] = incoming
                elif str(existing) != str(incoming):
                    conflicts.append({
                        "player_key": key, "field_name": field,
                        "chosen_source": chosen.get("canonical_source", "unknown"),
                        "chosen_value": existing,
                        "other_source": result.source_name,
                        "other_value": incoming,
                        "detected_at": utc_now(),
                    })

    merged = pd.DataFrame(list(rows_by_key.values()))
    if not merged.empty:
        merged["player_key"] = merged["player_key"].astype(str)
        # Recompute only from explicit free-agent evidence; a blank team is UNKNOWN.
        merged["team_short"] = merged["team_short"].fillna("").astype(str).str.upper().str.strip()
        raw_team_markers = merged["team_short"].str.replace(r"[^A-Z0-9]+", " ", regex=True).str.strip()
        team_name_markers = merged["team_name"].fillna("").astype(str).str.upper().str.replace(
            r"[^A-Z0-9]+", " ", regex=True
        ).str.strip()
        explicit_markers = raw_team_markers.isin({"FA", "FREE AGENT", "FREE AGENTS"}) | team_name_markers.isin(
            {"FA", "FREE AGENT", "FREE AGENTS"}
        )
        source_flags = pd.to_numeric(merged["is_free_agent"], errors="coerce").fillna(0).gt(0)
        merged["is_free_agent"] = (explicit_markers | source_flags).astype(int)
        merged["position_group"] = merged["position"].map(POSITION_GROUP_MAP)

    # MUT records are serialized separately; no standard roster contamination.
    for result in mut:
        for _, series in result.frame.iterrows():
            row = row_record(series)
            name = str(row.get("full_name") or "")
            card_basis = "|".join([
                name, str(row.get("position")), str(row.get("overall")),
                str(row.get("archetype")), str(row.get("iteration")),
            ])
            card_key = hashlib.sha256(card_basis.encode()).hexdigest()[:24]
            raw_records.append({
                "mut_card": True, "mut_card_key": card_key,
                "source_name": result.source_name, "source_uri": result.source_uri,
                "retrieved_at": result.retrieved_at, "record_json": row,
            })
    return merged, raw_records, conflicts


def calculate_attribute_ranks(merged: pd.DataFrame) -> Dict[str, Dict[str, Dict[str, int]]]:
    """Rank raw attributes within the same position group and iteration only.

    Rank 1 is highest. Ties use minimum rank; missing values are not ranked.
    Returns player_key -> {ranks: {attribute: rank}, populations: {attribute: n}}.
    """
    result: Dict[str, Dict[str, Dict[str, int]]] = {}
    if merged.empty or "player_key" not in merged:
        return result
    if not {"iteration", "position_group"}.issubset(merged.columns):
        return result
    work = merged.reset_index(drop=True)
    for _, group in work.groupby(["iteration", "position_group"], dropna=False, sort=False):
        for attr in ATTRIBUTES:
            values = pd.to_numeric(group[attr], errors="coerce")
            population = int(values.notna().sum())
            if population == 0:
                continue
            ranks = values.rank(method="min", ascending=False, na_option="keep")
            for idx, rank in ranks.dropna().items():
                key = str(group.loc[idx, "player_key"])
                item = result.setdefault(key, {"ranks": {}, "populations": {}})
                item["ranks"][attr] = int(rank)
                item["populations"][attr] = population
    return result


def audit_league_station_team_duplicates(results: Sequence[SourceResult]) -> Dict[str, int]:
    """Count duplicate player identities across the entire League Station team-page set."""
    team_results = [r for r in results if r.source_name.startswith("league_station_team_")]
    id_parts = [r.frame["player_id"].dropna().astype(str) for r in team_results if "player_id" in r.frame]
    key_parts = [r.frame["player_key"].dropna().astype(str) for r in team_results if "player_key" in r.frame]
    all_ids = pd.concat(id_parts, ignore_index=True) if id_parts else pd.Series(dtype=str)
    all_keys = pd.concat(key_parts, ignore_index=True) if key_parts else pd.Series(dtype=str)
    total_rows = sum(len(r.frame) for r in team_results)
    total_ids = sum(int(r.frame["player_id"].notna().sum()) for r in team_results if "player_id" in r.frame)
    total_keys = sum(int(r.frame["player_key"].notna().sum()) for r in team_results if "player_key" in r.frame)
    return {
        "duplicate_player_ids": int(all_ids.duplicated().sum()),
        "duplicate_player_keys": int(all_keys.duplicated().sum()),
        "missing_player_ids": int(total_rows - total_ids),
        "missing_player_keys": int(total_rows - total_keys),
    }


def build_outputs(
    results: Sequence[SourceResult],
    outdir: Path,
    expected_count: int = EXPECTED_BASE_ROSTER,
) -> Dict[str, Any]:
    outdir.mkdir(parents=True, exist_ok=True)
    merged, raw_records, conflicts = merge_sources(results)
    if merged.empty:
        raise RuntimeError("No standard Madden roster records were extracted.")

    db_path = outdir / "madden27_master.db"
    json_path = outdir / "madden27_master.json"
    csv_path = outdir / "madden27_master.csv"
    report_path = outdir / "madden27_validation_report.json"

    conn = sqlite3.connect(db_path)
    conn.executescript(DDL)
    cur = conn.cursor()

    # Clear only this generated database's tables so reruns are deterministic.
    for table in ("source_conflicts", "source_records", "player_radar_profiles",
                  "player_attribute_ranks", "player_abilities", "player_attributes",
                  "players", "mut_cards", "source_runs"):
        cur.execute(f"DELETE FROM {table}")

    for result in results:
        named = int(result.frame["full_name"].fillna("").astype(str).str.strip().ne("").sum())
        cur.execute(
            """INSERT INTO source_runs
               (source_name, source_uri, source_kind, retrieved_at, rows_read, rows_with_names, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (result.source_name, result.source_uri, result.source_kind,
             result.retrieved_at, len(result.frame), named,
             "MUT.GG isolated from standard roster" if result.source_name == "mut_gg" else None),
        )

    json_players: List[Dict[str, Any]] = []
    flat_rows: List[Dict[str, Any]] = []
    radar_status_counts: Dict[str, int] = {}
    attribute_rank_data = calculate_attribute_ranks(merged)

    for _, row in merged.iterrows():
        profile = radar_profile(row)
        radar_status_counts[profile["status"]] = radar_status_counts.get(profile["status"], 0) + 1

        meta_values = []
        for field in [
            "player_key", "player_id", "season", "iteration", "first_name", "last_name",
            "full_name", "position", "position_group", "team_name", "team_short",
            "is_free_agent", "age", "height_inches", "weight_lbs", "college", "years_pro",
            "jersey_num", "birth_day", "birth_month", "birth_year", "handedness",
            "overall", "archetype", "running_style", "canonical_source",
            "canonical_source_uri", "retrieved_at",
        ]:
            meta_values.append(json_safe(row.get(field)))

        cur.execute(
            """INSERT OR REPLACE INTO players (
                player_key, player_id, season, iteration, first_name, last_name,
                full_name, position, position_group, team_name, team_short,
                is_free_agent, age, height_inches, weight_lbs, college, years_pro,
                jersey_num, birth_day, birth_month, birth_year, handedness,
                overall, archetype, running_style, canonical_source,
                canonical_source_uri, retrieved_at
            ) VALUES (""" + ",".join(["?"] * len(meta_values)) + ")", meta_values
        )

        attr_values = [json_safe(row.get(a)) for a in ATTRIBUTES]
        cur.execute(
            "INSERT OR REPLACE INTO player_attributes (player_key, " +
            ", ".join(ATTRIBUTES) + ") VALUES (" +
            ", ".join(["?"] * (1 + len(ATTRIBUTES))) + ")",
            [row["player_key"]] + attr_values,
        )

        ability_values = [json_safe(row.get(a)) for a in ABILITY_FIELDS]
        cur.execute(
            """INSERT OR REPLACE INTO player_abilities
               (player_key, x_factor, ability_1, ability_2, ability_3,
                ability_4, ability_5, ability_6)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            [row["player_key"]] + ability_values,
        )

        cur.execute(
            """INSERT OR REPLACE INTO player_radar_profiles
               (player_key, position_group, axes_json, radar_mean, radar_spread,
                coverage, status, excel_zones_json, default_zones_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                row["player_key"], profile["position_group"],
                json.dumps(profile["axes"], ensure_ascii=False),
                profile["radar_mean"], profile["radar_spread"], profile["coverage"],
                profile["status"],
                json.dumps(profile["excel_zones"], ensure_ascii=False),
                json.dumps(profile["default_zones"], ensure_ascii=False),
            ),
        )

        obj = {
            "player_key": row["player_key"],
            "player_id": json_safe(row.get("player_id")),
            "season": json_safe(row.get("season")),
            "iteration": json_safe(row.get("iteration")),
            "source_iteration_label": json_safe(row.get("source_iteration_label")),
            "full_name": json_safe(row.get("full_name")),
            "position": json_safe(row.get("position")),
            "position_group": profile["position_group"],
            "team_name": json_safe(row.get("team_name")),
            "team_short": json_safe(row.get("team_short")),
            "is_free_agent": bool(row.get("is_free_agent", 0)),
            "overall": json_safe(row.get("overall")),
            "archetype": json_safe(row.get("archetype")),
            "running_style": json_safe(row.get("running_style")),
            "bio": {
                k: json_safe(row.get(k)) for k in
                ("age", "height_inches", "weight_lbs", "college", "years_pro",
                 "jersey_num", "birth_day", "birth_month", "birth_year", "handedness")
            },
            "skills": {
                "x_factor": json_safe(row.get("x_factor")),
                "superstar_abilities": [
                    json_safe(row.get(f"ability_{i}")) for i in range(1, 7)
                    if pd.notna(row.get(f"ability_{i}"))
                ],
            },
            "spider_web": {
                "axes": profile["axes"], "mean": profile["radar_mean"],
                "spread": profile["radar_spread"], "coverage": profile["coverage"],
                "status": profile["status"],
            },
            "excel_zones": profile["excel_zones"],
            "default_zones": profile["default_zones"],
            "attributes_54": {a: json_safe(row.get(a)) for a in ATTRIBUTES},
            "attribute_ranks_by_position": attribute_rank_data.get(str(row["player_key"]), {}).get("ranks", {}),
            "attribute_rank_populations_by_position": attribute_rank_data.get(str(row["player_key"]), {}).get("populations", {}),
            "attribute_rank_scope": "same position_group + same iteration; descending raw Madden attribute; rank 1 is highest; ties use minimum rank",
            "provenance": {
                "canonical_source": json_safe(row.get("canonical_source")),
                "canonical_source_uri": json_safe(row.get("canonical_source_uri")),
                "retrieved_at": json_safe(row.get("retrieved_at")),
            },
        }
        json_players.append(obj)
        rank_item = attribute_rank_data.get(str(row["player_key"]), {})
        for attr, rank_value in rank_item.get("ranks", {}).items():
            cur.execute(
                "INSERT OR REPLACE INTO player_attribute_ranks "
                "(player_key, attribute_name, position_group, iteration, attribute_rank, rank_population, rank_method) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (str(row["player_key"]), attr, str(row["position_group"]), str(row["iteration"]),
                 int(rank_value), int(rank_item["populations"][attr]), "MIN_RANK_DESCENDING"),
            )

        flat = {k: json_safe(row.get(k)) for k in METADATA + ABILITY_FIELDS + ATTRIBUTES}
        flat["player_key"] = row["player_key"]
        flat["source_iteration_label"] = json_safe(row.get("source_iteration_label"))
        flat["position_group"] = profile["position_group"]
        flat["canonical_source"] = row.get("canonical_source")
        flat["canonical_source_uri"] = row.get("canonical_source_uri")
        flat["radar_axes_json"] = json.dumps(profile["axes"], ensure_ascii=False)
        flat["radar_mean"] = profile["radar_mean"]
        flat["radar_spread"] = profile["radar_spread"]
        flat["radar_coverage"] = profile["coverage"]
        flat["radar_status"] = profile["status"]
        flat["excel_zones_json"] = json.dumps(profile["excel_zones"], ensure_ascii=False)
        flat["default_zones_json"] = json.dumps(profile["default_zones"], ensure_ascii=False)
        flat["attribute_ranks_json"] = json.dumps(rank_item.get("ranks", {}), ensure_ascii=False)
        flat["attribute_rank_populations_json"] = json.dumps(rank_item.get("populations", {}), ensure_ascii=False)
        flat_rows.append(flat)

    for record in raw_records:
        if record.get("mut_card"):
            raw = record["record_json"]
            cur.execute(
                """INSERT OR REPLACE INTO mut_cards
                   (mut_card_key, player_name, position, team, card_overall, archetype,
                    program, source_name, source_uri, retrieved_at, raw_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    record["mut_card_key"], raw.get("full_name"), raw.get("position"),
                    raw.get("team_short"), raw.get("overall"), raw.get("archetype"),
                    raw.get("program"), record["source_name"], record["source_uri"],
                    record["retrieved_at"], json.dumps(raw, ensure_ascii=False, default=str),
                ),
            )
        else:
            cur.execute(
                """INSERT INTO source_records
                   (player_key, source_name, source_uri, retrieved_at, record_json)
                   VALUES (?, ?, ?, ?, ?)""",
                (record["player_key"], record["source_name"], record["source_uri"],
                 record["retrieved_at"], json.dumps(record["record_json"], ensure_ascii=False, default=str)),
            )

    for conflict in conflicts:
        cur.execute(
            """INSERT INTO source_conflicts
               (player_key, field_name, chosen_source, chosen_value,
                other_source, other_value, detected_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                conflict["player_key"], conflict["field_name"], conflict["chosen_source"],
                str(conflict["chosen_value"]), conflict["other_source"],
                str(conflict["other_value"]), conflict["detected_at"],
            ),
        )

    conn.commit()
    conn.close()

    flat_df = pd.DataFrame(flat_rows)
    flat_df.to_csv(csv_path, index=False)
    json_path.write_text(json.dumps(json_players, indent=2, ensure_ascii=False, default=str), encoding="utf-8")

    available_iterations = sorted(merged["iteration"].dropna().astype(str).unique().tolist()) if "iteration" in merged else []
    team_reports_by_iteration = {iteration: calculate_team_overalls(merged, iteration_scope=iteration) for iteration in available_iterations}
    team_report = calculate_team_overalls(merged)
    team_json_path = outdir / "madden27_team_overalls.json"
    team_by_iteration_path = outdir / "madden27_team_overalls_by_iteration.json"
    team_csv_path = outdir / "madden27_team_overalls.csv"
    team_json_path.write_text(json.dumps(team_report, indent=2), encoding="utf-8")
    team_by_iteration_path.write_text(json.dumps({"default_iteration_scope": team_report.get("iteration_scope"), "available_iterations": available_iterations, "reports": team_reports_by_iteration}, indent=2), encoding="utf-8")
    team_flat = []
    for tr in team_report["teams"]:
        row_out = {"team_short": tr["team_short"], "team_name": tr["team_name"],
                   "iteration_scope": team_report.get("iteration_scope"),
                   "team_overall": tr["team_overall"], "team_overall_status": tr["team_overall_status"],
                   "present_weight_denominator": tr["present_weight_denominator"],
                   "present_raw_weight_sum": tr["present_raw_weight_sum"],
                   "normalization_applied": tr["normalization_applied"],
                   "raw_weight_sum": tr["raw_weight_sum"]}
        for unit, score in tr["unit_scores"].items():
            row_out[f"{unit}_overall"] = score
            row_out[f"{unit}_player_count"] = tr["unit_player_counts"][unit]
            row_out[f"{unit}_rank"] = tr["unit_ranks"].get(unit)
            row_out[f"{unit}_rank_population"] = tr["unit_rank_populations"].get(unit)
            row_out[f"{unit}_normalized_weight"] = tr["normalized_weights_present_units"].get(unit)
            row_out[f"{unit}_team_ovr_contribution"] = tr["unit_contributions"].get(unit)
        team_flat.append(row_out)
    pd.DataFrame(team_flat).to_csv(team_csv_path, index=False)

    # Coverage checks use actual values only.
    attribute_coverage = {
        attr: int(flat_df[attr].notna().sum()) for attr in ATTRIBUTES
    }
    total = int(len(flat_df))
    ea_base_result = next((r for r in results if r.source_name == "ea_base"), None)
    ea_base_raw = ea_base_result.frame.copy() if ea_base_result is not None else pd.DataFrame()
    ea_rows = sum(len(r.frame) for r in results if r.source_name == "ea_base")
    ea_base_records = int(len(ea_base_raw))
    free_agents = int(ea_base_raw["is_free_agent"].fillna(0).sum()) if ea_base_result is not None and not ea_base_raw.empty else (0 if ea_base_result is not None else None)
    def source_distribution(column):
        if ea_base_raw.empty or column not in ea_base_raw.columns:
            return {}
        return {
            ("[NULL]" if pd.isna(value) else str(value)): int(count)
            for value, count in ea_base_raw[column].value_counts(dropna=False).items()
        }
    ea_base_source_team_id_distribution = source_distribution("ea_source_team_id")
    ea_base_source_team_abbreviation_distribution = source_distribution("ea_source_team_abbreviation")
    ea_base_source_team_label_distribution = source_distribution("ea_source_team_label")
    ea_base_source_free_agent_flag_distribution = source_distribution("source_is_free_agent")
    ea_base_player_ids = ea_base_raw["player_id"].dropna().astype(str) if not ea_base_raw.empty and "player_id" in ea_base_raw else pd.Series(dtype=str)
    ea_base_missing_player_ids = int(ea_base_raw["player_id"].isna().sum()) if not ea_base_raw.empty and "player_id" in ea_base_raw else (ea_base_records if ea_base_result is not None else 0)
    ea_base_missing_names = int(ea_base_raw["full_name"].fillna("").astype(str).str.strip().eq("").sum()) if not ea_base_raw.empty and "full_name" in ea_base_raw else (ea_base_records if ea_base_result is not None else 0)
    ea_base_duplicate_keys = int(ea_base_raw["player_key"].duplicated().sum()) if not ea_base_raw.empty and "player_key" in ea_base_raw else 0
    ea_base_team_counts = {abbr: int((ea_base_raw["team_short"] == abbr).sum()) for abbr, _ in NFL_TEAMS} if not ea_base_raw.empty else {abbr: 0 for abbr, _ in NFL_TEAMS}
    ea_base_position_counts = {str(k): int(v) for k, v in ea_base_raw["position"].fillna("UNKNOWN").astype(str).value_counts().items()} if not ea_base_raw.empty else {}
    ea_base_attribute_coverage = {attr: int(ea_base_raw[attr].notna().sum()) for attr in ATTRIBUTES} if not ea_base_raw.empty else {attr: 0 for attr in ATTRIBUTES}
    ea_base_all_attributes = int(ea_base_raw[ATTRIBUTES].notna().all(axis=1).sum()) if not ea_base_raw.empty else 0
    ea_base_duplicate_ids = int(ea_base_player_ids.duplicated().sum())
    valid_team_codes = {abbr for abbr, _ in NFL_TEAMS}
    ea_base_missing_team_assignments = int(((ea_base_raw["is_free_agent"].fillna(0) == 0) & (ea_base_raw["team_short"].fillna("").astype(str).str.strip() == "")).sum()) if not ea_base_raw.empty else 0
    ea_base_invalid_team_assignments = int(((ea_base_raw["is_free_agent"].fillna(0) == 0) & (~ea_base_raw["team_short"].fillna("").astype(str).isin(valid_team_codes))).sum()) if not ea_base_raw.empty else 0
    ea_base_unclassified_positions = int(ea_base_raw["position_group"].isna().sum()) if not ea_base_raw.empty else 0
    ea_base_unknown_position_values = sorted(ea_base_raw.loc[ea_base_raw["position_group"].isna(), "position"].fillna("UNKNOWN").astype(str).unique().tolist()) if not ea_base_raw.empty else []
    ea_base_teams_covered = sum(1 for count in ea_base_team_counts.values() if count > 0)
    ea_base_iteration_label_ok = ea_base_iteration_labels_valid(ea_base_raw)
    ea_base_rowset_status = ("NOT_IMPORTED" if ea_base_result is None else
        "VERIFIED_COMPLETE" if ea_base_iteration_label_ok and ea_base_records == expected_count and ea_base_player_ids.nunique() == ea_base_records
        and ea_base_missing_player_ids == 0 and ea_base_missing_names == 0 and ea_base_duplicate_ids == 0
        and ea_base_duplicate_keys == 0 and ea_base_teams_covered == 32 and ea_base_missing_team_assignments == 0
        and ea_base_invalid_team_assignments == 0 and ea_base_unclassified_positions == 0 else "INCOMPLETE")
    ea_base_dataset_status = ea_base_rowset_status
    iteration_counts = {
        str(k): int(v) for k, v in flat_df.groupby("iteration").size().to_dict().items()
    } if "iteration" in flat_df else {}
    source_attribute_coverage = {}
    for result in results:
        source_attribute_coverage[result.source_name] = {
            attr: {"non_null": int(result.frame[attr].notna().sum()) if attr in result.frame else 0,
                   "missing": int(len(result.frame) - result.frame[attr].notna().sum()) if attr in result.frame else int(len(result.frame)),
                   "coverage_pct": round(100 * result.frame[attr].notna().sum() / len(result.frame), 2) if attr in result.frame and len(result.frame) else 0.0}
            for attr in ATTRIBUTES
        }
    ls_reported_counts = [int(r.frame["source_reported_player_count"].dropna().iloc[0]) for r in results
                          if r.source_name.startswith("league_station_team_") and "source_reported_player_count" in r.frame
                          and r.frame["source_reported_player_count"].notna().any()]
    ls_attribute_fields_with_data = sorted({attr for r in results if r.source_name.startswith("league_station_team_")
                                             for attr in ATTRIBUTES if attr in r.frame and r.frame[attr].notna().any()})
    ls_missing_attribute_fields = sorted(set(ATTRIBUTES) - set(ls_attribute_fields_with_data))
    ls_page_audit = {}
    for r in results:
        if not r.source_name.startswith("league_station_team_"):
            continue
        ids = r.frame["player_id"].dropna().astype(str) if "player_id" in r.frame else pd.Series(dtype=str)
        keys = r.frame["player_key"].dropna().astype(str) if "player_key" in r.frame else pd.Series(dtype=str)
        reported = int(r.frame["source_reported_player_count"].dropna().iloc[0]) if "source_reported_player_count" in r.frame and r.frame["source_reported_player_count"].notna().any() else None
        ls_page_audit[r.source_name] = {"extracted_rows": int(len(r.frame)), "reported_rows": reported,
            "row_count_matches": reported == len(r.frame) if reported is not None else False,
            "unique_player_ids": int(ids.nunique()), "duplicate_player_ids": int(ids.duplicated().sum()),
            "missing_player_ids": int(len(r.frame) - r.frame["player_id"].notna().sum()) if "player_id" in r.frame else int(len(r.frame)),
            "player_ids_complete": bool("player_id" in r.frame and r.frame["player_id"].notna().all() and ids.nunique() == len(r.frame)),
            "unique_player_keys": int(keys.nunique()), "duplicate_player_keys": int(keys.duplicated().sum()),
            "missing_player_keys": int(len(r.frame) - r.frame["player_key"].notna().sum()) if "player_key" in r.frame else int(len(r.frame)),
            "iteration_values": sorted(r.frame["iteration"].dropna().astype(str).unique().tolist()) if "iteration" in r.frame else []}
    ls_global_duplicate_audit = audit_league_station_team_duplicates(results)
    ls_pages_have_no_duplicates = (
        all(x["duplicate_player_ids"] == 0 and x["duplicate_player_keys"] == 0 for x in ls_page_audit.values())
        and ls_global_duplicate_audit["duplicate_player_ids"] == 0
        and ls_global_duplicate_audit["duplicate_player_keys"] == 0
        and ls_global_duplicate_audit["missing_player_ids"] == 0
        and ls_global_duplicate_audit["missing_player_keys"] == 0
    )
    ls_pages_have_complete_ids = bool(ls_page_audit) and all(
        x["player_ids_complete"] and x["missing_player_keys"] == 0 for x in ls_page_audit.values()
    )
    ls_pages_single_iteration = all(len(x["iteration_values"]) == 1 for x in ls_page_audit.values())
    ls_iteration_sets = {tuple(x["iteration_values"]) for x in ls_page_audit.values()}
    ls_pages_same_iteration = len(ls_iteration_sets) == 1 if ls_page_audit else False
    report = {
        "generated_at": utc_now(),
        "project": "MADDEN NFL 27 — 32-TEAM SPIDER WEB ENGINE",
        "madden_game_version": "Madden NFL 27",
        "roster_season_default": SEASON_DEFAULT,
        "original_13_source_links": SOURCE_PACKAGE_13,
        "expected_base_roster_count": expected_count,
        "actual_merged_standard_player_count_all_snapshots": total,
        "actual_ea_base_roster_count": ea_base_records,
        "difference_vs_expected_base_roster": None,
        "records_by_iteration": iteration_counts,
        "ea_base_source_iteration_labels": sorted({str(v) for r in results if r.source_name == "ea_base" and "source_iteration_label" in r.frame for v in r.frame["source_iteration_label"].dropna().astype(str) if v.strip()}),
        "ea_base_iteration_label_valid": ea_base_iteration_label_ok,
        "ea_base_iteration_scope_rule": "When the requested EA URL explicitly contains iteration=1-base, canonical iteration is set to base from the query; the EA display label is preserved separately as source_iteration_label.",
        "ea_base_rows_extracted": ea_rows,
        "ea_base_dataset_status": ea_base_dataset_status,
        "ea_base_rowset_status": ea_base_rowset_status,
        "ea_base_unique_player_ids": int(ea_base_player_ids.nunique()),
        "ea_base_missing_player_ids": ea_base_missing_player_ids,
        "ea_base_missing_names": ea_base_missing_names,
        "ea_base_duplicate_player_ids": ea_base_duplicate_ids,
        "ea_base_duplicate_player_keys": ea_base_duplicate_keys,
        "ea_base_missing_team_assignments_non_free_agent": ea_base_missing_team_assignments,
        "ea_base_invalid_team_assignments_non_free_agent": ea_base_invalid_team_assignments,
        "ea_base_unclassified_position_count": ea_base_unclassified_positions,
        "ea_base_unknown_position_values": ea_base_unknown_position_values,
        "ea_base_teams_with_player_records": ea_base_teams_covered,
        "ea_base_missing_teams": [abbr for abbr, count in ea_base_team_counts.items() if count == 0],
        "ea_base_player_records_by_team": ea_base_team_counts,
        "ea_base_position_distribution": ea_base_position_counts,
        "ea_base_attribute_non_null_counts": ea_base_attribute_coverage,
        "ea_base_attribute_missing_counts": {attr: int(ea_base_records - ea_base_attribute_coverage[attr]) for attr in ATTRIBUTES},
        "ea_base_players_with_all_54_attributes": ea_base_all_attributes,
        "ea_base_players_with_any_attribute_missing": int(ea_base_records - ea_base_all_attributes),
        "ea_base_free_agent_count": free_agents,
        "ea_base_source_team_id_distribution": ea_base_source_team_id_distribution,
        "ea_base_source_team_abbreviation_distribution": ea_base_source_team_abbreviation_distribution,
        "ea_base_source_team_label_distribution": ea_base_source_team_label_distribution,
        "ea_base_source_free_agent_flag_distribution": ea_base_source_free_agent_flag_distribution,
        "ea_base_free_agent_independent_crosscheck": {"expected_from_recharge_page": 1240, "matches": free_agents == 1240 if ea_base_result is not None else None, "authority": "third-party cross-check only; not a required EA source constraint"},
        "free_agent_count_detected": free_agents,
        "source_row_counts": {r.source_name: len(r.frame) for r in results},
        "source_types": {r.source_name: r.source_kind for r in results},
        "unique_player_keys": int(flat_df["player_key"].nunique()),
        "duplicate_player_keys": int(flat_df["player_key"].duplicated().sum()),
        "radar_status_counts": radar_status_counts,
        "attribute_non_null_counts": attribute_coverage,
        "source_attribute_coverage": source_attribute_coverage,
        "players_with_all_54_attributes": int(flat_df[ATTRIBUTES].notna().all(axis=1).sum()),
        "attribute_ranking_scope": "same position_group + same iteration; descending raw Madden attribute; rank 1 is highest; ties use minimum rank; missing values are unranked",
        "players_with_any_attribute_rank": len(attribute_rank_data),
        "attribute_rank_values_stored": sum(len(v.get("ranks", {})) for v in attribute_rank_data.values()),
        "players_with_any_attribute_missing": int(flat_df[ATTRIBUTES].isna().any(axis=1).sum()),
        "source_conflict_count": len(conflicts),
        "mut_cards_are_separate": True,
        "canonical_team_records": 32,
        "league_station_team_pages_expected": 32,
        "league_station_team_pages_read": sum(1 for r in results if r.source_name.startswith("league_station_team_")),
        "league_station_team_page_rows": sum(len(r.frame) for r in results if r.source_name.startswith("league_station_team_")),
        "league_station_team_page_reported_total": sum(ls_reported_counts),
        "league_station_team_page_total_matches_reported": (sum(ls_reported_counts) == sum(len(r.frame) for r in results if r.source_name.startswith("league_station_team_"))) if ls_reported_counts else None,
        "league_station_attribute_fields_with_data": ls_attribute_fields_with_data,
        "league_station_attribute_fields_with_data_count": len(ls_attribute_fields_with_data),
        "league_station_missing_attribute_fields": ls_missing_attribute_fields,
        "league_station_team_page_audit": ls_page_audit,
        "league_station_team_pages_duplicate_free": ls_pages_have_no_duplicates,
        "league_station_team_pages_global_duplicate_player_ids": ls_global_duplicate_audit["duplicate_player_ids"],
        "league_station_team_pages_global_duplicate_player_keys": ls_global_duplicate_audit["duplicate_player_keys"],
        "league_station_team_pages_missing_player_ids": ls_global_duplicate_audit["missing_player_ids"],
        "league_station_team_pages_missing_player_keys": ls_global_duplicate_audit["missing_player_keys"],
        "league_station_team_pages_player_ids_complete": ls_pages_have_complete_ids,
        "league_station_team_pages_single_iteration": ls_pages_single_iteration,
        "league_station_team_pages_same_iteration": ls_pages_same_iteration,
        "league_station_team_page_reported_counts": {r.source_name: int(r.frame["source_reported_player_count"].dropna().iloc[0]) if "source_reported_player_count" in r.frame and r.frame["source_reported_player_count"].notna().any() else None for r in results if r.source_name.startswith("league_station_team_")},
        "league_station_team_page_count_matches": sum(1 for r in results if r.source_name.startswith("league_station_team_") and "source_reported_player_count" in r.frame and r.frame["source_reported_player_count"].notna().any() and len(r.frame) == int(r.frame["source_reported_player_count"].dropna().iloc[0])),
        "league_station_team_source_names": sorted(r.source_name for r in results if r.source_name.startswith("league_station_team_")),
        "player_records_by_team": {abbr: int((merged["team_short"] == abbr).sum()) for abbr, _ in NFL_TEAMS},
        "teams_with_player_records": sum(1 for abbr, _ in NFL_TEAMS if (merged["team_short"] == abbr).any()),
        "team_overall_iteration_scope": team_report.get("iteration_scope"),
        "team_overall_available_iterations": available_iterations,
        "team_overall_snapshot_selection_required": team_report.get("snapshot_selection_required", False),
        "team_overall_raw_weight_sum": team_report["raw_weight_sum"],
        "team_overall_raw_weights": team_report["raw_weights"],
        "team_overall_starter_slot_assumptions": team_report["starter_slot_assumptions"],
        "team_overall_status_counts": {s: sum(1 for t in team_report["teams"] if t["team_overall_status"] == s) for s in sorted({t["team_overall_status"] for t in team_report["teams"]})},
        "team_overall_calculation": "Team OVR = sum(unit OVR × original raw weight) / 102; mathematically equivalent to a weighted average with effective weights totaling 100%; all 11 units required; every unit input and final rating must be 0-100; each calculation uses one selected Madden iteration only and never combines snapshots",
        "team_overall_weights_approved": TEAM_OVR_WEIGHTS_APPROVED,
        "team_overall_normalized_weights": team_report["normalized_weights"],
        "team_overall_normalized_weight_sum": team_report["normalized_weight_sum"],
        "team_overall_normalization_method": team_report["normalization_method"],
        "team_overall_rating_range": [0, 100],
        "warnings": [],
    }
    ea_base_source_present = any(r.source_name == "ea_base" for r in results)
    report["ea_base_source_present"] = ea_base_source_present
    report["difference_vs_expected_base_roster"] = (ea_base_records - expected_count) if ea_base_source_present else None
    if ea_base_source_present and ea_base_dataset_status != "VERIFIED_COMPLETE":
        report["warnings"].append("EA base player dataset audit is INCOMPLETE. Check row count, unique player IDs, all 32 team assignments, and non-free-agent team assignments before treating the dataset as complete.")
    if ea_base_source_present and ea_base_records != expected_count:
        report["warnings"].append(
            f"EA base roster contains {ea_base_records} merged records, not target {expected_count}; "
            "do not label this a complete roster. Other snapshots are counted separately."
        )
    if ea_rows and ea_rows != expected_count:
        report["warnings"].append(
            f"EA base extraction returned {ea_rows} rows, not {expected_count}."
        )
    ls_team_pages_read = report["league_station_team_pages_read"]
    if ls_team_pages_read and ls_team_pages_read != 32:
        report["warnings"].append(f"Only {ls_team_pages_read}/32 League Station team pages were read; 32-team coverage is incomplete.")
    for result in results:
        if result.source_name.startswith("league_station_team_") and "source_reported_player_count" in result.frame and result.frame["source_reported_player_count"].notna().any():
            reported = int(result.frame["source_reported_player_count"].dropna().iloc[0])
            if len(result.frame) != reported:
                report["warnings"].append(f"{result.source_name}: extracted {len(result.frame)} rows but page reports {reported}; source table coverage mismatch.")
    if team_report["normalized_weight_sum"] != 100.0:
        report["warnings"].append("TEAM OVR WEIGHT ERROR: normalized effective weights do not total exactly 100. Team OVR calculations must be treated as invalid.")
    if team_report.get("snapshot_selection_required"):
        report["warnings"].append("Multiple Madden rating iterations are present and no base iteration is available. Team OVR is blocked until one iteration is selected; snapshots are never combined.")
    if any(t["team_overall_status"] == "PARTIAL_UNITS" for t in team_report["teams"]):
        report["warnings"].append("One or more team overall scores are unavailable because required unit starter-slot OVR groups are incomplete. Partial-unit normalization is prohibited.")
    if ea_base_source_present and free_agents == 0:
        report["warnings"].append(
            "No explicit free-agent markers were detected in the EA base snapshot; blank team assignments remain UNKNOWN, not free agents."
        )
    if report["players_with_all_54_attributes"] < total:
        report["warnings"].append(
            "Some players have missing attributes. Missing values were preserved as NULL."
        )
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def render_radar(
    player: Dict[str, Any],
    output_path: Path,
    comparison: Optional[Dict[str, Any]] = None,
) -> None:
    if plt is None:
        raise RuntimeError("matplotlib is not installed; install it to render radar charts.")
    records = [player] + ([comparison] if comparison else [])
    group = player.get("position_group")
    if group not in RADAR_AXES:
        raise ValueError(f"Unsupported/unmapped position group: {group}")
    labels = list(RADAR_AXES[group].keys())
    values_list = []
    for rec in records:
        axes = rec.get("spider_web", {}).get("axes", {})
        vals = [axes.get(label) for label in labels]
        if any(v is None for v in vals):
            raise ValueError(f"{rec.get('full_name')} has incomplete radar axes; refusing to draw false zeroes.")
        values_list.append(vals)

    angles = np.linspace(0, 2 * np.pi, len(labels), endpoint=False).tolist()
    closed_angles = angles + angles[:1]
    fig, ax = plt.subplots(figsize=(7, 7), subplot_kw={"polar": True})
    for rec, vals in zip(records, values_list):
        closed = vals + vals[:1]
        ax.plot(closed_angles, closed, linewidth=2, label=rec.get("full_name", "Player"))
        ax.fill(closed_angles, closed, alpha=0.12)
    ax.set_ylim(0, 100)
    ax.set_xticks(angles)
    ax.set_xticklabels(labels)
    ax.set_yticks([20, 40, 60, 80, 100])
    ax.set_title(f"Madden 27 Player Profile — {player.get('full_name')}")
    ax.legend(loc="upper right", bbox_to_anchor=(1.35, 1.12))
    fig.tight_layout()
    fig.savefig(output_path, dpi=200)
    plt.close(fig)


def parse_source_arg(value: str) -> Tuple[str, str]:
    if "=" not in value:
        raise argparse.ArgumentTypeError("Source must be NAME=URL_OR_FILE")
    name, uri = value.split("=", 1)
    name = name.strip().lower()
    uri = uri.strip()
    if not name or not uri:
        raise argparse.ArgumentTypeError("Source name and URL/file are required.")
    return name, uri


def main() -> int:
    parser = argparse.ArgumentParser(description="Reconstruct Madden NFL 27 player ratings and radar database.")
    parser.add_argument(
        "--source", action="append", type=parse_source_arg, default=[],
        help="Source in NAME=URL_OR_FILE format. Repeat for each source.",
    )
    parser.add_argument("--use-default-sources", action="store_true",
                        help="Attempt EA, Madden ratings sites, and all 32 League Station team roster pages.")
    parser.add_argument("--use-league-station-32-team-rosters", action="store_true",
                        help="Import the 32 team-specific League Station Madden 27 roster tables as a separate snapshot.")
    parser.add_argument("--outdir", default="madden27_output")
    parser.add_argument("--expected-count", type=int, default=EXPECTED_BASE_ROSTER)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--skip-mut", action="store_true",
                        help="Skip MUT.GG. MUT is separate from standard roster data regardless.")
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args()

    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(message)s",
    )

    sources = dict(args.source)
    league_station_hub_snapshot = None
    if args.use_league_station_32_team_rosters:
        try:
            hub_response = requests.get(
                "https://www.leaguestation.com/madden/ratings?week=launch",
                headers={"User-Agent": "Mozilla/5.0 (compatible; Madden27SpiderWebEngine/1.0)"},
                timeout=args.timeout,
            )
            hub_response.raise_for_status()
            league_station_hub_snapshot = parse_league_station_hub_snapshot(hub_response.text)
            LOG.info("League Station hub current snapshot: %s", league_station_hub_snapshot["iteration"])
        except Exception as exc:
            LOG.error("League Station hub snapshot verification failed: %s", exc)
    if args.use_default_sources:
        for name, uri in DEFAULT_SOURCES.items():
            if args.skip_mut and name == "mut_gg":
                continue
            sources.setdefault(name, uri)
    if args.use_league_station_32_team_rosters:
        for abbr, uri in LEAGUE_STATION_TEAM_URLS.items():
            sources.setdefault(f"league_station_team_{abbr}", uri)
    if not sources:
        parser.error("Provide at least one --source NAME=URL_OR_FILE, --use-default-sources, or --use-league-station-32-team-rosters.")

    results: List[SourceResult] = []
    failures: Dict[str, str] = {}
    for name, uri in sources.items():
        try:
            LOG.info("Extracting %s from %s", name, uri)
            result = read_source(name, uri, timeout=args.timeout)
            LOG.info("%s: extracted %d structured rows (%s)", name, len(result.frame), result.source_kind)
            expanded_results = expand_league_station_combined_capture(result)
            results.extend(expanded_results)
            if len(expanded_results) > 1 or (expanded_results and expanded_results[0].source_name != name):
                LOG.info("%s: split into %d independently audited team captures", name, len(expanded_results))
        except Exception as exc:
            failures[name] = f"{type(exc).__name__}: {exc}"
            LOG.error("%s extraction failed: %s", name, failures[name])

    if not results:
        LOG.error("No source produced structured records. No database was fabricated.")
        print(json.dumps({"source_failures": failures}, indent=2))
        return 2

    report = build_outputs(results, Path(args.outdir), expected_count=args.expected_count)
    report["league_station_hub_snapshot"] = league_station_hub_snapshot
    report["league_station_team_pages_match_hub_snapshot"] = league_station_pages_match_hub_snapshot(
        league_station_hub_snapshot.get("iteration") if league_station_hub_snapshot else None,
        report.get("league_station_team_page_audit", {}),
    )
    if args.use_league_station_32_team_rosters and league_station_hub_snapshot is None:
        failures["league_station_hub"] = "Current hub week/date could not be verified."
    report["source_failures"] = failures
    report_path = Path(args.outdir) / "madden27_validation_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(json.dumps(report, indent=2))
    print("\nOUTPUT FILES")
    print(f"  SQLite: {Path(args.outdir) / 'madden27_master.db'}")
    print(f"  JSON:   {Path(args.outdir) / 'madden27_master.json'}")
    print(f"  CSV:    {Path(args.outdir) / 'madden27_master.csv'}")
    print(f"  Audit:  {report_path}")
    print(f"  Team OVR JSON: {Path(args.outdir) / 'madden27_team_overalls.json'}")
    print(f"  Team OVR by iteration: {Path(args.outdir) / 'madden27_team_overalls_by_iteration.json'}")
    print(f"  Team OVR CSV:  {Path(args.outdir) / 'madden27_team_overalls.csv'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())