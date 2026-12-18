"""Offline Linux fixtures. No mutations outside temporary repositories."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[2] / "worktrees.py"
TOPIC = "feat/123-example"
MAIN = "refs/remotes/origin/main"


class Instructions(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.here = self.root / ".admin/contracts/worktrees"
        self.here.mkdir(parents=True)
        shutil.copytree(SCRIPT.parents[1] / "cue.mod", self.root / "cue.mod")
        shutil.copyfile(SCRIPT, self.root / ".admin/worktrees.py")
        for name in ("main.cue", "instructions.cue", "project.py"):
            shutil.copyfile(Path(__file__).with_name(name), self.here / name)
        self.guide = self.root / ".agents/AGENTS.md"

    def project(self, *args, error=None):
        result = subprocess.run(
            [sys.executable, "-I", self.here / "project.py", *args],
            cwd=self.root, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, int(error is not None), result.stderr)
        if error:
            self.assertIn(error, result.stderr)

    def test_pointer_and_drift(self):
        self.project(error=".agents/AGENTS.md")
        self.assertFalse(self.guide.parent.exists())
        self.project("--write")
        self.project()
        desktop = self.here / "DESKTOP.md"
        entry = self.root / "AGENTS.md"
        self.assertIn("](.agents/AGENTS.md)", entry.read_text())
        pointer = desktop.read_text().split("## ChatGPT project instructions\n\n")[1].split("\n\n")[0]
        self.assertIn("https://github.com/fatb4f/pinnacle-desktop/blob/main/.agents/AGENTS.md", pointer)
        self.assertLess(len(pointer), 300)
        for path in (entry, self.guide, desktop):
            with self.subTest(path=path):
                contents = path.read_bytes()
                path.write_bytes(contents + b"drift")
                self.project(error=str(path.relative_to(self.root)))
                self.assertTrue(path.read_bytes().endswith(b"drift"))
                self.project("--write")
                self.assertEqual(path.read_bytes(), contents)

    def test_linked_guide_refused(self):
        target = self.root / "private"
        target.mkdir()
        self.guide.parent.symlink_to(target)
        self.project("--write", error="symlink")
        self.assertFalse((target / "AGENTS.md").exists())
        self.guide.parent.unlink()
        self.guide.parent.mkdir()
        self.guide.symlink_to(target / "file")
        self.project("--write", error="regular file")
        self.assertFalse((target / "file").exists())


class Worktrees(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.repo = base / "primary checkout"
        self.repo.mkdir()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(HOME=str(base), XDG_CONFIG_HOME=str(base / "config"))
        self.git("init", "-b", "main")
        self.git("config", "user.name", "fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        (self.repo / "file").write_text("seed")
        (self.repo / ".gitignore").write_text("ignored\n")
        self.git("add", ".")
        self.git("commit", "-m", "seed")
        self.git("update-ref", MAIN, "HEAD")
        self.seed = self.git("rev-parse", "HEAD")

    def git(self, *args, cwd=None):
        return subprocess.check_output(["git", "-C", cwd or self.repo, *args],
                                       text=True, stderr=subprocess.PIPE, env=self.env).strip()

    def run_cli(self, *args, fail=False, cwd=None):
        p = subprocess.run([sys.executable, "-I", SCRIPT, *args], text=True,
                           capture_output=True, env=self.env, cwd=cwd or self.repo)
        self.assertEqual(p.returncode, int(fail), p.stderr + p.stdout)
        return json.loads(p.stdout) if p.stdout else p.stderr

    def create(self, test=True):
        self.task = Path(self.run_cli("integration", "--topic", TOPIC, "--apply")["path"])
        (self.task / "file").write_text("integrate")
        self.git("commit", "-am", "change", cwd=self.task)
        self.pin = self.git("rev-parse", TOPIC)
        if test:
            self.testpath = Path(self.run_cli("test", "--topic", TOPIC, "--pin", self.pin,
                                              "--apply")["path"])

    def merge(self):
        self.git("update-ref", MAIN, self.pin)
        return self.git("merge", "--ff-only", MAIN)

    def hold(self, reason):
        result = self.run_cli("prune", "--apply", fail=True)[0]
        self.assertEqual(result["state"], "hold")
        self.assertIn(reason, result["reason"])
        self.assertTrue(self.task.is_dir())
        if hasattr(self, "testpath"):
            self.assertTrue(self.testpath.is_dir())

    def test_hook_retires_pair_retains_branches(self):
        hook = Path(self.run_cli("install-hook")["hook"])
        self.assertFalse(hook.exists())
        self.run_cli("install-hook", "--apply")
        self.create()
        self.assertEqual(self.git("branch", "--show-current", cwd=self.task), TOPIC)
        self.assertEqual(self.git("branch", "--show-current", cwd=self.testpath), "pinnacle-test/" + TOPIC)
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=self.testpath), self.pin)
        output = self.merge()
        self.assertFalse(self.task.exists() or self.testpath.exists(), output)
        for ref in ("main", TOPIC, "pinnacle-test/" + TOPIC):
            self.assertEqual(self.git("rev-parse", ref), self.pin)
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(self.run_cli("prune", "--apply"), [])

    def test_plan_only_and_integration_without_test(self):
        self.assertFalse(Path(self.run_cli("integration", "--topic", TOPIC)["path"]).exists())
        self.create(test=False)
        self.merge()
        self.assertEqual(self.run_cli("prune")[0]["state"], "eligible")
        self.assertTrue(self.task.is_dir())
        self.run_cli("prune", "--topic", TOPIC, "--apply")
        self.assertFalse(self.task.exists())

    def test_unmerged_or_stale_primary(self):
        self.create()
        self.hold("unverified")
        self.git("update-ref", MAIN, self.pin)
        self.hold("primary")

    def test_dirty_pair_and_index_flags(self):
        self.create()
        self.merge()
        for name in ("ignored", "untracked", "file"):
            p = self.task / name
            p.write_text("private")
            self.hold("changes")
            self.assertEqual(p.read_text(), "private")
            if name != "file":
                p.unlink()
        self.git("add", "file", cwd=self.task)
        self.hold("changes")
        self.git("restore", "--staged", "file", cwd=self.task)
        self.git("update-index", "--assume-unchanged", "file", cwd=self.task)
        self.hold("assume-unchanged")

    def test_hook_respects_lock_then_manual_retry(self):
        self.run_cli("install-hook", "--apply")
        self.create()
        self.git("worktree", "lock", self.testpath)
        self.merge()
        self.hold("locked")
        self.git("worktree", "unlock", self.testpath)
        result = self.run_cli("prune", "--apply")[0]
        self.assertEqual(result["removed"], [self.testpath.name, self.task.name])

    def test_unmarked_or_busy(self):
        self.create()
        self.merge()
        private = Path(self.git("rev-parse", "--absolute-git-dir", cwd=self.task))
        (private / "sequencer").mkdir()
        self.hold("progress")
        (private / "sequencer").rmdir()
        (private / "pinnacle-worktree-v1").unlink()
        self.hold("ownership")

    def test_preserve_unstarted(self):
        self.task = Path(self.run_cli("integration", "--topic", TOPIC, "--apply")["path"])
        self.hold("unchanged")

    def test_unpublished_reflog(self):
        self.create()
        self.merge()
        self.git("commit", "--allow-empty", "-m", "save", cwd=self.testpath)
        self.hold("moved")
        self.git("reset", "--soft", self.pin, cwd=self.testpath)
        self.hold("unverified")

    def test_reject_bad_pin_path_collision_and_current(self):
        self.run_cli("integration", "--topic", "../escape", "--apply", fail=True)
        self.create(test=False)
        self.run_cli("integration", "--topic", TOPIC, "--apply", fail=True)
        for bad in ("HEAD", self.seed, self.pin[:12]):
            self.run_cli("test", "--topic", TOPIC, "--pin", bad, "--apply", fail=True)
        self.merge()
        self.run_cli("prune", "--apply", cwd=self.task, fail=True)
        self.assertTrue(self.task.exists())

    def test_keep_hooks(self):
        hook = self.repo / ".git/hooks/post-merge"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("original")
        self.run_cli("install-hook", "--apply", fail=True)
        self.assertEqual(hook.read_text(), "original")
        self.git("config", "core.hooksPath", "custom")
        self.assertIn("custom hooks", self.run_cli("install-hook", "--apply", fail=True))

    def test_real_pull_updates_primary_and_retires(self):
        remote = self.repo.parent / "remote.git"
        self.git("init", "--bare", "-b", "main", remote)
        self.git("remote", "add", "origin", remote)
        self.git("push", "-u", "origin", "main")
        self.run_cli("install-hook", "--apply")
        self.create()
        self.git("fetch", str(self.repo), TOPIC + ":refs/heads/main", cwd=remote)
        self.assertEqual(self.git("rev-parse", MAIN), self.seed)
        self.git("pull", "--ff-only")
        self.assertEqual(self.git("rev-parse", "HEAD"), self.pin)
        self.assertFalse(self.testpath.exists() or self.task.exists())

    def test_equivalent_tree_without_ancestry_is_held(self):
        self.create()
        self.git("merge", "--squash", TOPIC)
        self.git("commit", "-m", "different commit")
        self.git("update-ref", MAIN, "HEAD")
        self.hold("unverified")

    def test_symlink_and_foreign_topic(self):
        self.git("branch", TOPIC)
        self.assertIn("managed integration", self.run_cli(
            "test", "--topic", TOPIC, "--pin", self.seed, "--apply", fail=True))
        sibling = self.repo.with_name(self.repo.name + "-worktrees")
        sibling.symlink_to(self.repo)
        self.assertIn("sibling", self.run_cli("integration", "--topic", "fix/999-example",
                                              "--apply", fail=True))

    def test_unrelated_worktree(self):
        self.create()
        other = self.task.parent / "unmanaged"
        self.git("worktree", "add", "-b", "unrelated", other)
        self.merge()
        self.run_cli("prune", "--apply")
        self.assertTrue((other / "file").is_file())


if __name__ == "__main__":
    unittest.main()
