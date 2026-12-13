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

    def test_ui_does_not_label_stale_roster_or_injury_audit_verified(self):
        html = Path("Madden27_Spider_Web_Engine.html").read_text(encoding="utf-8")
        self.assertIn("rosterAssetAgeHours<=rosterMaxAgeHours", html)
        self.assertIn("injuryAgeHours<=30", html)
        self.assertIn("h.roster_asset_freshness_confirmed", html)
        self.assertIn("h.official_injury_report_32_team_coverage", html)
        self.assertIn("rosterFileMatches", html)
        self.assertIn("injuryFileMatches", html)


if __name__ == "__main__":
    unittest.main()
