import json
import unittest
from unittest.mock import patch
import telegram_publish as publisher

class FakeResponse:
    def __init__(self, payload): self.payload = payload
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self): return json.dumps(self.payload).encode()

class TelegramPublisherTests(unittest.TestCase):
    def test_send_calls_api_and_returns_message_id(self):
        with patch.object(publisher, "BOT_TOKEN", "test-token"):
            calls = []
            def opener(request, timeout):
                calls.append((request.full_url, timeout, request.data))
                return FakeResponse({"ok": True, "result": {"message_id": 42}})
            self.assertEqual(publisher.send_message("test", opener=opener), 42)
            self.assertEqual(len(calls), 1)
            self.assertIn("/sendMessage", calls[0][0])
            self.assertEqual(calls[0][1], 30)
            import urllib.parse
            self.assertEqual(urllib.parse.parse_qs(calls[0][2].decode())["chat_id"], ["@breaking911_911"])

    def test_ambiguous_network_failure_is_not_retried(self):
        import urllib.error
        with patch.object(publisher, "BOT_TOKEN", "test-token"), patch.object(publisher, "DESTINATION_CHAT_ID", "@test"):
            calls = []
            def opener(request, timeout):
                calls.append(1)
                raise urllib.error.URLError("timed out")
            with self.assertRaisesRegex(publisher.DeliveryUncertain, "UNCERTAIN.*timed out"):
                publisher.send_message("test", opener=opener, sleeper=lambda _: None)
            self.assertEqual(len(calls), 1)

    def test_explicit_429_is_retried_once(self):
        import urllib.error
        import io
        with patch.object(publisher, "BOT_TOKEN", "test-token"), patch.object(publisher, "DESTINATION_CHAT_ID", "@test"):
            calls, delays = [], []
            def opener(request, timeout):
                calls.append(1)
                if len(calls) == 1:
                    raise urllib.error.HTTPError(request.full_url, 429, "limited", {},
                        io.BytesIO(b'{"parameters":{"retry_after":3}}'))
                return FakeResponse({"ok": True, "result": {"message_id": 7}})
            self.assertEqual(publisher.send_message("test", opener=opener, sleeper=delays.append), 7)
            self.assertEqual(len(calls), 2)
            self.assertEqual(delays, [3])

    def test_uncertain_story_is_persisted_for_duplicate_protection(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(publisher, "UNCERTAIN_FILE", Path(directory) / "uncertain.json"):
                record = {}
                story = {"key":"hash","headline":"Possible duplicate","link":"https://example.com"}
                publisher.record_uncertain(record, story, "timeout")
                saved = json.loads((Path(directory) / "uncertain.json").read_text())
                self.assertEqual(saved["hash"]["status"], "UNCERTAIN")
                self.assertEqual(saved["hash"]["link"], "https://example.com")
                self.assertEqual(saved["hash"]["reason"], "timeout")

    def test_invalid_news_schema_is_rejected(self):
        with self.assertRaises(ValueError):
            publisher.validate_news({"updated": "now"})

    def test_top5_roundup_is_not_sent_as_separate_telegram_posts(self):
        news = {
            "sections": [{"id":"usa","name":"USA Breaking","enabled":True,"groups":[{
                "headline":"Ordinary website story","summary":"Summary",
                "sources":[{"name":"Source","link":"https://example.com/story"}]
            }]}],
            "top5": [{"headline":"Top 5 News roundup","summary":"Five stories"}]
        }
        stories = publisher.build_stories(news)
        self.assertEqual([story["headline"] for story in stories], ["Ordinary website story"])
        self.assertNotIn("Top 5 News roundup", [story["headline"] for story in stories])

    def test_story_build_and_render(self):
        news = {"sections":[{"id":"rv","name":"RV","enabled":True,"groups":[{
            "headline":"RV update","summary":"Summary",
            "sources":[{"name":"Source","link":"https://example.com"}]
        }]}]}
        stories = publisher.build_stories(news)
        self.assertEqual(len(stories), 1)
        self.assertIn("<b>RV update</b>", publisher.render_message(stories[0]))
        self.assertEqual(stories[0]["key"], publisher.hashlib.sha256(b"https://example.com").hexdigest())

if __name__ == "__main__":
    unittest.main()
