"""Adversarial checks for retirement, using real disposable Git worktrees."""

import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import test_worktrees as fixtures
import worktrees


class Guards(fixtures.Repository):
    def test_projection_drift_in_line_endings(self):
        package = ".admin/contracts/worktrees"
        for relative in (
            "cue.mod/module.cue",
            ".admin/worktrees.py",
            "AGENTS.md",
            ".agents/AGENTS.md",
            *(
                package + "/" + name
                for name in ("project.py", "main.cue", "instructions.cue", "DESKTOP.md")
            ),
        ):
            destination = self.repo / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(fixtures.SCRIPT.parents[1] / relative, destination)
        cmd = [sys.executable, "-IB", self.repo / package / "project.py"]
        subprocess.run(cmd, env=self.env, check=True)
        agents = self.repo / "AGENTS.md"
        agents.write_bytes(agents.read_bytes().replace(b"\n", b"\r\n"))
        result = subprocess.run(cmd, env=self.env, check=False, capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"Projection drift in AGENTS.md", result.stderr)

    def private(self, checkout):
        return Path(self.git("rev-parse", "--absolute-git-dir", cwd=checkout))

    def assert_preserved(self):
        result = self.run_cli("prune", "--apply", fail=True)[0]
        self.assertEqual(result["state"], "hold")
        self.assertEqual(result["removed"], [])
        self.assertTrue(self.task.is_dir() and self.testpath.is_dir())

    def test_interrupted_operations_anywhere_in_group(self):
        self.create()
        self.merge()
        for checkout in (self.repo, self.task, self.testpath):
            for name in (
                "REBASE_HEAD",
                "MERGE_AUTOSTASH",
                "BISECT_LOG",
                "index.lock",
                "SQUASH_MSG",
                "MERGE_MSG",
            ):
                with self.subTest(checkout=checkout.name, marker=name):
                    marker = self.private(checkout) / name
                    marker.touch(exist_ok=False)
                    try:
                        self.assertEqual(
                            self.run_cli("prune", fail=True)[0]["state"], "hold"
                        )
                        self.assert_preserved()
                    finally:
                        marker.unlink()
        self.assertEqual(self.run_cli("prune")[0]["state"], "eligible")

    def test_similarly_named_tag_cannot_replace_missing_base(self):
        self.git("update-ref", "-d", fixtures.MAIN)
        self.git("tag", fixtures.MAIN, self.seed)
        self.assertEqual(self.git("rev-parse", fixtures.MAIN), self.seed)
        self.assertIn(
            "no cached",
            self.run_cli(
                "integration",
                "--topic",
                fixtures.TOPIC,
                "--pin",
                self.seed,
                "--apply",
                fail=True,
            ),
        )
        self.assertEqual(self.git("branch", "--list", fixtures.TOPIC), "")

    def test_masked_local_edits(self):
        self.create()
        self.merge()
        file = self.task / "file"
        original = file.read_bytes()
        for flag in ("skip-worktree", "assume-unchanged"):
            with self.subTest(flag=flag):
                self.git("update-index", "--" + flag, "file", cwd=self.task)
                file.write_text("private edit")
                self.assertEqual(self.git("status", "--porcelain", cwd=self.task), "")
                self.assert_preserved()
                self.assertEqual(file.read_text(), "private edit")
                file.write_bytes(original)
                self.git("update-index", "--no-" + flag, "file", cwd=self.task)

    def test_missing_or_discontinuous_private_log(self):
        self.create()
        self.merge()
        log = self.private(self.task) / "logs/HEAD"
        entries = log.read_bytes().splitlines(keepends=True)
        self.assertTrue(self.git("reflog", "show", fixtures.TOPIC))
        log.unlink()
        self.assert_preserved()
        log.write_bytes(b"".join(entries[1:]))
        self.assert_preserved()
        # Both endpoints are accounted for, but the last update has a false predecessor.
        self.assertTrue(entries[-1].startswith(self.seed.encode()))
        entries[-1] = entries[-1].replace(self.seed.encode(), self.pin.encode(), 1)
        log.write_bytes(b"".join(entries))
        self.assert_preserved()

    def test_only_private_head_reflog_keeps_commit(self):
        self.create()
        self.merge()
        self.git("switch", "--detach", cwd=self.task)
        self.git("commit", "--allow-empty", "-m", "unpublished", cwd=self.task)
        unpublished = self.git("rev-parse", "HEAD", cwd=self.task)
        self.git("switch", fixtures.TOPIC, cwd=self.task)
        self.assertEqual(self.git("for-each-ref", "--contains", unpublished), "")
        self.assert_preserved()
        self.assertIn(
            unpublished,
            self.git("reflog", "show", "--format=%H", "HEAD", cwd=self.task),
        )

    def check_private_ref(self, ref):
        self.create()
        self.merge()
        unpublished = self.git(
            "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "save", cwd=self.task
        )
        self.git("update-ref", ref, unpublished, cwd=self.task)
        self.assertEqual(self.git("for-each-ref", "--contains", unpublished), "")
        self.assert_preserved()
        self.assertEqual(self.git("rev-parse", ref, cwd=self.task), unpublished)

    def test_only_private_worktree_ref_keeps_commit(self):
        self.check_private_ref("refs/worktree/private-save")

    def test_only_fetch_head_keeps_commit(self):
        self.create()
        self.merge()
        unpublished = self.git(
            "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "save", cwd=self.task
        )
        fetched = self.private(self.task) / "FETCH_HEAD"
        fetched.write_text(self.seed + "\t\tmain\n" + unpublished + "\t\tlocal copy\n")
        self.assert_preserved()
        self.git("branch", "saved", unpublished)
        self.assertEqual(self.run_cli("prune")[0]["state"], "eligible")

    def test_additional_private_reflog(self):
        self.create()
        self.merge()
        unpublished = self.git(
            "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "save", cwd=self.task
        )
        self.git(
            "update-ref", "--create-reflog", "ORIG_HEAD", unpublished, cwd=self.task
        )
        self.git("update-ref", "ORIG_HEAD", self.seed, cwd=self.task)
        log = self.private(self.task) / "logs/ORIG_HEAD"
        self.assertIn(unpublished, log.read_text())
        self.assert_preserved()
        self.assertIn(unpublished, log.read_text())

    def test_only_orig_head_keeps_commit(self):
        self.check_private_ref("ORIG_HEAD")
        self.git("update-ref", "ORIG_HEAD", self.seed, cwd=self.task)
        self.assertEqual(self.run_cli("prune")[0]["state"], "eligible")

    def test_active_process_in_subdirectory(self):
        self.create()
        self.merge()
        nested = self.task / "empty"
        nested.mkdir()
        self.assertEqual(self.run_cli("prune")[0]["state"], "eligible")
        with subprocess.Popen(
            [sys.executable, "-IB", "-c", "import sys; sys.stdin.read()"],
            stdin=subprocess.PIPE,
            env=self.env,
            cwd=nested,
        ) as child:
            self.assertEqual(Path(f"/proc/{child.pid}/cwd").readlink(), nested)
            self.assert_preserved()
            self.assertIsNone(child.poll())
        self.assertEqual(self.run_cli("prune")[0]["state"], "eligible")

    def prune_during_change(self, after_verification, change_on=1):
        verify = worktrees._verify
        tip = self.git("rev-parse", fixtures.MAIN)
        calls = 0

        def verify_then_change(*args, **kwargs):
            nonlocal calls
            snapshot = verify(*args, **kwargs)
            calls += 1
            if calls == change_on:
                after_verification()
            return snapshot

        with (
            patch.dict(os.environ, self.env, clear=True),
            patch.object(worktrees, "_verify", verify_then_change),
        ):
            (result,) = worktrees._prune(
                self.repo, self.task.parent, fixtures.TOPIC, tip, True, None
            )
        self.assertGreater(calls, 0)
        self.assertEqual(result["state"], "hold")
        self.assertEqual(result["removed"], [])
        self.assertTrue(self.task.is_dir())

    def test_new_lock_blocks_first_removal(self):
        self.create()
        self.merge()
        self.prune_during_change(lambda: self.git("worktree", "lock", self.task))
        self.assertTrue(self.testpath.is_dir())

    def test_ignored_file_after_final_group_check(self):
        self.create()
        self.merge()
        private = self.testpath / "ignored"
        self.prune_during_change(lambda: private.write_text("late edit"), change_on=2)
        self.assertEqual(private.read_text(), "late edit")

    def test_private_commit_after_final_group_check(self):
        self.create()
        self.merge()
        unpublished = self.git(
            "commit-tree",
            "HEAD^{tree}",
            "-p",
            "HEAD",
            "-m",
            "late save",
            cwd=self.testpath,
        )
        self.prune_during_change(
            lambda: self.git("update-ref", "ORIG_HEAD", unpublished, cwd=self.testpath),
            change_on=2,
        )
        self.assertEqual(
            self.git("rev-parse", "ORIG_HEAD", cwd=self.testpath), unpublished
        )
        self.assertEqual(self.git("for-each-ref", "--contains", unpublished), "")

    def test_marker_overwritten_after_final_group_check(self):
        self.create()
        self.merge()
        marker = self.private(self.testpath) / worktrees.MARK
        self.prune_during_change(lambda: marker.write_text("{}"), change_on=2)
        self.assertTrue(self.testpath.is_dir())

    def test_late_branch_lock(self):
        self.create()
        self.merge()
        lock = (
            self.repo
            / ".git/refs/heads"
            / ("pinnacle-test/" + fixtures.TOPIC + ".lock")
        )
        self.prune_during_change(lock.touch, change_on=2)
        self.assertTrue(self.testpath.is_dir())

    def test_same_path_different_integrated_head(self):
        self.create(test=False)
        self.merge()
        self.git("commit", "--allow-empty", "-m", "advance")
        self.git("update-ref", fixtures.MAIN, "HEAD")
        self.prune_during_change(
            lambda: self.git("merge", "--ff-only", fixtures.MAIN, cwd=self.task)
        )
        self.assertEqual(
            self.git("rev-parse", fixtures.TOPIC), self.git("rev-parse", "HEAD")
        )

    def test_recheck_after_first_removal(self):
        self.create()
        self.merge()
        git = worktrees._git
        private = self.task / "ignored"

        def change_after_remove(root, *args, **kwargs):
            result = git(root, *args, **kwargs)
            if args[:2] == ("worktree", "remove"):
                private.write_text("late edit")
            return result

        with (
            patch.dict(os.environ, self.env, clear=True),
            patch.object(worktrees, "_git", change_after_remove),
        ):
            (result,) = worktrees._prune(
                self.repo, self.task.parent, fixtures.TOPIC, self.pin, True, None
            )
        self.assertEqual(result["state"], "hold")
        self.assertEqual(result["removed"], [self.testpath.name])
        self.assertFalse(self.testpath.exists())
        self.assertEqual(private.read_text(), "late edit")


if __name__ == "__main__":
    unittest.main()
