"""Static prompt contracts. Does not start agents, contact services or run user commands."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "plugins" / "coding" / "skills"


def guide(name):
    return (ROOT / name / "SKILL.md").read_text(encoding="utf-8")


class WrfcoinSkillContracts(unittest.TestCase):
    def test_review_this_draft(self):
        for name in ("review", "merge-review", "sweep"):
            text = guide(name)
            self.assertIn("private", text.lower())
            for action in ("gh pr ready", "gh issue comment", "gh pr comment", "git clean -fdx"):
                self.assertNotIn(action, text)
        self.assertIn("--match-head-commit", guide("merge-review"))

    def test_resume_after_an_interruption(self):
        text = guide("wrfcoin-release-support")
        for clause in ("receipt", "live revision", "interactive YES", "Never restart the full launcher"):
            self.assertIn(clause, text)

    def test_laptop_behind_with_peers(self):
        text = guide("wrfcoin-sync-diagnosis")
        for key in ("sync_in_flight_ranges", "sync_target_height", "peer_count", "payload.oracle_id"):
            self.assertIn(key, text)
        self.assertNotIn("Get-Content", text)
        self.assertNotIn("Restart-Service", text)

    def test_authorized_message_to_an_existing_agent(self):
        text = guide("handoff")
        for key in ("pending plan", "confirmed thread", "check for delivery"):
            self.assertIn(key, text)
        self.assertNotIn("gh pr comment", text)
        self.assertNotIn("tmux send-keys", text)

    def test_isolated_backend_checks(self):
        for name in ("wrfcoin-testnet-tdd", "wrfcoin-heal"):
            text = guide(name)
            self.assertIn("127.0.0.1:1", text)
            self.assertNotIn("relaunch-testnet-stack.sh", text)
            self.assertIn("test", text.lower())

    def test_desktop_isolation(self):
        for name in ("wrfcoin-testnet-tdd", "wrfcoin-heal", "wrfcoin-release-support"):
            text = guide(name)
            self.assertIn("CT102", text)
            self.assertIn("CT103", text)
        self.assertIn("separate Desktop", guide("wrfcoin-windows-preview"))

    def test_retired_runners(self):
        text = guide("ci-triage")
        self.assertIn("retired", text)
        self.assertIn("unknown", text)
        self.assertNotIn("must be 8", text)
        self.assertNotIn("N / 8", text)

    def test_release_disk_pressure(self):
        text = guide("disk-cleanup")
        for clause in ("dry run", "measured", "rollback", "live volumes"):
            self.assertIn(clause, text)

    def test_prompt_cases_are_present(self):
        for name in ("wrfcoin-sync-diagnosis", "wrfcoin-release-support", "wrfcoin-testnet-tdd",
                     "merge-review", "handoff", "disk-cleanup", "ci-triage"):
            cases = json.loads((ROOT / name / "evals/evals.json").read_text(encoding="utf-8"))
            self.assertEqual(cases["skill_name"], name)
            self.assertTrue(cases["evals"])
            for case in cases["evals"]:
                self.assertTrue(case["prompt"] and case["expected_output"])

if __name__ == "__main__":
    unittest.main()
