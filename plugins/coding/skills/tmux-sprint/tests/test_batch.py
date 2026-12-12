"""Real tmux on a disposable socket. Never launches an AI worker."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "batch.py"
sys.path.insert(0, str(SCRIPT.parent))
import batch  # noqa: E402


class Fixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="pool ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.plan = self.root / "plan.json"
        self.base = self.root / "plan.json.batch"
        for name in ("a", "b", "c", "d"):
            (self.root / name).mkdir()
        (self.root / "brief").write_text("hello")
        self.cfg = {
            "workers": 2,
            "stagger": 0,
            "providers": {
                "test": {
                    "limit": 2,
                    "starts": 8,
                    "argv": [
                        sys.executable,
                        str(self.root / "fixture.py"),
                        "{out}",
                        "{id}",
                        "{brief}",
                    ],
                }
            },
            "jobs": [],
        }

    def add(self, key, **kwargs):
        self.cfg["jobs"].append(
            dict(
                id=key,
                provider="test",
                cwd=key,
                brief="brief",
                outputs=["report"],
                **kwargs,
            )
        )

    def save(self):
        self.plan.write_text(json.dumps(self.cfg))


class Plan(Fixture):
    def test_validation(self):
        self.add("a")
        self.save()
        batch.validate(self.plan)
        j = self.cfg["jobs"][0]
        for override in (
            dict(cwd=".."),
            dict(outputs=["../oops"]),
            dict(needs=["a"]),
            dict(review=1),
            dict(on_changes="missing"),
            dict(retry75=4),
        ):
            self.cfg["jobs"][0] = dict(j, **override)
            self.save()
            with self.assertRaises(ValueError):
                batch.validate(self.plan)

    def test_conflicting_repair_and_bad_head(self):
        self.add("a", review=True)
        self.add("b", needs=["a"], on_changes="a")
        self.save()
        with self.assertRaises(ValueError):
            batch.validate(self.plan)
        self.cfg["jobs"].pop()
        self.cfg["jobs"][0]["head"] = "0" * 40
        self.save()
        with patch.object(batch, "check_cwd", side_effect=ValueError("wrong head")):
            with self.assertRaises(ValueError):
                batch.validate(self.plan)

    def test_strict_verdict(self):
        for v in (" APPROVE now", "APPROVE", "APPROVED now"):
            (self.root / "VERDICT").write_text(v)
            with self.assertRaises(ValueError):
                batch.decision(self.root, {"review": True})

    def test_dependencies(self):
        lanes = {"a": {"status": "changes"}}
        self.assertEqual(batch.eligible({"needs": ["a"]}, lanes), "blocked")
        self.assertEqual(batch.eligible({"after": ["a"]}, lanes), "ready")
        self.assertEqual(batch.eligible({"on_changes": "a"}, lanes), "ready")
        lanes["a"]["status"] = "approved"
        self.assertEqual(batch.eligible({"on_changes": "a"}, lanes), "skipped")

    def test_artifacts(self):
        (self.root / "link").symlink_to("brief")
        with self.assertRaises(ValueError):
            batch.artifacts(self.root, ["link"])
        (self.root / "empty").touch()
        with self.assertRaises(ValueError):
            batch.artifacts(self.root, ["empty"])

    def test_quota_blocks_new_starts(self):
        self.add("a")
        self.add("b")
        state = dict(
            jobs={
                "a": dict(
                    status="running", token="abc", provider="test", attempt=1, start=1
                ),
                "b": dict(status="queued", provider="test", attempt=0),
            },
            session="test",
            socket="/test/socket",
            events=[],
        )
        (self.root / "abc").mkdir()
        (self.root / "abc" / "alert").write_text("quota")
        batch.atomic(self.root / "abc" / "receipt", dict(token="abc", code=75))
        with patch.object(
            batch, "tm", return_value=subprocess.CompletedProcess([], 0, stdout="")
        ):
            self.assertTrue(batch.tick(self.root, self.cfg, state, 100))
            self.assertEqual(state["jobs"]["b"]["status"], "budget")
            self.assertEqual(state["events"][0]["event"], "quota")

    def test_retry_and_budget(self):
        self.add("a", retry75=1)
        self.cfg["providers"]["test"]["starts"] = 1
        state = dict(
            jobs={"a": dict(status="running", token="abc", provider="test", attempt=1)},
            session="test",
            socket="/test/socket",
            events=[],
        )
        (self.root / "abc").mkdir()
        batch.atomic(self.root / "abc" / "receipt", dict(token="abc", code=75))
        with patch.object(
            batch, "tm", return_value=subprocess.CompletedProcess([], 1, stdout="")
        ):
            self.assertFalse(batch.tick(self.root, self.cfg, state, 100))
            self.assertEqual(state["jobs"]["a"]["retry_at"], 130)
            self.assertEqual([e["event"] for e in state["events"]], ["retry"])
            self.cfg["interval"] = 7
            self.assertFalse(batch.tick(self.root, self.cfg, state, 107))
            self.assertEqual(state["events"][-1]["event"], "heartbeat")
            self.assertTrue(batch.tick(self.root, self.cfg, state, 131))
            self.assertEqual(state["jobs"]["a"]["status"], "budget")

    def test_live_and_lost_worker(self):
        self.add("a")
        state = dict(
            jobs={
                "a": dict(
                    status="running", token="abc", provider="test", attempt=1, start=1
                )
            },
            session="test",
            socket="/test/socket",
            events=[],
        )
        (self.root / "abc").mkdir()
        with patch.object(
            batch, "tm", return_value=subprocess.CompletedProcess([], 0, stdout="abc 0")
        ):
            self.assertFalse(batch.tick(self.root, self.cfg, state, 100))
        with patch.object(
            batch, "tm", return_value=subprocess.CompletedProcess([], 1, stdout="")
        ):
            with self.assertRaisesRegex(ValueError, "unreachable"):
                batch.tick(self.root, self.cfg, state, 102)
            self.assertEqual(state["jobs"]["a"]["status"], "running")
        with patch.object(
            batch,
            "tm",
            return_value=subprocess.CompletedProcess([], 0, stdout="unrelated 0"),
        ):
            self.assertTrue(batch.tick(self.root, self.cfg, state, 102))
            self.assertEqual(state["jobs"]["a"]["status"], "interrupted")

    def test_provider_and_workspace_caps(self):
        for key in "abcd":
            self.add(key)
        self.cfg["jobs"][1]["cwd"] = "a"
        self.cfg["providers"]["test"]["limit"] = 1
        self.save()
        cfg, pins = batch.validate(self.plan)
        state = dict(
            jobs={
                key: dict(status="queued", provider="test", attempt=0) for key in "abcd"
            },
            session="test",
            socket="/test/socket",
            events=[],
            pins=pins,
        )
        with patch.object(
            batch, "tm", return_value=subprocess.CompletedProcess([], 0, stdout="")
        ):
            batch.tick(self.root, cfg, state, 1)
            self.assertEqual([x["job"] for x in state["events"]], ["a"])
            self.cfg["providers"]["test"]["limit"] = 4
            batch.tick(self.root, self.cfg, state, 2)
            self.assertEqual([x["job"] for x in state["events"]], ["a", "c"])


@unittest.skipUnless(shutil.which("tmux"), "needs tmux")
class Pool(Fixture):
    def setUp(self):
        super().setUp()
        self.env = {**os.environ, "TMUX_TMPDIR": str(self.root)}
        for k in ("TMUX", "TMUX_PANE"):
            self.env.pop(k, None)
        self.addCleanup(
            lambda: subprocess.run(
                ["tmux", "kill-server"], env=self.env, capture_output=True
            )
        )
        (self.root / "fixture.py").write_text("""from pathlib import Path
