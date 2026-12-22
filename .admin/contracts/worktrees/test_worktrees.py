"""Offline Linux fixtures. No mutations outside temporary repositories."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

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
            cwd=self.root,
            capture_output=True,
            text=True,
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
        pointer = (
            desktop.read_text()
            .split("## ChatGPT project instructions\n\n")[1]
            .split("\n\n")[0]
        )
        self.assertIn(
            "https://github.com/fatb4f/pinnacle-desktop/blob/main/.agents/AGENTS.md",
            pointer,
        )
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


class Repository(unittest.TestCase):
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
        return subprocess.check_output(
            ["git", "-C", cwd or self.repo, *args],
            text=True,
            stderr=subprocess.PIPE,
            env=self.env,
        ).strip()

    def run_cli(self, *args, fail=False, cwd=None, usage_error=False):
        p = subprocess.run(
            [sys.executable, "-I", SCRIPT, *args],
            text=True,
            capture_output=True,
            env=self.env,
            cwd=cwd or self.repo,
            check=False,
        )
        self.assertEqual(
            p.returncode, 2 if usage_error else int(fail), p.stderr + p.stdout
        )
        return json.loads(p.stdout) if p.stdout else p.stderr

    def create(self, test=True):
        self.task = Path(
            self.run_cli(
                "integration", "--pin", self.seed, "--topic", TOPIC, "--apply"
            )["path"]
        )
        (self.task / "file").write_text("integrate")
        self.git("commit", "-am", "change", cwd=self.task)
        self.pin = self.git("rev-parse", TOPIC)
        if test:
            self.testpath = Path(
                self.run_cli("test", "--topic", TOPIC, "--pin", self.pin, "--apply")[
                    "path"
                ]
            )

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


class Worktrees(Repository):
    def group(self, merged=True):
        self.topic = "integration/contract-model"
        self.task = Path(
            self.run_cli(
                "integration", "--pin", self.seed, "--topic", self.topic, "--apply"
            )["path"]
        )
        self.git("commit", "--allow-empty", "-m", "interfaces", cwd=self.task)
        row = self.run_cli(
            "fragment",
            "--topic",
            self.topic,
            "--pin",
            self.git("rev-parse", self.topic),
            "--fragment",
            "worktrees",
            "--apply",
        )
        self.assertEqual(row["start"], self.git("rev-parse", self.topic))
        self.assertEqual(row["branch"], "fragment/contract-model/worktrees")
        self.assertEqual(row["prBase"], self.topic)
        self.fragment = Path(row["path"])
        (self.fragment / "file").write_text("implemented")
        self.git("commit", "-am", "fragment", cwd=self.fragment)
        if merged:
            self.git("merge", "--no-ff", "-m", "reviewed", row["branch"], cwd=self.task)
        else:
            (self.task / "file").write_text("other")
            self.git("commit", "-am", "unrelated", cwd=self.task)
        self.pin = self.git("rev-parse", self.topic)
        self.testpath = Path(
            self.run_cli("test", "--topic", self.topic, "--pin", self.pin, "--apply")[
                "path"
            ]
        )
        self.git("merge", "--squash", self.topic)
        self.git("commit", "-m", "final squash")
        self.git("update-ref", MAIN, "HEAD")
        self.landing(self.seed)
        self.retire = [*self.prune, "--apply"]

    def test_verified_squash_group(self):
        self.group()
        self.hold("unverified")
        self.git("worktree", "lock", self.fragment)
        self.assertIn("locked", self.run_cli(*self.retire, fail=True)[0]["reason"])
        self.git("worktree", "unlock", self.fragment)
        (self.fragment / "ignored").touch()
        self.assertIn("changes", self.run_cli(*self.retire, fail=True)[0]["reason"])
        (self.fragment / "ignored").unlink()
        self.assertTrue(self.testpath.exists())
        result = self.run_cli(*self.retire)[0]
        self.assertEqual(
            result["removed"], [self.testpath.name, self.fragment.name, self.task.name]
        )
        self.assertTrue(self.git("rev-parse", "fragment/contract-model/worktrees"))

    def test_unmerged_fragment(self):
        self.group(merged=False)
        self.assertIn("unverified", self.run_cli(*self.retire, fail=True)[0]["reason"])
        self.assertTrue(self.fragment.exists() and self.testpath.exists())

    def test_wrong_squash_and_stale_pin(self):
        self.group()
        self.git("commit", "--allow-empty", "-m", "same tree")
        self.git("update-ref", MAIN, "HEAD")
        for index, value in [(4, self.seed), (6, self.git("rev-parse", "HEAD"))]:
            args = self.retire.copy()
            args[index] = value
            self.assertEqual(self.run_cli(*args, fail=True)[0]["state"], "hold")
        self.assertTrue(self.fragment.exists() and self.testpath.exists())

    def test_bad_fragment(self):
        for name in ("../outside", "main", "integration", "unowned", "nested/name"):
            self.assertIn(
                "fragment name",
                self.run_cli(
                    "fragment",
                    "--topic",
                    "integration/demo",
                    "--pin",
                    self.seed,
                    "--fragment",
                    name,
                    fail=True,
                ),
            )

    def test_named_creation_requires_current_full_pins(self):
        topic = "integration/demo_v1"
        args = ["--topic", topic, "--apply"]
        self.run_cli("integration", *args, usage_error=True)
        for bad in (["--pin", "main"], ["--pin", self.seed[:9]], ["--pin", "a" * 40]):
            self.run_cli("integration", *args, *bad, fail=True)
        task = Path(self.run_cli("integration", *args, "--pin", self.seed)["path"])
        self.git("commit", "--allow-empty", "-m", "interfaces", cwd=task)
        pin = self.git("rev-parse", topic)
        fragment = ["fragment", *args, "--fragment", "file_owner"]
        self.run_cli(*fragment, usage_error=True)
        remote = "refs/remotes/origin/" + topic
        self.git("update-ref", remote, self.seed)
        for action in (fragment, ["test", *args]):
            for bad in (self.seed, pin):
                self.run_cli(*action, "--pin", bad, fail=True)
        self.git("update-ref", remote, pin)
        self.git("commit", "--allow-empty", "-m", "move main")
        self.git("update-ref", MAIN, "HEAD")
        self.run_cli(*fragment, "--pin", pin, fail=True)
        self.git("merge", "--no-ff", "-m", "refresh", "main", cwd=task)
        self.git("update-ref", remote, topic)
        current = self.git("rev-parse", topic)
        plan = self.run_cli(*fragment, "--pin", current)
        self.assertEqual(plan["branch"], "fragment/demo_v1/file_owner")
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=plan["path"]), current)

    def test_proposed_fragment_projects_through_integration_plan(self):
        repo = SCRIPT.parents[1]
        root = ".admin/contracts/integration/proposals/contract-model"
        package = "./.admin/contracts/integration"
        row = json.loads(
            subprocess.check_output(
                ["cue", "export", "./" + root, "-e", "worktrees"], cwd=repo
            )
        )
        files = row["owns"] + row["artifacts"] + row["tests"]
        self.assertEqual(len(files), len(set(files)))
        self.assertTrue(all((repo / path).is_file() for path in files))
        # The published API takes flattened ownership. Keep later typed
        # declarations independent of the external review/evidence adapters.
        owners = json.loads(
            subprocess.check_output(
                ["cue", "export", package, "-e", "contract.owners"], cwd=repo
            )
        )
        spec = {
            "topic": "contract-model",
            "root": root,
            "layout": "flat",
            "target": "offline",
        }
        if "#Fragment" in owners:
            spec.update(fragments=[row], shared=[])
        else:
            spec.update(
                fragments=[{"name": row["name"], "owns": files, "needs": row["needs"]}]
            )
        source = (
            "@experiment(functions)\npackage integration\nresult: #Plan("
            + json.dumps(spec)
            + ")"
        )
        plan = json.loads(
            subprocess.check_output(
                ["cue", "export", "main.cue", "cue:", "-", "-e", "result"],
                cwd=repo / package,
                text=True,
                input=source,
            )
        )
        (route,) = plan["fragments"]
        self.assertTrue(plan["exclusive"])
        self.assertEqual(route["head"], "fragment/contract-model/worktrees")
        self.assertEqual(route["base"], "integration/contract-model")
        self.assertEqual(set(route["paths"]), {root + "/worktrees.cue", *files})
        self.assertEqual(
            plan["test"],
            {
                "branchName": "pinnacle-test/integration/contract-model",
                "commitAllowed": False,
            },
        )

    def test_hook_retires_pair_retains_branches(self):
        hook = Path(self.run_cli("install-hook")["hook"])
        self.assertFalse(hook.exists())
        self.run_cli("install-hook", "--apply")
        self.create()
        self.assertEqual(self.git("branch", "--show-current", cwd=self.task), TOPIC)
        self.assertEqual(
            self.git("branch", "--show-current", cwd=self.testpath),
            "pinnacle-test/" + TOPIC,
        )
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=self.testpath), self.pin)
        output = self.merge()
        self.assertFalse(self.task.exists() or self.testpath.exists(), output)
        for ref in ("main", TOPIC, "pinnacle-test/" + TOPIC):
            self.assertEqual(self.git("rev-parse", ref), self.pin)
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(self.run_cli("prune", "--apply"), [])

    def test_plan_only_and_integration_without_test(self):
        self.assertFalse(
            Path(
                self.run_cli("integration", "--pin", self.seed, "--topic", TOPIC)[
                    "path"
                ]
            ).exists()
        )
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
        self.task = Path(
            self.run_cli(
                "integration", "--pin", self.seed, "--topic", TOPIC, "--apply"
            )["path"]
        )
        self.hold("unchanged")

    def test_unpublished_reflog(self):
        self.create()
        self.merge()
        self.git("commit", "--allow-empty", "-m", "save", cwd=self.testpath)
        self.hold("moved")
        self.git("reset", "--soft", self.pin, cwd=self.testpath)
        self.hold("unverified")

    def test_reject_bad_pin_path_collision_and_current(self):
        self.run_cli(
            "integration",
            "--pin",
            self.seed,
            "--topic",
            "../escape",
            "--apply",
            fail=True,
        )
        self.create(test=False)
        self.run_cli(
            "integration", "--pin", self.seed, "--topic", TOPIC, "--apply", fail=True
        )
        for bad in ("HEAD", self.seed, self.pin[:12]):
            self.run_cli("test", "--topic", TOPIC, "--pin", bad, "--apply", fail=True)
        self.merge()
        self.run_cli("prune", "--apply", cwd=self.task, fail=True)
        self.assertTrue(self.task.exists())

    def test_keep_hooks(self):
        hook = self.repo / ".git/hooks/post-merge"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("original")
        self.assertIn(
            "differs", self.run_cli("install-hook", "--apply", fail=True)
        )
        self.assertEqual(hook.read_text(), "original")
        self.git("config", "core.hooksPath", "custom")
        self.assertIn(
            "custom hooks", self.run_cli("install-hook", "--apply", fail=True)
        )

    def test_install_hook_idempotent(self):
        planned = self.run_cli("install-hook")
        self.assertFalse(planned["applied"])
        self.assertEqual(planned["status"], "planned")
        self.assertFalse(Path(planned["hook"]).exists())
        installed = self.run_cli("install-hook", "--apply")
        self.assertTrue(installed["applied"])
        self.assertEqual(installed["status"], "installed")
        self.assertTrue(Path(installed["hook"]).is_file())
        current = self.run_cli("install-hook", "--apply")
        self.assertFalse(current["applied"])
        self.assertEqual(current["status"], "current")
        current_plan = self.run_cli("install-hook")
        self.assertFalse(current_plan["applied"])
        self.assertEqual(current_plan["status"], "current")

    def test_install_hook_rejects_non_file_and_symlink(self):
        hooks = self.repo / ".git/hooks"
        hook = hooks / "post-merge"
        hook.mkdir(parents=True)
        self.assertIn(
            "non-file", self.run_cli("install-hook", "--apply", fail=True)
        )
        self.assertTrue(hook.is_dir())
        hook.rmdir()
        hook.symlink_to(SCRIPT)
        self.assertIn(
            "symlink", self.run_cli("install-hook", "--apply", fail=True)
        )
        hook.unlink()
        target = self.repo.parent / "hooks-target"
        target.mkdir()
        shutil.rmtree(hooks)
        hooks.symlink_to(target)
        self.assertIn(
            "symlink", self.run_cli("install-hook", "--apply", fail=True)
        )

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

    def test_fragment_routes_and_pins(self):
        topic = "integration/contract-model"
        task = Path(
            self.run_cli(
                "integration", "--pin", self.seed, "--topic", topic, "--apply"
            )["path"]
        )
        self.git("commit", "--allow-empty", "-m", "contract", cwd=task)
        pin = self.git("rev-parse", topic)
        route = "fragment/contract-model/ownership"
        cmd = ["fragment", "--topic", topic]
        for ref, sha in [
            (route, pin[:10]),
            (route, self.seed),
            ("fragment/2-control", pin),
            ("fragment/contract-model/../bad", pin),
            ("fragment/other/ownership", pin),
        ]:
            self.run_cli(*cmd, "--branch", ref, "--pin", sha, "--apply", fail=True)
        args = [*cmd, "--branch", route, "--pin", pin]
        plan = self.run_cli(*args)
        self.assertFalse(Path(plan["path"]).exists())
        tree = Path(self.run_cli(*args, "--apply")["path"])
        self.assertEqual(self.git("branch", "--show-current", cwd=tree), route)
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=tree), pin)
        self.run_cli(*args, "--apply", fail=True)
        self.git("commit", "--allow-empty", "-m", "implementation", cwd=tree)
        self.git("update-ref", MAIN, pin)
        self.git("merge", "--ff-only", topic)
        self.run_cli("prune", "--topic", topic, "--apply", fail=True)
        self.assertTrue(tree.is_dir())
        self.assertTrue(task.is_dir())

    def test_published_external_integration_is_never_removed(self):
        topic = "contracts/2-controller"
        external = self.repo.parent / "linked"
        self.git("worktree", "add", "-b", topic, external)
        cmd = [
            "fragment",
            "--topic",
            topic,
            "--branch",
            "fragment/2-rust",
            "--pin",
            self.seed,
        ]
        self.run_cli(*cmd, "--apply", fail=True)
        self.git("update-ref", "refs/remotes/origin/" + topic, self.seed)
        fragment = Path(self.run_cli(*cmd, "--apply")["path"])
        test = Path(
            self.run_cli("test", "--topic", topic, "--pin", self.seed, "--apply")[
                "path"
            ]
        )
        self.git("commit", "--allow-empty", "-m", "rust", cwd=fragment)
        self.git("merge", "--ff-only", "fragment/2-rust", cwd=external)
        self.git("update-ref", MAIN, topic)
        self.git("merge", "--ff-only", topic)
        self.run_cli("prune", "--topic", topic, "--apply")
        self.assertTrue(external.is_dir())
        self.assertFalse(fragment.exists())
        self.assertFalse(test.exists())

    def squash(self, *, extra=False, diverge=False):
        self.topic = "integration/2-architecture"
        branch = "fragment/2-control"
        args = ["--topic", self.topic, "--apply"]
        self.task = Path(self.run_cli("integration", "--pin", self.seed, *args)["path"])
        self.part = Path(
            self.run_cli("fragment", *args, "--branch", branch, "--pin", self.seed)[
                "path"
            ]
        )
        (self.part / "file").write_text("control")
        self.git("commit", "-am", "control", cwd=self.part)
        self.git("merge", "--no-ff", "-m", "integrate", branch, cwd=self.task)
        # Requalify after an independent advance on main.
        (self.repo / "independent").write_text("another topic")
        self.git("add", "independent")
        self.git("commit", "-m", "advance")
        base = self.git("rev-parse", "HEAD")
        self.git("update-ref", MAIN, base)
        if not diverge:
            self.git("merge", "--no-ff", "-m", "refresh base", "main", cwd=self.task)
        self.pin = self.git("rev-parse", self.topic)
        if diverge:
            self.git("update-ref", MAIN, self.seed)
        self.testpath = Path(self.run_cli("test", *args, "--pin", self.pin)["path"])
        self.git("merge", "--squash", self.topic)
        if extra:
            (self.repo / "file").write_text("replacement")
            self.git("add", "file")
        self.git("commit", "-m", "squash")
        self.landing(base)
        self.git("commit", "--allow-empty", "-m", "after squash")
        self.git("update-ref", MAIN, "HEAD")

    def landing(self, base):
        self.record = self.repo.parent / "record.json"
        self.proof = {
            "topic": self.topic,
            "number": 42,
            "base": base,
            "head": self.pin,
            "reviewed": self.pin,
            "squash": self.git("rev-parse", "HEAD"),
            "tree": self.git("rev-parse", "HEAD^{tree}"),
            "merged": True,
            "approved": True,
            "blockers": 0,
        }
        self.record.write_text(json.dumps(self.proof))
        self.prune = [
            "prune",
            "--topic",
            self.topic,
            "--pin",
            self.pin,
            "--squash",
            self.proof["squash"],
            "--squash-record",
            self.record,
            "--record-digest",
            self.digest(),
        ]

    def digest(self):
        return "sha256:" + hashlib.sha256(self.record.read_bytes()).hexdigest()

    def refuse_squash(self, reason):
        result = self.run_cli(*self.prune, "--apply", fail=True)[0]
        self.assertEqual(result["state"], "hold")
        self.assertIn(reason, result["reason"])
        self.assertTrue(all(p.is_dir() for p in (self.testpath, self.part, self.task)))

    def test_squash_recomputes_merged_tree_and_keeps_branches(self):
        self.squash()
        self.run_cli("prune", "--topic", self.topic, "--apply", fail=True)
        self.assertEqual(self.run_cli(*self.prune)[0]["state"], "eligible")
        self.git("worktree", "lock", self.part)
        self.refuse_squash("locked")
        self.git("worktree", "unlock", self.part)
        ignored = self.part / "ignored"
        ignored.write_text("private")
        self.refuse_squash("changes")
        ignored.unlink()
        result = self.run_cli(*self.prune, "--apply")[0]
        self.assertEqual(
            result["removed"], [self.testpath.name, self.part.name, self.task.name]
        )
        for branch in (self.topic, "fragment/2-control", "pinnacle-test/" + self.topic):
            self.git("rev-parse", "--verify", "refs/heads/" + branch)

    def test_squash_rejects_unreviewed_changes_in_landing(self):
        self.squash(extra=True)
        self.refuse_squash("independently merged")

    def test_squash_holds_when_merged_result_was_never_tested(self):
        self.squash(diverge=True)
        self.refuse_squash("tested tree")

    def test_empty_landing_with_identical_tree_is_not_evidence(self):
        self.squash()
        self.proof.update(
            base=self.proof["squash"], squash=self.git("rev-parse", "HEAD")
        )
        self.record.write_text(json.dumps(self.proof))
        self.prune[6], self.prune[-1] = self.proof["squash"], self.digest()
        self.refuse_squash("empty landing")

    def test_missing_stale_and_disappeared_test(self):
        self.squash()
        self.git("worktree", "remove", self.testpath)
        self.assertIn(
            "missing", self.run_cli(*self.prune, "--apply", fail=True)[0]["reason"]
        )
        branch = "refs/heads/pinnacle-test/" + self.topic
        self.git("update-ref", branch, self.seed)
        self.assertIn(
            "test pin", self.run_cli(*self.prune, "--apply", fail=True)[0]["reason"]
        )
        self.assertTrue(self.part.is_dir() and self.task.is_dir())

    def test_missing_or_substituted_evidence(self):
        self.squash()
        for offset in (1, 3, 5, 7, 9):
            cmd = self.prune.copy()
            del cmd[offset : offset + 2]
            self.run_cli(*cmd, "--apply", fail=True)
        self.record.write_text(json.dumps(self.proof | {"number": 43}))
        self.refuse_squash("digest")
        self.record.unlink()
        self.refuse_squash("regular")
        target = self.repo.parent / "other.json"
        target.write_text(json.dumps(self.proof))
        self.record.symlink_to(target)
        self.refuse_squash("regular")

    def test_earlier_fragment_marker_and_moved_checkout(self):
        self.squash()
        moved = self.part.with_name("other")
        self.git("worktree", "move", self.part, moved)
        self.assertIn(
            "moved", self.run_cli(*self.prune, "--apply", fail=True)[0]["reason"]
        )
        alternate = self.part.with_name(
            self.part.name.split("@")[0] + "+fragment+2-control"
        )
        self.git("worktree", "move", moved, alternate)
        self.part = alternate
        self.refuse_squash("invalid ownership")
        marker = (
            Path(self.git("rev-parse", "--absolute-git-dir", cwd=alternate))
            / "pinnacle-worktree-v1"
        )
        data = json.loads(marker.read_bytes())
        data["branch"] = "fragment/2-" + data.pop("fragment")
        marker.write_text(json.dumps(data))
        self.assertEqual(self.run_cli(*self.prune)[0]["state"], "eligible")
        marker.write_text('{"role":"fragment",' + json.dumps(data)[1:])
        self.refuse_squash("duplicate")

    def test_missing_fragment_registration_holds_group(self):
        self.squash()
        self.git("worktree", "remove", self.part)
        self.assertIn(
            "missing fragment",
            self.run_cli(*self.prune, "--apply", fail=True)[0]["reason"],
        )
        self.assertTrue(self.task.is_dir() and self.testpath.is_dir())

    def test_receipts_match_cue(self):
        self.squash()

        def vet(schema, record, valid=True):
            run = subprocess.run(
                ["cue", "vet", "-c", ".", "-d", schema, "json:", "-"],
                cwd=Path(__file__).resolve().parent,
                input=json.dumps(record),
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(run.returncode == 0, valid, run.stderr)

        vet("#SquashRecord", self.proof)
        vet("#SquashRecord", self.proof | {"reviewed": self.seed}, valid=False)
        for checkout in (self.task, self.testpath, self.part):
            private = Path(self.git("rev-parse", "--absolute-git-dir", cwd=checkout))
            marker = json.loads((private / "pinnacle-worktree-v1").read_text())
            vet("#Receipt", marker)
            vet("#Receipt", marker | {"branch": "fragment/3-control"}, valid=False)
        marker.pop("fragment")
        vet("#Receipt", marker | {"branch": "fragment/2-control"})
        vet("#Receipt", marker | {"branch": "fragment/3-control"}, valid=False)
        vet("#Receipt", marker | {"fragment": "unowned"}, valid=False)

    def test_squash_rejects_tampered_or_stale_observations(self):
        self.squash()
        for change, reason in [
            ({"approved": False}, "invalid"),
            ({"merged": False}, "invalid"),
            ({"blockers": 1}, "invalid"),
            ({"blockers": False}, "invalid"),
            ({"number": True}, "invalid"),
            ({"head": self.seed}, "stale"),
            ({"reviewed": self.seed}, "stale"),
            ({"topic": TOPIC}, "stale"),
            ({"base": self.seed}, "parent"),
            ({"tree": self.seed}, "tree"),
            ({"squash": self.pin}, "contradict"),
        ]:
            self.record.write_text(json.dumps(self.proof | change))
            self.prune[-1] = self.digest()
            self.refuse_squash(reason)
        self.record.write_text('{"approved":false,' + json.dumps(self.proof)[1:])
        self.prune[-1] = self.digest()
        self.refuse_squash("duplicate")

    def test_squash_preserves_unpublished_reflog(self):
        self.squash()
        self.git("switch", "-c", "local-only", cwd=self.part)
        self.git("commit", "--allow-empty", "-m", "private", cwd=self.part)
        self.git("switch", "fragment/2-control", cwd=self.part)
        self.refuse_squash("unverified")

    def test_squash_holds_without_reflog(self):
        self.squash()
        self.git("reflog", "expire", "--expire=all", "HEAD", cwd=self.part)
        self.refuse_squash("missing HEAD history")

    def test_symlink_and_foreign_topic(self):
        self.git("branch", TOPIC)
        self.assertIn(
            "managed integration",
            self.run_cli(
                "test", "--topic", TOPIC, "--pin", self.seed, "--apply", fail=True
            ),
        )
        sibling = self.repo.with_name(self.repo.name + "-worktrees")
        sibling.symlink_to(self.repo)
        self.assertIn(
            "sibling",
            self.run_cli(
                "integration",
                "--pin",
                self.seed,
                "--topic",
                "fix/999-example",
                "--apply",
                fail=True,
            ),
        )

    def test_unrelated_worktree(self):
        self.create()
        other = self.task.parent / "unmanaged"
        self.git("worktree", "add", "-b", "unrelated", other)
        self.merge()
        self.run_cli("prune", "--apply")
        self.assertTrue((other / "file").is_file())


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_guards import Guards  # noqa: F401

    unittest.main()
