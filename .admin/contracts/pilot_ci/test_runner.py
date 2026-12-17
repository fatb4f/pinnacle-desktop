"""Independent failure probes for the fixed-profile runner and tool observer.

All Git mutations occur in temporary repositories. No hosted runner, network,
fixture mutation or promotion is involved. Candidate log text stays untrusted.
"""

from argparse import Namespace
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import io
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import probe_tools
import runner


POLICY = json.loads((runner.HERE / "profiles.json").read_text())
FULL = "sha256:" + "1" * 64
OID = "1" * 40


def local_git(root, *args):
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"})
    return subprocess.check_output(
        ["git", "-C", str(root), "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false",
         "-c", "user.name=Temporary fixture", "-c", "user.email=fixture@example.invalid", *args],
        env=env, stderr=subprocess.PIPE, text=True,
    ).strip()


class Checkout(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "candidate"
        self.root.mkdir()
        local_git(self.root, "init", "-q", "-b", "main")
        (self.root / "cue.mod").mkdir()
        (self.root / "cue.mod/module.cue").write_text('module: "example.invalid/test@v0"\nlanguage: version: "v0.18.0"\n')
        (self.root / "program.py").write_text("print('original')\n")
        (self.root / ".gitignore").write_text("private-cache/\n")
        local_git(self.root, "add", ".")
        local_git(self.root, "commit", "-qm", "Temporary control")
        self.head = local_git(self.root, "rev-parse", "HEAD")
        self.tree = local_git(self.root, "rev-parse", "HEAD^{tree}")

    def test_clean_named_checkout_measures_exact_tree(self):
        result = runner.measure_checkout(self.root, self.head, self.head, self.tree)
        self.assertEqual(result["tree"], self.tree)
        self.assertRegex(result["artifactDigest"], r"^sha256:[0-9a-f]{64}$")
        self.assertNotEqual(result["artifactDigest"], result["contractDigest"])

    def test_changed_head_is_rejected(self):
        (self.root / "program.py").write_text("print('changed')\n")
        local_git(self.root, "commit", "-qam", "Advance")
        with self.assertRaisesRegex(ValueError, "head changed"):
            runner.measure_checkout(self.root, self.head)

    def test_changed_tree_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "tree mismatch"):
            runner.measure_checkout(self.root, self.head, tree="2" * 40)

    def test_nonancestor_base_is_rejected(self):
        local_git(self.root, "checkout", "-qb", "unrelated")
        (self.root / "program.py").write_text("print('other branch')\n")
        local_git(self.root, "commit", "-qam", "Other")
        other = local_git(self.root, "rev-parse", "HEAD")
        local_git(self.root, "checkout", "-q", "main")
        with self.assertRaises((ValueError, subprocess.CalledProcessError)):
            runner.measure_checkout(self.root, self.head, base=other)

    def test_changed_baseline_requires_new_profile(self):
        (self.root / "cue.mod/module.cue").write_text('module: "example.invalid/different@v0"\nlanguage: version: "v0.18.0"\n')
        local_git(self.root, "commit", "-qam", "Change baseline")
        head = local_git(self.root, "rev-parse", "HEAD")
        with self.assertRaisesRegex(ValueError, "baseline contract drift"):
            runner.measure_checkout(self.root, head, base=self.head)

    def test_ignored_work_is_dirty(self):
        (self.root / "private-cache").mkdir()
        (self.root / "private-cache/log").write_text("retained evidence")
        with self.assertRaisesRegex(ValueError, "dirty"):
            runner.measure_checkout(self.root, self.head)

    def test_detached_checkout_is_not_a_named_test_tree(self):
        local_git(self.root, "checkout", "--detach", "-q", self.head)
        with self.assertRaises((ValueError, subprocess.CalledProcessError)):
            runner.measure_checkout(self.root, self.head)

    def test_masked_worktree_bytes_are_compared_to_git_blob(self):
        local_git(self.root, "update-index", "--skip-worktree", "program.py")
        (self.root / "program.py").write_text("print('masked mutation')\n")
        self.assertEqual(local_git(self.root, "status", "--porcelain"), "")
        with self.assertRaises(ValueError):
            runner.measure_checkout(self.root, self.head)

    def test_masked_executable_mode_change_is_rejected(self):
        local_git(self.root, "config", "core.fileMode", "false")
        (self.root / "program.py").chmod(0o755)
        self.assertEqual(local_git(self.root, "status", "--porcelain"), "")
        with self.assertRaises(ValueError):
            runner.measure_checkout(self.root, self.head)

    def test_index_checked_independently_of_status(self):
        (self.root / "program.py").write_text("print('staged mutation')\n")
        local_git(self.root, "add", "program.py")
        original = runner.git
        def hide_status(root, *args):
            return "" if args[0] == "status" else original(root, *args)
        with patch.object(runner, "git", side_effect=hide_status):
            with self.assertRaisesRegex(ValueError, "index does not match"):
                runner.measure_checkout(self.root, self.head)

    def test_unsafe_source_paths_and_symlinks_fail(self):
        outside = Path(self.tmp.name) / "outside"
        outside.write_text("unrelated data")
        (self.root / "link").symlink_to(outside)
        for path in ("../outside", str(outside), "link", ""):
            with self.subTest(path=path), self.assertRaises(ValueError):
                runner.safe_file(self.root, path)


