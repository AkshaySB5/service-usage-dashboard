import unittest

import app


class DataHandlingTests(unittest.TestCase):
    def test_service_case_is_normalized(self):
        self.assertEqual(app.clean({"service": " Payments-API ", "cost_usd": 1})["service"], "payments-api")

    def test_exact_duplicate_is_removed_once(self):
        self.assertEqual(len(app.DATA), 241)
        self.assertEqual(len(app.ROWS), 240)
        self.assertEqual(app.DUPLICATES_REMOVED, 1)

    def test_invalid_cost_excluded_and_missing_latency_ignored(self):
        rows = [
            {"requests": 100, "errors": 2, "cost_usd": -3, "cost_valid": False, "p95_ms": None, "date": "2026-10-01", "service": "a"},
            {"requests": 100, "errors": 3, "cost_usd": 5, "cost_valid": True, "p95_ms": 50, "date": "2026-10-01", "service": "b"},
        ]
        result = app.summary(rows)
        self.assertEqual(result["cost_usd"], 5)
        self.assertEqual(result["avg_p95_ms"], 50)
        self.assertEqual(result["invalid_costs"], 1)

    def test_service_filter_is_case_insensitive(self):
        rows = app.filtered({"service": ["PAYMENTS-API"]})
        self.assertTrue(rows)
        self.assertTrue(all(row["service"] == "payments-api" for row in rows))

    def test_trend_watch_finds_search_deterioration(self):
        result = app.trend_watch(app.ROWS)
        self.assertTrue(result["available"])
        self.assertEqual(result["signals"][0]["service"], "search")
        self.assertGreaterEqual(result["signals"][0]["error_delta_pp"], 0.25)

    def test_trend_watch_needs_two_weeks(self):
        result = app.trend_watch(app.ROWS[:20])
        self.assertFalse(result["available"])

    def test_service_coverage_exposes_the_missing_day(self):
        result = app.service_coverage({})
        self.assertEqual(result["missing"], 1)
        missing = [(service, day) for service, dates in result["present"].items()
                   for day, exists in dates.items() if not exists]
        self.assertEqual(missing, [("web-gateway", "2026-10-19")])


if __name__ == "__main__":
    unittest.main()
