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
        self.assertEqual(entry["disabled_until"], (self.now + timedelta(hours=6)).isoformat())
        self.assertTrue(should_skip(self.state, "rv/X @example", self.now))
        self.assertFalse(should_skip(self.state, "rv/X @example", self.now + timedelta(hours=6, seconds=1)))

    def test_repeated_429_uses_exponential_backoff_capped_at_24_hours(self):
        for expected_hours in (6, 12, 24, 24):
            entry = record_failure(self.state, "rv/X @example", "HTTP Error 429: Too Many Requests", self.now)
            self.assertEqual(entry["disabled_until"], (self.now + timedelta(hours=expected_hours)).isoformat())

    def test_http_403_and_404_are_probed_only_daily(self):
        for code in (403, 404):
            state = {}
            entry = record_failure(state, f"feed/{code}", f"HTTP Error {code}: Forbidden/Not Found", self.now)
            self.assertEqual(entry["quarantine_reason"], "ACCESS_OR_ENDPOINT")
            self.assertEqual(entry["disabled_until"], (self.now + timedelta(hours=24)).isoformat())

    def test_success_records_latest_check_and_item_count_every_time(self):
        state = {"usa/wideawakewire": {"status": "HEALTHY", "last_success": self.now.isoformat(), "last_item_count": 2}}
        later = self.now + timedelta(minutes=5)
        record_success(state, "usa/wideawakewire", 7, later)
        self.assertEqual(state["usa/wideawakewire"]["last_checked"], later.isoformat())
        self.assertEqual(state["usa/wideawakewire"]["last_item_count"], 7)
        self.assertEqual(state["usa/wideawakewire"]["last_success"], self.now.isoformat())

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

    def test_paused_source_is_always_skipped(self):
        state = {"rv/X @paused": {"status": "PAUSED"}}
        self.assertTrue(should_skip(state, "rv/X @paused", self.now + timedelta(days=30)))

    def test_scheduled_poll_skips_until_next_check(self):
        state = {"rv/X @active": {"status": "HEALTHY", "poll_interval_hours": 6,
                                  "next_check_at": (self.now + timedelta(hours=6)).isoformat()}}
        self.assertTrue(should_skip(state, "rv/X @active", self.now + timedelta(hours=5)))
        self.assertFalse(should_skip(state, "rv/X @active", self.now + timedelta(hours=6, seconds=1)))

    def test_success_reschedules_interval_managed_source(self):
        state = {"rv/X @active": {"poll_interval_hours": 6}}
        record_success(state, "rv/X @active", 2, self.now)
        self.assertEqual(state["rv/X @active"]["next_check_at"], (self.now + timedelta(hours=6)).isoformat())

    def test_429_preserves_longer_backoff_for_interval_managed_source(self):
        state = {"rv/X @active": {"poll_interval_hours": 6}}
        entry = record_failure(state, "rv/X @active", "HTTP Error 429: Too Many Requests", self.now)
        self.assertEqual(entry["next_check_at"], (self.now + timedelta(hours=6)).isoformat())
        entry = record_failure(state, "rv/X @active", "HTTP Error 429: Too Many Requests", self.now + timedelta(hours=6))
        self.assertEqual(entry["next_check_at"], (self.now + timedelta(hours=18)).isoformat())

    def test_one_or_two_failures_do_not_quarantine(self):
        record_failure(self.state, "world/Feed C", "timeout", self.now)
        record_failure(self.state, "world/Feed C", "timeout", self.now)
        self.assertFalse(should_skip(self.state, "world/Feed C", self.now))

if __name__ == "__main__":
    unittest.main()