class RequiredSuites(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "test_sample.py"
        self.source.write_text("import unittest\nclass Sample(unittest.TestCase):\n    def test_a(self): pass\n    def test_b(self): pass\n")
        self.check = {"name": "sample", "cwd": ".", "argv": ["python3", "-B", "-m", "unittest", "-v", "test_sample"],
                      "requiredFiles": ["test_sample.py"], "tests": ["test_sample.Sample.test_a", "test_sample.Sample.test_b"]}
        self.profile = {"checks": [self.check]}
        self.good = b"test_a (test_sample.Sample.test_a) ... ok\ntest_b (test_sample.Sample.test_b) ... ok\n\n----------------------------------------------------------------------\nRan 2 tests in 0.001s\n\nOK\n"

    def test_complete_suite_and_result_control(self):
        runner.validate_files(self.root, self.profile)
        self.assertEqual(runner.validate_result(self.check, 0, self.good), (True, "completed", 2))

    def test_missing_required_file_and_suite_fail(self):
        for name in ("policy.cue", "missing_test.py"):
            profile = deepcopy(self.profile)
            profile["checks"][0]["requiredFiles"].append(name)
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "missing required file"):
                runner.validate_files(self.root, profile)
        self.source.unlink()
        with self.assertRaisesRegex(ValueError, "missing required file"):
            runner.validate_files(self.root, self.profile)

    def test_removed_and_unexpected_test_methods_fail(self):
        for methods in ("    def test_a(self): pass\n", "    def test_a(self): pass\n    def test_b(self): pass\n    def test_c(self): pass\n"):
            self.source.write_text("import unittest\nclass Sample(unittest.TestCase):\n" + methods)
            with self.subTest(methods=methods), self.assertRaisesRegex(ValueError, "suite inventory differs"):
                runner.validate_files(self.root, self.profile)

    def test_dynamic_test_omission_cannot_pass_by_static_inventory(self):
        with self.source.open("a") as stream:
            stream.write("def load_tests(loader, tests, pattern):\n    return unittest.TestSuite([Sample('test_a')])\n")
        runner.validate_files(self.root, self.profile)
        completed = subprocess.run([sys.executable, "-B", "-m", "unittest", "-v", "test_sample"], cwd=self.root, capture_output=True)
        self.assertEqual(completed.returncode, 0)
        self.assertFalse(runner.validate_result(self.check, completed.returncode, completed.stdout + completed.stderr)[0])

    def test_zero_missing_duplicate_unexpected_and_skipped_results_fail(self):
        transcripts = {
            "zero": b"Ran 0 tests in 0.000s\n\nOK\n",
            "missing": self.good.replace(b"test_b (test_sample.Sample.test_b) ... ok\n", b""),
            "duplicate": b"test_a (test_sample.Sample.test_a) ... ok\n" + self.good,
            "unexpected": b"test_c (test_sample.Sample.test_c) ... ok\n" + self.good,
            "skipped": self.good.replace(b"test_b (test_sample.Sample.test_b) ... ok", b"test_b (test_sample.Sample.test_b) ... skipped 'not run'"),
            "duplicate-summary": self.good + b"Ran 2 tests in 0.001s\nOK\n",
        }
        for label, transcript in transcripts.items():
            with self.subTest(label=label):
                self.assertFalse(runner.validate_result(self.check, 0, transcript)[0])

    def test_inconsistent_extra_failure_or_skip_cannot_be_hidden_by_ok(self):
        for row in (b"test_c (test_sample.Sample.test_c) ... skipped 'not run'\n", b"test_c (test_sample.Sample.test_c) ... FAIL\n", b"FAILED (failures=1)\n"):
            with self.subTest(row=row):
                self.assertFalse(runner.validate_result(self.check, 0, row + self.good)[0])

    def test_failure_exit_overrides_claimed_success(self):
        self.assertFalse(runner.validate_result(self.check, 1, self.good)[0])