import sys,time
out,k,brief=sys.argv[1:]
assert Path(brief).read_text()=='hello'
print('archive me',flush=True)
time.sleep(0.3)
(Path(out)/'report').write_text(k)
if k=='b': (Path(out)/'VERDICT').write_text('CHANGES required')
""")

    def command(self, action):
        return [sys.executable, str(SCRIPT), action, str(self.plan)]

    def test_other_server_and_literal_directory(self):
        self.add("a")
        self.add("c", after=["a"])
        folder = "workspace #1"
        (self.root / folder).mkdir()
        for j in self.cfg["jobs"]:
            j["cwd"] = folder
        self.save()
        env2 = dict(self.env, TMUX_TMPDIR=str(self.root / "elsewhere"))
        (self.root / "elsewhere").mkdir()
        worker = self.root / "fixture.py"
        worker.write_text(
            worker.read_text().replace(
                "time.sleep(0.3)",
                "assert Path.cwd().name=='workspace #1'\nif k=='a':time.sleep(3)",
            )
        )
        mgr = subprocess.Popen(
            self.command("run"), env=self.env, stdout=subprocess.DEVNULL
        )
        try:
            for _ in range(100):
                if list(self.base.glob("*/started")):
                    break
                time.sleep(0.025)
            self.assertTrue(list(self.base.glob("*/started")))
        finally:
            mgr.terminate()
            mgr.wait()
        state = batch.read(self.base / "state.json")
        state["jobs"]["a"]["start"] -= 60
        batch.atomic(self.base / "state.json", state)
        result = subprocess.run(
            self.command("resume"), env=env2, capture_output=True, timeout=15
        )
        self.assertEqual(result.returncode, 0, result)
        self.assertNotIn(b"interrupted", result.stdout)
        self.assertEqual(len(list(self.base.glob("*/started"))), 2)

    def test_changed_head_preserves_receipt_and_releases_other_work(self):
        self.add("a")
        self.add("b", needs=["a"])
        self.add("c", after=["b"])
        self.add("d", needs=["b"])
        # Preflight sees a valid revision. A worker then advances it.
        repo = self.root / "b"
        git = ["git", "-C", str(repo)]
        subprocess.run(git + ["init", "-q"], check=True)
        subprocess.run(
            git
            + [
                "-c",
                "user.name=Test",
                "-c",
                "user.email=local@example.invalid",
                "-c",
                "commit.gpgSign=false",
                "commit",
                "-q",
                "--allow-empty",
                "-m",
                "initial",
            ],
            check=True,
        )
        self.cfg["jobs"][1]["head"] = subprocess.check_output(
            git + ["rev-parse", "HEAD"], text=True
        ).strip()
        self.cfg["jobs"][0]["cwd"] = "b"
        worker = self.root / "fixture.py"
        worker.write_text(
            worker.read_text()
            + """
