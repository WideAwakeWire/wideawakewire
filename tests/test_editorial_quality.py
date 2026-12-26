import unittest
from datetime import datetime, timezone
import fetch_news


class EditorialQualityTests(unittest.TestCase):
    def setUp(self):
        self.topic = {"name": "RV news", "title": "RV News"}
        self.when = datetime(2026, 12, 26, tzinfo=timezone.utc)

    def test_url_only_preview_gets_descriptive_headline_and_transparent_summary(self):
        item = fetch_news.build_item(
            self.topic, "https://x.com/example/status/123",
            "https://x.com/example/status/123 rv dinar",
            self.when, "X @example", "https://x.com/example/status/123",
            "", {"type": "x", "url": "https://x.com/example/status/123"}, ""
        )
        self.assertNotRegex(item["title"], r"^https?://")
        self.assertIn("RV News", item["title"])
        self.assertTrue(item["summary"])
        self.assertIn("did not contain readable post text", item["summary"])

    def test_title_only_preview_gets_transparent_summary(self):
        summary = fetch_news.safe_summary("")
        self.assertIn("no written description", summary)
        self.assertIn("has not inferred its contents", summary)

    def test_single_sentence_preview_never_has_empty_summary(self):
        item = fetch_news.build_item(
            self.topic, "The central bank issued a new public notice.",
            "the central bank issued a new public notice.",
            self.when, "X @example", "https://x.com/example/status/456",
            "", None, ""
        )
        self.assertTrue(item["title"])
        self.assertTrue(item["summary"])
        self.assertIn("single short statement", item["summary"])


if __name__ == "__main__":
    unittest.main()
