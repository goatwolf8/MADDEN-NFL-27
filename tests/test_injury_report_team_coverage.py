import unittest

import pandas as pd
from madden27_live_data_pull import NFL_TEAMS, audit_weekly_injury_page_coverage, nfl_injury_url_matches, nfl_injury_redirect_is_prior_week, official_injury_report_is_imported, parse_weekly_injury_page, scheduled_team_scope_from_games, normalize_nfl_team_code


def injury_html(team_codes):
    parts = ["<!doctype html><html><body>"]
    for code in team_codes:
        parts.append(
            f"<h2>{NFL_TEAMS[code]}</h2>"
            "<table><thead><tr><th>Player</th><th>Pos</th><th>Injury</th></tr></thead>"
            "<tbody><tr><td>No players reported</td><td></td><td></td></tr></tbody></table>"
        )
    parts.append("</body></html>")
    return "".join(parts)


class InjuryReportCoverageTests(unittest.TestCase):
    def test_official_injury_redirect_must_preserve_exact_season_week_path(self):
        requested = "https://www.nfl.com/injuries/league/2026/reg14"
        self.assertTrue(nfl_injury_url_matches(requested, requested))
        self.assertFalse(nfl_injury_url_matches(
            requested, "https://www.nfl.com/injuries/league/2025/reg14"
        ))
        self.assertFalse(nfl_injury_url_matches(
            requested, "https://example.com/injuries/league/2026/reg14"
        ))

    def test_prior_week_redirect_means_requested_report_is_not_published_yet(self):
        requested = "https://www.nfl.com/injuries/league/2026/reg16"
        self.assertTrue(nfl_injury_redirect_is_prior_week(
            requested, "https://www.nfl.com/injuries/league/2026/reg15"
        ))
        self.assertFalse(nfl_injury_redirect_is_prior_week(
            requested, "https://www.nfl.com/injuries/league/2026/reg16"
        ))
        self.assertFalse(nfl_injury_redirect_is_prior_week(
            requested, "https://www.nfl.com/injuries/league/2026/reg17"
        ))
        self.assertFalse(nfl_injury_redirect_is_prior_week(
            requested, "https://www.nfl.com/injuries/league/2025/reg15"
        ))
        self.assertFalse(nfl_injury_redirect_is_prior_week(
            requested, "https://www.nfl.com/injuries/league/2026/post15"
        ))

    def test_all_32_team_tables_pass_even_when_team_has_no_player_rows(self):
        audit = audit_weekly_injury_page_coverage(injury_html(sorted(NFL_TEAMS)))
        self.assertEqual(audit["team_table_count"], 32)
        self.assertTrue(audit["all_32_team_tables_present"])
        self.assertTrue(audit["all_expected_team_reports_present"])
        self.assertEqual(audit["missing_teams"], [])

    def test_week14_schedule_scope_excludes_bye_teams_and_normalizes_rams_code(self):
        games = pd.DataFrame({
            "season": [2026] * 15,
            "game_type": ["REG"] * 15,
            "week": [14] * 15,
            "away_team": ["TB", "NO", "KC", "ATL", "TEN", "CHI", "DEN", "IND", "HOU", "LAC", "NYG", "LA", "BUF", "PIT", "MIN"],
            "home_team": ["BAL", "CAR", "CIN", "CLE", "DET", "MIA", "NYJ", "PHI", "WAS", "LV", "SEA", "SF", "GB", "JAX", "NE"],
        })
        scope = scheduled_team_scope_from_games(games, 2026, "REG", 14)
        self.assertEqual(scope["scheduled_team_count"], 30)
        self.assertEqual(scope["bye_teams"], ["ARI", "DAL"])
        self.assertIn("LAR", scope["scheduled_teams"])
        self.assertEqual(normalize_nfl_team_code("LA"), "LAR")

    def test_thirty_scheduled_team_reports_pass_when_two_teams_are_on_bye(self):
        expected = sorted(set(NFL_TEAMS) - {"ARI", "DAL"})
        audit = audit_weekly_injury_page_coverage(injury_html(expected), expected)
        self.assertEqual(audit["team_table_count"], 30)
        self.assertTrue(audit["all_expected_team_reports_present"])
        self.assertFalse(audit["all_32_team_tables_present"])
        self.assertEqual(audit["missing_teams"], [])
        self.assertEqual(audit["bye_teams"], ["ARI", "DAL"])

    def test_missing_scheduled_team_is_still_a_coverage_failure(self):
        expected = sorted(set(NFL_TEAMS) - {"ARI", "DAL"})
        actual = [team for team in expected if team != "BUF"]
        audit = audit_weekly_injury_page_coverage(injury_html(actual), expected)
        self.assertFalse(audit["all_expected_team_reports_present"])
        self.assertEqual(audit["missing_teams"], ["BUF"])

    def test_explicit_no_injuries_reported_text_counts_as_team_coverage(self):
        html = (
            "<!doctype html><html><body>"
            "<h2>Buffalo Bills</h2><p>No Injuries Reported</p>"
            "</body></html>"
        )
        audit = audit_weekly_injury_page_coverage(html)
        self.assertIn("BUF", audit["teams_with_tables"])
        self.assertEqual(audit["team_table_count"], 1)
        self.assertNotIn("BUF", audit["missing_teams"])

    def test_no_injuries_message_is_not_imported_as_a_fake_player(self):
        html = (
            "<!doctype html><html><body><h2>Buffalo Bills</h2>"
            "<table><thead><tr><th>Player</th><th>Pos</th><th>Injury</th></tr></thead>"
            "<tbody><tr><td>No Injuries Reported</td><td></td><td></td></tr></tbody></table>"
            "</body></html>"
        )
        rows = parse_weekly_injury_page(html, "https://www.nfl.com/injuries/league/2026/reg14", "NFL.com_OFFICIAL")
        self.assertEqual(rows, [])

    def test_no_injury_text_with_extra_whitespace_is_recognized(self):
        html = (
            "<!doctype html><html><body><h2>Buffalo Bills</h2>"
            "<p>No   Injuries\nReported</p>"
            "<table><thead><tr><th>Player</th><th>Pos</th><th>Injury</th></tr></thead>"
            "<tbody><tr><td>  no   injuries reported  </td><td></td><td></td></tr></tbody></table>"
            "</body></html>"
        )
        coverage = audit_weekly_injury_page_coverage(html)
        rows = parse_weekly_injury_page(
            html, "https://www.nfl.com/injuries/league/2026/reg14", "NFL.com_OFFICIAL"
        )
        self.assertIn("BUF", coverage["teams_with_no_injuries_reported"])
        self.assertEqual(rows, [])

    def test_empty_team_table_does_not_count_as_a_report(self):
        html = (
            "<!doctype html><html><body><h2>Buffalo Bills</h2>"
            "<table><thead><tr><th>Player</th><th>Pos</th><th>Injury</th></tr></thead></table>"
            "</body></html>"
        )
        audit = audit_weekly_injury_page_coverage(html)
        self.assertNotIn("BUF", audit["teams_with_tables"])
        self.assertIn("BUF", audit["missing_teams"])

    def test_complete_explicit_no_injury_report_counts_as_imported_without_player_rows(self):
        coverage = {"all_expected_team_reports_present": True}
        self.assertTrue(official_injury_report_is_imported([], coverage))

    def test_complete_scheduled_team_report_is_imported_even_when_bye_teams_are_absent(self):
        coverage = {"all_expected_team_reports_present": True, "bye_teams": ["ARI", "DAL"]}
        self.assertTrue(official_injury_report_is_imported([], coverage))

    def test_partial_injury_report_does_not_count_as_imported(self):
        coverage = {"all_expected_team_reports_present": False}
        self.assertFalse(official_injury_report_is_imported([{"player": "Player"}], coverage))

    def test_partial_empty_injury_report_does_not_count_as_imported(self):
        coverage = {"all_expected_team_reports_present": False}
        self.assertFalse(official_injury_report_is_imported([], coverage))

    def test_missing_team_table_is_reported(self):
        teams = sorted(NFL_TEAMS)
        teams.remove("BUF")
        audit = audit_weekly_injury_page_coverage(injury_html(teams))
        self.assertEqual(audit["team_table_count"], 31)
        self.assertFalse(audit["all_32_team_tables_present"])
        self.assertEqual(audit["missing_teams"], ["BUF"])


if __name__ == "__main__":
    unittest.main()
