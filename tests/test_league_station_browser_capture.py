import unittest

from madden27_league_station_import.capture_browser_pages import parse_team_page_html


class LeagueStationBrowserCaptureTests(unittest.TestCase):
    def test_splits_current_rows_from_stale_week_rows_and_preserves_ids(self):
        html = """
        <html><body>
          <h1>Buffalo Bills Madden 27 Player Ratings</h1>
          <p>3 players rated · Average overall 80</p>
          <p>Updated after the Week 13 ratings update, December 11, 2026</p>
          <table>
            <thead><tr><th>Player</th><th>Pos</th><th>OVR (Overall)</th><th>SPD (Speed)</th></tr></thead>
            <tbody>
              <tr><td><a href="/players/2106/josh-allen">Josh Allen</a></td><td>QB</td><td>96</td><td>89</td></tr>
              <tr><td><a href="/players/2107/test-wr">Test Receiver</a></td><td>WR</td><td>80</td><td>90</td></tr>
              <tr><td><a href="/players/2108/old-player">Old Player</a> last rated Week 7</td><td>S</td><td>75</td><td>88</td></tr>
            </tbody>
          </table>
        </body></html>
        """
        result = parse_team_page_html(html, "BUF")

        self.assertEqual(result["iteration"], "week_13_2026_12_11")
        self.assertEqual(result["reported_current_count"], 3)
        self.assertEqual(len(result["current_rows"]), 3)
        self.assertEqual(len(result["historical_rows"]), 1)
        self.assertEqual(result["current_rows"][0]["Player"], "Josh Allen")
        self.assertEqual(result["current_rows"][0]["Player ID"], "2106")
        self.assertEqual(result["current_rows"][0]["team_short"], "BUF")
        self.assertEqual(result["current_rows"][2]["Player"], "Old Player")
        self.assertEqual(result["current_rows"][2]["iteration"], "week_13_2026_12_11")
        self.assertEqual(result["current_rows"][2]["source_rating_status"], "carried_forward")
        self.assertEqual(result["current_rows"][2]["last_rated_week"], "Week 7")
        self.assertEqual(result["historical_rows"][0]["Player"], "Old Player")
        self.assertEqual(result["historical_rows"][0]["Player ID"], "2108")
        self.assertEqual(result["historical_rows"][0]["last_rated_week"], "Week 7")
        self.assertNotIn("iteration", result["historical_rows"][0])

    def test_rejects_current_row_count_mismatch_without_dropping_history(self):
        html = """
        <html><body>
          <p>2 players rated</p>
          <p>Updated after the Week 13 ratings update, December 11, 2026</p>
          <table>
            <tr><th>Player</th><th>Pos</th><th>OVR (Overall)</th></tr>
            <tr><td>Only Player</td><td>QB</td><td>80</td></tr>
          </table>
        </body></html>
        """
        with self.assertRaisesRegex(ValueError, "parsed 1 snapshot rows but page reports 2"):
            parse_team_page_html(html, "BUF")


if __name__ == "__main__":
    unittest.main()
