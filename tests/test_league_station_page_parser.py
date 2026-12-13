import tempfile
import unittest
from pathlib import Path
from madden27_spider_web_engine import read_source, SourceResult, audit_league_station_team_duplicates, parse_league_station_hub_snapshot, league_station_pages_match_hub_snapshot

HTML='''<!doctype html><html><body>
<h1>Cincinnati Bengals Madden 27 Player Ratings</h1>
<p>2 players rated · Average overall 80.0</p>
<p>Updated after the Week 12 ratings update, Dec 4, 2026</p>
<table><thead><tr><th>Player</th><th>Pos</th><th>OVR (Overall)</th><th>SPD (Speed)</th><th>IMP (Impact Blocking)</th></tr></thead>
<tbody>
<tr><td><a href="/madden/players/12345/ja-marr-chase">Ja'Marr Chase</a></td><td>WR</td><td>99</td><td>96</td><td>46</td></tr>
<tr><td><a href="/madden/players/67890/tee-higgins">Tee Higgins</a></td><td>WR</td><td>89</td><td>90</td><td>44</td></tr>
</tbody></table></body></html>'''

class LeagueStationPageParserTests(unittest.TestCase):
    def test_team_page_extracts_players_team_snapshot_and_reported_count(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'bengals.html'; path.write_text(HTML)
            result=read_source('league_station_team_CIN',str(path))
        self.assertEqual(len(result.frame),2)
        self.assertEqual(set(result.frame['team_short']),{'CIN'})
        self.assertEqual(set(result.frame['iteration']),{'week_12_2026_12_04'})
        self.assertEqual(set(result.frame['player_id'].astype(str)),{'12345','67890'})
        self.assertEqual(set(result.frame['source_reported_player_count']),{2})
        self.assertEqual(result.frame.iloc[0]['overall'],99)
        self.assertEqual(result.frame.iloc[0]['speed_rating'],96)
        self.assertEqual(result.frame.iloc[0]['impact_blocking_rating'],46)


    def test_team_page_extracts_current_week13_snapshot_date(self):
        current_html = HTML.replace(
            "Updated after the Week 12 ratings update, Dec 4, 2026",
            "Updated after the Week 13 ratings update, Dec 11, 2026",
        )
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "bengals.html"
            path.write_text(current_html)
            result = read_source("league_station_team_CIN", str(path))
        self.assertEqual(set(result.frame["iteration"]), {"week_13_2026_12_11"})
        self.assertEqual(len(result.frame), 2)


    def test_team_page_rejects_truncated_table_when_reported_count_is_higher(self):
        truncated = HTML.replace("2 players rated", "58 players rated")
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "bengals.html"
            path.write_text(truncated)
            with self.assertRaisesRegex(ValueError, "extracted 2 player rows.*reports 58"):
                read_source("league_station_team_CIN", str(path))

    def test_team_page_rejects_missing_published_count(self):
        no_count = HTML.replace("2 players rated · Average overall 80.0", "Average overall 80.0")
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "bengals.html"
            path.write_text(no_count)
            with self.assertRaisesRegex(ValueError, "did not expose one unambiguous"):
                read_source("league_station_team_CIN", str(path))

    def test_team_page_rejects_unverified_snapshot_date(self):
        no_date = HTML.replace("Updated after the Week 12 ratings update, Dec 4, 2026", "Ratings updated recently")
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "bengals.html"
            path.write_text(no_date)
            with self.assertRaisesRegex(ValueError, "snapshot week/date is unverified"):
                read_source("league_station_team_CIN", str(path))


    def test_team_page_set_detects_cross_team_duplicate_player_ids_and_keys(self):
        import pandas as pd
        first = SourceResult(
            "league_station_team_CIN", "https://example.test/cin", "html_table",
            pd.DataFrame([
                {"player_id": "123", "player_key": "id:123", "full_name": "Player One"},
                {"player_id": "456", "player_key": "id:456", "full_name": "Player Two"},
            ]), "2026-12-11T00:00:00+00:00",
        )
        second = SourceResult(
            "league_station_team_PIT", "https://example.test/pit", "html_table",
            pd.DataFrame([
                {"player_id": "123", "player_key": "id:123", "full_name": "Player One"},
            ]), "2026-12-11T00:00:00+00:00",
        )
        self.assertEqual(
            audit_league_station_team_duplicates([first, second]),
            {"duplicate_player_ids": 1, "duplicate_player_keys": 1, "missing_player_ids": 0, "missing_player_keys": 0},
        )


    def test_team_page_set_counts_missing_player_ids_and_keys(self):
        import pandas as pd
        page = SourceResult(
            "league_station_team_CIN", "https://example.test/cin", "html_table",
            pd.DataFrame([
                {"player_id": "123", "player_key": "id:123", "full_name": "Player One"},
                {"player_id": None, "player_key": "id:456", "full_name": "Player Two"},
            ]), "2026-12-11T00:00:00+00:00",
        )
        self.assertEqual(
            audit_league_station_team_duplicates([page]),
            {"duplicate_player_ids": 0, "duplicate_player_keys": 0, "missing_player_ids": 1, "missing_player_keys": 0},
        )


    def test_hub_snapshot_parser_extracts_week_and_date(self):
        result = parse_league_station_hub_snapshot(
            "The 50 highest-rated players after the Week 13 ratings update, Dec 11, 2026."
        )
        self.assertEqual(result["iteration"], "week_13_2026_12_11")

    def test_team_pages_must_match_hub_snapshot_across_all_32_teams(self):
        from madden27_spider_web_engine import LEAGUE_STATION_TEAM_URLS
        matching = {f"league_station_team_{abbr}": {"iteration_values": ["week_13_2026_12_11"]} for abbr in LEAGUE_STATION_TEAM_URLS}
        stale = dict(matching)
        stale["league_station_team_WAS"] = {"iteration_values": ["week_12_2026_12_04"]}
        self.assertTrue(league_station_pages_match_hub_snapshot("week_13_2026_12_11", matching))
        self.assertFalse(league_station_pages_match_hub_snapshot("week_13_2026_12_11", stale))
        self.assertFalse(league_station_pages_match_hub_snapshot(None, matching))
        self.assertFalse(league_station_pages_match_hub_snapshot("week_13_2026_12_11", dict(list(matching.items())[:31])))
        wrong_team_set = dict(matching)
        wrong_team_set["league_station_team_FAKE"] = wrong_team_set.pop("league_station_team_WAS")
        self.assertFalse(league_station_pages_match_hub_snapshot("week_13_2026_12_11", wrong_team_set))

if __name__=='__main__': unittest.main()
