from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "data" / "third_party" / "ea_launch_mirror_2365.csv"
AUDIT_PATH = ROOT / "data" / "third_party" / "ea_launch_mirror_2365.audit.json"
HTML_PATH = ROOT / "Madden27_Spider_Web_Engine.html"


def test_partial_mirror_rowset_and_identity():
    with CSV_PATH.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 2365
    ids = [row["player_id"] for row in rows]
    assert all(ids)
    assert len(ids) == len(set(ids))
    assert all(row["full_name"].strip() for row in rows)
    assert all(row["overall"].strip() for row in rows)


def test_partial_mirror_team_coverage_and_free_agents():
    with CSV_PATH.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    teams = Counter(row["team_short"] for row in rows)
    assert len(teams) == 32
    assert sum(teams.values()) == 2365
    assert all(team for team in teams)
    assert all(count in (73, 74) for count in teams.values())
    assert sum(1 for row in rows if row["team_short"].strip() == "") == 0


def test_partial_mirror_iteration_and_missing_long_snap_are_explicit():
    with CSV_PATH.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
        fields = set(reader.fieldnames or [])
    assert {row["iteration"] for row in rows} == {"Launch Ratings"}
    assert "long_snap_rating" not in fields
    audit = json.loads(AUDIT_PATH.read_text(encoding="utf-8"))
    assert audit["data_status"] == "INCOMPLETE_PARTIAL_THIRD_PARTY"
    assert audit["official_ea_base_status"] == "NOT_IMPORTED"
    assert audit["row_count"] == 2365
    assert audit["shortfall_vs_ea_reference"] == 746
    assert audit["free_agent_rows"] == 0


def test_ui_auto_loads_partial_input_and_blocks_team_calculations():
    html = HTML_PATH.read_text(encoding="utf-8")
    assert "./data/third_party/ea_launch_mirror_2365.csv" in html
    assert "PARTIAL THIRD-PARTY" in html
    assert "partialDataset&&$('mode').value==='team'" in html
    assert "UNKNOWN_NO_VERIFIED_INJURY_REPORT" in html
