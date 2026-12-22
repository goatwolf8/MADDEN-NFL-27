import unittest

from madden27_spider_web_engine import collect_ea_rating_pages


def payload(items, total, page_size=2):
    return {
        "pageProps": {
            "ratingDetails": {
                "totalItems": total,
                "pageSize": page_size,
                "items": [dict(item, iteration=item.get("iteration", {"label": "Launch Ratings"})) for item in items],
            }
        }
    }


class EAPaginationIntegrityTests(unittest.TestCase):
    def test_collects_all_pages_and_preserves_order(self):
        pages = {
            2: payload([{"id": "3"}, {"id": "4"}], 4),
        }
        items, total = collect_ea_rating_pages(
            payload([{"id": "1"}, {"id": "2"}], 4),
            lambda page_number: pages[page_number],
        )
        self.assertEqual(total, 4)
        self.assertEqual([item["id"] for item in items], ["1", "2", "3", "4"])

    def test_rejects_short_middle_or_final_page(self):
        with self.assertRaisesRegex(RuntimeError, "returned 1 rows; expected 2"):
            collect_ea_rating_pages(
                payload([{"id": "1"}, {"id": "2"}], 4),
                lambda page_number: payload([{"id": "3"}], 4),
            )

    def test_rejects_total_count_drift_between_pages(self):
        with self.assertRaisesRegex(RuntimeError, "totalItems changed on page 2"):
            collect_ea_rating_pages(
                payload([{"id": "1"}, {"id": "2"}], 4),
                lambda page_number: payload([{"id": "3"}, {"id": "4"}], 5),
            )

    def test_rejects_duplicate_ids_across_pages(self):
        with self.assertRaisesRegex(RuntimeError, "duplicate player IDs"):
            collect_ea_rating_pages(
                payload([{"id": "1"}, {"id": "2"}], 4),
                lambda page_number: payload([{"id": "2"}, {"id": "4"}], 4),
            )

    def test_rejects_missing_player_ids(self):
        with self.assertRaisesRegex(RuntimeError, "missing IDs"):
            collect_ea_rating_pages(
                payload([{"id": "1"}, {"name": "No ID"}], 2),
                lambda page_number: self.fail("No second page expected"),
            )

    def test_derives_page_size_from_first_page_when_metadata_omits_it(self):
        first = {
            "pageProps": {
                "ratingDetails": {
                    "totalItems": 5,
                    "items": [{"id": "1", "iteration": {"label": "Launch Ratings"}}, {"id": "2", "iteration": {"label": "Launch Ratings"}}, {"id": "3", "iteration": {"label": "Launch Ratings"}}],
                }
            }
        }
        second = {
            "pageProps": {
                "ratingDetails": {
                    "totalItems": 5,
                    "items": [{"id": "4", "iteration": {"label": "Launch Ratings"}}, {"id": "5", "iteration": {"label": "Launch Ratings"}}],
                }
            }
        }
        items, total = collect_ea_rating_pages(first, lambda page_number: second)
        self.assertEqual(total, 5)
        self.assertEqual(len(items), 5)

    def test_accepts_week13_when_explicitly_requested(self):
        items, total = collect_ea_rating_pages(
            payload([
                {"id": "1", "iteration": {"label": "Week 13"}},
                {"id": "2", "iteration": {"label": "Week 13"}},
            ], 2),
            lambda page_number: self.fail("No second page expected"),
            expected_iteration_label="Week 13",
        )
        self.assertEqual(total, 2)
        self.assertEqual([item["id"] for item in items], ["1", "2"])

    def test_rejects_week14_when_week13_was_requested(self):
        with self.assertRaisesRegex(RuntimeError, "expected 'Week 13'"):
            collect_ea_rating_pages(
                payload([
                    {"id": "1", "iteration": {"label": "Week 14"}},
                    {"id": "2", "iteration": {"label": "Week 14"}},
                ], 2),
                lambda page_number: self.fail("No second page expected"),
                expected_iteration_label="Week 13",
            )

    def test_rejects_consistent_but_wrong_iteration_label(self):
        with self.assertRaisesRegex(RuntimeError, "expected 'Launch Ratings'"):
            collect_ea_rating_pages(
                payload([
                    {"id": "1", "iteration": {"label": "Week 13"}},
                    {"id": "2", "iteration": {"label": "Week 13"}},
                ], 2),
                lambda page_number: self.fail("No second page expected"),
            )

    def test_accepts_case_and_whitespace_variants_of_launch_label(self):
        items, total = collect_ea_rating_pages(
            payload([
                {"id": "1", "iteration": {"label": "  launch   ratings "}},
                {"id": "2", "iteration": {"label": "  launch   ratings "}},
            ], 2),
            lambda page_number: self.fail("No second page expected"),
        )
        self.assertEqual(total, 2)
        self.assertEqual(len(items), 2)

    def test_rejects_mixed_iteration_labels_across_pages(self):
        with self.assertRaisesRegex(RuntimeError, "iteration label changed across pages"):
            collect_ea_rating_pages(
                payload([{"id": "1"}, {"id": "2"}], 4),
                lambda page_number: payload([
                    {"id": "3", "iteration": {"label": "Week 12"}},
                    {"id": "4", "iteration": {"label": "Week 12"}},
                ], 4),
            )

    def test_rejects_missing_iteration_labels(self):
        first = {
            "pageProps": {
                "ratingDetails": {
                    "totalItems": 2,
                    "pageSize": 2,
                    "items": [{"id": "1"}, {"id": "2"}],
                }
            }
        }
        with self.assertRaisesRegex(RuntimeError, "did not expose any iteration labels"):
            collect_ea_rating_pages(first, lambda page_number: self.fail("No second page expected"))

    def test_uses_reported_page_size_instead_of_fixed_100(self):
        items, total = collect_ea_rating_pages(
            payload([{"id": "1"}, {"id": "2"}, {"id": "3"}], 3, page_size=3),
            lambda page_number: self.fail("Only one page expected"),
        )
        self.assertEqual(total, 3)
        self.assertEqual(len(items), 3)


if __name__ == "__main__":
    unittest.main()
