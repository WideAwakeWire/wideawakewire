import unittest
from unittest.mock import patch

import fetch_news


class FeedJobErrorTests(unittest.TestCase):
    def test_reports_exact_configured_feed_and_failed_discovery(self):
        spec = {
            "name": "Example Source",
            "url": "https://example.test/rss.xml",
            "site": "https://example.test/",
        }
        with patch.object(fetch_news, "read_feed", side_effect=ValueError("HTTP 429")), patch.object(
            fetch_news, "discover_feed", side_effect=RuntimeError("no feed found")
        ):
            with self.assertRaisesRegex(RuntimeError, r"configured feed https://example\.test/rss\.xml failed.*HTTP 429.*site fallback https://example\.test/ also failed"):
                fetch_news.feed_job(spec)

    def test_direct_feed_failure_keeps_original_exception_context(self):
        spec = {"name": "Example Source", "url": "https://example.test/rss.xml"}
        with patch.object(fetch_news, "read_feed", side_effect=ValueError("invalid XML")):
            with self.assertRaisesRegex(RuntimeError, r"https://example\.test/rss\.xml failed.*invalid XML"):
                fetch_news.feed_job(spec)


if __name__ == "__main__":
    unittest.main()