class Isolation(unittest.TestCase):
    def test_fixed_profile_grants_executable_scratch_only_to_worktrees(self):
        for profile in POLICY.values():
            executable = []
            for check in profile["checks"]:
                with self.subTest(pr=profile["pr"], check=check["name"]):
                    self.assertIs(type(check["scratchExecutable"]), bool)
                    command = runner.docker_command(
                        FULL, Path("/tmp/candidate"), Path("/tmp/common.git"),
                        Path(check["cwd"]), check["argv"], "scratch-policy-control",
                        scratch_executable=check["scratchExecutable"],
                    )
                    options = command[command.index("--tmpfs") + 1].split(":", 1)[1].split(",")
                    self.assertIn("nosuid", options)
                    self.assertIn("nodev", options)
                    if "exec" in options:
                        executable.append(check["name"])
                        self.assertNotIn("noexec", options)
                    else:
                        self.assertIn("noexec", options)
            self.assertEqual(executable, ["worktrees.tests"])

    def test_scratch_policy_rejects_non_boolean_values(self):
        for value in ("false", "true", 0, 1, None):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "scratch execution policy"):
                runner.docker_command(
                    FULL, Path("/tmp/candidate"), Path("/tmp/common.git"), Path("."),
                    ["true"], "scratch-policy-control", scratch_executable=value,
                )

    def test_cue_rejects_scratch_permissions_that_conflict_with_fixed_suite(self):
        with tempfile.TemporaryDirectory() as folder:
            control = Path(folder) / "scratch.json"
            for name, executable, expected in (
                ("worktrees.tests", True, 0), ("worktrees.tests", False, 1),
                ("pilot.schema", False, 0), ("pilot.schema", True, 1),
            ):
                with self.subTest(name=name, executable=executable):
                    control.write_text(json.dumps({
                        "name": name, "scratchExecutable": executable, "cwd": ".",
                        "argv": ["true"], "requiredFiles": ["control"], "tests": [],
                    }))
                    completed = subprocess.run(
                        ["cue", "vet", "-c", "./modules", str(control), "-d", "#Check"],
                        cwd=runner.HERE, capture_output=True, text=True,
                    )
                    self.assertEqual(completed.returncode, expected, completed.stdout + completed.stderr)

    def test_docker_boundary_is_nonroot_readonly_and_secret_free(self):
        with patch.dict(os.environ, {"GH_TOKEN": "untrusted-secret-marker", "AWS_SECRET_ACCESS_KEY": "another-secret"}):
            command = runner.docker_command(FULL, Path("/tmp/candidate"), Path("/tmp/common.git"), Path(".admin/contracts/pilot"), ["python3", "-B", "test.py"], "test-container")
        self.assertIn("--network=none", command)
        self.assertIn("--read-only", command)
        self.assertIn("--cap-drop=ALL", command)
        self.assertIn("--security-opt=no-new-privileges", command)
        self.assertIn("--user=65534:65534", command)
        self.assertEqual(command[-4:], [FULL, "python3", "-B", "test.py"])
        mounts = [command[i + 1] for i, item in enumerate(command) if item == "--mount"]
        self.assertEqual(len(mounts), 2)
        self.assertTrue(all(value.endswith(",readonly") for value in mounts))
        joined = " ".join(command)
        for forbidden in ("docker.sock", "--privileged", "untrusted-secret-marker", "AWS_SECRET_ACCESS_KEY", "GH_TOKEN", "--env-file"):
            self.assertNotIn(forbidden, joined)

    def test_docker_refuses_mutable_images_and_ambiguous_mounts(self):
        for image in ("python:latest", "python@" + FULL, "sha256:short"):
            with self.subTest(image=image), self.assertRaises(ValueError):
                runner.docker_command(image, Path("/tmp/candidate"), Path("/tmp/git"), Path("."), ["true"], "test")
        with self.assertRaises(ValueError):
            runner.docker_command(FULL, Path("/tmp/candidate,extra"), Path("/tmp/git"), Path("."), ["true"], "test")

    def test_candidate_output_is_private_and_never_forwarded(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            stdout, stderr = io.StringIO(), io.StringIO()
            marker = "::error::candidate-controlled-output"
            with redirect_stdout(stdout), redirect_stderr(stderr):
                code, data = runner.bounded_run([sys.executable, "-I", "-c", f"print({marker!r})"], root, runner.clean_env("/usr/bin:/bin", root), root / "output.log", timeout=5)
            self.assertEqual(code, 0)
            self.assertIn(marker.encode(), data)
            self.assertEqual(stdout.getvalue(), "")
            self.assertEqual(stderr.getvalue(), "")
            self.assertEqual((root / "output.log").stat().st_mode & 0o777, 0o600)

    def test_timeout_is_bounded_and_returns_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            start = time.monotonic()
            code, _ = runner.bounded_run([sys.executable, "-I", "-c", "import time; time.sleep(30)"], root, runner.clean_env("/usr/bin:/bin", root), root / "timeout.log", timeout=0.15)
            self.assertEqual(code, 124)
            self.assertLess(time.monotonic() - start, 5)

    def test_cancellation_kills_process_group(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with patch.object(runner.subprocess, "Popen") as popen, patch.object(runner.os, "killpg") as kill:
                popen.return_value.pid = 7654321
                popen.return_value.wait.side_effect = [KeyboardInterrupt(), 0]
                code, _ = runner.bounded_run(["candidate"], root, {}, root / "cancelled.log")
                self.assertEqual(code, 124)
                kill.assert_called_once_with(7654321, signal.SIGKILL)

    def test_clean_environment_drops_user_tokens_and_test_affecting_git_settings(self):
        with patch.dict(os.environ, {"GH_TOKEN": "secret", "PYTHONPATH": "/candidate", "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.hooksPath", "GIT_CONFIG_VALUE_0": "/unexpected"}):
            env = runner.clean_env("/trusted/bin", Path("/tmp/private"))
        self.assertNotIn("GH_TOKEN", env)
        self.assertNotIn("PYTHONPATH", env)
        self.assertEqual(env.get("GIT_CONFIG_COUNT", "0"), "0")
        self.assertFalse(any(key.startswith(("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")) for key in env))
        self.assertEqual(env["PATH"], "/trusted/bin")
        self.assertEqual(env["GIT_CONFIG_GLOBAL"], "/dev/null")


class PrivateRunsAndProfiles(unittest.TestCase):
    def test_private_json_refuses_overwrite_or_symlink(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            target = root / "record.json"
            runner.private_write(target, {"first": True})
            with self.assertRaises(FileExistsError):
                runner.private_write(target, {"replace": True})
            self.assertEqual(json.loads(target.read_text()), {"first": True})
            self.assertEqual(target.stat().st_mode & 0o777, 0o600)
            link = root / "link.json"
            link.symlink_to(target)
            with self.assertRaises(FileExistsError):
                runner.private_write(link, {"replace": True})

    def test_profile_selection_refuses_changed_identity_and_pending_profiles(self):
        schema = POLICY["15"]
        self.assertEqual(runner.select_profile(15, schema["repository"], schema["approvedBase"])["name"], "schema")
        bad = [(99, schema["repository"], schema["approvedBase"]), (True, schema["repository"], schema["approvedBase"]), (15, "other/repository", schema["approvedBase"]), (15, schema["repository"], "2" * 40)]
        for args in bad:
            with self.subTest(args=args), self.assertRaises(ValueError):
                runner.select_profile(*args)
        with self.assertRaises(ValueError):
            runner.select_profile(15, schema["repository"], schema["approvedBase"], "fragment/pilot-reconciliation/verification")
        for pr in (16, 17):
            with self.subTest(pr=pr), self.assertRaisesRegex(ValueError, "pending"):
                runner.select_profile(pr, POLICY[str(pr)]["repository"], POLICY[str(pr)]["approvedBase"])

    def test_existing_private_run_is_never_reused(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            candidate, harness, run_dir = (root / name for name in ("candidate", "harness", "existing-run"))
            for path in (candidate, harness, run_dir):
                path.mkdir()
            (run_dir / "receipt.json").write_text('{"prior":true}')
            args = Namespace(candidate=candidate, pr=15, repository=POLICY["15"]["repository"], base=POLICY["15"]["approvedBase"], head=OID, run_dir=run_dir, backend="local")
            with patch.object(runner, "REPO", harness), patch.object(runner, "git", return_value=OID), patch.object(runner, "measure_checkout", return_value={"tree": OID, "artifactDigest": FULL, "contractDigest": FULL}), patch.object(runner, "validate_files"), patch.object(runner, "tool_measurement") as tools:
                with self.assertRaises(FileExistsError):
                    runner.run(args)
                tools.assert_not_called()
            self.assertEqual((run_dir / "receipt.json").read_text(), '{"prior":true}')

    def test_private_run_cannot_be_inside_candidate_or_harness(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            candidate, harness = root / "candidate", root / "harness"
            candidate.mkdir(); harness.mkdir()
            for parent in (candidate, harness):
                args = Namespace(candidate=candidate, pr=15, repository=POLICY["15"]["repository"], base=POLICY["15"]["approvedBase"], head=OID, run_dir=parent / "private", backend="local")
                with self.subTest(parent=parent), patch.object(runner, "REPO", harness), patch.object(runner, "git", return_value=OID), patch.object(runner, "measure_checkout", return_value={"tree": OID, "artifactDigest": FULL, "contractDigest": FULL}), patch.object(runner, "validate_files"):
                    with self.assertRaisesRegex(ValueError, "outside Git"):
                        runner.run(args)

    def test_private_run_cannot_have_an_unrelated_enclosing_checkout(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            candidate, harness = root / "candidate", root / "harness"
            candidate.mkdir(); harness.mkdir()
            (root / ".git").mkdir()
            args = Namespace(candidate=candidate, pr=15, repository=POLICY["15"]["repository"], base=POLICY["15"]["approvedBase"], head=OID, run_dir=root / "private", backend="local")
            with patch.object(runner, "REPO", harness), patch.object(runner, "git", return_value=OID), patch.object(runner, "measure_checkout", return_value={"tree": OID, "artifactDigest": FULL, "contractDigest": FULL}), patch.object(runner, "validate_files"), patch.object(runner, "tool_measurement") as tools:
                with self.assertRaisesRegex(ValueError, "enclosing Git"):
                    runner.run(args)
                tools.assert_not_called()
            self.assertFalse(args.run_dir.exists())


class ToolObservation(unittest.TestCase):
    def test_missing_distribution_inventory_is_not_a_verified_tool(self):
        for files in (None, []):
            dist = Namespace(version="2.14.4", files=files)
            with self.subTest(files=files), patch.object(probe_tools.importlib.metadata, "distribution", return_value=dist):
                with self.assertRaises(ValueError):
                    probe_tools.probe()

    def test_missing_recorded_package_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            dist = Namespace(version="2.14.4", files=[Path("module.py")], locate_file=lambda item: Path(folder) / item)
            with patch.object(probe_tools.importlib.metadata, "distribution", return_value=dist):
                with self.assertRaises(ValueError):
                    probe_tools.probe()


if __name__ == "__main__":
    unittest.main()
