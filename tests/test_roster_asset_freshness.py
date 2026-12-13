import unittest
from datetime import datetime, timezone

from madden27_live_data_pull import audit_roster_release_asset


class RosterAssetFreshnessTests(unittest.TestCase):
    def test_current_season_asset_within_daily_refresh_window_passes(self):
        now = datetime(2026, 12, 13, 5, 0, tzinfo=timezone.utc)
        release = {
            "tag_name": "rosters",
            "updated_at": "2026-12-12T17:02:06Z",
            "assets": [{
                "name": "roster_2026.csv",
                "updated_at": "2026-12-12T17:02:05Z",
                "browser_download_url": "https://example.invalid/roster_2026.csv",
            }],
        }
        audit = audit_roster_asset_freshness(release, 2026, now=now)
        self.assertTrue(audit["freshness_confirmed"])
        self.assertEqual(audit["asset_name"], "roster_2026.csv")
        self.assertLess(audit["asset_age_hours"], 30)

    def test_stale_current_season_asset_fails(self):
        now = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)
        release = {
            "tag_name": "rosters",
            "assets": [{
                "name": "roster_2026.csv",
                "updated_at": "2026-12-10T07:00:00Z",
            }],
        }
        audit = audit_roster_asset_freshness(release, 2026, now=now)
        self.assertFalse(audit["freshness_confirmed"])
        self.assertGreater(audit["asset_age_hours"], 30)

    def test_missing_current_season_asset_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "no roster_2026.csv asset"):
            audit_roster_asset_freshness({"assets": []}, 2026)

    def test_missing_asset_timestamp_fails_closed(self):
        release = {"assets": [{"name": "roster_2026.csv"}]}
        with self.assertRaisesRegex(ValueError, "no update timestamp"):
            audit_roster_asset_freshness(release, 2026)

    def test_future_asset_timestamp_does_not_pass(self):
        now = datetime(2026, 12, 13, 5, 0, tzinfo=timezone.utc)
        release = {"assets": [{
            "name": "roster_2026.csv",
            "updated_at": "2026-12-14T05:00:00Z",
        }]}
        audit = audit_roster_asset_freshness(release, 2026, now=now)
        self.assertFalse(audit["freshness_confirmed"])


if __name__ == "__main__":
    unittest.main()
