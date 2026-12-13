import unittest

from madden27_live_data_pull import parse_weekly_injury_page


class WeeklyInjuryStatusColumnTests(unittest.TestCase):
    def test_game_status_does_not_reuse_practice_status(self):
        html = """<!doctype html><html><body>
        <h2>Minnesota Vikings</h2>
        <table>
          <thead><tr><th>Player</th><th>Position</th><th>Injury</th>
          <th>Practice Status</th><th>Game Status</th></tr></thead>
          <tbody><tr><td>Jordan Addison</td><td>WR</td><td>Thumb</td>
          <td>Full Participation in Practice</td><td>Questionable</td></tr></tbody>
        </table></body></html>"""
        rows = parse_weekly_injury_page(html, "https://www.nfl.com/injuries/league/2026/reg14", "NFL.com_OFFICIAL")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["practice_status"], "Full Participation in Practice")
        self.assertEqual(rows[0]["game_status"], "Questionable")

    def test_missing_game_status_stays_blank(self):
        html = """<!doctype html><html><body>
        <h2>Minnesota Vikings</h2>
        <table>
          <thead><tr><th>Player</th><th>Position</th><th>Practice Status</th></tr></thead>
          <tbody><tr><td>Jordan Addison</td><td>WR</td><td>Full Participation in Practice</td></tr></tbody>
        </table></body></html>"""
        rows = parse_weekly_injury_page(html, "https://www.nfl.com/injuries/league/2026/reg14", "NFL.com_OFFICIAL")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["practice_status"], "Full Participation in Practice")
        self.assertEqual(rows[0]["game_status"], "")


if __name__ == "__main__":
    unittest.main()
