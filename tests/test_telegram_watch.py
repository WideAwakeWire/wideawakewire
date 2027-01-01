import unittest
from telegram_watch import merge_section_groups


class TelegramWatcherTests(unittest.TestCase):
    def test_replaces_old_waw_cards_and_preserves_other_sources(self):
        existing = [
            {"headline": "Old WAW only", "time": "2027-01-01T01:00:00+00:00",
             "latest": "2027-01-01T01:00:00+00:00",
             "sources": [{"name": "Telegram: wideawakewire", "link": "https://t.me/wideawakewire/1"}]},
            {"headline": "Shared story", "time": "2027-01-01T02:00:00+00:00",
             "latest": "2027-01-01T02:00:00+00:00", "summary": "Old summary",
             "sources": [{"name": "Telegram: wideawakewire", "link": "https://t.me/wideawakewire/2"},
                         {"name": "Other source", "link": "https://example.com/story", "summary": "Independent summary"}]},
        ]
        incoming = [
            {"headline": "New WAW post", "time": "2027-01-01T03:00:00+00:00",
             "latest": "2027-01-01T03:00:00+00:00",
             "sources": [{"name": "Telegram: wideawakewire", "link": "https://t.me/wideawakewire/3"}]}
        ]
        result = merge_section_groups(existing, incoming)
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["headline"], "New WAW post")
        shared = next(x for x in result if x["headline"] == "Shared story")
        self.assertEqual([x["name"] for x in shared["sources"]], ["Other source"])
        self.assertEqual(shared["summary"], "Independent summary")

    def test_does_not_reintroduce_already_seen_telegram_posts(self):
        existing = [
            {"headline": "Already posted", "time": "2027-01-01T01:00:00+00:00",
             "latest": "2027-01-01T01:00:00+00:00",
             "sources": [{"name": "Telegram: wideawakewire", "link": "https://t.me/wideawakewire/8"}]}
        ]
        incoming = [
            {"headline": "Already posted", "time": "2027-01-01T01:00:00+00:00",
             "latest": "2027-01-01T01:00:00+00:00",
             "sources": [{"name": "Telegram: wideawakewire", "link": "https://t.me/wideawakewire/8"}]}
        ]
        self.assertEqual(merge_section_groups(existing, incoming), [])

if __name__ == "__main__":
    unittest.main()