if k == "a":
    import subprocess
    subprocess.run(["git","-c","user.name=Test","-c","user.email=local@example.invalid","-c","commit.gpgSign=false","commit","-q","--allow-empty","-m","updated"],check=True)
"""
        )
        self.save()
        manager = subprocess.run(
            self.command("run"), env=self.env, capture_output=True, timeout=15
        )
        self.assertEqual(manager.returncode, 1)
        state = batch.read(self.base / "state.json")
        self.assertTrue(state.get("finished"), manager)
        self.assertEqual(
            [j["status"] for j in state["jobs"].values()],
            ["delivered", "failed", "delivered", "blocked"],
        )
        self.assertEqual(state["jobs"]["b"]["attempt"], 0)

    def test_real_pool(self):
        self.add("a")
        self.add("b", review=True)
        self.add("c", on_changes="b")
        self.add("d", needs=["b"])
        self.save()
        run = subprocess.run(
            self.command("run"),
            env=self.env,
            text=True,
            capture_output=True,
            timeout=20,
        )
        state = batch.read(self.base / "state.json")
        self.assertEqual(
            [x["status"] for x in state["jobs"].values()],
            ["delivered", "changes", "delivered", "blocked"],
            run,
        )
        self.assertEqual(run.returncode, 1)
        inputs = batch.read(self.base / state["jobs"]["c"]["token"] / "inputs.json")
        self.assertEqual(inputs["b"]["status"], "changes")
        names = subprocess.check_output(
            ["tmux", "list-windows", "-F", "#W"], env=self.env, text=True
        )
        self.assertEqual(names.strip(), "b")
        self.assertIn(
            "archive me", (self.base / state["jobs"]["a"]["token"] / "log").read_text()
        )

    def test_resume_and_lock(self):
        self.add("a")
        self.save()
        manager = subprocess.Popen(
            self.command("run"), env=self.env, stdout=subprocess.DEVNULL
        )
        try:
            for _ in range(100):
                if list(self.base.glob("*/started")):
                    break
                time.sleep(0.025)
            self.assertTrue(list(self.base.glob("*/started")))
            self.assertNotEqual(
                subprocess.run(
                    self.command("resume"), env=self.env, capture_output=True
                ).returncode,
                0,
            )
        finally:
            manager.terminate()
            manager.wait()
        subprocess.run(
            self.command("resume"),
            check=True,
            env=self.env,
            capture_output=True,
            timeout=10,
        )
        self.assertEqual(len(list(self.base.glob("*/started"))), 1)
        (self.root / "brief").write_text("changed")
        self.assertNotEqual(
            subprocess.run(
                self.command("resume"), env=self.env, capture_output=True
            ).returncode,
            0,
        )


if __name__ == "__main__":
    unittest.main()
