import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import progress as p  # noqa: E402


class Alerts(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.base = Path(d.name)
        self.state = dict(
            jobs={
                str(k): dict(
                    status="queued", provider="stub", attempt=0, token="private"
                )
                for k in range(8)
            },
            events=[],
            finished=False,
            session="test",
        )

    def event(self, kind):
        self.state["events"].append(
            dict(seq=len(self.state["events"]) + 1, time=10, event=kind, job=None)
        )

    def test_heartbeat_milestones_and_report(self):
        for i in range(9):
            if i:
                self.state["jobs"][str(i - 1)]["status"] = (
                    "changes" if i == 1 else "delivered"
                )
            self.state["finished"] = i == 8
            p.checkpoints(self.state, 100 * i, 600, self.event)
        p.checkpoints(self.state, 900, 600, self.event)
        self.assertEqual(
            [e["event"] for e in self.state["events"]],
            ["25%", "50%", "heartbeat", "75%", "100%", "complete"],
        )
        p.render(self.base, self.state)
        self.assertIn("1 changes", (self.base / "STATUS.md").read_text())
        self.assertIn("8/8 terminal", p.report(self.state))

    def test_new_session_restarts_same_consumer(self):
        self.event("changes")
        with patch("builtins.print") as say:
            self.assertEqual(p.drain(self.base, self.state, "chat"), 1)
            self.state.update(session="next", events=[])
            self.event("permission")
            self.event("approved")
            self.assertEqual(p.drain(self.base, self.state, "chat"), 2)
            self.assertEqual(json.loads(say.call_args.args[0])["event"], "approved")
            self.assertEqual(p.drain(self.base, self.state, "chat"), 0)

    def test_independent_cursors(self):
        for kind in ["start", "permission", "stalled", "quota", "changes", "complete"]:
            self.event(kind)
        with patch("builtins.print") as say:
            self.assertEqual(p.drain(self.base, self.state, "alpha", once=True), 1)
            self.assertEqual(p.drain(self.base, self.state, "alpha"), 4)
            self.assertEqual(p.drain(self.base, self.state, "alpha"), 0)
            self.assertEqual(p.drain(self.base, self.state, "beta"), 5)
            self.assertNotIn("private", str(say.call_args_list))

    def test_callback_retry(self):
        self.event("changes")
        fail = self.base / "notify"
        fail.write_text("#!/bin/sh\nexit 1\n")
        fail.chmod(0o700)
        with self.assertRaises(subprocess.CalledProcessError):
            p.drain(self.base, self.state, "local", fail)
        self.assertFalse((self.base / "cursor-local.json").exists())
        fail.write_text('#!/bin/sh\ncat > "$0.json"\n')
        self.assertEqual(p.drain(self.base, self.state, "local", fail), 1)
        self.assertEqual(json.loads((self.base / "notify.json").read_text())["seq"], 1)
        self.assertEqual(p.drain(self.base, self.state, "local", fail), 0)


if __name__ == "__main__":
    unittest.main()
