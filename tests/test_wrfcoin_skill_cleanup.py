import os, subprocess, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "plugins" / "coding" / "skills"


class CleanupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.tree = self.folder / "trees" / "fixture"
        self.target = self.tree / "target/debug"
        self.target.mkdir(parents=True)
        (self.target / "compiled").write_bytes(b"X" * 4096)
        for name, body in {
            "git": 'case "$*" in *status*) exit 0;; *) echo unexpected-git >&2;exit 10;; esac',
            "cargo": 'echo called >> "$WORKSPACE_DIR/calls"; case "$RESULT" in fail) exit 8;; shrink) : > target/debug/compiled;; esac',
            "docker": 'echo docker >> "$WORKSPACE_DIR/calls"; exit 10',
        }.items():
            p = self.folder / name
            p.write_text("#!/bin/sh\n" + body + "\n")
            p.chmod(0o700)

    def run_tool(self, *flags, result="fail"):
        env = dict(os.environ, WORKSPACE_DIR=str(self.folder), WORKTREES_DIR=str(self.tree.parent),
                   PATH=str(self.folder) + os.pathsep + os.environ["PATH"], RESULT=result)
        return subprocess.run(["bash", str(ROOT / "disk-cleanup/scripts/disk-cleanup.sh"),
                               "--skip-branches", "--worktree", "fixture", *flags],
                              env=env, text=True, capture_output=True, timeout=15)

    def test_explicit_dry_run(self):
        p = self.run_tool("--dry-run")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertFalse((self.folder / "calls").exists())
        self.assertIn("would free", p.stdout)

    def test_failure_is_not_success(self):
        p = self.run_tool("--apply")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("cleanup failed", p.stdout)
        self.assertIn("freed: 0 B", p.stdout)

    def test_successful_noop_is_zero(self):
        p = self.run_tool("--apply", result="noop")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("freed: 0 B", p.stdout)

    def test_measured_shrink(self):
        p = self.run_tool("--apply", result="shrink")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual((self.target / "compiled").stat().st_size, 0)
        self.assertNotIn("freed: 0 B", p.stdout)

    def test_reject_symlink_target(self):
        outside = self.folder / "outside"
        self.target.rename(outside)
        self.target.symlink_to(outside, target_is_directory=True)
        p = self.run_tool("--apply", result="shrink")
        self.assertFalse((self.folder / "calls").exists())
        self.assertEqual((outside / "compiled").stat().st_size, 4096)
        self.assertNotEqual(p.returncode, 0)

if __name__ == "__main__":
    unittest.main()
