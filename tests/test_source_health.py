import unittest
from datetime import datetime, timezone, timedelta
from source_health import record_failure, record_success, should_skip

class SourceHealthTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)
        self.state = {}

    def test_quarantine_after_three_consecutive_failures(self):
        for _ in range(3):
            record_failure(self.state, "usa/Feed A", "timeout", self.now)
        self.assertEqual(self.state["usa/Feed A"]["status"], "QUARANTINED")
        self.assertTrue(should_skip(self.state, "usa/Feed A", self.now))
        self.assertFalse(should_skip(self.state, "usa/Feed A", self.now + timedelta(hours=2)))


    def test_http_429_immediately_quarantines_for_two_hours(self):
        entry = record_failure(self.state, "rv/X @example", "HTTP Error 429: Too Many Requests", self.now)
        self.assertEqual(entry["status"], "QUARANTINED")
        self.assertEqual(entry["quarantine_reason"], "RATE_LIMIT")
        self.assertEqual(entry["disabled_until"], (self.now + timedelta(hours=2)).isoformat())
        self.assertTrue(should_skip(self.state, "rv/X @example", self.now))
        self.assertFalse(should_skip(self.state, "rv/X @example", self.now + timedelta(hours=2, seconds=1)))

    def test_success_resets_failure_count_and_cooldown(self):
        for _ in range(3):
            record_failure(self.state, "rv/Feed B", "503", self.now)
        record_success(self.state, "rv/Feed B", 4, self.now + timedelta(hours=2))
        self.assertEqual(self.state["rv/Feed B"]["consecutive_failures"], 0)
        self.assertEqual(self.state["rv/Feed B"]["status"], "HEALTHY")
        self.assertFalse(should_skip(self.state, "rv/Feed B", self.now + timedelta(hours=2)))


    def test_success_clears_quarantine_reason(self):
        record_failure(self.state, "rv/X @example", "HTTP Error 429: Too Many Requests", self.now)
        record_success(self.state, "rv/X @example", 3, self.now + timedelta(hours=3))
        self.assertNotIn("quarantine_reason", self.state["rv/X @example"])
        self.assertIsNone(self.state["rv/X @example"]["disabled_until"])

    def test_one_or_two_failures_do_not_quarantine(self):
        record_failure(self.state, "world/Feed C", "timeout", self.now)
        record_failure(self.state, "world/Feed C", "timeout", self.now)
        self.assertFalse(should_skip(self.state, "world/Feed C", self.now))

if __name__ == "__main__":
    unittest.main()
