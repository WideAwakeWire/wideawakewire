import unittest
from datetime import timedelta
from zoneinfo import ZoneInfo

import fetch_news


class TelegramAndXRoutingTests(unittest.TestCase):
    def test_manual_disclosure_label_overrides_content_gate(self):
        self.assertTrue(fetch_news.is_disclosure_story({
            "title": "Ordinary DOJ lawsuit",
            "explicit_section_label": True,
        }))

    def test_routine_legal_news_is_not_disclosure(self):
        self.assertFalse(fetch_news.is_disclosure_story({
            "title": "DOJ announces lawsuit and new charges",
            "summary": "The department issued a routine press release.",
        }))

    def test_newly_released_hidden_records_are_disclosure(self):
        self.assertTrue(fetch_news.is_disclosure_story({
            "title": "Previously classified records released",
            "summary": "Newly declassified documents reveal concealed information.",
        }))

    def test_new_account_waits_for_its_staggered_slot(self):
        account = "rv/X @example_account"
        slot_index = int(fetch_news.hashlib.sha256(account.encode("utf-8")).hexdigest()[:8], 16) % 48
        slot = fetch_news.datetime(2026, 12, 28, tzinfo=ZoneInfo("America/New_York")) + timedelta(minutes=slot_index * 15)
        inside_window = (slot + timedelta(minutes=7)).astimezone(fetch_news.timezone.utc)
        outside_window = (slot + timedelta(minutes=22)).astimezone(fetch_news.timezone.utc)
        self.assertTrue(fetch_news.x_due(None, inside_window, account))
        self.assertFalse(fetch_news.x_due(None, outside_window, account))

    def test_account_is_due_again_twelve_hours_later(self):
        account = "rv/X @example_account"
        slot_index = int(fetch_news.hashlib.sha256(account.encode("utf-8")).hexdigest()[:8], 16) % 48
        slot = fetch_news.datetime(2026, 12, 28, tzinfo=ZoneInfo("America/New_York")) + timedelta(minutes=slot_index * 15)
        checked = (slot + timedelta(minutes=7)).astimezone(fetch_news.timezone.utc)
        next_check = (slot + timedelta(hours=12, minutes=7)).astimezone(fetch_news.timezone.utc)
        self.assertTrue(fetch_news.x_due(checked.isoformat(), next_check, account))


if __name__ == "__main__":
    unittest.main()
