import unittest
from unittest.mock import patch

import fetch_news


class FakeResponse:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self):
        return b"telegram page"


class TelegramPageCacheTests(unittest.TestCase):
    def setUp(self):
        fetch_news._TELEGRAM_PAGE_CACHE.clear()

    def test_same_telegram_page_is_downloaded_once_per_run(self):
        url = "https://t.me/s/breaking911_911"
        with patch("fetch_news.urllib.request.urlopen", return_value=FakeResponse()) as opened:
            first = fetch_news.get(url)
            second = fetch_news.get(url)
        self.assertEqual(first, "telegram page")
        self.assertEqual(second, "telegram page")
        opened.assert_called_once()

    def test_non_telegram_requests_are_not_cached(self):
        url = "https://example.com/feed.xml"
        with patch("fetch_news.urllib.request.urlopen", return_value=FakeResponse()) as opened:
            fetch_news.get(url)
            fetch_news.get(url)
        self.assertEqual(opened.call_count, 2)


if __name__ == "__main__":
    unittest.main()
