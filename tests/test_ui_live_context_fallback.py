import unittest
from pathlib import Path


class UILiveContextFallbackTests(unittest.TestCase):
    def test_partial_madden_fallback_still_loads_live_nfl_context(self):
        html = Path("Madden27_Spider_Web_Engine.html").read_text(encoding="utf-8")
        start = html.index("async function autoLoadData()")
        end = html.index("\nfunction ", start + 10)
        function = html[start:end]
        partial_load = function.index("applyPlayerData(parseCSV(csv)")
        live_context_load = function.index("await loadLiveNflContext()", partial_load)
        self.assertGreater(live_context_load, partial_load)
        self.assertNotIn("return;", function[partial_load:live_context_load])

    def test_ui_does_not_infer_free_agent_status_from_missing_team(self):
        html = Path("Madden27_Spider_Web_Engine.html").read_text(encoding="utf-8")
        self.assertIn("explicitFreeAgentLabel", html)
        self.assertIn("'FREE AGENT','FREE AGENTS'", html)
        self.assertNotIn("||!q.team_short", html)
        self.assertIn("partialDataset=/PARTIAL|INCOMPLETE/i", html)

    def test_bye_teams_are_not_shown_as_missing_injury_reports(self):
        html = Path("Madden27_Spider_Web_Engine.html").read_text(encoding="utf-8")
        self.assertIn("BYE_WEEK_NO_REPORT_EXPECTED", html)
        self.assertIn("BYE WEEK — no official injury report expected", html)
        self.assertIn("byeTeams=h.official_injury_report_bye_teams||coverage.bye_teams||[]", html)
        self.assertIn("scheduled teams;", html)
        self.assertNotIn("injury report covers all 32 teams", html)

    def test_master_output_requires_fresh_full_ea_and_free_agent_audit(self):
        html = Path("Madden27_Spider_Web_Engine.html").read_text(encoding="utf-8")
        self.assertIn("madden27_validation_report.json", html)
        self.assertIn("ea_base_dataset_status==='VERIFIED_COMPLETE'", html)
        self.assertIn("freeAgentAudit.exact_one_to_one_match===true", html)
        self.assertIn("freeAgentAudit.classification_authorized===true", html)
        self.assertIn("ea_base_free_agent_count)===1240", html)
        self.assertIn("teamOvrVerified", html)
        self.assertIn("reportAgeHours<=30", html)
        self.assertIn("League Station weekly snapshot remains separate and is not substituted", html)
        self.assertIn("madden27_ea_week13_import/madden27_master.json", html)
        self.assertIn("week_13_2026_12_11", html)
        self.assertIn("week13Rows.length===1979", html)
        self.assertIn("[INCOMPLETE] Madden output loaded", html)
        self.assertIn("applyPlayerData(allRows,dataSourceLabel,teamData)", html)
        self.assertIn('id="sourceStatus"', html)
        self.assertIn("loadedDataSourceLabel=String(label||'')", html)

    def test_ui_does_not_label_stale_roster_or_injury_audit_verified(self):
        html = Path("Madden27_Spider_Web_Engine.html").read_text(encoding="utf-8")
        self.assertIn("rosterAssetAgeHours<=rosterMaxAgeHours", html)
        self.assertIn("injuryAgeHours<=30", html)
        self.assertIn("h.roster_asset_freshness_confirmed", html)
        self.assertIn("h.official_injury_report_32_team_coverage", html)
        self.assertIn("rosterFileMatches", html)
        self.assertIn("rosterCoverageMatches=TEAMS.every", html)
        self.assertIn("injuryFileMatches", html)
        self.assertIn("injuryScopeMatches", html)
        self.assertIn("officialSource.final_url_matches_requested===true", html)
        self.assertIn("teams_with_no_injuries_reported", html)
        self.assertIn("NO_INJURIES_REPORTED", html)


if __name__ == "__main__":
    unittest.main()
