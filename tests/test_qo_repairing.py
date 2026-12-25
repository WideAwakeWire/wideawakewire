import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import qo_repairman
import qo_repair_playbooks


class FreshnessTests(unittest.TestCase):
    def test_age_uses_timestamp_timezone_correctly(self):
        now = datetime(2026, 12, 25, 11, 20, tzinfo=timezone.utc)
        age = qo_repairman.freshness_age_seconds("2026-12-25T06:10:00-05:00", now)
        self.assertEqual(age, 600)

    def test_stale_threshold_is_strictly_over_45_minutes(self):
        self.assertFalse(qo_repairman.is_news_stale(2700))
        self.assertTrue(qo_repairman.is_news_stale(2701))


class RepairPlaybookTests(unittest.TestCase):
    def test_known_regex_repair_targets_the_unescaped_slash_bug(self):
        self.assertEqual(qo_repair_playbooks.KNOWN_BAD, r"/^[\w]+/\d+$/")
        self.assertEqual(qo_repair_playbooks.KNOWN_GOOD, r"/^[\w]+\/\d+$/")
        self.assertNotEqual(qo_repair_playbooks.KNOWN_BAD, qo_repair_playbooks.KNOWN_GOOD)

    def test_regex_repair_updates_fixture_and_runs_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = Path(directory) / "index.html"
            fixture.write_text(
                "<script>const route = " + qo_repair_playbooks.KNOWN_BAD + ";</script>",
                encoding="utf-8",
            )
            with patch.object(qo_repair_playbooks, "HTML", fixture), patch.object(
                qo_repair_playbooks, "validate_js"
            ) as validate:
                self.assertTrue(qo_repair_playbooks.repair_known_js_regex())
                validate.assert_called_once()
            result = fixture.read_text(encoding="utf-8")
            self.assertIn(qo_repair_playbooks.KNOWN_GOOD, result)
            self.assertNotIn(qo_repair_playbooks.KNOWN_BAD, result)

    def test_regex_repair_rolls_back_when_validation_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = Path(directory) / "index.html"
            original = "<script>const route = " + qo_repair_playbooks.KNOWN_BAD + ";</script>"
            fixture.write_text(original, encoding="utf-8")
            with patch.object(qo_repair_playbooks, "HTML", fixture), patch.object(
                qo_repair_playbooks, "validate_js", side_effect=RuntimeError("validation failed")
            ):
                with self.assertRaises(RuntimeError):
                    qo_repair_playbooks.repair_known_js_regex()
            self.assertEqual(fixture.read_text(encoding="utf-8"), original)


class AgentPolicyTests(unittest.TestCase):
    def test_policy_maps_three_scheduled_agents_to_their_actual_roles(self):
        policy_path = Path(__file__).resolve().parents[1] / "ops" / "repair_policy.json"
        policy = json.loads(policy_path.read_text(encoding="utf-8"))
        agents = policy["agents"]
        self.assertIn("GitHub Actions and workflow orchestration", agents["agent2_operations"]["owns"])
        self.assertIn("organic audience growth", agents["agent3_social_growth"]["owns"])
        self.assertIn("website/PWA content and features", agents["agent1_newsroom_site"]["owns"])
        self.assertEqual(
            policy["execution_model"]["scheduled_agents"],
            ["agent1_newsroom_site", "agent2_operations", "agent3_social_growth"],
        )



class SiteLinkRegressionTests(unittest.TestCase):
    def test_telegram_chat_link_uses_the_current_public_channel(self):
        site = Path(__file__).resolve().parents[1] / "docs" / "index.html"
        html = site.read_text(encoding="utf-8")
        self.assertIn("https://t.me/breaking911_911", html)
        self.assertNotIn("https://t.me/Breaking_999", html)


if __name__ == "__main__":
    unittest.main()
